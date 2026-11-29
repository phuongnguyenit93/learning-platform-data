# Xác định đầu vào và đầu ra của từng công đoạn

> **Chương:** Thiết kế luồng  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chuyển một yêu cầu nghiệp vụ thành **chuỗi công đoạn có hợp đồng đầu vào/đầu ra** rõ ràng, thay vì mô tả pipeline bằng vài tên thao tác chung chung.
2. Chỉ ra tại mỗi công đoạn: **schema, grain (đơn vị bản ghi), khóa định danh, ngữ nghĩa thời gian, điều kiện đầu vào, bất biến đầu ra, cardinality, nhánh lỗi và người chịu trách nhiệm**.
3. Phân biệt **biến đổi một-một, lọc một-không, tách một-nhiều, join, loại trùng và tổng hợp nhiều-một**; dự đoán số bản ghi và khả năng mất hoặc nhân dữ liệu.
4. Dùng Java Collections và Stream API để diễn đạt một pipeline dữ liệu hữu hạn theo từng bước, rồi xác định phần cần bổ sung khi chạy batch, micro-batch hoặc streaming phân tán.
5. Thiết kế checkpoint, dữ liệu đến muộn, idempotency, khả năng truy vết và bộ kiểm thử để một công đoạn có thể được thay thế mà vẫn giữ đúng hợp đồng bàn giao.

## 2. Từ yêu cầu nghiệp vụ đến ranh giới các công đoạn

Giả sử nhóm phân tích cần **tổng số tiền giao dịch có trạng thái PAID theo tài khoản, theo từng phút xảy ra giao dịch, phân tách theo nhóm khách hàng**. Trong ví dụ, `PAID` được *giả định* là trạng thái được nghiệp vụ chấp thuận để tính chỉ số; hệ thống thật phải xác nhận rõ đây là tiền đặt hàng, tiền đã thu hay tiền đã quyết toán.

Đầu vào là các thông điệp thanh toán dạng thô. Một bảng tra cứu tài khoản cung cấp `segment`. Sau xử lý, đầu ra là các hàng tổng hợp mà dashboard có thể đọc.

~~~mermaid
flowchart LR
    S["Nguồn sự kiện\nRawPayment"] --> N["1. Chuẩn hóa\nPayment"]
    N --> V["2. Kiểm tra hợp lệ\nValidPayment"]
    V --> F["3. Lọc nghiệp vụ\nPaidPayment"]
    F --> D["4. Loại trùng\nUniquePayment"]
    D --> J["5. Join nhóm KH\nEnrichedPayment"]
    J --> A["6. Tổng hợp theo phút\nWindowTotal"]
    A --> O["7. Ghi kết quả\nServing table"]
    N -->|"Lỗi parse"| Q["Quarantine / DLQ"]
    V -->|"Vi phạm hợp đồng"| Q
    D -->|"Cùng ID khác nội dung"| Q
    J -->|"Không tìm được ánh xạ"| Q
    O -->|"Lỗi ghi tạm thời"| R["Retry có giới hạn"]
~~~

Sơ đồ là **thiết kế logic**. Trong một hệ thống sản xuất, ranh giới thực thi có thể khác: hai công đoạn được gộp vào cùng một job, một phép lọc được đẩy xuống nguồn, hay trạng thái loại trùng được duy trì trong kho riêng. Dù tối ưu thế nào, **điều kiện đầu vào và cam kết đầu ra phải giữ nguyên**.

### 2.1. Bộ dữ liệu mẫu có thể đối chiếu bằng tay

Mọi thời điểm trong bảng dưới là **UTC**; số tiền tính bằng **VND nguyên**.

| Dòng đến | eventId | paymentId | accountId | occurredAt | amountVnd | status | Diễn giải |
| --- | --- | --- | --- | --- | ---: | --- | --- |
| 1 | E101 | P01 | A | 10:00:10 | 120000 | PAID | Hợp lệ |
| 2 | E102 | P02 | A | 10:00:50 | 80000 | PAID | Hợp lệ |
| 3 | E103 | P03 | B | 10:01:03 | 50000 | PAID | Hợp lệ |
| 4 | E102 | P02 | A | 10:00:50 | 80000 | PAID | Gửi lặp cùng sự kiện |
| 5 | E104 | P04 | A | 10:01:25 | 70000 | PENDING | Không thuộc chỉ số |
| 6 | E105 | P05 | B | 10:01:40 | -10000 | PAID | Sai quy tắc số tiền |

Bảng tham chiếu `AccountSegment` có hai ánh xạ: **A → Retail**, **B → Wholesale**.

Kết quả mong đợi khi tính theo **thời gian giao dịch**:

| accountId | segment | windowStartUtc | totalAmountVnd |
| --- | --- | --- | ---: |
| A | Retail | 10:00:00 | 200000 |
| B | Wholesale | 10:01:00 | 50000 |

Quy tắc cửa sổ là `[10:00:00, 10:01:00)` và `[10:01:00, 10:02:00)`; đầu khoảng được lấy, cuối khoảng không được lấy. Bản E102 gửi lại chỉ được tính một lần; PENDING không được tính; tiền âm trong ví dụ bị cách ly. Khi thay đổi những giả định này, kết quả và hợp đồng phải được điều chỉnh.

## 3. Cấu trúc của một hợp đồng công đoạn

Một công đoạn có thể mô tả bằng bộ thông tin sau:

| Thành phần | Câu hỏi phải trả lời | Ví dụ |
| --- | --- | --- |
| **Tên và trách nhiệm** | Công đoạn làm đúng việc gì, ai sở hữu? | `NormalizePayment` chuyển kiểu và chuẩn hóa múi giờ |
| **Input schema** | Nhận kiểu dữ liệu nào, trường nào bắt buộc? | `RawPayment` có `amountVnd: string` |
| **Grain của input** | Một bản ghi biểu diễn đơn vị nào? | Một thông điệp được nguồn phát ra |
| **Khóa/phiên bản** | Dựa vào gì để nhận diện và sắp thứ tự? | `eventId`; nếu có cập nhật, thêm `paymentId + revision` |
| **Điều kiện trước (precondition)** | Consumer được quyền giả định điều gì? | Chuỗi thời gian tuân định dạng đã công bố |
| **Biến đổi được phép** | Đổi kiểu, lọc, tách, join hoặc tính toán gì? | Chuyển `amountVnd` sang `long` |
| **Output schema và grain** | Trả về kiểu gì, mỗi bản ghi mang nghĩa nào? | `Payment` với `Instant occurredAt` |
| **Điều kiện sau (postcondition)** | Điều gì đúng với mọi bản ghi thành công? | Không còn timestamp không phân tích được |
| **Cardinality** | Một đầu vào có thể tạo bao nhiêu đầu ra? | Chuẩn hóa thành công: 1→1; lỗi: 1→0 + thông báo lỗi |
| **Nhánh lỗi** | Bản ghi lỗi đi đâu, có retry không? | Parse lỗi → quarantine, giữ payload và nguyên nhân |
| **State, thời gian và đảm bảo** | Có lưu trạng thái, watermark, checkpoint không? | Dedup cần nhớ `eventId` đã xử lý |
| **Truy vết và chỉ số** | Kiểm chứng bằng gì? | Đếm vào/ra/lỗi, contract version, offset |

Hợp đồng này khác với mô tả hàm `input → output` đơn thuần. Nó còn xác định **ngữ nghĩa** và các trường hợp khi hàm không thể tạo đầu ra hợp lệ. Với pipeline nhiều bước, những điều này giúp phát hiện mâu thuẫn ngay trước khi triển khai.

### 3.1. Grain và cardinality là hai thông tin bắt buộc

**Grain** là ý nghĩa của *một hàng*: một lần giao sự kiện, một giao dịch hợp lệ, một dòng sản phẩm, một tài khoản hay một cửa sổ tổng hợp. **Cardinality** cho biết một bản ghi vào có thể sinh bao nhiêu bản ghi ra.

| Phép xử lý | Cardinality thường gặp | Nguy cơ |
| --- | --- | --- |
| Chuẩn hóa kiểu hoặc đổi tên trường | 1→1 khi hợp lệ | Làm mất đơn vị/múi giờ |
| Validation có quarantine | 1→1 thành công; 1→0 và ghi lỗi khi thất bại | Lặng lẽ bỏ dữ liệu |
| Filter | 1→0 hoặc 1→1 | Lọc sai trạng thái nghiệp vụ |
| Deduplication | Nhiều lần giao→một sự kiện logic | Nhầm bản cập nhật với sự kiện trùng |
| Flatten/explode mảng | 1→N | Nhân số dòng và tổng tiền |
| Join nhiều-một | 1→1 nếu tham chiếu duy nhất, đầy đủ | Thiếu khóa hoặc bảng tham chiếu trùng |
| Join một-nhiều | 1→N | Nhân giá trị ở phía 1 |
| Group/aggregate | N→1 cho mỗi khóa nhóm/cửa sổ | Mất nguồn gốc hoặc cộng trùng |

Một bước `join` không thể được ghi đơn giản là “giữ nguyên số bản ghi” nếu hợp đồng **không bảo đảm tính duy nhất** của phía được join. Một bước `groupBy` không thể được mô tả là “giữ nguyên khóa giao dịch” vì đầu ra đã chuyển grain sang **khóa nhóm**.

### 3.2. Ranh giới kiểu dữ liệu và ranh giới tin cậy

Tên các kiểu logic gợi ý mức bảo đảm sau từng công đoạn:

~~~text
RawPayment
  -- normalize -->
Payment
  -- validate -->
ValidPayment
  -- filter PAID -->
PaidPayment
  -- dedup -->
UniquePayment
  -- join -->
EnrichedPayment
  -- aggregate -->
WindowTotal
~~~

Đây là **tên kiểu logic trong tài liệu hợp đồng**; không bắt buộc tạo bảy class Java thật. Điều cần giữ là: một consumer của `ValidPayment` có thể tin rằng trường bắt buộc, số tiền và trạng thái đã được kiểm tra; một consumer của `UniquePayment` có thể tin rằng **các bản phát lại nằm trong phạm vi dedup đã cam kết** không còn xuất hiện hai lần.

Nếu cùng một bản ghi `Payment` được truyền qua mọi bước nhưng không ghi rõ mức bảo đảm của nó, lập trình viên rất dễ kiểm tra trùng hoặc kiểm tra null lặp lại, hoặc nguy hiểm hơn là **bỏ sót kiểm tra**.

## 4. Viết hợp đồng cho từng công đoạn của pipeline mẫu

### 4.1. Công đoạn 0 — Đọc dữ liệu nguồn

**Input:** thông điệp thô từ topic, file hoặc API; gồm payload và thông tin nguồn như `sourceSystem`, `partition`, `offset`, `ingestedAt`, `schemaVersion`.

**Output:** `RawPayment` còn giữ giá trị theo định dạng nguồn (ví dụ số tiền và thời gian dạng chuỗi), cùng metadata có thể giúp đọc lại hoặc truy vết. **Grain:** một lần giao thông điệp.

Trách nhiệm của bước đọc là xác định **phạm vi dữ liệu đã đọc**, ghi nhận vị trí nguồn và xử lý lỗi truyền tải. Nó không được tự quyết định rằng `PENDING` tương đương `PAID` hay lấy thời gian nhận làm thời gian giao dịch khi yêu cầu nghiệp vụ không như vậy.

**Các điều kiện cần thống nhất:** nguồn có đảm bảo thứ tự trong từng partition không; có phát lại sau lỗi không; snapshot có bị thay đổi trong khi đọc không; producer thông báo phiên bản schema ra sao; giới hạn kích thước payload là gì?

### 4.2. Công đoạn 1 — Chuẩn hóa (normalize)

**Input:** `RawPayment(eventId, paymentId, accountId, occurredAt: string, amountVnd: string, status: string)`.

**Output thành công:** `Payment(eventId, paymentId, accountId, occurredAt: Instant, amountVnd: long, status: enum/string chuẩn)`. Bản ghi phải giữ định danh và ngữ nghĩa của sự kiện nguồn.

**Biến đổi cho phép:** cắt khoảng trắng được quy định; chuẩn hóa chữ hoa của `status`; parse thời điểm ISO-8601 có offset rõ ràng về `Instant`; parse số nguyên VND. Không chuyển đổi giá tiền theo một tỷ giá tự chọn; không gán thời điểm máy chủ nếu thiếu `occurredAt`.

**Cardinality:** 1→1 nếu parse thành công; bản ghi lỗi parse được đưa sang `ParseError`. Ví dụ nguồn gửi `amountVnd="abc"` thì không nên âm thầm biến thành 0.

**Điều kiện sau:** trường thời gian và số tiền đã có kiểu dữ liệu mà công đoạn tiếp theo có thể xử lý; vẫn cần validation nghiệp vụ riêng.

### 4.3. Công đoạn 2 — Kiểm tra hợp lệ (validate)

**Input:** `Payment` đã parse thành công.

**Output thành công:** `ValidPayment` thỏa các ràng buộc đã công bố: ID không rỗng, `amountVnd > 0` cho loại thanh toán mẫu, `status ∈ {PAID, PENDING}`, `occurredAt` hợp lệ.

**Đầu ra lỗi:** `ValidationError` chứa `eventId` nếu có, vị trí nguồn, field gây lỗi, mã lỗi, phiên bản hợp đồng và dữ liệu gốc được bảo vệ theo quy định. Dữ liệu sai có thể vào **quarantine/DLQ** để sửa hoặc điều tra.

**Cardinality:** 1→1 hoặc 1→0 + một biên bản lỗi. **Không retry vô hạn** với lỗi do dữ liệu vốn không hợp lệ; retry chỉ thích hợp cho nguyên nhân tạm thời có thể phục hồi.

Ví dụ E105 có `amountVnd=-10000`, dù parse được thành `long`, vẫn thất bại ở bước này. Điều đó minh họa ranh giới giữa **đúng kiểu** và **đúng nghiệp vụ**.

### 4.4. Công đoạn 3 — Lọc theo quy tắc nghiệp vụ (filter)

**Input:** `ValidPayment`, đã được chứng thực rằng `status` nằm trong miền giá trị hợp lệ.

**Output:** `PaidPayment` chỉ có `status=PAID`. PENDING bị loại **khỏi chỉ số này**, không có nghĩa bản ghi nguồn bị xóa hoặc bị kết luận là lỗi.

**Cardinality:** 1→0 hoặc 1→1. **Bất biến:** mọi output đều là PAID; không thay đổi `amountVnd` và `occurredAt` của bản ghi được giữ.

Ví dụ E104 hợp lệ về schema nhưng không được tính vào phép tổng vì trạng thái PENDING. Nhờ phân biệt validation với filter, biểu đồ vận hành có thể báo **“1 record bị loại bởi nghiệp vụ”** thay vì gộp nhầm vào “record lỗi”.

### 4.5. Công đoạn 4 — Loại trùng (deduplicate)

**Input:** `PaidPayment`, có `eventId` do nguồn cung cấp.

**Output:** `UniquePayment` gồm một bản đại diện cho mỗi **sự kiện logic** trong phạm vi thời gian/khóa đã cam kết. Trong ví dụ, E102 xuất hiện hai lần với **nội dung giống nhau**, nên chỉ một bản tiếp tục sang bước join.

**Các quyết định bắt buộc của hợp đồng:**

- **Khóa dedup:** `eventId`, hay cặp `(source, eventId)` nếu ID chỉ duy nhất trong một nguồn? Không tự coi `paymentId` là khóa delivery.
- **Phạm vi thời gian:** nhớ ID trong bao lâu, có đủ để chịu các lần replay muộn không?
- **Xung đột:** hai bản cùng ID nhưng khác `amountVnd` hoặc `occurredAt` phải **báo xung đột**, không tùy tiện lấy bản đầu/cuối.
- **Bản cập nhật:** nếu một `paymentId` có nhiều `revision` hợp lệ, đây không phải lỗi gửi trùng; cần công đoạn versioning/upsert hoặc logic điều chỉnh riêng.
- **Tính bền vững:** trong streaming, dedup phải lưu state và khôi phục nhất quán với offset/checkpoint.

**Cardinality:** N lần giao trùng → 1 sự kiện; E102 làm giảm số bản ghi từ **4 xuống 3** ở công đoạn này.

### 4.6. Công đoạn 5 — Join dữ liệu tham chiếu (enrich)

**Input chính:** `UniquePayment`; **input phụ:** bảng `AccountSegment(accountId, segment, validFrom, validTo?)` hoặc snapshot đã được chỉ định.

**Output:** `EnrichedPayment` có đầy đủ thuộc tính gốc và `segment`. Với tập mẫu: A → Retail, B → Wholesale.

**Hợp đồng cần làm rõ:**

1. **Khóa join:** `accountId` chính xác, có hay không chuẩn hóa case/tenant.
2. **Cardinality:** mỗi `accountId` ở mốc thời gian cần **một** nhóm khách hàng; nếu bảng tham chiếu có hai dòng cùng hiệu lực, phải xử lý xung đột, không nhân đôi giao dịch.
3. **Ngữ nghĩa thời gian:** lấy `segment` *hiện hành* hay *tại thời điểm occurredAt*? Nếu báo cáo lịch sử theo phân nhóm lúc giao dịch, cần **temporal/as-of join**.
4. **Thiếu ánh xạ:** chờ bảng tham chiếu, gán `UNKNOWN` theo quy tắc, cách ly, hoặc chuyển sang nhánh xử lý riêng; phải có quyết định nghiệp vụ trước khi triển khai.
5. **Độ mới của bảng tham chiếu:** dùng snapshot nào, bao lâu refresh, cách chạy lại nếu ánh xạ thay đổi.

**Cardinality kỳ vọng:** 1→1 khi tra cứu đầy đủ và duy nhất. Nếu input có 3 giao dịch mà output thành 5 vì bảng tham chiếu bị nhân bản, kết quả tổng sẽ sai.

### 4.7. Công đoạn 6 — Gom nhóm và tổng hợp theo cửa sổ (aggregate)

**Input:** `EnrichedPayment` với số tiền VND, `accountId`, `segment` và `occurredAt`.

**Khóa nhóm:** `(accountId, segment, windowStartUtc)`. **Cửa sổ:** tumbling window dài một phút, xác định bằng **event time** `occurredAt`, khoảng nửa mở `[start, end)`.

**Output:** `WindowTotal(accountId, segment, windowStartUtc, totalAmountVnd, outputRevision?)`. **Grain:** một kết quả cho mỗi khóa nhóm/cửa sổ, có thể được phát lại dưới revision mới nếu cho phép sửa số liệu.

**Biến đổi:** tổng `amountVnd` của các giao dịch hợp lệ và duy nhất trong cùng nhóm. Ví dụ A/Retail lúc 10:00 có 120000 + 80000 = 200000; B/Wholesale lúc 10:01 có 50000.

**Cardinality:** N giao dịch→một kết quả cho **mỗi nhóm**; không thể đếm “số giao dịch” bằng “số hàng output”.

**State và thời gian:** trong batch có thể tính từ snapshot đã chốt; trong streaming phải giữ tổng tích lũy theo khóa. Watermark và chính sách cho phép đến muộn quyết định khi nào phát/chốt kết quả và xử lý sửa đổi. **Watermark không bảo đảm** mọi sự kiện cũ đã đến. Nếu sự kiện tới muộn sau khi đã công bố, công đoạn cần hợp đồng cho correction hoặc luồng đối soát/backfill.

### 4.8. Công đoạn 7 — Ghi kết quả (sink)

**Input:** `WindowTotal` cùng metadata như `contractVersion`, `sourceSnapshot/offsetRange`, `jobRunId` hoặc `checkpointId` và `outputRevision` khi cần.

**Output nghiệp vụ:** dòng có thể truy vấn trong bảng/dashboard theo khóa xác định. Hợp đồng phải ghi rõ **upsert theo khóa nhóm**, hay append event kết quả có revision, hay chốt partition bất biến. Đừng giả định mọi sink đều xử lý việc phát lại an toàn.

**Đảm bảo cần quyết định:**

- Khi ghi thành công nhưng consumer chết trước checkpoint, thông điệp có thể được đọc lại. Sink phải chịu được **ghi lặp**, ví dụ **upsert idempotent theo khóa và revision** hoặc giao dịch phù hợp.
- Khi ghi thất bại do mạng, dùng retry có backoff và giới hạn; nếu không thể ghi, chuyển trạng thái lỗi và **không xác nhận đã xử lý thành công**.
- Nếu báo cáo có bản tạm thời và bản cuối, cần định nghĩa trạng thái `PRELIMINARY/FINAL/CORRECTED` hoặc revision. Đừng tự công bố bản tạm thời là đã chốt.
- Nếu sink chỉ hỗ trợ thao tác “cộng thêm”, replay có thể làm tổng tăng hai lần; cần giao dịch hoặc cơ chế kiểm soát lần ghi.

**Điều kiện sau:** người đọc thấy đúng bản kết quả theo khóa/revision đã cam kết, kèm trạng thái dữ liệu và khả năng truy vết.

## 5. Bảng hợp đồng bàn giao giữa các công đoạn

Bảng sau có thể dùng làm **tài liệu rà soát thiết kế** trước khi viết Java hoặc SQL.

| Ranh giới | Đầu vào | Đầu ra thành công | Bất biến / kiểm tra |
| --- | --- | --- | --- |
| Source → Normalize | `RawPayment`, metadata nguồn | `Payment` đã parse và chuẩn hóa | Giữ `eventId`; thời gian có offset rõ; parse lỗi tách riêng |
| Normalize → Validate | `Payment` có kiểu | `ValidPayment` | ID không rỗng; tiền dương; trạng thái hợp lệ |
| Validate → Filter | `ValidPayment` | `PaidPayment` | Chỉ PAID, không thay đổi tiền và event time |
| Filter → Dedup | `PaidPayment` | `UniquePayment` | Một event logic/ID; cùng ID khác payload báo xung đột |
| Dedup → Join | `UniquePayment` và snapshot tài khoản | `EnrichedPayment` | Một segment phù hợp cho mỗi giao dịch; không nhân hàng |
| Join → Aggregate | `EnrichedPayment` | `WindowTotal` | Tổng theo khóa và phút UTC, có chính sách dữ liệu muộn |
| Aggregate → Sink | `WindowTotal` + revision/provenance | Bảng kết quả | Ghi idempotent; biết trạng thái publish/checkpoint |

**Ví dụ hợp đồng dưới dạng tài liệu cấu trúc:** đây chỉ là bản minh họa thiết kế, không phải YAML metadata bài học hay cấu hình của framework cụ thể.

~~~yaml
stage: aggregate-payment-per-minute
owner: data-processing
contractVersion: 1
inputs:
  payments:
    type: EnrichedPayment
    grain: one-unique-paid-event
    required: [eventId, accountId, segment, occurredAt, amountVnd]
    assumptions:
      - validated-and-deduplicated
      - amount-is-positive-VND-integer
      - segment-joined-uniquely
time:
  eventTimeField: occurredAt
  timezone: UTC
  window: tumbling-1-minute
  lateEventPolicy: business-approved-correction-or-backfill
output:
  type: WindowTotal
  grain: one-account-segment-minute-window
  key: [accountId, segment, windowStartUtc]
  fields: [accountId, segment, windowStartUtc, totalAmountVnd, outputRevision]
  writeSemantics: idempotent-versioned-upsert
invariants:
  - amount-sum-conserved-within-eligible-events
  - no-unapproved-join-multiplication
  - replay-does-not-increase-final-total
errors:
  invalid-input: quarantine-with-lineage
  state-failure: restore-from-consistent-checkpoint
observability:
  - input-records
  - emitted-windows
  - rejected-records
  - processing-lag
  - corrected-windows
~~~

Trong hệ thống thật, các giá trị `lateEventPolicy`, thời gian lưu state, ngưỡng lag, loại transaction và schema output phải được xác định **cụ thể**, không thể chỉ ghi tên chính sách chung rồi xem như đã đủ để vận hành.

## 6. Kiểm tra số bản ghi qua từng ranh giới

Trên bộ dữ liệu ở mục 2:

| Công đoạn | Số vào | Số ra thành công | Số không đi tiếp | Nguyên nhân |
| --- | ---: | ---: | ---: | --- |
| Đọc nguồn | 6 | 6 | 0 | Tất cả đã được đọc thành công |
| Chuẩn hóa | 6 | 6 | 0 | Tất cả parse được |
| Validation | 6 | 5 | 1 | E105 có số tiền âm |
| Lọc `PAID` | 5 | 4 | 1 | E104 có status PENDING |
| Loại trùng | 4 | 3 | 1 | Bản gửi lại E102 |
| Join segment | 3 | 3 | 0 | A và B có ánh xạ duy nhất |
| Tổng hợp | 3 | 2 nhóm | — | Ba giao dịch gom thành hai cửa sổ |
| Ghi sink | 2 nhóm | 2 dòng đích | 0 | Upsert thành công |

Ở **những bước một-một hoặc loại bỏ bản ghi**, ta có thể đối chiếu:

~~~text
6 bản ghi nguồn
= 1 bản ghi không hợp lệ
+ 1 bản ghi hợp lệ nhưng không thuộc chỉ số
+ 1 bản giao trùng
+ 3 sự kiện hợp lệ, duy nhất, được tính
~~~

Ở bước **tổng hợp**, không dùng phép so sánh số hàng vào bằng số hàng ra; phải đối soát theo **giá trị**, **khóa nhóm** và **số thành phần**:

~~~text
3 sự kiện được tính
= 2 sự kiện của A/Retail trong phút 10:00
+ 1 sự kiện của B/Wholesale trong phút 10:01

Tổng tiền trước aggregate = 120000 + 80000 + 50000 = 250000 VND
Tổng tiền các nhóm output = 200000 + 50000 = 250000 VND
~~~

Những phương trình trên chỉ đúng trong điều kiện của bài: dữ liệu nguồn đã được phân lớp đầy đủ, không còn nhánh chưa thống kê, join không nhân hàng, và mỗi giao dịch được tính đúng một lần. Nếu có `explode` hoặc join một-nhiều hợp lệ, phải đối chiếu theo **đúng grain** thay vì so sánh số hàng trực tiếp.

## 7. Ví dụ Java 17 với hợp đồng đầu vào/đầu ra tách bạch

Chương trình sau mô phỏng pipeline trên **một tập dữ liệu hữu hạn**. Các record là cấu trúc dữ liệu nội bộ; từng danh sách và map thể hiện ranh giới của một công đoạn. Ví dụ giữ lại các đầu ra trung gian để việc kiểm tra và đối soát dễ hiểu.

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Collectors;

public class StageContractsExample {
    // Input: bản ghi đã được giải mã khỏi phương tiện truyền.
    record RawPayment(
        String eventId, String paymentId, String accountId,
        String occurredAt, String amountVnd, String status
    ) {}

    // Sau normalize: số tiền và thời gian đã có kiểu cụ thể.
    record Payment(
        String eventId, String paymentId, String accountId,
        Instant occurredAt, long amountVnd, String status
    ) {}

    // Sau enrich: bổ sung nhóm khách hàng.
    record EnrichedPayment(Payment payment, String segment) {}

    // Sau aggregate: một hàng cho mỗi khóa nhóm và phút.
    record WindowKey(String accountId, String segment, Instant minuteStartUtc) {}

    static String trimOrEmpty(String text) {
        return text == null ? "" : text.strip();
    }

    static Payment normalize(RawPayment raw) {
        return new Payment(
            trimOrEmpty(raw.eventId()),
            trimOrEmpty(raw.paymentId()),
            trimOrEmpty(raw.accountId()),
            Instant.parse(trimOrEmpty(raw.occurredAt())),
            Long.parseLong(trimOrEmpty(raw.amountVnd())),
            trimOrEmpty(raw.status()).toUpperCase(Locale.ROOT)
        );
    }

    static boolean valid(Payment p) {
        return !p.eventId().isEmpty()
            && !p.paymentId().isEmpty()
            && !p.accountId().isEmpty()
            && p.amountVnd() > 0
            && (p.status().equals("PAID") || p.status().equals("PENDING"));
    }

    static Map<String, Payment> deduplicate(List<Payment> payments) {
        Map<String, Payment> uniqueByEvent = new LinkedHashMap<>();
        for (Payment payment : payments) {
            Payment prior = uniqueByEvent.putIfAbsent(payment.eventId(), payment);
            // Nếu hai bản dùng chung eventId nhưng khác nội dung, không được
            // tùy ý chọn một để cộng vào kết quả nghiệp vụ.
            if (prior != null && !prior.equals(payment)) {
                throw new IllegalStateException(
                    "Conflicting eventId: " + payment.eventId()
                );
            }
        }
        return uniqueByEvent;
    }

    public static void main(String[] args) {
        List<RawPayment> input = List.of(
            new RawPayment("E101", "P01", "A",
                "2026-11-29T10:00:10Z", "120000", "PAID"),
            new RawPayment("E102", "P02", "A",
                "2026-11-29T10:00:50Z", "80000", "PAID"),
            new RawPayment("E103", "P03", "B",
                "2026-11-29T10:01:03Z", "50000", "PAID"),
            new RawPayment("E102", "P02", "A",
                "2026-11-29T10:00:50Z", "80000", "PAID"),
            new RawPayment("E104", "P04", "A",
                "2026-11-29T10:01:25Z", "70000", "PENDING"),
            new RawPayment("E105", "P05", "B",
                "2026-11-29T10:01:40Z", "-10000", "PAID")
        );

        // 1. Normalize. Lỗi parse đi vào nhánh quarantine.
        List<Payment> normalized = new ArrayList<>();
        List<String> quarantine = new ArrayList<>();
        for (RawPayment raw : input) {
            try {
                normalized.add(normalize(raw));
            } catch (RuntimeException ex) {
                quarantine.add(raw.eventId() + ": parse failed");
            }
        }

        // 2. Validate. Dữ liệu parse được vẫn có thể sai nghiệp vụ.
        List<Payment> validPayments = new ArrayList<>();
        for (Payment p : normalized) {
            if (valid(p)) {
                validPayments.add(p);
            } else {
                quarantine.add(p.eventId() + ": invalid payment");
            }
        }

        // 3. Filter. PENDING hợp lệ nhưng không thuộc chỉ số này.
        List<Payment> paid = validPayments.stream()
            .filter(p -> p.status().equals("PAID"))
            .toList();

        // 4. Dedup. Bản E102 trùng được giữ đúng một lần.
        Map<String, Payment> unique = deduplicate(paid);

        // 5. Join với snapshot tham chiếu duy nhất theo accountId.
        Map<String, String> segmentByAccount = Map.of(
            "A", "Retail", "B", "Wholesale"
        );
        List<EnrichedPayment> enriched = unique.values().stream()
            .map(payment -> {
                String segment = segmentByAccount.get(payment.accountId());
                if (segment == null) {
                    throw new IllegalStateException(
                        "Missing segment: " + payment.accountId()
                    );
                }
                return new EnrichedPayment(payment, segment);
            })
            .toList();

        // 6. Tổng hợp theo event time, phút UTC.
        // Math.addExact giúp phát hiện tràn long thay vì cộng sai âm thầm.
        Map<WindowKey, Long> totals = enriched.stream()
            .collect(Collectors.groupingBy(
                ep -> new WindowKey(
                    ep.payment().accountId(),
                    ep.segment(),
                    ep.payment().occurredAt()
                        .truncatedTo(ChronoUnit.MINUTES)
                ),
                Collectors.reducing(
                    0L,
                    ep -> ep.payment().amountVnd(),
                    Math::addExact
                )
            ));

        // 7. Bản demo in kết quả; production sẽ dùng sink idempotent.
        System.out.printf(
            "raw=%d normalized=%d valid=%d paid=%d unique=%d "
                + "enriched=%d windows=%d quarantined=%d%n",
            input.size(), normalized.size(), validPayments.size(),
            paid.size(), unique.size(), enriched.size(),
            totals.size(), quarantine.size()
        );
        totals.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<WindowKey, Long> e) ->
                    e.getKey().minuteStartUtc())
                .thenComparing(e -> e.getKey().accountId()))
            .forEach(e -> System.out.printf(
                "%s | %s | %s | %d%n",
                e.getKey().accountId(),
                e.getKey().segment(),
                e.getKey().minuteStartUtc(),
                e.getValue()
            ));
    }
}
~~~

Kết quả mong đợi:

~~~text
raw=6 normalized=6 valid=5 paid=4 unique=3 enriched=3 windows=2 quarantined=1
A | Retail | 2026-11-29T10:00:00Z | 200000
B | Wholesale | 2026-11-29T10:01:00Z | 50000
~~~

### 7.1. Các giới hạn cố ý của mã minh họa

- `java.util.stream.Stream` trong ví dụ xử lý **collection hữu hạn trong JVM**. Nó không tự đảm bảo offset, checkpoint, backpressure, watermark hay exactly-once trong hệ thống streaming.
- Đây là ví dụ **một snapshot dữ liệu**: các sự kiện đã tới đầy đủ trong đầu vào. Mã chưa xử lý **dữ liệu đến muộn, phiên bản cập nhật giao dịch hoặc hoàn tiền**. Các trường hợp đó cần hợp đồng nghiệp vụ và state bổ sung.
- `normalize` và `valid` được tách để người học quan sát rõ **parse/đổi kiểu** khác **validation**. Với dữ liệu sản xuất, lỗi phải giữ metadata nguồn và mã lỗi chi tiết theo quy định, thay vì chỉ tạo một chuỗi thông báo.
- Dedup dùng map **trong bộ nhớ một lần chạy**. Khả năng phát lại sau restart cần lưu trạng thái bền vững và thời gian giữ khóa dedup phù hợp.
- Ví dụ **dừng job** nếu hai bản có cùng ID nhưng khác payload hoặc join thiếu ánh xạ. Một pipeline production thường phải chuyển bản ghi sang nhánh cách ly hoặc phát cảnh báo theo chính sách được phê duyệt.
- Kết quả ví dụ được **in ra stdout**, chưa được ghi vào sink thật. Khi dùng sink, phải xác định khóa, revision, giao dịch, retry và cách xử lý ghi lặp.
- Mã gộp theo `segment` từ snapshot hiện tại. Nếu yêu cầu **nhóm khách hàng tại thời điểm giao dịch**, tham chiếu phải hỗ trợ phiên bản hiệu lực theo thời gian.
- Với các nhóm có hàng triệu sự kiện, phải kiểm soát tràn số, kích thước state và khả năng phân vùng; `Math.addExact` phát hiện overflow nhưng tự nó không giải quyết được phạm vi giá trị.

Điểm học quan trọng là **người nhận mỗi danh sách không phải đoán danh sách đã trải qua các kiểm tra nào**. Tên ranh giới và bất biến giúp thiết kế kiểm thử cục bộ, gắn trách nhiệm rõ ràng và phát hiện lỗi nhanh.

## 8. Hợp đồng khác nhau thế nào giữa batch, micro-batch và streaming?

**Hợp đồng nghiệp vụ** về `PAID`, `amountVnd`, dedup, join và cửa sổ cần thống nhất; **hợp đồng thực thi** bổ sung các đảm bảo riêng của từng cách chạy.

| Nội dung | Batch | Micro-batch | Streaming liên tục |
| --- | --- | --- | --- |
| Phạm vi input | Snapshot/tệp/phân vùng chốt rõ ràng | Dòng đến được chia thành các lô nhỏ | Dòng sự kiện có thể không kết thúc |
| Ranh giới xử lý | Một job trên tập hữu hạn | Lần chạy có batch ID và offsets | Sự kiện + trạng thái cập nhật liên tục |
| Dedup | Có thể giữ tập ID trong phạm vi job hoặc truy vấn | State dedup phải tồn tại qua lô | State bền vững qua event/restart |
| Join | Snapshot hoặc bảng tham chiếu đã chốt | Dữ liệu hai phía có thể nằm ở các lô khác nhau | Temporal/stream-stream join với thời gian giữ state |
| Cửa sổ | Tính trên snapshot với phạm vi thời gian | Cửa sổ nghiệp vụ có thể qua nhiều lô | Watermark, trạng thái cửa sổ, late events |
| Khôi phục | Chạy lại job/partition theo nguồn cố định | Replay batch từ checkpoint/offset | Replay event log + phục hồi state |
| Ghi đích | Ghi có phiên bản hoặc thay partition an toàn | Upsert/transaction và checkpoint nhất quán | Idempotent sink hoặc giao dịch theo khả năng nền tảng |

### 8.1. Đừng nhầm lô thực thi với cửa sổ nghiệp vụ

Micro-batch xử lý một nhóm thông điệp **nhận trong khoảng vận hành**, chẳng hạn 2 giây. Cửa sổ nghiệp vụ `[10:00, 10:01)` nhóm sự kiện theo **occurredAt**. Một cửa sổ có thể nhận sự kiện từ nhiều micro-batch; một micro-batch cũng có thể chứa nhiều phút event time.

Nếu ghi tổng sau từng micro-batch, công đoạn sink phải biết kết quả là **giá trị tích lũy để upsert** hay **delta để cộng**. Nhầm hai loại này tạo ra lỗi cộng đôi rất khó phát hiện.

### 8.2. Metadata dùng để giữ tính nhất quán khi chạy phân tán

Ít nhất cần xem xét:

- **`sourcePartition` / `sourceOffset` / `snapshotId`:** xác định chính xác phạm vi đã đọc.
- **`eventId`, `paymentId`, `revision`:** phân biệt lần giao trùng và cập nhật hợp lệ.
- **`eventTime`, `ingestedAt`, `processedAt`:** xác định cửa sổ và đo độ trễ, tránh trộn lẫn thời điểm nghiệp vụ với giờ nhận.
- **`contractVersion` / `schemaVersion`:** để áp dụng đúng logic chuyển đổi và kiểm chứng sau khi nguồn đổi định dạng.
- **`checkpointId` / `batchId` / `runId` / `outputRevision`:** giúp khôi phục, đối soát và xử lý ghi lại kết quả.

Không phải mọi metadata phải trở thành cột trong mỗi bảng dữ liệu cuối; có thể lưu ở manifest, state hoặc hệ thống lineage. Nhưng **phải có cách truy vết từ output về phạm vi input thực sự đã đóng góp**.

### 8.3. Backpressure và điều tiết tải

Nếu nguồn phát **10.000 sự kiện/giây** còn pipeline chỉ xử lý **7.000 sự kiện/giây**, backlog tăng khoảng **3.000 sự kiện/giây** khi tốc độ giữ nguyên. Một công đoạn join chậm hoặc một tài khoản có quá nhiều giao dịch có thể tạo điểm nghẽn.

Cần xác định tại mỗi ranh giới: giới hạn hàng đợi, năng lực xử lý, kích thước batch tối đa, cách tăng số consumer/partition, chính sách retry và giới hạn bộ nhớ/state. **Không được tự làm rơi dữ liệu tài chính** để giảm tải nếu hợp đồng không cho phép. Độ trễ tích lũy và kích thước hàng đợi là tín hiệu trực tiếp để vận hành backpressure.

## 9. Thiết kế các nhánh lỗi như những đầu ra chính thức

Chỉ ghi một mũi tên “happy path” là chưa đủ. Mỗi công đoạn có thể có **nhiều cổng đầu ra**:

~~~mermaid
flowchart TD
    I["Stage input + source metadata"] --> C{"Kiểm tra theo hợp đồng"}
    C -->|"Hợp lệ"| O["Success output"]
    C -->|"Lỗi dữ liệu cố định"| Q["Quarantine + reason"]
    C -->|"Lỗi phụ thuộc tạm thời"| R["Retry có giới hạn + backoff"]
    R --> C
    R -->|"Hết khả năng retry"| F["Incident / failed batch"]
~~~

Ví dụ:

| Nguyên nhân | Đầu ra phù hợp | Có retry tự động? |
| --- | --- | --- |
| `occurredAt` sai định dạng | `ParseError` / quarantine | Thường không, trừ khi nguồn được sửa |
| `amountVnd` âm theo hợp đồng mẫu | `ValidationError` / quarantine | Không retry nguyên dữ liệu hỏng |
| `PENDING` không thuộc metric | Filtered count / nhánh quan sát | Không phải lỗi |
| Trùng `eventId`, cùng payload | Dedup metric | Không tạo thêm kết quả |
| Trùng `eventId`, khác payload | Conflict record / cảnh báo | Cần phân xử; không chọn ngẫu nhiên |
| Không có segment | Quarantine, chờ join hoặc `UNKNOWN` theo hợp đồng | Có thể chờ tham chiếu được bổ sung |
| Sink timeout | Retry/backoff và kiểm soát lần ghi | Có, với cơ chế idempotent |
| Checkpoint bị hỏng | Fail/recovery theo thiết kế state backend | Không được báo xử lý thành công tùy tiện |

Một bản ghi trong quarantine nên giữ **vị trí nguồn, mã lỗi, phiên bản hợp đồng, thời điểm và định danh để phát lại an toàn**. Không cần log toàn bộ dữ liệu nhạy cảm; việc lưu payload thô và quyền truy cập phải theo chính sách bảo vệ dữ liệu của hệ thống.

## 10. Kiểm thử từng hợp đồng và kiểm thử xuyên công đoạn

### 10.1. Contract test theo bước

| Công đoạn | Input kiểm thử | Điều cần xác nhận |
| --- | --- | --- |
| Normalize | `amountVnd=" 80000 "`, thời gian có `Z` | Parse đúng 80000 và `Instant` |
| Normalize | `occurredAt="not-a-time"` | Đi nhánh lỗi parse, không sinh Payment sai |
| Validate | `amountVnd=-10000` | Bị cách ly, không lọt vào lọc/tổng hợp |
| Filter | `status=PENDING` hợp lệ | Không vào metric, vẫn thống kê filtered |
| Dedup | Hai lần giao E102 giống nhau | Chỉ một UniquePayment |
| Dedup | E102 cùng ID nhưng khác tiền | Có cảnh báo/xung đột, không chọn bừa |
| Join | A có đúng một segment | EnrichedPayment giữ đúng số tiền và event time |
| Join | Một tài khoản có hai segment cùng hiệu lực | Không nhân đôi record; phát hiện cardinality |
| Aggregate | E101 + E102 của A trong cùng phút | Tổng đúng 200000 VND |
| Aggregate | E103 của B thuộc phút 10:01 | Không trộn vào phút 10:00 |
| Sink | Ghi xong nhưng crash trước checkpoint | Replay không tạo kết quả cộng đôi |
| End-to-end | Sáu dòng mẫu ban đầu | 2 dòng output, 1 invalid, 1 filtered, 1 duplicate |

**Contract test** nên chỉ dùng những bảo đảm mà upstream thực sự cam kết. Nếu upstream cho phép trường `segment` thiếu, downstream không thể tự ghi “luôn có segment” trừ khi công đoạn join bổ sung một chính sách rõ ràng.

### 10.2. Bộ bất biến end-to-end

Một số bất biến quan trọng:

1. **Phân loại đầy đủ ở bước một-một/lọc:** input = success + rejected/filtered/duplicate theo từng lý do, nếu mọi bản ghi đều đi qua đúng một nhánh.
2. **Bảo toàn định danh:** các bước chỉ chuẩn hóa, validate hoặc enrich không được tự thay `eventId` hay `paymentId`.
3. **Bảo toàn tổng tiền đủ điều kiện:** sau khi loại bản không hợp lệ, không thuộc metric và trùng, tổng tiền đầu vào hợp lệ bằng tổng tiền kết quả nếu join một-một và không có phép biến đổi tiền khác.
4. **Bảo toàn ngữ nghĩa thời gian:** nếu metric theo `eventTime`, mọi công đoạn phải duy trì `occurredAt` hoặc phiên bản chuyển đổi tương đương; không lặng lẽ thay bằng processing time.
5. **Không nhân bởi join:** với join nhiều-một có khóa tham chiếu duy nhất, output record count bằng input record count khi mọi khóa đều được tìm thấy.
6. **Replay nhất quán:** cùng snapshot đầu vào, cùng version hợp đồng và cùng dữ liệu tham chiếu phải tạo cùng kết quả cuối; trong streaming, khôi phục từ checkpoint không cộng đôi.
7. **Giới hạn tài nguyên:** những công đoạn có trạng thái hoặc mở rộng N bản ghi từ một bản ghi phải có ràng buộc kích thước, TTL hoặc chính sách backpressure phù hợp.

### 10.3. Những câu hỏi phải giải quyết trước khi bàn giao pipeline

- Tên và ngữ nghĩa của từng field có đủ để người nhận phân biệt **giá trị gốc, giá trị chuẩn hóa và giá trị suy ra** không?
- Chúng ta biết **một record output đại diện cho cái gì** sau mỗi bước chưa?
- Khóa định danh, dedup và phiên bản nghiệp vụ có bị nhầm thành một khóa duy nhất không?
- Một bản ghi bị loại, sai hoặc đến muộn được **đếm, lưu và xử lý** thế nào?
- Có kiểm tra được **số lượng và tổng giá trị** trước/sau join hoặc explode không?
- Khi một bước thay đổi schema, metric hoặc cách tính, contract version và các downstream đã được cập nhật chưa?
- Nếu worker dừng giữa hai thao tác ghi/checkpoint, có cách kiểm chứng và phục hồi để không mất hoặc cộng đôi kết quả không?

## 11. Bài tập vận dụng

**Bài 1 — Xác định grain.** Pipeline nhận JSON đơn hàng có mảng `items[]`. Trước `flatMap`, một bản ghi là một đơn; sau `flatMap`, mỗi bản ghi là gì? Chuyện gì xảy ra nếu đếm đơn bằng `count()` trên kết quả?

**Đáp án:** Sau `flatMap`, mỗi bản ghi là một **dòng sản phẩm**. `count()` đếm dòng sản phẩm chứ không đếm đơn, và đơn có danh sách rỗng có thể biến mất. Muốn đếm đơn cần đếm khóa cha duy nhất hoặc giữ tập đơn riêng.

**Bài 2 — Làm rõ hợp đồng join.** Bảng nhóm khách hàng có hai phiên bản của tài khoản A: Retail có hiệu lực trước 10:00, Premium có hiệu lực từ 10:00. Giao dịch của A xảy ra lúc 10:00:10. Cần chọn nhóm nào?

**Đáp án:** Nếu hợp đồng yêu cầu **nhóm tại thời điểm giao dịch**, chọn Premium bằng temporal/as-of join, với điều kiện mốc hiệu lực đã được định nghĩa chính xác. Nếu hợp đồng yêu cầu nhóm hiện tại tại thời điểm chạy, câu trả lời phụ thuộc snapshot tham chiếu được chỉ định. Không thể lựa chọn chỉ dựa trên tên phép join.

**Bài 3 — Kiểm tra số lượng.** Có 100 bản ghi hợp lệ, 7 bản bị filter, 3 lần giao trùng trong phần còn lại; join nhiều-một có đầy đủ ánh xạ. Có bao nhiêu sự kiện tối đa được chuyển tới bước aggregate?

**Đáp án:** **90** nếu 7 bản bị loại và 3 bản trùng là các bản ghi phân biệt được thống kê riêng: `100 - 7 - 3 = 90`. Join nhiều-một hợp lệ không làm tăng số bản ghi.

**Bài 4 — Đầu ra lỗi.** Một bản ghi có `amountVnd="xyz"`, và một bản khác có `amountVnd="-100"`. Chúng thất bại ở cùng công đoạn không?

**Đáp án:** Không nhất thiết. `"xyz"` thất bại ở **normalize/parse** vì không chuyển được sang số nguyên; `"-100"` parse được nhưng thất bại ở **validation** vì vi phạm số tiền dương theo hợp đồng mẫu.

**Bài 5 — Sự kiện đến muộn.** Sau khi phát kết quả phút 10:00, hệ thống nhận một giao dịch PAID mới có `occurredAt=10:00:45`. Điều gì phải được quy định trước khi bổ sung vào pipeline?

**Gợi ý:** Watermark và chính sách late event; thời gian giữ trạng thái; bản tạm thời/bản đã chốt; khả năng sửa lại tổng; output revision và idempotent sink; cách đối soát nếu sự kiện đến sau thời hạn cho phép.

**Bài 6 — Rà soát thiết kế.** Một tài liệu stage chỉ ghi “Input: payments; Output: payments cleaned”. Hãy bổ sung tối thiểu năm thông tin còn thiếu.

**Gợi ý:** Schema và đơn vị tiền; grain input/output; khóa `eventId`/`paymentId`; quy tắc chuẩn hóa và validation; điều kiện sau; cardinality; nhánh lỗi; metadata truy vết; version; thời gian và cách test.

---

**Ghi nhớ:** Thiết kế luồng đáng tin cậy bắt đầu từ việc ghi rõ **mỗi công đoạn được nhận dữ liệu gì, trả dữ liệu gì, giữ bất biến nào và giải quyết bản ghi bất thường ra sao**. Khi schema, grain, khóa, thời gian, cardinality, trạng thái và khả năng khôi phục được ghi thành hợp đồng, các thao tác chuẩn hóa, lọc, biến đổi, join và tổng hợp sẽ có thể kiểm chứng độc lập, kết nối an toàn và vận hành ổn định trong DATA_PROCESSING.
