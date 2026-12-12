# Quy tắc động bằng biểu thức chính quy

Trong kiểm thử hợp đồng HTTP, không phải mọi giá trị đều cố định. ID đơn hàng được sinh sau khi lưu cơ sở dữ liệu, mã tương quan thay đổi theo từng request, ngày giờ có thể khác nhau ở mỗi lần chạy và token theo định dạng riêng không thể ghi cứng vào test. Nếu hợp đồng yêu cầu một giá trị chính xác ở mọi lần chạy, provider verification dễ thất bại giả; nếu cho phép bất kỳ giá trị nào, hợp đồng lại quá lỏng và không phát hiện lỗi thực sự.

**Biểu thức chính quy (regular expression, regex)** giải quyết một phần bài toán: thay vì đòi hỏi chuỗi chính xác, hợp đồng kiểm tra chuỗi có tuân theo *mẫu cú pháp* đã thống nhất hay không. Trong Spring Cloud Contract (SCC), regex có thể được khai báo ở DSL HTTP để tạo **request matching rule cho stub** và **response assertion cho test phía provider**. Cách khai báo ở phía consumer và phía producer khác nhau; hiểu đúng chiều là yếu tố quyết định để không vô tình kiểm tra sai thứ cần kiểm tra.

Bài học thuộc chương **DSL hợp đồng HTTP** của module thực hành contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Ta tập trung vào regex trong HTTP contract DSL, có so sánh với Pact khi cần, đồng thời kết nối các quy tắc này với sinh stub, xác minh provider, cô lập dữ liệu và CI/CD.

## 1. Kết quả mong đợi

Sau bài này, bạn cần có khả năng:

1. Phân biệt giá trị cố định, giá trị động và dữ liệu mà regex *không nên* kiểm tra.
2. Viết regex ràng buộc định dạng cho path, header và trường JSON.
3. Giải thích chiều kiểm tra của `consumer(...)`, `producer(...)` và `$(...)` trong Spring Cloud Contract.
4. Tạo hợp đồng HTTP có mẫu request động và response động, đồng thời hiểu khác biệt giữa stub và generated provider test.
5. Dùng `bodyMatchers` và `byRegex` đúng mục đích, biết khi nào nên dùng `byType`.
6. Tránh regex quá rộng, sai escaping, sai kiểu JSON hoặc vô tình chấp nhận dữ liệu bất hợp lệ.
7. Chẩn đoán mismatch từ stub/verification và gắn bài test với phiên bản artifact được phát hành.

## 2. Khi nào dùng regex, khi nào so khớp chính xác?

Xét API tạo đơn hàng:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "CUS-0042",
  "quantity": 2,
  "requestId": "REQ-482991"
}
```

Response minh họa:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "ORD-108572",
  "status": "ACCEPTED",
  "createdAt": "2026-12-12T12:30:45Z"
}
```

Một số trường cần kiểm tra khác nhau:

| Trường | Tính chất | Cách khớp nên cân nhắc |
|---|---|---|
| HTTP method `POST` | Cố định | Equality |
| Path `/api/orders` | Cố định | Equality |
| `quantity` | Giá trị nghiệp vụ hoặc số hợp lệ | Equality nếu case cụ thể; type/range test nếu yêu cầu khác |
| `requestId` | Thay đổi mỗi lần gọi nhưng có quy tắc định dạng | Regex `REQ-[0-9]{6}` |
| `orderId` | Do provider sinh | Regex `ORD-[0-9]{6}` |
| `status` | Tập giá trị nghiệp vụ hữu hạn | Equality `ACCEPTED` hoặc matcher liệt kê hợp lệ |
| `createdAt` | Thời điểm động | Regex cú pháp ngày giờ; thêm kiểm tra ngữ nghĩa ở test khác |

Regex **không phải lựa chọn mặc định cho mọi trường**. Nếu consumer yêu cầu chính xác `status = ACCEPTED`, chuyển thành `[A-Z]+` làm mất ràng buộc nghiệp vụ. Nếu số lượng phải đúng `2` trong interaction, dùng `[0-9]+` cũng làm hợp đồng bớt chính xác mà không mang lại lợi ích.

Nguyên tắc: **giữ chính xác các giá trị mang nghĩa nghiệp vụ; chỉ nới lỏng các giá trị thực sự biến thiên và vẫn cần ràng buộc định dạng**.

## 3. Regex thực sự kiểm tra điều gì?

Regex kiểm tra cấu trúc chuỗi ký tự, không tự bảo đảm giá trị hợp lệ về nghiệp vụ.

Ví dụ mẫu:

```regex
^ORD-[0-9]{6}$
```

Có ý nghĩa:

- `^`: bắt đầu chuỗi.
- `ORD-`: tiền tố bắt buộc.
- `[0-9]`: một chữ số ASCII từ 0 đến 9.
- `{6}`: đúng sáu chữ số.
- `$`: kết thúc chuỗi.

| Giá trị | Kết quả với mẫu trên |
|---|---|
| `ORD-123456` | Khớp |
| `ORD-000001` | Khớp |
| `ORD-12345` | Không khớp |
| `ORD-1234567` | Không khớp |
| `ord-123456` | Không khớp vì phân biệt hoa/thường |
| `XORD-123456` | Không khớp |
| `ORD-12A456` | Không khớp |
| `ORD-123456\n` | Cần thận trọng: cách diễn giải cuối chuỗi của engine có thể khác; dùng full-string matcher phù hợp |

Mẫu này **không chứng minh** ID có tồn tại trong database, là duy nhất, thuộc đúng khách hàng hay có quyền truy cập. Những điều đó cần kiểm thử nghiệp vụ và bảo mật khác.

### Đối chiếu regex với matching theo kiểu

| Cơ chế | Ý định |
|---|---|
| Equality | Phải là đúng giá trị mẫu |
| Type matcher | Chấp nhận các giá trị cùng kiểu, thường không ràng buộc format chi tiết |
| Regex matcher | Chấp nhận chuỗi đúng cấu trúc đã khai báo |
| Predicate/business assertion | Kiểm tra nội dung hợp lệ theo luật nghiệp vụ, ví dụ thời gian nằm trong khoảng |
| Schema validation | Kiểm tra nhiều quy tắc về kiểu, presence, null, chiều dài, pattern… tùy schema |

Regex hữu ích cho ID, mã truy vết, định dạng văn bản; không nên dùng để thay thế tất cả validation.

## 4. Hai phía của Spring Cloud Contract: consumer và producer

Trong Spring Cloud Contract DSL, tên `consumer` và `producer` chỉ **vai trò trong tương tác**, không chỉ tên repository hiện tại.

- **Consumer:** ứng dụng gửi request và sử dụng response. Stubs được tạo ra để phục vụ consumer tests.
- **Producer:** ứng dụng provider nhận request và tạo response. Generated provider tests xác minh ứng dụng provider thực.

Điều quan trọng nhất là **một trường có thể được biểu diễn bằng hai cách khác nhau ở hai phía**.

| Vị trí trong contract | Consumer side thường cần | Producer side thường cần |
|---|---|---|
| Request body/path/header | Matcher chấp nhận input từ consumer gửi tới stub | Giá trị cụ thể để generated provider test gửi tới provider |
| Response body/header | Giá trị cụ thể để stub trả về cho consumer | Matcher kiểm tra response thực của provider |
| Giá trị cố định | Thường giống nhau ở hai phía | Thường giống nhau ở hai phía |

Từ đó, quy tắc thực hành:

- Trong **request**, regex thường ở `consumer(regex(...))`; giá trị cụ thể ở `producer('...')`.
- Trong **response**, giá trị cụ thể cho stub thường ở `consumer('...')`; regex xác minh provider thường ở `producer(regex(...))`.

DSL cho phép dùng `$(consumer(...), producer(...))` hoặc biến thể `value(...)` ở những phiên bản/cách khai báo phù hợp. Phải kiểm tra cú pháp theo phiên bản SCC của dự án; ý nghĩa hai chiều mới là điểm cốt lõi.

## 5. Ví dụ Groovy DSL: request và response cùng có trường động

Đây là một contract HTTP minh họa hoàn chỉnh theo phong cách Spring Cloud Contract Groovy DSL:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Tao don hang voi request ID dong"

    request {
        method POST()
        url "/api/orders"
        headers {
            contentType(applicationJson())
        }
        body(
            customerId: "CUS-0042",
            quantity: 2,
            requestId: $(
                consumer(regex("REQ-[0-9]{6}")),
                producer("REQ-482991")
            )
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: $(
                consumer("ORD-108572"),
                producer(regex("ORD-[0-9]{6}"))
            ),
            status: "ACCEPTED"
        )
    }
}
```

Ý định của contract:

1. Khi consumer test gọi **stub**, body request chứa `requestId` theo định dạng `REQ-xxxxxx` là phù hợp, không nhất thiết là `REQ-482991`.
2. Khi **generated provider test** chạy, nó có một request mẫu cụ thể `REQ-482991` để gửi đến ứng dụng provider.
3. Khi stub trả response, consumer nhận một ví dụ xác định `ORD-108572`.
4. Khi provider thật trả response, `orderId` có thể thay đổi, nhưng phải khớp `ORD-[0-9]{6}`.
5. `status` vẫn phải là `ACCEPTED`, không được nới lỏng bằng regex.

**Quan trọng:** các khối `consumer(...)` và `producer(...)` không có nghĩa cùng một interaction bắt buộc thực thi đồng thời hai giá trị. Chúng phục vụ hai hướng sinh artifact/test khác nhau: mock/stub phía consumer và test xác minh implementation phía provider.

### Tại sao phải có ví dụ cụ thể?

Regex mô tả tập giá trị hợp lệ; giá trị ví dụ được dùng trong phần cần gửi/trả một message HTTP cụ thể. Ví dụ phải **phù hợp với regex**. Nếu khai báo regex `REQ-[0-9]{6}` nhưng sample `REQ-42`, test/stub có thể tạo ra tình huống tự mâu thuẫn.

## 6. Từ DSL tới hành vi thực tế

Hãy đi qua hai luồng.

### Luồng A — Consumer chạy test với stub

Consumer gọi HTTP client thật của mình tới stub server:

```http
POST /api/orders
Content-Type: application/json

{"customerId":"CUS-0042","quantity":2,"requestId":"REQ-314159"}
```

Nếu stub matching rule nhận đúng request, nó trả response đã được cấu hình:

```json
{
  "orderId": "ORD-108572",
  "status": "ACCEPTED"
}
```

Consumer test kiểm tra mapping, deserialization và hành vi của consumer code với response đó. Nó không chứng minh provider đã tạo ID thực từ database.

### Luồng B — Provider chạy generated verification test

Generated test gửi request mẫu:

```http
POST /api/orders
Content-Type: application/json

{"customerId":"CUS-0042","quantity":2,"requestId":"REQ-482991"}
```

Provider thật có thể trả:

```json
{
  "orderId": "ORD-902104",
  "status": "ACCEPTED"
}
```

Test nên PASS vì `ORD-902104` khớp regex. Nếu provider trả:

```json
{
  "orderId": "902104",
  "status": "ACCEPTED"
}
```

Test phải FAIL vì thiếu tiền tố. Nếu provider trả `status: REJECTED`, test cũng phải FAIL vì vi phạm equality, dù `orderId` có đúng format.

## 7. Quy tắc động trong request: không biến provider test thành random test

Với request, mục đích thường là để **stub chấp nhận nhiều request hợp lệ** trong khi **provider test gửi một giá trị mẫu ổn định**.

Ví dụ request có mã kho:

```groovy
body(
    warehouseCode: $(
        consumer(regex("WH-[A-Z]{2}-[0-9]{3}")),
        producer("WH-HN-007")
    ),
    sku: "SKU-42"
)
```

Stub có thể chấp nhận `WH-HCM-123` không? **Không**, vì regex chỉ cho hai chữ cái sau `WH-`. Nó chấp nhận `WH-HN-007` hoặc `WH-SG-123` nếu các phần còn lại phù hợp.

Nếu nghiệp vụ cho phép mã kho hai hoặc ba chữ cái, cần thiết kế regex thật sự theo miền dữ liệu, chẳng hạn `WH-[A-Z]{2,3}-[0-9]{3}`. Không sửa bằng `.*` chỉ để làm test xanh.

Generated provider test vẫn gửi `WH-HN-007`. Vì vậy, nếu muốn bảo đảm nhiều biến thể request đều được provider chấp nhận, cần thêm interaction hoặc provider unit/integration tests với các case đại diện. Một test gửi đúng một sample không chứng minh provider chấp nhận toàn bộ tập input mà stub cho phép.

## 8. Quy tắc động trong response: bắt đúng contract, không bắt cứng dữ liệu

Response provider thường chứa:

- Resource ID mới.
- Timestamp tạo/cập nhật.
- Correlation ID.
- URI của resource.
- Reference number hoặc transaction code.

Nếu contract ghi cố định ID, generated provider test sẽ phụ thuộc fixture hoặc sequence ID. Regex giúp tránh phụ thuộc không cần thiết.

Ví dụ:

```groovy
response {
    status CREATED()
    headers {
        contentType(applicationJson())
    }
    body(
        orderId: $(
            consumer("ORD-108572"),
            producer(regex("ORD-[0-9]{6}"))
        ),
        status: "ACCEPTED"
    )
}
```

Ý nghĩa:

- Consumer test vẫn nhận example cụ thể trong stub response.
- Provider test không cần dự đoán ID trước.
- Prefix và số chữ số được bảo vệ.
- Enum status vẫn được kiểm tra chính xác.

Không dùng regex nếu ID phải bằng một giá trị đã biết theo provider state, ví dụ kiểm tra `GET /api/orders/ORD-000042` phải trả đúng `orderId=ORD-000042`. Khi đó equality hoặc liên hệ request–response bằng assertion thích hợp thể hiện ý nghĩa mạnh hơn việc chỉ kiểm tra format.

## 9. Cách viết thứ hai: bodyMatchers và byRegex

Spring Cloud Contract còn có DSL để khai báo matcher tại đường dẫn của JSON body.

Ví dụ response:

```groovy
Contract.make {
    request {
        method GET()
        url "/api/orders/ORD-000042"
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "ORD-000042",
            trackingCode: "TRK-123456",
            status: "SHIPPED"
        )
        bodyMatchers {
            jsonPath('$.trackingCode', byRegex('TRK-[0-9]{6}'))
        }
    }
}
```

Ý định: một ví dụ `trackingCode` được đặt trong body, và generated provider test dùng regex để so giá trị thực tại JSONPath `$.trackingCode`. Đường dẫn JSONPath phải trỏ đúng trường được trả về; một ký tự sai có thể làm matcher không áp dụng hoặc khiến test báo sai.

### Request bodyMatchers

Ví dụ:

```groovy
Contract.make {
    request {
        method POST()
        url "/api/shipments"
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "ORD-000042",
            requestId: "REQ-123456"
        )
        bodyMatchers {
            jsonPath('$.requestId', byRegex('REQ-[0-9]{6}'))
        }
    }

    response {
        status ACCEPTED()
    }
}
```

Matcher request mô tả cách stub nhận request từ consumer; generated provider test vẫn cần request sample cụ thể. Cơ chế sinh matcher và cách diễn giải có thể khác giữa các phiên bản SCC; khi dùng `bodyMatchers` nên kiểm tra generated stub mappings và generated provider test trong quá trình phát triển dự án.

**Không cần khai báo hai cách matcher trên cùng trường** nếu chúng tạo ra ý nghĩa trùng lặp hoặc mâu thuẫn. Chọn convention nhất quán cho codebase.

## 10. So sánh regex trong body với matcher theo kiểu

Mọi trường động không nhất thiết là chuỗi. Xét response:

```json
{
  "orderId": "ORD-123456",
  "quantity": 2,
  "totalAmount": 225000
}
```

`orderId` là chuỗi có format cụ thể. `quantity` và `totalAmount` là số JSON. Với số, matcher theo kiểu hoặc ràng buộc nghiệp vụ thường thích hợp hơn regex.

| Dữ liệu | Matcher thích hợp | Sai lầm cần tránh |
|---|---|---|
| `orderId` | Regex cho chuỗi | Dùng `.*` không bảo vệ format |
| `quantity` | Equality hoặc numeric/type matcher | Chuyển số JSON thành chuỗi regex vô tình chấp nhận `"2"` |
| `totalAmount` | Numeric/type + business tests | Regex chữ số không chứng minh tính tiền đúng |
| `status` | Equality hoặc enum-like rule | `[A-Z]+` quá rộng |
| `createdAt` | Regex cho format + date parsing ở test sâu hơn | Regex không tự chứng minh timestamp hợp lệ |
| `items` | Array/type/cardinality matchers | Regex trên toàn JSON serialize dễ phụ thuộc khoảng trắng và thứ tự |

Trong SCC, `byType()` là lựa chọn khi kiểu dữ liệu quan trọng hơn biểu diễn chuỗi. Với trường số cần giới hạn, ví dụ số lượng phải lớn hơn 0, nên có test validation/logic riêng. Regex `[0-9]+` không tự bảo đảm data type của JSON number nếu matcher chỉ nhìn vào biểu diễn chuỗi.

## 11. Viết regex đủ chặt: chọn tập ký tự và độ dài

Các nhóm ký tự thường dùng:

| Biểu thức | Ý nghĩa | Trường hợp |
|---|---|---|
| `[0-9]` | Một chữ số ASCII | Numeric suffix |
| `[A-Z]` | Một chữ cái Latin hoa | Prefix/mã kho |
| `[a-z]` | Một chữ cái Latin thường | Slug đơn giản |
| `[A-Za-z0-9_-]` | Ký tự chữ/số/gạch dưới/gạch ngang | Token không có dấu |
| `{6}` | Đúng sáu lần | ID cố định độ dài |
| `{3,8}` | Từ ba đến tám lần | Mã có độ dài giới hạn |
| `+` | Một hoặc nhiều lần | Độ dài không giới hạn phía trên |
| `?` | Không hoặc một lần | Thành phần tùy chọn |
| `(?:A|B)` | Một trong hai mẫu | Tập giá trị nhỏ |
| `^...$` | Khớp từ đầu tới cuối theo quy tắc engine | Bảo vệ toàn chuỗi |

### Ví dụ regex xấu và tốt hơn

| Quá rộng hoặc sai | Thay thế phù hợp hơn | Lý do |
|---|---|---|
| `.*` | `ORD-[0-9]{6}` | Có tiền tố và số chữ số |
| `[A-Z]+` | `(?:NEW|PAID|CANCELLED)` | Bảo vệ tập status |
| `[0-9]+` | `CUS-[0-9]{4}` | Bảo vệ định dạng customer ID |
| `.+@.+` | Thư viện email validation/test riêng | Regex sơ sài không kiểm tra email hợp lệ |
| `[0-9]{4}-[0-9]{2}-[0-9]{2}` | Regex cú pháp + parser ngày tháng | Regex không kiểm tra ngày 31/02 |
| `https?://.*` | Prefix domain/path theo contract và URI parser | Tránh chấp nhận URL không mong đợi |

Regex nên mô tả *đúng mức* consumer phụ thuộc. Nếu consumer chỉ cần bất kỳ ID không rỗng, regex ràng buộc quá chi tiết vào format nội bộ có thể là overspecification. Nếu consumer parse tiền tố hoặc length, regex đó trở thành phần hợp đồng quan trọng.

## 12. Full match và substring: cần hiểu engine

Regex có thể được dùng bởi nhiều hệ thống:

- Java `Pattern.matches` yêu cầu toàn bộ chuỗi khớp.
- Java `Matcher.find` tìm đoạn con khớp trong chuỗi.
- WireMock và matcher sinh bởi SCC có semantics và phiên bản triển khai cụ thể.
- JSONPath matcher có thể chuyển sang assert hoặc matching strategy khác.

Do đó, cùng regex `ORD-[0-9]{6}` có thể cho kết quả khác nếu engine tìm substring thay vì yêu cầu full match.

Để tránh mơ hồ:

1. Viết regex có phạm vi rõ ràng, ví dụ `^ORD-[0-9]{6}$` khi công cụ hỗ trợ semantics mong muốn.
2. Kiểm tra sample hợp lệ và không hợp lệ trong quá trình phát triển regex.
3. Đọc generated stub mapping và generated provider test khi tích hợp.
4. Không giả định mọi thư viện dùng cùng anchor hoặc cách xử lý newline.

**Cảnh báo:** trong một số engine, ký tự `$` có thể khớp trước newline kết thúc; khi đòi hỏi khớp tuyệt đối cả chuỗi, hãy dựa vào full-string matching API hoặc boundary phù hợp của engine. Đừng dùng một mẹo anchor chung mà không kiểm tra implementation.

## 13. Escaping trong Groovy, Java và YAML

Một trong những lỗi phổ biến nhất là regex đúng về mặt lý thuyết nhưng bị hỏng khi đi qua một lớp string literal.

Xét regex số: `\d{6}`. Trong một Java string literal, backslash phải được escape:

```java
String pattern = "\\d{6}";
```

Trong Groovy string literal, cách escape phụ thuộc loại chuỗi (single/double/slashy/dollar-slashy) và cách DSL xử lý đầu vào. Để ví dụ dễ đọc, ta ưu tiên `[0-9]{6}`, không cần escape backslash.

Ví dụ trong Groovy DSL:

```groovy
producer(regex("ORD-[0-9]{6}"))
```

Đối với mẫu có dấu chấm literal, cần phân biệt:

- Regex `.`: bất kỳ ký tự nào (trong nhiều cấu hình không gồm newline).
- Regex `\.`: dấu chấm thật.
- Trong Java string phải ghi `"\\."` để tạo chuỗi regex `\.`.
- Trong Groovy DSL, có thể dùng `[.]` để tránh phải suy luận cách escape.

Ví dụ mã có dấu chấm ngăn cách:

```groovy
producer(regex("INV[.][0-9]{4}"))
```

Không copy nguyên một Java escaped string vào Groovy DSL mà không kiểm tra, hoặc ngược lại. Những lỗi escaping có thể tạo matcher quá rộng hoặc gây lỗi parse DSL.

## 14. Regex cho header HTTP

Một số response headers là dữ liệu động:

- `Location` cho resource mới tạo.
- `X-Request-Id` hoặc `X-Correlation-Id`.
- Header mang version/trace code theo policy.

Ví dụ một response có:

```http
HTTP/1.1 201 Created
Location: /api/orders/ORD-902104
X-Request-Id: REQ-482991
```

Hợp đồng có thể yêu cầu định dạng Location:

```regex
^/api/orders/ORD-[0-9]{6}$
```

Trong SCC, API matcher cho header và cách khai báo regex phụ thuộc biến thể DSL và phiên bản thư viện. Một ví dụ biểu diễn hai phía với dynamic value:

```groovy
response {
    status CREATED()
    headers {
        header(
            "Location",
            $(
                consumer("/api/orders/ORD-108572"),
                producer(regex("/api/orders/ORD-[0-9]{6}"))
            )
        )
    }
}
```

Ý định: stub trả ví dụ Location cố định, provider verification cho phép ID động nhưng giữ route đúng. Khi dùng snippet này trong dự án, hãy đối chiếu cú pháp header DSL theo dependency đang dùng và kiểm tra generated tests.

Không dùng regex cho header nếu consumer cần giá trị exact, ví dụ content type bắt buộc là `application/json` hoặc một application-specific header cố định. Content-Type có tham số charset cần được xử lý theo semantics HTTP/media type, không nhất thiết regex trên raw string.

## 15. Regex cho path và query parameter

Một endpoint đọc đơn hàng thường có path động:

```http
GET /api/orders/ORD-123456
```

Regex format cho path:

```regex
^/api/orders/ORD-[0-9]{6}$
```

Cần phân biệt:

- Path variable đúng cú pháp.
- Giá trị cụ thể provider test cần dùng để chuẩn bị fixture.
- URL encoding, slash, query string.
- Mối quan hệ giữa request ID và response ID.

Trong SCC, có thể dùng dynamic value ở URL hoặc `urlPath` tùy DSL. Ví dụ khái niệm:

```groovy
request {
    method GET()
    url $(
        consumer(regex("/api/orders/ORD-[0-9]{6}")),
        producer("/api/orders/ORD-000042")
    )
}
```

Provider state cần bảo đảm `ORD-000042` tồn tại nếu provider test gọi path mẫu đó. Regex đúng không bù được fixture thiếu.

### Query parameters

Giả sử consumer gọi `GET /api/orders?traceId=REQ-123456`. Định dạng `traceId` có thể động, nhưng những filter nghiệp vụ như `status=PAID` có thể cần equality.

Không biến toàn bộ URL thành một regex `/api/orders.*`: nó có thể chấp nhận thiếu filter, nhầm path hoặc thừa query param quan trọng. Ưu tiên khai báo path/query parameters riêng nếu DSL hỗ trợ. Kiểm tra encode/decode và thứ tự query params theo matcher mà thư viện sử dụng.

## 16. Timestamp: regex chỉ kiểm tra định dạng gần đúng

Một API thường trả timestamp ISO 8601:

```json
{
  "createdAt": "2026-12-12T10:11:12Z"
}
```

Regex đơn giản cho dạng UTC cố định:

```regex
^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$
```

Nó chấp nhận đúng cấu trúc ký tự nhưng cũng có thể chấp nhận ngày không tồn tại, ví dụ `2026-02-31T99:99:99Z`. Để kiểm tra giá trị hợp lệ, cần parse bằng `OffsetDateTime` hoặc `Instant` trong test bổ sung và kiểm tra các constraint nghiệp vụ (ví dụ không vượt quá thời điểm hiện tại một cách bất hợp lý).

Nếu API cho phép millisecond, offset `+07:00` hoặc precision khác, regex phải phản ánh chính sách đó. Đừng vô tình viết pattern chỉ nhận `Z` khi provider được phép trả offset.

### Phần nào thuộc contract?

- Format timestamp mà consumer phải parse: phù hợp để giữ trong contract.
- Timestamp có tồn tại và parse được: cần contract cùng test parsing.
- Timestamp nằm trong khoảng hợp lý hoặc thứ tự thời gian đúng: thích hợp trong business/integration test.

## 17. UUID, mã SKU và identifier tùy chỉnh

Có nhiều kiểu ID động. Không phải kiểu nào cũng dùng một regex.

### UUID dạng canonical

Một regex cú pháp UUID 8-4-4-4-12 hex:

```regex
^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$
```

Nó chưa ràng buộc UUID version/variant. Nếu API bảo đảm UUID v4, có thể dùng matcher được thư viện hỗ trợ hoặc pattern kiểm tra version/variant. Không tự thêm ràng buộc nếu consumer không cần.

### Mã SKU có cấu trúc

Ví dụ:

```regex
^SKU-[A-Z0-9]{4,12}$
```

Cần xác định rõ có cho phép dấu gạch dưới, chữ thường, dấu tiếng Việt hoặc ký tự khác không. Với mã quốc tế, ASCII `[A-Z]` có thể là chủ ý; với tên người hay địa chỉ, regex ASCII quá hẹp.

### Mã trạng thái không nên khớp như ID

Nếu provider chỉ trả một trong `CREATED`, `PAID`, `CANCELLED`, dùng equality khi interaction yêu cầu trạng thái xác định, hoặc kiểm tra tập enum ở lớp phù hợp. Regex `[A-Z]+` sẽ cho phép giá trị vô nghĩa như `EXPLODED`.

## 18. Regex và JSONPath: tránh bỏ sót nhánh lồng nhau

Response thực tế có thể là:

```json
{
  "order": {
    "orderId": "ORD-123456",
    "items": [
      {
        "sku": "SKU-ABCD",
        "reservationCode": "RSV-902314"
      }
    ]
  }
}
```

Matcher đường dẫn cụ thể có thể dùng:

```groovy
bodyMatchers {
    jsonPath('$.order.orderId', byRegex('ORD-[0-9]{6}'))
    jsonPath('$.order.items[0].reservationCode',
             byRegex('RSV-[0-9]{6}'))
}
```

Cần thận trọng:

- JSONPath `$.order.items[0]` chỉ kiểm tra phần tử đầu tiên.
- Array có hai phần tử có thể chứa một phần tử thứ hai không hợp lệ.
- Matcher `$.order.items[*].reservationCode` có cách diễn giải khác tùy test generator.
- Một matcher trên giá trị không đủ kiểm tra số lượng phần tử.
- Nếu field optional hoặc nullable, regex chuỗi không nói rõ khi field vắng mặt/null.

Để bảo vệ cả array shape và từng phần tử, hãy kết hợp JSONPath/cardinality/type matchers hoặc thêm contract interaction/test phù hợp. Khi viết matcher phức tạp, kiểm tra generated test để chắc rằng assertion đã thực sự áp dụng cho mọi phần tử cần thiết.

## 19. Regex không thay thế provider state và dữ liệu test

Giả sử provider test gọi `GET /api/orders/ORD-000042` và mong response `orderId` có định dạng `ORD-[0-9]{6}`.

Nếu database không có đơn hàng, provider trả 404. Regex không giúp test pass. Cần provider state:

- Tạo đơn hàng `ORD-000042`.
- Đảm bảo trạng thái nghiệp vụ phù hợp.
- Commit dữ liệu để request HTTP test thấy được.
- Cô lập fixture tránh interaction khác làm thay đổi.
- Dọn dữ liệu sau test hoặc dùng database test riêng.

Với SCC, generated provider tests có thể dùng base test class và setup fixture được cấu hình. Nếu yêu cầu dữ liệu động từ database, hãy đảm bảo test base chuẩn bị đúng sample. Mục tiêu của regex là **giảm phụ thuộc vào giá trị output động**, không phải bỏ qua precondition để server chạy được.

Cần tránh dùng regex quá rộng như `.*` để che lỗi server trả thông báo lỗi hoặc ID rỗng. Nếu status/response shape sai, verifier phải báo FAIL.

## 20. Phân biệt regex trong Spring Cloud Contract với Pact matching rules

Hai công cụ có cùng nhu cầu cho dữ liệu động, nhưng workflow và API không giống nhau.

| Điểm | Spring Cloud Contract | Pact |
|---|---|---|
| Nguồn hợp đồng | DSL thường thuộc provider hoặc nguồn contract được chỉ định | Consumer tests sinh Pact |
| Matcher regex | DSL `regex(...)`, `byRegex(...)` và dynamic properties | Regex matching rules do consumer test khai báo |
| Request | Stub match request theo DSL; provider generated test gửi sample | Consumer test gửi request thực đến mock server; provider verifier tái hiện request |
| Response | Stub trả example; generated provider test match response thật | Consumer mock response theo Pact; provider verifier match actual response |
| Phân phối stub | Stubs JAR qua artifact repository/Stub Runner | Pact mock server hoặc mock từ Pact; Broker phân phối Pact |
| Bằng chứng provider | Generated provider test results | Provider verification results có thể publish Broker |

Ví dụ một response có `orderId` động:

- Trong SCC, consumer side chứa sample trả về từ stub; producer side có regex để test provider.
- Trong Pact, consumer chỉ nên yêu cầu format ID mà mình thực sự cần; provider verification so actual response với matching rule đã publish.

Không lấy nguyên syntax `producer(regex(...))` của SCC rồi áp vào Pact DSL. Cũng không assume Pact Broker tự lưu SCC stubs JAR. Chọn đúng công cụ và nguồn sự thật theo từng boundary.

## 21. Thiết kế test phân biệt đúng/sai regex

Khi dùng một regex mới, chỉ thử một giá trị hợp lệ là chưa đủ để đánh giá matcher có ràng buộc đúng.

Với pattern `^ORD-[0-9]{6}$`, chọn test samples:

| Case | Input | Mong đợi |
|---|---|---|
| Hợp lệ bình thường | `ORD-123456` | Match |
| Hợp lệ có số 0 đầu | `ORD-000042` | Match |
| Thiếu tiền tố | `123456` | Không match |
| Sai chữ hoa/thường | `ord-123456` | Không match |
| Thiếu một chữ số | `ORD-12345` | Không match |
| Thừa một chữ số | `ORD-1234567` | Không match |
| Có chữ thay số | `ORD-12A456` | Không match |
| Chuỗi rỗng | `""` | Không match |
| Null | `null` | Không phải chuỗi hợp lệ |
| Thêm text trước/sau | `XORD-123456Y` | Không match |

Những samples này có thể được dùng khi thiết kế/kiểm tra regex trong quá trình phát triển; chúng không có nghĩa phải thêm mọi giá trị vào Pact/SCC interaction. Mục tiêu là tránh false positives và false negatives.

Bên cạnh đó, consumer/provider tests thực tế cần kiểm tra interaction đúng với code. Một regex tự nó đúng nhưng không được generator sử dụng cũng không bảo vệ gì.

## 22. Lỗi thường gặp trong DSL regex

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Stub từ chối request hợp lệ | Regex request quá chặt, sai escaping hoặc sai JSONPath | Đối chiếu request thực tế với generated mapping |
| Stub chấp nhận request lỗi | Pattern quá rộng như `.*` | Thu hẹp tiền tố, tập ký tự, độ dài |
| Provider test fail vì ID mỗi lần khác | Response bị khai báo equality thay vì regex | Đặt regex ở producer side của response |
| Provider test không kiểm tra format | Regex đặt sai phía hoặc body matcher không được sinh | Xem generated test |
| Stub trả response không giống kỳ vọng | Consumer example sai hoặc bị thay đổi | Kiểm tra consumer side và stub artifact |
| Generated provider request không đúng sample | Producer value ở request sai | Sửa sample và provider state |
| Dấu chấm/ngoặc bị hiểu là regex metacharacter | Thiếu escape | Dùng character class hoặc escape đúng |
| `"123"` được chấp nhận khi phải là JSON number | Matcher đang kiểm tra chuỗi | Dùng numeric/type matcher |
| Status sai vẫn PASS | Chỉ kiểm tra ID regex, bỏ status | Giữ equality của status |
| Regex ngày giờ nhận ngày không hợp lệ | Regex chỉ xét cú pháp | Bổ sung parse/validation test |
| CI xanh nhưng stub cũ | Cache/artifact version không đổi | Pin version và kiểm tra artifact provenance |
| Test pass local nhưng fail CI | Data fixture, timezone hoặc plugin version khác | Cô lập state, khóa phiên bản và đọc log |

### Một quy trình chẩn đoán tối thiểu

1. Xác nhận interaction nào thất bại.
2. Ghi lại request/response thực tế (lọc secret).
3. Xác định matcher thuộc request hay response, consumer hay producer side.
4. Kiểm tra regex nguyên văn sau các lớp escaping.
5. So sample và actual với regex đúng engine.
6. Kiểm tra generated WireMock mapping hoặc generated provider test.
7. Kiểm tra provider state và fixture.
8. Chỉnh contract/implementation theo yêu cầu giao tiếp đã thống nhất, không chỉ làm test xanh.

## 23. Quy tắc regex có thể trở thành breaking change

Một thay đổi regex là thay đổi hợp đồng, không chỉ thay đổi file test.

Ví dụ provider trước đây luôn trả:

```text
ORD-123456
```

Nhưng bản mới trả:

```text
ORDER-123456
```

Consumer có thể parse tiền tố `ORD-` hoặc lưu dữ liệu theo format cũ. Nếu contract regex vẫn là `ORD-[0-9]{6}`, provider verification sẽ phát hiện mismatch. Nếu ai đó đổi regex thành `.*[0-9]+` để cho test pass, incompatibility có thể bị che khuất.

Cách tiến hóa an toàn:

1. Xác định consumer nào phụ thuộc vào format cũ.
2. Nếu có thể, provider hỗ trợ cả hai dạng trong giai đoạn chuyển đổi.
3. Consumer cập nhật logic parse và contract/test cần thiết.
4. Xác minh provider với Pact/SCC contract hiện hành.
5. Chỉ bỏ format cũ sau khi consumer versions liên quan đã chuyển đổi.
6. Nếu thay đổi không thể tương thích, version API hoặc phối hợp release rõ ràng.

Với Pact Broker, chọn cả consumer Pact deployed/released và main/feature branch theo chính sách. Với SCC, giữ artifact contract/stubs versions tương ứng release line; đừng ghi đè stub cũ bằng regex mới.

## 24. Tích hợp vào CI/CD và phân phối stub

Với Spring Cloud Contract, một pipeline có thể:

1. Checkout commit provider cụ thể.
2. Sinh generated provider tests và stubs từ HTTP DSL.
3. Chạy provider tests trên implementation Spring Boot.
4. Chỉ khi tests PASS, package stubs JAR.
5. Publish stub artifact với version bất biến vào Maven repository.
6. Consumer repository tải stub version đã chỉ định bằng Stub Runner.
7. Consumer tests gửi request thật của client code tới stub.
8. Ghi report gồm provider/consumer commit, stub coordinate, digest và build URL.

Ví dụ mô hình:

```mermaid
flowchart LR
    A[HTTP Contract DSL] --> B[Generate provider tests]
    A --> C[Generate stub mappings]
    B --> D[Run provider verification]
    D --> E[Publish versioned stubs JAR]
    C --> E
    E --> F[Consumer Stub Runner]
    F --> G[Consumer integration tests]
```

Điều cần bảo vệ:

- Không publish stubs release từ contract chưa được provider kiểm tra.
- Không dùng `latest` hoặc snapshot mutable làm bằng chứng release duy nhất.
- Không mock controller/serializer thật trong provider verification nếu đó là boundary đang kiểm tra.
- Không để consumer test vô tình gọi production khi Stub Runner chưa sẵn sàng.
- Nếu regex/DSL thay đổi, tăng artifact version và lưu provenance.
- Chạy build/test trong project pipeline đúng giai đoạn; ví dụ trong bài học này chỉ mô tả workflow, không thực thi.

Với Pact, regex matching rules được tạo từ consumer tests, Pact publish lên Broker, provider verify rồi publish kết quả. Deployment gate như `can-i-deploy` cần dùng đúng provider/consumer versions và environment.

## 25. Checklist rà soát quy tắc động

| Câu hỏi | Dấu hiệu đạt |
|---|---|
| Trường này có thật sự động không? | Có lý do không nên equality |
| Regex kiểm tra đúng miền dữ liệu không? | Prefix, ký tự, độ dài phản ánh API |
| Regex có quá rộng không? | Không dùng `.*` nếu format có ý nghĩa |
| Đã phân biệt request và response? | Matcher đặt đúng chiều |
| Đã phân biệt consumer và producer side? | Request regex ở consumer, response regex ở producer khi theo convention này |
| Sample có khớp regex không? | Không tự mâu thuẫn |
| Kiểu JSON có đúng không? | String và number không bị đánh đồng |
| Nullable/optional có rõ không? | Regex không dùng để thay thế semantics missing/null |
| Timestamp có cần kiểm tra ngữ nghĩa không? | Có parser/business test nếu cần |
| JSONPath có trỏ đúng field không? | Không bỏ sót nhánh/array |
| Provider state có chuẩn bị đúng sample không? | Request tới provider trả được response cần kiểm tra |
| Generated tests/stubs có matcher thật không? | Đã xem artifact sinh ra trong workflow phát triển |
| Consumer có dùng client thật để gọi stub? | Không chỉ test mock nội bộ |
| Stub có version bất biến không? | Có coordinate/digest và provenance |
| Thay đổi regex có được review như API change? | Có đánh giá consumer compatibility |

## 26. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao không nên dùng regex `.*` cho `orderId`?

Vì nó cho phép cả chuỗi rỗng hoặc format không hợp lệ (tùy regex engine và matching strategy), không bảo vệ tiền tố và độ dài mà consumer có thể phụ thuộc.

**Câu 2.** Trong một SCC response, tại sao giá trị mẫu ở consumer side nhưng regex ở producer side?

Vì stub cần một response cụ thể để consumer test nhận, còn generated provider test cần kiểm tra actual response động của provider.

**Câu 3.** Trong một SCC request, tại sao regex thường ở consumer side còn sample ở producer side?

Vì stub cần chấp nhận nhiều request hợp lệ từ consumer, còn generated provider test cần một request mẫu cụ thể để gửi.

**Câu 4.** Regex `[0-9]+` có chứng minh JSON field là number không?

Không. Nó kiểm tra biểu diễn chuỗi theo cơ chế matcher; kiểu JSON number nên được bảo vệ bằng type/numeric matcher hoặc assertion tương ứng.

**Câu 5.** Vì sao regex timestamp chưa đủ để chứng minh giá trị thời gian hợp lệ?

Vì nhiều ngày giờ vô nghĩa vẫn có đúng hình thức ký tự. Cần parse và kiểm tra miền giá trị.

**Câu 6.** Nếu provider thay tiền tố ID từ `ORD-` thành `ORDER-`, sửa regex cho rộng hơn có luôn đúng không?

Không. Trước tiên cần đánh giá consumer đang phụ thuộc format cũ, phiên bản hợp đồng và kế hoạch chuyển đổi tương thích.

## 27. Ghi nhớ

**Regex là một ràng buộc định dạng, không phải giấy phép bỏ qua hợp đồng.** Dùng nó cho trường thực sự động nhưng có cấu trúc quan trọng: ID, mã truy vết, đường dẫn resource, một số header hoặc timestamp. Giữ equality cho status, method và giá trị nghiệp vụ cần đúng; dùng type/numeric matcher cho số, thêm business assertions cho những ý nghĩa regex không thể biểu đạt.

Trong Spring Cloud Contract HTTP DSL, hãy phân biệt hai hướng: **request dùng matcher để stub chấp nhận input từ consumer, response dùng matcher để generated provider test kiểm tra output từ provider**. `consumer(...)` và `producer(...)` xác định phần dữ liệu cho từng phía; `regex(...)` và `byRegex(...)` biểu diễn luật động; các giá trị mẫu phải phù hợp với luật đó.

Khi kết hợp SCC với Spring Boot, generated provider tests, stubs JAR và consumer Stub Runner, hãy giữ code HTTP thật ở đúng boundary, chuẩn bị fixture xác định, version hóa stub và đánh giá thay đổi regex như một thay đổi contract. Với Pact, matching rules được consumer publish lên Broker và provider verification kiểm tra actual behavior theo những Pact còn được hỗ trợ.
