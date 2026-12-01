# Thời gian chờ dependency và khả năng tự phục hồi kết nối

Một container có thể khởi động trước khi database, message broker hoặc dịch vụ HTTP mà nó phụ thuộc sẵn sàng nhận yêu cầu. Ngay cả khi tất cả dependency đã hoạt động lúc ứng dụng bắt đầu, kết nối vẫn có thể bị ngắt sau đó do restart, deploy, DNS thay đổi, network gián đoạn hoặc giới hạn tài nguyên. Ứng dụng cần biết chờ đúng cách, thiết lập timeout và tự phục hồi kết nối khi lỗi có thể khắc phục.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu image, runtime, network và vòng đời triển khai container. Bài học này tập trung vào quan hệ phụ thuộc giữa các service, readiness khi khởi động, retry có kiểm soát, reconnect trong lúc chạy và cách kết hợp hành vi của ứng dụng với Docker Compose để hệ thống phục hồi ổn định.

## 1. Dependency có thể chưa sẵn sàng khi container khởi động

Trong một ứng dụng nhiều service, API có thể phụ thuộc database, worker phụ thuộc message broker, còn frontend phụ thuộc API. Docker có thể tạo và start các container theo thứ tự, nhưng trạng thái container running chỉ cho biết tiến trình chính đã được khởi chạy. Nó không chứng minh dịch vụ bên trong đã sẵn sàng phục vụ request.

Ví dụ:

- Database container đã chạy nhưng đang khôi phục dữ liệu hoặc replay WAL.
- Broker đã mở process nhưng chưa bind xong listener hoặc chưa tạo xong metadata.
- API đã mở cổng nhưng chưa hoàn tất migration hoặc warm-up cache.
- Service discovery trả về địa chỉ mới trong khi client còn giữ IP cũ.
- Dependency đang hoạt động nhưng từ chối kết nối tạm thời vì đạt giới hạn connection.

Vì vậy, cần phân biệt ba trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Process started | Tiến trình trong container đã chạy |
| Service ready | Dependency có thể xử lý loại request mà client cần |
| Application healthy | Ứng dụng đáp ứng các điều kiện sức khỏe đã định nghĩa |

Không nên dùng một tín hiệu duy nhất để đại diện cho cả ba trạng thái.

## 2. Startup order không đồng nghĩa readiness

Docker Compose có thể sắp xếp thứ tự tạo service qua depends_on. Cấu hình dạng ngắn:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db

  db:
    image: postgres:16
~~~

Cấu hình này thể hiện quan hệ phụ thuộc và thứ tự khởi động. Nó không mặc định chờ PostgreSQL hoàn tất khởi tạo hoặc chấp nhận kết nối trước khi API chạy.

Nếu ứng dụng cần chờ dependency đạt trạng thái healthy, định nghĩa healthcheck cho dependency và dùng điều kiện service_healthy:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
    environment:
      DB_HOST: db
      DB_PORT: "5432"

  db:
    image: postgres:16
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local-lab-password
      POSTGRES_DB: appdb
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s
~~~

Healthcheck kiểm tra khả năng sẵn sàng theo điều kiện đã chọn. Với PostgreSQL, pg_isready cho biết server đang nhận kết nối hay chưa; nó không xác nhận toàn bộ schema, quyền truy cập hoặc truy vấn nghiệp vụ của API đều hoạt động.

Compose hỗ trợ các điều kiện dependency thường gặp:

| Điều kiện | Ý nghĩa |
|---|---|
| service_started | Dependency đã được start |
| service_healthy | Dependency có trạng thái healthy theo healthcheck |
| service_completed_successfully | Dependency one-off đã kết thúc với exit code thành công |

Điều kiện và hành vi chi tiết phụ thuộc phiên bản Docker Compose. Dùng docker compose config để kiểm tra cấu hình đã được phân tích.

## 3. Healthcheck đo điều gì?

Healthcheck là phép kiểm tra định kỳ được runtime thực hiện để cập nhật trạng thái health của container. Ví dụ:

~~~dockerfile
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=3 \
  CMD curl --fail http://127.0.0.1:8080/health/ready || exit 1
~~~

Image phải có binary curl thì probe trên mới chạy được. Với image tối giản, dùng công cụ healthcheck đã có, thêm probe phù hợp trong quá trình build hoặc gọi trực tiếp chương trình kiểm tra của ứng dụng. Nếu lệnh healthcheck không tồn tại, container có thể bị đánh dấu unhealthy dù server vẫn hoạt động.

Hoặc cấu hình trong Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    healthcheck:
      test: ["CMD", "curl", "--fail", "http://127.0.0.1:8080/health/ready"]
      interval: 10s
      timeout: 3s
      start_period: 20s
      retries: 3
~~~

Ví dụ Compose cũng yêu cầu curl có trong image API. Chọn probe phù hợp với image thực tế và đặt timeout ngắn hơn khoảng thời gian healthcheck.

Một health endpoint nên phân biệt:

- **Liveness:** tiến trình còn hoạt động và không bị treo không thể phục hồi.
- **Readiness:** ứng dụng có thể nhận request mới và xử lý dependency cần thiết.
- **Startup:** ứng dụng đã hoàn tất giai đoạn khởi tạo dài hay chưa.

Docker healthcheck chủ yếu cung cấp trạng thái healthy/unhealthy. Việc phân chia endpoint và quyết định restart/traffic routing là trách nhiệm của ứng dụng hoặc nền tảng triển khai. Docker Engine không tự động ngừng gửi traffic từ mọi client khi health status chuyển unhealthy.

Không đưa mọi dependency tùy chọn vào liveness check. Nếu database tạm gián đoạn, liveness của API có thể vẫn tốt; readiness có thể chuyển không sẵn sàng trong khi ứng dụng tiếp tục retry kết nối.

## 4. Vì sao ứng dụng vẫn phải tự retry?

depends_on và healthcheck hỗ trợ startup, nhưng không giải quyết mọi lỗi xảy ra sau khi hệ thống đã chạy:

- Database restart trong lúc API đang xử lý request.
- Broker failover sang node khác.
- Container dependency được recreate và nhận IP mới.
- Network bridge hoặc host gặp gián đoạn ngắn.
- Connection pool giữ socket đã bị peer đóng.
- Server từ chối connection tạm thời do đạt giới hạn.

Ứng dụng phải xử lý lỗi kết nối ở cả hai thời điểm: trước khi sẵn sàng và trong khi đang phục vụ request. Nếu chỉ chờ dependency một lần lúc startup, lần mất kết nối tiếp theo vẫn có thể làm ứng dụng lỗi liên tục.

## 5. Phân loại lỗi trước khi retry

Không phải lỗi nào cũng có thể khắc phục bằng cách thử lại. Cần phân biệt lỗi tạm thời với lỗi cấu hình hoặc nghiệp vụ:

| Loại lỗi | Ví dụ | Hành động |
|---|---|---|
| Dependency chưa sẵn sàng | Connection refused trong lúc database khởi động | Retry có backoff trong thời hạn cho phép |
| Network tạm gián đoạn | Timeout, reset connection | Đóng socket lỗi và reconnect |
| DNS/service endpoint thay đổi | IP cũ không còn route | Resolve lại service name và tạo connection mới |
| Server quá tải | Too many connections, HTTP 503 | Backoff, giới hạn concurrency và retry có điều kiện |
| Authentication sai | Password hoặc token không hợp lệ | Không retry liên tục; sửa secret/config |
| Schema hoặc migration không tương thích | Table/column chưa tồn tại hoặc migration lỗi | Dừng startup hoặc báo lỗi cần can thiệp |
| Request không hợp lệ | HTTP 400 hoặc validation error | Không retry cùng request không thay đổi |
| Operation có kết quả không rõ | Client timeout sau khi server có thể đã commit | Kiểm tra idempotency trước khi gửi lại |

Retry mù quáng có thể che giấu lỗi cấu hình, tạo tải lớn hơn hoặc thực hiện một thao tác ghi nhiều lần. Chỉ retry những lỗi được xác định là transient.

## 6. Thiết lập timeout ở nhiều lớp

Một request tới dependency có thể gồm nhiều giai đoạn:

1. DNS resolution.
2. Thiết lập TCP connection.
3. TLS handshake nếu có.
4. Gửi request hoặc câu lệnh.
5. Chờ response.
6. Đọc và xử lý dữ liệu trả về.

Đặt timeout phù hợp cho từng giai đoạn hoặc dùng deadline tổng cho toàn operation. Một request không nên chờ vô hạn chỉ vì socket vẫn mở.

| Timeout | Giới hạn điều gì? |
|---|---|
| DNS timeout | Thời gian phân giải hostname |
| Connect timeout | Thời gian thiết lập kết nối |
| TLS handshake timeout | Thời gian hoàn tất TLS |
| Read/response timeout | Thời gian chờ dữ liệu phản hồi |
| Pool acquisition timeout | Thời gian chờ lấy connection từ pool |
| Request deadline | Tổng thời gian tối đa cho một operation |

Ví dụ cấu hình minh họa cho HTTP client:

~~~text
connect_timeout = 2 seconds
response_timeout = 5 seconds
request_deadline = 8 seconds
~~~

Các giá trị chỉ là ví dụ. Chọn timeout dựa trên latency bình thường, SLO, thời gian xử lý của dependency và ngân sách request của ứng dụng.

Nếu mỗi lần retry đều bắt đầu một timeout mới mà không có deadline tổng, một request có thể kéo dài lâu hơn giới hạn mà caller mong đợi. Truyền deadline hoặc remaining time qua các lớp để tránh việc retry vượt ngân sách.

## 7. Exponential backoff và jitter

Khi dependency không sẵn sàng, retry liên tục mỗi vài mili giây sẽ tạo connection storm. Exponential backoff tăng dần thời gian chờ giữa các lần thử:

\[
d_n = \min(d_{max}, d_{base} \times 2^n)
\]

Trong đó:

- \(d_{base}\): thời gian chờ ban đầu.
- \(n\): số lần retry đã thực hiện.
- \(d_{max}\): giới hạn thời gian chờ tối đa.

Nhiều instance khởi động cùng lúc có thể retry ở cùng nhịp. Thêm jitter ngẫu nhiên để phân tán thời điểm kết nối:

\[
d_n = U(0,\min(d_{max}, d_{base} \times 2^n))
\]

U(a,b) là giá trị ngẫu nhiên trong khoảng từ a tới b. Đây là full jitter; một số thư viện dùng equal jitter hoặc decorrelated jitter.

Ví dụ lịch chờ minh họa:

| Lần thử | Backoff tối đa trước jitter |
|---:|---:|
| 1 | 250 ms |
| 2 | 500 ms |
| 3 | 1 s |
| 4 | 2 s |
| 5 trở đi | Tối đa 5 s |

Backoff phải có giới hạn và cần theo dõi số lần retry. Với startup, có thể đặt tổng thời gian chờ tối đa rồi báo lỗi để hệ thống điều phối quyết định restart. Với kết nối nền dài hạn, có thể tiếp tục retry theo chu kỳ có giới hạn tốc độ, kèm cảnh báo khi vượt ngưỡng.

## 8. Ví dụ thuật toán chờ dependency khi startup

Đoạn Python dưới đây minh họa cách retry kết nối trong một deadline tổng. Hàm open_dependency_connection đại diện cho client thực tế và phải ném ra các exception transient đã xác định:

~~~python
import random
import time

def connect_with_retry(open_dependency_connection,
                       total_timeout=60.0,
                       base_delay=0.25,
                       max_delay=5.0):
    deadline = time.monotonic() + total_timeout
    attempt = 0

    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("dependency did not become ready")

        try:
            # Client cần có connect timeout nhỏ hơn remaining.
            return open_dependency_connection(timeout=remaining)
        except TransientDependencyError:
            attempt += 1
            ceiling = min(max_delay, base_delay * (2 ** (attempt - 1)))
            delay = random.uniform(0, ceiling)
            time.sleep(min(delay, max(0, deadline - time.monotonic())))
~~~

TransientDependencyError là placeholder cho exception của driver cụ thể. Không bắt mọi Exception rồi retry, vì lỗi lập trình, cấu hình hoặc authentication có thể không bao giờ tự hết.

Trong triển khai thật, cần:

- Giới hạn connect timeout của driver để một lần thử không chiếm hết deadline.
- Ghi log attempt, elapsed time và loại lỗi nhưng không ghi secret.
- Phân loại lỗi theo thư viện database/HTTP client.
- Đặt giới hạn CPU/thread để startup retry không tạo quá nhiều worker.
- Kết thúc tiến trình với mã lỗi rõ ràng nếu dependency không thể sẵn sàng trong startup budget.

## 9. Restart policy không thay thế retry trong ứng dụng

Docker restart policy điều khiển việc Docker khởi động lại container khi tiến trình chính thoát theo điều kiện tương ứng:

~~~bash
docker run -d --restart unless-stopped example/api:1.0
~~~

Các policy phổ biến:

| Policy | Hành vi khái quát |
|---|---|
| no | Không tự restart |
| on-failure | Restart khi tiến trình thoát với mã lỗi khác 0, có thể giới hạn số lần |
| always | Restart khi container dừng, trừ khi bị stop thủ công theo semantics của Docker |
| unless-stopped | Tương tự always nhưng tôn trọng trạng thái stop thủ công |

Restart policy chỉ quan sát vòng đời tiến trình container. Container unhealthy nhưng process vẫn chạy không đồng nghĩa Docker tự restart nó. Healthcheck cập nhật health status; không phải cơ chế retry dependency hay tự sửa kết nối.

Có thể dùng restart policy như lớp phục hồi khi ứng dụng không thể hoàn tất startup trong thời hạn và chủ động thoát với lỗi. Tuy nhiên, nếu dependency ngừng hoạt động ngắn trong runtime, ứng dụng nên tự reconnect mà không nhất thiết phải thoát toàn bộ process.

## 10. Kết hợp healthcheck, depends_on và restart policy

Ví dụ Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      STARTUP_DEPENDENCY_TIMEOUT: "60"
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "--fail", "http://127.0.0.1:8080/health/ready"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 20s

  db:
    image: postgres:16
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local-lab-password
      POSTGRES_DB: appdb
    volumes:
      - db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

volumes:
  db-data:
~~~

API vẫn phải có logic retry/reconnect bên trong. depends_on chờ readiness trong quá trình Compose tạo service, nhưng không liên tục điều phối lại thứ tự startup mỗi khi database restart về sau.

Healthcheck API cũng cần được thiết kế để phản ánh readiness theo mục tiêu. Nếu endpoint readiness trả unhealthy khi database tạm ngắt, trạng thái sẽ giúp quan sát nhưng không tự bảo đảm traffic bị chặn hoặc container được restart.

## 11. Reconnect khi dependency ngắt trong runtime

Khi một kết nối đang hoạt động bị lỗi:

1. Đánh dấu connection hiện tại không còn tin cậy.
2. Đóng socket hoặc trả connection lỗi về cơ chế quản lý pool theo hướng loại bỏ.
3. Phân loại lỗi để biết có thể retry không.
4. Resolve lại hostname/service name khi cần.
5. Thiết lập connection mới với timeout và backoff.
6. Xác thực connection mới trước khi đưa vào pool.
7. Khôi phục xử lý request hoặc đưa request thất bại vào retry path an toàn.

Không tiếp tục dùng socket đã nhận EOF, reset hoặc fatal protocol error. Với connection pool, cần kiểm tra cơ chế validation, idle timeout và max lifetime để giảm khả năng cấp lại socket đã stale.

Khi dependency container được recreate, IP nội bộ có thể thay đổi. Client nên dùng service DNS name ổn định như db hoặc broker thay vì hard-code container IP. Sau lỗi, client phải có khả năng phân giải lại hostname và mở socket mới.

## 12. DNS và service discovery

Trên user-defined Docker network hoặc Compose network, service name được Docker DNS phân giải tới địa chỉ container phù hợp. Container có thể nhận IP mới sau recreate trong khi service name vẫn giữ nguyên.

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    networks: [app-net]
  db:
    image: postgres:16
    networks: [app-net]

networks:
  app-net:
~~~

API kết nối tới hostname db, không lưu IP hiện tại của database trong cấu hình. Tuy nhiên, một số runtime hoặc connection pool có thể cache DNS lâu hơn dự kiến. Khi reconnect, xác định client có thực hiện lookup mới hay không và giới hạn thời gian cache DNS phù hợp.

DNS thành công chỉ chứng minh hostname phân giải được. Nó không chứng minh port mở, TLS hợp lệ, authentication thành công hoặc dependency đã sẵn sàng.

## 13. Connection pool và kết nối stale

Database và HTTP client thường dùng connection pool để tái sử dụng socket. Pool giúp giảm chi phí handshake nhưng có thể giữ kết nối đã bị server, proxy hoặc network đóng.

Các thiết lập quan trọng:

| Thiết lập | Mục đích |
|---|---|
| Maximum pool size | Giới hạn số connection đồng thời |
| Minimum idle | Duy trì số connection nhàn rỗi tối thiểu |
| Connection acquisition timeout | Giới hạn thời gian chờ connection từ pool |
| Idle timeout | Loại bỏ connection không hoạt động quá lâu |
| Max lifetime | Tái tạo connection trước khi đạt tuổi tối đa |
| Validation/keepalive | Phát hiện connection không còn sử dụng được theo cơ chế driver |

Đặt pool size theo giới hạn database và tổng số replica. Ví dụ 10 replica, mỗi replica pool tối đa 30 connection có thể tạo ra nhu cầu tới 300 connection, chưa tính migration, monitoring và tác vụ quản trị.

Không bật keepalive hoặc validation với tần suất quá cao mà không tính tổng tải. Health query liên tục từ nhiều instance có thể tạo thêm áp lực lên dependency.

## 14. Retry request và tính idempotent

Retry kết nối không giống retry một thao tác nghiệp vụ. Nếu client gửi lệnh tạo đơn hàng, server đã commit nhưng response bị mất, gửi lại cùng request có thể tạo đơn hàng thứ hai.

Một thao tác idempotent cho kết quả tương đương khi được thực hiện nhiều lần với cùng đầu vào và cùng ngữ cảnh. Ví dụ GET thường được thiết kế idempotent; POST tạo tài nguyên thường không tự động idempotent.

Với operation có side effect:

- Dùng idempotency key hoặc request ID duy nhất.
- Lưu kết quả xử lý theo key ở phía server.
- Thiết kế transaction và deduplication.
- Chỉ retry khi biết request chưa được thực hiện hoặc server bảo đảm xử lý idempotent.
- Không tự động retry mọi HTTP POST sau timeout.

Nếu không xác định được server đã xử lý request hay chưa, trạng thái phải được coi là ambiguous. Tra cứu theo operation ID hoặc idempotency key trước khi gửi lại.

## 15. Circuit breaker và bulkhead

Retry hữu ích với lỗi transient nhưng có thể làm dependency quá tải nặng hơn. Circuit breaker tạm ngừng gửi request khi tỷ lệ lỗi vượt ngưỡng:

- **Closed:** cho phép request đi qua và đo kết quả.
- **Open:** từ chối nhanh hoặc dùng fallback trong thời gian chờ.
- **Half-open:** cho phép một số request thử để xác định dependency đã hồi phục chưa.

Circuit breaker cần giới hạn số probe, có thời gian reset và metrics để quan sát. Không đặt ngưỡng quá nhạy khiến breaker mở liên tục khi có vài lỗi ngắn.

Bulkhead giới hạn tài nguyên dành cho từng dependency hoặc nhóm request. Ví dụ database pool và HTTP client pool có quota riêng để một dependency chậm không chiếm toàn bộ thread hoặc connection của ứng dụng.

Kết hợp timeout, retry, circuit breaker và bulkhead giúp giới hạn thời gian cũng như phạm vi ảnh hưởng khi dependency gặp sự cố.

## 16. Retry storm và giới hạn tải

Giả sử 100 replica cùng mất kết nối database. Nếu mỗi replica retry 10 lần/giây, database có thể nhận hàng nghìn connection attempt trong một khoảng ngắn khi đang phục hồi.

Giảm nguy cơ bằng:

- Exponential backoff có jitter.
- Giới hạn số lần thử đồng thời.
- Giới hạn pool và connection creation rate.
- Circuit breaker khi dependency liên tục lỗi.
- Retry budget theo request hoặc theo thời gian.
- Phân tán rollout và startup để tránh tất cả replica cùng reconnect.
- Theo dõi số connection attempt, lỗi và thời gian phục hồi.

Không retry ở mọi lớp cùng lúc. Nếu HTTP client retry 3 lần, service layer retry 3 lần và gateway retry 3 lần, một request có thể tạo tới 27 lần gọi downstream. Chọn một lớp chịu trách nhiệm retry cho mỗi loại operation và truyền deadline nhất quán.

## 17. Graceful shutdown và tái kết nối

Khi Docker dừng hoặc recreate container, runtime thường gửi SIGTERM trước và sau thời gian grace period có thể gửi SIGKILL. Ứng dụng nên:

1. Ngừng nhận request mới.
2. Đánh dấu readiness không còn sẵn sàng.
3. Hoàn tất hoặc hủy request đang xử lý theo deadline.
4. Đóng connection pool và client session.
5. Flush log/telemetry.
6. Thoát trước khi hết stop grace period.

Compose có thể đặt thời gian chờ:

~~~yaml
services:
  api:
    image: example/api:1.0
    stop_grace_period: 30s
~~~

Ứng dụng cần xử lý SIGTERM đúng cách. Nếu không, Docker có thể buộc kết thúc tiến trình và làm mất request đang xử lý hoặc trạng thái chưa flush.

Khi container được tạo lại, tiến trình mới khởi động và thiết lập connection mới. Không nên cố giữ socket qua vòng đời container hoặc lưu IP dependency cũ vào file cấu hình lâu dài.

## 18. Dependency tùy chọn và dependency bắt buộc

Không phải dependency nào cũng cần chặn startup:

| Dependency | Chính sách có thể phù hợp |
|---|---|
| Database chính để xử lý request | Bắt buộc readiness trước khi nhận traffic; retry/reconnect khi runtime |
| Message broker cho worker | Worker có thể chờ kết nối trước khi nhận job |
| Cache có thể fallback | Ứng dụng có thể chạy degraded mode khi cache mất |
| Metrics exporter | Thường không nên chặn ứng dụng phục vụ request |
| Dịch vụ email không đồng bộ | Có thể đưa công việc vào queue/outbox và xử lý lại sau |
| Dịch vụ cấu hình/secret bắt buộc | Cần xác thực cấu hình trước khi phục vụ |

Xác định dependency theo luồng nghiệp vụ. Nếu API vẫn phục vụ health/info endpoint khi cache mất nhưng không thể ghi đơn hàng khi database mất, readiness nên phản ánh đúng năng lực cần thiết của service thay vì đánh dấu mọi dependency là bắt buộc.

## 19. Observability cho startup wait và reconnect

Để biết ứng dụng đang chờ hay đang lỗi, ghi nhận:

- Dependency name và operation.
- Attempt count và elapsed time.
- Loại lỗi: timeout, refused, reset, DNS, authentication.
- Backoff delay và trạng thái circuit breaker.
- Pool active/idle/pending connections.
- Thời gian từ process start tới readiness.
- Thời gian dependency phục hồi tới khi request thành công.
- Số request bị retry, bỏ hoặc thất bại cuối cùng.

Metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| dependency_connect_attempts_total | Tổng lần thử kết nối |
| dependency_connect_failures_total | Tổng kết nối thất bại |
| dependency_reconnect_duration_seconds | Thời gian phục hồi kết nối |
| dependency_pool_active | Số connection đang dùng |
| dependency_pool_pending | Số caller chờ connection |
| dependency_circuit_state | Trạng thái circuit breaker |
| application_ready | Trạng thái readiness |

Tên metric là gợi ý; chuẩn hóa theo hệ thống telemetry của tổ chức. Tránh label có cardinality cao như request ID hoặc user ID trên metric.

Log cần có correlation ID khi xử lý request và không ghi password, token hoặc connection string chứa secret.

## 20. Thực hành Compose: chờ database sẵn sàng

Tạo file Compose với API và PostgreSQL:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_CONNECT_TIMEOUT: "2"
      DB_STARTUP_TIMEOUT: "60"
    depends_on:
      db:
        condition: service_healthy
    restart: on-failure

  db:
    image: postgres:16
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: lab-password
      POSTGRES_DB: appdb
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s
~~~

Các biến DB_* chỉ là ví dụ; image API phải hỗ trợ chúng và thực hiện retry theo deadline. Trong môi trường thật, không đặt password trực tiếp trong file Compose được commit; dùng secret management phù hợp.

Kiểm tra cấu hình:

~~~bash
docker compose config
~~~

Khởi động:

~~~bash
docker compose up -d
~~~

Theo dõi trạng thái:

~~~bash
docker compose ps
docker compose logs --follow api db
~~~

Quan sát health:

~~~bash
docker inspect --format '{{.State.Health.Status}}' "$(docker compose ps -q db)"
~~~

Lệnh command substitution trên dùng Bash/POSIX shell. Trong PowerShell, lấy container ID bằng lệnh docker compose ps -q db rồi truyền kết quả vào docker inspect theo cú pháp PowerShell.

## 21. Thực hành reconnect sau khi dependency restart

Với môi trường lab, có thể restart database:

~~~bash
docker compose restart db
~~~

Quan sát:

- API có ghi nhận lỗi kết nối tạm thời không?
- Request đang xử lý thất bại hay được retry an toàn?
- Connection pool loại bỏ socket cũ và tạo connection mới không?
- API có phân giải lại hostname db không?
- Thời gian phục hồi có nằm trong mục tiêu dịch vụ không?
- Có tạo retry storm hoặc quá nhiều connection mới không?

Kiểm tra log:

~~~bash
docker compose logs --since 5m api
docker compose logs --since 5m db
~~~

Restart database là bài thử đơn giản. Có thể thử thêm network interruption trong môi trường lab riêng, nhưng không gây gián đoạn trên host hoặc project đang phục vụ người dùng.

## 22. Kiểm chứng timeout và backoff

Tạo một dependency lab chưa sẵn sàng hoặc dùng một hostname/port thử nghiệm không có listener. Xác minh ứng dụng:

1. Có connect timeout hữu hạn.
2. Không retry dồn dập.
3. Backoff tăng dần và có jitter.
4. Startup deadline được tôn trọng.
5. Lỗi authentication/config không bị retry vô hạn.
6. Log không chứa secret.
7. Khi dependency trở lại, ứng dụng có thể kết nối thành công.

Ghi lại timeline:

| Thời điểm | Sự kiện | Kết quả mong đợi |
|---|---|---|
| T0 | API bắt đầu | Readiness chưa đạt |
| T0 + ngắn | Kết nối đầu tiên thất bại | Ghi nhận lỗi transient |
| Các lần tiếp theo | Retry theo backoff/jitter | Không tạo burst |
| Dependency ready | Kết nối thành công | Pool được khởi tạo |
| Sau khi ready | Dependency restart | Client loại socket lỗi và reconnect |
| Dependency phục hồi | Kết nối mới thành công | Request mới xử lý bình thường |

## 23. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ dùng depends_on dạng ngắn | API có thể start trước khi DB ready | Healthcheck và service_healthy nếu phù hợp |
| Nghĩ healthcheck unhealthy sẽ tự restart container | Process vẫn chạy dù health status unhealthy | Ứng dụng tự phục hồi hoặc orchestration policy rõ ràng |
| Retry liên tục không delay | Connection storm và tăng tải dependency | Exponential backoff + jitter |
| Retry vô hạn lỗi authentication | Che giấu cấu hình sai và tạo log/tải lớn | Phân loại lỗi, fail fast với lỗi permanent |
| Không có connect/read timeout | Request hoặc startup treo vô hạn | Timeout từng lớp và deadline tổng |
| Giữ socket sau connection reset | Các request tiếp theo tiếp tục lỗi | Loại connection lỗi và reconnect |
| Hard-code container IP | Hỏng sau khi dependency recreate | Dùng service DNS name và resolve lại |
| Retry POST không idempotent | Ghi dữ liệu trùng | Idempotency key/deduplication |
| Mỗi tầng đều retry | Số lần gọi downstream nhân lên | Chọn một retry owner và budget |
| Pool quá lớn trên nhiều replica | Database cạn connection | Tính tổng pool capacity và giới hạn |
| Readiness phụ thuộc mọi dịch vụ tùy chọn | Ứng dụng bị loại khỏi traffic không cần thiết | Xác định dependency bắt buộc theo nghiệp vụ |

## 24. Quy trình thiết kế khả năng tự phục hồi

1. Liệt kê dependency và phân loại bắt buộc/tùy chọn.
2. Xác định tín hiệu readiness cho từng dependency.
3. Đặt healthcheck có timeout và start period phù hợp.
4. Dùng Compose dependency condition cho startup khi cần.
5. Thiết lập connect/read timeout và request deadline trong client.
6. Retry lỗi transient với exponential backoff, jitter và retry budget.
7. Reconnect sau khi socket lỗi; resolve lại service DNS khi cần.
8. Quản lý connection pool, circuit breaker và bulkhead.
9. Bảo đảm operation có side effect được bảo vệ bằng idempotency.
10. Xử lý SIGTERM và đóng pool khi shutdown.
11. Theo dõi startup time, retry, pool và thời gian phục hồi.
12. Thử dependency restart, network interruption và recovery trong môi trường kiểm thử.

## 25. Checklist triển khai

- [ ] Dependency được liệt kê và phân loại bắt buộc/tùy chọn.
- [ ] Startup order không bị nhầm với readiness.
- [ ] Healthcheck kiểm tra đúng khả năng cần thiết.
- [ ] Compose dùng service_healthy hoặc service_completed_successfully khi phù hợp.
- [ ] Ứng dụng có startup deadline và connect timeout.
- [ ] Retry chỉ áp dụng cho lỗi transient.
- [ ] Backoff có giới hạn và jitter.
- [ ] Runtime reconnect loại bỏ socket lỗi và resolve lại hostname.
- [ ] Connection pool được giới hạn theo tổng replica.
- [ ] Request retry có idempotency hoặc cơ chế xác định kết quả.
- [ ] Circuit breaker/bulkhead được dùng khi phù hợp.
- [ ] Restart policy không bị xem là thay thế reconnect.
- [ ] SIGTERM được xử lý và connection pool được đóng an toàn.
- [ ] Metric/log cho biết attempt, lỗi, readiness và recovery time.
- [ ] Đã kiểm thử dependency restart và network interruption.

## 26. Ghi nhớ

- Container running không đồng nghĩa dependency đã ready.
- Compose depends_on dạng ngắn sắp xếp startup nhưng không chờ service readiness.
- Healthcheck và service_healthy hỗ trợ startup; chúng không tự sửa kết nối runtime.
- Restart policy phản ứng với vòng đời process, không tự restart container chỉ vì health status unhealthy.
- Timeout phải bao phủ connect, response, pool acquisition và deadline tổng.
- Exponential backoff có jitter giảm retry storm khi nhiều replica cùng phục hồi.
- Chỉ retry lỗi transient; authentication/configuration và lỗi nghiệp vụ cần được xử lý riêng.
- Khi connection bị reset, loại socket lỗi, resolve lại service name và tạo kết nối mới.
- Connection pool cần giới hạn, validation và lifetime phù hợp.
- Retry operation có side effect cần idempotency để tránh xử lý trùng.
- Circuit breaker và bulkhead giúp ngăn dependency lỗi lan rộng.
- Graceful shutdown cần dừng nhận request mới và đóng connection pool trước khi process thoát.
- Quan sát retry count, readiness và recovery time để đánh giá khả năng tự phục hồi.

Khả năng tự phục hồi không đến từ một tùy chọn Docker đơn lẻ. Nó là kết quả của readiness đúng, timeout hữu hạn, retry có giới hạn, reconnect an toàn, quản lý pool và tín hiệu vận hành rõ ràng. Khi ứng dụng và runtime phối hợp theo các nguyên tắc này, hệ thống có thể chịu được dependency khởi động chậm hoặc gián đoạn ngắn mà không tạo thêm tải và lỗi dây chuyền.
