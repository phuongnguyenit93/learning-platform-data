# Kiểm thử hợp đồng giữa bên cung cấp và bên sử dụng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích hợp đồng giao tiếp (contract) là gì và vì sao cần kiểm tra thỏa thuận giữa bên cung cấp và bên sử dụng một giao diện.
2. Phân biệt kiểm thử hợp đồng (contract testing) với kiểm thử thành phần, tích hợp, hệ thống, kiểm thử API và kiểm thử đầu cuối.
3. Nhận diện vai trò consumer, provider, contract, interaction, provider state và contract verification.
4. Thiết kế ví dụ hợp đồng cho API đồng bộ và thông điệp/sự kiện bất đồng bộ.
5. Phát hiện thay đổi phá vỡ tương thích, đánh giá phiên bản và tổ chức kiểm tra hợp đồng trong quy trình CI/CD.
6. Hiểu giới hạn của kiểm thử hợp đồng và kết hợp nó với các cấp độ kiểm thử khác theo rủi ro.

## 1. Vì sao hai hệ thống cần thống nhất một hợp đồng?

Một ứng dụng bán hàng có thể gọi dịch vụ tồn kho để kiểm tra và giữ sản phẩm trước khi tạo đơn. Nhóm phát triển ứng dụng bán hàng có thể hiểu rằng dịch vụ tồn kho trả về trường **availableQuantity**. Nhóm phát triển dịch vụ tồn kho lại đổi tên trường thành **available** vì nghĩ rằng tên mới dễ hiểu hơn. Cả hai nhóm đều có thể chạy test riêng và thấy phần mềm của mình hoạt động, nhưng khi hai phiên bản kết nối, ứng dụng bán hàng không đọc được dữ liệu như mong đợi.

Đây là vấn đề ở ranh giới giao tiếp. Bên sử dụng cần biết gửi dữ liệu nào, bên cung cấp cần biết phải nhận và trả dữ liệu gì. Hai bên phải hiểu thống nhất:

- Địa chỉ, phương thức và định dạng giao tiếp.
- Trường bắt buộc, trường tùy chọn, kiểu dữ liệu và giá trị hợp lệ.
- Ý nghĩa nghiệp vụ của từng trường và trạng thái.
- Mã phản hồi, lỗi và cách xử lý ngoại lệ.
- Quy tắc xác thực, định danh, phiên bản và khả năng tương thích.
- Cách xử lý timeout, retry, thông điệp lặp hoặc sự kiện đến trễ.

**Kiểm thử hợp đồng (contract testing)** kiểm tra xem bên cung cấp và bên sử dụng có tuân thủ thỏa thuận giao tiếp mà họ phụ thuộc vào hay không. Mục tiêu là phát hiện sớm sai lệch tại ranh giới giữa các thành phần, trước khi lỗi chỉ xuất hiện khi triển khai toàn bộ hệ thống.

Hợp đồng có thể là tài liệu API, schema sự kiện, đặc tả giao thức hoặc tập tương tác được máy đọc và xác minh. Giá trị của kiểm thử không nằm ở việc hai nhóm cùng dùng một file schema cho có; điều quan trọng là kiểm tra những tương tác thực sự được sử dụng và bảo đảm thay đổi của một bên không làm hỏng bên còn lại.

## 2. Tình huống xuyên suốt: dịch vụ đơn hàng sử dụng dịch vụ tồn kho

Ta dùng một hệ thống thương mại điện tử giả định:

- **Order Service** là bên sử dụng (consumer), cần kiểm tra và giữ số lượng sản phẩm trước khi xác nhận đơn.
- **Inventory Service** là bên cung cấp (provider), quản lý số lượng có thể bán và xử lý yêu cầu giữ hàng.
- Hai dịch vụ trao đổi qua HTTP API.

Quy tắc nghiệp vụ minh họa:

| Mã | Quy tắc |
| --- | --- |
| BR-01 | Một yêu cầu giữ hàng phải có mã sản phẩm, số lượng nguyên dương và mã nhận diện yêu cầu. |
| BR-02 | Chỉ giữ hàng khi sản phẩm tồn tại và số lượng khả dụng đủ đáp ứng yêu cầu tại thời điểm xử lý. |
| BR-03 | Giữ hàng thành công trả về mã giữ hàng duy nhất và số lượng đã giữ. |
| BR-04 | Nếu không đủ hàng, provider trả kết quả hết hàng theo hợp đồng; không tạo lượt giữ một phần nếu chính sách không cho phép. |
| BR-05 | Gửi lại cùng mã nhận diện yêu cầu không tạo lượt giữ hàng trùng. |

Ví dụ này giúp phân biệt ba câu hỏi:

1. Order Service có gửi request đúng định dạng và xử lý response đúng như nó cần không?
2. Inventory Service có đáp ứng các request và response đã thỏa thuận không?
3. Khi hai dịch vụ chạy cùng nhau trong môi trường tích hợp, toàn bộ luồng giữ hàng và tạo đơn có đúng không?

Contract testing tập trung vào hai câu hỏi đầu ở ranh giới giao tiếp. Câu hỏi thứ ba vẫn cần kiểm thử tích hợp hoặc hệ thống phù hợp.

## 3. Các thành phần của một hợp đồng

### 3.1. Consumer và provider

- **Consumer (bên sử dụng):** thành phần gọi API, đăng ký nhận sự kiện hoặc đọc dữ liệu từ một giao diện do thành phần khác cung cấp.
- **Provider (bên cung cấp):** thành phần triển khai giao diện và chịu trách nhiệm đáp ứng các tương tác đã cam kết.

Một dịch vụ có thể vừa là consumer vừa là provider. Ví dụ Order Service tiêu thụ API tồn kho nhưng lại cung cấp API tra cứu đơn hàng cho ứng dụng web.

Không nên xác định vai trò chỉ theo tên nhóm hoặc tên sản phẩm. Hãy xác định theo từng giao diện và hướng trao đổi. Với một API cụ thể, thành phần gửi request là consumer, thành phần nhận và trả response là provider.

### 3.2. Contract và interaction

**Contract** là thỏa thuận về cách hai bên giao tiếp. **Interaction** là một trường hợp giao tiếp cụ thể được mô tả trong hợp đồng, thường gồm:

- Trạng thái hoặc điều kiện phía provider trước khi nhận request.
- Request mà consumer gửi.
- Response hoặc thông điệp mà consumer mong đợi.
- Các trường, kiểu dữ liệu, header, mã trạng thái và nội dung có ý nghĩa.

Một hợp đồng hữu ích không nhất thiết mô tả mọi khả năng của provider. Nó cần mô tả đủ những tương tác mà consumer thực sự phụ thuộc vào, bao gồm nhánh thành công và các nhánh lỗi quan trọng.

### 3.3. Provider state

**Provider state** mô tả trạng thái dữ liệu hoặc điều kiện cần có ở provider trước khi xác minh một interaction. Ví dụ:

- Sản phẩm SKU-100 tồn tại và còn 8 đơn vị.
- Sản phẩm SKU-200 tồn tại nhưng chỉ còn 1 đơn vị.
- Sản phẩm SKU-404 không tồn tại.
- Mã yêu cầu REQ-900 đã được xử lý trước đó.

Provider state giúp tạo điều kiện kiểm tra lặp lại được. Khi xác minh hợp đồng, provider cần được chuẩn bị đúng trạng thái trước mỗi interaction; không dựa vào dữ liệu còn sót từ lần chạy trước.

### 3.4. Consumer expectation

Consumer expectation là điều consumer thực sự cần từ provider. Ví dụ, Order Service có thể chỉ cần biết:

- Mã giữ hàng.
- Mã sản phẩm.
- Số lượng đã giữ.
- Trạng thái giữ hàng.

Nếu provider trả thêm hàng chục trường mà consumer không sử dụng, không nhất thiết mọi trường đều phải trở thành phụ thuộc trong hợp đồng consumer-driven. Tuy nhiên, những trường bắt buộc theo chính sách chung hoặc ràng buộc bảo mật vẫn phải được kiểm tra theo nguồn có thẩm quyền.

## 4. Ví dụ hợp đồng HTTP giữa Order Service và Inventory Service

### 4.1. Interaction thành công

Giả sử provider có endpoint giữ hàng:

~~~http
POST /v1/reservations
Content-Type: application/json
X-Request-Id: REQ-1001

{
  "sku": "SKU-100",
  "quantity": 2
}
~~~

Khi sản phẩm tồn tại và có đủ hàng, provider trả:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "RSV-7001",
  "sku": "SKU-100",
  "reservedQuantity": 2,
  "status": "RESERVED"
}
~~~

Consumer phụ thuộc vào các điều sau:

- Request dùng phương thức POST và đúng đường dẫn theo hợp đồng.
- Body có SKU và số lượng.
- Response thành công có mã giữ hàng, SKU, số lượng và trạng thái.
- Số lượng provider xác nhận giữ phải phù hợp với yêu cầu.
- Trạng thái RESERVED có nghĩa lượt giữ đã được ghi nhận theo quy tắc.

Chỉ kiểm tra JSON hợp lệ là chưa đủ. Ví dụ, response có trường **reservedQuantity** nhưng giá trị âm hoặc trạng thái sai vẫn có thể vi phạm hợp đồng về ngữ nghĩa.

### 4.2. Interaction hết hàng

Khi SKU-200 chỉ còn một đơn vị nhưng consumer yêu cầu hai, hợp đồng minh họa quy định:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "errorCode": "INSUFFICIENT_STOCK",
  "message": "Requested quantity is not available",
  "sku": "SKU-200",
  "availableQuantity": 1
}
~~~

Consumer cần biết mã lỗi ổn định để quyết định hành vi, chẳng hạn không xác nhận đơn và hiển thị thông báo phù hợp. Nội dung message dành cho người dùng hoặc log có thể thay đổi theo ngôn ngữ; nếu consumer dựa vào chuỗi message để xử lý logic, hợp đồng trở nên mong manh. Nên dùng error code hoặc cấu trúc lỗi có ý nghĩa ổn định.

### 4.3. Interaction dữ liệu không hợp lệ

Nếu số lượng bằng 0 hoặc âm, provider có thể trả lỗi xác thực theo hợp đồng:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "errorCode": "INVALID_QUANTITY",
  "field": "quantity"
}
~~~

Hợp đồng cần làm rõ lỗi nào được trả cho dữ liệu sai định dạng, lỗi nào dành cho quy tắc nghiệp vụ, và consumer có thể dựa vào mã nào. Không nên để một bên trả 400, bên kia chỉ xử lý 422 mà không có thỏa thuận.

## 5. Consumer-driven contract testing

### 5.1. Ý tưởng

**Consumer-driven contract testing (CDCT)** bắt đầu từ nhu cầu của consumer. Consumer mô tả những tương tác nó cần provider hỗ trợ; các tương tác này được lưu thành contract và gửi tới provider để xác minh.

Quy trình khái quát:

1. Consumer xác định các request/response mà nó thực sự sử dụng.
2. Consumer tạo contract từ các expectation và provider state tương ứng.
3. Contract được lưu tại nơi hai nhóm có thể truy cập, có phiên bản hoặc dấu vết build.
4. Provider chạy xác minh để chứng minh implementation đáp ứng các interaction.
5. Kết quả xác minh được công bố để consumer và pipeline triển khai có thể kiểm tra tương thích.

~~~mermaid
sequenceDiagram
    participant C as Order Service (Consumer)
    participant B as Contract Broker / Registry
    participant P as Inventory Service (Provider)
    C->>C: Mô tả request và response mong đợi
    C->>B: Publish contract theo phiên bản consumer
    P->>B: Lấy contract cần xác minh
    P->>P: Chuẩn bị provider state
    P->>P: Gửi interaction và đối chiếu response
    P->>B: Publish kết quả verification
    B-->>C: Cho biết phiên bản provider nào tương thích
~~~

Sơ đồ mô tả luồng thường gặp khi có contract broker hoặc registry. Nhóm nhỏ có thể lưu contract trong repository và chạy xác minh trong CI mà không cần một broker riêng. Công cụ cụ thể thay đổi theo nền tảng; nguyên tắc là contract và kết quả phải gắn với đúng phiên bản consumer/provider.

### 5.2. Vì sao cần bắt đầu từ consumer?

Provider có thể cung cấp nhiều trường và chức năng hơn consumer cần. Nếu contract mô tả toàn bộ implementation provider, thay đổi nội bộ không liên quan có thể làm nhiều consumer bị ảnh hưởng giả tạo.

CDCT giúp tập trung vào những gì consumer thực sự phụ thuộc. Ví dụ Order Service cần trường **reservationId** và **status**, nhưng không dùng mô tả kho nội bộ. Nếu provider đổi một trường không được consumer sử dụng, thay đổi đó có thể không phá vỡ contract của consumer này.

Tuy nhiên, consumer-driven không có nghĩa consumer có quyền định nghĩa mọi chính sách nghiệp vụ. Provider vẫn phải tuân thủ các yêu cầu chung, bảo mật, giới hạn và semantics đã được tổ chức thống nhất.

### 5.3. Consumer test không thay thế provider verification

Consumer có thể tạo mock server dựa trên contract và thấy test của mình PASS. Điều đó chứng minh consumer gửi và xử lý dữ liệu đúng với mock contract. Nó chưa chứng minh provider thật đang triển khai đúng contract.

Provider verification là bước provider chạy các interaction trên implementation của mình, với provider state phù hợp, rồi đối chiếu response thực tế với contract. Cả hai phía đều cần tham gia:

- Consumer test xác nhận kỳ vọng và cách sử dụng giao diện.
- Provider verification xác nhận implementation cung cấp giao diện đáp ứng kỳ vọng đã công bố.

Nếu chỉ chạy consumer test, mock có thể luôn trả đúng trong khi provider thật đổi tên trường hoặc mã lỗi. Nếu chỉ chạy provider test do chính provider tự viết, test có thể bỏ sót một cách sử dụng thực tế của consumer.

## 6. Provider verification: chuẩn bị và xác minh

### 6.1. Chuẩn bị provider state

Mỗi interaction cần trạng thái đầu vào rõ ràng. Ví dụ:

| Provider state | Dữ liệu chuẩn bị | Interaction |
| --- | --- | --- |
| SKU-100 còn 8 đơn vị | Sản phẩm tồn tại, available quantity = 8 | Giữ 2 đơn vị thành công |
| SKU-200 còn 1 đơn vị | Sản phẩm tồn tại, available quantity = 1 | Yêu cầu 2 đơn vị bị từ chối |
| SKU-404 không tồn tại | Không có bản ghi sản phẩm | Yêu cầu giữ bị từ chối theo mã lỗi đã thỏa thuận |
| REQ-1001 đã được xử lý | Request ID đã gắn với lượt giữ trước | Gửi lại cùng ID, trả kết quả cũ |

Việc chuẩn bị state phải cô lập và lặp lại được. Nếu một interaction thay đổi số lượng tồn kho, bước setup tiếp theo cần khôi phục dữ liệu. Không để kết quả interaction trước làm thay đổi kỳ vọng của interaction sau.

### 6.2. Xác minh request và response

Provider verification thường kiểm tra:

- Request có được chấp nhận theo method, path, header và schema không.
- Response có đúng status code và cấu trúc không.
- Trường bắt buộc có mặt và đúng kiểu dữ liệu không.
- Các giá trị có thỏa điều kiện hoặc matcher đã định nghĩa không.
- Error code và trạng thái nghiệp vụ có đúng không.
- Provider có giữ đúng semantics của hợp đồng không.

Không nên so sánh các giá trị động một cách cứng nhắc nếu chúng được phép thay đổi. Ví dụ mã giữ hàng có thể khác ở mỗi lần chạy; hợp đồng có thể yêu cầu trường này là chuỗi không rỗng hoặc đúng định dạng, thay vì bắt buộc bằng RSV-7001. Ngược lại, SKU và số lượng cần khớp với request theo quy tắc.

### 6.3. Provider state không phải là một test hack

Provider state cần thiết lập trạng thái nghiệp vụ thật sự mà provider có thể nhận biết. Tránh viết setup chỉ làm cho response khớp contract nhưng bỏ qua logic cần kiểm tra. Ví dụ, nếu mọi provider state đều cấu hình sẵn response giả, verification không còn kiểm tra implementation.

Có thể dùng fixture, factory, API quản trị test hoặc script tạo dữ liệu trong môi trường test. Các cách này phải bảo đảm:

- Không tác động dữ liệu production.
- Có thể reset hoặc cô lập giữa các interaction.
- Không bỏ qua logic provider đang được kiểm tra.
- Không để lộ bí mật hoặc dữ liệu cá nhân.

## 7. Kiểm thử hợp đồng cho API bất đồng bộ và sự kiện

Không phải mọi giao tiếp đều là request/response HTTP. Hệ thống có thể trao đổi qua message broker, event bus, hàng đợi hoặc webhook.

### 7.1. Event contract

Ví dụ Inventory Service phát sự kiện khi hàng được giữ:

~~~json
{
  "eventType": "StockReserved",
  "eventVersion": 1,
  "eventId": "EVT-501",
  "occurredAt": "2026-12-14T10:00:00+07:00",
  "data": {
    "reservationId": "RSV-7001",
    "sku": "SKU-100",
    "quantity": 2
  }
}
~~~

Consumer cần biết:

- Tên event và phiên bản.
- Trường định danh sự kiện và thời điểm.
- Cấu trúc payload, kiểu dữ liệu và trường bắt buộc.
- Ý nghĩa của từng trường và đơn vị.
- Consumer có thể nhận sự kiện lặp hoặc không đúng thứ tự không.
- Chính sách tương thích khi thêm, bỏ hoặc đổi trường.

Kiểm thử hợp đồng sự kiện có thể xác minh publisher phát đúng cấu trúc và semantics, đồng thời consumer có thể đọc, giải mã và xử lý payload theo contract. Với message queue, cần chú ý rằng sự kiện có thể được giao ít nhất một lần, bị gửi lại hoặc đến trễ; consumer thường phải xử lý idempotency.

### 7.2. Phân biệt schema và semantics

Schema có thể xác nhận **quantity** là số nguyên. Nhưng schema đơn thuần không chứng minh quantity luôn dương, không vượt số lượng đã giữ hoặc có ý nghĩa đúng theo nghiệp vụ.

Ví dụ:

- Schema: quantity là integer.
- Quy tắc ngữ nghĩa: quantity phải lớn hơn 0.
- Quy tắc tương quan: quantity trong event phải bằng số lượng đã giữ thành công.
- Quy tắc định danh: eventId không được dùng để tạo tác động nghiệp vụ lặp.

Contract testing tốt cần kiểm tra những semantics mà consumer thực sự phụ thuộc, không chỉ xác minh JSON/XML/Avro/Protobuf parse thành công.

### 7.3. Webhook cũng là một giao diện hợp đồng

Khi cổng thanh toán gửi webhook cho Order Service, provider của webhook là cổng thanh toán và consumer là Order Service. Hợp đồng cần làm rõ:

- Cấu trúc sự kiện thanh toán.
- Mã giao dịch, mã đơn, trạng thái và thời gian.
- Cách xác minh chữ ký hoặc nguồn gửi.
- Mã phản hồi mà consumer trả lại.
- Hành vi khi webhook gửi lặp, gửi sai thứ tự hoặc gửi lại sau timeout.

Contract test có thể kiểm tra payload và cách consumer giải mã/đối chiếu, nhưng kiểm tra bảo mật thực tế của chữ ký, cấu hình chứng thư và đường truyền cần có kiểm thử phù hợp bổ sung.

## 8. Thay đổi hợp đồng và khả năng tương thích

### 8.1. Breaking change và non-breaking change

Một thay đổi có thể phá vỡ consumer nếu làm tương tác trước đây không còn hoạt động. Ví dụ:

| Thay đổi | Nguy cơ tương thích |
| --- | --- |
| Xóa trường bắt buộc mà consumer đang dùng | **Breaking** |
| Đổi tên trường response | **Breaking** với consumer phụ thuộc tên cũ |
| Đổi kiểu quantity từ number sang string | **Breaking** với consumer mong số |
| Đổi ý nghĩa status nhưng giữ nguyên tên trường | Có thể **breaking về semantics** dù schema không đổi |
| Thêm trường tùy chọn mà consumer cũ bỏ qua | Thường non-breaking nếu consumer xử lý payload mở rộng đúng |
| Thêm giá trị enum mới | Có thể phá vỡ consumer nếu consumer giả định chỉ có tập giá trị cũ |
| Thay đổi error code đang được consumer xử lý | Có thể breaking |
| Tăng giới hạn số lượng mà không đổi cấu trúc | Cần đánh giá semantics và chính sách nghiệp vụ |

Không nên chỉ dựa vào việc schema vẫn hợp lệ để kết luận thay đổi tương thích. Consumer có thể có logic dựa trên giá trị, thứ tự, trạng thái hoặc giả định nghiệp vụ.

### 8.2. Quy tắc thay đổi an toàn

Một cách triển khai thường dùng:

1. Thêm trường mới ở dạng tùy chọn hoặc có giá trị mặc định phù hợp.
2. Triển khai consumer có khả năng đọc cả dạng cũ và mới.
3. Triển khai provider cung cấp trường mới.
4. Theo dõi consumer đã chuyển đổi.
5. Chỉ loại bỏ trường cũ khi không còn consumer phụ thuộc và quyết định đã được phê duyệt.

Đây là chiến lược mở rộng trước, thu hẹp sau (expand-and-contract). Không phải thay đổi nào cũng có thể áp dụng y hệt; một thay đổi ngữ nghĩa hoặc chính sách có thể cần phiên bản API mới và kế hoạch di chuyển riêng.

### 8.3. Consumer version và provider version

Trong môi trường có nhiều consumer, một provider mới có thể cần tương thích với nhiều phiên bản consumer đang hoạt động. Vì vậy, kết quả contract verification cần gắn với:

- Phiên bản hoặc build consumer tạo contract.
- Phiên bản hoặc build provider được xác minh.
- Nhánh, commit hoặc artifact tương ứng.
- Trạng thái xác minh và thời điểm chạy.
- Provider state và cấu hình quan trọng.

Nếu chỉ ghi “contract passed” mà không biết contract nào, provider nào và build nào, kết quả khó hỗ trợ quyết định triển khai.

## 9. Quy trình thực hiện contract testing trong nhóm

### 9.1. Bước 1 — Xác định ranh giới và consumer

Liệt kê các giao diện giữa thành phần. Với mỗi giao diện, xác định:

- Ai gửi request/message?
- Ai nhận và xử lý?
- Consumer sử dụng trường hoặc hành vi nào?
- Provider cam kết những gì?
- Những giao diện nào có rủi ro cao hoặc thay đổi thường xuyên?

Một provider có thể có nhiều consumer. Mỗi consumer có thể phụ thuộc vào một tập interaction khác nhau; không nên mặc định mọi consumer sử dụng cùng toàn bộ contract.

### 9.2. Bước 2 — Xây dựng interaction đại diện

Chọn tương tác theo hành vi thực sự được sử dụng và rủi ro:

- Thành công thông thường.
- Dữ liệu không hợp lệ.
- Không tìm thấy tài nguyên.
- Không đủ tài nguyên hoặc xung đột trạng thái.
- Timeout, retry và request lặp.
- Các trường tùy chọn hoặc giá trị enum quan trọng.

Không cần mô tả mọi tổ hợp đầu vào nếu chúng không thuộc phạm vi consumer hoặc rủi ro. Tuy nhiên, không bỏ nhánh lỗi mà consumer cần xử lý.

### 9.3. Bước 3 — Consumer tạo contract

Consumer xác định request và response mong đợi. Contract cần được lưu cùng mã nguồn hoặc trong registry có kiểm soát phiên bản. Consumer test nên chạy tự động để bảo đảm thay đổi cách gọi API được phản ánh vào contract.

### 9.4. Bước 4 — Provider xác minh contract

Provider lấy contract và chuẩn bị provider state. Sau đó chạy từng interaction trên implementation provider, so sánh kết quả thực tế với kỳ vọng. Nếu thất bại, cần phân tích đó là:

- Provider thay đổi không tương thích.
- Consumer mô tả kỳ vọng sai hoặc quá chặt.
- Provider state chuẩn bị sai.
- Contract lỗi thời hoặc không còn phản ánh tương tác đang dùng.
- Môi trường xác minh bị lỗi.

Không tự động sửa contract để làm pipeline xanh nếu chưa xác định thay đổi là đúng chính sách.

### 9.5. Bước 5 — Công bố kết quả và dùng trong CI/CD

Pipeline có thể chạy:

1. Consumer test và tạo/publish contract.
2. Provider verification với các contract đang được hỗ trợ.
3. Kiểm tra tương thích giữa các phiên bản consumer/provider.
4. Chỉ cho phép triển khai khi các cặp phiên bản cần thiết đã có kết quả hợp lệ hoặc có ngoại lệ được phê duyệt.

Kết quả cần được lưu và có thể truy vấn. Nếu có broker, pipeline có thể dùng ma trận tương thích để kiểm tra phiên bản provider dự kiến triển khai có đáp ứng các consumer đang hoạt động hay không.

### 9.6. Sơ đồ pipeline minh họa

~~~mermaid
flowchart TD
    A["Consumer thay đổi cách gọi API"] --> B["Chạy consumer contract test"]
    B --> C{"Consumer expectation hợp lệ?"}
    C -->|"Không"| D["Sửa consumer test hoặc làm rõ yêu cầu"]
    D --> B
    C -->|"Có"| E["Publish contract"]
    E --> F["Provider lấy contract"]
    F --> G["Chuẩn bị provider state"]
    G --> H["Chạy provider verification"]
    H --> I{"Tất cả interaction đạt?"}
    I -->|"Không"| J["Điều tra provider, contract hoặc state"]
    I -->|"Có"| K["Publish kết quả tương thích"]
    K --> L["Kiểm tra ma trận phiên bản trước triển khai"]
~~~

## 10. Contract testing khác gì các loại kiểm thử khác?

| Loại kiểm thử | Trọng tâm | Contract testing bổ sung điều gì? |
| --- | --- | --- |
| Unit/component testing | Logic cục bộ của một thành phần | Kiểm tra cách thành phần sử dụng hoặc cung cấp giao diện với thành phần khác. |
| API testing | Hành vi endpoint, mã phản hồi, dữ liệu và quy tắc API | Tập trung vào các tương tác consumer thực sự phụ thuộc và xác minh tương thích hai phía. |
| Integration testing | Các thành phần chạy cùng nhau và tương tác thực tế | Có thể phát hiện sai lệch hợp đồng sớm, không cần dựng toàn bộ hệ thống cho mọi tương tác. |
| System testing | Hành vi toàn hệ thống theo yêu cầu | Không thay thế kiểm tra hành trình đầu cuối, dữ liệu, cấu hình và phụ thuộc thực tế. |
| End-to-end testing | Luồng người dùng xuyên nhiều thành phần | Bổ sung kiểm tra ranh giới giao tiếp nhanh và tập trung hơn. |
| Schema validation | Dữ liệu có đúng cấu trúc và kiểu không | Contract còn bao gồm interaction, semantics, trạng thái và kỳ vọng consumer/provider. |

### 10.1. Contract test không phải chỉ là schema test

Một schema có thể cho phép trường **status** nhận bất kỳ chuỗi nào. Nhưng consumer có thể chỉ hiểu RESERVED, RELEASED và REJECTED. Nếu provider trả giá trị **WAITING_FOR_STOCK**, JSON vẫn đúng schema nhưng consumer có thể không xử lý được.

Contract cần bao gồm các ràng buộc mà consumer thực sự dựa vào: tập giá trị, semantics, trường bắt buộc, điều kiện trạng thái và hành vi lỗi. Tuy nhiên, không nên khóa mọi chi tiết không cần thiết khiến provider không thể tiến hóa.

### 10.2. Contract test không chứng minh toàn bộ tích hợp thành công

Contract verification có thể PASS trong khi môi trường production vẫn lỗi vì:

- DNS, mạng, chứng thư hoặc firewall sai.
- Credential hoặc quyền truy cập không hợp lệ.
- Timeout, tải, giới hạn tốc độ hoặc độ trễ khác với môi trường test.
- Dữ liệu thực tế không đúng giả định.
- Quy trình giao dịch xuyên nhiều hệ thống có lỗi.
- Một consumer chưa được đưa vào ma trận contract.

Do đó, cần kết hợp contract testing với kiểm thử tích hợp, system testing, kiểm thử bảo mật, hiệu năng và giám sát sau triển khai theo rủi ro.

## 11. Lỗi thường gặp và cách xử lý

| Vấn đề | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Consumer test PASS nhưng provider thật không đáp ứng | Chỉ chạy mock, chưa có provider verification | Bổ sung bước xác minh contract trên implementation provider. |
| Contract quá chặt, thay đổi không liên quan cũng FAIL | Consumer kiểm tra mọi trường hoặc giá trị động cứng nhắc | Chỉ mô tả các phụ thuộc thật; dùng matcher phù hợp cho giá trị động. |
| Contract quá lỏng, bỏ sót lỗi semantics | Chỉ kiểm tra kiểu dữ liệu hoặc schema | Bổ sung quy tắc trạng thái, quan hệ trường và error code quan trọng. |
| Provider verification không lặp lại | Provider state dùng chung hoặc không reset | Cô lập dữ liệu, setup rõ và dọn dẹp sau mỗi interaction. |
| Pipeline xanh nhưng consumer production vẫn hỏng | Bỏ sót phiên bản consumer đang chạy hoặc contract cũ | Quản lý ma trận phiên bản và xác minh các consumer còn được hỗ trợ. |
| Thêm enum mới làm consumer cũ lỗi | Consumer giả định tập giá trị đóng | Thiết kế xử lý giá trị chưa biết hoặc quản lý phiên bản. |
| Webhook gửi lặp tạo đơn trùng | Contract không kiểm tra event ID/idempotency | Bổ sung interaction lặp và xác minh tác động nghiệp vụ chỉ xảy ra một lần. |
| Thay đổi API bị xem là tương thích vì schema hợp lệ | Semantics đã đổi nhưng schema không đổi | Rà soát ý nghĩa nghiệp vụ và kiểm tra consumer thực sự sử dụng. |
| Contract bị cập nhật để làm CI xanh | Không phân tích nguyên nhân thay đổi | Xác định thay đổi đúng hay sai, người phê duyệt và tác động trước khi cập nhật. |

## 12. Checklist xây dựng và duy trì hợp đồng

### Khi xác định contract

- [ ] Đã xác định consumer và provider cho từng giao diện.
- [ ] Đã nêu rõ request, response hoặc message.
- [ ] Trường bắt buộc, tùy chọn, kiểu dữ liệu, đơn vị và semantics được định nghĩa.
- [ ] Mã lỗi và hành vi thất bại quan trọng được thống nhất.
- [ ] Provider state có thể chuẩn bị và lặp lại.
- [ ] Tương tác được chọn dựa trên cách dùng thực tế và rủi ro.

### Khi xác minh

- [ ] Consumer test xác nhận cách consumer sử dụng contract.
- [ ] Provider verification chạy trên implementation thực của provider trong môi trường test.
- [ ] Dữ liệu state được cô lập và reset phù hợp.
- [ ] Giá trị động được kiểm tra bằng điều kiện/matcher phù hợp.
- [ ] Kết quả gắn với đúng phiên bản consumer và provider.
- [ ] Các interaction lỗi, retry và thông điệp lặp quan trọng được xem xét.

### Khi thay đổi và triển khai

- [ ] Đã đánh giá breaking change cả về cấu trúc lẫn semantics.
- [ ] Đã xác định các consumer đang được hỗ trợ.
- [ ] Có kế hoạch chuyển đổi hoặc phiên bản mới nếu cần.
- [ ] Pipeline kiểm tra tương thích trước khi triển khai.
- [ ] Contract và kết quả được lưu, truy vết và có chủ sở hữu.
- [ ] Các giới hạn của contract test được bù bằng loại kiểm thử phù hợp.

## 13. Bài tập thực hành

### Bài tập 1 — Xác định consumer và provider

Ứng dụng đơn hàng gửi yêu cầu giữ sản phẩm tới dịch vụ tồn kho. Dịch vụ tồn kho phát sự kiện StockReserved tới dịch vụ đơn hàng. Hãy xác định consumer/provider ở cả hai chiều.

**Gợi ý tự đối chiếu:** Với API giữ hàng, Order Service là consumer và Inventory Service là provider. Với sự kiện StockReserved, Inventory Service là publisher/provider của event, còn Order Service là consumer nhận và xử lý event. Vai trò được xác định theo từng giao diện.

### Bài tập 2 — Tìm thay đổi phá vỡ hợp đồng

Consumer yêu cầu trường **reservationId** kiểu chuỗi và **status** có giá trị RESERVED hoặc REJECTED. Provider thay reservationId thành reservationCode, đổi status thành số nguyên và thêm trường mô tả. Thay đổi nào có nguy cơ breaking?

**Gợi ý tự đối chiếu:** Đổi tên reservationId và đổi kiểu status là breaking với consumer đang phụ thuộc vào hợp đồng cũ. Thêm trường mô tả có thể không breaking nếu consumer bỏ qua trường chưa biết và chính sách cho phép. Cần xem cả semantics và cách deserialize thực tế.

### Bài tập 3 — Phân biệt schema và semantics

Response có JSON hợp lệ, trường quantity là số nguyên 2, status là RESERVED. Nhưng request yêu cầu 3 đơn vị. Hợp đồng có đạt không? Cần bổ sung điều kiện nào?

**Gợi ý tự đối chiếu:** Chưa chắc đạt. Nếu provider cho phép giữ một phần, phải có quy tắc rõ; nếu BR-02 yêu cầu đủ số lượng hoặc từ chối toàn bộ, response phải vi phạm contract. Cần kiểm tra quan hệ giữa request quantity và reservedQuantity, không chỉ schema.

### Bài tập 4 — Consumer test PASS nhưng provider verification FAIL

Consumer dùng mock và nhận response đúng. Khi provider verification chạy trên provider thật, provider trả lỗi 500 cho interaction thành công. Hãy phân tích bước tiếp theo.

**Gợi ý tự đối chiếu:** Giữ kết quả FAIL và bằng chứng; kiểm tra provider state, dữ liệu, cấu hình và implementation. Không sửa contract chỉ để làm xanh. Nếu provider implementation không đáp ứng interaction đã thỏa thuận, cần sửa provider hoặc thống nhất thay đổi chính thức nếu yêu cầu thực sự đổi.

### Bài tập 5 — Thiết kế interaction cho webhook

Cổng thanh toán gửi webhook PaymentSucceeded tới Order Service. Hãy nêu ít nhất năm điều cần có trong contract.

**Gợi ý tự đối chiếu:** Tên/version event; event ID; order ID và transaction ID; trạng thái và thời điểm; chữ ký/xác thực; response hoặc acknowledgment; xử lý sự kiện lặp; sự kiện đến trễ/sai thứ tự; semantics khi thanh toán thành công. Chọn những điều consumer thực sự phụ thuộc và yêu cầu bảo mật có thẩm quyền.

## Ghi nhớ để áp dụng

Kiểm thử hợp đồng tập trung vào thỏa thuận tại ranh giới giao tiếp: **consumer cần gửi gì, provider phải trả hoặc phát gì, trạng thái nào cần có và ý nghĩa nghiệp vụ của dữ liệu là gì**. Consumer test mô tả kỳ vọng; provider verification xác minh implementation; kết quả phải gắn với đúng phiên bản và trạng thái dữ liệu.

Contract testing giúp phát hiện sớm sai lệch giữa các nhóm và giảm phụ thuộc vào việc dựng toàn bộ hệ thống cho mọi tình huống. Nó không chứng minh mạng, cấu hình production hay toàn bộ hành trình người dùng đều hoạt động. Hãy kết hợp hợp đồng với kiểm thử tích hợp, hệ thống và chấp nhận theo rủi ro để có bằng chứng phù hợp cho từng khẳng định chất lượng.
