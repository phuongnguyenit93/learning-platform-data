# Phân biệt tiến trình còn sống, ứng dụng sẵn sàng và dependency hoạt động

Trong chương **Quan sát trạng thái, log và dấu vết vận hành**, bài học này giải thích ba trạng thái thường bị nhầm lẫn khi giám sát container: tiến trình còn sống, ứng dụng sẵn sàng nhận công việc và các dependency mà ứng dụng cần đang hoạt động. Phân biệt đúng ba trạng thái giúp thiết kế health check có ý nghĩa, tránh restart không cần thiết và phát hiện lỗi đúng lớp.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Quan sát trạng thái là một phần của vòng đời container: runtime cho biết tiến trình có đang chạy, health check cung cấp tín hiệu về tình trạng ứng dụng và các phép kiểm tra dependency cho biết những dịch vụ phụ thuộc có đáp ứng nhu cầu hiện tại hay không.

## 1. Ba câu hỏi khác nhau khi kiểm tra một container

Khi một container hiển thị trạng thái `Up`, điều đó chủ yếu cho biết container có tiến trình chính còn chạy theo góc nhìn của Docker. Nó không bảo đảm ứng dụng đã hoàn tất khởi tạo, đang nhận request hoặc kết nối được đến database.

Ba câu hỏi cần được tách riêng:

1. **Liveness – tiến trình/ứng dụng còn sống không?** Ứng dụng có bị treo, deadlock hoặc rơi vào trạng thái không thể tự phục hồi không?
2. **Readiness – ứng dụng đã sẵn sàng nhận công việc chưa?** Nó đã khởi tạo xong, nạp cấu hình và có thể xử lý request theo hợp đồng dịch vụ chưa?
3. **Dependency health – dependency có hoạt động theo yêu cầu không?** Database, cache, message broker hoặc dịch vụ ngoài có thể đáp ứng thao tác mà ứng dụng cần không?

Các trạng thái này liên quan nhưng không thay thế nhau. Database có thể tạm thời không truy cập được trong khi process API vẫn sống và có thể phục hồi. API có thể mở cổng TCP nhưng chưa nạp xong schema hoặc cache nên chưa sẵn sàng nhận request nghiệp vụ.

| Trạng thái | Câu hỏi | Tín hiệu thường dùng | Hành động phù hợp |
|---|---|---|---|
| Process running | PID 1/container process còn tồn tại? | Container state, process exit, runtime events | Theo dõi vòng đời process và exit code |
| Liveness | Ứng dụng có còn tiến triển và tự phục hồi được? | Endpoint hoặc probe nhẹ kiểm tra trạng thái nội bộ | Cảnh báo hoặc restart theo chính sách orchestrator khi thật sự không thể phục hồi |
| Readiness | Ứng dụng có thể nhận request mới ngay bây giờ? | Endpoint kiểm tra trạng thái khởi tạo và điều kiện phục vụ | Thêm/bỏ instance khỏi traffic hoặc queue consumer |
| Dependency health | Dịch vụ phụ thuộc có đáp ứng thao tác cần thiết? | Kết nối, query/ping có timeout, broker check | Retry, backoff, circuit breaker, cảnh báo hoặc giảm chức năng |

```mermaid
flowchart TD
    P[Container process còn chạy?]
    L[Ứng dụng còn tiến triển?]
    R[Ứng dụng sẵn sàng nhận traffic?]
    D[Dependency cần thiết có đáp ứng?]
    P -->|Có| L
    P -->|Không| STOP[Process đã kết thúc]
    L -->|Không| LIVEFAIL[Liveness failure]
    L -->|Có| R
    R -->|Chưa| NOTREADY[Chưa nhận traffic mới]
    R -->|Có| D
    D -->|Không| DEGRADED[Retry / degrade / báo lỗi dependency]
    D -->|Có| SERVE[Phục vụ request]
```

## 2. Process running không đồng nghĩa ứng dụng khỏe

Docker xác định trạng thái container dựa trên vòng đời của tiến trình chính. Ví dụ:

```bash
docker run -d --name api alpine:3.21 sleep infinity
docker ps --filter name=api
```

Container có thể ở trạng thái `Up` vì `sleep` vẫn chạy. Tuy nhiên, container này không cung cấp API, không mở cổng HTTP và không thể phục vụ người dùng. `Up` là thông tin về vòng đời container, không phải bằng chứng ứng dụng hoạt động đúng.

Một ứng dụng cũng có thể giữ process sống trong khi:

- Thread xử lý request bị deadlock.
- Event loop không còn xử lý công việc.
- Worker thread bị kẹt trong thao tác I/O.
- Server đã bind cổng nhưng chưa hoàn tất initialization.
- Pool kết nối database cạn và mọi request đều timeout.
- Ứng dụng chỉ trả lỗi 500 dù process vẫn còn tồn tại.

Vì vậy, giám sát chỉ bằng `docker ps` không đủ để đánh giá chất lượng phục vụ. Cần kết hợp process state, health check của ứng dụng, metric và kết quả request thực tế.

## 3. Liveness: ứng dụng còn tiến triển không?

Liveness tập trung vào khả năng tiếp tục hoạt động của chính ứng dụng. Probe liveness nên trả lời câu hỏi: nếu không có can thiệp từ bên ngoài, ứng dụng còn khả năng xử lý hoặc tự phục hồi không?

Một endpoint liveness thường kiểm tra nhẹ:

- Main event loop hoặc scheduler còn tiến triển.
- Bộ xử lý request không ở trạng thái fatal.
- Các thành phần nội bộ thiết yếu đã khởi tạo và không bị deadlock.
- Process không rơi vào trạng thái lỗi không thể phục hồi bằng retry thông thường.

Ví dụ endpoint:

```http
GET /health/live

HTTP/1.1 200 OK
Content-Type: application/json

{"status":"UP"}
```

Endpoint này nên có thời gian xử lý ngắn và ít phụ thuộc. Nếu liveness gọi database rồi đánh dấu ứng dụng chết mỗi khi database mất kết nối trong vài giây, hệ thống có thể restart đồng loạt tất cả API trong lúc database đang gặp sự cố. Điều đó làm tăng tải khởi động và khiến sự cố lan rộng.

Liveness không nên kiểm tra mọi dependency bên ngoài. Một dependency tạm thời không hoạt động thường là lý do để ứng dụng giảm readiness hoặc trả lỗi có kiểm soát, không nhất thiết là lý do restart process.

## 4. Readiness: ứng dụng có thể nhận công việc mới không?

Readiness trả lời câu hỏi liệu instance có đủ điều kiện phục vụ request hoặc nhận message mới ở thời điểm hiện tại hay không.

Ứng dụng có thể chưa ready trong các tình huống:

- Đang nạp cấu hình và secret.
- Đang chạy database migration hoặc kiểm tra schema tương thích.
- Chưa khởi tạo connection pool.
- Đang warm cache hoặc nạp model/dữ liệu cần thiết.
- Chưa đăng ký với hệ thống discovery hoặc chưa đồng bộ trạng thái cần thiết.
- Dependency bắt buộc đang không đáp ứng và ứng dụng không thể phục vụ chức năng chính.

Ví dụ endpoint readiness:

```http
GET /health/ready

HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"status":"NOT_READY","reason":"initialization_in_progress"}
```

Khi initialization hoàn tất, endpoint có thể trả `200 OK`. Load balancer hoặc orchestrator dùng tín hiệu này để đưa instance vào hoặc rút instance khỏi traffic.

Readiness có thể thay đổi trong suốt vòng đời process. Một instance đang phục vụ tốt có thể chuyển sang not-ready khi đang shutdown, đang drain request hoặc mất dependency bắt buộc. Process vẫn có thể sống để hoàn tất request hiện tại và đóng kết nối một cách an toàn.

## 5. Dependency health: dịch vụ phụ thuộc có đáp ứng không?

Dependency health đo khả năng sử dụng một dịch vụ bên ngoài hoặc thành phần hạ tầng mà ứng dụng cần. Ví dụ:

- Database chấp nhận kết nối và thực hiện query đơn giản.
- Redis phản hồi lệnh ping.
- Message broker cho phép kết nối hoặc truy cập metadata cần thiết.
- Dịch vụ identity có thể cấp hoặc xác minh token.
- Object storage có thể truy cập bucket cần thiết.

Một dependency có thể healthy theo phép kiểm tra riêng nhưng ứng dụng vẫn chưa ready. Ví dụ database trả lời `SELECT 1`, nhưng user của ứng dụng không có quyền truy cập bảng cần thiết. Ngược lại, một dependency không cần cho mọi chức năng có thể không hoạt động mà ứng dụng vẫn phục vụ phần lớn request.

### 5.1. Phân biệt reachability và functional health

| Kiểm tra | Cho biết điều gì | Không bảo đảm điều gì |
|---|---|---|
| DNS resolve | Tên dịch vụ phân giải được | Port mở hoặc ứng dụng xử lý request |
| TCP connect | Có thể thiết lập kết nối TCP | Protocol handshake hoặc thao tác nghiệp vụ thành công |
| HTTP 200 từ `/health` | Endpoint trả thành công | Database hoặc mọi chức năng đều hoạt động |
| Database `SELECT 1` | Database nhận và xử lý query cơ bản | Schema, quyền và query nghiệp vụ của ứng dụng đúng |
| Redis `PING` | Redis trả lời ping | Keyspace, ACL hoặc lệnh nghiệp vụ cần dùng đều hoạt động |

Health check cần phản ánh đúng mức độ mà service phụ thuộc vào dependency. Không nên gọi một phép ping nông là bằng chứng toàn bộ dependency stack hoạt động.

### 5.2. Dependency bắt buộc và tùy chọn

Phân loại dependency theo ảnh hưởng đến khả năng phục vụ:

- **Bắt buộc:** thiếu dependency thì chức năng chính không thể hoạt động, ví dụ database giao dịch chính.
- **Quan trọng nhưng có thể suy giảm:** ứng dụng có thể phục vụ một phần chức năng, ví dụ cache có thể bỏ qua và đọc trực tiếp database.
- **Tùy chọn:** mất dependency chỉ ảnh hưởng một chức năng phụ, ví dụ dịch vụ gửi email không đồng bộ.

Readiness nên dựa trên dependency bắt buộc đối với chức năng mà instance cam kết cung cấp. Không nên đánh dấu toàn bộ ứng dụng not-ready chỉ vì một dependency tùy chọn đang lỗi.

## 6. Vì sao một endpoint /health duy nhất thường không đủ?

Một endpoint `/health` có thể được dùng cho nhiều mục đích, nhưng liveness, readiness và dependency health có ngưỡng hành động khác nhau.

Nếu endpoint trả unhealthy khi database mất kết nối, hệ thống giám sát có thể hiểu đó là ứng dụng chết và restart container. Nếu endpoint chỉ kiểm tra process, load balancer có thể tiếp tục gửi request đến instance đã mất kết nối database.

Thiết kế rõ ràng hơn:

```text
/health/live       -> tình trạng nội bộ của process
/health/ready      -> có thể nhận request mới hay không
/health/deps       -> trạng thái dependency, dùng cho chẩn đoán/metric
```

Không nhất thiết phải public cả ba endpoint ra Internet. Chúng có thể chỉ được truy cập từ network giám sát hoặc kiểm tra nội bộ. Endpoint dependency có thể cung cấp chi tiết cho operator nhưng cần tránh tiết lộ hostname, username, connection string hoặc thông tin nhạy cảm.

## 7. Docker HEALTHCHECK làm gì?

Dockerfile có thể khai báo `HEALTHCHECK` để runtime chạy một lệnh định kỳ bên trong container và cập nhật health status.

Ví dụ:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD ["sh", "-c", "wget -q -O - http://127.0.0.1:8080/health/live >/dev/null"]

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Lệnh health check cần dùng công cụ có sẵn trong image. Nếu image runtime tối giản không có `wget`, `curl` hoặc shell, lệnh trên sẽ thất bại dù ứng dụng đang hoạt động. Có thể dùng binary kiểm tra được đóng gói cùng image, hoặc triển khai cách kiểm tra phù hợp với runtime.

Docker health status có các trạng thái chính:

- `starting`: đang trong giai đoạn khởi động hoặc chưa có đủ kết quả thành công.
- `healthy`: lần kiểm tra gần nhất thành công theo quy tắc health check.
- `unhealthy`: số lần kiểm tra thất bại liên tiếp đã đạt ngưỡng `retries`.

Exit code của lệnh health check:

- `0`: kiểm tra thành công.
- `1`: kiểm tra thất bại.
- `2`: được dành riêng, không dùng làm kết quả thông thường.

Docker lưu một số kết quả gần nhất, bao gồm exit code và output, trong trạng thái health của container.

### 7.1. Các tham số HEALTHCHECK

| Tham số | Ý nghĩa |
|---|---|
| `--interval` | Khoảng thời gian giữa các lần kiểm tra định kỳ |
| `--timeout` | Thời gian tối đa cho một lần kiểm tra trước khi bị xem là thất bại |
| `--start-period` | Khoảng thời gian đầu cho phép ứng dụng khởi động mà chưa tính một số lần thất bại vào retry counter |
| `--start-interval` | Khoảng cách giữa các lần kiểm tra trong start period trên các phiên bản Engine hỗ trợ |
| `--retries` | Số lần thất bại liên tiếp để chuyển trạng thái sang unhealthy |
| `CMD` | Chạy lệnh kiểm tra theo dạng exec |
| `CMD-SHELL` | Chạy lệnh thông qua shell của image |

`start_period` không phải thời gian chờ cố định trước khi bắt đầu health check. Docker vẫn có thể chạy kiểm tra trong giai đoạn này; các lần thất bại trong giai đoạn khởi động được xử lý theo quy tắc start period. Một lần kiểm tra thành công trong giai đoạn này khiến container được xem là đã khởi động cho mục đích tính các lần thất bại tiếp theo.

`start_interval` phụ thuộc phiên bản Docker Engine/Compose hỗ trợ. Khi dùng trên nhiều host khác phiên bản, kiểm tra Compose config và tài liệu runtime tương ứng.

### 7.2. HEALTHCHECK không tự động restart container

Docker đánh dấu container `unhealthy` khi health check thất bại đủ số lần. Trạng thái `unhealthy` tự nó không đồng nghĩa Docker sẽ tự restart container. Restart policy như `always` hoặc `unless-stopped` chủ yếu áp dụng khi tiến trình container kết thúc, không phải chỉ vì health status chuyển sang unhealthy.

Nếu cần hành động khi unhealthy, cần orchestrator, automation hoặc hệ thống giám sát có policy rõ ràng. Tránh viết script restart vô hạn cho mọi health failure vì có thể tạo vòng lặp restart khi dependency đang gặp sự cố.

## 8. Docker Compose: healthcheck và depends_on

Compose cho phép khai báo health check ở cấp service:

```yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: example-password
      POSTGRES_DB: orders
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    image: example/orders-api:1.0
    depends_on:
      db:
        condition: service_healthy
```

Compose chờ database đạt trạng thái healthy trước khi khởi động service API theo điều kiện `service_healthy`. Health check của database dùng `pg_isready` để kiểm tra khả năng nhận kết nối PostgreSQL ở mức cơ bản.

Không nên dùng password thật trong ví dụ hoặc Compose file được commit. Trong môi trường thực tế, cấp credential qua secret mechanism và cấu hình ứng dụng đọc secret theo đúng cách.

### 8.1. depends_on dạng ngắn và dài

Dạng ngắn:

```yaml
services:
  api:
    depends_on:
      - db
```

Dạng này điều khiển thứ tự khởi động: Compose khởi động dependency trước service phụ thuộc. Nó không chờ database sẵn sàng nhận query.

Dạng dài với health condition:

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
```

Điều kiện `service_healthy` yêu cầu service dependency có health check và đạt trạng thái healthy trước khi Compose tiếp tục khởi động service phụ thuộc.

Compose còn có điều kiện `service_completed_successfully` cho dependency dạng job cần kết thúc thành công trước khi service khác chạy, ví dụ migration job. Đây là điều kiện về kết quả hoàn thành của container, không phải readiness endpoint.

### 8.2. depends_on chỉ điều khiển startup order

`depends_on` không tạo một giám sát dependency liên tục cho toàn bộ vòng đời ứng dụng. Nếu database healthy khi API khởi động rồi mất kết nối sau đó, Compose không tự động chuyển API thành not-ready dựa trên dependency đó.

Ứng dụng phải tự xử lý lỗi runtime bằng retry có giới hạn, reconnect, timeout, circuit breaker và trả trạng thái readiness phù hợp. Health check định kỳ của database có thể giúp operator nhìn thấy trạng thái, nhưng không thay thế resilience trong ứng dụng.

## 9. Thiết kế health check tốt

Một health check hữu ích cần nhanh, ổn định và phản ánh đúng mục đích của nó.

### 9.1. Đặt timeout và giới hạn chi phí

Health check nên có timeout ngắn và rõ ràng. Nếu một lần kiểm tra chờ vô hạn, hệ thống giám sát có thể bị kẹt và không phát hiện lỗi đúng lúc.

Không nên chạy truy vấn nặng, quét dữ liệu lớn hoặc gọi chuỗi nhiều dịch vụ bên ngoài trong mỗi lần probe. Health check chạy quá thường xuyên có thể tạo thêm tải cho chính dependency đang chịu áp lực.

### 9.2. Không tạo false positive và false negative

- **False positive:** probe báo khỏe trong khi ứng dụng không xử lý được công việc, ví dụ chỉ kiểm tra port TCP.
- **False negative:** probe báo lỗi dù ứng dụng vẫn phục vụ được, ví dụ kiểm tra một dependency tùy chọn đang mất kết nối.

Chọn phép kiểm tra tương ứng với mục đích. Liveness kiểm tra trạng thái nội bộ; readiness kiểm tra khả năng phục vụ; dependency probe kiểm tra riêng từng dependency quan trọng.

### 9.3. Tránh cascade failure

Nếu liveness của mọi API đều phụ thuộc vào database, một lần database outage có thể làm toàn bộ API bị restart. Khi API khởi động lại, chúng tạo thêm kết nối đến database đang quá tải, khiến sự cố nặng hơn.

Thiết kế an toàn hơn:

- Liveness chỉ kiểm tra ứng dụng còn tiến triển.
- Readiness chuyển not-ready nếu dependency bắt buộc khiến ứng dụng không thể phục vụ request mới.
- Ứng dụng giữ process sống, retry có backoff và giới hạn số kết nối.
- Dependency health được quan sát riêng để operator biết nguồn sự cố.
- Circuit breaker hoặc bulkhead giới hạn tác động của dependency lỗi.

### 9.4. Tránh tiết lộ thông tin

Health response nên trả trạng thái và mã lý do tổng quát. Không trả connection string, password, access token, stack trace hoặc hostname nội bộ cho client không được phép. Endpoint chi tiết có thể được giới hạn vào network quản trị.

## 10. Ví dụ endpoint trong ứng dụng Spring Boot

Spring Boot Actuator có thể cung cấp health endpoint và health indicators. Dependency như database có thể được đưa vào health aggregation tùy cấu hình và dependency của ứng dụng.

Ví dụ bật endpoint health trong cấu hình:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

Trong các phiên bản Spring Boot hỗ trợ availability probes, có thể dùng các nhóm:

- `/actuator/health/liveness`: trạng thái liveness của ứng dụng.
- `/actuator/health/readiness`: trạng thái readiness của ứng dụng, có thể tích hợp các indicator được cấu hình.
- `/actuator/health`: trạng thái health tổng hợp.

Đường dẫn và khả năng probe phụ thuộc phiên bản Spring Boot/Actuator. Cần xác minh endpoint thực tế được expose trong ứng dụng. Không mặc định mọi dependency đều được đưa vào readiness; cấu hình nhóm health phù hợp với chức năng dịch vụ.

Nếu database là dependency bắt buộc để phục vụ API, readiness có thể phản ánh trạng thái database. Nếu cache chỉ là tối ưu hiệu năng và ứng dụng có thể fallback sang database, không nhất thiết làm toàn service not-ready khi cache mất kết nối.

### 10.1. Health indicator và dependency timeout

Health indicator cần giới hạn thời gian gọi dependency. Nếu database query treo 30 giây nhưng probe được gọi mỗi 5 giây, các lần probe có thể chồng lấn và tạo thêm tải. Dùng connection timeout/query timeout phù hợp và giới hạn số phép kiểm tra đồng thời.

### 10.2. Tách thông tin public và nội bộ

Có thể chỉ public trạng thái tổng quát và giới hạn chi tiết:

- Public/readiness response: `UP` hoặc `OUT_OF_SERVICE`.
- Management endpoint: trạng thái từng dependency và thông tin kỹ thuật cần thiết cho operator.

Việc hiển thị chi tiết cần được bảo vệ bằng authentication, network policy hoặc cấu hình exposure phù hợp. Không bật `show-details: always` trên endpoint public.

## 11. Readiness khi shutdown và triển khai phiên bản mới

Readiness không chỉ quan trọng lúc startup. Khi container chuẩn bị dừng, ứng dụng nên chuyển sang trạng thái không nhận request mới trước khi kết thúc process.

Một shutdown flow có thể gồm:

1. Nhận tín hiệu dừng từ runtime.
2. Chuyển readiness sang not-ready hoặc deregister khỏi load balancer.
3. Ngừng nhận request/message mới.
4. Hoàn tất request đang xử lý trong khoảng grace period.
5. Đóng connection pool và tài nguyên.
6. Kết thúc process trước khi runtime buộc kill.

Docker hỗ trợ `STOPSIGNAL` và thời gian chờ khi stop; Compose có `stop_grace_period`. Ví dụ:

```yaml
services:
  api:
    image: example/orders-api:1.0
    stop_grace_period: 30s
```

Grace period phải phù hợp với thời gian drain tối đa và timeout của hệ thống triển khai. Nếu quá ngắn, runtime có thể gửi SIGKILL trước khi ứng dụng hoàn tất shutdown.

## 12. Docker HEALTHCHECK không tương đương readiness/liveness probe của orchestrator

Docker có một health status gắn với container. Nó không cung cấp hai kênh độc lập cho liveness và readiness như một số orchestrator.

Trong Kubernetes, liveness probe quyết định khi nào container cần được restart; readiness probe quyết định Pod có được đưa vào endpoints nhận traffic hay không; startup probe cho ứng dụng khởi động chậm và trì hoãn các probe khác cho đến khi startup thành công. Đây là các khái niệm của Kubernetes, không phải thuộc tính tự động của Docker Compose.

| Khả năng | Docker HEALTHCHECK | Orchestrator có probe riêng |
|---|---|---|
| Ghi nhận health status | Có: starting/healthy/unhealthy | Có, theo loại probe và trạng thái workload |
| Tách liveness và readiness | Không có hai kênh độc lập mặc định | Có thể cấu hình riêng |
| Tự loại instance khỏi service traffic | Không tự động chỉ từ Docker health status | Readiness thường điều khiển endpoint/traffic |
| Restart khi liveness thất bại | Docker health status đơn thuần không tự restart | Liveness policy của orchestrator có thể restart container |
| Chờ startup dài | Có `start_period` và các tham số liên quan | Có thể có startup probe riêng |

Khi chuyển ứng dụng từ Compose local sang Kubernetes hoặc nền tảng khác, cần ánh xạ ý nghĩa của endpoint vào probe tương ứng, không sao chép máy móc một health check duy nhất cho mọi mục đích.

## 13. Quan sát trạng thái bằng Docker CLI

Xem trạng thái tổng quát:

```bash
docker ps
docker ps --format 'table {{.Names}}\t{{.Status}}'
```

Nếu health check được cấu hình, cột status có thể hiển thị `healthy`, `unhealthy` hoặc `health: starting` bên cạnh trạng thái container.

Xem chi tiết:

```bash
docker inspect orders-api --format '{{json .State.Health}}'
```

Thông tin health thường gồm status, failing streak và danh sách một số lần kiểm tra gần nhất cùng exit code/output. Output có thể chứa chi tiết lỗi; cần tránh ghi credential hoặc dữ liệu nhạy cảm vào output health check.

Xem log ứng dụng:

```bash
docker logs --tail=100 orders-api
docker logs -f orders-api
```

Xem sự kiện container:

```bash
docker events --since 15m --filter container=orders-api
```

`docker ps` cho biết container có đang chạy và health state; `docker inspect` cho biết lịch sử probe; `docker logs` giúp tìm nguyên nhân ứng dụng; Docker events giúp xác định thời điểm start, die, restart hoặc health status thay đổi.

## 14. Ví dụ Compose hoàn chỉnh

Ví dụ dưới đây có database và API. Database có health check riêng; API chỉ khởi động sau khi database báo healthy. API có health check nội bộ để runtime quan sát trạng thái ứng dụng.

```yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD}
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s
    volumes:
      - db-data:/var/lib/postgresql/data
    networks:
      - backend

  api:
    image: example/orders-api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: orders
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8080/health/live"]
      interval: 15s
      timeout: 3s
      retries: 3
      start_period: 30s
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - backend

volumes:
  db-data:

networks:
  backend:
    driver: bridge
```

Giải thích:

- `db` có health check bằng `pg_isready`, kiểm tra PostgreSQL đã sẵn sàng nhận kết nối cơ bản.
- `api.depends_on.db.condition: service_healthy` khiến Compose chờ trạng thái healthy của database khi startup.
- `api` có health check liveness nhẹ qua endpoint nội bộ.
- Port API chỉ bind vào loopback của host để lab local.
- Database không publish port; API truy cập database qua hostname `db` trên network `backend`.
- `db-data` giữ dữ liệu database qua vòng đời container.

Ví dụ giả định image API có `curl` và endpoint `/health/live`. Nếu image không có `curl`, cần dùng công cụ phù hợp có sẵn hoặc health check được đóng gói riêng. Password được lấy từ biến môi trường dùng cho Compose interpolation trong lab; production nên dùng secret management và không lưu password thật trong file được commit.

Health check của API chỉ kiểm tra liveness, nên API có thể vẫn `healthy` theo Docker trong khi database bị ngắt sau startup. Điều này minh họa vì sao Docker health status đơn lẻ không thể thay thế readiness và dependency health. Ứng dụng cần có endpoint readiness riêng và xử lý database outage bằng retry/backoff.

## 15. Thực hành: mô phỏng startup và dependency health

Thực hiện trong môi trường lab, không dùng credential production.

### 15.1. Khởi động database với health check

Tạo Compose file theo ví dụ trên và cung cấp biến `DB_PASSWORD` trong môi trường lab. Kiểm tra cấu hình trước khi chạy:

```bash
docker compose config
docker compose up -d
docker compose ps
```

Quan sát database chuyển từ `health: starting` sang `healthy` nếu probe thành công.

### 15.2. Quan sát API chờ dependency

Nếu database chưa healthy, Compose sẽ chưa khởi động API khi dùng `condition: service_healthy`. Xem trạng thái:

```bash
docker compose ps
docker compose logs db
```

Sau khi database healthy, API được khởi động. Đây là kiểm soát startup order, không phải cơ chế giám sát dependency liên tục.

### 15.3. Quan sát health status và output

```bash
docker inspect <api-container> --format '{{json .State.Health}}'
docker inspect <db-container> --format '{{json .State.Health}}'
```

Thay placeholder bằng tên container từ `docker compose ps`. So sánh probe của API và database; ghi nhận exit code, thời gian và output.

### 15.4. Phân tích khi dependency mất kết nối

Trong lab, có thể dừng database:

```bash
docker compose stop db
```

Quan sát API process và Docker health status. Nếu API liveness chỉ kiểm tra event loop nội bộ, container có thể vẫn healthy trong khi các request cần database thất bại. Điều này không nhất thiết là lỗi của liveness probe; nó cho thấy dependency health và readiness cần được quan sát riêng.

Khởi động lại database:

```bash
docker compose start db
```

Kiểm tra API có reconnect và phục hồi hay không. Nếu không, xem log, connection pool, retry/backoff và readiness logic của ứng dụng.

### 15.5. Dọn dẹp

```bash
docker compose down
```

Lệnh trên giữ named volume mặc định. Chỉ dùng `docker compose down -v` nếu đây là dữ liệu lab có thể xóa và đã xác nhận đúng project/volume.

## 16. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Container `Up` nhưng API không trả request | Process còn sống nhưng server chưa ready hoặc bị deadlock | Kiểm tra endpoint readiness, log và thread/event loop |
| Health check luôn unhealthy | Công cụ probe không có trong image, sai path/port hoặc timeout quá ngắn | Kiểm tra lệnh bên trong container và chạy thử thủ công |
| Container healthy nhưng request nghiệp vụ lỗi | Probe chỉ kiểm tra process hoặc port, không phản ánh khả năng phục vụ | Thiết kế readiness phù hợp và kiểm tra metric/request thực tế |
| API không khởi động dù database container `Up` | Database chưa ready, health check chưa thành công | Dùng `service_healthy`, kiểm tra `pg_isready` và log database |
| API restart liên tục khi database lỗi | Liveness phụ thuộc trực tiếp vào database | Tách liveness khỏi dependency health; dùng retry/backoff và readiness |
| `depends_on` không chờ database sẵn sàng | Dùng cú pháp ngắn chỉ bảo đảm thứ tự khởi động | Dùng long syntax `condition: service_healthy` và healthcheck ở dependency |
| Database mất kết nối sau startup nhưng API vẫn healthy | Docker healthcheck chỉ kiểm tra liveness nội bộ | Thêm readiness/dependency signal và quan sát riêng |
| Health check tạo tải lớn | Probe chạy query nặng hoặc gọi nhiều dependency quá thường xuyên | Giảm chi phí, đặt interval/timeout và giới hạn concurrency |
| Health output làm lộ thông tin | Lệnh probe in connection string hoặc credential | Chỉ trả mã trạng thái tổng quát và lọc output |
| `restart: unless-stopped` không restart container unhealthy | Restart policy chủ yếu phản ứng khi process kết thúc | Dùng orchestrator/automation có policy rõ ràng, không dựa vào health status đơn lẻ |

## 17. Nguyên tắc thiết kế và vận hành

- Theo dõi process state, liveness, readiness và dependency health như các tín hiệu riêng.
- Liveness kiểm tra khả năng tiến triển của ứng dụng; tránh phụ thuộc trực tiếp vào dịch vụ ngoài có thể tạm thời gián đoạn.
- Readiness phản ánh khả năng nhận công việc mới và có thể thay đổi khi startup, dependency failure hoặc shutdown.
- Kiểm tra dependency theo mức chức năng cần thiết; phân loại dependency bắt buộc, quan trọng và tùy chọn.
- Dùng timeout, retry và interval hợp lý; không tạo health check tốn tài nguyên.
- Dùng `depends_on: condition: service_healthy` cho startup dependency trong Compose khi cần, nhưng vẫn xây dựng retry trong ứng dụng.
- Hiểu Docker `HEALTHCHECK` chỉ cung cấp một health status; nó không tự tách liveness/readiness và không tự restart container khi unhealthy.
- Bảo vệ health endpoint và không trả credential hoặc chi tiết nội bộ cho client không được phép.
- Kết hợp health state với log, metric, trace và kết quả request thực tế.
- Khi shutdown, chuyển not-ready, drain traffic và hoàn tất công việc trước khi process kết thúc.
- Xác minh hành vi probe trên đúng Docker Engine/Compose version và image thực tế.

## 18. Kết luận

Process còn chạy chỉ cho biết tiến trình chính chưa kết thúc. Liveness đánh giá ứng dụng còn tiến triển và có khả năng tự phục hồi; readiness xác định instance có thể nhận công việc mới; dependency health đánh giá dịch vụ bên ngoài có đáp ứng thao tác mà ứng dụng cần hay không. Một tín hiệu không thể đại diện đầy đủ cho các tín hiệu còn lại.

Docker `HEALTHCHECK` giúp ghi nhận health status của container, còn Compose `depends_on: condition: service_healthy` hỗ trợ chờ dependency trong giai đoạn startup. Chúng không thay thế readiness routing, resilience khi dependency mất kết nối hoặc policy restart của orchestrator. Thiết kế probe đúng mục đích, giới hạn chi phí và kết hợp với retry, backoff, circuit breaker, log và metric giúp hệ thống phản ứng chính xác hơn khi ứng dụng hoặc dependency gặp sự cố.
