# Mô tả response gồm status, header và body

Trong kiểm thử hợp đồng HTTP, consumer không chỉ quan tâm endpoint trả về dữ liệu gì. Consumer còn phụ thuộc vào **mã trạng thái HTTP**, **header phản hồi** và **body**; ba phần này phối hợp để tạo thành cam kết có thể kiểm chứng. Một API tạo reservation có thể trả đúng JSON nhưng sai status `201 Created` thành `200 OK`, thiếu header `Location`, hoặc trả sai media type. Tùy cách client hoạt động, những sai lệch đó có thể gây lỗi tích hợp ngay cả khi dữ liệu nghiệp vụ nhìn qua vẫn hợp lệ.

Spring Cloud Contract (SCC) cung cấp Groovy DSL và YAML DSL để mô tả HTTP request/response. Từ contract source, SCC có thể sinh **provider-side verification tests** và **stub mappings** cho consumer. Bài học này tập trung vào phần `response` trong DSL hợp đồng HTTP: khai báo `status`, `headers`, `body`, lựa chọn matching rules phù hợp và kết nối với Java/Spring, provider verification, stub và CI/CD.

Mục tiêu sau bài học: đọc và viết được một HTTP contract response có ý nghĩa; nhận biết phần nào cần khớp chính xác, phần nào có thể dùng matcher; xử lý những response không có body, response lỗi hoặc response bất đồng bộ; và tránh các trường hợp contract xanh nhưng client/provider thực tế chưa tương thích.

## 1. Response là một cam kết gồm ba thành phần

Một HTTP response có cấu trúc khái quát:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/reservations/res-test-801
Cache-Control: no-store

{
  "reservationId": "res-test-801",
  "status": "RESERVED"
}
```

Ba thành phần quan trọng:

| Thành phần | Ví dụ | Consumer phụ thuộc vào điều gì? |
|---|---|---|
| Status | `201 Created` | Phân nhánh thành công/lỗi, retry, xử lý nghiệp vụ |
| Header | `Content-Type: application/json` | Chọn parser; nhận URL tài nguyên, cache policy, version |
| Body | JSON reservation | Đọc field, kiểu dữ liệu, status nghiệp vụ, identifier |

Trong SCC, cả ba được khai báo bên trong khối `response`:

```groovy
response {
    status CREATED()
    headers {
        contentType(applicationJson())
        header('Location', '/api/reservations/res-test-801')
    }
    body(
        reservationId: 'res-test-801',
        status: 'RESERVED'
    )
}
```

Khối này là nội dung contract, không phải mã controller. Plugin sẽ dùng nó khi sinh test và stub. Khi chạy generated provider test, implementation của provider phải đáp ứng những yêu cầu được mô tả.

## 2. Ví dụ hoàn chỉnh: tạo reservation bằng HTTP POST

Giả sử Order Service (consumer) gọi Inventory Service (provider) để giữ hàng:

```http
POST /api/reservations
Content-Type: application/json
Accept: application/json

{
  "orderId": "ord-test-801",
  "sku": "SKU-TEST-801",
  "quantity": 2
}
```

Provider tạo reservation và trả response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/reservations/res-test-801
Cache-Control: no-store

{
  "reservationId": "res-test-801",
  "orderId": "ord-test-801",
  "status": "RESERVED",
  "quantity": 2
}
```

Một contract Groovy DSL minh họa:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Create a reservation with available stock'

    request {
        method POST()
        url '/api/reservations'

        headers {
            contentType(applicationJson())
            accept(applicationJson())
        }

        body(
            orderId: 'ord-test-801',
            sku: 'SKU-TEST-801',
            quantity: 2
        )
    }

    response {
        status CREATED()

        headers {
            contentType(applicationJson())
            header('Location',
                '/api/reservations/res-test-801')
            header('Cache-Control', 'no-store')
        }

        body(
            reservationId: 'res-test-801',
            orderId: 'ord-test-801',
            status: 'RESERVED',
            quantity: 2
        )
    }
}
```

Với cấu trúc mặc định, contract source có thể nằm trong `src/test/resources/contracts` của provider project, chẳng hạn:

```text
inventory-service/
  src/
    main/java/com/example/inventory/
    test/
      java/com/example/inventory/contracts/
        HttpContractBase.java
      resources/contracts/reservations/
        createReservation.groovy
  build.gradle
```

Đường dẫn chính xác tùy cấu hình plugin. Ví dụ dùng DSL theo phong cách SCC 4.x, nhưng tên plugin/task, package của test base và các tùy chọn có thể khác theo phiên bản Spring Cloud Contract/Boot đang dùng.

**Điều quan trọng:** request mô tả điều kiện đầu vào; response mô tả cam kết của provider khi nhận request đó trong trạng thái test đã chuẩn bị.

## 3. Status: khai báo mã HTTP chính xác

SCC DSL hỗ trợ khai báo status bằng số nguyên HTTP status hoặc các helper hằng thường dùng như `OK()`, `CREATED()`, `NO_CONTENT()`, `BAD_REQUEST()`, `NOT_FOUND()`. Trong ví dụ:

```groovy
response {
    status CREATED()
}
```

Diễn tả response HTTP 201.

Tương đương về giá trị status:

```groovy
response {
    status 201
}
```

Dùng helper giúp người đọc nhận ra semantics, trong khi số nguyên có thể tiện cho status được định nghĩa cụ thể. Chọn một phong cách thống nhất trong team.

### 3.1. Những status thường gặp

| Status | Ý nghĩa HTTP thường gặp | Contract nên bảo vệ thêm |
|---|---|---|
| `200 OK` | Xử lý thành công, có thể có body | Media type, field response consumer đọc |
| `201 Created` | Đã tạo tài nguyên | Identifier, `Location` nếu API cam kết cung cấp |
| `202 Accepted` | Đã nhận để xử lý về sau | Tracking ID/URL, trạng thái pending, semantics polling |
| `204 No Content` | Thành công nhưng không có response body | Không sinh body; header cần thiết |
| `304 Not Modified` | Dữ liệu cache còn hiệu lực | `ETag`, request preconditions và không có representation body |
| `400 Bad Request` | Request không hợp lệ | Error format, code, path/name field lỗi |
| `401 Unauthorized` | Chưa xác thực hợp lệ | `WWW-Authenticate` khi áp dụng |
| `403 Forbidden` | Không có quyền | Error code và phân biệt với 401 |
| `404 Not Found` | Không tìm thấy tài nguyên | Error semantics và body nếu API có |
| `409 Conflict` | Xung đột trạng thái nghiệp vụ | Stable business error code |
| `422 Unprocessable Content` | Không xử lý được nội dung theo semantics | Validation/business error format |
| `429 Too Many Requests` | Bị giới hạn tốc độ | `Retry-After` hoặc rate-limit headers nếu cam kết |
| `500/503` | Lỗi server/unavailable | Error body, retry policy nếu được công bố |

Không thay đổi status chỉ vì nó vẫn nằm trong nhóm 2xx hoặc 4xx. `200` và `201` đều thành công nhưng client có thể có nhánh khác nhau; `400` và `409` có thể dẫn đến các hành động nghiệp vụ khác nhau.

### 3.2. Status thuộc giao thức, không phải business status

Hai trạng thái này khác nhau:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"status":"RESERVED"}
```

`201` báo kết quả HTTP của thao tác tạo; `RESERVED` báo trạng thái nghiệp vụ của reservation. Contract cần mô tả cả hai nếu consumer dựa vào cả hai. Không coi body `status` là sự thay thế cho HTTP status.

## 4. Headers: mô tả metadata mà client thực sự sử dụng

Header xác định cách consumer diễn giải response: media type, vị trí tài nguyên, cache behavior, ETag, quota hoặc yêu cầu retry.

Ví dụ:

```groovy
response {
    status CREATED()

    headers {
        contentType(applicationJson())
        header('Location', '/api/reservations/res-test-801')
        header('Cache-Control', 'no-store')
    }

    body(reservationId: 'res-test-801')
}
```

`contentType(applicationJson())` là helper để mô tả Content-Type JSON. `header('Location', ...)` khai báo header tùy chọn bằng tên và giá trị.

Các tên header HTTP không phân biệt chữ hoa/chữ thường theo giao thức; tuy nhiên, một số framework/log/DSL có biểu diễn cụ thể. Không viết contract yêu cầu cách viết chữ hoa chính xác trừ khi cần tương tác với thành phần đặc biệt không tuân thủ chuẩn và được ghi rõ lý do.

### 4.1. Chỉ khai báo những header thuộc cam kết

| Header | Khi nên đưa vào contract |
|---|---|
| `Content-Type` | Consumer dùng để deserialize hoặc API bắt buộc media type |
| `Location` | Consumer lấy URI tài nguyên vừa tạo |
| `ETag` | Consumer dùng conditional requests/cache |
| `Cache-Control` | Consumer/proxy cần tuân thủ cache semantics |
| `Retry-After` | Client điều phối retry theo phản hồi |
| `WWW-Authenticate` | Client cần biết cơ chế authentication khi nhận 401 |
| `X-Correlation-Id` | Client dùng correlation ID để truy vết hoặc hỗ trợ |
| `Content-Disposition` | Client tải tệp và phụ thuộc filename/type |
| `RateLimit-*` | Client điều chỉnh tốc độ nếu API cam kết format |
| `Set-Cookie` | Chỉ khi session/cookie là một phần hợp đồng có chủ đích |

Tránh đưa mọi header quan sát được vào contract. `Date`, `Server`, proxy trace header hoặc implementation-specific header thường thay đổi giữa môi trường. Ràng buộc chúng bằng exact value có thể tạo lỗi giả và làm contract lệ thuộc hạ tầng.

## 5. Content-Type và nội dung body phải đồng nhất

Một response có body JSON nên có Content-Type nhất quán:

```groovy
response {
    status OK()

    headers {
        contentType(applicationJson())
    }

    body(
        reservationId: 'res-test-801',
        status: 'RESERVED'
    )
}
```

Nếu provider trả body JSON nhưng `Content-Type: text/plain`, nhiều client có thể deserialize sai, ngay cả khi body là JSON hợp lệ. Contract nên bảo vệ Content-Type khi consumer phụ thuộc vào nó.

### 5.1. Content-Type khác Accept

- `Accept` trong **request** nói consumer muốn nhận representation nào.
- `Content-Type` trong **response** nói representation thực tế provider trả về.

Ví dụ:

```groovy
request {
    method GET()
    url '/api/reservations/res-test-801'

    headers {
        accept(applicationJson())
    }
}

response {
    status OK()
    headers {
        contentType(applicationJson())
    }
    body(reservationId: 'res-test-801')
}
```

Nếu API hỗ trợ cả JSON và XML theo content negotiation, có thể cần hai interactions riêng với request `Accept` khác nhau và response `Content-Type` tương ứng.

### 5.2. Charset và vendor media type

`application/json`, `application/problem+json` và `application/vnd.example.reservation+json` có semantics khác nhau. Một số response gắn charset parameter, ví dụ `application/json;charset=UTF-8`. Nếu consumer thật sự phụ thuộc vendor media type hoặc charset, contract phải thể hiện; nếu không, tránh hardcode phần parameter dễ thay đổi không có ý nghĩa.

Đừng chỉ so body mà bỏ qua media type khi nó ảnh hưởng parsing. Ngược lại, đừng vô tình coi hai Content-Type khác nhau là tương đương nếu một trong chúng không được client hỗ trợ.

## 6. Body JSON: object, field và kiểu dữ liệu

SCC Groovy DSL cho phép mô tả JSON body bằng map/list Groovy:

```groovy
response {
    status OK()
    headers {
        contentType(applicationJson())
    }

    body(
        reservationId: 'res-test-801',
        status: 'RESERVED',
        quantity: 2,
        confirmed: true,
        allocations: [
            [warehouseId: 'wh-test-01', units: 2]
        ]
    )
}
```

Body tương ứng:

```json
{
  "reservationId": "res-test-801",
  "status": "RESERVED",
  "quantity": 2,
  "confirmed": true,
  "allocations": [
    {
      "warehouseId": "wh-test-01",
      "units": 2
    }
  ]
}
```

Lưu ý:

- `quantity: 2` là số, khác `quantity: '2'` là chuỗi.
- `confirmed: true` là boolean, khác `confirmed: 'true'`.
- `allocations` là mảng; item bên trong là object.
- Body có thể là object, array hoặc kiểu JSON khác nếu API cho phép.
- `null`, field vắng mặt và chuỗi rỗng có semantics khác nhau.
- Giá trị example có thể được đưa vào stub output; không dùng dữ liệu production.

Contract nên mô tả **những gì consumer dùng**, thay vì snapshot mọi field trong domain entity của provider.

## 7. Giá trị ví dụ và matching rules khác nhau

Trong DSL, giá trị example là dữ liệu cụ thể dùng để tạo hoặc minh họa interaction. Matching rules xác định mức độ linh hoạt khi kiểm tra provider response.

Ví dụ nếu provider sinh ID khác nhau theo mỗi request, hợp đồng exact match:

```groovy
body(reservationId: 'res-test-801')
```

có thể quá chặt: provider trả `res-test-802` vẫn là behavior đúng, nhưng generated verification có thể fail nếu ràng buộc ID chính xác.

Một cách tiếp cận là dùng `bodyMatchers`:

```groovy
response {
    status CREATED()

    headers {
        contentType(applicationJson())
    }

    body(
        reservationId: 'res-test-801',
        status: 'RESERVED',
        quantity: 2
    )

    bodyMatchers {
        jsonPath('$.reservationId',
            byRegex('res-[A-Za-z0-9-]+'))
        jsonPath('$.status',
            byRegex('RESERVED'))
        jsonPath('$.quantity',
            byType())
    }
}
```

Ở đây:

- Example vẫn là ID tổng hợp `res-test-801`.
- ID được kiểm tra theo regex thay vì một literal duy nhất.
- Status nghiệp vụ vẫn chỉ chấp nhận `RESERVED`.
- Quantity được kiểm tra theo kiểu; các quy tắc giới hạn số lượng dương hoặc tương quan nghiệp vụ cần test khác nếu consumer phụ thuộc.

Cú pháp `bodyMatchers`/`jsonPath`/`byRegex`/`byType` được dùng trong Groovy DSL SCC. Hãy đối chiếu DSL version khi chọn matcher cho các loại scalar và array phức tạp. Matcher rộng quá mức có thể làm test xanh khi provider thực tế trả giá trị sai.

### 7.1. Khi nào exact match tốt hơn matcher?

Exact match phù hợp với:

- Business status/enum mà consumer xử lý theo nhánh.
- Business error code công bố.
- Content-Type bắt buộc.
- Response status HTTP.
- Field constant có ý nghĩa giao thức.
- Quantity/tổng tiền khi scenario cần giá trị chính xác.

Type/regex match phù hợp với:

- ID động nếu consumer chỉ yêu cầu format.
- Timestamp khi thời điểm thay đổi.
- Trace/correlation ID.
- Chuỗi tự do nhưng có format rõ.
- Danh sách có kích thước biến động nếu contract cho phép.

**Tối ưu không phải dùng matcher nhiều nhất, mà là dùng matcher đúng mức cam kết.**

## 8. Body matchers theo JSONPath

JSONPath trỏ tới trường hoặc phần tử cụ thể trong JSON response. Ví dụ:

```json
{
  "reservation": {
    "id": "res-test-801",
    "status": "RESERVED",
    "items": [
      {
        "sku": "SKU-TEST-801",
        "quantity": 2
      }
    ]
  }
}
```

Các path thường dùng:

| JSONPath | Trường được mô tả |
|---|---|
| `$.reservation.id` | ID reservation lồng trong object |
| `$.reservation.status` | Status nghiệp vụ |
| `$.reservation.items` | Mảng items |
| `$.reservation.items[0].sku` | SKU item đầu tiên |
| `$.reservation.items[*].quantity` | Quantity các item |
| `$.reservation` | Object reservation |

Ví dụ matcher:

```groovy
response {
    status OK()

    headers {
        contentType(applicationJson())
    }

    body(
        reservation: [
            id: 'res-test-801',
            status: 'RESERVED',
            items: [
                [sku: 'SKU-TEST-801', quantity: 2]
            ]
        ]
    )

    bodyMatchers {
        jsonPath('$.reservation.id',
            byRegex('res-[A-Za-z0-9-]+'))
        jsonPath('$.reservation.status',
            byRegex('RESERVED'))
        jsonPath('$.reservation.items[0].quantity',
            byType())
    }
}
```

Cẩn thận với index cố định `[0]`: nó bảo vệ item đầu tiên, không tự chứng minh tất cả item có cùng cấu trúc hoặc thứ tự bất biến. Nếu consumer phụ thuộc vào ordering, test cần bảo vệ ordering. Nếu không, cân nhắc matcher cho array phù hợp với phiên bản SCC hoặc kiểm thử semantic riêng.

### 8.1. Regex không kiểm chứng nghiệp vụ

Regex ID có thể xác minh format nhưng không chứng minh ID đó tồn tại trong database. Regex timestamp có thể xác minh chuỗi dạng ISO nhưng không chứng minh ngày giờ hợp lệ hoặc nằm trong khoảng thời gian đúng. Trường `amount` có type number không chứng minh currency, precision, rounding hoặc quan hệ giữa các field đúng. Các bất biến này thuộc domain/integration tests bổ sung.

## 9. Dynamic response values và hai phía consumer/producer

Trong SCC, contract có thể cần **giá trị cụ thể cho stub phía consumer** nhưng **quy tắc matching cho test phía provider**.

Ở response, cần phân biệt:

- Phía consumer của response: ví dụ có thể dùng khi stub trả response cho consumer test.
- Phía producer của response: rule dùng khi kiểm tra response sinh từ provider implementation.

Có thể diễn đạt ý tưởng bằng DSL dynamic properties với `consumer(...)` và `producer(...)`. Ví dụ minh họa:

```groovy
response {
    status OK()
    headers {
        contentType(applicationJson())
    }

    body(
        reservationId: $(
            consumer('res-test-801'),
            producer(regex('res-[A-Za-z0-9-]+'))
        ),
        status: 'RESERVED'
    )
}
```

Ở ví dụ này, response stub có thể dùng ID cố định trong ví dụ, còn provider verification chấp nhận ID hợp lệ theo regex. Trong thực tế, cách dùng dynamic properties và matching rules cần khớp với phiên bản SCC và loại giá trị được hỗ trợ. Có thể ưu tiên `bodyMatchers` nếu nhóm muốn matcher tập trung tại một nơi.

**Đừng đảo chiều consumer/producer trong response.** Request và response được quan sát từ các phía khác nhau; một cấu hình đảo chiều có thể sinh stub hoặc provider test với quy tắc không mong muốn. Đọc generated test/stub mapping khi triển khai một matcher mới.

## 10. Status, header và body cần nhất quán về semantics

Mỗi phần response có thể hợp lệ riêng lẻ nhưng kết hợp sai:

| Status | Header | Body | Vấn đề |
|---|---|---|---|
| 201 | JSON | Reservation có ID | Phù hợp với tạo thành công |
| 201 | Thiếu Content-Type | JSON | Client có thể chọn sai parser |
| 201 | Location trỏ ID khác | Reservation ID khác Location | Mâu thuẫn giữa header và body |
| 204 | Content-Type JSON | Có JSON body | Không phù hợp semantics 204 |
| 202 | JSON | Body báo hoàn tất tức thì | Có thể mâu thuẫn với xử lý async |
| 404 | JSON | Body chứa `status=RESERVED` | Mâu thuẫn nghiệp vụ |
| 429 | Retry-After | Error code bị đổi | Retry logic có thể sai |
| 200 | text/plain | JSON object | Media type và body lệch nhau |

Contract test có thể kiểm tra từng giá trị, nhưng **quan hệ giữa header và body** hoặc trạng thái domain đôi khi cần assertion riêng. Ví dụ `Location` phải trỏ đến chính `reservationId` được trả về. Nếu cả hai là giá trị động, kiểm tra bằng integration test bổ sung hoặc matching strategy thể hiện cùng một source of truth.

## 11. Trường hợp 200 OK: truy vấn tài nguyên

Ví dụ GET một reservation:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Read a reservation that exists'

    request {
        method GET()
        url '/api/reservations/res-test-801'
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
            header('Cache-Control', 'no-store')
        }
        body(
            reservationId: 'res-test-801',
            status: 'RESERVED',
            quantity: 2
        )
    }
}
```

Contract này bảo vệ một case cụ thể: tài nguyên tồn tại và provider trả JSON thành công. Nó không tự động bảo vệ 404 hoặc các trạng thái khác. Các trường hợp đó nên có interaction riêng, có setup dữ liệu rõ ràng.

Nếu resource ID động, dùng matcher phù hợp; nếu ID trong path chính là ID trong body và consumer cần sự nhất quán, không bỏ qua quan hệ này.

## 12. Trường hợp 201 Created: Location và identifier

HTTP 201 thường đi kèm thông tin tài nguyên đã được tạo. Contract có thể khai báo:

```groovy
response {
    status CREATED()
    headers {
        contentType(applicationJson())
        header('Location', '/api/reservations/res-test-801')
    }
    body(
        reservationId: 'res-test-801',
        status: 'RESERVED'
    )
}
```

Cần thống nhất contract API:

- `Location` có thể là relative URI hay absolute URI?
- Body có bắt buộc chứa resource ID không?
- `Location` được tạo từ ID nào?
- Client có dùng `Location` để GET tiếp không?
- API có cho phép 201 nhưng body rỗng không?

Không tự thêm `Location` vào contract nếu API không cam kết header đó; nhưng nếu client thật sự dùng nó, việc bỏ header khỏi contract có thể che một breaking change.

### 12.1. Location động

Trong production, `Location` thường thay đổi theo ID. Không nên hardcode một ID chỉ để provider test có thể pass bằng fixture. Có thể dùng matcher cho header theo API SCC version và xác minh giá trị động với integration test. Khi một header động được match bằng regex, regex cần bảo vệ scheme/path/identifier shape thích hợp, không chấp nhận mọi chuỗi tùy ý.

## 13. Trường hợp 202 Accepted: xử lý bất đồng bộ

Một request có thể được nhận nhưng tác vụ chưa hoàn tất:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/operations/op-test-801
Retry-After: 3

{
  "operationId": "op-test-801",
  "status": "PENDING"
}
```

Contract Groovy:

```groovy
response {
    status ACCEPTED()
    headers {
        contentType(applicationJson())
        header('Location', '/api/operations/op-test-801')
        header('Retry-After', '3')
    }
    body(
        operationId: 'op-test-801',
        status: 'PENDING'
    )
}
```

Ở đây `202` không chứng minh công việc đã hoàn tất. Consumer có thể cần poll `Location`, nhận event hoặc chờ webhook. Hợp đồng phải mô tả response ngay sau request; các tương tác polling/callback là contract riêng khi consumer phụ thuộc.

Đừng để stub của response 202 luôn trả trạng thái hoàn tất nếu client cần kiểm thử hành vi pending. Có thể có thêm interaction cho trạng thái operation đang xử lý và đã xong.

## 14. Trường hợp 204 No Content: không khai báo body

Một endpoint hủy reservation có thể trả 204:

```groovy
Contract.make {
    description 'Cancel an existing reservation'

    request {
        method DELETE()
        url '/api/reservations/res-test-801'
    }

    response {
        status NO_CONTENT()
    }
}
```

Không cần và không nên thêm body JSON chỉ để có thứ gì đó cho matcher.

```http
HTTP/1.1 204 No Content
```

Lưu ý:

- 204 không chứa response content theo HTTP semantics.
- Client phải xử lý body rỗng, không gọi JSON parser bắt buộc có object.
- Nếu API thực tế trả `200` với body confirmation, đó là một contract khác.
- Nếu client phụ thuộc vào header như `ETag`, có thể mô tả header ngay cả khi không có body.
- Không nhầm JSON literal `null` hoặc chuỗi rỗng với việc không có body.

Consumer tests nên kiểm tra cả việc client không parse body trong nhánh 204. Provider test cũng phải xác minh response không vô tình trả nội dung trái với hợp đồng.

## 15. Response lỗi: status và error body cùng là hợp đồng

Lỗi HTTP là một phần quan trọng của contract, vì consumer thường quyết định retry, hiển thị thông báo hoặc sửa input dựa vào status và business error code.

Ví dụ request sai quantity:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Reject reservation with invalid quantity'

    request {
        method POST()
        url '/api/reservations'
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ord-test-801',
            sku: 'SKU-TEST-801',
            quantity: 0
        )
    }

    response {
        status BAD_REQUEST()
        headers {
            contentType(applicationJson())
        }
        body(
            code: 'INVALID_QUANTITY',
            message: 'Quantity must be greater than zero',
            field: 'quantity'
        )
    }
}
```

Ba phần response bảo vệ những cam kết khác nhau:

- `400`: client đã gửi request không hợp lệ.
- `Content-Type: application/json`: error response cũng là JSON.
- `code: INVALID_QUANTITY`: consumer có thể phân nhánh theo business error.

Thông điệp `message` có thể thay đổi theo locale hoặc cách diễn đạt; nếu consumer không dựa vào câu chữ cố định, đừng khóa exact message một cách không cần thiết. Giữ stable `code`, `field` hoặc cấu trúc validation error mà consumer sử dụng.

### 15.1. Error object theo Problem Details

Nếu hệ thống dùng media type `application/problem+json`, hãy mô tả đúng:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://errors.example.test/invalid-quantity",
  "title": "Invalid quantity",
  "status": 400,
  "detail": "Quantity must be greater than zero"
}
```

Trong DSL:

```groovy
response {
    status BAD_REQUEST()

    headers {
        contentType('application/problem+json')
    }

    body(
        type: 'https://errors.example.test/invalid-quantity',
        title: 'Invalid quantity',
        status: 400,
        detail: 'Quantity must be greater than zero'
    )
}
```

`type` trong ví dụ là URI tổng hợp. Chọn field/matching rules theo error schema thực tế. Không gọi mọi JSON error object là RFC Problem Details khi cấu trúc và media type không phù hợp.

## 16. Nhiều response cho cùng endpoint: nhiều interaction

Một endpoint GET có thể trả 200 khi tài nguyên tồn tại, 404 khi không tồn tại, 403 khi thiếu quyền. Không mô tả ba status mâu thuẫn trong cùng một response của cùng một contract interaction.

Tạo contract riêng cho các scenario có ý nghĩa:

```text
contracts/reservations/
  getReservationFound.groovy
  getReservationMissing.groovy
  getReservationForbidden.groovy
```

Ví dụ 404:

```groovy
Contract.make {
    description 'Reservation not found'

    request {
        method GET()
        url '/api/reservations/res-missing-801'
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body(
            code: 'RESERVATION_NOT_FOUND',
            reservationId: 'res-missing-801'
        )
    }
}
```

Để generated provider tests ổn định, mỗi interaction cần fixture/state rõ. `res-missing-801` không được tồn tại trong test database; `res-test-801` phải tồn tại ở case 200. Nếu dùng chung database, các tests cần reset hoặc cô lập dữ liệu, nhất là khi chạy song song.

### 16.1. Không gom 400, 404 và 409 thành một matcher

Nếu consumer cần phân biệt invalid request, missing resource và conflict, contract phải bảo vệ status và error code của từng scenario. Matcher cho “một status thuộc nhóm 4xx” quá rộng có thể che breaking change nghiệp vụ.

## 17. Kiểu và cấu trúc response body phức tạp

Body có thể chứa object lồng nhau, array, null và phần mở rộng:

```groovy
response {
    status OK()
    headers {
        contentType(applicationJson())
    }
    body(
        customer: [
            id: 'cust-test-801',
            tier: 'STANDARD'
        ],
        reservations: [
            [id: 'res-test-801', status: 'RESERVED'],
            [id: 'res-test-802', status: 'CANCELLED']
        ],
        nextPageToken: null
    )
}
```

Các câu hỏi cần chốt trước khi tạo matcher:

- Field `nextPageToken` là `null` hay có thể vắng mặt?
- Mảng rỗng có hợp lệ không?
- Thứ tự reservations có được bảo đảm không?
- Có giới hạn tối đa số phần tử không?
- Consumer cần field nào trên từng item?
- Có được phép thêm field mới trong từng item không?
- Status là tập giá trị hữu hạn nào?
- Thời gian và số tiền có format/precision nào?

Thay đổi `null` thành field vắng mặt có thể làm consumer fail khi mapping sang Java record hoặc validation library. Dùng exact example hoặc matcher thể hiện contract thực sự; không mặc định hai dạng tương đương.

### 17.1. Mảng và phần tử động

Nếu số lượng phần tử động, cần dùng array matcher phù hợp để tránh ràng buộc vô ý vào một example hai phần tử. Nhưng matcher kiểu “bất kỳ mảng nào” cũng không bảo vệ được min size, cấu trúc item hoặc ordering. Khi đây là cam kết nghiệp vụ, bổ sung rule hoặc integration assertion tương ứng.

## 18. Number, date/time, UUID và những kiểu dễ sai

Nhiều thay đổi breaking vẫn có JSON hợp lệ:

| Trường | Ví dụ đúng | Ví dụ có thể phá vỡ consumer |
|---|---|---|
| `quantity` | `2` (number) | `"2"` (string) |
| `unitPrice` | `125000.50` | `"125000.50"` nếu client kỳ vọng number |
| `currency` | `"VND"` | `"VNĐ"` hoặc đổi đơn vị không công bố |
| `createdAt` | `"2026-12-12T10:30:00Z"` | Timestamp không có timezone |
| `reservationId` | `"res-test-801"` | Object thay cho string |
| `confirmed` | `true` | `"true"` |
| `discount` | `null` khi optional | Field bị xóa nếu consumer cần presence |

Một regex cho ISO-like timestamp không đủ xác minh ngày có thật hay timezone conversion. Một matcher number không đủ xác minh scale hoặc quy tắc rounding của tiền. Đối với tiền trong Java, provider thường dùng `BigDecimal` để tránh sai số floating-point; contract cần thể hiện format và kiểu JSON đúng với adapter/serializer thực tế.

Không dùng dữ liệu cá nhân hoặc token thật làm example cho những field động này.

## 19. Header đặc biệt: cache, ETag và retry

Một số header mang semantics mạnh và cần được bảo vệ nếu consumer phụ thuộc.

### 19.1. Cache-Control

```groovy
headers {
    contentType(applicationJson())
    header('Cache-Control', 'no-store')
}
```

Nếu response có dữ liệu không được lưu cache, `no-store` có thể là cam kết quan trọng. Nhưng contract không thay thế security/cache integration tests ở proxy/CDN.

### 19.2. ETag

```groovy
headers {
    contentType(applicationJson())
    header('ETag', '"res-test-801-v1"')
}
```

`ETag` thường động và gắn với representation/version; khi không cố định được, chọn matcher phù hợp. Consumer có thể dùng `If-None-Match` ở request tiếp theo; kiểm thử cả vòng conditional request, không chỉ header response đơn lẻ, nếu đó là hành vi cần bảo vệ.

### 19.3. Retry-After

```groovy
response {
    status 429
    headers {
        contentType(applicationJson())
        header('Retry-After', '5')
    }
    body(
        code: 'RATE_LIMITED'
    )
}
```

`Retry-After` có thể được biểu diễn bằng số giây hoặc HTTP-date theo chuẩn. Contract nên xác định định dạng API cam kết. Consumer cần kiểm tra retry logic, backoff, idempotency và quota trong test riêng, không suy ra chỉ từ presence header.

## 20. Response không phải JSON

HTTP response có thể là plain text, XML, CSV, binary hoặc redirect. DSL vẫn phải mô tả status và headers tương ứng.

### 20.1. Plain text

```groovy
response {
    status OK()
    headers {
        contentType('text/plain')
    }
    body('READY')
}
```

### 20.2. XML

```groovy
response {
    status OK()
    headers {
        contentType('application/xml')
    }
    body('<result><code>OK</code></result>')
}
```

Với XML phức tạp, chú ý namespace, encoding và sự khác nhau giữa XML canonical structure với raw string. Nếu consumer chỉ phụ thuộc một số node, hãy chọn công cụ matcher/test phù hợp thay vì so nguyên mọi whitespace.

### 20.3. File download

Một endpoint tải file có thể dùng `Content-Type: application/pdf` và `Content-Disposition`. Contract cần mô tả status, media type và header download mà client dựa vào; nội dung binary hoặc checksum phải được kiểm thử theo workflow phù hợp. Không nhét binary production document hoặc dữ liệu khách hàng thật vào contract artifact.

### 20.4. Redirect

Response 301/302/307/308 có thể không có JSON body nhưng có `Location`. Khi consumer theo redirect, code HTTP cụ thể ảnh hưởng semantics của method. Không coi mọi 3xx giống nhau.

## 21. YAML DSL: cùng mô hình status, headers và body

Ngoài Groovy DSL, SCC hỗ trợ YAML contract format. Ví dụ một contract GET:

```yaml
description: Read an existing reservation

request:
  method: GET
  url: /api/reservations/res-test-801
  headers:
    Accept: application/json

response:
  status: 200
  headers:
    Content-Type: application/json
    Cache-Control: no-store
  body:
    reservationId: res-test-801
    status: RESERVED
    quantity: 2
```

Một response 201:

```yaml
description: Create a reservation

request:
  method: POST
  url: /api/reservations
  headers:
    Content-Type: application/json
  body:
    orderId: ord-test-801
    sku: SKU-TEST-801
    quantity: 2

response:
  status: 201
  headers:
    Content-Type: application/json
    Location: /api/reservations/res-test-801
  body:
    reservationId: res-test-801
    status: RESERVED
```

YAML thường dễ review với nhóm không muốn viết Groovy. Tuy nhiên, YAML scalar có quy tắc parse riêng: hãy quote chuỗi khi có nguy cơ bị diễn giải thành boolean, number, date hoặc cú pháp đặc biệt. Những DSL matcher/phần nâng cao có thể có cú pháp khác Groovy và thay đổi giữa SCC versions; kiểm tra tài liệu của version plugin đang dùng.

### 21.1. YAML response matcher

Ví dụ minh họa matcher response body:

```yaml
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    reservationId: res-test-801
    status: RESERVED
  matchers:
    body:
      - path: $.reservationId
        type: by_regex
        value: 'res-[A-Za-z0-9-]+'
```

Đây là kiểu khai báo body matcher thường gặp ở YAML DSL. Xác minh cách version SCC đang dùng biểu diễn `type`, `path` và parser cho response matchers; không sao chép cú pháp Groovy `bodyMatchers` trực tiếp vào YAML.

## 22. Kết nối contract DSL với Spring Boot provider

Contract chỉ có giá trị khi provider verification thực sự gọi implementation thuộc boundary cần bảo vệ.

Với Spring Boot và RestAssuredMockMvc, một base class minh họa:

```java
package com.example.inventory.contracts;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class HttpContractBase {

    @Autowired
    MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Tùy cấu hình plugin, generated tests có thể dùng RestAssuredMockMvc, RestAssured hoặc WebTestClient và test framework version tương ứng. Base class phải khớp generated test mode; không mặc định snippet trên chạy với mọi project nếu plugin chọn chế độ khác.

Provider controller minh họa:

```java
@RestController
@RequestMapping("/api/reservations")
class ReservationController {

    private final ReservationService service;

    @PostMapping
    ResponseEntity<ReservationResponse> create(
            @RequestBody CreateReservationRequest request) {

        ReservationResponse response = service.create(request);

        URI location = URI.create(
            "/api/reservations/" + response.reservationId()
        );

        return ResponseEntity.created(location)
            .cacheControl(CacheControl.noStore())
            .body(response);
    }
}
```

Trong Spring MVC, serializer và HTTP infrastructure tạo JSON/headers từ `ResponseEntity` và DTO. Khi provider verification chạy, generated test phải quan sát response của controller thực, không phải một JSON hardcode trong test base.

### 22.1. Provider state cần lặp lại được

Contract tạo reservation có thể cần SKU còn hàng và order hợp lệ. Cấu hình fixture bằng test database riêng, seed synthetic rows trước test và reset khi cần. Nếu chạy nhiều contracts song song, cô lập namespace hoặc transaction để tránh state của test này làm test kia fail.

Tránh provider base class mock toàn bộ service luôn trả đúng contract example. Khi đó provider test có thể pass nhưng serializer/business path thật chưa được kiểm tra.

## 23. Generated provider tests và stub mappings có vai trò khác nhau

SCC dùng cùng contract source để hỗ trợ hai mục tiêu:

```mermaid
flowchart TD
    A[HTTP contract source] --> B[Generate tests]
    A --> C[Generate stubs]
    B --> D[Run against Spring provider]
    C --> E[Stub artifact]
    E --> F[Consumer tests with Stub Runner]
    D --> G[Provider verification evidence]
```

- **Generated provider tests:** gọi implementation provider và xác minh status/header/body theo contract.
- **Generated stubs:** cung cấp response mẫu cho consumer tests khi provider thật không sẵn sàng.
- **Consumer tests:** bảo đảm client sử dụng stub/contract đúng cách.
- **CI/CD gate:** chỉ nên coi provider response đã được xác minh khi generated provider tests chạy trên implementation phù hợp.

Một stub trả `201`, header `Location` và body JSON chính xác không tự chứng minh provider production cũng làm vậy. Nếu provider trả 200 nhưng stub trả 201, consumer test có thể xanh trong khi tích hợp thật hỏng.

### 23.1. Giá trị ví dụ dùng trong stub cần an toàn

Response examples thường được đóng gói vào stub artifact hoặc ghi trong generated mappings. Chỉ dùng synthetic IDs, email và token placeholder vô hiệu; không đưa Authorization header, session cookie hoặc PII thật vào contract source.

## 24. Cách dùng stub để kiểm tra consumer Java/Spring

Consumer Order Service có thể dùng Spring Cloud Contract Stub Runner để lấy stub từ artifact repository:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderInventoryClientContractTest {

    // Test gọi Inventory client thật qua stub server.
    // Assert rằng client đọc status, Location và JSON đúng.
}
```

Tọa độ artifact là minh họa và cần khớp cách provider publish stub JAR. Consumer integration test không nên chỉ so một fixture JSON với chính nó; nó cần gọi HTTP client thật, kiểm tra mapping status/header/body và xử lý lỗi.

Ví dụ các assertion về client:

- Với 201, client lấy `reservationId` và `Location` đúng cách.
- Với 204, client không cố parse JSON.
- Với 400, client chuyển `INVALID_QUANTITY` thành validation/domain error.
- Với 409, client xử lý conflict thay vì retry vô hạn.
- Với 429, client tuân retry policy nếu đã được cam kết.

## 25. Đối chiếu với Pact HTTP response DSL

Nếu tổ chức dùng Pact bên cạnh SCC, ba khái niệm vẫn giống nhau nhưng syntax khác.

Pact JVM consumer DSL minh họa:

```java
@Pact(consumer = "OrderService", provider = "InventoryService")
RequestResponsePact createReservation(PactDslWithProvider builder) {
    return builder
        .uponReceiving("create a reservation")
        .path("/api/reservations")
        .method("POST")
        .willRespondWith()
        .status(201)
        .headers(Map.of(
            "Content-Type", "application/json",
            "Location", "/api/reservations/res-test-801"
        ))
        .body(new PactDslJsonBody()
            .stringValue("reservationId", "res-test-801")
            .stringValue("status", "RESERVED"))
        .toPact();
}
```

Đây là ví dụ phần response; interaction Pact dùng thực tế cần request body/headers và test client đầy đủ theo API Pact JVM version đang dùng.

| Khái niệm | Spring Cloud Contract | Pact |
|---|---|---|
| HTTP status | `response { status CREATED() }` | `willRespondWith().status(201)` |
| Header | `headers { contentType(...); header(...) }` | `headers(...)` |
| JSON body | `body(...)` | `PactDslJsonBody` |
| Matching | `bodyMatchers`, dynamic properties | Matching rules trong Pact DSL |
| Provider verification | Generated tests/SCC verifier | Pact provider verification |
| Stub | SCC stub mappings/JAR | Pact mock server hoặc stub workflow |
| Registry | Git + Maven artifact repository thường gặp | Pact Broker quản lý Pact, version và verification |

Không tự động đồng bộ SCC contract source với Pact Broker. Nếu cùng API dùng cả hai hệ thống, cần xác định nguồn authoritative và tránh hai contract lệch nhau.

## 26. CI/CD: từ contract source đến bằng chứng tương thích

Một pipeline Spring Cloud Contract có thể tổ chức:

```mermaid
flowchart TD
    A[Provider changes API] --> B[Update HTTP contracts]
    B --> C[Generate provider tests]
    C --> D[Run tests against real provider boundary]
    D --> E{Status + headers + body PASS?}
    E -->|No| F[Fail build and inspect mismatch]
    E -->|Yes| G[Generate/package stub artifact]
    G --> H[Publish immutable stub version]
    H --> I[Consumer CI downloads exact stub]
    I --> J[Consumer tests client behavior]
```

Cần quản lý:

- Plugin/JDK/Spring versions nhất quán.
- Contract source revision được ghi lại.
- Generated test count không bằng 0 ngoài chủ đích.
- Provider test data cô lập.
- Stub artifact version bất biến.
- Contract fixtures không chứa secrets/PII.
- Consumer tải đúng stub version.
- Breaking changes được review bởi consumer owners.
- Deploy gate có nguồn bằng chứng rõ.

Với Pact Broker workflow, publish Pact và provider verification result theo application version bất biến; dùng `can-i-deploy` trên environment thích hợp. Với SCC-only workflow, cần quản lý version stub và compatibility gate của tổ chức. Đừng giả định một công cụ tự bao phủ toàn bộ bằng chứng của công cụ kia.

## 27. Chẩn đoán response mismatch

Khi generated provider test fail, phân loại theo thành phần trước khi sửa contract:

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Expected 201, actual 200 | Controller trả sai status hoặc contract đã đổi | Kiểm tra ResponseEntity và API semantics |
| Expected 204, actual JSON body | Provider còn trả confirmation object | Kiểm tra method return và serializer |
| Missing Content-Type | Response không có body, converter/config không đặt media type | Kiểm tra HTTP response thực tế |
| Content-Type khác | Converter/negotiation khác contract | Kiểm tra Accept, produces, content negotiation |
| Missing Location | Controller không tạo resource URI | Kiểm tra create flow và URI builder |
| Location khác ID trong body | Hai giá trị lấy từ nguồn khác | Kiểm tra mapping và integration assertion |
| ID exact mismatch | Dynamic ID nhưng contract khóa literal | Dùng matcher thích hợp |
| Quantity string thay number | DTO/serializer đổi kiểu | Kiểm tra Java field type và JSON |
| JSONPath không tìm thấy | Path sai hoặc provider đổi nesting | So response và contract path |
| Error code thay đổi | Exception handler/business mapping đổi | Kiểm tra error contract và client |
| Case 404 ra 200 | Test state chưa được reset | Cô lập fixture và dữ liệu |
| Stub pass, provider fail | Stub mô phỏng expectation nhưng provider chưa thực thi | Chạy provider verification thật |

Đừng làm test xanh bằng cách nới mọi matcher sang `.*` hoặc đổi status trong contract mà không thảo luận với consumer owner. Contract phải phản ánh cam kết, không phải chụp lại behavior sai của implementation.

## 28. Những lỗi phổ biến khi mô tả response

**Chỉ khai báo body, bỏ qua status.** Consumer có thể nhận JSON đúng nhưng không đi vào nhánh xử lý mong muốn.

**Chỉ kiểm tra 2xx tổng quát.** 200, 201, 202 và 204 khác nhau về semantics.

**Không mô tả Content-Type.** Client có thể chọn serializer/deserializer sai.

**Hardcode ID hoặc timestamp động.** Provider test fail không cần thiết; dùng matcher có giới hạn.

**Matcher rộng quá mức.** `byType()` cho status string có thể chấp nhận trạng thái không hợp lệ.

**Gắn mọi header hạ tầng vào contract.** Contract giòn khi proxy/framework thay đổi.

**Bỏ response lỗi.** Consumer có thể xử lý 400/404/409 sai dù happy path pass.

**Gộp nhiều outcome vào một interaction.** Test state và response không còn xác định.

**Không phân biệt null, absent và empty body.** Dễ làm client deserialize lỗi.

**Dùng stub để kết luận provider đúng.** Stub chỉ mô phỏng contract đã khai báo.

**Đưa token hoặc dữ liệu cá nhân vào examples.** Generated artifacts có thể phân phối rộng.

**Không kiểm tra generated tests/stubs.** Cú pháp DSL sai hướng matching có thể tạo behavior khác mong muốn.

**Chỉ verify controller mock.** Provider business/serialization path thật chưa được bảo vệ.

## 29. Bài thực hành: viết ba response contracts

Xây dựng ba interactions cho Inventory Service.

### Tình huống A: tạo thành công

Request `POST /api/reservations` với order, SKU và quantity hợp lệ. Response cần:

- HTTP status 201.
- `Content-Type: application/json`.
- `Location` có URI reservation.
- Body chứa `reservationId` dạng string và `status: RESERVED`.

Viết `createReservation.groovy`, dùng example tổng hợp. Nếu ID sinh động, chọn matcher format phù hợp. Provider test phải qua controller/serializer thực.

### Tình huống B: quantity không hợp lệ

Request giống A nhưng `quantity: 0`. Response cần:

- HTTP status 400.
- Content-Type JSON.
- Body có `code: INVALID_QUANTITY` và `field: quantity`.
- Có thể có `message`, nhưng không ép exact text nếu consumer không dùng.

Viết interaction riêng `invalidQuantity.groovy`. Consumer test cần assert client chuyển lỗi thành domain validation, không coi như server retry.

### Tình huống C: hủy thành công

Request `DELETE /api/reservations/res-test-801`. Response cần:

- HTTP status 204.
- Không có response body.
- Client không cố deserialize JSON.

Viết `cancelReservation.groovy` và chạy generated provider tests cùng consumer stub tests. So response thực với contract, kiểm tra cả các trường hợp no-body.

### 29.1. Tiêu chí đánh giá

Bài thực hành đạt mục tiêu khi:

1. Mỗi scenario có request/response rõ và fixture độc lập.
2. Status khác nhau được khai báo đúng.
3. Header cần thiết được kiểm tra, header không liên quan không bị khóa.
4. JSON body giữ đúng kiểu field.
5. Dynamic ID có matcher thích hợp.
6. 204 không có body.
7. Provider verification chạy trên provider boundary thực.
8. Consumer tests dùng client thực qua stub.
9. Không chứa PII hay credential thật.
10. Generated stub và provider test dùng cùng contract source revision.

## 30. Checklist trước khi hoàn tất HTTP response contract

- [ ] `status` biểu diễn chính xác HTTP outcome, không chỉ nhóm 2xx/4xx.
- [ ] Mỗi outcome có interaction và setup state phù hợp.
- [ ] `Content-Type` khớp body/representation consumer dùng.
- [ ] Các header `Location`, `ETag`, `Retry-After`, `Cache-Control` chỉ được yêu cầu khi là cam kết.
- [ ] Không khóa header hạ tầng/ngẫu nhiên ngoài nhu cầu consumer.
- [ ] JSON body có đúng field, nesting, array và scalar types.
- [ ] `null`, field vắng mặt và empty body được phân biệt.
- [ ] ID/timestamp động dùng matcher đúng mức, không dùng exact value vô lý.
- [ ] Status nghiệp vụ/error code dùng exact match khi consumer phụ thuộc.
- [ ] JSONPath trỏ đúng field, kể cả nested object/array.
- [ ] Matcher không che lỗi semantics, unit, currency hoặc cross-field consistency.
- [ ] 201 có identifier/Location phù hợp nếu API cam kết.
- [ ] 202 thể hiện trạng thái chưa hoàn tất và hướng theo dõi nếu cần.
- [ ] 204 không khai báo body.
- [ ] Các lỗi 400, 404, 409, 429 được kiểm thử nếu consumer xử lý.
- [ ] Provider fixtures độc lập và chạy lặp lại được.
- [ ] Generated provider tests gọi implementation phù hợp.
- [ ] Generated stubs được consumer tests gọi qua client thực.
- [ ] Contract source và stub artifact có version/provenance rõ.
- [ ] Examples là dữ liệu tổng hợp, không chứa PII hoặc secret.
- [ ] CI báo fail rõ khi response status/header/body không đúng.
- [ ] Breaking changes được review với consumer owners trước rollout.

**Kết luận:** trong Spring Cloud Contract HTTP DSL, khối `response` mô tả một cam kết thống nhất giữa **status**, **headers** và **body**. Status quyết định nhánh xử lý HTTP, header xác định media type và các metadata có tác động đến client, còn body bảo vệ dữ liệu và semantics nghiệp vụ mà consumer sử dụng. Hãy kết hợp exact values với matchers đúng mức, tách các scenario thành interactions riêng, kiểm tra cả happy path lẫn error/no-body responses và chạy generated provider tests trên implementation thật. Stub giúp consumer phát triển độc lập, nhưng chỉ verification và integration evidence phù hợp mới chứng minh provider đáp ứng hợp đồng trước khi phát hành.
