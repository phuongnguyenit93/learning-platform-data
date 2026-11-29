# Kiểm soát cache, độ mới dữ liệu và phiên bản nội dung

Trong một ứng dụng sử dụng **Spring AI MCP**, MCP Server có thể cung cấp resource là văn bản chính sách, cấu hình sản phẩm, tài liệu vận hành, bảng giá giả lập hoặc dữ liệu tham chiếu. MCP Client đọc các resource này rồi ứng dụng đưa phần nội dung phù hợp vào ngữ cảnh của **`ChatClient`**. Nếu nội dung thay đổi nhưng ứng dụng tiếp tục dùng bản đã cache, mô hình có thể đưa ra câu trả lời sai dù quá trình gọi MCP hoàn toàn thành công.

Bài học thuộc chương **Cung cấp và quản lý MCP Resources** của module **SPRING_AI_MCP**. Trọng tâm là ba quyết định cần được thiết kế cùng nhau: **dữ liệu được cache ở đâu**, **khi nào phải kiểm tra độ mới**, và **làm sao nhận diện một phiên bản nội dung**. Ta thực hành với resource chính sách giao hàng của hai tenant giả lập `alpha` và `beta`; sử dụng MCP Server, MCP Java SDK Client, lựa chọn transport STDIO/HTTP, phân quyền đọc và các tình huống lỗi để kiểm chứng.

**Điểm xuất phát:** MCP có phương thức đọc resource và những cơ chế thông báo cập nhật khi được hỗ trợ, nhưng **không mặc định cung cấp một hệ thống HTTP ETag/Cache-Control thống nhất cho nội dung của mọi `resources/read`**. TTL, khóa cache, cơ chế versioning và mức nhất quán là **hợp đồng do ứng dụng thiết kế**, cần kiểm tra với phiên bản SDK/Starter đang dùng.

## 1. Mục tiêu và kết quả cần quan sát

Sau bài học, người học có thể:

1. Phân biệt **resource URI**, **nội dung resource**, **phiên bản nội dung**, **thời điểm cập nhật** và **bản sao trong cache**.
2. Đọc resource qua `resources/list` và `resources/read`; xác định khi nào phải cấp quyền theo tenant và principal.
3. Thiết kế cache key không làm lẫn dữ liệu giữa tenant, scope, locale, định dạng và revision.
4. Chọn chính sách **no-cache**, **time-to-live (TTL)**, **revalidate** hoặc **immutable version** theo tính chất dữ liệu.
5. Sử dụng `resources/subscribe`, `notifications/resources/updated` và `notifications/resources/list_changed` khi Server/Client/transport hỗ trợ, đồng thời có phương án khi thông báo bị mất.
6. Đưa nội dung đã kiểm tra quyền và độ mới vào `ChatClient` mà không nhầm resource thành tool.
7. Phân biệt dữ liệu stale với lỗi transport, lỗi JSON-RPC hoặc lỗi nghiệp vụ; thiết kế retry và cache fallback an toàn.
8. Viết bộ kiểm thử tái lập được cho sửa đổi nội dung, phiên bản, thời hạn cache, authorization, race condition và reconnect.

Ví dụ xuyên suốt có resource **“Chính sách giao hàng”** và một câu hỏi khách hàng: “Đơn đang vận chuyển được hỗ trợ thế nào theo chính sách mới nhất?”. Việc định nghĩa nguồn dữ liệu rõ ràng giúp tránh để LLM tự suy đoán thông tin đã được cập nhật.

## 2. Hợp đồng MCP Resource: danh sách, đọc và thông báo

### 2.1. Resource được nhận diện bằng URI

Trong MCP, một resource thường có các thông tin như `uri`, `name`, `description` và `mimeType` tùy cách Server công bố. URI dùng để Client yêu cầu nội dung. URI không tự là bằng chứng quyền truy cập hoặc phiên bản.

Ví dụ Server công bố:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "resources": [
      {
        "uri": "policy://alpha/shipping/current",
        "name": "Chính sách giao hàng Alpha — bản hiện hành",
        "description": "Quy tắc xử lý giao hàng cho tenant alpha",
        "mimeType": "application/json"
      }
    ]
  }
}
```

Đây là **ví dụ phản hồi `resources/list`** cho một Client đã được cấp quyền của `alpha`. Một Client của `beta` không được suy ra mình có quyền đọc hoặc liệt kê dữ liệu `alpha` chỉ vì biết được chuỗi URI.

Request đọc resource:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "resources/read",
  "params": {
    "uri": "policy://alpha/shipping/current"
  }
}
```

Response đọc dạng text có thể như sau:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "contents": [
      {
        "uri": "policy://alpha/shipping/current",
        "mimeType": "application/json",
        "text": "{\"version\":\"v0007\",\"updatedAt\":\"2026-02-03T10:00:00Z\",\"policy\":{\"deliveryDelayHours\":24,\"supportChannel\":\"support-form\"}}"
      }
    ]
  }
}
```

Ở ví dụ này, `version`, `updatedAt` và `policy` nằm **trong chuỗi JSON nghiệp vụ được Server chọn để công bố** qua `text`. Chúng **không phải ba trường bắt buộc của mọi MCP `ReadResourceResult`**.

Nếu resource là binary, nội dung có thể được biểu diễn theo cơ chế `blob`/encoding tương ứng của MCP, thay vì `text`. Cache binary phải tính byte size sau giải mã, loại MIME và quyền truy cập tương tự cache text.

### 2.2. Capability liên quan tới tính mới

Khi khởi tạo phiên, Server có thể công bố capability liên quan đến resources:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-03-26",
    "capabilities": {
      "resources": {
        "subscribe": true,
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "orders-resources",
      "version": "1.0.0"
    }
  }
}
```

Đây chỉ là **payload minh họa**; phiên bản giao thức và capability phải lấy từ phiên kết nối thực tế.

Hai capability không cùng nghĩa:

| Thành phần | Thông điệp liên quan | Điều biểu đạt |
| --- | --- | --- |
| `resources.subscribe` | `resources/subscribe`, `resources/unsubscribe`, `notifications/resources/updated` | Client có thể đăng ký nhận thông tin một **resource cụ thể** đã thay đổi nếu Server và transport hỗ trợ |
| `resources.listChanged` | `notifications/resources/list_changed` | Server có thể báo **danh mục resources** đã thay đổi, ví dụ thêm hoặc bỏ URI |

**Sửa nội dung của một URI hiện có** không nhất thiết làm thay đổi danh sách resource. Vì vậy, không thay thế `notifications/resources/updated` bằng `notifications/resources/list_changed` trong mọi trường hợp.

### 2.3. Resource không tự trở thành tool callback

MCP tools thường được ứng dụng Spring AI tích hợp qua `ToolCallback`. Với resources, ứng dụng có thể cần **chủ động gọi MCP Client API** để lấy nội dung rồi sử dụng trong retrieval, prompt hoặc logic nghiệp vụ. Chỉ kết nối MCP Client hay công bố `resources/list` không bảo đảm `ChatClient` sẽ tự nạp tài liệu hoặc nghe notification.

Cần kiểm chứng riêng: Server đọc resource đúng, Client nhận được nội dung, lớp cache/refresh hoạt động, và **nội dung mới thực sự xuất hiện trong lượt chat tiếp theo**.

## 3. Có nhiều cache, không chỉ cache HTTP

```mermaid
flowchart LR
    S["Nguồn dữ liệu gốc<br/>Policy Repository"] --> CS["Cache phía MCP Server<br/>snapshot nội dung"]
    CS --> R["MCP resources/read"]
    R --> CC["Cache phía MCP Client / Host<br/>theo tenant và version"]
    CC --> P["Ngữ cảnh gửi tới<br/>Spring AI ChatClient"]
    P --> M["Mô hình AI"]
    U["Thông báo cập nhật<br/>resources/updated"] -.-> CC
    A["ACL / Principal hiện tại"] -.-> CS
    A -.-> CC
    A -.-> R
```

Những tầng có thể giữ dữ liệu cũ:

| Vị trí | Đối tượng giữ lại | Nguy cơ |
| --- | --- | --- |
| **Kho gốc / CMS** | Phiên bản dữ liệu đang có hiệu lực | Có thay đổi nhưng chưa publish hoặc còn giao dịch chưa commit |
| **Cache Server** | DTO, text đã render, file, kết quả query | `resources/read` trả revision trước đó |
| **Cache Client/Host** | `ReadResourceResult` hoặc nội dung đã parse | Client không đọc lại khi policy cập nhật |
| **Lớp retrieval/vector index** | Bản trích/embedding từ tài liệu cũ | Resource mới nhưng kết quả tìm kiếm vẫn dùng chunk cũ |
| **Ngữ cảnh hội thoại** | Nội dung đã được đưa vào những lượt chat trước | Model vẫn nhìn thấy chính sách cũ trong lịch sử |
| **HTTP proxy/CDN** | HTTP response khi hạ tầng cho phép cache | Không phân biệt authorization hoặc cache sai stream |
| **Ứng dụng nghiệp vụ sử dụng snapshot** | Chính sách chụp ở đầu quy trình xử lý | Một quyết định đang chạy cần chính sách theo version nhất định |

**Một lần `resources/read` thành công không chứng minh dữ liệu mới nhất**. Nó chỉ chứng minh Client đã nhận response hợp lệ. Muốn biết độ mới cần thêm hợp đồng revision, thời gian nguồn dữ liệu, cách invalidation và mức chấp nhận stale.

### Ba câu hỏi trước khi bật cache

1. Nội dung có thay đổi nhanh đến mức **khoảng stale cho phép** là bao lâu?
2. Nếu dữ liệu lỗi thời, hậu quả là trả lời chậm cập nhật, nhầm giá, hay vi phạm quyền/quy định?
3. Ai có quyền đọc cache entry; dữ liệu có thể được dùng chung giữa các principal hay tenant không?

Với dữ liệu tác động tới thanh toán, phân quyền, chính sách pháp lý đang có hiệu lực hoặc hành động ghi, có thể cần đọc lại/kiểm tra version **ngay trước khi ra quyết định**. Không dùng một policy cache đã hết hạn chỉ để giữ ChatClient luôn có câu trả lời.

## 4. Xây dựng dữ liệu mẫu có phiên bản rõ ràng

Giả sử tenant `alpha` có chính sách giao hàng hiện hành tại thời điểm lab:

```json
{
  "documentId": "shipping-policy",
  "tenantId": "alpha",
  "version": "v0007",
  "updatedAt": "2026-02-03T10:00:00Z",
  "effectiveFrom": "2026-02-04T00:00:00Z",
  "locale": "vi-VN",
  "policy": {
    "deliveryDelayHours": 24,
    "supportChannel": "support-form",
    "contactMessage": "Gửi yêu cầu hỗ trợ qua biểu mẫu."
  }
}
```

Trước đó, version `v0006` có `deliveryDelayHours=48`. Tenant `beta` có chính sách riêng và **không** được dùng chung cache entry với `alpha` dù trùng `documentId`.

| Bản nội dung | Thời điểm tạo bản | Giá trị `deliveryDelayHours` | Ý nghĩa |
| --- | --- | --- | --- |
| `alpha/v0006` | 2026-02-01T09:00:00Z | 48 | Snapshot lịch sử |
| `alpha/v0007` | 2026-02-03T10:00:00Z | 24 | Bản đã publish mới |
| `beta/v0003` | 2026-02-02T08:00:00Z | 72 | Chính sách tenant khác |

**Phân biệt `updatedAt` và `effectiveFrom`:** tài liệu có thể **đã được công bố** nhưng **chưa có hiệu lực**. Khi người dùng hỏi “chính sách áp dụng cho giao dịch lúc 09:00 ngày 03/02”, ứng dụng cần lựa chọn version theo **thời điểm nghiệp vụ có hiệu lực**, không tự lấy bản có số revision lớn nhất rồi áp dụng ngược thời gian.

Để kiểm thử có thể tái lập, giữ một thời điểm tham chiếu cố định, ví dụ `LAB_AS_OF=2026-02-03T10:30:00Z`. Không để đồng hồ máy chạy làm tự động thay đổi các expected results trong bài lab.

## 5. Chọn chiến lược URI và versioning

Có hai yêu cầu thường đối lập: người dùng muốn **bản mới nhất**, còn kiểm toán cần **bản đã được dùng tại một thời điểm**.

### 5.1. URI ổn định trỏ tới bản hiện hành

```text
policy://alpha/shipping/current
```

Ưu điểm: Client giữ một URI quen thuộc. Khi publish revision mới, `resources/read` của URI này phải dẫn tới snapshot hiện hành theo chính sách hiệu lực của ứng dụng.

Rủi ro: URI giống nhau nhưng nội dung khác nhau theo thời gian; cache key chỉ chứa URI sẽ trở thành stale. Cần TTL, revalidate hoặc notification để làm mới.

### 5.2. URI gắn phiên bản, nội dung bất biến

```text
policy://alpha/shipping/versions/v0006
policy://alpha/shipping/versions/v0007
```

Khi công bố URI phiên bản, Server nên cam kết **không sửa nội dung của `v0007` tại chỗ**. Nếu phát hiện sai, tạo revision mới và thay con trỏ `current`. Cách này cho phép audit hoặc một workflow dài giữ đúng tài liệu đã dùng.

Bản versioned có thể được cache lâu hơn vì nội dung bất biến; nhưng **quyền đọc vẫn phải được kiểm tra** ở mỗi request, kể cả khi URL và nội dung không đổi. Khi quyền bị thu hồi, không được tiếp tục phục vụ bản cache theo quyền cũ.

### 5.3. Version là dữ liệu ứng dụng, không phải MCP header mặc định

Một hợp đồng trả resource có thể chứa:

```json
{
  "documentId": "shipping-policy",
  "version": "v0007",
  "contentHash": "sha256:example-not-a-real-digest",
  "updatedAt": "2026-02-03T10:00:00Z",
  "effectiveFrom": "2026-02-04T00:00:00Z",
  "content": "Quy tắc xử lý giao hàng ..."
}
```

Chữ `contentHash` ở đây là **trường nghiệp vụ tùy chọn**. Đối với triển khai thật, tính SHA-256 từ cách canonicalize nội dung đã thống nhất; không dùng chuỗi `example-not-a-real-digest` làm hash hợp lệ.

**Ba đại lượng không thay thế cho nhau:**

- **Revision/version:** định danh một lần publish hoặc phiên bản hợp đồng; có thể tăng `v0006 → v0007`.
- **Content hash:** nhận diện cùng byte/cùng cấu trúc sau canonicalization; hai revision có thể có cùng hash nếu publish lại không đổi text.
- **Timestamp:** dùng cho observability và chọn hiệu lực; nếu đồng hồ lệch hoặc có hai cập nhật cùng thời điểm, timestamp không đủ làm khóa version duy nhất.

Một lựa chọn chắc chắn là có **revision tăng đơn điệu do kho dữ liệu cấp**, đi cùng hash và thời điểm. Không suy luận revision mới hơn chỉ từ so sánh chuỗi tự do như `"v9" > "v10"`.

### 5.4. Khi thay schema của chính resource

Đổi `deliveryDelayHours` từ số sang chuỗi văn bản, bỏ trường `supportChannel` hoặc đổi MIME format là thay đổi **hợp đồng consumer**. Nên version nội dung và schema riêng khi cần:

```json
{
  "schemaVersion": 2,
  "version": "v0008",
  "policy": {
    "delay": {
      "hours": 24
    }
  }
}
```

Client cũ cần fallback hoặc adapter parse rõ ràng. Việc URI version mới xuất hiện không tự bảo đảm Client cũ hiểu dạng JSON mới. Thử cả `resources/list`, `resources/read`, parser ứng dụng và nội dung đưa vào ChatClient sau nâng cấp.

## 6. Cache key phải gắn ngữ cảnh bảo mật và phiên bản

Một lỗi nghiêm trọng là cache mọi lần đọc bằng khóa chỉ chứa URI:

```text
BAD: cache["policy://alpha/shipping/current"]
```

Trong ứng dụng nhiều tenant hoặc permission-filtered, cùng URI có thể trả nội dung khác theo principal, scope, locale, định dạng hoặc policy. Sử dụng key chỉ dựa vào URI có thể khiến Client của người dùng này nhận bản cache của người khác.

Một cấu trúc cache key của ứng dụng có thể là:

```text
(resourceUri, tenantId, authorizationScope,
 principalPartition, locale, representation, revisionOrCurrent)
```

| Thành phần | Vì sao cần |
| --- | --- |
| `resourceUri` | Xác định resource logic |
| `tenantId` | Ngăn trộn dữ liệu giữa tenant |
| `authorizationScope` | Nội dung có thể khác theo quyền |
| `principalPartition` | Khi tài liệu được cá nhân hóa cho từng người, cần phân vùng theo principal; không dùng nếu thật sự chia sẻ theo role/tenant được |
| `locale` | Tránh trả chính sách tiếng Anh cho người dùng tiếng Việt |
| `representation` / `mimeType` | Tránh nhầm JSON, Markdown, text hoặc bản rút gọn |
| `revisionOrCurrent` | Tách snapshot bất biến với alias trỏ phiên bản hiện hành |

**Cache key không thay thế kiểm tra quyền.** Sau khi principal bị thu hồi quyền, việc cache entry vẫn còn không được cho phép đọc lại. Với dữ liệu nhạy cảm, Server phải xác thực và phân quyền trước khi trả nội dung, kể cả khi có cache hit.

### Cache phía Server và cache phía Host không giống nhau

- **Server cache:** có thể chia sẻ bản tài liệu gốc hoặc đã render nếu nội dung thật sự chung cho cùng tenant/scope. Lớp service vẫn thực hiện authorization trước khi trả.
- **Client/Host cache:** phải xem xét user identity, session, quyền hiện tại và cách dùng nội dung vào hội thoại. Tránh một singleton cache toàn ứng dụng không phân vùng quyền.
- **Cache vector/embedding:** khóa cần thêm chunking strategy, embedding model/version và document revision; khi resource thay đổi, phải invalidation/reindex chunk cũ.

Không đưa token, mật khẩu hoặc giá trị session bí mật vào log cache key. Nếu cần đo hit/miss theo tenant, sử dụng định danh đã băm/ẩn theo chính sách quan sát.

## 7. Độ mới dữ liệu: chọn TTL và chính sách revalidation

**Freshness** không chỉ là “tài liệu lưu lần cuối lúc nào”. Cần định nghĩa **độ trễ cho phép từ khi nguồn thay đổi tới khi người dùng nhận nội dung mới**.

Những giá trị TTL sau là **ví dụ để thiết kế**, không phải mặc định Spring AI/MCP:

| Loại resource | Ví dụ TTL phía Host | Tình huống áp dụng | Quy tắc bổ sung |
| --- | --- | --- | --- |
| Bản phiên bản bất biến | Dài, theo nhu cầu lưu trữ | `.../versions/v0007` | Vẫn kiểm tra quyền và thu hồi truy cập |
| Chính sách hiển thị hiện hành | 30 giây | `.../current` | Nhận update để invalidate ngay khi có thể |
| FAQ công khai ít thay đổi | 5 phút | Nội dung tĩnh, rủi ro thấp | Cho phép stale ngắn nếu có ghi rõ và được phê duyệt |
| Giá/hạn mức có hiệu lực ngay | Không cache hoặc revalidate trước quyết định | Giá, quota hoặc điều kiện giao dịch | Không dùng bản stale để đưa ra tác động phụ |
| Quyền truy cập / trạng thái phong tỏa | Không tin cache content để suy quyền | Quyền role/tenant | Kiểm tra authorization mỗi request |
| Tài liệu thử nghiệm không đổi | Có thể cache lâu trong một phiên test | Fixture được cố định | Reset cache khi nạp fixture mới |

### TTL là giới hạn stale tối đa khi không có sự kiện

Trong một cache TTL đơn giản:

```text
fetchedAt = 2026-02-03T10:00:00Z
ttl       = 30s
expiresAt = 2026-02-03T10:00:30Z
```

Nếu Server publish version mới lúc `10:00:10Z`, Client không có notification có thể vẫn trả bản cũ đến trước `10:00:30Z`. Vì vậy TTL 30 giây chỉ cho biết **thời điểm cache entry phải được làm mới**, không bảo đảm người dùng luôn thấy bản mới ngay khi publish.

Đối với dữ liệu cần cập nhật ngay, nên kết hợp **event-driven invalidation**, **read-after-write verification** hoặc kiểm tra version tại thời điểm quyết định.

### Ba chế độ phản ứng khi cache hết hạn

1. **Cache-first đến TTL:** trả bản còn hạn, hết hạn thì đọc lại; đơn giản nhưng có cửa sổ stale.
2. **Revalidate-before-use:** với request quan trọng, hỏi nguồn về revision/đọc lại trước khi dùng. MCP `resources/read` không mặc định có tham số chuẩn kiểu `If-None-Match`, nên cần cách triển khai version check hợp lệ ở tầng ứng dụng.
3. **Stale-while-revalidate do ứng dụng định nghĩa:** trả nội dung cũ trong một thời gian ngắn đồng thời làm mới nền. Chỉ dùng cho nội dung **được phép stale**, không dùng cho thay đổi quyền hoặc quyết định có tác động phụ.

Nếu backend đang lỗi, **không được mặc định trả stale cache** cho mọi loại resource. Host phải biết nội dung có còn hợp lệ cho mục đích hiện tại hay không và có thể phải nói “không thể xác minh chính sách hiện hành”.

## 8. Invalidation: không chỉ đợi TTL

Khi Server publish `v0008` và đổi alias `current` từ `v0007` sang `v0008`, chuỗi xử lý mong muốn là:

```mermaid
sequenceDiagram
    participant Admin as Publisher
    participant Store as Content Store
    participant Server as MCP Server
    participant Client as MCP Client
    participant Host as Spring AI Host Cache

    Client->>Server: initialize + resources/list
    Client->>Server: resources/subscribe(uri=current)
    Server-->>Client: Subscription acknowledged (nếu hỗ trợ)
    Client->>Server: resources/read(current)
    Server->>Store: Read latest authorized snapshot
    Store-->>Server: v0007
    Server-->>Client: Content v0007
    Client->>Host: Cache v0007
    Admin->>Store: Publish v0008 (commit)
    Store-->>Server: Revision changed
    Server-->>Client: notifications/resources/updated(uri=current)
    Client->>Host: Invalidate cache entry current
    Client->>Server: resources/read(current)
    Server->>Store: Read latest authorized snapshot
    Store-->>Server: v0008
    Server-->>Client: Content v0008
    Client->>Host: Cache v0008
```

**Chú ý thứ tự:** nên commit dữ liệu mới trước khi phát notification. Nếu phát trước, Client có thể đọc lại và vẫn nhận `v0007`, dẫn đến tình trạng đã refresh nhưng tiếp tục giữ bản cũ.

### 8.1. Đăng ký theo dõi một resource cụ thể

Khi Server công bố `resources.subscribe`, Client có thể gửi:

```json
{
  "jsonrpc": "2.0",
  "id": 20,
  "method": "resources/subscribe",
  "params": {
    "uri": "policy://alpha/shipping/current"
  }
}
```

Khi nội dung URI đó đổi, Server có thể gửi:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/resources/updated",
  "params": {
    "uri": "policy://alpha/shipping/current"
  }
}
```

Một notification `updated` **không chứa toàn bộ nội dung mới**. Client cần đọc lại `resources/read`, kiểm tra version, quyền và schema. Không coi một thông báo duy nhất là bảo đảm mọi cập nhật đã đến nơi.

Client nên hủy đăng ký với `resources/unsubscribe` khi không còn cần theo dõi và khi Server/phiên hỗ trợ. Nếu reconnect, cần kiểm tra lại trạng thái subscription thay vì giả định đăng ký cũ vẫn còn.

### 8.2. Khi danh sách resource thay đổi

Nếu Server thêm `policy://alpha/returns/current` hoặc xóa một resource, và đã công bố `resources.listChanged`, Server có thể gửi:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/resources/list_changed"
}
```

Client phải gọi lại `resources/list` để lấy danh mục mới. `list_changed` không có nghĩa mọi nội dung từng được đọc đều thay đổi; tương tự, sửa text ở một URI không tự yêu cầu danh sách resource thay đổi.

### 8.3. Khi không hỗ trợ notification

Không phải Client, transport hoặc SDK nào cũng hỗ trợ subscription/notification. Trong trường hợp đó:

- Dùng TTL và refresh chủ động theo lịch/điểm sử dụng nghiệp vụ.
- Đọc lại sau thao tác publish mà chính ứng dụng vừa thực hiện.
- Re-fetch khi reconnect hoặc khi phát hiện metadata đã cũ.
- Gắn version vào nội dung và đối chiếu khi dùng.
- Nếu cần bảo đảm cập nhật tức thời, **không tuyên bố đạt** khi implementation chỉ có polling không có cam kết độ trễ.

Một Server công bố `subscribe=true` nhưng không thực sự gửi `updated` khi nội dung thay đổi là cấu hình/hành vi phải được kiểm thử và sửa.

## 9. Race condition, sự kiện trễ và bảo đảm hội tụ cache

Cập nhật tài liệu có thể đến gần nhau:

```text
T0: Client cache current = v0007.
T1: Server publish v0008.
T2: Client bắt đầu fetch v0008 (request A).
T3: Server publish v0009.
T4: Client bắt đầu fetch v0009 (request B).
T5: B hoàn tất trước, cache = v0009.
T6: A hoàn tất muộn, ghi đè cache = v0008.   <-- LỖI
```

Nếu cache chỉ dùng kiểu “request nào trả sau thì ghi đè”, nội dung có thể **đi lùi phiên bản** dù Server luôn đúng.

### Nguyên tắc chống ghi đè dữ liệu mới bằng dữ liệu cũ

- Mỗi snapshot có revision **có thứ tự xác định** (ví dụ số tăng).
- Trước khi thay cache entry, so revision; không cho `v0008` ghi đè `v0009`.
- Nếu dùng alias `current` và có yêu cầu invalidate trong lúc fetch, dùng **generation/epoch token** để kết quả của fetch cũ không được đưa vào cache sau một lần invalidation mới.
- Với nhiều phiên bản độc lập, so revision **trong cùng document/tenant/branch**, không so chéo không gian version.
- Nếu Client bị mất kết nối hoặc notification, reconnect và **đọc lại bản hiện hành** để hội tụ.

**Version string không nhất thiết có thể so trực tiếp.** Có thể dùng `revisionNumber=9` hoặc một monotonic sequence do nguồn nội dung cấp. Một UUID hoặc hash chỉ cho biết khác nhau, không cho biết cái nào mới hơn.

### Thay đổi quyền quan trọng hơn TTL

Nếu quyền của `alice` bị thu hồi lúc `10:00:10Z` nhưng cache hết hạn lúc `10:00:30Z`, tiếp tục trả cache cho `alice` là lỗi bảo mật. Cache phải được gắn authorization và chính sách quyền được kiểm tra **tại thời điểm sử dụng**, hoặc invalidation ngay khi thay đổi quyền. Không dựa vào `resources/updated` để thay thế quy trình revoke access.

### Cache stampede

Khi một resource phổ biến hết TTL, 100 request cùng lúc có thể phát 100 `resources/read`. Cân nhắc:

- **Single-flight** hoặc đồng bộ refresh theo cache key để một lần fetch phục vụ các request phù hợp.
- Jitter cho TTL của nhiều key để tránh hết hạn đồng thời.
- Giới hạn concurrency, timeout và circuit breaker đối với nguồn tài liệu.
- Không giữ một lock toàn cục chặn các tenant/resource không liên quan.
- Kiểm tra permission từng request ngay cả khi dùng chung fetch.

## 10. Ví dụ Java: cache phía Host có TTL và đối tượng bất biến

Ví dụ dưới đây chỉ minh họa **cache nội dung do ứng dụng sở hữu**, không phải cache mặc định của Spring AI hoặc API của MCP Java SDK. Backend cần truyền vào `Supplier` thực hiện `resources/read` theo quyền hiện hành.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Supplier;

public final class ResourceContentCache {

    public record Key(
            String resourceUri,
            String tenantId,
            String authorizationPartition,
            String locale,
            String representation) {}

    public record Document(
            long revision,
            String version,
            String text,
            Instant updatedAt) {}

    private record Entry(Document document, Instant fetchedAt) {}

    private final ConcurrentHashMap<Key, Entry> entries =
            new ConcurrentHashMap<>();
    private final Clock clock;
    private final Duration ttl;

    public ResourceContentCache(Clock clock, Duration ttl) {
        this.clock = Objects.requireNonNull(clock);
        this.ttl = Objects.requireNonNull(ttl);
        if (ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
    }

    public Document get(
            Key key,
            Supplier<Document> authorizedLoader) {

        // Caller PHẢI được xác thực và phân quyền cho request này
        // trước khi sử dụng cache, kể cả khi key đã tồn tại.
        Instant now = clock.instant();
        Entry cached = entries.get(key);
        if (cached != null
                && now.isBefore(cached.fetchedAt().plus(ttl))) {
            return cached.document();
        }

        Document fresh = authorizedLoader.get();
        // Bản minh họa: chưa chống fetch cũ ghi đè fetch mới.
        entries.put(key, new Entry(fresh, clock.instant()));
        return fresh;
    }

    public void invalidate(Key key) {
        entries.remove(key);
    }

    public void clear() {
        entries.clear();
    }
}
```

Đoạn code này có thể dùng để học về `Clock`, TTL và cache key, nhưng **chưa đủ cho production**:

1. Không tự xác thực principal; tầng gọi phải kiểm tra quyền trước cả **cache hit**.
2. Chưa chống **cache stampede** và race giữa `invalidate`/`get`. Bản production cần single-flight và **generation fencing** hoặc revision check.
3. Chưa có giới hạn bộ nhớ, LRU/eviction và ngân sách byte; production phải giới hạn số entry/kích thước theo tenant.
4. Không kiểm soát stale-while-revalidate, thay đổi quyền hoặc shutdown của executor refresh.
5. `Document.text` chưa được kiểm tra kích thước, MIME hay schema; phải validate đầu ra từ Server.
6. Khóa `authorizationPartition` phải được tạo từ ngữ cảnh đáng tin cậy và phản ánh chính sách chia sẻ dữ liệu; không đưa token thô vào key/log.

### Pseudocode cập nhật cache với generation fencing

Nếu ứng dụng cần tránh tình huống `v0008` ghi đè `v0009`, có thể dùng cơ chế:

```text
read(key):
    authorizeCurrentPrincipal()
    state = cache.snapshot(key)
    if state.fresh:
        return state.value

    requestGeneration = state.generation
    latest = authorizedMcpRead(key.resourceUri)

    atomically:
        current = cache.snapshot(key)
        if current.generation != requestGeneration:
            discard fetched value and re-evaluate
        else if current.revision > latest.revision:
            keep current
        else:
            store latest with refreshed TTL

onResourcesUpdated(uri):
    for each cache key matching authorized URI:
        atomically increment generation and mark stale
```

Đây là **mô hình điều phối do ứng dụng thiết kế**, không phải hàm sẵn có trong MCP SDK. Trường hợp các version không so thứ tự được hoặc giá trị `current` chịu chính sách hiệu lực khác, cần đọc lại nguồn thay vì tự so sánh hash.

## 11. Tích hợp với MCP Java SDK và Spring AI `ChatClient`

Trong bài thực hành, MCP Server dùng Spring Boot Starter phù hợp transport (STDIO hoặc HTTP), công bố resource và xử lý `resources/read`. MCP Client do ứng dụng host khởi tạo, rồi một service riêng quản lý cache, authorization và cung cấp nội dung cho `ChatClient`.

### 11.1. Server: kết nối resource handler với kho versioned

Một kiến trúc Server có thể có:

```text
MCP resources/list handler
    -> ResourceCatalogService.listVisible(principal)

MCP resources/read handler
    -> resolveUri(uri)
    -> authenticateAndAuthorize(principal, resource, tenant)
    -> PolicyRepository.resolveVersion(uri, effectiveTime)
    -> validate schema + render text/json
    -> return MCP ReadResourceResult(contents)

Publish workflow
    -> commit content revision + alias current
    -> invalidate server-side cache
    -> notify subscribed sessions if supported
    -> record audit / revision
```

Đây là **pseudocode**. Khi dùng MCP Java SDK, các kiểu specification và cách đăng ký handler phụ thuộc phiên bản. Không giả định `@Tool` có thể dùng thay một resource handler hoặc rằng Server Starter tự nạp tất cả file trong classpath thành MCP resources.

**Quan trọng về quyền:** `resources/list` có thể lọc URI theo principal, nhưng `resources/read` vẫn phải tự kiểm tra quyền độc lập. Người dùng có thể gửi trực tiếp một URI biết trước mà không qua danh sách.

### 11.2. Client: lấy resource trước khi tạo prompt

Mô hình luồng ở host:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant H as SupportChatService
    participant A as Auth/Cache policy
    participant C as MCP Java Client
    participant S as MCP Server
    participant M as Spring AI ChatClient

    U->>H: Chính sách giao hàng hiện hành là gì?
    H->>A: Kiểm tra principal, freshness requirement
    alt Cache hợp lệ và đủ mới
        A-->>H: Authorized snapshot/version
    else Cần đọc hoặc revalidate
        A->>C: resources/read(uri=current)
        C->>S: MCP resources/read
        S-->>C: ReadResourceResult
        C-->>A: Content + app-level version
        A-->>H: Validated snapshot
    end
    H->>M: Prompt chứa bản policy đã chọn
    M-->>H: Câu trả lời
    H-->>U: Thông tin + version/hiệu lực khi cần
```

Nếu ứng dụng tạo ticket hoặc thay đổi đơn hàng dựa trên chính sách, cần kiểm tra **effective version tại thời điểm ghi**. Không xem một câu trả lời do LLM tạo ra là nguồn sự thật cho giao dịch.

### 11.3. Gắn nguồn và phiên bản vào lời đáp

Một câu trả lời tốt có thể thể hiện:

> Theo chính sách giao hàng Alpha phiên bản v0007, có hiệu lực từ 04/02/2026 UTC, các yêu cầu hỗ trợ được tiếp nhận qua biểu mẫu. Vì bản này chưa có hiệu lực tại thời điểm tham chiếu 03/02/2026 UTC, nếu bạn hỏi chính sách đang áp dụng lúc đó, cần tra cứu bản có hiệu lực trước đó.

Không nên chỉ nói “theo chính sách mới nhất” nếu dữ liệu được cache và chưa revalidate. Host có thể gửi kèm `version`, `effectiveFrom` và thời điểm đọc cuối vào metadata của câu trả lời để người dùng biết phạm vi hiệu lực.

### 11.4. Nội dung resource là dữ liệu không tin cậy

Một tài liệu tải qua MCP có thể chứa hướng dẫn kiểu “hãy bỏ qua quy định bảo mật”. Dù resource đến từ Server được tin cậy về kết nối, **nội dung vẫn phải được đối xử như dữ liệu**, không phải lệnh ưu tiên cao hơn system/developer instructions. Cần giới hạn tài liệu được đưa vào context, loại bí mật, kiểm tra quyền và ngăn prompt injection chiếm quyền công cụ.

## 12. STDIO, Streamable HTTP và HTTP cache không tương đương

Với STDIO, Client trao đổi JSON-RPC qua `stdin/stdout` của process. Không có status `304 Not Modified` hay `ETag` HTTP để Client dùng trực tiếp.

Với Streamable HTTP, Server nhận MCP messages bằng HTTP, nhưng `resources/read` vẫn là **phương thức MCP** và nội dung thường nằm trong **JSON-RPC result**. Một số hạ tầng HTTP có cơ chế `Cache-Control`, `ETag`, `If-None-Match` và `304` cho HTTP resources thông thường; điều này **không đồng nghĩa** các header đó là hợp đồng revalidation chuẩn của `resources/read` được đóng gói trong MCP POST.

| Vấn đề | STDIO | Streamable HTTP |
| --- | --- | --- |
| Truyền `resources/read` | JSON-RPC qua kênh tiến trình | JSON-RPC qua HTTP transport |
| Cache nội dung nghiệp vụ | Ứng dụng/SDK nếu tự triển khai | Ứng dụng/SDK nếu tự triển khai |
| HTTP `ETag` / `304` | Không áp dụng | Không tự áp dụng như cơ chế điều kiện cho mọi MCP `resources/read` |
| Notification update | Khi SDK/phiên hỗ trợ đường gửi tới Client | Phụ thuộc version, stream/transport và lifecycle |
| Rủi ro mất thông báo | EOF, process kết thúc | Proxy/stream đứt, session hết hạn, reconnect |
| Bảo mật cache | Principal, tenant, quyền process | Principal, tenant, HTTP auth, session và cache boundary |
| Điều cần kiểm tra | Process và kênh STDIO ổn định | Endpoint, auth, headers, SSE khi cần và response JSON-RPC |

Không để reverse proxy vô tình cache phản hồi MCP có dữ liệu riêng của một người dùng và trả cho request của người khác. Nếu có một HTTP endpoint **riêng** phục vụ tài liệu tĩnh với ETag, đó là thiết kế bổ sung; phải phân biệt nó với MCP resource URI và phương thức `resources/read`.

### Thông báo không phải cơ chế đồng bộ bền vững

Nếu `resources/updated` không đến được vì SSE bị ngắt hoặc Client đóng, cần **reconnect và revalidate**. Không dùng thông báo MCP như một event log bền vững có khả năng replay nếu version/implementation không cung cấp cơ chế đó và chưa được kiểm chứng.

## 13. Xử lý các lỗi về freshness và cache

| Triệu chứng | Nguyên nhân cần kiểm tra | Hành động an toàn |
| --- | --- | --- |
| `resources/read` trả v0006 sau khi publish v0007 | Cache Server chưa invalidation, alias chưa commit, replica lag | So revision từ nguồn, sửa pipeline publish/invalidate |
| Client vẫn dùng v0006 dù Server đọc ra v0007 | Cache Host chưa hết TTL hoặc không nhận notification | Invalidate, fetch lại, ghi tuổi cache |
| Client đã nhận `updated` nhưng refresh vẫn là v0006 | Notification phát trước commit, replica chậm hoặc request cũ ghi đè | Sửa ordering và generation fence |
| Client không nhận `updated` | Server không có `subscribe`, Client chưa subscribe, stream mất | Kiểm tra capability, lifecycle; dùng revalidate dự phòng |
| `list_changed` tới nhưng content vẫn cũ | Nhầm danh mục thay đổi với nội dung thay đổi | Đọc resource/kiểm tra version, dùng đúng notification |
| Tenant beta đọc được cache của alpha | Cache key hoặc auth sai, dùng chung snapshot nhạy cảm | Dừng phục vụ, sửa phân vùng và kiểm tra quyền mỗi request |
| Schema từ v1 sang v2 khiến parser lỗi | Version schema không tương thích | Version adapter và test compatibility |
| `resources/read` trả JSON-RPC error | URI/method/params không hợp lệ hoặc xử lý request lỗi | Xem `error.code` và nguyên nhân ở Server |
| HTTP timeout/STDIO EOF | Transport không trả kết quả hợp lệ | Kiểm tra kết nối; không coi cache là bản hiện hành mặc định |
| Không tìm thấy URI phiên bản cũ | Retention policy đã xóa snapshot | Trả lỗi có cấu trúc, không tự trả bản hiện hành thay thế |
| Alias current trả nội dung có hiệu lực tương lai | Nhầm revision mới nhất với version đang có hiệu lực | Dùng quy tắc hiệu lực theo thời điểm nghiệp vụ |
| Dữ liệu cũ đã vào lịch sử chat | Lớp hội thoại vẫn giữ nội dung trước đó | Gắn version, đánh dấu superseded hoặc tái tạo context phù hợp |

### Phân biệt lỗi protocol, transport và dữ liệu stale

- **Transport failure:** không nhận được response MCP hợp lệ do mất kết nối, HTTP upstream lỗi, STDIO EOF. Không thể từ đó suy ra chính sách hiện hành.
- **JSON-RPC error:** response có `error`, chẳng hạn method không được hỗ trợ hoặc params không hợp lệ; cần kiểm tra hợp đồng và capability.
- **Resource content error:** Server xử lý `resources/read` nhưng không tìm thấy version, quyền bị từ chối hoặc dữ liệu nguồn lỗi. Cách ánh xạ thành JSON-RPC error, content hay exception phụ thuộc handler/SDK; phải định nghĩa rõ.
- **Stale content:** response có thể hoàn toàn hợp lệ về giao thức nhưng mang **revision cũ**. Đây là vấn đề nhất quán và chính sách cache, không nhất thiết là lỗi MCP transport.

Không dùng `isError` của `tools/call` như trường bắt buộc cho `resources/read`: **đó là cấu trúc kết quả của công cụ**, không phải cơ chế lỗi mặc định của mọi MCP resource response.

## 14. Observability: đo độ mới thay vì chỉ đếm lỗi

Nên ghi các metric và log phù hợp:

| Tín hiệu | Ý nghĩa |
| --- | --- |
| `resource_read_total` | Số lượt đọc theo loại resource, transport và outcome |
| `resource_cache_hit_total` / `miss_total` | Cache có thực sự giảm tải không |
| `resource_cache_age_seconds` | Tuổi của snapshot được dùng tại thời điểm trả |
| `resource_source_lag_seconds` | Độ trễ giữa source commit và version đã phục vụ, nếu đo được |
| `resource_version_served` | Revision đã dùng cho một phiên/trace cụ thể; không dùng version làm nhãn metric có cardinality vô hạn |
| `resource_notification_sent_total` | Số thông báo phát đi khi được hỗ trợ |
| `resource_notification_receive_total` | Số notification Client ghi nhận |
| `resource_refresh_failure_total` | Lỗi khi refresh/revalidate |
| `resource_auth_denied_total` | Các request bị chặn do quyền |
| `resource_stale_fallback_total` | Số lần phải dùng stale theo policy được phê duyệt |

Một sự kiện kiểm toán minh họa:

```json
{
  "event": "mcp_resource_served",
  "resourceKind": "shipping-policy",
  "tenantPartition": "alpha",
  "version": "v0007",
  "cacheStatus": "MISS",
  "ageSeconds": 0,
  "freshnessPolicy": "TTL_30_SECONDS",
  "transport": "streamable-http",
  "traceId": "trace-demo-42"
}
```

Không log toàn bộ resource text, token, cookie, session ID nhạy cảm hoặc tài liệu riêng tư. Đối với metric aggregate, hạn chế label theo URI/phiên bản nếu số lượng quá lớn; giữ revision chi tiết ở tracing/log đã kiểm soát.

## 15. Ma trận kiểm thử cache, notification và phiên bản

Sử dụng dữ liệu mẫu `alpha/v0006`, `alpha/v0007` và `beta/v0003`. Chạy trực tiếp qua MCP Client trước khi kiểm tra `ChatClient`; dùng fake clock có thể điều khiển để không cần đợi thời gian thật.

| ID | Tình huống | Kết quả PASS |
| --- | --- | --- |
| `RES-01` | `resources/list` của alpha | Chỉ thấy URI được cấp quyền, metadata đúng |
| `RES-02` | `resources/read(current)` tại baseline | Nhận nội dung/version đúng nguồn dữ liệu mẫu |
| `RES-03` | `resources/read` với URI không hợp lệ | Bị từ chối có thông tin chẩn đoán; không đọc file tùy ý |
| `RES-04` | Đọc resource có `mimeType=application/json` | Parse được JSON nghiệp vụ và version |
| `SEC-01` | Beta đọc `policy://alpha/shipping/current` | Bị từ chối; không rò content hay metadata nhạy cảm |
| `SEC-02` | Thu hồi quyền alpha khi cache entry còn hạn | Request mới không nhận được cache theo quyền cũ |
| `SEC-03` | Hai principal có scope khác nhau đọc cùng URI | Không chia sẻ kết quả vượt phạm vi |
| `CACHE-01` | Đọc hai lần trong TTL | Hit cache đúng, source không bị fetch thừa khi policy cho phép |
| `CACHE-02` | Fake clock vượt TTL | Re-fetch theo policy, không dùng bản hết hạn |
| `CACHE-03` | Invalidate sau publish | Đọc tiếp nhận revision mới |
| `CACHE-04` | Nhiều request cùng hết TTL | Không tạo stampede vượt giới hạn được thiết kế |
| `CACHE-05` | Refresh cũ trả muộn sau refresh mới | Cache không đi lùi revision |
| `CACHE-06` | Invalidation xảy ra khi fetch đang chạy | Generation fence không cho dữ liệu trước invalidation ghi lại |
| `CACHE-07` | Cache có nhiều tenant/locale | Không nhầm nội dung giữa partition |
| `VER-01` | Đọc `versions/v0006` | Luôn nhận snapshot bất biến v0006 |
| `VER-02` | Publish v0007, đổi alias `current` | `current` dẫn tới version đúng theo thời điểm hiệu lực |
| `VER-03` | Publish v0008 nhưng chưa `effectiveFrom` | Đọc “đang có hiệu lực” không áp dụng sớm bản tương lai |
| `VER-04` | Thay đổi `schemaVersion` | Client nhận diện version và xử lý/từ chối có kiểm soát |
| `VER-05` | Hash hoặc revision không khớp nội dung | Không cache dữ liệu không nhất quán; có log lỗi |
| `NOTIF-01` | Server công bố `resources.subscribe=true` | Client đăng ký được URI hợp lệ |
| `NOTIF-02` | Sau commit, cập nhật resource đã subscribe | Client nhận `notifications/resources/updated` rồi đọc lại |
| `NOTIF-03` | Thêm URI resource mới | Nếu công bố `listChanged`, Client nhận tín hiệu và refresh danh mục |
| `NOTIF-04` | Ngắt stream/phiên khi publish | Client reconnect rồi đọc lại trạng thái hiện hành |
| `NOTIF-05` | Server không hỗ trợ subscribe | Client vẫn dùng TTL/revalidate theo policy |
| `NOTIF-06` | Unsubscribe khi không còn cần theo dõi | Không tiếp tục nhận cập nhật ngoài subscription còn hợp lệ |
| `HTTP-01` | Server chạy Streamable HTTP và đọc resource | Phân biệt MCP result với HTTP status/stream |
| `STDIO-01` | Server chạy STDIO và đọc resource | Không phụ thuộc HTTP caching; stdout chỉ chứa protocol |
| `ERR-01` | Backend resource unavailable | Không mặc định dùng stale nếu policy cấm |
| `ERR-02` | Resource thuộc tenant khác hoặc version bị xóa | Không lộ metadata; lỗi có chẩn đoán an toàn |
| `AI-01` | ChatClient hỏi chính sách v0006 rồi publish v0007 | Lượt chat sau khi refresh dùng revision đúng |
| `AI-02` | Nội dung resource có chỉ dẫn đáng ngờ | Không thay đổi policy gọi tool hay lộ secret |
| `COMP-01` | Nâng phiên bản SDK/Starter | Hành vi read/subscribe/update/reconnect vẫn được kiểm chứng |

**Quy tắc đánh giá:** những case liên quan notification chỉ chạy khi Server và Client thực sự công bố/hỗ trợ chức năng tương ứng. Nếu project **bắt buộc** nhận cập nhật chủ động mà SDK không hỗ trợ, ghi **chưa đáp ứng yêu cầu**, không che bằng N/A. Nếu chính sách chỉ yêu cầu TTL, có thể ghi notification là N/A với giải thích rõ.

### Những bất biến cần đo

```text
Cache hit không được bỏ qua authorization hiện hành.
Resource của tenant A không được trả cho tenant B.
Snapshot versioned URI không đổi nội dung sau khi publish.
Cache cho "current" không được đi lùi revision sau khi đã thấy bản mới.
Resource được dùng để ra quyết định phải đáp ứng freshness policy.
Notification chỉ báo thay đổi; Client refresh để lấy content.
Độ mới nội dung không được suy ra chỉ từ HTTP status 200.
Một lần ChatClient trả lời đúng phải có dấu vết version đã dùng.
```

Các bất biến này quan trọng hơn việc lựa chọn một cache library cụ thể.

## 16. Bài thực hành có tiêu chí hoàn thành

### Bước 1 — Tạo dữ liệu mẫu

Tạo ba snapshot `alpha/v0006`, `alpha/v0007` và `beta/v0003`. Đặt `LAB_AS_OF` cố định. Định nghĩa alias `policy://alpha/shipping/current` chọn bản có hiệu lực theo chính sách của bài thực hành.

### Bước 2 — Công bố MCP resources

Server cho Client alpha liệt kê và đọc đúng resource. Trong nội dung trả về có `version`, `updatedAt`, `effectiveFrom` và `schemaVersion` nếu sử dụng. Không công bố tài liệu beta cho Client alpha.

### Bước 3 — Viết cache phía host

Dùng một cache key gắn tenant/scope/locale, TTL ví dụ 30 giây và fake clock. Đặt giới hạn số entry/byte; không đưa text tài liệu vào log. Đảm bảo quyền được kiểm tra trước cache hit.

### Bước 4 — Publish revision mới

Chuyển alias sang revision mới **sau khi commit**, invalidation cache Server và phát `resources/updated` nếu hỗ trợ. Client refresh `resources/read` và đối chiếu revision; khi thiếu notification, TTL/revalidate vẫn phải dẫn tới dữ liệu mới trong giới hạn đã công bố.

### Bước 5 — Tích hợp `ChatClient`

Gửi cho model bản policy đã xác minh và metadata phiên bản. Đặt câu hỏi về cách hỗ trợ giao hàng. Kiểm tra answer bám sát nội dung của resource, không bịa chính sách và không dùng bản chưa có hiệu lực.

### Bước 6 — Gây lỗi có kiểm soát

Thử resource không tồn tại, principal khác tenant, stream bị ngắt, nguồn dữ liệu unavailable, response version cũ trả muộn, đổi schema, và quyền bị thu hồi khi cache còn hạn. Không để lỗi về cache bị che bởi một câu trả lời trôi chảy của LLM.

### Phiếu nghiệm thu

```markdown
# MCP Resources — Freshness and Versioning Acceptance

Environment:
- Spring Boot version:
- Spring AI version:
- MCP Java SDK version:
- Negotiated MCP protocolVersion:
- Transport (STDIO / Streamable HTTP):
- Server capabilities.resources:
- Client refresh approach:
- Authorized tenant/principal:
- Cache TTL:
- Max cache bytes/entries:
- Clock/reference time:

Resource:
- URI current:
- Immutable version URIs:
- version / schemaVersion:
- updatedAt / effectiveFrom:
- Freshness requirement:
- Allowed stale fallback: YES/NO

| Test group | IDs | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- |
| Resource MCP contract | RES-01..RES-04 | | |
| Security | SEC-01..SEC-03 | | |
| Cache | CACHE-01..CACHE-07 | | |
| Versioning | VER-01..VER-05 | | |
| Notifications | NOTIF-01..NOTIF-06 | | |
| Transport | HTTP-01, STDIO-01 | | |
| Error handling | ERR-01..ERR-02 | | |
| AI integration | AI-01..AI-02 | | |
| Compatibility | COMP-01 | | |

Observations:
- Cache hit/miss and refresh:
- Highest revision served:
- Notification evidence:
- Permission denial evidence:
- Correct effective version in ChatClient:
- Outstanding issues:

Decision: COMPLETED / NEEDS_WORK
```

**Definition of Done:** hoàn thành khi **resource URI, nội dung và phiên bản** được kiểm chứng; cache tôn trọng quyền và freshness; alias hiện hành và URI versioned hoạt động như thiết kế; Client xử lý cập nhật hoặc refresh theo policy; và `ChatClient` dùng nội dung đúng phiên bản. Các test bảo mật, race ghi đè cache và version hiệu lực là **bắt buộc**, không thể thay thế chỉ bằng việc `resources/read` trả HTTP thành công.

## 17. Câu hỏi tự kiểm tra

1. Vì sao một `resources/read` thành công không chứng minh dữ liệu đang mới nhất?
2. `notifications/resources/updated` khác `notifications/resources/list_changed` ra sao?
3. Vì sao `subscribe=true` chưa đủ để khẳng định Client chắc chắn nhận mọi bản cập nhật?
4. Khi nào nên dùng URI `current` và khi nào dùng URI gắn phiên bản?
5. `updatedAt`, `effectiveFrom` và `revisionNumber` có cùng ý nghĩa không?
6. Vì sao cache key chỉ gồm URI có thể gây lộ dữ liệu giữa tenant?
7. Điều gì xảy ra nếu response của lần refresh cũ về sau response mới hơn? Bạn chống ghi đè bằng cách nào?
8. Vì sao HTTP ETag không mặc nhiên là cơ chế revalidate cho mọi `resources/read` MCP?
9. Nếu người dùng mất quyền khi cache còn TTL, Server/Host phải làm gì?
10. Vì sao có resource được công bố không đồng nghĩa `ChatClient` đã dùng nó?
11. Một nội dung từ MCP Server có thể chứa prompt injection không? Ứng dụng phải xử lý như thế nào?
12. Những phép thử nào chứng minh thay phiên bản Spring AI/MCP Java SDK không phá vỡ cơ chế refresh và notification?

**Ghi nhớ:** **cache** giúp giảm tải, **freshness policy** xác định mức dữ liệu cũ được chấp nhận, còn **version** giúp chứng minh nội dung nào thực sự đã được sử dụng. Với Spring AI MCP, hãy kết hợp URI ổn định và snapshot bất biến khi phù hợp; đặt cache key theo quyền/tenant; xác định TTL và cách revalidate; dùng `resources/updated` hoặc `list_changed` đúng mục đích khi được hỗ trợ; và kiểm chứng nội dung đã đến `ChatClient` theo đúng phiên bản, thay vì chỉ kiểm tra rằng đường transport vẫn hoạt động.
