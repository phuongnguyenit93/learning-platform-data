# Làm nóng connection pool, cache và thành phần khởi tạo trước khi nhận tải

Một Pod mới có thể đã chạy process và mở cổng HTTP nhưng vẫn chưa sẵn sàng phục vụ traffic production. Connection pool có thể chưa tạo đủ kết nối, cache cục bộ còn lạnh, client tới dependency chưa hoàn tất DNS/TLS handshake, model hoặc metadata chưa được nạp, và các bước khởi tạo quan trọng vẫn đang chạy. Nếu load balancer gửi traffic ngay lúc đó, những request đầu tiên có thể chậm, timeout hoặc lỗi dù phiên bản ứng dụng không có bug.

**Warm-up** là quá trình chuẩn bị tài nguyên và thành phần cần thiết trước khi instance nhận tải thật. Bài học này thuộc chương **Phiên và kết nối** của DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Nội dung tập trung vào làm nóng connection pool, cache và thành phần khởi tạo; xác định thời điểm readiness; kiểm soát tải warm-up; quan sát trạng thái trước khi mở traffic; và phối hợp graceful shutdown khi rollout trên Kubernetes hoặc cloud.

## 1. Vì sao cần warm-up trước khi nhận traffic?

Khi một instance mới khởi động, nhiều chi phí chỉ phát sinh ở lần sử dụng đầu tiên:

- Tạo kết nối tới database, Redis, message broker hoặc API bên ngoài.
- DNS lookup, TCP connect, TLS handshake và xác thực credential.
- Khởi tạo connection pool, ORM metadata, prepared statement hoặc HTTP client.
- Nạp dữ liệu thường dùng vào local cache hoặc distributed cache.
- Tải cấu hình, feature flag, routing table, template, schema hoặc model.
- Khởi tạo thread pool, worker, scheduler và thư viện có chi phí startup cao.
- JIT compilation, class loading hoặc lazy initialization trong runtime.

Nếu instance nhận toàn bộ traffic ngay khi process vừa mở cổng, request đầu tiên phải trả thêm các chi phí này. Khi nhiều Pod cùng khởi động sau một lần deploy hoặc scale-out, chúng có thể đồng loạt kết nối database và cache, tạo connection storm hoặc cache stampede.

Warm-up giúp:

1. Phát hiện sớm lỗi cấu hình, credential, network và dependency.
2. Tạo trước một lượng connection phù hợp để giảm độ trễ request đầu.
3. Nạp dữ liệu quan trọng để giảm cache miss khi mở traffic.
4. Hoàn tất các bước khởi tạo cần thiết trước khi nhận request.
5. Giảm biến động latency trong giai đoạn rollout hoặc autoscaling.
6. Cung cấp bằng chứng để readiness quyết định instance đã đủ điều kiện phục vụ hay chưa.

Warm-up không bảo đảm mọi request đều nhanh. Cache có thể hết hạn, connection có thể bị đóng, dependency có thể suy giảm và dữ liệu mới vẫn cần được tải. Mục tiêu là chuẩn bị các thành phần quan trọng trong giới hạn hợp lý, đồng thời bảo đảm ứng dụng có fallback khi tài nguyên chưa được làm nóng hoặc bị mất sau đó.

## 2. Phân biệt startup, readiness và liveness

Kubernetes có ba loại probe thường được dùng để điều khiển vòng đời Pod. Chúng trả lời ba câu hỏi khác nhau:

| Probe | Câu hỏi | Ý nghĩa khi thất bại |
| --- | --- | --- |
| Startup probe | Ứng dụng đã hoàn tất giai đoạn khởi động ban đầu chưa? | Kubelet tiếp tục chờ trong giới hạn cấu hình; khi vượt giới hạn, container bị restart |
| Readiness probe | Instance có thể nhận request production ngay lúc này không? | Pod bị đánh dấu NotReady và thường bị loại khỏi endpoint Service |
| Liveness probe | Process có còn sống và có thể tiếp tục hoạt động không? | Container bị restart khi probe thất bại đủ số lần |

Readiness là nơi phù hợp để thể hiện trạng thái warm-up bắt buộc. Process có thể đã khởi động nhưng vẫn trả NotReady trong khi tạo pool, nạp cache quan trọng hoặc tải cấu hình cần thiết. Khi các điều kiện bắt buộc đạt, ứng dụng chuyển readiness sang Ready.

Không dùng liveness để kiểm tra mọi dependency. Nếu database tạm thời mất kết nối, liveness probe phụ thuộc database có thể restart đồng loạt tất cả Pod, khiến hệ thống càng khó phục hồi. Liveness nên tập trung vào tình trạng process bị treo hoặc không thể tự phục hồi; readiness thể hiện khả năng phục vụ traffic; startup probe bảo vệ ứng dụng có thời gian khởi động dài.

### Trạng thái readiness nên được thiết kế rõ

| Trạng thái | Ví dụ | Có nhận traffic production? |
| --- | --- | --- |
| Starting | Process đang khởi động, đọc config và khởi tạo runtime | Không |
| Initializing | Đang tạo pool, tải metadata hoặc kết nối dependency bắt buộc | Không |
| Warming | Đang nạp cache hoặc chạy warm-up workload | Tùy chính sách; chỉ mở khi các phần bắt buộc đã đạt |
| Ready | Các điều kiện bắt buộc đã hoàn tất, request có thể được phục vụ | Có |
| Degraded | Một dependency tùy chọn không sẵn sàng nhưng fallback vẫn hoạt động | Có thể có, theo policy |
| Draining | Không nhận request mới, đang hoàn tất request/connection hiện tại | Không nhận request mới |
| Failed | Không thể phục vụ an toàn hoặc khởi tạo thất bại | Không |

Không nên giữ Pod NotReady vô thời hạn chỉ vì một cache không quan trọng chưa được nạp. Phân loại thành phần thành bắt buộc và tùy chọn, định nghĩa timeout và fallback cho từng loại.

## 3. Lập thứ tự khởi tạo trước khi warm-up

Warm-up cần có thứ tự phụ thuộc rõ ràng. Ví dụ, không thể chạy truy vấn làm nóng cache trước khi lấy được cấu hình database và tạo kết nối hợp lệ.

Một trình tự tham khảo:

1. Đọc và xác thực cấu hình, secret, certificate và feature flag cần thiết.
2. Khởi tạo runtime, thread pool, HTTP client và serializer.
3. Phân giải DNS và xác thực kết nối tới dependency bắt buộc.
4. Tạo connection pool và kiểm tra kết nối bằng thao tác nhẹ, an toàn.
5. Khởi tạo ORM metadata, prepared statement hoặc client state cần thiết.
6. Nạp các dữ liệu/cấu hình quan trọng vào cache.
7. Chạy smoke check nội bộ không tạo side effect.
8. Đánh dấu readiness khi toàn bộ điều kiện bắt buộc đạt.
9. Tiếp tục warm-up tùy chọn ở background nếu ứng dụng có thể phục vụ an toàn khi cache chưa đầy.

~~~text
Container starts
      |
      v
Load and validate config/secrets
      |
      v
Initialize runtime and clients
      |
      v
Connect dependencies / create pools
      |
      v
Warm critical cache and metadata
      |
      v
Run safe readiness checks
      |
      v
Readiness = Ready
      |
      v
Receive production traffic
~~~

Migration database thường nên được quản lý như một bước release riêng hoặc Job có kiểm soát, không chạy đồng thời tùy tiện trong quá trình khởi động của mọi replica. Nếu ứng dụng cần schema mới, phải xác minh migration đã hoàn tất và tương thích trước khi cho Pod mới Ready.

## 4. Làm nóng connection pool

Connection pool tái sử dụng các kết nối tới database hoặc dependency để tránh tạo kết nối mới cho từng request. Pool có thể giữ số connection tối thiểu, mở thêm khi tải tăng và đóng connection nhàn rỗi theo cấu hình.

Khi Pod mới bắt đầu, pool có thể chưa có connection. Request đầu tiên sẽ phải chờ tạo kết nối, xác thực, TLS handshake và đôi khi khởi tạo session. Nếu nhiều request cùng tới, chúng có thể cùng chờ hoặc làm pool mở nhiều connection gần như đồng thời.

Warm-up pool thường gồm:

- Tạo trước một số connection nhàn rỗi theo mức tải khởi đầu dự kiến.
- Xác minh kết nối bằng thao tác nhẹ như kiểm tra session hoặc query read-only đơn giản.
- Xác nhận pool có thể cấp và thu hồi connection.
- Khởi tạo metadata hoặc prepared statement quan trọng nếu ứng dụng cần.
- Đo thời gian acquire connection và số connection idle/active.

### Không nhất thiết mở toàn bộ maximum pool ngay khi startup

Mở tối đa mọi connection trên tất cả Pod cùng lúc có thể tạo connection storm. Nếu mỗi Pod có maximum pool 40 và rollout tạo thêm 20 Pod, số kết nối tiềm năng có thể tăng thêm 800, chưa tính các service khác.

Ước lượng tổng connection tối đa:

$$
C_{total} \approx N_{pods} \times C_{pool,max} + C_{other}
$$

Trong đó:

- N_pods: số Pod có thể hoạt động đồng thời, tính cả maxSurge và replica khi rollout.
- C_pool,max: giới hạn connection trên mỗi Pod.
- C_other: kết nối từ worker, migration job, admin, monitoring và các service khác.

Giới hạn này cần thấp hơn capacity thực tế của database với headroom cho failover và hoạt động vận hành. Hãy tính cả số replica khi autoscaler scale lên, không chỉ số replica bình thường.

### Cấu hình pool theo mục tiêu

| Tham số | Ý nghĩa | Điều cần cân nhắc |
| --- | --- | --- |
| Minimum idle | Số connection nhàn rỗi tối thiểu pool cố gắng duy trì | Tăng quá cao làm tốn connection dù ít request |
| Maximum pool size | Số connection tối đa mỗi instance | Tổng của mọi Pod không vượt capacity database |
| Connection timeout | Thời gian request chờ lấy connection | Timeout quá dài làm request bị treo; quá ngắn gây lỗi khi burst ngắn |
| Idle timeout | Thời gian đóng connection nhàn rỗi | Phải phù hợp với timeout của database/proxy |
| Max lifetime | Tuổi tối đa của connection | Giúp luân phiên connection trước khi bị hạ tầng đóng |
| Validation/keepalive | Kiểm tra connection còn dùng được | Tránh dùng connection stale nhưng không tạo query quá thường xuyên |
| Acquisition metric | Thời gian chờ và số lần lấy connection | Phát hiện pool exhaustion và contention |

Giá trị cụ thể phụ thuộc driver, pool library, database proxy và workload. Không sao chép một cấu hình pool giữa mọi dịch vụ mà không đo connection usage và latency.

### Warm-up query phải an toàn

Query làm nóng nên:

- Read-only, có giới hạn thời gian và dữ liệu nhỏ.
- Không giữ lock dài hoặc scan toàn bộ bảng production.
- Không tạo giao dịch, đơn hàng, payment hoặc event.
- Chỉ khởi tạo những query path thực sự quan trọng.
- Có giới hạn concurrency để nhiều Pod không đồng loạt làm nóng cùng một tài nguyên.

Một lệnh kiểm tra kết nối nhẹ như SELECT 1 xác nhận một số khía cạnh của kết nối, nhưng không chứng minh mọi query nghiệp vụ, quyền truy cập bảng, index hay prepared statement đều sẵn sàng. Chỉ chạy các smoke query đại diện khi cần và đã kiểm soát tải.

## 5. Làm nóng HTTP client và kết nối tới dependency

Ngoài database, ứng dụng thường gọi Redis, broker, service nội bộ, payment provider hoặc API đối tác. HTTP client có thể cần khởi tạo connection pool, DNS, TLS session, proxy config và authentication token.

Các bước nên xem xét:

- Khởi tạo HTTP client dùng chung thay vì tạo mới cho mỗi request.
- Thiết lập giới hạn connection tổng và connection theo host.
- Kiểm tra DNS và TLS tới dependency quan trọng.
- Làm mới token hoặc lấy credential theo cơ chế an toàn.
- Gửi một health/smoke request read-only nếu dependency hỗ trợ.
- Đặt timeout, retry và circuit breaker hợp lý.
- Theo dõi connection reuse, handshake, request latency và lỗi xác thực.

Không gọi API tạo dữ liệu thật chỉ để warm-up. Ví dụ, không gửi request tạo payment, shipment hoặc email để kiểm tra kết nối. Dùng endpoint health/read-only hoặc sandbox được thiết kế cho kiểm thử.

Nếu dependency tùy chọn bị lỗi, ứng dụng có thể vẫn Ready nếu có fallback phù hợp. Ví dụ, service tìm kiếm có thể phục vụ kết quả cơ bản khi recommendation service tạm thời không khả dụng. Nhưng nếu database chính là điều kiện bắt buộc để xử lý request, readiness phải phản ánh việc không thể phục vụ an toàn.

## 6. Làm nóng cache

Cache giữ dữ liệu thường dùng để giảm độ trễ và tải lên nguồn dữ liệu. Khi một instance mới khởi động, local cache thường trống. Nếu cache dùng chung như Redis, dữ liệu có thể đã tồn tại, nhưng kết nối/client pool của Pod mới vẫn cần khởi tạo; nếu cache được partition theo instance hoặc version, dữ liệu cũng có thể cần nạp lại.

Cache warm-up có thể gồm:

- Nạp các key có tần suất truy cập cao.
- Nạp metadata, danh mục, cấu hình hoặc bảng tra cứu nhỏ.
- Tải dữ liệu cần cho các endpoint quan trọng.
- Chuẩn bị cache serialization/deserialization hoặc compiled template.
- Đọc trước một số bản ghi theo danh sách được chọn.

### Chọn dữ liệu cần warm

Không nên quét toàn bộ database để làm nóng cache nếu phần lớn dữ liệu ít được dùng. Chọn dữ liệu theo:

1. Tần suất truy cập và mức độ quan trọng.
2. Chi phí cache miss và thời gian truy vấn nguồn.
3. Kích thước dữ liệu và memory budget.
4. Tốc độ thay đổi/TTL và yêu cầu freshness.
5. Phạm vi tenant/region/locale cần phục vụ.
6. Khả năng nạp lại mà không ảnh hưởng nguồn dữ liệu.

Ví dụ, một checkout service có thể warm cấu hình thuế theo region, danh mục phương thức vận chuyển và metadata của payment method. Không nhất thiết warm toàn bộ lịch sử đơn hàng của mọi khách hàng.

### Local cache và shared cache

| Loại cache | Ví dụ | Cách warm | Điểm cần lưu ý |
| --- | --- | --- | --- |
| Local/in-process | Caffeine, in-memory map, application cache | Mỗi Pod tự nạp key cần thiết | Pod mới có cache lạnh; scale-out làm tăng số lần đọc nguồn |
| Distributed/shared | Redis, Memcached hoặc managed cache | Nạp dữ liệu vào cache dùng chung hoặc xác minh key đã tồn tại | Cần kiểm soát cache key/version, TTL và tải ghi |
| CDN/edge cache | Static asset, response cache | Preload URL hoặc để edge tự cache theo traffic | Purge/invalidation và cache key cần đúng theo version |
| Runtime cache | JIT, class metadata, template/regex | Chạy code path đại diện hoặc compile trước | Warm-up không thay thế load test và có thể khác khi runtime thay đổi |

Một cache Redis dùng chung có thể đã nóng, nhưng local cache trong Pod mới vẫn lạnh. Cần biết request path đọc cache nào và warm ở đúng lớp.

## 7. Tránh cache stampede khi nhiều instance khởi động

Cache stampede xảy ra khi nhiều request cùng lúc phát hiện key chưa có hoặc hết hạn rồi đồng loạt tải dữ liệu từ nguồn. Một đợt rollout hoặc scale-out có thể tạo tình huống tương tự: nhiều Pod mới cùng warm một tập key, làm database hoặc API nguồn quá tải.

Biện pháp giảm rủi ro:

- Giới hạn số worker warm-up trên mỗi Pod và trên toàn cluster.
- Chia key thành batch, thêm jitter vào thời điểm warm.
- Dùng single-flight/request coalescing để một key chỉ có một lần tải đồng thời trong phạm vi phù hợp.
- Dùng distributed lock khi thực sự cần phối hợp giữa nhiều instance; đặt lease và xử lý lock owner chết.
- Dùng stale-while-revalidate cho dữ liệu có thể phục vụ bản cũ trong thời gian ngắn.
- Đặt TTL có jitter để tránh nhiều key hết hạn cùng lúc.
- Giới hạn concurrency và rate khi đọc từ database/API nguồn.
- Theo dõi cache miss, load rate, source query và thời gian warm.

Không dùng distributed lock như giải pháp mặc định cho mọi cache miss. Lock sai có thể tạo điểm nghẽn hoặc khiến key bị khóa lâu. Với nhiều ứng dụng, single-flight trong mỗi process cộng với rate limit nguồn đã đủ; trường hợp cần phối hợp toàn cluster mới cân nhắc cơ chế phân tán.

## 8. Dữ liệu cache phải đúng version và freshness

Cache warm-up có thể nạp dữ liệu cũ, dữ liệu sai tenant hoặc dữ liệu không tương thích với release mới. Vì vậy cần quản lý key, schema và invalidation rõ ràng.

Các nguyên tắc:

- Bao gồm namespace/version phù hợp trong cache key khi format hoặc semantics thay đổi.
- Không dùng chung key giữa tenant nếu dữ liệu cần cách ly.
- Giữ TTL và invalidation phù hợp với mức độ thay đổi dữ liệu.
- Không warm dữ liệu nhạy cảm vào cache không được bảo vệ.
- Đảm bảo release cũ và mới không ghi đè cache của nhau bằng format khác.
- Xác định fallback khi cache miss, cache unavailable hoặc warm-up thất bại.
- Tránh coi cache là nguồn dữ liệu chính nếu dữ liệu gốc nằm ở database.

Ví dụ key có version:

~~~text
checkout:v3:shipping-rules:region-01
checkout:v3:payment-methods:tenant-42
~~~

Khi thay đổi cấu trúc dữ liệu cache, có thể nạp key namespace mới rồi chuyển dần reader. Không xóa key cũ trước khi phiên bản cũ ngừng sử dụng nếu chúng vẫn cần để phục vụ rollback.

### Warm cache có thể làm tăng dữ liệu cũ

Nếu warm-up đọc từ replica bất đồng bộ, dữ liệu có thể bị lag. Nếu dữ liệu cần nhất quán ngay sau ghi, hãy đọc từ nguồn có consistency phù hợp hoặc không đưa dữ liệu đó vào cache trước khi đủ điều kiện. Với dữ liệu cấu hình, cần ghi nhận version hoặc timestamp để biết cache đã nạp bản nào.

## 9. Warm-up các thành phần khởi tạo khác

Ngoài pool và cache, nhiều thành phần có chi phí khởi tạo đáng kể. Cần xác định thành phần nào ảnh hưởng trực tiếp tới request và thành phần nào có thể nạp sau.

| Thành phần | Ví dụ warm-up | Điều kiện readiness gợi ý |
| --- | --- | --- |
| Runtime/JIT | Chạy một số code path đại diện, nạp class/module | Runtime không còn lỗi khởi tạo quan trọng; không nhất thiết chờ mọi JIT optimization |
| ORM/metadata | Nạp entity mapping, kiểm tra schema compatibility | Metadata hợp lệ và query quan trọng có thể chạy |
| Template/serialization | Compile template, chuẩn bị serializer | Format bắt buộc đã sẵn sàng |
| TLS/certificate | Nạp trust store, tạo client và kiểm tra handshake | Credential hợp lệ, dependency thiết yếu có thể kết nối |
| DNS/service discovery | Resolve hostname, lấy endpoint | Có endpoint cần thiết; xử lý lại khi DNS thay đổi |
| Feature flag/config | Tải snapshot cấu hình và kiểm tra schema | Có config hợp lệ hoặc fallback đã định nghĩa |
| Model/ML artifact | Tải model, kiểm tra checksum, allocate memory | Model bắt buộc đã sẵn sàng và có thể inference smoke test |
| Scheduler/worker | Đăng ký handler, kiểm tra queue subscription | Worker sẵn sàng nhưng chưa chạy job trùng ngoài ý muốn |
| Search/index client | Khởi tạo client và kiểm tra index/version | Dependency và index cần thiết có thể truy cập |

Không chạy toàn bộ warm-up trong constructor nếu điều đó làm process khó khởi động, khó timeout hoặc không thể kiểm soát concurrency. Tổ chức initialization thành các bước có trạng thái, timeout và metric riêng.

## 10. Readiness chỉ chuyển Ready khi nào?

Readiness nên phản ánh khả năng phục vụ request theo hợp đồng của service. Cần phân loại:

- **Critical initialization:** nếu chưa xong, request không thể được xử lý đúng; Pod phải NotReady.
- **Optional warm-up:** có thể tiếp tục sau khi nhận traffic; request vẫn hoạt động với cache miss hoặc fallback an toàn.
- **Background optimization:** cải thiện hiệu năng nhưng không phải điều kiện phục vụ.

Ví dụ:

| Thành phần | Phân loại | Chính sách |
| --- | --- | --- |
| Config và secret bắt buộc | Critical | Không Ready nếu thiếu hoặc không hợp lệ |
| Connection tới database chính | Critical với API cần DB | Không Ready nếu không thể phục vụ nghiệp vụ |
| Minimum pool connections | Critical hoặc một phần critical | Chờ pool đạt mức tối thiểu; không cần mở maximum pool |
| Cache cấu hình thuế | Critical nếu không có fallback đúng | Chỉ Ready khi cache/config hợp lệ hoặc fallback được xác minh |
| Cache recommendation | Optional nếu có thể bỏ qua | Ready với fallback; warm tiếp ở background |
| Cache lịch sử người dùng | Optional/on-demand | Không quét trước toàn bộ dữ liệu |
| JIT cho endpoint hiếm | Optimization | Không giữ Pod NotReady vô hạn |
| Telemetry exporter tùy chọn | Thường optional | Không để lỗi exporter làm ngừng nghiệp vụ, trừ yêu cầu cụ thể |

Đặt timeout cho từng bước và cho tổng warm-up. Nếu một bước critical thất bại, ứng dụng cần báo lý do rõ ràng, giữ NotReady và cho phép retry có backoff hoặc để orchestrator restart theo chính sách. Nếu bước optional thất bại, ghi metric/log và tiếp tục với fallback đã định nghĩa.

## 11. Ví dụ probe và lifecycle trong Kubernetes

Manifest dưới đây minh họa một Deployment có startup, readiness và liveness probe riêng. Ứng dụng tự quản lý trạng thái warm-up và trả kết quả tương ứng ở các endpoint.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 3
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/checkout-api:v3
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              httpGet:
                path: /drain
                port: http
~~~

Ý nghĩa của ví dụ:

- /startupz trả thành công khi giai đoạn khởi động nền tảng đã qua mức cần thiết để tiếp tục kiểm tra.
- /readyz chỉ trả thành công khi các thành phần critical đã warm và instance có thể nhận traffic.
- /livez kiểm tra process còn hoạt động; không nên phụ thuộc vào mọi dịch vụ bên ngoài.
- /drain yêu cầu ứng dụng ngừng nhận request mới và xử lý các request đang chạy theo chính sách shutdown.
- minReadySeconds giúp Deployment chờ Pod duy trì trạng thái Ready trong một khoảng trước khi coi tiến trình rollout ổn định.

Các endpoint trên là hợp đồng do ứng dụng triển khai, không phải endpoint Kubernetes tự tạo. startupProbe cho phép ứng dụng có thời gian khởi động dài hơn mà không bị liveness/readiness kiểm tra quá sớm. terminationGracePeriodSeconds cần đủ cho drain và đóng kết nối; preStop phải hoàn tất trong grace period. Cấu hình thật cần điều chỉnh theo thời gian warm-up, timeout, số lần retry và loại workload.

Không đưa một query nặng vào readiness probe vì kubelet gọi probe lặp lại. Readiness endpoint nên đọc trạng thái nội bộ đã được cập nhật bởi warm-up coordinator, không thực hiện lại toàn bộ warm-up ở mỗi lần probe.

## 12. Mẫu logic warm-up trong ứng dụng

Một warm-up coordinator có thể theo dõi các bước bắt buộc, timeout và kết quả. Pseudocode:

~~~text
state = STARTING

initialize_config_and_secrets()
initialize_runtime_clients()

state = INITIALIZING
pool = create_connection_pool()
pool.open_minimum_idle_connections()
pool.validate_connections()

initialize_required_metadata()

state = WARMING
warm_critical_cache_with_rate_limit()
run_read_only_smoke_checks()

if all_critical_steps_succeeded:
    state = READY
else:
    state = FAILED_OR_RETRYING

background_warm_optional_cache()
~~~

Readiness handler chỉ đọc state:

~~~text
GET /readyz
  if state == READY and required_dependencies_available:
      return 200
  else:
      return 503 with reason
~~~

Trong triển khai thực tế, cần tránh race condition khi nhiều goroutine/thread cập nhật trạng thái; dùng synchronization phù hợp. Lý do readiness thất bại nên có mã phân loại, nhưng không trả secret, connection string hoặc dữ liệu nhạy cảm cho caller.

### Timeout và retry

Mỗi bước warm-up nên có:

- Timeout riêng và deadline tổng.
- Số lần retry hoặc chính sách retry có giới hạn.
- Exponential backoff và jitter cho dependency tạm thời.
- Metric số lần thử, thời gian và kết quả.
- Hành vi khi hết deadline: fail startup, giữ NotReady hay chuyển sang degraded theo policy.

Không retry vô hạn với credential sai hoặc schema không tương thích. Những lỗi cấu hình cố định nên được phát hiện sớm và hiển thị rõ để release bị dừng.

## 13. Giới hạn concurrency và tốc độ warm-up

Khi rollout nhiều Pod, warm-up có thể tạo tải lớn lên database, Redis hoặc API phụ thuộc. Cần giới hạn cả concurrency trong mỗi Pod và tổng số Pod đang warm.

Các biện pháp:

- Dùng maxSurge để giới hạn số Pod mới xuất hiện cùng lúc trong Rolling Update.
- Giới hạn số connection được mở đồng thời khi pool warm.
- Chia cache keys thành batch nhỏ và đặt rate limit.
- Thêm jitter để tránh các Pod chạy warm-up cùng thời điểm.
- Dùng semaphore hoặc worker pool giới hạn số tác vụ warm-up.
- Đặt quota hoặc rate limit ở dependency nếu cần bảo vệ hệ thống.
- Theo dõi DB connections, cache ops, CPU, I/O và warm-up duration.
- Không scale consumer/worker warm-up vượt capacity của nguồn dữ liệu.

### Tính connection budget khi rollout

Giả sử một Deployment có 12 replica, maximum pool 20 connection mỗi Pod, maxSurge bằng 2. Trong thời gian rollout có thể có 14 Pod của workload này cùng tồn tại. Connection budget tiềm năng của riêng service là:

$$
14 \times 20 = 280\ \text{connections}
$$

Nếu pool chỉ mở minimum idle 5 khi startup, số connection ban đầu có thể thấp hơn, nhưng request burst vẫn có thể làm pool tăng dần tới maximum. Cần cộng thêm connection từ các service khác, migration, monitoring và admin trước khi quyết định pool size.

### Warm-up không nên cạnh tranh với traffic production

Nếu warm-up query chạy đồng thời với request thật và chiếm hết connection, nó có thể làm chính service bị chậm trước khi hoàn tất warm-up. Dùng pool/priority riêng hoặc giới hạn tài nguyên warm-up khi phù hợp. Với workload nặng, có thể chuẩn bị dữ liệu ở một job riêng hoặc dùng snapshot/precomputed data trước khi mở Pod mới.

## 14. Warm-up trong Rolling Update, Blue-Green và Canary

Warm-up là một phần của release readiness, không phải một deployment strategy riêng. Cách phối hợp phụ thuộc cách phiên bản mới nhận traffic.

| Chiến lược | Cách warm-up | Điểm cần kiểm soát |
| --- | --- | --- |
| Recreate | Khởi tạo pool/cache cho phiên bản mới trước khi mở endpoint phục vụ | Có thể có downtime trong lúc phiên bản cũ đã dừng; warm-up phải nhanh và có giới hạn |
| Rolling Update | Pod mới warm trước khi Ready; chỉ sau đó mới thay endpoint cũ | maxSurge, maxUnavailable, connection budget và schema tương thích |
| Blue-Green | Warm toàn bộ Green trong khi Blue tiếp tục phục vụ; chỉ cutover khi Green đạt gate | Green có thể tạo tải database/cache đáng kể dù chưa nhận user traffic |
| Canary | Warm candidate trước khi gửi phần traffic nhỏ đầu tiên | Không để request đầu tiên của Canary trở thành warm-up không kiểm soát; so sánh metric sau warm-up với stable |

### Rolling Update

Với Rolling Update, readiness probe là hàng rào quan trọng. Pod mới chỉ được đưa vào endpoint Service sau khi warm-up critical hoàn tất. Nếu Pod Ready quá sớm, request đầu có thể gây cache miss hoặc tạo pool đồng loạt. Nếu warm-up quá lâu, rollout kéo dài và Pod cũ phải tiếp tục gánh tải; cần tính capacity và rollout deadline.

### Blue-Green

Green có thể được warm bằng synthetic request hoặc danh sách key đại diện trước khi cutover. Nếu Green dùng chung Redis/database với Blue, warm-up vẫn tiêu thụ tài nguyên và có thể thay đổi cache state dùng chung. Cần tách cache namespace hoặc xác nhận format tương thích.

### Canary

Warm candidate trước khi tăng traffic giúp metric Canary phản ánh hành vi steady-state tốt hơn. Tuy nhiên, không được bỏ qua cold-start behavior hoàn toàn: scale-out production sẽ tiếp tục tạo Pod lạnh. Nên đo riêng warm-up duration và latency trong giai đoạn đầu của mỗi Pod, đồng thời giữ readiness gating.

## 15. Warm-up khi autoscaling và scale-to-zero

Autoscaling thường tạo Pod mới khi tải tăng. Nếu mỗi Pod mất 30 giây để khởi tạo pool/cache, hệ thống có thể thiếu capacity trong khoảng đó dù HPA/KEDA đã tăng replica.

Các cách giảm tác động:

- Giữ minimum replica phù hợp với mức tải nền nếu cold start quá dài.
- Đặt readiness để Pod mới chưa nhận traffic trước khi warm-up xong.
- Dùng pre-scaling dựa trên lịch hoặc tín hiệu sớm nếu workload có chu kỳ.
- Tối ưu initialization và giảm dữ liệu cần warm.
- Dùng shared cache hoặc snapshot/precomputed data khi phù hợp.
- Đặt scale-up rate và max replicas theo capacity dependency.
- Đo thời gian từ lúc tạo Pod tới lúc Ready và tới lúc đạt steady-state latency.

Với scale-to-zero, cold start là một phần của thiết kế. Cần quyết định người dùng có chấp nhận latency khởi động hay không; nếu không, duy trì một số replica tối thiểu hoặc dùng cơ chế activation/prewarming. Readiness chỉ ngăn traffic tới Pod chưa sẵn sàng, không làm cold start biến mất.

## 16. Graceful shutdown và connection draining

Warm-up chuẩn bị instance mới; shutdown đúng cách bảo vệ instance cũ khi rollout hoặc scale-down. Khi Pod bị terminate, cần ngừng nhận request mới, hoàn tất request đang chạy và đóng pool/client có trật tự.

Trình tự thường dùng:

1. Nhận tín hiệu drain/termination.
2. Chuyển readiness sang NotReady để endpoint controller/load balancer ngừng gửi request mới.
3. Dừng nhận công việc mới từ queue hoặc scheduler.
4. Chờ request/transaction đang xử lý hoàn tất trong giới hạn.
5. Ack hoặc requeue message theo semantics an toàn; không ack trước khi công việc thực sự hoàn tất.
6. Đóng connection pool, HTTP client và worker.
7. Kết thúc process trước khi hết termination grace period.

Readiness removal và load balancer propagation có thể không tức thời. Cần xử lý request đến muộn, keep-alive connection, HTTP/2 stream và kết nối dài. Với worker, graceful shutdown cần phối hợp visibility timeout, lease, heartbeat và idempotency để tránh xử lý trùng.

Không đóng pool ngay khi nhận SIGTERM nếu còn request/transaction đang dùng connection. Ngược lại, không chờ vô hạn vì Pod có thể bị SIGKILL khi hết grace period.

## 17. Quan sát trạng thái warm-up

Warm-up cần metric riêng để biết Pod chậm do bước nào và có đang gây áp lực lên dependency không.

| Nhóm | Metric/log gợi ý | Câu hỏi |
| --- | --- | --- |
| Startup | Thời gian process start tới startup complete | Runtime có khởi động ổn định không? |
| Readiness | Thời gian từ container start tới Ready; số lần readiness fail | Warm-up có chặn traffic đúng lúc không? |
| Connection pool | Active, idle, pending acquire, acquire latency, connection creation/error | Pool đã đủ connection và có bị exhaustion không? |
| Database | Connection count, query latency, lock wait, CPU/IO | Warm-up có làm database quá tải không? |
| Cache | Warm key count, hit/miss, warm duration, source load rate | Cache quan trọng đã được nạp chưa? |
| Dependency client | DNS/TLS/connect error, connection reuse, request latency | Client đã sẵn sàng và có credential đúng không? |
| Initialization | Step duration, retry count, failure reason | Bước nào kéo dài hoặc thất bại? |
| Traffic | Request count/latency/error theo Pod age hoặc release | Request đầu tiên sau Ready có bị chậm không? |
| Shutdown | Drain duration, in-flight request, active connection lúc terminate | Pod cũ có đóng sạch không? |

Gắn release ID, Pod identity và warm-up phase vào telemetry. Tránh dùng user ID, cache key hoặc message ID làm metric label vì cardinality có thể tăng không giới hạn. Dùng trace/log có kiểm soát để điều tra từng trường hợp.

### Dashboard nên có

- Số Pod theo Starting, Warming, Ready, Degraded và Draining.
- Phân bố thời gian startup-to-ready theo release.
- Connection pool active/idle/pending và acquire p95/p99.
- Cache warm progress, hit ratio và source read rate.
- Latency/error rate của Pod mới so với Pod đã warm.
- Database connection count và tải trong rollout.
- Số lần warm-up thất bại hoặc vượt timeout.
- Thời gian drain và số request còn in-flight khi Pod terminate.

Không chỉ nhìn trạng thái Ready. Một Pod có thể Ready nhưng cache hit ratio thấp hoặc connection acquire latency cao; cần theo dõi steady-state và cold-start behavior.

## 18. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Pod Ready rất nhanh nhưng request đầu chậm | Readiness chỉ kiểm tra process/port | Đưa điều kiện critical warm-up vào readiness state |
| Pod NotReady quá lâu | Warm-up quét dữ liệu quá lớn hoặc dependency tùy chọn bị lỗi | Chia critical/optional, giới hạn batch và đặt timeout |
| Database connection tăng đột biến sau deploy | Mọi Pod mở maximum pool đồng thời | Giới hạn maxSurge, minimum idle, connection creation concurrency và tổng budget |
| Cache miss tăng mạnh khi rollout | Local cache của Pod mới lạnh | Warm key quan trọng, giới hạn rate và giữ fallback |
| Database quá tải trong warm-up | Warm query scan lớn hoặc nhiều Pod nạp cùng dữ liệu | Giảm batch/concurrency, stagger warm-up hoặc dùng precomputed snapshot |
| Readiness flapping | Probe thực hiện query phụ thuộc không ổn định hoặc timeout quá ngắn | Readiness đọc trạng thái nội bộ, dùng timeout/hysteresis phù hợp |
| Liveness restart hàng loạt | Liveness phụ thuộc database/API bên ngoài | Tách liveness khỏi dependency health |
| Cache mới ghi đè format cũ | Hai release dùng chung key không version | Namespace key theo schema/release và giữ compatibility window |
| Pod bị terminate khi còn request | Grace period ngắn hoặc drain không đúng | Readiness false, dừng nhận mới, chờ in-flight và đóng pool có deadline |
| Warm-up thành công nhưng lỗi khi nhận tải lớn | Chỉ warm một request nhỏ, không test concurrency/capacity | Load test và tăng traffic theo chặng |

## 19. Thực hành: warm-up Checkout API trước khi mở traffic

**Bối cảnh:** checkout-api v2 được triển khai bằng Rolling Update trên Kubernetes. Service dùng PostgreSQL, Redis và một pricing service nội bộ. Pod mới cần khởi tạo connection pool, nạp cache quy tắc vận chuyển và xác minh pricing client trước khi nhận request.

### Phần A — Xác định điều kiện sẵn sàng

1. Liệt kê dependency critical và optional.
2. Xác định pool minimum idle, maximum size và tổng connection budget khi tính cả maxSurge.
3. Chọn cache key cần warm, TTL, version namespace và nguồn dữ liệu.
4. Đặt timeout cho từng bước và tổng warm-up.
5. Định nghĩa endpoint startup, readiness, liveness và drain.

### Phần B — Triển khai warm-up

1. Khi process start, đọc config/secret và khởi tạo client dùng chung.
2. Tạo minimum idle database connections và kiểm tra bằng thao tác read-only.
3. Khởi tạo Redis/pricing client, xác minh DNS/TLS/auth.
4. Warm batch nhỏ các quy tắc vận chuyển thường dùng với rate limit.
5. Chạy smoke check không tạo đơn, payment hoặc event.
6. Chuyển readiness sang Ready khi mọi bước critical đạt.

### Phần C — Rollout và quan sát

1. Bắt đầu Rolling Update với maxSurge phù hợp capacity.
2. Xác minh Pod mới ở trạng thái Warming không nhận production traffic.
3. Theo dõi thời gian startup-to-ready, connection count, cache hit/miss và database load.
4. Sau khi Ready, so sánh request latency của Pod mới với Pod đã warm.
5. Chỉ tiếp tục rollout khi SLO và dependency load đạt ngưỡng.

### Phần D — Thử lỗi và shutdown

1. Trong môi trường thử nghiệm, làm pricing service chậm hoặc Redis không sẵn sàng.
2. Xác minh readiness xử lý theo policy: giữ NotReady nếu dependency critical, hoặc Degraded nếu fallback hợp lệ.
3. Khởi tạo một Pod mới để quan sát retry/backoff và timeout.
4. Terminate một Pod đang có request, xác minh drain và connection pool shutdown.
5. Đối chiếu không có request bị mất, transaction dở dang hoặc message được ack sai thời điểm.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Initialization plan | Danh sách critical/optional, thứ tự và timeout |
| Connection pool | Min idle, max size, tổng connection budget, acquire latency |
| Cache | Key scope/version, số key warm, duration, hit ratio và source load |
| Dependency | DNS/TLS/auth check, health và fallback |
| Readiness | Thời điểm Ready, lý do NotReady và số lần probe fail |
| Rollout | maxSurge/maxUnavailable, số Pod Warming/Ready và release ID |
| Production impact | p95/p99, error rate, DB/cache load trước và sau warm-up |
| Failure test | Dependency lỗi, timeout, retry và degraded behavior |
| Shutdown | Drain duration, in-flight request và pool close result |

## 20. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích vì sao instance mới cần warm-up trước khi nhận traffic.
2. Phân biệt startup, readiness và liveness; chọn đúng điều kiện cho từng probe.
3. Thiết kế thứ tự khởi tạo config, client, connection pool, cache và smoke check.
4. Ước lượng connection budget theo replica, maxSurge và maximum pool size.
5. Làm nóng connection pool mà không tạo connection storm hoặc query nặng.
6. Chọn cache key quan trọng, warm theo batch và tránh cache stampede.
7. Phân biệt local cache, distributed cache, CDN và runtime cache.
8. Phân loại thành phần critical/optional và định nghĩa timeout/fallback.
9. Phối hợp warm-up với Recreate, Rolling Update, Blue-Green, Canary và autoscaling.
10. Thiết kế graceful shutdown, drain request và đóng connection an toàn.
11. Theo dõi startup-to-ready, pool, cache, dependency và latency theo release.
12. Thực hành phát hiện và xử lý warm-up thất bại trước khi mở traffic.

Warm-up có hiệu quả khi ứng dụng chỉ nhận traffic sau khi các điều kiện cần thiết đã đạt, nhưng quá trình chuẩn bị vẫn được giới hạn để không làm quá tải dependency. Readiness, connection pool, cache và initialization cần được thiết kế cùng nhau; graceful shutdown hoàn thiện vòng đời bằng cách cho instance cũ rời traffic an toàn khi phiên bản mới đã sẵn sàng.
