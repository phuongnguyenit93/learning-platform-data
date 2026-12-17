# Gửi yêu cầu HTTP, xử lý mã phản hồi và giải mã dữ liệu

## Mục tiêu và bối cảnh

Ứng dụng di động thường phải trao đổi dữ liệu với backend: lấy danh sách phiếu kiểm kê, tải chi tiết, gửi thay đổi, làm mới phiên đăng nhập và cập nhật trạng thái đồng bộ. Một màn hình có thể hiển thị **“Đang tải”** trong khi request chạy; khi nhận phản hồi, ứng dụng phải xác định **HTTP có trả mã gì, body có hợp lệ không, dữ liệu có đúng schema không và người dùng được phép làm gì tiếp theo**.

Một request không lỗi kết nối **chưa chắc thành công về nghiệp vụ**. Ví dụ: HTTP `401` báo cần xác thực; `409` báo xung đột; `202` chỉ xác nhận server **đã tiếp nhận để xử lý** theo hợp đồng; `204` thành công nhưng **không có body để giải mã**. Ngay cả HTTP `200` vẫn có thể chứa JSON sai cấu trúc hoặc một kết quả không phù hợp với yêu cầu mới nhất của người dùng.

Bài thuộc chương **API và kết nối mạng** của module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module là thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; sử dụng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá lựa chọn đa nền tảng. Trọng tâm bài này là **xây HTTP request, diễn giải HTTP response và giải mã dữ liệu thành mô hình ứng dụng**, với ví dụ iOS `URLSession`/Swift `Codable` và Android Kotlin/Retrofit/OkHttp.

Sau bài học, bạn có thể:

- Chọn đúng HTTP method, URL path, query parameters, headers và request body.
- Phân biệt các lớp `2xx`, `3xx`, `4xx`, `5xx` và những status code quan trọng cho ứng dụng di động.
- Gửi GET/POST bằng `URLSession.data(for:)`, kiểm tra `HTTPURLResponse` và giải mã JSON bằng `JSONDecoder`.
- Khai báo API Retrofit với Kotlin DTO/JSON converter, đọc `Response<T>`, phân loại HTTP error và network exception.
- Thiết kế luồng **DTO → validation/mapping → domain model → UI state** mà không nhầm lỗi transport với HTTP status hay lỗi giải mã.
- Xử lý timeout, cancellation, token hết hạn, phân trang, caching/ETag và retry có idempotency.
- Tách request phục vụ màn hình khỏi dữ liệu đã lưu offline và hàng đợi đồng bộ bền vững.
- Viết unit/integration/UI tests cho đường thành công, HTTP error, JSON sai, mạng đứt, kết quả đến muộn và trạng thái chưa đồng bộ.

## 1. Mô hình request–response từ đầu đến cuối

HTTP là giao thức trao đổi thông điệp giữa **client** và **server**. Một yêu cầu có method, target (URL/path/query), headers và có thể có body. Một phản hồi có **status code**, headers và có thể có body.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Android / iOS UI
    participant REPO as Repository / API Client
    participant HTTP as HTTP(S)
    participant API as Backend
    U->>UI: Mở danh sách phiếu
    UI->>REPO: loadForms(status = pending)
    REPO->>HTTP: GET /v1/forms?status=pending
    HTTP->>API: Request: headers + method + URL
    API-->>HTTP: Status + headers + JSON body
    HTTP-->>REPO: Response bytes
    REPO->>REPO: Status check, decode DTO, validate/map
    alt Dữ liệu hợp lệ
        REPO-->>UI: Domain result
        UI-->>U: Danh sách phiếu
    else HTTP / transport / decode error
        REPO-->>UI: Typed failure
        UI-->>U: Thông điệp và hành động phù hợp
    end
```

**Ba mốc riêng biệt:** (1) client phát request, (2) server trả response, (3) client **diễn giải và áp dụng** kết quả. Không đồng nhất “đã nhận bytes” với “đã có dữ liệu nghiệp vụ đúng”.

### 1.1. Hợp đồng ví dụ của API Kiểm Kê Nhanh

Trong bài, giả sử backend do nhóm kiểm soát cung cấp các endpoint minh họa dưới **`https://api.example.com/v1/`**:

| Nghiệp vụ | Method + route | Kết quả mong đợi |
|---|---|---|
| Danh sách phiếu | `GET /v1/forms?status=pending&limit=20` | `200` + JSON danh sách |
| Chi tiết phiếu | `GET /v1/forms/{formID}` | `200` + JSON một phiếu, hoặc `404` |
| Tạo phiếu | `POST /v1/forms` | `201` + JSON phiếu đã tạo |
| Cập nhật phiếu | `PATCH /v1/forms/{formID}` | `200` + JSON mới, hoặc `204` theo hợp đồng |
| Xóa phiếu | `DELETE /v1/forms/{formID}` | `204` nếu thành công theo hợp đồng |
| Kiểm tra hàng đợi | `GET /v1/sync-status` | `200` + trạng thái đồng bộ |

**Đây là API giả định dành cho học tập, không phải endpoint đang hoạt động.** Phải xác nhận HTTP method, status, schema, permission, pagination và idempotency bằng tài liệu backend/OpenAPI thực của dự án. Không xây client theo cách “backend chắc luôn trả `200`”.

Một phản hồi danh sách giả định:

```json
{
  "items": [
    {
      "id": "8f8e47cb-3289-4781-8308-30ff03fb4212",
      "item_code": "SP-001",
      "quantity": 12,
      "sync_status": "synced",
      "updated_at": "2026-12-01T10:30:00Z"
    }
  ],
  "next_cursor": null
}
```

Các ID, thời điểm, mã hàng và dữ liệu chỉ là **dữ kiện minh họa**. `next_cursor: null` nghĩa backend không cấp trang tiếp theo trong hợp đồng này. Đừng suy ra schema từ giao diện; hãy viết DTO phản ánh **JSON wire format**.

### 1.2. HTTP, JSON và domain model là ba lớp khác nhau

```text
Request: GET /v1/forms/{id}
    ↓
HTTP response: status = 200, Content-Type = application/json
    ↓
Raw bytes: { "item_code": "SP-001", "quantity": 12, ... }
    ↓
DTO: FormDTO(itemCode = "SP-001", quantity = 12)
    ↓
Domain: InventoryForm(code, positiveQuantity, syncStatus)
    ↓
UI: Content / Empty / Error / Loading
```

Một DTO giải mã được chưa chứng minh dữ liệu **hợp lệ về nghiệp vụ**. JSON có thể trả `quantity: -10` dù property kiểu `Int` hoàn toàn decode được. Domain mapping phải kiểm tra các invariant cần thiết trước khi áp dữ liệu vào state.

## 2. Cấu tạo HTTP request

### 2.1. URL: scheme, host, path và query

Ví dụ:

```text
https://api.example.com/v1/forms?status=pending&limit=20
│     │              │       └───────────────────── query
│     │              └───────────────────────────── path
│     └──────────────────────────────────────────── host
└────────────────────────────────────────────────── scheme
```

- **Scheme:** ưu tiên `https` để bảo vệ dữ liệu truyền tải bằng TLS.
- **Host:** tên miền backend đã được cấu hình và tin cậy, không lấy tùy tiện từ input.
- **Path:** tài nguyên và version, ví dụ `/v1/forms/{id}`.
- **Query:** bộ lọc, phân trang, từ khóa tìm kiếm; không đặt token hoặc bí mật trong URL.
- **Fragment** (`#...`) được xử lý ở phía client, thường **không** được gửi như một phần HTTP request target tới server.

Không tự tạo URL bằng cách nối chuỗi query với dữ liệu người dùng:

```text
KHÔNG NÊN:
  base + "/search?q=" + userInput

NÊN:
  URLComponents.queryItems (Swift)
  @Query (Retrofit)
```

Nếu từ khóa là `Cà phê & trà`, ký tự dấu cách, `&` và Unicode cần được **percent-encode đúng thành phần**. Nếu nối chuỗi nguyên bản, `&` có thể vô tình tạo query parameter thứ hai. Với path variables, URL phải encode đúng **path component**, không encode toàn bộ URL hai lần hoặc chấp nhận user input làm host/path tùy ý.

### 2.2. Method và ngữ nghĩa

| Method | Mục đích điển hình | Safe? | Idempotent theo semantics HTTP? |
|---|---|---|---|
| `GET` | Đọc tài nguyên | Có | Có |
| `HEAD` | Nhận headers, không nhận response body | Có | Có |
| `POST` | Tạo tài nguyên hoặc thực hiện thao tác | Không | Không mặc định |
| `PUT` | Tạo/thay thế representation tại URI được định nghĩa | Không | Có |
| `PATCH` | Cập nhật một phần theo patch semantics cụ thể | Không | Không mặc định |
| `DELETE` | Yêu cầu xóa tài nguyên | Không | Có |

**Idempotent** nghĩa thực hiện lại cùng yêu cầu có **tác động dự định lên server** tương đương một lần, không có nghĩa response mọi lần đều có cùng status. `DELETE` đầu có thể trả `204`, lần sau trả `404` mà thao tác xóa vẫn mang semantics idempotent. Một `POST` tạo phiếu cần **Idempotency-Key** nếu muốn retry an toàn khi ACK bị mất, nhưng chỉ có ích khi **backend hỗ trợ và cam kết quy tắc key**.

### 2.3. Các headers quan trọng

| Header | Hướng | Vai trò |
|---|---|---|
| `Accept: application/json` | Request | Client ưu tiên định dạng response JSON |
| `Content-Type: application/json` | Request có JSON body | Cho biết media type của body gửi đi |
| `Authorization: Bearer ...` | Request | Truyền access token qua HTTPS khi API yêu cầu |
| `User-Agent` | Request | Nhận diện client theo chính sách, tránh chứa dữ liệu riêng tư |
| `Idempotency-Key` | Request ghi | Cho phép backend nhận diện một thao tác được gửi lại |
| `If-Match: "version"` | Request cập nhật | Cập nhật có điều kiện theo ETag/revision |
| `If-None-Match` | Request đọc | Yêu cầu xác nhận cache có còn mới |
| `ETag` | Response | Version của representation phục vụ conditional request |
| `Retry-After` | Response | Gợi ý thời điểm retry ở những status phù hợp |
| `Content-Type` | Response | Media type của body thực trả |
| `Location` | Response như `201`/redirect | URI tài nguyên hoặc đích chuyển hướng tùy status |

Không gắn `Content-Type: application/json` chỉ vì request **GET** không có body; header này mô tả **request entity** và thường không cần cho GET. `Accept` và `Content-Type` khác nhau.

### 2.4. JSON request body

Ví dụ tạo phiếu:

```http
POST /v1/forms HTTP/1.1
Host: api.example.com
Accept: application/json
Content-Type: application/json
Authorization: Bearer <access-token>
Idempotency-Key: 38bd4aee-cb65-4f8d-b119-b2933ed11c92

{"item_code":"SP-001","quantity":12}
```

`<access-token>` là **placeholder, không phải token thật**. Trong app thực, token phải lấy từ session provider/bảo mật nền tảng; không hard-code vào source, không ghi log, không đặt vào URL và không gửi sang host không tin cậy. Tránh copy nội dung credential vào ảnh chụp lỗi hoặc analytics.

## 3. Diễn giải HTTP status trước khi decode

HTTP status là **kết quả ở tầng giao thức**, không phải chuỗi hiển thị cho người dùng. Một status có thể đi cùng body JSON, body rỗng hoặc định dạng lỗi. API client phải kiểm tra mã và hợp đồng endpoint **trước khi ép giải mã thành DTO thành công**.

### 3.1. Các lớp status

| Nhóm | Ý nghĩa khái quát | Hành động client |
|---|---|---|
| `1xx` | Phản hồi thông tin trung gian | Thường do HTTP stack xử lý |
| `2xx` | Request được xử lý thành công theo semantics status | Kiểm tra body/contract riêng |
| `3xx` | Chuyển hướng hoặc response điều kiện cache | Dùng redirect/cache policy đúng |
| `4xx` | Request không được đáp ứng do điều kiện phía client/request | Phân biệt auth, validation, conflict, rate limit |
| `5xx` | Server/gateway không đáp ứng được request | Có thể retry chọn lọc với giới hạn |

### 3.2. Các mã 2xx dễ nhầm

| Status | Thực chất | Cách client xử lý |
|---|---|---|
| `200 OK` | Request thành công và body thường chứa representation theo hợp đồng | Decode nếu API quy định JSON |
| `201 Created` | Tài nguyên đã được tạo | Decode body nếu có; kiểm tra `Location`/ID khi hợp đồng yêu cầu |
| `202 Accepted` | Request được **tiếp nhận**, xử lý có thể chưa xong | Dùng operation/status endpoint, **không báo completed** |
| `204 No Content` | Hoàn tất nhưng **không có body** | Trả `Unit`/`Void`; **không decode JSON rỗng** |
| `206 Partial Content` | Trả một phần tài nguyên theo range | Kiểm tra `Content-Range` và hợp đồng tải phần |

**Ví dụ rủi ro:** server nhận thao tác xuất báo cáo và trả `202`. UI chỉ nên nói “Đã nhận yêu cầu, đang xử lý”, không nói “Đã tải xong báo cáo”. Cần poll hoặc nhận trạng thái công việc qua kênh được API định nghĩa.

### 3.3. Redirect và cache

- `301`/`308`: chuyển hướng theo semantics tương ứng; `308` bảo toàn method/body.
- `302`/`303`/`307`: có quy tắc redirect khác nhau, đặc biệt đối với method/body.
- `304 Not Modified`: phản hồi cho **conditional request** cho biết có thể dùng cached representation phù hợp; **không phải thành công chứa JSON mới**.

Thư viện HTTP thường tự theo redirect theo policy. **Không mặc định forward Authorization header sang host bất kỳ sau redirect**; với API có dữ liệu nhạy cảm, cấu hình/kiểm thử redirect policy và domain allowlist.

### 3.4. Các mã 4xx quan trọng

| Status | Trường hợp phổ biến | Hành động hợp lý |
|---|---|---|
| `400 Bad Request` | Request sai syntax hoặc điều kiện request | Kiểm tra client contract, thông báo hợp lý |
| `401 Unauthorized` | Thiếu/không hợp lệ credentials trong mô hình HTTP auth | Điều phối refresh/login; không retry vô hạn |
| `403 Forbidden` | Server từ chối truy cập dù hiểu request | Không hiển thị dữ liệu protected |
| `404 Not Found` | Không tìm thấy tài nguyên hoặc backend cố ý không tiết lộ | Trạng thái NotFound/fallback an toàn |
| `408 Request Timeout` | Server timeout trong xử lý request | Retry có điều kiện |
| `409 Conflict` | Xung đột với state hiện tại của tài nguyên | Tải lại/version/resolve conflict |
| `412 Precondition Failed` | Điều kiện `If-Match` hoặc precondition không đạt | Không ghi đè; giải quyết optimistic concurrency |
| `413 Content Too Large` | Body quá lớn | Giảm/tách dữ liệu theo hợp đồng |
| `415 Unsupported Media Type` | Server không hỗ trợ media type body | Kiểm tra `Content-Type` và payload |
| `422 Unprocessable Content` | Body hợp cú pháp nhưng không xử lý được về nội dung | Hiển thị lỗi validation theo field |
| `429 Too Many Requests` | Rate limit | Tôn trọng `Retry-After`/backoff |

Tên chuẩn `401 Unauthorized` dễ làm người học hiểu nhầm; thường nó liên quan **xác thực**, còn `403` liên quan **từ chối quyền** trong thiết kế API phổ biến. Client **không thể tự cấp quyền** bằng cách thử lại cùng request hàng chục lần.

### 3.5. Các mã 5xx

`500`, `502`, `503`, `504` thường biểu thị sự cố server/gateway. Có thể thử lại **GET** idempotent với backoff, số lần giới hạn, kiểm tra cancellation và trạng thái mạng. Với `POST` tạo phiếu, không retry mù quáng: server có thể đã commit trước khi gateway timeout. Cần **cùng operation ID** và cơ chế idempotency phía backend.

## 4. Phân loại kết quả thành các nhánh độc lập

```mermaid
flowchart TD
    START["Gửi request"] --> TRANSPORT{"Có nhận HTTP response?"}
    TRANSPORT -->|"Không"| NETWORK["Transport failure: DNS/TLS/timeout/offline/cancel"]
    TRANSPORT -->|"Có"| STATUS{"Status theo endpoint?"}
    STATUS -->|"2xx có JSON body"| DECODE{"JSON decode được?"}
    DECODE -->|"Không"| SCHEMA["Decode / schema failure"]
    DECODE -->|"Có"| DOMAIN{"Domain mapping hợp lệ?"}
    DOMAIN -->|"Không"| INVALID["Contract/domain inconsistency"]
    DOMAIN -->|"Có"| SUCCESS["Typed success"]
    STATUS -->|"204"| NOBODY["Thành công không có body"]
    STATUS -->|"202"| ACCEPTED["Accepted: chưa hoàn tất xử lý"]
    STATUS -->|"304"| CACHE["Dùng cache hợp lệ hoặc lỗi cache miss"]
    STATUS -->|"401 / 403"| AUTH["Auth / authorization"]
    STATUS -->|"409 / 412 / 422"| BUSINESS["Conflict / validation"]
    STATUS -->|"429 / 5xx"| RETRY["Retry policy hoặc lỗi phù hợp"]
```

**Transport failure không có HTTP status.** Một `URLError.notConnectedToInternet`, `SocketTimeoutException` hoặc lỗi TLS xảy ra trước khi nhận một `HTTPURLResponse` hợp lệ; đừng gán chúng thành `500`. Ngược lại, một response `500` nghĩa client **đã nhận được status HTTP** từ một server/proxy.

### 4.1. Kiểu kết quả ở tầng repository

Một cách mô hình hóa độc lập framework:

```text
Result<T>:
    Success(T)
    Accepted(operationID)
    NoContent
    NotModified(cacheKey)
    Unauthorized
    Forbidden
    NotFound
    ValidationFailure(fields)
    Conflict(serverRevision)
    RateLimited(retryAfter?)
    ServerFailure(status)
    TransportFailure(category)
    InvalidResponse
    Cancelled
```

**Không nhất thiết tạo một enum khổng lồ cho mọi endpoint.** Hãy sử dụng một tập lỗi kỹ thuật có kiểu ở API client, rồi mapping theo use case sang các kết quả nghiệp vụ mà màn hình thực sự cần. Các nhánh `Accepted` và `NoContent` chỉ phù hợp endpoint có hợp đồng tương ứng.

## 5. iOS: URLSession gửi GET và giải mã bằng Codable

Trên iOS, `URLSession` là API Foundation phổ biến để làm HTTP(S). Với API bất đồng bộ hiện đại, `data(for:)` trả **`(Data, URLResponse)`** hoặc ném lỗi transport. **Nó không mặc định ném lỗi chỉ vì HTTP status là 404/500**; client phải kiểm tra `HTTPURLResponse.statusCode`.

### 5.1. Khai báo DTO theo wire format

```swift
import Foundation

struct FormDTO: Decodable, Sendable {
    let id: UUID
    let itemCode: String
    let quantity: Int
    let syncStatus: String
    let updatedAt: String
}

struct FormsPageDTO: Decodable, Sendable {
    let items: [FormDTO]
    let nextCursor: String?
}

struct InventoryForm: Sendable, Equatable, Identifiable {
    let id: UUID
    let code: String
    let quantity: Int
    let syncStatus: SyncStatus
}

enum SyncStatus: String, Sendable {
    case pending
    case synced
    case conflict
    case unknown
}

enum DomainMappingError: Error {
    case invalidQuantity
}

func toDomain(_ dto: FormDTO) throws -> InventoryForm {
    guard dto.quantity > 0 else {
        throw DomainMappingError.invalidQuantity
    }
    return InventoryForm(
        id: dto.id,
        code: dto.itemCode,
        quantity: dto.quantity,
        syncStatus: SyncStatus(rawValue: dto.syncStatus) ?? .unknown
    )
}
```

Đây là **mô hình ví dụ**: `FormDTO.updatedAt` được giữ dưới dạng `String` để tránh ngầm định date decoder, còn domain chưa dùng nó. Trong sản phẩm, parse ISO 8601 đúng hợp đồng server (fractional seconds/timezone), hoặc dùng `Date` với `dateDecodingStrategy` được cấu hình có chủ đích. Tránh gọi parse thất bại rồi âm thầm gán thời điểm hiện tại.

`unknown` là cách xử lý **một sync status chưa được client biết**. Nếu trạng thái ảnh hưởng tính toàn vẹn hoặc quyền thao tác, có thể chọn báo schema incompatibility thay vì hiển thị giá trị mặc định. Quyết định phải được mô tả trong contract.

### 5.2. API client iOS hoàn chỉnh cho danh sách

```swift
import Foundation

enum InventoryAPIError: Error {
    case invalidURL
    case unexpectedResponse
    case httpStatus(Int)
    case emptyBody
    case invalidPayload
    case transport(URLError)
    case cancelled
}

struct InventoryAPIClient {
    let baseURL: URL
    let session: URLSession

    func listForms(
        status: String,
        limit: Int,
        cursor: String? = nil
    ) async throws -> FormsPageDTO {
        guard baseURL.scheme?.lowercased() == "https",
              (1...100).contains(limit) else {
            throw InventoryAPIError.invalidURL
        }

        let resourceURL = baseURL.appendingPathComponent("forms")
        guard var components = URLComponents(
            url: resourceURL,
            resolvingAgainstBaseURL: false
        ) else {
            throw InventoryAPIError.invalidURL
        }

        var query = [
            URLQueryItem(name: "status", value: status),
            URLQueryItem(name: "limit", value: String(limit))
        ]
        if let cursor {
            query.append(URLQueryItem(name: "cursor", value: cursor))
        }
        components.queryItems = query

        guard let url = components.url else {
            throw InventoryAPIError.invalidURL
        }

        var request = URLRequest(url: url)
        request.httpMethod = "GET"
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.timeoutInterval = 20

        let received: (Data, URLResponse)
        do {
            received = try await session.data(for: request)
        } catch is CancellationError {
            throw InventoryAPIError.cancelled
        } catch let error as URLError {
            if error.code == .cancelled {
                throw InventoryAPIError.cancelled
            }
            throw InventoryAPIError.transport(error)
        }

        let (data, response) = received
        try Task.checkCancellation()
        guard let http = response as? HTTPURLResponse else {
            throw InventoryAPIError.unexpectedResponse
        }
        guard http.statusCode == 200 else {
            throw InventoryAPIError.httpStatus(http.statusCode)
        }
        guard !data.isEmpty else {
            throw InventoryAPIError.emptyBody
        }

        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        do {
            return try decoder.decode(FormsPageDTO.self, from: data)
        } catch {
            throw InventoryAPIError.invalidPayload
        }
    }
}
```

**Cách dùng:**

```swift
let api = InventoryAPIClient(
    baseURL: URL(string: "https://api.example.com/v1/")!,
    session: .shared
)

func exampleLoad() async {
    do {
        let page = try await api.listForms(status: "pending", limit: 20)
        let forms = try page.items.map(toDomain)
        print("Số phiếu đã giải mã: " + String(forms.count))
    } catch {
        // Presentation map lỗi cụ thể thành loading/error/retry state.
    }
}
```

**Giới hạn và giả định quan trọng:** base URL phải được cấu hình từ nguồn **đáng tin cậy** với path đúng (ví dụ có dấu `/` cuối `/v1/`); code không triển khai auth token, redirect policy, cache, 304 hay 204 vì endpoint danh sách này theo **hợp đồng trả 200 + JSON**. Trong ứng dụng thật, cấu hình `URLSession`/timeout/certificate policy và môi trường staging–production phải được kiểm tra; **không dùng `!` với URL sinh từ input người dùng**. Mã minh họa sử dụng `Task.checkCancellation()` và yêu cầu deployment/toolchain hỗ trợ Swift concurrency phù hợp.

### 5.3. Vì sao không decode trước khi đọc status?

Giả sử backend trả:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{"code":"invalid_quantity","message":"Quantity must be positive"}
```

Nếu client ép body trên thành `FormsPageDTO`, decoder sẽ báo thiếu trường `items`, khiến UI hiểu nhầm server trả JSON lỗi. Thứ tự đúng là:

```text
Response received
  -> HTTP status
  -> chọn expected body schema theo status
  -> decode success DTO hoặc error DTO
  -> map sang domain/presentation
```

Chỉ giải mã error body theo schema do backend cam kết, với **giới hạn kích thước**, xử lý parse lỗi an toàn và không dùng thông điệp thô của server làm lời nhắc UX nếu nó chưa được kiểm soát.

### 5.4. Decode 204, 201 và 202 theo endpoint

```swift
func decodeNoContent(_ data: Data, _ status: Int) throws {
    guard status == 204 else {
        throw InventoryAPIError.httpStatus(status)
    }
    // API contract: response 204 không có body.
    guard data.isEmpty else {
        throw InventoryAPIError.invalidPayload
    }
}
```

`decodeNoContent` là helper minh họa dùng cho endpoint thật sự định nghĩa `204`. Nếu DELETE lần hai trả `404`, **không tự coi là thành công** trừ khi nghiệp vụ yêu cầu và backend contract cho phép. Với `201`, có thể decode `CreatedFormDTO` và/hoặc đọc `Location` theo contract; với `202`, thường cần một operation ID và cơ chế kiểm tra trạng thái riêng.

## 6. iOS: gửi POST với JSON body và idempotency key

Ghi dữ liệu cần phân biệt **mã thao tác logic** với **lần gửi HTTP**. Một thao tác tạo phiếu có thể phải gửi lại sau timeout, nhưng vẫn phải dùng cùng ID để backend không tạo bản ghi trùng.

```swift
import Foundation

struct CreateFormBody: Encodable, Sendable {
    let itemCode: String
    let quantity: Int
}

struct CreatedFormDTO: Decodable, Sendable {
    let id: UUID
    let itemCode: String
    let quantity: Int
}

extension InventoryAPIClient {
    func createForm(
        body: CreateFormBody,
        operationID: UUID,
        accessToken: String
    ) async throws -> CreatedFormDTO {
        guard baseURL.scheme?.lowercased() == "https" else {
            throw InventoryAPIError.invalidURL
        }

        let url = baseURL.appendingPathComponent("forms")
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.setValue(
            "application/json",
            forHTTPHeaderField: "Content-Type"
        )
        request.setValue(
            "Bearer " + accessToken,
            forHTTPHeaderField: "Authorization"
        )
        request.setValue(
            operationID.uuidString,
            forHTTPHeaderField: "Idempotency-Key"
        )

        let encoder = JSONEncoder()
        encoder.keyEncodingStrategy = .convertToSnakeCase
        request.httpBody = try encoder.encode(body)
        request.timeoutInterval = 20

        let (data, response) = try await session.data(for: request)
        try Task.checkCancellation()

        guard let http = response as? HTTPURLResponse else {
            throw InventoryAPIError.unexpectedResponse
        }
        guard http.statusCode == 201 else {
            throw InventoryAPIError.httpStatus(http.statusCode)
        }
        guard !data.isEmpty else {
            throw InventoryAPIError.emptyBody
        }

        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        do {
            return try decoder.decode(CreatedFormDTO.self, from: data)
        } catch {
            throw InventoryAPIError.invalidPayload
        }
    }
}
```

**Giới hạn:** đoạn POST minh họa header và encoding; cần bổ sung phân loại `URLError`/cancellation tương tự GET, xử lý `401`, `409`, `422`, `429` và `5xx`, cùng quy trình quản lý token an toàn. `accessToken` chỉ được truyền từ **session provider hợp lệ**, không đưa vào analytics hoặc log. Backend **phải hỗ trợ** `Idempotency-Key`; việc client tự gửi header không bảo đảm server chống trùng.

**Không sinh `operationID` mới bên trong mỗi lần retry.** Một thao tác logic dùng cùng key và cùng payload; các thay đổi payload dưới cùng key cần có quy tắc reject/validate rõ phía backend.

### 6.1. 201 trả về khác 202

Nếu POST trả `201`, contract minh họa nói phiếu server đã được tạo và trả DTO. Nếu server chọn xử lý bất đồng bộ, có thể trả `202` với operation ID: UI phải theo dõi status, **không gắn nhãn “server đã hoàn tất”** chỉ vì nhận `202`. Một trạng thái `SavedLocally` vẫn được xác nhận ở **local database**, không phụ thuộc vào `201` từ server khi thiết kế offline-first.

## 7. Android: Kotlin, Retrofit và OkHttp

Trên Android, một stack HTTP thường gặp là **Retrofit** để khai báo endpoint có kiểu, **OkHttp** để thực hiện HTTP transport, và một **JSON converter** để ánh xạ body sang DTO. Android còn có những giải pháp khác như `HttpURLConnection`, Ktor hoặc API gốc của SDK, nhưng **lựa chọn thư viện không thay thế việc hiểu status và schema**.

### 7.1. DTO rõ kiểu với Kotlin serialization

```kotlin
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class FormDto(
    val id: String,
    @SerialName("item_code")
    val itemCode: String,
    val quantity: Int,
    @SerialName("sync_status")
    val syncStatus: String,
    @SerialName("updated_at")
    val updatedAt: String
)

@Serializable
data class FormsPageDto(
    val items: List<FormDto>,
    @SerialName("next_cursor")
    val nextCursor: String? = null
)

@Serializable
data class CreateFormBodyDto(
    @SerialName("item_code")
    val itemCode: String,
    val quantity: Int
)
```

`@SerialName` chỉ rõ JSON key, không phụ thuộc chiến lược đổi camelCase. Với Kotlin serialization, dự án phải bật **Kotlin serialization compiler plugin** và thêm runtime/converter tương ứng. Đừng trộn DTO của Gson, Moshi và Kotlin serialization mà chưa kiểm tra converter thực sự dùng kiểu nào.

### 7.2. Khai báo interface endpoint

```kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

interface InventoryApi {
    @GET("forms")
    suspend fun listForms(
        @Query("status") status: String,
        @Query("limit") limit: Int,
        @Query("cursor") cursor: String? = null
    ): Response<FormsPageDto>

    @GET("forms/{formId}")
    suspend fun getForm(
        @Path("formId") formId: String
    ): Response<FormDto>

    @POST("forms")
    suspend fun createForm(
        @Header("Authorization") authorization: String,
        @Header("Idempotency-Key") operationID: String,
        @Body body: CreateFormBodyDto
    ): Response<FormDto>
}
```

`Response<T>` cho phép đọc **`code()`**, **`isSuccessful`**, **headers** và **`body()`**. Khi chọn return type là `T` trực tiếp thay vì `Response<T>`, các HTTP lỗi có thể được ném thành `HttpException` theo hành vi Retrofit, thay vì có object Response để phân tích. Chọn một chiến lược nhất quán cho API client.

### 7.3. Tạo Retrofit client với JSON converter

```kotlin
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.TimeUnit

fun createInventoryApi(): InventoryApi {
    val json = Json {
        ignoreUnknownKeys = true
        explicitNulls = false
    }

    val client = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS)
        .build()

    return Retrofit.Builder()
        .baseUrl("https://api.example.com/v1/")
        .client(client)
        .addConverterFactory(
            json.asConverterFactory("application/json".toMediaType())
        )
        .build()
        .create(InventoryApi::class.java)
}
```

Đây là **mẫu cấu hình** yêu cầu các dependencies Retrofit, OkHttp và converter Kotlin serialization tương thích với phiên bản dự án. Tên package/API converter có thể thay đổi theo bộ thư viện đang dùng; kiểm tra tài liệu phiên bản đã khóa trước khi build. Base URL của Retrofit phải có **trailing slash** để resolve relative endpoint đúng như mong đợi. `ignoreUnknownKeys = true` giúp tương thích khi backend thêm field, **không** bỏ qua lỗi thiếu required fields hoặc sai kiểu.

**Không tạo một OkHttpClient/Retrofit mới mỗi lần composable recompose hay mỗi lần Activity đổi cấu hình.** Đặt client ở tầng network/data, inject vào repository, quản lý connection pool và timeout ở scope phù hợp.

### 7.4. Phân loại response trong Kotlin

```kotlin
import java.io.IOException
import kotlinx.coroutines.CancellationException
import retrofit2.Response

sealed interface ApiResult<out T> {
    data class Success<T>(val value: T) : ApiResult<T>
    data class HttpFailure(
        val status: Int,
        val retryAfter: String? = null
    ) : ApiResult<Nothing>
    data object EmptyBody : ApiResult<Nothing>
    data object NetworkFailure : ApiResult<Nothing>
    data object InvalidPayload : ApiResult<Nothing>
}

suspend fun loadPendingForms(
    api: InventoryApi
): ApiResult<FormsPageDto> {
    return try {
        val response: Response<FormsPageDto> = api.listForms(
            status = "pending",
            limit = 20
        )
        if (!response.isSuccessful) {
            ApiResult.HttpFailure(
                status = response.code(),
                retryAfter = response.headers()["Retry-After"]
            )
        } else if (response.code() != 200) {
            // Endpoint ví dụ chỉ hỗ trợ 200 + JSON.
            ApiResult.HttpFailure(response.code())
        } else {
            val body = response.body()
            if (body == null) {
                ApiResult.EmptyBody
            } else {
                ApiResult.Success(body)
            }
        }
    } catch (cancelled: CancellationException) {
        // Coroutine cancellation phải được lan truyền.
        throw cancelled
    } catch (network: IOException) {
        // Không suy diễn mọi IOException đều là "mất mạng".
        ApiResult.NetworkFailure
    } catch (unexpected: RuntimeException) {
        // Trong production: chỉ bắt lỗi converter được biết rõ,
        // không nuốt mọi lỗi lập trình thành InvalidPayload.
        throw unexpected
    }
}
```

**Chú ý về parsing:** khi JSON invalid hoặc converter không thể ánh xạ DTO, Retrofit có thể ném lỗi giải mã trong lúc suspend call, chứ không chỉ trả `body() == null`. `ApiResult.InvalidPayload` được khai báo để thể hiện nhánh kiến trúc; code đơn giản ở trên **chưa ánh xạ chính xác lỗi converter** vì tùy converter có loại exception khác nhau. Trong ứng dụng thật, chỉ bắt **các ngoại lệ JSON/serialization đã xác nhận** và map thành `InvalidPayload`; đừng bắt mọi `RuntimeException` rồi che một programming bug.

**Lý do phải `throw cancelled`:** `viewModelScope`/structured coroutine cancellation là điều khiển vòng đời. Nếu bắt `CancellationException` và trả `NetworkFailure`, màn hình đã đóng có thể hiện lỗi giả hoặc công việc cũ bị hiểu là retryable.

### 7.5. DTO thành domain model Kotlin

```kotlin
import java.util.UUID

enum class InventorySyncStatus {
    PENDING, SYNCED, CONFLICT, UNKNOWN
}

data class InventoryForm(
    val id: UUID,
    val code: String,
    val quantity: Int,
    val syncStatus: InventorySyncStatus
)

fun FormDto.toDomain(): InventoryForm {
    require(quantity > 0) { "Invalid quantity from API" }
    val parsedID = UUID.fromString(id)
    val status = when (syncStatus) {
        "pending" -> InventorySyncStatus.PENDING
        "synced" -> InventorySyncStatus.SYNCED
        "conflict" -> InventorySyncStatus.CONFLICT
        else -> InventorySyncStatus.UNKNOWN
    }
    return InventoryForm(
        id = parsedID,
        code = itemCode,
        quantity = quantity,
        syncStatus = status
    )
}
```

Các ngoại lệ `require`/`UUID.fromString` ở đây minh họa **domain contract bị vi phạm**; tầng repository nên chuyển chúng thành loại lỗi dữ liệu/server incompatibility phù hợp, không để UI crash. `UNKNOWN` giúp giao diện tránh nhầm trạng thái mới thành SYNCED, nhưng có thể cần bắt lỗi nếu server thay đổi semantics quan trọng.

### 7.6. Coroutines và vòng đời UI Android

Một `suspend fun` trên repository có thể được gọi trong `viewModelScope`; khi ViewModel bị hủy, job được cancel theo cấu trúc. Nếu người dùng đổi bộ lọc hoặc mở phiếu khác, còn cần chống **kết quả request cũ** ghi đè request mới.

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed interface FormsUiState {
    data object Loading : FormsUiState
    data class Content(val forms: List<InventoryForm>) : FormsUiState
    data class Failure(val message: String) : FormsUiState
}

class FormsViewModel(
    private val api: InventoryApi
) : ViewModel() {
    private val state = MutableStateFlow<FormsUiState>(FormsUiState.Loading)
    val uiState = state.asStateFlow()

    private var requestJob: Job? = null
    private var generation = 0L

    fun refreshPending() {
        requestJob?.cancel()
        val token = ++generation
        state.value = FormsUiState.Loading

        requestJob = viewModelScope.launch {
            when (val result = loadPendingForms(api)) {
                is ApiResult.Success -> {
                    val mapped = runCatching {
                        result.value.items.map { it.toDomain() }
                    }
                    if (token != generation) return@launch
                    state.value = mapped.fold(
                        onSuccess = { FormsUiState.Content(it) },
                        onFailure = {
                            FormsUiState.Failure("Dữ liệu máy chủ không hợp lệ")
                        }
                    )
                }
                is ApiResult.HttpFailure -> {
                    if (token != generation) return@launch
                    state.value = FormsUiState.Failure(
                        when (result.status) {
                            401 -> "Cần đăng nhập lại"
                            403 -> "Không có quyền truy cập"
                            429 -> "Quá nhiều yêu cầu. Hãy thử lại sau"
                            else -> "Không tải được danh sách"
                        }
                    )
                }
                else -> {
                    if (token == generation) {
                        state.value = FormsUiState.Failure(
                            "Chưa tải được dữ liệu. Hãy thử lại"
                        )
                    }
                }
            }
        }
    }
}
```

**Giới hạn ví dụ:** ViewModel minh họa UI state và `generation`, chưa inject repository, cache, auth session, locale strings hay phân loại lỗi đầy đủ. Trong production, `generation` cần được truy cập ở **một owner/dispatcher nhất quán**; `viewModelScope` mặc định phù hợp với UI dispatcher Android. Một service phía data nên tránh giữ `Activity`/view reference. Nếu có thao tác lưu cần sống qua màn hình, đó là trách nhiệm khác với `viewModelScope` dùng để tải danh sách.

## 8. Kiến trúc API client → repository → domain → UI

Một thiết kế dễ kiểm thử tách trách nhiệm:

```mermaid
flowchart LR
    UI["SwiftUI/UIKit hoặc Compose/Android Views"] --> VM["ViewModel / Presenter"]
    VM --> UC["Use case"]
    UC --> REPO["Repository"]
    REPO --> HTTP["HTTP client: URLSession / Retrofit"]
    HTTP --> API["Backend"]
    REPO --> DB["Local database / cache"]
    REPO --> MAP["DTO decode + domain validation"]
    MAP --> REPO
    REPO --> UC
```

| Lớp | Nên đảm nhiệm | Không nên làm |
|---|---|---|
| HTTP transport | URLRequest, OkHttp Call, headers, timeout, raw response | Điều hướng UI hoặc tự hiện alert |
| API client | Chọn endpoint, decode DTO, map HTTP/transport errors | Giữ tham chiếu Activity/ViewController |
| Repository | Phối hợp API, cache, DB, nguồn dữ liệu và sync | Giấu lỗi 403 bằng một mảng rỗng |
| Use case | Validation và quy tắc nghiệp vụ | Tự suy ra `Synced` chỉ vì có 200 từ một API khác |
| ViewModel/presenter | Loading/Content/Empty/Error, retry intent, state | Parse JSON trong mỗi composable/view |
| UI | Render, nhận sự kiện, accessibility, navigation | Gắn access token vào log, gọi network ở mỗi render |

Trong dự án nhỏ, không cần mỗi lớp một framework trừu tượng; nhưng **ranh giới trách nhiệm** phải đủ rõ để kiểm thử request, schema, offline và UI mà không cần khởi chạy toàn bộ app.

### 8.1. UI state không phải HTTP status

Một màn hình có thể hiển thị:

```text
Idle
Loading
Content(items, isStale)
Empty
NeedsLogin
AccessDenied
RetryableError
InvalidServerData
```

HTTP `200` + `items: []` có thể được map thành `Empty`. HTTP `200` + body sai schema là **InvalidServerData**, không phải `Empty`. Một response được cache có thể hiện `Content(items, isStale = true)` trong lúc API tải bản cập nhật; đây **không phải lỗi** nếu ứng dụng giải thích rõ dữ liệu cũ.

### 8.2. Không để UI xử lý toàn bộ status bằng một chuỗi

Anti-pattern:

```text
if status == 200: show data
else: show "Mất mạng"
```

Hãy map status sang hành động:

- `401`: khởi động refresh session hoặc hướng dẫn đăng nhập khi thích hợp.
- `403`: trạng thái không có quyền, không lộ dữ liệu protected.
- `404`: thông báo không tìm thấy bản ghi/đã xóa.
- `409`/`412`: nêu rõ cần tải lại hoặc giải quyết phiên bản xung đột.
- `422`: đặt lỗi ở từng trường biểu mẫu khi có thông tin được backend trả.
- `429`: thông báo thử lại sau, tôn trọng giới hạn.
- `5xx`: thông báo dịch vụ tạm thời gặp sự cố, retry có chọn lọc.

Không đưa thẳng `error.localizedDescription`, stack trace, SQL error hoặc JSON raw vào thông điệp hiển thị; chúng có thể chứa thông tin kỹ thuật hoặc nhạy cảm.

## 9. Giải mã JSON, null, ngày giờ và schema evolution

### 9.1. Các lỗi decode phổ biến

| Dữ liệu server trả | DTO client mong đợi | Hậu quả |
|---|---|---|
| `quantity: "12"` | `Int` | Type mismatch |
| Thiếu `item_code` | Property required `String` | Key missing |
| `next_cursor: null` | `String?` | Có thể decode đúng khi nullable |
| `id: "khong-phai-uuid"` | `UUID` | Giá trị không hợp lệ |
| JSON rỗng ở status `200` | DTO cần items | Empty body/decoding error |
| Chuỗi trạng thái mới `queued_for_review` | Enum chỉ có `pending/synced` | Decode lỗi hoặc cần unknown fallback |
| `updated_at` khác định dạng | `Date` với strategy không khớp | Decode lỗi thời gian |
| Backend thêm trường không quan trọng | DTO chỉ cần trường cũ | Có thể tương thích nếu decoder bỏ qua unknown keys |

**Không sửa bằng cách chuyển tất cả properties thành Optional.** Làm vậy có thể biến lỗi API contract thành các `nil` khó chẩn đoán trong UI. Trường **required** phải vẫn required; chỉ những trường backend thực sự cho phép thiếu/null mới nên optional.

### 9.2. Missing khác null

```json
{"items":[]}
```

khác với:

```json
{"items":null}
```

và khác với:

```json
{}
```

Nếu API quy định `items` luôn là array, kể cả không có dữ liệu thì phải trả `[]`. Bản ghi không phù hợp không nên được thay thành array rỗng ở client vì như vậy **che giấu lỗi contract**. Trường như `next_cursor` mới là ví dụ hợp lý của nullable/optional.

### 9.3. Ngày giờ và số tiền

- UTC ISO 8601 là một cách trao đổi thời điểm phổ biến; cần định nghĩa rõ timezone và fractional seconds.
- Không dùng chuỗi ngày theo locale của máy (`15/12/2026`) làm định dạng wire protocol nếu backend không có contract như vậy.
- `Date` trong Swift và `Instant`/kiểu thời điểm phù hợp trên Kotlin cần decoder có policy rõ; không tự đổi múi giờ như một bước không được kiểm soát.
- Với số tiền, tránh mô hình dùng floating point nhị phân mà không xét sai số; có thể dùng **integer minor units** hoặc decimal theo contract.
- Với lượng hàng hóa, xác định kiểu số nguyên/thập phân, miền giá trị, giới hạn overflow và đơn vị đo trước khi decode/map.

### 9.4. DTO khác domain model

Một DTO có thể chứa `status = "pending"` và `quantity = 12`. Domain model nên dùng enum có nghĩa và invariant như **số lượng dương**, không giữ chuỗi arbitrary ở mọi tầng. Việc mapping là nơi chuyển đổi, xử lý forward compatibility và phát hiện dữ liệu không hợp lệ. Nếu backend thêm một trạng thái mới, client có thể hiển thị **“Trạng thái chưa được hỗ trợ”** hoặc buộc cập nhật phiên bản tùy mức độ quan trọng.

### 9.5. Error response cũng cần contract

Một JSON lỗi giả định:

```json
{
  "code": "validation_failed",
  "message": "Input is invalid",
  "field_errors": [
    {"field": "quantity", "code": "must_be_positive"}
  ],
  "request_id": "req-demo-572"
}
```

Ứng dụng nên dùng `code` và `field_errors` để map thành thông báo đã bản địa hóa; `message` của server có thể dùng để chẩn đoán trong môi trường kiểm soát, **không nhất thiết an toàn để hiển thị nguyên văn**. Header `Content-Type: application/problem+json` cũng được dùng trong nhiều API theo một định dạng chuẩn hóa; chỉ parse khi server thực sự cam kết. Không giả định mọi `4xx` trả JSON hợp lệ; có gateway trả HTML hoặc body rỗng.

### 9.6. Giới hạn payload

Một danh sách hàng trăm nghìn phiếu trả về trong một JSON response duy nhất dễ chiếm nhiều RAM, tiêu tốn pin và gây chậm khi decode trên thiết bị. Dùng **pagination**, giới hạn `limit`, cache và streaming/file API cho nội dung lớn. Tránh ghi nguyên body vào log; dữ liệu có thể chứa thông tin khách hàng hoặc token. Khi cần báo lỗi, chỉ ghi loại status/error và correlation ID đã được kiểm soát.

## 10. Kết nối thất bại, timeout và cancellation

HTTP client cần tách các tình huống **không nhận được response** khỏi response `4xx/5xx`.

| Lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Không có mạng | Máy bật airplane mode | Hiển thị dữ liệu cache/khả năng offline, không gán 500 |
| DNS | Không resolve tên miền | Retry có giới hạn hoặc lỗi cấu hình |
| TLS/certificate | Không thiết lập được kết nối tin cậy | Không bỏ qua xác thực certificate |
| Connect timeout | Không kết nối kịp | Retry theo policy, không giả định server chưa xử lý |
| Read timeout | Server/gateway không trả dữ liệu đúng hạn | Retry chọn lọc, nhất là với request đọc |
| Cancellation | User đổi màn/ID, task bị hủy | Thường không hiện “Lỗi mạng” |
| HTTP `503` | Đã nhận response từ server | Có thể backoff theo `Retry-After` |
| HTTP `422` | Đã nhận lỗi validation | Yêu cầu sửa input, không retry tự động |

### 10.1. iOS: cancellation và kết quả đến muộn

SwiftUI `.task(id:)` giúp quản lý task tải theo destination/query; UIKit cần giữ `Task` handle theo owner. `URLSession.data(for:)` có hỗ trợ cancellation theo cơ chế Swift concurrency, nhưng API client vẫn nên kiểm tra `Task.checkCancellation()` khi cần trước khi áp kết quả.

```swift
@MainActor
final class DetailLoadingState {
    private var generation = UUID()
    private(set) var form: InventoryForm?

    func load(
        id: UUID,
        api: InventoryAPIClient
    ) async {
        let requestID = UUID()
        generation = requestID

        do {
            let page = try await api.listForms(
                status: "pending",
                limit: 20
            )
            let found = try page.items.map(toDomain).first {
                $0.id == id
            }
            try Task.checkCancellation()
            guard requestID == generation else { return }
            form = found
        } catch {
            guard requestID == generation,
                  !Task.isCancelled else { return }
            // Production: map error to typed UI state, không chỉ bỏ qua.
        }
    }
}
```

Đoạn này minh họa **request generation**, không phải implementation tối ưu màn chi tiết: sản phẩm nên gọi endpoint `GET /forms/{id}` và dùng repository/cache, không tải cả trang danh sách để tìm ID. Mục đích là chỉ ra: một response A hợp lệ nhưng **đến sau khi người dùng đã yêu cầu B** không được ghi đè state của B. `@MainActor` bảo vệ thao tác UI state, nhưng không tự giải quyết logical race sau `await`.

### 10.2. Android: đừng nuốt CancellationException

Trong Kotlin coroutines:

```kotlin
try {
    val result = api.getForm(formId)
    // Kiểm tra status và body theo endpoint.
} catch (cancelled: CancellationException) {
    throw cancelled
} catch (network: IOException) {
    // Lỗi transport. Không suy ra 500.
}
```

Khi job bị cancel do ViewModel/screen rời đi, `CancellationException` nên được lan truyền; `viewModelScope`/structured concurrency sẽ quản lý vòng đời theo API thích hợp. Với các nguồn callback/SDK không hợp tác, vẫn cần generation guard hoặc xử lý request identity trước khi áp state.

### 10.3. Timeout và việc server đã commit

Một timeout **không chứng minh** server không tạo phiếu. Ví dụ:

```text
Client POST /forms (operationID=X)
  -> Server commit phiếu
  -> Response bị đứt trên đường về
  -> Client thấy timeout
```

Nếu client tạo operation ID **mới** rồi retry, backend có thể tạo phiếu trùng. Cách xử lý đúng với lệnh ghi là **idempotency key ổn định, outbox, tra cứu trạng thái thao tác hoặc reconciliation** theo hợp đồng backend. **Cancellation của một request client cũng không rollback transaction server** đã hoàn thành.

## 11. Authentication, authorization và quản lý phiên

API client cần xác định **ai đang gửi yêu cầu** và **tài nguyên nào người đó được phép đọc hoặc sửa**. Hai khái niệm khác nhau:

- **Authentication:** xác minh danh tính/session của client, thường qua access token hoặc cơ chế được backend hỗ trợ.
- **Authorization:** kiểm tra người dùng đó có được thao tác trên **phiếu cụ thể** hay không.

Đưa một token hợp lệ vào header `Authorization` **không có nghĩa user được xem mọi `formID`**. Backend phải kiểm tra quyền trên từng tài nguyên. Điều hướng tới `FormDetail(id)`, deep link và notification đều không thể thay quyền kiểm tra server.

### 11.1. Access token và vị trí lưu trữ

Trên iOS, token/credential cần được quản lý qua cơ chế bảo mật thích hợp như **Keychain** với access controls theo yêu cầu. Trên Android, cân nhắc giải pháp secure credential storage phù hợp với Keystore/ứng dụng và chính sách nền tảng. Một số dữ liệu phiên có thể chỉ nên tồn tại trong bộ nhớ, tùy threat model.

**Không nên:**

- Hard-code bearer token vào mã nguồn hoặc file JSON trong app.
- Đưa token vào URL, vì URL dễ xuất hiện trong log, history, analytics và proxy.
- In `Authorization` vào console để debug.
- Gửi credential đến host được tạo từ input người dùng.
- Tắt TLS validation trong build release để “sửa lỗi certificate”.
- Tự tiếp tục dùng token của tài khoản A sau khi đã đăng xuất và đăng nhập B.

### 11.2. Xử lý 401 và refresh token

Một luồng phổ biến:

```mermaid
sequenceDiagram
    participant UI as UI
    participant API as API client
    participant AUTH as Session manager
    participant SV as Backend
    UI->>API: GET form X
    API->>SV: Bearer access token
    SV-->>API: 401
    API->>AUTH: Refresh session nếu được phép
    AUTH->>SV: Refresh request theo contract
    alt Refresh thành công
        SV-->>AUTH: Access token mới
        AUTH-->>API: New credential
        API->>SV: Retry request đã cho phép
        SV-->>API: 200 / 403 / status khác
        API-->>UI: Typed result
    else Refresh thất bại
        SV-->>AUTH: Denied / expired
        AUTH-->>API: NeedsLogin
        API-->>UI: Chuyển sang luồng đăng nhập
    end
```

**Các điều kiện bắt buộc thiết kế:**

1. Chỉ refresh khi backend contract cho phép; `401` có thể có ý nghĩa riêng theo cơ chế auth.
2. **Giới hạn số lần refresh**, không để request `401 → refresh → 401` lặp vô tận.
3. Khi nhiều request cùng gặp `401`, dùng cơ chế **single-flight/session owner** để tránh 20 refresh cùng lúc.
4. Không tự replay thao tác ghi không idempotent nếu không có hợp đồng bảo đảm an toàn.
5. Nếu user đã logout/đổi account trong lúc refresh, **không ghi token cũ trở lại session hiện tại**; revalidate session generation.
6. Refresh token được xử lý như bí mật; không đưa vào route, log hoặc thông điệp lỗi.

### 11.3. 403 không phải “thử refresh mãi”

Một server có thể trả `403` khi user không có quyền với một phiếu. UI phải hiển thị trạng thái **AccessDenied** hoặc hướng dẫn xin quyền phù hợp, không quay vòng request liên tục. Nếu backend muốn ẩn sự tồn tại của dữ liệu, nó có thể dùng `404` theo chính sách; client phải tuân thủ contract, không cố suy đoán nội dung bị bảo vệ.

## 12. Bảo mật kết nối và môi trường phát hành

### 12.1. HTTPS và TLS là nền tảng

HTTP truyền qua mạng không được mã hóa sẽ khiến dữ liệu dễ bị quan sát hoặc sửa đổi. Với app nghiệp vụ, **sử dụng HTTPS**, xác thực tên miền/certificate theo cơ chế tin cậy của nền tảng và tránh bypass TLS verification.

- **iOS:** App Transport Security (ATS) áp dụng chính sách truyền tải an toàn theo cấu hình app. Không thêm exception ATS rộng chỉ để gọi một endpoint HTTP trong production.
- **Android:** chính sách cleartext/network security phụ thuộc target SDK, manifest và Network Security Configuration. Hạn chế HTTP plaintext, không bật `usesCleartextTraffic=true` toàn app vô điều kiện.
- **Certificate pinning:** có thể cần trong threat model cụ thể, nhưng có rủi ro làm ứng dụng mất kết nối khi chứng chỉ/khóa thay đổi; cần kế hoạch rotation/fallback có kiểm soát. Không triển khai pinning bằng cách chấp nhận mọi certificate.
- **Redirect:** kiểm tra host chuyển hướng và việc giữ hoặc loại bỏ header auth; không tự forward bearer token sang domain ngoài allowlist.

### 12.2. Staging và production phải tách cấu hình

| Thành phần | Staging | Production |
|---|---|---|
| Base URL | Domain staging do tổ chức sở hữu | Domain production do tổ chức sở hữu |
| Credentials | Token thuộc môi trường staging | Token thuộc production |
| Logging | Chỉ metadata có kiểm soát phục vụ debug | Tối thiểu hóa, tuân thủ quyền riêng tư |
| Signing/capability | Cấu hình phù hợp build kiểm thử | Cấu hình phân phối thật |
| TLS trust | Trust chuẩn, debug exception nếu có phải giới hạn | Không bypass verification |
| Server data | Dữ liệu thử | Dữ liệu người dùng thật |

Đừng dùng một toggle UI hoặc query parameter do user kiểm soát để đổi sang **host tùy ý** kèm token production. Môi trường nên được cấu hình ở composition root/build pipeline với kiểm soát phát hành phù hợp.

### 12.3. Giới hạn dữ liệu trong telemetry

Khi cần đo request latency và lỗi, log những thứ **tối thiểu**:

```text
request_category = list_forms
method = GET
status_class = 5xx
latency_ms = 840
correlation_id = req-demo-572
retry_count = 1
```

Các con số là ví dụ. Không log raw token, cookie, URL chứa query nhạy cảm, toàn bộ request body, file ảnh, địa chỉ hoặc thông tin cá nhân. Đừng lấy `response.debugDescription` rồi tự động tải lên analytics. Nếu cần request ID để điều tra, phải đảm bảo server/client dùng một ID có vòng đời và định dạng rõ.

## 13. Phân trang: đừng tải tất cả dữ liệu trong một lần

Một danh sách phiếu có thể tăng theo thời gian. Tải một response chứa hàng trăm nghìn bản ghi làm tăng RAM, dung lượng dữ liệu, thời gian decode và pin tiêu thụ. **Pagination** chia kết quả thành nhiều phần và chỉ tải khi cần.

### 13.1. Offset và cursor pagination

| Cách | Request minh họa | Ưu điểm | Rủi ro |
|---|---|---|---|
| Offset | `?limit=20&offset=40` | Dễ hiểu | Có thể bỏ/trùng item khi dữ liệu bị chèn/xóa |
| Page number | `?page=3&page_size=20` | Thuận UI trang | Cần tổng số/thứ tự, dữ liệu dễ biến động |
| Cursor | `?limit=20&cursor=ey...` | Hợp với danh sách thay đổi, tùy contract | Cursor opaque, cần handle hết hạn/restart |

Với cursor API, **không giải mã/sửa cursor tùy ý**; đó là token phân trang do server định nghĩa, không phải credential đăng nhập. Nó vẫn có thể tiết lộ thông tin kỹ thuật nếu log tùy tiện, nên giữ trong state cần thiết và không chia sẻ không kiểm soát.

### 13.2. Response paging và bảo vệ danh sách

Backend minh họa:

```json
{
  "items": [
    {
      "id": "d06bfe9f-08b3-487b-9cc3-3af3d1ed4891",
      "item_code": "SP-002",
      "quantity": 5,
      "sync_status": "synced",
      "updated_at": "2026-12-01T11:00:00Z"
    }
  ],
  "next_cursor": "opaque-page-token"
}
```

**Quy tắc client:**

1. Chỉ có **một loadMore hợp lệ** cho cùng cursor hoặc có cơ chế deduplicate rõ.
2. Dùng **stable IDs**, không dùng index làm identity.
3. Nếu bộ lọc hoặc query đổi, reset paging state và bỏ qua response thuộc query cũ.
4. Dùng `next_cursor` mới từ server; không tự tăng chuỗi cursor.
5. Khi không còn cursor tiếp, hiển thị trạng thái đã hết dữ liệu.
6. Nếu request trang sau lỗi, giữ trang đã tải, cho retry **cùng cursor**.
7. Backend phải định nghĩa snapshot/ordering; client không thể tự bảo đảm không trùng hoặc thiếu nếu order biến động ngoài contract.

### 13.3. Mã giả state machine tải thêm

```text
PageState:
    itemsByID
    nextCursor
    loadingCursor?
    currentQueryToken
    error?

OnLoadMore:
    if nextCursor == null OR loadingCursor != null: return
    requestedCursor = nextCursor
    queryToken = currentQueryToken
    set loadingCursor
    request page(query, requestedCursor)
    on response:
        if queryToken != currentQueryToken: ignore stale response
        if success:
            merge items by stable ID
            nextCursor = response.nextCursor
        else:
            keep loaded items and show retry
        clear loadingCursor only for matching request
```

Việc chống trùng bằng ID có thể giúp UI ổn định, **không tự chữa được lỗi thiếu item** khi server đổi thứ tự paging; cần quy ước sort key/cursor theo contract.

## 14. HTTP caching, ETag và conditional request

Caching có thể giảm request và giúp UX nhanh hơn, đặc biệt với thiết bị di động. Nhưng cache phải có **policy rõ về thời gian sống, quyền truy cập và dữ liệu nhạy cảm**.

### 14.1. Hai loại cache

- **HTTP cache:** dựa trên headers như `Cache-Control`, `ETag`, `Last-Modified` và cache policy của HTTP stack.
- **Application cache/database:** lưu dữ liệu nghiệp vụ để đọc offline, biết record ID, phiên bản, sync status và quyền truy cập; thường là nguồn chân lý cục bộ.

Không mặc định rằng response HTTP cached có thể thay database offline-first. HTTP cache có thể bị xóa, không có transaction cho outbox và không diễn tả đầy đủ các bản ghi người dùng đang chỉnh sửa.

### 14.2. If-None-Match và 304

```http
GET /v1/forms/8f8e47cb-3289-4781-8308-30ff03fb4212 HTTP/1.1
Host: api.example.com
If-None-Match: "rev-17"
```

Backend có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "rev-17"
```

**`304` không chứa JSON mới**. Nếu ứng dụng có representation hợp lệ của `rev-17` trong cache, có thể dùng nó theo cache policy. Nếu cache bị mất nhưng client vẫn gửi conditional request lỗi thiết kế, cần tải lại **không điều kiện** hoặc thực hiện cơ chế recover phù hợp. Đừng decode `304` thành DTO trống rồi xóa dữ liệu cũ.

### 14.3. Cache-Control và dữ liệu đăng nhập

Response có thể dùng những chính sách như `no-store`, `private`, `max-age` hoặc `must-revalidate` theo semantics HTTP. Dữ liệu thuộc tài khoản A không được vô tình hiển thị cho tài khoản B chỉ vì URI giống nhau trong cache. Khi logout/đổi account, phải **cô lập hoặc xóa dữ liệu cached nhạy cảm theo chính sách**, bao gồm database/offline records, image cache và trạng thái UI liên quan.

Không tự override `Cache-Control: no-store` của server để “có offline” mà chưa có quyền và thiết kế dữ liệu hợp lệ. **Offline-first cache** cần privacy/retention/authorization riêng.

### 14.4. Last-Modified và ngày giờ

`If-Modified-Since`/`Last-Modified` cũng hỗ trợ conditional requests. Khi cập nhật có cạnh tranh, **ETag + If-Match** hoặc revision token có thể chính xác hơn trong nhiều contract. Chỉ sử dụng timestamp để giải quyết xung đột khi backend định nghĩa rõ độ phân giải, timezone, đồng hồ và thứ tự thay đổi; đừng suy diễn “giờ trên điện thoại mới hơn thì ghi đè server”.

## 15. Optimistic concurrency: 409, 412 và If-Match

Hai nhân viên có thể mở cùng một phiếu, cùng sửa số lượng rồi bấm Lưu. Nếu request thứ hai ghi đè request thứ nhất mà không kiểm tra version, dữ liệu có thể bị mất.

```mermaid
sequenceDiagram
    participant A as Thiết bị A
    participant B as Thiết bị B
    participant S as Backend
    A->>S: GET form X
    S-->>A: 200 + ETag "rev-7"
    B->>S: GET form X
    S-->>B: 200 + ETag "rev-7"
    A->>S: PATCH X + If-Match "rev-7"
    S-->>A: 200 + ETag "rev-8"
    B->>S: PATCH X + If-Match "rev-7"
    S-->>B: 412 Precondition Failed
    B->>S: GET X
    S-->>B: 200 + dữ liệu rev-8
```

Thiết bị B cần hỏi người dùng cách xử lý khác biệt, merge theo quy tắc nghiệp vụ hoặc tải lại trước khi lưu, không tự lặp `PATCH` vô hạn với version cũ. `409` cũng được dùng cho conflict theo API contract; `412` gắn trực tiếp với precondition failure khi header điều kiện không đạt.

### 15.1. If-Match chỉ hiệu quả khi server thực thi

```http
PATCH /v1/forms/8f8e47cb-3289-4781-8308-30ff03fb4212 HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "rev-7"

{"quantity":13}
```

Nếu server bỏ qua `If-Match`, client tự gửi header cũng không ngăn lost update. Backend phải thực hiện kiểm tra version cùng transaction cập nhật dữ liệu. Không lấy optimistic concurrency token để thay thế auth; `If-Match` kiểm tra **version**, không kiểm tra quyền đọc/sửa.

### 15.2. Lỗi 422 nên trả về từng trường

Nếu server trả `422` với `field_errors` cho `quantity`, UI nên liên kết thông báo với trường tương ứng, đảm bảo người dùng có thể focus và cuộn tới lỗi khi bàn phím hiện. Đừng chuyển toàn bộ validation error thành một snackbar biến mất sau 2 giây mà không còn cách xem lại, nhất là với TalkBack/VoiceOver.

## 16. Retry, rate limiting và hiệu năng mạng

### 16.1. Quy tắc retry

Một retry policy cần xác định:

| Điều kiện | Retry? | Lưu ý |
|---|---|---|
| GET gặp lỗi kết nối tạm | Có thể | Backoff + giới hạn + cancellation |
| GET trả 503 | Có thể | Xét `Retry-After` |
| GET trả 401 | Không retry mù | Refresh một lần khi được phép |
| GET trả 403/404 | Thường không tự retry | Quyền/bản ghi không tồn tại |
| POST tạo phiếu mất ACK | Có thể với idempotency | **Cùng operation ID**, backend hỗ trợ |
| POST `422` validation | Không | Người dùng cần sửa dữ liệu |
| PATCH `412` | Không tự ghi đè | Resolve conflict/version |
| Client task bị cancel | Thường không | Không biến cancel thành lỗi mạng để retry |

### 16.2. Backoff theo cấp số nhân với jitter

Ví dụ policy có thể dùng khoảng chờ cơ sở **0,5 giây**, sau đó tăng theo cấp số nhân đến một trần (chẳng hạn 30 giây), cộng jitter để tránh hàng nghìn thiết bị retry đồng thời. Đây là **tham số minh họa**, phải điều chỉnh theo backend, loại request và pin/mạng thiết bị.

```text
attempt 0: chờ 0 giây
attempt 1: khoảng 0,5 giây + jitter
attempt 2: khoảng 1 giây + jitter
attempt 3: khoảng 2 giây + jitter
stop: đã quá số lần hoặc cancellation
```

Không retry vô hạn ngay trong screen task; điều đó làm tăng pin, tạo load server và khiến người dùng không biết khi nào có thể thử lại. Với đồng bộ nền, lưu **số lần thử, thời điểm thử lại và operation ID** trong hệ thống có khả năng phục hồi theo policy; không dựa vào biến RAM của ViewController.

### 16.3. Retry-After

Server có thể gửi `Retry-After` ở dạng **delay seconds** hoặc **HTTP date**. Client phải parse cả định dạng theo contract/giao thức, giới hạn giá trị hợp lý và kết hợp cancellation; không giả định `Retry-After` luôn là integer. Mã `429` thường liên quan giới hạn request, nhưng rate limit policy có thể còn nằm trong các headers hoặc response khác tùy backend.

### 16.4. Hạn chế request thừa

- **Debounce** search để không gửi request cho mỗi phím gõ.
- **Cancel** request không còn cần cho UI, đồng thời có generation token chống stale result.
- **Coalesce** những request GET giống nhau khi sản phẩm cần và quyền truy cập cùng scope.
- **Pagination** cho danh sách dài, stable IDs cho kết quả.
- **Cache/revalidate** dữ liệu đọc hợp lệ, tránh tải lại mọi lần xoay màn.
- **Compress** body lớn khi server/client hỗ trợ và Content-Encoding đúng; HTTP stack thường xử lý decompression.
- **Đo latency** từng stage và số lượng request, nhưng không log thông tin nhạy cảm.

Một thay đổi bố cục từ một pane sang hai pane không phải lý do tự tải lại mọi bản ghi nếu repository đã có dữ liệu hợp lệ; hãy gắn request vào **lifecycle và identity của dữ liệu**, không gắn vào `body` SwiftUI hoặc composable mỗi lần render.

## 17. Offline-first: HTTP là đường đồng bộ, database là nơi giữ dữ liệu

Một ứng dụng kiểm kê có thể phải hoạt động khi **không có Internet**. Khi bấm Lưu, nếu chỉ thực hiện POST rồi đợi `201`, người dùng sẽ không tạo được phiếu trong kho không có sóng. Một chiến lược offline-first dùng **local database + outbox** để tách thao tác lưu khỏi thời điểm mạng khả dụng.

### 17.1. Luồng đúng khi lưu phiếu

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as UI Form
    participant UC as Save use case
    participant DB as Local DB + Outbox
    participant W as Sync worker/service
    participant S as Backend
    U->>UI: Bấm Lưu
    UI->>UC: Save(snapshot draft)
    UC->>UC: Validation
    UC->>DB: Atomic transaction: form + operationID
    DB-->>UC: Commit thành công
    UC-->>UI: SavedLocally(formID)
    UI-->>U: Đã lưu trên thiết bị — Chờ đồng bộ
    Note over UI,DB: Màn hình có thể đóng; dữ liệu vẫn còn
    W->>DB: Lấy pending operation khi được chạy
    W->>S: POST /forms + Idempotency-Key
    alt Server đã tạo phiếu
        S-->>W: 201 + server form ID
        W->>DB: Cập nhật mapping và SYNCED
    else Server đã nhận nhưng ACK mất
        W->>DB: Giữ PENDING để retry cùng operationID
    else Conflict hoặc validation
        S-->>W: 409 / 422
        W->>DB: Ghi NeedsAttention theo contract
    end
```

**Atomic transaction** nghĩa ghi phiếu và thao tác outbox phải cùng thành công hoặc cùng rollback trong cơ chế lưu trữ thực được chọn. Không gọi hai nơi lưu không liên quan rồi giả định chúng atomic. Khi backend tạo server ID khác local ID, repository quản lý **mapping**; route UI nên dùng local ID ổn định, tránh thay identity màn hình khi đồng bộ.

### 17.2. State phải chính xác

| Hậu điều kiện thực tế | UI state đúng | Không nên hiển thị |
|---|---|---|
| Input sai | Validation errors | Lỗi mạng |
| Local transaction thất bại | NotSaved | SavedLocally |
| Local transaction đã commit | SavedLocally/PendingSync | Synced |
| Server ACK theo contract | Synced | PendingSync mãi mãi |
| Timeout sau gửi POST | Pending/UnknownRemoteOutcome | “Chắc chắn server chưa tạo” |
| Server `409` hoặc `422` | NeedsAttention/Conflict | Retry vô hạn |
| Không có mạng nhưng còn local data | OfflineContent | Empty như chưa từng có phiếu |

### 17.3. Background execution có giới hạn

Android có `WorkManager` cho những công việc có thể lập lịch bền vững và chạy theo điều kiện; iOS có những cơ chế như `BGTaskScheduler` hoặc background transfer phù hợp loại tác vụ. **Không API nào ở đây bảo đảm POST sẽ hoàn thành đúng thời điểm người dùng đóng màn**, hay cứ chạy sau mọi trường hợp force-stop/force-quit.

Thiết kế đúng cần:

1. Lưu outbox trước khi UI báo thành công cục bộ.
2. Mỗi thao tác có ID ổn định và payload/revision cần thiết.
3. Worker đọc dữ liệu chờ khi hệ điều hành cho phép chạy.
4. Retry có backoff/cancellation theo policy.
5. Backend thực thi idempotency hoặc reconciliation.
6. App đọc lại trạng thái từ DB khi khởi động, không phụ thuộc callback đã mất.

### 17.4. Tránh gửi lại thao tác trong khi màn hình resize

Một anti-pattern là chạy `POST` trong `body` SwiftUI, `@Composable` hoặc `viewDidLayoutSubviews`; chúng có thể chạy nhiều lần do thay state, xoay hoặc thay đổi kích thước. **HTTP side effect phải gắn với sự kiện nghiệp vụ và owner có lifecycle**, không gắn với một lần hệ thống bố trí giao diện.

## 18. Khi body không phải JSON: file, ảnh và dữ liệu lớn

Nhiều API phục vụ ứng dụng di động trả JSON, nhưng file ảnh, PDF, video hoặc các gói đồng bộ lớn cần **chiến lược truyền tải khác**. Không nên đọc toàn bộ video vào một `Data`/byte array chỉ để lưu xuống tệp.

### 18.1. Content-Type và body binary

| Trường hợp | Media type thường gặp | Cách xử lý |
|---|---|---|
| JSON API | `application/json` | Decode DTO |
| Error chuẩn hóa khi backend hỗ trợ | `application/problem+json` | Decode error DTO |
| Ảnh JPEG | `image/jpeg` | Decode ảnh/cache kích thước phù hợp |
| PDF | `application/pdf` | Ghi tệp và mở bằng viewer phù hợp |
| Upload nhiều thành phần | `multipart/form-data` | Boundary và phần dữ liệu theo contract |
| Tải một phần file | `206 Partial Content` | Xử lý range, `Content-Range` và resume |
| Streaming events | `text/event-stream` nếu API hỗ trợ SSE | Event parser, reconnect policy |

Một response `200` chứa `application/pdf` không thể decode thành JSON DTO. Client phải dựa trên **endpoint contract**, status và media type; không thử JSONParser cho mọi body. Với file tải về, cần xác định nơi lưu và quyền truy cập phù hợp, dung lượng giới hạn và kiểm tra nội dung trước khi mở.

### 18.2. iOS và Android khi tải file

Trên iOS, `URLSession.download(for:)` phù hợp để nhận file tạm thay vì giữ toàn bộ body trong memory, còn background `URLSession` có semantics riêng cho transfer được hệ thống hỗ trợ. Trên Android, OkHttp có thể đọc response body dưới dạng stream và ghi tệp với cleanup đúng. **Không gọi network hoặc đọc file lớn trên main thread**.

Với upload multipart, client/server phải thống nhất field names, MIME type, size limit, auth và request retry policy. Không tự tạo `Idempotency-Key` mới mỗi lần upload cùng một thao tác tạo phiếu; nếu server không có cơ chế resume/chunking, retry có thể gửi lại toàn bộ file và tiêu tốn dữ liệu/pin.

### 18.3. Header và Content-Encoding

`Content-Type` cho biết **dạng dữ liệu**, còn `Content-Encoding` mô tả cách representation được mã hóa để truyền, chẳng hạn compression khi được thương lượng. HTTP client có thể tự giải nén theo implementation; đừng giải nén thêm lần nữa chỉ vì thấy response có tên file `.gz`. Khi kiểm tra checksum/tính toàn vẹn file, phải xác định checksum áp dụng **trên bytes truyền đi hay nội dung đã decode** theo contract.

## 19. Kiểm thử HTTP: từ parser thuần tới kết nối trên thiết bị

### 19.1. Ma trận kiểm thử

| Mã | Đầu vào / sự kiện | Kết quả cần chứng minh |
|---|---|---|
| HTTP-01 | GET danh sách, status 200, JSON đúng | Decode DTO, map domain, UI Content |
| HTTP-02 | GET 200, `items: []` | UI Empty, không báo network error |
| HTTP-03 | GET 200, JSON sai cú pháp | InvalidPayload, không crash |
| HTTP-04 | GET 200, JSON sai kiểu `quantity` | Decode/type error rõ |
| HTTP-05 | GET 200, `quantity = -3` | Domain validation từ chối |
| HTTP-06 | GET 200, JSON thêm field mới không quan trọng | Tương thích theo decoder policy |
| HTTP-07 | GET 200, thiếu required `items` | Không âm thầm thay thành `[]` |
| HTTP-08 | GET 200, `next_cursor = null` | Hết trang, không loadMore tiếp |
| HTTP-09 | GET 200, cursor tiếp theo hợp lệ | Lần tiếp theo dùng đúng cursor |
| HTTP-10 | Query có khoảng trắng, dấu và `&` | URL query được encode đúng |
| HTTP-11 | GET 401 | Auth flow, refresh có giới hạn |
| HTTP-12 | GET 403 | AccessDenied, không lộ protected data |
| HTTP-13 | GET 404 | NotFound/fallback an toàn |
| HTTP-14 | POST 201 | Decode ID/Location theo contract |
| HTTP-15 | POST 202 | Accepted, không tự báo Synced |
| HTTP-16 | DELETE 204 body rỗng | Hoàn tất mà không decode DTO |
| HTTP-17 | GET conditional 304 có cache | Dùng representation đã xác minh |
| HTTP-18 | GET conditional 304 nhưng cache mất | Recover bằng request đầy đủ, không trả Empty |
| HTTP-19 | PATCH If-Match version cũ trả 412 | Không ghi đè, hiện conflict |
| HTTP-20 | Server trả 409 | Trạng thái giải quyết xung đột |
| HTTP-21 | POST 422 field errors | Mapping lỗi từng trường, không retry |
| HTTP-22 | Server trả 429 Retry-After | Parse và chờ theo giới hạn policy |
| HTTP-23 | GET trả 503 | Retry có backoff/số lần giới hạn |
| HTTP-24 | Offline/DNS/TLS failure | Nhánh transport, không gán status 500 |
| HTTP-25 | Hủy request khi rời màn | Không hiện lỗi mạng do cancellation |
| HTTP-26 | Search A trả sau search B | Kết quả B không bị ghi đè |
| HTTP-27 | Backend tạo phiếu, ACK mất | Retry cùng operation ID, một server record |
| HTTP-28 | Local DB commit rồi app bị kill | Phiếu/outbox còn khi mở lại |
| HTTP-29 | Logout khi response cũ tới | Không hiển thị data của account cũ |
| HTTP-30 | Redirect tới host ngoài | Không forward credential trái policy |
| HTTP-31 | Server trả Content-Type HTML thay JSON | InvalidResponse, không leak HTML thô |
| HTTP-32 | Tải file lớn | Không giữ toàn bộ file trên heap khi không cần |
| HTTP-33 | iPad/Android split screen đổi layout | Không tự phát request/POST vì re-render |
| HTTP-34 | Bản Release staging/production | Đúng host, TLS, permissions và token scope |
| HTTP-35 | Rate limit kéo dài | Không retry vô hạn, dùng UX và backoff phù hợp |
| HTTP-36 | Cursor stale sau đổi filter | Không ghép trang sai query |

### 19.2. Unit test Swift cho JSONDecoder

```swift
import XCTest
import Foundation

final class FormDecodingTests: XCTestCase {
    func testSnakeCasePageDecoding() throws {
        let json = """
        {
          "items": [{
            "id": "8f8e47cb-3289-4781-8308-30ff03fb4212",
            "item_code": "SP-001",
            "quantity": 12,
            "sync_status": "pending",
            "updated_at": "2026-12-01T10:30:00Z"
          }],
          "next_cursor": null
        }
        """.data(using: .utf8)!

        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        let page = try decoder.decode(FormsPageDTO.self, from: json)

        XCTAssertEqual(page.items.count, 1)
        XCTAssertEqual(page.items[0].itemCode, "SP-001")
        XCTAssertNil(page.nextCursor)
    }

    func testDomainRejectsNegativeQuantity() throws {
        let dto = FormDTO(
            id: UUID(),
            itemCode: "SP-002",
            quantity: -3,
            syncStatus: "pending",
            updatedAt: "2026-12-01T10:30:00Z"
        )
        XCTAssertThrowsError(try toDomain(dto))
    }
}
```

Mẫu là mã XCTest trong **test target**, dùng DTO/domain mapping đã định nghĩa ở mục 5; không cần gọi backend thật. Dấu `!` ở `.data(using: .utf8)!` chỉ dành cho **literal tĩnh trong test**, không áp dụng cho dữ liệu người dùng/runtime. Test nên bổ sung JSON missing key, wrong type, unknown status và null, nhất là khi contract có nhiều field tùy chọn.

### 19.3. Unit test Kotlin cho DTO

```kotlin
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class FormDtoTests {
    private val json = Json { ignoreUnknownKeys = true }

    @Test
    fun decodesPageWithSnakeCaseKeys() {
        val body = """
            {
              "items": [{
                "id": "8f8e47cb-3289-4781-8308-30ff03fb4212",
                "item_code": "SP-001",
                "quantity": 12,
                "sync_status": "synced",
                "updated_at": "2026-12-01T10:30:00Z"
              }],
              "next_cursor": null
            }
        """.trimIndent()

        val page = json.decodeFromString<FormsPageDto>(body)
        assertEquals(1, page.items.size)
        assertEquals("SP-001", page.items[0].itemCode)
        assertNull(page.nextCursor)
    }
}
```

Mẫu test cần Kotlin serialization plugin/runtime và test dependencies; không cần emulator vì decode là hàm thuần. Khi testing Retrofit/OkHttp request thật, cần test tích hợp với fake server để kiểm tra method, path, query, headers và status handling.

### 19.4. Stub HTTP response thay vì gọi backend production

Để kiểm thử HTTP:

- **iOS:** có thể inject `URLSession` với một `URLProtocol` stub/test protocol class, trả `HTTPURLResponse` và `Data` có kiểm soát. Test phải thread-safe và dọn mock state; không dùng URLProtocol toàn cục làm rò state giữa test cases.
- **Android:** có thể dùng `MockWebServer` của OkHttp trong integration test để phát response `200`, `401`, `422`, `503`, delay/timeout, xem lại request method/path/header/body. Với suspend functions, dùng coroutine test APIs phù hợp.
- **Contract:** dùng OpenAPI/schema hoặc consumer–provider contract tests để xác minh backend có thực sự trả required keys, statuses và media types theo mô tả.
- **E2E/device:** kiểm tra TLS, auth session, captive portal, airplane mode, mạng yếu, app lifecycle và kênh phát hành.

**Không chỉ test status 200.** Một client có thể vượt qua happy path nhưng thất bại nghiêm trọng khi `204`, `304`, JSON sai, timeout sau commit hoặc token hết hạn trong lúc request đang chờ.

### 19.5. Kiểm thử thứ tự response và task cancellation

Ví dụ:

```text
T0: user tìm "SP"
T1: request A bắt đầu
T2: user đổi sang "SP-001"
T3: request B bắt đầu, A bị yêu cầu hủy
T4: B trả 200 với kết quả mới, UI render B
T5: A trả 200 muộn từ fake server

Kỳ vọng:
    UI vẫn hiển thị B.
    Không thêm kết quả A vào danh sách của B.
    Không hiện banner lỗi khi A bị cancel.
```

Để test đáng tin, fake HTTP client nên cho phép **điều khiển completion A/B** bằng synchronization rõ, không chèn `sleep(300ms)` để hy vọng trúng race. Token/generation của request giúp ngăn lỗi logic ngay cả khi network stack không dừng request cũ tức thì.

## 20. Bài thực hành: xây client HTTP cho phiếu kiểm kê

### Dữ kiện và hợp đồng bài toán

Đội phát triển ứng dụng **Kiểm Kê Nhanh** phải xây API client cho Android và iOS:

- Base URL: `https://api.example.com/v1/` (chỉ minh họa).
- `GET /forms?status=pending&limit=20` trả **`200`** với `FormsPageDTO`, có `items` và `next_cursor`.
- `POST /forms` gửi JSON `{"item_code":"SP-001","quantity":12}` và header `Idempotency-Key`, thành công trả **`201`** với ID phiếu server.
- `PATCH /forms/{formID}` hỗ trợ `If-Match` và có thể trả **`412`** khi revision cũ.
- Request protected cần `Authorization: Bearer ...`; backend có thể trả **`401`**, **`403`**.
- Input sai trả **`422`** với `field_errors`.
- Quá nhiều request trả **`429`** có thể kèm `Retry-After`.
- Người dùng có thể mất mạng; khi bấm Lưu, phiếu phải được **commit trên máy cùng outbox** trước khi UI báo `SavedLocally`.
- Đồng bộ retry có thể gặp **ACK bị mất dù server đã tạo phiếu**.

### Tình huống cần phân tích

| Tình huống | Dữ liệu nhận được | Câu hỏi |
|---|---|---|
| A | `200` + JSON có `items: []` | UI là Empty hay Error? |
| B | `200` + `{"items": null}` | Có được thay thành danh sách rỗng không? |
| C | `401` sau khi token hết hạn | Khi nào refresh, khi nào yêu cầu login? |
| D | `403` khi mở ID của người khác | Client có nên thử lại hoặc hiển thị nội dung cache protected? |
| E | `204` sau DELETE | Có nên gọi JSONDecoder để lấy `FormDTO` không? |
| F | `304` nhưng local cache đã mất | Lấy body từ đâu? |
| G | `422` với lỗi `quantity` | UI dẫn người dùng tới trường nào? |
| H | `429` + `Retry-After: 5` | Có nên retry ngay? |
| I | `412` do `If-Match: "rev-7"` đã cũ | Có được ghi đè bản mới không? |
| J | POST với operation ID X: server đã commit nhưng client timeout | Retry gửi key gì, trạng thái local là gì? |
| K | Search A trả sau search B | Kết quả nào được quyền cập nhật UI? |
| L | HTTP `200` body có `quantity: -3` | Decode thành Int thành công đã đủ để chấp nhận chưa? |

### Yêu cầu thực hiện

1. Vẽ sơ đồ **UI → Repository → HTTP Client → Backend**, nêu ranh giới giữa transport, status, DTO, domain và UI state.
2. Viết hàm dựng GET URL **an toàn** với query `status`, `limit`, `cursor`; kiểm thử từ khóa chứa `&` và khoảng trắng.
3. Dùng **Swift URLSession** để gửi GET; kiểm tra status trước decode; triển khai decode với `JSONDecoder` và mapping domain.
4. Dùng **Retrofit + Kotlin serialization** để khai báo GET/POST; phân biệt `Response<T>`, HTTP failure, exception transport và cancellation.
5. Thiết kế cách map `401/403/404/409/412/422/429/5xx` sang trạng thái UI có ý nghĩa; không hiển thị raw server error.
6. Viết request POST có **một operation ID ổn định** và mô tả điều kiện backend cần đáp ứng để idempotency có hiệu lực.
7. Định nghĩa `next_cursor`, trạng thái loadingMore và cách tránh response cũ sau khi người dùng đổi filter.
8. Dựng tình huống `If-None-Match` nhận `304`; xác định chính sách khi cache hit và cache miss.
9. Thiết kế local transaction **phiếu + outbox** cùng một đơn vị commit; phân biệt `SavedLocally`, `PendingSync` và `Synced`.
10. Đề xuất **ba unit tests**, **ba integration tests** và **sáu UI/device tests**, bao phủ JSON lỗi, status, mất mạng, logout, cancellation, mất ACK và process death.

### Gợi ý tự đối chiếu

**Cách phân loại:** A = Empty đúng hợp đồng; B = InvalidPayload vì `items` phải là array; C = refresh theo policy, không vô hạn; D = AccessDenied và xóa/cô lập dữ liệu cache protected; E = NoContent, không decode; F = gửi lại GET không điều kiện/recover; G = hiển thị lỗi và focus/reveal Số lượng; H = tôn trọng `Retry-After`, giới hạn retry; I = conflict cần revalidate/merge; J = local vẫn Pending/UnknownRemoteOutcome, retry **cùng X**; K = chỉ kết quả B mới nhất được phép cập nhật; L = domain validation từ chối số lượng âm.

**Một cấu trúc phù hợp:**

```text
InventoryScreen / Editor
    -> ViewModel: Loading / Content / Empty / Error
    -> UseCase: load forms, validate and save draft
    -> InventoryRepository:
         GET from API / local cache
         DTO decode -> domain mapping
         atomic local save + outbox
    -> API Client:
         URL + method + query + headers + body
         HTTP status + content type
         decode success DTO / error DTO
         transport failures / cancellation
    -> Backend: authentication, authorization, idempotency
```

**Kiểm thử tối thiểu gợi ý:** unit test JSON snake_case và missing required field; unit test domain `quantity > 0`; unit test status mapping; integration test fake server `422`, `204`, `304`; integration test local transaction và ACK mất; device/UI tests cho offline/reopen, logout giữa request, query đổi nhanh, bàn phím/validation, Android split-screen/iPad resize, TLS/credentials release. Không cần API thật để kiểm thử phần lớn parser và state.

## 21. Checklist trước khi phát hành và kết luận

Trước khi đánh dấu một HTTP integration đã hoàn chỉnh, hãy kiểm tra:

1. **Endpoint contract rõ:** method, path, query, headers, body, status codes, schema, permissions đã được thống nhất?
2. **URL đúng:** path/query được encode, host đáng tin, không nhét bí mật vào URI?
3. **TLS an toàn:** HTTPS và certificate validation hoạt động trong bản Release, không còn bypass thử nghiệm?
4. **HTTP status được kiểm tra trước decode:** không nhầm `204`/`304`/`202` với body JSON thành công?
5. **DTO phản ánh wire schema:** required/optional/null đúng, ngày giờ và kiểu số được định nghĩa?
6. **Domain mapping có validation:** dữ liệu hợp kiểu nhưng sai quy tắc không đi thẳng vào UI/DB?
7. **Lỗi có kiểu:** transport, HTTP, decoding, business validation và cancellation được phân biệt?
8. **Authorization đúng:** `401` có refresh/login policy; `403` không lộ dữ liệu của người khác?
9. **Không nuốt cancellation:** task cũ bị hủy không ghi đè kết quả mới hoặc báo lỗi giả?
10. **Retry hữu hạn:** chỉ retry những lỗi/request phù hợp, có backoff/jitter và `Retry-After` khi cần?
11. **Write idempotency đúng:** operation ID được giữ ổn định, backend hỗ trợ chống duplicate?
12. **Pagination/caching đúng:** cursor, ETag, `304`, cache miss và đổi filter được xử lý?
13. **Offline thật:** local transaction ghi form + outbox trước khi UI báo SavedLocally?
14. **Báo trạng thái trung thực:** `PendingSync` không bị hiện thành `Synced` trước server ACK?
15. **Giới hạn dữ liệu:** page size, response/file sizes và streaming phù hợp RAM/pin thiết bị?
16. **Telemetry an toàn:** không log token, raw body, URL nhạy cảm hoặc dữ liệu người dùng?
17. **Đã có test:** success, empty, unauthorized, forbidden, invalid JSON, rate limit, timeout, stale response, offline/retry và phát hành staging–production?

**Điểm cần nhớ:** Một request HTTP có **method, URL, headers và body**; một response có **status, headers và body**, nhưng ứng dụng chỉ nên xem dữ liệu là hợp lệ sau khi **kiểm tra status, giải mã đúng schema và áp dụng quy tắc domain**. Trên iOS, `URLSession` và `Codable` hỗ trợ mô hình này; trên Android, Retrofit/OkHttp và JSON converter cũng vậy. Thiết kế HTTP client có kiểu lỗi rõ, có bảo mật và idempotency, rồi kết hợp repository/offline outbox, sẽ giúp ứng dụng phản hồi đúng khi mạng không ổn định mà không mất phiếu, không tạo bản ghi trùng và không báo thành công sai.



