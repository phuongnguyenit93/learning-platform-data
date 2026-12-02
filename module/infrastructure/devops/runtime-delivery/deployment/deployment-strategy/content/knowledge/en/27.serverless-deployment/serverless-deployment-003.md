# Đánh giá ảnh hưởng cold start, concurrency và hạn mức thực thi

## 1. Ba yếu tố quyết định độ trễ và khả năng chịu tải của Serverless

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Serverless giúp đội ngũ triển khai code hoặc container mà không phải tự quản lý toàn bộ máy chủ. Nền tảng tự cấp phát execution environment, mở rộng số instance theo nhu cầu và thu hồi tài nguyên khi tải giảm. Tuy vậy, hành vi scale và cách tính phí làm phát sinh ba nhóm vấn đề cần được thiết kế ngay từ đầu:

- **Cold start:** thời gian bổ sung khi nền tảng phải tạo hoặc khôi phục execution environment trước khi xử lý invocation.
- **Concurrency:** số invocation/request được xử lý đồng thời. Concurrency ảnh hưởng trực tiếp đến khả năng phục vụ, số kết nối tới dependency và chi phí.
- **Execution limits và quotas:** giới hạn thời gian chạy, bộ nhớ, CPU, payload, storage, số execution environment và các quota theo tài khoản/vùng.

Ba yếu tố có quan hệ chặt chẽ. Cold start làm tăng duration và có thể khiến concurrency tăng. Concurrency cao có thể chạm quota hoặc tạo quá nhiều connection tới database. Hạn mức thấp có thể làm invocation bị throttle, retry hoặc xếp hàng; retry lại làm tải tăng thêm.

Sau bài học, người học có thể:

1. Giải thích vòng đời invocation và nguyên nhân cold start.
2. Phân biệt cold start, warm invocation và scale-out.
3. Đánh giá tác động của package size, runtime, initialization và dependency.
4. Ước lượng concurrency từ request rate và duration.
5. Phân biệt reserved concurrency, provisioned concurrency và giới hạn scale.
6. Thiết kế backpressure, queue, retry, timeout và dead-letter handling.
7. Xác định execution limits và quota cần kiểm tra trước release.
8. Đánh giá ảnh hưởng tới database connection, downstream và chi phí.
9. Đo cold start, throttling, duration và queue age theo version.
10. Thiết kế Canary/Blue-Green và rollback cho function hoặc serverless service.

## 2. Execution environment và vòng đời invocation

### 2.1. Execution environment là gì?

Execution environment là đơn vị runtime mà nền tảng dùng để thực thi function hoặc container. Nó thường bao gồm:

- Runtime hoặc process khởi chạy ứng dụng.
- Code/package hoặc container image.
- Memory, CPU và giới hạn tài nguyên được cấp.
- Environment variables và cấu hình.
- Network identity và quyền truy cập.
- Runtime state tồn tại trong vòng đời environment.

Nền tảng có thể tái sử dụng environment cho nhiều invocation, nhưng thời gian tồn tại và chính sách reuse không được bảo đảm. Khi tải tăng, nền tảng có thể tạo thêm environment; khi tải giảm, environment có thể bị thu hồi.

Đối với function serverless, một environment thường xử lý một invocation tại một thời điểm, nhưng một số nền tảng và mô hình runtime hỗ trợ concurrency bên trong một instance. Với serverless container hoặc managed container service, một instance có thể xử lý nhiều request đồng thời tùy cấu hình. Không nên áp dụng một giả định concurrency duy nhất cho mọi nhà cung cấp.

### 2.2. Vòng đời cold và warm invocation

~~~mermaid
flowchart TD
    A["Request / event arrives"] --> B{"Reusable environment available?"}
    B -->|Yes| C["Warm invocation"]
    B -->|No| D["Allocate execution environment"]
    D --> E["Download / mount code or image"]
    E --> F["Start runtime and extensions"]
    F --> G["Run initialization code"]
    G --> H["Initialize clients and dependencies"]
    H --> I["Cold invocation starts handler"]
    C --> J["Run handler"]
    I --> J
    J --> K["Return result / acknowledge event"]
    K --> L{"Environment retained?"}
    L -->|Yes| M["May serve later invocation"]
    L -->|No| N["Environment reclaimed"]
~~~

Một cold invocation có thể bao gồm nhiều bước:

1. Scheduler chọn capacity và cấp execution environment.
2. Runtime hoặc container được khởi chạy.
3. Code package, layer hoặc image được tải/mount nếu cần.
4. Runtime extension và agent khởi động.
5. Module initialization và static initialization chạy.
6. Client tới database, cache hoặc API được tạo.
7. Handler bắt đầu xử lý request.

Warm invocation thường bỏ qua phần lớn bước cấp phát và initialization, nhưng vẫn chịu thời gian thực thi handler, network và dependency.

### 2.3. Cold start không chỉ là lần gọi đầu tiên sau deploy

Cold start có thể xuất hiện khi:

- Function vừa được tạo hoặc deploy version mới.
- Nền tảng scale từ zero.
- Tải tăng và cần thêm environment.
- Environment cũ đã bị thu hồi.
- Một vùng hoặc instance pool được mở rộng.
- Runtime hoặc container image cần được khởi tạo lại.
- Provisioned capacity chưa đủ cho concurrency thực tế.

Vì vậy, một function đã chạy ổn định nhiều giờ vẫn có thể phát sinh cold start khi burst traffic hoặc scale-out.

### 2.4. Cold start và warm invocation là phân phối, không phải hai con số cố định

Một service có thể có phần lớn request warm nhưng vẫn có tail latency cao do cold start. Cần quan sát:

- p50, p95 và p99 duration.
- Initialization duration hoặc chỉ số cold start tương đương.
- Tỷ lệ invocation cold.
- Tỷ lệ request chạm deadline.
- Số environment được tạo mới.
- Tải và latency của dependency trong lúc scale-out.

Không nên chỉ xem average duration. Người dùng thường cảm nhận các request ở p95/p99, nhất là API đồng bộ và luồng checkout.

## 3. Những nguyên nhân làm cold start tăng

### 3.1. Runtime và framework

Runtime cần thời gian khởi tạo process, tải thư viện và chạy bootstrap. Một framework lớn có thể quét package, tạo dependency graph, khởi tạo reflection hoặc compile code trước khi handler chạy.

Các yếu tố ảnh hưởng:

- Runtime language và version.
- Kích thước framework.
- Số module cần import.
- Static initialization.
- Reflection hoặc dependency injection container.
- Runtime extension và telemetry agent.
- JIT compilation hoặc class loading.

Tối ưu nên bắt đầu bằng đo từng phần initialization. Chuyển sang runtime khác chỉ vì một benchmark đơn lẻ có thể tạo thêm chi phí migration và rủi ro vận hành.

### 3.2. Package, layer và container image

Artifact lớn có thể làm tăng thời gian tải, mount, giải nén hoặc khởi động. Những nguồn thường gặp:

- Dependency không được dùng.
- SDK lớn được import toàn cục.
- File model hoặc dữ liệu tham chiếu lớn.
- Debug symbol và test fixture.
- Layer chứa package trùng lặp.
- Container image nhiều layer không cần thiết.

Cách cải thiện:

- Loại bỏ dependency không dùng.
- Chỉ import module cần thiết.
- Tách asset lớn khỏi package code nếu có thể tải theo nhu cầu.
- Dùng build tối ưu và layer hợp lý.
- Giảm tác vụ đồng bộ trong initialization.
- Đo image/package size và initialization time qua từng release.

Không chuyển toàn bộ initialization thành lazy load một cách máy móc. Nếu lần request đầu tiên phải tải quá nhiều dữ liệu, cold start có thể giảm nhưng first-request latency lại tăng.

### 3.3. Initialization code và dependency

Code chạy ngoài handler có thể được thực hiện khi environment khởi tạo. Những tác vụ thường làm cold start kéo dài:

- Tạo database connection.
- Đọc secret từ remote secret manager.
- Gọi API ngoài để lấy metadata.
- Nạp cache hoặc model.
- Tải cấu hình lớn.
- Chạy migration.
- Khởi tạo client đồng bộ nhiều service.

Phân loại initialization:

| Loại tác vụ | Cách xử lý thường phù hợp |
|---|---|
| Validate cấu hình cục bộ | Thực hiện trong initialization |
| Tạo client nhẹ, có thể tái sử dụng | Khởi tạo một lần theo environment |
| Lấy secret cần cho mọi request | Dùng cache có TTL và rotation policy phù hợp |
| Tải dữ liệu lớn | Tải theo nhu cầu hoặc dùng snapshot/cache có version |
| Migration database | Dùng release/migration job riêng, không chạy mỗi cold start |
| Kiểm tra dependency nặng | Dùng health/ready logic và circuit breaker phù hợp |

Không để mọi environment đồng thời chạy một migration hoặc một tác vụ bootstrap ghi dữ liệu dùng chung. Scale-out có thể tạo nhiều environment cùng lúc.

### 3.4. Network và VPC integration

Một số nền tảng cần thiết lập network interface, route hoặc tunnel trước khi function truy cập private network. Thời gian phụ thuộc provider, loại network integration và trạng thái capacity.

Cần đo cold start riêng cho:

- Function truy cập internet công khai.
- Function truy cập private database.
- Function gọi service qua VPC/private endpoint.
- Function có extension hoặc proxy network.

Không giả định VPC luôn gây cùng một mức overhead. Kiến trúc network và cơ chế tích hợp thay đổi theo nhà cung cấp và thế hệ nền tảng.

### 3.5. Runtime extension và observability agent

Extension có thể thu log, trace, metric, secret hoặc security signal. Chúng có ích nhưng cũng cần thời gian khởi động và tài nguyên.

Kiểm tra:

- Số extension.
- Initialization duration của từng extension.
- CPU/memory overhead.
- Retry khi collector không sẵn sàng.
- Extension có chặn handler startup không.
- Có thể chuyển một tác vụ sang asynchronous flush hay không.

Không tắt observability để cải thiện cold start nếu không đánh giá tác động tới khả năng phát hiện lỗi. Tối ưu cách khởi tạo và truyền dữ liệu thường tốt hơn bỏ telemetry.

## 4. Đo và phân tích cold start

### 4.1. Tách initialization duration khỏi handler duration

Tổng thời gian request có thể bao gồm:

~~~text
end_to_end_latency =
  gateway_or_ingress_time
  + queue_or_dispatch_delay
  + environment_initialization_time
  + handler_execution_time
  + downstream_network_time
  + response_serialization_time
~~~

Các thành phần có thể chồng lấp hoặc được đo theo cách khác nhau tùy nền tảng. Cần dùng trace và metric provider cung cấp để xác định ranh giới thực tế.

Không gán toàn bộ latency cao cho cold start nếu handler đang chờ database hoặc API ngoài.

### 4.2. Metric cần thu thập

| Metric | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Initialization duration | Thời gian khởi tạo environment | Đo cold start overhead |
| Handler duration | Thời gian xử lý code | Phân tích logic và dependency |
| Invocation count | Số lần thực thi | Đặt trong bối cảnh traffic |
| Concurrent executions | Số invocation đồng thời | So với quota/capacity |
| Throttles | Invocation bị từ chối hoặc trì hoãn do limit | Phát hiện thiếu concurrency/quota |
| Error count/rate | Lỗi thực thi | Phân biệt lỗi code và hạ tầng |
| Timeout count | Invocation vượt giới hạn thời gian | Kiểm tra deadline và dependency |
| Queue age/iterator age | Tuổi event chờ xử lý | Phát hiện backlog |
| Memory utilization | Mức dùng memory | Tìm OOM hoặc cấp phát quá lớn |
| Downstream connection count | Số kết nối tới dependency | Phát hiện scale-out gây áp lực |

Tên metric khác nhau theo provider. Cần map khái niệm sang metric chính thức của nền tảng đang sử dụng.

### 4.3. Phân đoạn theo version và loại traffic

Cold start của candidate có thể khác stable vì:

- Package size lớn hơn.
- Runtime version mới.
- Initialization thêm client.
- Feature flag bật tác vụ mới.
- Provisioned capacity chưa được cấp cho version mới.
- Canary chỉ nhận một phần traffic và scale pattern khác.

Gắn release ID/version vào log và trace. Metric label cần kiểm soát cardinality; không đưa user ID, request ID hoặc token vào label.

### 4.4. Thiết kế benchmark hợp lý

Một phép đo cold start nên có:

1. Môi trường và cấu hình giống production.
2. Số lần lặp đủ lớn.
3. Tách invocation sau scale-to-zero với warm invocation.
4. Kiểm tra burst và steady traffic.
5. Đo p50/p95/p99.
6. Ghi runtime, memory, package size và network mode.
7. Đo downstream latency riêng.
8. Lặp lại cho stable và candidate.

Không dùng một lần gọi sau deploy làm kết luận. Environment có thể được giữ lại hoặc reuse ngoài ý muốn, khiến phép đo không còn đại diện cold start.

## 5. Giảm cold start

### 5.1. Tối ưu initialization

- Giữ initialization ngắn và có thứ tự.
- Tránh gọi API ngoài không cần thiết trong module load.
- Dùng client singleton theo environment nếu an toàn.
- Reuse connection theo vòng đời environment nhưng xử lý stale connection.
- Lazy-load module chỉ dùng ở một số code path.
- Cache metadata có TTL và version.
- Không chạy migration hoặc backfill trong handler initialization.
- Tách tác vụ không cần thiết khỏi critical path.

### 5.2. Giảm kích thước artifact

- Tree-shaking hoặc loại bỏ dependency không dùng.
- Giảm số layer/package.
- Dùng base image nhỏ nhưng vẫn được vá bảo mật.
- Tách model/dataset lớn.
- Tránh copy test data/debug tools vào production artifact.
- Kiểm tra image pull và registry latency.

### 5.3. Provisioned hoặc pre-warmed capacity

Một số nền tảng cung cấp provisioned concurrency, pre-initialized environment, minimum instance hoặc cơ chế tương đương. Nền tảng giữ sẵn một số environment đã khởi tạo để giảm cold start cho phần capacity đó.

Lợi ích:

- Giảm initialization latency cho request nằm trong capacity đã chuẩn bị.
- Giúp tail latency dễ dự đoán hơn.
- Hữu ích cho API latency-sensitive hoặc giờ cao điểm đã biết.

Trade-off:

- Có thể phát sinh chi phí khi capacity chưa có traffic.
- Cần xác định số environment cần giữ.
- Có thể cần cập nhật provisioned capacity theo version/alias.
- Request vượt capacity vẫn có thể cần scale thêm và cold start.
- Không thay thế quota và concurrency planning.

Provisioned capacity không phải bảo đảm mọi request đều warm nếu traffic vượt mức đã cấp hoặc cấu hình sai alias/version.

### 5.4. Scheduled warm-up

Gọi function định kỳ để giữ environment có thể làm giảm cold start trong một số điều kiện, nhưng không phải bảo đảm. Nền tảng có thể thu hồi environment bất cứ lúc nào; lịch gọi không bảo đảm environment cụ thể sẽ được reuse cho request thật.

Warm-up traffic cũng có thể tạo chi phí, gây side effect nếu handler không phân biệt invocation loại này và làm metric traffic sai lệch.

Nếu latency SLO yêu cầu capacity luôn sẵn sàng, dùng cơ chế provisioned/minimum capacity được nền tảng hỗ trợ và kiểm chứng. Không dựa vào ping giả như một hợp đồng availability.

### 5.5. Snapshot/restore và runtime optimization

Một số runtime/provider hỗ trợ snapshot trạng thái khởi tạo hoặc tối ưu restore. Các cơ chế này có thể giảm thời gian khởi tạo nhưng có yêu cầu riêng:

- Không snapshot secret hoặc credential có vòng đời ngắn theo cách không an toàn.
- Làm mới entropy, connection và token sau restore khi cần.
- Không giả định socket hoặc database connection còn hợp lệ.
- Kiểm tra thread, timer và background task.
- Đo restore latency và correctness trên runtime thực tế.

Đây là tính năng phụ thuộc nền tảng, không phải hành vi chung của mọi Serverless.

## 6. Concurrency: số invocation xử lý đồng thời

### 6.1. Khái niệm

Concurrency là số invocation đang thực thi tại cùng thời điểm. Nếu một function nhận nhiều request trong khi các invocation trước chưa kết thúc, nền tảng cần thêm execution environment hoặc concurrency slot.

Concurrency ảnh hưởng tới:

- Khả năng xử lý request.
- Số instance/runtime đang hoạt động.
- Số kết nối database và downstream.
- Memory và CPU tổng.
- Queue backlog và thời gian chờ.
- Chi phí theo request/duration/capacity.
- Khả năng chạm concurrency quota.

### 6.2. Ước lượng concurrency bằng request rate và duration

Một ước lượng cơ bản dựa trên Little’s Law:

~~~text
average_concurrency ≈
  arrival_rate_per_second × average_duration_seconds
~~~

Ví dụ:

- Traffic trung bình: 80 request/giây.
- Duration trung bình: 0,25 giây.

Concurrency trung bình ước tính:

~~~text
80 × 0.25 = 20 concurrent invocations
~~~

Nếu duration tăng lên 1 giây do database chậm:

~~~text
80 × 1 = 80 concurrent invocations
~~~

Traffic không đổi nhưng concurrency tăng gấp bốn. Vì vậy, dependency chậm có thể làm concurrency tăng, chạm quota và gây throttling dây chuyền.

Đây là ước lượng trung bình. Capacity planning cần xét peak arrival rate, duration distribution, burst, retry và thời gian scale.

### 6.3. Ví dụ tính peak

Giả sử peak traffic là 300 request/giây và duration trung bình trong peak là 0,4 giây:

~~~text
300 × 0.4 = 120 concurrent invocations
~~~

Nếu cần safety margin 30%, capacity mục tiêu sơ bộ là:

~~~text
120 × 1.3 = 156 concurrent invocations
~~~

Margin cần dựa trên burst, p95/p99 duration, retry và headroom thực tế. Không lấy 156 làm quota cố định cho mọi service.

### 6.4. Duration tăng tạo hiệu ứng khuếch đại

Một downstream database chậm làm invocation giữ slot lâu hơn. Khi slot bị giữ lâu:

1. Concurrency tăng.
2. Nền tảng tạo thêm environment nếu còn quota.
3. Mỗi environment có thể tạo connection mới.
4. Database nhận nhiều connection và query đồng thời hơn.
5. Database càng chậm.
6. Invocation giữ slot lâu hơn nữa.

Đây là vòng lặp khuếch đại. Cần giới hạn concurrency, connection pooling, timeout, circuit breaker và backpressure để bảo vệ dependency.

## 7. Các loại giới hạn concurrency

### 7.1. Account/region concurrency quota

Provider thường có quota tổng cho concurrency trong một account/project/region. Nhiều function hoặc service có thể dùng chung quota này.

Cần kiểm tra:

- Quota hiện tại.
- Mức dùng peak.
- Phần capacity được reserved cho service khác.
- Burst scaling behavior.
- Quota increase request và lead time.
- Các function có thể tăng tải cùng lúc.

Một function riêng lẻ có thể không chạm giới hạn cấu hình nhưng toàn account vẫn hết quota.

### 7.2. Reserved concurrency

Reserved concurrency thường dành một phần concurrency cho function và đồng thời đặt giới hạn tối đa function được sử dụng. Nó giúp cô lập tài nguyên giữa các function.

Dùng khi:

- Một function critical cần giữ capacity.
- Function batch không được chiếm hết quota.
- Cần giới hạn áp lực lên database.
- Cần kill switch bằng cách đặt concurrency về 0 nếu provider hỗ trợ semantics này.

Reserved concurrency không tự tạo environment warm. Nó là quota/capacity allocation hoặc cap, không đồng nghĩa provisioned concurrency.

### 7.3. Provisioned concurrency

Provisioned concurrency giữ sẵn số execution environment đã khởi tạo cho một version hoặc alias theo mô hình provider. Nó nhằm giảm cold start cho phần capacity đã chuẩn bị.

Cần xác minh:

- Capacity gắn với version hay alias nào.
- Alias đang trỏ đúng version không.
- Provisioned capacity đã đạt trạng thái ready chưa.
- Request vượt provisioned capacity xử lý ra sao.
- Có đủ account concurrency quota cho phần capacity này không.
- Chi phí idle và scaling policy.

### 7.4. Per-function hoặc per-service maximum

Một số nền tảng cho phép giới hạn max instances hoặc max concurrency trên service. Đây là cách bảo vệ downstream khỏi scale-out không kiểm soát.

Ví dụ: nếu database chỉ an toàn với 250 connection từ một service, có thể đặt max instances và connection pool sao cho tổng connection không vượt ngân sách đó.

Cần tính thêm connection của job, admin, migration và service khác; không dùng toàn bộ database connection budget cho function này.

### 7.5. So sánh các cơ chế

| Cơ chế | Mục tiêu | Giảm cold start? | Giới hạn tải? |
|---|---|---|---|
| Account concurrency quota | Giới hạn tổng theo account/region | Không trực tiếp | Có |
| Reserved concurrency | Dành và/hoặc cap concurrency cho function | Không trực tiếp | Có |
| Provisioned concurrency | Giữ environment đã khởi tạo | Có cho capacity đã chuẩn bị | Không phải cap tổng |
| Max instances | Giới hạn số instance/service | Có thể làm tải vượt giới hạn phải chờ/throttle | Có |
| Queue buffering | Tách tốc độ nhận khỏi tốc độ xử lý | Không trực tiếp | Có, qua consumer concurrency |

Tên gọi và semantics cụ thể thay đổi theo provider. Luôn xác minh quota và hành vi throttling trên nền tảng đang dùng.

## 8. Throttling, backpressure và queue

### 8.1. Throttling là gì?

Throttling xảy ra khi nền tảng không thể hoặc không được phép nhận thêm invocation tại concurrency/throughput hiện tại.

Biểu hiện có thể là:

- Request đồng bộ nhận 429/5xx hoặc lỗi provider tương đương.
- Event bất đồng bộ được giữ lại và retry theo policy.
- Queue consumer giảm tốc độ poll.
- Request bị trì hoãn hoặc từ chối.
- Provider phát metric throttle và log tương ứng.

Không phải mọi trigger có cùng semantics. API Gateway, event source mapping, queue và direct invocation có thể phản ứng khác nhau.

### 8.2. Backpressure

Backpressure làm chậm nguồn gửi khi consumer không đủ khả năng xử lý. Mục tiêu là giữ hệ thống trong giới hạn an toàn thay vì nhận mọi request rồi để latency và lỗi tăng không kiểm soát.

Cơ chế có thể gồm:

- Giới hạn concurrency.
- Queue hoặc stream buffer.
- Rate limit ở API gateway.
- Producer throttling.
- Batch size và polling control.
- Retry có backoff.
- Circuit breaker.
- Shed load cho request không critical.

### 8.3. Queue giúp hấp thụ burst

Với asynchronous processing:

1. API nhận request và ghi event vào queue.
2. Worker xử lý theo concurrency được phép.
3. Nếu traffic tăng đột biến, queue giữ backlog.
4. Consumer scale trong giới hạn capacity.
5. Queue age cho biết event chờ lâu tới mức nào.

Queue tách burst khỏi tốc độ xử lý nhưng không xóa giới hạn throughput. Nếu arrival rate dài hạn lớn hơn processing rate, backlog tiếp tục tăng.

Ví dụ:

- Producer tạo 500 event/giây.
- Consumer xử lý 400 event/giây.
- Backlog tăng khoảng 100 event/giây trong thời gian tải đó.

Cần scale consumer, giảm producer rate hoặc tăng throughput downstream. Không chỉ tăng concurrency nếu database đã bão hòa.

### 8.4. Dead-letter queue và poison message

Một event có thể thất bại lặp lại do payload lỗi hoặc bug. Retry vô hạn gây tốn chi phí và chiếm capacity.

Thiết kế cần:

- Maximum receive/retry attempts.
- Backoff.
- Dead-letter queue.
- Alert khi DLQ tăng.
- Replay tool có kiểm soát.
- Idempotency và deduplication.
- Quy trình sửa payload hoặc code trước replay.

DLQ không tự giải quyết lỗi; nó giữ message để điều tra và xử lý có chủ đích.

## 9. Retry và idempotency khi concurrency tăng

### 9.1. Retry có thể nhân tải

Nếu downstream chậm, invocation timeout và trigger retry, cùng một tác vụ có thể chạy nhiều lần. Concurrency tăng thêm trong khi dependency vốn đã chậm.

Tránh retry đồng bộ quá nhanh. Dùng:

- Exponential backoff.
- Jitter.
- Maximum attempts.
- Deadline tổng.
- Retry budget.
- Circuit breaker.
- Queue/DLQ cho xử lý bất đồng bộ.

### 9.2. Idempotency

Một event có thể được gửi lại do timeout hoặc acknowledgement thất bại. Handler cần bảo đảm xử lý lặp không tạo side effect trùng.

Ví dụ:

- Dùng idempotency key theo business operation.
- Lưu trạng thái xử lý trong storage bền vững.
- Dùng conditional write/unique constraint.
- Ghi nhận event ID đã xử lý.
- Thiết kế outbox/inbox khi cần phối hợp transaction và event.

Không dựa vào memory trong execution environment để chống duplicate vì environment có thể bị thu hồi hoặc invocation chạy trên environment khác.

### 9.3. Giới hạn concurrency theo dependency

Nếu function gọi database:

~~~text
maximum_database_connections ≈
  maximum_execution_environments × connections_per_environment
~~~

Ví dụ 150 environment, mỗi environment mở pool 4 connection, có thể tạo tối đa khoảng 600 connection từ service đó. Thực tế còn phụ thuộc lazy connection, reuse và runtime concurrency.

Giải pháp:

- Dùng connection pooler hoặc database proxy.
- Giảm pool size mỗi environment.
- Giới hạn function concurrency.
- Giảm thời gian giữ connection.
- Dùng async job cho tác vụ không cần response đồng bộ.
- Theo dõi connection count và query latency.

## 10. Execution limits và quotas cần kiểm tra

### 10.1. Timeout/execution duration

Function thường có giới hạn thời gian thực thi tối đa. Nếu handler vượt timeout:

- Invocation bị kết thúc.
- Request đồng bộ có thể trả lỗi.
- Event async có thể retry.
- Side effect đã thực hiện một phần có thể vẫn tồn tại.
- Client có thể timeout trước hoặc sau function.

Đặt timeout theo deadline của toàn request:

~~~text
client_deadline >
  gateway_timeout >
  function_timeout >
  downstream_timeout_budget
~~~

Đây là thứ tự minh họa; thực tế cần phân bổ ngân sách thời gian sao cho tầng trong kết thúc trước deadline của tầng ngoài và có thời gian trả lỗi/cleanup. Nếu gateway timeout ngắn hơn function timeout, client có thể nhận lỗi trong khi function vẫn tiếp tục chạy hoặc side effect vẫn hoàn tất, tùy nền tảng.

### 10.2. Memory và CPU

Ở nhiều FaaS, cấu hình memory đồng thời ảnh hưởng CPU hoặc tài nguyên compute. Cấp memory thấp có thể làm CPU thấp, khiến duration tăng và concurrency tăng. Cấp memory quá cao có thể tăng chi phí.

Benchmark theo cặp memory/duration/cost:

- Chạy cùng workload.
- Đo p50/p95 duration.
- Đo memory peak.
- Kiểm tra OOM.
- So sánh tổng chi phí.
- Kiểm tra cold initialization.

Không chọn memory chỉ dựa trên mức sử dụng trung bình.

### 10.3. Ephemeral storage

Execution environment thường có vùng storage tạm với quota. Nó có thể dùng cho:

- File tạm.
- Unzip package.
- Model cache.
- Temporary database/export.
- Scratch space.

Không dùng ephemeral storage làm nguồn dữ liệu bền vững. Environment có thể bị thu hồi; file tạm không phải backup. Kiểm tra quota, cleanup và khả năng chạy đồng thời nhiều request/job.

### 10.4. Payload và response size

Các giới hạn có thể áp dụng cho:

- Synchronous request payload.
- Async event payload.
- Queue message.
- Response body.
- Streaming response.
- Header và URL.
- API gateway integration.

Khi payload lớn, cân nhắc lưu file/object ở object storage và truyền reference có kiểm soát thay vì gửi toàn bộ dữ liệu qua invocation. Kiểm tra quyền truy cập, TTL và tính toàn vẹn của object.

### 10.5. Package và image size

Provider có thể đặt quota cho:

- Deployment package.
- Uncompressed package.
- Layer count/size.
- Container image.
- Environment variables.
- Extension count.
- Number of versions/aliases.

Kích thước còn ảnh hưởng cold start. Kiểm tra quota trước deploy và theo dõi tăng trưởng package qua release.

### 10.6. File descriptor, process và connection limits

Runtime có thể giới hạn:

- File descriptor.
- Process/thread.
- Open socket.
- Connection pool.
- Temporary files.
- Runtime extension resources.

Khi concurrency tăng, giới hạn per-environment nhân lên hoặc bị chạm cục bộ. Cần đóng resource đúng cách và tránh tạo client/connection mới cho mỗi request nếu có thể reuse an toàn.

### 10.7. Quota theo vùng và tốc độ scale

Ngoài concurrency, provider có thể giới hạn:

- Invocation/request rate.
- Burst scaling.
- Instance creation rate.
- Network bandwidth.
- Subnet IP.
- API rate cho control plane.
- Provisioned capacity allocation.

Một service có thể có quota concurrency đủ lớn nhưng không scale tới mức đó tức thời. Cần kiểm tra ramp rate, burst behavior và quota theo vùng.

### 10.8. Quota checklist

| Nhóm | Câu hỏi trước release |
|---|---|
| Concurrency | Peak và burst có vượt account/function limit không? |
| Provisioned capacity | Có đủ warm environment cho traffic latency-sensitive không? |
| Duration | Handler có thể hoàn tất trong timeout không? |
| Memory/CPU | Peak memory và CPU có đủ headroom không? |
| Payload | Request/event/response có vượt limit không? |
| Storage | Temp file/model có vượt ephemeral quota không? |
| Package/image | Artifact có vượt size/layer/version limit không? |
| Network | Subnet IP, connection và bandwidth có đủ không? |
| Trigger | Queue, stream hoặc gateway có giới hạn riêng không? |
| Observability | Log/trace volume có tạo cost hoặc quota pressure không? |

Giá trị cụ thể phụ thuộc nhà cung cấp, region, runtime, loại trigger và tài khoản. Cần lấy số liệu từ quota/limit hiện hành của chính environment, không sao chép giá trị từ một cloud khác.

## 11. Scale-out và cold start trong lúc release

### 11.1. Version mới có thể tạo cold start mới

Khi deploy version mới, execution environment cũ có thể không dùng được cho version mới. Traffic chuyển sang version mới có thể tạo environment mới và phát sinh cold start.

Cần đo cold start riêng cho:

- Stable version.
- Candidate version.
- Version có provisioned capacity.
- Version chạy ở từng region.
- Request đầu tiên sau traffic shift.
- Scale-out dưới burst.

### 11.2. Canary có thể làm thay đổi concurrency

Canary chỉ nhận một phần traffic, nhưng số environment candidate không nhất thiết bằng đúng tỷ lệ phần trăm traffic. Nếu request duration candidate dài hơn, concurrency candidate có thể tăng nhanh.

Ví dụ:

- Stable nhận 90 request/giây, duration 200 ms → khoảng 18 concurrency.
- Candidate nhận 10 request/giây, duration 1 giây → khoảng 10 concurrency.

Candidate chỉ nhận 10% request nhưng chiếm hơn một phần ba tổng concurrency trong ví dụ. Theo dõi request share cùng concurrency và duration theo version.

### 11.3. Provisioned capacity phải gắn đúng version/alias

Khi dùng alias để chuyển traffic, xác minh provisioned concurrency được gắn với alias hoặc version đúng theo provider. Nếu alias chuyển sang version chưa có capacity warm, request đầu có thể vẫn cold start.

Promotion gate cần xác nhận:

- Version candidate đã publish.
- Alias trỏ đúng version.
- Provisioned capacity đã đạt trạng thái ready.
- Reserved/account quota còn đủ.
- Candidate vượt capacity dự kiến có hành vi rõ.
- Rollback alias vẫn có capacity phù hợp nếu cần.

### 11.4. Traffic shift và burst

Nếu chuyển 100% traffic tức thời, candidate có thể scale đột ngột và tạo cold start đồng loạt. Progressive rollout có thể giảm burst nhưng cần bảo đảm stable vẫn đủ capacity trong lúc candidate tăng.

Cần đánh giá cả:

- Request rate theo thời gian.
- Concurrency theo version.
- Initialization duration.
- Thời gian scale-out.
- Throttle và error.
- Downstream connection.
- Queue age.

## 12. Serverless deployment strategies

### 12.1. Version và alias

Nhiều nền tảng function hỗ trợ publish version bất biến và alias trỏ tới version. Alias có thể đại diện môi trường hoặc kênh traffic, giúp tách deployment khỏi code artifact.

Ví dụ khái niệm:

~~~text
orders-api:version-41  <- stable
orders-api:version-42  <- candidate

production alias:
  version 41: 90%
  version 42: 10%
~~~

Cú pháp và tính năng weighted alias tùy provider. Nếu nền tảng không hỗ trợ traffic split trực tiếp, có thể dùng API gateway, router hoặc service mesh.

### 12.2. Canary

Quy trình:

1. Publish version mới.
2. Cấu hình candidate alias/route.
3. Cấp provisioned capacity nếu cần.
4. Gửi một tỷ lệ nhỏ traffic.
5. Đo cold start, duration, error, throttles và business metric.
6. Đảm bảo sample size đủ.
7. Tăng tỷ lệ từng bước.
8. Promote hoàn toàn hoặc đưa weight về 0.

Không chỉ nhìn error rate. Cold start tăng có thể làm p99 vượt SLO dù phần lớn request thành công.

### 12.3. Blue-Green

Blue-Green trên serverless có thể dùng hai version/alias hoặc hai service endpoint:

- Blue trỏ version stable.
- Green trỏ version candidate.
- Green được kiểm tra và warm capacity.
- Router chuyển traffic sang Green.
- Blue được giữ trong rollback window.
- Nếu lỗi, chuyển route về Blue.

Nếu cùng account/region, cả hai version có thể chia sẻ concurrency quota. Provisioned capacity của cả hai cũng có thể tiêu thụ quota và chi phí cùng lúc.

### 12.4. Recreate và Rolling Update

Một function version mới thường được publish độc lập, nên Recreate/rolling có thể được biểu diễn ở lớp alias/traffic hoặc qua nhiều instance của serverless container.

Với serverless container service:

- Rolling update thay instance theo batch.
- Recreate có thể thay toàn bộ instance.
- Blue-Green dùng hai revision/service.
- Canary dùng traffic splitting.

Dù mô hình runtime khác VM/Kubernetes, nguyên tắc health, capacity, traffic gate và rollback vẫn cần được giữ.

### 12.5. Rollback

Rollback có thể là:

- Đưa alias về version trước.
- Đưa route weight candidate về 0.
- Khôi phục service revision trước.
- Tắt feature flag.
- Khôi phục config version.

Trước rollback, kiểm tra database schema, event, session và side effect. Chuyển alias về code cũ không hoàn tác dữ liệu mà version mới đã ghi.

## 13. Timeout, deadline và cancellation

### 13.1. Phân bổ timeout

Một request có thể đi qua client, gateway, function và nhiều downstream service. Tổng timeout cần được thiết kế theo deadline end-to-end.

Ví dụ minh họa:

| Thành phần | Budget |
|---|---:|
| Client deadline | 8 giây |
| API gateway | 7 giây |
| Function timeout | 6 giây |
| Database call | 2 giây |
| External API call | 2 giây |
| Cleanup/response margin | 1 giây |

Các budget cần cộng và phối hợp theo luồng thực tế, có thể có phần song song. Không cộng máy móc nếu downstream calls chạy đồng thời. Mục tiêu là function kết thúc đủ sớm để trả response trước deadline tầng ngoài.

### 13.2. Timeout không đảm bảo side effect dừng

Client hoặc gateway timeout không có nghĩa function đã dừng. Có thể xảy ra:

- Client retry trong khi invocation cũ vẫn chạy.
- Function ghi database sau khi client đã nhận timeout.
- External API xử lý xong nhưng response bị mất.
- Event được gửi lại do acknowledgement không thành công.

Dùng idempotency key và state transition để tránh duplicate.

### 13.3. Cancellation và cleanup

Khi runtime/provider hỗ trợ cancellation signal:

- Dừng tác vụ không còn cần thiết.
- Hủy downstream request.
- Đóng transaction hoặc rollback transaction chưa commit.
- Flush log có giới hạn.
- Không bắt đầu side effect mới sau deadline.
- Đặt timeout riêng cho cleanup.

Không dựa vào shutdown hook để lưu dữ liệu quan trọng vì environment có thể bị terminate đột ngột.

## 14. Observability và SLO cho Serverless

### 14.1. Chỉ số kỹ thuật

Theo dõi theo function, version, alias, region và trigger:

- Invocation count.
- Cold start count/rate.
- Initialization duration.
- Handler duration.
- p50/p95/p99 latency.
- Concurrent executions.
- Throttles.
- Errors và timeouts.
- Memory peak.
- Queue age/iterator age.
- Retry count và DLQ depth.
- Downstream connection count.

### 14.2. Chỉ số nghiệp vụ

Ví dụ:

- Tỷ lệ checkout thành công.
- Tỷ lệ thanh toán thành công.
- Tỷ lệ đơn được tạo đúng.
- Tỷ lệ workflow hoàn tất.
- Tỷ lệ event được xử lý trong SLA.
- Số giao dịch duplicate.
- Tỷ lệ request bị từ chối do quota.

Một function có thể có error rate thấp nhưng queue age tăng hoặc business workflow hoàn tất quá chậm.

### 14.3. Phân tích tail latency

Cold start thường ảnh hưởng tail latency nhiều hơn median. Đặt SLO phù hợp:

- Availability/success rate.
- p95 hoặc p99 latency.
- Event processing age.
- Business completion time.
- Throttle rate.

Canary gate cần so sánh candidate và stable trên cùng loại traffic. Nếu candidate có tỷ lệ cold start khác, phân tích riêng warm/cold latency khi telemetry cho phép.

### 14.4. Alert

Alert nên phát hiện:

- Throttle tăng đột ngột.
- Concurrent executions gần quota.
- Cold start p95/p99 tăng.
- Initialization duration tăng theo version.
- Timeout/error tăng.
- Queue age/DLQ tăng.
- Downstream connection gần giới hạn.
- Provisioned capacity không đạt trạng thái ready.
- Cost tăng bất thường theo invocation/duration.

## 15. Cost model và trade-off

### 15.1. Chi phí invocation

Tùy provider, chi phí có thể phụ thuộc:

- Số request/invocation.
- Duration.
- Memory/CPU allocation.
- Provisioned concurrency hoặc minimum instances.
- Network transfer.
- Log/trace.
- Queue/event service.
- Storage và secret retrieval.

Cold start kéo dài duration và có thể tăng chi phí, nhưng mức ảnh hưởng phụ thuộc cách provider tính thời gian billable. Cần kiểm tra billing semantics cụ thể.

### 15.2. Provisioned capacity

Provisioned capacity giảm cold start nhưng có thể tính phí ngay cả khi không có request. Cần cân bằng:

- Latency SLO.
- Traffic forecast.
- Peak schedule.
- Capacity utilization.
- Idle cost.
- Scale-out beyond provisioned amount.

Có thể chỉ giữ provisioned capacity cho alias/route quan trọng hoặc giờ cao điểm, nếu provider và policy hỗ trợ.

### 15.3. Tối ưu concurrency không chỉ để giảm chi phí

Giảm concurrency có thể bảo vệ database nhưng làm queue age và latency tăng. Tăng concurrency có thể giảm backlog nhưng làm database quá tải.

Mục tiêu là tìm điểm vận hành an toàn theo toàn chuỗi dependency, không tối ưu một metric riêng lẻ.

## 16. Ma trận chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hành động điều tra |
|---|---|---|
| p99 cao nhưng p50 ổn | Cold start hoặc downstream tail latency | Tách init duration và handler trace |
| Throttle tăng khi traffic burst | Concurrency quota hoặc scale rate | So quota, concurrent executions và burst |
| Duration tăng, concurrency cũng tăng | Dependency chậm hoặc CPU thấp | Kiểm tra DB/API, memory allocation |
| DB connection tăng đột biến | Scale-out tạo nhiều environment/pool | Giới hạn concurrency, pool và dùng proxy |
| Queue age tăng liên tục | Arrival rate vượt processing rate | Tính throughput và consumer capacity |
| Timeout nhưng nghiệp vụ vẫn ghi thành công | Client deadline trước function completion | Idempotency và reconciliation |
| Candidate cold start nhiều hơn stable | Package/runtime/init/provisioned config khác | So sánh artifact và alias capacity |
| Function lỗi khi tải cao | Memory/CPU, file descriptor hoặc downstream limit | Kiểm tra peak resource và quota |
| Chi phí tăng sau release | Duration, retries, memory hoặc provisioned capacity | So cost per successful operation |
| Warm-up ping không giảm p99 | Environment không được reuse hoặc scale-out | Dùng provisioned/minimum capacity nếu SLO yêu cầu |

## 17. Bài thực hành: cold start, concurrency và quota

### Mục tiêu

Triển khai một function xử lý orders event. Người học đo cold/warm invocation, ước lượng concurrency, mô phỏng throttling, bảo vệ database và thiết kế canary cho version mới.

### Chuẩn bị

- Function runtime hoặc serverless container thử nghiệm.
- Một handler có endpoint/invocation tạo order test.
- Stable version V1 và candidate V2.
- Queue hoặc load generator.
- Database thử nghiệm.
- Dashboard metric theo version.
- Công cụ kiểm tra quota/concurrency của provider.
- Idempotency key và DLQ mẫu.

### Bước 1 — Đo cold start

1. Deploy V1.
2. Ghi package size, runtime và initialization work.
3. Gửi invocation đầu sau khi môi trường không còn warm theo cách kiểm thử được provider hỗ trợ.
4. Ghi initialization duration và handler duration.
5. Gửi một loạt warm invocation.
6. So sánh p50/p95/p99.
7. Lặp lại đủ số lần và ghi rõ điều kiện môi trường.

Không giả định chỉ chờ một khoảng thời gian cố định sẽ buộc provider thu hồi environment. Dùng phương pháp kiểm thử hoặc telemetry được nền tảng hỗ trợ.

### Bước 2 — Ước lượng concurrency

1. Tạo traffic ổn định ở một request rate đã biết.
2. Đo average handler duration.
3. Tính concurrency sơ bộ bằng arrival rate nhân duration.
4. Tăng traffic để tạo peak/burst.
5. So sánh concurrency đo được với ước lượng.
6. Ghi throttles, latency và error.

### Bước 3 — Mô phỏng downstream chậm

1. Làm database/API test chậm hơn.
2. Quan sát duration và concurrency tăng.
3. Đặt concurrency cap an toàn.
4. Theo dõi queue age và throttle.
5. Thêm connection pooling/proxy hoặc giảm pool size.
6. Xác nhận database không vượt connection budget.

### Bước 4 — Mô phỏng quota và retry

1. Đặt concurrency thấp trong môi trường lab.
2. Gửi burst request.
3. Quan sát request bị throttle hoặc queue backlog.
4. Bật retry theo policy có backoff.
5. Kiểm tra duplicate event.
6. Dùng idempotency key để ngăn side effect lặp.
7. Đẩy poison message vào DLQ và thực hành replay sau khi sửa.

### Bước 5 — Canary version mới

1. Publish V2.
2. Xác nhận alias/version và provisioned capacity nếu có.
3. Chuyển một phần traffic sang V2.
4. Theo dõi cold start, duration, concurrency, throttle và business metric.
5. Đợi đủ sample.
6. Promote nếu gate đạt.
7. Đưa weight về V1 nếu hard threshold fail.
8. Kiểm tra schema/event/session compatibility trước rollback.

### Bảng ghi kết quả

| Kịch bản | Request rate | Duration | Concurrency ước lượng | Concurrency đo được | Throttle | p95/p99 |
|---|---:|---:|---:|---:|---:|---|
| Cold start |  |  |  |  |  |  |
| Warm steady |  |  |  |  |  |  |
| Burst |  |  |  |  |  |  |
| Downstream slow |  |  |  |  |  |  |
| Candidate V2 |  |  |  |  |  |  |

### Câu hỏi phân tích

- Vì sao cold start vẫn xảy ra sau khi function đã chạy lâu?
- Những phần nào của initialization làm tăng cold start?
- Vì sao duration tăng làm concurrency tăng dù request rate không đổi?
- Reserved concurrency khác provisioned concurrency ở đâu?
- Nếu provisioned capacity nhỏ hơn peak concurrency, phần request còn lại có thể gặp gì?
- Vì sao tăng concurrency có thể làm database chậm hơn?
- Khi nào nên đưa tác vụ sang queue?
- Retry cần idempotency như thế nào?
- Timeout của gateway và function cần phối hợp ra sao?
- Vì sao alias rollback không hoàn tác database migration?
- Quota nào cần kiểm tra trước một campaign có burst traffic?
- Làm thế nào phân biệt cold start với downstream latency?

### Tiêu chí hoàn thành

- Đo được cold và warm invocation với nhiều lần lặp.
- Phân biệt initialization và handler duration.
- Tính concurrency từ request rate và duration.
- Giải thích reserved và provisioned concurrency.
- Xác định được execution limits và account quotas.
- Mô phỏng throttling và queue backlog.
- Có backpressure, retry, DLQ và idempotency.
- Kiểm soát được database connection khi scale-out.
- Canary có guardrail cold start, duration, throttle và business outcome.
- Có rollback/forward-fix plan cho version mới.

## 18. Checklist trước khi phát hành Serverless

- [ ] Đã đo cold start và warm duration theo runtime/version.
- [ ] Đã đo p95/p99 thay vì chỉ average.
- [ ] Package/image size nằm trong quota và có xu hướng được theo dõi.
- [ ] Initialization không chạy migration hoặc side effect dùng chung.
- [ ] Secret retrieval và connection initialization có timeout/cache policy.
- [ ] Đã xác định traffic peak, burst và concurrency dự kiến.
- [ ] Đã kiểm tra account/region concurrency quota.
- [ ] Reserved concurrency hoặc max instances bảo vệ downstream.
- [ ] Provisioned capacity được cấp đúng version/alias nếu cần.
- [ ] Đã tính connection pool nhân theo số execution environment.
- [ ] Có queue/backpressure cho workload bất đồng bộ.
- [ ] Retry có backoff, jitter, maximum attempts và DLQ.
- [ ] Handler idempotent hoặc có deduplication.
- [ ] Function timeout phù hợp deadline end-to-end.
- [ ] Memory/CPU đủ cho workload và được benchmark.
- [ ] Ephemeral storage không chứa dữ liệu cần tồn tại lâu.
- [ ] Request/response/event payload nằm trong limit.
- [ ] Network, subnet IP, bandwidth và downstream quotas đủ.
- [ ] Có dashboard cold start, duration, concurrency, throttle và queue age.
- [ ] Canary so sánh metric theo version và đủ sample.
- [ ] Rollback alias/route và data compatibility đã được kiểm tra.
- [ ] Chi phí provisioned capacity, retry và log đã được ước lượng.

## 19. Tự đánh giá

Người học hoàn thành bài khi có thể giải thích cold start đến từ đâu, tính concurrency dự kiến, nhận diện quota có thể bị chạm và đưa ra phương án bảo vệ dependency. Người học cần chứng minh bằng metric và lab rằng một thay đổi runtime/package có thể ảnh hưởng initialization, tail latency, concurrency, throttling và cost.

**Sai lầm cần tránh:** coi environment warm sẽ luôn được giữ; gọi ping định kỳ là bảo đảm không cold start; tăng concurrency mà không kiểm tra database; dùng reserved concurrency như provisioned warm capacity; retry vô hạn; lưu state quan trọng trong memory hoặc ephemeral disk; và kết luận release ổn chỉ vì invocation không trả lỗi.

Kết quả cuối cùng là một Serverless service có cold start được đo và kiểm soát, concurrency được giới hạn theo khả năng của dependency, execution limits được kiểm tra trước release và progressive deployment có gate dựa trên latency, throttling cùng kết quả nghiệp vụ. Các con số quota cụ thể phải được xác minh trên provider, region và account thực tế trước khi triển khai.

