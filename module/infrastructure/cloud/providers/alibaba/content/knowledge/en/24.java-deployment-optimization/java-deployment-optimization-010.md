# Load test và xác định năng lực phục vụ của một instance Java trên Alibaba Cloud

## 1. Mục tiêu học tập

Khi triển khai ứng dụng Java lên Alibaba Cloud, câu hỏi quan trọng không chỉ là “ứng dụng có chạy được không?” mà còn là: **một instance có thể phục vụ bao nhiêu yêu cầu mỗi giây trong khi vẫn đáp ứng cam kết chất lượng?** Load test (kiểm thử tải) tạo ra lưu lượng có kiểm soát để trả lời câu hỏi đó bằng số liệu thay vì suy đoán từ số vCPU hoặc dung lượng RAM.

Sau bài này, người học có thể:

- Phân biệt throughput, concurrency, response time, error rate và *năng lực phục vụ bền vững* của một instance.
- Xây dựng kịch bản tải gần với hoạt động thực tế cho API Java/Spring Boot trên ECS hoặc một replica ứng dụng trong ACK.
- Đo độ trễ, lỗi, CPU, bộ nhớ, GC, thread pool, connection pool và giới hạn của các hệ thống phụ thuộc.
- Xác định ngưỡng tải đạt SLO, nhận diện điểm bão hòa, phân biệt lỗi ứng dụng với giới hạn của công cụ phát tải.
- Quy đổi năng lực đo được thành số instance cần triển khai, có dự phòng và có phương pháp kiểm chứng lại.

Ví dụ xuyên suốt giả định một dịch vụ Spring Boot cung cấp API đọc chi tiết sản phẩm, chạy trên một ECS instance của Alibaba Cloud. Phương pháp tương tự áp dụng cho một pod trong Alibaba Cloud Container Service for Kubernetes (ACK), miễn là **đối tượng đo và tài nguyên được cô lập, ghi nhận rõ**.

## 2. “Năng lực phục vụ một instance” có nghĩa là gì?

Không có một con số RPS đúng cho mọi ứng dụng hoặc mọi API. Một endpoint đọc dữ liệu được cache có thể đạt thông lượng cao hơn nhiều so với endpoint tạo đơn hàng có transaction và ghi cơ sở dữ liệu. Vì thế, phải định nghĩa năng lực theo **cấu hình tài nguyên + phiên bản phần mềm + mẫu tải + điều kiện hệ thống phụ thuộc + SLO**.

| Khái niệm | Cách hiểu | Điều cần tránh |
| --- | --- | --- |
| Offered request rate | Số yêu cầu/giây mà bộ phát tải cố gắng gửi tới hệ thống | Nhầm số yêu cầu dự kiến với số đã được xử lý thành công |
| Completed throughput (RPS) | Số yêu cầu đã hoàn thành/giây, nên tách riêng thành công và thất bại | Dùng tổng request gồm lỗi để tuyên bố năng lực |
| Concurrency / in-flight requests | Số yêu cầu đang thực thi đồng thời tại một thời điểm | Coi 100 người dùng ảo tương đương 100 RPS |
| Latency p50, p95, p99 | Các phân vị thời gian phản hồi; p95 là 95% mẫu không vượt quá giá trị đó | Chỉ theo dõi trung bình, bỏ qua đuôi phân phối |
| Error rate | Tỷ lệ timeout, HTTP 5xx, các phản hồi không mong đợi hoặc lỗi nghiệp vụ theo quy ước | Chỉ đếm lỗi HTTP mà bỏ qua kết quả nghiệp vụ sai |
| Saturation | Mức chạm giới hạn CPU, GC, pool, hàng đợi, I/O hoặc dependency | Quy tất cả nghẽn cổ chai cho CPU |
| Sustainable capacity | Tải cao nhất **đã kiểm chứng** có thể duy trì trong khoảng đo quy định và vẫn đạt SLO | Lấy đỉnh RPS trong vài giây làm công suất triển khai |

Một tiêu chí chấp nhận minh họa cho `GET /api/v1/products/{id}` là: `p95 < 400 ms`, `p99 < 900 ms`, lỗi `< 1%`, không rơi lượt phát tải, không tăng hàng đợi không giới hạn và instance hoạt động ổn định trong **10 phút ở mỗi mức tải**. Giới hạn CPU trung bình `< 85%` có thể được thêm như chính sách dự phòng của hệ thống này; đó **không phải ngưỡng phổ quát**. Dự án thực tế phải tự chọn SLO dựa trên trải nghiệm người dùng, độ quan trọng của nghiệp vụ và ngân sách.

**Little's Law** giúp kiểm tra tính hợp lý của phép đo trong trạng thái ổn định:

\[
L = \lambda \times W
\]

Trong đó `L` là số request đồng thời trung bình trong hệ thống đang xét, `λ` là throughput hoàn thành trung bình (request/giây), `W` là thời gian trung bình request lưu trong chính hệ thống đó (giây). Chẳng hạn khi hoàn thành `200 req/s` và thời gian trung bình đầu cuối `0,15 s`, trung bình có khoảng `30` request in-flight. Công thức này **không** nói rằng tăng số người dùng ảo sẽ tuyến tính tăng RPS; nó giả định các đại lượng đo cùng ranh giới và hệ thống đủ ổn định.

## 3. Xác định đúng ranh giới một instance

Để kết quả có ý nghĩa, trước tiên phải quyết định đang đo cái gì: một **ECS instance chạy JVM**, một **container/pod**, hay một **replica ứng dụng**. Nếu máy ECS chạy nhiều JVM thì năng lực tổng của máy không tương đương năng lực riêng từng JVM. Nếu một pod có CPU limit khác tài nguyên vật lý của node, kết quả phải gắn với CPU limit đó.

```mermaid
flowchart LR
    A[Máy phát tải PTS hoặc k6] -->|HTTP request| B[ALB / đường truy cập kiểm thử]
    B --> C[Một ECS / một pod Java cần đo]
    C --> D[(ApsaraDB RDS / cache / OSS)]
    C -. Metrics & traces .-> E[ARMS / CloudMonitor / SLS]
    A -. Kết quả latency & lỗi .-> F[Bảng kết quả load test]
    E --> F
```

Nếu đi qua Application Load Balancer (ALB), hãy cấu hình để lưu lượng đo tới **đúng một backend** và kiểm chứng số request trên backend đó. Đường đi qua ALB cũng làm kết quả chứa phần thời gian mạng và load balancer; cần nêu rõ phạm vi này trong báo cáo. Trong ACK, tạm cô lập một replica cho bài đo hoặc chọn một test deployment với replica cố định và tắt HPA trong thời gian thí nghiệm có kiểm soát. Khi muốn đo năng lực cả cụm, phải thực hiện một thí nghiệm khác.

Các phụ thuộc như RDS, Redis/Tair, OSS, API bên ngoài và DNS vẫn có thể trở thành điểm nghẽn. Vì thế, “một instance đạt 250 RPS” thực chất là **250 RPS trong điều kiện dependency được ghi nhận**, không có nghĩa có thể tăng lên 10 instance rồi mặc nhiên đạt 2.500 RPS.

## 4. Thiết kế thí nghiệm trước khi phát tải

### 4.1. Chốt cấu hình và điều kiện kiểm thử

Ghi vào biên bản tối thiểu:

| Thành phần | Ví dụ cần ghi |
| --- | --- |
| Hạ tầng | Region/zone, loại ECS và vCPU/RAM; hoặc ACK requests/limits của pod, số replica bằng 1 |
| Runtime | Java/JDK version, framework version, loại GC, heap `-Xms`/`-Xmx`, giới hạn container, JVM options |
| Ứng dụng | Git commit/build, cấu hình thread pool, HTTP server, timeout, connection pool, mức logging |
| Dịch vụ phụ thuộc | Phiên bản/cấu hình RDS, cache, kích thước pool, giới hạn kết nối, dataset, trạng thái cache |
| Mạng | Vị trí load generator, protocol, TLS, ALB/cổng trực tiếp, keep-alive, retry policy |
| Mẫu tải | Tỷ lệ endpoint, kích thước payload, loại người dùng, phân bố dữ liệu, yêu cầu đọc/ghi, SLO |
| Môi trường | Staging hoặc môi trường hiệu năng được phép thử, không có tác vụ cạnh tranh ngoài kế hoạch |

Đặt máy phát tải gần region kiểm thử để giảm nhiễu do Internet; nếu mục tiêu là trải nghiệm người dùng toàn cầu thì đo thêm từ nhiều khu vực như một thí nghiệm riêng. Đồng bộ thời gian và ghi nhận thời điểm bắt đầu/kết thúc để đối chiếu metric máy phát với metric ứng dụng.

### 4.2. Mô phỏng giao dịch thực tế

Một thử nghiệm chỉ gọi liên tục cùng một ID sản phẩm có thể vô tình đo tốc độ cache. Ví dụ workload của hệ thống thương mại điện tử có thể gồm **60% xem chi tiết sản phẩm, 25% tìm kiếm, 10% đọc giỏ hàng, 5% cập nhật giỏ hàng**; đây là tỷ lệ minh họa, không phải đặc điểm mặc định của dịch vụ Alibaba Cloud. Khi chỉ muốn đo một endpoint, cần ghi rõ đó là *micro-benchmark ở cấp API*, chưa đại diện cho năng lực của cả dịch vụ.

Thiết kế dữ liệu test sao cho ID truy cập có phân bố phù hợp, số record đủ lớn, payload giống thực tế, cache ở trạng thái được định nghĩa (`cold`, `warm` hoặc phối hợp), token được cấp hợp lệ và các thao tác ghi có cơ chế tái tạo hoặc rollback dữ liệu thử nghiệm. Chỉ phát tải vào hệ thống được phép và xác định trước chi phí phát sinh của ECS, PTS, băng thông, database và giám sát.

**Retry cần được kiểm soát:** nếu client tự retry khi timeout thì số request thực tế vào backend có thể lớn hơn số thao tác nghiệp vụ ban đầu. Báo cáo riêng tỷ lệ retry và chính sách timeout; không để retry che lỗi hoặc khuếch đại tải ngoài dự kiến.

### 4.3. Chọn mô hình phát tải

- **Closed model (theo người dùng ảo):** mỗi VU gửi request, chờ hoàn thành rồi mới gửi tiếp; phù hợp mô phỏng chuỗi hành vi có think time. Khi hệ thống chậm đi, tốc độ yêu cầu thường tự giảm, dễ gây *coordinated omission* nếu dùng cách này để tìm ngưỡng RPS.
- **Open model (theo arrival rate):** máy phát cố gắng tạo request theo nhịp xác định, không phụ thuộc request trước đã hoàn tất. Phù hợp đo khả năng phục vụ tại các mốc `100`, `200`, `250`, `300 req/s`. Phải giám sát số lượt bị rơi do **máy phát tải không kịp phát**.

Để xác định công suất, nên dùng open model ở từng mức RPS và xác nhận rằng máy phát không quá tải CPU, băng thông, giới hạn connection hay số VU.

## 5. Quy trình tải theo từng giai đoạn

1. **Smoke test:** vài request để xác nhận URL, DNS, TLS, token, dữ liệu, HTTP status và metric đều hoạt động.
2. **Baseline:** đo độ trễ và mức CPU khi gần như không tải, phát hiện lỗi cấu hình hoặc dependency trước khi benchmark.
3. **Warm-up:** chạy tải thấp 5–10 phút để JVM JIT, class loading, pool kết nối và cache đạt trạng thái dự kiến. Không dùng riêng số liệu warm-up để công bố năng lực.
4. **Step load:** tăng theo bậc, thí dụ `50 → 100 → 150 → 200 → 250 → 300 → 350 req/s`; duy trì mỗi bậc khoảng 10 phút, tách giai đoạn chuyển tiếp ra khỏi cửa sổ đánh giá.
5. **Tìm điểm gãy:** ở gần mức đầu tiên không đạt SLO, tăng/giảm theo bước nhỏ hơn, chẳng hạn giữa `250` và `300 req/s` đo thêm `275` và `285`.
6. **Soak test:** giữ mức ứng viên khoảng 30–60 phút hoặc lâu hơn theo đặc điểm hệ thống để tìm memory leak, connection leak, tích tụ queue, log/disk pressure, GC pause tăng dần.
7. **Spike/recovery test:** gửi đợt tăng tải ngắn có giới hạn rồi trả về bình thường; quan sát timeout, retry, khả năng hồi phục và sự tích tụ công việc.

Giữa các lần đo, reset dữ liệu test/queue và khôi phục trạng thái đã định nghĩa nếu cần. Chạy lặp lại mức ứng viên ít nhất vài lần vào điều kiện tương đương để xem sai số; biến động lớn cho thấy môi trường chưa đủ ổn định. Không tăng tải vô hạn khi hệ thống đã gây ảnh hưởng tới dependency dùng chung.

## 6. Ví dụ thực hành với k6 cho Spring Boot API

Giả sử endpoint kiểm thử là `GET /api/v1/products/123`. Có thể dùng Alibaba Cloud **Performance Testing Service (PTS)** để xây dựng kịch bản và phát tải, hoặc k6 trên máy phát tải riêng. Ví dụ k6 sau sử dụng `constant-arrival-rate`, cho phép đổi RPS của mỗi lần chạy bằng biến môi trường. Nội dung tương đương có thể dựng thành các bậc tải trong PTS.

Tạo file `load.js` trên **máy phát tải** với nội dung:

```javascript
import http from 'k6/http';
import { check } from 'k6';

const rate = Number(__ENV.RATE || 100);
const baseUrl = __ENV.BASE_URL;

if (!baseUrl) {
  throw new Error('Cần truyền BASE_URL cho máy chủ kiểm thử');
}

export const options = {
  scenarios: {
    single_instance_capacity: {
      executor: 'constant-arrival-rate',
      rate,
      timeUnit: '1s',
      duration: __ENV.DURATION || '10m',
      preAllocatedVUs: Number(__ENV.PRE_VUS || 100),
      maxVUs: Number(__ENV.MAX_VUS || 500),
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    'http_req_duration{endpoint:product-detail}': [
      'p(95)<400',
      'p(99)<900',
    ],
    checks: ['rate>0.99'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const token = __ENV.TEST_TOKEN;
  const headers = { Accept: 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = http.get(`${baseUrl}/api/v1/products/123`, {
    headers,
    tags: { endpoint: 'product-detail', name: 'GET /api/v1/products/:id' },
    timeout: '3s',
  });

  check(response, {
    'HTTP 200': (res) => res.status === 200,
    'body không rỗng': (res) => Boolean(res.body),
  });
}
```

Ví dụ gọi trên shell có k6:

```bash
k6 run -e BASE_URL=https://staging.example.internal -e RATE=200 -e DURATION=10m load.js
k6 run -e BASE_URL=https://staging.example.internal -e RATE=250 -e DURATION=10m load.js
k6 run -e BASE_URL=https://staging.example.internal -e RATE=300 -e DURATION=10m load.js
```

`BASE_URL` là URL môi trường thử nghiệm do nhóm tự cấu hình; không phải endpoint có thật. Nếu API cần đăng nhập, truyền `TEST_TOKEN` qua cơ chế secret của môi trường chạy và tránh ghi token vào log, script hoặc command history. Với hệ thống thực, cần thay đường dẫn, kiểm tra thêm tính đúng đắn của dữ liệu và phân phối nhiều ID để tránh đánh giá quá cao nhờ cache.

Giải thích các metric quan trọng trong kết quả k6:

- `http_reqs`: tổng request đã gửi; so với thời lượng để xác nhận RPS thực.
- `http_req_duration`: thời gian thực hiện HTTP request; quan sát các phân vị và ghi rõ ranh giới đo. Với hành trình nhiều API, đo thêm thời gian transaction đầu cuối.
- `http_req_failed`: tỷ lệ request bị coi là thất bại theo quy tắc k6; `checks` còn xác nhận status và nội dung trả về mong đợi.
- `dropped_iterations`: lịch phát tải không thực hiện được, ví dụ thiếu VU; nếu khác 0, không được suy ra backend thiếu năng lực chỉ từ việc offered rate chưa đạt.
- `vus`/`vus_max`: số VU đang dùng/giới hạn, giúp nhận diện thiếu khả năng phát tải. VU là mô hình thực thi của k6, không trực tiếp là số người dùng thật.

`maxVUs` cao không tự bảo đảm máy phát đủ CPU/network. Nên thử chuẩn máy phát bằng endpoint hoặc mock nhẹ trong điều kiện được phép, theo dõi tài nguyên của chính generator và khi cần phân tán phát tải. Việc tăng số VU chỉ hỗ trợ giữ nhịp arrival rate khi request bị kéo dài, không cải thiện năng lực xử lý của backend.

## 7. Đo đồng thời ở ứng dụng và hạ tầng Alibaba Cloud

Đồ thị từ k6/PTS cho biết phía client đang gặp gì. Để tìm nguyên nhân, phải ghép với metric của **đúng instance nhận tải** và dependency tại cùng thời gian.

| Lớp | Metric nên theo dõi | Công cụ/nguồn thường dùng |
| --- | --- | --- |
| Load generator | Offered RPS, completed RPS, p50/p95/p99, timeout, HTTP status, dropped iterations, CPU generator | k6 hoặc Alibaba Cloud PTS |
| JVM/Spring Boot | Request latency/status theo route, active request, thread pool, heap/non-heap, GC pause/count, process CPU, queue | Micrometer + Spring Boot Actuator; Application Real-Time Monitoring Service (ARMS) khi được cấu hình |
| ECS hoặc pod | CPU sử dụng, CPU throttling nếu có quota, RAM/RSS, network in/out, disk I/O, restart/OOM | CloudMonitor, ECS metrics, ACK/Kubernetes metrics |
| Database | Query latency, slow SQL, connection count, CPU, disk IOPS, lock/wait, pool wait time | Giám sát ApsaraDB RDS và metric connection pool |
| Cache/queue | Hit/miss, latency, eviction, connection, backlog, consumer lag | Metric Tair/Redis, Message Queue hoặc hệ thống tương ứng |
| Logs/traces | Exception, `429`, `5xx`, timeout, dependency spans, trace chậm | Simple Log Service (SLS), ARMS/tracing khi được bật |

Với Spring Boot, có thể bật `spring-boot-starter-actuator` và cấu hình Micrometer registry phù hợp để xuất metric. Cần quản lý bảo mật endpoint quan sát (ví dụ không công khai `/actuator/prometheus` ra Internet), thống nhất nhãn endpoint để tránh cardinality quá lớn, và kiểm tra metric server/cấu hình Actuator phù hợp với phiên bản Spring Boot đang dùng. Ghi nhận tần suất lấy mẫu; sampling quá thưa có thể che spike CPU hoặc GC.

### Cách đọc tín hiệu nghẽn cổ chai

| Quan sát đồng thời | Giả thuyết cần xác minh | Cách kiểm tra tiếp |
| --- | --- | --- |
| CPU Java/ECS gần trần, RPS không tăng, p99 tăng mạnh | CPU-bound, serialization, crypto, hotspot hoặc giới hạn CPU | Profile CPU, so sánh CPU theo tiến trình, kiểm tra throttling và flame graph |
| CPU còn thấp nhưng request chờ lâu | DB/network/lock, pool hoặc hàng đợi nghẽn | Theo dõi pool wait, slow query, trace dependency, thread dump |
| GC pause/heap tăng dần trong soak test | Allocation quá nhiều, memory pressure hoặc leak | Đo allocation/GC, heap sau các chu kỳ GC, kiểm tra RSS và OOM |
| Nhiều `429` hoặc `503` từ gateway/dependency | Rate limit, connection quota hoặc hệ thống phụ thuộc quá tải | Xác định nơi trả mã lỗi qua log/trace và metric gateway/dependency |
| Offered RPS cao nhưng nhiều `dropped_iterations`, backend còn nhàn | Máy phát tải hoặc cấu hình VU không đủ | Đo CPU/network generator, tăng nguồn phát hoặc điều chỉnh VU có kiểm soát |
| Số connection/queue tăng liên tục dù p95 lúc đầu tốt | Tải không bền vững; backlog tích lũy | Kéo dài bước tải/soak test, xem thời gian phục hồi và tốc độ queue tăng |

Khi thấy độ trễ tăng, hãy xác minh thành phần bị bão hòa trước khi tăng số vCPU hoặc thread. Ví dụ tăng `maximumPoolSize` của HikariCP có thể tăng số truy vấn cùng lúc vào RDS và khiến database chậm hơn nếu RDS đã bão hòa.

## 8. Xác định ngưỡng RPS từ kết quả thực nghiệm

Giả sử một ECS chạy Spring Boot với cấu hình cố định. Sau warm-up, nhóm thu được dữ liệu **minh họa** sau (mỗi mức giữ 10 phút, không có dropped iterations):

| RPS phát đến | RPS thành công xấp xỉ | p95 | p99 | Tỷ lệ lỗi | CPU ứng dụng trung bình | Đạt tiêu chí? |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 100 | 100 | 95 ms | 190 ms | 0,0% | 32% | Đạt |
| 150 | 150 | 130 ms | 250 ms | 0,0% | 46% | Đạt |
| 200 | 200 | 210 ms | 440 ms | 0,1% | 61% | Đạt |
| 250 | 249,5 | 320 ms | 710 ms | 0,2% | 76% | Đạt |
| 300 | 295,8 | 480 ms | 1.100 ms | 1,4% | 89% | Không đạt |
| 350 | 341,6 | 1.200 ms | 2.700 ms | 2,4% | 97% | Không đạt |

Theo SLO minh họa (`p95 < 400 ms`, `p99 < 900 ms`, lỗi `< 1%`) và chính sách CPU trung bình `< 85%`, **250 RPS là mức cao nhất đã đo và xác nhận đạt điều kiện**. Không gọi nó là công suất cực đại chính xác: ngưỡng thật có thể nằm giữa `250` và `300 RPS`. Cần đo thêm `275` và `285 RPS`, thử lặp lại, rồi chạy soak test ở mức được chọn. Số ở bảng chỉ để thực hành cách đọc kết quả, **không phải benchmark chính thức của Alibaba Cloud, ECS, Java hay Spring Boot**.

Trong báo cáo, nên phân biệt ba giá trị:

1. **Peak observed throughput:** đỉnh RPS quan sát được, có thể vượt SLO và vì vậy không dùng để sizing.
2. **Validated sustainable capacity (`C_validated`):** RPS thành công cao nhất đã đo ổn định và đạt SLO với workload/cấu hình cụ thể.
3. **Planning capacity (`C_plan`):** công suất quy hoạch sau khi chừa dự phòng cho biến động tải, rolling deployment, nhiễu tài nguyên và sai số đo.

Ví dụ một nhóm chọn hệ số quy hoạch `0,70` theo yêu cầu vận hành của mình:

\[
C_{plan} = C_{validated} \times 0{,}70
= 250 \times 0{,}70 = 175\ \text{req/s/instance}
\]

Nếu đỉnh tải dự báo là `1.600 req/s` với **cùng workload**:

\[
N_{base}=\left\lceil \frac{1600}{175}\right\rceil=10
\]

Nếu còn phải giữ đủ năng lực khi **một instance bị mất**, điều kiện đơn giản là `(N - 1) × 175 ≥ 1600`, suy ra tối thiểu **11 instance**. Đây chỉ là tính toán khởi đầu: load balancer phải phân phối đủ đều, database/cache phải chịu nổi tổng tải, availability zone và ngân sách phải được xem xét. Trong hệ thống đa dạng endpoint, một RPS của API đọc sản phẩm không thể đại diện cho một RPS của mọi giao dịch; cần benchmark bằng workload mix tương ứng.

Khi thử scale từ 1 lên N instance, phải thực hiện **cluster load test** riêng để đo hiệu suất mở rộng, contention trên RDS, giới hạn ALB, cache hot key và network. Khả năng scale tuyến tính chỉ là giả định cần kiểm chứng.

## 9. Những sai lầm thường gặp

- **Công bố RPS tối đa bằng đỉnh giây đơn lẻ:** một đợt burst thành công không chứng minh có thể duy trì liên tục; luôn gắn RPS với SLO và thời lượng.
- **Chỉ nhìn CPU:** CPU thấp vẫn có thể do chờ database, lock, external API hoặc thiếu connection pool; phải ghép metric nhiều lớp.
- **Đo khi auto scaling đang thay đổi số replica:** làm mất ý nghĩa “một instance”. Ghi rõ số replica thực và cô lập mục tiêu.
- **Lạm dụng cache khi test một ID:** tạo kết quả cao nhưng không đại diện cho workload sản xuất; dùng dữ liệu và phân bố ID thực tế.
- **Chỉ dùng số người dùng ảo:** không suy ra RPS khi thiếu think time, latency, mô hình open/closed và nhịp phát tải.
- **Bỏ qua generator:** `dropped_iterations` hoặc generator CPU cao có thể khiến kết luận về backend sai.
- **Tính RPS từ toàn bộ HTTP status:** lỗi 5xx/429 không phải năng lực xử lý nghiệp vụ thành công; phân loại status/timeout rõ ràng.
- **Test quá ngắn:** không bắt được GC, memory leak, backlog, cache eviction hoặc phụ thuộc xuống cấp theo thời gian.
- **Đo ở staging quá khác production:** kích cỡ RDS, cache, TLS, dataset, log/tracing và tài nguyên khác nhau có thể làm kết quả lệch lớn.
- **Nhân thẳng RPS một instance lên số instance:** các hệ thống phụ thuộc dùng chung có thể bão hòa trước khi đạt thông lượng dự kiến.

## 10. Mẫu biên bản báo cáo load test

Người học có thể ghi một báo cáo có khả năng tái lập theo cấu trúc sau:

```text
Thí nghiệm: Single-instance Spring Boot product-detail capacity
Thời gian: <ngày giờ và múi giờ>
Môi trường: <region/zone, ECS type hoặc ACK pod requests/limits>
Build: <commit, JDK, Spring Boot, JVM options>
Dependency: <RDS/cache config, dataset, cache state>
Đường truy cập: <direct/ALB, số backend=1, TLS/network>
Workload: <endpoint hoặc tỷ trọng API, payload, token, retry, think time>
SLO: p95 < ... ms; p99 < ... ms; error < ...%; duration ... phút
Generator: <PTS/k6 version, region, loại arrival model, VU, dropped requests>

Từng mức tải:
  - offered RPS, successful RPS, error breakdown
  - p50/p95/p99, timeout, dropped iterations
  - CPU/RAM/GC/pool/queue và metric dependency tại cùng thời điểm

Kết luận:
  - C_validated: ... req/s, được xác nhận tại ... phút và ... lần chạy
  - Khoảng ngưỡng chưa xác định: ... đến ... req/s
  - C_plan: ... req/s/instance, hệ số dự phòng và lý do
  - Điểm nghẽn, thay đổi cấu hình, rủi ro còn lại
  - Link dashboard, kết quả thô, script và phiên bản cấu hình
```

### Tiêu chí hoàn thành bài thực hành

Bài đo đạt yêu cầu khi: (1) xác nhận chỉ một instance nhận tải; (2) có kịch bản tải và dữ liệu đã mô tả; (3) có SLO và thời lượng rõ ràng; (4) thu đủ latency, throughput, lỗi và metric ứng dụng/hạ tầng/dependency; (5) chứng minh generator không làm sai số liệu; (6) chọn mức RPS bền vững bằng số đo, có bước đo sát ngưỡng; và (7) đưa ra phép tính sizing cùng giả định phải thử lại khi scale.

## 11. Câu hỏi tự kiểm tra

1. Vì sao `p95` và `p99` có thể tăng mạnh dù latency trung bình tăng ít? Điều này ảnh hưởng thế nào tới trải nghiệm người dùng?
2. Khi máy phát cố gắng gửi `300 req/s` nhưng có nhiều `dropped_iterations`, bạn cần xác minh điều gì trước khi kết luận backend đạt hay không đạt `300 RPS`?
3. Một instance có CPU 45% nhưng p99 vượt SLO và connection pool chờ dài. Bạn sẽ kiểm tra metric nào tiếp theo?
4. Vì sao kết quả benchmark một API GET có cache không đủ để sizing toàn bộ ứng dụng có giao dịch ghi?
5. Nếu mỗi instance có `C_plan = 175 req/s`, tải đỉnh `1.600 req/s` và cần chịu mất một instance, phép tính tối thiểu cho N là gì? Những dependency nào có thể làm phép tính sai khi scale thật?

**Kết luận thực hành:** Năng lực phục vụ của một instance Java phải được định nghĩa bằng **mức tải duy trì đã được kiểm chứng đáp ứng SLO trong điều kiện nêu rõ**, kèm giới hạn của công cụ phát tải và hệ thống phụ thuộc. Trên Alibaba Cloud, kết hợp PTS hoặc k6 với quan sát ứng dụng, ECS/ACK, RDS và ARMS/CloudMonitor/SLS giúp chuyển kết quả load test thành quyết định sizing có thể giải thích, lặp lại và kiểm chứng.
