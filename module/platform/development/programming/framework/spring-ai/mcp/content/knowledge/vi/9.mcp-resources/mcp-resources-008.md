# Đăng ký theo dõi cập nhật resource khi capability cho phép

> **Chương:** Cung cấp và quản lý MCP Resources  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI triển khai Model Context Protocol (MCP) để ứng dụng AI có thể truy cập tools, resources và prompts theo hợp đồng thống nhất. Bài này tập trung vào **resource subscriptions**: để MCP Client nhận biết một resource đã thay đổi, đọc lại dữ liệu đúng lúc và không phụ thuộc vào cơ chế mà MCP Server chưa công bố hỗ trợ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đọc resource**, **theo dõi thay đổi nội dung resource** và **nhận biết danh sách resource thay đổi**.
2. Kiểm tra `capabilities.resources.subscribe` và `capabilities.resources.listChanged` sau khi khởi tạo MCP.
3. Hiểu ý nghĩa của `resources/subscribe`, `notifications/resources/updated` và `resources/unsubscribe` trong những phiên bản MCP hỗ trợ cơ chế này.
4. Thiết kế chu trình đăng ký → nhận thông báo → đọc lại → hủy theo dõi với xử lý mất kết nối.
5. Xác định điểm tích hợp với Spring AI MCP Server/Client mà không giả định API SDK bất biến giữa các phiên bản.
6. Kiểm thử thay đổi dữ liệu, lỗi URI, phân quyền, trạng thái phiên và trường hợp notification bị bỏ lỡ.

## 1. Vì sao MCP Resource cần cơ chế theo dõi?

**MCP Resource** là dữ liệu có thể đọc thông qua một định danh URI, ví dụ tài liệu chính sách, trạng thái dự án, danh mục sản phẩm hoặc cấu hình mà MCP Server muốn công bố cho MCP Client. Khác với **tool** dùng để thực hiện hành động hoặc truy vấn chủ động, resource được mô hình hóa như một nguồn nội dung có thể khám phá và đọc.

Giả sử một MCP Server cung cấp resource:

~~~text
orders://tenant-a/DH-108/summary
~~~

Khi client gọi `resources/read`, nó nhận nội dung mô tả trạng thái đơn hàng tại thời điểm đọc. Vài phút sau đơn được bàn giao cho đơn vị vận chuyển. Nếu client chỉ giữ bản dữ liệu cũ trong bộ nhớ, `ChatClient` có nguy cơ trả lời dựa trên trạng thái đã lỗi thời.

Có ba cách để client xử lý thay đổi:

| Cách tiếp cận | Cách hoạt động | Đánh đổi |
| --- | --- | --- |
| **Đọc theo nhu cầu** | Mỗi khi cần dữ liệu, gọi `resources/read` | Đơn giản, nhưng tạo thêm request và có thể tăng độ trễ |
| **Polling** | Định kỳ gọi lại `resources/read` | Phù hợp khi không có subscription, nhưng có thể đọc thừa |
| **Subscription** | Đăng ký URI, nhận thông báo khi nội dung thay đổi, rồi đọc lại | Giảm nhu cầu polling nếu server/transport hỗ trợ, nhưng phải quản lý phiên và mất thông báo |

Không phải MCP Server nào cũng hỗ trợ subscription. Client chỉ được trông đợi cơ chế theo dõi khi **phiên bản giao thức và capability đã thương lượng** cho phép.

## 2. Ba sự kiện khác nhau không nên đánh đồng

Resource discovery, resource content và resource notification có mục đích riêng.

| Thao tác hoặc notification | Ý nghĩa | Hệ quả ở client |
| --- | --- | --- |
| `resources/list` | Lấy danh sách resource do server công bố cho client | Hiển thị hoặc cập nhật catalog |
| `resources/read` | Đọc nội dung của một resource URI | Cập nhật nội dung đang sử dụng |
| `resources/subscribe` | Yêu cầu theo dõi một URI trong phiên bản MCP có hỗ trợ | Ghi nhận subscription nếu server chấp nhận |
| `notifications/resources/updated` | Cho biết nội dung của URI liên quan đã thay đổi | Gọi lại `resources/read` nếu còn quan tâm |
| `resources/unsubscribe` | Ngừng theo dõi một URI đã đăng ký | Giải phóng trạng thái theo dõi |
| `notifications/resources/list_changed` | Danh sách resource khả dụng đã thay đổi | Gọi lại `resources/list` |

**`notifications/resources/updated` không mang mặc định toàn bộ nội dung mới.** Nó báo rằng cần làm mới nội dung của URI. Client phải đọc lại nếu muốn sử dụng bản mới.

Ngược lại, notification `resources/list_changed` nói về **catalog** — chẳng hạn có resource mới hoặc resource cũ không còn được công bố. Nó **không thay thế** thông báo một resource cụ thể đã cập nhật.

Một resource có thể đổi nội dung mà danh sách URI vẫn y nguyên; khi đó `list_changed` không phải notification tương đương với `updated`.

## 3. Kiểm tra capability trước khi đăng ký

Trong giai đoạn `initialize`, MCP Client và Server trao đổi phiên bản giao thức cùng khả năng hỗ trợ. Với những phiên bản MCP công bố subscriptions theo `resources.subscribe`, server có thể trả:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "resources": {
        "subscribe": true,
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "orders-resource-server",
      "version": "1.0.0"
    }
  }
}
~~~

Ở đây:

- `resources.subscribe: true` cho biết server có khả năng hỗ trợ đăng ký theo dõi nội dung resource **theo hợp đồng của phiên bản MCP đang áp dụng**.
- `resources.listChanged: true` cho biết server có thể phát notification khi **danh sách resource** thay đổi.
- Hai cờ **độc lập**. `listChanged: true` không tự cho phép `resources/subscribe`.
- `protocolVersion` là phiên bản giao thức MCP, không phải phiên bản của Spring AI BOM hay bản triển khai của server.

Chuỗi phiên bản trên chỉ là **ví dụ cụ thể**, không có nghĩa mọi bản Spring AI/MCP SDK đều phát hoặc hỗ trợ cùng các method subscription. Hãy kiểm tra đặc tả của phiên bản thực tế hai bên đã thương lượng; nếu phiên bản đó thay đổi cách biểu diễn subscription, cần dùng **cơ chế của phiên bản đó**, không cố gọi method cũ.

### 3.1. Quy tắc ở phía MCP Client

Một client có thể quyết định theo logic:

~~~text
initialize()
verifySupportedProtocolVersion()
sendInitializedNotification()

if serverCapabilities.resources.subscribe == true
   and protocolVersionSupportsResourceSubscription:
    enableSubscribeFeature()
else:
    enableReadOnDemandOrControlledPolling()

if serverCapabilities.resources.listChanged == true:
    enableResourceCatalogRefreshNotifications()
~~~

Đây là **pseudocode**, không phải API Spring AI cụ thể. Mục tiêu là thể hiện rõ các nhánh chức năng.

Không suy rằng tất cả MCP Server đều có `resources` capability, hoặc tất cả phiên bản SDK đều trả hai giá trị Boolean ở cùng một lớp Java. Các thuộc tính phải được lấy từ kết quả thực tế của phiên khởi tạo.

### 3.2. Capability không phải là quyền truy cập

Server công bố `resources.subscribe: true` nghĩa là **có tính năng**, không phải mọi URI đều được phép đăng ký.

Ví dụ:

- Client A có quyền đọc `orders://tenant-a/DH-108/summary`.
- Client B thuộc tenant khác không được đọc URI đó.

Ngay cả khi cả hai client kết nối tới cùng một server có `subscribe: true`, server phải từ chối đăng ký trái quyền hoặc không phát nội dung/sự kiện nhạy cảm cho người không được phép nhận.

## 4. Vòng đời đăng ký resource

Một vòng đời phổ biến:

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant B as Hệ thống dữ liệu
    C->>S: initialize
    S-->>C: protocolVersion + resources.subscribe
    C->>S: notifications/initialized
    C->>S: resources/subscribe(uri)
    S-->>C: Kết quả đăng ký thành công
    C->>S: resources/read(uri)
    S-->>C: Nội dung phiên bản hiện tại
    B-->>S: Dữ liệu của URI thay đổi
    S-->>C: notifications/resources/updated(uri)
    C->>S: resources/read(uri)
    S-->>C: Nội dung mới nhất
    C->>S: resources/unsubscribe(uri)
    S-->>C: Kết quả hủy theo dõi
~~~

Thực tế có thể có nhiều lần thay đổi, notification đến trước hoặc sau lần đọc, hoặc kết nối bị ngắt. Client nên thiết kế thao tác cập nhật nội dung theo hướng **đọc lại trạng thái hiện tại**, không giả định mỗi notification là một bản cập nhật đầy đủ có thể áp vào dữ liệu cũ.

### 4.1. Đăng ký bằng `resources/subscribe`

Ví dụ request JSON-RPC:

~~~json
{
  "jsonrpc": "2.0",
  "id": 20,
  "method": "resources/subscribe",
  "params": {
    "uri": "orders://tenant-a/DH-108/summary"
  }
}
~~~

Một response thành công có thể có kết quả rỗng:

~~~json
{
  "jsonrpc": "2.0",
  "id": 20,
  "result": {}
}
~~~

Khi server chấp nhận đăng ký, **chính URI đã đăng ký** là đơn vị quan trọng của subscription. Client không được tự giả định đăng ký một URI sẽ tự động đăng ký toàn bộ các resource cùng prefix hoặc mọi resource cùng tenant.

Subscription có thể thất bại vì URI không tồn tại, không được hỗ trợ, caller không đủ quyền hoặc server không chấp nhận đăng ký trong trạng thái phiên hiện tại. Cấu trúc lỗi cụ thể cần kiểm tra theo phiên bản MCP và SDK.

### 4.2. Đọc nội dung ban đầu

Ngay sau khi đăng ký thành công, client thường cần lấy bản dữ liệu hiện tại:

~~~json
{
  "jsonrpc": "2.0",
  "id": 21,
  "method": "resources/read",
  "params": {
    "uri": "orders://tenant-a/DH-108/summary"
  }
}
~~~

Response minh họa:

~~~json
{
  "jsonrpc": "2.0",
  "id": 21,
  "result": {
    "contents": [
      {
        "uri": "orders://tenant-a/DH-108/summary",
        "mimeType": "application/json",
        "text": "{\"orderId\":\"DH-108\",\"status\":\"PROCESSING\",\"version\":7}"
      }
    ]
  }
}
~~~

Ở đây, `contents[0].text` là **chuỗi chứa JSON** vì resource được công bố dưới dạng văn bản. Client cần xử lý đúng loại nội dung: resource dạng nhị phân có thể dùng `blob` mã hóa theo hợp đồng thay vì `text`. Không coi tất cả resource đều là JSON object trực tiếp ở cấp `result`.

Tại sao nên **subscribe trước, read sau**? Cách này hạn chế khoảng trống mà resource thay đổi giữa lần đọc đầu tiên và thời điểm đăng ký thành công. Nếu client **read trước rồi mới subscribe**, một thay đổi xảy ra ở giữa có thể không bao giờ được nhận biết.

Dù subscribe trước, client vẫn phải chịu được trường hợp notification đến trong khi lần `resources/read` đang chạy. Một chiến lược đơn giản là đánh dấu resource “dirty” và thực hiện đọc lại cho đến khi trạng thái đã được làm mới, có giới hạn để tránh vòng lặp vô hạn.

### 4.3. Server phát `notifications/resources/updated`

Khi đơn hàng đổi trạng thái, server có thể phát:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/resources/updated",
  "params": {
    "uri": "orders://tenant-a/DH-108/summary"
  }
}
~~~

Notification **không có `id`** và **không đòi response** cho chính notification. URI giúp client xác định resource nào cần refresh.

Client nhận notification nên:

1. Kiểm tra URI có thuộc tập resource mình đang theo dõi không.
2. Đánh dấu bản nội dung cũ là cần làm mới.
3. Gọi `resources/read` theo chính URI đó nếu cần dữ liệu mới.
4. Xử lý lỗi đọc lại (URI bị xóa, quyền thay đổi, server tạm thời không có dữ liệu).
5. Cập nhật cache và đối tượng ngữ cảnh cung cấp cho `ChatClient` sau khi kiểm tra nội dung mới.

**Không dùng bản notification làm nội dung mới**, bởi `updated` chỉ báo thay đổi chứ không cam kết mang dữ liệu mới hay một phép biến đổi delta.

### 4.4. Hủy đăng ký

Khi client không còn quan tâm resource hoặc người dùng kết thúc phiên làm việc:

~~~json
{
  "jsonrpc": "2.0",
  "id": 22,
  "method": "resources/unsubscribe",
  "params": {
    "uri": "orders://tenant-a/DH-108/summary"
  }
}
~~~

Response thành công minh họa:

~~~json
{
  "jsonrpc": "2.0",
  "id": 22,
  "result": {}
}
~~~

Client nên giải phóng cả cache trạng thái subscription và các handler liên quan. Server cần loại bỏ việc gửi notification tới subscription đã bị hủy. Cách xử lý một yêu cầu hủy lặp lại hoặc hủy URI chưa đăng ký phụ thuộc hợp đồng/SDK và cần kiểm thử thay vì tự giả định tất cả đều trả thành công.

## 5. Theo dõi nội dung khác với theo dõi danh sách resource

Giả sử server ban đầu công bố:

~~~text
orders://tenant-a/DH-108/summary
orders://tenant-a/DH-109/summary
~~~

Khi `DH-108` chuyển trạng thái từ `PROCESSING` sang `SHIPPED`:

- Danh sách URI có thể **không đổi**.
- Nếu có subscription, server thông báo `notifications/resources/updated` cho URI tương ứng.
- Client gọi `resources/read` để lấy nội dung mới.

Khi server công bố thêm `DH-110` hoặc ngừng công bố `DH-109`:

- Catalog có thay đổi.
- Nếu capability `listChanged` cho phép, server có thể gửi:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/resources/list_changed"
}
~~~

- Client dùng `resources/list` để lấy lại danh sách.
- Subscription cũ không mặc định bao phủ URI mới; nếu muốn theo dõi `DH-110`, client cần quyết định và đăng ký theo cơ chế áp dụng.

| Sự kiện nghiệp vụ | Notification phù hợp khi hỗ trợ | Client nên làm gì? |
| --- | --- | --- |
| Nội dung resource đã đăng ký thay đổi | `notifications/resources/updated` | Gọi `resources/read` với URI đó |
| Một resource mới xuất hiện trong catalog | `notifications/resources/list_changed` | Gọi lại `resources/list`, quyết định có subscribe URI mới không |
| Một resource biến mất khỏi catalog | `notifications/resources/list_changed` | Cập nhật catalog; xử lý cache và subscription cũ |
| Dữ liệu phía sau một resource không được công bố đã đổi | Không nhất thiết có notification cho client | Không phát tán sự kiện tới caller không được phép |
| Server không hỗ trợ `subscribe` | Không dựa vào `resources/updated` | Dùng đọc theo nhu cầu hoặc polling có kiểm soát |

**`resources/templates/list`** có thể công bố các mẫu URI như `orders://{tenant}/{orderId}/summary`. Việc khám phá template **không đồng nghĩa** với quyền đăng ký tất cả resource khớp template. Khi theo dõi, cần áp dụng đúng URI cụ thể và quyền của caller. Một số phiên bản SDK/transport có giới hạn riêng với URI động, nên phải kiểm tra hỗ trợ thực tế.

## 6. Tích hợp với Spring AI MCP Server và Client

Spring AI cung cấp các starter/adapter để xây dựng MCP Server và MCP Client, đồng thời dùng các khả năng MCP trong ứng dụng `ChatClient`. Tuy nhiên, API đăng ký resource, callback cho notification hoặc công bố `subscribe` có thể thay đổi qua các dòng Spring AI và MCP Java SDK.

**Phân biệt hai tầng:**

- **Spring AI layer:** tự động cấu hình server/client, kết nối tool callbacks hoặc model, cung cấp cách đăng ký resource tùy phiên bản.
- **MCP Java SDK layer:** xử lý các message MCP, phiên, transport và có thể cung cấp callback/cơ chế thấp hơn để phát hoặc nhận notification.

Không tự suy rằng chỉ thêm một `@Bean` resource hoặc cung cấp `resources/list` thì Spring AI starter sẽ **tự** theo dõi mọi sự thay đổi trong database và phát `notifications/resources/updated`. Đó là phần ứng dụng phải liên kết với nguồn sự kiện và API notification thực sự có sẵn.

### 6.1. Kiến trúc server theo hướng ít phụ thuộc SDK

~~~mermaid
flowchart LR
    DB["Database / domain events"] --> E["ResourceChangeListener"]
    E --> R["Resource registry / resolver"]
    R --> S["MCP resources/read"]
    E --> N["Subscription notifier adapter"]
    N --> X["MCP SDK / transport"]
    X --> C["MCP Client"]
    C -->|"resources/read"| S
~~~

Có thể tổ chức code thành:

| Thành phần ứng dụng | Trách nhiệm | Có phụ thuộc SDK không? |
| --- | --- | --- |
| `ResourceRepository` | Đọc dữ liệu nguồn đã được phân quyền | Không cần |
| `ResourceUriResolver` | Ánh xạ URI tới resource và tenant | Không cần |
| `ResourceSubscriptionRegistry` | Lưu URI/phiên/người nhận hợp lệ khi SDK yêu cầu ứng dụng quản lý | Tùy API |
| `ResourceChangeListener` | Nhận sự kiện thay đổi và xác định URI bị ảnh hưởng | Không cần |
| `McpResourceNotificationAdapter` | Gửi notification theo API SDK đang dùng | Có |
| `McpResourceReader` | Trả nội dung resource qua callback đọc | Có tại ranh giới tích hợp |

Có những phiên bản SDK quản lý subscription sẵn, khi đó **không tạo thêm registry ứng dụng trùng lặp**. Nếu SDK chưa tự cung cấp cơ chế theo dõi đầy đủ, cần kiểm soát registry, vòng đời phiên và cách phát notification, dựa trên những hook chính thức của phiên bản đang dùng.

### 6.2. Pseudocode phía server

Ví dụ minh họa **luồng ý tưởng**, không phải mã Java có thể copy và biên dịch nguyên xi với mọi phiên bản SDK:

~~~java
// PSEUDOCODE: phương thức và kiểu sau là API ứng dụng tự định nghĩa.
onSubscribe(requestContext, uri) {
    Caller caller = requestContext.verifiedCaller();
    ResourceId resource = resolver.parse(uri);

    authorization.requireRead(caller, resource);
    subscriptions.add(requestContext.sessionId(), caller, resource);
    return emptySuccess();
}

onDomainResourceChanged(resourceId) {
    for (Subscription subscription : subscriptions.forResource(resourceId)) {
        if (!authorization.canRead(subscription.caller(), resourceId)) {
            subscriptions.remove(subscription);
            continue;
        }
        notificationAdapter.sendResourceUpdated(
                subscription.sessionId(), resourceId.uri());
    }
}

onResourceRead(requestContext, uri) {
    ResourceId resource = resolver.parse(uri);
    authorization.requireRead(requestContext.verifiedCaller(), resource);
    return repository.loadCurrentContent(resource);
}
~~~

Lưu ý:

- `notificationAdapter.sendResourceUpdated(...)` là tên **minh họa** của adapter, không phải cam kết SDK có method như vậy.
- Thao tác thông báo nên dựa vào URI thực sự được đăng ký và các session còn sống.
- Quyền đọc phải được kiểm tra **cả lúc subscribe lẫn khi read**. Khi quyền bị thu hồi, không tiếp tục phát dữ liệu nhạy cảm cho subscription cũ.
- Khi registry có hàng nghìn subscription, cần xử lý bộ nhớ, dọn session và tránh gửi trùng không cần thiết.
- Việc phát thông báo không tự xác nhận mọi client đã nhận và đọc dữ liệu mới.

### 6.3. Phía Spring AI MCP Client

Ở client, một lớp quản lý resource có thể giữ:

~~~text
ResourceWatchManager
  ├── capabilities hiện tại
  ├── tập URI mong muốn theo dõi
  ├── subscription đã được server chấp nhận
  ├── bộ nhớ đệm nội dung và trạng thái dirty
  └── callback refresh khi notification đến
~~~

Khi MCP Client hỗ trợ subscription API trong SDK đã chọn, lớp quản lý này gọi API tương ứng. Khi SDK không hỗ trợ hoặc server không công bố capability, nó hạ cấp sang `resources/read` khi cần hoặc polling với chu kỳ hợp lý.

Dữ liệu mới có thể được đưa vào ứng dụng sử dụng `ChatClient` thông qua một cơ chế cung cấp ngữ cảnh thích hợp; **subscription không tự động bắt mô hình đọc resource mới**. Ứng dụng cần quyết định khi nào dùng nội dung mới trong prompt/context, làm mới UI và tránh trả lời bằng cache cũ.

## 7. Transport và nhận notification khi đang kết nối

### 7.1. STDIO

Với STDIO, MCP Client và Server giao tiếp qua `stdin` và `stdout` bằng các bản tin JSON-RPC. Khi server cần thông báo cập nhật, notification đi qua kênh giao thức mà client đang lắng nghe.

- `stdout` dành riêng cho JSON-RPC; không in `System.out.println` hoặc log vào đó.
- `stderr` phù hợp cho chẩn đoán và log.
- Khi process chết hoặc client ngắt, subscription trong phiên đó không nên bị xem là còn hoạt động mãi mãi.
- Client có thể phải khởi động lại, khởi tạo phiên và đăng ký lại URI sau khi reconnect.

### 7.2. Streamable HTTP

Với MCP qua Streamable HTTP, server có thể gửi thông điệp qua HTTP response dạng SSE khi phiên bản và transport hỗ trợ. Cách server thực hiện **server-initiated notifications** phụ thuộc cơ chế stream, session và bản triển khai; có thể liên quan tới GET SSE stream hoặc stream HTTP đang mở hợp lệ.

Điều kiện để notification đến client:

1. Client có cơ chế nhận notification qua transport đã chọn.
2. Session/correlation của lời gọi còn hợp lệ và server biết nơi phát.
3. Proxy hoặc load balancer không giữ các SSE event trong buffer tới khi request kết thúc.
4. Timeout ở client, ingress và reverse proxy không cắt kết nối quá sớm.
5. Header phiên như `Mcp-Session-Id` được bảo toàn khi phiên bản/triển khai sử dụng.

Một cấu hình Nginx có thể cần tắt response buffering cho endpoint MCP dùng SSE:

~~~nginx
location /mcp {
    proxy_pass http://mcp_backend;
    proxy_http_version 1.1;
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 300s;  # Giá trị ví dụ, cần dựa trên workload
}
~~~

Đây là **đoạn cấu hình minh họa**. Không sao chép `300s` thành mặc định cho mọi hệ thống. Một load balancer phía ngoài có thể giới hạn thời gian thấp hơn. Không tự thêm WebSocket upgrade header vì SSE không phải WebSocket.

### 7.3. Notification có thể bị bỏ lỡ

**Subscription không tự đồng nghĩa với hệ thống message queue bảo đảm giao hàng.** Nếu mạng bị ngắt hoặc client reconnect, các cập nhật xảy ra trong khoảng trống có thể không đến được client, trừ khi transport/server có cơ chế resume được phiên bản đó hỗ trợ và ứng dụng sử dụng đúng.

Một chiến lược khôi phục an toàn:

~~~text
Mất kết nối hoặc session hết hạn
    ↓
Đánh dấu cache đang có là có thể cũ
    ↓
Kết nối lại và initialize/capability check
    ↓
Đăng ký lại các URI vẫn cần theo dõi
    ↓
Đọc lại dữ liệu hiện tại qua resources/read
    ↓
Khôi phục hiển thị/ChatClient context
~~~

Nếu SDK/transport có cơ chế nối lại event bằng `Last-Event-ID` và server hỗ trợ resumability, có thể tận dụng theo hợp đồng thực tế; **không mặc định nó có ở mọi server**. Dù có resume, nên có chiến lược đọc lại khi mất đồng bộ.

## 8. Bảo mật và kiểm soát quyền khi subscribe

Subscription làm tăng trách nhiệm của MCP Server: không chỉ bảo vệ một lần đọc, mà còn bảo vệ **mọi thông báo gửi trong tương lai**.

### 8.1. Không lấy URI làm bằng chứng được phép đọc

Một URI như:

~~~text
orders://tenant-b/DH-108/summary
~~~

không tự cấp quyền cho caller thuộc tenant A. Server phải phân giải URI, xác định tenant và kiểm tra policy dựa trên danh tính đã xác thực.

Với HTTP, identity phải đến từ cơ chế xác thực đáng tin cậy, không phải `tenantId` do LLM tự gửi trong `arguments` hoặc một header tự khai chưa được xác minh. Với STDIO, phải xác định ranh giới tin cậy của host/tiến trình; không giả mạo identity người dùng từ metadata.

### 8.2. Kiểm quyền ở nhiều thời điểm

| Thời điểm | Kiểm tra cần có |
| --- | --- |
| `resources/list` | Chỉ công bố resource caller được phép biết |
| `resources/subscribe` | Chỉ chấp nhận URI nằm trong quyền đọc/theo dõi của caller |
| `resources/read` | Xác thực và kiểm quyền cho chính lần đọc |
| Trước khi phát `updated` | Không gửi event tới người nhận đã mất quyền/phiên không hợp lệ |
| Khi hủy hoặc session đóng | Dọn subscription, bộ nhớ và state có liên quan |

Nếu quyền thay đổi sau khi subscribe, server phải ngăn rò rỉ về sau. Client cũng phải xử lý lỗi `resources/read` do không còn quyền, xóa hoặc vô hiệu hóa nội dung cache nhạy cảm theo chính sách ứng dụng.

### 8.3. Giới hạn tài nguyên

Để tránh subscription làm cạn bộ nhớ hoặc đẩy quá nhiều thông báo:

- Giới hạn số URI theo dõi trên một session/người gọi.
- Giới hạn kích thước URI và kiểm tra syntax trước khi ánh xạ.
- Dùng whitelist scheme, loại URI và phạm vi tenant phù hợp.
- Coalesce/throttle các sự kiện thay đổi dồn dập khi chỉ cần đọc trạng thái mới nhất.
- Dọn subscription khi client hủy, phiên hết hạn hoặc server shutdown.
- Log tên method, URI đã che thông tin nhạy cảm, thời gian và mã lỗi; tránh đưa token hoặc dữ liệu resource vào log.

Không dùng `notifications/resources/updated` như kênh phát dữ liệu nhạy cảm; nó chỉ cần định danh resource có thay đổi theo hợp đồng.

## 9. Tối ưu việc đọc lại và tránh race condition

Khi một resource thay đổi nhiều lần nhanh chóng, server có thể gửi nhiều notification. Một client ngây thơ gọi `resources/read` cho từng notification, khiến một URI được đọc hàng chục lần trong vài giây.

### 9.1. Coalescing ở client

Một chiến lược:

~~~text
onResourceUpdated(uri):
    markDirty(uri)
    if not refreshInProgress(uri):
        scheduleRefresh(uri)

refresh(uri):
    do:
        clearDirty(uri)
        content = readResource(uri)
        updateCacheIfValid(content)
    while dirty(uri) and refreshAttemptsWithinLimit
~~~

Đây là **pseudocode**, cần giới hạn retry, backoff và việc đóng phiên. Nếu notification đến trong lúc đọc, cờ dirty sẽ được đặt lại và client có thể refresh lần nữa. Với response đến sai thứ tự, dùng version/timestamp đáng tin cậy của nội dung nếu resource công bố chúng, không lấy thứ tự completion làm bằng chứng dữ liệu mới hơn.

### 9.2. Server gửi notification sau khi dữ liệu sẵn sàng

Khi trạng thái đơn hàng thay đổi trong một giao dịch:

1. Hoàn tất transaction nghiệp vụ.
2. Phát domain event theo cơ chế bền vững phù hợp.
3. Xác định resource URI bị ảnh hưởng.
4. Thông báo cho những subscription còn hiệu lực.
5. Client đọc lại và nhìn thấy nội dung mới đã commit.

Nếu phát `updated` **trước khi transaction commit**, client có thể đọc lại mà vẫn nhận nội dung cũ. Đây là lỗi đồng bộ hóa hay gặp. Với hệ thống phân tán, cân nhắc outbox/event bus phù hợp để không mất sự kiện quan trọng giữa commit và phát notification. Tuy nhiên, đây là thiết kế ứng dụng; MCP không tự cung cấp cơ chế giao dịch database.

### 9.3. Không xem notification là lịch sử đầy đủ

Mỗi notification chỉ nói resource đã đổi, không hứa cung cấp số thứ tự liên tục hoặc mọi phiên bản trung gian. Nếu nghiệp vụ cần lịch sử thay đổi chính xác (ví dụ audit tài chính), hãy cung cấp một API/resource lịch sử hoặc cơ chế sự kiện bền vững riêng. Subscription MCP nên được dùng để **kích hoạt làm mới trạng thái**, không thay thế hệ thống audit.

## 10. Xử lý lỗi và hành vi suy giảm

| Tình huống | Ứng xử khuyến nghị |
| --- | --- |
| `resources.subscribe` không được công bố | Không gọi subscribe; read theo nhu cầu hoặc polling phù hợp |
| Server không biết `resources/subscribe` | Kiểm tra phiên bản/capability; không retry vô hạn |
| URI không tồn tại | Báo lỗi rõ ràng; cập nhật catalog nếu cần |
| URI có nhưng không có quyền đọc | Từ chối theo policy; không lộ nội dung nhạy cảm |
| Subscription được chấp nhận nhưng client không nhận notification | Kiểm tra transport, callback, session, SSE buffering và lỗi kết nối |
| Notification tới nhưng `resources/read` thất bại tạm thời | Retry có giới hạn/backoff, giữ trạng thái dirty |
| Resource bị xóa sau khi subscribe | Cập nhật catalog/cache; xử lý hủy và trạng thái không còn đọc được |
| Session hết hạn | Kết nối lại, thương lượng capability, đăng ký lại và đọc lại |
| Nhiều event trùng nhau | Coalesce; đọc trạng thái hiện tại thay vì áp delta |
| Một event tới sau khi client unsubscribe | Bỏ qua theo state hiện tại; không sử dụng cache đã hủy |
| Tool hoặc thao tác ghi thay đổi resource | Chỉ phát thông báo sau khi dữ liệu đã commit |

Các lỗi JSON-RPC ở tầng method/params khác với lỗi đọc resource hoặc lỗi phân quyền nghiệp vụ. Khi kiểm thử, ghi nhận **response thực tế** của SDK đã chọn thay vì đoán mọi lỗi đều có một mã chung.

## 11. Ma trận kiểm thử subscription cho Spring AI MCP

Một bộ kiểm thử đầu-cuối nên bao gồm:

| Mã | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| C1 | Server công bố `subscribe: true`, URI hợp lệ | Client đăng ký thành công |
| C2 | Server không công bố `subscribe` | Client không gọi method không hỗ trợ |
| C3 | Server công bố `listChanged: true` nhưng không có `subscribe` | Client chỉ xử lý thay đổi catalog, không tự đăng ký nội dung |
| C4 | Subscribe rồi gọi `resources/read` | Có dữ liệu ban đầu |
| C5 | Resource đã đăng ký đổi nội dung | Nhận `updated(uri)`, sau đó đọc được nội dung mới |
| C6 | Resource khác không đăng ký đổi | Không coi event đó là dữ liệu của URI đang theo dõi |
| C7 | URI mới được công bố | `list_changed` khi hỗ trợ; client lấy lại catalog |
| C8 | Client gửi `resources/unsubscribe` | Server ngừng theo dõi/đẩy event theo hợp đồng |
| C9 | Hai tenant đăng ký URI của nhau | Server từ chối truy cập trái quyền |
| C10 | Quyền bị thu hồi sau khi subscribe | Không rò dữ liệu; read mới bị từ chối |
| C11 | Mất kết nối đúng lúc resource thay đổi | Client reconnect, đăng ký lại, đọc lại và đồng bộ cache |
| C12 | 10 thay đổi dồn dập trên một URI | Client không tạo bão `resources/read`; trạng thái cuối chính xác |
| C13 | SSE bị proxy buffer | Phát hiện event đến muộn; sửa cấu hình proxy |
| C14 | Resource thay đổi trước khi transaction commit | Test phát hiện client đọc dữ liệu cũ; sửa thứ tự phát event |
| C15 | Nâng Spring AI/MCP SDK | Capability/API thực tế được xác minh, tests vẫn pass |

### 11.1. Kiểm chứng wire protocol

Với phiên bản có `resources/subscribe`:

1. Kết nối MCP Client với MCP Server qua STDIO hoặc Streamable HTTP.
2. Gửi `initialize` và kiểm tra `capabilities.resources` thực tế.
3. Hoàn tất vòng đời khởi tạo, xác nhận server hỗ trợ subscription.
4. Gửi `resources/subscribe` với URI cụ thể và đọc lại bằng `resources/read`.
5. Thay đổi dữ liệu nguồn bằng thao tác nghiệp vụ được phép.
6. Quan sát server phát `notifications/resources/updated` đúng URI và **không có `id`**.
7. Gọi lại `resources/read`, xác nhận nhận trạng thái mới sau commit.
8. Gửi `resources/unsubscribe` và thử thay đổi tiếp.
9. Lặp lại với thiếu quyền, URI lạ, mất kết nối, session mới và nhiều client đồng thời.

Nếu SDK tự động hóa một số bước, vẫn cần kiểm tra **thông điệp và hành vi thực tế**; không xem việc đăng ký callback Java là bằng chứng toàn bộ transport hoạt động.

### 11.2. Phân biệt lỗi Spring AI với lỗi giao thức

Nếu `ChatClient` vẫn trả lời nội dung cũ sau khi có `updated`, kiểm tra theo thứ tự:

- MCP Client đã nhận notification chưa?
- Handler đã gọi lại `resources/read` chưa?
- Cache của ứng dụng đã được làm mới chưa?
- Nội dung mới có được đưa vào prompt/context của lần gọi model tiếp theo không?
- Có đang giữ một bản snapshot context cũ trong cuộc hội thoại không?

Subscription có thể hoạt động đúng ở tầng MCP nhưng ứng dụng vẫn không đưa nội dung mới cho mô hình. Đây là lỗi **tích hợp dữ liệu vào `ChatClient`**, không nhất thiết là lỗi MCP Server.

## 12. Bài thực hành

**Bối cảnh:** Xây dựng Spring AI MCP Server cung cấp resource `orders://tenant-a/DH-108/summary`. Nội dung chứa `orderId`, `status` và `version`. Một MCP Client dùng `ChatClient` để trả lời tình trạng đơn hàng và muốn nhận biết khi nội dung thay đổi.

**Yêu cầu thực hiện:**

1. Công bố resource với URI ổn định và content type phù hợp; triển khai đọc nội dung hiện tại qua `resources/read`.
2. Từ server đang chạy, xem kết quả `initialize` và xác nhận capability cho subscription của phiên bản thực tế.
3. Nếu server/SDK hỗ trợ, đăng ký URI bằng `resources/subscribe`; nếu không, dùng read theo nhu cầu hoặc polling có giới hạn.
4. Sau khi đăng ký, đọc bản ban đầu. Thay trạng thái đơn từ `PROCESSING` sang `SHIPPED` thông qua logic nghiệp vụ và commit dữ liệu.
5. Dùng cơ chế notification mà SDK đang hỗ trợ để phát `notifications/resources/updated` tới client đã đăng ký và còn quyền; client đọc lại nội dung.
6. Thử thêm và xóa resource trong catalog; phân biệt `notifications/resources/list_changed` với `updated`.
7. Gửi `resources/unsubscribe`, xác minh client không còn xử lý cập nhật của URI đó.
8. Ngắt kết nối khi cập nhật đang diễn ra rồi reconnect, đăng ký và đọc lại, xác nhận cache không giữ trạng thái cũ mãi mãi.
9. Thử caller khác tenant, thu hồi quyền, nhiều notification nhanh và chạy qua HTTP proxy có SSE buffering.
10. Đưa nội dung mới vào lần tạo ngữ cảnh kế tiếp của `ChatClient`; quan sát model trả lời theo dữ liệu cập nhật.

**Tiêu chí hoàn thành:** client chỉ subscribe khi capability/phương thức hỗ trợ; resource thay đổi thì notification đến đúng đối tượng hoặc có phương án refresh khi không hỗ trợ; không tiết lộ URI/nội dung trái quyền; sau mất kết nối có thể tự đồng bộ bằng đọc lại; luồng `ChatClient` không phụ thuộc vào cache lỗi thời.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Server công bố `resources.listChanged: true` nhưng không có `resources.subscribe`. Client có thể gọi `resources/subscribe` không?  
**Trả lời:** Không nên. `listChanged` chỉ là khả năng thông báo thay đổi danh sách. Cần khả năng subscription được phiên bản giao thức hỗ trợ và công bố riêng.

**Câu 2.** Nhận `notifications/resources/updated` là đã có toàn bộ dữ liệu mới chưa?  
**Trả lời:** Chưa. Notification thường chỉ chứa URI. Client cần gọi `resources/read` để lấy nội dung hiện tại.

**Câu 3.** Nên đọc trước hay đăng ký trước khi xây dựng cache đồng bộ?  
**Trả lời:** Thường nên subscribe thành công trước rồi read, để giảm khoảng trống có thể bỏ lỡ thay đổi; vẫn phải xử lý notification đến đồng thời với lần đọc.

**Câu 4.** Khi một resource mới xuất hiện, notification nào phù hợp?  
**Trả lời:** `notifications/resources/list_changed` nếu server công bố `listChanged` và phiên bản hỗ trợ; client có thể gọi lại `resources/list`.

**Câu 5.** Một URI có đúng cú pháp có được mặc nhiên subscribe không?  
**Trả lời:** Không. Server phải kiểm tra quyền và khả năng theo dõi resource cụ thể.

**Câu 6.** Tại sao client cần đọc lại khi reconnect, kể cả trước đó đã subscribe?  
**Trả lời:** Notification trong lúc mất kết nối có thể không được nhận, trừ khi có cơ chế resume được triển khai và dùng đúng. Đọc lại là cách đồng bộ trạng thái hiện tại.

**Câu 7.** Spring AI `ChatClient` có tự động thay đổi câu trả lời khi MCP Client nhận `updated` không?  
**Trả lời:** Không mặc nhiên. Ứng dụng phải cập nhật dữ liệu/cache và đưa bản mới vào ngữ cảnh của lần gọi model tiếp theo.

**Câu 8.** Tại sao server nên phát notification sau khi transaction commit?  
**Trả lời:** Để khi client đọc lại, nó có thể thấy dữ liệu đã được lưu. Phát trước commit dễ khiến client refresh mà vẫn nhận trạng thái cũ.

## Ghi nhớ

**Theo dõi MCP Resource là tính năng phụ thuộc capability và phiên bản giao thức.** Khi server hỗ trợ, client có thể dùng `resources/subscribe` cho URI cụ thể, nhận `notifications/resources/updated` rồi đọc lại nội dung bằng `resources/read`; kết thúc thì `resources/unsubscribe`. `resources.listChanged` là khả năng riêng dành cho thay đổi danh sách resource. Với Spring AI MCP, phải kiểm tra API thực tế của SDK/transport, xác thực quyền ở mỗi giai đoạn, xử lý mất kết nối và cập nhật cache mà `ChatClient` sử dụng. Subscription giúp phát hiện thay đổi, nhưng **không thay thế kiểm thử phân quyền, cơ chế khôi phục và việc đọc trạng thái hiện tại**.
