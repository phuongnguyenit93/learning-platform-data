# Phân biệt kiểm thử hợp đồng, kiểm thử tích hợp và kiểm thử đầu cuối

Trong một hệ thống Java/Spring gồm nhiều dịch vụ, một thay đổi ở API có thể làm hỏng consumer dù provider vẫn khởi động và các unit test vẫn xanh. Ngược lại, một luồng nghiệp vụ có thể thất bại vì cấu hình cơ sở dữ liệu, message broker, xác thực hoặc triển khai, dù các API riêng lẻ vẫn đáp ứng đúng hợp đồng. Ba loại kiểm thử hợp đồng, kiểm thử tích hợp và kiểm thử đầu cuối giúp phát hiện những nhóm lỗi khác nhau.

Điểm phân biệt quan trọng nhất là **điều mà bài kiểm thử cam kết chứng minh**:

- Kiểm thử hợp đồng chứng minh hai phía của một ranh giới giao tiếp thống nhất về request, response hoặc message.
- Kiểm thử tích hợp chứng minh các thành phần được nối với nhau và phối hợp đúng trong một phạm vi tích hợp xác định.
- Kiểm thử đầu cuối chứng minh một hành trình nghiệp vụ hoàn chỉnh hoạt động qua hệ thống như người dùng hoặc hệ thống gọi bên ngoài quan sát được.

Các loại kiểm thử này bổ sung cho nhau. Một bộ contract test tốt không chứng minh toàn bộ hệ thống có thể triển khai và chạy thành công; một bài end-to-end thành công cũng không cung cấp phản hồi nhanh và chi tiết cho từng thay đổi tương thích API.

## 1. Kiểm thử hợp đồng (contract testing)

Kiểm thử hợp đồng xác minh thỏa thuận giao tiếp giữa một consumer và một provider. Consumer là thành phần gửi yêu cầu hoặc nhận message; provider là thành phần cung cấp API hoặc phát message. Hợp đồng mô tả những tương tác mà consumer dựa vào, chẳng hạn:

- HTTP method, đường dẫn, query, header và cấu trúc request.
- HTTP status, header và các trường response mà consumer sử dụng.
- Tên, cấu trúc, kiểu dữ liệu và quy tắc của message hoặc event.
- Điều kiện nghiệp vụ cần có để một tương tác hợp lệ, được biểu diễn qua trạng thái chuẩn bị dữ liệu.

Hợp đồng là một tập kỳ vọng có thể thực thi. Nó không nhất thiết mô tả toàn bộ API của provider. Trong mô hình consumer-driven contract, consumer khai báo những tương tác mà chính nó cần; provider sau đó xác minh rằng phiên bản đang xây dựng đáp ứng các tương tác đó.

### Luồng kiểm thử hợp đồng điển hình

Giả sử `checkout-service` gọi `catalog-service` để lấy thông tin sản phẩm. Checkout chỉ cần mã sản phẩm và trạng thái còn hàng.

Một tương tác được mô tả ở mức khái niệm như sau:

```http
GET /api/products/42
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": 42,
  "available": true
}
```

Với Pact, consumer test khởi chạy một mock provider theo tương tác đã khai báo. Test gọi client thực của `checkout-service` tới mock server và xác minh request mà client gửi. Khi test thành công, Pact tạo ra một tệp hợp đồng có thể được công bố lên Pact Broker.

Ở phía provider, `catalog-service` chạy provider verification. Quá trình này phát lại các tương tác trong hợp đồng lên provider đang được kiểm tra và xác minh response thực tế. Provider state chuẩn bị dữ liệu cần thiết, ví dụ tạo sản phẩm có mã `42` và trạng thái còn hàng. Kết quả xác minh được công bố cùng phiên bản của provider để nhóm phát triển biết phiên bản nào đã đáp ứng hợp đồng nào.

Với Spring Cloud Contract, nhóm thường mô tả hợp đồng ở phía provider bằng DSL Groovy hoặc YAML. Từ hợp đồng, công cụ có thể sinh kiểm thử phía provider và sinh stub để consumer dùng trong kiểm thử. Consumer gọi stub thay vì phải khởi động provider thật. Cách tổ chức này cũng kiểm tra thỏa thuận giao tiếp, nhưng luồng quản lý hợp đồng thường bắt đầu từ phía provider.

### Kiểm thử hợp đồng phát hiện điều gì?

Nếu consumer yêu cầu trường `available` kiểu boolean, các thay đổi sau có thể phá vỡ hợp đồng:

| Thay đổi ở provider | Tác động đối với consumer |
|---|---|
| Xóa trường `available` | Consumer không còn nhận được dữ liệu mà nó phụ thuộc. |
| Đổi `available` từ boolean sang chuỗi | Consumer có thể lỗi khi giải mã hoặc xử lý kiểu dữ liệu. |
| Đổi đường dẫn hoặc HTTP method | Request của consumer không còn khớp endpoint. |
| Trả status khác với kỳ vọng | Luồng xử lý lỗi hoặc nhánh thành công của consumer có thể thay đổi. |
| Thêm trường `description` tùy chọn | Thường vẫn tương thích nếu quy tắc matching và consumer cho phép trường bổ sung. |

Hợp đồng tốt chỉ ràng buộc những điều consumer thực sự cần. Nếu contract test bắt buộc mọi trường nội bộ của provider phải có mặt, thay đổi không ảnh hưởng consumer vẫn có thể làm test thất bại và khiến hợp đồng khó bảo trì.

Kiểm thử hợp đồng đặc biệt hữu ích khi các dịch vụ được phát triển, kiểm thử và triển khai độc lập. Consumer và provider không cần cùng được triển khai trong một môi trường đầy đủ để kiểm tra từng tương tác. Tuy vậy, contract test không chứng minh rằng toàn bộ luồng nghiệp vụ đúng, cơ sở dữ liệu production có dữ liệu phù hợp, cấu hình mạng chính xác hay mọi dependency đều hoạt động.

## 2. Kiểm thử tích hợp (integration testing)

Kiểm thử tích hợp xác minh nhiều thành phần hoạt động đúng khi được kết nối trong một phạm vi đã chọn. Phạm vi có thể nằm bên trong một ứng dụng hoặc trải qua một số dịch vụ. Ví dụ:

- Spring controller, service và repository phối hợp đúng với cơ sở dữ liệu.
- Ứng dụng ghi message vào Kafka hoặc RabbitMQ và consumer nhận, giải mã, xử lý message đúng.
- Hai dịch vụ gọi nhau qua HTTP với cấu hình serialization, authentication và timeout thực tế.
- Một transaction cập nhật nhiều bảng và duy trì các ràng buộc dữ liệu.

Integration test thường dùng các dependency thật trong môi trường kiểm thử, chẳng hạn PostgreSQL hoặc Kafka chạy bằng Testcontainers. Một số dependency bên ngoài vẫn có thể được thay bằng stub hoặc mock để cô lập phạm vi. Vì vậy, tên loại kiểm thử không chỉ phụ thuộc vào việc có dùng container hay mock; cần xem các thành phần nào đang được tích hợp và điều gì được xác minh.

Ví dụ, một integration test cho `checkout-service` có thể khởi động Spring context, kết nối cơ sở dữ liệu kiểm thử, gọi endpoint checkout và xác minh đơn hàng được lưu cùng các bản ghi liên quan. Bài test này có thể phát hiện lỗi mapping JPA, transaction, cấu hình bean, serialization hoặc truy vấn SQL. Nếu `catalog-service` được thay bằng stub, test chưa chứng minh kết nối thực tế giữa hai dịch vụ tương thích với hợp đồng hiện hành; contract test có thể đảm nhiệm câu hỏi đó.

Integration test có phạm vi và độ tin cậy cao hơn unit test đối với wiring và dependency thật, nhưng thường chậm hơn, cần môi trường và dữ liệu kiểm thử, đồng thời lỗi có thể khó định vị hơn khi nhiều thành phần cùng tham gia.

## 3. Kiểm thử đầu cuối (end-to-end testing)

Kiểm thử đầu cuối xác minh một hành trình nghiệp vụ từ điểm bắt đầu tới kết quả mà người dùng hoặc hệ thống bên ngoài quan sát được. Bài test thường đi qua nhiều lớp và nhiều dịch vụ trong một môi trường gần với môi trường triển khai.

Ví dụ, một E2E test cho hành trình mua hàng có thể:

1. Đăng nhập bằng tài khoản kiểm thử.
2. Tìm sản phẩm và thêm sản phẩm vào giỏ.
3. Gửi yêu cầu đặt hàng.
4. Đi qua checkout, catalog, inventory và payment sandbox.
5. Xác minh đơn hàng được tạo và trạng thái hiển thị cho người dùng là chính xác.

E2E test kiểm tra được nhiều vấn đề mà contract test riêng lẻ không bao quát: cấu hình gateway, định tuyến, xác thực, phối hợp giữa các dịch vụ, cấu hình môi trường và luồng nghiệp vụ tổng thể. Đổi lại, bài test thường tốn thời gian, cần nhiều dữ liệu và dịch vụ, dễ bị ảnh hưởng bởi trạng thái môi trường hoặc dependency bên ngoài. Khi thất bại, nguyên nhân có thể nằm ở nhiều lớp nên việc chẩn đoán thường lâu hơn.

Không phải cứ gọi qua HTTP là E2E. Một test gọi một endpoint của một dịch vụ để xác minh controller và database thường là integration test. Một test điều phối nhiều dịch vụ nhưng chỉ tập trung vào một ranh giới giao tiếp có thể là integration test. Hãy phân loại theo phạm vi hệ thống và mục tiêu xác minh, thay vì chỉ nhìn vào giao thức hoặc framework.

## 4. So sánh ba loại kiểm thử

| Tiêu chí | Kiểm thử hợp đồng | Kiểm thử tích hợp | Kiểm thử đầu cuối |
|---|---|---|---|
| Câu hỏi chính | Hai phía có tuân thủ thỏa thuận giao tiếp không? | Các thành phần được nối có phối hợp đúng không? | Hành trình nghiệp vụ hoàn chỉnh có chạy đúng không? |
| Phạm vi điển hình | Một consumer-provider hoặc một loại message | Một ứng dụng cùng dependency, hoặc một nhóm thành phần | Nhiều lớp/dịch vụ từ đầu vào đến kết quả nghiệp vụ |
| Dependency | Mock provider, provider đang xác minh hoặc stub sinh từ hợp đồng | Thường có dependency thật trong phạm vi test; có thể stub phần ngoài phạm vi | Môi trường gần triển khai với nhiều dịch vụ và dependency |
| Điều xác minh | Request, response, message và quy tắc tương thích | Wiring, serialization, persistence, transaction, broker, cấu hình kết nối | Hành vi và kết quả của toàn bộ luồng nghiệp vụ |
| Lỗi thường phát hiện | Đổi API gây không tương thích, sai kiểu hoặc sai cấu trúc message | Cấu hình sai, mapping sai, lỗi truy vấn, lỗi tích hợp dependency | Lỗi phối hợp nhiều dịch vụ, xác thực, định tuyến, cấu hình môi trường, luồng nghiệp vụ |
| Tốc độ phản hồi | Thường nhanh và tập trung | Trung bình; tùy số dependency và cách khởi động | Thường chậm nhất |
| Định vị nguyên nhân | Tương đối rõ ở tương tác cụ thể | Cần kiểm tra các thành phần trong phạm vi tích hợp | Có thể khó vì nhiều lớp cùng tham gia |
| Giá trị nổi bật | Cho phép phát triển và triển khai dịch vụ độc lập an toàn hơn | Xác minh kết nối thực và hành vi phối hợp | Xác minh trải nghiệm nghiệp vụ từ đầu đến cuối |

Các nhận xét về tốc độ và chi phí là xu hướng thường gặp, không phải quy luật tuyệt đối. Một integration test dùng nhiều container có thể chậm hơn một E2E test nhỏ; một contract test với provider state phức tạp cũng có thể cần thời gian đáng kể.

## 5. Một thay đổi, ba góc nhìn kiểm thử

Tiếp tục ví dụ `checkout-service` gọi `catalog-service`.

**Góc nhìn hợp đồng:** Consumer cần `id` và `available`. Pact consumer test xác minh client gửi đúng `GET /api/products/42`; provider verification xác minh `catalog-service` trả response thỏa hợp đồng. Nếu provider xóa `available`, kiểm thử phía provider sẽ phát hiện trước khi phiên bản mới được triển khai cùng consumer hiện tại.

**Góc nhìn tích hợp:** Khởi động `checkout-service`, `catalog-service` và các dependency cần thiết trong môi trường kiểm thử. Gửi yêu cầu checkout và xác minh dữ liệu được đọc, tính toán và lưu đúng. Test có thể phát hiện lỗi cấu hình HTTP client, token, serialization hoặc truy vấn dữ liệu mà một mock provider không thể chứng minh.

**Góc nhìn đầu cuối:** Thực hiện hành trình đặt hàng qua giao diện hoặc API công khai trong môi trường gần production. Xác minh người dùng nhìn thấy đơn hàng với trạng thái đúng sau khi các dịch vụ phối hợp. Test này phát hiện vấn đề ở gateway, đăng nhập, định tuyến, cấu hình triển khai và sự phối hợp toàn hệ thống.

Ba test có thể cùng kiểm tra một phần của hành vi, nhưng mỗi test cung cấp một loại bằng chứng khác nhau. Khi API thay đổi, contract test thường cho biết sớm chính xác consumer nào bị ảnh hưởng. Khi lỗi xuất hiện ở kết nối cơ sở dữ liệu hoặc message broker, integration test thường cung cấp thông tin hữu ích hơn. Khi một luồng chỉ hỏng sau khi đi qua nhiều dịch vụ, E2E test giúp tái hiện vấn đề ở cấp nghiệp vụ.

## 6. Vai trò của Pact, Pact Broker và Spring Cloud Contract

### Pact và Pact Broker

Pact hỗ trợ consumer-driven contract testing. Một quy trình thường gồm các bước:

1. Consumer viết test cho client bằng mock provider và khai báo các tương tác cần dùng.
2. Test tạo tệp Pact mô tả request và response mong đợi.
3. CI công bố hợp đồng lên Pact Broker cùng định danh và phiên bản consumer.
4. Provider chạy verification trên các hợp đồng liên quan, chuẩn bị provider state cho từng tương tác.
5. Provider công bố kết quả verification lên Broker cùng phiên bản provider.
6. Trước khi triển khai, pipeline kiểm tra bằng `can-i-deploy` xem phiên bản dự kiến có bằng chứng tương thích với các phiên bản đang chạy trong môi trường đích hay không.

Pact Broker lưu trữ hợp đồng, phiên bản participant, kết quả xác minh và thông tin môi trường triển khai. Nó giúp nhóm trả lời câu hỏi: “Phiên bản consumer này đã được provider phiên bản nào xác minh?” và “Có an toàn khi triển khai phiên bản này vào môi trường hiện tại không?”. Broker không thay thế test runner, không tự sửa API và không bảo đảm toàn bộ hệ thống hoạt động; chất lượng quyết định phụ thuộc vào hợp đồng và verification được công bố đầy đủ, đúng phiên bản.

### Spring Cloud Contract

Spring Cloud Contract tích hợp với hệ sinh thái Spring và hỗ trợ định nghĩa hợp đồng, sinh kiểm thử phía provider cũng như sinh stub. Một luồng phổ biến là:

1. Provider mô tả tương tác được hỗ trợ bằng contract DSL.
2. Build tạo các test xác minh implementation của provider đáp ứng hợp đồng.
3. Build tạo stub artifact từ cùng hợp đồng.
4. Consumer dùng stub, ví dụ qua Spring Cloud Contract Stub Runner, để kiểm thử client và luồng xử lý mà không cần khởi động provider thật.
5. Stub artifact được quản lý theo phiên bản để consumer chọn đúng hợp đồng tương ứng.

Ví dụ DSL Groovy rút gọn minh họa một response HTTP:

```groovy
Contract.make {
    request {
        method GET()
        urlPath('/api/products/42')
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body([
            id: 42,
            available: true
        ])
    }
}
```

Đây là ví dụ minh họa phần request/response; dự án thực tế cần cấu hình base test, dependency, cách khởi tạo provider state và quy tắc matcher phù hợp với phiên bản Spring Cloud Contract đang dùng.

Pact thường được tổ chức theo hướng consumer công bố kỳ vọng; Spring Cloud Contract thường được tổ chức theo hướng provider định nghĩa hợp đồng và phát hành stub. Đây là cách tổ chức phổ biến, không phải ranh giới tuyệt đối về khả năng. Khi chọn công cụ, cần xét hệ sinh thái hiện tại, cách nhóm quản lý quyền sở hữu hợp đồng, hỗ trợ HTTP/message, cách lưu phiên bản và cách tích hợp vào CI/CD.

## 7. Đưa ba loại kiểm thử vào CI/CD

Một pipeline cho hệ thống dịch vụ có thể tổ chức theo luồng sau:

```mermaid
flowchart TD
    A[Commit thay đổi] --> B[Unit tests]
    B --> C[Consumer contract tests]
    C --> D[Publish contract và version]
    D --> E[Provider verification]
    E --> F[Publish verification result]
    F --> G[Integration tests]
    G --> H[E2E tests chọn lọc]
    F --> I[Compatibility gate: can-i-deploy]
    H --> J[Đánh giá phát hành]
    I --> J
```

Trong thực tế, một số bước có thể chạy song song. Ví dụ, integration test của một dịch vụ có thể chạy song song với provider verification nếu chúng không tranh chấp môi trường. Compatibility gate cần chạy với đúng participant version, provider version và môi trường đích. Không nên đánh giá khả năng triển khai chỉ bằng trạng thái xanh của một contract test đơn lẻ nếu Broker chưa có đủ phiên bản và kết quả xác minh liên quan.

Một cách phân bổ hợp lý là:

- Chạy unit test thường xuyên để kiểm tra logic nhỏ và phản hồi nhanh.
- Chạy consumer contract test khi thay đổi client hoặc tương tác mà consumer sử dụng.
- Chạy provider verification khi thay đổi endpoint, message hoặc hành vi provider.
- Chạy integration test cho các dependency và kết nối quan trọng như database, cache, broker, HTTP client và transaction.
- Chạy một tập E2E nhỏ cho các hành trình nghiệp vụ quan trọng trước khi phát hành hoặc sau khi triển khai vào môi trường phù hợp.
- Dùng kết quả hợp đồng và verification đã gắn phiên bản để kiểm tra khả năng triển khai tương thích giữa các dịch vụ.

Không cần chạy mọi E2E test cho mọi thay đổi nhỏ nếu chi phí môi trường quá cao. Ngược lại, không nên bỏ toàn bộ E2E test chỉ vì contract và integration test đều xanh: các lớp kiểm thử đó không bao quát đầy đủ cấu hình và hành trình ở cấp hệ thống.

## 8. Chọn đúng loại kiểm thử cho câu hỏi cần trả lời

| Câu hỏi hoặc dấu hiệu lỗi | Loại kiểm thử phù hợp để bắt đầu |
|---|---|
| Consumer có gửi đúng method, path, header và body không? | Contract test phía consumer |
| Provider có còn đáp ứng các tương tác consumer đã công bố không? | Provider contract verification |
| Stub được sinh ra có giúp consumer kiểm thử độc lập không? | Contract/stub test |
| Repository có lưu và truy vấn đúng trên database thật không? | Integration test |
| Ứng dụng có publish và consume message đúng qua broker không? | Integration test; bổ sung contract test cho cấu trúc message giữa producer và consumer |
| Gateway, xác thực và nhiều dịch vụ có phối hợp để hoàn tất đặt hàng không? | E2E test |
| Phiên bản mới có tương thích với các phiên bản dịch vụ đang chạy không? | Contract verification kết hợp compatibility gate trong CI/CD |

Khi test thất bại, hãy đọc assertion và ranh giới mà test đang kiểm tra trước khi đổi nhãn. Một test mang tên `OrderIntegrationTest` nhưng chỉ chạy client với mock server có thể đang kiểm tra hợp đồng consumer. Một test có tên `ContractTest` nhưng khởi động nhiều dịch vụ và xác minh toàn bộ luồng đặt hàng có thể đang thực hiện kiểm thử tích hợp hoặc E2E. Tên lớp không quyết định bản chất của bằng chứng.

## 9. Những nhầm lẫn thường gặp

**“Contract test là integration test thu nhỏ.”** Hai loại có thể cùng gọi HTTP hoặc kiểm tra request/response, nhưng mục tiêu khác nhau. Contract test kiểm tra thỏa thuận giữa hai phía và khả năng tương thích của participant. Integration test kiểm tra hành vi khi các thành phần và dependency được kết nối trong phạm vi cụ thể.

**“Contract test xanh nghĩa là triển khai an toàn tuyệt đối.”** Kết quả xanh chỉ chứng minh các tương tác đã được mô tả và xác minh. Hợp đồng thiếu tương tác, matcher quá lỏng, provider state không đại diện hoặc kết quả gắn sai phiên bản đều làm giảm giá trị của bằng chứng. Các vấn đề về hiệu năng, tải, mạng, cấu hình bí mật và luồng nghiệp vụ tổng thể vẫn cần loại kiểm thử phù hợp.

**“Có stub là không cần integration test.”** Stub giúp consumer phát triển độc lập và kiểm tra cách xử lý response. Nó không chứng minh database, broker, mạng hoặc provider thật được cấu hình đúng. Các dependency quan trọng vẫn cần được kiểm tra trong phạm vi tích hợp thích hợp.

**“E2E test bao phủ tất cả nên có thể bỏ contract test.”** E2E test thường chỉ chạy một số hành trình đại diện. Khi provider đổi một trường response, E2E có thể không đi qua nhánh sử dụng trường đó hoặc chỉ phát hiện lỗi sau khi môi trường đã được triển khai. Contract test cung cấp phản hồi tập trung hơn cho thay đổi tương thích API.

**“Hợp đồng phải mô tả mọi trường mà provider trả về.”** Hợp đồng nên mô tả những trường và quy tắc consumer phụ thuộc. Ràng buộc quá chặt khiến thay đổi nội bộ hoặc bổ sung tương thích trở thành lỗi giả. Ràng buộc quá lỏng lại bỏ sót thay đổi phá vỡ. Hãy chọn matcher theo cách consumer thực sự sử dụng dữ liệu.

## 10. Nguyên tắc áp dụng

- Xác định rõ consumer, provider và ranh giới giao tiếp trước khi viết contract.
- Viết hợp đồng từ nhu cầu thực tế của consumer hoặc thỏa thuận do provider công bố; tránh sao chép toàn bộ mô hình nội bộ.
- Dùng provider state để tạo dữ liệu xác định, độc lập và có thể lặp lại khi xác minh hợp đồng.
- Gắn hợp đồng và kết quả verification với phiên bản participant để CI/CD đánh giá đúng tổ hợp phiên bản.
- Dùng integration test để xác minh các kết nối và dependency thật có rủi ro cao.
- Dùng E2E test cho các hành trình nghiệp vụ quan trọng, với dữ liệu và môi trường được quản lý.
- Khi một lớp kiểm thử phát hiện lỗi, sửa ở ranh giới gây lỗi và bổ sung assertion tại lớp phù hợp để lỗi tương tự được phát hiện sớm hơn.

Hãy chọn loại kiểm thử theo rủi ro cần kiểm soát: contract test cho tương thích giao tiếp, integration test cho phối hợp giữa thành phần, và E2E test cho kết quả của hành trình nghiệp vụ. Khi kết hợp đúng ba lớp, nhóm có thể phát triển và triển khai các dịch vụ Java/Spring độc lập với phản hồi rõ ràng ở từng ranh giới.
