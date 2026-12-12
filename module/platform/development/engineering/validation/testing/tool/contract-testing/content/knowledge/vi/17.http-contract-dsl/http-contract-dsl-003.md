# Mô tả request gồm method, URL, query, header và body

Một HTTP contract không chỉ mô tả JSON response. Trước khi provider trả kết quả, consumer phải tạo **một request có cấu trúc và ngữ nghĩa chính xác**: chọn đúng HTTP method, đường dẫn, tham số truy vấn, header và body. Sai một thành phần có thể khiến provider trả kết quả khác hoặc không hiểu request, dù hai service đều hoạt động tốt khi được kiểm thử riêng.

Ví dụ `order-service` gọi `catalog-service` để giữ hàng trong kho. Consumer gửi `POST /api/reservations?dryRun=false`, gắn header `Content-Type: application/json` và body chứa mã sản phẩm cùng số lượng. Nếu developer vô tình đổi `POST` thành `GET`, đổi `dryRun=false` thành `dryRun=true`, bỏ header xác thực hoặc serialize số lượng thành chuỗi, request đã thay đổi về hợp đồng. Kiểm thử hợp đồng cần phát hiện những sai lệch này trước khi các service triển khai độc lập.

Trong hệ Java/Spring, **Spring Cloud Contract** có DSL để mô tả request/response và sinh provider tests, stubs. **Pact JVM** cho consumer định nghĩa request dự kiến khi thực thi client thật trên mock server; provider verification kiểm tra interaction bằng implementation provider. Hai công cụ khác nhau về nguồn hợp đồng và API lập trình, nhưng đều đặt request làm một phần bằng chứng tương thích.

Bài này tập trung vào năm thành phần của request: **method, URL/path, query, headers và body**, cách diễn đạt chúng trong Spring Cloud Contract Groovy DSL, cách đối chiếu với Pact JVM, các ranh giới của matcher và những lỗi thường gặp khi kiểm thử HTTP.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Nhận diện method, path, query, headers và body trong một HTTP request.
2. Phân biệt giá trị bắt buộc phải khớp chính xác với giá trị cần matcher linh hoạt.
3. Viết contract cho request `GET` có query và request `POST` có JSON body.
4. Phân biệt `url`, `urlPath` và query parameters trong Spring Cloud Contract.
5. Mô tả header nội dung, header nghiệp vụ và header mang giá trị động mà không lộ secret.
6. Phân biệt JSON number, string, boolean, null, field vắng mặt và mảng.
7. Liên hệ contract DSL với Spring MVC controller, consumer client và generated tests.
8. Thiết kế các negative interactions để phát hiện breaking changes trong request.
9. Tránh over-specification, test xanh giả tạo và coupling giữa consumer và provider.
10. Kết nối contract verification với version và CI/CD.

## 2. Anatomy của một HTTP request

Ví dụ request:

```http
POST /api/reservations?dryRun=false&source=checkout HTTP/1.1
Host: inventory.internal
Accept: application/json
Content-Type: application/json
X-Correlation-Id: req-71a

{
  "productId": "KB-42",
  "quantity": 2,
  "customerId": "C-17"
}
```

Có năm phần cần quan sát:

| Thành phần | Trong ví dụ | Ý nghĩa |
|---|---|---|
| Method | `POST` | Yêu cầu provider xử lý thao tác nào |
| URL/path | `/api/reservations` | Định tuyến đến resource/operation |
| Query | `dryRun=false&source=checkout` | Chế độ xử lý, lọc, phân trang hoặc tham số bổ sung |
| Headers | `Accept`, `Content-Type`, `X-Correlation-Id` | Nội dung, định dạng, định danh request, điều kiện xử lý |
| Body | JSON có `productId`, `quantity`, `customerId` | Dữ liệu nghiệp vụ |

**Request contract không phải toàn bộ HTTP wire dump.** Thông thường nó chỉ khóa các phần consumer thật sự cần và provider cam kết hỗ trợ. Ví dụ `Host` có thể thay đổi theo môi trường, còn path và ý nghĩa `dryRun` cần giữ ổn định.

### Request khác response

Request mô tả điều **consumer gửi**; response mô tả điều **provider trả**. Trong Spring Cloud Contract, chúng nằm ở hai khối DSL khác nhau:

```groovy
Contract.make {
    request {
        // Method, URL, query, headers, body.
    }

    response {
        // Status, headers, body provider trả lại.
    }
}
```

Không nên đặt HTTP status 201 vào request hoặc đặt query parameters của client vào response chỉ vì chúng cùng xuất hiện trong một interaction.

## 3. Luồng tạo và xác minh contract

```mermaid
flowchart TD
    A["Consumer tạo HTTP request"]
    B["Contract mô tả method / URL / query / headers / body"]
    C["Provider implementation"]
    D["Provider verification"]
    E["Kết quả PASS / FAIL"]
    F["Pact Broker hoặc stub artifact"]

    A --> B
    B --> D
    C --> D
    D --> E
    E --> F
```

Với **Spring Cloud Contract**:
- Nhóm quản lý contract DSL, thường trong project provider hoặc contract repository theo kiến trúc được chọn.
- Plugin sinh tests để kiểm tra provider implementation.
- Có thể sinh stubs để consumer dùng trong test.
- Request trong DSL quyết định request được tạo cho provider verification và điều kiện matching phía stub; cách xử lý matcher phụ thuộc cấu hình/version.

Với **Pact**:
- Consumer test thực thi client thật với Pact mock server.
- Pact ghi tương tác cần thiết (request và response).
- Provider verifier đọc Pact và gửi request tới provider target.
- Pact Broker lưu Pact, verification results và metadata phiên bản.

Đừng nhầm `Spring Cloud Contract Groovy DSL` với `Pact JVM DSL`: chúng không chia sẻ cùng cú pháp, dù cùng mô tả HTTP interaction.

## 4. Method: hành động được yêu cầu

HTTP method là phần đầu tiên của contract request. Những method phổ biến:

| Method | Mục đích phổ biến | Điều cần chú ý khi kiểm thử |
|---|---|---|
| `GET` | Đọc resource hoặc danh sách | Query, response, không ngầm kỳ vọng side effect |
| `POST` | Tạo resource hoặc kích hoạt thao tác | Request body, Content-Type, idempotency key nếu có |
| `PUT` | Thay thế/cập nhật resource theo hợp đồng | Path ID, body đầy đủ, khả năng idempotent |
| `PATCH` | Cập nhật một phần | Content-Type patch format, null/absent semantics |
| `DELETE` | Xóa resource hoặc kết thúc liên kết | Path ID, status, điều kiện trước khi xóa |
| `HEAD` | Lấy metadata không có response body | Headers và status |

Trong Spring Cloud Contract Groovy DSL:

```groovy
request {
    method GET()
    url("/api/products/KB-42")
}
```

Một contract khác:

```groovy
request {
    method POST()
    url("/api/reservations")
}
```

**Method là ràng buộc có ý nghĩa**, không phải chi tiết có thể matcher bỏ qua. `GET` và `POST` trên cùng một path có thể trỏ tới các operation khác nhau. Chỉ kiểm tra URL mà bỏ method có thể khiến consumer test cho kết quả không đại diện cho request thực.

### Method và semantics

HTTP method mang ý nghĩa chuẩn (ví dụ `GET` là safe, `PUT` có semantics idempotent), nhưng contract không tự chứng minh implementation giữ được mọi tính chất đó. Nếu consumer dựa vào retry an toàn, cần thêm kiểm thử idempotency hoặc workflow tests. Contract test chỉ một request đơn lẻ không đủ chứng minh gọi lặp lại sẽ không sinh tác dụng phụ.

### Khi đổi method

Đổi `POST /api/reservations` thành `PUT /api/reservations/{id}` là thay đổi request contract, dù JSON body vẫn giống. Cần version/transition hỗ trợ cả đường cũ và mới, hoặc phối hợp consumer rollout. Provider verification phải giữ interaction cũ nếu consumer version cũ vẫn hoạt động.

## 5. URL: phân biệt path, path variable và query

Một URL có nhiều phần:

```text
https://inventory.internal/api/products/KB-42?includeStock=true
|-------- origin -------|---- path ----|---- query -----|
```

Đối với một consumer-provider HTTP contract, thường ta cần **path và query**, không khóa hostname/port phụ thuộc deployment. Host có thể thay đổi giữa local test, staging và production; path `/api/products/KB-42` vẫn là contract.

### 5.1. URL cố định

```groovy
request {
    method GET()
    url("/api/products/KB-42")
}
```

Phù hợp khi interaction cố ý dùng đúng path/ID đó và provider state tạo sản phẩm tương ứng.

### 5.2. URL path kèm query

```groovy
request {
    method GET()
    urlPath("/api/products") {
        queryParameters {
            parameter("category", "accessories")
            parameter("page", "0")
            parameter("size", "20")
        }
    }
}
```

`urlPath` là cách thường dùng để biểu diễn đường dẫn và query parameters tách biệt trong Groovy DSL. Syntax chi tiết nên được đối chiếu với release Spring Cloud Contract của project; ví dụ này minh họa cấu trúc DSL, không phải lời hứa mọi plugin version chấp nhận mọi overload giống nhau.

Lợi ích của việc tách path và query:
- Dễ nhìn thấy tham số nào thuộc contract.
- Dễ thêm matching rule cho từng parameter.
- Tránh lẫn ký tự phân cách `?` hoặc `&` với path.
- Giảm nguy cơ nhầm raw URL encoding với giá trị logic.

### 5.3. Path variable

Với API:

```http
GET /api/products/KB-42
```

`KB-42` là path segment. Nếu consumer chỉ cần một ID hợp lệ, matcher có thể cho phép dạng ID phù hợp thay vì khóa duy nhất `KB-42`. Tuy nhiên, nếu provider state của test thiết lập một entity cụ thể, giá trị cố định giúp test tái lập. Hãy lựa chọn matcher dựa trên **nghĩa của giá trị**.

### 5.4. Trailing slash và chữ hoa

`/api/products` khác `/api/products/` trong nhiều router. Một số proxy có thể chuẩn hóa dấu gạch chéo nhưng không được giả định tất cả môi trường đều làm vậy. Path thường phân biệt chữ hoa/chữ thường: `/api/Products` không nên mặc nhiên coi tương đương `/api/products`.

Contract nên dùng chính xác path mà consumer thật gửi. Không dựa vào mapping permissive trong test để che một thay đổi không được production chấp nhận.

## 6. Query parameters: tên, giá trị và trường hợp vắng mặt

Query là phần sau dấu `?`, thường dùng cho filter, sort, pagination và feature flags:

```http
GET /api/products?category=accessories&page=0&size=20&sort=price%2Casc
```

Ý nghĩa ở mức ứng dụng:
- `category = accessories`.
- `page = 0`.
- `size = 20`.
- `sort = price,asc` (dấu phẩy đã được percent-encode).

### DSL cho query

```groovy
request {
    method GET()
    urlPath("/api/products") {
        queryParameters {
            parameter("category", "accessories")
            parameter("page", "0")
            parameter("size", "20")
            parameter("sort", "price,asc")
        }
    }
}
```

Trong HTTP, query values là chuỗi ký tự trên wire, dù application controller có thể bind chúng thành `int`, `boolean` hoặc `enum`. Vì vậy, `page=0` và `page=zero` không tương đương; `true` và `1` cũng không nên coi giống nhau nếu provider chỉ hỗ trợ một dạng.

### Vắng mặt, rỗng và giá trị cụ thể

Ba request:

```http
GET /api/products
GET /api/products?category=
GET /api/products?category=accessories
```

không bắt buộc có cùng semantics:
- Vắng `category`: dùng default filter hoặc không lọc.
- `category=`: filter rỗng hoặc lỗi validation.
- `category=accessories`: chọn category cụ thể.

Nếu consumer dựa vào default behavior, contract phải có interaction **không gửi query** để bảo vệ default. Không thể chỉ kiểm thử `category=accessories` rồi suy ra request không có category luôn hoạt động.

### Multi-value query

Ví dụ:

```http
GET /api/products?tag=keyboard&tag=wireless
```

Hai giá trị có thể được biểu diễn bằng repeated query parameters, không phải một chuỗi dấu phẩy. Các dạng dưới đây cần phân biệt theo API:
- `tag=keyboard&tag=wireless`.
- `tag=keyboard,wireless`.
- `tag[]=keyboard&tag[]=wireless`.

Contract phải khớp cách client thực gửi và provider thực parse. Với multi-sort, thứ tự các giá trị có thể mang ý nghĩa ưu tiên; cần kiểm thử tương ứng.

### Thứ tự query parameters

Ở cấp HTTP nói chung, thứ tự các cặp query khác tên thường không phải một quy tắc nghiệp vụ. Tuy nhiên, repeated parameters như nhiều `sort` có thể dựa vào thứ tự. Đừng vô tình khóa raw query string theo thứ tự không quan trọng, nhưng cũng không loại bỏ thứ tự nếu consumer/provider coi nó là một phần semantics.

## 7. Encoding URL và ký tự đặc biệt

Khi truyền dấu cách, tiếng Việt, dấu phẩy, dấu `+` hoặc ký tự `&` trong query, consumer cần percent-encode đúng. Ví dụ giá trị logical `bàn phím cơ` không nên được ghép nguyên xi vào URL bằng phép cộng chuỗi không qua encoder.

Một ví dụ nguy hiểm:

```java
String url = "/api/products?search=" + userInput;
```

Nếu `userInput` là `A&B`, provider có thể hiểu thành hai parameters. Dùng URI builder/HTTP client phù hợp để encode.

Ví dụ Spring `UriComponentsBuilder` mang ý nghĩa minh họa:

```java
URI uri = UriComponentsBuilder
    .fromPath("/api/products")
    .queryParam("search", searchTerm)
    .build()
    .encode()
    .toUri();
```

Cú pháp và encode behavior cần phù hợp Spring version và cách client thêm base URL. Contract test phải gọi client thật để kiểm tra encoding, không tạo request Pact bằng cách hard-code URL đúng rồi không gọi client.

### Ký tự path đặc biệt

Path variable chứa dấu `/` có thể cần quy tắc encoding riêng vì slash là path separator. Nếu ID có thể chứa slash, cần quyết định URL shape và cách encode rõ ràng. Không tạo matcher quá rộng cho mọi ký tự rồi giả định gateway/router chấp nhận.

## 8. Headers: metadata của request cũng là contract

Headers có thể thuộc nhiều nhóm:

| Header | Vai trò | Khi nào nên đưa vào contract |
|---|---|---|
| `Content-Type` | Định dạng body gửi đi | Khi provider parse body theo media type |
| `Accept` | Định dạng response consumer chấp nhận | Khi content negotiation là dependency |
| `Authorization` | Thông tin chứng thực | Kiểm tra sự hiện diện/định dạng/chính sách, không ghi secret thật |
| `X-Correlation-Id` | Truy vết xuyên dịch vụ | Nếu provider cần hoặc trả lại correlation ID |
| `Idempotency-Key` | Nhận diện request lặp | Nếu API yêu cầu deduplication |
| `If-Match` | Conditional update dựa trên ETag | Nếu consumer sử dụng optimistic concurrency |
| `X-Tenant-Id` | Phân vùng tenant | Nếu API có semantics đa tenant |

### Headers trong Groovy DSL

```groovy
request {
    method POST()
    url("/api/reservations")

    headers {
        contentType(applicationJson())
        header("Accept", "application/json")
        header("X-Correlation-Id", "req-71a")
    }
}
```

Ví dụ dùng helper `contentType(applicationJson())` cho Content-Type, cùng `header(name, value)` cho header riêng. Nếu consumer không yêu cầu một header, đừng khóa header đó chỉ vì thư viện test tình cờ thêm nó.

### Header name và value

Theo semantics HTTP, **header field names không phân biệt chữ hoa/chữ thường**. `Content-Type` và `content-type` biểu thị cùng field. Nhưng giá trị có thể có quy tắc riêng: media type, token, structured values, danh sách hoặc giá trị opaque. Không tự lower-case mọi header value.

Header có thể lặp lại; một số HTTP clients/proxies gộp giá trị. Nếu hợp đồng phụ thuộc nhiều giá trị, phải mô tả behavior được hỗ trợ; đừng so sánh raw header block một cách ngây thơ.

### Content-Type vs Accept

- `Content-Type: application/json` diễn tả format của **request body**.
- `Accept: application/json` yêu cầu format mà consumer có thể chấp nhận trong **response**.

Một request `GET` thường không có body; thêm `Content-Type` vào GET không phải lúc nào cũng cần. Ngược lại, POST body JSON mà thiếu đúng media type có thể bị Spring MVC từ chối với 415 hoặc bind sai.

Một API có thể chấp nhận `application/json;charset=UTF-8` hoặc media type vendor-specific. Nếu consumer/provider không phụ thuộc exact charset parameter, tránh matcher quá chặt chỉ vì một sample header.

## 9. Header động và bảo mật

Contract không nên chứa bearer token thật, API key, mật khẩu hoặc cookie phiên đăng nhập. Dùng test token giả, stub security context hoặc matcher phù hợp.

Ví dụ mô tả ý tưởng:

```http
Authorization: Bearer test-token-for-contract
X-Correlation-Id: req-71a
```

Token này chỉ là fixture, không phải credential dùng được trên hệ thống thật. Nếu provider có validation JWT, hãy dùng token được ký bằng khóa test hoặc security configuration dành riêng cho test; phải kiểm tra flow bảo mật bằng test chuyên biệt tương ứng.

Một contract yêu cầu `Authorization` có mặt **không tự chứng minh** hệ thống phân quyền chính xác giữa các tenant/role. Những trường hợp 401/403 và authorization policy cần interactions hoặc security tests riêng.

### Không matcher quá rộng

Nếu test chỉ dùng matcher “mọi chuỗi đều hợp lệ” cho header tenant, provider có thể chấp nhận tenant sai mà Pact vẫn PASS. Với identifier có cú pháp xác định, dùng regex hoặc exact value đại diện cho dependency. Với token opaque, có thể chỉ cần presence/format ở contract level và để security integration tests xác minh chữ ký/hạn dùng.

### Correlation ID

Nếu provider yêu cầu `X-Correlation-Id` theo mẫu UUID, contract có thể kiểm tra định dạng thay vì một ID cố định. Nhưng provider verification phải kiểm tra behavior tương ứng: liệu request có đi qua filter/tracing và header có được truyền tiếp khi đó là cam kết của API.

## 10. Body: cấu trúc và kiểu dữ liệu

Body thường là JSON trong API Java/Spring nhưng cũng có thể là XML, form-urlencoded, multipart hoặc binary. Một request body là **payload thực tế trên wire**, không chỉ Java object trong client.

Ví dụ JSON:

```json
{
  "productId": "KB-42",
  "quantity": 2,
  "dryRun": false,
  "tags": ["checkout", "priority"],
  "note": null
}
```

Những chi tiết dễ gây breaking:

| Cấu trúc | Đúng | Sai/khác semantics |
|---|---|---|
| Product ID | `"KB-42"` (string) | `42` (number) |
| Quantity | `2` (number) | `"2"` (string) |
| Dry run | `false` (boolean) | `"false"` (string) |
| Tags | `["checkout"]` (array) | `"checkout"` (string) |
| Nullable note | `"note": null` | Field `note` vắng mặt nếu provider phân biệt |
| Object | `"address": {"city":"Hanoi"}` | `"address": "Hanoi"` |
| Field name | `productId` | `product_id` nếu API chưa hỗ trợ alias |

### JSON object trong Groovy DSL

```groovy
request {
    method POST()
    url("/api/reservations")

    headers {
        contentType(applicationJson())
    }

    body(
        productId: "KB-42",
        quantity: 2,
        dryRun: false,
        tags: ["checkout", "priority"],
        note: null
    )
}
```

Khi body được khai báo qua Groovy map/list, JSON serialization phải giữ đúng kiểu: number là number, boolean là boolean, list là array. Không viết mọi thứ thành chuỗi chỉ vì DSL cho phép truyền string values.

### Field absent khác JSON null

Hai body:

```json
{"productId":"KB-42"}
```

và

```json
{"productId":"KB-42","note":null}
```

không nhất thiết tương đương. Ví dụ PATCH:
- Field `note` vắng: không thay đổi ghi chú hiện có.
- `note: null`: xóa ghi chú.

Nếu consumer phụ thuộc phân biệt này, cần có contract case riêng cho absent và explicit null. Không làm matcher “nullable” vô tình biến quy tắc nghiệp vụ thành quá rộng.

### Body của GET

Không nên tự giả định mọi GET bắt buộc có body rỗng hoặc mọi server từ chối GET body. Theo thực tiễn interoperable API, các thao tác đọc thường truyền filter trong query, không dùng request body GET trừ khi hai bên định nghĩa rõ. Contract nên chỉ mô tả body nếu consumer thật sự gửi và provider cam kết hỗ trợ.

## 11. Một contract GET đầy đủ: method, URL, query, headers

Ví dụ yêu cầu danh sách sản phẩm đã kích hoạt trong một category.

```http
GET /api/products?category=keyboards&active=true&page=0&size=2
Accept: application/json
X-Client-Name: order-service
```

Groovy DSL:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Get active keyboard products for checkout"

    request {
        method GET()
        urlPath("/api/products") {
            queryParameters {
                parameter("category", "keyboards")
                parameter("active", "true")
                parameter("page", "0")
                parameter("size", "2")
            }
        }

        headers {
            header("Accept", "application/json")
            header("X-Client-Name", "order-service")
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            content: [
                [id: "KB-42", name: "Keyboard A", active: true],
                [id: "KB-43", name: "Keyboard B", active: true]
            ],
            page: [number: 0, size: 2]
        )
    }
}
```

**Phân tích request:**
- `GET` khác POST/PATCH; provider cần routing tương ứng.
- `urlPath` bảo vệ path `/api/products`.
- `queryParameters` bảo vệ các giá trị mà consumer gửi.
- `Accept` bảo vệ format response mà client yêu cầu.
- `X-Client-Name` chỉ nên là requirement nếu provider thực sự cần hoặc consumer dùng nó như một phần hợp đồng.

**Phân tích response:** status 200, Content-Type JSON và structure của response được test; đó là phần còn lại của interaction. Trong một hệ thống thực, fixture của provider state phải tạo đúng hai sản phẩm và test dữ liệu/ứng dụng thực ở request boundary.

Nếu consumer không bao giờ gửi `X-Client-Name`, đừng đưa header đó vào contract chỉ để làm mẫu “đầy đủ”; một contract giả nhu cầu sẽ tăng coupling và có thể khiến provider verification xanh trong khi client thực không gửi header.

## 12. Một contract POST đầy đủ với JSON body

Giả sử `order-service` tạo reservation ở `inventory-service`:

```http
POST /api/reservations?dryRun=false
Accept: application/json
Content-Type: application/json
X-Correlation-Id: req-71a

{
  "productId": "KB-42",
  "quantity": 2,
  "customerId": "C-17"
}
```

Groovy DSL:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Reserve two units for checkout"

    request {
        method POST()

        urlPath("/api/reservations") {
            queryParameters {
                parameter("dryRun", "false")
            }
        }

        headers {
            contentType(applicationJson())
            header("Accept", "application/json")
            header("X-Correlation-Id", "req-71a")
        }

        body(
            productId: "KB-42",
            quantity: 2,
            customerId: "C-17"
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "R-900",
            status: "RESERVED"
        )
    }
}
```

Contract trên thể hiện **một interaction cụ thể**, hữu ích làm ví dụ khởi đầu cho DSL HTTP. Trong dự án thật, generated provider test phải chạy trên provider có state tương ứng: tồn tại `KB-42`, tồn kho đủ 2 đơn vị, khách hàng `C-17` được phép giữ hàng và các dependency ngoài boundary được điều khiển.

### Kiểm tra từng thành phần

| Phần request | Nếu consumer làm sai | Lỗi có thể xuất hiện |
|---|---|---|
| Method `POST` | Gửi `GET` | 404/405 hoặc operation khác |
| Path `/api/reservations` | Gửi `/reservations` | Không tìm thấy endpoint |
| Query `dryRun=false` | Đổi `true` | Chỉ mô phỏng, không tạo reservation |
| `Content-Type` | Gửi `text/plain` | 415 hoặc bind không đúng |
| `Accept` | Yêu cầu XML không được hỗ trợ | 406 hoặc representation khác |
| `X-Correlation-Id` | Thiếu header bắt buộc | 4xx hoặc thiếu trace |
| `quantity: 2` | Gửi string `"2"` | Validation/type mismatch |
| `productId` | Rename thành `sku` | Provider không bind field theo hợp đồng |

Status 201 ở response không đủ chứng minh request đúng: một mock quá rộng có thể trả 201 cho mọi body. Consumer contract test cần **thực thi HTTP client thật** và để mock server kiểm tra request; provider test cần kiểm tra endpoint implementation thật.

## 13. Matcher cho request: chính xác hay linh hoạt?

Nếu contract khóa mọi giá trị, một request khác ID nhưng vẫn hợp lệ có thể bị từ chối trong test. Nếu matcher quá rộng, provider có thể thay đổi schema hoặc chấp nhận dữ liệu sai mà test không bắt được.

Nguyên tắc chọn matcher:

| Thuộc tính | Phương án thường hợp lý | Lý do |
|---|---|---|
| Method | Exact | Là operation |
| Stable path prefix | Exact | Là phần định tuyến |
| Path ID động | Regex/type phù hợp | Giá trị thay giữa requests |
| Query name | Exact | Provider bind theo tên |
| Enum query value | Exact/set giới hạn | Thay giá trị có thể đổi business behavior |
| Page index | Kiểm tra representation và boundary | String wire nhưng bind thành int |
| Content-Type | Media type phù hợp | Provider phụ thuộc parser |
| Correlation ID | Format matcher | ID thay mỗi request |
| Auth token | Test-safe value/matcher | Không lưu secret thật |
| Body field name | Exact khi field được yêu cầu | Provider deserialize theo tên |
| JSON number/boolean | Type matcher và cases cần thiết | Tránh number thành string |
| Timestamp/UUID | Format matcher | Không khóa giá trị sinh động |

### Groovy bodyMatchers cho request

Một ví dụ đơn giản:

```groovy
request {
    method POST()
    url("/api/reservations")

    headers {
        contentType(applicationJson())
    }

    body(
        productId: "KB-42",
        quantity: 2,
        customerId: "C-17"
    )

    bodyMatchers {
        jsonPath('$.productId', byRegex('[A-Z]{2}-[0-9]+'))
        jsonPath('$.quantity', byType())
    }
}
```

Đây là mẫu ý tưởng dùng Spring Cloud Contract body matchers. Cần kiểm tra cú pháp, giới hạn matcher và chiều matching của plugin version đang dùng. Request matching ở stub-side và provider test generation có cách sử dụng producer/consumer values khác nhau; không suy từ một regex ở request rằng provider verification tự xác minh mọi nhánh dữ liệu.

**Matcher không thay thế business rule.** Regex `[A-Z]{2}-[0-9]+` không chứng minh product ID tồn tại, còn `byType()` cho quantity không chứng minh `quantity > 0`. Các quy tắc đó cần state setup, negative contract case hoặc test nghiệp vụ.

### Matcher ở URL hoặc headers

DSL cũng có thể hỗ trợ matcher cho path/query/header theo API release. Chỉ dùng matcher khi có nguồn biến động thật. Với `dryRun=false` là một flag quyết định nghiệp vụ, exact matching thường hữu ích hơn matcher “mọi chuỗi”.

## 14. Phân biệt giá trị từ consumer và provider trong SCC

Spring Cloud Contract có khái niệm **consumer-side** và **producer-side** values trong DSL. Có thể dùng các biểu thức dạng `value(consumer(...), producer(...))` hoặc shorthand do DSL version cung cấp để mô tả giá trị chính xác và matcher ở hai phía.

Tại sao cần phân biệt?

- Phía **consumer/stub** cần chấp nhận request hợp lệ của client, đôi khi có giá trị động (UUID, timestamp, correlation ID).
- Phía **provider-generated test** cần tạo request thực tế có một giá trị cụ thể mà application và fixture có thể xử lý.
- Phần response cho consumer có thể cần một sample value hợp lệ, còn provider verification cần matching rule thích hợp để chấp nhận ID động.

Nếu copy một regex string làm request fixture gửi tới provider, provider có thể nhận nguyên literal regex thay vì ID hợp lệ. Ngược lại, nếu khóa mọi ID vào một string cứng, stub có thể từ chối các request hợp lệ khác.

Thiết kế đúng thường là **mẫu matching linh hoạt ở nơi phải linh hoạt, và example value ổn định ở nơi test cần dữ liệu cụ thể**. Cú pháp chính xác phụ thuộc phiên bản Groovy/YAML DSL; trước khi đưa vào build thật cần đối chiếu release Spring Cloud Contract đang sử dụng.

## 15. JSON body: matcher cho object, array và cấu trúc lồng nhau

Ví dụ request có danh sách mặt hàng:

```json
{
  "customerId": "C-17",
  "items": [
    {"sku": "KB-42", "quantity": 2},
    {"sku": "MS-07", "quantity": 1}
  ],
  "delivery": {
    "country": "VN",
    "priority": false
  }
}
```

Groovy DSL:

```groovy
request {
    method POST()
    url("/api/orders")

    headers {
        contentType(applicationJson())
    }

    body(
        customerId: "C-17",
        items: [
            [sku: "KB-42", quantity: 2],
            [sku: "MS-07", quantity: 1]
        ],
        delivery: [
            country: "VN",
            priority: false
        ]
    )
}
```

Những dependency cần quyết định:

1. `items` có bắt buộc ít nhất một phần tử không?
2. Thứ tự các item có ý nghĩa không?
3. SKU có định dạng giới hạn không?
4. Số lượng là integer dương hay chỉ là number?
5. `delivery` là object bắt buộc hay optional?
6. `country` là ISO country code hay mọi chuỗi?
7. `priority` khi vắng mặt có khác `false` không?
8. Provider có chấp nhận unknown fields không?

Một Pact/SCC JSON matcher kiểu thường so khớp cấu trúc/kiểu nhưng không tự bảo đảm mọi quan hệ nghiệp vụ, ví dụ tổng số quantity, uniqueness của SKU hoặc stock availability. Cần thêm tests cho business invariants nếu consumer dựa vào chúng.

### Thứ tự key JSON

Trong JSON object, thứ tự property thường không phải dependency nghiệp vụ; matcher không nên khóa thứ tự serialization của key nếu consumer không phụ thuộc nó. Nhưng **thứ tự các phần tử trong JSON array có thể mang ý nghĩa** (ví dụ thứ tự sản phẩm, tuyến xử lý). Với array, cần định nghĩa rõ test nên kiểm tra thứ tự hay chỉ cấu trúc từng phần tử.

## 16. Các content types khác JSON

Không phải mọi request body đều là JSON.

### application/x-www-form-urlencoded

Ví dụ:

```http
POST /api/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
```

Request cần mã hóa key-value theo form rules. Đừng đưa một JSON object vào body rồi vẫn gắn Content-Type form-urlencoded; provider sẽ parse khác.

### multipart/form-data

Dùng khi upload file kèm metadata. Request gồm multipart boundary, form fields và binary bytes. Boundary thường do HTTP client tự sinh; contract không nên khóa một boundary ngẫu nhiên nếu nó không mang ý nghĩa nghiệp vụ. Cần kiểm tra phần bắt buộc: field name, media type, filename nếu thực sự cần và định dạng dữ liệu.

### text/plain hoặc XML

Khi provider công khai endpoint dạng text/XML, contract phải mô tả body và header tương ứng. Không mặc định helper `applicationJson()` cho mọi request.

### Binary/gzip

Nếu consumer gửi binary hoặc content encoding, cần test ở đúng mức: Content-Type, Content-Encoding, kích thước/format payload, checksum hoặc phần dữ liệu quan trọng. Một DSL JSON body không đại diện cho toàn bộ trường hợp upload binary.

## 17. Từ contract DSL tới Spring MVC controller

Giả sử provider có endpoint:

```java
@RestController
@RequestMapping("/api/reservations")
class ReservationController {

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<ReservationResponse> reserve(
            @RequestParam(defaultValue = "false") boolean dryRun,
            @RequestHeader("X-Correlation-Id") String correlationId,
            @Valid @RequestBody ReservationRequest request) {

        ReservationResponse result =
            reservationService.reserve(request, dryRun, correlationId);

        return ResponseEntity.status(HttpStatus.CREATED).body(result);
    }
}
```

Và request model:

```java
public record ReservationRequest(
    String productId,
    int quantity,
    String customerId
) {}
```

Kết nối giữa request contract và controller:

| Contract | Spring binding |
|---|---|
| `POST` | `@PostMapping` |
| `/api/reservations` | `@RequestMapping` + mapping method |
| `dryRun=false` | `@RequestParam` |
| `X-Correlation-Id` | `@RequestHeader` |
| `Content-Type: application/json` | `consumes` và JSON converter |
| `productId`, `quantity`, `customerId` | `@RequestBody` + deserialization |
| JSON shape | DTO và serializer/deserializer |
| Validation | `@Valid` và constraints (nếu được cấu hình) |

Nếu developer đổi param name từ `dryRun` sang `simulate` mà không giữ alias, consumer có thể vẫn gửi `dryRun` nhưng controller không bind theo kỳ vọng. Nếu đổi header sang `X-Trace-ID`, request cũ có thể bị từ chối. Nếu đổi DTO field từ `productId` sang `sku` mà không map alias, JSON cũ có thể parse sai.

Contract test có giá trị khi nó đi qua endpoint/controller thật. Nếu base class chỉ trả response hard-coded hoặc mock chính controller, test không chứng minh request binding thực tế đáp ứng DSL.

## 18. Consumer-side Pact JVM: biểu diễn request tương tự

Spring Cloud Contract Groovy DSL thường được dùng ở phía provider-managed contract. Pact JVM consumer test có thể diễn đạt interaction tương tự nhưng bằng builder API khác.

Ví dụ Pact consumer request:

```java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact reserveProduct(PactDslWithProvider builder) {
    return builder
        .given("product KB-42 has sufficient stock")
        .uponReceiving("a reservation request")
        .path("/api/reservations")
        .query("dryRun=false")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json",
            "Accept", "application/json",
            "X-Correlation-Id", "req-71a"
        ))
        .body(new PactDslJsonBody()
            .stringType("productId", "KB-42")
            .integerType("quantity", 2)
            .stringType("customerId", "C-17"))
        .willRespondWith()
        .status(201)
        .body(new PactDslJsonBody()
            .stringType("reservationId", "R-900")
            .stringValue("status", "RESERVED"))
        .toPact();
}
```

Mẫu mang tính minh họa, cần import, extension/lifecycle và API phù hợp Pact JVM version. Vị trí `.query(...)`, `.headers(...)` và `.body(...)` thuộc phần request trước `.willRespondWith()`; status/body sau đó mô tả response.

Điểm quan trọng hơn cú pháp cụ thể: **consumer test phải dùng HTTP client thực của consumer** để gọi mock server và xác nhận mock nhận đúng request. Nếu chỉ tạo Pact DSL rồi không thực thi client, không đủ bằng chứng rằng code consumer gửi đúng method/query/header/body.

### Provider verification

Provider test trỏ Pact verifier tới Spring application, chuẩn bị state “product has sufficient stock”, gửi request đã mô tả, và so khớp response. Provider verification không tự chứng minh consumer client đã gửi đúng nếu consumer test bị bỏ qua.

### Không tự động đồng nhất hai DSL

SCC Groovy DSL và Pact JVM có các model matching riêng. Không copy code SCC vào Pact hoặc giả định cùng một regex/matcher có cùng chiều áp dụng. Với tổ chức sử dụng cả hai, cần xác định contract nguồn chính cho từng service boundary và tránh duy trì hai đặc tả mâu thuẫn.

## 19. Generated provider tests và base class

Với Spring Cloud Contract, plugin đọc contract DSL, sinh test và đưa vào test compilation/execution. Provider cần base class khởi động application context và cấu hình target phù hợp.

Ví dụ base class theo hướng Spring MVC + RestAssured MockMvc:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
public abstract class ContractVerifierBase {

    @Autowired
    WebApplicationContext context;

    @BeforeEach
    void setUp() {
        RestAssuredMockMvc.webAppContextSetup(context);
    }
}
```

Import, JUnit version và cấu hình test mode phải khớp plugin release. Nếu generated tests dùng HTTP client trỏ random port, base class cần target tương ứng thay vì MockMvc setup.

**Base class cần chuẩn bị provider state**, không chỉ khởi động Spring. Contract POST reservation có thể cần một product với đủ tồn kho. Nếu provider application tìm thấy product từ dữ liệu local vô tình tồn tại, test có thể xanh trên máy developer và đỏ trên CI.

### Fixtures độc lập

Mỗi test:
- Chuẩn bị dữ liệu qua fixture service hoặc test repository.
- Cô lập namespace hoặc reset an toàn.
- Commit dữ liệu trước khi request chạy ở thread khác.
- Không phụ thuộc test trước đã tạo record.
- Cleanup đúng dữ liệu nó sở hữu.
- Không dùng credential production.

Nếu generated provider tests chạy song song, đặc biệt cẩn thận với `deleteAll()` dùng chung database, cache singleton và stub mappings toàn cục.

## 20. Negative request contracts

Một hợp đồng có giá trị không chỉ mô tả “happy path”. Nếu consumer xử lý lỗi validation hoặc auth, cần có interactions tương ứng.

### Thiếu trường body bắt buộc

```http
POST /api/reservations
Content-Type: application/json

{"quantity": 2}
```

Provider có thể trả 400 cùng error schema đã công bố. Nếu consumer dựa vào error code cụ thể, contract cần mô tả cả response lỗi.

### Quantity âm hoặc bằng 0

```json
{"productId":"KB-42","quantity":0,"customerId":"C-17"}
```

Contract có thể yêu cầu 422 hoặc 400 tùy API. Không suy ra status chuẩn cho mọi provider; hãy mô tả đúng behavior mà consumer cần và provider cam kết.

### Header thiếu hoặc không hợp lệ

Request thiếu `X-Correlation-Id` có thể được provider tự sinh correlation ID hoặc bị từ chối — tùy contract. Header `Authorization` thiếu có thể dẫn tới 401; thiếu quyền có thể dẫn tới 403. Negative cases cần test security boundary thích hợp, không chỉ một mock response.

### Query sai giá trị

```http
GET /api/products?page=-1&size=0
```

Nếu consumer có logic fallback khi gặp lỗi, contract cần chứa error case đó. Nếu consumer không bao giờ gửi giá trị sai, có thể để provider validation/integration tests bảo vệ boundary mà không mở rộng Pact quá mức.

### Unsupported Content-Type

```http
POST /api/reservations
Content-Type: text/plain

productId=KB-42
```

Nếu controller chỉ `consumes = application/json`, có thể trả 415. Contract hoặc integration test giúp phát hiện khi provider vô tình chấp nhận/parse format khác với policy.

## 21. Những yếu tố dễ bị nhầm là contract nhưng thực ra là môi trường

Một số chi tiết xuất hiện trong request log nhưng thường không nên khóa vào hợp đồng:
- Hostname của pod/cluster.
- Port ngẫu nhiên của test server.
- Connection: keep-alive.
- User-Agent do HTTP client version tự sinh (trừ khi nghiệp vụ cần).
- Header `Date` do proxy tạo.
- Thứ tự các header.
- Cách HTTP client viết hoa header names.
- JSON whitespace hoặc thứ tự key object.
- Correlation ID cụ thể của mỗi lần chạy.

Nếu khóa chúng một cách vô ích, test dễ đỏ khi nâng HTTP client mà không có breaking change thực. Ngược lại, không được bỏ qua thông tin thật sự cần thiết như `Idempotency-Key` hoặc tenant header nếu provider behavior phụ thuộc vào nó.

**Giữ contract đủ chặt để bảo vệ behavior và đủ linh hoạt để cho phép thay đổi implementation hợp lệ.**

## 22. Những thay đổi request dễ gây breaking change

| Thay đổi | Rủi ro | Cách tiến hóa |
|---|---|---|
| `GET` sang `POST` | Consumer cũ vẫn gọi method cũ | Hỗ trợ song song hoặc version endpoint |
| Rename path | 404/405 | Giữ redirect/alias nếu semantics cho phép, verify cả hai |
| Rename query param | Mất filter/option | Chấp nhận param cũ trong giai đoạn chuyển đổi |
| Đổi default query | Behavior thay dù request không đổi | Contract cho request vắng param, opt-in version mới |
| Thay query scalar thành repeated values | Parser hoặc client đổi | Hỗ trợ format cũ và mới có quy tắc rõ |
| Bắt buộc header mới | Consumer cũ bị 4xx | Cho phép header optional hoặc rollout consumer trước |
| Đổi Content-Type yêu cầu | 415 hoặc deserialization sai | Hỗ trợ media types theo giai đoạn |
| Rename JSON field | Provider không bind field cũ | Dùng alias/version contract |
| Number thành string | Validation hoặc tính toán sai | Giữ wire type hoặc version schema |
| `null` thay cho field absent | PATCH có thể xóa dữ liệu | Mô tả semantics và test riêng |
| Thay request body object thành array | JSON structure breaking | Version endpoint/contract |
| Siết regex ID/enum | Từ chối giá trị consumer hiện gửi | Kiểm tra deployed consumers trước |
| Đổi auth scheme | Request cũ không hợp lệ | Chuyển đổi có thời hạn, security tests bổ sung |

Một thay đổi “chỉ ở request” có thể là breaking dù provider vẫn trả cùng response shape với request mới. Đánh giá tương thích phải căn cứ consumer versions đang chạy, không chỉ source branch mới nhất.

## 23. Bảo vệ contract trong CI/CD

Một luồng triển khai với Pact:

```mermaid
flowchart TD
    A["Consumer HTTP client test"]
    B["Pact request/response artifact"]
    C["Publish consumer version + branch"]
    D["Provider verification"]
    E["Publish provider version + result"]
    F["can-i-deploy vào environment"]
    G["Deploy / record deployment"]

    A --> B --> C --> D --> E --> F --> G
```

Những điều cần kiểm tra:
1. Consumer test có chạy client thực không?
2. Pact có mô tả đủ method/path/query/headers/body mà consumer cần không?
3. Consumer version có gắn với artifact build bất biến không?
4. Provider verification có chạy trên implementation thật không?
5. Provider states có tái lập và độc lập không?
6. Verification results có được publish cho đúng provider version không?
7. Gate `can-i-deploy` có chọn đúng environment và deployed/released consumers không?
8. Có bảo vệ các consumer phiên bản cũ khi provider đổi request semantics không?

Với Spring Cloud Contract, thay vì Pact Broker workflow, plugin sinh provider tests và stubs. CI cần xác minh generated tests thật sự được thực thi, publish stub artifact có version và consumer Stub Runner tests dùng đúng stub. Nếu build xanh nhưng không có test nào được sinh, đó không phải bằng chứng provider đáp ứng HTTP contract.

### Đừng test một artifact rồi deploy artifact khác

Version được verify phải ánh xạ tới artifact provider/consumer thực được phát hành. Rebuild hoặc thay dependency sau khi verification mà vẫn giữ version metadata cũ có thể làm compatibility evidence sai lệch.

## 24. Chẩn đoán lỗi theo thành phần request

| Hiện tượng | Thành phần nghi ngờ | Kiểm tra đầu tiên |
|---|---|---|
| 404 | URL/path | Mapping, base path, slash, path variable |
| 405 | Method | `GET` vs `POST`, controller mapping |
| 400 | Query/body/validation | Type binding, field bắt buộc, enum |
| 401 | Authorization header | Token hiện diện, test security setup |
| 403 | Authz/tenant header | Quyền và tenant policy |
| 406 | Accept | Content negotiation |
| 415 | Content-Type | Parser/media type |
| Pact mock không match | Bất kỳ thành phần request | Xem request thực từ consumer và expected interaction |
| Provider verification mismatch | Request setup hoặc response | Provider state, request fixture, controller behavior |
| Test chạy riêng PASS nhưng song song FAIL | State/resource isolation | Port, database, stub journal, shared file |
| JSON schema đúng nhưng business sai | Matcher quá rộng | Cases giá trị biên, state, invariants |
| Contract tests không được sinh | Plugin/contract discovery | DSL source path, build task, test count |

Khi fail, hãy so sánh request thực với contract theo thứ tự: **method → path → query → headers → body**, rồi mới xem response. Điều này giúp không mất thời gian sửa body matcher trong khi nguyên nhân là client gửi sai method.

### Đừng chỉ tăng timeout hoặc retry

Một mismatch method/path/body thường là lỗi xác định, retry không sửa được. Nếu test chập chờn, cần kiểm tra fixture, cổng động, shared state và race condition. Retry một test rồi coi một lần PASS là đủ có thể che bug.

## 25. Checklist review một HTTP request contract

- [ ] Method đúng với operation consumer thật gọi.
- [ ] Path đúng, không nhầm host/port môi trường.
- [ ] Path variables có format hoặc example phù hợp.
- [ ] Query names và values cần thiết đều được bảo vệ.
- [ ] Vắng mặt, empty, default query semantics được kiểm tra khi consumer phụ thuộc.
- [ ] Query repeated values, multi-sort và encoding được xử lý nếu có.
- [ ] Content-Type phù hợp body thật.
- [ ] Accept chỉ ràng buộc format consumer cần.
- [ ] Header nghiệp vụ được mô tả, header môi trường không bị khóa vô ích.
- [ ] Không có secret thật trong contract hoặc fixture.
- [ ] JSON field names và types đúng wire format.
- [ ] Null, absent, array và nested object semantics rõ ràng.
- [ ] Request matcher linh hoạt đúng chỗ, không quá rộng.
- [ ] Provider state tạo fixture đủ cho interaction.
- [ ] Consumer test gọi HTTP client thật, không chỉ kiểm tra DSL builder.
- [ ] Provider verifier kiểm tra implementation thật, không mock chính endpoint.
- [ ] Negative interactions bao phủ lỗi consumer thật cần xử lý.
- [ ] Generated test count và verification results được CI theo dõi.
- [ ] Contract artifacts/versions không bị ghi đè mơ hồ.
- [ ] Consumer versions còn deployed vẫn được hỗ trợ theo policy.

## 26. Bài tập thực hành

### Bài tập A — Method và URL

Consumer đang gọi:

```http
GET /api/products/KB-42
```

Developer provider đổi thành `POST /api/products/find` với body `{"id":"KB-42"}`.

**Câu hỏi:** Đây có phải thay đổi tương thích không?

**Gợi ý:** Không, nếu consumer cũ vẫn gọi GET path cũ. Contract phải giữ interaction GET trong giai đoạn chuyển đổi hoặc provider cần hỗ trợ cả hai endpoint.

### Bài tập B — Query mặc định

Consumer gọi `GET /api/products` và phụ thuộc vào mặc định `active=true`. Provider đổi mặc định thành `active=false`, nhưng contract chỉ có case `?active=true`.

**Gợi ý:** Contract chưa bảo vệ default behavior. Cần interaction không truyền query, fixture có cả active/inactive để phát hiện thay đổi.

### Bài tập C — Header Content-Type

Client gửi JSON body nhưng header là `text/plain`. Pact DSL đang hard-code `application/json` mà consumer test không gọi client thật.

**Gợi ý:** Pact builder đúng không đủ chứng minh client đúng. Test phải dùng HTTP client thật với Pact mock server; provider test riêng kiểm tra Content-Type handling.

### Bài tập D — Header động

Mọi request có correlation ID khác nhau. Contract khóa `req-71a`; consumer tạo `req-71b` nên mock không match.

**Gợi ý:** Dùng matcher định dạng nếu chỉ format là dependency; không khóa giá trị ngẫu nhiên. Không loại bỏ header nếu provider thật sự cần nó.

### Bài tập E — Number và string

Provider nhận số lượng là JSON number, nhưng consumer serializer đổi thành `"quantity":"2"`.

**Gợi ý:** Contract cần bảo vệ JSON type. Đừng dùng matcher stringType cho quantity hoặc trông chờ Jackson coercion luôn bật.

### Bài tập F — PATCH null và absent

Consumer gửi `{"note":null}` để xóa ghi chú. Provider mới xem null giống như không gửi field và giữ nguyên dữ liệu.

**Gợi ý:** Đây là thay đổi semantics nếu consumer dựa vào behavior xóa. Cần contract cho explicit null và integration test cho kết quả cập nhật.

### Bài tập G — Query encoding

Người dùng tìm `A&B`. Client tự ghép chuỗi URL thành `search=A&B`.

**Gợi ý:** Provider có thể parse thành hai params. Sử dụng URI builder encoding và consumer Pact test gọi client thật để thấy request thực.

### Bài tập H — Matcher quá rộng

Provider yêu cầu header `X-Tenant-Id` có giá trị tenant đúng. Contract chỉ match header là chuỗi bất kỳ, provider test vẫn PASS khi gửi tenant khác.

**Gợi ý:** Contract matcher không thay thế kiểm tra authorization/tenant isolation. Thêm interaction hoặc security integration tests bảo vệ rule theo tenant.

## 27. Tóm tắt quyết định khi viết DSL

| Câu hỏi | Quyết định |
|---|---|
| Consumer đang gọi operation gì? | Chọn method chính xác |
| Resource nào được gọi? | Chọn path và path variables |
| Tham số nào thay đổi behavior? | Khai báo query theo tên và semantics |
| Header nào provider thực sự cần? | Khóa header nghiệp vụ, không khóa header môi trường |
| Body có format nào? | Khớp Content-Type và wire structure |
| Giá trị nào động? | Matcher cho ID/time/correlation format nếu phù hợp |
| Giá trị nào ảnh hưởng nghiệp vụ? | Exact hoặc matcher hẹp cộng test biên |
| Có state tiền đề không? | Fixture provider độc lập, tái lập |
| Client thực sự gửi đúng không? | Consumer contract test gọi client thật |
| Provider thực sự hiểu đúng không? | Provider verification chạy implementation thật |
| Có consumer cũ đang chạy không? | Giữ compatibility và chạy release gate |

## Kết luận

Mô tả request trong HTTP contract là mô tả **đúng điều consumer gửi trên wire**: method quyết định thao tác, URL/path quyết định resource, query quyết định tham số xử lý, headers quyết định metadata và content negotiation, body quyết định dữ liệu nghiệp vụ. Mỗi thành phần có thể gây breaking change dù schema response không thay đổi.

Trong Spring Cloud Contract, khối `request` của Groovy DSL giúp thể hiện năm thành phần và sinh provider tests/stubs; trong Pact JVM, consumer test tạo cùng loại bằng chứng từ HTTP client thật. Muốn contract đáng tin cậy, hãy chọn matcher theo semantics, giữ fixture độc lập, test cả negative cases quan trọng và version hóa bằng chứng trong CI/CD. **Một request contract tốt vừa bảo vệ nhu cầu consumer, vừa không ràng buộc provider vào chi tiết triển khai không cần thiết.**

