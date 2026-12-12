# XML, multipart và dữ liệu nhị phân theo khả năng của công cụ

Trong kiểm thử hợp đồng HTTP, ví dụ phổ biến nhất là API JSON. Tuy nhiên, hệ thống Java/Spring còn giao tiếp bằng **XML**, nhận file qua **`multipart/form-data`** và trả nội dung **nhị phân** như PDF, ảnh hoặc tệp ZIP. Những payload này đặt ra câu hỏi khó hơn việc so sánh hai object JSON: một hợp đồng cần bảo vệ **giao diện mà consumer thực sự phụ thuộc**, nhưng công cụ có thể chỉ nhìn được header, chuỗi văn bản hoặc byte mà chưa hiểu ngữ nghĩa của tài liệu hay tệp.

Bài học thuộc chương **Hợp đồng HTTP**, trong phạm vi thực hành **Pact, Pact Broker và Spring Cloud Contract (SCC)** cho ứng dụng Java/Spring. Mục tiêu là biết cách lựa chọn mức so khớp phù hợp, xác định giới hạn của từng công cụ, phối hợp với kiểm thử tích hợp, cô lập fixture và gắn bằng chứng tương thích vào CI/CD. Ví dụ mang tính minh họa; API hỗ trợ XML, multipart hoặc dữ liệu nhị phân có thể khác nhau theo **phiên bản thư viện, đặc tả Pact, plugin và cấu hình sinh stub/test**.

## 1. Bắt đầu bằng câu hỏi: consumer thực sự cần bảo đảm điều gì?

Giả sử ba API độc lập trong cùng một nền tảng:

1. `GET /invoices/INV-42` trả một tài liệu XML mô tả hóa đơn.
2. `POST /documents` nhận một file PDF và trường metadata qua `multipart/form-data`.
3. `GET /documents/DOC-42/content` trả trực tiếp byte của một tệp PDF.

Một consumer có thể phụ thuộc vào:

- **HTTP envelope:** method, path, query, status, `Content-Type`, `Content-Disposition`, header nhận diện hoặc lỗi.
- **Cấu trúc payload:** element/attribute của XML, tên từng multipart part, media type của part, độ dài tệp.
- **Ngữ nghĩa:** tổng tiền phải đúng, file tải về đọc được, bản PDF tương ứng đúng tài liệu, chính sách truy cập được thực thi.
- **Chi tiết truyền tải:** boundary multipart, thứ tự header, chunking, encoding hoặc các byte của file.

Không phải mục nào cũng cần ghi thành cùng một contract test. Ví dụ, boundary là chi tiết do HTTP client sinh động; nếu consumer chỉ cần upload file thì việc khóa cứng một boundary ngẫu nhiên làm hợp đồng mong manh. Ngược lại, tên part `file` là giao diện thật: đổi thành `attachment` có thể khiến Spring controller không bind được dữ liệu.

### Phân tầng bằng chứng

| Câu hỏi kiểm thử | Tầng phù hợp | Khả năng cần có |
|---|---|---|
| Consumer gọi đúng endpoint, nhận status/header mong đợi? | HTTP contract test | So request/response và header |
| XML có đúng namespace và trường consumer đọc? | Matcher có hiểu XML hoặc kiểm thử XML riêng | Parse XML, XPath, XSD hoặc so sánh cấu trúc |
| Upload có đúng tên part, filename và media type? | Multipart-aware contract test hoặc Spring MVC integration test | Parse `multipart/form-data` |
| File có đúng magic bytes, kích thước, checksum? | Kiểm thử byte/file tích hợp | Đọc payload dạng `byte[]` hoặc stream |
| File PDF có hợp lệ và người dùng thực sự đọc được? | Component/integration test | Thư viện đọc PDF, quy tắc nghiệp vụ |
| Tổ hợp consumer/provider version nào đã được xác minh? | Pact Broker và CI/CD | Publish contract, verification, version |

**Contract test chỉ chứng minh những điều đã được biểu đạt và thực thi trong kiểm thử.** Một tệp XML mẫu hay blob base64 được lưu trong hợp đồng không tự bảo đảm rằng công cụ sẽ hiểu namespace, xác minh tất cả multipart part hoặc phân tích cấu trúc PDF.

## 2. XML: phân biệt byte, văn bản và cấu trúc tài liệu

Xét response:

```http
HTTP/1.1 200 OK
Content-Type: application/xml; charset=UTF-8

<?xml version="1.0" encoding="UTF-8"?>
<invoice xmlns="urn:example:billing:v1" id="INV-42">
  <status>PAID</status>
  <total currency="VND">125000</total>
</invoice>
```

Consumer có thể chỉ đọc `status` và `total`. Cần xác định tiêu chí tương thích ở mức nào:

| Mức so khớp | Hai biểu diễn XML có thể khác nhau ở đâu? | Thích hợp khi |
|---|---|---|
| **Byte exact** | Khác một byte, BOM, newline hoặc encoding là khác | Consumer cần chữ ký số/chữ ký byte, checksum hoặc file đúng nguyên bản |
| **Text exact** | Khác whitespace, dấu nháy, thứ tự attribute trong chuỗi có thể trượt | Một giao thức thực sự cam kết chuỗi nguyên văn |
| **XML structural** | Có thể bỏ qua một số khác biệt cú pháp tùy bộ so sánh | Consumer dùng DOM/JAXB/XPath để đọc node và attribute |
| **XPath/XSD hoặc matcher theo trường** | Có thể tập trung vào element, namespace, kiểu, giá trị cần thiết | Consumer chỉ phụ thuộc một phần cấu trúc |

Ví dụ, hai tài liệu sau có thể tương đương với consumer đọc XML có namespace:

```xml
<invoice xmlns="urn:example:billing:v1" id="INV-42">
  <status>PAID</status>
</invoice>
```

```xml
<b:invoice id="INV-42" xmlns:b="urn:example:billing:v1"><b:status>PAID</b:status></b:invoice>
```

Tiền tố `b` khác tiền tố mặc định, nhưng expanded name của element vẫn nằm trong namespace `urn:example:billing:v1`. So sánh chuỗi sẽ thấy khác; một bộ so sánh XML hiểu namespace có thể coi chúng tương đương theo các quy tắc được chọn.

**Không đồng nhất mọi khác biệt cú pháp.** Thứ tự element con thường có ý nghĩa theo mô hình XML/XSD; `<a/><b/>` không mặc nhiên tương đương `<b/><a/>`. Khoảng trắng trong nội dung text cũng có thể có ý nghĩa, đặc biệt với tài liệu hỗn hợp text và element. Đừng bật “ignore whitespace” nếu consumer phụ thuộc văn bản nguyên bản hoặc chữ ký XML.

## 3. Định nghĩa kỳ vọng XML theo phụ thuộc của consumer

Trong ví dụ hóa đơn, có thể tách:

- HTTP status phải bằng `200`.
- `Content-Type` phải tương thích với media type XML mà client hỗ trợ.
- Root element phải có expanded name `{urn:example:billing:v1}invoice`.
- Attribute `id` phải tương ứng hóa đơn được yêu cầu.
- `status` phải đúng `PAID` cho kịch bản này.
- `total` phải đọc được như số tiền và thuộc loại tiền tệ `VND`.
- Những element tùy chọn mà consumer không dùng không nên bị khóa cứng nếu hợp đồng cho phép mở rộng.

Một cách diễn tả quy tắc XML độc lập với thư viện contract testing là **XPath**. Dùng namespace prefix do bài test tự ánh xạ, không phụ thuộc prefix ngẫu nhiên của response:

```text
Namespace mapping:
    b -> urn:example:billing:v1

/b:invoice/@id                = "INV-42"
/b:invoice/b:status/text()     = "PAID"
/b:invoice/b:total/@currency   = "VND"
/b:invoice/b:total/text()      = "125000"
```

XPath cho phép kiểm tra node cụ thể. **XSD** có thể kiểm tra cấu trúc và kiểu dữ liệu của XML rộng hơn. Tuy vậy, một XML hợp lệ theo XSD vẫn có thể tham chiếu sai hóa đơn hoặc chứa tổng tiền được tính sai. Những quy tắc nghiệp vụ ấy cần test bổ sung.

### Ví dụ kiểm tra XML ở Spring MVC

Khi công cụ contract testing hiện tại chỉ có thể so chuỗi XML hoặc không có matcher XML đủ mạnh, provider có thể giữ contract ở mức request/status/header rồi thêm component test để kiểm tra nội dung thực:

```java
@Test
void paidInvoiceHasRequiredXmlFields() throws Exception {
    MvcResult result = mockMvc.perform(
            get("/invoices/{id}", "INV-42")
                .accept(MediaType.APPLICATION_XML))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_XML))
        .andReturn();

    String xml = result.getResponse()
        .getContentAsString(StandardCharsets.UTF_8);

    assertThat(xml)
        .contains("<status>PAID</status>"); // Minh họa rất đơn giản
}
```

Test `contains` chỉ minh họa cách lấy response; nó có thể bỏ lọt sai namespace, XML không hợp lệ hoặc element nằm sai vị trí. Nếu các điều kiện đó quan trọng, thay assertion cuối bằng **XMLUnit**, XPath hoặc validation với XSD.

Ví dụ nguyên tắc kiểm tra cấu trúc bằng XMLUnit (cần thêm dependency và import tương ứng):

```java
Diff diff = DiffBuilder
    .compare(expectedXml)
    .withTest(actualXml)
    .checkForSimilar()
    .ignoreWhitespace()
    .build();

assertFalse(diff.hasDifferences());
```

`checkForSimilar()` và `ignoreWhitespace()` phải được chọn có chủ đích: chúng thay đổi điều kiện so sánh. Với điều kiện chỉ cần vài trường, một XPath assertion có namespace mapping rõ ràng thường diễn đạt nhu cầu tốt hơn một XML snapshot toàn phần.

### Lưu ý bảo mật khi parse XML

Parser xử lý dữ liệu XML bên ngoài phải được cấu hình để **chặn external entity/DTD khi không cần thiết** nhằm giảm nguy cơ XXE và đọc tài nguyên ngoài ý muốn. Khi tích hợp XPath/XSD trong test, đừng xem fixture không tin cậy là an toàn chỉ vì nó nằm trong môi trường thử nghiệm. Những thiết lập cần thiết tùy parser và thư viện, nên đặt rõ trong cấu hình thử nghiệm và ứng dụng.

## 4. Pact JVM với XML: bảo vệ phần nào?

Pact là công cụ kiểm thử tương tác consumer/provider. Với HTTP, có thể khai báo request, status, header và body phản hồi là văn bản. Ví dụ minh họa khai báo phần XML response bằng Pact JVM DSL:

```java
@Pact(consumer = "invoice-ui", provider = "invoice-service")
RequestResponsePact paidInvoice(PactDslWithProvider builder) {
    String xml = """
        <?xml version="1.0" encoding="UTF-8"?>
        <invoice xmlns="urn:example:billing:v1" id="INV-42">
          <status>PAID</status>
          <total currency="VND">125000</total>
        </invoice>
        """;

    return builder
        .given("invoice INV-42 is paid")
        .uponReceiving("request invoice XML")
        .path("/invoices/INV-42")
        .method("GET")
        .headers(Map.of("Accept", "application/xml"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/xml"))
        .body(xml)
        .toPact();
}
```

Đoạn trên dùng Java text block (Java 15 trở lên), chỉ minh họa interaction; lớp test JUnit còn cần chạy mã consumer với mock server. **Không được suy ra rằng `body(xml)` tự tạo matcher XPath, XSD hay canonical XML.** Cơ chế so khớp XML thực tế phụ thuộc **phiên bản Pact JVM, phiên bản Pact specification và matcher/plugin được cấu hình cho media type đó**.

Cần kiểm tra một cách có chủ đích tại dự án:

1. Consumer test có thực sự gửi `Accept: application/xml` và đọc response?
2. Pact file đã sinh có ghi media type và matching rule mong muốn không?
3. Provider verification với response **đổi namespace hoặc thiếu `status`** có thất bại theo kỳ vọng không?
4. Response chỉ đổi khoảng trắng hoặc prefix namespace có bị coi là breaking change vô lý không?
5. Nếu matcher mặc định không hiểu điều kiện XML cần thiết, có thể dùng plugin/matcher được phiên bản hỗ trợ hoặc thêm test XML ở provider hay không?

Một contract nhận XML thành công với mock server mới chỉ chứng minh client xử lý **mẫu XML**. Provider verification mới kiểm tra ứng dụng thật theo những quy tắc Pact đang có. Test XML bổ sung cần tham gia pipeline nếu những quy tắc cốt lõi chưa được biểu đạt trong Pact.

## 5. Spring Cloud Contract với XML

Spring Cloud Contract có thể mô tả HTTP request/response và sinh provider test cũng như stub. Một contract Groovy DSL đơn giản có thể mang body XML dạng chuỗi:

```groovy
Contract.make {
    request {
        method GET()
        urlPath('/invoices/INV-42')
        headers {
            accept('application/xml')
        }
    }
    response {
        status OK()
        headers {
            contentType('application/xml')
        }
        body('''<invoice xmlns="urn:example:billing:v1" id="INV-42">
            <status>PAID</status>
            <total currency="VND">125000</total>
        </invoice>''')
    }
}
```

Điểm quan trọng là **SCC có thể dùng body ví dụ để sinh test/stub**, nhưng độ chính xác của kiểm tra XML phụ thuộc matcher và tính năng của bản SCC được cấu hình. Body literal không tự bảo đảm XSD validation, so sánh namespace theo ngữ nghĩa hoặc bỏ qua whitespace theo đúng ý consumer. Khi cần XPath matcher, cách khai báo cụ thể cần kiểm tra theo phiên bản được dùng; có thể bổ sung XMLUnit/XPath trong provider component test.

Nếu provider vẫn trả XML hợp lệ nhưng thứ tự element thay đổi, hãy xác định liệu consumer có cần thứ tự đó và XSD có quy định hay không, rồi chọn assertion phản ánh điều ấy. **Tránh sửa hợp đồng chỉ để test xanh nếu thay đổi thực sự phá vỡ client.**

## 6. Multipart/form-data: một body chứa nhiều phần

Multipart là định dạng dùng khi một HTTP request cần gửi **nhiều part**, thường gồm file cùng dữ liệu mô tả. Ví dụ client upload PDF kèm metadata JSON:

```http
POST /documents HTTP/1.1
Content-Type: multipart/form-data; boundary=----demoBoundary42

------demoBoundary42
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"ownerId":"CUS-7","category":"INVOICE"}
------demoBoundary42
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

[đây là các byte PDF, không phải chuỗi literal trong request thật]
------demoBoundary42--
```

Đoạn wire format chỉ để minh họa ranh giới part. Boundary do HTTP client hoặc thư viện tạo; các chuỗi `[đây là ...]` **không** phải payload PDF hợp lệ.

Các điều kiện có thể mang ý nghĩa hợp đồng:

- Request method và URL: `POST /documents`.
- Header tổng: media type `multipart/form-data` kèm boundary hợp lệ.
- Tên part bắt buộc: `metadata` và `file`.
- Media type của part `metadata`: `application/json`.
- Media type của part `file`: `application/pdf` nếu API cam kết chỉ nhận PDF.
- Ý nghĩa filename: file có cần tên, phần mở rộng, giới hạn ký tự hay không.
- Kích thước upload tối đa, số file, part tùy chọn, lỗi khi thiếu part.
- Response khi thành công/thất bại, ví dụ `201 Created` hoặc `415 Unsupported Media Type`.

**Không khóa giá trị `boundary`**, thứ tự header hay tên file ngẫu nhiên chỉ vì fixture chứa các giá trị đó. Boundary có thể thay đổi sau mỗi request. File cũng không nên bị so từng byte nếu hợp đồng chỉ yêu cầu “một PDF hợp lệ”.

### Điểm dễ nhầm ở Content-Type

`Content-Type` của **toàn request** là `multipart/form-data; boundary=...`, trong khi **mỗi part** có thể có media type riêng. File PDF có `Content-Type: application/pdf` ở part `file` không làm thay đổi Content-Type của request ngoài cùng thành `application/pdf`.

Một client gửi JSON và PDF vào cùng request có thể tạo các part theo thứ tự khác nhau. Nếu provider xử lý theo **tên part**, thứ tự xuất hiện thường không phải phụ thuộc nghiệp vụ. Nhưng thứ tự có thể mang nghĩa ở API cho phép nhiều file với cùng tên part và quy định thứ tự xử lý; khi đó cần test rõ.

## 7. MockMvc kiểm tra multipart upload ở Spring Boot

Nếu contract tool không parse được multipart theo yêu cầu, có thể dùng **Spring MVC test** để chứng minh controller nhận các part đúng tên và kiểu. Mã minh họa sau giả định controller nhận `metadata` dưới dạng JSON và `file` là `MultipartFile`.

```java
@Test
void acceptsPdfAndJsonMetadata() throws Exception {
    byte[] pdfFixtureBytes = loadSmallKnownPdfFixture();

    MockMultipartFile metadata = new MockMultipartFile(
        "metadata",
        "",
        "application/json",
        """
        {"ownerId":"CUS-7","category":"INVOICE"}
        """.getBytes(StandardCharsets.UTF_8)
    );

    MockMultipartFile file = new MockMultipartFile(
        "file",
        "invoice.pdf",
        "application/pdf",
        pdfFixtureBytes
    );

    mockMvc.perform(multipart("/documents")
            .file(metadata)
            .file(file))
        .andExpect(status().isCreated())
        .andExpect(jsonPath("$.documentId").isString());
}
```

`loadSmallKnownPdfFixture()` là helper minh họa được dự án định nghĩa; đoạn này không phải một lớp test có thể chạy độc lập. Trong thực tế, kiểm thử provider có thể dùng `@WebMvcTest`, `@SpringBootTest` hoặc kiểm thử qua cổng HTTP tùy mục tiêu.

MockMvc giúp kiểm tra **Spring MVC binding, validation và controller behavior**. Nó không tự xác minh một HTTP client bên ngoài xây dựng boundary/streaming đúng trong điều kiện mạng thật. Nếu lỗi thuộc đường truyền hoặc proxy, thêm kiểm thử HTTP thực tế qua server và client phù hợp.

### Phải kiểm tra cả trường hợp lỗi

Một endpoint upload có thể quy định:

| Request | Response mong đợi | Nội dung cần kiểm tra |
|---|---|---|
| Đủ part và PDF hợp lệ | `201 Created` | Có ID tài liệu |
| Thiếu `file` | `400 Bad Request` hoặc mã lỗi đã thỏa thuận | Response lỗi có cấu trúc mà consumer xử lý |
| `file` sai loại | `415 Unsupported Media Type` hoặc mã xác thực thực tế | API từ chối đúng cách |
| File vượt giới hạn | `413 Payload Too Large` hoặc mã được API quy định | Không để request làm cạn tài nguyên |
| JSON metadata sai | `400` hoặc `422` theo contract | Nội dung lỗi có thể xử lý |
| Upload có filename chứa ký tự đặc biệt | Theo quy tắc chấp nhận filename | Không giả định filename là đường dẫn an toàn |

Bảng là **những lựa chọn thiết kế**, không khẳng định Spring tự động trả đúng các status đó trong mọi cấu hình. Mã lỗi thực tế cần được API cam kết và kiểm thử rõ, nhất là các exception handler và giới hạn multipart do container xử lý.

## 8. Pact và multipart: giới hạn phải kiểm chứng theo phiên bản

Với Pact, HTTP interaction hoạt động tốt cho các thành phần phổ biến của request/response. Nhưng `multipart/form-data` có nhiều đặc thù: boundary sinh động, các part có header riêng, nội dung có thể là byte không phải UTF-8, phần file có thể rất lớn.

**Không nên mặc định** mọi phiên bản Pact JVM có matcher multipart nhận diện part theo tên, so metadata JSON theo cấu trúc và xác minh byte file. Một dự án có thể cần matcher hoặc plugin hỗ trợ media type tương ứng; dự án khác chỉ có khả năng mô tả raw body hay header rồi bổ sung Spring integration test.

Cách triển khai phù hợp:

1. Xác định phiên bản Pact JVM, Pact spec và plugin mà dự án đang dùng.
2. Tạo một tương tác upload nhỏ với file fixture xác định.
3. Kiểm tra Pact file sinh ra: nó lưu **kiểu dữ liệu nào**, có matching rules cho part hay chỉ có raw body?
4. Cho provider verification chạy với request có **boundary khác**, filename khác hoặc thay đổi byte nhưng vẫn hợp lệ, xem rule có phản ánh ý định không.
5. Nếu không diễn đạt được quy tắc quan trọng, giữ contract cho phần HTTP/metadata đáp ứng được và thêm integration test multipart tại provider/consumer.

Không nên nhét file PDF lớn thành chuỗi giả trong Pact và coi test pass là bằng chứng rằng provider nhận được file thật. **Tránh hợp đồng so byte toàn bộ nếu consumer không phụ thuộc các byte đó**, đặc biệt khi metadata PDF có timestamp hoặc ID được sinh tự động.

### Lựa chọn thay thế: kiểm tra metadata qua API sau upload

Giả sử workflow gồm:

```text
POST /documents          -> 201, trả documentId
GET /documents/{id}      -> metadata JSON
GET /documents/{id}/content -> file PDF
```

Nếu công cụ hiện tại xử lý JSON tốt hơn multipart, nhóm có thể dùng contract test để bảo vệ các endpoint metadata và kết quả upload ở mức HTTP, đồng thời viết test tích hợp cho multipart thật và nội dung PDF. Điều này vẫn cần bao phủ **tương tác upload tại ranh giới** bằng một kiểm thử thích hợp; chỉ kiểm tra API metadata không chứng minh upload hoạt động.

## 9. Spring Cloud Contract với multipart và stub

SCC có cơ chế DSL cho HTTP contract và tùy phiên bản có hỗ trợ mô tả multipart/request file. Nhưng cách khai báo named part, filename, content và cách sinh WireMock stub/test có thể thay đổi theo phiên bản; không nên lấy một đoạn DSL của bản khác để mặc định chạy được trong dự án.

Để minh họa **thỏa thuận cần đặc tả**, có thể viết một bản phác thảo ngữ nghĩa trước khi chuyển sang DSL thực:

```yaml
# Minh họa yêu cầu, KHÔNG phải cú pháp SCC chạy trực tiếp.
request:
  method: POST
  path: /documents
  mediaType: multipart/form-data
  requiredParts:
    metadata:
      mediaType: application/json
      requiredFields: [ownerId, category]
    file:
      mediaType: application/pdf
      minBytes: 1
      maxBytes: 5242880
response:
  status: 201
  requiredFields: [documentId]
```

Bản phác thảo này giúp hai bên thống nhất tiêu chí trước khi chọn DSL hoặc matcher thực tế của SCC. Nếu generator không diễn đạt được `maxBytes` hay nội dung file hợp lệ, phần đó phải được bảo vệ bằng kiểm thử Spring MVC/HTTP bổ sung.

Với **stub**, nên dùng file fixture nhỏ, có thể dự đoán và có giấy phép phù hợp. Stub trả response hoặc mô phỏng hành vi theo hợp đồng; nó **không chứng minh provider thật xử lý byte multipart đúng**. Bằng chứng đó đến từ provider verification phù hợp và các integration/component test cho multipart mà pipeline phải chạy.

## 10. Dữ liệu nhị phân: từ một payload đến byte thực

Ví dụ download PDF:

```http
GET /documents/DOC-42/content HTTP/1.1
Accept: application/pdf
```

Response có thể gồm:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"

[binary PDF bytes]
```

Một HTTP client không nên giải mã trực tiếp PDF thành chuỗi UTF-8 rồi so bằng text assertion. Các byte như `0x00`, `0xFF` có thể không biểu diễn thành ký tự hợp lệ. Hãy dùng `byte[]` hoặc stream khi cần so nội dung.

Những thuộc tính cần xem xét độc lập:

- **Media type:** ví dụ `application/pdf`, `image/png` hoặc `application/octet-stream`.
- **Kích thước:** rỗng/không rỗng, giới hạn tối đa, hoặc độ dài chính xác nếu có lý do.
- **Magic bytes:** dấu hiệu định dạng file (chẳng hạn `%PDF-` đối với PDF).
- **Nội dung thật:** thư viện đọc PDF/ảnh có mở được không; số trang, kích thước ảnh hoặc cấu trúc ZIP phù hợp không.
- **Định danh:** file có tương ứng đúng `documentId` hoặc quyền truy cập của người gọi không.
- **Tính toàn vẹn:** hash/checksum nếu consumer yêu cầu chính xác cùng nội dung byte.

**`Content-Type: application/pdf` không đủ chứng minh body là PDF hợp lệ**; client có thể nhận HTML lỗi được dán nhãn PDF. Ngược lại, chỉ dựa vào extension `.pdf` do người dùng cung cấp cũng không đảm bảo byte thực tế là PDF.

### Minh họa kiểm tra byte với MockMvc

```java
@Test
void downloadsPdfBytes() throws Exception {
    MvcResult result = mockMvc.perform(
            get("/documents/{id}/content", "DOC-42")
                .accept(MediaType.APPLICATION_PDF))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_PDF))
        .andReturn();

    byte[] actual = result.getResponse().getContentAsByteArray();

    assertTrue(actual.length > 5);

    byte[] pdfPrefix = "%PDF-".getBytes(StandardCharsets.US_ASCII);
    assertArrayEquals(
        pdfPrefix,
        Arrays.copyOf(actual, pdfPrefix.length)
    );
}
```

Test này xác minh response có media type PDF và bắt đầu bằng magic bytes thường gặp. **Nó chưa chứng minh PDF toàn vẹn hoặc đọc được**. Khi nghiệp vụ cần, dùng parser PDF trong test để mở tài liệu và kiểm tra cấu trúc, trang, thông tin mong đợi hoặc chữ ký phù hợp.

Chỉ dùng exact byte equality khi có cam kết nội dung byte không đổi, ví dụ download chính file đã upload mà không qua xử lý. PDF được render lại có thể khác byte vì timestamp, metadata hoặc thứ tự object, dù hiển thị tương đương.

## 11. Hash, base64, kích thước và việc so khớp nhị phân

### Hash có ý nghĩa trong điều kiện nào?

Nếu consumer yêu cầu tệp tải xuống **giống nguyên byte** với tệp upload, có thể kiểm tra:

```java
byte[] uploaded = knownFixtureBytes;
byte[] downloaded = downloadFromProvider("DOC-42");

MessageDigest digest = MessageDigest.getInstance("SHA-256");

assertArrayEquals(
    digest.digest(uploaded),
    digest.digest(downloaded)
);
```

Ví dụ chỉ minh họa thao tác so hash, chưa gồm code upload và download. Cần chắc rằng API cam kết trả byte nguyên bản. Nếu provider tái mã hóa ảnh, nén lại, thêm metadata hoặc ký số tài liệu, so SHA-256 có thể fail dù consumer nhận được file hợp lệ.

Hash giúp kiểm tra tính toàn vẹn trong tình huống so sánh hai dữ liệu biết trước, nhưng không thay thế xác thực nguồn, chữ ký số hoặc kiểm tra quyền truy cập.

### Base64 không tự biến dữ liệu nhị phân thành JSON contract đơn giản

Một API có thể trả:

```json
{
  "fileName": "invoice.pdf",
  "contentBase64": "JVBERi0xLjQK..."
}
```

Base64 là **cách mã hóa byte thành văn bản**, không phải nội dung file đã được kiểm chứng. Một matcher “`contentBase64` là chuỗi” có thể chấp nhận chuỗi không giải mã được, dữ liệu thiếu byte hoặc file sai loại. Nếu consumer cần PDF hợp lệ, test phải **decode và kiểm tra**.

Khi payload được gửi raw theo `application/pdf`, không nên sửa giao diện chỉ để tiện lưu JSON trong hợp đồng. Chọn công cụ hoặc kiểm thử phù hợp với giao thức thật.

### Content-Length và chunking

`Content-Length` có thể hữu ích khi giao thức hoặc consumer yêu cầu kích thước xác định. Nhưng HTTP cũng cho phép truyền theo cơ chế không công bố trước độ dài ở header trong một số trường hợp. Nếu consumer chỉ cần đọc stream hoàn chỉnh, việc bắt buộc `Content-Length` luôn bằng một số cố định thường là ràng buộc thừa.

Kích thước và cách truyền tải là hai khía cạnh khác nhau: test cần quyết định đang kiểm tra **độ dài dữ liệu thực tế** hay **cơ chế HTTP gửi dữ liệu**.

## 12. Range request, streaming và file lớn

Với API phục vụ ảnh, video hoặc tệp lớn, consumer có thể dùng `Range`:

```http
GET /documents/DOC-42/content HTTP/1.1
Range: bytes=0-1023
```

Provider có thể trả `206 Partial Content` cùng `Content-Range` và đoạn byte tương ứng nếu API hỗ trợ range. Đây là **hợp đồng HTTP riêng**, khác với một `GET` toàn phần trả `200`.

Nếu range là yêu cầu của consumer, cần kiểm tra:

1. Provider có xử lý header `Range` đúng dạng đã cam kết không?
2. Status và các header liên quan có đúng không?
3. Byte trả về có tương ứng đoạn requested không?
4. Trường hợp range không hợp lệ được phản hồi như thế nào?
5. Client có ghép hoặc sử dụng từng phần dữ liệu đúng không?

Không phải mọi framework hay contract matcher tự mô phỏng tốt streaming, backpressure, timeout hay proxy buffer. Những vấn đề này cần thêm HTTP integration test hoặc kiểm thử vận hành với dữ liệu và kích thước phù hợp. **Không nhúng file nhiều MB vào Pact/stub chỉ để mô phỏng tải nặng**; điều đó làm test chậm và không trực tiếp kiểm tra hành vi truyền tải thực tế.

## 13. So sánh khả năng của Pact, Pact Broker, SCC và kiểm thử Spring

| Khả năng cần kiểm tra | Pact JVM | Pact Broker | Spring Cloud Contract | Kiểm thử Spring/HTTP bổ sung |
|---|---|---|---|---|
| HTTP method, path, status, header | Khả năng cốt lõi của interaction HTTP | Lưu/điều phối kết quả, không tự gửi HTTP request | Mô tả contract, sinh test/stub | MockMvc, WebTestClient, RestAssured hoặc HTTP client |
| XML body dạng văn bản | Có thể khai báo body; mức matching tùy phiên bản/matcher | Không parse XML để xác minh thay provider | Có thể đưa body mẫu; mức matching tùy DSL/version | XMLUnit, XPath, XSD |
| XML namespace, thứ tự node, schema | Phải kiểm tra khả năng matcher/plugin cụ thể | Không thay vai trò validator | Cần matcher thích hợp hoặc bổ sung test | Validator/parser XML chuyên dụng |
| Multipart part, filename, content type từng part | Phụ thuộc phiên bản/plugin; không mặc định đủ | Không đọc/parse multipart | Tùy DSL và generator phiên bản | MockMvc multipart/HTTP integration |
| Byte file, checksum, định dạng PDF/ảnh | Có thể biểu đạt một số dữ liệu; không tự hiểu mọi định dạng | Không kiểm tra tính hợp lệ file | Stub/test có giới hạn theo loại body/version | Byte assertion, hash, parser file |
| Tương thích consumer/provider version | Publish interaction/verification | Lưu hợp đồng, kết quả và hỗ trợ quyết định triển khai | Dựa vào version contract/stub và CI do dự án tổ chức | Không tự biết ma trận version |
| Hiệu năng/streaming và file cực lớn | Không phải trọng tâm | Không | Không phải trọng tâm | Integration/load test chuyên dụng |

Cột “tùy phiên bản” là một **yêu cầu xác minh khả năng thực tế**: chỉ nên hứa kiểm tra XML/multipart/binary nếu có bài test chứng minh matcher hoạt động trong dependency và runtime của dự án. Nhiều công cụ có thể mở rộng bằng plugin hoặc thư viện so khớp, nhưng sự tồn tại của plugin không đồng nghĩa dự án đã cài và cấu hình nó.

## 14. Phối hợp consumer và provider khi dữ liệu không phải JSON

### Consumer chịu trách nhiệm

- Mô tả request mà client thực gửi: `Accept`, `Content-Type`, part name, query, filename hoặc byte format cần thiết.
- Quyết định khác biệt nào thực sự ảnh hưởng đến cách client xử lý; đừng ép exact byte khi consumer chỉ cần XML cùng ý nghĩa.
- Viết consumer test qua mock/stub trong phạm vi công cụ diễn đạt được.
- Bổ sung kiểm thử client thực sự parse XML, encode multipart hoặc đọc stream khi mock đơn giản chưa bao phủ.
- Publish hợp đồng theo **consumer version cụ thể** nếu dùng Pact Broker.

### Provider chịu trách nhiệm

- Chuẩn bị dữ liệu xác định cho XML response, upload multipart và download binary.
- Chạy provider verification với ứng dụng thật và contract của consumer liên quan.
- Thêm component/integration test cho những điều công cụ contract chưa thể hiện đủ: XPath/XSD, tên part, giới hạn file, parser PDF hoặc checksum.
- Kiểm tra các kịch bản lỗi như thiếu part, sai content type, file vượt giới hạn, tài liệu không tồn tại và không có quyền.
- Publish kết quả verification theo **provider version cụ thể**.

### Hai bên phối hợp

- Thống nhất format, schema, namespace, media type, tên part, versioning và chính sách thay đổi.
- Ghi rõ điều kiện nào nằm trong Pact/SCC và điều kiện nào nằm trong kiểm thử bổ sung.
- Khi CI đỏ, xác định đó là vi phạm giao diện, fixture sai, cấu hình plugin thiếu hay một thay đổi tương thích bị matcher quá chặt.
- Chỉ kết luận một tổ hợp version tương thích khi những kiểm thử liên quan đã chạy với phiên bản đúng và có kết quả truy vết.

## 15. Cô lập fixture cho XML, multipart và file nhị phân

Các payload phức tạp dễ làm kiểm thử chập chờn nếu fixture không ổn định:

- **XML:** tránh timestamp hiện tại, ID phát sinh ngẫu nhiên, namespace/prefix do serializer thay đổi nếu hợp đồng không cần khóa chúng; khi so text, thống nhất charset và newline.
- **Multipart:** không khóa boundary do client sinh; dùng part name cố định, file fixture nhỏ và metadata có giá trị xác định; dọn tài liệu đã upload sau test.
- **Binary:** dùng file kiểm thử có nguồn gốc rõ ràng, kích thước nhỏ và biết trước đặc điểm; đừng nhúng tài liệu thật chứa dữ liệu cá nhân vào repository hoặc artifact.
- **Provider state:** tạo hoặc reset bản ghi tương ứng `INV-42`/`DOC-42` trước mỗi tương tác; tách test chạy song song theo ID, thư mục lưu trữ hoặc bucket/schema dành riêng.
- **Cleanup:** bảo đảm dọn file trên disk/object storage và các record database; lưu ý transaction test không tự rollback file ngoài database hay request xử lý ở thread/tiến trình khác.

Ví dụ, nếu download endpoint trả PDF chứa timestamp ký lúc chạy test, một test checksum exact có thể fail liên tục dù tài liệu hợp lệ. Cách xử lý là **cố định clock trong test** khi byte exact là yêu cầu thực, hoặc chuyển sang kiểm tra điều kiện ngữ nghĩa phù hợp nếu byte exact không cần thiết.

## 16. Những thay đổi nào có thể phá vỡ tích hợp?

| Thay đổi | Khả năng ảnh hưởng | Kiểm thử nên phát hiện |
|---|---|---|
| Đổi XML namespace URI mà consumer dùng XPath có namespace | Có thể breaking | XPath/structural matcher và provider verification phù hợp |
| Chỉ đổi XML namespace prefix, giữ URI và cấu trúc | Thường tương thích với parser hiểu namespace | Không nên fail chỉ vì so text quá chặt |
| Xóa element XML bắt buộc | Breaking với consumer đang dùng | Matcher/XML schema/XPath |
| Thêm element XML tùy chọn | Có thể tương thích, tùy XSD/parser của consumer | Consumer test và validation phù hợp |
| Đổi part `file` thành `document` | Có thể breaking do tên part sai | Multipart contract hoặc Spring integration test |
| Đổi boundary multipart ngẫu nhiên | Thông thường tương thích | Không khóa exact boundary |
| `Content-Type` part file từ PDF sang JPEG | Breaking nếu consumer chỉ hỗ trợ PDF | Kiểm tra media type và file parser |
| File download là HTML lỗi nhưng header ghi `application/pdf` | Breaking | Kiểm tra magic bytes/parser file |
| Tái render PDF làm checksum đổi nhưng vẫn đọc được | Tùy hợp đồng byte-identical | Chọn kiểm tra byte hay ngữ nghĩa cho đúng |
| Bỏ hỗ trợ HTTP Range mà consumer dùng streaming | Breaking | Kiểm thử `Range`, `206`, byte range |

Điều quyết định là **consumer phụ thuộc vào cái gì và pipeline thực sự đang xác minh điều gì**, không chỉ là “payload có khác chuỗi mẫu hay không”.

## 17. Tình huống thực hành: thiết kế bộ kiểm thử cho upload hóa đơn

Một consumer `invoice-portal` cần thực hiện:

1. Upload PDF cùng metadata JSON qua `POST /documents`.
2. Nhận `201` với `documentId`.
3. Gọi `GET /documents/{id}` để đọc metadata JSON.
4. Gọi `GET /documents/{id}/content` để download PDF nguyên byte mà nó vừa upload.

Yêu cầu nghiệp vụ:

- Part `metadata` bắt buộc là JSON có `ownerId` và `category`.
- Part `file` bắt buộc; chỉ nhận PDF tối đa 5 MiB.
- Response trả `documentId` là chuỗi khác rỗng.
- File download phải đúng byte của file được upload trong kịch bản này.

### Thiết kế bộ kiểm thử có chủ đích

| Kỳ vọng | Bằng chứng |
|---|---|
| Endpoint, status và JSON ID đúng | Pact/SCC contract nếu biểu đạt được; consumer test và provider verification |
| Tên part, media type và metadata JSON đúng | Multipart-aware matcher khi đã được xác minh; nếu chưa có thì Spring MVC/HTTP integration test |
| File vượt 5 MiB bị từ chối | Integration test kích thước giới hạn và exception handler |
| Metadata JSON sai schema bị từ chối | Validation/component test |
| Download đúng file | Upload/download integration test dùng fixture; so `byte[]` hoặc SHA-256 |
| Consumer xử lý lỗi upload/download | Consumer test với response lỗi hoặc stub phù hợp |
| Hai phiên bản triển khai tương thích | Pact Broker `can-i-deploy` nếu đã publish contract/verification đúng version; kết hợp cổng CI cho test tích hợp |

Khi chỉ có Pact matchers HTTP/JSON cơ bản, **không cần giả vờ rằng Pact đã kiểm chứng toàn bộ nội dung PDF**. Dùng Pact cho ranh giới mà nó biểu đạt được và thêm test thành phần để giữ đúng cam kết nhị phân.

### Câu hỏi tự kiểm tra

1. Boundary trong request multipart thay đổi nhưng tên part và nội dung vẫn đúng. Có phải breaking change? **Thông thường không**; boundary là chi tiết đóng gói do client sinh.
2. Response XML đổi prefix `b` thành `inv` nhưng vẫn cùng namespace URI. Có chắc phải fail? **Không**; với consumer hiểu namespace, prefix khác có thể tương đương, còn exact string comparison sẽ gây sai lệch.
3. API trả `Content-Type: application/pdf` nhưng byte đầu là `<html>`. Có đủ bảo đảm file PDF chưa? **Không**; cần kiểm tra byte/parse file.
4. Stub SCC trả được file mẫu, provider thật vẫn chưa được xác minh. Đã đủ kết luận tương thích chưa? **Chưa**; cần provider verification và test bổ sung cho các điều kiện không được stub/test sinh ra kiểm tra.
5. Consumer cần file download giống nguyên byte file đã upload. Nên kiểm tra header hay checksum? **Cả hai nếu có ích**, nhưng checksum/byte comparison mới bảo vệ tính đồng nhất nội dung.
6. Pact Broker có tự parse XML hay multipart để bảo đảm provider tương thích không? **Không**; Broker điều phối hợp đồng, version và kết quả verification do hệ thống test cung cấp.

## 18. Checklist áp dụng vào dự án Java/Spring

- [ ] Xác định nội dung giao diện cần bảo vệ: HTTP envelope, cấu trúc payload, dữ liệu hoặc byte exact.
- [ ] Với XML, thống nhất namespace, schema, thứ tự element, whitespace/encoding nào quan trọng.
- [ ] Với Pact/SCC, kiểm tra **matching rules thực tế** và version/plugin đang dùng trước khi khẳng định hỗ trợ XML nâng cao.
- [ ] Với multipart, định nghĩa tên part, media type từng part, filename, kích thước và response lỗi; không khóa boundary ngẫu nhiên.
- [ ] Có bài kiểm thử Spring MVC/HTTP thật cho upload nếu contract tool chưa parse multipart đủ yêu cầu.
- [ ] Với binary, dùng `byte[]`/stream, xác nhận media type và định dạng; chỉ so checksum khi byte identical là cam kết.
- [ ] Không dùng JSON/base64/string placeholder để thay thế dữ liệu file thật trong test mà không có bằng chứng bổ sung.
- [ ] Tách bằng chứng của consumer test, provider verification, schema/file validator và business test.
- [ ] Cô lập fixture, storage, clock và provider state, hỗ trợ cleanup và chạy song song.
- [ ] Đưa những kiểm thử bổ sung bắt buộc vào CI, publish version/verification đúng và đánh giá khả năng triển khai của tổ hợp phiên bản liên quan.

**Ghi nhớ:** XML, multipart và dữ liệu nhị phân vẫn là giao diện HTTP có thể kiểm thử hợp đồng, nhưng **độ sâu của phép xác minh phụ thuộc khả năng thực của công cụ và matcher đã cấu hình**. Pact giúp xác minh tương tác consumer/provider, Pact Broker quản lý hợp đồng và bằng chứng tương thích theo phiên bản, còn Spring Cloud Contract giúp sinh test/stub từ đặc tả. Khi công cụ chưa đủ khả năng hiểu một format hoặc tính chất byte, hãy bổ sung XML validation, multipart integration test hoặc kiểm tra file nhị phân trong pipeline để bảo vệ đúng điều consumer cần.
