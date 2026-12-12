# Phân biệt quy tắc khớp request với quy tắc khớp response

Trong kiểm thử hợp đồng (*contract testing*) bằng Pact, một tương tác HTTP luôn có hai nửa: **request mà consumer phải gửi** và **response mà provider phải trả**. Cả hai đều có thể dùng *matching rules* (quy tắc khớp), nhưng chúng bảo vệ hai rủi ro khác nhau. Nhầm lẫn hai chiều kiểm chứng dễ dẫn đến một bộ test luôn xanh dù client gửi sai dữ liệu, hoặc ngược lại gây thất bại liên tục chỉ vì provider tạo ID và thời gian khác ví dụ.

Trong mô-đun thực hành kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, việc chọn đúng matcher là nền tảng để phát hiện thay đổi phá vỡ tích hợp, tái sử dụng stub và ra quyết định tương thích trong CI/CD. Bài này tập trung vào **quy tắc khớp request so với quy tắc khớp response**, với ví dụ xuyên suốt: `order-service` (consumer) gọi `inventory-service` (provider) để giữ hàng.

## 1. Hai phía của một tương tác Pact

Giả sử khi người dùng đặt hai sản phẩm `SKU-42`, `order-service` phải gọi:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json
X-Request-Id: req-902

{
  "sku": "SKU-42",
  "quantity": 2
}
```

Provider dự kiến trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "res-78241",
  "state": "RESERVED",
  "expiresAt": "2026-12-12T10:30:00Z"
}
```

Ta cần hai lời cam kết:

1. **Consumer gửi request đúng**: method `POST`, path `/api/reservations`, JSON có `sku` và `quantity` đúng yêu cầu, header bắt buộc đúng định dạng.
2. **Provider trả response tương thích**: status `201`, trường `reservationId` có định dạng phù hợp, `state` ở giá trị mà consumer xử lý được và `expiresAt` có cấu trúc đã thỏa thuận.

Một request đúng không chứng minh response đúng; một response mẫu hợp lệ cũng không chứng minh client thực sự gọi đúng endpoint.

### Nơi matching diễn ra

```mermaid
flowchart TB
    subgraph ConsumerTest["Consumer test: kiểm tra phía gửi request"]
        C[HTTP client thật của order-service] -->|Request thực tế| M[Pact mock server]
        E[Request kỳ vọng + request matching rules] --> M
        M -->|Response mẫu của hợp đồng| C
    end

    subgraph ProviderTest["Provider verification: kiểm tra phía trả response"]
        V[Pact verifier] -->|Dựng request từ Pact| P[Provider inventory-service]
        P -->|Response thực tế| V
        R[Response kỳ vọng + response matching rules] --> V
    end

    ConsumerTest -->|Tạo và công bố Pact| B[Pact Broker]
    B -->|Cung cấp tương tác cần xác minh| ProviderTest
```

**Trong consumer test**, Pact mock server so request do HTTP client thật gửi với request đã mô tả trong hợp đồng. Chỉ khi tương tác phù hợp, mock mới cung cấp response mẫu để consumer tiếp tục xử lý; test cũng cần xác minh code consumer hiểu response đó.

**Trong provider verification**, Pact verifier đọc request đã ghi trong hợp đồng và gửi nó đến provider được chạy trong môi trường kiểm thử. Sau đó verifier lấy **response thực tế** để so với response kỳ vọng và các response matching rules trong hợp đồng.

Vì vậy, không nên diễn giải rằng provider verification “kiểm tra request do consumer vừa gửi”. Nó gửi request từ tương tác đã lưu; bằng chứng consumer thực sự phát ra request phù hợp nằm ở consumer test.

## 2. Bảng so sánh request matching và response matching

| Tiêu chí | Request matching | Response matching |
|---|---|---|
| Câu hỏi trọng tâm | Consumer có gửi đúng dữ liệu và giao thức đã thỏa thuận không? | Provider có trả dữ liệu mà consumer sử dụng được không? |
| Đối tượng được so | Request thực tế của consumer với request dự kiến trong Pact mock | Response thực tế của provider với response dự kiến trong Pact |
| Thời điểm nổi bật | Khi consumer test chạy và gọi mock server | Khi provider verification chạy trên implementation thật |
| Các vị trí có thể mô tả | Method, path, query, headers, body | Status, headers, body |
| Giá trị thường nên cố định | Method, route và tham số do kịch bản consumer chủ động lựa chọn | Status, giá trị phân nhánh quan trọng như `state = RESERVED` |
| Giá trị có thể cần matcher linh hoạt | Correlation ID, request ID hoặc timestamp do client tạo hợp lệ | Reservation ID, timestamp, dữ liệu động trả về từ provider |
| Lỗi điển hình | Client đổi route, gửi sai tên trường, sai kiểu hoặc thiếu header | Provider bỏ trường, đổi kiểu, trả status hoặc cấu trúc không tương thích |
| Phạm vi chưa chứng minh | Provider thực tế đáp ứng tốt hay không | Consumer thực sự tạo request đúng trong mọi đường chạy hay không |

Cách nói thực hành thường gặp là **“request nên chặt, response nên đủ linh hoạt”**. Đây là định hướng khi thiết kế hợp đồng giữa consumer và provider, không phải quy tắc cứng cho mọi trường. Bất cứ chiều nào cũng cần khớp **chặt ở ý nghĩa nghiệp vụ quan trọng** và **linh hoạt ở dữ liệu biến đổi hợp lệ**.

## 3. Request matching: bảo vệ ý định gọi của consumer

Request matching trả lời: *HTTP client có phát ra thông điệp đúng như kịch bản đã định nghĩa không?* Với ví dụ giữ hàng, consumer tự biết cần giữ `SKU-42` với số lượng `2`. Nếu client gửi `quantity = 3` do bug, một matcher kiểu “bất kỳ số nguyên nào” có thể cho test qua, trong khi giá trị này lẽ ra cần đúng **2**.

### 3.1. Method và path: thường khớp chính xác

Kịch bản yêu cầu:

```text
POST /api/reservations
```

Nếu client vô tình gửi `GET /api/reservations` hoặc `POST /api/reservation`, đó thường là lỗi cần được Pact mock phát hiện. Không nên dùng matcher kiểu quá rộng như `/api/.*` khi route là phần mà consumer và provider đã thống nhất.

Các path có segment động, ví dụ `/api/products/SKU-42`, có thể dùng regex nếu mục tiêu hợp đồng là xác minh *hình dạng* identifier. Tuy nhiên, nếu mục tiêu consumer test là bảo đảm giá trị lấy từ đơn hàng đã được truyền đúng, cần giữ phép so cụ thể hoặc assertion riêng để không bỏ sót việc truyền nhầm SKU.

### 3.2. Query parameters và headers

Ví dụ:

```http
GET /api/products?sku=SKU-42&includeAvailability=true
Accept: application/json
X-Request-Id: req-902
```

Request matcher có thể kiểm tra:

- `sku = SKU-42` nếu kịch bản cần truyền chính xác SKU này.
- `includeAvailability = true` vì nó quyết định ý nghĩa response.
- `Accept = application/json` nếu provider cần header đó để định dạng nội dung.
- `X-Request-Id` khớp một mẫu được cho phép (ví dụ bắt đầu bằng `req-`), bởi request ID thay đổi theo lượt gọi.

Cần phân biệt **header bắt buộc phải tồn tại**, **header cần định dạng cụ thể** và **header phải có giá trị cố định**. Đối với token truy cập, tránh ghi token bí mật thật vào Pact; nếu consumer phụ thuộc một cơ chế xác thực, có thể kiểm tra những đặc điểm an toàn của header và kiểm chứng quyền truy cập bằng bài test bảo mật/tích hợp thích hợp.

### 3.3. Body: chọn chính xác hay theo kiểu theo từng trường

Giả sử request body là:

```json
{
  "sku": "SKU-42",
  "quantity": 2,
  "requestId": "req-902"
}
```

Có thể chọn:

| Trường request | Phép khớp phù hợp với kịch bản | Vì sao |
|---|---|---|
| `sku` | Chính xác `SKU-42` | Test muốn biết consumer chuyển đúng sản phẩm được chọn |
| `quantity` | Chính xác số nguyên `2` | Test muốn phát hiện client chuyển nhầm số lượng |
| `requestId` | Regex `^req-[0-9]+$` | Giá trị do client tạo được phép thay đổi nhưng phải đúng định dạng |
| `couponCode` nếu có | Theo contract của endpoint và nhánh kịch bản | Không tự coi trường có/không đều hợp lệ khi chưa có thỏa thuận |

Với kịch bản khác, mục tiêu có thể chỉ là “`quantity` phải là integer”, khi đó matcher theo kiểu lại phù hợp. Điểm cần nhớ: **lựa chọn matcher theo điều mà test cần chứng minh**, không chọn linh hoạt chỉ để test dễ xanh.

## 4. Response matching: bảo vệ dữ liệu mà consumer phụ thuộc

Response matching trả lời: *provider hiện tại có đáp ứng được những kỳ vọng consumer đã công bố không?*

Trong ví dụ đặt hàng, provider có quyền sinh mã reservation mới và thời điểm hết hạn mới. Nếu test đòi `reservationId = res-78241` và `expiresAt = 2026-12-12T10:30:00Z` đúng từng ký tự, verification dễ thất bại vì dữ liệu được tạo động dù API vẫn tương thích.

Quy tắc hợp lý hơn:

| Thành phần response | Quy tắc gợi ý | Tác dụng |
|---|---|---|
| Status | Chính xác `201` trong nhánh tạo thành công | Bảo đảm consumer đi vào nhánh thành công phù hợp |
| `reservationId` | Regex định dạng ID, ví dụ `^res-[0-9]+$`, hoặc matcher UUID nếu API dùng UUID | Cho phép ID khác nhau nhưng vẫn bảo đảm consumer nhận dạng đúng |
| `state` | Chính xác `RESERVED` | Consumer có thể dựa vào giá trị này để chuyển trạng thái |
| `expiresAt` | Matcher định dạng ngày giờ đã thỏa thuận; có thể kèm kiểm tra parse ở consumer | Tránh đóng băng timestamp nhưng vẫn yêu cầu dữ liệu usable |
| `reservedQuantity` nếu có | Matcher số nguyên; hoặc khớp với request nếu nghiệp vụ yêu cầu | Kiểm tra kiểu hoặc giá trị mà consumer thật sự phụ thuộc |
| `Content-Type` | Kiểu media đúng với parser của consumer | Tránh đưa dữ liệu không thể giải mã |

Ví dụ nếu `state` là enum mà consumer chỉ hỗ trợ `RESERVED` và `REJECTED`, chỉ dùng matcher “một chuỗi bất kỳ” có thể cho qua `UNKNOWN` dù client xử lý sai. Có thể viết các tương tác riêng cho nhánh thành công và thất bại, dùng matcher giới hạn tập giá trị hoặc khớp giá trị cụ thể.

**Response matching không đồng nghĩa kiểm chứng mọi bất biến nghiệp vụ.** Quy tắc kiểu `reservationId` đúng và `state = RESERVED` chưa chứng minh kho thực sự trừ đúng hai sản phẩm. Logic giữ hàng cần được kiểm chứng bằng business test, integration test và các điều kiện trạng thái phù hợp.

## 5. Ví dụ một tương tác Pact với matching rules ở cả hai phía

Đoạn JSON dưới đây minh họa **hai vị trí matchingRules trong một tương tác theo cấu trúc Pact**, cố ý lược bỏ metadata và các thuộc tính bao quanh của tệp Pact đầy đủ. Matcher kiểu regex xuất hiện ở request cho request ID, và ở response cho reservation ID. Những giá trị không gắn matcher được kiểm tra theo quy tắc so khớp mặc định áp dụng tại vị trí đó.

```json
{
  "description": "reserve two items of SKU-42",
  "request": {
    "method": "POST",
    "path": "/api/reservations",
    "headers": {
      "Content-Type": "application/json"
    },
    "body": {
      "sku": "SKU-42",
      "quantity": 2,
      "requestId": "req-902"
    },
    "matchingRules": {
      "body": {
        "$.requestId": {
          "matchers": [
            {"match": "regex", "regex": "^req-[0-9]+$"}
          ]
        }
      }
    }
  },
  "response": {
    "status": 201,
    "headers": {
      "Content-Type": "application/json"
    },
    "body": {
      "reservationId": "res-78241",
      "state": "RESERVED",
      "expiresAt": "2026-12-12T10:30:00Z"
    },
    "matchingRules": {
      "body": {
        "$.reservationId": {
          "matchers": [
            {"match": "regex", "regex": "^res-[0-9]+$"}
          ]
        },
        "$.expiresAt": {
          "matchers": [
            {"match": "type"}
          ]
        }
      }
    }
  }
}
```

**Đọc ví dụ:**

- Ở **request**, `sku` và `quantity` là giá trị mà consumer test mong muốn nhận được từ HTTP client; `requestId` thay đổi được nếu vẫn khớp regex.
- Ở **response**, `201` và `state = RESERVED` mang ý nghĩa quan trọng nên được giữ cụ thể; `reservationId` có thể thay đổi theo mẫu.
- `expiresAt` dùng `type` chỉ ràng buộc kiểu chuỗi như ví dụ, **chưa kiểm tra định dạng ISO-8601 hoặc thời gian hợp lệ**. Nếu consumer cần parse ngày, hãy chọn regex/format matcher phù hợp và thêm consumer test kiểm tra parse.
- `$.requestId` và `$.reservationId` là đường dẫn JSONPath chỉ vào các trường trong từng **body tương ứng**. Cùng tên `matchingRules` nhưng vị trí của nó dưới `request` hay `response` quyết định chiều kiểm tra.

Trong một dự án Java/Spring dùng Pact JVM, các matcher thường được khai báo qua DSL khi xây dựng `PactDslJsonBody` hoặc các API tương ứng với phiên bản Pact đang dùng; công cụ sẽ ghi quy tắc vào tệp Pact. Không cần tự sửa JSON Pact bằng tay. Ví dụ JSON này giúp đọc artifact sinh ra và phân tích nguyên nhân mismatch.

### Khi giá trị mẫu và matcher khác nhau

Matcher và ví dụ phục vụ hai mục đích:

- **Ví dụ** cung cấp giá trị cụ thể cho mock/stub, xây dựng request khi verify provider và làm dữ liệu đầu vào cho code consumer.
- **Matcher** xác định những biến thiên nào vẫn được xem là tương thích khi đối chiếu request/response.

Nếu dùng matcher regex `^res-[0-9]+$` nhưng ví dụ trả về `"abc"`, tệp contract có thể trở nên gây nhầm lẫn vì dữ liệu ví dụ không đại diện cho chính quy tắc đã viết. Nên chọn ví dụ hợp lệ theo matcher. Nếu matcher chỉ kiểm tra kiểu, đừng diễn giải nó như một ràng buộc giá trị, range hay định dạng.

## 6. Các loại matcher và tác động khác nhau theo chiều

### 6.1. Equality, type, regex, array

| Loại so khớp | Ý nghĩa điển hình | Dùng cho request | Dùng cho response |
|---|---|---|---|
| Chính xác / equality | Giá trị phải khớp với ví dụ | Route, SKU hoặc số lượng của kịch bản | Status, nhãn trạng thái, loại sự kiện |
| Type / like | Dữ liệu cùng kiểu/hình dạng quy định | Input thay đổi mà client vẫn phải serialize đúng | ID, metadata hoặc trường động không cần cố định giá trị |
| Regex | Chuỗi tuân theo mẫu | Request ID hoặc mã có format quy ước | ID, mã nghiệp vụ, timestamp dạng chuỗi |
| Integer/decimal/number | Kiểu số phù hợp với hợp đồng | Số lượng nhập hoặc tham số số | Số lượng đã giữ, số dư hoặc thông tin đo lường |
| Array / eachLike / minLike | Các phần tử của danh sách đáp ứng mẫu; có thể quy định số lượng tối thiểu | Danh sách item gửi đi khi mọi item có schema chung | Danh sách sản phẩm/đơn hàng provider trả về |
| Null / optional / absence | Sự hiện diện hoặc không hiện diện của dữ liệu theo quy tắc được hỗ trợ | Trường request tùy chọn | Trường response tùy chọn, dữ liệu có thể null |

Tên API và bộ matcher cụ thể phụ thuộc Pact specification và phiên bản thư viện. **Không suy ra rằng `type` cho phép một trường bị thiếu**: quy tắc kiểu chỉ có ý nghĩa khi trường được so khớp theo cấu trúc; tính optional phải được mô tả theo cơ chế thích hợp hoặc bằng các tương tác riêng phù hợp khả năng công cụ.

### 6.2. Đừng đồng nhất matcher linh hoạt với kiểm tra nghiệp vụ

Một ví dụ thường gặp:

```json
{
  "quantity": 2,
  "unitPrice": 100000,
  "currency": "VND"
}
```

- `quantity` là integer không chứng minh `quantity > 0`.
- `unitPrice` là number không chứng minh tổng tiền tính đúng hoặc không âm.
- `currency` là string không chứng minh consumer hỗ trợ mọi mã tiền tệ.
- `status` là string không chứng minh ứng dụng xử lý mọi trạng thái trả về.

Hãy đặt những điều consumer **phải hiểu** vào contract, và đặt các **bất biến nghiệp vụ** vào domain/service test. Khi một ràng buộc giá trị là một phần của giao tiếp (ví dụ `currency = VND` do client chỉ hỗ trợ VND), matcher chính xác là hợp lý.

### 6.3. Danh sách và số lượng phần tử

Giả sử provider trả:

```json
{
  "items": [
    {"sku": "SKU-42", "available": true}
  ]
}
```

Matcher kiểu `eachLike` có thể cho phép provider trả nhiều phần tử cùng hình dạng. Tuy nhiên, nếu consumer cần ít nhất một phần tử, phải biểu diễn giới hạn tối thiểu bằng matcher hoặc assertion tương ứng; nếu consumer cần thứ tự hoặc ID cụ thể, chỉ so kiểu item là chưa đủ. Trường hợp request gửi danh sách các sản phẩm **đã chọn chính xác**, matcher kiểu “mọi phần tử giống mẫu” có thể bỏ sót client làm mất hoặc thêm item.

### 6.4. Trường bổ sung và tính tương thích

Theo định hướng phổ biến của Pact, **request thường được kiểm soát chặt hơn**, trong khi **response có thể chấp nhận trường bổ sung mà consumer không sử dụng**. Điều này giúp provider bổ sung trường mới mà không làm hỏng consumer cũ.

Không nên biến câu này thành giả định rằng Pact bỏ qua mọi khác biệt JSON. Cách so khớp cụ thể phụ thuộc vị trí, quy tắc, loại dữ liệu và phiên bản Pact. Một **trường response bắt buộc bị xóa, đổi kiểu hoặc đổi giá trị phân nhánh** vẫn phải được phát hiện khi hợp đồng mô tả đúng kỳ vọng consumer.

## 7. Hai lần chạy, hai loại bằng chứng

### 7.1. Consumer test: tìm lỗi request của client

Giả sử HTTP client trong `order-service` bị sửa nhầm:

```java
// Bug: client truyền sai số lượng từ use case.
Map<String, Object> payload = Map.of(
    "sku", "SKU-42",
    "quantity", 3,
    "requestId", "req-902"
);

restClient.post()
    .uri("/api/reservations")
    .body(payload)
    .retrieve()
    .body(ReservationResponse.class);
```

Đây là đoạn minh họa thao tác gọi HTTP của Spring, chưa phải một lớp test chạy độc lập.

Với request kỳ vọng `quantity = 2`, Pact mock server sẽ thấy request thực tế khác giá trị được khai báo. Nếu test cấu hình tương tác phù hợp và hoàn thành xác minh, consumer test thất bại. Nếu thay request matcher của `quantity` bằng “bất kỳ integer nào”, nó có thể **bỏ sót bug chuyển sai giá trị** này.

Một consumer test đầy đủ nên gọi code HTTP client thật (không tự gửi request bằng tay chỉ để thoả Pact), khẳng định kết quả deserialize/xử lý response và bảo đảm toàn bộ tương tác kỳ vọng đã được sử dụng.

### 7.2. Provider verification: tìm lỗi response của provider

Giả sử provider thay đổi DTO:

```java
// Provider mới đổi field mà consumer cũ đang cần.
record ReservationDto(
    String id,       // trước đây là reservationId
    String state,
    String expiresAt
) {}
```

Request `POST /api/reservations` vẫn tới đúng controller. Nhưng response thực tế chứa `id` thay vì `reservationId`. Provider verification phải báo mismatch nếu hợp đồng yêu cầu `reservationId`; matcher regex trên `$.reservationId` không khiến trường này tự động trở thành tùy chọn.

Nếu provider trả:

```json
{
  "reservationId": "res-991",
  "state": "RESERVED",
  "expiresAt": "2026-12-12T11:00:00Z",
  "debugHint": "generated by inventory-v2"
}
```

Trong cách matching response thường dùng của Pact, thêm trường không được consumer phụ thuộc có thể vẫn tương thích. Contract không nên ràng buộc toàn bộ response theo cách khiến trường bổ sung vô hại cũng bị coi là breaking change.

### 7.3. Trường hợp status sai

Nếu provider trả `200 OK` thay vì `201 Created` cho tương tác tạo reservation, response verification thông thường sẽ phát hiện khi hợp đồng kỳ vọng chính xác `201`. Đừng cố “linh hoạt” bằng cách bỏ qua status nếu consumer dùng status để lựa chọn nhánh xử lý.

Ngược lại, khi API chủ đích cho phép nhiều status khác nhau cho những nhánh khác nhau, hãy biểu diễn các nhánh tương tác rõ ràng và kiểm tra code consumer xử lý đúng từng nhánh.

## 8. Provider state và dữ liệu động không phải matcher

Provider state của Pact đặt hệ thống vào điều kiện cần thiết trước khi verify. Ví dụ:

- `"SKU-42 còn đủ hàng"`: provider được chuẩn bị dữ liệu cho nhánh trả `201`.
- `"SKU-42 đã hết hàng"`: provider trả response lỗi theo hợp đồng, chẳng hạn `409` với mã `OUT_OF_STOCK`.
- `"SKU không tồn tại"`: provider trả `404` theo cấu trúc lỗi mà consumer sử dụng.

**Provider state là cách tạo tiền điều kiện**, còn **matcher là cách so request/response**. Dùng regex rộng không thể sửa một fixture thiếu dữ liệu. Tương tự, provider state đúng không có nghĩa matcher được chọn sẽ tự động phát hiện sai kiểu hoặc sai tên trường.

Khi kết quả phụ thuộc ID sinh động hoặc timestamp, có thể sử dụng cơ chế *generators* được Pact hỗ trợ trong các ngữ cảnh phù hợp. Generator cung cấp hoặc thay thế giá trị ví dụ ở thời điểm test/verification; matcher quyết định giá trị nào hợp lệ. Đây là **hai chức năng khác nhau**. Không mặc định một generator bất kỳ sẽ hoạt động cho mọi vị trí request/response hay mọi phiên bản Pact.

Để tránh test chập chờn:

- Cô lập dữ liệu provider cho từng state; không dựa vào thứ tự test.
- Tránh khớp chính xác ID/timestamp sinh ngẫu nhiên khi giá trị cụ thể không có ý nghĩa giao tiếp.
- Vẫn giữ các trường quyết định hành vi (status, error code, state) theo thỏa thuận.
- Dùng ví dụ khớp matcher để stub/consumer test nhận dữ liệu hợp lệ.

## 9. Liên hệ với Spring Cloud Contract

Spring Cloud Contract cũng mô tả **request và response**, nhưng cơ chế sinh bài test và stub khác với luồng Pact consumer-driven.

Với Spring Cloud Contract, một tệp DSL Groovy có thể chứa hai nhóm matcher như sau (rút gọn để nhấn mạnh sự phân biệt):

```groovy
Contract.make {
    request {
        method POST()
        url('/api/reservations')
        headers {
            contentType(applicationJson())
        }
        body([
            sku: 'SKU-42',
            quantity: 2,
            requestId: 'req-902'
        ])
        bodyMatchers {
            jsonPath('$.sku', byEquality())
            jsonPath('$.quantity', byEquality())
            jsonPath('$.requestId', byRegex('req-[0-9]+'))
        }
    }
    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body([
            reservationId: 'res-78241',
            state: 'RESERVED'
        ])
        bodyMatchers {
            jsonPath('$.reservationId', byRegex('res-[0-9]+'))
            jsonPath('$.state', byEquality())
        }
    }
}
```

Tùy phiên bản và cấu hình Spring Cloud Contract, **request matcher** định nghĩa cách request của consumer được stub nhận dạng; **response matcher** góp phần xác định cách test sinh ra kiểm tra response của provider. DSL cũng cung cấp cơ chế client/server values và các dạng matcher khác để quản lý dữ liệu động. Ví dụ chỉ minh họa hướng đặt matcher; để chạy trong dự án cần base test, plugin/dependency và fixture phù hợp.

Điểm cần phân biệt khi đọc kết quả:

- **Pact consumer test** trực tiếp gọi HTTP client đến Pact mock và kiểm tra request đã khai báo; **Pact provider verification** gửi request từ Pact và so response thật.
- **Spring Cloud Contract** thường bắt đầu từ hợp đồng do phía provider quản lý; build có thể sinh provider test và stub cho consumer. Kiểm tra đúng request ở stub không tự thay cho kiểm chứng hành vi client thật và việc kết nối đến provider.
- Cả hai hướng đều cần chọn chặt/lỏng theo dữ liệu mà consumer phụ thuộc, giữ stub đúng phiên bản, và không biến phép so kiểu thành bằng chứng nghiệp vụ.

Không nên copy tên hàm/matcher giữa hai DSL mà mặc định chúng hoàn toàn cùng ngữ nghĩa. Hãy dựa vào bộ matcher của công cụ và phiên bản được sử dụng trong dự án.

## 10. Đọc lỗi mismatch theo từng chiều

| Hiện tượng | Vị trí cần xem | Nguyên nhân gợi ý | Hướng xử lý |
|---|---|---|---|
| Consumer test báo sai `path` | Request matching | Client dùng route cũ hoặc thiếu path segment | Kiểm tra code dựng URL và yêu cầu API |
| Consumer test báo thiếu `X-Request-Id` | Request matching | Client không gắn header được thỏa thuận | Kiểm tra interceptor/HTTP client và fixture |
| Consumer test qua dù gửi `quantity = 3` thay vì `2` | Request matching quá lỏng | Dùng matcher integer thay vì yêu cầu giá trị kịch bản | Giữ `quantity` chính xác hoặc thêm assertion riêng |
| Provider verification báo thiếu `reservationId` | Response matching | Provider đổi tên/xóa field cần thiết | Khôi phục tính tương thích hoặc phối hợp nâng phiên bản consumer |
| Provider verification báo mismatch regex của ID | Response matching | Đổi định dạng ID hoặc regex quá chặt | Xác định format consumer thực sự dùng rồi chỉnh provider/hợp đồng |
| Provider verification báo `201` khác `200` | Response status | Provider đổi status code | Xác định status nào là giao diện đã công bố và điều chỉnh tương thích |
| Test thất bại khi thêm trường response không dùng | Response contract có thể quá chặt | Test so toàn bộ cấu trúc vượt nhu cầu consumer | Dùng matching rules thích hợp, tránh phụ thuộc trường vô can |
| Test qua nhưng consumer parse timestamp lỗi | Response matcher quá lỏng | Chỉ so kiểu string, không so định dạng | Dùng matcher định dạng và thêm test parse phía consumer |
| Verification thất bại ngẫu nhiên theo dữ liệu | Provider state/fixture | Dữ liệu bị chia sẻ, test thiếu cô lập | Chuẩn bị state xác định, reset fixture riêng |
| Pact Broker có hợp đồng nhưng chưa có kết quả cho provider mới | Quản lý phiên bản | Chưa verify phiên bản đang định triển khai | Chạy verify, công bố kết quả đúng version trước compatibility gate |

### Ví dụ lần theo một lỗi cụ thể

Khi provider verification báo `Expected $.reservationId to match regex, actual $.reservationId missing`, trình tự điều tra hợp lý là:

1. Xem hợp đồng mà consumer đã công bố: nó có thực sự cần `reservationId` không?
2. Xem response của provider cho chính provider state và request được replay.
3. Kiểm tra serialization: DTO đổi tên field, annotation JSON, mapping hay endpoint khác?
4. Sửa implementation hoặc tổ chức quá trình đổi API có tương thích.
5. Chạy lại provider verification và công bố kết quả đúng version.

Nếu chỉ sửa matcher thành `.*` hoặc cho phép trường thiếu để test xanh, lỗi consumer đọc trường bắt buộc sẽ vẫn tồn tại.

## 11. Dùng kết quả matching để kiểm soát tương thích trong CI/CD

Để kiểm tra contract trở thành một cổng hữu ích trước triển khai:

1. **Consumer build:** chạy consumer test qua Pact mock; request phải khớp; code consumer cũng phải đọc và xử lý được response ví dụ.
2. **Publish Pact:** công bố hợp đồng lên Pact Broker kèm danh tính và phiên bản consumer, tránh ghi đè mơ hồ giữa các bản build.
3. **Provider build:** xác minh những Pact liên quan bằng provider state độc lập; response từ implementation thật phải khớp quy tắc được khai báo.
4. **Publish verification:** công bố trạng thái xác minh gắn với phiên bản provider tương ứng.
5. **Compatibility gate:** dùng `can-i-deploy` dựa trên các phiên bản và môi trường đích đã được ghi nhận, sau đó mới quyết định triển khai.
6. **Integration/E2E tests:** kiểm tra cấu hình mạng, database, broker và hành trình nghiệp vụ quan trọng mà Pact matching không bao quát.

Ví dụ có hai consumer: phiên bản A cần `reservationId` và phiên bản B đã chuyển sang `id`. Provider B chỉ trả `id` có thể tương thích với B nhưng phá vỡ A. Đánh giá triển khai phải dựa vào **những phiên bản consumer đang chạy**, không chỉ phiên bản Pact mới nhất trên Broker. Chính việc gắn hợp đồng, verification và môi trường với phiên bản cụ thể giúp phát hiện thay đổi phá vỡ tích hợp trước rollout.

Một contract verification xanh không chứng minh `inventory-service` giữ đúng số lượng trong PostgreSQL, xử lý retry đúng hoặc không làm mất sự kiện Kafka. Những hành vi đó cần kiểm thử nghiệp vụ và hạ tầng tương ứng.

## 12. Quy trình chọn matcher cho một tương tác mới

Khi viết một tương tác Pact mới, có thể thực hiện tuần tự:

1. **Vạch ranh giới**: ai là consumer, ai là provider, request nào được gửi và response nào được xử lý?
2. **Chọn đầu vào đại diện**: ghi rõ các giá trị consumer chủ động quyết định, ví dụ `SKU-42` và `quantity = 2`.
3. **Khớp request có chủ đích**: giữ method/path và giá trị cần xác nhận chính xác; dùng matcher cho trường thực sự được phép thay đổi, như correlation ID.
4. **Định nghĩa nhánh response**: xác định status, header, các trường và giá trị consumer cần; phân chia nhánh thành công/lỗi.
5. **Linh hoạt response đúng chỗ**: dùng type/regex/array matcher cho ID và dữ liệu biến thiên; giữ enum, error code hoặc giá trị quan trọng đủ cụ thể.
6. **Chuẩn bị provider state**: đưa provider vào điều kiện tái lập được, tránh dữ liệu test ngẫu nhiên phá verification.
7. **Kiểm tra cả hai chiều**: consumer test phải xác minh request thật của client và khả năng xử lý response mẫu; provider verification phải so response thật.
8. **Quản lý phiên bản và triển khai**: công bố Pact/verification đúng participant version, kiểm tra bằng Pact Broker trước phát hành.

### Một số câu hỏi tự kiểm tra

- Nếu client gửi sai `sku` nhưng vẫn đúng định dạng, request matcher có phát hiện không? Nếu không, test có đang quá lỏng đối với mục tiêu kịch bản?
- Nếu provider sinh `reservationId` mới nhưng hợp lệ, response matcher có chấp nhận không? Nếu không, ta có đang đóng băng dữ liệu động?
- Nếu provider xóa trường consumer đang đọc, provider verification có thất bại không?
- Nếu provider trả một `state` hoàn toàn mới, contract có phát hiện rủi ro consumer không hiểu giá trị đó không?
- Nếu thêm trường response mà consumer không dùng, việc thay đổi đó có buộc tất cả consumer sửa test không?
- Nếu test xanh nhưng API sai nghiệp vụ, loại test nào cần bổ sung để phát hiện?

**Nguyên tắc kết thúc:** request matching kiểm tra **điều consumer thực sự gửi**; response matching kiểm tra **điều provider thực sự cung cấp**. Với Pact, phép so request được thể hiện rõ khi chạy client trước mock server, còn phép so response được thể hiện rõ khi verifier gọi provider thật. Kết hợp giá trị chính xác cho thông tin có ý nghĩa, matcher linh hoạt cho dữ liệu biến thiên hợp lệ, provider state có thể tái lập và quản lý phiên bản qua Pact Broker sẽ tạo nên một hợp đồng đủ nhạy với breaking change mà không gây thất bại giả cho những thay đổi tương thích.
