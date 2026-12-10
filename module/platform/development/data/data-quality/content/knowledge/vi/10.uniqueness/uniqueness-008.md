# Nhận diện trùng do gửi lại, đọc lại và nạp dữ liệu chồng lấn

**Chương:** Tính duy nhất  
**Module:** `DATA_QUALITY`

Một sự kiện thanh toán `EVT-7001` xuất hiện ba lần trong vùng dữ liệu thô (*raw*): lần đầu do producer gửi, lần thứ hai do message broker giao lại khi consumer chưa xác nhận, lần thứ ba do nhóm vận hành chạy lại một batch. Điều này có phải **ba giao dịch thanh toán** không? Chưa chắc. Nếu cả ba lần chỉ là **cùng một sự kiện logic**, chúng có thể được giữ lại để kiểm toán nhưng không được tạo **ba lần ghi sổ hoặc thu tiền**.

Nguy hiểm hơn, một pipeline nạp bù có thể chồng lấn khoảng dữ liệu đã nạp; hai lần nhận cùng ID nhưng khác số tiền có thể báo hiệu **nguồn thay đổi sự kiện**, **sai mapping**, **khác phiên bản bản ghi** hoặc **xung đột payload**. Lệnh `SELECT DISTINCT` có thể khiến số dòng giảm mà không giải quyết được vấn đề nghiệp vụ nào.

Bài học này giải thích ba nguồn trùng phổ biến — **gửi lại (redelivery/retry)**, **đọc lại (replay/re-read)** và **nạp dữ liệu chồng lấn (overlapping backfill)** — cùng cách phân loại, đo lường và xử lý chúng trong module `DATA_QUALITY`. Trọng tâm là **tính duy nhất**, nhưng phải gắn với kiểm tra **đầy đủ, hợp lệ, chính xác, nhất quán và kịp thời** để không hiểu nhầm “không có trùng” là “dữ liệu hoàn toàn tốt”.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **lần nhận vật lý**, **sự kiện logic**, **đối tượng nghiệp vụ** và **phiên bản thay đổi** trước khi kết luận trùng.
2. Nhận diện cơ chế tạo trùng do **at-least-once delivery, offset/ checkpoint được đọc lại, retry và các kỳ backfill giao nhau**.
3. Thiết kế khóa định danh theo namespace, thời gian, phiên bản; phân biệt **replay cùng nội dung** với **xung đột cùng khóa**.
4. Viết PostgreSQL SQL để profiling nhóm trùng, tìm trùng xuyên lần nạp và phát hiện cửa sổ nạp chồng lấn.
5. Dùng Java xây dựng bộ phân loại sự kiện mới, replay và conflict; giải thích vì sao bộ nhớ trong một tiến trình không bảo đảm idempotency cho hệ thống phân tán.
6. Tính chỉ số đúng grain, giữ riêng **dữ liệu thiếu khóa**, **trùng an toàn**, **xung đột nội dung** và **tác động nghiệp vụ bị lặp**.
7. Thiết kế cơ chế phòng ngừa ở tầng lưu trữ, giám sát pipeline và phục hồi idempotent có bằng chứng.

## 1. Ba cơ chế có thể làm một sự kiện xuất hiện nhiều lần

| Cơ chế | Điều xảy ra | Ví dụ | Kết luận ban đầu |
| --- | --- | --- | --- |
| **Gửi lại / redelivery** | Producer hoặc broker **giao lại cùng thông điệp** do timeout, mất ACK hoặc retry. | Consumer đã ghi dữ liệu nhưng chưa kịp ACK, broker giao lại `EVT-7001`. | Có thể là **retry hợp lệ của giao thức**, cần kiểm tra side effect. |
| **Đọc lại / replay** | Job cố ý hoặc vô ý đọc lại một đoạn nguồn do reset offset, checkpoint lỗi, chạy lại file/snapshot. | Batch A đọc các event 100–500, batch A' đọc lại 300–500. | Có thể chồng lên dữ liệu đã xử lý; cần đối chiếu danh tính. |
| **Nạp chồng lấn / overlapping backfill** | Hai kỳ nạp hoặc lần nạp bù bao phủ **cùng phần thời gian, sequence hoặc ID**. | Job hằng ngày và job nạp bù cùng đọc sự kiện 01/11. | Cần phân biệt **chồng lấn khoảng đọc** với **bản ghi thật sự trùng**. |

Ba cơ chế có thể đồng thời xảy ra. Một job backfill đọc lại message đã được broker giao lại từ trước; cùng `event_id` có thể xuất hiện ở **nhiều run** và **nhiều lần trong một run**.

### 1.1. Gửi lại: khác lần nhận, không nhất thiết khác sự kiện

Trong cơ chế **at-least-once delivery**, broker có thể giao thông điệp nhiều lần để giảm nguy cơ mất dữ liệu. Một consumer có thể:

1. Nhận sự kiện `EVT-7001`.
2. Ghi bản ghi và hoàn tất hiệu ứng nghiệp vụ.
3. Bị gián đoạn **trước khi ghi nhận ACK/checkpoint**.
4. Nhận lại `EVT-7001` khi tiến trình phục hồi.

Vì thế một thông điệp có thể xuất hiện hai lần ngay cả khi nguồn chỉ phát một sự kiện logic. Retry không tự động là lỗi **uniqueness nghiệp vụ**; lỗi xuất hiện nếu điểm xử lý **nhân bản sự kiện canonical hoặc thực hiện hiệu ứng phụ lần thứ hai**.

### 1.2. Đọc lại: checkpoint không đồng nghĩa điểm dừng nghiệp vụ

Giả sử consumer đã xử lý đến source offset 450 nhưng checkpoint bền vững cuối cùng mới là 400. Sau restart, hệ thống đọc lại các offset 401–450. Đây là cơ chế **replay vì checkpoint**, không phải bằng chứng có 50 sự kiện nghiệp vụ mới.

Ngược lại, nếu job “tiếp tục từ offset 450” nhưng trước đó commit checkpoint **trước khi** dữ liệu downstream được ghi thành công, có thể **mất bản ghi**. Do đó cần kiểm soát cả **uniqueness** lẫn **completeness**, không chỉ xử lý dòng trùng.

### 1.3. Nạp chồng lấn: cùng cửa sổ không nhất thiết cùng ID

Ví dụ pipeline có hai khoảng sự kiện:

~~~text
Run A: [2026-11-01 00:00, 2026-11-02 00:00)
Run B: [2026-11-01 18:00, 2026-11-02 12:00)
                       |---- phần giao ----|
~~~

Theo quy ước **[bắt đầu, kết thúc)**, hai khoảng giao nhau trong **6 giờ**. Nhưng không phải mọi sự kiện trong 6 giờ đều trùng: một run có thể lọc loại giao dịch khác, dùng partition khác hoặc chỉ nạp phần còn thiếu. **Khoảng giao nhau là tín hiệu rủi ro**, muốn xác định trùng thực tế phải so **khóa sự kiện logic** ở dữ liệu hai run.

**Điều ngược lại cũng đúng:** hai khoảng `received_at` không giao nhau vẫn có thể chứa cùng sự kiện do retry vào hôm sau hoặc backfill đọc lại event cũ. Dedupe chỉ trong một ngày nhận có thể bỏ sót trùng xuyên ngày.

## 2. Chọn đúng đối tượng và phạm vi cần duy nhất

Đánh giá trùng phải bắt đầu bằng **grain**: mỗi dòng trong bảng đại diện cho cái gì?

| Lớp dữ liệu | Grain | Khóa phù hợp (minh họa) | Quy tắc |
| --- | --- | --- | --- |
| `raw_event_ingest` | Một **lần tiếp nhận vật lý**. | `ingest_id` | Mỗi lần nhận có ID riêng; `event_id` có thể lặp để lưu dấu vết. |
| `immutable_domain_events` | Một **sự kiện bất biến logic**. | `(tenant_id, producer_id, event_id)` | Một dòng canonical cho một event ID trong namespace đã xác nhận. |
| `entity_change_log` | Một **lần thay đổi có revision** của đối tượng. | `(tenant_id, entity_id, source_revision)` | Nhiều revision cùng entity là hợp lệ; một revision không được xung đột. |
| `orders_current` | Một **đơn hàng hiện hành**. | `(tenant_id, order_id)` | Một dòng current; nhiều event có thể làm thay đổi một đơn. |
| `payment_ledger` | Một **ghi sổ thanh toán logic**. | Khóa nghiệp vụ/chứng từ do ledger xác nhận. | Không ghi sổ hai lần khi replay; cần kiểm tra idempotency ở điểm tạo side effect. |

**Không đồng nhất** `ingest_id`, `event_id`, `payment_id` và `order_id`. Chúng định danh **những cấp đối tượng khác nhau**.

### 2.1. Namespace và khóa hợp thành

Giả sử producer `POS-01` và `WEB-01` đều cấp `event_id = 7`. Nếu ID chỉ duy nhất trong từng producer, khóa logic phải gồm `producer_id`:

~~~text
(tenant=A, producer=POS-01, event_id=7) -> Sự kiện X
(tenant=A, producer=WEB-01, event_id=7) -> Sự kiện Y
~~~

Đó là **hai sự kiện khác nhau**, không được gộp. Ngược lại, nếu nhiều connector chỉ **trung chuyển cùng một sự kiện từ một nguồn định danh chung**, thêm tên connector vào khóa có thể khiến cùng sự kiện được ghi hai lần. Namespace phải lấy từ **hợp đồng cấp ID**, không suy từ vị trí file hay tên job.

### 2.2. Event bất biến khác bản ghi cập nhật có phiên bản

Với **immutable event**, cùng ID mang cùng ý nghĩa và payload đã được phê duyệt; cùng ID nhưng nội dung khác phải điều tra.

Với **CDC/upsert change**, cùng `entity_id` có thể xuất hiện ở revision 10, 11, 12. Đây là **ba thay đổi hợp lệ**. Nếu dedupe chỉ theo `entity_id`, revision 11 và 12 có thể bị bỏ mất. Nếu cùng `(entity_id, revision)` xuất hiện nhiều lần:

- Cùng payload đúng chuẩn có thể là replay.
- Payload khác → xung đột revision, cần đối soát nguồn.

Nếu producer không phát revision, cần chọn chiến lược phiên bản dựa trên **commit sequence/LSN, event identity hoặc giao thức được xác nhận**. Không thay revision bằng thời gian nhận ở đích rồi giả định đã giải quyết được đúng thứ tự.

### 2.3. Điều kiện áp dụng và dữ liệu thiếu khóa

Trước khi so trùng, phải kiểm tra `tenant_id`, `producer_id` và `event_id` có **mặt và hợp lệ**. Ba dòng có `event_id = NULL` không chứng minh có **một** sự kiện trùng ba lần; chúng thuộc nhóm **không xác định được danh tính**.

Giá trị `''`, toàn khoảng trắng hoặc mã placeholder như `'UNKNOWN'` phải được phân loại theo hợp đồng. Nếu hợp đồng nguồn quy định ID không được rỗng, các dòng này là **INVALID_KEY**, không được bỏ khỏi mọi báo cáo hoặc dùng `COUNT(DISTINCT event_id)` như thể không tồn tại.

## 3. Metadata tối thiểu để giải thích một lần nhận bị lặp

Không chỉ lưu payload và `event_id`. Để điều tra nguyên nhân trùng, một lần tiếp nhận nên có provenance:

| Trường | Ý nghĩa | Dùng để |
| --- | --- | --- |
| `ingest_id` | Khóa kỹ thuật riêng cho **mỗi lần nhận**. | Truy vết đầy đủ raw. |
| `tenant_id / producer_id / event_id` | Khóa **sự kiện logic** theo hợp đồng. | Dedupe xuyên run/partition. |
| `source_topic / source_partition / source_offset` | Tọa độ đọc của thông điệp nguồn, nếu có. | Phân biệt đọc lại cùng record broker với sự kiện do producer phát lại ở offset mới. |
| `source_commit_position` / `source_revision` | Mốc thay đổi CDC đáng tin, nếu có. | Phân biệt revision hợp lệ với đọc lặp cùng change. |
| `load_run_id` | ID của lần chạy/batch. | Biết các dòng trùng xuất hiện ở một hay nhiều run. |
| `load_kind` | `STREAM`, `REPLAY`, `BACKFILL`, `RETRY` theo quy ước. | Phân tích giả thuyết nguyên nhân; không tự quyết định danh tính. |
| `window_start / window_end` | Khoảng dữ liệu job dự định đọc. | Phát hiện cửa sổ nguồn chồng lấn. |
| `event_at` | Thời điểm phát sinh nghiệp vụ. | Chọn đúng cửa sổ theo event time. |
| `received_at` | Thời điểm hệ thống nhận vật lý. | Phân tích retry, độ trễ, cửa sổ tiếp nhận. |
| `canonical_payload` | Nội dung đã được chuẩn hóa **theo hợp đồng**. | So các lần nhận cùng khóa. |
| `canonicalization_version` | Phiên bản quy tắc chuẩn hóa. | Tránh so nội dung đã biến đổi theo hai quy tắc khác nhau. |
| `processing_status` / `effect_ref` | Trạng thái xử lý và tham chiếu side effect. | Xác minh có xử lý nghiệp vụ lặp hay chưa. |

**Chỉ một khóa có đủ khả năng định danh không đồng nghĩa sự kiện hợp lệ về nội dung.** Dữ liệu có thể có `event_id` đúng nhưng sai amount/currency (accuracy/validity), sai liên hệ với đơn (consistency), đến muộn (timeliness) hoặc thiếu event khác (completeness).

### 3.1. Đọc lại từ cùng offset khác với producer gửi lại

| Tình huống | Event ID | Source offset | Gợi ý |
| --- | --- | --- | --- |
| Consumer nhận lại **cùng record broker** | Thường giữ nguyên | Thường cùng topic/partition/offset | Có thể là broker redelivery hoặc consumer replay. |
| Producer **phát lại** một event sang record broker mới | Có thể giữ nguyên | Offset mới | Có thể là producer retry; phải so logical event ID. |
| Backfill lấy dữ liệu từ kho nguồn khác | Có thể giữ nguyên | Có thể không có offset broker | Phải dùng business key và provenance để đối soát. |
| Event mới cho cùng đơn | Event ID khác | Offset mới | Có thể hợp lệ, nhất là đổi trạng thái hoặc hoàn tiền. |

Không dùng **offset đơn lẻ** làm khóa toàn cục: offset chỉ có nghĩa trong **một stream/topic partition** và vòng đời do hệ thống nguồn định nghĩa. Hai partition có thể cùng offset 100 mà là hai record hoàn toàn khác nhau.

## 4. Phân loại trùng sau khi đã xác nhận danh tính

| Kết quả | Điều kiện (minh họa với event bất biến) | Ý nghĩa | Hành động |
| --- | --- | --- | --- |
| `FIRST_SEEN` | Khóa logic mới trong kho idempotency đáng tin. | Sự kiện lần đầu được xử lý. | Claim khóa nguyên tử, thực thi một lần. |
| `IDENTICAL_REDELIVERY` | Cùng khóa, payload canonical và version chuẩn hóa tương thích. | Lần nhận lại của cùng sự kiện. | Ghi nhận retry, **không lặp side effect**. |
| `PAYLOAD_CONFLICT` | Cùng khóa, payload khác nhau trong cùng hợp đồng/phiên bản. | Cùng danh tính nhưng không thống nhất nội dung. | Cách ly, đối soát nguồn; không tự chọn bản mới nhất. |
| `UNVERIFIABLE_PAYLOAD` | Thiếu payload, thiếu version hoặc các lần nhận dùng chuẩn hóa không tương thích. | Chưa đủ căn cứ chứng minh các bản nhận giống nhau. | Giữ raw, xác minh, không tự công nhận replay an toàn. |
| `INVALID_KEY` | Thiếu/không hợp lệ thành phần khóa. | Không xác định sự kiện logic. | Rule completeness/validity của ID, cách ly nếu cần. |
| `VERSIONED_CHANGE` | Cùng entity nhưng **revision khác và hợp lệ** theo hợp đồng CDC. | Thay đổi nghiệp vụ có chủ ý. | Xử lý thứ tự revision, không dedupe theo entity ID đơn thuần. |
| `CHECK_ERROR` | Không truy cập được kho khóa hoặc bộ phân loại. | Chưa thể xác nhận tính duy nhất. | Retry có giới hạn/chặn side effect rủi ro cao; không mặc định PASS. |

### Vì sao `IDENTICAL_REDELIVERY` chưa chứng minh side effect không trùng?

Một consumer có thể nhận ra cùng event ID ở **bảng raw** nhưng vẫn thực hiện lệnh **thu tiền** hai lần trước khi kiểm tra khóa idempotency ở tầng nghiệp vụ. Vì vậy cần **hai câu hỏi**:

1. Dữ liệu canonical có duy nhất cho một sự kiện logic không?
2. Mỗi thao tác nghiệp vụ như ghi sổ, phát coupon, gửi email, tính điểm có được thực hiện **đúng số lần mà hợp đồng cho phép** không?

Nếu sự kiện gửi email được replay và gửi hai email, bảng `canonical_events` vẫn có thể chỉ một dòng. Kiểm tra uniqueness của **hiệu ứng** cần một khóa idempotency tại **điểm thực thi** hoặc chứng từ downstream.

## 5. Cửa sổ chồng lấn và cách xác định số bản ghi trùng

### 5.1. Ví dụ ba lần nạp theo sequence

Giả sử producer cấp **sequence nguyên tăng và duy nhất** trong một namespace. Ba lần nạp đọc các khoảng **nửa mở**:

~~~text
Run A (STREAM)   : [500, 700)   -> 200 sự kiện
Run B (REPLAY)   : [650, 800)   -> 150 sự kiện
Run C (BACKFILL) : [700, 750)   ->  50 sự kiện
~~~

Mỗi sequence từ 500 đến 799 tương ứng đúng một event logic; không có event thiếu hoặc bị lọc và không có retry ngoài ba run.

- A và B giao nhau tại sequence **650–699**, tức **50 sự kiện**.
- B và C giao nhau tại sequence **700–749**, tức **50 sự kiện**.
- A và C **không** giao nhau vì A kết thúc ngay trước 700.
- Tổng lần nhận vật lý: \(200+150+50=400\).
- Tập sequence phân biệt trong hợp của ba run: **300**, từ 500 đến 799.
- **Số lần nhận dư:** \(400-300=\boxed{100}\).
- **Số nhóm khóa xuất hiện nhiều lần:** 100, mỗi nhóm có đúng hai lần nhận theo giả định.

\[
\operatorname{ExtraReceiptRate}
=\frac{100}{400}\times100\% = 25\%.
\]

\[
\operatorname{RepeatedKeyGroupRate}
=\frac{100}{300}\times100\% \approx33{,}33\%.
\]

Hai tỷ lệ khác nhau vì tử số/mẫu số có **grain khác nhau**. Đừng cộng các kích thước giao nhau một cách tùy tiện khi có **ba hoặc nhiều run giao nhau cùng lúc**: một event có thể xuất hiện ba lần, khi đó số nhóm trùng là **một** nhưng số lần nhận dư là **hai**. Công thức chắc chắn hơn là:

\[
\text{Extra receipts} =
\sum_{k\in K} \max(0,\operatorname{receipts}(k)-1),
\]

với \(K\) là tập **khóa logic hợp lệ** trong phạm vi quan sát.

### 5.2. Cùng cửa sổ không tự bảo đảm cùng danh tính

Ví dụ trên chỉ tính được chính xác vì đã **giả định sequence là khóa sự kiện ổn định**, mỗi sequence tương ứng đúng một event và không có bộ lọc. Trong thực tế:

- Hai run có thể dùng filter khác nhau hoặc lấy từ nguồn/partition khác nhau.
- Producer có thể gán **event ID mới khi gửi lại**, khiến đối chiếu theo event ID không phát hiện được cùng hiệu ứng nghiệp vụ.
- Backfill có thể nạp **bản sửa/correction** cùng entity, không phải cùng immutable event.
- Event time có thể cũ nhưng received time mới; dùng sai trường thời gian khiến kết quả lệch.
- Các batch có thể chỉ xuất bản **một phần dữ liệu** khi thất bại giữa chừng.

Do đó, thống kê chồng lấn cửa sổ là **kiểm tra nguy cơ**, còn thống kê duplicate chính thức phải lấy từ **khóa logic và phiên bản đã được xác nhận**.

### 5.3. Ranh giới thời gian và checkpoint

Ưu tiên khoảng **[start, end)** cho batch thời gian: một event đúng `end` sẽ thuộc batch kế tiếp, không thuộc batch trước. Nếu run A dùng `event_at <= end` và run B dùng `event_at >= start` với `start = end`, một sự kiện ở đúng ranh giới có thể bị đọc hai lần.

Với checkpoint theo offset, phải hiểu rõ ý nghĩa:

- **Offset cuối đã xử lý thành công** → lần tiếp theo bắt đầu từ offset tiếp theo, nếu hệ thống dùng quy ước đó.
- **Offset đầu tiên chưa xử lý** → lần tiếp theo đọc từ chính offset đó.
- **Offset đã đọc nhưng chưa commit downstream** không được tự xem là đã xử lý nghiệp vụ.

Quy ước cụ thể tùy hệ thống nguồn/broker; không dùng một công thức `+1` cho mọi loại checkpoint.

## 6. SQL PostgreSQL: phân loại nhóm trùng trên dữ liệu raw

Giả sử hệ thống lưu **một dòng cho mỗi lần tiếp nhận vật lý**, kể cả retry và backfill:

~~~text
raw_event_ingest(
    ingest_id BIGINT PRIMARY KEY,
    tenant_id TEXT,
    producer_id TEXT,
    event_id TEXT,
    load_run_id TEXT,
    load_kind TEXT,                 -- STREAM / REPLAY / BACKFILL
    source_topic TEXT,
    source_partition INTEGER,
    source_offset BIGINT,
    canonical_payload JSONB,
    canonicalization_version TEXT,
    event_at TIMESTAMPTZ,
    received_at TIMESTAMPTZ NOT NULL
)
~~~

**Giả định cho các truy vấn:** `event_id` định danh **immutable event** trong phạm vi `(tenant_id, producer_id)`. `canonical_payload` là biểu diễn theo hợp đồng; chỉ được so hai payload khi `canonicalization_version` phù hợp. `received_at` được ghi bởi tầng tiếp nhận. Mỗi `ingest_id` là duy nhất, còn event ID có thể xuất hiện nhiều lần.

Để profiling một ngày nhận, dùng cửa sổ `[01/11/2026 00:00, 02/11/2026 00:00)` theo UTC+07. **Chỉ đo trong cửa sổ này chưa chứng minh không có replay ở ngày khác.**

### 6.1. Nhóm khóa có mặt và đánh giá nội dung

~~~sql
WITH scoped AS (
    SELECT
        ingest_id, tenant_id, producer_id, event_id,
        load_run_id, load_kind, canonical_payload,
        canonicalization_version, received_at
    FROM raw_event_ingest
    WHERE received_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND received_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
),
valid_keys AS (
    SELECT *
    FROM scoped
    WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND producer_id IS NOT NULL AND BTRIM(producer_id) <> ''
      AND event_id IS NOT NULL AND BTRIM(event_id) <> ''
),
per_key AS (
    SELECT
        tenant_id, producer_id, event_id,
        COUNT(*) AS physical_receipts,
        COUNT(DISTINCT load_run_id) AS distinct_runs,
        COUNT(*) FILTER (
            WHERE load_run_id IS NULL OR BTRIM(load_run_id) = ''
        ) AS receipts_without_run,
        COUNT(*) FILTER (
            WHERE load_kind = 'BACKFILL'
        ) AS backfill_receipts,
        COUNT(DISTINCT canonical_payload) AS payload_variants,
        COUNT(DISTINCT canonicalization_version) AS normalization_versions,
        COUNT(*) FILTER (
            WHERE canonical_payload IS NULL
               OR canonicalization_version IS NULL
               OR BTRIM(canonicalization_version) = ''
        ) AS unverified_receipts,
        MIN(received_at) AS first_received_at,
        MAX(received_at) AS last_received_at
    FROM valid_keys
    GROUP BY tenant_id, producer_id, event_id
),
classified AS (
    SELECT *,
        CASE
            WHEN unverified_receipts > 0
              OR normalization_versions <> 1
                THEN 'UNVERIFIABLE_PAYLOAD'
            WHEN physical_receipts = 1
                THEN 'SINGLE_RECEIPT'
            WHEN payload_variants = 1
                THEN 'IDENTICAL_REDELIVERY'
            ELSE 'PAYLOAD_CONFLICT'
        END AS duplication_state
    FROM per_key
)
SELECT
    tenant_id, producer_id, event_id,
    physical_receipts,
    physical_receipts - 1 AS extra_receipts_in_scope,
    distinct_runs, receipts_without_run, backfill_receipts,
    payload_variants, duplication_state,
    first_received_at, last_received_at
FROM classified
WHERE physical_receipts > 1
   OR duplication_state = 'UNVERIFIABLE_PAYLOAD'
ORDER BY physical_receipts DESC, tenant_id, producer_id, event_id;
~~~

**Giải thích cách tránh kết luận sai:**

1. `physical_receipts` là **số lần nhận**, còn mỗi hàng `per_key` là **một nhóm khóa logic**.
2. `COUNT(DISTINCT canonical_payload)` trong PostgreSQL không đếm `NULL`. Vì thế cần `unverified_receipts`; nếu một lần nhận không có payload, **không thể** kết luận cả nhóm là replay giống hệt.
3. Nếu chuẩn hóa payload thay đổi giữa các run, `normalization_versions <> 1` giúp giữ trạng thái chưa xác minh; trước khi so phải chuẩn hóa lại theo một phiên bản chung đã được duyệt.
4. `distinct_runs > 1` là bằng chứng cùng khóa đã được nhận ở **nhiều run**; `backfill_receipts > 0` gợi ý liên quan backfill, nhưng chưa chứng minh duy nhất backfill là nguyên nhân.
5. `PAYLOAD_CONFLICT` chỉ có nghĩa cùng immutable event key có **nhiều biểu diễn canonical** sau khi đủ điều kiện so. Có thể do nguồn phát sai, lỗi mapping, schema evolution không tương thích hoặc sử dụng sai event ID; cần điều tra nguồn.
6. Đây là phép kiểm tra theo **received_at** trong một ngày. Một replay qua ngày khác sẽ không có trong cùng nhóm nếu chỉ quét ngày này; muốn bảo đảm uniqueness xuyên vòng đời cần **kho khóa bền vững** và truy vấn lịch sử thích hợp.

### 6.2. Tính chỉ số theo nhóm khóa

**Giữ nguyên bốn CTE `scoped`, `valid_keys`, `per_key`, `classified` của phần trước**, thay phần `SELECT` cuối bằng:

~~~sql
SELECT
    tenant_id, producer_id,
    COUNT(*) AS distinct_logic_events,
    SUM(physical_receipts) AS receipts_with_valid_key,
    SUM(physical_receipts - 1) AS extra_receipts,
    COUNT(*) FILTER (
        WHERE physical_receipts > 1
    ) AS repeated_event_keys,
    COUNT(*) FILTER (
        WHERE duplication_state = 'IDENTICAL_REDELIVERY'
    ) AS identical_replay_keys,
    COUNT(*) FILTER (
        WHERE duplication_state = 'PAYLOAD_CONFLICT'
    ) AS conflicting_keys,
    COUNT(*) FILTER (
        WHERE duplication_state = 'UNVERIFIABLE_PAYLOAD'
    ) AS unverified_keys,
    COUNT(*) FILTER (
        WHERE distinct_runs > 1
    ) AS cross_run_repeated_keys,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE duplication_state = 'PAYLOAD_CONFLICT'
        ) / NULLIF(COUNT(*), 0), 4
    ) AS conflict_key_pct,
    ROUND(
        100.0 * SUM(physical_receipts - 1)
        / NULLIF(SUM(physical_receipts), 0), 4
    ) AS extra_receipt_pct
FROM classified
GROUP BY tenant_id, producer_id
ORDER BY conflicting_keys DESC, distinct_logic_events DESC;
~~~

Không được cộng `identical_replay_keys` vào số giao dịch nghiệp vụ bị lặp. Nếu payload giống nhau, điều quan trọng là **consumer có xử lý idempotent hay chưa**. Cũng không gọi `distinct_logic_events` là số sự kiện nguồn đã phát đầy đủ: muốn đo completeness phải có manifest/sequence dự kiến.

### 6.3. Luôn công bố số lần nhận thiếu khóa

Những lần nhận không có đủ `tenant_id`, `producer_id` hoặc `event_id` đã bị loại khỏi CTE `valid_keys`; cần báo riêng:

~~~sql
SELECT
    COUNT(*) AS total_raw_receipts,
    COUNT(*) FILTER (
        WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
           OR producer_id IS NULL OR BTRIM(producer_id) = ''
           OR event_id IS NULL OR BTRIM(event_id) = ''
    ) AS invalid_key_receipts,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
               OR producer_id IS NULL OR BTRIM(producer_id) = ''
               OR event_id IS NULL OR BTRIM(event_id) = ''
        ) / NULLIF(COUNT(*), 0), 2
    ) AS invalid_key_pct
FROM raw_event_ingest
WHERE received_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND received_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07';
~~~

**Vì sao?** `COUNT(DISTINCT event_id)` có thể bỏ qua NULL, còn `GROUP BY event_id` có thể gom mọi NULL vào một nhóm không mang ý nghĩa nghiệp vụ. Nhóm `INVALID_KEY` thuộc **completeness/validity của định danh** và là vùng **chưa thể đánh giá uniqueness một cách chắc chắn**, không phải một event logic duy nhất.

## 7. SQL: tìm cửa sổ nạp giao nhau và xác minh trùng xuyên run

Giả sử bảng quản trị run:

~~~text
load_runs(
    run_id TEXT PRIMARY KEY,
    tenant_id TEXT,
    producer_id TEXT,
    load_kind TEXT,           -- STREAM / REPLAY / BACKFILL
    window_start TIMESTAMPTZ,
    window_end TIMESTAMPTZ,
    run_status TEXT,          -- SUCCEEDED / FAILED / IN_PROGRESS
    started_at TIMESTAMPTZ
)
~~~

**Quy ước:** `window_start/window_end` dùng **cùng trục event time** và khoảng `[start, end)`; mọi run có phạm vi theo tenant + producer. Nếu một run theo `received_at` và run khác theo `event_at`, không thể so hai cửa sổ như cùng một chiều thời gian.

### 7.1. Phát hiện run có thời gian bao phủ giao nhau

~~~sql
SELECT
    a.tenant_id, a.producer_id,
    a.run_id AS run_a, b.run_id AS run_b,
    a.load_kind AS kind_a, b.load_kind AS kind_b,
    GREATEST(a.window_start, b.window_start) AS overlap_start,
    LEAST(a.window_end, b.window_end) AS overlap_end
FROM load_runs AS a
JOIN load_runs AS b
  ON b.tenant_id = a.tenant_id
 AND b.producer_id = a.producer_id
 AND b.run_id > a.run_id
WHERE a.run_status = 'SUCCEEDED'
  AND b.run_status = 'SUCCEEDED'
  AND a.window_start IS NOT NULL
  AND a.window_end IS NOT NULL
  AND b.window_start IS NOT NULL
  AND b.window_end IS NOT NULL
  AND a.window_start < a.window_end
  AND b.window_start < b.window_end
  AND a.window_start < b.window_end
  AND b.window_start < a.window_end
ORDER BY a.tenant_id, a.producer_id, overlap_start;
~~~

Điều kiện `a.start < b.end AND b.start < a.end` tìm giao của hai khoảng **nửa mở**. Hai run chỉ **tiếp giáp** ở ranh giới (run A end bằng run B start) không được báo chồng lấn. Kết quả chỉ chứng minh lịch chạy **bao phủ cùng khoảng**, không chứng minh đã nạp lặp cùng event ID.

### 7.2. Chứng minh event xuất hiện ở nhiều lần chạy

Truy vấn sau tìm các khóa **có ít nhất hai lần nhận ở hai run khác nhau** trong một khoảng quan sát. Phạm vi bao gồm cả run streaming và backfill:

~~~sql
WITH scoped AS (
    SELECT
        tenant_id, producer_id, event_id,
        load_run_id, canonical_payload,
        canonicalization_version
    FROM raw_event_ingest
    WHERE received_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND received_at <  TIMESTAMPTZ '2026-11-04 00:00:00+07'
      AND tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND producer_id IS NOT NULL AND BTRIM(producer_id) <> ''
      AND event_id IS NOT NULL AND BTRIM(event_id) <> ''
      AND load_run_id IS NOT NULL AND BTRIM(load_run_id) <> ''
)
SELECT
    tenant_id, producer_id, event_id,
    COUNT(*) AS observed_receipts,
    COUNT(DISTINCT load_run_id) AS distinct_runs,
    COUNT(DISTINCT canonical_payload) AS payload_variants,
    COUNT(DISTINCT canonicalization_version) AS norm_versions,
    COUNT(*) FILTER (
        WHERE canonical_payload IS NULL
           OR canonicalization_version IS NULL
           OR BTRIM(canonicalization_version) = ''
    ) AS unverified_receipts
FROM scoped
GROUP BY tenant_id, producer_id, event_id
HAVING COUNT(DISTINCT load_run_id) > 1
ORDER BY distinct_runs DESC, observed_receipts DESC;
~~~

**Cách diễn giải:**

- `distinct_runs > 1` chứng minh khóa đã được **nhận ở nhiều run** trong cửa sổ; chưa thể tự kết luận **run nào gây lỗi** hoặc có side effect trùng.
- `payload_variants=1, norm_versions=1, unverified_receipts=0` là dấu hiệu **replay cùng nội dung**, phù hợp với event bất biến trong ví dụ.
- `payload_variants>1` báo **conflict cần điều tra** nếu canonicalization tương thích.
- **Trùng trong cùng run** vẫn có thể tồn tại, vì câu `HAVING` chỉ tìm trùng **xuyên run**; phải xem cả truy vấn `per_key`.
- Khoảng quét ba ngày vẫn không bảo đảm uniqueness **toàn vòng đời**. Nếu ID có thể được replay sau 90 ngày, cần bền vững hóa trạng thái idempotency trong phạm vi bảo đảm được duyệt.

### 7.3. Đọc lại cùng tọa độ nguồn: tín hiệu phụ

Nếu nguồn có tọa độ `(source_topic, source_partition, source_offset)`, có thể profiling **một record broker được nhận nhiều lần**:

~~~sql
SELECT
    tenant_id, producer_id, source_topic,
    source_partition, source_offset,
    COUNT(*) AS physical_receipts,
    COUNT(DISTINCT load_run_id) AS distinct_runs
FROM raw_event_ingest
WHERE received_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND received_at <  TIMESTAMPTZ '2026-11-04 00:00:00+07'
  AND tenant_id IS NOT NULL
  AND producer_id IS NOT NULL
  AND source_topic IS NOT NULL
  AND source_partition IS NOT NULL
  AND source_offset IS NOT NULL
GROUP BY
    tenant_id, producer_id, source_topic,
    source_partition, source_offset
HAVING COUNT(*) > 1;
~~~

Truy vấn này tìm **record broker được đọc lại** theo cùng tọa độ, không tìm mọi producer retry. Producer có thể phát cùng event ID thành **hai record broker khác offset**. Với hệ thống đọc từ nhiều cluster hoặc đời topic khác nhau có thể tái sử dụng offset, phải đưa cả **cluster/stream instance ID** vào khóa tọa độ khi hợp đồng yêu cầu.

## 8. Phòng ngừa ở điểm ghi: idempotency và giao dịch

Một truy vấn profiling nhận diện trùng **sau khi dữ liệu đã được nhận**. Nó **không chặn** hai worker cùng lúc nhìn thấy “chưa có ID” rồi cả hai tạo giao dịch. Cần cơ chế phòng ngừa có ràng buộc tại điểm thực thi.

### 8.1. Raw append-only và canonical duy nhất

Raw có thể giữ tất cả lần nhận để điều tra; canonical chứa một sự kiện logic bất biến:

~~~sql
CREATE TABLE canonical_immutable_events (
    tenant_id TEXT NOT NULL,
    producer_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    canonical_payload JSONB NOT NULL,
    canonicalization_version TEXT NOT NULL,
    first_received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, producer_id, event_id)
);
~~~

**Ràng buộc chính** phải đặt theo **grain và namespace đã xác nhận**. Nếu event ID không bất biến hoặc cho phép revision, schema cần khác (ví dụ thêm `source_revision` vào khóa của bảng history). Không sao chép khóa này cho mọi loại dữ liệu.

### 8.2. Claim một sự kiện với khóa nguyên tử

Ứng dụng thử chèn bản sự kiện canonical:

~~~sql
INSERT INTO canonical_immutable_events (
    tenant_id, producer_id, event_id,
    canonical_payload, canonicalization_version, first_received_at
)
VALUES (
    'A', 'WEB', 'EVT-7001',
    '{"amount":500000,"currency":"VND"}'::jsonb,
    'v1',
    TIMESTAMPTZ '2026-11-01 09:00:00+07'
)
ON CONFLICT (tenant_id, producer_id, event_id)
DO NOTHING
RETURNING tenant_id, producer_id, event_id;
~~~

- Nếu `RETURNING` có một dòng, transaction **đã claim thành công** khóa mới (chỉ thực sự có hiệu lực sau COMMIT).
- Nếu không có dòng, có bản ghi trùng khóa; **chưa biết** đó là replay giống nhau hay payload conflict.
- Ứng dụng phải **đọc bản ghi hiện có bằng một statement tiếp theo** trong transaction phù hợp, so `canonical_payload` và `canonicalization_version`. Tại mức cô lập `READ COMMITTED`, việc đọc lại **ở statement sau** giúp nhìn thấy transaction cạnh tranh đã commit mà `ON CONFLICT DO NOTHING` vừa phải chờ.
- Không dùng `ON CONFLICT DO UPDATE SET canonical_payload=EXCLUDED.canonical_payload` cho immutable event: lệnh đó có thể **ghi đè sai số tiền** khi ID trùng.

Ví dụ truy vấn đọc sau khi phát hiện conflict:

~~~sql
SELECT
    canonical_payload, canonicalization_version
FROM canonical_immutable_events
WHERE tenant_id = 'A'
  AND producer_id = 'WEB'
  AND event_id = 'EVT-7001';
~~~

Nếu tìm thấy payload **khác**, gắn `PAYLOAD_CONFLICT` và cách ly; không bỏ qua vì có unique constraint. Nếu version chuẩn hóa khác, ưu tiên `UNVERIFIABLE_PAYLOAD` và đánh giá lại theo một phiên bản chung trước khi quyết định.

**Giới hạn cực kỳ quan trọng:** một transaction ghi được khóa idempotency không tự bảo đảm hiệu ứng ở **dịch vụ ngoài** (gọi cổng thanh toán, gửi email) xảy ra đúng một lần. Khi bước ghi khóa và external side effect không nằm trong một transaction chung, cần thiết kế **outbox/inbox, idempotent downstream API, trạng thái tác vụ bền vững hoặc quy trình hòa giải**. Không tuyên bố “exactly once” đầu-cuối chỉ vì broker có chế độ exactly-once trong một phạm vi xử lý.

### 8.3. Checkpoint và commit: tránh cả trùng lẫn mất

| Thứ tự thực thi | Nguy cơ | Kiểm soát |
| --- | --- | --- |
| Commit checkpoint **trước** khi dữ liệu downstream bền vững. | Tiến trình chết có thể tạo **mất dữ liệu** khi không đọc lại. | Chỉ xác nhận tiến độ khi dữ liệu hoặc nhiệm vụ xử lý đã được ghi bền vững theo giao thức. |
| Thực hiện side effect rồi chết **trước** checkpoint. | Message có thể được giao lại, **lặp hiệu ứng** nếu không idempotent. | Khóa idempotency bền vững ở điểm side effect, giao thức phục hồi và đối soát. |
| Retry vô hạn cho record lỗi vĩnh viễn. | Tắc queue, tăng duplicate và độ trễ. | Phân loại lỗi, giới hạn retry, dead-letter và điều tra nguồn. |
| Backfill bỏ qua watermark/idempotency store. | Nhân đôi bản ghi canonical hoặc xử lý nghiệp vụ. | Dùng cùng cơ chế khóa và kiểm tra dữ liệu như đường streaming. |

**Thiết kế tốt không phải là “không bao giờ đọc lại”**, mà là **có thể đọc lại an toàn khi cần** để phục hồi dữ liệu mà không tạo side effect lặp.

## 9. Java 17+: phân loại lần nhận và cảnh báo giới hạn in-memory

Mã minh họa dưới đây phù hợp để **học cách phân loại** event bất biến trong **một tiến trình**. Nó **không** phải kho khóa bền vững dùng cho production.

~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

enum DedupeState {
    FIRST_SEEN,
    IDENTICAL_REDELIVERY,
    PAYLOAD_CONFLICT,
    INVALID_KEY,
    UNVERIFIABLE_PAYLOAD
}

record EventKey(
        String tenantId,
        String producerId,
        String eventId) {}

record EventReceipt(
        String tenantId,
        String producerId,
        String eventId,
        String canonicalizationVersion,
        String canonicalDigest) {}

record CanonicalSignature(
        String version,
        String digest) {}

record DedupeResult(
        DedupeState state,
        EventKey key,
        String reasonCode) {}

final class OneProcessDedupeExample {
    // Chỉ bảo vệ trong một JVM; bị mất khi restart.
    private final Map<EventKey, CanonicalSignature> seen =
            new ConcurrentHashMap<>();

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    DedupeResult evaluate(EventReceipt input) {
        if (input == null
                || blank(input.tenantId())
                || blank(input.producerId())
                || blank(input.eventId())) {
            return new DedupeResult(
                    DedupeState.INVALID_KEY,
                    null,
                    "IDENTITY_INCOMPLETE");
        }

        EventKey key = new EventKey(
                input.tenantId(),
                input.producerId(),
                input.eventId());

        if (blank(input.canonicalizationVersion())
                || blank(input.canonicalDigest())) {
            return new DedupeResult(
                    DedupeState.UNVERIFIABLE_PAYLOAD,
                    key,
                    "CANONICAL_SIGNATURE_MISSING");
        }

        CanonicalSignature candidate = new CanonicalSignature(
                input.canonicalizationVersion(),
                input.canonicalDigest());

        CanonicalSignature previous = seen.putIfAbsent(key, candidate);
        if (previous == null) {
            return new DedupeResult(
                    DedupeState.FIRST_SEEN,
                    key,
                    "FIRST_RECEIPT_IN_THIS_JVM");
        }
        if (!previous.version().equals(candidate.version())) {
            return new DedupeResult(
                    DedupeState.UNVERIFIABLE_PAYLOAD,
                    key,
                    "CANONICALIZATION_VERSION_CHANGED");
        }
        if (previous.digest().equals(candidate.digest())) {
            return new DedupeResult(
                    DedupeState.IDENTICAL_REDELIVERY,
                    key,
                    "SAME_CANONICAL_SIGNATURE");
        }
        return new DedupeResult(
                DedupeState.PAYLOAD_CONFLICT,
                key,
                "SAME_EVENT_KEY_DIFFERENT_PAYLOAD");
    }
}
~~~

**Đọc kết quả có giới hạn:**

- `ConcurrentHashMap.putIfAbsent` là thao tác nguyên tử cho một khóa **trong cùng JVM**; nếu hai thread cùng đưa khóa mới, tối đa một thread thấy `FIRST_SEEN` tại đây.
- Sau **restart** hoặc khi có **nhiều instance**, map bị mất/không chia sẻ, nên hai instance đều có thể nghĩ sự kiện là lần đầu. Production cần storage/unique constraint hoặc cơ chế idempotency phân tán được thiết kế đúng.
- Kết quả so `digest` chỉ đáng tin nếu canonicalization và thuật toán digest đã được kiểm tra, payload được lưu/đối chiếu phù hợp. Một digest trùng không phải bằng chứng tuyệt đối rằng nội dung có ý nghĩa nghiệp vụ là duy nhất.
- Mã không tự `trim` hay đổi chữ hoa trong khóa; nếu namespace có chính sách chuẩn hóa ID, cần thực hiện **có version**, giữ raw và đo ảnh hưởng đến xung đột.
- Nếu cùng `entity_id` nhưng source revision khác là cập nhật hợp lệ, phải dùng **mô hình khóa và xử lý khác** chứ không ép mã immutable-event này.
- Khi **không truy cập được kho idempotency thật**, tầng tích hợp phải trả `CHECK_ERROR` và bảo vệ side effect; **không dùng map dự phòng vô hình** rồi cho dữ liệu đi tiếp như thể đã chống trùng toàn cục.

### 9.1. Bộ ca kiểm thử Java

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Chưa có khóa `(A, WEB, E-1)`, version v1, digest H1. | `FIRST_SEEN`. |
| T02 | Gửi lại `(A, WEB, E-1)`, v1, H1. | `IDENTICAL_REDELIVERY`. |
| T03 | Cùng khóa, v1, digest H2. | `PAYLOAD_CONFLICT`. |
| T04 | Cùng event ID E-1 nhưng producer POS. | `FIRST_SEEN` nếu namespace theo producer. |
| T05 | Cùng event ID E-1 nhưng tenant B. | `FIRST_SEEN` vì tenant khác. |
| T06 | Thiếu tenant hoặc producer hoặc event ID. | `INVALID_KEY`. |
| T07 | Có khóa nhưng thiếu digest hoặc version. | `UNVERIFIABLE_PAYLOAD`. |
| T08 | Cùng khóa và digest nhưng normalization version v2. | `UNVERIFIABLE_PAYLOAD`, cần đánh giá lại. |
| T09 | Hai thread cùng claim event mới trong một JVM. | Chỉ một `FIRST_SEEN`. |
| T10 | Restart JVM rồi nhận lại sự kiện cũ. | Map không nhớ; cần kho bền vững. |
| T11 | Hai worker ở hai JVM khác nhau. | Cả hai có thể thấy FIRST_SEEN; không được dùng map này bảo vệ sản xuất. |
| T12 | Cùng đơn nhưng event ID mới cho `REFUNDED`. | Event mới hợp lệ nếu hợp đồng ghi nhận một sự kiện nghiệp vụ mới. |

## 10. Các chỉ số phải đo đúng đơn vị và nguồn gốc trùng

Đặt \(K\) là tập khóa sự kiện logic **hợp lệ và có thể định danh** trong một cửa sổ quan sát. Với \(c_k\) là số lần nhận có khóa \(k\):

\[
\begin{aligned}
\text{LogicalKeyCount} &= |K|,\\
\text{PhysicalReceiptsWithKey} &= \sum_{k\in K} c_k,\\
\text{ExtraReceipts} &= \sum_{k\in K}(c_k-1),\\
\text{RepeatedKeyGroups} &= |\{k\in K:c_k>1\}|.
\end{aligned}
\]

Hai cách đo tỷ lệ khác nhau:

\[
\operatorname{ExtraReceiptPct}
=\frac{\text{ExtraReceipts}}
{\text{PhysicalReceiptsWithKey}}\times100\%,
\]

\[
\operatorname{RepeatedKeyGroupPct}
=\frac{\text{RepeatedKeyGroups}}
{\text{LogicalKeyCount}}\times100\%.
\]

Nếu mẫu số bằng 0, tỷ lệ **không xác định**, không tự báo 0% hay 100%.

### 10.1. Bảng chỉ số đề xuất

| Chỉ số | Tử số / mẫu số | Câu hỏi trả lời |
| --- | --- | --- |
| `invalid_key_receipt_pct` | Lần nhận thiếu khóa / tổng lần nhận. | Có bao nhiêu raw row chưa đủ danh tính để kiểm tra trùng? |
| `extra_receipt_pct` | Lần nhận dư / lần nhận có khóa. | Bao nhiêu phần lưu lượng raw là bản nhận thêm trong scope? |
| `repeated_key_group_pct` | Khóa logic có nhiều lần nhận / tổng khóa logic. | Bao nhiêu event ID được nhận nhiều lần? |
| `identical_replay_groups` | Số nhóm có nhiều lần nhận, nội dung khớp và đã xác minh. | Có bao nhiêu nhóm có thể là replay vô hại ở raw? |
| `conflicting_key_pct` | Nhóm cùng khóa có payload khác / nhóm khóa có thể so theo hợp đồng. | Tỷ lệ event identity xung đột là bao nhiêu? |
| `cross_run_repeated_keys` | Số khóa xuất hiện ở nhiều `load_run_id`. | Có trùng xuyên lần nạp hay không? |
| `overlapping_run_pairs` | Số cặp run có cửa sổ nguồn giao nhau. | Lịch nạp có nguy cơ chồng lấn không? |
| `duplicate_business_effects` | Số side effect được xác nhận thực hiện sai nhiều lần. | Retry/backfill đã gây ảnh hưởng thực tế chưa? |
| `backfill_reconciliation_coverage` | Số ID nguồn kỳ vọng đã hiện diện / số ID nguồn kỳ vọng. | Sau nạp bù có **đủ dữ liệu** không, ngoài việc đã chống trùng? |
| `check_error_count` | Số lần không chạy được kiểm tra/không truy cập kho dedupe. | Có đang công bố dữ liệu chưa được kiểm chứng không? |

### 10.2. Vì sao một tỷ lệ tổng thấp có thể che lỗi?

Giả sử một luồng có 100.000 message và chỉ 20 nhóm `PAYLOAD_CONFLICT`. Con số **0,02%** có vẻ nhỏ, nhưng nếu toàn bộ 20 nhóm thuộc **một nguồn thanh toán nhỏ với 200 sự kiện**, tỷ lệ của riêng nguồn đó là **10%**. Và nếu một conflict đã làm **thu tiền hai lần**, mức độ nghiêm trọng phải được xét theo tác động chứ không chỉ theo tỷ lệ.

Dashboard nên phân tách theo **tenant, producer_id, event_type, schema_version, load_run_id, load_kind, ngày nhận, ngày phát sinh, source partition**; luôn hiển thị **số lượng và mẫu số**. Cùng lúc cần giám sát **NO_DATA** và manifest/sequence để không có tình huống “0 lần trùng” chỉ vì nguồn ngừng gửi.

## 11. Quy trình điều tra và xử lý khi phát hiện trùng

### 11.1. Luồng quyết định

~~~mermaid
flowchart TD
    A[Nhận sự kiện, lưu raw + provenance] --> B{Có đủ khóa nghiệp vụ?}
    B -->|Không| C[INVALID_KEY: kiểm tra đầy đủ/hợp lệ]
    B -->|Có| D[Tra kho ID đã xử lý bền vững]
    D --> E{Khóa đã tồn tại?}
    E -->|Không| F[Claim khóa nguyên tử và xử lý theo hợp đồng]
    E -->|Có| G[So payload canonical + version]
    G -->|Giống, immutable event| H[IDENTICAL_REDELIVERY: không tạo side effect mới]
    G -->|Khác hoặc chưa xác minh| I[PAYLOAD_CONFLICT / UNVERIFIABLE: cách ly]
    F --> J[Đối soát kết quả nghiệp vụ và checkpoint]
    H --> J
    I --> K[Kiểm tra producer, replay, backfill, mapping]
    C --> K
    K --> L[Sửa nguồn/cấu hình, replay idempotent]
    L --> J
    J --> M[Giám sát coverage, duplicate và độ trễ]
~~~

**Trường hợp kho dedupe lỗi** cần một nhánh `CHECK_ERROR` riêng ngoài sơ đồ rút gọn. Trong hệ thống rủi ro cao, không được tự gán `FIRST_SEEN` nếu không xác minh được khóa đã tồn tại hay chưa.

### 11.2. Bảy bước xử lý có bằng chứng

1. **Khoanh vùng:** xác định tenant/producer, sự kiện, thời gian, các run `STREAM/REPLAY/BACKFILL` liên quan và phạm vi downstream.
2. **Bảo toàn mọi lần nhận:** raw payload hoặc tham chiếu an toàn, ingest ID, topic/partition/offset, event ID, run ID, received time, canonicalization version, trạng thái xử lý.
3. **Xác minh danh tính:** ID có bất biến không, namespace đúng không, có revision hợp lệ không, có dữ liệu thiếu khóa không?
4. **Phân loại:** cùng khóa cùng nội dung, cùng khóa khác nội dung, thiếu thông tin để so, hoặc hai sự kiện mới khác ID nhưng trùng hiệu ứng nghiệp vụ.
5. **Đối soát side effect:** ledger, đơn hàng, inventory, điểm thưởng, email, webhook — kiểm tra có tác động **sai số lần** hay không, không chỉ nhìn bảng raw.
6. **Khắc phục đúng nguyên nhân:** ACK/checkpoint, producer retry, cửa sổ batch, mapping, idempotency store hoặc transaction; **không chỉ xóa dòng trùng**.
7. **Phục hồi và xác minh:** replay/backfill bằng cùng cơ chế idempotency, so khóa và manifest nguồn, đo đủ/sai/trễ và lưu quyết định đóng sự cố.

### 11.3. Chính sách ứng xử theo tác động

| Kết quả | Khuyến nghị điều khiển |
| --- | --- |
| Replay giống hệt, chưa có hiệu ứng lặp | Ghi log/metric; không tạo nghiệp vụ mới, tối ưu retry nếu quá nhiều. |
| Cùng khóa nhưng số tiền/currency khác | Cách ly, cảnh báo rủi ro cao; đối soát chứng từ và chủ sở hữu nguồn. |
| Trùng khóa trong bảng canonical | Chặn ghi mới bằng unique constraint, điều tra dữ liệu lịch sử; không tự chọn dòng “mới nhất”. |
| Hai event ID khác nhau nhưng nghi cùng giao dịch | Điều tra **business idempotency key**/order/payment ID; không gộp vì amount giống nhau. |
| Thiếu khóa | Chuyển kiểm tra completeness/validity; giữ raw để có thể sửa và nạp lại. |
| Backfill đang đọc cửa sổ chồng lấn | Cho phép nếu idempotency bảo đảm và có đối soát; theo dõi kết quả qua từng run. |
| CHECK_ERROR do kho khóa không sẵn sàng | Tạm giữ, retry có giới hạn và bảo vệ điểm ghi rủi ro cao; không mặc định PASS. |

### 11.4. Không tùy tiện dọn sạch dữ liệu gốc

Việc xóa một dòng raw retry làm mất dữ liệu phân tích nguyên nhân broker và thời gian giao lại. Trong nhiều hệ thống, raw là nguồn **audit và replay**. Một quy trình đúng thường:

- **Giữ raw append-only** theo thời hạn lưu trữ được phê duyệt.
- Xây **canonical view/table** một bản đại diện cho mỗi event logic hợp lệ.
- Lưu **tổng số lần nhận lại**, bằng chứng xung đột và reference đến bản gốc.
- Duy trì **idempotency ở điểm sinh side effect**, không dựa vào việc upstream tự loại trùng.
- Khi thực sự phải xóa/gộp dữ liệu nghiệp vụ, có phê duyệt và kế hoạch khôi phục, không chạy `DELETE WHERE ...` tùy ý.

## 12. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Thấy `COUNT(*) > 1` là kết luận có nhiều giao dịch thật. | Gắn lỗi nghiệp vụ cho retry hợp lệ. | Chốt grain, business key, payload và side effect. |
| Chỉ kiểm tra trùng **trong một batch**. | Bỏ trùng xuyên run/ngày/partition. | Kho ID bền vững theo vòng đời; truy vấn xuyên kỳ. |
| Dedupe chỉ theo `ingest_id`. | Retry có ingest ID khác vẫn xử lý lặp. | Dùng khóa sự kiện logic đúng namespace. |
| Dedupe theo `entity_id` bỏ qua revision. | Làm mất thay đổi hợp lệ ở CDC. | Khóa theo revision/change identity khi cần. |
| Dedupe theo `event_id` toàn cục dù mỗi producer tự cấp ID. | Gộp nhầm event khác producer. | Khóa hợp thành theo hợp đồng cấp ID. |
| So cửa sổ run giao nhau rồi coi số giờ giao là số sự kiện trùng. | Không tính được duplicate count. | Đối chiếu thực tế theo khóa sự kiện trong các run. |
| Hai khoảng batch dùng cả hai đầu **bao gồm**. | Sự kiện ở biên được đọc lặp. | Quy ước [start, end) và unit test biên. |
| `SELECT DISTINCT *` rồi gọi dữ liệu đã sạch. | Che replay hoặc bỏ dấu vết nguồn; conflict còn nguyên. | Raw giữ nguyên, canonical có chính sách. |
| `ROW_NUMBER()=1` để lấy một payload của khóa xung đột. | Chọn bừa một giá trị sai, có thể mất tiền. | So version/nguồn, cách ly conflict. |
| `COUNT(DISTINCT event_id)` nhưng không đếm khóa NULL. | Báo tỷ lệ đẹp do mất dữ liệu không định danh. | Báo INVALID_KEY riêng. |
| `ON CONFLICT DO NOTHING` mà không so payload. | Che cùng event ID nhưng nội dung khác. | Phân loại replay và conflict khi conflict. |
| Chỉ dùng map trong một tiến trình để bảo vệ giao dịch. | Restart/nhiều worker vẫn tạo side effect trùng. | Ràng buộc/tác vụ bền vững, transaction/outbox. |
| Commit checkpoint trước khi ghi bền vững. | Có thể **mất dữ liệu** sau restart. | Giao thức commit và recovery đã kiểm chứng. |
| Không version hóa canonicalization. | Cùng nội dung bị nhận nhầm khác, hoặc nội dung khác bị gộp sai. | Bảo toàn raw, versioned payload và test hồi quy. |
| Tăng thời hạn lưu khóa quá ngắn so với retry/backfill. | Event cũ được xử lý lại như mới. | Retention theo vòng đời replay và hậu quả nghiệp vụ. |
| Báo 0% trùng khi nguồn ngừng gửi. | Không phát hiện lỗi completeness/timeliness. | Giám sát manifest, NO_DATA và kỳ vọng nguồn. |

## 13. Bài tập thực hành

### Tình huống 1: ba run chồng lấn

Một producer có ID sự kiện ổn định theo sequence, phát đúng một immutable event cho mỗi số nguyên trong phạm vi 500–799. Hệ thống chạy:

| Run | Loại nạp | Khoảng sequence nửa mở | Số lần nhận |
| --- | --- | --- | ---: |
| A | STREAM | `[500, 700)` | 200 |
| B | REPLAY | `[650, 800)` | 150 |
| C | BACKFILL | `[700, 750)` | 50 |

Giả định không có event rỗng khóa, không có dòng phát lại khác và cùng một sequence luôn đại diện cùng khóa event logic. Trong **100 nhóm khóa được nhận hai lần**, sau khi so payload đúng version phát hiện **90 nhóm giống nhau** và **10 nhóm cùng khóa nhưng khác payload**.

**Câu hỏi:**

1. A giao với B ở bao nhiêu ID? B giao với C ở bao nhiêu ID? A giao với C không?
2. Tổng lần nhận vật lý, số sự kiện logic phân biệt và số lần nhận dư?
3. Tỷ lệ `extra_receipt_pct` và `repeated_key_group_pct`?
4. Tỷ lệ nhóm `PAYLOAD_CONFLICT` trên số khóa logic đã định danh là bao nhiêu? Có bao nhiêu nhóm không conflict?
5. Nếu run B và C được chạy ở **hai ngày nhận khác nhau**, truy vấn chỉ quét từng ngày có bảo đảm phát hiện trùng toàn bộ không?
6. Vì sao không được xóa ngay 10 nhóm conflict rồi gọi pipeline “đã không còn duplicate”?
7. Nếu source phát thêm revision hợp lệ cho cùng entity nhưng khác event ID, có thể xóa revision mới theo entity ID không?

### Tình huống 2: retry và side effect

Một webhook thanh toán gửi cùng `event_id = PAY-E17` đến consumer:

~~~text
09:00:00  offset 100   amount=500000 VND   ingest_id=R1
09:00:02  offset 100   amount=500000 VND   ingest_id=R2
09:15:00  offset 250   amount=500000 VND   ingest_id=R3
09:20:00  offset 251   amount=700000 VND   ingest_id=R4
~~~

Giả sử namespace và event ID được xác nhận là **bất biến**, payload chuẩn hóa cùng version. Một tác vụ ghi ledger đã xử lý thành công ở R1 nhưng checkpoint bị gián đoạn.

**Câu hỏi:**

1. R2 cho thấy loại nhận lặp nào? R3 cho biết điều gì khác?
2. R4 cần phân loại như thế nào và tại sao không dùng `last arrival wins`?
3. Cần kiểm tra thêm bằng chứng nào để bảo đảm không có **hai khoản ghi ledger**?
4. Nêu hạn chế của `ConcurrentHashMap.putIfAbsent` khi có hai instance và khi restart.
5. Nếu đã commit offset 251 nhưng tác vụ ghi ledger chưa bền vững, có rủi ro gì?
6. Đề xuất hai chỉ số theo nguồn để phát hiện sớm bất thường ở producer/consumer.

### Gợi ý đáp án

**Tình huống 1**

1. `A∩B = [650,700)` có **50 ID**; `B∩C = [700,750)` có **50 ID**; `A∩C` rỗng vì A kết thúc tại 700 và C bắt đầu tại 700.
2. Có \(200+150+50=\mathbf{400}\) lần nhận vật lý, **300** khóa logic (500–799) và \(400-300=\mathbf{100}\) lần nhận dư.
3. `extra_receipt_pct` = \(100/400=\mathbf{25\%}\); `repeated_key_group_pct` = \(100/300\approx\mathbf{33{,}33\%}\). Hai tỷ lệ khác nhau vì mẫu số khác grain.
4. `PAYLOAD_CONFLICT` = \(10/300\approx\mathbf{3{,}33\%}\). Có **290 nhóm không conflict**: 200 nhóm chỉ nhận một lần và 90 nhóm replay giống nhau. **Không được gọi 290 nhóm này là 290 giao dịch thanh toán đúng về mọi chiều chất lượng**.
5. **Không.** Cần đo xuyên run/partition/thời gian hoặc tra kho idempotency bền vững phù hợp với vòng đời sự kiện.
6. Mất bằng chứng cùng một event ID nhưng hai payload; phải xác minh producer, mapping và side effect, cách ly trước khi lựa chọn cách sửa.
7. **Không.** Revision mới/event mới có thể là thay đổi hợp lệ. Chọn đúng grain **event/change**, không dedupe theo entity ID đơn thuần.

**Tình huống 2**

1. R2 là cùng tọa độ broker (`offset 100`) được nhận lại, phù hợp **redelivery/replay của cùng record**. R3 giữ event ID nhưng offset khác (`250`), phù hợp **producer gửi lại hoặc nguồn đọc từ record mới**; chỉ từ offset chưa biết nguyên nhân chắc chắn.
2. R4 là **PAYLOAD_CONFLICT** vì cùng immutable event key nhưng amount khác, không thể chọn R4 chỉ vì đến sau. Cần đối soát chứng từ có thẩm quyền.
3. Đối soát `payment_id`/idempotency key tại ledger, số journal entries, transaction IDs và audit outbox/inbox. Một dòng canonical không tự bảo đảm chỉ một side effect.
4. Map không chia sẻ giữa hai JVM và mất sau restart; muốn bảo vệ toàn hệ thống phải có cơ chế bền vững và atomic claim.
5. **Rủi ro mất xử lý**: checkpoint đánh dấu đã đọc nhưng side effect chưa được commit; restart có thể không xử lý lại sự kiện.
6. Ví dụ `cross_run_repeated_keys` và `PAYLOAD_CONFLICT` theo producer; đồng thời theo dõi `extra_receipt_pct`, invalid-key count, consumer retry, checkpoint lag và duplicate business effects.

## Ghi nhớ

- **Gửi lại**, **đọc lại** và **nạp dữ liệu chồng lấn** có thể tạo nhiều **lần nhận vật lý** của một sự kiện logic; điều đó **không tự động** là nhiều giao dịch nghiệp vụ.
- **Khoảng batch giao nhau là tín hiệu nguy cơ, không phải số bản ghi trùng**. Muốn xác nhận phải so **business/event key trong namespace và version** đúng.
- Cần phân biệt **IDENTICAL_REDELIVERY**, **PAYLOAD_CONFLICT**, **INVALID_KEY**, **UNVERIFIABLE_PAYLOAD** và **VERSIONED_CHANGE**; không cho `DISTINCT` hoặc `last arrival wins` che dữ liệu mâu thuẫn.
- SQL hỗ trợ profiling theo khóa và run; **UNIQUE constraint, durable idempotency store và transaction** bảo vệ điểm ghi. Map Java trong một JVM chỉ để minh họa cách phân loại, không đủ cho xử lý phân tán.
- Báo **số lần nhận dư, nhóm khóa lặp, nhóm conflict, trùng xuyên run, dữ liệu thiếu khóa và side effect bị lặp** theo đúng mẫu số; luôn quan sát completeness và timeliness song song.
- Trong `DATA_QUALITY`, quy trình đáng tin cậy cần **bảo toàn raw, đối soát nguồn, chống side effect lặp, nạp bù idempotent và giám sát đến khi dữ liệu đủ, đúng và kịp điểm sử dụng**.
