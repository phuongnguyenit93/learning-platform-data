# Đo tải thực tế theo số yêu cầu và kích thước artifact

## 1. Vì sao phải đo cả request rate lẫn kích thước artifact?

Nexus Repository phục vụ nhiều kiểu tải: Maven/Gradle tải nhiều dependency nhỏ, npm đọc metadata rồi tải tarball, Docker tải manifest và nhiều layer, Raw tải archive lớn, CI đồng thời upload package và image. Cùng một số request mỗi giây nhưng tải thực tế có thể khác xa nhau.

Ví dụ:
- 200 GET/giây cho metadata nhỏ tạo áp lực chủ yếu lên HTTP handling, database/index và cache.
- 20 download/giây cho image nhiều layer có thể đẩy network và blob storage lên cao.
- 10 upload/giây với archive 2 GiB có thể làm nghẽn ingress, disk/object storage và connection pool.
- Một lần Maven resolve component có thể tạo nhiều HTTP requests cho metadata, POM, checksum và artifact.

Vì thế, benchmark chỉ báo “Nexus chịu được 500 requests/second” mà không nói request mix, artifact size, cache state, concurrency và latency không đủ để sizing production.

Bài học thuộc chương **Hiệu năng** của module vận hành Sonatype Nexus Repository. Mục tiêu là xây dựng phương pháp đo tải gần với workload thật, tìm bottleneck theo tầng và dự báo năng lực phục vụ theo số request lẫn bytes truyền qua.

Sau bài này, bạn có thể:

1. Phân biệt requests, component downloads, operations, throughput và concurrency.
2. Thiết kế workload theo format, HTTP method, kích thước và tỷ lệ upload/download.
3. Đo latency p50/p95/p99, errors, RPS và MiB/s.
4. Tách warm-cache, cold-cache, metadata-heavy và large-artifact tests.
5. Theo dõi CPU, heap/GC, thread pool, database, network và blob storage.
6. Thu thập metric bằng Prometheus và phân tích log.
7. Tính throughput thực tế và tìm ngưỡng bão hòa.
8. Nhận diện bottleneck I/O, database, proxy hoặc client trước khi scale.
9. Lập capacity model và so sánh với reference sizing của Sonatype.
10. Viết benchmark report có thể lặp lại và so sánh giữa các lần nâng cấp.

> **Nguyên tắc:** Mô tả workload bằng cả request rate, concurrency, kích thước artifact và tỷ lệ thao tác. Đo latency và error rate cùng throughput; không lấy một lần chạy ngắn hoặc một giá trị RPS làm cam kết năng lực.

## 2. Các đại lượng cần phân biệt

| Đại lượng | Định nghĩa | Ví dụ |
|---|---|---|
| Request count | Số HTTP requests trong khoảng thời gian | 120.000 requests/giờ |
| RPS | Requests per second | Trung bình 33,3 RPS |
| Concurrency | Số request đang được xử lý đồng thời | 80 request in-flight |
| Operation | Hành động cấp người dùng/client | Một lần Maven dependency resolve |
| Component download | Việc lấy một component/package | Download payment-api JAR |
| Artifact size | Bytes của một asset/image/layer | JAR 40 MiB |
| Throughput | Dữ liệu thực truyền trong thời gian | 180 MiB/s |
| Latency | Thời gian hoàn tất request/operation | p95 = 220 ms |
| Error rate | Tỷ lệ operation/request thất bại | 0,3% |
| Queue/wait time | Thời gian chờ trước khi được xử lý | 450 ms |

### 2.1. Một download không tương đương một request

Sonatype Usage Metrics đếm HTTP requests được gửi tới repository endpoints. Một lần tải component có thể tạo nhiều request:
- Request metadata.
- Request POM/manifest/package metadata.
- Request checksum.
- Request asset bytes.
- Redirect hoặc auth challenge.
- HEAD/GET retry tùy client.

Do đó, request count không phải số package download hoặc số lần build. Khi đối chiếu số liệu Usage Center với access log/CI metrics, phải xác định đơn vị đo của từng hệ thống.

Usage Metrics hiện chỉ tính request đi vào đường dẫn /repository/*. REST API, UI, health check và các endpoint khác không nằm trong cùng phép đếm này. Vì thế không dùng Usage Center request count để suy ra tổng HTTP load của toàn instance.

### 2.2. RPS và throughput trả lời hai câu hỏi khác nhau

~~~text
RPS = Completed HTTP requests / Measurement seconds

Throughput_MiB_per_sec =
  Total transferred bytes / 1,048,576 / Measurement seconds
~~~

Ví dụ 100 RPS:
- Response trung bình 8 KiB tạo khoảng 0,78 MiB/s payload.
- Response trung bình 20 MiB tạo khoảng 2.000 MiB/s payload.

Đây là phép tính giả định để minh họa; throughput thực còn bị giới hạn bởi network, TLS, cache, storage và request concurrency.

### 2.3. Little's Law và concurrency

~~~text
Concurrency ≈ Throughput in operations/sec × Average latency in seconds
~~~

Ví dụ 100 operations/s với latency trung bình 0,25 s cần khoảng 25 operation đồng thời ở trạng thái ổn định. Đây chỉ là xấp xỉ cho hệ thống ổn định; burst, queue, retries và request con có thể làm concurrency thực cao hơn.

Không tăng concurrency vô hạn để ép RPS. Khi service bão hòa, thêm request in-flight thường làm queue và p95/p99 tăng mà throughput không tăng tương ứng.

## 3. Thiết kế workload gần thực tế

Benchmark cần mô tả cách tổ chức đang sử dụng Nexus. Trước khi chạy, lấy số liệu từ access logs, CI logs, Usage Metrics, package manager configuration và storage inventory.

### 3.1. Ma trận request mix

| Workload | HTTP pattern thường gặp | Kích thước điển hình | Áp lực chính |
|---|---|---|---|
| Maven metadata | GET/HEAD nhiều file nhỏ | vài KiB đến vài trăm KiB | Database, cache, request handling |
| Maven artifact | GET asset | vài MiB đến hàng trăm MiB | Network, blob read |
| npm metadata | GET metadata/packument | nhỏ đến vừa | Request rate, cache, metadata |
| npm tarball | GET asset | vài trăm KiB đến vài chục MiB | Blob read, network |
| Docker manifest | GET/HEAD manifest | vài KiB | Registry routing/auth |
| Docker layers | GET blob | vài MiB đến nhiều GiB | Storage/network throughput |
| Raw | GET/PUT file | vài MiB đến nhiều GiB | Blob I/O, upload/download |
| Publish Maven/npm | PUT/POST theo format | nhỏ đến lớn | DB write, blob write, network |
| Docker push | POST/PATCH/PUT theo registry protocol | nhiều layer | Network, blob store, concurrency |
| Search/REST | GET/POST API | metadata nhỏ | Database/index và authorization |

Không gộp traffic client protocol thành một request mix duy nhất nếu deployment dùng chúng rất khác nhau. Docker layer download và Maven metadata cần kịch bản đo riêng.

### 3.2. Xác định artifact size distribution

Thu thập phân bố dung lượng thay vì chỉ lấy average:

| Percentile | Kích thước mẫu | Ý nghĩa |
|---|---:|---|
| p50 | 2 MiB | Asset điển hình |
| p75 | 12 MiB | Asset tương đối lớn |
| p90 | 80 MiB | Large artifact |
| p95 | 350 MiB | Tail workload |
| p99 | 1,5 GiB | Outlier cần kiểm soát |

Bảng trên chỉ là ví dụ. Dùng dữ liệu từ artifact thực tế, tách theo format và read/write. Nếu chỉ benchmark file 1 MiB trong khi production thường tải image 1 GiB, kết quả không có ý nghĩa sizing.

### 3.3. Tỷ lệ read/write

Lập ít nhất ba kịch bản:

| Kịch bản | Read | Write | Mục đích |
|---|---:|---:|---|
| Consumer-heavy | 95% | 5% | Dependency/image download |
| CI mixed | 70% | 30% | Build resolve và publish đồng thời |
| Release burst | 50% | 50% | Nhiều build/release candidate đồng thời |

Tỷ lệ này là ví dụ; thay bằng tỷ lệ đo được. Upload có thể tác động mạnh lên database và blob store dù chỉ chiếm tỷ lệ request nhỏ.

## 4. Các nhóm benchmark cần chạy

### 4.1. Baseline và sanity test

Bắt đầu từ một client, một repository và một artifact:
1. Xác minh DNS/TLS/auth.
2. GET/HEAD artifact đã biết.
3. Download đủ bytes và kiểm tra checksum.
4. Upload một artifact lab.
5. Xác minh artifact sau upload.
6. Ghi latency, bytes và status code.

Mục tiêu là chứng minh đường test đúng trước khi tạo concurrency.

### 4.2. Warm-cache test

Warm-cache test dùng dependency/artifact đã được cache trong proxy hoặc OS/page cache:
- Chạy cùng tập metadata và assets nhiều lần.
- Đo latency và throughput sau khi cache được làm nóng.
- Kiểm tra request upstream giảm hay không.
- Ghi nhận cache hit/miss nếu metric/log hỗ trợ.

Kết quả warm-cache cho biết hiệu năng khi dữ liệu phổ biến đã có sẵn; không đại diện cho lần đầu tải component.

### 4.3. Cold-cache test

Cold-cache test đo trường hợp component chưa có trong proxy:
- Chọn package/version chưa từng request.
- Đo DNS, TLS, outbound proxy và upstream latency.
- Ghi request đầu tiên và các request sau khi cache đã tạo.
- Tách thời gian upstream download với thời gian Nexus phục vụ cache.

Không xóa blob/cache production để tạo cold test. Dùng repository proxy lab hoặc namespace/coordinate riêng.

### 4.4. Metadata-heavy test

Tạo workload gồm nhiều request nhỏ: Maven metadata/POM/checksum, npm package metadata, Docker manifest/authentication và REST search/read API nếu thuộc phạm vi benchmark.

Đo RPS, p95/p99, database activity, CPU, heap và thread queue. Kịch bản này thường bộc lộ overhead per-request và query/index bottleneck.

### 4.5. Large-artifact test

Dùng file/layer có kích thước gần p90/p95 thực tế. Đo:
- Download MiB/s.
- Upload MiB/s.
- Time to first byte.
- Total transfer time.
- Proxy buffering và temporary disk usage.
- Blob store latency/IO throughput.
- Network retransmission và connection reset.

Chạy cả một download lớn đơn lẻ lẫn nhiều download đồng thời. Một transfer đơn có thể tốt trong khi throughput aggregate giảm khi nhiều client tranh chấp I/O.

### 4.6. Mixed concurrency test

Kết hợp metadata, downloads, uploads và search trong một khoảng thời gian ổn định. Dùng workload schedule có thể tái lập, giữ một phần traffic nền và tăng concurrency theo từng bậc.

Không chạy load test trên repository production khi chưa có phép và chưa có giới hạn rate. Ưu tiên staging/lab có dung lượng, data volume và topology tương đồng.

## 5. Xây dựng kịch bản tăng tải

~~~text
Warm-up        5-10 phút
Load step 1    25 concurrent clients
Load step 2    50 concurrent clients
Load step 3    100 concurrent clients
Load step 4    150 concurrent clients
Steady state   15-30 phút ở mỗi mức
Cool-down      5-10 phút
~~~

Đây là ví dụ lịch; số client và thời lượng phải phù hợp với môi trường thử nghiệm.

### 5.1. Tăng tải theo bậc

Tăng concurrency dần để xác định điểm bão hòa. Ở mỗi bậc ghi:
- Offered RPS: client định gửi bao nhiêu request.
- Achieved RPS: server thực hoàn tất bao nhiêu.
- p50/p95/p99 latency.
- Error/timeout rate.
- MiB/s.
- Server resource/queue.
- Client resource và network.

Khi offered RPS tiếp tục tăng nhưng achieved RPS không tăng, đồng thời latency/queue tăng mạnh, hệ thống đã chạm giới hạn ở một tầng.

### 5.2. Không chỉ đo thời gian trung bình

Average latency che giấu tail latency. Một hệ thống có average 100 ms nhưng p99 là 8 giây sẽ làm nhiều pipeline timeout.

Báo cáo tối thiểu:
- p50: trải nghiệm request điển hình.
- p90: phần lớn traffic.
- p95: tail quan trọng cho workload production.
- p99: outlier/tắc nghẽn.
- Max: hữu ích khi tìm sự cố, nhưng nhạy với một mẫu bất thường.

Ghi cả sample count. p99 trên 100 requests không ổn định như p99 trên hàng trăm nghìn requests.

## 6. Thu thập metrics từ Nexus

### 6.1. Prometheus metrics endpoint

Nexus có thể expose metric theo Prometheus format.

| Nexus version | Endpoint |
|---|---|
| Trước 3.81 | /service/metrics/prometheus |
| 3.81 trở lên | /service/rest/metrics/prometheus |

Endpoint cần privilege nx-metrics-all. Dùng service account đọc metrics riêng, giới hạn quyền và chỉ expose endpoint cho monitoring network.

Ví dụ scrape config:

~~~yaml
scrape_configs:
  - job_name: "nexus"
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /service/rest/metrics/prometheus
    scheme: https
    static_configs:
      - targets:
          - "nexus.example.org"
    basic_auth:
      username: "metrics-reader"
      password_file: "/etc/prometheus/secrets/nexus-password"
~~~

Cấu hình ví dụ cho Nexus 3.81+. Trên bản cũ, đổi metrics_path đúng endpoint. Không commit password vào file cấu hình; dùng secret file/secret manager và giới hạn quyền truy cập.

### 6.2. Metric cần đưa lên dashboard

Tên metric thực tế phụ thuộc version và deployment; khám phá endpoint trước khi viết query cố định.

Nhóm cần quan sát:
- JVM heap/non-heap và garbage collection.
- Process CPU/load.
- Jetty request/thread pool/queued requests nếu metric được expose.
- HTTP request count/latency theo endpoint nếu có.
- Database connection pool, query latency và active connections nếu có.
- Blob store I/O, object request latency và errors nếu có.
- Network bytes in/out.
- Task duration/failure.
- Repository component counts và Usage Metrics.

Không giả định mọi metric có sẵn ở mọi edition. Kết hợp Prometheus endpoint, JVM/JMX hoặc telemetry/support ZIP nếu feature tương ứng được hỗ trợ.

### 6.3. Phiên bản endpoint phải được kiểm tra

Từ Nexus 3.81, Prometheus endpoint đổi từ /service/metrics/prometheus sang /service/rest/metrics/prometheus. Metrics Data API cũng có đường dẫn versioned khác; không dùng endpoint cũ trong dashboard mới nếu instance đã nâng cấp.

Kiểm tra HTTP status, authentication, scrape target health và thời điểm sample. Nếu Prometheus target DOWN, trước tiên phân biệt network/TLS/auth với metric instrumentation.

## 7. Theo dõi resource theo từng tầng

### 7.1. CPU

CPU cao có thể đến từ TLS termination, checksum/hash, metadata parsing, garbage collection, compression hoặc request concurrency. CPU thấp không chứng minh hệ thống còn năng lực: thread có thể đang chờ disk/network/database.

Theo dõi CPU utilization theo process/host, CPU throttling nếu chạy container, load average/run queue, TLS proxy CPU riêng với Nexus và GC CPU time.

### 7.2. Memory và garbage collection

Theo dõi heap used/committed/max, non-heap, GC pause/time/count và process RSS. Dấu hiệu:
- Heap tăng liên tục qua nhiều chu kỳ: leak/cache growth hoặc workload chưa ổn định.
- GC pause dài: tail latency tăng.
- Heap gần max và allocation rate cao: cần phân tích heap/GC.
- RSS tăng nhưng heap ổn định: direct buffers/native memory/cache hoặc OS page cache.

Không tăng heap máy móc. Nexus cần RAM cho JVM nhưng cũng cần memory cho OS filesystem cache và process đi kèm.

### 7.3. Thread pool và connection pool

Theo dõi active threads, queued requests, utilization và rejected requests nếu metrics có. Khi pool gần bão hòa, request wait time và p95/p99 tăng; client timeout có thể xuất hiện dù CPU chưa full.

Tăng Jetty maxThreads không phải chiến lược scale bền vững. Sonatype cảnh báo mỗi thread bổ sung có thể tăng workload đồng thời bên trong Nexus. Trước khi đổi thread pool, tìm nguyên nhân giữ thread: database wait, remote upstream, blob I/O hoặc long-running request.

### 7.4. Database

Theo dõi active/idle connections, pool wait, query latency, lock wait, transaction rate, connection errors và DB CPU/IOPS. Search, component metadata và upload có thể tạo áp lực lên database dù payload nhỏ.

Nếu database là bottleneck:
- Xem slow query/lock bằng DB tooling.
- Kiểm tra connection pool saturation.
- Tách background task khỏi peak request window.
- Giảm concurrency client khi cần.
- Xác minh schema/index/upgrade state.
- Không tăng connection limit khi DB không có năng lực xử lý thêm.

### 7.5. Blob store và network

Nexus thường bị giới hạn bởi I/O disk và network hơn CPU. Theo dõi read/write latency và throughput, IOPS/queue depth, filesystem capacity/inodes, network bandwidth/retransmits/drops, object-store request latency/errors/throttling và blob store path latency.

Sonatype khuyến nghị đặt cloud object store cùng region với Nexus. Tài liệu Storage Planning lưu ý object store có thể chậm tới khoảng 3 lần so với file-based blob store trong các điều kiện được mô tả; hiệu năng phụ thuộc mạnh vào network giữa Nexus và object store. Không coi con số này là benchmark phổ quát cho mọi provider/topology.

## 8. Prometheus, Usage Metrics và request counts

Nexus Usage Metrics có ích để hiểu quy mô request/component và mức dùng theo entitlement. Tuy nhiên, đây không phải hệ thống APM đầy đủ:
- Metric có độ trễ cập nhật.
- Requests Per Day/Peak Requests chỉ tính repository endpoint /repository/*.
- Một download component có thể sinh nhiều request.
- Monthly requests cập nhật theo ngày/UTC theo tài liệu Usage Metrics.
- HA support và edition có thể ảnh hưởng panel/metric.

Dùng Usage Center cho usage trend/entitlement; dùng Prometheus và reverse proxy/access logs cho latency chi tiết và quan sát gần realtime.

### 8.1. Tương quan request với operation

Ví dụ:
- CI run tải 150 Maven dependencies.
- Mỗi dependency cần metadata, POM, checksum và JAR.
- Nexus có thể nhận nhiều hơn 150 HTTP requests.
- Build retry có thể tăng request count dù số dependency không đổi.

Để tính cost per operation, correlation CI run ID với access log hoặc tracing nếu architecture hỗ trợ. Không chia tổng request cho số build rồi coi đó là hằng số không đổi.

## 9. Đánh giá reverse proxy và client-side effects

Reverse proxy có thể terminate TLS để giảm CPU handshake trên Nexus. Nhưng proxy cũng tạo bottleneck nếu buffering ghi file tạm trên disk chậm, body limit thấp, timeout không phù hợp, keep-alive không tối ưu, worker/connection limit nhỏ hoặc TLS CPU bị giới hạn.

Theo dõi proxy metrics/log độc lập, tách thời gian upstream và total request. Kiểm tra upstream_response_time, request time, status code và bytes sent/received nếu proxy hỗ trợ.

Client cũng có thể giới hạn throughput:
- Maven parallel downloads.
- npm concurrency/retry.
- Docker daemon concurrent downloads/uploads.
- CI runner CPU/disk/network.
- TLS trust/auth retries.
- Client local cache.

Một benchmark chỉ có một runner yếu có thể đo client bottleneck thay vì Nexus. Dùng nhiều load generators và kiểm tra CPU/network của chính generator.

## 10. Reference sizing và cách dùng đúng

Sonatype công bố profile sizing cho kiến trúc tham chiếu cloud-native. Trang System Requirements hiện liệt kê:

| Profile | Nodes tối thiểu | vCPU/node | RAM/node | Request rate sustained tham chiếu |
|---|---:|---:|---:|---:|
| Extra-Small (XS) | 1 | 4 | 16 GiB | 100 RPS |
| Small (S) | 1 | 8 | 32 GiB | 500 RPS |
| Medium (M) | 3 | 8 | 32 GiB | 4.000 RPS |
| Large (L) | 3 | 32 | 128 GiB | 8.000 RPS |
| Extra-Large (XL) | 4 | 48 | 192 GiB | 15.000 RPS |

Tài liệu nêu spike dự kiến tương ứng khoảng 150–200, 900–1.200, 6.000–8.000, 12.000–16.000 và 50.000 RPS theo các profile. Đây là sizing của reference architecture với assumptions/topology cụ thể, không phải throughput guarantee cho bất kỳ instance nào.

### 10.1. Không map RPS trực tiếp thành profile

Trước khi dùng bảng:
1. Xác định deployment self-hosted hay cloud/reference architecture.
2. Xác định PostgreSQL/database topology và node count.
3. Đo request mix, artifact sizes và read/write ratio.
4. Đo p95/p99 và throughput ở peak.
5. So storage/network architecture với reference.
6. Chạy benchmark trên topology tương đương.
7. Chọn profile có headroom thay vì chỉ vừa bằng peak RPS.

Một deployment có 300 RPS metadata-heavy có thể đòi hỏi database hơn deployment 300 RPS download lớn; download lớn có thể giới hạn network/storage dù CPU còn rảnh.

## 11. Khi nào cần scaling architecture?

### 11.1. Tăng tài nguyên node

Cân nhắc scale CPU/RAM khi CPU sustained cao và response latency tăng tương ứng, GC thường xuyên và heap pressure có bằng chứng, concurrency vượt mức node hoặc reference sizing cho thấy node dưới profile cần thiết.

Không scale CPU nếu bottleneck là object-store latency hoặc database.

### 11.2. Scale database/storage/network

Nếu DB wait/IOPS là bottleneck, tối ưu database architecture và query workload. Nếu blob I/O là bottleneck, đánh giá filesystem, storage class, region và object-store connection. Nếu network bão hòa, xem NIC, link, load balancer và egress path.

Tách subsystem bottleneck trước khi thêm Nexus nodes, vì thêm node có thể tăng load lên shared database/blob store.

### 11.3. Proxy nodes cho read-heavy traffic

Sonatype mô tả mô hình proxy nodes để offload read-only traffic khỏi primary node khi tải đọc lớn hoặc có spike. Architecture này yêu cầu latest Nexus Repository, load balancer nếu có nhiều proxy nodes và separate storage cho mỗi node theo tài liệu.

Ý tưởng:
- Primary node giữ vai trò system of record cho hosted components.
- Proxy nodes nhận read-only workload.
- Load balancer phân phối read traffic.
- Write/administrative traffic tiếp tục theo topology được tài liệu hỗ trợ.

Không tự tạo nhiều Nexus instance trỏ vào cùng blob store/file path nếu kiến trúc không hỗ trợ; dùng reference architecture và deployment guide đúng version.

## 12. Thiết kế benchmark có thể lặp lại

| Nhóm | Trường cần ghi |
|---|---|
| Software | Nexus version, Java version, DB version, proxy version |
| Topology | Node count, CPU/RAM, DB, blob store, region |
| Dataset | Component count, asset count, total bytes, repository formats |
| Request mix | GET/HEAD/PUT/POST/search, format distribution |
| Artifact sizes | p50/p90/p95/p99, total bytes |
| Cache | Cold/warm, proxy cache state, client cache state |
| Load | Concurrency, offered RPS, duration, ramp-up |
| Client | Generator count, CPU/RAM/network, package manager version |
| Network | RTT, bandwidth, TLS, proxy/load balancer |
| Results | Achieved RPS, MiB/s, p50/p95/p99, errors |
| Server | CPU, heap/GC, threads, DB, storage, network |
| Notes | Warm-up, anomaly, retries, excluded runs |

### 12.1. Repeated runs

- Chạy ít nhất ba lần cho mỗi profile tải trong điều kiện tương đương.
- Warm-up trước khi đo.
- Giữ steady-state đủ dài để quan sát queue/GC/storage.
- Không thay dataset giữa các lần so sánh.
- Ghi config/version và tuning parameter.
- Nếu run bị lỗi generator/network ngoài scope, đánh dấu invalid thay vì xóa kết quả.
- So median và variance giữa các lần.
- Chạy lại sau upgrade/DB/storage/proxy change.

Không chọn “lần tốt nhất” để trình bày. Report trung vị, khoảng biến thiên và điều kiện đo.

## 13. Runbook tìm bottleneck

Khi p95/p99 tăng hoặc throughput giảm:

1. Xác nhận client generator chưa bão hòa.
2. Xem DNS/connect/TLS và reverse proxy timings.
3. So achieved RPS với offered RPS.
4. Kiểm tra error rate và retry count.
5. Đối chiếu CPU, run queue và GC.
6. Kiểm tra Jetty active/queued threads.
7. Kiểm tra database pool/slow query/lock.
8. Kiểm tra blob store latency/IOPS/queue.
9. Kiểm tra network throughput/retransmit.
10. Phân nhóm theo format và artifact size.
11. Chạy isolated test để xác định tầng gây chậm.
12. Thay đổi một biến mỗi lần và benchmark lại.

### 13.1. Ma trận dấu hiệu bottleneck

| Quan sát | Bottleneck khả dĩ | Thử nghiệm phân biệt |
|---|---|---|
| CPU 100%, storage rảnh | CPU/TLS/GC/request processing | Profile CPU, tách TLS, giảm concurrency |
| CPU thấp, thread queue tăng | I/O wait, DB hoặc upstream | Đo wait time và subsystem latency |
| p99 tăng cùng GC pause | Heap/GC pressure | GC logs và heap allocation |
| Upload chậm, download tốt | Blob write, proxy body handling, DB write | Raw upload lab và storage write test |
| Download lớn chậm | Blob read/network | So local blob read với remote transfer |
| Metadata chậm, asset transfer tốt | Database/index/query | Search/metadata isolated test |
| Cold proxy chậm, warm proxy nhanh | Upstream/egress/cache miss | So first-hit và cached |
| Reverse proxy time cao, upstream nhanh | Proxy/network/client side | So request_time với upstream_response_time |
| Nexus nhanh nhưng client chậm | Runner/disk/decompression/client cache | Đổi generator và kiểm tra client resources |
| Tăng node nhưng không tăng RPS | Shared DB/blob/network bottleneck | Theo dõi shared resource saturation |

## 14. Troubleshooting và lỗi benchmark thường gặp

| Vấn đề | Nguyên nhân | Cách xử lý |
|---|---|---|
| RPS cao nhưng download chậm | Payload lớn hoặc network bão hòa | Báo cả MiB/s và latency |
| Average tốt, p99 rất cao | Tail request bị queue/GC/large transfer | Phân nhóm request size và percentile |
| Kết quả mỗi lần khác xa | Cache state, dataset hoặc external load thay đổi | Cố định điều kiện và chạy lặp |
| Client CPU 100% | Load generator bottleneck | Thêm generator hoặc giảm client overhead |
| Prometheus target DOWN | Sai endpoint/version/TLS/auth | Kiểm tra path, privilege và network |
| Usage Center thấp hơn access log | Usage Metrics chỉ tính /repository/* hoặc update trễ | So đúng metric scope và thời điểm |
| Thread pool tăng nhưng không nhanh hơn | Root cause nằm ở DB/blob/network | Tìm wait/queue trước khi đổi maxThreads |
| Object store chậm hơn dự tính | Region/network/operation latency | Kiểm tra cùng region và provider metrics |
| Proxy cold test liên tục thay đổi | Upstream throttling hoặc cache không sạch | Kiểm tra remote rate limit và cache state |
| Storage test thiếu ổn định | Blob store contention/background task | Tách maintenance window và workload |
| Search benchmark thiếu request | Query/pagination/cached result | Xác nhận số trang và data volume |
| Error rate tăng khi load | Server/client saturation hoặc proxy limits | Giảm bậc tải, xác định ngưỡng an toàn |

## 15. Bài thực hành: benchmark theo request và artifact size

### Bài A — Xây workload inventory

1. Thu access log hoặc CI/package-manager telemetry trong một tuần.
2. Phân nhóm request theo Maven, npm, Docker và Raw.
3. Tính request/day, peak RPS và concurrent clients.
4. Lấy p50/p90/p95/p99 artifact size.
5. Tính tỷ lệ read/write và cache hit/miss nếu có.
6. Tạo workload matrix làm baseline.

**Kết quả:** profile workload đại diện thay vì giả định mọi request giống nhau.

### Bài B — Đo metadata và large artifact riêng

1. Tạo repository lab và dataset cố định.
2. Chạy metadata-heavy scenario với concurrency tăng dần.
3. Chạy large-artifact download/upload riêng.
4. Ghi RPS, MiB/s, p50/p95/p99 và errors.
5. So CPU, heap, threads, DB và blob-store I/O.
6. Xác định bậc tải bắt đầu làm p99 tăng nhanh.

**Kết quả:** biết giới hạn request handling khác với giới hạn byte throughput.

### Bài C — Warm-cache và cold-cache

1. Tạo proxy repository lab.
2. Chọn component chưa cache và đo first request.
3. Lặp request để tạo warm-cache sample.
4. So upstream time, server time và client time.
5. Kiểm tra cache state trong logs/metrics.
6. Tính lợi ích warm-cache cho từng format.

**Kết quả:** tách hiệu năng cache hit khỏi upstream retrieval.

### Bài D — Thu thập metrics

1. Kiểm tra Nexus version.
2. Cấu hình Prometheus endpoint đúng version.
3. Cấp privilege metrics read-only.
4. Scrape mỗi 15–60 giây trong benchmark.
5. Dashboard CPU, heap/GC, request rate, threads, DB, network và storage.
6. Đối chiếu target health và log timestamp.

**Kết quả:** mỗi thay đổi throughput có thể liên hệ với resource metric cụ thể.

### Bài E — Tìm bottleneck và capacity model

1. Tăng tải theo bậc tới khi throughput không tăng.
2. Xác định tầng bão hòa đầu tiên.
3. Thử một thay đổi có giả thuyết rõ ràng.
4. Chạy lại cùng workload ít nhất ba lần.
5. So percentile, throughput và error rate.
6. So kết quả với Sonatype reference sizing.
7. Đề xuất headroom, scaling layer và alert threshold.

**Kết quả:** capacity recommendation có bằng chứng và nêu rõ assumptions.

### Tiêu chí PASS

| Tiêu chí | PASS khi... |
|---|---|
| Workload model | Có format, method, request mix, artifact size và concurrency |
| Throughput | Báo RPS và MiB/s |
| Latency | Có p50/p95/p99 và sample count |
| Cache | Warm/cold test được tách |
| Errors | Có status/error/timeout rate |
| Metrics | Thu được Nexus, DB, proxy, network, storage |
| Bottleneck | Chỉ ra tầng bão hòa đầu tiên |
| Repeatability | Có tối thiểu ba lần chạy tương đương |
| Capacity | So được với reference sizing và workload assumptions |
| Safety | Load test trong môi trường được phép, có rate limit và dừng khẩn cấp |

## 16. Câu hỏi tự kiểm tra

1. **RPS đo gì?** Số HTTP requests hoàn tất trong một giây.
2. **Throughput đo gì?** Số bytes truyền trong một đơn vị thời gian.
3. **Vì sao một component download có thể tạo nhiều request?** Có metadata, checksum, asset, redirect và auth requests.
4. **Usage Metrics có đếm toàn bộ HTTP traffic không?** Không; request metrics được mô tả cho /repository/*.
5. **Warm-cache khác cold-cache thế nào?** Warm dùng dữ liệu đã cache; cold đo lần truy cập đầu và upstream.
6. **Vì sao cần p95/p99?** Average che khuất tail latency.
7. **Concurrency cao luôn làm throughput cao hơn không?** Không; có thể chỉ làm queue/latency tăng.
8. **Prometheus endpoint từ Nexus 3.81 là gì?** /service/rest/metrics/prometheus.
9. **Privilege nào đọc Prometheus endpoint?** nx-metrics-all.
10. **Tăng Jetty thread pool có phải giải pháp scale bền vững không?** Không; thread thêm có thể tăng workload nội bộ.
11. **Vì sao object storage có thể chậm?** Network/region và nhiều outbound object requests ảnh hưởng hiệu năng.
12. **Proxy node giải quyết workload nào?** Offload read-heavy traffic khỏi primary.
13. **Khi nào scale database?** Khi query/connection/lock/IO trở thành bottleneck có bằng chứng.
14. **Reference sizing có bảo đảm RPS cho mọi deployment không?** Không; phụ thuộc reference topology và workload assumptions.
15. **Benchmark report cần gì?** Workload, dataset, topology, cache state, RPS, MiB/s, latency, errors và resource metrics.

## Tài liệu tham khảo chính thức

- [Sonatype – Prometheus](https://help.sonatype.com/en/prometheus.html): endpoint metrics và privilege.
- [Sonatype – Usage Metrics](https://help.sonatype.com/en/usage-metrics.html): cách đếm requests, giới hạn /repository/* và độ trễ cập nhật.
- [Sonatype – Usage Center](https://help.sonatype.com/en/usage-center.html): usage limits/metrics và architecture scale.
- [Sonatype – Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): profile sizing, CPU/memory và request rates tham chiếu.
- [Sonatype – Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): cảnh báo về tăng Jetty thread pool và runtime settings.
- [Sonatype – Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html): offload read traffic và proxy-node architecture.
- [Sonatype – Storage Planning](https://help.sonatype.com/en/storage-planning.html): object storage, region và performance.
- [Sonatype – Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html): TLS termination và reverse proxy behavior.
- [Sonatype – Performance Data](https://help.sonatype.com/en/nexus-repository-performance-data.html): các báo cáo benchmark feature của Sonatype.
- [Sonatype – Repository Size Calculation Performance Data](https://help.sonatype.com/en/repository-size-calculation-performance-data.html): ví dụ test scale trên repository có hàng triệu components/assets.

*Request mix, artifact sizes, benchmark schedule và ví dụ số liệu trong bài là minh họa. Reference sizing của Sonatype áp dụng cho kiến trúc/assumptions cụ thể, không phải bảo đảm hiệu năng. Trước production, benchmark trên topology và dataset gần thực tế, kiểm tra tải của load generator, và chỉ thay đổi một yếu tố mỗi lần.*
