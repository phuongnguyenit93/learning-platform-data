# Phân biệt tình trạng tiến trình, khả năng sẵn sàng và khả năng phục vụ nghiệp vụ

Một API có thể vẫn trả **200 OK** từ endpoint kiểm tra sức khỏe trong khi người dùng không thể đặt hàng. Tiến trình đang chạy, HTTP server còn trả lời, nhưng kết nối đến hệ thống thanh toán đã mất, hàng đợi xác nhận đơn bị tắc hoặc quyền truy cập của một tenant bị cấu hình sai. Ngược lại, một instance đang khởi động có thể **chưa sẵn sàng nhận lưu lượng** dù tiến trình hoàn toàn khỏe mạnh; việc khởi động lại instance ấy liên tục có thể khiến sự cố nặng hơn.

Trong chương **Khả năng quan sát và vận hành API** của module **INTEGRATION_API_FUNDAMENTALS**, thiết kế API là thiết kế **hợp đồng giao tiếp giữa các hệ thống**, bao gồm request–response, mã HTTP, độ tin cậy, lỗi, khả năng tương thích và hành vi trong sự cố. Bài học này phân biệt ba mức quan sát:

1. **Tình trạng tiến trình (liveness):** tiến trình có còn vận hành và có khả năng tự tiếp tục hay đang bị kẹt tới mức cần khởi động lại?
2. **Khả năng sẵn sàng (readiness):** instance này hiện có nên được đưa vào tập nhận lưu lượng mới hay không?
3. **Khả năng phục vụ nghiệp vụ (business capability/service health):** một thao tác có ý nghĩa với người dùng, như tạo đơn, thanh toán hoặc hoàn tất export, có thực sự đạt điều kiện thành công theo hợp đồng hay không?

Ba mức liên quan chặt chẽ nhưng **không đồng nhất**. Không thể kết luận khả năng phục vụ nghiệp vụ chỉ từ việc có một PID còn sống, một port đang mở hay một probe nội bộ trả HTTP 200.

## 1. Ba câu hỏi phải được trả lời riêng

| Mức quan sát | Câu hỏi chính | Đối tượng được đo | Ví dụ tín hiệu | Hệ quả vận hành thường gặp |
| --- | --- | --- | --- | --- |
| **Liveness** | Tiến trình có còn có thể tiến triển không? | Một process/container | Event loop không bị kẹt, endpoint live có thể trả lời | Có thể restart instance khi thực sự mất khả năng tự phục hồi |
| **Readiness** | Instance có nên nhận request mới? | Instance/pod và các điều kiện phục vụ tại thời điểm hiện tại | Khởi tạo xong, listener hoạt động, dependency bắt buộc sẵn dùng | Thêm hoặc loại instance khỏi danh sách endpoint nhận traffic |
| **Business capability** | Người dùng có hoàn thành thao tác cụ thể? | Toàn đường đi nghiệp vụ qua API và hệ thống phụ thuộc | Tỷ lệ checkout thành công, xác nhận thanh toán, xuất file thực sự sẵn sàng | Cảnh báo sự cố sản phẩm, giảm chức năng, chuyển hướng hoặc kích hoạt quy trình đối soát |

Đôi khi còn có **startup probe**: câu hỏi riêng về việc một tiến trình khởi động chậm **đã hoàn tất giai đoạn khởi tạo chưa**. Startup không phải bằng chứng nghiệp vụ; nó giúp tránh coi khởi động chậm là một lỗi liveness.

### 1.1. Các trạng thái có thể xảy ra đồng thời

| Tình huống | Liveness | Readiness | Nghiệp vụ đặt hàng |
| --- | --- | --- | --- |
| Service chạy ổn định, mọi phụ thuộc tốt | Đạt | Đạt | Có thể thành công |
| Đang tải cấu hình và warm cache lúc khởi động | Đạt | Chưa đạt | Chưa nhận traffic bình thường |
| Instance chủ động drain trước khi dừng | Đạt | Không đạt | Request đang xử lý có thể tiếp tục |
| Event loop deadlock, không tiến triển | Không đạt | Thường không đạt | Không phục vụ qua instance đó |
| Database giao dịch tạm thời mất kết nối | Có thể đạt | Phụ thuộc chính sách và loại endpoint | Tạo đơn có thể thất bại |
| Payment Provider gián đoạn, catalog vẫn chạy | Đạt | Có thể đạt | Catalog tốt, thanh toán giảm hoặc không khả dụng |
| API tạo export trả 202, worker ngừng xử lý | Đạt | Có thể đạt | Yêu cầu đã nhận nhưng export không hoàn tất |
| Một tenant bị cấu hình quyền sai | Đạt | Đạt | Tenant đó không thực hiện được nghiệp vụ |

Những ô **“có thể”** là chủ ý: không có một công thức readiness chung cho mọi hệ thống. Chính sách quyết định phụ thuộc nào **bắt buộc cho toàn instance**, phụ thuộc nào chỉ làm giảm **một tính năng**, và phụ thuộc nào có thể chịu lỗi tạm thời.

### 1.2. Vì sao health check 200 chưa đủ?

Giả sử:

~~~http
GET /health HTTP/1.1
Host: api.example.test
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "status": "UP"
}
~~~

Response này chỉ đáng tin trong phạm vi **những điều endpoint thực sự kiểm tra**. Nếu code chỉ trả hằng số 200 khi web server xử lý được request, nó chứng minh một phần nhỏ của **khả năng phản hồi HTTP**. Nó **không chứng minh** database truy cập được, queue còn consumer, provider thanh toán xác nhận được hay client có quyền gọi thao tác cần thiết.

**“Healthy” là tên trạng thái được hệ thống chọn, không phải bằng chứng tự động rằng mọi nghiệp vụ thành công.** Muốn đánh giá, cần biết cả nội dung kiểm tra, phạm vi, tần suất và điểm quan sát.

## 2. Liveness: tiến trình còn có khả năng tự tiến triển không?

**Liveness** là tín hiệu để hệ thống vận hành nhận ra process không còn hoạt động theo cách có thể phục hồi. Trong các orchestrator như Kubernetes, một liveness probe liên tục thất bại có thể khiến container bị khởi động lại theo chính sách.

### 2.1. Liveness không có nghĩa các hệ thống phụ thuộc đều khỏe

Một implementation liveness có thể kiểm tra rằng:

- HTTP server hoặc một cơ chế nội bộ phản hồi được.
- Event loop/worker chính còn có khả năng thực hiện bước kiểm tra.
- Process chưa rơi vào trạng thái deadlock hoặc hỏng không thể tự phục hồi mà probe được thiết kế để phát hiện.

**Không nên mặc nhiên gọi database, broker, payment gateway, identity provider và mọi microservice khác trong liveness.** Nếu một dependency toàn vùng gặp sự cố, hàng trăm pod có thể cùng bị restart dù bản thân chúng không hỏng. Điều này có thể tăng tải khởi động, làm mất cache nóng, tăng thời gian phục hồi và tạo **restart storm**.

Tuy nhiên, một liveness probe quá nông cũng có giới hạn: nếu chỉ kiểm tra process còn tồn tại, nó có thể không nhận ra event loop kẹt hoặc deadlock. Phải lựa chọn **mức kiểm tra đủ phát hiện lỗi mà restart thực sự có thể sửa**, thay vì dùng liveness làm bản sao của business monitor.

### 2.2. Ví dụ đường dẫn dành riêng cho liveness

~~~http
GET /internal/health/live HTTP/1.1
Host: order-api.internal
~~~

~~~http
HTTP/1.1 204 No Content
~~~

Trong ví dụ, **204** nghĩa probe đã đến được ứng dụng và một số bất biến liveness nội bộ đạt yêu cầu. Đây **không phải chuẩn bắt buộc**: một hệ thống khác có thể trả 200 với body ngắn. Nếu trả 204 thì **không gửi body**.

Liveness probe nên có thời gian xử lý ngắn và không yêu cầu truy vấn nghiệp vụ đắt đỏ. Nếu một thread xử lý HTTP dành riêng luôn phản hồi nhưng phần xử lý chính đã deadlock, thiết kế probe cần xem xét thêm **watchdog/progress signal** thật sự đại diện cho khả năng tiến triển của workload.

### 2.3. Khi nào restart có ích?

| Nguyên nhân | Restart thường có ích? | Phân tích |
| --- | --- | --- |
| Process deadlock không thể tự phục hồi | Có thể | Tạo process mới để thoát trạng thái kẹt |
| Resource/heap bị hỏng và không thể phục hồi | Có thể | Nhưng vẫn cần tìm root cause |
| Database toàn vùng gián đoạn 2 phút | Thường không | Restart API không sửa được database |
| Payment Provider trả 503 | Thường không | Cần retry có giới hạn, circuit breaker, giảm chức năng hoặc xử lý chậm |
| JWT signing key bị cấu hình sai trên mọi instance | Không giải quyết nguyên nhân | Restart lặp lại vẫn đọc cùng cấu hình sai |
| Connection pool chết không tự kết nối lại | Có thể tạm thời | Nên sửa cơ chế reconnect và giám sát pool |
| CPU cao do tải hợp lệ | Không tự động | Có thể cần autoscaling, load shedding hoặc tối ưu thay vì restart |

**Liveness failure là quyết định thay vòng đời process**, không phải lời phán rằng toàn sản phẩm “đang down”. Cần log/metric đủ để điều tra lỗi và tránh dùng restart để che lỗi hệ thống lâu dài.

## 3. Readiness: có nên nhận traffic mới vào instance này?

**Readiness** quyết định instance có đủ điều kiện **được đưa vào đường phân phối lưu lượng** hay không. Trong Kubernetes, nếu readiness probe không đạt, pod có thể bị loại khỏi các EndpointSlice/service endpoint tương ứng cho routing, trong khi container vẫn chạy. Điều này khác với liveness failure vốn có thể gây restart.

### 3.1. Những điều readiness thường kiểm tra

- Quá trình khởi tạo cần thiết đã hoàn thành: cấu hình, routing, dependency injection, schema check hoặc warm-up bắt buộc.
- Server listener và thành phần xử lý request đã sẵn dùng.
- Tài nguyên cục bộ cần thiết không ở trạng thái cạn kiệt kéo dài: ví dụ worker pool, connection pool hoặc queue nội bộ vượt ngưỡng bất khả dụng.
- Những dependency **bắt buộc để instance thực hiện lời hứa phục vụ chung** có thể được truy cập theo chính sách hợp lý.
- Instance không trong trạng thái **draining/maintenance** cần ngừng nhận request mới.

Không phải cứ một dependency lỗi là phải trả unready. Nếu API cung cấp **GET catalog** và **POST checkout** nhưng Payment Provider đang lỗi, loại mọi pod khỏi load balancer có thể khiến cả catalog cũng không thể truy cập. Lúc này có thể giữ readiness đạt và làm **checkout degraded/unavailable** theo hợp đồng riêng.

### 3.2. Ví dụ readiness chưa đạt

~~~http
GET /internal/health/ready HTTP/1.1
Host: order-api.internal
~~~

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{
  "status": "NOT_READY",
  "reason_code": "STARTUP_INITIALIZATION_PENDING"
}
~~~

Trong ví dụ, **503** thể hiện instance hiện không sẵn sàng nhận request bình thường. Một số HTTP probe của orchestrator coi mã 200–399 là thành công, còn mã ngoài khoảng là thất bại; cần đối chiếu cơ chế probe cụ thể để chọn đúng mã. **Cache-Control: no-store** tránh việc health response bị dùng lại không phù hợp bởi HTTP cache trong đường đi có cache.

### 3.3. Readiness mang tính “ở thời điểm kiểm tra”

Một readiness probe đạt tại T0 không bảo đảm request đến T0+1 giây chắc chắn thành công. Giữa hai thời điểm, dependency có thể mất kết nối, quota cạn hoặc database failover. Readiness cung cấp **tín hiệu điều phối**, không phải bảo đảm giao dịch đầu cuối.

Nếu readiness kiểm tra quá nhiều remote dependency trong mỗi chu kỳ, việc health check có thể trở thành nguồn tải, timeout hoặc cascading failure. Cần xác định **timeout, cache trạng thái có kiểm soát, debounce/hysteresis** và cách phân biệt lỗi tức thời với lỗi kéo dài.

### 3.4. Khi pod unready, request đang chạy ra sao?

**Unready chủ yếu ảnh hưởng routing request mới**, không tự rollback transaction hay đảm bảo mọi request đang thực thi kết thúc. Khi dừng instance an toàn:

1. Chuyển trạng thái sang **draining/unready**.
2. Để load balancer và các thành phần cập nhật endpoint theo độ trễ thực tế.
3. Ngừng nhận công việc mới khi phù hợp; xử lý hoặc bàn giao request/job đang chạy.
4. Commit/trả response theo deadline hoặc cơ chế hủy đã định nghĩa.
5. Dừng process và cho phép worker khác tiếp tục phần việc có thể phục hồi.

Không suy rằng chỉ cần readiness trả 503 là các request đã đến sẽ tự rời sang instance khác. Với POST thanh toán, retry sau khi connection bị cắt vẫn cần **idempotency** để tránh tác dụng phụ trùng.

## 4. Startup probe: khởi động chậm không đồng nghĩa process chết

Một số dịch vụ cần thời gian tải schema, thiết lập kết nối, warm dữ liệu hoặc khởi tạo model. Nếu liveness probe bắt đầu đánh giá quá sớm, process có thể bị kill trước khi khởi tạo xong, tạo vòng lặp restart.

**Startup probe** được thiết kế để cho service một cửa sổ khởi động riêng. Trong Kubernetes, khi startup probe được cấu hình, liveness/readiness probe được trì hoãn đến khi startup probe thành công; nếu startup probe liên tục thất bại quá ngưỡng, container có thể bị restart theo cấu hình.

Ví dụ:

~~~text
T0: Process bắt đầu chạy.
T1: /internal/health/startup chưa đạt, service đang nạp cấu hình.
T2: /internal/health/startup đạt.
T3: Readiness đánh giá điều kiện nhận traffic.
T4: Instance được đưa vào service endpoints khi readiness đạt.
~~~

**Startup thành công không có nghĩa thanh toán thành công**, tương tự readiness không chứng minh checkout đầu cuối. Tách ba tín hiệu giúp vận hành giảm restart không cần thiết và định vị lỗi đúng tầng.

## 5. Khả năng phục vụ nghiệp vụ: hệ thống có thực hiện đúng cam kết không?

Một API có thể đạt liveness và readiness, nhưng **đường đi nghiệp vụ** vẫn thất bại vì một hệ thống bên ngoài, cấu hình quyền, logic dữ liệu, worker bất đồng bộ hoặc giới hạn tải. Mức quan sát này cần được gọi rõ là **business capability**, **business transaction health** hoặc **service-level availability** theo định nghĩa của tổ chức; không nên tự coi đó là một health endpoint chung có nghĩa như nhau cho mọi ứng dụng.

### 5.1. Cùng một API, nhiều khả năng nghiệp vụ khác nhau

Giả sử Order Platform cung cấp:

| Khả năng | Đường đi chính | Dependency quan trọng | Thành công nghiệp vụ là gì? |
| --- | --- | --- | --- |
| Xem danh mục | GET /v1/catalog | Catalog DB/index/cache | Trả tập sản phẩm đúng quyền và độ mới được cam kết |
| Tạo đơn ở draft | POST /v1/orders | Order DB, rules, inventory check theo contract | Đơn được tạo bền vững một lần, trả URI/ID |
| Xác nhận đơn | POST /v1/orders/{id}/confirm | Inventory, payment, order state | Trạng thái cuối đúng điều kiện đã công bố |
| Thanh toán | POST /v1/payments | Payment provider, ledger, reconciliation | Trạng thái thanh toán có thẩm quyền xác nhận; không thu trùng |
| Xuất báo cáo | POST /v1/reports, GET /v1/operations/{id} | Database, queue, worker, object storage | File kết quả thực sự tồn tại và tải được trong quyền |
| Gửi webhook | Outbox publisher → webhook receiver | Outbox, network, receiver, retry | Delivery đạt chính sách; không tự đồng nghĩa receiver đã hoàn tất nghiệp vụ |

Một lỗi payment provider có thể làm **thanh toán không khả dụng**, trong khi GET catalog vẫn tốt. Nếu dashboard chỉ có một nhãn **API UP**, đội vận hành có thể bỏ qua sự cố checkout. Nếu readiness lại trả 503 cho toàn bộ API chỉ vì payment lỗi, hệ thống có thể làm mất luôn traffic đọc danh mục vốn vẫn phục vụ được.

### 5.2. Ba mức nhìn một workflow bất đồng bộ

Một request tạo export:

~~~http
POST /v1/order-exports HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: export-orders-orgsun-001
Content-Type: application/json

{
  "format": "csv",
  "from": "2026-11-01",
  "to": "2026-11-27"
}
~~~

API trả:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_501
Content-Type: application/json

{
  "operation_id": "op_501",
  "status": "queued"
}
~~~

Ở mốc này:

- **Liveness:** API process đã xử lý được request kiểm tra tương ứng.
- **Readiness:** API instance được xem là đủ điều kiện nhận request và ghi nhận một operation, theo chính sách.
- **Business capability:** **chưa có bằng chứng export hoàn tất**. Khả năng “nhận yêu cầu export” có thể tốt, nhưng khả năng “tạo file thành công” chỉ được xác nhận khi worker xử lý, commit kết quả và file truy cập được.

Nếu worker chết sau khi API trả 202, dashboard dựa trên tỷ lệ **HTTP 202** có thể vẫn xanh. Nhưng số operation **queued quá lâu** tăng liên tục và người dùng không tải được báo cáo. Đây là sự cố nghiệp vụ bất chấp quá trình tiếp nhận request vẫn hoạt động.

### 5.3. Tiêu chí thành công phải quan sát được

Không nên định nghĩa:

~~~text
Business healthy = /health trả 200.
~~~

Thay vào đó:

~~~text
Export capability:
  - Request hợp lệ được ghi nhận theo contract.
  - Worker nhận công việc trong một khoảng chờ được công bố.
  - Một tỷ lệ xác định operation đạt trạng thái cuối đúng hạn.
  - Khi succeeded, file thực sự được tạo, đúng tenant và tải được.
  - Lỗi sau 202 được ghi thành failed/recovery_required có thể tra cứu.
~~~

Với thanh toán, **HTTP 200/201/202 chỉ là kết quả của một lời gọi**; tiêu chí thành công nghiệp vụ phải phản ánh **giao dịch thực sự được xác nhận bởi nguồn có thẩm quyền**, bao gồm trường hợp timeout rồi cần đối soát. **Không coi việc đã gửi request sang provider là thanh toán thành công.**

### 5.4. Khi nào nên báo degraded thay vì down?

Một platform có thể:

~~~json
{
  "overall": "DEGRADED",
  "capabilities": {
    "catalog_read": "AVAILABLE",
    "order_create": "AVAILABLE",
    "payment_confirm": "UNAVAILABLE",
    "report_export": "DEGRADED"
  },
  "observed_at": "2026-11-27T08:10:00Z"
}
~~~

Đây là **định dạng trạng thái vận hành minh họa**, không phải một chuẩn response buộc API phải triển khai. Một số khả năng có thể chỉ quan sát qua dashboard và synthetic monitor, không nên công khai một endpoint như vậy cho người ngoài nếu nó để lộ hệ thống nội bộ.

**Degraded** nên có ý nghĩa cụ thể: phần nào còn hoạt động, phần nào không, mức độ ảnh hưởng và thời điểm quan sát. Không dùng trạng thái degraded làm lý do để client bỏ qua status/error contract của từng request.

## 6. Dependency health không đồng nghĩa endpoint readiness

Một API có thể phụ thuộc vào database, cache, message broker, payment provider, object storage và identity provider. Mỗi dependency có thể cần được quan sát, nhưng **không nên tự động tổng hợp bằng phép AND cứng** rằng một thứ bất kỳ lỗi thì toàn pod unready.

### 6.1. Bản đồ phụ thuộc theo khả năng

~~~mermaid
flowchart TD
    U[Client] --> A[Order API]
    A --> C[Catalog capability]
    A --> O[Order creation]
    A --> P[Payment capability]
    A --> E[Export acceptance]
    C --> IDX[(Catalog index)]
    O --> DB[(Order database)]
    P --> PP[Payment provider]
    P --> DB
    E --> Q[Queue / operation store]
    Q --> W[Export worker]
    W --> S[Object storage]
~~~

Nếu **object storage** lỗi, export có thể thất bại sau 202, nhưng GET order vẫn hoạt động. Nếu **Order DB** không truy cập được, tạo/sửa đơn và nhiều luồng khác có thể thất bại. Readiness policy phải dựa trên **những khả năng mà instance được kỳ vọng phục vụ tại cửa vào**, không chỉ dựa vào danh sách mọi thứ service từng sử dụng.

### 6.2. Bốn loại dependency quan trọng

| Loại | Ví dụ | Cách nhìn readiness và nghiệp vụ |
| --- | --- | --- |
| **Bắt buộc cho hầu hết request** | Database chính với service chỉ phục vụ dữ liệu đó | Có thể làm readiness không đạt nếu tình trạng kéo dài và không có cách phục vụ |
| **Bắt buộc cho một nhóm endpoint** | Payment provider | Không nhất thiết làm toàn instance unready; báo capability thanh toán không khả dụng |
| **Tùy chọn/có thể suy giảm** | Recommendation engine | Có thể fallback, nhưng phải đo tỷ lệ fallback và chất lượng |
| **Bất đồng bộ sau khi tiếp nhận** | Report worker, webhook publisher | API tiếp nhận có thể ready nhưng end-to-end completion suy giảm |

Phân loại này là **quyết định kiến trúc**. Một API chuyên trách duy nhất cho thanh toán có thể coi payment provider là dependency bắt buộc cho readiness; một API tổng hợp nhiều chức năng có thể không nên.

### 6.3. Cache làm che lỗi dependency như thế nào?

Giả sử catalog DB mất kết nối nhưng cache có dữ liệu còn fresh:

- **GET catalog** có thể tiếp tục trả dữ liệu hợp lệ nếu hợp đồng cho phép.
- **POST cập nhật sản phẩm** có thể thất bại vì bắt buộc ghi database.
- Một readiness check phụ thuộc DB có thể trả 503 dù GET catalog vẫn phục vụ được.
- Một readiness check chỉ nhìn cache có thể trả 200 dù toàn bộ thao tác ghi đều thất bại.

Không nên hỏi chung “database up không?” rồi thay toàn bộ phân tích nghiệp vụ. Cần biết **từng endpoint có khả năng được phục vụ qua fallback nào**, thời hạn dữ liệu và tiêu chí ghi thành công.

### 6.4. Timeout, rate limit và circuit breaker ở đường dependency

Khi payment provider chậm, API cần có **timeout, retry budget, backoff và circuit breaker** phù hợp với từng thao tác. Nếu liveness chờ một probe deep health gọi tới provider, nó có thể chậm hoặc kẹt cùng dependency. Một design tốt thường:

- Giữ **liveness độc lập** với provider.
- Readiness chỉ phản ánh dependency khi nó thật sự quyết định khả năng nhận traffic.
- Quan sát tỷ lệ lỗi/độ trễ của **payment capability** qua request thật và kiểm tra ngoài đường tác nghiệp.
- Tránh retry storm khi nhiều instance đồng thời gặp sự cố.
- Dùng idempotency và reconciliation cho thao tác có side effect như thanh toán.

**Circuit breaker mở** không chứng minh process đã chết. Nó có thể chính là hành vi bảo vệ quá tải đúng đắn trong lúc dependency chưa sẵn sàng.

## 7. Điểm quan sát khác nhau cho các câu hỏi khác nhau

Một tình trạng “UP” được đo **từ trong container** không đồng nghĩa endpoint public thật sự truy cập được từ người dùng. Vấn đề có thể nằm ở DNS, TLS, firewall, gateway, routing, CDN, authentication hoặc contract trả về.

### 7.1. Mô hình ba góc nhìn

~~~mermaid
flowchart LR
    K[Orchestrator / local probe] --> L[Liveness / Readiness]
    S[Synthetic client ngoài hệ thống] --> G[DNS / CDN / Gateway]
    G --> A[API Instance]
    A --> B[Dependencies / business workflow]
    R[Real users / RUM + API metrics] --> M[SLI / business outcome]
    B --> M
~~~

| Góc nhìn | Đo được gì? | Không tự chứng minh |
| --- | --- | --- |
| **Local process probe** | Một instance còn phản hồi và ở trạng thái được nhận traffic | Public URL từ mọi vùng truy cập được |
| **External synthetic monitor** | Một kịch bản thử qua gần đúng đường đi user | Mọi tenant, quyền, dữ liệu thật và tải thật đều ổn |
| **Real request telemetry** | Độ trễ, lỗi và kết quả của traffic đang phát sinh | Khả năng của tính năng không có ai sử dụng trong kỳ đo |
| **Business outcome monitor** | Operation hoàn tất, file tải được, thanh toán đối soát | Từng pod đều live hoặc ready |

Phối hợp nhiều góc nhìn giúp phân biệt **API đang có HTTP listener** với **trải nghiệm tích hợp đang vận hành**.

### 7.2. Probe nằm trước hay sau gateway?

Một probe chỉ gọi **localhost** có thể bỏ qua:

- Lỗi DNS công khai hoặc hết hạn chứng chỉ TLS.
- API gateway route sai path/version.
- CORS hoặc response header bị proxy thay đổi.
- Lỗi xác thực của tenant cụ thể.
- CDN trả cached 503/404 không đúng phạm vi.
- Chặn mạng từ một vùng người dùng.

Vì vậy synthetic test nên dùng **đường đi gần với client thật** theo điều kiện phù hợp, trong khi local liveness/readiness vẫn giữ mục đích điều phối nhanh. **Không thay local probe bằng test checkout qua internet**, vì thao tác đắt và phụ thuộc nhiều hệ thống có thể gây restart không cần thiết.

## 8. Cấu hình probe: ý nghĩa trước, thông số sau

Các hệ thống điều phối thường cần endpoint đơn giản để quyết định restart hoặc phân phối traffic. Ví dụ Kubernetes dưới đây dành cho **một ứng dụng HTTP giả định** đã triển khai ba đường dẫn:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: registry.example.test/order-api:release-42
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /internal/health/startup
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /internal/health/live
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /internal/health/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            successThreshold: 1
            failureThreshold: 2
~~~

**Lưu ý cấu hình:** Trường **terminationGracePeriodSeconds** thuộc **pod spec**, nằm cùng cấp với **containers**, không phải thuộc tính của từng container. Giá trị **5/10 giây, timeout 2 giây, failureThreshold** và thời gian dừng chỉ có tính minh họa, phải được tính theo đặc tính khởi động, tải và thời gian dừng thực tế.

Đặc biệt, startupProbe với **periodSeconds: 5** và **failureThreshold: 30** tạo một cửa sổ kiểm tra xấp xỉ 150 giây trước khi chạm ngưỡng thất bại theo cấu hình. Cửa sổ thực tế còn phụ thuộc vào thời điểm lịch probe và hành vi orchestrator. Không dùng những giá trị này như “công thức chung” cho mọi JVM, Node.js hoặc service có migration.

### 8.1. Một lỗi cấu hình gây vòng lặp restart

Ví dụ sai:

~~~text
/internal/health/live:
    GET Payment Provider /health
    nếu payment 503 -> API live = false
~~~

Khi payment provider gặp sự cố toàn vùng:

~~~text
Payment outage
   -> mọi API pod liveness fail
   -> orchestrator restart đồng loạt
   -> mất cache nóng, tăng kết nối DB khi khởi động
   -> API chưa kịp phục vụ GET catalog
   -> liveness lại fail và vòng lặp tiếp tục
~~~

Với một chức năng phụ thuộc payment, nên đo **payment capability** riêng và áp dụng fail-fast/circuit breaker. Liveness của Order API không nên mặc định đánh đồng với Payment Provider.

### 8.2. Một lỗi đối nghịch: readiness quá nông

Nếu readiness chỉ luôn trả 200 kể cả khi instance không thể xử lý request mới vì chưa khởi tạo xong routing hoặc connection pool, load balancer có thể tiếp tục gửi traffic và nhận 5xx. Tình trạng này gọi nôm na là **false ready**.

Để tránh hai cực đoan, hãy định nghĩa **readiness contract**: những điều kiện cần **cho vai trò traffic hiện tại của instance**, mức lỗi bao lâu thì chuyển unready, và cách khôi phục khi phụ thuộc khỏe lại.

### 8.3. Probe tốn tài nguyên cũng có thể tạo sự cố

Một probe chạy mỗi giây mà thực hiện full table scan hoặc tạo một giao dịch thanh toán thử có thể gây tải đáng kể khi nhân với hàng nghìn pod. Nếu probe làm thay đổi dữ liệu, nó còn có thể tạo nghiệp vụ ngoài ý muốn. Một nguyên tắc vận hành:

> Local probe dùng kiểm tra rẻ, có mục đích điều phối. Deep/synthetic business checks dùng môi trường và tần suất riêng, đo kết quả có ý nghĩa với khách hàng.

## 9. Thiết kế endpoint và state machine nội bộ

Một nhóm API có thể thiết kế ba endpoint nội bộ:

| Endpoint | Ý nghĩa | Response khi đạt | Response khi không đạt |
| --- | --- | --- | --- |
| **/internal/health/startup** | Khởi tạo thiết yếu đã hoàn thành | 204 hoặc 200 | 503 nếu vẫn khởi tạo |
| **/internal/health/live** | Process còn có khả năng tiến triển | 204 hoặc 200 | 503/timeout khi không thể phục hồi |
| **/internal/health/ready** | Instance đang có thể nhận traffic mới | 204 hoặc 200 | 503 khi chưa sẵn sàng hoặc draining |

Các đường dẫn và response code chỉ là **quy ước minh họa**; hạ tầng có thể dùng TCP probe, gRPC health service, command probe hoặc tên endpoint khác. Quan trọng hơn tên route là **không dùng một trạng thái mơ hồ cho ba quyết định khác nhau**.

### 9.1. State machine khi khởi động và dừng

~~~mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> READY: Khởi tạo xong, ready conditions đạt
    STARTING --> FAILED: Không thể khởi tạo
    READY --> UNREADY: Điều kiện nhận traffic không đạt
    UNREADY --> READY: Điều kiện được khôi phục
    READY --> DRAINING: Nhận lệnh dừng
    UNREADY --> DRAINING: Nhận lệnh dừng
    DRAINING --> TERMINATED: Hoàn tất hoặc hết grace period
    FAILED --> TERMINATED
    TERMINATED --> [*]
~~~

Liveness có thể đạt trong các trạng thái **STARTING**, **UNREADY** và **DRAINING**. Nếu process thật sự bị kẹt trong một trạng thái không tự phục hồi, liveness mới cần phát hiện. State machine trên chỉ mô tả vòng đời instance; trạng thái **payment=unavailable** hoặc **export=degraded** là một **trục khác**.

### 9.2. Ví dụ TypeScript minh họa endpoint health

~~~typescript
type Phase = "starting" | "ready" | "unready" |
  "draining" | "terminated";

type ProbeResponse = {
  status: 204 | 503;
  reason?: string;
};

class InstanceHealth {
  private phase: Phase = "starting";
  private startupFinished = false;
  private liveWatchdogOk = true;
  private essentialLocalStateOk = false;

  onStartupComplete(): void {
    this.startupFinished = true;
    this.essentialLocalStateOk = true;
    this.phase = "ready";
  }

  setLocalReadiness(ok: boolean): void {
    this.essentialLocalStateOk = ok;
    if (this.phase !== "draining" && this.phase !== "terminated") {
      this.phase = ok ? "ready" : "unready";
    }
  }

  onShutdownRequested(): void {
    this.phase = "draining";
  }

  onWatchdogLostProgress(): void {
    this.liveWatchdogOk = false;
  }

  startup(): ProbeResponse {
    return this.startupFinished
      ? { status: 204 }
      : { status: 503, reason: "STARTUP_PENDING" };
  }

  live(): ProbeResponse {
    return this.phase !== "terminated" && this.liveWatchdogOk
      ? { status: 204 }
      : { status: 503, reason: "PROCESS_NOT_PROGRESSING" };
  }

  ready(): ProbeResponse {
    return this.phase === "ready" && this.essentialLocalStateOk
      ? { status: 204 }
      : { status: 503, reason: "INSTANCE_NOT_READY" };
  }
}
~~~

Đây là **khung trạng thái**, không phải health server production đầy đủ. Code thật còn phải giải quyết thread safety/race, debounce, health của listener, watchdog có ý nghĩa thực sự, lifecycle signal và cách thiết lập **essentialLocalStateOk** đáng tin cậy. **Không tự coi một boolean đặt true lúc boot là bằng chứng readiness mãi mãi**; phải cập nhật nó khi điều kiện nhận traffic thay đổi.

Đặc biệt, handler HTTP trả **204 không được có response body**. Nếu muốn cung cấp **reason_code**, có thể trả body JSON với 503 như ví dụ trước, nhưng hạn chế chi tiết nội bộ và chỉ cho hệ thống quan sát được phép truy cập.

### 9.3. Health check không nên sử dụng credential người dùng thật

Probe nội bộ không nên yêu cầu đăng nhập tài khoản khách hàng hoặc một refresh token thật chỉ để đo liveness. Nếu cần kiểm tra authentication như một business capability, dùng **synthetic identity** được phân quyền tối thiểu, thời hạn/rotation rõ và thao tác an toàn. Đừng biến một endpoint công khai trả mọi phiên bản dependency, database host, stack trace hoặc secret thành bảng thông tin cho người không được phép.

## 10. Trạng thái bất đồng bộ: đã nhận việc khác với hoàn tất việc

Hệ thống API thường có **job queue, worker, outbox và webhook**. Trong kiến trúc này, readiness của HTTP service càng không thể đại diện cho toàn pipeline.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as HTTP API
    participant Q as Operation Store / Queue
    participant W as Worker
    participant S as Object Storage
    C->>A: POST /v1/reports
    A->>Q: Ghi operation bền vững
    Q-->>A: Commit
    A-->>C: 202 + operation_id
    W->>Q: Nhận job
    W->>S: Tạo và lưu file
    S-->>W: Thành công
    W->>Q: Đánh dấu succeeded
    C->>A: GET /v1/operations/{id}
    A-->>C: 200 + status succeeded
~~~

**Tình huống lỗi:** HTTP API trả 202 bình thường và luôn ready, nhưng worker ngừng consume queue. Nếu hệ thống chỉ đo HTTP response:

~~~text
HTTP acceptance success rate: 99.9%
Worker consumption rate: 0 events/min
Oldest queued operation age: tăng liên tục
Business completion rate: giảm mạnh
~~~

Do đó cần hai trục riêng:

- **Acceptance availability:** request hợp lệ được xác thực, kiểm tra và ghi nhận theo hợp đồng.
- **Completion availability:** workflow thực sự hoàn tất đúng điều kiện và thời gian được cam kết.

**202 Accepted không đồng nghĩa succeeded.** Với webhook, **2xx từ receiver** thường xác nhận delivery theo contract provider, **không tự xác nhận đã cập nhật đơn, gửi email hoặc đối soát thanh toán**.

### 10.1. SLI bổ sung cho queue/worker

| Tín hiệu | Ý nghĩa |
| --- | --- |
| Queue depth | Có bao nhiêu job chưa xử lý |
| Age of oldest pending operation | Job lâu nhất đang chờ bao lâu |
| Worker processing rate | Số job hoàn tất/đơn vị thời gian |
| Terminal success/failed/recovery_required | Job kết thúc theo trạng thái nào |
| Retry count và dead-letter volume | Lỗi lặp, job cần xử lý thủ công |
| End-to-end completion latency | Từ 202 tới trạng thái cuối hợp lệ |
| Missing completion callback | Sự kiện hoàn tất không tới người nhận |

Queue depth có thể tăng do tải hợp lệ theo mùa; kết hợp với **tuổi job, thông lượng và deadline nghiệp vụ** để phân biệt backlog bình thường với sự cố. Một worker process còn live không chứng minh nó đã xử lý được job có payload phiên bản mới hoặc truy cập đúng tenant.

## 11. SLI, SLO và error budget: đưa “nghiệp vụ phục vụ được” thành điều đo được

**Service Level Indicator (SLI)** là phép đo định lượng về một đặc tính dịch vụ; **Service Level Objective (SLO)** là mục tiêu cho SLI trong một khoảng đo. **Service Level Agreement (SLA)** nếu có là cam kết theo thỏa thuận với các điều khoản riêng. Không nên đánh đồng ba khái niệm.

Một dashboard có 100% pod **Ready** không phải SLO availability của checkout. Ngược lại, API có thể có một pod unready trong quá trình deploy nhưng người dùng vẫn gọi được bình thường qua những pod còn lại.

### 11.1. SLI acceptance và SLI completion

Giả sử service export hỗ trợ POST trả 202 và xử lý trong background.

~~~text
Acceptance SLI:
  Số request tạo export hợp lệ được ghi nhận bền vững
  --------------------------------------------------
           Số request tạo export hợp lệ

Completion SLI:
  Số operation được tiếp nhận hoàn tất thành công trong deadline
  ------------------------------------------------------------
    Số operation được tiếp nhận thuộc nhóm đo đủ điều kiện
~~~

Không nhất thiết mọi lỗi 4xx do client gửi request sai đều được tính vào mẫu số **availability** của server; nhưng **401/403 bất thường do hệ thống xác thực cấu hình sai** có thể là lỗi dịch vụ dù mã HTTP là 4xx. Cần định nghĩa phương pháp phân loại lỗi, đối tượng được phục vụ và tập request đủ điều kiện trước khi tính SLO.

Ví dụ mục tiêu *minh họa*, không phải chuẩn ngành bắt buộc:

| SLO | Mẫu số/cửa sổ | Mục tiêu ví dụ |
| --- | --- | --- |
| **GET catalog thành công và dưới 500 ms** | GET hợp lệ của khách hàng trong 28 ngày | 99,9% |
| **POST order được tiếp nhận đúng hạn** | POST hợp lệ và đủ điều kiện trong 28 ngày | 99,95% |
| **Checkout hoàn tất trong 2 phút** | Checkout đã nhận, không thuộc loại bị từ chối hợp lệ theo chính sách | 99% |
| **Export hoàn tất trong 10 phút** | Export hợp lệ đã nhận và đủ thời gian quan sát trạng thái cuối | 98% |
| **Webhook delivery đạt chính sách** | Event cần giao trong kỳ đo | 99,9% trong deadline định nghĩa |

Nếu checkout bị **từ chối thanh toán hợp lệ** vì ngân hàng không chấp nhận giao dịch, đó không nhất thiết là **lỗi availability**: hệ thống có thể đã xử lý yêu cầu đúng nghiệp vụ. Phải tách **từ chối nghiệp vụ dự kiến** khỏi **lỗi kỹ thuật làm không thể xử lý yêu cầu**. Tương tự, operation bị người dùng chủ động hủy có thể được phân loại khác với timeout worker.

### 11.2. Đừng để một request thành công che nhiều phút backlog

Giả sử trong một giờ có 10.000 POST export nhận 202 và chỉ 100 operation hoàn tất, còn 9.900 job nằm trong queue:

~~~text
HTTP acceptance observed: gần 100% thành công
Business completion: rất thấp trong deadline theo ví dụ
Queue wait age: tăng
User experience: phần lớn không có file tải
~~~

Nếu chỉ dùng **HTTP status của POST** làm SLI, hệ thống trông tốt dù người dùng không đạt mục tiêu. Với hệ thống bất đồng bộ, đo **completion theo cohort operation đã nhận** và deadline tương ứng; không chỉ chia số succeeded trong một giờ cho số operation được tạo cùng một giờ nếu nhiều operation vẫn đang chạy/chưa đủ thời gian xét.

### 11.3. Tách từng capability khỏi API overall score

Ví dụ Order Platform có thể công bố SLI theo endpoint group:

~~~text
catalog_read.availability
order_create.acceptance_availability
checkout.completion_availability
export.completion_availability
payment.reconciliation_lag
webhook.delivery_success_within_deadline
~~~

Một trung bình chung có thể che đường đi quan trọng nếu catalog nhận nhiều request hơn checkout. Đặt **mục tiêu cho những hành trình người dùng quan trọng** và xem dashboard tổng hợp như công cụ tóm tắt, không thay thế việc kiểm tra từng khả năng.

### 11.4. Error budget và dấu hiệu burn

Nếu SLO availability là **99,9%** trong một cửa sổ nhất định, error budget cho tập request đủ điều kiện tương ứng là **0,1%**. Tuy nhiên, không thể suy từ đó một lệnh “được phép down chính xác X phút” nếu mẫu số là request, traffic thay đổi theo giờ hoặc có chính sách loại trừ.

Để cảnh báo, có thể quan sát **burn rate** trên nhiều cửa sổ ngắn/dài nhằm phát hiện khi lỗi đang tiêu thụ ngân sách nhanh. Một cảnh báo đơn thuần “một pod unready trong 10 giây” có thể gây nhiễu nếu dịch vụ vẫn đạt SLO; ngược lại “checkout success giảm mạnh theo vùng” phải được ưu tiên dù tất cả pod ready.

## 12. Synthetic business checks: kiểm tra kết quả thật mà không tạo giao dịch thật

**Synthetic monitoring** mô phỏng một kịch bản do hệ thống chọn, từ điểm quan sát xác định. Nó bổ sung cho liveness và request metrics, nhất là khi một tính năng ít được sử dụng nên không có đủ traffic thực để phát hiện lỗi.

### 12.1. Thiết kế một giao dịch tổng hợp an toàn

Đối với Order API, một kịch bản sandbox:

1. Đăng nhập bằng **synthetic test identity** có quyền tối thiểu trong tenant thử nghiệm.
2. GET catalog và xác minh ít nhất một sản phẩm thử đã biết.
3. POST tạo **draft order** dùng Idempotency-Key ổn định theo lần thử.
4. GET order theo Location và xác minh trạng thái **draft**, currency và amount.
5. Cập nhật shipping_note có điều kiện bằng ETag nếu hợp đồng hỗ trợ.
6. Xóa/hủy draft trong phạm vi sandbox và xác minh không còn side effect mong muốn.
7. Ghi kết quả, thời gian thực hiện, mã lỗi và điểm gãy; không log secret.

**Không nên dùng giao dịch thanh toán thật hay đặt hàng thật chỉ để kiểm tra health**. Với thanh toán, ưu tiên **môi trường thử nghiệm được provider hỗ trợ**, giao dịch mô phỏng hoặc tín hiệu kỹ thuật ít rủi ro kết hợp với đo giao dịch thật qua telemetry và đối soát. Không tự tạo “refund rồi thanh toán lại” trong production nếu chưa có quy trình nghiệp vụ và kiểm soát phù hợp.

### 12.2. Kiểm tra đầu cuối nhưng có giới hạn

Một synthetic test cần:

- **Deadline tổng** để không mắc kẹt vô hạn.
- **Tần suất có kiểm soát** để tránh chiếm quota hoặc tăng tải trong lúc sự cố.
- **Idempotency và cleanup** để không tạo bản ghi trùng theo mỗi lần thử.
- **Định danh riêng** để không trộn đơn thử với báo cáo kinh doanh hoặc doanh thu thật.
- **Phạm vi quyền tối thiểu** và lưu giữ credential trong secret store.
- **Cảnh báo rõ lỗi ở bước nào**, không chỉ một nhãn tổng quát FAILED.
- **Phân biệt lỗi sandbox và production** nếu môi trường thử dùng dependency khác.

Một synthetic test có thể thành công nhưng một tenant production cụ thể vẫn lỗi quyền hoặc cấu hình. Vì vậy cần đối chiếu với **telemetry từ request thật** và theo vùng/tenant cohort có kiểm soát quyền riêng tư.

### 12.3. Tín hiệu nào phù hợp để đánh giá từng khả năng?

| Capability | Synthetic probe có thể dùng | Dữ liệu thực tế vẫn cần |
| --- | --- | --- |
| Catalog | GET sản phẩm thử, kiểm schema/content | Lỗi/độ trễ thật theo khu vực |
| Create order | Tạo và dọn draft order sandbox | Tỷ lệ tạo đơn thật, constraint, quyền tenant |
| Checkout | Provider test mode với transaction mô phỏng | Thanh toán thật đã xác nhận, reconciliation lag |
| Report export | Tạo export nhỏ, poll và tải file thử | Thời gian hoàn tất job lớn, backlog, file retention |
| Webhook | Phát event thử có chữ ký, receiver ghi inbox và dedup | Delivery thật, retry, queue/DLQ và xử lý nghiệp vụ |

Đây là **mô hình test** chứ không phải lời khuyên chạy tất cả probe mỗi vài giây. Test đầu cuối nhiều bước có chi phí và rủi ro cao hơn local readiness nên đặt ở cadence phù hợp.

## 13. Tại sao một status “UP” có thể đánh lừa vận hành?

Trong hệ phân tán, trạng thái quan sát phụ thuộc **điểm đo, thời gian, quyền, vùng và hành động được kiểm tra**. Dưới đây là các trường hợp dễ gây false green.

### 13.1. Pod ready nhưng gateway/TLS lỗi

~~~text
Pod /ready: 204
Service endpoints: có pod sẵn sàng
Gateway: route /v1/payments cấu hình sai
Client public GET/POST: 404/502
~~~

Probe chỉ chạy trong mạng cluster có thể không đi qua gateway. Cần một **external synthetic request** qua đường tương tự client và theo dõi HTTP status ngoài ranh giới pod.

### 13.2. Authentication lỗi ở một tenant

~~~text
Pod /ready: 204
Database: UP
Identity provider: UP
Tenant org_sun: policy mới khiến GET /orders luôn 403 sai
Tenant org_moon: hoạt động bình thường
~~~

Kiểm tra “IDP up” không chứng minh **authorization policy được áp dụng đúng**. Monitor cần quan sát **tỷ lệ lỗi 401/403 bất thường**, khả năng theo cohort an toàn và synthetic identity/permission matrix phù hợp, không chỉ kiểm tra token endpoint phản hồi.

### 13.3. Search index hoặc replica quá trễ

~~~text
GET /orders/{id} từ DB primary: thấy đơn mới
GET /orders?status=confirmed từ search index: chưa thấy
/ready: 204
~~~

API có thể vẫn ready nhưng **khả năng tìm kiếm/danh sách** không đáp ứng độ mới mà hợp đồng đã cam kết. Nên đo **replication/index lag** và kiểm tra read consistency. Nếu eventual consistency đã được công bố, việc chậm trong mức cho phép là hành vi dự kiến; vượt mức đó là dấu hiệu suy giảm nghiệp vụ.

### 13.4. Worker còn process nhưng không tiêu thụ được job

Worker liveness vẫn đạt, nhưng không có quyền đọc queue sau một lần xoay credential. Nếu service dùng queue depth và **age of oldest job** làm signal, sự cố được phát hiện; nếu chỉ dùng “worker pid tồn tại”, dashboard có thể bỏ qua hàng nghìn operation kẹt.

### 13.5. Cache trả dữ liệu cũ hoặc sai tenant

CDN có thể có hit ratio cao và p95 thấp trong khi query key bỏ qua **cursor/filter** hoặc cache dùng lại dữ liệu theo token cũ. Một API trả 200 nhưng **trả sai dữ liệu hoặc ngoài quyền** không thể được coi là “business healthy”. Cần đo đúng đắn bằng **contract tests, authorization tests và synthetic cases** ngoài chỉ số độ trễ.

### 13.6. Chỉ một region hoặc một kiểu client bị lỗi

Một synthetic monitor chạy từ datacenter gần backend có thể thành công, nhưng người dùng ở vùng khác bị DNS, CDN hoặc route lỗi. Nên đặt điểm đo từ những vùng/đường đi quan trọng, kiểm tra IPv4/IPv6 nếu có yêu cầu, và phân tích lỗi theo client/API version mà không làm metric cardinality bùng nổ.

**Bài học chung:** Tình trạng một **process** không đại diện cho **hành trình người dùng**, và tình trạng một hành trình thử cũng không đại diện cho mọi tenant/role/vùng. Các tín hiệu phải được gắn phạm vi rõ ràng.

## 14. Thiết kế cảnh báo: đúng người, đúng nguyên nhân, đúng mức ảnh hưởng

Nếu mọi tín hiệu đều được chuyển thành một cảnh báo “API DOWN”, đội vận hành sẽ mất thời gian xác định **đây là lỗi một pod, một phụ thuộc hay một hành trình nghiệp vụ**. Cảnh báo cần phản ánh hành động cụ thể mà người nhận có thể thực hiện.

### 14.1. Bảng cảnh báo theo mức

| Tín hiệu | Mức ảnh hưởng cần đánh giá | Hành động đầu tiên hợp lý |
| --- | --- | --- |
| Một pod liveness fail, các pod còn lại phục vụ tốt | Instance/local | Kiểm tra restart, crash, deadlock, OOM |
| Tất cả pod readiness fail sau deploy | Toàn service có thể mất endpoint | Xem boot failure, config, migration, policy readiness |
| Readiness dao động liên tục | Routing/ổn định | Kiểm tra timeout, hysteresis, dependency spike, tải probe |
| Synthetic GET public lỗi, pod ready | Edge/public path | Kiểm tra DNS, TLS, CDN, gateway, route và authentication |
| Checkout success rate giảm, catalog bình thường | Capability/payment | Kiểm tra payment provider, inventory, business errors, retry |
| Export queue age tăng, HTTP 202 vẫn tốt | Async pipeline | Kiểm tra worker, queue, object storage, dead-letter |
| 401/403 tăng sau policy rollout | Tenant/identity/scope | Xác nhận thay đổi chính sách và quyền, rollback flag nếu cần |
| 5xx tăng trên một release cụ thể | Deployment | So sánh canary/control và khả năng rollback an toàn |
| Cache trả dữ liệu ngoài tenant | Bảo mật nghiêm trọng | Cô lập/bypass cache, chặn phục vụ sai, điều tra phạm vi ảnh hưởng |

Không phải cảnh báo nào cũng cần đánh thức người trực on-call. Một pod unready vài giây trong rolling deployment có thể là tín hiệu dự kiến; ngược lại **rò dữ liệu ngoài quyền** cần xử lý ngay, kể cả lượng request nhỏ.

### 14.2. Tránh cảnh báo trùng khi dependency chung bị lỗi

Nếu một database chung down, hàng chục service sẽ ghi 5xx. Có thể phân tầng thông tin:

~~~text
Database connectivity outage (nguyên nhân hạ tầng)
  -> Order read availability giảm
  -> Order create availability giảm
  -> Checkout completion giảm
~~~

Vận hành cần thấy cả **nguyên nhân được nghi ngờ** và **ảnh hưởng người dùng**. Chỉ cảnh báo database down có thể thiếu mức tác động; chỉ cảnh báo 20 endpoint lỗi có thể gây nhiễu. Nhóm cảnh báo theo service dependency/incident và thêm business SLI giúp định vị nhanh.

### 14.3. Dùng độ trễ và ngưỡng phù hợp

Một readiness probe fail một lần có thể do jitter hoặc GC pause; một chuỗi fail kéo dài có ý nghĩa khác. Cấu hình **failureThreshold**, thời gian timeout, điều kiện chuyển lại ready và alert window phải phản ánh **thời gian đáp ứng thực tế**.

Tuy nhiên, không dùng cơ chế debounce kéo dài để che lỗi nghiêm trọng. Với lỗi bảo mật hoặc thao tác thanh toán có nguy cơ thu trùng, **cảnh báo/giảm chức năng ngay** có thể quan trọng hơn việc tránh một cảnh báo giả.

### 14.4. Đo cả mức độ suy giảm thay vì chỉ true/false

Một synthetic checkout có thể thất bại 1/10 lần, không có nghĩa hoàn toàn unavailable nhưng cũng không “healthy”. Một dashboard tốt cho phép nhìn:

- Tỷ lệ lỗi và **loại lỗi** theo endpoint/capability.
- Latency p50/p95/p99, timeout, retry và saturation.
- Số lượng người dùng/tenant/vùng bị ảnh hưởng.
- Tình trạng backlog và sự chậm trễ nghiệp vụ.
- Release/config revision liên quan tới thời điểm bắt đầu lỗi.
- Quá trình phục hồi sau rollback, failover hoặc giảm tải.

**Một trạng thái tổng hợp chỉ có ích nếu biết cách nó được tính.** Không gộp khả năng thanh toán bị lỗi vào điểm trung bình toàn API cao do traffic GET catalog nhiều hơn.

## 15. Runbook xử lý: từ tín hiệu đến quyết định vận hành

Khi API có vấn đề, một trình tự điều tra rõ ràng giúp tránh thao tác gây hại như restart toàn hệ thống hoặc tăng retry vô hạn.

### 15.1. Lưu đồ triage

~~~mermaid
flowchart TD
    A[Người dùng báo lỗi hoặc alert] --> B{Request public có tới service?}
    B -->|Không| C[Kiểm tra DNS, TLS, gateway, CDN, mạng]
    B -->|Có| D{Instance live và ready?}
    D -->|Không live| E[Điều tra crash, deadlock, OOM và restart]
    D -->|Live nhưng unready| F[Kiểm tra boot, drain, capacity và readiness dependency]
    D -->|Có| G{Nghiệp vụ nào không đạt?}
    G -->|HTTP synchronous| H[Inspect dependency, errors, latency, quyền, data]
    G -->|Async pipeline| I[Inspect queue age, worker, job states và outbox]
    G -->|Một tenant/role| J[Inspect auth policy, cache scope và config]
    C --> K[Đối soát phục hồi]
    E --> K
    F --> K
    H --> K
    I --> K
    J --> K
    K --> L[Đo lại business SLI, kiểm side effects và thông báo]
~~~

**Không giả định chỉ có một nguyên nhân.** Một lỗi database có thể kích hoạt retry storm ở API, làm CPU tăng và sau đó readiness fail; điều tra cần xem chuỗi nguyên nhân chứ không chỉ triệu chứng cuối.

### 15.2. Các câu hỏi trong 5 phút đầu sự cố

1. Lỗi xảy ra từ **bên ngoài** hay chỉ từ một monitor nội bộ?
2. Bắt đầu từ khi nào, có liên quan đến **release/config/migration/certificate** mới?
3. Ảnh hưởng **toàn bộ endpoint**, một capability, một tenant/role hay một vùng?
4. Những request có trả **503/504**, hoặc 200 nhưng kết quả nghiệp vụ sai?
5. Có operations đang **queued/running quá hạn** không?
6. Hệ thống có đang gây **side effect trùng** do retry hoặc restart không?
7. Có dữ liệu **riêng tư/cross-tenant** bị trả sai qua cache hoặc quyền không?
8. Có thể **giảm chức năng** an toàn mà vẫn phục vụ các đường đi không phụ thuộc vào vùng lỗi không?
9. Có đủ **request ID, trace ID, operation ID** để đối soát mà không lộ secret không?
10. Biện pháp khắc phục dự kiến có làm mất dữ liệu chưa commit, duplicate job hoặc cắt kết nối đột ngột không?

### 15.3. Những thao tác “sửa nhanh” có thể làm sự cố tệ hơn

| Thao tác | Rủi ro |
| --- | --- |
| Restart toàn bộ pod vì payment provider down | Làm mất cache, gây connection storm, không khắc phục upstream |
| Bật liveness deep check cho mọi dependency | Phân tán sự cố phụ thuộc thành restart storm toàn dịch vụ |
| Tắt readiness để “đưa pod vào traffic bằng mọi giá” | Gửi request tới instance chưa khởi tạo, tăng 5xx |
| Retry toàn bộ POST thanh toán bằng key mới | Có nguy cơ thu tiền hoặc tạo nghiệp vụ trùng |
| Xóa queue khi backlog tăng | Mất công việc đã tiếp nhận, vi phạm hợp đồng |
| Trả 200 từ mọi endpoint để dashboard xanh | Che mất lỗi thật, client quyết định sai |
| Bỏ authorization khỏi synthetic test cho dễ chạy | Probe không còn đại diện đường đi client thật |
| Bật cache chung để giảm tải trong sự cố | Có nguy cơ trả dữ liệu sai tenant hoặc stale nguy hiểm |

Một runbook hiệu quả cần biết **điểm xác nhận durable**, **cơ chế retry/idempotency** và **trạng thái cuối theo nghiệp vụ** trước khi replay công việc hoặc chuyển traffic.

## 16. Graceful shutdown và triển khai không gián đoạn

Trong rolling deployment, một pod có thể bị dừng khi đang xử lý request. Thời điểm này minh họa rõ liveness khác readiness: **pod còn sống nhưng chủ động không nhận thêm việc**.

### 16.1. Chuỗi dừng an toàn

~~~text
T0: Nhận tín hiệu chuẩn bị dừng.
T1: Chuyển readiness sang false / trạng thái draining.
T2: Cơ chế routing cập nhật endpoint, cần tính độ trễ propagation.
T3: Dừng nhận công việc mới ở API/worker theo policy.
T4: Hoàn tất request đang chạy hoặc chuyển giao/đánh dấu có thể retry.
T5: Ghi bền operation/outbox/inbox cần phục hồi.
T6: Đóng listener, connection và tiến trình trước khi hết grace period.
~~~

Thứ tự cụ thể phụ thuộc framework, orchestrator, load balancer, keep-alive connection và cấu hình shutdown. Không hứa “không còn request mới” ngay khi readiness đổi; có thể có connection/request đã đi qua router.

### 16.2. Test trong lúc deploy

Để xác minh, thực hiện:

- Gửi các GET đọc liên tục qua gateway khi rollout một bản build mới.
- Gửi POST có Idempotency-Key và làm dừng instance sau khi đã commit nhưng trước response.
- Thử một request dài hơn graceful timeout và xác định lỗi trả ra.
- Cho worker nhận một job rồi dừng trước/sau commit side effect, kiểm thử resume/dedup.
- Kiểm tra giai đoạn **chưa ready sau startup** không nhận traffic bình thường.
- Kiểm tra một pod unready không kéo cả API xuống nếu còn instance ready đủ capacity.
- Đo số 5xx, timeout, retry và backlog trong cả quá trình rollout.

Nếu client đã timeout một POST nhưng server có thể đã commit, client cần **tra cứu theo idempotency key/operation ID** thay vì tạo intent mới. Đây là liên kết giữa **lifecycle vận hành** và **hợp đồng request-response**.

### 16.3. Auto-scaling không thay thế readiness hay completion

Khi API autoscale từ 3 lên 20 pod, mỗi pod mới chỉ nên nhận traffic khi đã ready. Nhưng tăng số API pod **không giải quyết** worker pool chết hoặc payment provider bị rate limit. Một hệ thống async có thể cần autoscale worker dựa vào **queue age/throughput**, chứ không chỉ CPU của HTTP API.

Ngược lại, scaling quá nhanh trong sự cố dependency có thể tạo thêm hàng nghìn kết nối, tăng tải database và làm toàn hệ thống chậm hơn. Cần giới hạn đồng thời, retry budget, circuit breaker và giám sát saturation.

## 17. Ma trận kiểm thử: tiến trình, readiness và nghiệp vụ

Một bộ kiểm thử cần chứng minh **ba lớp có thể thay đổi độc lập** và hệ thống vẫn chọn hành động phù hợp. Test không chỉ nhìn code 200/503; còn phải xem **routing, vòng đời process, trạng thái nghiệp vụ, dữ liệu và khả năng phục hồi**.

| ID | Tình huống tiêm lỗi | Liveness kỳ vọng | Readiness kỳ vọng | Kỳ vọng nghiệp vụ/vận hành |
| --- | --- | --- | --- | --- |
| **HL-01** | Process chạy bình thường | Đạt | Đạt sau khởi tạo | API thực hiện request hợp lệ |
| **HL-02** | Process đang boot, chưa tải cấu hình thiết yếu | Có thể đạt | Không đạt | Chưa đưa instance vào traffic |
| **HL-03** | Boot chậm nhưng đang tiến triển | Không restart quá sớm nếu startup probe còn trong ngưỡng | Đánh giá sau startup theo cấu hình | Dịch vụ có thời gian khởi tạo được cấp |
| **HL-04** | Deadlock thực sự ở thành phần chính | Liveness phát hiện thất bại theo thiết kế | Thường không đạt | Có chính sách restart, ghi bằng chứng lỗi |
| **HL-05** | Process đang drain | Đạt | Không đạt | Request đang chạy được xử lý/chuyển giao |
| **HL-06** | Readiness fail một lần vì jitter | Không ảnh hưởng liveness | Theo ngưỡng/hysteresis | Không tạo restart storm |
| **HL-07** | Một pod unready, còn pod khác ready | Pod còn sống theo thực tế | Pod lỗi bị loại routing | API vẫn phục vụ theo capacity |
| **HL-08** | Tất cả pod unready | Không nhất thiết dead | Không có instance nhận traffic bình thường | Cảnh báo mất endpoint/phụ thuộc |
| **DP-01** | Database giao dịch mất kết nối | Vẫn đạt nếu process tiến triển | Theo readiness policy | Tạo đơn lỗi có cấu trúc; catalog có thể tiếp tục |
| **DP-02** | Payment Provider trả 503 | Không restart API vì provider | Không buộc toàn API unready | Checkout suy giảm; catalog không bị ảnh hưởng vô cớ |
| **DP-03** | Object storage lỗi | Đạt | API nhận export có thể đạt | Export completion failed/retrying; quan sát job |
| **DP-04** | Queue ngừng nhận job | Có thể đạt | Tùy khả năng tiếp nhận được cam kết | Không ACK 202 giả nếu không ghi bền operation |
| **DP-05** | Worker ngừng consume queue | HTTP API có thể đạt | HTTP API có thể đạt | Queue age tăng, completion SLI giảm, alert |
| **DP-06** | Cache phục vụ catalog fresh khi DB đọc tạm lỗi | Đạt | Theo khả năng phục vụ | GET có thể hoạt động, POST ghi vẫn lỗi |
| **DP-07** | Circuit breaker payment mở | Đạt | Theo capability policy | Payment fail-fast có cấu trúc, tránh retry storm |
| **BZ-01** | API trả 202 cho export, worker hoàn tất sau | Đạt | Đạt | Chỉ báo succeeded khi có kết quả thật |
| **BZ-02** | API trả 202, worker chết trước xử lý | Đạt | Có thể đạt | Không coi 202 là completion; job phải phục hồi/failed |
| **BZ-03** | Timeout sau khi tạo order đã commit | Đạt hoặc phụ thuộc sự cố | Theo tình trạng instance | Retry cùng key không tạo đơn thứ hai |
| **BZ-04** | Webhook receiver ACK sau ghi inbox nhưng worker lỗi | Đạt | Đạt | Delivery accepted khác business processed; có retry |
| **EX-01** | DNS/TLS public lỗi, local probes đều đạt | Đạt | Đạt | External synthetic fail, alert ngoài cluster |
| **EX-02** | Route gateway của API v2 sai | Đạt | Đạt | Contract test qua gateway phát hiện |
| **EX-03** | Chỉ tenant org_sun bị 403 sai | Đạt | Đạt | Phát hiện theo cohort và đối chiếu policy |
| **EX-04** | Search index chậm hơn giới hạn freshness | Đạt | Có thể đạt | Business read freshness alert |
| **SEC-01** | Dữ liệu tenant A xuất hiện ở tenant B qua cache | Đạt | Có thể đạt | **FAIL nghiêm trọng**, không đánh dấu healthy |
| **OP-01** | Rolling deploy, pod mới chưa ready | Theo tình trạng | Không đạt cho tới lúc sẵn sàng | Không nhận traffic trước boot hoàn tất |
| **OP-02** | Graceful shutdown giữa POST đã commit và response | Đạt cho tới khi dừng | Chuyển unready khi drain | Khôi phục bằng idempotency, không trùng side effect |
| **OP-03** | Liveness deep check vào provider bị lỗi | Không được biến dependency outage thành restart storm | Theo thiết kế | Test phát hiện cấu hình health sai |

Các kết quả **“có thể”** phải được cụ thể hóa bởi **readiness policy** của ứng dụng. Bảng không phải công thức tự động quyết định mỗi dependency down thì HTTP code gì; nó là danh mục tình huống cần có **expected behavior theo hợp đồng**.

### 17.1. Kiểm thử ở cấp unit, integration và end-to-end

| Cấp | Điều cần test |
| --- | --- |
| **Unit/state machine** | Chuyển startup → ready, ready → unready/draining, watchdog fail, timeout, điều kiện khôi phục |
| **Service integration** | Mô phỏng DB/queue/cache/provider lỗi, xem probe và endpoint nghiệp vụ phản hồi |
| **Orchestrator integration** | Pod có bị restart hay bị loại khỏi endpoint đúng mục đích không, startup probe có bảo vệ boot chậm không |
| **External synthetic** | DNS, TLS, gateway, auth, route, response schema và các thao tác thử an toàn |
| **Business end-to-end** | Tạo đơn/checkout/export hoàn tất, side effect một lần, queue worker và đối soát |
| **Chaos/failure injection** | Cắt dependency, trì hoãn response, thay đổi quyền, kill worker, mất kết nối giữa commit và ACK |

Không cần dùng một test production nguy hiểm để chứng minh mọi điều. Test khả năng thu tiền hai lần nên dùng sandbox/test-double và xác nhận idempotency; chaos test có mức ảnh hưởng lớn cần thực hiện trong môi trường kiểm soát và theo quy trình được phép.

### 17.2. Kiểm thử routing chứ không chỉ gọi thẳng pod

Một lỗi phổ biến là gọi trực tiếp **/internal/health/ready** thấy 503 và kết luận Kubernetes sẽ tự động loại pod ngay lập tức. Test integration cần quan sát **EndpointSlice/service routing** hoặc cơ chế load balancer tương ứng, gồm độ trễ cập nhật. Nếu có traffic đang chạy, cần xác nhận drain xử lý nó theo hợp đồng.

Tương tự, khi tất cả pod unready, một proxy có thể trả 503/502 tùy hạ tầng. **Không hứa client luôn nhận đúng một HTTP code chỉ từ readiness status**; cần kiểm tra toàn đường HTTP thực tế và ghi error contract/fallback.

### 17.3. Test false green và false red

Hai nhóm test quan trọng:

- **False green:** Probe trả healthy nhưng nghiệp vụ chủ chốt lỗi, ví dụ worker không xử lý export, payment provider down, database query sai quyền.
- **False red:** Probe trả unhealthy và làm mất traffic dù API vẫn có khả năng phục vụ những chức năng quan trọng, ví dụ recommendation engine lỗi nhưng catalog vẫn trả được.

Một bộ test chỉ có case service “hoàn toàn tốt” và “process bị kill” không chứng minh được ranh giới giữa ba trạng thái.

## 18. Mẫu runbook theo ba tín hiệu

Một runbook cho Order Platform có thể được trình bày:

| Tín hiệu | Diễn giải không nên vội | Thao tác xác minh |
| --- | --- | --- |
| **live 204** | “Mọi chức năng đều hoạt động” | Kiểm readiness, request error rate và business outcomes |
| **live fail** | “Database chắc chắn down” | Xem process, watchdog, OOM, thread/event loop, restart history |
| **ready 503** | “Nghiệp vụ toàn nền tảng đã thất bại” | Kiểm giai đoạn boot/drain, dependency bắt buộc, số instance ready khác |
| **ready 204** | “Mọi request sẽ thành công” | Kiểm response thực tế và phụ thuộc từng route |
| **POST trả 202** | “Export đã xong” | Tra operation status, queue age, result file |
| **Webhook receiver trả 2xx** | “Đơn đã thanh toán và gửi hóa đơn” | Kiểm inbox, consumer, payment status, reconciliation |
| **Tỷ lệ GET 200 cao** | “Checkout ổn” | Xem checkout completion và payment success riêng |
| **SLO completion đạt** | “Tất cả tenant đều ổn” | Phân tích cohort/vùng/role và sự cố nghiêm trọng có volume nhỏ |

### 18.1. Ví dụ báo cáo sự cố súc tích

~~~text
Incident: INC-2026-11-27-001
Scope: Payment confirmation, org_sun và một phần org_moon
Start: 08:02Z
Process liveness: 100% pod phản hồi
Readiness: Order API đang nhận traffic, 3/3 pod ready
Business impact: checkout completion giảm mạnh; catalog GET ổn
Evidence: payment provider timeout tăng, circuit breaker mở
Async operations: payment_unknown tăng; cần reconciliation
Immediate action: giữ catalog, fail-fast checkout theo contract
Safety: không retry payment bằng key mới; không kết luận fail khi chưa đối soát
Recovery criterion: payment outcomes được xác minh, backlog và SLI trở lại mức mục tiêu
~~~

Số liệu và ID chỉ là **ví dụ**, không phải báo cáo sự cố có thật. Cấu trúc nhấn mạnh **phạm vi ảnh hưởng người dùng**, **tín hiệu local** và **bằng chứng nghiệp vụ**, thay vì chỉ một dòng “service unhealthy”.

### 18.2. Điều kiện đóng sự cố

Không nên đóng incident chỉ vì:

~~~text
All pods ready.
~~~

Tùy sự cố, còn cần:

1. Request end-to-end qua đường client đạt điều kiện đúng.
2. Lỗi/độ trễ quay về mức kiểm soát phù hợp.
3. Backlog và operation quá hạn được xử lý hoặc có kế hoạch xử lý.
4. Payment/trạng thái có kết quả chưa xác định được **đối soát**.
5. Dữ liệu bị ghi trùng hoặc thiếu side effect được khắc phục.
6. Cảnh báo bảo mật, nếu có, được cô lập/đánh giá phạm vi.
7. Rollout/feature flag và dependency đã ổn định.

**Readiness trở lại là một mốc phục hồi hạ tầng, không phải bằng chứng duy nhất để đóng sự cố nghiệp vụ.**

## 19. Tình huống vận dụng: API xanh nhưng checkout không hoàn tất

Một doanh nghiệp thương mại điện tử vận hành **Order Platform** trên Kubernetes. API có ba endpoint giám sát:

~~~text
GET /internal/health/live
GET /internal/health/ready
GET /internal/health/startup
~~~

Hệ thống có các khả năng:

- **GET /v1/catalog** đọc dữ liệu sản phẩm.
- **POST /v1/orders** tạo đơn draft.
- **POST /v1/orders/{id}/confirm** tiếp nhận tác vụ xác nhận và trả **202**.
- **GET /v1/operations/{id}** xem trạng thái xác nhận.
- Worker thanh toán gọi Payment Provider và xử lý webhook để đối soát.

### 19.1. Dữ kiện sự cố

Lúc 09:00:

~~~text
API pods:                   6/6 Running
Liveness probe:             6/6 đạt
Readiness probe:            6/6 đạt
GET catalog success rate:   99,9% theo kỳ đo ví dụ
POST order 201 success rate: 99,8%
POST confirm 202 rate:      99,9%
Payment completion:         giảm từ 98% xuống 30%
Oldest pending operation:   tăng từ 10 giây lên 35 phút
Payment Provider:           nhiều timeout/503
Export worker:              bình thường
~~~

Nhóm vận hành phát hiện liveness đang gọi cả Payment Provider và quyết định restart mọi API pod khi provider trả 503. Sau vài phút, số pod restart tăng rất nhanh, catalog bắt đầu chậm vì warm cache lại liên tục, còn checkout vẫn không hoàn tất.

Một khách hàng nhấn **“Thanh toán”** hai lần vì giao diện chỉ hiển thị **HTTP 202** mà không có operation ID hoặc trạng thái xác nhận cuối. Hai request được gửi với **hai Idempotency-Key khác nhau**.

Sau khi Payment Provider phục hồi, các operation cũ được xử lý trễ, nhưng một số đơn có **payment_unknown** và cần đối soát trước khi xác nhận đã thanh toán.

### 19.2. Câu hỏi cho người học

1. Trước lúc nhóm vận hành restart pod, liveness và readiness đạt chứng minh điều gì? Có chứng minh checkout thành công không?
2. Payment Provider lỗi có bắt buộc làm **mọi Order API pod unready** không? Điều gì quyết định?
3. Vì sao gọi Payment Provider trong liveness là lựa chọn nguy hiểm trong tình huống này?
4. Đâu là những SLI cần tách riêng cho **POST confirm acceptance** và **checkout completion**?
5. Tại sao tuổi operation đang chờ tăng lên 35 phút là tín hiệu quan trọng dù HTTP 202 rate vẫn cao?
6. Nếu business yêu cầu thanh toán xong trong 2 phút, những operation **pending 35 phút** nên được phân loại và xử lý ra sao?
7. Làm sao giữ catalog hoạt động trong khi checkout giảm chức năng, thay vì loại hết API pod khỏi traffic?
8. Vì sao hai lần nhấn thanh toán với hai Idempotency-Key khác nhau có nguy cơ gây tác dụng phụ trùng?
9. Khi Payment Provider trở lại, điều kiện nào cho phép đánh dấu một payment **succeeded**, và khi nào phải giữ **payment_unknown/recovery_required**?
10. Hãy đề xuất ít nhất **mười test** bao phủ liveness, readiness, startup, dependency outage, queue, synthetic payment, duplicate request và graceful shutdown.
11. Hãy thiết kế cảnh báo để tránh 6 cảnh báo giống nhau từ từng pod mà vẫn thể hiện được **checkout impact**.
12. Nếu tất cả pod lại ready sau restart, có thể đóng sự cố ngay không? Cần xác minh thêm những gì?

### 19.3. Hướng giải tham khảo

**Câu 1:** Liveness đạt nghĩa mỗi process thỏa điều kiện kiểm tra liveness, readiness đạt nghĩa từng instance được xem là có thể nhận traffic theo policy. Chúng **không chứng minh đường đi thanh toán và đối soát thành công**.

**Câu 2–3:** Nếu Order API có catalog, tạo draft và nhận request async, Payment Provider có thể chỉ là dependency của **payment capability** chứ không phải điều kiện bắt buộc cho **toàn API readiness**. Gọi provider trong liveness khiến outage bên ngoài biến thành **restart storm**, không giải quyết nguyên nhân.

**Câu 4–5:** Tách **acceptance SLI** (request hợp lệ được ghi nhận đúng) và **completion SLI** (operation hoàn tất trong deadline được công bố). Queue age, backlog, worker errors và payment_unknown giúp nhận diện job kẹt sau 202.

**Câu 6:** Operation quá deadline phải được ghi nhận và theo dõi theo policy: có thể retry có giới hạn, chuyển **failed** nếu có căn cứ thất bại hoặc **recovery_required/payment_unknown** khi side effect chưa rõ. **Không được đánh dấu failed chỉ vì client timeout** nếu payment thực tế có thể đã được ghi nhận.

**Câu 7:** Giữ API pod đủ sức phục vụ catalog; payment path có thể **fail-fast 503/operation status thích hợp**, circuit breaker và thông báo giảm chức năng. Nếu hệ thống được tách thành nhiều service hoặc route, readiness có thể định nghĩa chi tiết theo vai trò của từng service.

**Câu 8–9:** Key mới có thể được server hiểu là ý định mới; nếu không có rào nghiệp vụ và idempotency ở payment provider, có nguy cơ thu trùng. Cần tra cứu operation và dùng cùng key cho cùng ý định. Kết quả payment chỉ được đánh dấu succeeded khi có **bằng chứng có thẩm quyền**, không chỉ dựa vào việc gửi HTTP request đi.

**Câu 10–11:** Có thể dùng các test HL-02/03/04/05, DP-02/04/05/07, BZ-02/03 và EX-01 từ ma trận. Alert nên nhóm nguyên nhân Payment Provider và gắn business impact checkout completion, thay vì chỉ page mọi pod đang có liveness fail.

**Câu 12:** Không. Còn phải kiểm tra checkout thực sự hoàn tất, operation quá hạn, payment_unknown, side effect trùng và báo cáo đối soát. Pod ready chỉ là một mốc phục hồi.

## 20. Checklist thiết kế và vận hành cho API

### 20.1. Thiết kế probe

- [ ] Liveness được định nghĩa theo **khả năng tiến triển của process**, không phải kết quả của mọi dependency.
- [ ] Startup probe hoặc cơ chế tương đương cho phép **khởi tạo chậm hợp lệ** mà không restart sớm.
- [ ] Readiness phản ánh **khả năng nhận traffic mới**, kể cả startup và draining.
- [ ] Dependency bắt buộc/tùy chọn/theo tính năng đã được phân loại.
- [ ] Probe có timeout, ngưỡng lỗi, tần suất và overhead được đo.
- [ ] Endpoint probe không tạo giao dịch nghiệp vụ hoặc quét dữ liệu đắt đỏ.
- [ ] Không trả stack trace, token, connection string hoặc thông tin nội bộ nhạy cảm công khai.
- [ ] Có test lỗi một pod, lỗi toàn dependency và khôi phục để tránh false green/false red.

### 20.2. Quan sát khả năng nghiệp vụ

- [ ] Các **capability quan trọng** được đặt tên và có tiêu chí thành công có thể kiểm chứng.
- [ ] HTTP acceptance khác **business completion**, đặc biệt với 202/webhook/queue.
- [ ] Có SLI/SLO phù hợp với hành trình người dùng, không chỉ average HTTP 200.
- [ ] Có monitor queue depth, worker throughput, oldest pending age và trạng thái cuối.
- [ ] Timeout hoặc 504 **không bị suy thành “chắc chắn chưa commit”**.
- [ ] Payment/fulfillment/export có cơ chế **idempotency, retry budget và reconciliation**.
- [ ] Synthetic checks an toàn, dùng sandbox/identity thử và không phát sinh giao dịch thật ngoài kiểm soát.
- [ ] Có điểm quan sát ngoài cluster cho DNS/TLS/gateway và một số khu vực quan trọng.
- [ ] Có phát hiện vấn đề một tenant/role/vùng dù chỉ số trung bình vẫn tốt.
- [ ] Có cảnh báo khi dữ liệu trả **ngoài quyền** hoặc không đúng contract, không chỉ khi response chậm.

### 20.3. Vận hành và triển khai

- [ ] Graceful shutdown chuyển instance **unready/draining** trước khi dừng.
- [ ] Request/job đang chạy được hoàn tất hoặc bàn giao theo một chính sách có thể phục hồi.
- [ ] Các thao tác ghi có idempotency để retry sau khi mất response không tạo side effect trùng.
- [ ] Scaling dựa trên đúng bottleneck: HTTP CPU/RPS, queue age hoặc worker capacity.
- [ ] Readiness và liveness có **phương án kiểm thử canary/rolling deployment**.
- [ ] Runbook phân biệt lỗi process, readiness, public gateway và business dependency.
- [ ] Có khả năng giảm chức năng hoặc fail-fast mà không cắt các chức năng vẫn khỏe.
- [ ] Alert có owner, severity và hướng điều tra, tránh cảnh báo trùng không cần thiết.
- [ ] Điều kiện đóng incident bao gồm **business recovery, backlog/reconciliation và bảo mật**.

## 21. Tổng kết: ba mức sức khỏe không thay thế cho nhau

Một kiến trúc quan sát API đáng tin cậy cần luôn phân biệt:

| Câu hỏi | Tín hiệu chính | Không được suy ra |
| --- | --- | --- |
| **Tiến trình còn sống và có thể tiến triển?** | Liveness | “Mọi endpoint và nghiệp vụ đều hoạt động” |
| **Instance có nên nhận request mới?** | Readiness | “Mọi request chắc chắn thành công” |
| **Khởi tạo đã hoàn tất?** | Startup probe | “Nghiệp vụ đầu cuối đã sẵn sàng mọi điều kiện” |
| **Một thao tác của người dùng có đạt mục tiêu?** | Business SLI, operation state, synthetic và telemetry | “Mọi pod đang ready” hoặc “mọi side effect phụ đã hoàn tất” |

Các nguyên tắc trọng tâm:

1. **Liveness cần phát hiện lỗi mà restart có thể giúp**, không biến outage của dependency thành restart hàng loạt.
2. **Readiness là quyết định điều phối traffic**, không phải trạng thái thành công của doanh nghiệp.
3. **Startup có mục tiêu riêng:** tránh giết một process đang khởi tạo đúng nhưng chậm.
4. **Business capability được xác minh theo kết quả có thẩm quyền**, không chỉ HTTP 200/201/202.
5. **Thành công tiếp nhận và thành công hoàn tất là hai SLI khác nhau** với tác vụ bất đồng bộ và webhook.
6. **Mỗi chức năng có dependency và mức suy giảm khác nhau**; một provider thanh toán lỗi không nhất thiết làm catalog mất phục vụ.
7. **Điểm quan sát quyết định điều được chứng minh:** local probe, external synthetic, real traffic metrics và business reconciliation bổ sung lẫn nhau.
8. **Cấu hình probe quá sâu hoặc quá nông đều có rủi ro**: restart storm và false ready.
9. **Graceful shutdown và retry/idempotency là hai phần của cùng một câu chuyện vận hành**, nhất là khi response mất sau commit.
10. **Đóng sự cố phải dựa vào phục hồi nghiệp vụ**, trạng thái công việc và an toàn dữ liệu, không chỉ số pod ready.

**Câu hỏi vận hành nên luôn được đặt theo đúng tầng:** “Process có đang tiến triển?”, “Instance có thể nhận request mới?”, và “Khách hàng có hoàn tất được nghiệp vụ mà hợp đồng API đã hứa không?”. Khi tách ba câu hỏi và gắn mỗi câu với probe, metrics, SLO và test phù hợp, đội kỹ thuật có thể **phát hiện đúng vấn đề, tránh hành động chữa nhầm và phục hồi API đáng tin cậy hơn**.
