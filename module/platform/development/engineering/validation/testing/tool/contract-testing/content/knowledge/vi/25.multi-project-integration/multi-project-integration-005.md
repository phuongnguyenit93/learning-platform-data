# Kiểm tra tương thích Pact Specification giữa các ngôn ngữ

## 1. Vì sao tích hợp đa ngôn ngữ cần kiểm tra Pact Specification?

Trong một hệ thống nhiều dự án, consumer và provider không nhất thiết được viết bằng cùng ngôn ngữ hoặc dùng cùng thư viện. Ví dụ:

- catalog-service viết bằng Java/Spring Boot gọi pricing-service viết bằng Go.
- mobile-backend viết bằng Kotlin dùng API do identity-service viết bằng .NET cung cấp.
- Một worker Node.js gửi lệnh đến provider Java qua HTTP hoặc message broker.

Các nhóm có thể dùng Pact để mô tả interaction giữa consumer và provider. Consumer SDK tạo Pact artifact; provider verifier đọc artifact đó và kiểm tra implementation thực tế. Tuy nhiên, hai bên phải hiểu cùng định dạng hợp đồng và cùng ý nghĩa của các quy tắc matching.

**Pact Specification là định dạng trao đổi độc lập với ngôn ngữ.** Java, JavaScript, .NET, Go, Ruby hoặc SDK khác có thể tạo và xác minh Pact nếu implementation tương ứng hỗ trợ phiên bản specification cùng những tính năng mà hợp đồng sử dụng.

Điều này không có nghĩa mọi SDK hỗ trợ mọi phiên bản và mọi tính năng giống nhau. Consumer SDK có thể tạo Pact Specification v4 trong khi provider verifier cũ chỉ đọc được v2/v3. Hai bên cùng dùng tên “Pact” nhưng vẫn có thể không tương thích ở mức artifact hoặc matching semantics.

Trong module ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING, người học dùng Pact JVM, Pact Broker và Spring Cloud Contract để tự động hóa kiểm thử hợp đồng trong Java/Spring. Khi tích hợp nhiều dự án, cần hiểu cách consumer SDK phát hành specification, cách provider SDK khác ngôn ngữ đọc nó, và cách CI chứng minh cặp công cụ đó tương thích.

## 2. Tách ba lớp tương thích

Khi đánh giá một cặp consumer/provider khác ngôn ngữ, không nên chỉ hỏi “SDK có hỗ trợ Pact không?”. Có ba lớp cần kiểm tra:

| Lớp | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| Artifact/specification compatibility | Provider verifier có đọc được phiên bản Pact JSON mà consumer tạo không? | Consumer tạo spec v4, verifier chỉ hỗ trợ spec v2/v3 |
| Feature compatibility | Cả hai SDK có hiểu cùng matching rules, generators, provider states và interaction types không? | Consumer dùng matcher hoặc message interaction mà verifier không hỗ trợ |
| Runtime/semantic compatibility | Request/response được serialize và diễn giải giống nhau giữa hai ngôn ngữ không? | Một bên coi field bị thiếu khác với null; bên kia chuyển số lớn thành floating point |

Ba lớp liên quan nhưng không thay thế nhau. Verifier đọc được JSON không đảm bảo nó hiểu mọi matcher. Verifier hiểu matcher cũng không đảm bảo provider runtime trả đúng content type, encoding hoặc dữ liệu.

Một pipeline đa ngôn ngữ đáng tin cần xác nhận cả ba lớp bằng một hợp đồng đại diện và một lần chạy provider thật.

## 3. Pact Specification là gì?

Pact Specification định nghĩa cấu trúc và ý nghĩa của Pact artifact: consumer, provider, interactions, request/response hoặc message contents, provider states, matching rules, generators và metadata.

Một Pact thường được lưu dưới dạng JSON. Phần metadata chỉ ra phiên bản specification được dùng để tạo artifact. Ví dụ trích đoạn:

~~~json
{
  "consumer": {
    "name": "catalog-service"
  },
  "provider": {
    "name": "pricing-service"
  },
  "interactions": [
    {
      "description": "read price for SKU-42",
      "request": {
        "method": "GET",
        "path": "/v1/prices/SKU-42"
      },
      "response": {
        "status": 200
      }
    }
  ],
  "metadata": {
    "pactSpecification": {
      "version": "3.0.0"
    }
  }
}
~~~

Đây là ví dụ rút gọn để nhận diện cấu trúc, không phải Pact artifact đầy đủ cho mọi SDK. File thực tế còn có thể chứa headers, body, provider states, matching rules, generators và metadata của implementation tạo file.

Tên ngôn ngữ không phải phiên bản specification. Pact được tạo từ Java không mặc định là spec v3; Pact được tạo từ JavaScript cũng không mặc định là spec v4. Phiên bản phụ thuộc khả năng và cấu hình của SDK/DSL cụ thể.

## 4. Phân biệt phiên bản Pact Specification và phiên bản SDK

Có hai loại version cần ghi nhận riêng:

- **SDK/library version:** phiên bản thư viện Pact JVM, Pact JS, Pact .NET, Pact Go hoặc verifier mà project cài.
- **Pact Specification version:** phiên bản định dạng mà artifact được tạo ra sử dụng.

Ví dụ một bảng inventory có thể ghi:

| Project | Ngôn ngữ | SDK version | Specification tạo/đọc |
|---|---|---|---|
| catalog-service | Java | Pact JVM version được khóa trong build | v3 hoặc v4 tùy cấu hình và API |
| pricing-service | Go | Pact Go/verifier version được khóa | Các spec version mà verifier đó hỗ trợ |
| mobile-backend | .NET | PactNet version được khóa | Theo khả năng version đang dùng |

Các ô v3/v4 trong ví dụ là lựa chọn cần xác minh cho phiên bản thư viện cụ thể, không phải cam kết rằng mọi bản phát hành của SDK đều hỗ trợ cả hai.

Không thể kết luận “Pact JVM mới hơn PactNet nên chắc chắn đọc được mọi file” chỉ từ số version của package. Mỗi implementation có lịch phát hành và phạm vi tính năng riêng.

### Lập compatibility matrix trước khi nâng cấp

Tạo một bảng cho từng boundary:

| Consumer SDK | Spec artifact được tạo | Provider verifier | Kết quả cần xác nhận |
|---|---|---|---|
| Pact JVM/JUnit 5 | Spec version thực tế trong Pact JSON | Verifier của Go | Parse, matching rules và provider states |
| Pact JS | Spec version thực tế trong Pact JSON | Verifier của .NET | Parse, HTTP matching và publish result |
| PactNet | Spec version thực tế trong Pact JSON | Pact JVM provider test | Parse, body matching và metadata |

Không điền kết quả “compatible” dựa trên tên SDK. Cần kiểm tra tài liệu versioned của thư viện, sau đó chạy một Pact đại diện qua đúng verifier đang dùng.

## 5. Những thay đổi chính giữa các specification generations

Pact Specification đã phát triển qua nhiều thế hệ. Có thể dùng cách nhìn tổng quát sau:

| Generation | Khả năng nổi bật ở mức khái niệm | Điều cần chú ý khi liên ngôn ngữ |
|---|---|---|
| v2 | Cấu trúc consumer/provider và HTTP request/response cơ bản | Một số biểu diễn matching/metadata cũ khác các spec mới |
| v3 | Matching rules và generators phong phú hơn; provider state có parameters; hỗ trợ message contracts | SDK/verifier phải hiểu các phần mở rộng mà artifact sử dụng |
| v4 | Mô hình interaction và plugin được mở rộng để hỗ trợ thêm transport/interaction patterns | Cần xác nhận verifier và plugin tương ứng hỗ trợ đúng loại interaction |

Bảng này là định hướng, không phải danh sách thay thế cho specification schema. Một số capability có lịch sử phát triển và hỗ trợ khác nhau giữa SDK. Khi quyết định version, hãy kiểm tra Pact Specification tương ứng và release notes của implementation.

### Đừng chỉ so con số version

Artifact có metadata v4 không có nghĩa mọi interaction trong đó dùng tính năng chỉ có ở v4. Ngược lại, artifact v3 có thể chứa matching rules mà verifier cũ hoặc SDK cụ thể không xử lý đúng.

Hãy xác định:

1. Specification version được ghi trong artifact.
2. Các feature thực sự được dùng trong interactions.
3. Verifier version và feature support.
4. Plugin/transport cần thiết nếu có.
5. Kết quả test end-to-end.

## 6. JSON được đọc giống nhau chưa chắc có cùng semantics

JSON là định dạng trao đổi phổ biến giữa các SDK, nhưng runtime type system của mỗi ngôn ngữ khác nhau. Một Pact có thể parse thành công nhưng provider vẫn trả response khác với kỳ vọng.

| Dữ liệu | Khác biệt có thể gặp | Cách kiểm tra |
|---|---|---|
| Integer và decimal | Một runtime dùng integer width cố định; runtime khác parse thành floating point | Kiểm tra JSON number, matcher và giới hạn giá trị |
| Missing và null | Field vắng mặt khác với field có giá trị null | Tạo interaction riêng cho hai trường hợp |
| Boolean/string | Serializer có thể chuyển kiểu không mong muốn | Kiểm tra JSON type thực tế |
| Array | Thứ tự phần tử hoặc quy tắc match từng phần tử khác kỳ vọng | Xác định thứ tự và matcher |
| Object | Thứ tự key có thể thay đổi | So sánh theo JSON semantics, không phụ thuộc thứ tự key |
| Date/time | Format, timezone và precision khác nhau | Dùng format thống nhất và matching rule phù hợp |
| Unicode | Normalization hoặc encoding có thể khác | Kiểm tra UTF-8 và giá trị ký tự thực tế |
| Binary/content | Base64, MIME type và charset có thể khác | Kiểm tra content type, encoding và bytes |

Không nên giải quyết khác biệt bằng cách làm matcher quá rộng. Matcher cần diễn tả điều consumer thực sự chấp nhận, đồng thời vẫn bắt được thay đổi phá vỡ tích hợp.

## 7. Integer, decimal và độ chính xác giữa ngôn ngữ

JSON chỉ có một loại token number, nhưng các runtime có thể ánh xạ nó khác nhau:

- Java có int, long, BigInteger, float, double và BigDecimal.
- JavaScript thường biểu diễn số thông thường bằng IEEE-754 Number.
- Go có các kiểu integer width cố định và float64; cách decode JSON phụ thuộc API decoder được dùng.
- .NET có int, long, decimal và double.

Ví dụ response:

~~~json
{
  "quantity": 9007199254740993,
  "ratio": 0.125
}
~~~

Một số nguyên lớn hơn miền chính xác của JavaScript Number có thể bị làm tròn nếu consumer parse trực tiếp thành number. Provider có thể trả đúng byte JSON nhưng consumer đã mất độ chính xác sau deserialize.

Để kiểm tra tương thích:

1. Xác định miền giá trị API cam kết.
2. Dùng kiểu dữ liệu có đủ miền và độ chính xác ở từng ngôn ngữ.
3. Nếu giá trị lớn hoặc tiền tệ cần chính xác tuyệt đối, cân nhắc biểu diễn decimal/string theo API contract đã thống nhất.
4. Viết test consumer deserialize giá trị biên.
5. Xác minh Pact matcher không vô tình chấp nhận sai kiểu.

Không kết luận mọi JSON number có thể được ánh xạ an toàn sang mọi numeric type.

## 8. Missing, null và optional fields

Ba response sau khác nhau:

~~~json
{
  "sku": "SKU-42"
}
~~~

~~~json
{
  "sku": "SKU-42",
  "description": null
}
~~~

~~~json
{
  "sku": "SKU-42",
  "description": ""
}
~~~

Một consumer Java có thể ánh xạ field nullable vào reference type; consumer Go có thể dùng pointer hoặc custom unmarshalling; consumer .NET có thể dùng nullable reference/value types. Nhưng lựa chọn kiểu không làm ba response trở nên tương đương.

Trong Pact, xác định consumer thực sự yêu cầu:

- Field bắt buộc phải xuất hiện.
- Field có thể vắng mặt.
- Field có thể xuất hiện với null.
- Field phải là string nhưng có thể rỗng.

Tạo interactions đại diện cho các nhánh có ý nghĩa. Đừng dùng một matcher rộng để chấp nhận cả missing, null và empty nếu business logic phân biệt chúng.

## 9. Matching rules cần có semantics nhất quán

Pact hỗ trợ matching rules để mô tả mức linh hoạt của consumer expectation. Tùy spec version và SDK, cách biểu diễn artifact và cách cấu hình DSL có thể khác.

Các kiểu kỳ vọng thường gặp:

- **Exact value:** consumer cần giá trị cố định, ví dụ status 200 hoặc currency code VND.
- **Type matcher:** consumer chấp nhận mọi giá trị có cùng kiểu, ví dụ quantity là integer.
- **Regex matcher:** consumer chấp nhận chuỗi theo pattern đã định.
- **Array matcher:** consumer cần cấu trúc/phần tử của danh sách theo quy tắc xác định.
- **Date/time matcher:** consumer cần định dạng hoặc kiểu dữ liệu thời gian cụ thể.

Ví dụ response mẫu:

~~~json
{
  "sku": "SKU-42",
  "quantity": 5,
  "currency": "VND",
  "description": "Compact keyboard"
}
~~~

Consumer có thể cần:

| Field | Kỳ vọng | Lý do |
|---|---|---|
| sku | Exact hoặc pattern phù hợp | Mã sản phẩm phải có định dạng được API quy định |
| quantity | Integer/type | Consumer xử lý phép tính số lượng |
| currency | Exact VND trong interaction này hoặc enum phù hợp | Business behavior phụ thuộc loại tiền |
| description | String/type hoặc optional theo contract | Nội dung có thể thay đổi nhưng kiểu phải ổn định |

Nếu consumer và provider SDK diễn giải matcher khác nhau, kết quả có thể lệch. Cần một Pact artifact đại diện được xác minh bởi verifier của provider language, thay vì chỉ unit test matcher ở consumer SDK.

## 10. Regex và escaping giữa các SDK

Regex được lưu dưới dạng chuỗi trong Pact JSON. Chuỗi đó có thể đi qua nhiều lớp:

1. Source code literal của ngôn ngữ consumer.
2. Regex engine của SDK.
3. JSON serialization.
4. JSON parser của provider verifier.
5. Regex engine dùng để thực thi matching.

Các ngôn ngữ có cú pháp literal và regex engine khác nhau. Cùng ý định như “SKU bắt đầu bằng chữ và theo sau là chữ số” cần được biểu diễn bằng pattern được Pact matcher hỗ trợ, không giả định mọi engine xử lý mọi extension giống nhau.

Ví dụ pattern đơn giản:

~~~regex
^[A-Z]{3}-[0-9]{2,8}$
~~~

Khi dùng pattern:

- Tránh extension riêng của một regex engine nếu cần verifier đa ngôn ngữ.
- Kiểm tra escaping của backslash trong source và JSON.
- Dùng ví dụ hợp lệ và không hợp lệ để kiểm chứng.
- Không dùng regex quá rộng chỉ để tránh mismatch.
- Xác nhận SDK/provider verifier hỗ trợ loại matcher và pattern đó.

## 11. Header, URI và HTTP semantics

HTTP có quy tắc độc lập với ngôn ngữ, nhưng cách client library và framework biểu diễn chúng có thể khác.

### Header

Tên HTTP header không phân biệt chữ hoa/chữ thường theo HTTP semantics. Tuy nhiên, cần kiểm tra:

- Header có thực sự được gửi không?
- Giá trị có khoảng trắng hoặc định dạng khác không?
- Nhiều giá trị của cùng header được biểu diễn thế nào?
- Content-Type có đúng media type/charset không?
- Header do proxy/framework thêm có ảnh hưởng matcher không?

Không dùng exact matching cho mọi header nếu consumer chỉ quan tâm sự hiện diện hoặc một phần giá trị.

### URI và query parameters

Các điểm dễ sai:

- Percent-encoding của ký tự đặc biệt.
- Dấu cách được encode thành %20 hoặc theo cách client library sử dụng.
- Thứ tự query parameters.
- Query parameter lặp lại.
- Unicode trong path/query.
- Slash cuối path và normalization.

Pact matcher phải phản ánh semantics API. Nếu thứ tự query parameter không có ý nghĩa, đừng viết test phụ thuộc vào thứ tự chuỗi URL thô.

### HTTP method và status

Method và status code thường là kỳ vọng quan trọng. Một consumer có thể chấp nhận một tập status cụ thể, nhưng không nên dùng matcher rộng khiến 401, 404 hoặc 500 bị coi như response success.

## 12. Body content type và serialization

Các SDK có thể serialize JSON theo cách khác nhau về whitespace, key ordering, escaping và numeric formatting. JSON object semantics không phụ thuộc thứ tự key hoặc khoảng trắng, nhưng raw text body và binary content có thể cần so sánh khác.

Kiểm tra:

- Content-Type và charset.
- UTF-8 encoding.
- JSON object/array structure.
- Decimal và integer values.
- Null/missing fields.
- Date/time formats.
- Binary payload hoặc base64 nếu có.

Ví dụ JSON:

~~~json
{"sku":"SKU-42","quantity":5}
~~~

và:

~~~json
{
  "quantity": 5,
  "sku": "SKU-42"
}
~~~

về cấu trúc JSON có cùng các member. Một contract test nên dựa vào cấu trúc và matching rules thay vì yêu cầu whitespace/key order giống hệt, trừ khi API thực sự trao đổi raw text mà consumer phụ thuộc.

## 13. Provider states giữa các ngôn ngữ

Provider state trong Pact mô tả điều kiện dữ liệu mà provider phải chuẩn bị trước interaction. Consumer SDK có thể tạo state description và parameters; provider verifier của ngôn ngữ khác cần ánh xạ chúng tới setup logic tương ứng.

Ví dụ consumer Pact khai báo state:

~~~json
{
  "description": "SKU exists with requested stock",
  "params": {
    "sku": "SKU-42",
    "quantity": 5
  }
}
~~~

Provider Java có thể dùng:

~~~java
@State("SKU exists with requested stock")
void skuExists(Map<String, Object> params) {
    fixture.reset();
    fixture.createSku(
        (String) params.get("sku"),
        ((Number) params.get("quantity")).intValue()
    );
}
~~~

Provider Go hoặc .NET sẽ dùng cơ chế handler tương ứng của SDK, nhưng phải hiểu cùng tên state và parameter contract.

Quy ước liên ngôn ngữ:

1. Tên state ổn định, mô tả trạng thái nghiệp vụ thay vì tên class/method.
2. Parameter names và JSON types được thống nhất.
3. Handler kiểm tra parameter bắt buộc và báo lỗi rõ khi thiếu/sai kiểu.
4. Dữ liệu được reset/seed độc lập cho từng interaction.
5. State setup không phụ thuộc thứ tự hoặc dữ liệu production.

Không coi provider state parameters là HTTP request parameters. Chúng là chỉ dẫn cho test setup, không phải payload mà consumer gửi tới provider.

## 14. HTTP Pact và message Pact không phải cùng một runtime

Pact Specification có thể biểu diễn các loại interaction khác nhau tùy generation và feature support. HTTP request/response và asynchronous message có mô hình xác minh khác nhau:

| Loại contract | Consumer cần gì? | Provider verification |
|---|---|---|
| HTTP request/response | Gọi endpoint và đọc response | Gửi HTTP request tới provider |
| Asynchronous message | Nhận payload được publish | Gọi message producer/handler theo cách verifier hỗ trợ |
| Synchronous message hoặc plugin-based interaction | Giao tiếp qua transport/interaction được hỗ trợ | Cần verifier/plugin tương ứng |

Không giả định verifier HTTP thông thường có thể xử lý mọi message interaction chỉ vì nó parse được Pact JSON. Cần xác nhận interaction type, plugin, transport và SDK support ở cả hai phía.

Nếu một project đa ngôn ngữ dùng HTTP ở boundary này và Kafka message ở boundary khác, lập compatibility matrix riêng cho từng boundary. Đừng gộp tất cả vào một kết luận “Pact v4 compatible”.

## 15. Consumer Java/Spring và provider Go: ví dụ

Giả sử catalog-service viết Java/Spring cần đọc giá từ pricing-service viết Go.

Consumer client:

~~~java
public PriceView getPrice(String sku) {
    return restClient.get()
        .uri("/v1/prices/{sku}", sku)
        .retrieve()
        .body(PriceView.class);
}
~~~

Consumer Pact test chạy client này qua Pact Mock Server và kiểm tra kết quả deserialize:

~~~java
assertThat(price.sku()).isEqualTo("SKU-42");
assertThat(price.amount()).isEqualByComparingTo("12.50");
assertThat(price.currency()).isEqualTo("VND");
~~~

Pact artifact được publish lên Broker với consumer version gắn commit/build của catalog-service. Provider Go pipeline lấy Pact theo selectors, chuẩn bị state SKU-42, rồi gọi HTTP server thật của pricing-service.

Provider có thể trả:

~~~json
{
  "sku": "SKU-42",
  "amount": 12.5,
  "currency": "VND"
}
~~~

Ở mức JSON number, 12.50 và 12.5 có cùng giá trị số. Nhưng nếu consumer domain cần scale/precision cố định, cần thống nhất cách deserialize và biểu diễn decimal; đừng giả định JSON giữ nguyên lexical scale của số.

Provider verifier của Go phải đọc được Pact spec version và matching rules mà Pact JVM tạo ra. Sau khi verify, provider publish kết quả gắn provider commit/version và branch. Consumer không cần biết provider viết Go; provider không cần chạy JVM chỉ để đọc Pact.

## 16. Consumer Java/Spring và provider .NET

Một boundary khác có thể là mobile-backend Java/Spring gọi identity-service .NET. Consumer Pact mô tả:

~~~http
GET /v1/users/42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "42",
  "active": true
}
~~~

Provider .NET pipeline cần:

1. Cài phiên bản Pact verifier hỗ trợ specification artifact do consumer tạo.
2. Đọc Pact từ Broker bằng credentials của provider job.
3. Chọn consumer versions cần bảo vệ.
4. Khởi động ứng dụng .NET và test dependencies.
5. Thiết lập provider state cho user 42.
6. Gửi request HTTP tới ứng dụng đang chạy.
7. So response với Pact matching rules.
8. Publish verification result gắn đúng provider version.

Tên package và cấu hình chính xác phụ thuộc PactNet/verifier version. Không lấy cấu hình annotation của Pact JVM rồi giả định .NET dùng giống hệt.

## 17. Pact Broker có vai trò gì trong tích hợp đa ngôn ngữ?

Pact Broker là nơi lưu và liên kết Pact artifacts, consumer/provider versions, verification results và deployment/release metadata theo khả năng phiên bản. Nó giúp các nhóm dùng ngôn ngữ khác nhau chia sẻ cùng artifact và xem kết quả tương thích.

Broker không tự làm mọi việc sau:

- Không biến một Pact spec version không được verifier hỗ trợ thành version cũ.
- Không tự sửa matching rules để phù hợp với runtime khác.
- Không chứng minh provider implementation đúng nếu chưa có verification.
- Không đảm bảo verifier cũ hiểu feature mới chỉ vì upload Pact thành công.
- Không thay thế test của consumer client.

Nếu Broker nhận file Pact, điều đó chỉ chứng minh artifact đã được lưu/nhận theo API. Khả năng provider verifier đọc và thực thi file vẫn phải được kiểm chứng riêng.

### Lưu ý khi publish kết quả

Provider result phải gắn đúng:

- Provider pacticipant name.
- Provider version bất biến.
- Provider branch metadata nếu dùng.
- Consumer Pact version đã được verify.
- Verification outcome.

Không dùng branch name làm version. Không publish result của provider build P41 dưới P42. Nếu provider SDK khác ngôn ngữ, metadata vẫn phải theo cùng quy ước để Broker và release gates hiểu.

## 18. Dùng verifier CLI hay verifier theo ngôn ngữ?

Có thể chọn verifier theo runtime/provider project hoặc một CLI verifier tương thích. Quyết định phụ thuộc khả năng hỗ trợ và cách tích hợp.

| Lựa chọn | Ưu điểm | Điều phải xác minh |
|---|---|---|
| Verifier SDK cùng ngôn ngữ provider | Dễ kết nối provider state, test fixtures và application framework | Spec version, feature support, Broker integration |
| CLI verifier | Có thể tách contract verification khỏi test framework của provider | CLI version, transport, provider state callbacks và publish metadata |
| Provider test framework tích hợp | Dùng được fixture và lifecycle hiện có | Test thực sự gọi implementation thật và lưu kết quả |

Không có lựa chọn luôn đúng cho mọi dự án. Với Spring Boot, Pact JVM thường được tích hợp trực tiếp trong JUnit 5. Với Go/.NET, dùng verifier tương ứng nếu hỗ trợ đầy đủ contract features cần thiết. CLI hữu ích khi có runtime HTTP rõ ràng và state setup phù hợp.

## 19. Compatibility test matrix thực tế

Một tổ chức đa ngôn ngữ nên quản lý ma trận theo boundary thay vì chỉ theo team:

| Consumer | Provider | Spec version | Features sử dụng | Verifier | Trạng thái |
|---|---|---|---|---|---|
| Java/Pact JVM | Go/Pact verifier | Version được publish trong Pact | HTTP, type matcher, provider states | Go verifier version khóa | Chạy compatibility test |
| Java/Pact JVM | .NET verifier | Version được publish trong Pact | HTTP, regex, null/missing | .NET verifier version khóa | Chạy compatibility test |
| Node/Pact JS | Java/Pact JVM | Version được publish trong Pact | HTTP, generators | Pact JVM version khóa | Chạy compatibility test |
| .NET consumer | Java/Spring provider | Version được publish trong Pact | Message hoặc plugin nếu dùng | Verifier/plugin tương ứng | Cần kiểm tra feature |

Trạng thái cần có bằng chứng:

- **PASS:** test artifact đại diện đã được verifier cụ thể đọc và verify thành công.
- **FAIL:** verifier không đọc được spec/feature hoặc response không khớp.
- **UNSUPPORTED:** SDK/verifier chưa hỗ trợ feature cần thiết.
- **NOT TESTED:** chưa có compatibility test; không được hiểu là PASS.

Ghi thêm ngày kiểm tra, package versions và commit của fixture để lần nâng cấp sau có thể tái hiện.

## 20. Thiết kế một cross-language compatibility fixture

Đừng chỉ chọn Pact đơn giản nhất với một status code. Fixture cần đại diện cho những feature mà tổ chức thực sự dùng:

1. HTTP method/path/query/header.
2. JSON object có string, boolean, integer và decimal.
3. Optional field và null.
4. Array matcher.
5. Regex matcher đơn giản.
6. Provider state có parameters.
7. Response error status nếu consumer dùng.
8. Message interaction hoặc plugin nếu boundary có dùng.

Một fixture nhỏ có thể chứa:

~~~json
{
  "sku": "SKU-42",
  "quantity": 5,
  "available": true,
  "description": null,
  "tags": ["featured", "clearance"]
}
~~~

Không cần dùng tất cả feature trong mọi Pact. Mục đích fixture là xác nhận SDK pair xử lý được những cấu trúc/matcher thực sự được tổ chức cho phép.

### Chạy cùng một artifact qua nhiều verifier

Nếu có nhiều provider implementations hoặc nhiều verifier languages, publish một Pact fixture cố định rồi chạy chính file artifact đó qua từng verifier version. Đừng để mỗi verifier nhận một Pact khác nhau do consumer test sinh riêng; khi đó kết quả không còn so sánh cùng đầu vào.

Lưu hash hoặc immutable artifact reference của Pact được kiểm tra cùng test report.

## 21. Nâng cấp specification version an toàn

Khi consumer SDK mới tạo spec generation cao hơn, không nên nâng version đồng loạt mà chưa kiểm tra provider verifiers.

Quy trình:

1. Inventory tất cả consumer/provider language pairs.
2. Ghi lại spec version và feature set đang dùng.
3. Xác định provider verifier versions hỗ trợ generation mới.
4. Nâng verifier trong một nhánh/pipeline thử nghiệm.
5. Chạy compatibility fixture và consumer/provider integration tests.
6. Publish Pact mới ở môi trường thử nghiệm hoặc một consumer version riêng.
7. Xác nhận provider results được publish đúng version.
8. Chuyển dần consumer SDK/spec generation theo kế hoạch.
9. Chỉ bỏ hỗ trợ generation cũ khi mọi provider verifier cần thiết đã nâng cấp.

Không chỉnh thủ công metadata.pactSpecification.version trong JSON để ép verifier chấp nhận file. Đổi metadata không chuyển đổi cấu trúc hoặc semantics của artifact.

### Khi verifier chưa hỗ trợ spec mới

Có ba lựa chọn thực tế:

- Nâng verifier SDK/CLI lên phiên bản có hỗ trợ.
- Tạm cấu hình consumer SDK tạo spec generation thấp hơn nếu interactions/features có thể biểu diễn đầy đủ ở generation đó.
- Hoãn dùng feature mới cho tới khi cả hai phía sẵn sàng.

Không downgrade nếu contract đang dùng matcher, interaction type hoặc plugin không tồn tại ở generation cũ. Hãy kiểm tra behavior chứ không chỉ thay con số version.

## 22. Quản lý nhiều consumer languages trong cùng provider

Một provider có thể được gọi bởi consumer Java, JavaScript, Go và .NET. Provider pipeline cần:

- Chọn Pact của tất cả consumer versions thuộc phạm vi policy.
- Không giả định mọi Pact được tạo bởi cùng SDK.
- Đảm bảo verifier đọc được mọi spec version/feature đang sử dụng.
- Chuẩn hóa provider state names/parameters giữa các consumer teams.
- Dùng fixture độc lập cho từng interaction.
- Publish result theo provider version duy nhất đang chạy.
- Phân biệt lỗi compatibility với lỗi Broker/network/configuration.

Nếu một Pact không được hỗ trợ vì verifier quá cũ, đó là vấn đề toolchain compatibility. Nếu verifier đọc được Pact nhưng response mismatch, đó là provider contract failure. Cần phân loại đúng để đội xử lý không sửa code nghiệp vụ khi nguyên nhân là SDK.

## 23. Những lỗi thường gặp khi tích hợp khác ngôn ngữ

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Verifier báo unsupported specification version | Consumer tạo spec generation mới hơn khả năng verifier | Nâng verifier hoặc dùng generation chung thấp hơn nếu đủ feature |
| JSON parse thành công nhưng matching fail | Matcher/feature semantics khác hoặc chưa được hỗ trợ | Tạo fixture tái hiện và kiểm tra feature matrix |
| Integer bị sai sau deserialize | Runtime numeric mapping/precision | Kiểm tra kiểu đích và miền giá trị |
| Field optional hoạt động khác | Missing/null/default semantics không thống nhất | Tách interaction và xác định schema behavior |
| Regex chỉ fail ở một verifier | Regex engine hoặc escaping khác | Dùng pattern portable, kiểm tra JSON artifact |
| Provider state handler không chạy | State name hoặc parameter contract không khớp | Chuẩn hóa tên state và parameters |
| HTTP header mismatch | Content-Type, charset hoặc multi-value handling | So request/response thực tế và matcher |
| Path mismatch | URL encoding hoặc slash normalization | Chuẩn hóa URI và kiểm tra raw request |
| Message Pact không verify được | Verifier không hỗ trợ interaction/transport/plugin | Dùng verifier/plugin tương ứng hoặc đổi boundary strategy |
| Broker có Pact nhưng provider không thấy | Selectors, auth hoặc provider name sai | Kiểm tra retrieval độc lập với matching |
| Provider result gắn nhầm version | CI lấy version từ branch hoặc artifact khác | Dùng commit/build ID của artifact thực |
| Một ngôn ngữ pass, ngôn ngữ khác fail | SDK/verifier support hoặc serialization khác | Chạy cùng Pact fixture và so report |

## 24. Ví dụ pipeline kiểm tra tương thích đa ngôn ngữ

~~~mermaid
flowchart TD
    A["Consumer Java Pact JVM"] --> B["Publish Pact artifact + spec metadata"]
    B --> C["Pact Broker"]
    C --> D["Provider Go verifier"]
    C --> E["Provider .NET verifier"]
    C --> F["Provider Java verifier"]
    D --> G["Compatibility fixture/report"]
    E --> G
    F --> G
    G --> H{"Mọi verifier được hỗ trợ?"}
    H -->|Không| I["Nâng SDK/verifier hoặc điều chỉnh feature/version"]
    H -->|Có| J["Chạy provider verification trên implementation thật"]
    J --> K["Publish result theo provider version"]
    K --> L["Release gate theo environment"]
~~~

Đây là mô hình kiểm tra toolchain. Trong thực tế mỗi provider project chạy verifier của chính nó trên implementation tương ứng; không phải một Pact luôn cần chạy qua tất cả ngôn ngữ nếu chỉ có một provider.

### Tách tool compatibility test khỏi application CI

Một fixture compatibility có thể chạy định kỳ khi nâng SDK/verifier hoặc Pact specification generation. Application provider CI vẫn chạy các Pact thực tế của consumer. Tách hai mục tiêu giúp:

- Phát hiện regression trong SDK/toolchain trước khi nâng rộng.
- Giữ provider CI tập trung vào compatibility của application.
- Tái hiện lỗi parser/matcher độc lập với business logic.

Không dùng fixture test thay cho Pact thực tế của consumer. Nó chứng minh toolchain đọc/verify được một tập feature, không chứng minh toàn bộ consumer integrations tương thích.

## 25. Tiêu chí chọn specification version

Chọn version dựa trên khả năng chung cần thiết, không dựa trên mong muốn dùng version mới nhất:

1. Liệt kê interaction types và matching features thật sự cần.
2. Xác định consumer SDK versions tạo artifact.
3. Xác định verifier versions của mọi provider.
4. Chọn generation được tất cả bên liên quan hỗ trợ.
5. Nếu cần feature chỉ có ở generation cao hơn, lập kế hoạch nâng verifier trước hoặc đồng thời.
6. Chạy compatibility fixture và provider tests trên artifact được publish.

Nếu một boundary cần plugin hoặc message interaction, kiểm tra support riêng cho plugin/transport đó. Spec generation có support một feature không có nghĩa mọi SDK đã triển khai feature tương ứng.

## 26. Bài tập thực hành: Java consumer gọi Go provider

**Bối cảnh:** catalog-service dùng Java/Spring và Pact JVM. pricing-service dùng Go. Consumer yêu cầu:

~~~http
GET /v1/prices/SKU-42
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "amount": 12.50,
  "currency": "VND"
}
~~~

Provider Go verifier đọc Pact từ Broker. Consumer team muốn dùng matcher kiểu cho amount, exact match cho currency và provider state có parameters sku và amount.

### Yêu cầu

1. Xác định metadata nào trong Pact JSON cho biết specification version.
2. Giải thích vì sao SDK version và specification version phải được ghi riêng.
3. Lập compatibility matrix cho Pact JVM consumer và Go provider verifier.
4. Nêu các feature cần xác nhận: HTTP interaction, type matcher, exact matcher và provider state parameters.
5. Giải thích cách provider state handler Go nhận sku/amount và seed fixture độc lập.
6. Phân tích khác biệt 12.50 và 12.5 khi đi qua JSON và runtime numeric types.
7. Nếu Go verifier báo unsupported spec version, đưa ra lựa chọn xử lý mà không sửa metadata thủ công.
8. Đề xuất fixture cross-language gồm missing/null, array và regex.
9. Nêu cách publish verification result gắn provider version/branch.
10. Giải thích vì sao Broker nhận Pact thành công chưa chứng minh provider verifier tương thích.

### Bảng kết quả mẫu

| Kiểm tra | Consumer SDK | Provider verifier | Kết quả cần ghi |
|---|---|---|---|
| Parse spec artifact | Pact JVM | Go verifier | PASS/FAIL |
| HTTP interaction | Pact JVM | Go verifier | PASS/FAIL |
| Matching rules | Pact JVM | Go verifier | PASS/FAIL |
| Provider state parameters | Pact JVM | Go state handler | PASS/FAIL |
| Numeric semantics | Java deserialize | Go response serialization | PASS/FAIL |
| Publish verification | Consumer Pact + Broker | Provider result + Broker | PASS/FAIL |

Không đánh dấu PASS nếu chưa chạy cặp SDK/verifier version cụ thể.

## 27. Checklist trước khi tích hợp nhiều ngôn ngữ

- [ ] Đã xác định consumer/provider pair và owner ở mỗi repository.
- [ ] Đã ghi riêng SDK version và Pact Specification version.
- [ ] Đã xác định feature set thực sự được dùng trong Pact artifacts.
- [ ] Provider verifier hỗ trợ spec version và feature set đó.
- [ ] Cùng một Pact fixture đã được chạy qua verifier cần hỗ trợ.
- [ ] Missing, null, number, array, regex và date/time semantics đã được kiểm tra.
- [ ] HTTP headers, URI encoding và content types đã được xác minh.
- [ ] Provider state names/parameters có quy ước liên ngôn ngữ.
- [ ] Mỗi interaction có fixture độc lập, không phụ thuộc thứ tự.
- [ ] Message/plugin interactions có verifier và transport support tương ứng.
- [ ] Broker auth, selectors và provider name được cấu hình đúng.
- [ ] Provider version/branch gắn đúng artifact đang kiểm tra.
- [ ] Verification result được publish và có thể truy vết.
- [ ] Nâng spec/SDK có migration plan và compatibility fixture.
- [ ] Không sửa thủ công metadata version để giả vờ downgrade artifact.

## 28. Tổng kết

**Kiểm tra tương thích Pact Specification giữa các ngôn ngữ** là việc xác minh consumer SDK và provider verifier hiểu cùng artifact, cùng matching features và cùng semantics của dữ liệu trao đổi. Pact JSON giúp các nhóm Java/Spring, Go, .NET, JavaScript hoặc ngôn ngữ khác chia sẻ hợp đồng, nhưng khả năng tương thích phụ thuộc specification generation, implementation version và feature set cụ thể.

Khi tích hợp đa ngôn ngữ, hãy ghi riêng SDK version và Pact Specification version; kiểm tra matching rules, provider states, numeric precision, missing/null, regex, headers, URI encoding và interaction types. Dùng một Pact fixture đại diện được publish cố định rồi chạy qua verifier thực tế để phát hiện khác biệt toolchain trước khi nâng cấp rộng.

Pact Broker lưu artifacts và verification results, nhưng không tự chuyển đổi specification hay bảo đảm mọi verifier hiểu mọi feature. Provider pipeline vẫn phải chạy trên implementation thật, publish kết quả gắn đúng provider version/branch và dùng bằng chứng đó cho release gate. Một compatibility matrix được duy trì cùng CI giúp các dự án phát hành độc lập mà vẫn hiểu chính xác giới hạn tương thích giữa các ngôn ngữ.
