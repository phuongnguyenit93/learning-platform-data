# Tài liệu hóa giả định về dữ liệu và trường hợp ngoài hợp đồng

> **Chương:** Hợp đồng xử lý  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Viết rõ các giả định đầu vào, cam kết đầu ra, cách nhận diện trường hợp ngoài hợp đồng và quyết định xử lý để pipeline có thể kiểm chứng, vận hành và thay đổi an toàn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **giả định (assumption)**, **điều khoản hợp đồng dữ liệu**, **bất biến (invariant)** và **trường hợp ngoài hợp đồng (out-of-contract case)**.
2. Tài liệu hóa giả định về schema, kiểu dữ liệu, null, đơn vị, khóa, tính duy nhất, thứ tự, thời gian, chất lượng và dữ liệu tham chiếu.
3. Quy định chính sách xử lý dữ liệu ngoài hợp đồng: từ chối, cách ly, thử lại, dừng xử lý, tái xử lý hay chuyển sang phiên bản hợp đồng khác.
4. Viết bảng ví dụ đầu vào/đầu ra và chỉ số đối soát để chứng minh pipeline xử lý nhất quán.
5. Thực hành cách kiểm tra hợp đồng bằng Java 17, Collections và Stream API; nhận ra yêu cầu bổ sung khi triển khai batch, streaming hoặc phân tán.

## 1. Vì sao phải ghi lại các giả định?

Một pipeline có thể gồm **chuẩn hóa → lọc → biến đổi → join → gom nhóm → tổng hợp**. Mỗi công đoạn đều ngầm đưa ra các quyết định:

- Dòng CSV không có số lượng là **bỏ dòng**, **điền số 0** hay **báo lỗi**?
- Hai bản ghi có cùng `eventId` là **phát lại cùng sự kiện** hay **xung đột dữ liệu**?
- Giá `"5,000"` có nghĩa là **năm nghìn** hay **năm phẩy không**? Đơn vị là VND hay USD?
- Một mã sản phẩm không có trong danh mục là dữ liệu sai hay danh mục đang cập nhật chậm?
- Sự kiện đến sau khi báo cáo đã chốt có làm thay đổi kết quả không?

Nếu không có hợp đồng, hai người triển khai có thể viết code đều chạy thành công nhưng tạo ra **hai tổng doanh thu khác nhau**.

Hợp đồng xử lý giúp cả **nguồn phát dữ liệu (producer)**, **pipeline (consumer/processor)** và **nơi sử dụng kết quả (downstream)** thống nhất: dữ liệu nào được hỗ trợ, cách hiểu các trường, kết quả phải có ý nghĩa gì và khi vi phạm thì hệ thống phải làm gì.

~~~mermaid
flowchart LR
    A["Producer: dữ liệu đầu vào"] --> B["Kiểm tra hợp đồng"]
    B -->|Hợp lệ| C["Chuẩn hóa, lọc, biến đổi, join"]
    C --> D["Gom nhóm và tổng hợp"]
    D --> E["Sink: kết quả + metadata"]
    B -->|Ngoài hợp đồng| F["Phân loại lỗi"]
    F --> G["Cách ly / yêu cầu sửa nguồn"]
    F --> H["Retry có điều kiện / dừng"]
    C -->|Lỗi xử lý hoặc phụ thuộc| H
    E --> I["Đối soát và giám sát"]
    G --> I
    H --> I
~~~

**Điểm cốt lõi:** Hợp đồng là cơ sở để **phát hiện và xử lý tình huống có chủ đích**. Việc chương trình tự chọn mặc định, tự bỏ bản ghi hoặc tự chuyển kiểu thường là một **quyết định nghiệp vụ**, cần được công bố.

## 2. Phân biệt bốn khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Giả định (assumption)** | Điều kiện mà thiết kế đang dựa vào, cần xác nhận với bên sở hữu dữ liệu | “Mỗi giao dịch có `eventId` ổn định qua các lần gửi lại” |
| **Điều khoản hợp đồng (contract rule)** | Quy tắc đã được xác nhận, được mô tả rõ để kiểm tra | “`eventId` bắt buộc, không rỗng và định danh một sự kiện bán hàng” |
| **Bất biến (invariant)** | Tính chất phải luôn đúng ở một công đoạn hoặc kết quả | “Một `eventId` hợp lệ đóng góp doanh thu tối đa một lần” |
| **Ngoài hợp đồng (out-of-contract)** | Đầu vào, tình huống vận hành hoặc yêu cầu vượt phạm vi đã cam kết | “Nhận sự kiện `REFUND` trong pipeline chỉ hỗ trợ `SALE`” |

Giả định **chưa được xác nhận** không nên được trình bày như một điều khoản nguồn đã cam kết. Trong tài liệu thiết kế, mỗi giả định quan trọng cần có **trạng thái xác nhận, người chịu trách nhiệm và cách xác minh**. Khi được xác nhận, giả định có thể trở thành điều khoản hoặc giới hạn của hợp đồng.

Một trường hợp ngoài hợp đồng cũng **không tự động đồng nghĩa với dữ liệu xấu**. Ví dụ `REFUND` có thể hoàn toàn hợp lệ đối với hệ thống bán hàng tổng thể, nhưng nằm ngoài **phạm vi của pipeline v1 chỉ tính doanh thu giao dịch bán**. Giải pháp có thể là định tuyến sang pipeline hoàn tiền hoặc nâng phiên bản hợp đồng.

## 3. Các nhóm giả định phải làm rõ

Trước khi viết một lệnh `filter()` hay `groupingBy()`, hãy kiểm tra những nhóm sau:

| Nhóm | Giả định thường gặp | Hậu quả nếu giả định sai |
| --- | --- | --- |
| **Nguồn và phạm vi** | Dữ liệu chỉ gồm giao dịch đã hoàn tất; không chứa bản nháp | Tính nhầm giao dịch chưa phát sinh doanh thu |
| **Schema và phiên bản** | Có các trường bắt buộc và phiên bản schema được hỗ trợ | Parser đọc nhầm trường hoặc loại sai dữ liệu |
| **Kiểu và cách mã hóa** | Số lượng là số nguyên thập phân; chuỗi UTF-8 | Chuyển kiểu sai, lỗi parse hoặc mất ký tự |
| **Null / thiếu / rỗng** | `eventId`, `sku`, `occurredAt` luôn có giá trị | NPE, khóa rỗng hoặc kết quả không thể truy vết |
| **Đơn vị / độ chính xác** | Giá lưu dưới dạng VND nguyên; nhiệt độ ở °C | Tổng hợp sai do quy đổi hoặc làm tròn |
| **Chuẩn hóa** | Mã SKU không phân biệt hoa/thường; ID sự kiện có phân biệt | Gộp nhầm hoặc tách nhầm khóa |
| **Khóa và tính duy nhất** | `eventId` giữ nguyên khi retry | Cùng sự kiện bị tính hai lần |
| **Thứ tự** | Sự kiện của một `orderId` có thứ tự logic hoặc sequence theo khóa | Cập nhật trạng thái sai khi đến đảo thứ tự |
| **Thời gian và múi giờ** | Timestamp có offset rõ ràng và được chuẩn hóa UTC | Sai ngày, sai cửa sổ báo cáo |
| **Dữ liệu đến muộn** | Bản ghi có thể đến sau thời điểm phát sinh; có chính sách chốt | Thiếu sự kiện hoặc thay đổi báo cáo không kiểm soát |
| **Join và dữ liệu tham chiếu** | Mã SKU tồn tại trong đúng phiên bản danh mục | Bỏ sót sản phẩm, lấy sai giá hoặc phân loại |
| **Lặp lại và giao nhận** | Nguồn có thể phát lại bản ghi khi retry | Tính trùng nếu sink không idempotent |
| **Quy mô / phân bố** | Số khóa, tần suất sự kiện, tỷ lệ lỗi có giới hạn thực tế | Hết RAM, nghẽn ở khóa nóng, backlog tăng |
| **Kết quả và độ mới** | Downstream chấp nhận kết quả tạm hay chỉ nhận bản cuối | Dashboard hiển thị sai kỳ vọng hoặc không biết kết quả còn thiếu |
| **Khôi phục / vận hành** | Có thể truy xuất lại bản ghi và checkpoint khi gặp lỗi | Không thể đối soát hoặc tái xử lý |

### 3.1. Nói chính xác về null, vắng mặt và giá trị mặc định

Ba trường hợp sau có thể có nghĩa khác nhau:

~~~json
{"quantity": null}
{}
{"quantity": 0}
~~~

- `null`: trường xuất hiện nhưng không có giá trị.
- **Vắng mặt:** nguồn không cung cấp trường đó.
- `0`: nguồn cung cấp giá trị số bằng không.

**Không được mặc định cả ba đều bằng 0** trừ khi nghiệp vụ đã xác nhận quy tắc đó. Với lượng bán, `quantity = 0` có thể là bản ghi không hợp lệ; với tồn kho chụp ảnh, 0 lại có thể là giá trị hợp lệ và quan trọng.

### 3.2. Mỗi giả định cần có bằng chứng xác nhận

Một bảng giả định hữu ích nên ghi:

| ID | Phát biểu | Trạng thái | Người xác nhận | Cách kiểm chứng |
| --- | --- | --- | --- | --- |
| A-01 | `eventId` ổn định giữa các lần retry | **Cần xác nhận** | Chủ sở hữu producer | Phát lại cùng sự kiện trên môi trường kiểm thử |
| A-02 | `unitPriceDong` là giá tại thời điểm bán | **Cần xác nhận** | Nghiệp vụ thanh toán | Đối chiếu chứng từ và giá lịch sử |
| A-03 | `sku` không phân biệt hoa/thường | **Đề xuất** | Chủ sở hữu danh mục | Kiểm tra quy ước mã SKU |
| A-04 | Mọi timestamp có múi giờ rõ ràng | **Cần xác nhận** | Chủ sở hữu nguồn sự kiện | Kiểm tra schema và mẫu dữ liệu thực |

Đây là **ví dụ trạng thái**, không khẳng định bất kỳ hệ thống thực tế nào đã chấp nhận các giả định đó. Khi còn chưa xác nhận, phải đánh dấu rủi ro và quyết định có được triển khai hay không.

## 4. Ví dụ hợp đồng v1: tổng hợp doanh thu bán hàng

Giả sử pipeline `SALES_REVENUE_V1` chỉ nhận các **sự kiện bán hàng đã hoàn tất** (`SALE`). Mục tiêu là tổng doanh thu gộp theo SKU của những sự kiện hợp lệ đã nhận. Ví dụ tập trung vào xử lý và đối soát, chưa tính hoàn tiền, chiết khấu hay thuế.

### 4.1. Đầu vào và phạm vi

| Trường | Kiểu/biểu diễn | Điều kiện |
| --- | --- | --- |
| `eventId` | Chuỗi | Bắt buộc, không rỗng; ổn định qua retry; phân biệt hoa/thường |
| `orderId` | Chuỗi | Bắt buộc, không rỗng; một đơn hàng có thể có nhiều sự kiện |
| `eventType` | Chuỗi | Phiên bản này chỉ hỗ trợ `SALE` |
| `sku` | Chuỗi | Bắt buộc; cắt khoảng trắng và chuẩn chữ hoa với `Locale.ROOT` |
| `quantity` | Số nguyên dài (`long`) dạng chuỗi đầu vào | Bắt buộc; sau parse phải lớn hơn 0 |
| `unitPriceDong` | Số nguyên dài dạng chuỗi đầu vào | Bắt buộc; không âm; đơn vị **VND**, giá đã ghi tại thời điểm bán |
| `occurredAt` | Chuỗi thời gian ISO-8601 có offset | Bắt buộc; parse thành `Instant`; dùng làm thời gian sự kiện |

**Các giả định đã chọn cho bài minh họa:**

1. Nguồn phát sự kiện `SALE` khi nghiệp vụ đã công nhận giao dịch; **không** tính `ORDER_CREATED`, `REFUND`, `CANCEL` trong v1.
2. Một `eventId` đại diện cho một sự kiện bán. Nếu nguồn gửi lại cùng nội dung thì chỉ tính một lần; nếu cùng ID nhưng nội dung nghiệp vụ khác thì đó là **xung đột**.
3. `orderId` không phải khóa loại trùng: một đơn có thể có nhiều dòng bán hợp lệ.
4. Mã SKU thuộc danh mục phiên bản đã được cố định cho lần chạy. Đơn giá lấy từ **sự kiện gốc**, không lấy từ giá bán hiện tại trong danh mục.
5. Số tiền là **VND nguyên**; tổng tiền bản ghi = `quantity × unitPriceDong`; dùng cộng/nhân có kiểm tra overflow.
6. Thứ tự nhận không làm thay đổi kết quả **tổng tiền đã đối soát** vì các giao dịch bán chỉ cộng tiền, nhưng vẫn phải chống trùng, thiếu dữ liệu và xung đột.
7. Một batch có phạm vi đầu vào xác định; kết quả chỉ khẳng định đã xử lý **các bản ghi thuộc batch đó**. Không mặc nhiên tuyên bố bao phủ mọi sự kiện đã phát sinh ngoài nguồn.

Ở hệ thống thật, các giả định này phải được chủ sở hữu nghiệp vụ và producer xác nhận, kèm phiên bản hợp đồng và thay đổi tương thích.

### 4.2. Đầu ra và bất biến

Đầu ra chính là tổng doanh thu theo `sku` trong phạm vi batch, cùng số bản ghi:

- `accepted`: số sự kiện hợp lệ **duy nhất** được tính.
- `duplicate`: số bản ghi phát lại có cùng khóa và nội dung chuẩn hóa.
- `quarantined`: số bản ghi không đáp ứng hợp đồng hoặc xung đột, được lưu để xử lý.
- `totalRevenueDong`: tổng doanh thu theo mọi SKU đã chấp nhận.
- `contractVersion`, `batchId`, thời điểm xử lý và nguồn/snapshot danh mục cần được gắn trong hệ thống thực để có thể tái lập và truy vết.

Bất biến đối soát **cho một batch và cách phân loại không chồng lấn**:

\[
N_{\text{input}}=N_{\text{accepted}}+N_{\text{duplicate}}+N_{\text{quarantined}}
\]

Ngoài ra:

\[
\text{totalRevenueDong}
=\sum_{\text{event hợp lệ duy nhất}}(\text{quantity}\times\text{unitPriceDong})
=\sum_{\text{SKU}}\text{revenueBySku}
\]

Nếu hệ thống hỗ trợ cả hoàn tiền, hoàn tiền cần được mô hình hóa rõ theo **phiên bản hợp đồng và quy tắc riêng**, không tự biến bản ghi `REFUND` thành giao dịch bán với số lượng âm.

## 5. Các trường hợp ngoài hợp đồng và chính sách xử lý

**Phát hiện** vi phạm chưa đủ; mỗi trường hợp cần có **hành động, thông tin lưu lại, cơ chế báo và trách nhiệm xử lý**.

| Trường hợp | Dấu hiệu | Hành động khởi đầu đề xuất | Ai cần xử lý? |
| --- | --- | --- | --- |
| Thiếu trường bắt buộc | Không có `eventId` hoặc `occurredAt` | **Cách ly**, ghi mã lỗi và yêu cầu sửa nguồn | Producer |
| Sai kiểu / cú pháp | `quantity = "hai"` hoặc timestamp không parse được | **Cách ly**, giữ giá trị gốc có kiểm soát truy cập | Producer |
| Ngoài miền nghiệp vụ | `quantity = 0` với giao dịch `SALE` | **Cách ly**, không tự thay thành 1 | Nghiệp vụ + producer |
| Loại sự kiện chưa hỗ trợ | `eventType = REFUND` | **Định tuyến sang quy trình hỗ trợ** hoặc cách ly có mã lỗi | Chủ hợp đồng / downstream |
| Không có SKU tham chiếu | `sku = UNKNOWN` | **Cách ly/tạm giữ**, kiểm tra độ mới danh mục | Chủ danh mục |
| Phát lại giống hệt | Cùng `eventId`, nội dung chuẩn hóa bằng nhau | **Loại tác động trùng**, tăng chỉ số duplicate | Pipeline |
| Trùng ID, khác nội dung | Cùng `eventId`, quantity hoặc giá khác | **Cách ly xung đột**, báo đối soát | Producer + nghiệp vụ |
| Số tiền vượt phạm vi | `quantity × unitPriceDong` overflow | **Từ chối bản ghi**, điều tra dữ liệu/kiểu số | Nghiệp vụ + pipeline |
| Tổng hợp vượt phạm vi | Tổng toàn batch overflow hoặc trạng thái không nhất quán | **Dừng công đoạn**, không công bố kết quả sai | Pipeline/on-call |
| Nguồn phụ trợ không sẵn sàng | Lỗi mạng khi tra danh mục | **Retry có giới hạn và backoff**; nếu vẫn lỗi thì báo sự cố | Vận hành + chủ nguồn phụ trợ |
| Dữ liệu đến muộn | Sự kiện của kỳ báo cáo đã chốt | Xử lý theo **allowed lateness và chính sách điều chỉnh** | Nghiệp vụ báo cáo |
| Thiếu sequence hoặc đảo thứ tự | Không thể áp dụng cập nhật trạng thái đúng thứ tự | **Đệm có giới hạn**, báo thiếu; chặn trạng thái chưa hoàn tất | Producer + pipeline |
| Schema mới chưa hỗ trợ | Thêm hoặc đổi ý nghĩa trường phá tương thích | **Từ chối phiên bản lạ**, thương lượng phiên bản | Chủ hợp đồng |
| Tốc độ đến vượt năng lực | Backlog liên tục tăng, bộ đệm gần đầy | **Backpressure/điều tiết**, lưu bền vững hoặc mở rộng đúng nút thắt | Vận hành |

**Không nên gộp mọi lỗi thành một nhánh “bỏ qua”.** Trường hợp dữ liệu không hợp lệ, lỗi tạm thời của hạ tầng và sự kiện hợp lệ nhưng đến muộn là ba vấn đề khác nhau, đòi hỏi chính sách khác nhau.

### 5.1. Phân biệt các hành động

| Hành động | Khi phù hợp | Điều kiện kèm theo |
| --- | --- | --- |
| **Reject tại cửa nhận** | Nguồn có thể nhận phản hồi và sửa ngay | Trả mã lỗi ổn định, không nhận nhầm thành công |
| **Quarantine / cách ly** | Cần giữ bản ghi lỗi để kiểm tra hoặc sửa sau | Giữ lý do, mã tham chiếu, thời gian, phiên bản; bảo vệ dữ liệu nhạy cảm |
| **Skip có ghi nhận** | Hợp đồng *cho phép rõ* bỏ một lớp dữ liệu và không làm sai kết quả | Có chỉ số số lượng và minh bạch về phạm vi |
| **Retry với backoff** | Lỗi thoáng qua, như timeout kết nối | Giới hạn số lần, kiểm soát tải và idempotency |
| **Fail fast / dừng lô** | Không thể tin cậy kết quả, như sai schema toàn nguồn hoặc overflow tổng | Không ghi kết quả một phần như bản chính thức |
| **Reprocess / backfill** | Dữ liệu được sửa hoặc đến muộn sau xử lý | Có nguồn gốc, phiên bản, idempotency và cách thay kết quả cũ |
| **Nâng phiên bản hợp đồng** | Có loại sự kiện/trường mới cần hỗ trợ lâu dài | Có người duyệt, kiểm thử tương thích và kế hoạch chuyển đổi |

Trong streaming, cách ly một bản ghi không đồng nghĩa dữ liệu đó đã được xử lý về mặt nghiệp vụ. Hệ thống phải phân biệt **đã tiếp nhận**, **đã phân loại**, **đã áp dụng thành công** và **còn chờ sửa**.

### 5.2. Cẩn trọng với retry

Retry chỉ giúp với lỗi có thể phục hồi: mạng chập chờn, dịch vụ tham chiếu tạm ngừng, tranh chấp tài nguyên nhất thời. Retry nhiều lần **không thể biến `quantity = "hai"` thành số hợp lệ**. Ngược lại, nếu ghi tiền đã thành công nhưng worker mất kết nối trước khi nhận xác nhận, retry có thể cộng doanh thu hai lần trừ khi có khóa idempotency hoặc cơ chế giao dịch phù hợp.

### 5.3. Quy tắc ưu tiên khi nhiều lỗi cùng xuất hiện

Một bản ghi có thể đồng thời sai `quantity`, thiếu `occurredAt` và có `sku` không tồn tại. Hợp đồng nên ghi rõ **thứ tự kiểm tra** và cách báo:

- **Fail-first:** báo mã lỗi đầu tiên theo thứ tự kiểm tra đã định; đơn giản, dễ thực thi.
- **Collect-all:** thu mọi vi phạm có thể xác định an toàn; thuận tiện cho producer sửa nhiều lỗi một lần.

Hai cách đều hợp lệ khi nhất quán. Không nên lấy thứ tự ngẫu nhiên của `HashMap` hay thứ tự song song của các worker làm quy tắc chọn lỗi.

## 6. Ví dụ đầu vào, cách phân loại và kết quả

Giả sử batch có **9 bản ghi**, dùng danh mục SKU cố định gồm `PEN` và `BOOK`. Giá VND nằm trong từng sự kiện.

| Bản ghi | Nội dung chính | Phân loại | Lý do |
| ---: | --- | --- | --- |
| 1 | `S-001, SALE, pen, qty=2, price=5000` | Chấp nhận | Chuẩn hóa `pen` thành `PEN` |
| 2 | `S-002, SALE, BOOK, qty=1, price=20000` | Chấp nhận | Hợp lệ |
| 3 | `S-002` gửi lại đúng nội dung | Duplicate | Không tính lần hai |
| 4 | `S-003, SALE, PEN, qty=0` | Quarantine | `INVALID_QUANTITY` |
| 5 | `S-004, REFUND, PEN` | Quarantine | `UNSUPPORTED_EVENT_TYPE` |
| 6 | `S-005, SALE, UNKNOWN` | Quarantine | `UNKNOWN_SKU` |
| 7 | `S-006, SALE, PEN`, timestamp sai cú pháp | Quarantine | `INVALID_EVENT_TIME` |
| 8 | `S-007, SALE, PEN, qty=3, price=5000` | Chấp nhận | Hợp lệ |
| 9 | `S-001` gửi lại nhưng `qty=4` | Quarantine | `EVENT_ID_CONFLICT` |

Sau phân loại:

| Chỉ số | Giá trị |
| --- | ---: |
| Tổng số bản ghi đầu vào | **9** |
| Sự kiện hợp lệ duy nhất | **3** |
| Bản ghi duplicate | **1** |
| Bản ghi quarantine | **5** |
| Doanh thu `BOOK` | **20.000 VND** |
| Doanh thu `PEN` | **25.000 VND** |
| **Tổng doanh thu** | **45.000 VND** |

Kiểm tra đối soát: **9 = 3 + 1 + 5** và **45.000 = 20.000 + 25.000**. Việc cách ly không có nghĩa là số doanh thu chính thức của cả doanh nghiệp chắc chắn bằng 45.000 VND: đây là **kết quả trên những sự kiện v1 hợp lệ của batch**; các bản ghi chờ sửa và các loại sự kiện khác có thể dẫn tới điều chỉnh về sau theo hợp đồng.

## 7. Java 17: hiện thực kiểm tra hợp đồng ở đầu pipeline

Ví dụ dưới đây dùng **Java Collections và Stream API** để kiểm tra, chuẩn hóa, loại trùng, tra cứu danh mục SKU, gom nhóm và tính tổng doanh thu. Chương trình chạy trên **Java 17 trở lên**, với các dữ liệu minh họa được định nghĩa ngay trong mã.

Lưu thành **ProcessingContractDemo.java**:

~~~java
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class ProcessingContractDemo {
    // Raw: cho phep giu chuoi goc de phan loai loi parse.
    record RawEvent(
        String eventId, String orderId, String eventType, String sku,
        String quantity, String unitPriceDong, String occurredAt
    ) {}

    // Sale: du lieu da duoc kiem tra va chuan hoa.
    record Sale(
        String eventId, String orderId, String sku, String category,
        long quantity, long unitPriceDong, Instant occurredAt
    ) {}

    record Rejection(String eventId, String reason) {}

    static String required(String value, String reason) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(reason);
        }
        return value.trim();
    }

    static long readLong(String raw, String missingReason, String invalidReason) {
        String text = required(raw, missingReason);
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(invalidReason);
        }
    }

    static Sale validateAndNormalize(
        RawEvent raw, Map<String, String> categoryBySku
    ) {
        if (raw == null) {
            throw new IllegalArgumentException("NULL_RECORD");
        }

        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String orderId = required(raw.orderId(), "MISSING_ORDER_ID");
        String type = required(raw.eventType(), "MISSING_EVENT_TYPE")
            .toUpperCase(Locale.ROOT);
        if (!type.equals("SALE")) {
            throw new IllegalArgumentException("UNSUPPORTED_EVENT_TYPE");
        }

        String sku = required(raw.sku(), "MISSING_SKU")
            .toUpperCase(Locale.ROOT);
        String category = categoryBySku.get(sku);
        if (category == null) {
            throw new IllegalArgumentException("UNKNOWN_SKU");
        }

        long qty = readLong(
            raw.quantity(), "MISSING_QUANTITY", "INVALID_QUANTITY_FORMAT");
        if (qty <= 0) {
            throw new IllegalArgumentException("INVALID_QUANTITY");
        }

        long price = readLong(
            raw.unitPriceDong(), "MISSING_PRICE", "INVALID_PRICE_FORMAT");
        if (price < 0) {
            throw new IllegalArgumentException("INVALID_PRICE");
        }

        Instant time;
        try {
            time = Instant.parse(
                required(raw.occurredAt(), "MISSING_EVENT_TIME"));
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("INVALID_EVENT_TIME");
        }

        try {
            Math.multiplyExact(qty, price);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException("AMOUNT_OVERFLOW");
        }

        return new Sale(id, orderId, sku, category, qty, price, time);
    }

    public static void main(String[] args) {
        // Snapshot danh muc duoc co dinh trong mot batch.
        Map<String, String> categoryBySku = Map.of(
            "PEN", "VAN_PHONG_PHAM",
            "BOOK", "SACH"
        );

        List<RawEvent> input = List.of(
            new RawEvent("S-001", "O-01", "SALE", " pen ", "2",
                "5000", "2026-11-01T09:01:00Z"),
            new RawEvent("S-002", "O-02", "SALE", "BOOK", "1",
                "20000", "2026-11-01T09:02:00Z"),
            new RawEvent("S-002", "O-02", "SALE", "BOOK", "1",
                "20000", "2026-11-01T09:02:00Z"),
            new RawEvent("S-003", "O-03", "SALE", "PEN", "0",
                "5000", "2026-11-01T09:03:00Z"),
            new RawEvent("S-004", "O-04", "REFUND", "PEN", "1",
                "5000", "2026-11-01T09:04:00Z"),
            new RawEvent("S-005", "O-05", "SALE", "UNKNOWN", "1",
                "5000", "2026-11-01T09:05:00Z"),
            new RawEvent("S-006", "O-06", "SALE", "PEN", "1",
                "5000", "2026-13-01T09:06:00Z"),
            new RawEvent("S-007", "O-07", "SALE", "PEN", "3",
                "5000", "2026-11-01T09:07:00Z"),
            new RawEvent("S-001", "O-01", "SALE", "PEN", "4",
                "5000", "2026-11-01T09:01:00Z")
        );

        Map<String, Sale> accepted = new LinkedHashMap<>();
        List<Rejection> quarantined = new ArrayList<>();
        int duplicates = 0;

        for (RawEvent raw : input) {
            try {
                Sale sale = validateAndNormalize(raw, categoryBySku);
                Sale previous = accepted.putIfAbsent(sale.eventId(), sale);
                if (previous != null) {
                    if (previous.equals(sale)) {
                        duplicates++;
                    } else {
                        quarantined.add(new Rejection(
                            sale.eventId(), "EVENT_ID_CONFLICT"));
                    }
                }
            } catch (IllegalArgumentException ex) {
                quarantined.add(new Rejection(
                    raw == null ? "<null>" : raw.eventId(),
                    ex.getMessage()));
            }
        }

        // Aggregate sau khi da kiem tra va deduplicate.
        Map<String, Long> revenueBySku = accepted.values().stream()
            .collect(Collectors.toMap(
                Sale::sku,
                sale -> Math.multiplyExact(
                    sale.quantity(), sale.unitPriceDong()),
                (a, b) -> Math.addExact(a, b),
                TreeMap::new
            ));

        long totalDong = revenueBySku.values().stream()
            .reduce(0L, (a, b) -> Math.addExact(a, b));

        // Kiem tra bat bien; khong cong bo ket qua neu doi soat sai.
        if (input.size() != accepted.size() + duplicates + quarantined.size()
                || accepted.size() != 3 || duplicates != 1
                || quarantined.size() != 5 || totalDong != 45000L) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        revenueBySku.forEach((sku, dong) ->
            System.out.printf("%s=%d VND%n", sku, dong));
        System.out.printf("input=%d accepted=%d duplicates=%d quarantined=%d%n",
            input.size(), accepted.size(), duplicates, quarantined.size());
        System.out.println("total=" + totalDong + " VND");

        Map<String, Long> reasons = quarantined.stream()
            .collect(Collectors.groupingBy(
                Rejection::reason, TreeMap::new, Collectors.counting()));
        reasons.forEach((reason, count) ->
            System.out.printf("quarantine.%s=%d%n", reason, count));
    }
}
~~~

Chạy:

~~~bash
javac ProcessingContractDemo.java
java ProcessingContractDemo
~~~

Đầu ra mong đợi:

~~~text
BOOK=20000 VND
PEN=25000 VND
input=9 accepted=3 duplicates=1 quarantined=5
total=45000 VND
quarantine.EVENT_ID_CONFLICT=1
quarantine.INVALID_EVENT_TIME=1
quarantine.INVALID_QUANTITY=1
quarantine.UNKNOWN_SKU=1
quarantine.UNSUPPORTED_EVENT_TYPE=1
~~~

### 7.1. Những điều ví dụ làm rõ

- `RawEvent` giữ dạng chuỗi nguồn để phát hiện sai kiểu và báo mã lỗi; `Sale` chứa dữ liệu đã qua kiểm tra.
- `required()` phân biệt giá trị bắt buộc thiếu/rỗng với giá trị hợp lệ; chương trình **không tự thay null thành số 0**.
- `sku` được chuẩn hóa bằng `Locale.ROOT`; `eventId` chỉ cắt khoảng trắng và **giữ phân biệt hoa/thường** theo hợp đồng của ví dụ.
- `Instant.parse()` yêu cầu timestamp parse được thành thời điểm có offset; không đoán múi giờ nếu đầu vào thiếu.
- `categoryBySku` là nguồn tham chiếu để **tra cứu/join phân loại** và kiểm tra SKU tồn tại; đơn giá vẫn lấy từ bản ghi bán hàng.
- `putIfAbsent()` chỉ cho một `eventId` hợp lệ đóng góp kết quả một lần; `.equals()` phân biệt replay tương đương với nội dung xung đột.
- `Math.multiplyExact()` và `Math.addExact()` làm lỗi overflow được phát hiện thay vì tạo giá trị sai âm thầm.
- Bảng `reasons` cung cấp số lượng theo **mã lỗi** để đối soát và hỗ trợ sửa dữ liệu nguồn.

### 7.2. Giới hạn cần công bố

Đoạn mã chạy **một batch trong bộ nhớ**, phù hợp để minh họa điều khoản. Nó **chưa** tự cung cấp vùng cách ly bền vững, giám sát, checkpoint, đánh giá ngưỡng tỷ lệ lỗi hoặc xử lý transaction với sink. Trong hệ thống thực:

- Nếu một sự kiện được gửi lại sau khi khởi động lại, `accepted` trong bộ nhớ không còn; cần trạng thái bền vững, khóa idempotency ở sink hoặc cơ chế giao dịch nhất quán.
- Giả định danh mục cố định cho một lần chạy; nếu dữ liệu tham chiếu thay đổi, cần phiên bản hoặc snapshot để tái lập kết quả.
- Quy tắc `.equals()` của `Sale` so sánh các trường đã chuẩn hóa, gồm cả `category` được join. Việc so sánh có ý nghĩa chỉ khi cùng phiên bản danh mục; hệ thống thật nên định nghĩa rõ **dấu vân tay nghiệp vụ của sự kiện gốc** độc lập với thuộc tính bổ sung có thể thay đổi.
- Không nên coi kết quả `quarantined` chỉ là con số: cần lưu ID/correlation, payload hoặc tham chiếu bảo mật, lý do, thời điểm, phiên bản và kết quả sửa chữa.
- Nếu bản ghi được gửi lại ở lần chạy khác, hoặc sự kiện bị bỏ sót từ nguồn, bất biến của **một batch** không tự chứng minh toàn bộ hoạt động bán hàng đã đầy đủ.
- `Instant.parse()` kiểm tra **cú pháp** thời gian; còn yêu cầu sự kiện không quá tương lai, không quá cũ hoặc thuộc đúng kỳ cần được thiết kế bằng quy tắc riêng.
- `Long.parseLong()` chấp nhận biểu diễn số nguyên của Java; nếu hợp đồng nghiêm ngặt chỉ cho chữ số ASCII không có dấu, cần thêm bước kiểm tra mẫu trước khi parse.

**Quan trọng:** Không được lấy tổng doanh thu đã tính từ ba sự kiện hợp lệ rồi tự đánh dấu mọi bản ghi còn lại là xử lý xong. Bản ghi cách ly cần có vòng đời và quyết định nghiệp vụ độc lập.

## 8. Batch, streaming và phân tán thay đổi cách thực thi hợp đồng ra sao?

Một hợp đồng rõ ràng phải giữ được **ngữ nghĩa dữ liệu**, dù cách chạy khác nhau.

| Yếu tố | Batch | Streaming | Phân tán |
| --- | --- | --- | --- |
| **Phạm vi dữ liệu** | Batch ID, snapshot, kỳ xử lý và thời điểm chốt | Sự kiện liên tục, cửa sổ và trạng thái tiến độ | Phân vùng dữ liệu/khóa qua nhiều nút |
| **Tính duy nhất** | Loại trùng trong batch, đối soát với kỳ khác nếu cần | Lưu trạng thái hoặc ghi idempotent qua retry | Duy trì khóa idempotency nhất quán giữa các worker |
| **Thứ tự** | Có thể nhóm/sort trước khi áp dụng | Cần quy tắc per-key, buffer và xử lý gap nếu thứ tự quan trọng | Phân vùng khóa và chuyển state không làm đảo logic |
| **Độ trễ và độ mới** | Thời gian hoàn tất lô, kỳ dữ liệu được bao phủ | Event-to-publish, ingest-to-publish, consumer lag, watermark | Đo cả thời gian mạng, chuyển phân vùng và sink |
| **Lỗi ngoài hợp đồng** | Báo lỗi lô hoặc cách ly từng bản ghi theo chính sách | Dead-letter/quarantine, retry, không chặn mãi một phân vùng | Gom và đối soát số lỗi từ mọi nút |
| **Khôi phục** | Re-run có kiểm soát, ghi kết quả theo version | Checkpoint, replay, state TTL và cập nhật kết quả | Khôi phục state và ghi sink nhất quán sau lỗi nút |
| **Tài nguyên** | Kích thước batch, RAM, I/O | Kích thước state, buffer, backpressure | Phân bố khóa, skew, CPU/network, shuffle |

Ví dụ, xử lý lại sự kiện của ngày cũ trong **batch** thường dễ kiểm soát bằng cách tạo báo cáo theo `batchId` và thay thế phiên bản trước. Với **streaming**, một sự kiện cũ đến muộn có thể làm thay đổi cửa sổ đã công bố; cần **watermark, allowed lateness và cách phát bản sửa đổi**. Với **xử lý phân tán**, một `eventId` trùng xuất hiện ở hai worker vẫn phải tính một lần nếu hợp đồng yêu cầu vậy.

### 8.1. Tác động đến thông lượng, độ trễ và tài nguyên

Một chính sách hợp đồng càng nghiêm ngặt càng có thể đòi hỏi lưu trạng thái và kiểm tra bổ sung:

- Lưu `eventId` lâu hơn giúp phát hiện replay muộn, nhưng làm tăng dung lượng state và chi phí checkpoint.
- Đợi danh mục đồng bộ giúp join chính xác hơn, nhưng có thể tăng độ trễ xuất bản.
- Giữ sự kiện sai thứ tự trong buffer giúp bảo toàn logic theo khóa, nhưng tăng RAM/đĩa; nếu thiếu bản ghi vĩnh viễn cần giới hạn và đường xử lý ngoại lệ.
- Cách ly bản ghi lỗi và tiếp tục có thể giữ thông lượng cho bản ghi tốt, nhưng downstream phải biết kết quả chỉ phản ánh **tập đã chấp nhận**, không phải mọi sự kiện nguồn.

Không thể lấy **tốc độ xử lý cao** làm bằng chứng pipeline đã đáp ứng hợp đồng. Cần đo đồng thời tính đúng đắn, độ trễ, thông lượng và tài nguyên.

## 9. Vòng đời quản lý giả định và ngoại lệ

Hợp đồng cần được cập nhật khi nguồn, nghiệp vụ hoặc thiết kế pipeline thay đổi. Một vòng đời thực tế:

~~~mermaid
flowchart LR
    A["Phát hiện giả định"] --> B["Ghi rõ điều kiện và rủi ro"]
    B --> C["Xác nhận với chủ sở hữu"]
    C --> D["Gắn phiên bản + quy tắc kiểm tra"]
    D --> E["Giám sát và đối soát"]
    E --> F{"Có vi phạm / thay đổi?"}
    F -->|Có| G["Phân loại, sửa nguồn hoặc nâng hợp đồng"]
    G --> C
    F -->|Không| E
~~~

Trong tài liệu hợp đồng, mỗi quy tắc quan trọng nên có:

| Trường | Ý nghĩa |
| --- | --- |
| `contractId` / `version` | Tên và phiên bản áp dụng |
| `owner` | Người hoặc nhóm có quyền xác nhận ngữ nghĩa dữ liệu |
| `assumptionId` | Mã giả định giúp truy vết thảo luận và quyết định |
| `status` | Proposed, Confirmed, Rejected hoặc Deprecated |
| `rule` | Điều kiện kiểm tra được, không dùng từ mơ hồ |
| `evidence` | Schema, test, ví dụ dữ liệu hoặc xác nhận của producer |
| `violationCode` | Mã lỗi ổn định cho tình huống vi phạm |
| `action` | Reject, quarantine, retry, fail hoặc reprocess |
| `destination` | Nơi đến của dữ liệu lỗi và kết quả xử lý |
| `metrics` | Số lượng, tỷ lệ, tuổi lỗi, thời gian sửa, tác động đầu ra |
| `compatibility` | Quy tắc khi producer chuyển sang phiên bản mới |
| `changeLog` | Ngày, lý do, người phê duyệt và phạm vi áp dụng |

### 9.1. Mẫu ghi một điều khoản

~~~yaml
contractId: SALES_REVENUE
version: 1
ruleId: S-DEDUP-001
owner: sales-data-owner
rule: "Trong phạm vi v1, eventId định danh duy nhất một sự kiện SALE."
condition: "eventId không rỗng; ổn định qua retry."
onExactReplay: "Không tính lại; tăng duplicate_count."
onConflictingReplay: "Quarantine; ghi EVENT_ID_CONFLICT."
verification:
  - "Phát lại cùng eventId và cùng payload."
  - "Phát lại cùng eventId nhưng quantity thay đổi."
  - "Khởi động lại consumer và phát lại sự kiện."
metrics:
  - accepted_count
  - duplicate_count
  - quarantine_count
  - conflict_count
status: proposed
~~~

Đây là **mẫu minh họa** để đưa vào tài liệu thiết kế, chưa phải schema bắt buộc của bất kỳ công cụ nào. `owner` và `status` là thông tin minh họa, cần được thay bằng giá trị thực sau khi được xác nhận.

### 9.2. Thay đổi tương thích và phá tương thích

Ví dụ producer thêm trường không bắt buộc `sourceChannel`: có thể tương thích nếu consumer không phụ thuộc thứ tự trường và chấp nhận trường lạ. Nhưng đổi `unitPriceDong` từ VND nguyên sang **đơn vị xu hoặc USD**, hoặc đổi cách cấp `eventId`, là thay đổi có thể làm sai kết quả dù tên trường vẫn giữ nguyên.

Do đó khi đổi hợp đồng, cần:

1. Ghi **ý nghĩa mới** và phiên bản chịu ảnh hưởng.
2. Đánh giá producer và tất cả downstream, kể cả báo cáo và job backfill.
3. Có dữ liệu mẫu và kiểm thử tương thích cho phiên bản cũ/mới.
4. Quy định ngày chuyển đổi, khả năng chạy song song và cách đối soát.
5. Không âm thầm nhận kiểu dữ liệu hoặc event type mới theo mặc định nếu chưa có quy tắc hợp lệ.

## 10. Kiểm chứng hợp đồng bằng tình huống thực tế

Một bộ kiểm chứng cần thử cả dữ liệu đúng lẫn **đường ngoại lệ**:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Một sự kiện SALE hợp lệ | Được chấp nhận; doanh thu tính một lần |
| `sku = " pen "` | Chuẩn thành `PEN` nếu hợp đồng cho phép |
| `eventId` null hoặc chỉ có khoảng trắng | Cách ly với mã thiếu event ID |
| `quantity = "abc"` | Cách ly lỗi parse; không tự đổi thành 0 |
| `quantity = 0` | Cách ly `INVALID_QUANTITY` |
| `eventType = REFUND` trong pipeline v1 | Định tuyến/cách ly; không nhập vào doanh thu SALE |
| SKU không có trong danh mục | Cách ly/đợi sửa danh mục theo chính sách |
| Sự kiện gửi lại nguyên vẹn | Tăng duplicate; doanh thu giữ nguyên |
| Cùng `eventId` nhưng payload khác | Ghi conflict; không tự lấy bản ghi đến sau |
| Phép nhân hoặc tổng cộng overflow | Không công bố kết quả sai |
| Timestamp thiếu múi giờ hoặc sai cú pháp | Từ chối theo quy tắc thời gian |
| Dữ liệu đến muộn vượt cửa sổ cho phép | Gắn trạng thái theo chính sách sửa/chốt |
| Consumer khởi động lại sau khi ghi sink | Phát lại không làm nhân đôi tác động |
| Dữ liệu bị lỗi tỷ lệ cao | Phát cảnh báo theo ngưỡng và quy tắc báo cáo |
| Producer thay schema/đơn vị tiền | Nhận diện phiên bản không tương thích, không âm thầm tính |

### Chỉ số vận hành nên có

| Chỉ số | Mục đích |
| --- | --- |
| `input_count`, `accepted_count` | Tổng số nhận và số đã áp dụng |
| `duplicate_count`, `conflict_count` | Phân biệt retry bình thường với xung đột khóa |
| `quarantine_count` và `quarantine_by_reason` | Theo dõi loại lỗi, tần suất và xu hướng |
| `quarantine_oldest_age` | Biết dữ liệu lỗi đang tồn đọng bao lâu |
| `reference_lookup_miss_rate` | Theo dõi lỗi join với danh mục |
| `event_to_publish_latency` / `consumer_lag` | Biết kết quả có đáp ứng yêu cầu độ mới không |
| `replay_count`, `checkpoint_age`, `recovery_time` | Kiểm chứng an toàn khi lỗi/khởi động lại |
| `source_count_vs_accepted_and_exceptions` | Đối soát giữa dữ liệu nguồn và kết quả áp dụng |

Mọi chỉ số phải gắn với **phạm vi và khoảng thời gian**. Chẳng hạn tỷ lệ lỗi theo ngày không thể so trực tiếp với tổng số accepted tích lũy từ khi hệ thống bắt đầu chạy. Cũng không nên lấy `quarantine_count = 0` làm bằng chứng dữ liệu sạch nếu pipeline chưa phân biệt đúng các loại lỗi.

## 11. Tự kiểm tra

### Câu hỏi

1. Pipeline giả định `quantity` luôn là số nguyên dương, nhưng producer gửi `"2.5"`. Đây là dữ liệu ngoài hợp đồng hay chỉ cần tự làm tròn về 3? Cần làm gì?
2. `eventId = "SALE-9"` đến hai lần với cùng nội dung. Lần thứ hai phải ảnh hưởng đến doanh thu và chỉ số theo cách nào?
3. Cùng `eventId` nhưng lần thứ hai có `unitPriceDong` khác. Vì sao không nên mặc nhiên giữ bản ghi cuối?
4. Một SKU mới không có trong snapshot danh mục. Khi nào nên quarantine và khi nào nên retry?
5. Chương trình chạy đúng khi chỉ có một worker, nhưng sau khi triển khai phân tán, một sự kiện được tính hai lần. Giả định hoặc bất biến nào cần được kiểm tra lại?
6. Báo cáo theo ngày cần dữ liệu đầy đủ, nhưng có sự kiện của ngày hôm qua đến sau khi báo cáo đã chốt. Hợp đồng phải làm rõ những quyết định nào?
7. Nếu `input_count = 120`, `accepted_count = 100`, `duplicate_count = 5` và `quarantine_count = 12`, phép đối soát có đạt không? Cần làm gì?
8. Một schema mới thêm `discountDong` và thay ý nghĩa doanh thu thành đã trừ chiết khấu. Vì sao đây có thể là thay đổi phá tương thích?

### Đáp án gợi ý

1. Là **ngoài hợp đồng** nếu hợp đồng chỉ cho số nguyên. Cần cách ly hoặc yêu cầu producer sửa; chỉ làm tròn khi nghiệp vụ đã duyệt quy tắc và sai số.
2. Không làm doanh thu tăng; tăng **duplicate_count** và giữ đủ thông tin truy vết.
3. Cùng ID nhưng khác nội dung có thể là lỗi nguồn hoặc sửa dữ liệu chưa được định nghĩa. Cần báo **conflict**, dùng quy trình sửa/version có thẩm quyền.
4. **Quarantine** khi SKU thật sự không hợp lệ hoặc chưa có chính sách bổ sung. **Retry có giới hạn** khi dữ liệu tham chiếu tạm thời không sẵn sàng/đang đồng bộ và hợp đồng cho phép đợi; vẫn phải bảo vệ tài nguyên.
5. Kiểm tra **khóa idempotency, phân vùng, trạng thái dedup bền vững, retry và sink**; bất biến “mỗi sự kiện hợp lệ đóng góp một lần” phải đúng trên toàn bộ hệ thống.
6. Quy định **event time, múi giờ, thời gian cho phép đến muộn, thời điểm chốt và phương thức điều chỉnh hoặc tái công bố báo cáo**.
7. **Không đạt** vì 100 + 5 + 12 = 117, thiếu 3 bản ghi. Phải truy vết các trạng thái chưa phân loại hoặc lỗi đo đếm trước khi công bố kết quả đầy đủ.
8. Downstream cũ có thể vẫn parse được schema nhưng hiểu sai công thức doanh thu, dẫn tới số liệu không còn cùng ngữ nghĩa. Cần phiên bản và kế hoạch chuyển đổi.

## Ghi nhớ

- **Giả định cần được ghi, xác nhận và kiểm chứng**; điều khoản hợp đồng là quy tắc có thể thực thi, bất biến là tính chất đầu ra phải giữ.
- **Ngoài hợp đồng không đồng nghĩa với “bỏ đi”**: cần phân loại tình huống, cách xử lý, người chịu trách nhiệm và đường truy vết.
- **Không tự áp đặt mặc định** cho null, sai kiểu, đơn vị tiền, timezone, khóa trùng, thứ tự và sự kiện đến muộn.
- **Đối soát là bắt buộc:** số nhận phải khớp tổng các nhóm xử lý không chồng lấn, và kết quả tổng hợp phải khớp các sự kiện được chấp nhận.
- **V1 của hợp đồng phải có phiên bản, phạm vi và hành vi ngoại lệ rõ ràng** để producer, pipeline và downstream có thể cùng xác nhận.
- Khi chuyển từ Java Collections/Stream API trên batch sang **streaming hoặc phân tán**, hợp đồng vẫn giữ ngữ nghĩa nhưng cần thêm **state bền vững, idempotency, window/watermark, backpressure, checkpoint, retry và kiểm chứng đầu cuối**.

Trong **DATA_PROCESSING**, tài liệu hóa hợp đồng giúp mọi công đoạn **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** có lý do rõ ràng. Một pipeline đáng tin cậy phải giải thích được **dữ liệu nào đã được xử lý**, **dữ liệu nào chưa được xử lý**, **vì sao**, và **kết quả có ý nghĩa gì trong đúng phạm vi cam kết**.
