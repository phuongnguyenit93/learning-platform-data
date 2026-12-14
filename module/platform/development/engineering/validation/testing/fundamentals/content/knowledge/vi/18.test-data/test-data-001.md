# Vai trò của dữ liệu trong việc kích hoạt và quan sát hành vi

## 1. Dữ liệu quyết định test có thật sự chạm tới hành vi cần kiểm tra

Một tester kiểm tra chức năng áp dụng voucher. Test case ghi: “Nhập voucher hợp lệ, xác nhận đơn được giảm giá.” Tester dùng mã `SAVE10`, nhưng giỏ hàng có sản phẩm không thuộc chương trình. Hệ thống từ chối voucher đúng theo chính sách. Test bị đánh dấu FAIL vì người viết nghĩ voucher luôn hợp lệ. Một lần chạy khác, voucher đã được sử dụng từ trước nên kết quả lại khác. Cùng một test case nhưng dữ liệu và trạng thái khác nhau làm thay đổi hành vi được quan sát.

Trong kiểm thử, dữ liệu không chỉ là giá trị được điền vào form hoặc request body. Dữ liệu có thể:

- Kích hoạt một nhánh điều kiện hoặc một quy tắc nghiệp vụ.
- Đưa đối tượng vào một trạng thái cụ thể.
- Tạo ra tương tác giữa nhiều thành phần hoặc nhiều bản ghi.
- Làm lộ lỗi ở biên, khi tải lớn, khi dữ liệu thiếu hoặc không nhất quán.
- Cung cấp căn cứ để so sánh actual result với expected result.
- Giúp truy vết, tái hiện và giải thích một failure.

**Dữ liệu kiểm thử (test data) là dữ liệu được chuẩn bị hoặc chọn có chủ đích để kích hoạt hành vi cần kiểm tra và cung cấp bằng chứng cho việc đánh giá kết quả.** Dữ liệu tốt giúp test tạo đúng điều kiện, quan sát đúng kết quả và lặp lại được. Dữ liệu không phù hợp có thể khiến test không chạm tới nhánh cần kiểm tra, tạo kết quả sai lệch hoặc che giấu defect.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử; biết thiết kế test case, chuẩn bị dữ liệu/môi trường, chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá coverage theo rủi ro. Bài học thuộc chương **Dữ liệu kiểm thử**, tập trung vào vai trò của dữ liệu trong việc kích hoạt hành vi và quan sát kết quả một cách có chủ đích.

Sau bài học, bạn có thể:

- Giải thích dữ liệu đóng vai trò stimulus, trạng thái và bằng chứng trong test.
- Phân biệt dữ liệu đầu vào, dữ liệu nền, dữ liệu quan hệ và dữ liệu quan sát.
- Thiết kế dữ liệu để kích hoạt phân vùng, biên, nhánh, trạng thái và lỗi.
- Chuẩn bị dữ liệu hợp lệ, không hợp lệ, dữ liệu biên và dữ liệu có tương tác.
- Chọn fixture, factory, generator, seed data hoặc dữ liệu synthetic phù hợp.
- Làm cho test data có thể truy nguyên, tái tạo và cô lập.
- Quản lý dữ liệu nhạy cảm, masking, synthetic data và vòng đời dữ liệu.
- Đánh giá dữ liệu có thực sự chứng minh được hành vi và rủi ro cần kiểm tra hay không.

## 2. Dữ liệu có hai vai trò chính: kích hoạt và quan sát

### 2.1. Dữ liệu như stimulus

**Stimulus** là đầu vào hoặc điều kiện khiến hệ thống thực hiện một hành vi. Dữ liệu có thể kích hoạt:

- Một nhánh điều kiện: số tiền nhỏ hơn, bằng hoặc lớn hơn ngưỡng.
- Một quy tắc nghiệp vụ: khách Gold được miễn phí giao hàng ở ngưỡng riêng.
- Một trạng thái: đơn PENDING_PAYMENT, PAID hoặc CANCELLED.
- Một lỗi: token hết hạn, trường bắt buộc bị thiếu hoặc dependency trả timeout.
- Một tương tác: voucher kết hợp hạng thành viên và loại sản phẩm.
- Một giới hạn tài nguyên: nhiều request đồng thời hoặc hàng đợi lớn.

Ví dụ, để kiểm tra quy tắc “Gold được miễn phí vận chuyển khi tiền hàng sau giảm giá từ 400.000 VND”, chỉ nhập một giỏ hàng có tổng tiền 600.000 VND là chưa đủ. Dữ liệu phải xác định hạng Gold, số tiền sau giảm giá, chính sách áp dụng và các điều kiện liên quan.

### 2.2. Dữ liệu như căn cứ quan sát

Dữ liệu còn là thứ hệ thống tạo ra hoặc thay đổi để tester quan sát:

- Giá trị trả về từ API.
- Trạng thái bản ghi trước và sau thao tác.
- Số lượng tài nguyên còn lại.
- Sự kiện được phát ra hoặc nhận vào.
- Lịch sử giao dịch, audit record hoặc notification.
- Log, metric và trace giúp giải thích đường đi của request.

Ví dụ, test hủy booking không chỉ gửi request thành công. Cần quan sát booking chuyển sang CANCELLED, số chỗ được giải phóng đúng một lần và không phát sinh tác dụng phụ trùng.

### 2.3. Kết nối stimulus, hành vi và evidence

~~~mermaid
flowchart LR
    A["Test data và trạng thái ban đầu"] --> B["Stimulus: thao tác / request / event"]
    B --> C["Hành vi của hệ thống"]
    C --> D["Kết quả và dữ liệu sau xử lý"]
    D --> E["Quan sát: response / DB / event / log"]
    E --> F["So sánh với oracle"]
    F --> G["PASS / FAIL / BLOCKED / INCONCLUSIVE"]
~~~

Nếu dữ liệu không kích hoạt đúng điều kiện, test có thể chạy nhưng không kiểm tra mục tiêu. Nếu không có dữ liệu quan sát phù hợp, test có thể tạo ra hành vi nhưng không đủ bằng chứng để kết luận.

## 3. Các nhóm dữ liệu thường gặp trong kiểm thử

| Nhóm dữ liệu | Vai trò | Ví dụ |
| --- | --- | --- |
| **Input data** | Giá trị gửi trực tiếp vào chức năng | Email, số lượng, mã voucher, request body |
| **Reference/master data** | Dữ liệu nền để áp dụng quy tắc | Danh mục sản phẩm, bảng giá, thuế suất, loại thành viên |
| **State data** | Trạng thái hiện tại của đối tượng | Đơn PAID, booking CONFIRMED, tài khoản LOCKED |
| **Relational data** | Quan hệ giữa nhiều đối tượng | Customer sở hữu order; order chứa line item |
| **Identity and permission data** | Danh tính, vai trò và quyền | User, role, tenant, ownership |
| **Temporal data** | Thời gian, ngày hiệu lực và thứ tự sự kiện | Voucher còn hạn, token hết hạn, callback đến muộn |
| **Volume/load data** | Kích thước, số lượng và phân bố dữ liệu | 10.000 đơn, 100 request đồng thời |
| **Fault/exception data** | Điều kiện lỗi hoặc bất thường | Null, malformed payload, duplicate event, timeout |
| **Observation data** | Dữ liệu dùng để xác minh kết quả | Response, DB state, event, log, trace |

Một giá trị có thể thuộc nhiều nhóm. Ví dụ timestamp vừa là input, vừa quyết định trạng thái voucher, vừa được ghi trong log để truy vết.

### 3.1. Input data không phải toàn bộ test data

Một API nhận request:

~~~json
{
  "customer_id": "C-101",
  "coupon_code": "SAVE10",
  "items": [
    {"sku": "A-01", "quantity": 2}
  ]
}
~~~

Request body chưa mô tả đủ điều kiện kiểm thử. Còn cần biết:

- Customer C-101 có tồn tại và đang ACTIVE không?
- SKU A-01 có được bán và có tồn kho không?
- Voucher SAVE10 còn hiệu lực, còn lượt sử dụng và áp dụng cho SKU này không?
- Hạng thành viên và tenant nào đang áp dụng?
- Policy version và thời điểm test là gì?
- Hệ thống dùng promotion service thật, sandbox hay stub?

Nếu thiếu dữ liệu nền, request có thể bị từ chối trước khi chạm tới logic voucher mà test muốn kiểm tra.

### 3.2. Observation data cần được chọn trước

Trước khi chạy test, xác định dữ liệu nào chứng minh hành vi:

- Response có chứa discount amount và mã lý do từ chối không?
- DB có ghi đúng order total không?
- Voucher usage count có tăng đúng một lần không?
- Event OrderCreated có được phát ra không?
- Trace có liên kết request với promotion service không?

Không nên chờ đến khi test fail mới nghĩ cách quan sát. Một test không có điểm quan sát phù hợp có thể rất khó chẩn đoán.

## 4. Thiết kế dữ liệu theo phân vùng và quy tắc

Test data nên bắt nguồn từ requirement, contract, policy và risk. Một quy trình thực dụng:

1. Xác định hành vi hoặc quy tắc cần kiểm tra.
2. Liệt kê các trường dữ liệu và trạng thái ảnh hưởng hành vi.
3. Chia miền đầu vào thành phân vùng tương đương.
4. Xác định biên và các điều kiện lỗi.
5. Xác định quan hệ giữa các trường và đối tượng.
6. Chọn giá trị đại diện theo rủi ro.
7. Ghi expected result và nguồn oracle.
8. Xác định cách quan sát kết quả.

### 4.1. Ví dụ phân vùng cho số lượng sản phẩm

Giả sử API cho phép số lượng nguyên từ 1 đến 20:

| Nhóm dữ liệu | Giá trị đại diện | Mục tiêu |
| --- | ---: | --- |
| Hợp lệ điển hình | 7 | Kiểm tra luồng cơ bản |
| Giá trị tối thiểu | 1 | Kiểm tra biên hợp lệ thấp |
| Giá trị tối đa | 20 | Kiểm tra biên hợp lệ cao |
| Dưới miền | 0 | Xác minh từ chối |
| Số âm | -1 | Xác minh dữ liệu không hợp lệ |
| Vượt miền | 21 | Xác minh giới hạn tối đa |
| Sai kiểu | `"7"`, 7.5 | Xác minh contract kiểu dữ liệu |
| Thiếu/null | Không gửi trường, null | Xác minh quy tắc trường bắt buộc |

Nếu chỉ dùng giá trị 7, test chứng minh được một luồng hợp lệ điển hình nhưng không cung cấp bằng chứng cho biên hoặc dữ liệu sai.

### 4.2. Dữ liệu biên phải gắn với oracle

Giá trị 20 chỉ có ý nghĩa là biên trên khi requirement xác định giới hạn tối đa là 20. Nếu tài liệu khác nói tối đa 25, dữ liệu và oracle sẽ mâu thuẫn. Luôn ghi nguồn và phiên bản quy tắc.

### 4.3. Không tạo dữ liệu quá rộng mà không có mục đích

Một bộ test có hàng nghìn giá trị ngẫu nhiên nhưng không kiểm soát seed, không biết phân vùng nào được kích hoạt và không lưu input gây lỗi có thể khó tạo bằng chứng hữu ích. Số lượng dữ liệu không thay thế cho thiết kế test.

## 5. Dữ liệu phải phản ánh quan hệ nghiệp vụ

Nhiều failure không đến từ một trường đơn lẻ mà từ quan hệ giữa các bản ghi hoặc trạng thái.

### 5.1. Ví dụ quan hệ customer – order – payment

~~~text
Customer C-101
  └── Order O-501
        ├── Line item A-01 × 2
        ├── Payment P-701
        └── Shipment S-301
~~~

Để kiểm tra “khách chỉ xem được đơn của mình”, cần ít nhất:

- Customer A sở hữu Order A.
- Customer B sở hữu Order B.
- Customer A đăng nhập và yêu cầu Order A: được phép.
- Customer A yêu cầu Order B: bị từ chối theo security contract.

Chỉ tạo một customer và một order không thể chứng minh hệ thống ngăn truy cập chéo.

### 5.2. Invariant giữa dữ liệu

Ví dụ:

- Tổng số line item phải khớp subtotal theo quy tắc giá.
- Một payment transaction ID không được ghi nhận hai lần.
- Số booking CONFIRMED không vượt capacity của slot.
- Order.customer_id phải khớp chủ sở hữu theo policy.
- Khi order chuyển CANCELLED, reservation được giải phóng đúng một lần.

Test data phải tạo được trạng thái thỏa invariant trước hành động, trừ khi mục tiêu là kiểm tra hệ thống phát hiện dữ liệu không nhất quán. Nếu fixture tạo ra dữ liệu vô lý, test có thể fail do setup thay vì do hành vi cần kiểm tra.

### 5.3. Dữ liệu không nhất quán cũng là một nhóm test có chủ đích

Không phải mọi dữ liệu phải hợp lệ. Có những test cần tạo trạng thái bất thường để kiểm tra khả năng phát hiện và phục hồi:

- Order tồn tại nhưng payment record thiếu.
- Event được gửi lặp.
- Reference ID trỏ tới tài nguyên đã xóa.
- Cache khác database.
- Hai bản ghi cùng vi phạm uniqueness.

Những tình huống này phải được ghi là dữ liệu fault/inconsistent có chủ đích, có phạm vi cô lập và expected behavior rõ. Không để chúng vô tình lọt vào fixture của test thông thường.

## 6. Dữ liệu trạng thái và chuỗi hành vi

Một số chức năng chỉ có ý nghĩa khi dữ liệu được đưa qua nhiều trạng thái theo trình tự.

### 6.1. Ví dụ vòng đời đơn hàng

~~~mermaid
stateDiagram-v2
    [*] --> CART
    CART --> PENDING_PAYMENT: Checkout
    PENDING_PAYMENT --> PAID: Payment confirmed
    PENDING_PAYMENT --> CANCELLED: Cancel / timeout policy
    PAID --> REFUND_PENDING: Refund requested
    REFUND_PENDING --> REFUNDED: Refund completed
    PAID --> FULFILLING: Start fulfillment
    FULFILLING --> COMPLETED: Delivered
~~~

Đây là mô hình minh họa. State transition thực tế phải theo domain policy đã xác nhận.

### 6.2. Chọn dữ liệu để kích hoạt transition

| Hành vi cần kiểm tra | Dữ liệu/trạng thái ban đầu | Stimulus | Quan sát |
| --- | --- | --- | --- |
| Checkout | Cart có item hợp lệ, tồn kho đủ | Gửi checkout | Order PENDING_PAYMENT |
| Xác nhận thanh toán | Order PENDING_PAYMENT, payment intent hợp lệ | Callback thành công | Order PAID, payment ghi nhận một lần |
| Hủy đơn | Order ở trạng thái được phép hủy | Gửi cancel | Order CANCELLED, reservation giải phóng |
| Hoàn tiền | Order PAID, refund policy cho phép | Tạo yêu cầu refund | REFUND_PENDING hoặc trạng thái theo contract |
| Callback lặp | Payment event đã xử lý | Gửi lại cùng event ID | Không phát sinh tác dụng phụ trùng |

### 6.3. Dữ liệu chuỗi (sequence data)

Khi test một quy trình nhiều bước, dữ liệu ở bước sau thường phụ thuộc kết quả bước trước. Cần ghi:

- ID được tạo ở mỗi bước.
- Trạng thái sau từng bước.
- Dữ liệu nào được truyền sang bước tiếp theo.
- Điều kiện để tiếp tục.
- Cách xử lý nếu bước giữa thất bại.

Nếu mục tiêu là kiểm tra riêng bước hoàn tiền, có thể setup order PAID trực tiếp. Nếu mục tiêu là kiểm tra toàn bộ checkout đến refund, không được bỏ qua các bước tạo đơn và thanh toán.

## 7. Dữ liệu thời gian và sự kiện

Thời gian thường kích hoạt các hành vi như hết hạn, timeout, lịch chạy, retry, SLA hoặc thời hạn hủy.

### 7.1. Ví dụ voucher theo thời gian

Giả sử voucher có hiệu lực từ 00:00 ngày 01/12 đến trước 00:00 ngày 01/01 theo UTC:

| Dữ liệu thời gian | Kỳ vọng |
| --- | --- |
| 30/11 23:59:59 UTC | Chưa hiệu lực |
| 01/12 00:00:00 UTC | Có hiệu lực nếu start inclusive |
| 15/12 12:00:00 UTC | Có hiệu lực |
| 31/12 23:59:59 UTC | Có hiệu lực |
| 01/01 00:00:00 UTC | Hết hiệu lực nếu end exclusive |

Các giá trị biên chỉ đúng nếu policy quy định inclusive/exclusive như ví dụ. Cần ghi timezone, độ chính xác timestamp và nguồn clock.

### 7.2. Kiểm soát thời gian trong test

Với unit/component test, có thể inject fixed clock hoặc time provider. Với integration/system test, có thể dùng môi trường có clock được kiểm soát hoặc chờ sự kiện có điều kiện rõ ràng.

Tránh dùng sleep cố định làm bằng chứng rằng một event đã xảy ra. Ví dụ, chờ 5 giây không chứng minh queue đã xử lý đúng message. Tốt hơn là chờ trạng thái hoặc event có correlation ID với timeout được định nghĩa.

### 7.3. Dữ liệu thứ tự sự kiện

Các hệ thống bất đồng bộ cần test:

- Event đến đúng thứ tự.
- Event đến trễ.
- Event lặp.
- Event bị mất hoặc không được acknowledge.
- Hai event đến đồng thời.

Dữ liệu nên có event ID, aggregate ID, sequence/version và timestamp phù hợp để kiểm tra thứ tự và idempotency.

## 8. Dữ liệu lỗi và dữ liệu bất thường

Dữ liệu không hợp lệ là công cụ quan trọng để kiểm tra validation, error handling và khả năng phục hồi.

### 8.1. Nhóm dữ liệu lỗi

| Nhóm | Ví dụ | Hành vi cần kiểm tra |
| --- | --- | --- |
| Thiếu trường | Không gửi `customer_id` | Từ chối với lỗi rõ |
| Null/rỗng | `coupon_code: null`, chuỗi rỗng | Xử lý theo contract |
| Sai kiểu | Quantity là object thay vì integer | Không crash hoặc xử lý sai |
| Ngoài miền | Quantity = -10 hoặc 999999 | Từ chối theo giới hạn |
| Sai định dạng | Timestamp không parse được | Trả lỗi có thể hiểu |
| Dữ liệu không tồn tại | SKU hoặc customer ID không có | Xử lý not found theo contract |
| Dữ liệu trùng | Event ID hoặc payment ID lặp | Idempotency/uniqueness đúng |
| Dữ liệu mâu thuẫn | Order CANCELLED nhưng payment CAPTURED | Phát hiện hoặc xử lý theo reconciliation policy |
| Dữ liệu cực lớn | Payload/file quá giới hạn | Từ chối an toàn, không làm cạn tài nguyên |
| Ký tự/encoding đặc biệt | Unicode, control character | Chuẩn hóa và lưu trữ an toàn |

### 8.2. Fault data cần được cô lập

Khi tạo dữ liệu bất thường, cần:

- Dùng namespace hoặc tenant test riêng.
- Ghi rõ mục tiêu và trạng thái không nhất quán được tạo có chủ đích.
- Không dùng dữ liệu fault chung cho test khác.
- Có cleanup hoặc reset rõ ràng.
- Tránh tạo dữ liệu có thể kích hoạt email, SMS, thanh toán hoặc hành động thật.

## 9. Dữ liệu theo quy mô và hiệu năng

Một chức năng có thể đúng với 10 bản ghi nhưng chậm hoặc lỗi với 100.000 bản ghi. Dữ liệu hiệu năng cần phản ánh cả kích thước và phân bố, không chỉ số lượng tổng.

### 9.1. Các chiều dữ liệu tải

- Số lượng bản ghi và kích thước từng bản ghi.
- Phân bố giá trị (đồng đều, lệch mạnh, có hot key).
- Tỷ lệ đọc/ghi.
- Số lượng quan hệ và độ sâu join.
- Tỷ lệ dữ liệu trùng hoặc cache hit/miss.
- Số lượng tenant, người dùng và phiên đồng thời.
- Kích thước payload và file.
- Tốc độ phát sinh event và độ trễ dependency.

### 9.2. Bộ dữ liệu hiệu năng phải có tính đại diện

Ví dụ, nếu production có một tenant chiếm 60% số đơn, test với dữ liệu phân bố đều có thể bỏ qua hot partition. Nếu database có nhiều order với hàng chục line item, test chỉ dùng một line item không đại diện cho query thực tế.

### 9.3. Tránh tạo tải không kiểm soát

Load/performance test cần môi trường, dữ liệu và giới hạn được thống nhất. Không chạy tải lớn vào production hoặc dịch vụ bên thứ ba nếu chưa có quy trình và guardrail. Dùng dữ liệu synthetic, sandbox hoặc môi trường hiệu năng chuyên dụng khi phù hợp.

## 10. Chuẩn bị dữ liệu: fixture, factory, seed và generator

### 10.1. Fixture

Fixture là dữ liệu hoặc trạng thái được chuẩn bị trước để test sử dụng. Ví dụ:

~~~json
{
  "customer": {
    "id": "C-TEST-101",
    "status": "ACTIVE",
    "tier": "GOLD"
  },
  "voucher": {
    "code": "SAVE10-TEST",
    "status": "ACTIVE",
    "discount_percent": 10,
    "max_discount": 30000
  }
}
~~~

Fixture dễ đọc và phù hợp với test có input cố định. Tuy nhiên, nếu dùng chung và bị thay đổi, fixture có thể tạo phụ thuộc thứ tự hoặc xung đột khi chạy song song.

### 10.2. Factory và builder

Factory/builder tạo dữ liệu theo tham số, thường cung cấp giá trị mặc định hợp lệ:

~~~python
def customer_factory(
    customer_id="C-TEST-101",
    status="ACTIVE",
    tier="GOLD",
):
    return {
        "id": customer_id,
        "status": status,
        "tier": tier,
    }

customer = customer_factory(tier="STANDARD")
~~~

Factory giảm lặp và giúp test chỉ nêu khác biệt quan trọng. Nhưng giá trị mặc định phải được hiểu rõ. Không nên có factory âm thầm tạo thêm order, payment hoặc side effect mà test không biết.

### 10.3. Seed data

Seed data là dữ liệu nền được nạp vào môi trường hoặc database trước khi test. Phù hợp cho:

- Danh mục và cấu hình ít thay đổi.
- Role/permission chuẩn.
- Policy version và reference data.
- Dữ liệu lớn dùng chung nhưng chỉ đọc.

Seed data cần có version, cách reset và owner. Khi policy đổi, phải xác định seed nào cần cập nhật và test nào bị ảnh hưởng.

### 10.4. Data generator

Generator tạo nhiều dữ liệu theo quy tắc hoặc ngẫu nhiên:

~~~python
def generate_order(order_id, customer_id, item_count, unit_price):
    return {
        "id": order_id,
        "customer_id": customer_id,
        "items": [
            {
                "sku": f"SKU-{index:03d}",
                "quantity": 1,
                "unit_price": unit_price,
            }
            for index in range(item_count)
        ],
    }
~~~

Generator hữu ích cho test quy mô lớn, property-based testing và nhiều tổ hợp. Cần bảo đảm:

- Sinh ra dữ liệu hợp lệ theo domain model khi mục tiêu là happy path.
- Có chế độ tạo dữ liệu lỗi có chủ đích khi cần negative testing.
- Lưu seed/random state để tái hiện.
- Kiểm soát ID và quan hệ dữ liệu.
- Không tạo dữ liệu quá lớn ngoài giới hạn môi trường.

### 10.5. Chọn cách chuẩn bị theo mục tiêu

| Mục tiêu | Cách phù hợp thường gặp |
| --- | --- |
| Unit test logic thuần | Giá trị trực tiếp hoặc object builder |
| Component test | Fixture/factory và fake/stub dependency |
| Integration test với DB | Seed hoặc API setup trong database test riêng |
| System/E2E | API setup kết hợp UI action; dữ liệu có ID riêng theo run |
| Performance test | Generator có kiểm soát phân bố và kích thước |
| Security/negative test | Tài khoản/role riêng, payload fault và dữ liệu cô lập |

Không có một phương pháp tốt nhất cho mọi cấp độ. Chọn cách setup không bỏ qua hành vi cần kiểm tra và không làm sai lệch trạng thái.

## 11. Dữ liệu phải có thể truy nguyên và tái tạo

Khi test fail, nhóm cần biết chính xác dữ liệu nào đã kích hoạt failure. Nếu test dùng dữ liệu ngẫu nhiên nhưng không lưu seed hoặc input, có thể không tái hiện được.

### 11.1. Metadata nên ghi

| Metadata | Mục đích |
| --- | --- |
| Test run ID | Liên kết dữ liệu với lần chạy |
| Test case ID | Biết dữ liệu dùng cho mục tiêu nào |
| Data set/fixture version | Biết bộ dữ liệu và cấu trúc nào được dùng |
| Random seed | Tái tạo generator |
| Policy/config version | Biết quy tắc áp dụng |
| Build/environment | Liên kết kết quả với phiên bản hệ thống |
| Correlation/request ID | Truy vết qua các service |
| Creation time/timezone | Hiểu hiệu lực và thứ tự |
| Owner/cleanup rule | Biết ai quản lý và khi nào dọn |

### 11.2. Dùng ID riêng cho từng lần chạy

Một cách đặt ID có thể kết hợp run ID và test case ID:

~~~text
run-20261214-001 / TC-ORDER-04 / order-test-20261214-001
run-20261214-002 / TC-ORDER-04 / order-test-20261214-002
~~~

ID ví dụ không nên chứa dữ liệu cá nhân. ID duy nhất giúp test song song không ghi đè hoặc đọc nhầm dữ liệu của nhau.

### 11.3. Lưu dữ liệu gây lỗi tối thiểu

Khi generator tìm thấy failure, lưu:

- Input nhỏ nhất có thể tái hiện.
- Seed và cấu hình.
- Expected và actual.
- Build và môi trường.
- Trace/log cần thiết đã loại bỏ dữ liệu nhạy cảm.

Nếu dữ liệu lớn, có thể giảm kích thước hoặc rút gọn quan hệ nhưng phải giữ nguyên điều kiện kích hoạt defect.

## 12. Tính ổn định, cô lập và vòng đời dữ liệu

Dữ liệu tốt phải hỗ trợ test chạy độc lập và không gây ảnh hưởng không mong muốn tới test khác.

### 12.1. Cô lập dữ liệu

Các cách thường dùng:

- Database/schema/container riêng cho từng suite hoặc worker.
- Tenant và namespace riêng.
- ID duy nhất theo test run.
- Transaction rollback khi phù hợp với mục tiêu.
- Fixture bất biến dùng chung.
- API setup và cleanup có quyền giới hạn.

Không dùng chung bản ghi có thể thay đổi giữa các test chạy song song. Ví dụ, hai test cùng giảm số lượng tồn kho của một SKU có thể làm kết quả phụ thuộc thứ tự.

### 12.2. Cleanup và retention

Sau test, xác định:

- Dữ liệu nào cần xóa?
- Dữ liệu nào cần giữ để điều tra?
- Có event, file, cache hoặc object storage cần dọn không?
- Token, session hoặc credential test có cần thu hồi không?
- Dữ liệu giữ lại bao lâu và ai có quyền truy cập?

Không nên cleanup mù quáng bằng cách xóa tất cả bản ghi có cùng tiền tố nếu có test khác đang chạy. Cleanup phải chỉ nhắm vào tài nguyên do run hiện tại sở hữu.

### 12.3. Không để test data tồn đọng trở thành dữ liệu nghiệp vụ

Test data tồn đọng có thể:

- Làm sai dashboard hoặc báo cáo.
- Làm cạn quota hoặc dung lượng.
- Kích hoạt email/SMS không mong muốn.
- Gây nhiễu dữ liệu training hoặc analytics.
- Ảnh hưởng kết quả test sau.

Hãy gắn nhãn dữ liệu test, dùng tenant riêng, loại trừ khỏi báo cáo nghiệp vụ khi phù hợp và có chính sách retention/cleanup.

## 13. Bảo vệ dữ liệu cá nhân và dữ liệu nhạy cảm

Không nên sao chép dữ liệu production vào môi trường test chỉ vì nó tiện. Dữ liệu thật có thể chứa thông tin định danh, thanh toán, sức khỏe, vị trí hoặc bí mật xác thực.

### 13.1. Các cách quản lý an toàn

- **Synthetic data:** tạo dữ liệu giả lập không đại diện trực tiếp cho một cá nhân thật.
- **Masking:** che một phần giá trị khi cần giữ cấu trúc hoặc định dạng.
- **Tokenization:** thay giá trị nhạy cảm bằng token có kiểm soát ánh xạ.
- **Pseudonymization:** thay định danh trực tiếp nhưng vẫn có thể liên kết lại trong điều kiện được kiểm soát.
- **Anonymization:** xử lý để dữ liệu không còn nhận diện cá nhân theo tiêu chí và bối cảnh áp dụng; cần đánh giá nguy cơ tái nhận diện.
- **Data minimization:** chỉ dùng trường và lượng dữ liệu cần thiết cho mục tiêu test.

Masking hoặc pseudonymization không tự động biến dữ liệu thành dữ liệu vô danh. Nếu còn khả năng liên kết lại, dữ liệu vẫn cần kiểm soát truy cập và retention phù hợp.

### 13.2. Những dữ liệu không nên đưa vào fixture

- Mật khẩu thật, access token, refresh token hoặc API secret.
- Số thẻ thanh toán, CVV hoặc thông tin xác thực thanh toán.
- OTP, private key hoặc credential của hệ thống.
- Email, số điện thoại và địa chỉ thật nếu không cần thiết.
- Nội dung cá nhân nhạy cảm không liên quan tới mục tiêu test.

### 13.3. Dữ liệu synthetic nên đủ thực tế cho mục tiêu

Dữ liệu giả lập không cần giống mọi chi tiết production. Nhưng cần phản ánh những đặc điểm ảnh hưởng hành vi:

- Phân bố độ dài và kiểu giá trị.
- Quan hệ giữa bản ghi.
- Tỷ lệ trạng thái.
- Độ lệch dữ liệu hoặc hot key khi test hiệu năng.
- Biên thời gian và trạng thái hiếm.

Ví dụ, để kiểm tra báo cáo theo vùng, dữ liệu synthetic cần có nhiều vùng và phân bố đủ để phát hiện lỗi group-by. Dùng toàn bộ bản ghi ở một vùng sẽ không kích hoạt được lỗi phân nhóm.

## 14. Dữ liệu trong manual testing và automated testing

### 14.1. Manual testing

Tester cần:

- Ghi rõ giá trị nhập và dữ liệu nền.
- Kiểm tra đúng tài khoản, role và trạng thái.
- Lưu ID của đối tượng được tạo.
- Chụp hoặc lưu evidence có ngữ cảnh.
- Tránh dùng lại dữ liệu đã bị thay đổi nếu không reset.
- Ghi chú khi phải thay đổi dữ liệu trong lúc exploratory testing.

Một test thủ công vẫn cần dữ liệu có chủ đích. Nếu chỉ viết “nhập thông tin hợp lệ”, người khác khó lặp lại kết quả.

### 14.2. Automated testing

Automation cần dữ liệu ổn định và setup/cleanup có thể chạy tự động:

- Factory/builder có giá trị mặc định rõ.
- Fixture được version hóa.
- Generator lưu seed.
- API setup tạo trạng thái theo contract.
- Namespace riêng cho test run.
- Assertion kiểm tra trạng thái ban đầu và kết quả.
- Cleanup chỉ xóa dữ liệu thuộc test run.

Không nên để test automation phụ thuộc vào dữ liệu production hoặc một tài khoản dùng chung có trạng thái thay đổi liên tục.

### 14.3. Exploratory testing

Trong exploratory testing, tester có thể tạo hoặc thay đổi dữ liệu khi học hành vi hệ thống. Nên ghi lại:

- Mục tiêu/charter.
- Dữ liệu quan trọng đã dùng.
- Trạng thái trước và sau.
- Ý tưởng mới được phát hiện.
- Điều kiện tái hiện defect.

Không cần ghi mọi thao tác vụn vặt, nhưng phải giữ đủ thông tin để chuyển phát hiện thành test case có thể lặp lại.

## 15. Ví dụ thực hành: thiết kế dữ liệu cho voucher

Giả sử chính sách học tập:

- Voucher SAVE10 giảm 10%, tối đa 30.000 VND.
- Chỉ áp dụng cho sản phẩm thuộc nhóm A.
- Mỗi customer được dùng một lần.
- Voucher có hiệu lực trong khoảng thời gian xác định.
- Không áp dụng cho đơn đã thanh toán.

### 15.1. Bộ dữ liệu cơ bản

| Data ID | Customer | Product group | Voucher state | Order state | Mục tiêu |
| --- | --- | --- | --- | --- | --- |
| D-01 | C-101, chưa dùng | A | ACTIVE | CART | Happy path |
| D-02 | C-102, chưa dùng | B | ACTIVE | CART | Sản phẩm không áp dụng |
| D-03 | C-103, đã dùng | A | ACTIVE | CART | Giới hạn mỗi customer |
| D-04 | C-104, chưa dùng | A | EXPIRED | CART | Voucher hết hạn |
| D-05 | C-105, chưa dùng | A | ACTIVE | PAID | Không áp dụng sau thanh toán |
| D-06 | C-106, chưa dùng | A | NOT_YET_VALID | CART | Chưa đến thời gian hiệu lực |

Các trạng thái phải được tạo theo policy và mô hình dữ liệu thực tế. Bảng này là dữ liệu minh họa, không phải thiết kế schema bắt buộc.

### 15.2. Dữ liệu để kiểm tra mức giảm tối đa

| Case | Subtotal | 10% discount thô | Cap | Expected discount |
| --- | ---: | ---: | ---: | ---: |
| D-07 | 100.000 | 10.000 | 30.000 | 10.000 |
| D-08 | 300.000 | 30.000 | 30.000 | 30.000 |
| D-09 | 500.000 | 50.000 | 30.000 | 30.000 |

Ba giá trị kích hoạt ba vùng hành vi: dưới cap, đúng cap và vượt cap. Nếu chỉ dùng subtotal 100.000, test không kiểm tra được giới hạn tối đa.

### 15.3. Dữ liệu quan sát

Để chứng minh voucher hoạt động đúng, quan sát:

- Response discount amount.
- Mã lý do áp dụng hoặc từ chối.
- Order subtotal, discount, net và total.
- Voucher usage count trước/sau.
- Event hoặc audit record nếu là một phần contract.
- Không có usage tăng hai lần khi request retry.

Chỉ thấy response có `success: true` chưa đủ nếu hệ thống có thể ghi usage sai hoặc tính tổng không nhất quán.

## 16. Quan sát kết quả và đối chiếu với oracle

Dữ liệu đầu vào chỉ kích hoạt hành vi; để kết luận, cần biết quan sát ở đâu và so sánh với căn cứ nào.

### 16.1. Chọn điểm quan sát theo hành vi

| Hành vi | Điểm quan sát | Câu hỏi |
| --- | --- | --- |
| Tính giá | Response breakdown, order total | Các thành phần tiền có đúng không? |
| Lưu đơn | Database state, transaction result | Đơn có được lưu đúng một lần không? |
| Gửi event | Event ID, payload, consumer state | Event có đúng schema và không bị lặp không? |
| Phân quyền | HTTP response và resource access | Người dùng có chỉ truy cập tài nguyên được phép không? |
| Hết hạn voucher | Response, policy decision, timestamp | Kết quả có theo thời điểm và timezone đúng không? |
| Xử lý lỗi | Error code, log, trace | Lỗi được phân loại và truy vết đúng không? |

### 16.2. Quan sát không được làm thay đổi hành vi

Một số thao tác quan sát có thể tạo side effect:

- Query DB qua transaction khác có thể thấy trạng thái khác do commit timing.
- Đọc message queue có thể consume message thay vì chỉ quan sát.
- Gọi endpoint kiểm tra có thể cập nhật last-access time.
- Retry request để xem kết quả có thể tạo thêm giao dịch nếu thiếu idempotency.

Hãy chọn phương pháp quan sát không làm thay đổi trạng thái hoặc hiểu rõ tác động của nó. Với hệ thống bất đồng bộ, dùng correlation ID, read-only query hoặc test hook phù hợp.

### 16.3. Kết quả quan sát cần gắn với test run

Ghi test run ID, request ID, object ID, timestamp và build để phân biệt dữ liệu của lần chạy hiện tại với dữ liệu tồn đọng. Không dùng ID chung khiến log/trace của test khác bị trộn.

## 17. Đánh giá chất lượng bộ test data

Một bộ dữ liệu tốt không chỉ nhiều hoặc đa dạng. Nó cần hỗ trợ mục tiêu kiểm thử và có thể quản lý được.

### 17.1. Tiêu chí đánh giá

| Tiêu chí | Câu hỏi |
| --- | --- |
| **Relevance** | Dữ liệu có kích hoạt đúng hành vi/rủi ro cần kiểm tra không? |
| **Validity** | Dữ liệu có tuân theo domain model khi test happy path không? |
| **Coverage** | Có đại diện cho phân vùng, biên, trạng thái và tương tác quan trọng không? |
| **Observability** | Có đủ dữ liệu để xác minh expected result không? |
| **Reproducibility** | Có thể tạo lại cùng input và trạng thái không? |
| **Isolation** | Test có bị ảnh hưởng bởi test khác không? |
| **Maintainability** | Dữ liệu có owner, version và quy trình cập nhật không? |
| **Safety/privacy** | Dữ liệu có giảm thiểu thông tin nhạy cảm và có quyền truy cập phù hợp không? |
| **Representativeness** | Dữ liệu có phản ánh đặc điểm quan trọng của production cho mục tiêu test không? |

### 17.2. Coverage dữ liệu

Có thể theo dõi các chiều:

- Số phân vùng đầu vào đã có dữ liệu test.
- Số biên quan trọng đã được kích hoạt.
- Số trạng thái và transition đã được kiểm tra.
- Số tổ hợp điều kiện có rủi ro cao đã có đại diện.
- Tỷ lệ test có expected result và observation point rõ.
- Số test bị BLOCKED vì thiếu dữ liệu hoặc dependency.

Không nên chỉ đếm số dòng fixture hoặc số bản ghi trong database. Một triệu bản ghi cùng một trạng thái có thể cung cấp ít coverage hơn một bộ dữ liệu nhỏ nhưng bao phủ các trạng thái và biên quan trọng.

### 17.3. Dữ liệu thiếu có thể là khoảng trống kiểm thử

Nếu không có dữ liệu cho tài khoản bị khóa, callback lặp hoặc voucher hết hạn, những hành vi đó chưa có bằng chứng. Cần ghi nhận đây là khoảng trống dữ liệu/test coverage, không mặc định chức năng hoạt động đúng.

## 18. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ chuẩn bị request body | Thiếu trạng thái và dữ liệu nền để kích hoạt hành vi | Xem input, reference, state, relation và dependency |
| Dùng một bộ dữ liệu cho mọi test | Test phụ thuộc trạng thái và dễ xung đột | Tạo data set theo mục tiêu và run |
| Chỉ dùng happy path | Bỏ sót biên, dữ liệu lỗi và trạng thái hiếm | Phân vùng dữ liệu theo requirement/risk |
| Dữ liệu không phản ánh quan hệ | Fixture không nhất quán hoặc không thể kích hoạt defect | Tạo và xác minh invariant giữa bản ghi |
| Dùng dữ liệu ngẫu nhiên không lưu seed | Không tái hiện được failure | Lưu seed, input và generator version |
| Quan sát chỉ status code | Bỏ qua dữ liệu lưu hoặc side effect sai | Quan sát response, state, event và invariant cần thiết |
| Dùng chung tài khoản/test record | Test chạy song song ảnh hưởng nhau | Namespace, ID và tài nguyên riêng |
| Copy dữ liệu production tùy tiện | Rủi ro riêng tư và bảo mật | Synthetic/masking/tokenization theo policy |
| Không cleanup hoặc cleanup quá rộng | Rác dữ liệu hoặc xóa nhầm dữ liệu test khác | Cleanup theo owner/run ID |
| Tạo dữ liệu fault không cô lập | Test khác nhận trạng thái bất thường ngoài ý muốn | Namespace riêng và reset có kiểm soát |
| Chỉ đếm số lượng dữ liệu | Coverage bề ngoài cao nhưng ít hành vi được kích hoạt | Đánh giá partition, boundary, state và risk coverage |

## 19. Quy trình thiết kế và quản lý test data

1. **Đọc test basis:** xác định requirement, rule, state model và risk.
2. **Xác định hành vi:** nêu stimulus và kết quả cần quan sát.
3. **Liệt kê dữ liệu:** input, reference, state, relation, time, identity và dependency.
4. **Phân vùng:** valid/invalid, boundary, state và interaction.
5. **Chọn đại diện:** theo khả năng kích hoạt nhánh và mức độ rủi ro.
6. **Xác định oracle:** expected result và nguồn xác minh.
7. **Chọn cách tạo:** fixture, factory, seed, generator, API setup hoặc UI.
8. **Xác minh trạng thái:** kiểm tra dữ liệu nền và invariant trước khi action.
9. **Chọn observation point:** response, DB, event, log, metric hoặc trace.
10. **Cô lập và bảo vệ:** ID riêng, quyền, masking/synthetic và cleanup.
11. **Chạy test:** lưu seed, build, environment và evidence.
12. **Cập nhật:** khi policy, schema, trạng thái hoặc test objective thay đổi.

### 19.1. Mẫu mô tả test data

~~~text
Test case ID:
Test objective / risk:
Requirement / policy version:

Stimulus:
  - Hành động/request/event:

Input data:
  - Trường và giá trị:

Reference/master data:
  - Dữ liệu nền và phiên bản:

Initial state / relationships:
  - Đối tượng và trạng thái:
  - Quan hệ/invariant:

Time / identity / configuration:
  - Timestamp/timezone:
  - User/role/tenant:
  - Feature flag/dependency:

Data setup:
  - Fixture/factory/generator/API/UI:
  - Seed/run ID:

Expected result / oracle:
  - Kết quả:
  - Nguồn:

Observation:
  - Response/state/event/log/trace:

Cleanup / retention:
  - Tài nguyên sở hữu:
  - Thời hạn giữ:
~~~

Mẫu này có thể rút gọn cho unit test hoặc mở rộng cho performance/security test. Chỉ giữ những trường giúp tái tạo và đánh giá hành vi.

## 20. Bài tập thực hành

### Bài 1 — Xác định dữ liệu để kích hoạt voucher

Chính sách: voucher SAVE10 giảm 10%, tối đa 30.000 VND, chỉ áp dụng cho nhóm sản phẩm A và mỗi khách dùng một lần.

Hãy thiết kế ít nhất năm data set để kiểm tra các nhánh khác nhau.

**Gợi ý:** Khách chưa dùng + nhóm A + subtotal dưới cap; khách chưa dùng + nhóm A + subtotal vượt cap; nhóm B; khách đã dùng; voucher hết hạn/không tồn tại. Ghi rõ dữ liệu nền và trạng thái voucher.

### Bài 2 — Phân biệt input và dữ liệu nền

Một request tạo đơn có `customer_id`, `sku` và `quantity`. Hãy liệt kê dữ liệu ngoài request cần có để kiểm tra khách mua sản phẩm còn tồn kho thành công.

**Gợi ý:** Customer ACTIVE, quyền mua hàng, SKU tồn tại và được bán, inventory đủ, giá/policy có hiệu lực, tenant/config và payment sandbox nếu luồng cần thanh toán.

### Bài 3 — Thiết kế dữ liệu để kiểm tra quyền truy cập

Yêu cầu: nhân viên chỉ xem đơn của chi nhánh mình.

Hãy tạo dữ liệu cho một test PASS và một test FAIL dự kiến, nêu actor, resource và observation.

**Gợi ý:** Staff A thuộc Branch A; Order A thuộc Branch A → được phép. Cùng Staff A yêu cầu Order B thuộc Branch B → bị từ chối. Quan sát status/response và bảo đảm không rò rỉ dữ liệu đơn B.

### Bài 4 — Phát hiện dữ liệu không nhất quán

Fixture tạo order CANCELLED nhưng reservation vẫn ở trạng thái ACTIVE. Test tiếp theo kiểm tra tạo đơn mới cho cùng slot và nhận kết quả hết chỗ.

Vấn đề nằm ở đâu? Bạn sẽ thiết kế lại dữ liệu thế nào?

**Gợi ý:** Fixture vi phạm invariant giữa order và reservation, làm sai capacity. Tạo trạng thái qua service/factory có cập nhật quan hệ hoặc xác minh reservation được giải phóng trước khi test tiếp.

### Bài 5 — Tái hiện failure từ generator

Property-based test phát hiện một input làm tổng tiền âm nhưng lần chạy sau không tái hiện được.

Bạn cần lưu thông tin nào?

**Gợi ý:** Random seed, input tối giản, generator version, policy/config, build, environment, expected/actual, trace/log và test run ID. Sau khi rút gọn input, chuyển thành regression case cố định nếu failure được xác nhận.

### Bài 6 — Đánh giá dữ liệu quan sát

Test thanh toán chỉ kiểm tra HTTP 200. Hãy đề xuất thêm ít nhất bốn observation point để xác minh giao dịch được ghi nhận đúng một lần.

**Gợi ý:** Payment status, order state, transaction ID duy nhất, idempotency record, callback/event ID, audit record và reconciliation result. Tránh retry có side effect khi chỉ muốn quan sát.

## 21. Checklist thiết kế test data

- [ ] Dữ liệu gắn với test objective, requirement và risk.
- [ ] Đã xác định input, reference, state, relation, time và identity cần thiết.
- [ ] Có dữ liệu hợp lệ, không hợp lệ, biên và trạng thái quan trọng.
- [ ] Dữ liệu đủ để kích hoạt đúng nhánh/transition đang kiểm tra.
- [ ] Quan hệ và invariant giữa các bản ghi nhất quán.
- [ ] Expected result có oracle và nguồn rõ.
- [ ] Observation point đủ để xác minh kết quả và side effect.
- [ ] Fixture/factory/generator có owner, version và seed khi cần.
- [ ] Test có ID/namespace riêng và không phụ thuộc thứ tự.
- [ ] Dữ liệu nhạy cảm được giảm thiểu, masking hoặc thay bằng synthetic data.
- [ ] Cleanup/retention chỉ tác động dữ liệu thuộc test run.
- [ ] Failure có thể truy nguyên về input, trạng thái, build và môi trường.
- [ ] Coverage được đánh giá theo phân vùng, biên, trạng thái và rủi ro.

## 22. Ghi nhớ

**Dữ liệu kiểm thử vừa kích hoạt hành vi, vừa cung cấp căn cứ để quan sát và đánh giá hành vi đó.** Request body chỉ là một phần; dữ liệu nền, trạng thái, quan hệ, danh tính, thời gian, cấu hình và dependency đều có thể quyết định hệ thống đi qua nhánh nào.

Hãy chọn dữ liệu theo requirement và risk, tạo trạng thái nhất quán, xác định trước expected result và observation point, rồi quản lý dữ liệu bằng fixture/factory/generator có thể truy nguyên. Cô lập dữ liệu, lưu seed, bảo vệ thông tin nhạy cảm và cleanup có owner giúp test lặp lại được. **Một bộ test data có giá trị khi nó kích hoạt đúng điều kiện cần kiểm tra và cho phép đội giải thích bằng chứng thu được.**
