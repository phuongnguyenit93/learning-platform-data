# Phân biệt hợp đồng, tài liệu API và lược đồ dữ liệu

Trong một hệ thống Java/Spring có nhiều dịch vụ giao tiếp với nhau, một thay đổi nhỏ ở phía cung cấp (provider) có thể làm hỏng một ứng dụng đang sử dụng dịch vụ đó (consumer). Ví dụ, consumer gọi `GET /customers/42` và đọc trường `displayName`; nếu provider đổi tên trường thành `name`, consumer có thể lỗi dù endpoint vẫn trả về HTTP 200. Kiểm thử hợp đồng (contract testing) giúp phát hiện loại không tương thích này trước khi các phiên bản được triển khai cùng nhau.

Khi xây dựng kiểm thử hợp đồng, ba khái niệm thường xuất hiện cạnh nhau là **hợp đồng (contract)**, **tài liệu API (API documentation)** và **lược đồ dữ liệu (data schema)**. Chúng có liên quan và đôi khi được lưu trong cùng một tệp, nhưng trả lời những câu hỏi khác nhau. Hiểu rõ ranh giới giữa chúng giúp nhóm chọn đúng công cụ, viết kiểm thử vừa đủ và tránh nhầm việc có tài liệu tốt với việc hai dịch vụ thực sự tương thích.

Trong phạm vi bài học này, “hợp đồng” chủ yếu nói đến thỏa thuận có thể kiểm chứng về một tương tác giữa consumer và provider, như cách Pact và Spring Cloud Contract hỗ trợ. Theo nghĩa rộng, một đặc tả OpenAPI cũng có thể được xem là hợp đồng API. Tuy nhiên, một đặc tả mô tả API và một bộ kiểm thử xác minh tương tác giữa hai ứng dụng không tự động thay thế cho nhau.

## 1. Hợp đồng trong kiểm thử hợp đồng là gì?

Hợp đồng là tập hợp những điều kiện mà hai phía đồng ý tại ranh giới tích hợp. Nó mô tả điều consumer gửi, điều consumer mong provider trả về và những điều kiện cần có để tương tác đó xảy ra. Hợp đồng tập trung vào **hành vi quan sát được giữa hai phía**, không mô tả cách provider triển khai bên trong.

Với một API HTTP, một tương tác trong hợp đồng có thể xác định:

- Phương thức và đường dẫn, ví dụ `GET /customers/42`.
- Query parameter, header hoặc nội dung request mà consumer gửi.
- HTTP status, header và nội dung response mà consumer cần.
- Những kiểu dữ liệu, giá trị hoặc quy tắc so khớp cần được đáp ứng.
- Trạng thái nghiệp vụ cần thiết ở provider, ví dụ “khách hàng 42 tồn tại”.

Không phải mọi chi tiết của API đều cần xuất hiện trong một hợp đồng consumer-driven. Hợp đồng nên phản ánh những gì consumer thực sự phụ thuộc vào. Nếu consumer chỉ đọc `id` và `displayName`, việc buộc hợp đồng kiểm tra mọi trường nội bộ khác có thể khiến kiểm thử dễ vỡ khi provider bổ sung hoặc thay đổi phần không liên quan.

### Hợp đồng consumer-driven với Pact

Với **Pact**, consumer mô tả một tương tác cụ thể bằng kiểm thử phía consumer. Kiểm thử chạy với mock provider do Pact tạo ra và xác nhận rằng mã consumer gửi request, đọc response theo cách đã khai báo. Kết quả tương tác được ghi thành một tệp hợp đồng Pact.

Provider sau đó chạy kiểm thử xác minh (provider verification) với hợp đồng đã xuất bản. Trong quá trình xác minh, Pact gửi request tương ứng đến provider thật trong môi trường kiểm thử và so sánh response thực tế với các kỳ vọng trong hợp đồng. Provider có thể chuẩn bị dữ liệu theo từng trạng thái (provider state) trước khi tương tác được chạy.

Ví dụ rút gọn về tương tác mà một consumer cần:

```java
@Pact(consumer = "customer-portal", provider = "customer-service")
RequestResponsePact customerExists(PactDslWithProvider builder) {
    return builder
        .given("customer 42 exists")
        .uponReceiving("a request for customer 42")
        .path("/customers/42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringType("id", "42")
            .stringType("displayName", "An Nguyen"))
        .toPact();
}
```

Đoạn mã minh họa một tương tác, không phải toàn bộ lớp kiểm thử JUnit. `given("customer 42 exists")` đặt tên trạng thái dữ liệu mà provider phải chuẩn bị. `stringType` thể hiện consumer cần các trường có kiểu chuỗi; giá trị mẫu giúp minh họa response nhưng matcher cho phép provider trả một chuỗi khác phù hợp. Khi cần khớp chính xác, kiểm thử có thể dùng matcher hoặc giá trị cụ thể tương ứng với yêu cầu.

Ở phía provider, một state handler có thể tạo khách hàng 42 trong cơ sở dữ liệu kiểm thử trước khi Pact gửi request. Sau khi tương tác kết thúc, dữ liệu cần được dọn dẹp hoặc hoàn nguyên. Việc chuẩn bị trạng thái có thể dùng repository hoặc fixture của ứng dụng, nhưng hợp đồng vẫn chỉ mô tả điều kiện nghiệp vụ có thể quan sát được; nó không nên phụ thuộc vào tên bảng hay cấu trúc lớp nội bộ của provider.

### Hợp đồng với Spring Cloud Contract

**Spring Cloud Contract (SCC)** cho phép nhóm mô tả các tương tác bằng DSL hoặc YAML. Từ hợp đồng, công cụ có thể sinh kiểm thử xác minh phía provider và tạo stub để consumer sử dụng khi kiểm thử. Tùy cách tổ chức dự án, hợp đồng thường được quản lý cùng mã nguồn provider theo hướng provider-first; nhóm cũng có thể phối hợp để đưa nhu cầu của consumer vào đặc tả.

Ví dụ DSL Groovy rút gọn cho cùng endpoint:

```groovy
Contract.make {
    request {
        method GET()
        urlPath('/customers/42')
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: $(consumer(regex('[0-9]+')), producer('42')),
            displayName: $(consumer(anyNonEmptyString()), producer('An Nguyen'))
        )
    }
}
```

Đây là ví dụ minh họa các ý chính của DSL; cú pháp chi tiết và cách đặt phía `consumer`/`producer` cần nhất quán với phiên bản Spring Cloud Contract và loại hợp đồng mà dự án đang dùng. Từ đặc tả, SCC có thể sinh mã kiểm thử provider để kiểm tra endpoint thực tế và sinh stub mô phỏng response cho consumer. Stub giúp consumer phát triển và kiểm thử độc lập với lịch triển khai của provider, còn kiểm thử được sinh ở provider mới là bước xác minh provider đáp ứng hợp đồng.

### Hợp đồng không phải bản mô tả toàn bộ hệ thống

Một hợp đồng có thể chỉ chứa một hoặc vài tương tác mà consumer cần. Một provider có thể phục vụ nhiều consumer, mỗi consumer phụ thuộc vào một tập tương tác khác nhau. Vì vậy, không nên mặc định một tệp hợp đồng phải liệt kê toàn bộ endpoint, mọi trường dữ liệu hoặc toàn bộ quy tắc nghiệp vụ của dịch vụ.

Với hệ thống dùng sự kiện hoặc message broker, hợp đồng cũng có thể mô tả tên topic, key, header, định dạng message và điều consumer cần xử lý. Nguyên tắc vẫn giống nhau: ghi lại kỳ vọng tại ranh giới giao tiếp và xác minh hai phía tương thích ở ranh giới đó.

## 2. Tài liệu API dùng để làm gì?

Tài liệu API giải thích một API có những khả năng nào và cách sử dụng chúng. Người đọc thường là lập trình viên tích hợp, người xây dựng client, người vận hành hoặc thành viên mới của nhóm. Tài liệu tốt giúp người đọc trả lời những câu hỏi như:

- Dịch vụ cung cấp endpoint hoặc operation nào?
- Mỗi operation nhận path parameter, query parameter, header và body nào?
- Cần xác thực, phân quyền hoặc gửi token ra sao?
- Có những response và mã lỗi nào?
- Request, response có ví dụ và cấu trúc dữ liệu gì?
- Có giới hạn, quy ước hoặc lưu ý sử dụng nào?

Với API HTTP, **OpenAPI** là định dạng phổ biến để mô tả các operation, parameter, security scheme, response và schema. Tệp OpenAPI có thể được dùng để dựng trang tài liệu, sinh client, tạo mock server hoặc làm đầu vào cho công cụ kiểm tra đặc tả.

Ví dụ một phần OpenAPI cho endpoint khách hàng:

```yaml
paths:
  /customers/{customerId}:
    get:
      summary: Lấy thông tin khách hàng
      parameters:
        - name: customerId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Tìm thấy khách hàng
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/CustomerSummary'
        '404':
          description: Không tìm thấy khách hàng
```

Tài liệu này cho người tích hợp biết endpoint nhận mã khách hàng trên URL, có thể trả về 200 hoặc 404, và response thành công dùng schema `CustomerSummary`. Nó cung cấp bức tranh API ở mức operation. Tuy vậy, chỉ sự tồn tại của tệp OpenAPI không chứng minh rằng phiên bản provider đang chạy thật sự trả đúng response, cũng không chứng minh consumer cụ thể xử lý response đó đúng cách.

Có thể bổ sung kiểm tra để so sánh triển khai với OpenAPI, hoặc dùng công cụ tạo kiểm thử từ đặc tả. Khi đó, tài liệu trở thành đầu vào cho một quy trình kiểm chứng. Bản thân tài liệu tĩnh vẫn chỉ là mô tả cho đến khi có bước kiểm tra được thực thi và kết quả được đánh giá.

## 3. Lược đồ dữ liệu mô tả điều gì?

Lược đồ dữ liệu mô tả **cấu trúc và ràng buộc của một giá trị dữ liệu**. Nó tập trung vào hình dạng của payload hoặc message: trường nào có mặt, kiểu dữ liệu gì, trường nào bắt buộc, giá trị có thể thuộc tập nào và dữ liệu lồng nhau ra sao.

Một số định dạng thường gặp:

- JSON Schema cho dữ liệu JSON.
- Avro hoặc Protobuf cho message và dữ liệu tuần tự hóa.
- XML Schema (XSD) cho dữ liệu XML.

Ví dụ JSON Schema cho phần response mà consumer sử dụng:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["id", "displayName"],
  "properties": {
    "id": {
      "type": "string",
      "pattern": "^[0-9]+$"
    },
    "displayName": {
      "type": "string",
      "minLength": 1
    }
  },
  "additionalProperties": true
}
```

Schema này cho biết dữ liệu phải là object, có `id` và `displayName`, cả hai là chuỗi; `id` chỉ chứa chữ số và `displayName` không được rỗng. `additionalProperties: true` cho phép object có thêm trường khác. Quy tắc này hữu ích khi muốn xác nhận payload có hình dạng hợp lệ.

Tuy nhiên, schema trên không nói request phải dùng `GET`, endpoint nằm ở đâu, cần token gì, response phải có status 200 hay 404, hoặc dữ liệu khách hàng phải tồn tại trước khi gọi. Một schema có thể được tái sử dụng trong nhiều endpoint và nhiều message, trong khi hợp đồng tương tác còn cần ngữ cảnh request/response và trạng thái nghiệp vụ.

Schema cũng không tự diễn đạt mọi quy tắc nghiệp vụ. Ví dụ `displayName` là chuỗi không rỗng chưa đảm bảo tên đó được lấy từ đúng khách hàng, người gọi có quyền xem khách hàng, hay trạng thái tài khoản cho phép truy cập. Những điều kiện này cần được kiểm tra ở tầng phù hợp bằng logic ứng dụng hoặc kiểm thử tương tác.

## 4. So sánh ba khái niệm

| Góc nhìn | Hợp đồng kiểm thử (Pact/SCC) | Tài liệu API (ví dụ OpenAPI) | Lược đồ dữ liệu (ví dụ JSON Schema) |
|---|---|---|---|
| Câu hỏi chính | Hai ứng dụng có tương tác tương thích theo kỳ vọng đã thống nhất không? | API có những operation nào và sử dụng ra sao? | Một payload có cấu trúc và giá trị hợp lệ không? |
| Phạm vi | Một tương tác hoặc tập tương tác tại ranh giới consumer-provider | Bề mặt API, operation, bảo mật, request, response và mô tả sử dụng | Cấu trúc của một đối tượng, message hoặc payload |
| Góc nhìn | Kỳ vọng của consumer và khả năng đáp ứng của provider | Người đọc hoặc người tích hợp API | Hệ thống tạo, nhận hoặc kiểm tra dữ liệu |
| Nội dung thường có | Request, response, matcher, provider state, quy tắc tương tác | Path, method, parameter, security, status, ví dụ, schema | Field, type, required, enum, pattern, giới hạn và cấu trúc lồng nhau |
| Cách kiểm chứng | Consumer test và provider verification; có thể chạy trong CI | Công cụ lint, kiểm tra conformance hoặc test được sinh từ đặc tả | Validator kiểm tra dữ liệu có tuân thủ schema |
| Điều nó không tự chứng minh | Không chứng minh mọi hành vi nội bộ hay mọi luồng nghiệp vụ chưa được mô tả | Không tự chứng minh phiên bản đang chạy đáp ứng tài liệu | Không chứng minh endpoint, quyền truy cập hoặc toàn bộ hành vi tương tác |

Ba loại hiện vật có thể tham chiếu lẫn nhau. OpenAPI có thể nhúng hoặc tham chiếu schema; hợp đồng Pact có thể chứa body JSON với các matcher tương tự ràng buộc kiểu dữ liệu; hợp đồng SCC cũng có thể định nghĩa body và header. Việc cùng mô tả một trường dữ liệu không làm cho ba loại hiện vật trở thành một.

## 5. Đặt cả ba vào cùng một ví dụ

Giả sử `customer-portal` gọi `customer-service` để hiển thị thông tin khách hàng. Màn hình chỉ cần mã và tên hiển thị. Ta có thể nhìn cùng một endpoint qua ba góc độ.

**Tài liệu API** mô tả `GET /customers/{customerId}`, parameter `customerId`, cơ chế xác thực, các response 200/404 và schema response. Mục tiêu là giúp lập trình viên hiểu cách gọi dịch vụ và những trường hợp API công bố.

**Lược đồ dữ liệu** mô tả response thành object với `id` và `displayName` là chuỗi, cùng các ràng buộc như `id` chỉ có chữ số. Mục tiêu là xác nhận payload có cấu trúc phù hợp.

**Hợp đồng consumer-provider** ghi nhận rằng `customer-portal` gửi `GET /customers/42` và cần nhận response 200 với `Content-Type: application/json`, trong đó có `id` và `displayName` đúng kiểu. Hợp đồng có thể khai báo trạng thái provider “customer 42 exists” để provider verification chuẩn bị dữ liệu tương ứng. Mục tiêu là xác nhận phiên bản provider đáp ứng tương tác mà portal đang sử dụng.

Giả sử provider thay đổi response:

```json
{
  "id": 42,
  "name": "An Nguyen"
}
```

Có thể phân tích thay đổi theo từng góc độ:

1. Schema cũ không chấp nhận `id` là số nếu nó yêu cầu chuỗi; trường bắt buộc `displayName` cũng đã biến mất. Kiểm tra schema sẽ phát hiện sai cấu trúc.
2. OpenAPI cũ không còn mô tả đúng response thực tế nếu provider chưa cập nhật tài liệu. So sánh triển khai với đặc tả có thể phát hiện sai lệch.
3. Hợp đồng của `customer-portal` sẽ thất bại khi provider verification không tìm thấy trường `displayName` hoặc nhận `id` không đúng kiểu matcher. Đây là bằng chứng trực tiếp rằng thay đổi có thể phá vỡ consumer hiện tại.

Ba kiểm tra chỉ ra các khía cạnh khác nhau của cùng một thay đổi. Schema phát hiện vấn đề hình dạng dữ liệu; tài liệu API cho biết đặc tả công bố đã lệch; contract test chứng minh tương tác mà consumer đang phụ thuộc không còn được provider đáp ứng.

## 6. Chúng phối hợp thế nào trong quy trình contract testing?

Trong một dự án Java/Spring, nhóm có thể tổ chức quy trình như sau:

### Với Pact và Pact Broker

1. **Consumer mô tả nhu cầu.** Nhóm consumer viết Pact test cho các tương tác thực sự được ứng dụng sử dụng. Test chạy với mock provider để kiểm tra mã consumer và tạo hợp đồng.
2. **Xuất bản hợp đồng có định danh phiên bản.** Consumer publish hợp đồng lên Pact Broker, gắn với phiên bản ứng dụng hoặc commit tương ứng. Không nên chỉ dựa vào nhãn `latest`, vì nhãn đó không xác định rõ phiên bản mã nào đã tạo ra hợp đồng.
3. **Provider xác minh hợp đồng.** Pipeline provider lấy các hợp đồng liên quan từ Broker, thiết lập provider state, chạy verification và publish kết quả xác minh gắn với phiên bản provider.
4. **Kiểm tra khả năng triển khai.** Trước khi triển khai, pipeline có thể dùng thông tin phiên bản và kết quả verification trong Broker (chẳng hạn quy trình `can-i-deploy`) để xác nhận cặp phiên bản consumer-provider dự kiến đã tương thích theo dữ liệu kiểm chứng.

Pact Broker vì vậy không chỉ là nơi lưu tệp JSON. Nó liên kết hợp đồng, phiên bản ứng dụng, môi trường và kết quả xác minh để nhóm biết tổ hợp phiên bản nào đã được kiểm tra. Việc publish đúng version và ghi nhận kết quả verification là điều kiện quan trọng để quyết định triển khai có ý nghĩa.

### Với Spring Cloud Contract

1. **Định nghĩa tương tác.** Nhóm đặt hợp đồng SCC trong repository theo quy ước của dự án, mô tả request, response, header và body cần thiết.
2. **Xác minh provider.** SCC sinh các test phía provider từ hợp đồng. Khi chạy, các test gọi ứng dụng Spring thật trong môi trường kiểm thử và kiểm tra response.
3. **Sinh và phân phối stub.** SCC có thể đóng gói stub từ hợp đồng để consumer lấy qua Stub Runner hoặc cơ chế phân phối mà dự án cấu hình. Consumer dùng stub để kiểm thử độc lập với provider đang chạy.
4. **Tích hợp CI.** Pipeline build provider chạy test được sinh; pipeline consumer lấy đúng phiên bản stub; thay đổi hợp đồng và stub được phát hành theo quy trình versioning của dự án.

Stub là mô phỏng có căn cứ từ hợp đồng. Nó giúp consumer kiểm tra cách gửi request và xử lý response trong điều kiện ổn định, nhưng việc consumer test qua stub không chứng minh provider triển khai đúng. Cần chạy provider verification để kiểm tra ứng dụng provider thật.

OpenAPI và schema vẫn có vai trò riêng trong cả hai quy trình: chúng hỗ trợ khám phá API, thống nhất mô hình dữ liệu và kiểm tra cấu trúc. Nếu dự án dùng OpenAPI làm nguồn đặc tả chính, nhóm có thể tạo hoặc đối chiếu một phần hợp đồng kiểm thử từ đó; dù vậy vẫn cần xác định rõ tương tác nào được xác minh và phiên bản ứng dụng nào đã vượt qua kiểm tra.

## 7. Quản lý thay đổi và nhận diện thay đổi phá vỡ

Không phải mọi thay đổi đều có cùng mức độ ảnh hưởng. Hãy đánh giá thay đổi từ góc nhìn consumer đang sử dụng hợp đồng, đồng thời xem xét cách matcher, schema và client xử lý dữ liệu.

| Thay đổi ở provider | Khả năng ảnh hưởng | Cách kiểm tra nên xem xét |
|---|---|---|
| Xóa trường mà consumer yêu cầu | Thường là breaking change | Provider verification của Pact/SCC; schema validation |
| Đổi kiểu trường từ string sang number | Breaking nếu consumer hoặc schema yêu cầu kiểu cũ | Contract matcher và schema |
| Đổi tên endpoint hoặc HTTP method | Breaking với consumer gọi endpoint cũ | Contract test và đối chiếu OpenAPI |
| Đổi status thành công hoặc định dạng content type | Có thể phá vỡ logic xử lý response | Contract test; kiểm tra tài liệu API |
| Thêm trường response tùy chọn | Thường tương thích nếu consumer bỏ qua trường lạ và hợp đồng không cấm trường bổ sung | Xem matcher, parser và chính sách schema thực tế |
| Thêm một endpoint mới | Thường không ảnh hưởng consumer hiện tại | Cập nhật tài liệu và bổ sung hợp đồng khi có consumer sử dụng |
| Thay đổi quy tắc xác thực hoặc quyền truy cập | Có thể làm consumer không còn gọi được API | Contract cho header/xác thực nếu phù hợp và kiểm thử bảo mật riêng |

Một thay đổi được xem là tương thích hay không còn phụ thuộc vào hành vi client. Ví dụ, thêm trường JSON thường an toàn với consumer bỏ qua trường chưa biết; nhưng có thể gây lỗi cho client cấu hình parser nghiêm ngặt. Vì vậy, không nên kết luận chỉ dựa trên việc schema cho phép hay từ chối trường bổ sung. Cần hiểu cách consumer phân tích payload và những gì hợp đồng thực sự kiểm tra.

Versioning cũng cần gắn với mã nguồn. Khi consumer publish hợp đồng mới, phải biết hợp đồng đó được tạo từ phiên bản nào. Khi provider publish kết quả verification, phải biết kết quả thuộc phiên bản provider nào. Nếu dùng tag môi trường, branch hoặc release, nhóm cần duy trì quy ước nhất quán và không ghi đè thông tin phiên bản theo cách làm mất khả năng truy vết.

## 8. Cô lập dữ liệu khi xác minh hợp đồng

Provider state là một phần quan trọng của kiểm thử hợp đồng. Một tương tác như “customer 42 exists” cần được kiểm tra với dữ liệu xác định. Nếu test phụ thuộc vào cơ sở dữ liệu dùng chung, dữ liệu do test khác tạo ra hoặc thứ tự chạy, kết quả có thể lúc thành công lúc thất bại.

Để test ổn định:

- Tạo trạng thái cần thiết trước mỗi interaction bằng fixture, repository hoặc API hỗ trợ riêng cho môi trường kiểm thử.
- Dùng dữ liệu định danh rõ ràng và không phụ thuộc vào dữ liệu đang có ở môi trường phát triển.
- Dọn dẹp hoặc hoàn nguyên dữ liệu sau interaction; tránh để test trước làm thay đổi kết quả test sau.
- Cô lập tài nguyên dùng chung khi chạy song song, chẳng hạn dùng database/schema riêng hoặc định danh dữ liệu duy nhất cho từng lần chạy.
- Giữ state handler ở mức chuẩn bị trạng thái nghiệp vụ. Không biến hợp đồng thành mô tả chi tiết cách provider lưu dữ liệu nội bộ.

Đối với Spring, có thể dùng profile kiểm thử, test database, transaction hoặc fixture phù hợp với kiến trúc ứng dụng. Cách dọn dữ liệu phải tương thích với cách server xử lý request trong lúc verification; không giả định transaction của test luôn bao trùm request chạy ở thread hoặc tiến trình khác.

## 9. Những nhầm lẫn thường gặp

**“Đã có OpenAPI nên không cần contract test.”** OpenAPI mô tả API, nhưng chưa chắc phản ánh nhu cầu cụ thể của từng consumer hoặc được xác minh với phiên bản provider đang chạy. Contract test bổ sung bằng chứng về tương tác giữa các phiên bản ứng dụng.

**“Schema hợp lệ nghĩa là API hoạt động đúng.”** Payload có thể đúng kiểu nhưng đến từ sai endpoint, sai khách hàng, sai quyền truy cập hoặc sai trạng thái HTTP. Schema chỉ kiểm tra những ràng buộc cấu trúc mà nó khai báo.

**“Stub chạy thành công nghĩa là provider đã đúng.”** Consumer có thể chạy tốt với stub dù provider thật đã đổi response. Phải có provider verification để đối chiếu provider với hợp đồng.

**“Hợp đồng nên chứa mọi trường để bảo vệ dữ liệu.”** Chỉ đưa vào những chi tiết consumer thực sự cần. Hợp đồng quá chặt có thể khiến một thay đổi tương thích như thêm trường không liên quan cũng làm pipeline thất bại. Ngược lại, hợp đồng quá lỏng có thể bỏ sót trường bắt buộc hoặc quy tắc quan trọng.

**“Một lần verification thành công đảm bảo mọi môi trường đều tương thích.”** Kết quả chỉ áp dụng cho cặp phiên bản, cấu hình và điều kiện đã được kiểm tra. Cần gắn kết quả với version rõ ràng và duy trì kiểm tra cho tổ hợp phiên bản dự kiến triển khai.

## 10. Chọn đúng hiện vật cho đúng câu hỏi

Khi bắt đầu một thay đổi tích hợp, hãy xác định câu hỏi cần trả lời:

- Nếu cần giúp đội khác hiểu endpoint, cách xác thực, parameter và các response được công bố, hãy cập nhật **tài liệu API**.
- Nếu cần xác định payload có trường nào, kiểu gì, bắt buộc hay tùy chọn và tuân thủ ràng buộc nào, hãy định nghĩa hoặc cập nhật **lược đồ dữ liệu**.
- Nếu cần chứng minh consumer cụ thể và provider cụ thể vẫn tương thích khi thay đổi hoặc phát hành phiên bản, hãy viết hoặc cập nhật **hợp đồng kiểm thử** và chạy consumer test/provider verification.

Trước khi đưa thay đổi vào CI/CD, có thể rà soát các câu hỏi sau:

1. Tương tác nào đang được consumer sử dụng và trường nào thực sự bắt buộc?
2. Tài liệu API có mô tả đúng operation, bảo mật, status và response hiện tại không?
3. Schema có diễn đạt đúng cấu trúc và giới hạn dữ liệu mà hệ thống cần không?
4. Hợp đồng có kiểm tra request/response và matcher phù hợp, tránh phụ thuộc vào chi tiết không cần thiết không?
5. Provider state có tạo dữ liệu ổn định, cô lập và có thể dọn dẹp không?
6. Hợp đồng và kết quả verification có gắn với đúng phiên bản consumer/provider để pipeline đánh giá khả năng triển khai không?

Hợp đồng, tài liệu API và lược đồ dữ liệu bổ trợ cho nhau. Tài liệu API giúp con người hiểu cách sử dụng dịch vụ; schema định nghĩa hình dạng dữ liệu; hợp đồng kiểm thử xác minh những tương tác mà các ứng dụng phụ thuộc vào. Khi được quản lý cùng phiên bản và đưa vào CI/CD, ba loại hiện vật này giúp nhóm phát hiện sai lệch sớm, giảm rủi ro tích hợp và triển khai dịch vụ Java/Spring có kiểm soát hơn.
