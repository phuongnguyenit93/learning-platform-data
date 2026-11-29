# Cách ly bản ghi không hợp lệ để xử lý riêng

> **Chương:** Chuẩn hóa dữ liệu  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Tách dữ liệu không đáp ứng hợp đồng khỏi luồng tính toán chính, lưu đủ bằng chứng và chính sách xử lý để không mất dữ liệu, không làm sai kết quả và có thể phục hồi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **bản ghi không hợp lệ**, **bản ghi bị lọc theo nghiệp vụ**, **bản ghi trùng**, **bản ghi đang chờ** và **lỗi hạ tầng có thể thử lại**.
2. Thiết kế nhánh **quarantine** (cách ly), mã lý do, thông tin nguồn và trạng thái xử lý với hợp đồng dữ liệu rõ ràng.
3. Viết bất biến đối soát để biết mỗi bản ghi đi đâu; ngăn bản ghi sai âm thầm bị bỏ qua hoặc làm biến dạng kết quả.
4. Áp dụng Java 17, Collections và Stream API để chuẩn hóa, kiểm tra, tách lỗi, loại trùng, gom nhóm và tổng hợp mà vẫn giữ thông tin lỗi.
5. Mô tả quy trình kiểm tra, sửa, phát lại và đóng trường hợp lỗi; phân tích sự khác nhau giữa batch, streaming và xử lý phân tán.

## 1. Vì sao phải cách ly thay vì chỉ lọc bỏ?

Giả sử pipeline tính doanh thu bán hàng từ những bản ghi có `eventId`, mã sản phẩm `sku`, số lượng, đơn giá và thời điểm sự kiện. Ta nhận được:

~~~text
E-01 | PEN     | 2   | 5000 | 2026-11-01T09:01:00Z
E-02 | BOOK    | 1   | 20000| 2026-11-01T09:02:00Z
E-03 | PEN     | 0   | 5000 | 2026-11-01T09:03:00Z
E-04 | UNKNOWN | 1   | 5000 | 2026-11-01T09:04:00Z
~~~

Hai bản ghi đầu có thể dùng để tính toán. Với hai bản ghi cuối, nếu chỉ dùng `filter()` rồi bỏ đi, pipeline không còn biết:

- Bản ghi `E-03` sai quy tắc `quantity > 0` hay bị loại có chủ đích vì quy tắc kinh doanh nào khác?
- `E-04` thực sự mang mã SKU sai hay danh mục sản phẩm đang cập nhật chậm?
- Có bao nhiêu bản ghi chưa được tính vào doanh thu và ai phải sửa chúng?
- Khi nguồn gửi lại bản ghi đã sửa, làm sao tránh tính trùng sự kiện?
- Báo cáo sau cùng có được phép khẳng định đã xử lý **toàn bộ dữ liệu nguồn** không?

**Cách ly bản ghi không hợp lệ** nghĩa là chuyển bản ghi (hoặc tham chiếu đến nó) sang **đường xử lý riêng có lưu trạng thái, lý do và thông tin truy vết**, để luồng chính chỉ nhận những bản ghi đáp ứng hợp đồng. Đây không phải hành động xóa vĩnh viễn, cũng không đồng nghĩa với retry vô hạn.

Trong module **DATA_PROCESSING**, nhánh cách ly là một phần của kiến trúc **chuẩn hóa → lọc → biến đổi → join → gom nhóm → tổng hợp**. Nó giúp pipeline xây dựng bằng **Java Collections và Stream API** có thể kiểm chứng trước khi mở rộng sang **batch, streaming hoặc xử lý phân tán**, nơi trạng thái, thời gian, điều tiết tải và lỗi phức tạp hơn.

## 2. Phân biệt các lý do bản ghi không đi tiếp

Không phải mọi bản ghi không xuất hiện trong kết quả cuối đều là dữ liệu hỏng.

| Loại tình huống | Ví dụ | Có phải dữ liệu không hợp lệ? | Hành động thường phù hợp |
| --- | --- | --- | --- |
| **Lỗi giải mã hoặc phân tích** | Byte UTF-8 hỏng, JSON sai cú pháp | Có, theo định dạng đã cam kết | Cách ly envelope/message có metadata nguồn |
| **Vi phạm schema/kiểu** | Thiếu `eventId`, `quantity="hai"` | Có | Cách ly theo mã lỗi, yêu cầu sửa nguồn |
| **Vi phạm quy tắc nghiệp vụ** | `quantity=0` trong sự kiện `SALE` yêu cầu dương | Có, theo hợp đồng SALE đang dùng | Cách ly, không tự sửa thành 1 |
| **Thiếu tham chiếu** | `sku=UNKNOWN` không có trong danh mục | Chưa chắc: sai mã hoặc danh mục chưa đồng bộ | Cách ly hoặc giữ chờ có giới hạn theo chính sách |
| **Sự kiện trùng nguyên vẹn** | Cùng `eventId`, cùng payload đã chuẩn hóa | Không nhất thiết | Không tính lần hai; theo dõi duplicate |
| **Xung đột khóa** | Cùng `eventId` nhưng số lượng khác | Có xung đột ngữ nghĩa | Cách ly xung đột và yêu cầu đối soát |
| **Lọc nghiệp vụ có chủ đích** | Chỉ báo cáo đơn hàng thuộc khu vực A | Không, nếu bản ghi thuộc khu vực B vẫn hợp lệ | Đếm `filtered_by_scope`, không coi là lỗi |
| **Đến muộn hoặc sai thứ tự** | Sự kiện 09:01 đến lúc 09:08 | Không tự động | Xử lý theo event time, cửa sổ và chính sách lateness |
| **Lỗi hệ thống tạm thời** | Timeout khi đọc API danh mục | Chưa xác định lỗi ở bản ghi | Retry có giới hạn/backoff, giám sát nguồn phụ trợ |
| **Lỗi nghiêm trọng toàn lô** | Schema nguồn bị đổi không tương thích | Có thể ảnh hưởng mọi bản ghi | Dừng hoặc giữ lô chờ phân tích, không công bố sai |

Như vậy, phải phân biệt ít nhất ba câu hỏi:

1. **Bản ghi có đúng định dạng và hợp đồng dữ liệu không?**
2. **Bản ghi hợp lệ có thuộc phạm vi tính toán của lần chạy không?**
3. **Hệ thống đã có đủ điều kiện bên ngoài để xử lý bản ghi đó chưa?**

Ví dụ, `filter(sale -> sale.region().equals("A"))` là **lọc theo phạm vi**; `quantity="abc"` là **lỗi hợp đồng**. Nếu cả hai đều bị bỏ im lặng, không thể đối soát số liệu hay xác định nguyên nhân thất thoát bản ghi.

## 3. Kiến trúc phân tuyến hợp lệ, cách ly và xử lý ngoại lệ

~~~mermaid
flowchart TD
    A["Nguồn dữ liệu + offset/rowId"] --> B["Đọc / decode / parse"]
    B -->|Không giải mã được| Q["Quarantine: raw envelope + reason"]
    B -->|Đã parse| C["Chuẩn hóa và kiểm tra hợp đồng"]
    C -->|Không hợp lệ| Q
    C -->|Hợp lệ| D["Kiểm tra khóa trùng"]
    D -->|Replay nguyên vẹn| U["Duplicate: ghi nhận, không tính lại"]
    D -->|Trùng ID nhưng payload khác| Q
    D -->|Sự kiện mới hợp lệ| E["Filter theo phạm vi nghiệp vụ"]
    E -->|Ngoài phạm vi được phép| F["Filtered: ghi nhận theo quy tắc"]
    E -->|Trong phạm vi| G["Join / group / aggregate"]
    G --> H["Sink kết quả + đối soát"]
    Q --> I["Triage / sửa nguồn / reprocess"]
    I -->|Đã sửa và được duyệt| B
~~~

Trong hệ thống thực, một bản ghi còn có thể được đưa sang **pending/retryable** khi thiếu phụ thuộc tạm thời. Cần định nghĩa trạng thái đó riêng, **không mặc nhiên đếm như bản ghi đã xử lý thành công**.

### 3.1. Các đầu ra không chồng lấn

Trong một lần phân loại hoàn tất, nếu mỗi bản ghi nguồn được gán **đúng một trạng thái chính**, có thể dùng bất biến:

\[
N_{\mathrm{input}} =
N_{\mathrm{accepted}} +
N_{\mathrm{duplicate}} +
N_{\mathrm{filtered}} +
N_{\mathrm{quarantined}} +
N_{\mathrm{pending}}
\]

Ở đây:

- `accepted`: sự kiện hợp lệ, duy nhất và thuộc phạm vi, đã được áp dụng vào kết quả.
- `duplicate`: bản ghi phát lại cùng sự kiện đã biết, không gây thêm tác động.
- `filtered`: hợp lệ nhưng nằm ngoài phạm vi tính toán theo điều khoản đã công bố.
- `quarantined`: vi phạm hợp đồng hoặc xung đột, đang ở luồng xử lý ngoại lệ.
- `pending`: chưa đủ điều kiện kết luận, chẳng hạn đang đợi nguồn tham chiếu.

**Phải quy định rõ mốc đo.** Bản ghi đang chờ có thể được chuyển sang accepted hoặc quarantined về sau; nếu cộng chỉ số tích lũy từ nhiều thời điểm mà không xét **chuyển trạng thái**, phép đối soát có thể bị đếm trùng. Với các retry, cũng phải phân biệt **số lần xử lý (attempt)** và **số bản ghi nguồn duy nhất**.

Với chương trình Java minh họa ở phần sau, không có nhánh filtered và pending nên bất biến đơn giản:

\[
N_{\mathrm{input}} =
N_{\mathrm{accepted}} +
N_{\mathrm{duplicate}} +
N_{\mathrm{quarantined}}
\]

### 3.2. Tách luồng chính khỏi đường lỗi

Luồng chính chỉ dùng đối tượng **đã được chuyển kiểu và kiểm tra**, không nhận `String[]` hoặc JSON chưa xác minh. Đường lỗi có hợp đồng riêng: giữ vị trí nguồn, mã lý do, phiên bản hợp đồng và trạng thái. Việc này giúp:

- Kiểm tra chất lượng dữ liệu mà không đưa giá trị sai vào phép cộng.
- Điều tra nguồn phát sai mà không cần chạy lại toàn bộ dữ liệu.
- Thực hiện sửa chữa và phát lại có kiểm soát.
- Theo dõi tỷ lệ lỗi thay vì chỉ nhìn thành công/thất bại của chương trình.
- Không biến một sự kiện sai thành nhiều tác động khi hệ thống retry.

## 4. Thiết kế bản ghi quarantine đủ thông tin và an toàn

Một bản ghi cách ly nên là **đối tượng có cấu trúc**, không chỉ là một dòng log ghi `"invalid"`.

| Thuộc tính | Mục đích | Lưu ý |
| --- | --- | --- |
| `quarantineId` | ID duy nhất của trường hợp xử lý ngoại lệ | Cần ổn định theo chính sách ghi lại |
| `source` | Tên tệp, topic, bảng hoặc dịch vụ phát | Phân biệt các hệ nguồn |
| `sourcePosition` | File path + line, topic/partition/offset hoặc message ID | Truy lại bản ghi kể cả khi chưa parse được `eventId` |
| `eventId` nếu có | Khóa nghiệp vụ được khai báo | Không thay thế `sourcePosition` |
| `rawPayloadRef` | Tham chiếu đến payload gốc hoặc bản mã hóa bảo vệ | Tránh sao chép dữ liệu nhạy cảm vào log |
| `contractVersion` | Hợp đồng/schema dùng khi kiểm tra | Hỗ trợ tái lập và thay đổi tương thích |
| `stageId` | Công đoạn phát hiện lỗi | Ví dụ `validate_sale` hoặc `join_sku` |
| `reasonCode` | Mã lỗi ổn định, cho máy đọc | Ví dụ `INVALID_QUANTITY` |
| `reasonDetail` | Chi tiết an toàn để người xử lý hiểu | Không đưa bí mật/PII vào thông điệp |
| `firstSeenAt` | Thời điểm phát hiện lần đầu | Dùng tính tuổi tồn đọng |
| `lastAttemptAt`, `attemptCount` | Lịch sử retry và sửa chữa | Phân biệt retry hạ tầng và kiểm tra lại dữ liệu |
| `status`, `owner` | Trạng thái và người/nhóm chịu trách nhiệm | Tránh trường hợp lỗi nằm lại không ai xử lý |
| `resolution` | Quyết định kết thúc và liên kết sự kiện sửa | Cho phép audit và đối soát |

Ví dụ minh họa (tên trường không phải schema bắt buộc):

~~~json
{
  "quarantineId": "Q-0005",
  "source": "sales-events",
  "sourcePosition": "partition-1/offset-204",
  "eventId": "E-04",
  "contractVersion": "SALE_V1",
  "stageId": "validate_sku",
  "reasonCode": "UNKNOWN_SKU",
  "firstSeenAt": "2026-11-01T09:04:01Z",
  "attemptCount": 1,
  "status": "NEW",
  "rawPayloadRef": "secure://quarantine/Q-0005"
}
~~~

### 4.1. Bảo vệ dữ liệu gốc

Vùng cách ly có thể chứa thông tin cá nhân, mã giao dịch hoặc dữ liệu tài chính. Cần:

- Phân quyền đọc/ghi theo vai trò, mã hóa dữ liệu lưu trữ và đường truyền nếu phù hợp.
- Dùng tham chiếu an toàn đến payload thay vì sao chép toàn bộ vào log công khai.
- Giới hạn thời gian lưu (`retention`), có quy trình xóa và yêu cầu kiểm toán theo chính sách.
- Không dùng thông tin nhạy cảm làm nhãn metric có cardinality cao.
- Gắn checksum/hash để phát hiện payload thay đổi trái phép, nhưng không công khai khóa hoặc dữ liệu gốc.

**Cách ly không được trở thành kho chứa dữ liệu vô thời hạn.** Nếu tỷ lệ lỗi tăng cao, hệ thống cần có hạn mức dung lượng, cảnh báo và chính sách bảo toàn dữ liệu nguồn trước khi tiếp tục nhận tải.

### 4.2. Mã lý do ổn định và thứ tự kiểm tra

Một bộ mã lý do có thể gồm:

| Mã | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| `MISSING_EVENT_ID` | Không có khóa định danh sự kiện | Yêu cầu producer bổ sung |
| `INVALID_QUANTITY_FORMAT` | Số lượng không phải số nguyên theo hợp đồng | Sửa định dạng từ nguồn |
| `INVALID_QUANTITY` | Số lượng bằng 0 hoặc âm trong sự kiện SALE | Xác minh nghiệp vụ |
| `INVALID_PRICE` | Đơn giá âm hoặc sai quy tắc | Xác minh đơn vị/quy tắc giá |
| `INVALID_EVENT_TIME` | Timestamp không parse được | Sửa nguồn hoặc quy ước múi giờ |
| `UNKNOWN_SKU` | Mã SKU không có trong danh mục được dùng | Kiểm tra tham chiếu và phiên bản snapshot |
| `EVENT_ID_CONFLICT` | Cùng ID nhưng nội dung nghiệp vụ khác | Điều tra nguồn, không chọn bản đến sau |
| `AMOUNT_OVERFLOW` | Phép nhân số tiền vượt giới hạn kiểu | Đánh giá kiểu số và giá trị nguồn |

Nếu bản ghi có **nhiều lỗi đồng thời**, cần thống nhất:

- **Fail-first:** chỉ báo lỗi đầu tiên theo thứ tự validation được ghi trong hợp đồng.
- **Collect-all:** báo mọi lỗi có thể kiểm tra an toàn, có danh sách mã lỗi.

Ví dụ Java dưới đây dùng **fail-first**; thứ tự kiểm tra được viết tường minh để lỗi ổn định và dễ tái lập.

## 5. Khi nào quarantine, retry, dừng lô hoặc bỏ qua?

**Lỗi dữ liệu không thể sửa chỉ bằng retry cùng dữ liệu.** Trái lại, **lỗi hạ tầng tạm thời** không nên bị gắn nhãn bản ghi hỏng ngay lập tức.

| Tình huống | Quyết định khởi đầu đề xuất | Điều kiện và ngoại lệ |
| --- | --- | --- |
| Schema/giá trị sai với hợp đồng | Quarantine hoặc từ chối tại nguồn | Giữ lý do và khả năng sửa |
| Xung đột `eventId` | Quarantine trường hợp xung đột | Không ghi đè bản đã chấp nhận |
| SKU tham chiếu thiếu do lỗi nghiệp vụ | Quarantine | Nếu danh mục đang trễ có thể dùng pending với deadline |
| Kết nối tra cứu SKU bị timeout | Retry có giới hạn, exponential backoff | Cần phân biệt với `UNKNOWN_SKU` sau khi tra thành công |
| Nhận bản ghi replay giống hệt | Đếm duplicate, không tính lại | Có idempotency ở phạm vi yêu cầu |
| Một giao dịch thuộc vùng dữ liệu ngoài phạm vi báo cáo | Filter theo phạm vi, đếm riêng | Không coi là “invalid” |
| Sự kiện đến muộn | Điều chỉnh kết quả/cửa sổ theo hợp đồng | Không tự coi là lỗi |
| Sai schema toàn nguồn hoặc tổng hợp overflow | Có thể fail whole batch | Không công bố báo cáo thiếu/không tin cậy |
| Tốc độ lỗi vượt ngưỡng | Báo động, có thể tạm dừng nguồn | Không để DLQ/bộ nhớ tăng vô hạn |

### 5.1. Quarantine và Dead Letter Queue (DLQ)

**Quarantine** là khái niệm vùng xử lý riêng cho dữ liệu chưa được chấp nhận. **Dead Letter Queue** thường là một hàng đợi/thông điệp chứa các bản ghi không thể tiếp tục xử lý theo chính sách. Có thể dùng DLQ làm nơi cách ly, nhưng không phải trường hợp nào cũng phù hợp:

- DLQ phù hợp khi cần giữ message cùng reason và offset để điều tra hoặc phát lại.
- Vùng cách ly lưu trên cơ sở dữ liệu hoặc object storage phù hợp khi cần tìm kiếm, theo dõi trạng thái, sửa và lưu lâu hơn.
- Một lỗi parse có thể không có `eventId`; DLQ phải lưu được **envelope và vị trí nguồn**.
- DLQ phải có consumer hoặc quy trình vận hành thực sự; chỉ chuyển message sang DLQ không có nghĩa lỗi đã được giải quyết.

### 5.2. Không để bản ghi lỗi kẹt luồng mãi

Trong streaming, một **poison message** không parse được nếu bị retry vô hạn tại cùng offset sẽ chặn những thông điệp sau nó. Hợp đồng cần xác định số lần thử, lỗi nào được phép retry, nơi cách ly bền vững và thời điểm được xác nhận đã xử lý ở tầng vận chuyển.

Đặc biệt: **không được commit offset/ack thành công trước khi bản ghi lỗi được ghi bền vững vào kênh cách ly hoặc cơ chế bảo vệ tương đương**, nếu không một lần crash có thể làm mất bản ghi khỏi cả luồng chính lẫn kênh lỗi. Ngược lại, retry sau khi ghi quarantine nhưng trước ack có thể tạo hai mục quarantine: cần **idempotent write** hoặc khóa định danh duy nhất dựa trên nguồn và vị trí.

## 6. Tình huống mẫu: đối soát doanh thu và bản ghi cách ly

Giả sử batch có chín bản ghi sự kiện bán hàng, tất cả dùng đơn vị **VND nguyên**. Danh mục SKU của lần chạy chỉ gồm `PEN` và `BOOK`. Cùng `eventId` và payload chuẩn hóa giống nhau nghĩa là replay; cùng ID nhưng payload khác phải cách ly xung đột.

| `rowId` | `eventId` | `sku` | `quantity` | `unitPriceVnd` | Kết quả |
| --- | --- | --- | --- | --- | --- |
| R-01 | E-01 | ` pen ` | `2` | `5000` | Accepted; chuẩn hóa thành PEN |
| R-02 | E-02 | BOOK | `1` | `20000` | Accepted |
| R-03 | E-02 | BOOK | `1` | `20000` | Duplicate của R-02 |
| R-04 | E-03 | PEN | `0` | `5000` | Quarantine: `INVALID_QUANTITY` |
| R-05 | E-04 | UNKNOWN | `1` | `5000` | Quarantine: `UNKNOWN_SKU` |
| R-06 | E-05 | PEN | `2x` | `5000` | Quarantine: `INVALID_QUANTITY_FORMAT` |
| R-07 | E-06 | PEN | `3` | `5000` | Accepted |
| R-08 | E-01 | PEN | `4` | `5000` | Quarantine: `EVENT_ID_CONFLICT` |
| R-09 | E-07 | PEN | `1` | `5000` | Quarantine: `INVALID_EVENT_TIME` |

Các bản ghi không đề cập lỗi thời gian dùng timestamp hợp lệ ISO-8601; R-09 có timestamp sai. Mọi bản ghi đều có `rowId` riêng để truy ngược lần nhận, khác với `eventId` nhận diện **sự kiện nghiệp vụ**.

**Kết quả tính toán trên accepted:**

| SKU | Đóng góp | Doanh thu |
| --- | --- | ---: |
| PEN | E-01: 2 × 5.000; E-06: 3 × 5.000 | **25.000 VND** |
| BOOK | E-02: 1 × 20.000 | **20.000 VND** |
| **Tổng** | 3 sự kiện hợp lệ duy nhất | **45.000 VND** |

**Bảng đối soát:**

| Nhóm | Số bản ghi |
| --- | ---: |
| Nhận từ nguồn | 9 |
| Accepted (hợp lệ, duy nhất) | 3 |
| Duplicate | 1 |
| Quarantined | 5 |
| **Đối soát** | **9 = 3 + 1 + 5** |

**Quan trọng:** 45.000 VND là tổng **đã chấp nhận của batch minh họa**, không phải cam kết rằng toàn bộ doanh thu thực của cửa hàng đã đầy đủ. Nếu các bản ghi cách ly được sửa hợp lệ, báo cáo cần cách bổ sung/tái tính theo chính sách và phiên bản, không âm thầm đổi bản báo cáo đã chốt.

## 7. Java 17: tách bản ghi hợp lệ và quarantine có lý do

Đoạn mã dưới đây dùng **Java Collections và Stream API**. Nó xác định điều kiện hợp lệ tại một hàm riêng, phân biệt `eventId` với `rowId`, kiểm tra replay/xung đột rồi chỉ tính doanh thu từ dữ liệu đã chấp nhận.

**Hợp đồng của ví dụ:**

- `eventId` bắt buộc, không rỗng, **phân biệt hoa/thường** và ổn định qua retry.
- SKU được cắt khoảng trắng, viết hoa bằng `Locale.ROOT`; chỉ `PEN` và `BOOK` có trong snapshot danh mục.
- `quantity` là số nguyên ASCII dương; `unitPriceVnd` là số nguyên ASCII không âm.
- `occurredAt` parse được thành `Instant` (timestamp UTC có `Z`).
- Cùng `eventId` và các trường nghiệp vụ giống nhau sau chuẩn hóa là duplicate; khác nhau là conflict.
- Tổng hợp dùng số nguyên `long` có kiểm tra overflow.

Lưu đoạn mã thành **QuarantineDemo.java** để chạy độc lập trong một môi trường thực hành Java 17; không cần thư viện ngoài:

~~~java
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class QuarantineDemo {
    // RawRow: mot lan nhan, co rowId de truy ve nguon.
    record RawRow(
        String rowId, String eventId, String sku,
        String qtyText, String priceText, String occurredAtText
    ) {}

    // Sale: chi duoc tao sau khi da kiem tra hop dong.
    record Sale(
        String eventId, String sku, long quantity,
        long unitPriceVnd, Instant occurredAt
    ) {}

    record Accepted(String rowId, Sale sale) {}
    record QuarantineItem(
        String rowId, String reasonCode, RawRow raw
    ) {}

    static String required(String raw, String missingCode) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException(missingCode);
        }
        return raw.trim();
    }

    static long parseUnsignedLong(
        String raw, String missingCode, String formatCode
    ) {
        String text = required(raw, missingCode);
        if (!text.matches("[0-9]+")) {
            throw new IllegalArgumentException(formatCode);
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(formatCode);
        }
    }

    static Sale validateAndNormalize(
        RawRow raw, Set<String> allowedSku
    ) {
        String eventId = required(raw.eventId(), "MISSING_EVENT_ID");
        String sku = required(raw.sku(), "MISSING_SKU")
            .toUpperCase(Locale.ROOT);
        if (!allowedSku.contains(sku)) {
            throw new IllegalArgumentException("UNKNOWN_SKU");
        }

        long qty = parseUnsignedLong(
            raw.qtyText(),
            "MISSING_QUANTITY", "INVALID_QUANTITY_FORMAT");
        if (qty == 0) {
            throw new IllegalArgumentException("INVALID_QUANTITY");
        }

        long price = parseUnsignedLong(
            raw.priceText(),
            "MISSING_PRICE", "INVALID_PRICE_FORMAT");

        Instant time;
        try {
            time = Instant.parse(
                required(raw.occurredAtText(), "MISSING_EVENT_TIME"));
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("INVALID_EVENT_TIME");
        }

        try {
            Math.multiplyExact(qty, price);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException("AMOUNT_OVERFLOW");
        }
        return new Sale(eventId, sku, qty, price, time);
    }

    public static void main(String[] args) {
        Set<String> allowedSku = Set.of("PEN", "BOOK");
        String t1 = "2026-11-01T09:01:00Z";
        String t2 = "2026-11-01T09:02:00Z";
        String t3 = "2026-11-01T09:03:00Z";

        List<RawRow> input = List.of(
            new RawRow("R-01", "E-01", " pen ", "2", "5000", t1),
            new RawRow("R-02", "E-02", "BOOK", "1", "20000", t2),
            new RawRow("R-03", "E-02", "BOOK", "1", "20000", t2),
            new RawRow("R-04", "E-03", "PEN", "0", "5000", t3),
            new RawRow("R-05", "E-04", "UNKNOWN", "1", "5000", t3),
            new RawRow("R-06", "E-05", "PEN", "2x", "5000", t3),
            new RawRow("R-07", "E-06", "PEN", "3", "5000", t3),
            new RawRow("R-08", "E-01", "PEN", "4", "5000", t1),
            new RawRow("R-09", "E-07", "PEN", "1", "5000", "bad-time")
        );

        Map<String, Accepted> acceptedByEventId = new LinkedHashMap<>();
        List<QuarantineItem> quarantine = new ArrayList<>();
        int duplicates = 0;

        // 1. Validate + normalize, 2. Kiem tra duplicate/conflict.
        for (RawRow row : input) {
            Sale sale;
            try {
                sale = validateAndNormalize(row, allowedSku);
            } catch (IllegalArgumentException ex) {
                quarantine.add(new QuarantineItem(
                    row.rowId(), ex.getMessage(), row));
                continue;
            }

            Accepted first = acceptedByEventId.get(sale.eventId());
            if (first == null) {
                acceptedByEventId.put(
                    sale.eventId(), new Accepted(row.rowId(), sale));
            } else if (first.sale().equals(sale)) {
                duplicates++;
            } else {
                quarantine.add(new QuarantineItem(
                    row.rowId(), "EVENT_ID_CONFLICT", row));
            }
        }

        // 3. Compute chi tren cac su kien hop le, duy nhat.
        Map<String, Long> revenueBySku =
            acceptedByEventId.values().stream()
                .map(Accepted::sale)
                .collect(Collectors.toMap(
                    Sale::sku,
                    s -> Math.multiplyExact(
                        s.quantity(), s.unitPriceVnd()),
                    Math::addExact,
                    TreeMap::new
                ));

        long total = revenueBySku.values().stream()
            .reduce(0L, Math::addExact);

        // 4. Doi soat de ngan viec mat ban ghi am tham.
        if (input.size() != acceptedByEventId.size()
                + duplicates + quarantine.size()
            || acceptedByEventId.size() != 3
            || duplicates != 1
            || quarantine.size() != 5
            || total != 45_000L) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        revenueBySku.forEach((sku, value) ->
            System.out.printf("%s=%d VND%n", sku, value));
        System.out.printf(
            "input=%d accepted=%d duplicates=%d quarantined=%d%n",
            input.size(), acceptedByEventId.size(),
            duplicates, quarantine.size());
        System.out.println("total=" + total + " VND");

        Map<String, Long> reasons = quarantine.stream()
            .collect(Collectors.groupingBy(
                QuarantineItem::reasonCode,
                TreeMap::new,
                Collectors.counting()
            ));
        reasons.forEach((code, count) ->
            System.out.printf("quarantine.%s=%d%n", code, count));
    }
}
~~~

Chạy:

~~~bash
javac QuarantineDemo.java
java QuarantineDemo
~~~

Kết quả mong đợi:

~~~text
BOOK=20000 VND
PEN=25000 VND
input=9 accepted=3 duplicates=1 quarantined=5
total=45000 VND
quarantine.EVENT_ID_CONFLICT=1
quarantine.INVALID_EVENT_TIME=1
quarantine.INVALID_QUANTITY=1
quarantine.INVALID_QUANTITY_FORMAT=1
quarantine.UNKNOWN_SKU=1
~~~

### 7.1. Ý nghĩa của từng công đoạn

| Khối trong chương trình | Trách nhiệm | Lý do phải tách |
| --- | --- | --- |
| `RawRow` | Giữ dữ liệu gốc và `rowId` | Lỗi parse/validation vẫn truy được nguồn |
| `validateAndNormalize` | Kiểm tra trường bắt buộc, quy tắc, chuyển kiểu và SKU | Không đưa chuỗi chưa tin cậy vào phép cộng |
| `acceptedByEventId` | Nhớ sự kiện hợp lệ đầu tiên theo ID trong batch | Tách replay và xung đột |
| `quarantine` | Giữ bản ghi vi phạm hợp đồng cùng mã lý do | Sửa chữa và phân tích riêng |
| `revenueBySku` | Gom nhóm và tổng hợp dữ liệu đã chấp nhận | Không trộn lỗi nguồn với công thức |
| Kiểm tra bất biến | Đối soát số bản ghi và tổng tiền | Không âm thầm mất bản ghi |

Với ví dụ trên, `R-03` **không bị tính là dữ liệu sai**: nó là replay của `E-02`. `R-08` khác: cùng `E-01` nhưng quantity thay đổi, nên phải cách ly xung đột.

### 7.2. Giới hạn của ví dụ

Đây là **batch hữu hạn trong bộ nhớ**, không phải hệ thống quarantine production:

- `QuarantineItem` giữ `RawRow` trong RAM; thực tế phải lưu bền vững, có quyền truy cập, thời hạn lưu, metadata và quy trình sửa chữa.
- Trạng thái loại trùng chỉ tồn tại trong `LinkedHashMap` ở lần chạy hiện tại; xử lý lại sau restart có thể làm tăng doanh thu nếu sink không idempotent.
- Chương trình giả định `input` có các đối tượng `RawRow` không null; khi đọc bytes/JSON/CSV thực tế phải tách cả lỗi framing, decoding và parsing trước.
- Hợp đồng chọn phân loại **lỗi đầu tiên** ở validator; có thể bổ sung kiểm tra nhiều lỗi nhưng phải có thứ tự và chính sách rõ ràng.
- SKU được đối chiếu với snapshot cố định; nếu bảng danh mục không sẵn sàng vì timeout thì không nên tự phân loại thành `UNKNOWN_SKU`.
- Nếu tràn số **khi cộng tổng qua nhiều sự kiện**, bước aggregate dừng thay vì tự tạo một reasonCode cho một bản ghi riêng lẻ. Cần điều tra liệu vấn đề thuộc kiểu số, giới hạn dữ liệu hay tổng hợp; **không công bố một phần kết quả sai**.
- Các giá trị tiền giả định là VND nguyên; hệ thống đa tiền tệ cần mô hình số tiền và currency phù hợp.
- Phần ví dụ **không chạy thử độc lập tại đây**; khi đưa vào sản phẩm cần kiểm thử đơn vị, tích hợp và thất bại/khôi phục.

## 8. Vòng đời từ phát hiện lỗi đến tái xử lý

Quarantine là một **quy trình**, không chỉ là một nhánh cuối của sơ đồ.

~~~mermaid
flowchart TD
    A["NEW: phát hiện và cách ly"] --> B["TRIAGED: xác định nguồn và nguyên nhân"]
    B --> C{"Có thể sửa và phát lại?"}
    C -->|Có| D["FIXED: có dữ liệu/phiên bản sửa"]
    D --> E["REPROCESSING: chạy lại có idempotency"]
    E -->|Đã xác nhận kết quả| F["RESOLVED: liên kết bản ghi kết quả"]
    E -->|Vẫn lỗi| B
    C -->|Không, theo quyết định nghiệp vụ| G["PERMANENTLY_REJECTED: lưu lý do"]
~~~

| Trạng thái | Điều kiện chuyển | Bằng chứng cần giữ |
| --- | --- | --- |
| `NEW` | Ghi thành công vào vùng cách ly bền vững | Vị trí nguồn, payload/ref, reason, timestamp |
| `TRIAGED` | Có người/quy trình nhận trách nhiệm, xác định nguyên nhân | Owner, quyết định và mức độ ưu tiên |
| `FIXED` | Nguồn hoặc bản ghi đã được sửa theo hợp đồng | Bản gốc, bản sửa, phiên bản và người duyệt |
| `REPROCESSING` | Phát lại theo pipeline đã định | Correlation ID, attempt, batch/replay ID |
| `RESOLVED` | Dữ liệu đã xử lý và kết quả được đối soát | Output ID, version hoặc receipt của sink |
| `PERMANENTLY_REJECTED` | Có quyết định không xử lý lại | Lý do và cơ sở nghiệp vụ/kiểm toán |

### 8.1. Không sửa âm thầm payload gốc

Khi sửa `quantity="2x"` thành `"2"`, đừng ghi đè khiến bản gốc biến mất. Nên lưu:

1. Bản gốc hoặc checksum/tham chiếu bất biến.
2. Quyết định sửa và người/quy trình phê duyệt.
3. Bản sửa với phiên bản mới và liên kết tới bản gốc.
4. Kết quả tái xử lý và bản ghi kiểm chứng.

Tùy hợp đồng, sự kiện đã sửa có thể giữ cùng `eventId` và một `revision` mới, hoặc dùng ID mới có liên kết `correctionOf`. **Không tự đổi ID chỉ để vượt qua cơ chế loại trùng**; quy tắc sửa sự kiện phải do nghiệp vụ và hệ thống nguồn thống nhất.

### 8.2. Tái xử lý phải an toàn trước retry

Trong ví dụ, nếu R-06 được sửa thành sự kiện hợp lệ và đưa trở lại một lần, doanh thu PEN có thể tăng theo nội dung đã được chấp nhận. Nhưng nếu phát lại hai lần vì timeout, tổng chỉ được tăng **một lần**.

Để bảo đảm điều đó ở hệ thống thực, cần:

- Khóa idempotency theo phạm vi thực tế (`eventId`, source + ID hoặc version phù hợp).
- Trạng thái xử lý bền vững và/hoặc ghi sink theo giao dịch/upsert có kiểm soát.
- Nếu kết quả là aggregate, có chiến lược **tái tính theo batch/window** hoặc bù trừ có thể đối soát, không cộng chồng tùy tiện.
- Kiểm tra bản gốc đã từng được tính hay chưa; nếu sửa **xung đột** đối với sự kiện đã chấp nhận, cần quy tắc thay/bù số liệu, không mặc nhiên cộng thêm giao dịch mới.
- Tách metric xử lý lại khỏi metric lần nhận đầu tiên để biết khối lượng sửa và độ mới của dữ liệu.

**Lưu ý:** Cách ly, sửa và phát lại có thể làm thay đổi tính đầy đủ của báo cáo. Báo cáo được công bố cần có **phiên bản, kỳ thời gian, trạng thái tạm/chốt và nguyên tắc điều chỉnh**.

## 9. Batch, streaming và phân tán: các khác biệt quan trọng

| Vấn đề | Batch | Streaming | Xử lý phân tán |
| --- | --- | --- | --- |
| **Nguồn và truy vết** | Tệp/batch ID, dòng, snapshot | Topic, partition, offset, message ID | Nguồn và phân vùng trên nhiều worker |
| **Cách ly** | Ghi bảng/tệp lỗi của từng batch | DLQ hoặc quarantine store; ack an toàn | Sink lỗi dùng chung hoặc phân vùng có khóa |
| **Đối soát** | Tổng số dòng đầu vào theo snapshot | Số bản ghi theo khoảng offset/cửa sổ thời gian | Gom bộ đếm không trùng qua các worker |
| **Phát lại** | Re-run có kiểm soát theo batch/record | Replay từ offset, idempotency và checkpoint | Tránh hai worker xử lý cùng logic event như hai sự kiện |
| **Trạng thái** | Có thể lưu trong bộ nhớ một lần chạy | Dedup và pending phải có TTL/checkpoint | State cần phân vùng/khôi phục nhất quán |
| **Thời gian** | Kỳ dữ liệu, ngày chốt/bổ sung | Event time, watermark, allowed lateness | Đồng bộ cửa sổ và phiên bản khi hợp nhất |
| **Backpressure** | Giới hạn số record mỗi chunk/batch | Điều tiết nguồn, queue bounded, DLQ capacity | Điều phối tải và xử lý phân vùng nóng |
| **Sự cố** | Fail hoặc quarantine từng dòng tùy hợp đồng | Poison message, retry/ack/commit | Lỗi nút, ghi lặp, checkpoint và sink consistency |

### 9.1. Quarantine trong streaming không được làm mất thứ tự hoặc dữ liệu

Nếu nguồn bảo đảm thứ tự **theo khóa**, đưa một bản ghi cập nhật trạng thái bị lỗi vào quarantine rồi tiếp tục áp dụng các cập nhật sau có thể làm sai kết quả. Ví dụ tồn kho cần `SET` rồi `ADD`; nếu `SET` không hợp lệ, không được lẳng lặng áp dụng `ADD` và công bố tồn kho cuối như đúng.

Khi có phụ thuộc thứ tự, cần ghi rõ:

- Khóa thứ tự, sequence/version và phạm vi bảo đảm.
- Bản ghi lỗi có **chặn tiến độ của khóa** hay không; nếu không, dùng trạng thái `INCOMPLETE`/đầu ra tạm với quy tắc rõ ràng.
- Giới hạn thời gian/bộ đệm khi chờ bản ghi bị lỗi được sửa.
- Cách phát lại và cập nhật kết quả đúng thứ tự mà không nhân đôi.

### 9.2. Bản ghi đến muộn không mặc nhiên là bản ghi sai

Một sự kiện doanh thu có event time 10:04 nhưng đến lúc 10:08 vẫn có thể hoàn toàn hợp lệ. Nếu báo cáo theo cửa sổ event time **[10:00, 10:05)** đã phát kết quả lúc 10:06, hợp đồng phải nói rõ **watermark, allowed lateness, update/upsert/retraction hay kênh sự kiện quá muộn**. Chỉ cách ly khi sự kiện thực sự **nằm ngoài phạm vi được chấp nhận theo hợp đồng**, đồng thời báo số lượng và tác động.

### 9.3. Tài nguyên và hạn mức vận hành

Nếu tỷ lệ lỗi tăng bất thường, quarantine có thể lớn hơn cả đường xử lý chính. Theo dõi dung lượng, tốc độ ghi, tuổi tồn đọng, năng lực xử lý lại và ngân sách lưu trữ. Cần cơ chế **bounded queue/backpressure**; không dùng “bỏ qua nếu đầy” cho dữ liệu phải bảo toàn trừ khi nghiệp vụ cho phép và ghi nhận rõ.

## 10. Kiểm chứng và giám sát nhánh cách ly

Đường xử lý lỗi cần được kiểm thử **ngang mức nghiêm túc với đường chính**.

### 10.1. Các tình huống thử nghiệm

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Bản ghi hợp lệ | Đi vào accepted; đóng góp số liệu đúng một lần |
| SKU có khoảng trắng/khác chữ hoa | Chuẩn hóa theo hợp đồng, không loại nhầm |
| Thiếu `eventId` hoặc `sku` | Cách ly đúng mã lỗi, giữ rowId/offset |
| `quantity="2x"` hoặc `quantity="0"` | Lỗi parse hoặc nghiệp vụ đúng loại |
| SKU thật sự không tồn tại | Cách ly `UNKNOWN_SKU` |
| Dịch vụ danh mục timeout | Retry có giới hạn; không coi là UNKNOWN_SKU |
| Cùng ID và cùng nội dung đã chuẩn hóa | Duplicate, không tính lại |
| Cùng ID nhưng payload khác | Cách ly `EVENT_ID_CONFLICT`, giữ bằng chứng |
| Số tiền vượt giới hạn số nguyên | Báo lỗi; không cộng giá trị overflow |
| Timestamp đến muộn nhưng hợp lệ | Xử lý theo event time/allowed lateness |
| DLQ ghi thất bại | Không ack/commit gây mất dữ liệu; có cơ chế retry/fail |
| Worker crash sau khi ghi DLQ trước ack | Phát lại không tạo bản ghi cách ly trùng không kiểm soát |
| Bản ghi đã sửa phát lại hai lần | Đầu ra đúng một lần theo idempotency |
| Một record bị lỗi trong luồng cần thứ tự | Không công bố trạng thái đầy đủ khi còn gap |
| Tỷ lệ lỗi tăng, dung lượng quarantine gần đầy | Có cảnh báo và hành vi điều tiết theo hợp đồng |

### 10.2. Các chỉ số vận hành

| Chỉ số | Câu hỏi |
| --- | --- |
| `input_count` | Có bao nhiêu bản ghi nguồn thuộc phạm vi đối soát? |
| `accepted_count` | Có bao nhiêu sự kiện hợp lệ duy nhất đã áp dụng? |
| `duplicate_count` / `conflict_count` | Bao nhiêu replay bình thường và bao nhiêu ID xung đột? |
| `quarantine_count_by_reason` | Dạng lỗi nào đang tăng? |
| `quarantine_pending_count` / `oldest_age` | Có bao nhiêu trường hợp chưa giải quyết và đã tồn đọng bao lâu? |
| `retry_count` / `reprocess_success_count` | Việc sửa và phát lại có thực sự thành công không? |
| `dead_letter_write_failure_count` | Có nguy cơ mất dữ liệu ở đường lỗi không? |
| `parse_error_rate` / `reference_miss_rate` | Schema hay danh mục có thay đổi bất thường không? |
| `consumer_lag` / `event_to_publish_latency` | Việc cách ly có ảnh hưởng độ mới của kết quả không? |
| `quarantine_storage_bytes` | Vùng lỗi có vượt ngân sách lưu trữ không? |
| `reconciliation_mismatch_count` | Có bản ghi bị mất đường phân loại không? |

**Không trộn các đơn vị đếm:** số lần retry, số message nhận từ broker, số sự kiện nghiệp vụ duy nhất và số bản ghi đang tồn trong quarantine là các đại lượng khác nhau. Khi phát hiện chênh lệch, trước tiên phải đối chiếu **cùng phạm vi, cùng thời điểm và cùng định nghĩa trạng thái**.

## 11. Các lỗi thiết kế thường gặp

| Cách làm dễ sai | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Dùng `filter()` loại tất cả dữ liệu sai mà không log/quarantine | Mất dấu vết, kết quả tổng có thể thiếu | Phân loại theo hợp đồng và lưu lý do |
| Dùng `catch (Exception)` rồi trả giá trị mặc định `0` | Biến dữ liệu hỏng thành tiền/số lượng sai | Catch lỗi đúng tầng; quarantine |
| Retry mọi lỗi mãi mãi | Poison message chặn luồng, tốn tài nguyên | Phân loại transient/permanent, retry có hạn |
| Ack nguồn trước khi lưu bản ghi lỗi | Crash có thể làm mất bản ghi | Phối hợp commit, DLQ và checkpoint |
| Dùng `eventId` thay thế offset khi parse thất bại | Có thể chưa đọc được eventId | Lưu định danh envelope/nguồn |
| Coi duplicate là dữ liệu không hợp lệ | Làm tăng giả tỷ lệ lỗi nguồn | Đếm riêng duplicate theo ngữ nghĩa |
| Cùng ID payload khác vẫn ghi đè | Làm mất bất biến và che giấu xung đột | Quarantine conflict, xử lý theo version |
| Cho rằng SKU không tìm thấy là lỗi dữ liệu ngay cả khi DB timeout | Nhầm lỗi hạ tầng với lỗi nguồn | Phân biệt lookup miss và lookup failure |
| Sửa trực tiếp payload gốc trong quarantine | Mất khả năng kiểm toán và tái lập | Giữ bản gốc, liên kết bản sửa/version |
| Phát lại mà không có idempotency | Doanh thu hoặc trạng thái bị cập nhật hai lần | Khóa idempotency, sink/version/replay an toàn |
| Chỉ theo dõi số bản ghi accepted | Không thấy bản ghi lỗi và tồn đọng | Đối soát và dashboard cho mọi nhánh |
| Quarantine không có hạn mức hoặc người xử lý | Lỗi tồn đọng, hết bộ nhớ/đĩa | Owner, SLA xử lý, quota, cảnh báo |

## 12. Tự kiểm tra

### Câu hỏi

1. Dữ liệu `quantity="abc"` bị loại khỏi luồng doanh thu. Tại sao không thể chỉ dùng `filter()` rồi quên bản ghi này?
2. Bản ghi `eventId=E-01` được nhận hai lần với cùng nội dung. Nó nên được coi là **invalid**, **duplicate** hay **accepted hai lần**?
3. Một sự kiện có `sku=UNKNOWN`. Vì sao cần phân biệt **không tìm thấy trong danh mục** với **timeout khi gọi danh mục**?
4. Với batch gồm 9 bản ghi, 3 accepted, 1 duplicate và 4 quarantined, phép đối soát có đạt không? Cần làm gì?
5. Một worker ghi bản ghi sai vào DLQ thành công nhưng crash trước khi ack message gốc. Cần cơ chế nào để xử lý lần phát lại?
6. Tại sao `rowId`/offset vẫn quan trọng ngay cả khi một hệ thống có trường `eventId`?
7. R-08 có cùng `eventId` với R-01 nhưng số lượng khác. Tại sao không được coi là replay nguyên vẹn?
8. Một bản ghi sai được sửa và phát lại sau khi báo cáo kỳ đã công bố. Cần làm rõ điều gì để không làm thay đổi báo cáo âm thầm?
9. Trong streaming trạng thái tồn kho phải xử lý theo sequence, một bản ghi giữa chuỗi bị cách ly. Các sự kiện sau nên được xử lý thế nào?
10. Nếu 70% bản ghi đầu vào vào quarantine, những chỉ số và quyết định vận hành nào cần ưu tiên?

### Gợi ý trả lời

1. Vì như vậy không có số lượng, lý do, vị trí nguồn hay cơ chế sửa; báo cáo có thể thiếu mà không ai biết. Cần quarantine và đối soát.
2. **Duplicate**, nếu khóa và payload đúng như hợp đồng; chỉ đóng góp kết quả một lần.
3. Lookup miss thành công có thể là lỗi mã/danh mục; timeout là lỗi hạ tầng có thể retry. Gắn nhãn giống nhau làm chậm sửa nguyên nhân thực.
4. **Không đạt:** 3 + 1 + 4 = 8, còn một bản ghi chưa có trạng thái. Truy vết trước khi công bố kết quả đầy đủ.
5. Dùng **idempotent DLQ write** theo source position hoặc cơ chế giao dịch/commit phù hợp để không nhân đôi trường hợp lỗi; xử lý lại message theo chính sách.
6. Khi decode/parse lỗi có thể chưa lấy được `eventId`, và một `eventId` có thể xuất hiện nhiều lần nhận; `rowId`/offset giúp truy từng bản ghi nguồn.
7. Payload khác nên là **xung đột** cần điều tra; chọn bản đến sau có thể khiến dữ liệu bị thay đổi tùy thứ tự nhận.
8. Cần quy tắc **correction/backfill, version báo cáo, trạng thái tạm/chốt, idempotency và đối soát**.
9. Cần chặn hoặc đánh dấu **INCOMPLETE** theo khóa, dùng buffer có hạn và replay/sửa dữ liệu thiếu; không tự tuyên bố trạng thái mới nhất là đúng.
10. Theo dõi `quarantine_count_by_reason`, error rate, storage, oldest age, DLQ failures, source lag và thông lượng; cảnh báo owner, điều tra nguồn và áp dụng backpressure/quota theo hợp đồng.

## Ghi nhớ

- **Cách ly là đường xử lý có hợp đồng**, không phải thao tác xóa bản ghi.
- **Invalid, duplicate, filtered, pending và retryable failure là các tình huống khác nhau**; phải phân loại phù hợp với quy tắc nghiệp vụ.
- Mỗi bản ghi lỗi cần **mã lý do, dấu vết nguồn, phiên bản hợp đồng, trạng thái và đường giải quyết**.
- Đối soát trên các nhóm trạng thái **không chồng lấn** giúp phát hiện dữ liệu bị mất âm thầm.
- Việc sửa, phát lại và cập nhật kết quả phải **idempotent**, giữ bản gốc và có quy tắc thay đổi báo cáo.
- Trong **batch, streaming và xử lý phân tán**, đường cách ly phải phối hợp với **offset/checkpoint, state, cửa sổ thời gian, thứ tự, retry và backpressure** để không mất dữ liệu và không làm sai phép tổng hợp.

Trong **DATA_PROCESSING**, mục tiêu của chuẩn hóa không phải là giữ lại càng nhiều bản ghi bằng mọi giá, mà là **xác định bản ghi nào đủ điều kiện cho pipeline chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp**, đồng thời **bảo toàn những bản ghi không đạt điều kiện trong một luồng có thể kiểm tra, sửa chữa và đối soát**.
