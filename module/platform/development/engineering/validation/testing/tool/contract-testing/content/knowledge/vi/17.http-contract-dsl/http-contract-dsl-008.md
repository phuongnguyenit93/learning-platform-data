# Sử dụng tệp mẫu cho nội dung request hoặc response

Trong **Spring Cloud Contract (SCC)**, một hợp đồng HTTP thường mô tả method, URL, headers, request body và response body bằng Groovy DSL hoặc YAML. Khi payload chỉ có vài field, viết body ngay trong contract rất dễ đọc. Nhưng với một đơn hàng nhiều dòng, một biểu mẫu validation error, tài liệu XML hoặc nội dung nhị phân, việc nhúng cả payload vào DSL khiến hợp đồng dài, khó review, khó tái sử dụng và dễ sai dấu ngoặc hoặc escape ký tự.

**Tệp mẫu cho body** (*external body file, fixture file*) cho phép chuyển nội dung request/response ra tệp riêng, còn contract DSL giữ phần mô tả tương tác. Với Groovy DSL của Spring Cloud Contract, các cách khai báo quan trọng là `bodyFromFile(...)` cho nội dung có thể đọc như văn bản và `bodyFromFileAsBytes(...)` cho payload dạng byte. Tệp được quản lý cùng phiên bản contract để generated provider tests và stubs sử dụng cùng một nguồn kỳ vọng.

Tuy nhiên, tách body ra file **không tự động biến mọi giá trị thành matcher theo kiểu dữ liệu**. Một ví dụ JSON cố định có thể trở nên quá chặt nếu ID, timestamp hay correlation ID thay đổi; một tệp lớn cũng có thể vô tình chứa dữ liệu nhạy cảm. Cần hiểu cơ chế đọc file, cách kết hợp matcher, đường dẫn, encoding và hành vi sinh test/stub.

Bài học này thuộc phần **DSL hợp đồng HTTP**, trong phạm vi kiểm thử hợp đồng Java/Spring với **Spring Cloud Contract, Pact/Pact Broker và CI/CD**. Sau bài học, bạn có thể:

- Chọn khi nào body inline, khi nào dùng tệp mẫu.
- Tổ chức contract, JSON/XML/binary fixture và đường dẫn để CI có thể tái tạo.
- Mô tả request body và response body từ file bằng Spring Cloud Contract.
- Phân biệt file văn bản với file nhị phân; hiểu Content-Type và byte encoding.
- Kết hợp payload tĩnh với matching rules cho dữ liệu động.
- Hiểu generated provider test, stub và consumer test dùng file như thế nào.
- Phát hiện lỗi thiếu file, sai path, escape, null/type, fixture stale và rò rỉ secrets.

---

## 1. Tệp mẫu giải quyết vấn đề nào?

Giả sử `checkout-service` là consumer gửi lệnh tạo đơn hàng tới `order-service`:

~~~http
POST /v1/orders
Content-Type: application/json
Accept: application/json
~~~

Request có nhiều trường:

~~~json
{
  "customerId": "CUS-TEST-91",
  "currency": "VND",
  "shippingAddress": {
    "city": "Da Nang",
    "countryCode": "VN"
  },
  "items": [
    {
      "sku": "SKU-BOOK-7",
      "quantity": 2,
      "unitPriceCents": 125000
    },
    {
      "sku": "SKU-NOTE-3",
      "quantity": 1,
      "unitPriceCents": 29000
    }
  ]
}
~~~

Response 201 cũng có nhiều trường và cấu trúc lồng nhau. Nếu viết toàn bộ body bằng map và list trong một Groovy contract, người đọc phải đi qua hàng chục dòng dữ liệu trước khi thấy status, headers và điều kiện nghiệp vụ.

Tách body thành `request.json` và `response.json` giúp DSL tập trung vào **cách hai hệ thống giao tiếp**:

~~~groovy
Contract.make {
    request {
        method 'POST'
        url '/v1/orders'
        headers {
            contentType(applicationJson())
        }
        bodyFromFile('request.json')
    }
    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        bodyFromFile('response.json')
    }
}
~~~

Đây là ví dụ cơ bản của **Groovy DSL**. Các file cần được đặt ở vị trí mà plugin của phiên bản SCC đang dùng có thể resolve. Contract vẫn mô tả một request và một response; body chỉ được chuyển sang tài nguyên bên ngoài.

### 1.1. Inline body và external body

| Tiêu chí | Inline body trong DSL | Body từ tệp mẫu |
|---|---|---|
| Payload 2–5 field | Rất dễ đọc | Có thể tạo nhiều file không cần thiết |
| JSON nhiều cấp, nhiều phần tử | DSL dễ dài và khó review | JSON có syntax highlighting và format độc lập |
| XML/HTML nhiều dòng | Phải escape/quote cẩn thận | Giữ nội dung mẫu gần định dạng thật |
| Binary như PDF/PNG | Không phù hợp để nhúng trực tiếp | Dùng tệp byte |
| So sánh thay đổi | Diff DSL có thể nhiễu | Diff payload riêng, tập trung hơn |
| Matcher động | DSL trực tiếp thường thuận tiện | Cần bố trí matcher ngoài body file |
| Tái sử dụng mẫu | Có thể dùng helper code | Có thể dùng file fixture, nhưng phải tránh chia sẻ mutable |
| Truy nguyên contract | Một file chứa mọi thứ | Nhiều file phải được version cùng nhau |

**Quy tắc thực dụng:** dùng inline body nếu nó làm rõ contract; dùng tệp mẫu nếu nội dung đủ lớn hoặc có định dạng riêng khiến inline trở nên khó quản lý. Đừng tách một payload một field chỉ vì công cụ cho phép.

## 2. Cấu trúc thư mục nên tổ chức thế nào?

Đối với provider Spring Boot dùng Maven plugin, cấu trúc minh họa:

~~~text
order-service/
├── pom.xml
└── src/
    └── test/
        ├── java/
        │   └── com/acme/orders/contract/
        │       └── BaseContractTest.java
        └── resources/
            └── contracts/
                └── orders/
                    └── create-order/
                        ├── create-order.groovy
                        ├── request.json
                        ├── response.json
                        └── validation-error.json
~~~

Ở đây:

- `create-order.groovy` mô tả interaction.
- `request.json` là body gửi tới provider.
- `response.json` là body thành công của provider.
- `validation-error.json` là body lỗi cho một contract tương ứng.
- `BaseContractTest.java` cấu hình cách generated tests gọi ứng dụng thật.

Giữ các file liên quan gần nhau giúp người review tìm được ví dụ. Tên file nên mô tả ngữ cảnh; nếu một thư mục có nhiều interaction, dùng tên `create-order-request.json` hoặc `create-order-201-response.json` để tránh nhầm.

### 2.1. Đường dẫn trong bodyFromFile

Một khai báo như:

~~~groovy
bodyFromFile('request.json')
~~~

tham chiếu tài nguyên body ở vị trí mà **contract converter** biết tìm trong contract source. Với cấu trúc thông dụng, file được đặt cạnh contract hoặc theo đường dẫn tương đối được plugin hỗ trợ. Tuy nhiên, cách resolve đường dẫn, cơ chế contract dependency và mục tiêu đóng gói có thể thay đổi theo **Spring Cloud Contract version và phương thức cung cấp contract**.

Vì vậy:

1. Đặt file sát contract trong ví dụ đơn giản.
2. Dùng đường dẫn tương đối, có thể di chuyển cùng source.
3. Tránh đường dẫn tuyệt đối như `C:\Users\dev\Desktop\request.json`.
4. Không trỏ sang tài nguyên chỉ tồn tại trên laptop developer.
5. Xác nhận generated tests/stubs có được tạo đúng từ file trong build thực tế.
6. Nếu contract đến từ artifact riêng, file body cũng phải nằm trong artifact theo cấu trúc được converter hỗ trợ.

**Đừng hiểu `bodyFromFile` là lệnh gửi request đọc trực tiếp file ở runtime.** Plugin thường đọc tài nguyên trong quá trình xử lý contract/build; generated test và stub dùng dữ liệu đã được sinh/chuyển đổi. Việc sửa file sau khi đã generate tests không tự cập nhật source/stub cũ.

## 3. Ví dụ đầy đủ: request JSON từ file

Giả sử endpoint nhận request tạo đơn:

~~~http
POST /v1/orders
Content-Type: application/json
Accept: application/json
~~~

Tạo file `request.json` bên cạnh `create-order.groovy`:

~~~json
{
  "customerId": "CUS-TEST-91",
  "currency": "VND",
  "items": [
    {
      "sku": "SKU-BOOK-7",
      "quantity": 2,
      "unitPriceCents": 125000
    }
  ]
}
~~~

Hợp đồng Groovy:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Create an order from an HTTP JSON request'

    request {
        method 'POST'
        url '/v1/orders'
        headers {
            contentType(applicationJson())
            accept(applicationJson())
        }
        bodyFromFile('request.json')
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        bodyFromFile('response.json')
    }
}
~~~

Ở phía **provider**, generated test sẽ gửi request dựa trên contract đến implementation theo test mode được cấu hình. Phía **stub**, mapping sẽ mô phỏng tương tác cho consumer. Hai việc này chỉ có ý nghĩa khi contract được plugin tìm thấy, test được sinh/chạy và stub được đóng gói đúng.

### 3.1. Điều cần giữ ổn định trong request file

- JSON syntax phải hợp lệ.
- Kiểu dữ liệu phải đúng: `quantity` và `unitPriceCents` là number, không phải string.
- Key names phải đúng wire contract: `customerId` không giống `customerID`.
- Nội dung mảng phải biểu diễn tình huống consumer thực sự gửi.
- Dữ liệu ví dụ phải tổng hợp, không phải dữ liệu khách hàng thật.

Không dùng body file để mô tả mọi trường request mà API provider có thể chấp nhận. Contract nên bảo vệ phần **consumer đang dùng**, tránh gắn provider vào những chi tiết không cần thiết.

## 4. Ví dụ đầy đủ: response JSON từ file

File `response.json`:

~~~json
{
  "orderId": "ORD-42",
  "status": "CREATED",
  "currency": "VND",
  "totalCents": 250000,
  "items": [
    {
      "sku": "SKU-BOOK-7",
      "quantity": 2,
      "lineTotalCents": 250000
    }
  ]
}
~~~

Response trong contract:

~~~groovy
response {
    status CREATED()
    headers {
        contentType(applicationJson())
        header('Location', '/v1/orders/ORD-42')
    }
    bodyFromFile('response.json')
}
~~~

Đừng quên response contract còn gồm **status và headers**. Một file JSON không thể tự biểu diễn rằng endpoint phải trả 201 hay header Location. Nếu consumer cần đọc Location để truy xuất đơn hàng mới, khai báo header trong DSL.

### 4.1. File mẫu và giá trị thực tế

File mẫu thường chứa **giá trị ví dụ có thể lặp lại**. Nếu provider tạo `orderId` ngẫu nhiên ở runtime, provider verification có thể fail khi yêu cầu exact `ORD-42`. Có hai lựa chọn:

- Cô lập provider state/fixture để response tạo ra giá trị ví dụ cố định, nếu điều đó phản ánh kiểm thử cần thiết.
- Kết hợp matcher trên response để chấp nhận một ID có kiểu/format phù hợp, đồng thời giữ các giá trị nghiệp vụ cố định cần bảo vệ.

Không tự đổi mọi trường thành matcher linh hoạt. `status=CREATED`, `currency=VND` hoặc một error code có thể cần exact matching nếu consumer phụ thuộc giá trị đó.

## 5. bodyFromFile và bodyFromFileAsBytes khác nhau ra sao?

Hai cơ chế thường được nhắc tới trong Spring Cloud Contract Groovy DSL:

| Cách khai báo | Mục đích | Ví dụ |
|---|---|---|
| `bodyFromFile('request.json')` | Nội dung body từ file dạng text/JSON/XML | Request JSON tạo đơn |
| `bodyFromFile('response.xml')` | Nội dung body văn bản XML | Response XML hóa đơn |
| `bodyFromFileAsBytes('document.pdf')` | Nội dung body dưới dạng bytes | Response tải PDF |
| `bodyFromFileAsBytes('image.png')` | Payload binary | Response trả ảnh |

Cần kiểm tra plugin/converter của **SCC version đang khóa** để xác nhận cú pháp và khả năng áp dụng cho request/response, đặc biệt với binary và content type.

### 5.1. Dùng bodyFromFile cho văn bản

Đối với JSON/XML/text:

~~~groovy
request {
    method 'POST'
    url '/v1/orders'
    headers {
        contentType(applicationJson())
    }
    bodyFromFile('request.json')
}
~~~

Định dạng body được diễn giải cùng Content-Type và matcher tương ứng. Tệp JSON phải được lưu với encoding được build/tooling kỳ vọng, thường là UTF-8.

### 5.2. Dùng bodyFromFileAsBytes cho binary

Ví dụ một contract trả PDF:

~~~groovy
Contract.make {
    description 'Download generated invoice PDF'

    request {
        method 'GET'
        url '/v1/invoices/INV-42/document'
    }

    response {
        status OK()
        headers {
            contentType('application/pdf')
        }
        bodyFromFileAsBytes('invoice-example.pdf')
    }
}
~~~

Ở đây body là **một chuỗi byte**, không phải JSON tree. Một thay đổi byte có thể mang nghĩa khác nhau tùy contract, encoding và cơ chế matching. Không áp dụng JSONPath matcher cho PDF. Nếu consumer chỉ cần Content-Type, header, chữ ký PDF hoặc khả năng mở tài liệu, cân nhắc thêm test chuyên biệt cho mục tiêu đó; không luôn buộc exact toàn bộ PDF bytes khi tài liệu chứa timestamp hoặc metadata động.

### 5.3. Không dùng binary để tránh mismatch JSON

Nếu nội dung là JSON, dùng file JSON có matcher phù hợp để kiểm tra field/type/shape. Chuyển JSON thành byte fixture chỉ để một bài test pass có thể làm mất giá trị của kiểm tra cấu trúc hoặc khiến expected body quá cứng. Chọn biểu diễn theo **semantics payload**, không theo cách dễ né failure.

## 6. Request body file và response body file có vai trò khác nhau

Một contract HTTP có hai phía:

~~~mermaid
flowchart LR
  C["Consumer HTTP client"] -->|"Request body"| P["Provider endpoint"]
  P -->|"Response body"| C
  RQ["request.json"] -.-> C
  RS["response.json"] -.-> P
  DSL["Groovy/YAML contract<br/>method, URL, headers, status"] -.-> RQ
  DSL -.-> RS
~~~

Ở phía **request**:

- Provider verification kiểm tra provider có xử lý được request ví dụ không.
- Consumer dùng stub cần gửi request khớp những phần contract quy định để stub nhận diện tương tác.
- Nếu request có ID hoặc timestamp động, matcher request cần cho phép sự biến thiên có chủ đích.

Ở phía **response**:

- Generated provider tests kiểm tra response của implementation theo kỳ vọng.
- Stub runner trả response mẫu để consumer kiểm tra deserialization và logic xử lý.
- Những field response consumer thực sự đọc cần được contract bảo vệ bằng expected value, type hoặc matcher phù hợp.

**Dùng cùng một file cho request và response chỉ khi hai body thực sự cùng schema/semantics.** Thường request DTO và response DTO khác nhau: response có generated ID, status, links, server timestamp. Tách file tránh che khác biệt đó.

## 7. Kết hợp tệp body với bodyMatchers

Một câu hỏi quan trọng: *Nếu body được lấy từ file, có thể dùng matching rule thay vì exact toàn bộ payload không?*

Trong các dòng Spring Cloud Contract có hỗ trợ JSON body matcher kết hợp file, có thể mô tả body bằng file và đặt các quy tắc matching ở DSL. Ví dụ minh họa:

~~~groovy
response {
    status CREATED()
    headers {
        contentType(applicationJson())
    }
    bodyFromFile('response.json')

    bodyMatchers {
        jsonPath('$.orderId', byRegex('ORD-[0-9]+'))
        jsonPath('$.totalCents', byType())
    }
}
~~~

Ví dụ trên thể hiện **ý tưởng** tách *example body* khỏi *matching rules*. Kiểm tra tên matcher, hướng matcher (consumer/producer) và khả năng kết hợp file trong **SCC Groovy DSL version cụ thể**, vì các API DSL thay đổi giữa các release. Không copy ví dụ vào POM rồi giả định nó tương thích với mọi version.

### 7.1. File mẫu là example; matcher là điều kiện chấp nhận

Giả sử file có:

~~~json
{
  "orderId": "ORD-42",
  "status": "CREATED",
  "totalCents": 250000,
  "currency": "VND"
}
~~~

Quy tắc thiết kế:

| Field | Trong example | Điều muốn kiểm tra |
|---|---|---|
| orderId | ORD-42 | Chuỗi theo format định danh, không nhất thiết exact |
| status | CREATED | Exact nếu consumer phân nhánh theo trạng thái |
| totalCents | 250000 | Number/integer; có thể cần thêm ràng buộc miền giá trị |
| currency | VND | Exact nếu consumer chỉ hỗ trợ VND |
| createdAt | ISO timestamp mẫu | Format, không khóa một thời điểm cụ thể nếu động |

Nếu không khai báo matcher mà response file chứa ID cố định, generated provider test có thể đòi giá trị đó. Nếu một matcher quá rộng cho phép string bất kỳ, provider có thể trả dữ liệu sai nghiệp vụ mà test vẫn pass. Cần tìm cân bằng theo nhu cầu client.

### 7.2. Matcher trong request và response không hoàn toàn đối xứng

Request body là dữ liệu **consumer gửi**; stub cần biết nên nhận request nào. Response body là dữ liệu **provider trả**; generated provider test cần xác minh provider output. Các contract DSL có khái niệm consumer-side/producer-side values và matching rules phụ thuộc hướng.

Vì thế, không chỉ copy matcher của response sang request. Hãy xác định **bên nào tạo dữ liệu thật, bên nào cần chấp nhận dạng biến thiên** và đọc generated test/stub mapping để xác nhận semantics.

### 7.3. File không phải template engine tùy ý

`bodyFromFile` thường đọc nội dung mẫu, không có nghĩa chuỗi `${orderId}` hoặc `{{orderId}}` trong JSON sẽ tự động được interpolate. Đừng kỳ vọng converter tự thay biến môi trường hoặc bind field từ request sang response nếu chưa dùng một tính năng DSL được tài liệu hỗ trợ.

Nếu cần response chứa giá trị sinh từ request, tìm cơ chế dynamic value/expression được **phiên bản SCC** hỗ trợ hoặc thiết kế fixture rõ ràng. Không tự nhét placeholder rồi để stub trả nguyên văn một chuỗi không mong muốn.

## 8. XML và các body dạng text

Không chỉ JSON, tệp body hữu ích với XML:

File `response.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice>
    <invoiceId>INV-42</invoiceId>
    <currency>VND</currency>
    <totalCents>250000</totalCents>
</invoice>
~~~

Hợp đồng:

~~~groovy
Contract.make {
    request {
        method 'GET'
        url '/v1/invoices/INV-42'
        headers {
            accept('application/xml')
        }
    }
    response {
        status OK()
        headers {
            contentType('application/xml')
        }
        bodyFromFile('response.xml')
    }
}
~~~

XML cần chú ý **namespace, attribute, text node và encoding**. Hai XML document trông gần giống nhưng khác namespace có thể không tương đương. Nếu cần XPath matcher, kiểm tra DSL/test mode được SCC version hỗ trợ; đừng so byte toàn bộ XML khi mục tiêu chỉ là cấu trúc và giá trị quan trọng.

### 8.1. Text/plain và ký tự đặc biệt

Tệp văn bản giúp giữ newline, dấu ngoặc, dấu nháy và Unicode mà không phải escape qua nhiều lớp DSL. Nhưng “giống khi mở trong editor” không đồng nghĩa byte giống nhau: CRLF khác LF, có thể có UTF-8 BOM và trailing newline. Nếu provider/client phụ thuộc chính xác bytes, phải mô tả rõ encoding và line ending.

Nếu nội dung text đại diện một giao thức có cấu trúc (CSV, XML, NDJSON), nên có test bổ sung cho ngữ pháp và semantics; không mặc định một chuỗi text trùng với fixture đã bảo vệ mọi rủi ro.

## 9. JSON/YAML DSL: đừng nhầm file contract với file body

Spring Cloud Contract có thể dùng Groovy DSL hoặc YAML để định nghĩa contract. **File `.groovy`/`.yml` là định nghĩa tương tác**; file `.json`/`.xml`/`.pdf` là body mẫu.

Tùy phiên bản SCC, YAML DSL có thể khai báo body tham chiếu file qua thuộc tính tương ứng với `bodyFromFile`. Cú pháp minh họa về ý nghĩa:

~~~yaml
request:
  method: POST
  url: /v1/orders
  headers:
    Content-Type: application/json
  bodyFromFile: request.json

response:
  status: 201
  headers:
    Content-Type: application/json
  bodyFromFile: response.json
~~~

**Đây là sơ đồ cú pháp tham khảo, không bảo đảm mọi release YAML DSL nhận đúng key và cách viết trên.** Với dự án dùng YAML, kiểm tra tài liệu của release đang pin và generated test/stub thực tế trước khi áp dụng. Không tự đổi từ `bodyFromFile` Groovy thành một key YAML tùy suy đoán.

Nếu converter của một release không hỗ trợ chính xác cách tham chiếu file mà dự án cần, có thể dùng Groovy DSL cho interaction ấy hoặc điều chỉnh cách đóng gói theo API hợp lệ. Đừng thêm YAML field lạ rồi tin build xanh nghĩa là nó đã được xử lý.

## 10. Tệp lớn, nested JSON và mảng dữ liệu

Một body mẫu phức tạp có thể chứa:

~~~json
{
  "orderId": "ORD-42",
  "customer": {
    "id": "CUS-TEST-91",
    "address": {
      "city": "Da Nang",
      "countryCode": "VN"
    }
  },
  "items": [
    {
      "sku": "SKU-BOOK-7",
      "quantity": 2,
      "discounts": [
        {
          "code": "WELCOME",
          "amountCents": 10000
        }
      ]
    }
  ],
  "totals": {
    "subtotalCents": 250000,
    "discountCents": 10000,
    "payableCents": 240000
  }
}
~~~

Việc chuyển ra file giúp đọc cấu trúc trực quan, nhưng không miễn trách nhiệm kiểm tra:

- `items` là array; `customer` là object.
- `quantity` và các trường money là number, không phải string.
- `discounts` là array of objects; thay bằng object là breaking.
- `null` khác field missing.
- Key name phải khớp, ví dụ `totalCents` khác `total_cents`.
- Extra field thường khác với thay đổi path của một field mà consumer yêu cầu.
- Thứ tự key trong object không nên bị dùng làm business rule; thứ tự phần tử array có thể mang nghĩa.

### 10.1. Không biến external file thành snapshot toàn bộ domain model

Nếu fixture có hàng trăm field nhưng consumer chỉ đọc 5 field, contract có nguy cơ khóa provider vào implementation detail. Dùng body tối thiểu đủ cho interaction. File lớn nên có lý do: schema phức tạp mà consumer dùng, validation errors, XML thực sự nhiều cấp hoặc binary được kiểm tra.

Một snapshot quá rộng có thể tăng số lần fail không cần thiết khi provider bổ sung field. Một snapshot quá lỏng lại không phát hiện field bị xóa. Review phải dựa vào hành vi consumer.

## 11. Null, empty và missing phải được thể hiện có chủ đích

Trong file JSON, ba trường hợp:

~~~json
{ "notes": null }
~~~

~~~json
{ "notes": "" }
~~~

~~~json
{}
~~~

không tương đương. Khi copy body từ database hoặc công cụ API, cần xác định contract thực sự cho phép trường hợp nào.

Ví dụ:

- `notes: null`: field có mặt, giá trị null.
- `notes: ""`: field có mặt, chuỗi rỗng.
- Không có `notes`: field vắng mặt.

Nếu consumer Java DTO dùng `String notes`, hai dạng null và absent đôi khi cùng map thành null, nhưng điều đó **không chứng minh HTTP contract giống nhau**. Nếu nghiệp vụ cần phân biệt presence, contract và client nên thể hiện rõ.

Tương tự:

~~~json
{ "items": [] }
~~~

khác:

~~~json
{ "items": null }
~~~

và khác:

~~~json
{ "items": {} }
~~~

Tệp mẫu giúp phát hiện hình dạng payload dễ hơn, nhưng chỉ khi generated test/stub dùng đúng file và matcher đủ chặt. Đừng sửa fixture để “cho giống response” trước khi hỏi phần nào là kỳ vọng của consumer.

## 12. Provider test thực thi với bodyFromFile thế nào?

Phía provider, Spring Cloud Contract plugin thường thực hiện chuỗi:

~~~mermaid
flowchart TD
  A["Contract source Groovy/YAML"] --> B["Tìm resource body file"]
  F["request.json / response.json"] --> B
  B --> C["Convert contract"]
  C --> D["Generate provider test"]
  D --> E["Base test class + Spring test context"]
  E --> G["Gọi endpoint implementation"]
  G --> H["Kiểm tra status, headers, body + matchers"]
  H --> I{"Kết quả"}
  I -->|"Pass"| J["Provider đáp ứng contract đã kiểm tra"]
  I -->|"Fail"| K["Mismatch report / build gate"]
~~~

**Body từ file không thay cho base test class.** Provider test vẫn cần:

- Đúng Spring profile/test mode.
- HTTP target là MockMvc, WebTestClient hoặc cơ chế phù hợp.
- Dữ liệu fixture/state để request trả đúng response.
- Phần mềm serialize/deserialize đúng version.
- Generated test được compile và chạy, không bị skip.

Nếu request mẫu chứa `customerId=CUS-TEST-91`, provider cần có điều kiện dữ liệu phù hợp. Một fixture chỉ tồn tại ở staging sẽ khiến CI flaky. Dùng test database riêng và synthetic data.

### 12.1. Điều gì xảy ra khi thay file nhưng không generate lại?

Nếu người viết sửa `response.json` sau khi các test và stubs đã được generate, generated code hoặc mappings có thể vẫn chứa giá trị cũ. Một lần chạy test không qua bước generate có thể không dùng thay đổi mới. Vì vậy, CI nên chạy lifecycle/goal cần thiết từ source sạch và xác nhận output được cập nhật.

Không sửa generated Java hoặc stub mapping để tránh phải sửa contract; đó là output. Nguồn có thẩm quyền là contract source và body fixture.

## 13. Stub generation và Stub Runner

Phía consumer, Spring Cloud Contract có thể tạo stub artifact từ cùng contract source. Trong stub mapping, request matcher quyết định request nào khớp; response body mẫu được trả lại để consumer test kiểm tra client.

~~~text
Contract DSL + request.json + response.json
       ↓
Spring Cloud Contract Maven/Gradle plugin
       ├── Generated provider test
       └── Stub mappings / stub artifact
                 ↓
           Maven repository
                 ↓
           Spring Cloud Contract Stub Runner
                 ↓
           Consumer HTTP client test
~~~

Vì vậy, một fixture response quá “đẹp” nhưng không phản ánh dữ liệu mà provider thật trả có thể làm **consumer Stub Runner test pass** trong khi provider verification fail. Hai phía cần chạy theo đúng vòng đời:

1. Consumer Stub Runner test xác nhận client xử lý stub như mong muốn.
2. Provider generated test xác nhận implementation trả response theo contract.
3. Stub artifact và provider artifact cùng có provenance về contract revision.
4. CI/CD phải biết version đã được kiểm tra trước khi phát hành.

### 13.1. Stub Runner không đọc file body trên máy consumer theo đường dẫn gốc

Thông thường consumer lấy **stub artifact đã đóng gói**; nó không cần truy cập `src/test/resources/contracts/.../response.json` từ repository provider. Do đó, nếu file bị thiếu khi đóng gói/generate, việc chạy Stub Runner sau đó không tự tìm lại đúng file trên máy developer.

Khi debug, kiểm tra mappings và artifact đã publish, không chỉ nhìn file source trên provider laptop.

## 14. Ví dụ lỗi validation 422 có body riêng

Tạo một interaction riêng cho request không hợp lệ. Ví dụ `invalid-request.json`:

~~~json
{
  "customerId": "CUS-TEST-91",
  "items": [
    {
      "sku": "SKU-BOOK-7",
      "quantity": 0,
      "unitPriceCents": 125000
    }
  ]
}
~~~

File `validation-error.json`:

~~~json
{
  "type": "https://api.example.com/problems/validation",
  "title": "Order validation failed",
  "status": 422,
  "code": "ORDER_VALIDATION_FAILED",
  "errors": [
    {
      "field": "items[0].quantity",
      "code": "MUST_BE_POSITIVE"
    }
  ]
}
~~~

Contract `invalid-order.groovy`:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Reject non-positive item quantity'

    request {
        method 'POST'
        url '/v1/orders'
        headers {
            contentType(applicationJson())
        }
        bodyFromFile('invalid-request.json')
    }

    response {
        status 422
        headers {
            contentType('application/problem+json')
        }
        bodyFromFile('validation-error.json')
    }
}
~~~

Ở đây **status 422 và Content-Type thuộc DSL**, còn body chi tiết nằm trong file. Consumer có thể rẽ nhánh theo `ORDER_VALIDATION_FAILED` và `MUST_BE_POSITIVE`; các error code nên được kiểm tra đủ chặt. Trường `title` hoặc `detail` có thể linh hoạt hơn nếu chỉ hiển thị cho con người.

### 14.1. Tránh phụ thuộc message văn bản

Nếu file validation chứa `"title": "Order validation failed"`, cân nhắc consumer có thực sự phụ thuộc chính xác câu chữ đó không. Thay đổi ngôn ngữ, dấu câu hoặc localization không nên làm hỏng contract nếu consumer chỉ cần mã lỗi. Dùng matcher phù hợp hoặc rút gọn body fixture theo nhu cầu.

## 15. Dữ liệu động: ID, timestamp, UUID và correlation ID

Một body file có thể chứa:

~~~json
{
  "orderId": "ORD-42",
  "createdAt": "2026-12-12T10:00:00Z",
  "correlationId": "test-correlation-42"
}
~~~

Nếu provider tạo các giá trị này động, exact matching dễ fail. Hướng xử lý:

1. **Xác định ý nghĩa:** consumer cần exact value hay chỉ cần kiểu/format?
2. **Giữ example ổn định:** file chứa giá trị mẫu hợp lệ.
3. **Khai báo matcher:** JSONPath regex/type/date-time matcher trong DSL được phiên bản hỗ trợ.
4. **Kiểm tra generated test và stub:** response provider được so khớp đúng, stub trả sample hợp lệ.
5. **Kiểm tra quan hệ:** nếu response ID phải bằng ID trong URL, matcher type đơn thuần chưa đủ; cần assertion/binding phù hợp.
6. **Không bỏ qua security:** correlation ID không chứa token hoặc PII.

### 15.1. Không dùng dữ liệu ngẫu nhiên ngay trong fixture

Đừng tạo file khác mỗi lần build bằng cách nhúng timestamp hiện tại hoặc random UUID không có seed, trừ khi quy trình thật sự cần và ghi lại provenance. Contract artifact nên được tạo từ source có thể tái lập. Dữ liệu động nên được mô tả bằng matcher và code ứng dụng, không phải bằng cách ngẫu nhiên hóa ví dụ rồi publish một contract mới ở mọi run.

### 15.2. Trường có quan hệ với nhau

Ví dụ `totalCents = sum(quantity * unitPriceCents)`. JSON type matcher không tự chứng minh quan hệ này. Contract có thể bảo vệ field shape/type, còn test nghiệp vụ cần assert phép tính. Đừng cố ép một file snapshot lớn giải quyết cả business invariants.

## 16. File encoding, newline và Content-Type

Các lỗi khó thấy khi dùng external body file thường đến từ **cách đọc bytes**.

| Vấn đề | Triệu chứng | Cách xử lý |
|---|---|---|
| UTF-8 vs encoding khác | Tiếng Việt có dấu bị lỗi | Chuẩn hóa encoding của fixture/build |
| UTF-8 BOM | Parser hoặc byte comparison bất thường | Quy định có/không BOM rõ ràng |
| CRLF vs LF | Exact text/bytes mismatch | Dùng quy ước line endings và editor config |
| Trailing newline | Response text khác expected | Kiểm tra byte cuối file |
| Sai Content-Type | Client dùng decoder sai | Khai báo media type đúng trong DSL |
| Charset trong header | Client decode khác | Ghi charset khi giao thức cần |
| File path case sensitivity | Local Windows pass, CI Linux fail | Giữ chữ hoa/thường trùng hoàn toàn |
| Binary mở bằng text editor | Bytes bị thay đổi | Không sửa file binary bằng công cụ text |

Ví dụ một file có `"city": "Đà Nẵng"`. Nếu tệp được lưu bằng encoding khác UTF-8 mà plugin/test mặc định dùng UTF-8, response có thể chứa ký tự lỗi. Đừng xem đó là lỗi của Jackson trước khi kiểm tra raw bytes và charset.

### 16.1. Content-Type phải phản ánh body

- JSON: `application/json`.
- Problem Details: `application/problem+json`.
- XML: `application/xml` hoặc media type contract quy định.
- PDF: `application/pdf`.
- PNG: `image/png`.
- Văn bản: `text/plain` cùng charset khi cần.

Một file có đuôi `.json` không tự buộc HTTP response dùng `application/json`. Header trong contract/provider vẫn quyết định nội dung được công bố cho consumer.

## 17. Khác biệt giữa Spring Cloud Contract và Pact về tệp body

Pact JVM cũng có thể sử dụng file fixture trong **consumer test**, nhưng cơ chế quản lý khác:

| Câu hỏi | Spring Cloud Contract | Pact JVM |
|---|---|---|
| Nguồn hợp đồng phổ biến | Groovy/YAML DSL trong repo/artifact | Consumer test tạo Pact JSON |
| Body fixture | `bodyFromFile` / `bodyFromFileAsBytes` trong DSL được hỗ trợ | Test code có thể đọc fixture rồi truyền vào Pact DSL |
| Provider verification | Generated provider tests | Pact verifier đọc Pact artifact |
| Stub/mock | SCC sinh stub mappings, Stub Runner tải artifact | Pact mock server chạy từ interaction consumer khai báo |
| Matching rules | Body matchers trong SCC DSL | Pact matching rules trong interaction |
| Phiên bản | Contract source/stub artifact version | Consumer version/Pact content trên Broker |
| CI publication | Maven artifact/stub repository theo workflow | Pact Broker publish Pact và verification results |

Ví dụ đọc JSON file trong một Pact consumer test Java:

~~~java
String sampleResponse = Files.readString(
    Path.of("src/test/resources/pact/fixtures/order-response.json"),
    StandardCharsets.UTF_8
);

// Trong DSL tương ứng, sử dụng sampleResponse làm body
// nếu Pact JVM version hỗ trợ kiểu body này.
~~~

Đọc file bằng Java không đồng nghĩa với `bodyFromFile` của SCC, và không tự tạo JSON type matchers. Nếu Pact DSL nhận body như một chuỗi, những trường động có thể được so sánh chặt hơn mong muốn. Khi cần kiểu/regex, ưu tiên matcher DSL rõ ràng như `PactDslJsonBody` hoặc API được version hỗ trợ.

### 17.1. Không coi SCC stub là Pact artifact

Stub Runner không tự publish Pact JSON lên Pact Broker. Pact Broker cũng không tự đọc file `bodyFromFile` trong Groovy DSL. Nếu dự án kết hợp cả hai, quản lý hai luồng version/provenance rõ ràng; không báo can-i-deploy xanh cho một SCC stub chỉ vì consumer đã tải được nó.

## 18. Tệp mẫu dùng chung: lợi ích và rủi ro

Một nhóm có thể muốn tái sử dụng `order-response.json` cho nhiều contract. Điều này giảm copy/paste nhưng làm tăng coupling:

- Thay một field phục vụ interaction A có thể vô tình sửa expectation của B.
- File trở nên “mẫu tổng hợp” chứa mọi field, kể cả những field consumer B không sử dụng.
- Reviewer khó biết contract nào bị ảnh hưởng bởi thay đổi fixture.
- Build artifact phụ thuộc một đường dẫn dùng chung dễ bị thiếu khi đóng gói contract dependency.

**Khuyến nghị:** ưu tiên fixture nhỏ, có owner rõ và colocated với interaction. Chỉ chia sẻ khi semantics thật sự giống nhau và có cách nhìn thấy tác động lên tất cả generated tests/stubs.

Nếu dùng helper tạo file, mã helper và seed phải thuộc cùng revision; CI không được chạy generator phụ thuộc vào dữ liệu bên ngoài không có version.

### 18.1. Giới hạn kích thước fixture

Một body mẫu nhiều MB có thể làm chậm convert, generate tests, stub packaging và CI artifact upload. Nếu contract chỉ cần vài header và một phần nội dung file lớn, cân nhắc kiểm tra kích thước, media type, checksum hoặc cấu trúc quan trọng bằng test chuyên biệt. Không nhất thiết lưu một binary production-sized trong mọi contract.

## 19. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Converter không tìm thấy `request.json` | Sai relative path hoặc file không được đóng gói | Thư mục contract, path, artifact content |
| Local pass nhưng CI Linux fail | Chữ hoa/thường trong tên file khác | Case sensitivity |
| Generated test dùng body cũ | Không clean/generate lại | Lifecycle, output generated sources |
| Stub trả response khác file hiện tại | Artifact stub cũ chưa republish | Stub version/checksum |
| Expected number, actual string | JSON fixture hoặc provider serializer sai kiểu | Raw JSON token, DTO, ObjectMapper |
| Exact ID mismatch | Fixture khóa giá trị động | Matcher hoặc provider state |
| XML mismatch | Namespace/encoding/whitespace khác | XML parser, raw bytes, matcher |
| PDF trả dữ liệu hỏng | Đọc binary bằng text hoặc sai content type | `bodyFromFileAsBytes`, media type, checksum |
| Test pass dù body không đúng | Matcher quá rộng hoặc test chưa chạy | Generated source, test count |
| JSON path matcher không có tác dụng | DSL syntax/version hoặc matcher đặt sai hướng | Generated tests/stub mapping |
| Null bị biến thành missing | Jackson NON_NULL hoặc fixture không đúng | Raw response và nullability |
| CI không nhận fixture | File bị bỏ khỏi commit/artifact | Git tracked files, packaging |
| Consumer Stub Runner không tìm thấy mapping | Stub artifact không chứa nội dung cần | Maven classifier/version và jar content |
| Test phụ thuộc customer thật | Fixture có PII hoặc gọi production | Synthetic data và sandbox |

### 19.1. Quy trình xử lý mismatch

Khi provider verification fail:

1. Xác định **contract revision** và tên body file.
2. Mở body mẫu để hiểu expected token/path; không chỉ nhìn ảnh màn hình.
3. Lấy raw response do provider trả từ report/log đã lọc.
4. So sánh status, headers trước rồi mới so body.
5. Kiểm tra JSON number/string/null/array/object hoặc binary bytes.
6. Kiểm tra matcher mà generated test thực sự sử dụng.
7. Kiểm tra provider fixture/state, mapper và serializer.
8. Sửa **source contract/file** hoặc provider implementation tùy bên sai.
9. Generate test/stub lại từ source sạch, rồi chạy đúng suite.
10. Ghi nhận phiên bản mới và kết quả test; không sửa output generated thủ công.

Một lỗi body file có thể đến từ source fixture, converter, generated test, provider implementation hoặc Stub Runner. Việc phân loại theo từng bước ngăn sửa sai lớp.

## 20. CI/CD: làm sao bảo đảm file mẫu đi cùng contract?

Một pipeline provider SCC nên có các bước:

~~~text
1. Checkout commit/build revision bất biến.
2. Resolve JDK, Maven/Gradle, Spring Boot/SCC versions được pin.
3. Lấy contract source và sidecar fixtures cùng revision.
4. Convert contract và resolve bodyFromFile references.
5. Generate provider tests / stub mappings.
6. Compile, chạy generated tests với provider implementation.
7. Lưu test reports và log khi fail.
8. Đóng gói stub artifact từ đúng contract revision.
9. Publish artifact bất biến sau khi gate cần thiết pass.
10. Consumer dùng đúng stub version để test client.
~~~

**Không cần file tồn tại trên máy developer mới có thể build.** CI phải lấy mọi tài nguyên từ repository hoặc contract artifact đã version hóa. Một path tuyệt đối tới máy dev là lỗi reproducibility.

### 20.1. Ví dụ POM ở mức khái niệm

~~~xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>${spring-cloud-contract.version}</version>
    <extensions>true</extensions>
    <configuration>
        <contractsDirectory>
            ${project.basedir}/src/test/resources/contracts
        </contractsDirectory>
        <baseClassForTests>
            com.acme.orders.contract.BaseContractTest
        </baseClassForTests>
    </configuration>
</plugin>
~~~

Mẫu chỉ minh họa plugin/trỏ contract directory; không phải POM đủ để build độc lập. Dự án còn cần dependency verifier, test framework/mode, Spring configuration và version alignment. Chọn goal/lifecycle theo plugin version, tránh gắn hai execution làm generate trùng.

### 20.2. Bằng chứng cần lưu khi CI fail

- Commit/source và contract dependency revision.
- Tên contract và tên file được tham chiếu.
- SCC plugin version, JDK/build tool.
- Generated test/stub mapping liên quan.
- Provider test report, mismatch path và response đã lọc.
- Cấu hình test profile và base class.
- Đường dẫn fixture đã resolve (không chứa secret).
- Lệnh để chạy lại sau khi checkout đúng revision.

Giữ log mà không lộ dữ liệu cá nhân; file fixture phải synthetic.

## 21. Bài tập thực hành

### Bài tập A — Tách một body JSON lớn khỏi Groovy DSL

Cho contract tạo đơn hàng đang chứa JSON inline với customer, items và shipping address.

Hãy:

1. Đưa request body sang `request.json`.
2. Đưa response body sang `response.json`.
3. Giữ method, URL, status, Content-Type, Location trong Groovy DSL.
4. Bảo đảm body vẫn có type number/boolean/array đúng.
5. Xác định field nào cần exact, field nào cần type/regex matcher.
6. Tạo provider state/fixture tổng hợp, không đọc production data.
7. Generate tests và stubs, đối chiếu kết quả với hợp đồng trước khi tách.

**Kỳ vọng:** việc tách file không làm thay đổi semantics mà consumer cần. Nếu có sự khác biệt, giải thích rõ điều nào do data example và điều nào do matcher.

### Bài tập B — Trả PDF từ body file

Một endpoint `GET /v1/invoices/INV-42/document` cần trả PDF.

Hãy xác định:

- Header `Content-Type` phù hợp.
- Vì sao `bodyFromFileAsBytes` phù hợp hơn text body.
- Những phần PDF nào consumer thực sự cần kiểm tra.
- Cách giữ PDF synthetic, kích thước hợp lý và tránh thông tin thật.
- Khi nào cần test thêm file signature/parser thay vì exact binary bytes.

### Bài tập C — Chẩn đoán contract pass nhưng consumer lỗi

Stub Runner trả `{"totalCents":"250000"}` còn consumer DTO yêu cầu `Long totalCents`.

Tìm câu trả lời:

- File JSON có hợp lệ không? Có.
- Kiểu JSON có đúng schema mong đợi không? Không, field là string.
- Một ObjectMapper có thể tự coercion không? Có thể, tùy cấu hình; không nên dựa vào nó.
- Cần sửa ở đâu? Kiểm tra fixture, contract và provider serializer; giữ numeric wire contract nếu consumer cần số.
- Test nào phải chạy lại? Generated provider tests và consumer Stub Runner/client tests.

## 22. Checklist review trước khi merge contract có body file

- [ ] Định dạng body phù hợp: JSON/XML/text hay binary.
- [ ] Dùng `bodyFromFile` cho text hoặc `bodyFromFileAsBytes` cho byte payload theo version hỗ trợ.
- [ ] Tất cả sidecar files được commit/version hóa cùng contract source.
- [ ] Đường dẫn tương đối hợp lệ, không dựa vào máy developer.
- [ ] Tên file và chữ hoa/thường khớp trên CI Linux.
- [ ] Content-Type/charset được khai báo đúng trong DSL.
- [ ] Status và headers quan trọng vẫn nằm trong contract.
- [ ] JSON number/string/boolean/null/array/object đúng wire schema.
- [ ] Không hiểu nhầm nullable với optional/missing.
- [ ] Ví dụ dùng synthetic data, không chứa PII/token/production payload.
- [ ] ID/timestamp động có matcher phù hợp, không exact quá mức.
- [ ] Business enum/error code cần thiết được kiểm tra đủ chặt.
- [ ] Không giả định bodyFromFile tự interpolate placeholder.
- [ ] JSONPath/XPath/body matchers được kiểm tra với plugin version đang dùng.
- [ ] Generated provider tests được compile và chạy; test count hợp lý.
- [ ] Stub mappings/response được sinh từ đúng contract revision.
- [ ] Stub artifact được publish với version bất biến.
- [ ] Consumer test gọi client production vào Stub Runner, không chỉ đọc file.
- [ ] Khi fail, lưu file/revision, generated test, log và mismatch.
- [ ] Không sửa generated code để che vấn đề từ source contract.

## 23. Tài liệu chính thức cần đối chiếu theo phiên bản

- [Spring Cloud Contract — HTTP contract DSL](https://docs.spring.io/spring-cloud-contract/reference/project-features-contract.html)
- [Spring Cloud Contract — Maven plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Stub Runner](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner.html)
- [Pact — Matching rules](https://docs.pact.io/getting_started/matching)
- [Pact JVM — Consumer JUnit 5](https://docs.pact.io/implementation_guides/jvm/consumer/junit5)

Khi áp dụng, kiểm tra lại **chính xác SCC release** đang được pin trong Maven/Gradle: tên DSL property, khả năng kết hợp body file với matchers, cách xử lý binary và cách resolve tài nguyên có thể thay đổi. Một ví dụ làm việc ở release mới chưa chắc dùng nguyên vẹn được ở bản cũ.

---

**Kết luận:** Tệp mẫu giúp giữ **HTTP contract DSL gọn và dễ đọc** khi request hoặc response có JSON/XML phức tạp hay binary content. Trong Spring Cloud Contract, `bodyFromFile` và `bodyFromFileAsBytes` tách ví dụ body khỏi định nghĩa status, headers và interaction; generated provider tests và stub mappings phải được tạo từ **cùng contract revision cùng file fixture**. File chỉ cung cấp dữ liệu mẫu, không tự tạo matcher, không tự thay biến và không thay thế việc kiểm tra consumer client thật. Khi quản lý đường dẫn, encoding, Content-Type, giá trị động, synthetic data và provenance trong CI/CD, nhóm Java/Spring có thể dùng body fixtures để bảo vệ tích hợp mà không biến contract thành snapshot khó bảo trì.

