# Phân loại lỗi dữ liệu, lỗi chương trình và lỗi hạ tầng

> **Chương:** Lỗi và khôi phục  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một pipeline đọc sự kiện thanh toán từ broker, parse JSON, chuẩn hóa mã vùng, join bảng tỷ giá, nhóm theo cửa sổ 5 phút và cập nhật doanh thu. Trong cùng một phút, hệ thống gặp ba hiện tượng:

- Event thứ nhất có `amount="một trăm"`, vi phạm hợp đồng định dạng số.
- Event thứ hai làm một nhánh xử lý truy cập phần tử ngoài giới hạn của mảng vì lập trình viên chưa kiểm tra kích thước.
- Event thứ ba hợp lệ nhưng truy vấn kho dữ liệu tham chiếu bị timeout do mạng hoặc dịch vụ đang quá tải.

Nếu coi tất cả chỉ là `Exception` rồi “retry ba lần”, event sai định dạng sẽ tiếp tục sai, lỗi lập trình có thể tạo vòng lặp lỗi trên toàn partition, còn lỗi mạng lại có thể hết sau khi dịch vụ phục hồi. Nếu coi tất cả là “dữ liệu xấu” rồi bỏ qua, doanh thu có thể thiếu và những sự cố nghiêm trọng bị che giấu.

**Phân loại lỗi là quyết định về nguyên nhân, phạm vi ảnh hưởng và chính sách khôi phục — không đơn thuần dựa trên tên lớp ngoại lệ.** Cần phân biệt rõ:

1. **Lỗi dữ liệu** (*data error*): một bản ghi hoặc tập dữ liệu không thỏa hợp đồng đầu vào/nghiệp vụ trong điều kiện hệ thống xử lý đúng.
2. **Lỗi chương trình** (*programming error/defect*): code, thuật toán hoặc bất biến xử lý có lỗi; dữ liệu có thể hoàn toàn hợp lệ nhưng kết quả hoặc luồng thực thi sai.
3. **Lỗi hạ tầng** (*infrastructure/operational failure*): một phụ thuộc hay tài nguyên cần thiết không đáp ứng đúng lúc hoặc đúng hợp đồng — mạng, broker, cơ sở dữ liệu, đĩa, quyền truy cập, quota, cấu hình triển khai.
4. **Không xác định/chưa đủ bằng chứng**: triệu chứng có thể thuộc nhiều nhóm; phải giữ trạng thái an toàn và điều tra, không tự ép vào một loại thuận tiện.

Ngoài ra, một bản ghi bị **từ chối theo quy tắc hợp lệ** (ví dụ chỉ thống kê `PAID` và bỏ `CANCELLED`) thường là **quyết định nghiệp vụ**, không phải lỗi. Không gọi việc filter đúng chính sách là “data corruption”.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt lỗi dữ liệu, lỗi chương trình, lỗi hạ tầng và quyết định từ chối hợp lệ, dựa trên bằng chứng ở từng công đoạn.
2. Xác định lỗi có tính **ổn định theo input** (*deterministic*), tạm thời (*transient*), dài hạn (*persistent*), có thể retry, cần quarantine hay buộc dừng toàn job.
3. Thiết kế chính sách `REJECTED`, `FAILED_DATA`, `RETRY_PENDING`, `FAILED_JOB` và `COMMIT_UNKNOWN` mà không bỏ qua đầu vào không hợp lệ hoặc che giấu sự cố.
4. Sử dụng Java 17 để mô phỏng phân loại record, bắt lỗi đúng ranh giới, retry giới hạn cho sự cố hạ tầng và dừng khi gặp lỗi bất biến chương trình.
5. Hiểu vì sao `NumberFormatException` có thể là lỗi dữ liệu ở boundary parser nhưng `IllegalStateException` có thể là dấu hiệu bug nội bộ; tên exception một mình không kết luận được nguyên nhân.
6. Phối hợp retry, idempotency, durable quarantine, checkpoint, backpressure, snapshot state và source offset để không mất hoặc nhân dữ liệu.
7. Phân biệt khôi phục batch, streaming và phân tán; xử lý lỗi trước/sau commit, rebalance, worker timeout, late data và rule/version.
8. Thiết kế reason code, metric, log, trace và kiểm thử lỗi có chủ đích để giải trình quyết định khôi phục.

## 2. Đặt lỗi trong đúng giai đoạn của pipeline

Một pipeline điển hình:

```mermaid
flowchart TD
    S["Source: file / broker / API"] --> P["Parse & validate schema"]
    P --> N["Normalize / canonicalize"]
    N --> V["Validate business contracts"]
    V --> D["Dedup / resolve revision"]
    D --> J["Enrich / join reference"]
    J --> G["Group / aggregate / window"]
    G --> O["Sink: stage / commit / publish"]
    O --> A["Checkpoint / acknowledge source"]

    P --> E["Data errors / quarantine"]
    N --> E
    V --> E
    D --> C["Conflict resolution policy"]
    J --> I["Infra outage? Reference data error? Code bug?"]
    G --> B["State invariant / implementation defect"]
    O --> T["Transient / persistent / commit unknown"]
```

**Cùng một triệu chứng ở các giai đoạn khác nhau có thể cần chính sách khác nhau.** Không parse được `amount` ngay khi đọc raw CSV có thể là lỗi dữ liệu. Không parse được một số do **chính chương trình vừa serialize** từ object đã validate có thể báo hiệu bug hoặc sự không tương thích giữa các phiên bản code. Một thao tác join không tìm thấy mã sản phẩm có thể là lỗi dữ liệu/tham chiếu hoặc đơn hàng hợp lệ chờ bảng tham chiếu đến muộn — phải biết hợp đồng join trước khi kết luận.

### Ma trận nhận diện nhanh

| Dấu hiệu | Khả năng nguyên nhân | Phản ứng ban đầu hợp lý |
| --- | --- | --- |
| Chỉ một dòng có JSON không hợp lệ; dòng khác chạy bình thường | Lỗi dữ liệu | Ghi reason, quarantine/repair theo policy |
| Một bản có currency không hỗ trợ | Data contract hoặc chính sách business rejection | Xác minh rule; không retry mù |
| `NullPointerException` trong hàm nội bộ với đầu vào đã được chuẩn hóa | Bug hoặc vi phạm tiền điều kiện giữa các stage | Dừng phạm vi ảnh hưởng, lưu bằng chứng, sửa code |
| Truy vấn DB timeout nhưng retry có thể thành công | Lỗi hạ tầng tạm thời | Retry có giới hạn/backoff, idempotency |
| DB báo hết quyền `permission denied` | Hạ tầng/cấu hình, thường dai dẳng | Dừng/fail rõ ràng, khôi phục quyền; không retry nóng |
| Disk spool đầy | Tài nguyên/khả năng chứa | Backpressure, giới hạn nhận mới, cảnh báo |
| Cùng event ID nhưng amount khác nhau | Xung đột dữ liệu/revision | Resolver hoặc quarantine theo identity/version |
| Commit RPC timeout sau khi server có thể đã ghi | Kết quả commit chưa xác định | `COMMIT_UNKNOWN`, reconcile hoặc retry idempotent |
| Một worker tạo aggregate có tổng âm vô lý dù input đúng | Bug, dữ liệu sửa đổi hoặc lỗi state | Kiểm tra lineage, invariant, version và replay |
| Một partition không có event mới | Chưa chắc là lỗi | Phân biệt idle, nguồn rỗng, backpressure và mất kết nối |

**Không dùng một bảng tra `Exception.getClass()` để tự động quyết định mọi trường hợp.** Nguyên nhân cần được xác minh bằng phase, contract, source metadata, error code của phụ thuộc, lần retry, trạng thái commit và phạm vi ảnh hưởng.

## 3. Lỗi dữ liệu: bản ghi không thỏa hợp đồng

**Lỗi dữ liệu** xảy ra khi dữ liệu nhận vào không đáp ứng yêu cầu đã công bố, dù code parse/validate hoạt động đúng.

Các loại phổ biến:

| Nhóm | Ví dụ | Reason code gợi ý |
| --- | --- | --- |
| Cú pháp/encoding | JSON thiếu dấu đóng, UTF-8 sai | `MALFORMED_JSON`, `BAD_ENCODING` |
| Kiểu và định dạng | `amount="abc"`, ngày không parse được | `BAD_AMOUNT`, `BAD_TIMESTAMP` |
| Trường bắt buộc | Thiếu `eventId`, `region` | `MISSING_FIELD` |
| Miền giá trị | Amount âm khi hợp đồng chỉ cho số không âm | `OUT_OF_RANGE` |
| Chuẩn hóa/khóa | Key rỗng sau strip, mã vùng không hợp lệ | `BAD_KEY`, `UNKNOWN_REGION` |
| Tham chiếu | Product ID không tìm thấy trong snapshot đã chọn | `REFERENCE_NOT_FOUND` |
| Xung đột danh tính | Cùng `eventId+revision` nhưng payload khác | `CONFLICTING_EVENT` |
| Quan hệ dữ liệu | Một bản được kỳ vọng join 1–1 nhưng lại ghép 5 dòng | `CARDINALITY_CONFLICT` |
| Thời gian | Event time không hợp lệ, hoặc quá giới hạn policy | `BAD_EVENT_TIME`, `TOO_LATE` |

### Xử lý lỗi dữ liệu theo phạm vi

Một dòng sai không nhất thiết buộc toàn batch dừng. Nếu hợp đồng cho phép loại và báo cáo, có thể xử lý như sau:

1. Xác định **logical source position** và event ID nếu có.
2. Ghi raw input hoặc tham chiếu tới raw input một cách an toàn, kèm schema/rule version.
3. Tạo reason code cố định, không chỉ lưu `Exception.toString()`.
4. Ghi bền quyết định lỗi vào **quarantine/DLQ/decision ledger** nếu hợp đồng yêu cầu.
5. Chỉ sau khi quyết định đủ điều kiện commit mới xác nhận tiến độ nguồn.
6. Cho phép sửa và tái xử lý theo quy trình có version, không tự cộng chồng dữ liệu cũ.

Không tự đặt default `amount=0` cho mọi bản không parse được chỉ để cho pipeline “chạy qua”: như vậy là **suy đoán dữ liệu** và có thể che giấu giá trị tiền thực sự.

### Phân biệt dữ liệu sai với một business rejection hợp lệ

Giả sử báo cáo chỉ tính giao dịch `PAID`. Một record `CANCELLED` hợp lệ về schema có thể có kết quả:

```text
disposition = REJECTED
reason      = NOT_PAID
source      = partition-0/offset-18
```

Đây không phải `FAILED_DATA`. Ngược lại, `status="??? "` ngoài danh sách trạng thái cho phép có thể là `FAILED_DATA/BAD_STATUS`. Chính sách phải nói rõ **kiểm tra tính hợp lệ của schema trước hay sau filter** và không cho cùng record rơi vào hai nhóm terminal một cách ngẫu nhiên.

### Khi nào một lỗi tham chiếu không nên bị quarantine ngay?

Một order có `productId=X` nhưng bảng tham chiếu hiện tại chưa nhận phiên bản X. Có ít nhất ba khả năng:

- Order sai/mã không tồn tại theo catalog hợp lệ → lỗi dữ liệu.
- Catalog đến muộn, order có thể được enrich sau khi reference cập nhật → chờ/retry có thời hạn theo event-time/version.
- Lookup service đang timeout → lỗi hạ tầng, không phải `REFERENCE_NOT_FOUND`.

Nếu code bắt mọi exception ở lookup rồi trả `Optional.empty()`, nó có thể biến lỗi mạng thành “product không tồn tại”, làm mất enrichment hợp lệ.

## 4. Lỗi chương trình: bất biến và logic bị vi phạm

**Lỗi chương trình** bao gồm thuật toán sai, dùng sai API, sai đồng bộ, sai tính toán và giả định không đúng trong code. Dữ liệu đầu vào có thể hoàn toàn hợp lệ.

Ví dụ:

- `ArrayIndexOutOfBoundsException` vì truy cập phần tử `list.get(1)` khi code đã biết list chỉ có một phần tử.
- Dùng `parallelStream().forEach` ghi vào `ArrayList` chia sẻ, gây race và mất dữ liệu.
- Cộng cả phiên bản cũ và phiên bản mới của một event, làm doanh thu nhân đôi.
- Dùng `double` cho phép tính cần decimal exact, làm tròn ở sai công đoạn.
- Đổi event time thành processing time sau khi restart, đưa record vào sai cửa sổ.
- Dùng `Map.of` hoặc `HashMap` rồi dựa vào thứ tự duyệt không được bảo đảm.
- Commit offset lớn nhất đã thấy trong khi còn task ở offset nhỏ hơn chưa hoàn thành.
- `NullPointerException` do code không xử lý một trạng thái mà contract nội bộ cho phép.
- Hai thread cập nhật một accumulator mutable không đồng bộ.

**Có lỗi bug chỉ gây sai kết quả nhưng không ném exception.** Vì vậy cần invariant, đối soát count/amount, checksum, replay oracle và test cạnh ngoài; không thể dựa vào “không thấy stack trace” làm bằng chứng đúng.

### Không tự động quarantine input khi gặp bug

Một bug có thể ảnh hưởng nhiều record, nhiều key hoặc toàn bộ phiên bản code. Nếu biến mọi `RuntimeException` thành `FAILED_DATA` rồi ack, bạn có thể âm thầm bỏ tất cả đơn hàng gặp một nhánh chương trình sai.

Chính sách an toàn hơn thường là:

1. **Dừng phạm vi ảnh hưởng** (record worker, partition, stage hoặc job) tùy kiến trúc và tính độc lập.
2. Giữ source position/checkpoint chưa vượt quá những tác động chưa bền.
3. Ghi lỗi với `codeVersion`, rule/reference version, input fingerprint, trace.
4. Điều tra và sửa code/rollback phiên bản.
5. Replay từ nguồn/snapshot đã chốt bằng code đã sửa, với idempotent sink.
6. Đối chiếu output trước và sau sửa; nếu bản sai đã công bố thì dùng correction/backfill phù hợp.

Với tính toán tài chính, một invariant sai thường cần fail-fast hơn là xuất kết quả “tạm chấp nhận”.

### Exception là dấu hiệu, không phải phán quyết

`NumberFormatException` thường phản ánh dữ liệu không đúng định dạng **khi ở boundary parse**. Nhưng nếu xuất phát từ một chuỗi số do chính code vừa tạo và hợp đồng bảo đảm parse được, nó có thể phản ánh bug. `IllegalArgumentException` cũng có thể là lỗi input ở public API, hoặc bug khi code nội bộ truyền tham số sai.

Muốn phân loại chính xác, phải đặt **lớp chuyển đổi** có chủ ý: tại entrypoint, validate dữ liệu rồi trả một `DataProblem` có reason; trong lõi xử lý, giữ lỗi invariant như một bug để kích hoạt dừng/điều tra. Đừng viết `catch (Exception e) { return badRecord; }` bao quanh toàn pipeline.

## 5. Lỗi hạ tầng: phụ thuộc và tài nguyên không đáp ứng

Hạ tầng gồm broker, DB, object store, mạng, DNS, disk, scheduler, credential, bộ nhớ, quota, API phụ thuộc và các thành phần vận hành khác.

Cần tách **tạm thời** với **dai dẳng/không thể tự khôi phục**:

| Tình huống | Tính chất thường gặp | Chính sách |
| --- | --- | --- |
| Connection reset, broker leader chuyển đổi | Có thể tạm thời | Retry có giới hạn, backoff, quan sát |
| HTTP 429 có `Retry-After` hợp lệ | Tạm thời nhưng cần điều tiết tải | Respect retry-after/rate limit |
| DB timeout | Không rõ transaction đã commit chưa | Phân biệt read timeout với write commit unknown |
| DNS timeout | Có thể tạm thời | Retry vừa phải, cảnh báo sau ngưỡng |
| Disk 100% | Không tự hết nếu không có cleanup/mở rộng | Dừng nhận hoặc spill an toàn; xử lý quota |
| Credential hết hạn | Cần refresh hoặc can thiệp | Không retry nóng mãi nếu không thể làm mới |
| Permission denied | Thường persistent/config | Fail rõ, sửa quyền/cấu hình |
| Storage object không tồn tại | Có thể sai path/schema/version hoặc dữ liệu chưa publish | Xác minh contract trước khi gọi là data error |
| OOM kill | Thiếu tài nguyên, có thể do bug memory leak hoặc tải | Phân tích heap, giới hạn queue/state, không chỉ restart |
| Cluster node chết | Hạ tầng | Reassignment/checkpoint/fencing, replay |
| Commit response mất | Kết quả chưa chắc chắn | Tra trạng thái operation/commit ID; retry idempotent |

### Không phải lỗi hạ tầng nào cũng retry được

Một `403 Forbidden` do policy không cho phép, schema database thiếu cột bắt buộc hoặc disk quota cố định bị lấp đầy không thể chữa chỉ bằng sleep. Nếu retry không giới hạn, hệ thống có thể:

- Gây retry storm và làm phụ thuộc quá tải hơn.
- Giữ partition/window state quá lâu.
- Làm backlog và bộ nhớ tăng vô hạn.
- Phát nhiều request viết trùng với commit status chưa biết.
- Gây mất khả năng checkpoint khi source retention hết hạn.

**Retry được hay không là đặc tính của hành động và mã lỗi cụ thể**, không phải nhãn “infrastructure” chung.

## 6. Bốn câu hỏi trước khi chọn hướng xử lý

Khi gặp một sự cố, hãy thu thập bằng chứng để trả lời:

1. **Điều gì đã thất bại?** Parse một record, tính toán logic, fetch reference, ghi sink, commit transaction, hay ack nguồn?
2. **Dữ liệu có vi phạm contract không?** Có reason code và schema/rule version chứng minh vi phạm hay chỉ đoán từ stack trace?
3. **Lặp lại cùng input trong cùng điều kiện có tái hiện không?** Lỗi ổn định theo dữ liệu, bug theo code version, hay phụ thuộc tải/mạng?
4. **Side effect đã xảy ra chưa?** Chưa ghi, đã staging, đã commit, hay **không rõ**?
5. **Phạm vi ảnh hưởng?** Một record, key, partition, window, tenant, worker, toàn job hay toàn cluster?
6. **Ai có quyền retry/commit?** Source owner, worker attempt hiện tại, orchestrator hoặc framework checkpoint?

Một cây quyết định rút gọn:

```mermaid
flowchart TD
    E["Có lỗi tại stage"] --> C{"Vi phạm data contract được xác nhận?"}
    C -->|Có| D["FAILED_DATA / quarantine hoặc reject"]
    C -->|Chưa rõ| I{"Invariant/code bị vi phạm?"}
    I -->|Có| B["PROGRAM_DEFECT: stop, alert, fix/replay"]
    I -->|Chưa rõ| F{"Phụ thuộc/tài nguyên lỗi?"}
    F -->|Có, tạm thời| R["RETRY_PENDING + backoff + budget"]
    F -->|Có, dai dẳng| S["PAUSE / FAIL JOB + escalation"]
    F -->|Không đủ bằng chứng| U["UNKNOWN: giữ an toàn, điều tra"]
    R --> W{"Ghi sink có kết quả chưa chắc chắn?"}
    W -->|Có| K["COMMIT_UNKNOWN: reconcile/idempotency"]
    W -->|Không| T["Retry nếu còn quyền và ngân sách"]
```

Đây là mô hình nhận diện, **không phải thứ tự ưu tiên cứng**. Một record invalid có thể đồng thời gặp lỗi mạng khi ghi quarantine; phải giải quyết cả hai. Nếu lỗi code xảy ra do đầu vào chưa validate, root cause có thể gồm **thiếu validation và bug**, chứ không được chọn một nhãn rồi bỏ thông tin còn lại.

### Lưu nguyên nhân gốc và nguyên nhân dây chuyền

Ví dụ: DB outage → retry storm → hàng đợi đầy → producer timeout → watermark chậm → cửa sổ không phát. Các triệu chứng sau là hệ quả của sự cố trước. Nếu chỉ phân loại `producer timeout` là lỗi dữ liệu vì message chưa tới kịp, phản ứng sẽ sai.

Ghi `rootCause` khi đã được xác minh, `observedFailure` ở từng stage và `classificationConfidence` khi còn chưa chắc. Không cần bịa certainty khi chưa có log/tracing đầy đủ.

## 7. Ma trận chính sách: quarantine, retry, stop hay fail toàn job?

| Phân loại | Retry cùng input ngay? | Có thể chuyển terminal? | Khi nào ack/checkpoint? |
| --- | --- | --- | --- |
| `REJECTED_BY_POLICY` | Không cần | Có, nếu rule hợp lệ | Sau khi quyết định/bằng chứng bắt buộc đã bền |
| `FAILED_DATA` | Thường không, trừ khi có cơ chế sửa/phụ thuộc đến muộn | Có thể durable quarantine/failed decision | Sau khi side output/decision đủ điều kiện đã commit |
| `PROGRAM_DEFECT` | Không retry nóng cùng code mà không có căn cứ | Không tùy tiện coi là lỗi record | Không ack vượt tác động chưa hoàn tất; sửa/rollback trước |
| `INFRA_TRANSIENT` | Có, **bounded retry + backoff** | Chưa, trừ khi hết budget và có policy failure | Sau khi tác động bắt buộc commit |
| `INFRA_PERSISTENT` | Không retry vô hạn | Job/partition PAUSED/FAILED, hoặc escalate | Không ack record chưa được bảo đảm |
| `COMMIT_UNKNOWN` | Retry idempotent hoặc tra operation ID | Chỉ sau reconcile | Không ack dựa trên timeout riêng lẻ |
| `UNKNOWN_CAUSE` | Cần điều tra, có thể retry thận trọng nếu an toàn | Không tự drop | Giữ checkpoint an toàn |

**Terminal về xử lý record không có nghĩa là “thành công doanh thu”.** Một record `FAILED_DATA` có thể hoàn tất về mặt vận hành khi đã được quarantine bền, nhưng vẫn là dữ liệu không hợp lệ cần báo cáo chất lượng. Một record đang retry là **PENDING**, không phải FAILED terminal.

### Có được bỏ lỗi dữ liệu để xử lý record sau?

Có thể nếu ranh giới nghiệp vụ cho phép từng record độc lập và đã có quyết định đủ điều kiện. Nhưng với log lệnh thay đổi số dư theo sequence, việc bỏ một lệnh lỗi giữa chuỗi có thể khiến trạng thái sau sai. Khi ấy phải dừng theo key/partition cho đến khi có cách giải quyết; không áp dụng chung quy tắc “quarantine rồi cứ đi tiếp” cho mọi stream.

### Có được retry bug để “may ra hết”?

Một bug do race có thể biến mất khi thử lại; điều đó càng nguy hiểm vì che mất nguyên nhân. Có thể có cơ chế restart/replay có kiểm soát trong một sự cố, nhưng **không coi retry là cách sửa chương trình**. Cần đo tần suất, tạo bản tái hiện, sửa invariant và kiểm chứng.

## 8. Java 17: phân loại record, chặn bug và retry lỗi hạ tầng

Ví dụ độc lập sau cố ý tách ba ranh giới:

- **Input validation:** `classify` chuyển bản ghi không hợp lệ thành một `Decision(FAILED_DATA)` có reason. `CANCELLED` là `REJECTED`, không phải lỗi.
- **Program invariant:** có một phép **fault injection** làm code ném `IllegalStateException` ở offset chỉ định. Khi xảy ra, run dừng ngay; không ghi `FAILED_DATA` và không ack record ấy.
- **Infrastructure sink:** một sink mô phỏng tạo lỗi tạm **trước commit** cho một offset và lỗi mất phản hồi **sau commit** cho offset khác. Consumer retry có giới hạn với cùng logical ID; sink idempotent tránh nhân decision.

**Lưu ý:** `SimulatedSink` và `Checkpoint` đều là object RAM, được giữ nguyên trong cùng JVM khi mô phỏng. Ví dụ **không chứng minh dữ liệu bền qua kill process hoặc mất điện**. Production cần durable decision ledger/transaction, checkpoint và cơ chế fencing/ownership phù hợp.

Input gồm năm record:

| Offset | Nội dung | Phân loại mong muốn |
| ---: | --- | --- |
| 0 | `PAID/HCM/100.00` | SUCCESS |
| 1 | `CANCELLED/HN/50.00` | REJECTED/NOT_PAID |
| 2 | `PAID/HCM/oops` | FAILED_DATA/BAD_AMOUNT |
| 3 | `PAID/HN/20.00` | SUCCESS; sink lỗi tạm trước commit, rồi retry |
| 4 | `PAID/HCM/40.00` | SUCCESS; sink commit rồi mất phản hồi, retry idempotent |

Lưu vào `ErrorClassificationRecoveryDemo.java`, dùng Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public class ErrorClassificationRecoveryDemo {
    enum Disposition {
        SUCCESS, REJECTED, FAILED_DATA
    }

    record RawEvent(
        long offset,
        String eventId,
        String status,
        String region,
        String amountText
    ) {
        RawEvent {
            if (offset < 0) {
                throw new IllegalArgumentException(
                    "Source offset cannot be negative");
            }
        }
    }

    record Decision(
        long offset,
        String eventId,
        Disposition disposition,
        String reason,
        String region,
        BigDecimal amount
    ) {
        Decision {
            Objects.requireNonNull(disposition, "disposition");
            Objects.requireNonNull(reason, "reason");
        }
    }

    static Decision dataFailure(
        RawEvent raw, String reason
    ) {
        return new Decision(
            raw.offset(), raw.eventId(),
            Disposition.FAILED_DATA,
            reason, null, null
        );
    }

    static Decision classify(RawEvent raw) {
        String id = raw.eventId() == null
            ? "" : raw.eventId().strip();
        if (!id.matches("[A-Za-z0-9-]{1,40}")) {
            return dataFailure(raw, "BAD_EVENT_ID");
        }

        String status = raw.status() == null
            ? "" : raw.status().strip()
                .toUpperCase(Locale.ROOT);
        if (!Set.of("PAID", "CANCELLED")
                .contains(status)) {
            return dataFailure(raw, "BAD_STATUS");
        }

        String region = raw.region() == null
            ? "" : raw.region().strip()
                .toUpperCase(Locale.ROOT);
        if (!Set.of("HCM", "HN")
                .contains(region)) {
            return dataFailure(raw, "BAD_REGION");
        }

        String amountText = raw.amountText() == null
            ? "" : raw.amountText().strip();
        if (!amountText.matches(
                "(0|[1-9][0-9]*)(\\.[0-9]{1,2})?")) {
            return dataFailure(raw, "BAD_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(amountText)
            .setScale(2, RoundingMode.UNNECESSARY);

        if (status.equals("CANCELLED")) {
            return new Decision(
                raw.offset(), id, Disposition.REJECTED,
                "NOT_PAID", null, null
            );
        }
        return new Decision(
            raw.offset(), id, Disposition.SUCCESS,
            "ACCEPTED", region, amount
        );
    }

    static final class TransientSinkFailure
            extends RuntimeException {
        TransientSinkFailure(String message) {
            super(message);
        }
    }

    static final class CommitOutcomeUnknown
            extends RuntimeException {
        CommitOutcomeUnknown(String message) {
            super(message);
        }
    }

    // Mô phỏng sink đồng bộ, idempotent theo offset
    // của MỘT partition duy nhất. Không phải durable DB.
    static final class SimulatedSink {
        private final Map<Long, Decision> decisions =
            new HashMap<>();
        private final Set<Long> failBeforeOnce =
            new HashSet<>();
        private final Set<Long> failAfterOnce =
            new HashSet<>();

        void injectTransientBefore(long offset) {
            failBeforeOnce.add(offset);
        }

        void injectUnknownAfter(long offset) {
            failAfterOnce.add(offset);
        }

        void commit(Decision decision) {
            // Nếu cùng operation đã commit, trả kết quả
            // idempotent mà không áp dụng đóng góp lần hai.
            Decision previous = decisions.get(decision.offset());
            if (previous != null) {
                if (!previous.equals(decision)) {
                    throw new IllegalStateException(
                        "Conflicting replay at offset "
                        + decision.offset());
                }
                return;
            }

            if (failBeforeOnce.remove(decision.offset())) {
                throw new TransientSinkFailure(
                    "Injected outage before sink commit");
            }

            decisions.put(decision.offset(), decision);

            if (failAfterOnce.remove(decision.offset())) {
                // Side effect ĐÃ xảy ra, nhưng client nhận
                // lỗi thay vì commit confirmation.
                throw new CommitOutcomeUnknown(
                    "Injected lost commit response");
            }
        }

        int uniqueDecisions() {
            return decisions.size();
        }

        Map<Disposition, Long> counts() {
            return decisions.values().stream()
                .collect(Collectors.groupingBy(
                    Decision::disposition,
                    Collectors.counting()
                ));
        }

        Map<String, BigDecimal> revenue() {
            return decisions.values().stream()
                .filter(d -> d.disposition()
                    == Disposition.SUCCESS)
                .collect(Collectors.toMap(
                    Decision::region,
                    Decision::amount,
                    BigDecimal::add
                ));
        }
    }

    static final class Checkpoint {
        private long nextOffset;

        long nextOffset() {
            return nextOffset;
        }

        void advance(long expected) {
            if (nextOffset != expected) {
                throw new IllegalStateException(
                    "Unsafe or duplicate checkpoint advance");
            }
            nextOffset = Math.addExact(expected, 1L);
        }
    }

    static final class Stats {
        int classificationAttempts;
        int sinkAttempts;
        int transientErrors;
        int unknownCommitResponses;
        int retriedOperations;
    }

    static Stats consume(
        List<RawEvent> source,
        SimulatedSink sink,
        Checkpoint checkpoint,
        Long injectedProgramBugAt
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(sink, "sink");
        Objects.requireNonNull(checkpoint, "checkpoint");
        Stats stats = new Stats();
        long next = checkpoint.nextOffset();

        for (RawEvent raw : source) {
            if (raw.offset() < next) {
                continue; // Đã được ack ở run này.
            }
            if (raw.offset() != next) {
                throw new IllegalStateException(
                    "Missing/unexpected source position");
            }

            stats.classificationAttempts++;

            // Mô phỏng BUG nội bộ: không phải lỗi input.
            if (injectedProgramBugAt != null
                    && raw.offset()
                        == injectedProgramBugAt.longValue()) {
                throw new IllegalStateException(
                    "Injected programming defect");
            }

            Decision decision = classify(raw);

            // Chỉ retry lỗi mà ứng dụng xác định là
            // infrastructure/transient hoặc commit unknown.
            final int maxAttempts = 3;
            boolean committed = false;

            for (int attempt = 1;
                    attempt <= maxAttempts; attempt++) {
                stats.sinkAttempts++;
                try {
                    sink.commit(decision);
                    // Chỉ ack SAU xác nhận sink commit.
                    checkpoint.advance(next);
                    next++;
                    committed = true;
                    break;
                } catch (TransientSinkFailure problem) {
                    stats.transientErrors++;
                } catch (CommitOutcomeUnknown unknown) {
                    // KHÔNG ack theo phỏng đoán.
                    // Retry cùng operation ID (offset) sẽ
                    // được sink xử lý idempotent.
                    stats.unknownCommitResponses++;
                }

                if (attempt < maxAttempts) {
                    stats.retriedOperations++;
                    // Production: bounded exponential backoff
                    // với jitter, deadline và cancellation.
                }
            }

            if (!committed) {
                // Không vượt checkpoint qua input này.
                throw new IllegalStateException(
                    "Retry budget exhausted at offset "
                    + raw.offset());
            }
        }
        return stats;
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<RawEvent> input = List.of(
            new RawEvent(0, "e0", "PAID", "HCM", "100.00"),
            new RawEvent(1, "e1", "CANCELLED", "HN", "50.00"),
            new RawEvent(2, "e2", "PAID", "HCM", "oops"),
            new RawEvent(3, "e3", "PAID", "HN", "20.00"),
            new RawEvent(4, "e4", "PAID", "HCM", "40.00")
        );

        // Ca 1: BUG tại offset 3. Ba record trước đã
        // được lưu, record 3 chưa ack và phải dừng.
        SimulatedSink bugSink = new SimulatedSink();
        Checkpoint bugCheckpoint = new Checkpoint();
        boolean bugStopped = false;
        try {
            consume(input, bugSink, bugCheckpoint, 3L);
        } catch (IllegalStateException failure) {
            if (!"Injected programming defect"
                    .equals(failure.getMessage())) {
                throw failure;
            }
            bugStopped = true;
        }
        check(bugStopped, "Program bug must stop the run");
        check(bugCheckpoint.nextOffset() == 3,
            "Bug must not skip offset 3");
        check(bugSink.uniqueDecisions() == 3,
            "Wrong partial commit before bug");

        // Ca 2: không có BUG. Sink lỗi tạm tại 3,
        // và mất phản hồi sau khi commit tại 4.
        SimulatedSink sink = new SimulatedSink();
        sink.injectTransientBefore(3L);
        sink.injectUnknownAfter(4L);

        Checkpoint checkpoint = new Checkpoint();
        Stats stats = consume(input, sink, checkpoint, null);

        check(checkpoint.nextOffset() == 5,
            "All records must be acknowledged");
        check(sink.uniqueDecisions() == 5,
            "Every record needs one durable decision");
        check(stats.classificationAttempts == 5,
            "Unexpected classification count");
        check(stats.sinkAttempts == 7,
            "Expected two extra sink attempts");
        check(stats.transientErrors == 1
                && stats.unknownCommitResponses == 1
                && stats.retriedOperations == 2,
            "Incorrect retry classification");

        Map<Disposition, Long> counts = sink.counts();
        check(counts.getOrDefault(
                Disposition.SUCCESS, 0L) == 3L,
            "Wrong successful decisions");
        check(counts.getOrDefault(
                Disposition.REJECTED, 0L) == 1L,
            "Wrong business rejections");
        check(counts.getOrDefault(
                Disposition.FAILED_DATA, 0L) == 1L,
            "Wrong data-error decisions");

        Map<String, BigDecimal> revenue = sink.revenue();
        check(revenue.get("HCM").compareTo(
                new BigDecimal("140.00")) == 0,
            "Wrong HCM revenue");
        check(revenue.get("HN").compareTo(
                new BigDecimal("20.00")) == 0,
            "Wrong HN revenue");

        // Cùng source được giao lại sau checkpoint:
        // các record trước nextOffset không được áp lại.
        consume(input, sink, checkpoint, null);
        check(sink.uniqueDecisions() == 5
                && checkpoint.nextOffset() == 5,
            "Replay changed committed result");

        System.out.println(
            "Bug run stopped: next=3, sink=3");
        System.out.println(
            "Recovered run: next=5, sink=5");
        System.out.println(
            "Sink attempts=7, retries=2, commitUnknown=1");
        System.out.println(
            "Decisions: SUCCESS=3 REJECTED=1 FAILED_DATA=1");
        System.out.println(
            "Revenue HCM=140.00 HN=20.00");
        System.out.println("Reconciliation: PASS");
    }
}
```

Kết quả dự kiến:

```text
Bug run stopped: next=3, sink=3
Recovered run: next=5, sink=5
Sink attempts=7, retries=2, commitUnknown=1
Decisions: SUCCESS=3 REJECTED=1 FAILED_DATA=1
Revenue HCM=140.00 HN=20.00
Reconciliation: PASS
```

### 8.1. Tại sao chương trình không retry lỗi lập trình?

Trong ca đầu, `IllegalStateException("Injected programming defect")` phát sinh trước khi sink commit offset 3. Nó được **để lan ra ngoài**, run dừng và checkpoint giữ `nextOffset=3`. Nếu code bắt mọi `RuntimeException` rồi biến chúng thành `FAILED_DATA`, có thể loại oan record 3 dù input hoàn toàn hợp lệ.

Các lỗi lập trình khác có thể xảy ra **sau** khi sink đã ghi, nên production cần kiểm tra trạng thái commit và idempotency trước khi chạy lại; không mặc định “bug → chưa có side effect”.

### 8.2. Tại sao retry sink không làm nhân doanh thu?

Sink được thiết kế theo logical identity của **source offset trong một partition mô phỏng**. Khi commit offset 4, nó ghi decision, rồi cố tình ném `CommitOutcomeUnknown`. Consumer chưa ack, nên retry cùng decision. Lần sau `sink.commit` tìm thấy decision giống hệt và no-op; chỉ sau khi nhận được xác nhận mới tiến checkpoint.

**Hệ thống thật:** offset riêng lẻ không đủ để dedup nghiệp vụ xuyên partition. Cần namespace `(sourceId,partitionId,offset)` cho operation source, cùng `(tenantId,eventId,revision)` khi logic yêu cầu duy nhất theo event. Sink idempotent phải so cả payload/version hoặc có giải pháp conflict, không chỉ giữ `seenId`.

### 8.3. Vì sao FAILED_DATA vẫn được ack trong demo?

Decision `FAILED_DATA/BAD_AMOUNT` được ghi vào **cùng simulated sink**, đại diện cho một decision/quarantine bền về mặt mô hình. Khi sink xác nhận, record có một kết quả terminal theo policy nên checkpoint có thể tiến.

Trong production, nếu DLQ đang lỗi và bản dữ liệu sai chưa được lưu ở đâu có thể khôi phục, **không được ack** chỉ vì parse thất bại. Cần durable quarantine hoặc chính sách loss đã được phê duyệt rõ.

### 8.4. Giới hạn không được quên

- Chương trình giả lập mọi bước bằng RAM; không có broker thực, ổ đĩa bền, networking hoặc transaction.
- `Sink.commit` đồng bộ, trong khi RPC thật có thể mất liên lạc ở cả trước và sau commit.
- Retry loop **không sleep** vì mô phỏng deterministic; production phải có backoff, jitter, timeout, cancellation, rate limit và ngân sách xử lý.
- `RawEvent` được đọc từ `List` có offset 0..4 liên tiếp; không có multi-partition/checkpoint cursor opaque.
- Mô hình chỉ có một outcome terminal cho mỗi input, không mô phỏng fan-out/join nhiều dòng, sliding windows hoặc correction.
- `HashMap` không thread-safe để chia sẻ giữa nhiều worker; đây là một demo tuần tự. Với concurrent sink, dựa vào transaction/unique constraint hoặc protocol atomic phù hợp.
- `Decision` không lưu rule/schema version; hệ thống thật cần ghi những metadata ấy để tái lập lỗi và xác định quyết định cũ có còn hợp lệ khi policy thay đổi hay không.
- Lỗi `Retry budget exhausted` hiện trở thành thất bại **của run**; nó không được tự chuyển thành bản ghi `FAILED_DATA`.
- Không có Content QA/code execution trong bước viết bài. Ví dụ được xây dựng để minh họa, nên cần tiếp tục test bằng môi trường phù hợp ở giai đoạn kiểm chứng.

## 9. Java exception handling: bắt đúng tầng, giữ nguyên nhân

Một thiết kế thường dùng là để parser/validator chuyển **lỗi đầu vào dự kiến** thành giá trị kết quả có kiểu rõ, rồi cho lỗi bất biến code đi ra exception boundary.

Ví dụ một kiểu kết quả Java 17:

```java
sealed interface ParseResult
    permits Parsed, InvalidData {}

record Parsed(BigDecimal amount)
    implements ParseResult {}

record InvalidData(String reason)
    implements ParseResult {}

static ParseResult parseAmount(String raw) {
    if (raw == null
            || !raw.matches("[0-9]+(\\.[0-9]{1,2})?")) {
        return new InvalidData("BAD_AMOUNT");
    }
    return new Parsed(new BigDecimal(raw));
}
```

Đây là **snippet minh họa** cần đặt trong class và import `java.math.BigDecimal` khi chạy độc lập. Dùng kiểu dữ liệu riêng giúp tránh dùng `null` hoặc exception để biểu diễn mọi trường hợp business rejection.

### Không bắt `Throwable` hoặc `Error` bừa bãi

Các lỗi nghiêm trọng như `OutOfMemoryError` có thể khiến JVM không còn khả năng tiếp tục đáng tin cậy. Không dùng `catch (Throwable)` để báo một record data error rồi vẫn ack. Tương tự, không tự nuốt `InterruptedException` trong tác vụ đang được shutdown; cần tôn trọng cancellation và khôi phục interrupt flag nếu thích hợp.

Nếu một API blocking ném `InterruptedException`:

```java
try {
    future.get();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Dừng nhận việc mới, giữ checkpoint an toàn.
    throw interrupted;
}
```

Snippet giả định `future` là một `Future` đã được khai báo. `interrupt` không bảo đảm side effect của một request remote đã rollback; production cần fencing/idempotency để xử lý callback đến muộn.

### Giữ cause chain và reason code

Khi chuyển đổi lỗi, lưu nguyên nhân gốc:

```java
throw new IllegalStateException(
    "Cannot load reference snapshot version=" + version,
    original
);
```

Trong snippet, `version` và `original` là biến ngữ cảnh. Không thay bằng một chuỗi message trống hoặc bỏ stack trace. Nhưng cũng không dùng `original.getMessage()` làm reason code có độ ổn định cao: message có thể thay đổi theo driver, ngôn ngữ hoặc chứa dữ liệu nhạy cảm.

## 10. Retry đúng: có ngân sách, backoff, jitter và phân loại side effect

Retry hợp lý cần biết **một hành động có an toàn để thử lại hay không**.

### Ngân sách retry

Các tham số cần định nghĩa:

| Tham số | Ý nghĩa |
| --- | --- |
| `maxAttempts` | Tổng số lần thực thi, có tính lần đầu hay không phải được ghi rõ |
| `initialBackoff` | Khoảng chờ sau lần lỗi đầu |
| `maxBackoff` | Giới hạn chờ tối đa |
| `jitter` | Tránh nhiều worker retry đồng thời |
| `overallDeadline` | Hạn xử lý toàn bộ record/operation |
| `retryableCodes` | Các mã lỗi từ dependency có thể retry |
| `circuitBreakerThreshold` | Ngưỡng chuyển sang pause/fail-fast khi dependency hỏng |
| `maxInFlight` | Giới hạn request đang chờ để tránh overload |
| `idempotencyKey` | Danh tính thao tác khi có thể áp dụng lặp |
| `checkpointPolicy` | Vị trí nguồn chỉ được tiến sau kết quả bền |

Một công thức backoff minh họa:

\[
d_n = \min(d_{\max},\ d_0\cdot 2^{n-1}) + \text{jitter}_n.
\]

Đây không phải lời hứa độ trễ chính xác; jitter và deadline cần kiểm soát để không vượt budget. Không tự đặt `Thread.sleep` vô hạn trong consumer thread khiến nhóm consumer mất quyền sở hữu partition.

### Retriable không đồng nghĩa idempotent

Một DB timeout có thể retry kết nối, nhưng **lệnh ghi** phía server đã commit hay chưa vẫn không rõ. Nếu phép ghi là `total += amount`, retry có thể cộng hai lần. Dùng operation ID và transaction idempotent/upsert hoặc reconcile trước khi ack.

Một HTTP API trả mã 429 thường có thể retry theo `Retry-After` nếu contract cho phép. Một API trả `400` do dữ liệu không hợp lệ thường không thể chữa bằng retry cùng payload; nếu `400` do client xây request sai, root cause có thể là bug.

### Circuit breaker và backpressure

Khi nhiều worker cùng retry 1.000 lần, lỗi hạ tầng có thể bị biến thành **retry storm**. Nên kết hợp:

- Circuit breaker ngừng gọi phụ thuộc đang hỏng trong một khoảng quan sát.
- Bounded queue/in-flight để giới hạn số record đang chờ.
- Tạm pause nguồn khi downstream không theo kịp.
- Chỉ phản hồi accepted khi nguồn có đường lưu/khôi phục đúng contract.
- Cảnh báo cùng incident ID để không tạo hàng triệu alert độc lập.

**Backpressure giữ trách nhiệm dữ liệu**, còn retry giải quyết lỗi tạm của một tác động. Hai cơ chế liên quan nhưng không thay thế nhau.

## 11. Một lỗi ở sink có thể khác hẳn lỗi ở parser

Xét ba lỗi:

```text
Parser:
  NumberFormatException khi xử lý raw.amountText="oops"

Business stage:
  IllegalStateException("count invariant violated")

Sink:
  TimeoutException khi commit transaction
```

Với parser, nếu format đã được contract xác định và raw thật sự vi phạm, chuyển thành `FAILED_DATA/BAD_AMOUNT` là hợp lý. Với business stage, invariant sai có thể là bug, cần dừng và điều tra. Với sink, timeout **không nói được** commit đã xảy ra hay chưa, nên phải có `COMMIT_UNKNOWN` và protocol an toàn.

Dùng một wrapper chung:

```java
try {
    processEverything(record);
} catch (Exception any) {
    log.warn("Bad record", any);
    acknowledge(record);
}
```

là một **anti-pattern nguy hiểm**: bỏ qua bug, mất dữ liệu khi hạ tầng lỗi, và nhầm ack với xử lý thành công.

### Ranh giới phân loại đề xuất

1. **Parse/validation boundary:** trả kiểu `Result<Valid,DataProblem>` với reason rõ.
2. **Business decision boundary:** trả `SUCCESS/REJECTED` hoặc violation có chủ đích; không dùng exception làm nhánh điều khiển bình thường.
3. **Internal invariant boundary:** ném lỗi có context và cho cấp điều phối dừng/khôi phục; không che thành dữ liệu lỗi.
4. **External dependency boundary:** chuyển lỗi driver/API thành `TRANSIENT`, `PERSISTENT` hoặc `COMMIT_UNKNOWN` dựa trên API contract.
5. **Run coordinator:** quyết định retry/quarantine/pause/fail và checkpoint; không buộc từng helper tự ack nguồn.
6. **Sink publication boundary:** chỉ công bố kết quả theo transaction/manifest/commit protocol.

## 12. Batch hữu hạn: lỗi một record và lỗi cả job

Trong batch, có thể xác định input snapshot và số record dự kiến. Từ đó dễ đối soát một phạm vi hữu hạn.

### Một batch 100 record

Giả sử:

- 90 record hợp lệ, đã được xử lý và ghi bền.
- 5 record vi phạm data contract, đã được quarantine bền.
- 3 record bị filter đúng policy.
- 2 record chưa được xử lý vì database outage khiến job dừng.

Tại thời điểm dừng:

\[
100=90+5+3+2.
\]

**Hai record cuối là UNPROCESSED**, không phải `FAILED_DATA`. Job không thể tuyên bố `COMPLETED` nếu contract yêu cầu xử lý hết cả 100 record. Tương tự, record lỗi đã quarantine khác với bản có quyết định lỗi trong RAM nhưng chưa ghi bền.

Một bản đối soát:

| Nhóm | Số lượng | Có quyết định bền? |
| --- | ---: | --- |
| SUCCESS | 90 | Có |
| FAILED_DATA_QUARANTINED | 5 | Có |
| REJECTED_BY_POLICY | 3 | Có nếu audit contract yêu cầu |
| UNPROCESSED | 2 | Chưa |
| **Tổng input snapshot** | **100** | **98 resolved, 2 pending** |

### Job có thể hoàn tất với record lỗi không?

Có thể nếu contract chấp nhận ví dụ “hoàn tất với lỗi dữ liệu đã cách ly” và ngưỡng chất lượng đã được đặt. Trạng thái nên là `PUBLISHED_WITH_RECORD_ERRORS` hoặc tương đương, **không** che là “mọi record xử lý thành công”.

Nếu hợp đồng yêu cầu 100% hợp lệ, ngay cả 1 record lỗi dữ liệu cũng có thể làm job fail. Đó là **quyết định product/quality**, không phải kỹ thuật buộc mọi pipeline giống nhau.

### Staging và publish

Kết quả batch nên ghi vào staging riêng theo `runId/attemptId`, validate input count/output amount/schema, rồi mới publish qua manifest/transaction phù hợp. Lỗi chương trình hoặc hạ tầng ở giữa không được để reader nhìn thấy file đang ghi dở như một kết quả cuối.

Nếu retry một chunk, chỉ chọn một attempt hợp lệ cho cùng source range; không merge hai artifact của cùng chunk thành hai phần doanh thu độc lập.

## 13. Streaming: lỗi phải phối hợp với offset, checkpoint và state

Streaming chạy không giới hạn nên không thể đối soát toàn lịch sử trong một lần. Cần đối chiếu **theo partition + offset range/checkpoint epoch + version**.

Giả sử consumer đã fetch offset 100–104:

```text
Offset 100: SUCCESS, sink committed
Offset 101: FAILED_DATA, quarantine committed
Offset 102: INFRA_TRANSIENT, pending retry
Offset 103: SUCCESS, sink committed
Offset 104: SUCCESS, sink committed

Safe nextOffset = 102
```

Dù offset 104 đã xử lý xong, checkpoint không được “nhảy” đến 105 vì 102 chưa có quyết định bền hoặc cơ chế phục hồi tương đương. Đối với xử lý song song, cần xác định **tiền tố liên tục đã giải quyết**, không dùng `maxCompletedOffset+1`.

### Lỗi dữ liệu có thể cho checkpoint tiến nếu quarantine an toàn

Nếu offset 101 sai schema và được lưu vào DLQ bền vững, nó có thể là một **terminal decision** đủ điều kiện cho ack theo policy. Nếu DLQ lỗi hạ tầng, offset 101 vẫn pending về việc ghi side output; không được ack để “khơi thông” partition.

### Lỗi chương trình trong operator có trạng thái

Giả sử một bug trong `Collectors.groupingBy` hoặc state update làm tổng cửa sổ tăng hai lần. Nếu đã checkpoint offset mới nhưng snapshot state chưa phản ánh đúng, restart có thể không sửa được bằng cách chạy lại từ offset vừa ack. Cần:

- Tìm checkpoint/savepoint hợp lệ trước mốc bị ảnh hưởng.
- Chốt code/rule/reference version đã sửa.
- Replay/backfill nguồn trong retention.
- Dùng upsert/retraction/correction cho sink đã công bố sai.
- Đối soát tổng theo window/key với input snapshot.

**Checkpoint không tự sửa một bug logic đã ghi vào state.** Một snapshot nhất quán về mặt kỹ thuật vẫn có thể chứa **kết quả nghiệp vụ sai**.

### Watermark, late data và timeout

Event có timestamp cũ không nhất thiết là “data error”. Nó có thể hợp lệ nhưng đến muộn do backlog/retry/idle partition. Phân loại theo hợp đồng:

- **ON_TIME:** được xử lý trước khi cửa sổ fire.
- **LATE_ACCEPTED:** đến sau nhưng còn allowed lateness, cập nhật window.
- **TOO_LATE:** ngoài policy, có thể side output/quarantine hoặc drop có audit.
- **BAD_EVENT_TIME:** timestamp không parse được hoặc ngoài miền hợp lệ.

Không đổi event time thành processing time để “sửa lỗi”; điều đó làm sai grouping window và có thể che nguyên nhân trễ của hạ tầng.

## 14. Xử lý phân tán: một triệu chứng ở nhiều worker

Trong distributed processing, lỗi có thể được quan sát ở một worker nhưng ảnh hưởng **toàn stage**:

- Task A lỗi do một record sai.
- Task B không đọc được cùng bảng tham chiếu vì permission.
- Task C chết vì bộ nhớ tăng khi hot key phát sinh quá nhiều state.
- Task D nhận retry cùng source range sau khi A bị coordinator đánh dấu timeout.
- Worker cũ vẫn có callback ghi sink dù owner mới đã bắt đầu.

### Phân loại theo phạm vi ảnh hưởng

| Phạm vi | Khi nào thường gặp | Tác động đến điều phối |
| --- | --- | --- |
| Record | JSON sai, khóa không hợp lệ | Quarantine/reject theo contract |
| Key hoặc session | Một sequence có xung đột, state không nhất quán | Pause một key/window hoặc fail scope liên quan |
| Partition/chunk | Poison event chặn offset, DB timeout ở partition | Retry/reassign từ checkpoint an toàn |
| Task/worker | OOM, crash JVM, connection pool lỗi | Restart worker, quan sát root cause |
| Stage | Bug dùng chung, schema migration không tương thích | Fail/pause stage, rollback/fix |
| Job | Không thể publish result nhất quán | Report FAILED/INCOMPLETE |
| Cluster/dependency | Broker/database không khả dụng | Circuit breaker, backpressure, incident |

**Một data error chỉ trên một record không tự làm cả cluster fail**, nếu contract cho phép cách ly record. Nhưng **một lỗi code dùng chung** có thể ảnh hưởng mọi worker dù ban đầu chỉ xuất hiện ở một partition có dữ liệu hiếm.

### Attempt ID, logical task ID và fencing

`(jobId,partition,sourceRange)` có thể xác định một đơn vị đóng góp logic. `attemptId` xác định lượt chạy; `ownerEpoch`/fencing token xác định ai còn quyền commit. Nếu hai attempt cùng tính một partial aggregate, global không được cộng cả hai chỉ vì chúng đến từ hai worker khác nhau.

Trong retry sau hạ tầng lỗi, dùng **logical contribution ID** giữ nguyên qua attempt; giữ attempt ID cho trace và quyền commit. Khi worker A mất quyền sở hữu, sink cần từ chối cập nhật stale của A nếu giao thức yêu cầu.

### OOM: hạ tầng hay bug?

OOM là **hiện tượng thiếu bộ nhớ**, không phải luôn luôn do một nguyên nhân duy nhất. Có thể do:

- Queue không giới hạn dưới tải vượt năng lực.
- `groupingBy` giữ toàn bộ `List` dữ liệu thay vì summary.
- Key/window state không cleanup khi watermark kẹt.
- Memory leak do cache không có TTL.
- Data skew/hot key bất thường.
- Giới hạn RAM triển khai quá thấp so với workload hợp lệ.

Cần phân tích heap/state/queue/backpressure, không tự bỏ record lớn hoặc tăng memory mãi để “chữa” một bug leak.

## 15. Lỗi hạ tầng trước và sau commit: khác ngữ nghĩa

Một lệnh ghi DB có ít nhất ba kết cục quan sát được:

| Quan sát của client | Điều có thể biết | Quy tắc |
| --- | --- | --- |
| Request chưa được gửi/thất bại trước khi bên nhận có thể xử lý, có bằng chứng theo API | Không có side effect từ attempt đó | Có thể retry nếu hành động và ownership hợp lệ |
| Server xác nhận commit thành công | Tác động đã bền theo DB contract | Có thể checkpoint phần tương ứng |
| Timeout/disconnect sau khi request được gửi | **Có thể đã commit hoặc chưa** | `COMMIT_UNKNOWN`, tra status hoặc retry idempotent |

Không gán mọi `SocketTimeoutException` vào “retry chắc chắn chưa commit”. Một timeout khi **read-only lookup** khác timeout khi **write transaction**. Cần ghi operation ID và phân biệt giao thức request.

### Outbox và inbox

Khi DB và broker khác hệ thống, có thể dùng **transactional outbox**: ghi thay đổi nghiệp vụ và bản outbox trong cùng transaction DB. Publisher gửi outbox qua broker; consumer sử dụng idempotent inbox/operation key nếu có retry. Outbox giúp giảm một khoảng không nhất quán, nhưng **không tự tạo exactly-once end-to-end** với mọi dịch vụ ngoài.

### Hết nguồn phát lại

Nếu source retention đã xóa offset mà checkpoint cũ còn cần, không thể âm thầm `seek latest` rồi tuyên bố xử lý đủ. Đó là tình trạng thiếu dữ liệu/source gap cần **restore, backfill hoặc báo BLOCKER**, tùy hợp đồng. Lỗi vận hành đã trở thành rủi ro mất dữ liệu nếu không có nguồn phục hồi.

## 16. State và cửa sổ thời gian: khôi phục phải giữ nhất quán

Một operator gom doanh thu theo `(region,windowStart)` giữ accumulator, dedup IDs, event-time progress và watermark. Khi lỗi:

1. Source offset và state snapshot phải tương ứng **cùng checkpoint**.
2. Nếu một event đã làm tăng state nhưng offset rollback, replay cần dedup/transaction hoặc restore state trước event.
3. Nếu offset tiến nhưng state snapshot thiếu event, restart sẽ bỏ sót đóng góp.
4. Nếu đã publish window version 1 mà late correction tạo version 2, sink phải **upsert/retract** chứ không cộng hai snapshot.
5. TTL của dedup/window state phải đủ cho replay horizon và allowed lateness; xóa quá sớm làm duplicate lọt qua.

### Khác biệt lỗi dữ liệu và event muộn

Một timestamp sai cú pháp là lỗi dữ liệu. Một timestamp hợp lệ thuộc cửa sổ cũ, được giao sau vì hạ tầng lag hoặc idleness, là **late event theo chính sách**. Nó không tự trở thành corrupted data.

Với nguồn có partition idle, watermark hợp nhất có thể đứng yên; nếu đánh dấu idle, watermark tiến và các cửa sổ phát. Khi partition quay lại, event cũ có thể cần correction, side output hoặc drop đúng policy. Không thay ranh giới cửa sổ sau restart để tránh phải xử lý lateness.

## 17. Reason code, log và metric: tách lỗi theo gốc và trạng thái

Một schema quyết định lỗi nên có các trường tối thiểu:

| Trường | Mục đích |
| --- | --- |
| `sourceId, partitionId, offset` hoặc file/row/cursor | Tìm bản ghi nguồn |
| `tenantId,eventId,revision` | Identity nghiệp vụ và conflict |
| `runId,logicalTaskId,attemptId,ownerEpoch` | Phân biệt logical work và attempt |
| `phase` | `PARSE`, `VALIDATE`, `JOIN`, `STATE`, `SINK`, `CHECKPOINT` |
| `errorCategory` | `DATA`, `PROGRAM`, `INFRA`, `UNKNOWN` |
| `reasonCode` | Mã ổn định như `BAD_AMOUNT`, `DB_TIMEOUT` |
| `disposition` | `REJECTED`, `FAILED_DATA`, `RETRY_PENDING`, `FAILED_JOB`… |
| `retryable` và `attemptNumber` | Quyết định điều phối có giới hạn |
| `eventTime,processedAt` | Phân biệt thời gian nguồn và thời gian xử lý |
| `schemaVersion,ruleVersion,referenceVersion` | Tái lập/so sánh kết quả |
| `sinkOperationId,commitStatus` | Phân biệt ghi bền và commit unknown |
| `checkpointEpoch,checkpointNext` | Vị trí có thể resume |
| `payloadHash/originalPointer` | Tra nguồn và phát hiện payload conflict |

Không phải mọi loại lỗi đều có `eventId`: JSON hỏng có thể chưa parse được ID. Khi đó dùng source position và fingerprint/raw reference đủ để kiểm chứng.

### Metric cần theo dõi

| Metric | Ý nghĩa |
| --- | --- |
| `input_fetched_attempts_total` | Lượt fetch, có thể tăng do replay |
| `logical_input_unique_total` | Số logical record theo identity và scope |
| `data_errors_total{reason}` | Số decision lỗi dữ liệu theo reason |
| `business_rejected_total{reason}` | Số bản bị từ chối hợp lệ |
| `program_defects_total{stage}` | Lỗi bất biến/chương trình |
| `infra_failures_total{dependency,code}` | Sự cố phụ thuộc |
| `retry_attempts_total` | Lượt retry, có thể lớn hơn logical events |
| `retry_exhausted_total` | Số operation hết budget |
| `commit_unknown_total` | Phản hồi commit chưa chắc chắn |
| `quarantine_committed_total` | Bản lỗi đã lưu bền ở side output |
| `sink_committed_unique_total` | Unique contributions/decisions đã commit |
| `checkpoint_lag` | Khoảng tiến độ source chưa được xác nhận |
| `in_flight_count`, `queue_depth` | Công việc còn chờ/đang chạy |
| `backpressure_wait_seconds` | Thời gian downstream buộc upstream chờ |
| `window_state_bytes`, `watermark_lag` | Áp lực state/event-time progress |
| `replay_total`, `dedup_hit_total` | Hành vi phục hồi sau lỗi |
| `publication_reconciliation_gap` | Chênh giữa expected logical contributions và output |
| `permanent_infra_blocked_count` | Số scope bị dừng vì lỗi không tự hết |

### Không để metric cardinality bùng nổ

Đừng dùng từng `eventId`, payload thô, stack trace hoặc SQL error message làm **label** của time-series metric. Có thể giữ chi tiết trong trace/log có giới hạn retention và quyền truy cập, còn metric dùng category/stage/reason ổn định.

### Cùng một record có thể được retry nhiều lần

Nếu một event bị lỗi DB hai lần rồi commit thành công:

- `infra_failures_total` tăng 2.
- `retry_attempts_total` có thể tăng 2.
- `sink_committed_unique_total` tăng 1.
- `FAILED_DATA` tăng 0.

Không cộng các bộ đếm attempt và unique như chúng là những nhóm loại trừ của cùng tập dữ liệu.

## 18. Bất biến đối soát theo giai đoạn

### Bất biến 1 — Mỗi logical record có một trạng thái công việc rõ

Với một snapshot hữu hạn, nếu chia thành các nhóm không chồng lấp:

\[
N_{\mathrm{expected}} =
N_{\mathrm{terminal\ resolved}}+
N_{\mathrm{pending/unprocessed}}.
\]

Trong số bản đã có quyết định terminal theo một policy cho phép:

\[
N_{\mathrm{terminal\ resolved}}
=N_{\mathrm{success}}+
N_{\mathrm{rejected}}+
N_{\mathrm{failedDataQuarantined}}+
N_{\mathrm{otherExplicitTerminal}}.
\]

Cần chọn đúng **phạm vi và đơn vị**: không dùng `sourceFetchedAttempts` làm `N_expected` nếu có replay, và không dùng output rows sau group làm số logical input.

### Bất biến 2 — Ack không vượt kết quả bền

Một checkpoint theo tiền tố per partition chỉ được tiến qua những record đã có tác động/decision đủ điều kiện theo hợp đồng. Task lỗi hạ tầng đang chờ retry vẫn chặn checkpoint; DLQ lỗi không biến `FAILED_DATA` thành terminal durable.

### Bất biến 3 — Retry không đổi kết quả nghiệp vụ

Với cùng logical contribution ID và cùng rule/reference version, replay sau crash không được nhân doanh thu hoặc tạo hai bản kết quả final. Có thể xử lý lại nhiều lần nhưng sink phải có transaction/idempotent semantics phù hợp.

### Bất biến 4 — Dữ liệu hợp lệ không biến thành data error vì dependency down

Nếu không tra được tỷ giá do DB timeout, phải phân loại **lookup unavailable/infra** hoặc pending, không tự tạo `UNKNOWN_CURRENCY` chỉ vì lookup không trả kết quả. Đó là khác biệt giữa *not found* được trả hợp lệ và *query failed*.

### Bất biến 5 — Lỗi chương trình không được tự động bị quarantine như lỗi nguồn

Một invariant sai đòi dừng/điều tra ở scope phù hợp. Nếu quá trình cố “đi tiếp” sau khi kết quả đã sai mà không có giao thức sửa, checkpoint mới có thể khóa chặt trạng thái nghiệp vụ hỏng.

### Bất biến 6 — Output được công bố phải đối chiếu được

Với aggregate theo `(region,currency,window)` và mỗi logical sale đóng góp đúng một lần:

\[
\sum_{\text{published groups, currency=c}}\mathrm{amountTotal}
=\sum_{\text{accepted contributions, currency=c}}\mathrm{amount}.
\]

Nếu một event fan-out tới nhiều window hoặc một revision thay thế đóng góp cũ, phải định nghĩa lại tập đóng góp đúng theo window/correction policy trước khi so.

## 19. Các anti-pattern làm mất hoặc nhân dữ liệu

| Anti-pattern | Vì sao sai | Cách thay |
| --- | --- | --- |
| `catch(Exception) → log + ack` | Che bug/infra, bỏ record chưa commit | Catch theo boundary, trạng thái rõ |
| Retry vô hạn `BAD_AMOUNT` | Không thay đổi dữ liệu xấu | Durable quarantine/repair |
| Retry vô hạn `permission denied` | Lỗi dài hạn không tự hết | Fail/pause và sửa quyền |
| Commit offset ngay sau `poll` | Message chưa xử lý bị bỏ qua | Commit tiền tố tác động đã bền |
| `sendAsync` rồi tăng `published` | Sink chưa xác nhận | Đợi commit protocol |
| Timeout ghi DB rồi gọi lại `ADD` | Có thể cộng trùng | Operation ID, reconcile/idempotency |
| DLQ lỗi mà vẫn ack bản lỗi | Mất dấu record | Giữ offset hoặc fail-safe theo contract |
| Bắt `NullPointerException` thành `INVALID_INPUT` | Che bug/chưa kiểm tra invariant | Sửa validation/invariant, theo dõi |
| Xem record `CANCELLED` là data corruption | Sai reporting quality | `REJECTED_BY_POLICY` |
| Cho bug trong accumulator chạy qua | Có thể xuất báo cáo sai | Fail-fast, direct oracle, replay |
| Default giá trị thiếu thành 0 không có policy | Tạo doanh thu sai | Reason/repair, không đoán |
| Chỉ dedup trong `HashSet` RAM | Restart quên ID, replay bị nhân | State bền, transaction/retention |
| Có checkpoint nhưng không snapshot keyed state | Offset/state lệch gây mất/đúp | Consistent checkpoint |
| Lấy `maxCompletedOffset` khi xử lý song song | Bỏ lỗ hổng chưa xử lý | Contiguous ack prefix |
| Trộn retry attempts vào input count | Đối soát sai | Tách logical records và attempts |
| Coi mọi late event là bad data | Bỏ dữ liệu hợp lệ do lag | Event-time lateness policy |
| Chỉ tăng worker khi DB quá tải | Retry storm/backpressure nặng hơn | Đo bottleneck/limit in-flight |
| Xóa staging sau crash mà chưa biết commit | Có thể mất output cần recover | Trạng thái commit và cleanup scope |
| Retry cùng partial từ hai attempt | Double count partial aggregate | Logical contribution ID/fencing |
| Coi test happy-path là đủ | Lỗi chỉ xuất hiện sau crash | Fault injection trên ranh giới |

## 20. Kiểm thử phân loại lỗi và khôi phục

Các test quan trọng cần chủ động tạo lỗi và kiểm tra **kết quả cuối**, không chỉ kiểm tra một exception được ném.

| Test | Thiết lập | Kết quả kỳ vọng |
| --- | --- | --- |
| JSON hỏng | Chuỗi thiếu dấu đóng | `FAILED_DATA/MALFORMED_JSON` hoặc fail batch theo policy |
| Amount hỏng | `"oops"` | `FAILED_DATA/BAD_AMOUNT`, không retry nóng |
| Status bị lọc | `CANCELLED` hợp lệ | `REJECTED/NOT_PAID`, không tính doanh thu |
| Reference thực sự không có | Lookup thành công nhưng missing key | Policy `UNMATCHED`/data error rõ |
| Reference service timeout | Lookup không thực hiện được | `INFRA_TRANSIENT`, không đánh dấu missing |
| Bug trong transform | Chủ động ném invariant failure | Dừng run/partition, không ack qua |
| Race trong parallel Stream | Shared mutable accumulator | Test phát hiện kết quả không ổn định |
| Disk quota đầy | Spill không ghi được | Backpressure/pause/fail, không drop ngầm |
| Permission denied | Sink trả lỗi quyền | Không retry nóng vô hạn; alert |
| HTTP 429 | API trả retry-after | Rate-limit/backoff đúng |
| Network reset khi read-only lookup | Không có side effect | Retry an toàn theo budget |
| Sink commit timeout | Ghi có thể đã xảy ra | `COMMIT_UNKNOWN`, reconcile/idempotent retry |
| Crash trước sink | Record đã compute trong RAM | Replay, không ack trước |
| Crash sau sink trước ack | Sink đã commit, nguồn chưa ack | Replay không nhân kết quả |
| DLQ unavailable | Record lỗi dữ liệu, quarantine thất bại | Không ack vượt record lỗi |
| Retry budget hết | Dependency không phục hồi | Pending/fail run, không chuyển thành data error |
| Offset hole | 100/102/103 xong, 101 pending | Checkpoint không vượt 101 |
| Nhiều partition | p0 nhanh, p1 lỗi | Checkpoint per-partition |
| Rebalance khi attempt cũ còn chạy | A/B cùng có callback | Fencing, chỉ một authority commit |
| Source retention hết | Checkpoint trỏ offset đã xóa | Restore/backfill hoặc báo thiếu dữ liệu |
| Batch 100 record, 2 chưa đọc | Đứt DB giữa job | `UNPROCESSED=2`, không tính FAILED_DATA |
| Schema thay đổi | Một trường đổi tên | Classify contract/version đúng; không nuốt lỗi |
| Bad code sau deploy | Cùng input trước/sau version | Rollback/fix + replay oracle |
| Window late event | Event cũ đến sau watermark | Late update/quarantine đúng policy |
| Correction | Bản mới đổi region/amount | Trừ đóng góp cũ/cộng mới, không nhân |
| All-idle source | Không có event nhưng chưa EOF | Không tự công bố hoàn tất hữu hạn |
| Concurrent shutdown | Lỗi khi đang drain/commit | Checkpoint an toàn, in-flight còn dấu |
| Quarantine replay | Sửa dữ liệu rồi backfill | Version mới, không cộng chồng bản cũ |
| Retry storm | Nhiều worker cùng timeout | Circuit breaker, bounded in-flight |
| Payload conflict | Cùng ID/version khác amount | Từ chối conflict hoặc resolver rõ |

### Fault injection theo từng ranh giới

```text
read -> admission -> parse -> validate -> transform
     -> join -> aggregate/state -> sink stage -> sink commit
     -> checkpoint -> publish/visibility
```

Chèn lỗi **trước và sau** từng bước, khôi phục từ source/state/sink tương ứng và so với một **oracle** được tính bằng cùng input snapshot và policy. Nên kiểm tra:

- Tập logical IDs được quyết định.
- Số record terminal/pending/failed/quarantined.
- Tổng tiền theo currency, region, window.
- Số correction, replay và duplicate được chặn.
- Trạng thái job: PUBLISHED, FAILED, COMMIT_UNKNOWN hay PARTIAL.
- Checkpoint per partition và quyền owner.
- Kích thước state, backlog và tác động cleanup.

Đừng đưa một kết quả trong RAM chưa commit vào phép đối chiếu như dữ liệu đã được công bố.

## 21. Vận hành và điều tra: runbook ngắn

Khi cảnh báo “pipeline ERROR” xuất hiện:

1. **Xác định scope:** runId, source range, partition, offset, worker/attempt, code/rule/reference version.
2. **Tìm stage lỗi:** parser, validation, transformation, state, join, sink, checkpoint hoặc publish.
3. **Kiểm tra đầu vào/contract:** có reason chứng minh dữ liệu sai, hay chỉ có một exception chưa rõ?
4. **Kiểm tra phụ thuộc:** broker/DB/reference healthy không, có 429, timeout, permission, disk full?
5. **Kiểm tra side effect:** sink đã commit chưa; có operation ID hay đang `COMMIT_UNKNOWN`?
6. **Chọn chính sách:** data quarantine/repair, bug rollback/fix, infra retry/backoff/pause/escalate.
7. **Bảo toàn tiến độ:** không commit qua lỗ hổng pending; checkpoint/state phải tương ứng.
8. **Khôi phục:** replay theo logical source position và version, với dedup/idempotency/fencing.
9. **Đối chiếu:** count/amount và output version; không tuyên bố hoàn tất nếu còn record chưa xử lý.
10. **Chốt incident:** root cause, ảnh hưởng dữ liệu, corrective action và test chống tái diễn.

Một incident “revenue thấp” có thể đến từ dữ liệu lỗi, bug tính toán, hoặc sink chưa publish. Runbook phải tách được cả ba khả năng, thay vì “restart service” rồi coi đã chữa.

## 22. Bài tập vận dụng

Một nền tảng xử lý các sự kiện bán hàng trong ba partition, mỗi record có:

```text
sourceId, partitionId, offset,
tenantId, eventId, revision,
status, region, currency, amount, eventTime
```

Pipeline gồm:

```text
poll broker
  -> parse/schema validation
  -> normalize
  -> dedup/revision
  -> join bảng tham chiếu theo event time
  -> filter status PAID
  -> groupBy(region,currency,5-minute-window)
  -> sink upsert/decision ledger
  -> checkpoint
```

Trong một ca vận hành:

- p0 có một record `amount="oops"`; năm record phía sau hợp lệ.
- p1 lookup reference timeout; cùng lúc một mã sản phẩm khác **không tồn tại** trong snapshot tham chiếu đã được xác nhận.
- p2 có một worker ném `NullPointerException` trong nhánh xử lý correction; record input hoàn toàn hợp lệ.
- DB commit của một partial doanh thu timeout và không rõ đã commit hay chưa.
- Một worker cũ gửi callback sau khi bị rebalance.
- Watermark bị kẹt vì một partition không phát dữ liệu; sau đó có late event.
- Dung lượng queue RAM và spool đĩa đều gần quota.

Hãy thực hiện:

1. Lập bảng phân loại từng tình huống thành **DATA/PROGRAM/INFRA/UNKNOWN hoặc business rejection**, nêu bằng chứng cần kiểm tra và khả năng sai phân loại.
2. Thiết kế reason code và cấu trúc quyết định gồm source position, event ID, revision, stage, code version, attempt và commit status.
3. Chỉ ra record nào có thể quarantine, record nào phải pending retry, và trường hợp nào buộc dừng partition/job để sửa code.
4. Giải thích tại sao lookup timeout không được chuyển thành `REFERENCE_NOT_FOUND` nếu chưa có câu trả lời hợp lệ từ reference store.
5. Thiết kế một parser Java 17 trả typed result cho data error, không bắt `Exception` toàn pipeline rồi ack.
6. Đề xuất bounded exponential backoff, jitter, retry budget, circuit breaker và giới hạn in-flight cho DB/reference.
7. Thiết kế operation ID/idempotent sink để khôi phục từ `COMMIT_UNKNOWN` không double count.
8. Chọn safe checkpoint của p0 nếu bản lỗi dữ liệu chưa ghi được vào quarantine nhưng các offset sau đã xử lý xong.
9. Thiết kế sửa bug correction và backfill để trừ đóng góp cũ/cộng đóng góp mới theo key-window chính xác.
10. Nêu watermark/allowed lateness policy cho late event sau khi partition idle, không sửa timestamp nguồn.
11. Thiết kế owner epoch/fencing để callback muộn từ worker cũ không được commit khi owner mới tiếp quản.
12. Lập bảng đối soát 1.000 logical records gồm SUCCESS, REJECTED, FAILED_DATA_QUARANTINED và UNPROCESSED; giải thích sự khác biệt với retry attempts.
13. Đề xuất ít nhất 12 fault injection tests từ parse, process, join, sink commit, DLQ, checkpoint, rebalance đến publish.
14. Đề xuất metric và cảnh báo cho data quality, bug rate, dependency latency, retry storm, commit unknown, source lag và state size.
15. Viết một *decision record* ngắn so sánh ba lựa chọn: bỏ record lỗi, dừng cả job, hoặc quarantine rồi đi tiếp; nêu khi nào mỗi lựa chọn hợp đồng cho phép.

**Tiêu chí hoàn thành:** một reviewer có thể chỉ ra **loại lỗi dựa trên bằng chứng nào, phạm vi nào bị ảnh hưởng, record nào đã có quyết định bền, record nào đang chờ, hành động retry/quarantine/fail có an toàn hay không, và làm sao chứng minh doanh thu sau recovery không mất hoặc nhân**.

## Ghi nhớ

**Lỗi dữ liệu, lỗi chương trình và lỗi hạ tầng có thể biểu hiện bằng những exception tương tự nhưng cần phản ứng khác nhau.** Lỗi dữ liệu được xác nhận theo contract thường cần reject/quarantine/repair; lỗi chương trình cần bảo vệ invariant, dừng phạm vi ảnh hưởng và sửa/replay; lỗi hạ tầng cần phân biệt tạm thời và dai dẳng, retry có giới hạn hoặc fail/pause. Khi không biết sink đã commit hay chưa, phải thừa nhận `COMMIT_UNKNOWN` và khôi phục bằng protocol idempotent/reconciliation.

Trong DATA_PROCESSING, phân loại lỗi phải đi cùng **trạng thái quyết định, durability, offset/checkpoint, keyed/window state, late-data policy, ownership/fencing và metric đối soát**. Không đánh đồng record bị filter đúng quy tắc với data error; không biến bug thành “bad input” để bỏ qua; không ack qua record chưa có tác động bền chỉ để pipeline trông nhanh hơn. **Một pipeline đáng tin không chỉ xử lý tình huống thành công, mà còn giải thích được vì sao lỗi xuất hiện, dữ liệu nào vẫn an toàn, hành động phục hồi nào phù hợp và kết quả cuối nào đã thật sự được công bố.**

