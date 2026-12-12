# Vì sao các dịch vụ vẫn tích hợp lỗi dù kiểm thử riêng lẻ thành công?

Một hệ thống gồm nhiều dịch vụ có thể có toàn bộ pipeline kiểm thử riêng đều màu xanh, nhưng vẫn lỗi ngay khi các dịch vụ gọi nhau. Ví dụ, order-service kiểm thử thành công với một phản hồi giả từ catalog-service; catalog-service cũng vượt qua bộ kiểm thử của chính nó. Khi chạy thật, đơn hàng lại không đọc được giá sản phẩm vì hai bên dùng cấu trúc JSON khác nhau.

Tình huống này không có gì mâu thuẫn. Mỗi bộ kiểm thử chỉ chứng minh rằng một thành phần hoạt động đúng trong phạm vi và với các giả định mà bộ kiểm thử đó thiết lập. Nó chưa chứng minh rằng các giả định ở hai phía của một ranh giới dịch vụ khớp nhau.

Kiểm thử hợp đồng (contract testing) giúp kiểm tra chính phần giao tiếp đó. Trong Java/Spring, Pact và Spring Cloud Contract cung cấp các cách mô tả tương tác, xác minh provider và tạo stub để consumer có thể phát triển độc lập mà vẫn giữ được thỏa thuận giữa hai bên.

Sau bài này, người học có thể phân biệt điều mà kiểm thử riêng lẻ chứng minh với điều mà kiểm thử hợp đồng cần xác minh, nhận diện các nguyên nhân phổ biến gây lỗi tích hợp và giải thích cách đưa contract testing vào quy trình CI/CD.

## 1. Kiểm thử riêng lẻ xác minh từng thành phần trong một phạm vi giới hạn

Một dịch vụ thường có nhiều lớp kiểm thử. Mỗi lớp có mục tiêu riêng, nhưng không tự động bao phủ toàn bộ giao tiếp với dịch vụ khác.

| Loại kiểm thử | Có thể chứng minh | Không tự động chứng minh |
|---|---|---|
| Unit test | Hàm hoặc lớp xử lý đúng với đầu vào và dependency đã kiểm soát | HTTP request thực tế, JSON do dịch vụ khác trả về hoặc cấu hình mạng |
| Component/service test | Một dịch vụ hoạt động đúng trong môi trường kiểm thử của nó | Consumer khác có gửi đúng request và hiểu đúng response hay không |
| Consumer test dùng mock tự tạo | Consumer xử lý đúng mẫu response mà nhóm consumer mong đợi | Provider thật có trả đúng mẫu response đó hay không |
| Provider test | Provider thực hiện đúng hành vi mà test của provider mô tả | Tất cả consumer hiện tại có tương thích với thay đổi của provider hay không |
| Integration/E2E test | Một số luồng đi qua nhiều thành phần trong môi trường tích hợp | Mọi tổ hợp phiên bản, dữ liệu, lỗi mạng và tình huống biên |

Điểm dễ bị bỏ qua nằm ở mock. Khi order-service dùng mock cho catalog-service, nhóm phát triển thường tự viết response mẫu trong test. Nếu mẫu đó sai khác với API thật, test vẫn có thể thành công vì consumer và mock đang thống nhất với nhau. Mock xác nhận giả định của test; nó không phải bằng chứng độc lập về hành vi của provider.

Tương tự, test của catalog-service có thể kiểm tra controller, repository và response theo kỳ vọng nội bộ của provider. Nếu không có kiểm tra nào đối chiếu kỳ vọng đó với nhu cầu thực tế của consumer, hai bộ test vẫn có thể xanh dù hợp đồng giữa hai bên đã lệch nhau.

Có thể hình dung ranh giới này như sau:

```mermaid
flowchart LR
    C["Consumer service"]
    M["Mock do consumer tạo"]
    P["Provider service"]
    D[("Provider database")]
    C -->|"Unit/service test"| M
    P -->|"Provider test"| D
    C -. "Giao tiếp thật khi tích hợp" .-> P
    style C fill:#e8f1ff,stroke:#4776a8,color:#17365d
    style P fill:#e8f1ff,stroke:#4776a8,color:#17365d
    style M fill:#fff4dc,stroke:#b88728,color:#59400b
```

Hai nhánh kiểm thử riêng không tạo ra bằng chứng cho đường giao tiếp nét đứt. Contract testing bổ sung bằng chứng ở chính ranh giới đó.

## 2. Những nguyên nhân thường khiến tích hợp thất bại

### 2.1. Hai bên không thống nhất cấu trúc request và response

Consumer có thể gọi đúng hostname và endpoint nhưng vẫn không đọc được response. Những khác biệt nhỏ cũng đủ làm hỏng tích hợp:

- Đường dẫn hoặc HTTP method khác nhau, chẳng hạn consumer gọi GET /api/products/{sku} trong khi provider chỉ công bố GET /api/v2/products/{sku}.
- Tên field khác nhau: consumer đọc name, provider trả về displayName.
- Kiểu dữ liệu khác nhau: consumer mong price là số, provider trả về một object gồm amount và currency.
- Field bắt buộc bị thiếu, field có thể null lại được consumer coi là luôn có giá trị.
- Status code hoặc header không đúng với điều consumer xử lý.

Ví dụ, consumer được viết dựa trên response sau:

```json
{
  "sku": "KB-42",
  "name": "Mechanical keyboard",
  "price": 129000,
  "currency": "VND"
}
```

Trong khi provider thực tế trả về:

```json
{
  "sku": "KB-42",
  "displayName": "Mechanical keyboard",
  "price": {
    "amount": 129000,
    "currency": "VND"
  }
}
```

Cả hai payload đều có thể hợp lệ đối với từng dịch vụ. Tuy nhiên, consumer không thể đọc name hoặc coi price là số theo giả định ban đầu. Unit test của consumer vẫn qua nếu mock tiếp tục trả payload thứ nhất; provider test vẫn qua nếu nó chỉ xác minh payload thứ hai.

### 2.2. Cùng kiểu dữ liệu nhưng khác ý nghĩa nghiệp vụ

Đây là nhóm lỗi khó nhận ra hơn vì JSON có thể đúng schema.

Ví dụ:

- price = 129000 là 129.000 đồng hay 129.000 đơn vị tiền nhỏ nhất?
- Thời điểm createdAt là UTC hay giờ địa phương?
- status = CLOSED có nghĩa là đơn đã hoàn tất hay cửa hàng tạm ngừng nhận đơn?
- quantity = 0 có nghĩa là hết hàng, chưa xác định hay dữ liệu lỗi?
- Một danh sách rỗng có nghĩa là không có kết quả hay consumer chưa được cấp quyền xem dữ liệu?

Kiểm tra kiểu number, string hoặc array không đủ để bảo đảm hai phía hiểu cùng một khái niệm. Hợp đồng cần thể hiện các giá trị và điều kiện mà consumer thực sự dựa vào; phần ý nghĩa nghiệp vụ quan trọng vẫn cần được thống nhất và ghi rõ trong tài liệu, tên field hoặc quy tắc xử lý.

### 2.3. Khác biệt trong serialization và cấu hình framework

Trong ứng dụng Java/Spring, object Java không đi thẳng qua mạng. Nó được chuyển đổi thành HTTP và payload bởi serializer, converter và cấu hình runtime. Những khác biệt sau có thể làm hỏng giao tiếp:

- Jackson đổi tên field theo naming strategy hoặc annotation.
- LocalDate, LocalDateTime và Instant được định dạng hoặc diễn giải khác nhau.
- Enum được serialize thành tên, mã số hoặc một giá trị tùy chỉnh.
- BigDecimal bị chuyển đổi hoặc làm tròn ngoài dự kiến.
- Content-Type, Accept, charset hoặc cách xử lý null không giống nhau.
- Consumer không tương thích với field mới hoặc enum mới do cách deserialize quá nghiêm ngặt.

Test gọi trực tiếp một service method có thể bỏ qua toàn bộ lớp HTTP serialization. Vì vậy, nếu hợp đồng nằm ở REST API hoặc message payload, cần xác minh tương tác ở đúng ranh giới giao tiếp.

### 2.4. Khác biệt về giao thức và cách xử lý lỗi

Một request có thể thất bại dù response thành công đã đúng cấu trúc. Consumer và provider còn phải thống nhất:

- Cách truyền token, API key, tenant ID hoặc correlation ID.
- Quy tắc phân trang, sắp xếp, lọc và mã hóa query parameter.
- Status code cho trường hợp không tìm thấy dữ liệu, không có quyền hoặc dữ liệu không hợp lệ.
- Cấu trúc error response và mã lỗi mà consumer dùng để quyết định retry hay hiển thị thông báo.
- Hành vi khi thiếu header hoặc gửi request không hợp lệ.

Nếu consumer chỉ kiểm thử trường hợp 200 OK, các nhánh xử lý 401, 403, 404, 409 hoặc 422 có thể chưa được kiểm chứng.

### 2.5. Đặc tính phân tán chỉ xuất hiện khi các dịch vụ chạy cùng nhau

Kiểm thử trong một tiến trình thường không tái hiện đầy đủ môi trường phân tán. Khi triển khai, hệ thống còn chịu ảnh hưởng của:

- Timeout, độ trễ và kết nối bị ngắt giữa chừng.
- Retry khiến cùng một request được gửi nhiều lần.
- Message được xử lý trễ, lặp hoặc không theo thứ tự dự kiến.
- Dữ liệu cập nhật theo mô hình eventual consistency.
- DNS, service discovery, TLS, proxy, firewall và cấu hình môi trường.
- Giới hạn tốc độ, circuit breaker và tình trạng quá tải.

Một hợp đồng HTTP có thể xác minh method, path, header, status và body. Nó không tự chứng minh hệ thống đáp ứng SLA, chịu được tải, xử lý retry an toàn hoặc luôn có kết nối mạng. Các thuộc tính này cần loại kiểm thử và giám sát phù hợp.

### 2.6. Các dịch vụ được triển khai ở những phiên bản không tương thích

Trong hệ thống nhiều dịch vụ, consumer và provider thường được build, release và triển khai độc lập. Một thay đổi có thể an toàn với phiên bản consumer mới nhưng phá vỡ consumer cũ vẫn đang chạy.

Ví dụ, provider xóa field name ngay sau khi đổi sang displayName. Consumer mới đã được cập nhật, nhưng một worker cũ vẫn đọc name. Test trên nhánh mới có thể thành công, trong khi môi trường production còn chạy cả hai phiên bản.

Một số thay đổi thường có nguy cơ phá vỡ tương thích:

- Xóa hoặc đổi tên field mà consumer đang dùng.
- Đổi kiểu dữ liệu hoặc định dạng của field.
- Thêm field bắt buộc vào request mà consumer cũ chưa gửi.
- Thay đổi path, method, status code hoặc quy tắc xác thực.
- Thu hẹp tập giá trị được chấp nhận hoặc thay đổi ý nghĩa của giá trị hiện tại.

Thêm một field response tùy chọn thường ít rủi ro hơn, nhưng vẫn có thể gây lỗi nếu consumer deserialize nghiêm ngặt hoặc từ chối enum chưa biết. Vì vậy, không nên đánh giá tương thích chỉ dựa trên việc thay đổi có vẻ là “thêm” hay “xóa”; cần xem cách consumer thực tế sử dụng API.

## 3. Contract testing kiểm tra điều gì?

Contract testing xác minh một thỏa thuận giao tiếp giữa hai thành phần. Với HTTP, hợp đồng thường mô tả một tương tác gồm:

1. Bối cảnh hoặc trạng thái dữ liệu cần có trước khi gọi.
2. Request mà consumer gửi: method, path, query, header và body.
3. Response mà consumer cần: status, header và các phần body được sử dụng.
4. Quy tắc đối sánh cho giá trị cố định, kiểu dữ liệu hoặc mẫu dữ liệu.

Với message-based service, hợp đồng có thể mô tả cấu trúc message, metadata, key, header và cách provider phát hoặc consumer xử lý message.

Mục tiêu là kiểm tra cả hai phía của thỏa thuận: consumer thực sự gửi request phù hợp với kỳ vọng của nó, và provider thực sự đáp ứng những tương tác đã công bố. Việc này có thể thực hiện mà không cần khởi chạy toàn bộ hệ thống cùng lúc.

### 3.1. Consumer-driven contract với Pact

Trong mô hình consumer-driven contract, consumer xác định những tương tác mà nó cần từ provider. Cách làm này hữu ích khi một provider phục vụ nhiều consumer, mỗi consumer chỉ dùng một phần API.

Luồng cơ bản:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Pact test server
    participant B as Pact Broker
    participant V as Provider
    C->>P: Gửi request qua client thật
    P-->>C: Trả response theo kỳ vọng
    P->>B: Consumer publish pact
    V->>B: Lấy các pact cần xác minh
    V->>V: Chạy provider verification
    V->>B: Publish kết quả verification
    B-->>V: Kết quả tương thích theo phiên bản
```

Ở phía consumer, test chạy client HTTP thật của ứng dụng trước một mock server do Pact quản lý. Mock server chỉ trả lời các tương tác đã khai báo. Nếu client đổi method, path, header hoặc body, test có thể thất bại. Pact ghi lại các tương tác đó thành một file hợp đồng.

Ví dụ rút gọn với Pact JVM:

```java
@Pact(consumer = "order-service", provider = "catalog-service")
public RequestResponsePact productExists(PactDslWithProvider builder) {
    return builder
        .given("product KB-42 exists")
        .uponReceiving("a request for product KB-42")
        .path("/api/products/KB-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringType("sku", "KB-42")
            .stringType("name", "Mechanical keyboard")
            .decimalType("price", 129000.0)
            .stringValue("currency", "VND"))
        .toPact();
}
```

Đây là phần khai báo một tương tác minh họa; test thực tế còn cần cấu hình Pact JUnit extension và gọi client của ứng dụng với URL mock server. Các matcher như stringType và decimalType cho phép xác minh kiểu dữ liệu cùng giá trị mẫu thay vì buộc mọi giá trị động phải giống hệt fixture.

Ở phía provider, provider verification lấy các tương tác từ file pact hoặc Pact Broker rồi phát lại request lên ứng dụng provider đang chạy trong môi trường test. Trước mỗi tương tác, test thiết lập provider state tương ứng, ví dụ tạo sản phẩm KB-42 trong dữ liệu kiểm thử. Provider phải trả response đáp ứng hợp đồng. Nếu endpoint bị đổi, field bị xóa hoặc status không còn đúng, verification sẽ báo lỗi.

Provider state là điều kiện chuẩn bị cho một tương tác, không phải một phần dữ liệu mà consumer gửi lên. Mỗi state cần được tạo một cách xác định và cô lập để kết quả không phụ thuộc thứ tự chạy test hay dữ liệu còn sót lại từ lần trước.

### 3.2. Pact Broker quản lý hợp đồng theo phiên bản

Pact Broker là nơi lưu trữ các pact đã publish và kết quả provider verification. Nó giúp nhóm biết phiên bản consumer nào đã công bố hợp đồng nào, phiên bản provider nào đã xác minh được các hợp đồng đó và một tổ hợp phiên bản có đủ điều kiện triển khai hay chưa.

Một pipeline thường thực hiện các bước:

1. Consumer chạy contract test và publish pact kèm phiên bản build hoặc commit.
2. Provider pipeline lấy các pact liên quan đến những consumer đang được sử dụng.
3. Provider chạy verification và publish kết quả gắn với phiên bản provider.
4. Trước khi deploy, pipeline dùng thông tin phiên bản và môi trường đã ghi nhận để kiểm tra khả năng tương thích, thường qua lệnh can-i-deploy.
5. Sau khi deploy, pipeline ghi nhận phiên bản đã triển khai vào môi trường tương ứng.

Chỉ publish pact là chưa đủ. Nếu provider không chạy verification, Broker không có bằng chứng rằng provider thực hiện đúng hợp đồng. Tương tự, chỉ có kết quả verification cũng chưa đủ để đánh giá một tổ hợp release nếu pipeline không quản lý chính xác phiên bản và deployment record.

### 3.3. Provider-driven contract và stub với Spring Cloud Contract

Spring Cloud Contract thường được sử dụng theo hướng provider định nghĩa hợp đồng trong repository của provider. Từ định nghĩa đó, công cụ có thể sinh test để xác minh provider và sinh stub để consumer kiểm thử độc lập.

Ví dụ hợp đồng Groovy rút gọn:

```groovy
Contract.make {
    description "Catalog returns a product by SKU"

    request {
        method GET()
        urlPath("/api/products/KB-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "KB-42",
            name: "Mechanical keyboard",
            price: 129000.00,
            currency: "VND"
        )
    }
}
```

Khi build provider, Spring Cloud Contract plugin có thể tạo test xác minh endpoint thực tế đáp ứng định nghĩa này. Stub được sinh từ hợp đồng có thể được publish như artifact để consumer lấy về qua Stub Runner hoặc cơ chế tương ứng trong dự án.

Điểm quan trọng là consumer đang kiểm thử với stub được tạo từ hợp đồng dùng chung, thay vì mỗi nhóm tự viết một mock không có liên hệ với provider. Khi provider thay đổi hành vi mà không cập nhật hợp đồng phù hợp, test sinh ra ở provider sẽ phát hiện sai lệch.

Pact và Spring Cloud Contract giải quyết bài toán tương thích ở ranh giới dịch vụ, nhưng tổ chức quy trình khác nhau. Pact thường bắt đầu từ nhu cầu của consumer và dùng Broker để quản lý hợp đồng cùng kết quả xác minh. Spring Cloud Contract thường bắt đầu từ hợp đồng do provider quản lý, sau đó sinh provider test và consumer stub. Việc chọn công cụ phụ thuộc vào cách nhóm phân quyền sở hữu API, quy trình release và hệ sinh thái hiện có.

## 4. Contract testing nằm ở đâu trong chiến lược kiểm thử?

Contract testing bổ sung một lớp bằng chứng giữa kiểm thử thành phần và kiểm thử tích hợp. Mỗi lớp vẫn có vai trò riêng:

| Lớp kiểm thử | Câu hỏi chính | Ví dụ |
|---|---|---|
| Unit test | Logic nội bộ có đúng không? | Tính tổng tiền đơn hàng |
| Component/provider test | Dịch vụ có thực hiện đúng hành vi nội bộ và endpoint của nó không? | Controller trả response theo quy tắc |
| Contract test | Consumer và provider có thống nhất về tương tác cần dùng không? | order-service gọi catalog-service và đọc được response |
| Integration test | Các thành phần có hoạt động cùng nhau trong môi trường gần thực tế không? | Đơn hàng gọi catalog, inventory và payment |
| End-to-end test | Luồng nghiệp vụ xuyên hệ thống có hoàn tất không? | Khách đặt hàng và nhận xác nhận |

Contract test thường chạy nhanh và ít phụ thuộc môi trường hơn E2E vì không cần dựng toàn bộ hệ thống. Nó có thể phát hiện sai lệch API sớm trong pipeline của từng dịch vụ. Tuy nhiên, nó không xác minh toàn bộ quy trình nghiệp vụ, tính sẵn sàng của hạ tầng hoặc hiệu năng dưới tải.

Ví dụ, contract test có thể chứng minh order-service nhận được response sản phẩm với sku, name và price theo kỳ vọng. Nó không chứng minh rằng hệ thống inventory đã giữ hàng thành công trước khi payment được capture. Luồng đó vẫn cần integration hoặc E2E test.

## 5. Thiết kế hợp đồng để kiểm thử có giá trị

Một hợp đồng tốt phản ánh cách consumer thật sự sử dụng provider. Nếu hợp đồng quá rộng hoặc quá chặt, nó có thể tạo ra nhiều nhiễu mà vẫn bỏ sót lỗi quan trọng.

### Chỉ mô tả những gì consumer phụ thuộc

Nếu consumer chỉ đọc sku, name và price, không nhất thiết phải khóa mọi field nội bộ trong response. Ràng buộc các field không được dùng khiến thay đổi không ảnh hưởng consumer cũng làm test thất bại, tăng chi phí phối hợp giữa nhóm.

Ngược lại, field mà consumer dùng để tính tiền, phân quyền hoặc chuyển trạng thái cần được kiểm tra rõ ràng. Đừng bỏ qua field quan trọng chỉ vì response tổng thể vẫn có vẻ đúng.

### Dùng matcher cho dữ liệu động

ID, timestamp, UUID hoặc giá trị được tạo theo từng lần chạy thường không nên so sánh bằng một giá trị fixture cố định. Hãy dùng matcher để xác minh kiểu, định dạng hoặc pattern phù hợp. Chỉ khóa giá trị chính xác khi giá trị đó là một phần thực sự của thỏa thuận, chẳng hạn mã tiền tệ VND hoặc một status cố định.

### Bao phủ các tương tác có ý nghĩa

Ngoài luồng thành công, hãy thêm các trường hợp mà consumer có cách xử lý riêng:

- Không tìm thấy tài nguyên.
- Request thiếu field hoặc có dữ liệu không hợp lệ.
- Không được xác thực hoặc không có quyền.
- Conflict hoặc trạng thái nghiệp vụ không cho phép thao tác.
- Response rỗng, danh sách rỗng hoặc field tùy chọn bị thiếu, nếu consumer cần xử lý chúng.

Không cần tạo một hợp đồng cho mọi tổ hợp dữ liệu. Hãy ưu tiên các nhánh giao tiếp mà consumer thực sự phụ thuộc.

### Chuẩn bị provider state độc lập và lặp lại được

Mỗi tương tác cần dữ liệu đầu vào xác định. Test phải tự chuẩn bị state và dọn dẹp hoặc cô lập dữ liệu để có thể chạy riêng, chạy song song và chạy lại. Tránh dựa vào thứ tự test hoặc dữ liệu tồn tại từ máy của một lập trình viên.

### Quản lý phiên bản và kiểm tra trước khi triển khai

Gắn pact và kết quả verification với phiên bản build hoặc commit cụ thể. Pipeline cần xác minh những consumer/provider version đang được dùng trong môi trường đích. Khi triển khai xong, ghi nhận phiên bản thực tế để quyết định tương thích ở lần release kế tiếp có dữ liệu đáng tin cậy.

### Giữ stub đồng bộ với hợp đồng

Stub chỉ hữu ích khi được sinh từ cùng hợp đồng mà provider xác minh. Nếu consumer dùng một stub tự tạo hoặc stub cũ không được cập nhật, test có thể xanh nhưng lại tái tạo chính vấn đề mock không phản ánh provider thật.

## 6. Những hiểu nhầm thường gặp

**“Có stub là đã chứng minh provider hoạt động đúng.”** Stub giúp consumer phát triển và kiểm thử độc lập. Nó chỉ phản ánh định nghĩa hợp đồng. Provider vẫn phải chạy verification trên implementation thật.

**“Provider test thành công nghĩa là mọi consumer đều tương thích.”** Provider test chỉ có ý nghĩa đối với những hợp đồng đã được đưa vào xác minh. Một consumer chưa publish pact hoặc một phiên bản cũ chưa được kiểm tra vẫn có thể gặp lỗi.

**“Thêm field luôn tương thích ngược.”** Điều này phụ thuộc consumer có chấp nhận field không biết hay không, field có làm thay đổi ý nghĩa response hay không và serializer được cấu hình thế nào. Enum mới hoặc field bắt buộc mới trong request có thể gây lỗi dù thay đổi trông có vẻ nhỏ.

**“Contract test thay thế integration test.”** Contract test xác minh thỏa thuận ở ranh giới. Nó không chứng minh các dịch vụ kết hợp đúng trong một luồng nghiệp vụ xuyên suốt, cũng không kiểm tra đầy đủ hạ tầng và đặc tính phân tán.

**“Chỉ cần publish hợp đồng lên Broker.”** Hợp đồng chỉ trở thành bằng chứng tương thích khi provider đã xác minh và pipeline đánh giá đúng tổ hợp phiên bản trước khi triển khai.

## 7. Giới hạn cần hiểu khi áp dụng

Contract testing tập trung vào những tương tác đã mô tả. Nếu consumer không có test cho một field hoặc một nhánh xử lý, hợp đồng sẽ không tự phát hiện rằng consumer đang phụ thuộc vào phần đó. Nếu provider verification không chạy đúng implementation hoặc dùng provider state không đại diện, kết quả cũng không đáng tin cậy.

Các lỗi về timeout, thông lượng, deadlock, quyền truy cập hạ tầng, cấu hình TLS, retry, thứ tự message hoặc eventual consistency chỉ được phát hiện nếu chúng được mô hình hóa thành điều kiện kiểm thử phù hợp; phần lớn cần thêm integration test, resilience test, performance test và kiểm thử vận hành.

Với giao tiếp bất đồng bộ, hợp đồng cần mô tả đúng chiều phát/nhận message, payload, metadata và quy tắc xử lý. Kiểm tra riêng JSON body mà bỏ qua message key, header, schema version hoặc cách xử lý message lặp có thể vẫn để lọt lỗi tích hợp.

Do đó, contract testing có giá trị nhất khi được dùng như một lớp kiểm tra tương thích liên tục: consumer mô tả nhu cầu thật, provider xác minh implementation, và CI/CD dùng kết quả gắn với phiên bản để ngăn tổ hợp không tương thích đi vào môi trường.

## 8. Tự kiểm tra trước khi kết luận hai dịch vụ tương thích

Khi một bộ test riêng lẻ thành công nhưng tích hợp thất bại, hãy lần lượt đặt các câu hỏi sau:

1. Consumer đang gọi đúng method, path, query và header mà provider hỗ trợ không?
2. Consumer có dùng mock tự viết không? Mock đó có được đối chiếu với hợp đồng của provider không?
3. Field, kiểu dữ liệu, giá trị null, enum, định dạng ngày giờ và ý nghĩa nghiệp vụ có khớp nhau không?
4. Các status code và error response mà consumer xử lý có được xác minh không?
5. Provider verification đã chạy trên implementation thật với provider state xác định chưa?
6. Pact hoặc stub đang dùng có đúng phiên bản consumer/provider và đúng môi trường triển khai không?
7. Có vấn đề về timeout, retry, message ordering, dữ liệu hoặc cấu hình hạ tầng mà contract test không bao phủ không?

Nếu chưa có bằng chứng cho các câu hỏi ở ranh giới giao tiếp, hai bộ test riêng lẻ chưa đủ để kết luận các dịch vụ tương thích. Contract testing bổ sung bằng chứng đó bằng cách kiểm tra tương tác mà consumer cần và xác minh provider thực hiện đúng thỏa thuận trước khi các phiên bản được triển khai cùng nhau.

