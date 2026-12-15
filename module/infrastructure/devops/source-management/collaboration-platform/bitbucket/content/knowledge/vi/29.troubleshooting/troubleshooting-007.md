# Chẩn đoán webhook không đến, bị gửi lặp hoặc lỗi chữ ký

Webhook giúp Bitbucket Data Center gửi thông báo HTTP tới hệ thống khác khi có sự kiện trong repository, pull request hoặc project. Jenkins/Bamboo có thể nhận push event để chạy build; hệ thống chat có thể nhận thông báo PR; dịch vụ tự động hóa có thể xử lý trạng thái review hoặc merge.

Khi webhook không đến, xuất hiện nhiều lần hoặc bị endpoint từ chối vì chữ ký, cần xác định lỗi nằm ở **cấu hình sự kiện, hàng đợi dispatch, kết nối từ Bitbucket, endpoint nhận hay bước xác thực payload**. Bài này hướng dẫn lần theo từng chặng, sử dụng Event log, application logs, JMX và phép kiểm tra HMAC để tìm nguyên nhân.

> **Phạm vi:** Bitbucket Data Center tự quản lý. Các đường dẫn UI và cấu hình minh họa theo tài liệu Data Center 11.0; tên menu có thể khác đôi chút theo phiên bản. Các giá trị mặc định trong `bitbucket.properties` phải được đối chiếu với tài liệu đúng version trước khi thay đổi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả vòng đời webhook từ event trong Bitbucket đến HTTP endpoint.
2. Kiểm tra webhook ở cấp project và repository, event được chọn và trạng thái Active.
3. Dùng Event log và request details để phân biệt event chưa phát sinh, invocation bị skip và request đã gửi.
4. Đọc các HTTP status, timeout, TLS và network error để khoanh vùng lỗi.
5. Phát hiện queue saturation, circuit breaker và dispatch backlog.
6. Phân biệt event hợp lệ với webhook bị gửi nhiều lần do cấu hình trùng hoặc nhiều branch/event.
7. Thiết kế endpoint idempotent để xử lý duplicate delivery an toàn.
8. Xác minh `X-Hub-Signature` bằng HMAC-SHA256 trên raw request body.
9. Chẩn đoán secret sai, thuật toán không khớp và payload bị thay đổi qua middleware/proxy.
10. Bật log TRACE/DEBUG có giới hạn thời gian, dùng JMX và trả log về INFO sau điều tra.
11. Xây dựng runbook kiểm thử và bằng chứng đóng sự cố.

## 2. Webhook hoạt động như thế nào?

Một webhook gồm ít nhất:

- **Event:** sự kiện cần theo dõi, ví dụ repository push hoặc pull request opened.
- **URL:** địa chỉ HTTP(S) của endpoint nhận payload.
- **Authentication (tùy chọn):** secret token hoặc Basic authentication.
- **Payload:** dữ liệu mô tả actor, repository, branch, commit hoặc pull request liên quan.

Khi event phù hợp xảy ra, Bitbucket tạo webhook invocation, đưa công việc vào dispatch queue, gửi HTTP request đến URL và ghi nhận kết quả.

```mermaid
flowchart TD
    A["Người dùng thực hiện thao tác trong Bitbucket"] --> B["Event được phát sinh"]
    B --> C["Webhook filter: event + scope + Active"]
    C --> D{"Có webhook phù hợp?"}
    D -->|"Không"| E["Không tạo invocation"]
    D -->|"Có"| F["Đưa vào dispatch queue"]
    F --> G{"Queue và dispatcher sẵn sàng?"}
    G -->|"Không"| H["Timeout / skip / circuit breaker"]
    G -->|"Có"| I["Gửi HTTP(S) request"]
    I --> J["DNS / TCP / TLS / proxy"]
    J --> K["Endpoint nhận raw body + headers"]
    K --> L["Xác minh secret / chữ ký"]
    L --> M{"Payload hợp lệ?"}
    M -->|"Không"| N["Endpoint trả lỗi hoặc từ chối"]
    M -->|"Có"| O["Ghi nhận bền vững / enqueue xử lý"]
    O --> P["Trả HTTP 2xx"]
    P --> Q["Xử lý nghiệp vụ bất đồng bộ"]
```

Lỗi ở mỗi chặng có biểu hiện khác nhau. Ví dụ, nếu Event log không có invocation thì cần kiểm tra event/scope; nếu có invocation nhưng request timeout thì kiểm tra network và endpoint; nếu endpoint trả 401 thì kiểm tra authentication hoặc chữ ký.

## 3. Xác nhận webhook được cấu hình đúng

Webhook có thể được tạo ở hai cấp:

- **Project-level webhook:** do project admin quản lý và được kế thừa bởi các repository trong project.
- **Repository-level webhook:** do repository admin quản lý, chỉ áp dụng cho repository tương ứng.

### Kiểm tra cấu hình

1. Mở project hoặc repository liên quan.
2. Chọn **Project Settings → Webhooks** hoặc **Repository Settings → Webhooks**.
3. Xác nhận webhook tồn tại và đang **Active**.
4. Kiểm tra URL, scheme `https://`, hostname, port, context path và route.
5. Xác nhận đúng event đã được chọn.
6. Kiểm tra authentication method, secret và cấu hình SSL/TLS.
7. Dùng **Test connection** nếu phù hợp.
8. Tạo một event thực tế có kiểm soát và xem Event log.

Không mặc định rằng webhook ở cấp project chỉ hiển thị ở project. Project-level webhook được kế thừa và cũng có thể xuất hiện trong danh sách webhook của repository. Khi điều tra duplicate, phải kiểm tra cả hai cấp.

### Event có khớp với thao tác không?

Một số event thường dùng:

| Nhóm | Event | Ví dụ thao tác |
| --- | --- | --- |
| Repository | Push | Push commit lên một branch |
| Repository | Modified | Đổi tên repository |
| Repository | Forked | Fork repository |
| Repository | Comment added | Thêm comment vào commit |
| Pull request | Opened | Tạo PR |
| Pull request | Source branch updated | Push thêm commit vào source branch của PR |
| Pull request | Reviewers updated | Thay đổi reviewer |
| Pull request | Approved | Approve PR |
| Pull request | Changes requested | Yêu cầu thay đổi |
| Pull request | Merged | Merge PR |
| Pull request | Declined | Decline PR |

Một webhook có thể được cấu hình cho nhiều event. Nếu chỉ chọn `Repository push` thì việc mở PR hoặc thêm reviewer sẽ không kích hoạt webhook đó.

Nguồn: [Manage webhooks — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/manage-webhooks-938025878.html).

## 4. Bắt đầu chẩn đoán từ Event log

Event log là điểm bắt đầu tốt nhất vì nó cho biết Bitbucket có ghi nhận invocation và kết quả gửi hay không.

### Các bước

1. Mở trang Webhooks tại đúng project/repository.
2. Tìm webhook đang gặp sự cố.
3. Trong cột **Actions**, chọn **View details**.
4. Mở các request mới nhất.
5. Ghi lại event, thời gian, status và chi tiết request.
6. So sánh với access log/application log của endpoint nhận.

### Diễn giải ban đầu

| Kết quả trong Event log | Hướng điều tra |
| --- | --- |
| Không có request mới | Event chưa phát sinh, event chưa chọn, webhook inactive, scope sai hoặc filter không khớp. |
| Request bị skipped | Kiểm tra circuit breaker, dispatch queue, số invocation đang chạy và JMX. |
| Timeout | Endpoint phản hồi chậm, kết nối không hoàn tất, proxy/firewall hoặc TLS handshake. |
| Network error | DNS, route, firewall, port, proxy hoặc endpoint không lắng nghe. |
| HTTP 401/403 | Basic auth, secret/signature, endpoint authorization hoặc WAF. |
| HTTP 404/405 | URL path sai, route không tồn tại hoặc endpoint không chấp nhận POST. |
| HTTP 429 | Endpoint hoặc gateway rate-limit request. |
| HTTP 5xx | Endpoint nhận request nhưng lỗi trong xử lý hoặc dependency phía sau. |
| HTTP 2xx nhưng không có hành động | Endpoint đã nhận; kiểm tra queue nội bộ, business logic, filter và log của consumer. |

Một status 2xx chứng minh endpoint đã trả phản hồi thành công cho HTTP request; nó không chứng minh công việc nghiệp vụ phía sau đã hoàn tất. Endpoint nên lưu request hoặc enqueue công việc bền vững trước khi trả 2xx.

## 5. Webhook không xuất hiện trong Event log

Nếu thao tác đã thực hiện nhưng không có request mới, kiểm tra theo thứ tự:

### 5.1. Xác nhận event thực sự xảy ra

- Thử push một commit mới vào branch thử nghiệm.
- Xác nhận PR đã được tạo hoặc trạng thái đã thay đổi.
- Ghi thời gian và timezone.
- Xác định chính xác project key, repository slug và branch.

### 5.2. Xác nhận scope và inheritance

- Kiểm tra project-level webhook có áp dụng cho repository không.
- Kiểm tra repository-level webhook có đang Active không.
- Tìm webhook trùng URL ở cả hai cấp.
- Xác nhận project/repository không bị nhầm giữa môi trường test và production.

### 5.3. Xác nhận event và URL

- Event có được chọn không?
- URL có đúng endpoint nhận không?
- Có context path như `/bitbucket` bị thiếu không?
- Có nhầm `http` và `https`, hostname, port hoặc route không?
- Endpoint có chấp nhận HTTP POST không?

### 5.4. Kiểm tra plugin và log

Nếu webhook feature không hoạt động trên toàn instance, kiểm tra trạng thái các app/plugin webhook trong **Administration → Manage apps** và application logs. Không vô hiệu hóa hoặc cài lại plugin trên production chỉ để thử; trước tiên thu thập log, version và trạng thái plugin.

## 6. Webhook bị skip: queue đầy và circuit breaker

Bitbucket sử dụng dispatch queue và circuit breaker để bảo vệ ứng dụng khi endpoint liên tục lỗi hoặc lượng request vượt khả năng xử lý.

### Queue đầy

Webhook event phải được thêm vào dispatch queue trước khi được gửi. Nếu queue đầy, event mới có thể chờ đến khi hết thời gian cho phép rồi bị skip.

Atlassian Support mô tả trường hợp này trong bài [Webhook events are skipped because the queue is full](https://support.atlassian.com/bitbucket-data-center/kb/webhook-events-are-skipped-because-the-queue-is-full/).

### Circuit breaker

Nếu một webhook liên tục thất bại, Bitbucket có thể đánh dấu webhook không khỏe và skip invocation trong một khoảng thời gian. Mặc định `plugin.webhooks.http.backoff.trigger.count` là **5 lần thất bại liên tiếp** theo tài liệu cấu hình Data Center 11.0. Thời gian backoff tăng theo cấu hình. Một request thành công sẽ xóa chuỗi failure count của webhook đó.

Không nên coi skip là lỗi mất event do endpoint đơn thuần. Nó có thể là dấu hiệu endpoint đã lỗi nhiều lần, queue đang nghẽn hoặc quá nhiều invocation đồng thời.

### Các cấu hình queue đáng chú ý

Tài liệu Bitbucket Data Center 11.0 liệt kê các giá trị mặc định sau:

| Property | Default 11.0 | Ý nghĩa |
| --- | ---: | --- |
| `plugin.webhooks.dispatch.queue.size` | `250` | Số phần tử tối đa trong dispatch queue |
| `plugin.webhooks.dispatch.queue.timeout` | `250` ms | Thời gian tối đa chờ để được đưa vào queue khi queue đầy |
| `plugin.webhooks.dispatch.inflight.max` | `500` | Số request tối đa đang chạy hoặc chờ HTTP connection |
| `plugin.webhooks.http.backoff.trigger.count` | `5` | Số lần lỗi liên tiếp trước khi webhook bị coi là unhealthy |
| `plugin.webhooks.connection.timeout` | `20000` ms | Timeout thiết lập TCP connection |
| `plugin.webhooks.socket.timeout` | `20000` ms | Thời gian chờ dữ liệu phản hồi |
| `plugin.webhooks.signature.algorithm` | `sha256` | Thuật toán ký payload khi webhook có secret |

Đây là giá trị mặc định của tài liệu 11.0; kiểm tra `bitbucket.properties` và documentation của version thực tế trước khi thay đổi.

### Không tăng queue ngay khi thấy skip

Trước khi tăng `plugin.webhooks.dispatch.queue.size`, hãy xác định:

- Endpoint có chậm hoặc trả lỗi không?
- Có quá nhiều webhook trùng URL không?
- Có một consumer đang xử lý đồng bộ công việc nặng trước khi phản hồi không?
- Có quá nhiều event phát sinh cùng lúc không?
- Có nhiều request đang chờ cùng một host không?
- Có plugin bên thứ ba tạo thêm event hoặc tiêu thụ event thread không?

Tăng queue chỉ tạo thêm khả năng đệm; nếu endpoint vẫn xử lý chậm, backlog sẽ tiếp tục tăng. Atlassian khuyến nghị thử thay đổi queue ở môi trường thấp hơn và tăng dần theo change management.

## 7. Bật log chi tiết để theo dõi dispatch

Khi Event log chưa đủ thông tin, Atlassian Support hướng dẫn bật log chi tiết cho ba class sau:

| Logger | Mức log gợi ý | Thông tin |
| --- | --- | --- |
| `com.atlassian.bitbucket.internal.webhook.ApplicationWebhookEventDispatcher` | TRACE | Event được publish và project/repository nguồn |
| `com.atlassian.webhooks.internal.DefaultWebhookService` | TRACE | Queue ID, webhook ID và invocation ID |
| `com.atlassian.webhooks.internal.publish.DefaultWebhookDispatcher` | DEBUG | Bắt đầu dispatch, request thành công hoặc bị skip |

### Ví dụ bật log qua REST API

Thay `<BITBUCKET_BASE_URL>` bằng base URL thực tế, bao gồm context path nếu có. Dùng tài khoản system administrator; không ghi password vào shell history.

```bash
curl -u <admin-user> \
  -X PUT \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  "https://<BITBUCKET_BASE_URL>/rest/api/latest/logs/logger/com.atlassian.bitbucket.internal.webhook.ApplicationWebhookEventDispatcher/TRACE"

curl -u <admin-user> \
  -X PUT \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  "https://<BITBUCKET_BASE_URL>/rest/api/latest/logs/logger/com.atlassian.webhooks.internal.DefaultWebhookService/TRACE"

curl -u <admin-user> \
  -X PUT \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  "https://<BITBUCKET_BASE_URL>/rest/api/latest/logs/logger/com.atlassian.webhooks.internal.publish.DefaultWebhookDispatcher/DEBUG"
```

Tên logger và endpoint REST phải được xác minh theo version đang chạy. Lệnh ví dụ dùng `curl -u <admin-user>` để công cụ hỏi password tương tác; tránh đặt password trực tiếp trong command line.

### Cần tìm gì trong log?

- `Publishing webhook event`: event đã được phát sinh.
- `Adding to webhook service dispatch queue`: event đã vào queue.
- `A new webhook invocation has been created`: Bitbucket đã tạo invocation cho webhook cụ thể.
- `Webhook has started execution`: dispatcher bắt đầu xử lý.
- `Request has completed ... Status code = 200`: endpoint trả kết quả thành công.
- `Skipping webhook invocation`: invocation đã bị bỏ qua; cần tìm lý do và trạng thái queue/backoff.

Các log có thể cung cấp **webhook ID**, **invocation request ID** và **queue ID**. Dùng chúng để nối log của Bitbucket với log gateway và endpoint.

### Luôn trả log về INFO

Sau khi điều tra xong, đặt ba logger về `INFO` bằng cùng REST endpoint và thay mức log ở cuối URL thành `/INFO`. Không để TRACE/DEBUG bật lâu trên production vì log volume có thể tăng nhanh và chứa thông tin request nhạy cảm.

Nguồn: [Atlassian Support — Webhook events are skipped because the queue is full](https://support.atlassian.com/bitbucket-data-center/kb/webhook-events-are-skipped-because-the-queue-is-full/).

## 8. Dùng JMX để quan sát webhook

Bitbucket cung cấp webhook statistics qua JMX. Khi sự cố xảy ra theo đợt hoặc chỉ xuất hiện lúc tải cao, JMX giúp kiểm tra xu hướng thay vì chỉ nhìn một request.

Theo dõi các nhóm số liệu mà phiên bản đang chạy công bố:

MBean `com.atlassian.webhooks:name=Webhooks` cung cấp các thuộc tính hữu ích:

| JMX attribute | Ý nghĩa khi điều tra |
| --- | --- |
| `PublishCount` | Số event được publish có khả năng kích hoạt webhook; một publish có thể tạo nhiều dispatches. |
| `DispatchCount` | Tổng số webhook dispatch đã được thực hiện. |
| `DispatchSuccessCount` | Số dispatch nhận HTTP response thành công. |
| `DispatchRejectedCount` | Số dispatch bị từ chối thực thi, ví dụ do circuit breaker hoặc quá nhiều request đang in-flight. |
| `DispatchInFlightCount` | Số dispatch đã được kích hoạt nhưng chưa có kết quả cuối. |
| `DispatchFailureCount` | Số request đã gửi nhưng HTTP response báo lỗi (non-2xx). |
| `DispatchErrorCount` | Số request gặp lỗi trong quá trình dispatch. |

So sánh `PublishCount`, `DispatchCount`, `DispatchSuccessCount` và `DispatchRejectedCount` để biết event đã được phát sinh nhưng dispatch có bị từ chối hay không. Nếu `DispatchFailureCount` tăng, kiểm tra status code phía endpoint; nếu `DispatchErrorCount` tăng, kiểm tra network/TLS/dispatch logs.

Đối chiếu số liệu JMX với thời gian xảy ra sự cố, Event log, application logs và metrics của endpoint nhận. Nếu số invocation tăng nhưng số request thành công không tăng tương ứng, kiểm tra queue, outbound connections và khả năng xử lý endpoint.

Tham khảo [Enabling JMX counters for performance monitoring](https://confluence.atlassian.com/bitbucketserver/enabling-jmx-counters-for-performance-monitoring-776640189.html) và phần Webhooks trong [Configuration properties — Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html).

## 9. Endpoint không kết nối được: DNS, firewall và proxy

Webhook là request **đi ra từ Bitbucket tới endpoint**. Kiểm tra kết nối từ application node, không chỉ thử URL trên laptop của quản trị viên.

### Kiểm tra theo lớp

| Lớp | Câu hỏi | Ví dụ lỗi |
| --- | --- | --- |
| DNS | Node có phân giải hostname đúng không? | `NXDOMAIN`, sai IP, split DNS |
| Route | Node có route tới mạng đích không? | Network unreachable |
| Firewall | Outbound port có được phép không? | Connection timeout/refused |
| Proxy | Bitbucket có cần outbound proxy không? | Proxy auth/connection failure |
| TLS | Certificate chain, hostname và expiry có hợp lệ không? | TLS handshake/PKIX error |
| HTTP | URL path và method có đúng không? | 404, 405, redirect |
| Endpoint | Service có lắng nghe và đủ capacity không? | 5xx, timeout, 429 |

### Kiểm tra kết nối từ application node

Ví dụ kiểm tra DNS và TLS/HTTP tới một endpoint thử nghiệm được phép truy cập:

```bash
# Kiểm tra DNS
nslookup hooks.example.internal

# Kiểm tra kết nối HTTPS và certificate chain
curl -v --connect-timeout 5 https://hooks.example.internal/bitbucket/events
```

Lệnh `curl` này là kiểm tra đường kết nối/HTTP tổng quát, không tạo một webhook event có chữ ký của Bitbucket. Không dùng URL production hoặc endpoint nhạy cảm nếu chưa được chủ dịch vụ cho phép kiểm tra.

### Reverse proxy và load balancer

- Xác nhận proxy cho phép outbound POST tới endpoint.
- Kiểm tra URL rewrite, path prefix và redirect.
- Đảm bảo request body và headers không bị middleware sửa.
- Xác nhận gateway không chặn `X-Hub-Signature`, `X-Event-Key` hoặc `X-Request-Id`.
- Kiểm tra timeout ở proxy không ngắn hơn thời gian endpoint cần để nhận và xác nhận request.
- Kiểm tra WAF/rate limiter có trả 403/429 hay không.

Nếu một cluster có nhiều application nodes, xác nhận DNS, firewall và truststore trên tất cả node. Một node có thể gửi thành công trong khi node khác bị chặn bởi cấu hình mạng hoặc chứng chỉ khác nhau.

## 10. Đọc HTTP status và xử lý phía endpoint

Bitbucket gửi request tới URL đã cấu hình; endpoint cần phản hồi nhanh và có status phù hợp.

| Kết quả | Nguyên nhân thường gặp | Việc cần làm |
| --- | --- | --- |
| `200` / `202` | Endpoint chấp nhận request | Xác minh event đã được ghi bền vững hoặc enqueue. |
| `301` / `302` | URL redirect, thay đổi scheme/host/path | Cấu hình URL đích trực tiếp, tránh phụ thuộc redirect. |
| `400` | Payload không đúng schema hoặc parser lỗi | Lưu request mẫu an toàn, kiểm tra parser và version schema. |
| `401` | Secret/Basic auth không hợp lệ | Kiểm tra credential và HMAC. |
| `403` | WAF, ACL hoặc authorization từ chối | Kiểm tra gateway policy và quyền endpoint. |
| `404` | Sai path hoặc route | Kiểm tra context path, route và base URL. |
| `405` | Endpoint không chấp nhận HTTP POST | Cho phép đúng method và content type. |
| `413` | Request body vượt giới hạn gateway | Kiểm tra body-size limit ở proxy/app; không tăng vô hạn. |
| `429` | Rate limit hoặc endpoint quá tải | Tối ưu consumer, queue và giới hạn đồng thời. |
| `500–599` | Lỗi xử lý hoặc dependency | Kiểm tra application logs và downstream services. |
| TIMEOUT | Endpoint không phản hồi kịp | Tách thời gian connect và thời gian xử lý; enqueue bất đồng bộ. |
| NETWORK ERROR | Không thể thiết lập kết nối | Kiểm tra DNS, route, firewall, proxy và TLS. |

### Thiết kế endpoint phản hồi nhanh

Một pattern phù hợp:

1. Nhận request và raw body.
2. Xác minh chữ ký và kiểm tra event headers.
3. Ghi payload vào durable queue/database.
4. Trả `202 Accepted` hoặc `200 OK`.
5. Worker xử lý công việc nặng bất đồng bộ.
6. Ghi trạng thái xử lý và retry nội bộ có kiểm soát.

Không chạy build, gọi nhiều API hoặc thực hiện thao tác lâu trước khi trả HTTP response. Nếu endpoint xử lý đồng bộ quá lâu, Bitbucket có thể ghi nhận timeout dù công việc phía endpoint đã thực hiện một phần.

## 11. Vì sao webhook có vẻ bị gửi lặp?

Nhiều request không nhất thiết là một event bị gửi hai lần. Hãy đối chiếu event, webhook ID, invocation ID, `X-Request-Id` và payload.

### Các nguyên nhân thường gặp

1. **Project-level và repository-level webhook cùng trỏ một URL:** project-level webhook được kế thừa xuống repository; nếu repository còn có webhook riêng, endpoint có thể nhận cả hai.
2. **Nhiều webhook cùng URL:** một webhook cho CI, một webhook cho chat, hoặc hai webhook được tạo khi migration.
3. **Nhiều event cùng phát sinh:** push có thể kéo theo các thay đổi PR; một webhook chọn nhiều event sẽ nhận từng event phù hợp.
4. **Push nhiều branch:** Bitbucket gửi một request riêng cho mỗi branch change.
5. **Hai thao tác nghiệp vụ gần nhau:** một PR có thể phát sinh `Opened`, `Reviewers updated`, `Approved` hoặc `Merged` tùy thao tác.
6. **Endpoint/proxy xử lý nhưng response bị mất:** Bitbucket có thể ghi timeout dù endpoint đã thực hiện một phần; lần xử lý tiếp theo hoặc retry ở tầng tích hợp có thể tạo cảm giác trùng.
7. **Consumer nội bộ retry:** webhook chỉ tạo một request nhưng worker/queue phía endpoint xử lý cùng message nhiều lần.
8. **Người vận hành bấm Test connection hoặc tạo thao tác kiểm thử nhiều lần.**

### So sánh các ID

Bitbucket Data Center event payload có thể chứa các HTTP headers:

| Header | Ý nghĩa |
| --- | --- |
| `X-Request-Id` | UUID duy nhất cho từng webhook request |
| `X-Event-Key` | Event đã kích hoạt request, ví dụ `repo:refs_changed` |
| `X-Hub-Signature` | HMAC signature khi webhook có secret |
| `Authorization` | Basic authentication nếu đã cấu hình |

Nếu hai request có `X-Request-Id` khác nhau nhưng cùng event key và payload, hãy kiểm tra nhiều webhook definitions, project/repository inheritance và branch changes. Nếu cùng một `X-Request-Id` xuất hiện nhiều lần trong log của endpoint, có thể request đã bị gateway/consumer ghi nhận lặp; đối chiếu log theo timestamp và proxy trace.

Nguồn: [Event payload — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/event-payload-938025882.html).

## 12. Thiết kế endpoint idempotent

Không xây dựng consumer theo giả định “mỗi event chỉ đến đúng một lần”. Webhook là thông điệp tích hợp qua mạng; timeout, proxy và queue nội bộ có thể khiến cùng một nghiệp vụ được quan sát nhiều lần.

### Hai lớp chống trùng

**Lớp 1 — Request-level deduplication**

- Lấy `X-Request-Id`.
- Lưu ID cùng trạng thái xử lý vào kho bền vững.
- Nếu ID đã hoàn tất, trả 2xx mà không lặp lại side effect.
- Nếu ID đang xử lý, tránh tạo worker thứ hai.

**Lớp 2 — Business-level idempotency**

Một event logic có thể được biểu diễn bởi nhiều request khác nhau. Tạo idempotency key theo nghiệp vụ, ví dụ:

- Repository push: repository ID + event key + commit SHA/ref transition.
- Pull request: repository ID + PR ID + event key + version/update timestamp.
- Không chỉ dùng `X-Request-Id` nếu muốn loại trùng cùng một event logic có request ID khác nhau.

### Ví dụ bảng xử lý

| request_id | event_key | repository | business_key | status |
| --- | --- | --- | --- | --- |
| UUID-001 | `repo:refs_changed` | `payments-api` | `push:main:abc123` | processed |
| UUID-002 | `repo:refs_changed` | `payments-api` | `push:main:abc123` | duplicate |
| UUID-003 | `pr:merged` | `payments-api` | `pr:42:merged:v7` | queued |

Consumer phải xử lý atomically việc kiểm tra key và ghi nhận trạng thái. Nếu chỉ kiểm tra rồi mới insert mà không có unique constraint/transaction, hai worker đồng thời vẫn có thể chạy trùng.

## 13. Lỗi chữ ký: hiểu HMAC và `X-Hub-Signature`

Khi webhook có secret, Bitbucket ký request body bằng **Hash-based Message Authentication Code (HMAC)**. Thuật toán mặc định là **HMAC-SHA256**. Kết quả được gửi trong header `X-Hub-Signature`, ví dụ:

```http
X-Hub-Signature: sha256=<hex-digest>
```

Endpoint dùng chính secret đã cấu hình trong webhook để tính HMAC trên **raw HTTP request body**. Nếu digest tự tính không khớp digest nhận được, endpoint phải từ chối request.

### Các nguyên nhân gây mismatch

- Secret trong Bitbucket và endpoint không giống nhau.
- Secret bị rotate ở một phía trước phía còn lại.
- Endpoint đang dùng SHA-1 trong khi header chỉ định SHA-256.
- Middleware parse JSON rồi serialize lại trước khi tính HMAC.
- Body bị đổi encoding, line ending, whitespace hoặc ký tự.
- Reverse proxy/API gateway sửa payload hoặc chuyển đổi content.
- Endpoint xác minh chuỗi hex/base64 không đúng định dạng.
- Secret bị trim hoặc thêm newline khi lấy từ secret manager.

### Quy tắc xác minh

1. Đọc `X-Hub-Signature`.
2. Xác định thuật toán từ prefix, ví dụ `sha256=`.
3. Lấy raw bytes của body trước khi JSON parser thay đổi dữ liệu.
4. Tính HMAC với secret tương ứng.
5. So sánh digest bằng constant-time comparison.
6. Chỉ parse JSON và xử lý nghiệp vụ sau khi chữ ký hợp lệ.
7. Không log secret, signature đầy đủ hoặc payload nhạy cảm.

## 14. Ví dụ xác minh HMAC-SHA256 bằng Node.js

Ví dụ Express sau dùng raw body middleware để giữ nguyên bytes. Route phải được đăng ký trước middleware JSON tổng quát có thể đọc/serialize body.

```javascript
const express = require("express");
const crypto = require("node:crypto");

const app = express();

app.post(
  "/hooks/bitbucket",
  express.raw({ type: "application/json", limit: "1mb" }),
  async (req, res) => {
    const secret = process.env.BITBUCKET_WEBHOOK_SECRET;
    const signature = req.get("X-Hub-Signature") || "";
    const match = /^sha256=([a-f0-9]{64})$/i.exec(signature);

    if (!secret || !Buffer.isBuffer(req.body) || !match) {
      return res.status(401).send("Invalid webhook signature");
    }

    const expected = crypto
      .createHmac("sha256", secret)
      .update(req.body)
      .digest();

    const received = Buffer.from(match[1], "hex");

    const valid =
      received.length === expected.length &&
      crypto.timingSafeEqual(received, expected);

    if (!valid) {
      return res.status(401).send("Invalid webhook signature");
    }

    const requestId = req.get("X-Request-Id");
    const eventKey = req.get("X-Event-Key");

    // TODO: enqueue raw payload durably with requestId/eventKey.
    // Parse JSON only after signature verification.
    const payload = JSON.parse(req.body.toString("utf8"));

    // TODO: persist the event before acknowledging it.
    console.log("Accepted webhook", { requestId, eventKey });

    return res.status(202).end();
  }
);

app.listen(3000);
```

**Lưu ý triển khai:**

- `BITBUCKET_WEBHOOK_SECRET` phải được lấy từ secret manager, không hardcode.
- Không bật log raw body hoặc secret trong production.
- Nếu `express.json()` chạy trước route này, `req.body` có thể đã là object và không còn raw bytes để tính HMAC.
- Giới hạn body size theo nhu cầu thật và kiểm tra JSON parse errors.
- Trả 2xx sau khi payload đã được ghi bền vững; không cần đợi build hoặc deployment hoàn tất.
- Nếu đổi thuật toán ký qua `plugin.webhooks.signature.algorithm`, receiver phải xác minh đúng thuật toán và prefix của header theo cấu hình đó.

Nguồn: [Manage webhooks — Securing your webhook](https://confluence.atlassian.com/bitbucketserver/manage-webhooks-938025878.html), [Configuration properties — Webhooks](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html).

## 15. Kiểm tra secret rotation an toàn

Nếu secret đã bị lộ hoặc cần xoay vòng:

1. Tạo secret mới trong secret manager.
2. Xác định endpoint nào đang sử dụng secret cũ.
3. Lên maintenance/change plan để cập nhật đồng bộ hai phía.
4. Cập nhật webhook secret trong Bitbucket và endpoint receiver.
5. Gửi một test event có kiểm soát.
6. Xác nhận chữ ký hợp lệ và event được xử lý.
7. Thu hồi secret cũ.
8. Kiểm tra log để chắc chắn không còn request dùng cấu hình cũ.

Nếu hệ thống receiver cần hỗ trợ giai đoạn chuyển đổi, có thể triển khai cơ chế dual-key trong một khoảng thời gian ngắn ở receiver nếu thiết kế cho phép. Không giữ secret cũ vô thời hạn và không ghi secret vào ticket.

## 16. Lỗi TLS và chứng chỉ tự ký

Tài liệu Event payload của Bitbucket Data Center yêu cầu HTTPS endpoint có SSL certificate hợp lệ được ký bởi public certificate authority để Bitbucket gửi event payload.

Nếu endpoint nội bộ dùng self-signed certificate, Bitbucket có tùy chọn bỏ xác minh SSL/TLS certificate cho webhook. Đây là ngoại lệ cần đánh giá bảo mật, không nên dùng làm giải pháp mặc định cho production.

Kiểm tra:

- Certificate chưa hết hạn.
- Hostname trong SAN/CN khớp webhook URL.
- Certificate chain đầy đủ và truststore trên application node tin cậy CA.
- Reverse proxy không gửi nhầm certificate cho virtual host khác.
- Node và endpoint có thời gian hệ thống chính xác.
- TLS protocol/cipher được hỗ trợ ở cả hai phía.

Nếu một endpoint dùng certificate mới nhưng chỉ một node tin cậy CA, lỗi có thể xuất hiện không ổn định trong cluster. Kiểm tra trust configuration và test từ từng node.

Nguồn: [Event payload — HTTPS endpoints](https://confluence.atlassian.com/bitbucketserver/event-payload-938025882.html), [If you use self-signed certificates](https://confluence.atlassian.com/bitbucketserver/if-you-use-self-signed-certificates-938028692.html).

## 17. Endpoint nhận 2xx nhưng hệ thống đích không chạy

Nếu Event log cho thấy HTTP 2xx, hãy chuyển điều tra sang endpoint:

- Request có được ghi vào durable queue không?
- Worker có lấy message khỏi queue không?
- Có filter theo repository, branch hoặc event key không?
- Có kiểm tra sai tên event không?
- Có consumer đang bị pause hoặc hết worker không?
- Có dead-letter queue hoặc retry backlog không?
- Service account có quyền gọi Jenkins/Bamboo/automation API không?
- Có lỗi sau khi enqueue nhưng trước khi tạo build/job không?

Kiểm tra correlation từ `X-Request-Id` và `X-Event-Key` qua tất cả lớp: reverse proxy → webhook receiver → queue → worker → Jenkins/Bamboo. Tránh chỉ dựa vào việc Bitbucket hiển thị status 200 để kết luận quy trình tích hợp đã hoàn tất.

## 18. Bảo mật webhook và kiểm soát SSRF

Webhook khiến Bitbucket gửi request tới URL do người quản trị cấu hình. Nếu người dùng không phù hợp có quyền tạo webhook trỏ vào dịch vụ nội bộ, hệ thống có thể bị lạm dụng như một điểm phát sinh server-side request forgery (SSRF).

Biện pháp quản trị:

- Chỉ cấp quyền tạo project/repository webhook cho role phù hợp.
- Hạn chế endpoint đích bằng outbound firewall/egress allowlist.
- Ưu tiên HTTPS và certificate validation.
- Dùng secret token hoặc Basic authentication qua TLS.
- Không đưa credentials vào URL query string.
- Kiểm tra URL sau redirect và tránh endpoint có thể truy cập metadata/service nhạy cảm.
- Theo dõi thay đổi webhook trong audit log.
- Không mở outbound tới mọi địa chỉ nội bộ chỉ để làm webhook “chạy được”.

Bitbucket Data Center 11.0 có property `plugin.webhooks.http.ip.blacklist`; mặc định tài liệu liệt kê địa chỉ AWS metadata `169.254.169.254`. Đây không phải thay thế cho firewall/egress policy và không phải danh sách bảo vệ SSRF đầy đủ. Không xóa hoặc nới lỏng danh sách chặn nếu chưa đánh giá tác động bảo mật.

Nguồn: [Manage webhooks — Disabling webhooks/SSRF](https://confluence.atlassian.com/bitbucketserver/manage-webhooks-938025878.html), [Configuration properties](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html).

## 19. Runbook xử lý sự cố theo thứ tự

Khi có ticket “webhook không hoạt động”, thu thập các thông tin trước khi thay đổi cấu hình.

### Giai đoạn A — Thu thập

- Webhook ID, project key và repository slug.
- URL endpoint (che thông tin nhạy cảm).
- Event đã chọn và thời điểm thao tác.
- Webhook được tạo ở project hay repository level.
- Bitbucket version và node list.
- Event log details, HTTP status và timestamp.
- `X-Request-Id`/invocation ID nếu có.
- Log endpoint, reverse proxy và queue.
- Có secret authentication không; không yêu cầu người dùng gửi secret.

### Giai đoạn B — Khoanh vùng

1. Không có invocation: kiểm tra event, Active, scope, inheritance và plugin.
2. Có invocation nhưng skip: kiểm tra queue, backoff, JMX và dispatcher logs.
3. Có request nhưng timeout/network error: kiểm tra DNS, route, firewall, proxy và TLS.
4. Endpoint trả 401/403: kiểm tra auth, secret và HMAC.
5. Endpoint trả 2xx nhưng không chạy việc: kiểm tra queue/worker/business logic phía receiver.
6. Nhiều request: so sánh webhook ID, event key, request ID, payload và project/repository scope.

### Giai đoạn C — Khôi phục

- Sửa đúng nguyên nhân đã xác minh.
- Test ở repository/project sandbox.
- Theo dõi Event log và endpoint log.
- Bật lại webhook hoặc gỡ backoff sau khi endpoint ổn định theo cơ chế của phiên bản.
- Trả logger về INFO.
- Ghi kết quả và bằng chứng vào ticket.

Không tăng queue, tắt TLS verification hoặc bỏ HMAC trước khi xác định nguyên nhân.

## 20. Ví dụ thực hành 1: Webhook không đến Jenkins

**Bối cảnh:** Repository `payments-api` push lên `main`; Jenkins không khởi động build.

1. Mở Repository Settings → Webhooks.
2. Xác nhận webhook Active và chọn Repository push.
3. Kiểm tra có project-level webhook được kế thừa hay không.
4. Mở Actions → View details.
5. Nếu không có invocation, xác nhận event và scope bằng một push mới trong sandbox.
6. Nếu có `NETWORK ERROR`, chạy DNS/TLS test từ Bitbucket application node.
7. Nếu có HTTP 401/403, kiểm tra Jenkins endpoint authentication và reverse proxy.
8. Nếu có HTTP 2xx, kiểm tra Jenkins access log, queue và job trigger filter.
9. Ghi `X-Request-Id` để đối chiếu request xuyên suốt.

**Kết quả mong đợi:** xác định được request chưa được tạo, bị skip, không kết nối được hay Jenkins nhận request nhưng không trigger job.

## 21. Ví dụ thực hành 2: Build chạy hai lần sau một lần push

**Bối cảnh:** Một push tới branch `release/2.4` tạo hai build trong Jenkins.

Điều tra:

1. So sánh webhook ID trong Event log.
2. Kiểm tra project-level và repository-level webhook có cùng URL không.
3. Xác nhận push có cập nhật nhiều branch hay không.
4. So sánh `X-Event-Key`, `X-Request-Id`, repository và commit SHA.
5. Kiểm tra Jenkins có trigger đồng thời từ webhook và polling không.
6. Kiểm tra Jenkins job có tự retry hoặc consumer queue có xử lý message trùng không.
7. Thêm idempotency key theo repository/branch/commit transition.

**Kết quả mong đợi:** chỉ một build cho cùng một logical push, trong khi event khác hợp lệ vẫn được xử lý.

## 22. Ví dụ thực hành 3: Endpoint báo invalid signature

**Bối cảnh:** Bitbucket Event log hiển thị HTTP 401 từ receiver sau khi team đổi secret.

Điều tra:

1. Xác nhận secret mới đã cập nhật ở cả Bitbucket và receiver.
2. Kiểm tra header `X-Hub-Signature` có prefix `sha256=`.
3. Xác nhận receiver dùng HMAC-SHA256 theo đúng cấu hình.
4. Ghi nhận raw request body trước khi parse JSON.
5. So sánh HMAC trên raw bytes, không dùng JSON đã serialize lại.
6. Kiểm tra proxy có thay body, charset hoặc line endings không.
7. Xác minh bằng constant-time comparison.
8. Gửi test event sau khi hai phía đã đồng bộ.

**Kết quả mong đợi:** chữ ký hợp lệ, receiver enqueue payload và trả HTTP 2xx; secret không xuất hiện trong logs.

## 23. Bài tập tự kiểm tra

1. Webhook project-level khác repository-level như thế nào?
2. Event log ở đâu và cần mở mục nào để xem request details?
3. `X-Event-Key` và `X-Request-Id` khác nhau thế nào?
4. Vì sao một push nhiều branch có thể tạo nhiều request?
5. Circuit breaker dùng để làm gì?
6. Property nào đặt số lần failure liên tiếp trước khi webhook bị unhealthy?
7. Queue đầy có thể khiến event bị xử lý thế nào?
8. Vì sao không nên tăng queue trước khi kiểm tra endpoint latency?
9. Header chữ ký mặc định là gì?
10. Vì sao phải tính HMAC trên raw request body?
11. Vì sao constant-time comparison quan trọng?
12. HTTP 2xx có chứng minh build đã hoàn tất không?
13. Làm thế nào phân biệt webhook trùng với consumer xử lý trùng?
14. Sau khi bật TRACE/DEBUG, cần làm gì khi điều tra xong?
15. Vì sao endpoint nên enqueue công việc rồi trả 2xx nhanh?

**Gợi ý:** (1) project-level được kế thừa cho repositories; (2) Webhooks → Actions → View details; (3) event key cho biết loại event, request ID định danh HTTP request; (4) Bitbucket gửi request riêng cho mỗi branch change; (5) tạm skip webhook liên tục thất bại để bảo vệ instance; (6) `plugin.webhooks.http.backoff.trigger.count`; (7) chờ đến queue timeout rồi có thể bị skip; (8) queue chỉ đệm backlog, không sửa endpoint chậm; (9) `X-Hub-Signature`; (10) JSON parse/serialize có thể thay bytes; (11) tránh timing side-channel khi so sánh digest; (12) không; (13) so webhook ID/request ID và kiểm tra consumer queue; (14) đưa logger về INFO; (15) giảm timeout và tách xử lý nặng bất đồng bộ.

## 24. Checklist đóng sự cố webhook

- [ ] Đã xác nhận project key, repository slug và webhook ID.
- [ ] Đã xác nhận webhook Active và đúng scope.
- [ ] Đã kiểm tra project-level inheritance và repository-level definitions.
- [ ] Đã xác nhận event phù hợp với thao tác thực tế.
- [ ] Đã xem Event log → View details.
- [ ] Đã ghi timestamp, status, request ID và invocation ID.
- [ ] Đã phân biệt event chưa tạo với invocation bị skip.
- [ ] Đã kiểm tra queue, circuit breaker và JMX khi cần.
- [ ] Đã kiểm tra DNS, outbound firewall, proxy và TLS từ application node.
- [ ] Đã xác nhận endpoint trả HTTP response phù hợp.
- [ ] Đã kiểm tra duplicate webhook definitions và nhiều branch/event.
- [ ] Receiver xử lý idempotent theo request/business key.
- [ ] HMAC xác minh trên raw body và đúng secret/algorithm.
- [ ] Secret không bị ghi vào log hoặc ticket.
- [ ] TRACE/DEBUG đã được trả về INFO.
- [ ] Đã test một event mới và xác nhận endpoint nhận đúng.
- [ ] Đã kiểm tra downstream queue/worker, không chỉ HTTP 2xx.
- [ ] Đã lưu log, request IDs và nguyên nhân gốc vào incident ticket.

## 25. Tài liệu Atlassian tham khảo

1. [Manage webhooks — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/manage-webhooks-938025878.html): cấu hình webhook, project/repository scope, event, HMAC, Event log, circuit breaking và SSRF.
2. [Event payload — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/event-payload-938025882.html): payload, event types và các HTTP headers `X-Request-Id`, `X-Event-Key`, `X-Hub-Signature`.
3. [Configuration properties — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html): queue, timeout, backoff, signature algorithm và giới hạn dispatch.
4. [Webhook events are skipped because the queue is full](https://support.atlassian.com/bitbucket-data-center/kb/webhook-events-are-skipped-because-the-queue-is-full/): TRACE/DEBUG logging, queue diagnostics, JMX và workaround.
5. [If you use self-signed certificates](https://confluence.atlassian.com/bitbucketserver/if-you-use-self-signed-certificates-938028692.html): chứng chỉ TLS cho webhook endpoint nội bộ.
6. [Enabling JMX counters for performance monitoring — Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/enabling-jmx-counters-for-performance-monitoring-776640189.html): MBean `com.atlassian.webhooks:name=Webhooks` và các dispatch counters.
7. [HTTP timeouts and errors 502, 503, 504, 499 with Bitbucket Data Center](https://support.atlassian.com/bitbucket-data-center/kb/http-timeouts-and-errors-502-503-504-499-logged-by-reverse-proxy-with-bitbucket-data-center/): điều tra lỗi reverse proxy và request volume.

## Tổng kết

Để xử lý webhook Bitbucket Data Center, hãy lần theo toàn bộ đường đi: **event và scope → dispatch queue → HTTP connection → endpoint → authentication/signature → consumer**. Event log và request IDs giúp xác định request đã được tạo, gửi hay bị skip. Queue và circuit breaker giải thích các trường hợp webhook không được dispatch khi tải cao hoặc endpoint liên tục lỗi. Duplicate cần được phân biệt giữa nhiều webhook/event hợp lệ và consumer xử lý lặp; endpoint nên idempotent. Với lỗi chữ ký, xác minh HMAC-SHA256 trên raw body bằng đúng secret và so sánh constant-time. Sau khi khắc phục, kiểm thử event thật, trả log về INFO và lưu bằng chứng vào incident ticket.
