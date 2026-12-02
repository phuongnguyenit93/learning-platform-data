# Depends_on, healthcheck và sự khác nhau giữa thứ tự chạy với sẵn sàng phục vụ

Trong chương **Chạy ứng dụng nhiều container bằng Docker Compose**, module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi một ứng dụng gồm API, database, cache và worker, các container thường có quan hệ phụ thuộc. Docker Compose có thể điều phối thứ tự khởi động, còn healthcheck giúp quan sát trạng thái sẵn sàng của từng service.

Một container được tạo hoặc tiến trình đã chạy không có nghĩa dịch vụ bên trong đã sẵn sàng nhận request. Database có thể đang recovery, chạy migration hoặc khởi tạo schema; API có thể đang nạp cấu hình và mở connection pool. Nếu ứng dụng khởi động ngay khi dependency mới chỉ đang chạy, kết nối ban đầu có thể thất bại.

Compose cung cấp depends_on để mô tả quan hệ phụ thuộc và healthcheck để kiểm tra trạng thái service. Cần hiểu rõ điều kiện mà Compose chờ, vì thứ tự khởi động, trạng thái running và trạng thái healthy là các khái niệm khác nhau.

## 1. Phân biệt created, running, healthy và ready

Một container có thể trải qua nhiều trạng thái:

- **Created:** container đã được tạo nhưng tiến trình chính chưa chạy.
- **Running:** tiến trình chính đang chạy. Trạng thái này không chứng minh ứng dụng đã hoàn tất khởi tạo.
- **Healthy:** healthcheck được cấu hình đã chạy thành công theo số lần và khoảng thời gian quy định.
- **Unhealthy:** healthcheck thất bại đủ số lần liên tiếp theo cấu hình.
- **Exited:** tiến trình chính đã kết thúc; có thể thành công hoặc thất bại tùy exit code.

Readiness là khái niệm ở cấp ứng dụng: service có thể tiếp nhận loại request cần thiết tại thời điểm hiện tại. Một healthcheck tốt nên kiểm tra điều kiện gần với readiness mà service phụ thuộc cần, thay vì chỉ xác nhận container có tiến trình.

Ví dụ database có thể đã mở TCP port nhưng vẫn đang replay WAL hoặc chưa tạo xong database/schema. Một TCP probe đơn thuần có thể báo thành công quá sớm. Ngược lại, một healthcheck quá sâu, phụ thuộc vào hệ thống bên ngoài không cần thiết, có thể đánh dấu service unhealthy dù service vẫn có thể xử lý request hợp lệ.

| Trạng thái/khái niệm | Ý nghĩa | Có đủ để service khác bắt đầu dùng không? |
| --- | --- | --- |
| Created | Container đã tồn tại | Không |
| Running | Process chính đang chạy | Không nhất thiết |
| Healthy | Healthcheck hiện tại thành công | Có thể, nếu probe kiểm tra đúng điều kiện cần |
| Ready | Ứng dụng xác nhận có thể phục vụ | Đây là điều kiện mong muốn |
| Unhealthy | Healthcheck thất bại theo policy | Cần điều tra; process có thể vẫn chạy |
| Exited | Process chính đã kết thúc | Không, trừ job được thiết kế chạy xong |

Healthcheck chỉ là tín hiệu kiểm tra do người vận hành định nghĩa. Compose không thể tự biết thế nào là sẵn sàng cho nghiệp vụ nếu probe không kiểm tra điều đó.

## 2. depends_on dạng ngắn chỉ xác định thứ tự khởi động

Cú pháp ngắn:

~~~yaml
services:
  api:
    image: orders-api:1.0
    depends_on:
      - db

  db:
    image: postgres:16
~~~

Khi chạy Compose, service db được khởi động trước api. Khi dừng stack, Compose dừng service phụ thuộc trước rồi mới dừng dependency theo thứ tự ngược lại.

Tuy nhiên, dạng ngắn chỉ bảo đảm thứ tự khởi động. Compose không chờ database hoàn tất recovery, mở kết nối ứng dụng hoặc đạt trạng thái healthy. Khi container db đã được khởi động, Compose có thể tiếp tục khởi động api ngay cả khi PostgreSQL chưa sẵn sàng nhận truy vấn.

~~~mermaid
sequenceDiagram
    participant C as Docker Compose
    participant DB as Container database
    participant API as Container API
    C->>DB: Tạo và start
    DB-->>C: Process đang chạy
    C->>API: Tạo và start
    API->>DB: Kết nối
    DB-->>API: Có thể chưa sẵn sàng
    Note over DB,API: depends_on dạng ngắn không chờ readiness
~~~

Dạng ngắn hữu ích để biểu diễn quan hệ và thứ tự start/stop, nhưng ứng dụng vẫn cần có khả năng xử lý dependency chưa sẵn sàng. Không nên coi depends_on dạng ngắn là cơ chế readiness gate.

## 3. depends_on dạng dài và các điều kiện

Compose hỗ trợ dạng dài để chỉ rõ trạng thái cần chờ của dependency:

~~~yaml
services:
  api:
    image: orders-api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16
~~~

Các condition thường dùng:

| Condition | Compose chờ điều gì? | Trường hợp phù hợp |
| --- | --- | --- |
| service_started | Dependency đã được start | Quan hệ thứ tự cơ bản |
| service_healthy | Dependency có healthcheck và đạt trạng thái healthy | API cần database hoặc service khác sẵn sàng |
| service_completed_successfully | Dependency chạy xong với exit code 0 | Migration, seed hoặc job chuẩn bị dữ liệu |

Nếu không chỉ định condition trong dạng dài, hành vi mặc định tương ứng với service_started.

### service_started

Compose chỉ chờ container dependency được start. Điều kiện này tương tự dạng ngắn và không kiểm tra readiness.

### service_healthy

Compose chờ healthcheck của dependency thành công trước khi khởi động service phụ thuộc. Dependency cần có healthcheck được định nghĩa trong Dockerfile image hoặc Compose service.

~~~yaml
services:
  api:
    image: orders-api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 20s
~~~

Trong ví dụ, Compose chờ healthcheck của db thành công trước khi start api. Nếu database không đạt healthy trong thời gian chờ, quá trình khởi động dependency chain có thể thất bại thay vì khởi động api như thể database đã sẵn sàng.

### service_completed_successfully

Condition này phù hợp với service chạy một lần rồi kết thúc thành công, ví dụ migration database:

~~~yaml
services:
  migrate:
    image: orders-api:1.0
    command: ["./app", "migrate"]
    depends_on:
      db:
        condition: service_healthy
    restart: "no"

  api:
    image: orders-api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully

  db:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 20s
~~~

Luồng này có nghĩa:

1. Database khởi động và đạt healthy.
2. Service migrate chạy lệnh migration.
3. Compose chờ migrate kết thúc với exit code 0.
4. API mới được khởi động.

Nếu migration kết thúc với exit code khác 0, Compose không coi dependency đã hoàn tất thành công và không nên cho API khởi động dựa trên trạng thái đó. Migration phải được thiết kế idempotent hoặc có cơ chế khóa để tránh chạy đồng thời ngoài dự kiến.

## 4. Healthcheck kiểm tra điều gì?

Healthcheck là một lệnh hoặc chương trình được chạy định kỳ bên trong container. Kết quả của lệnh được Docker ghi nhận trong trạng thái health của container.

Healthcheck thường có các trường:

| Trường | Ý nghĩa |
| --- | --- |
| test | Lệnh kiểm tra; có thể dùng CMD, CMD-SHELL hoặc NONE |
| interval | Khoảng thời gian giữa các lần kiểm tra |
| timeout | Thời gian tối đa cho một lần kiểm tra |
| retries | Số lần thất bại liên tiếp trước khi chuyển unhealthy |
| start_period | Khoảng khởi động ban đầu, trong đó các lần thất bại được xử lý theo quy tắc grace period |

Các giá trị cần chọn theo thời gian khởi động thực tế của service. Interval quá ngắn tạo tải không cần thiết; timeout quá ngắn có thể báo lỗi giả khi hệ thống đang tải cao; start_period quá ngắn có thể khiến ứng dụng bị đánh dấu unhealthy trước khi hoàn tất startup.

### Exit code của healthcheck

Với lệnh healthcheck thông thường:

- Exit code 0: kiểm tra thành công, container được đánh dấu healthy.
- Exit code 1: kiểm tra thất bại.
- Exit code 2: trạng thái dành riêng, không nên dùng cho healthcheck thông thường.

Lệnh phải kết thúc nhanh và trả exit code chính xác. Một script healthcheck có thể kiểm tra TCP, HTTP endpoint hoặc truy vấn database, nhưng cần tránh in credential hoặc dữ liệu nhạy cảm vào log.

## 5. CMD và CMD-SHELL trong healthcheck

Compose cho phép khai báo healthcheck bằng dạng list:

~~~yaml
healthcheck:
  test: ["CMD", "pg_isready", "-U", "orders", "-d", "orders"]
~~~

CMD chạy chương trình trực tiếp, không thông qua shell. Cách này phù hợp khi lệnh và tham số đã rõ.

Dạng CMD-SHELL chạy lệnh qua shell mặc định trong container:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
~~~

CMD-SHELL hữu ích khi cần shell expansion, pipeline hoặc điều kiện. Tuy nhiên, shell phải tồn tại trong image. Image tối giản có thể không có /bin/sh hoặc không cài curl, wget, nc. Không nên viết healthcheck phụ thuộc công cụ chưa được cài.

Có thể tắt healthcheck kế thừa từ image bằng cấu hình disable phù hợp, nhưng chỉ làm vậy khi đã hiểu tác động tới các service phụ thuộc.

## 6. Thiết kế healthcheck cho PostgreSQL

PostgreSQL cung cấp pg_isready để kiểm tra server có chấp nhận kết nối hay không. Ví dụ:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: local-lab-password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 20s
~~~

pg_isready xác nhận trạng thái server nhận kết nối, nhưng không thay thế kiểm tra quyền của user hoặc tính đúng đắn của schema ứng dụng. Tùy tình huống, ứng dụng có thể cần kiểm tra thêm một truy vấn đơn giản bằng credential thật.

Không đặt password production trong Compose file được commit. Ví dụ trên chỉ minh họa môi trường lab; production nên dùng secret phù hợp.

### Healthcheck theo readiness nghiệp vụ

Nếu API cần bảng schema đã được migration, probe có thể kiểm tra một truy vấn nhẹ hoặc endpoint readiness của ứng dụng. Nên tách endpoint liveness và readiness trong thiết kế ứng dụng:

- Liveness trả lời tiến trình có còn hoạt động hay không.
- Readiness trả lời service có thể nhận traffic hay chưa.

Docker Compose chỉ có một trạng thái health cho container, không cung cấp hai loại probe độc lập như Kubernetes. Có thể xây dựng endpoint health phù hợp với nhu cầu của Compose, nhưng cần hiểu probe đó đại diện cho điều gì.

## 7. Thiết kế healthcheck cho HTTP service

Nếu ứng dụng cung cấp endpoint readiness, healthcheck có thể gọi endpoint đó:

~~~yaml
services:
  api:
    image: orders-api:1.0
    healthcheck:
      test: ["CMD", "./app", "healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 15s
~~~

Lệnh này giả định image có binary ./app với subcommand healthcheck. Probe nên kiểm tra trạng thái cần thiết để nhận request, không chỉ kiểm tra process tồn tại.

Nếu image không có công cụ HTTP client, có thể:

- Dùng chương trình nhỏ có sẵn trong image để gọi endpoint.
- Thêm một binary probe nhỏ vào image.
- Dùng script healthcheck được kiểm thử cùng ứng dụng.
- Dùng một health command do chính ứng dụng cung cấp.

Không nên cài thêm một bộ công cụ lớn chỉ để phục vụ healthcheck nếu có giải pháp nhỏ hơn. Probe cũng không nên gọi một endpoint nặng hoặc tạo dữ liệu mới mỗi lần kiểm tra.

## 8. Healthcheck không tự restart container unhealthy

Đây là điểm rất dễ nhầm: Docker ghi nhận trạng thái healthy/unhealthy nhưng healthcheck thất bại không tự động dừng hoặc restart container.

Restart policy như always, unless-stopped hoặc on-failure chủ yếu xử lý vòng đời tiến trình chính khi container dừng. Nếu process vẫn chạy nhưng healthcheck trả lỗi, container có thể ở trạng thái running/unhealthy trong thời gian dài.

| Cơ chế | Phản ứng |
| --- | --- |
| Healthcheck | Ghi nhận healthy/unhealthy |
| Restart policy | Xử lý khi container process kết thúc theo policy |
| depends_on condition: service_healthy | Dùng health status để quyết định lúc khởi động service phụ thuộc |
| Orchestrator/controller | Có thể có hành động phục hồi dựa trên health/readiness theo cơ chế riêng |

Compose không phải bộ điều phối tự động thay thế Kubernetes. Nó không liên tục restart service phụ thuộc chỉ vì dependency chuyển sang unhealthy sau khi toàn stack đã chạy.

Nếu cần phục hồi khi dependency mất kết nối, ứng dụng nên retry, reconnect và xử lý lỗi tạm thời. Có thể dùng monitoring/automation bên ngoài để cảnh báo hoặc điều phối hành động, nhưng không nên dựa vào healthcheck đơn lẻ như cơ chế self-healing đầy đủ.

## 9. depends_on không thay thế retry trong ứng dụng

Ngay cả khi Compose chờ dependency healthy lúc khởi động, dependency vẫn có thể mất kết nối sau đó do restart, network interruption, failover hoặc maintenance.

Vì vậy, ứng dụng cần:

- Retry kết nối khi dependency chưa sẵn sàng.
- Dùng exponential backoff và jitter để tránh nhiều instance retry cùng lúc.
- Giới hạn thời gian retry hoặc có chính sách circuit breaker phù hợp.
- Tạo lại connection pool khi database reconnect.
- Xử lý request thất bại tạm thời và không lặp lại thao tác không idempotent một cách mù quáng.
- Expose readiness để ngừng nhận traffic khi dependency thiết yếu không khả dụng.
- Ghi log có ngữ cảnh nhưng không lộ credential.

Ví dụ pseudocode:

~~~text
attempt = 0
while connection_failed:
    delay = min(base_delay * 2^attempt, max_delay) + random_jitter
    wait(delay)
    attempt = attempt + 1
    try_connect_again()
~~~

Retry giúp ứng dụng chịu được race condition và lỗi tạm thời. depends_on chỉ hỗ trợ điều phối khởi động ban đầu trong phạm vi Compose biết về dependency.

## 10. Thứ tự khởi động và thứ tự dừng

Compose sử dụng quan hệ depends_on để xác định thứ tự khởi động dependency. Khi dừng hoặc xóa project, service phụ thuộc thường được dừng trước dependency mà nó cần.

Ví dụ:

~~~yaml
services:
  api:
    image: orders-api:1.0
    depends_on:
      - db

  db:
    image: postgres:16
~~~

Thứ tự start: db trước api. Thứ tự stop: api trước db. Điều này giúp ứng dụng có cơ hội ngừng gửi truy vấn trước khi database dừng.

Tuy nhiên, thứ tự stop không thay thế graceful shutdown của ứng dụng. API cần xử lý SIGTERM, ngừng nhận request mới, hoàn tất request đang xử lý trong giới hạn thời gian, đóng connection pool và kết thúc process. Database cũng cần đủ thời gian flush và đóng file.

Compose có thể cấu hình stop_grace_period cho từng service. Nếu tiến trình không kết thúc trước thời hạn, Docker có thể gửi SIGKILL. Hãy chọn thời gian dựa trên shutdown behavior của ứng dụng.

## 11. Ví dụ hoàn chỉnh: database, migration và API

Ví dụ dưới đây mô tả ba service: PostgreSQL, migration job và API. API chỉ khởi động sau khi database healthy và migration hoàn tất thành công.

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: local-lab-password
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 20s
    stop_grace_period: 1m

  migrate:
    image: orders-api:1.0
    command: ["./app", "migrate"]
    depends_on:
      db:
        condition: service_healthy
    restart: "no"

  api:
    image: orders-api:1.0
    command: ["./app", "serve"]
    ports:
      - "127.0.0.1:8080:8080"
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    healthcheck:
      test: ["CMD", "./app", "healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 15s
    restart: unless-stopped

volumes:
  pgdata:
~~~

Các giả định trong ví dụ:

- Image orders-api:1.0 có binary ./app với subcommand migrate, serve và healthcheck.
- PostgreSQL image có pg_isready.
- Password chỉ là giá trị lab; production phải dùng secret.
- Migration kết thúc với exit code 0 khi thành công và khác 0 khi thất bại.
- API xử lý retry kết nối và graceful shutdown.

Khởi chạy:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 db migrate api
~~~

Có thể yêu cầu Compose chờ các service ở trạng thái running hoặc healthy:

~~~bash
docker compose up -d --wait --wait-timeout 120
~~~

Tùy phiên bản Docker Compose, hỗ trợ --wait và cách hiển thị trạng thái có thể khác. Lệnh này hữu ích cho CI/CD nhưng không thay thế healthcheck tốt và retry ở ứng dụng.

## 12. Healthcheck ở Dockerfile và Compose

Dockerfile có thể định nghĩa healthcheck mặc định cho image:

~~~dockerfile
FROM nginx:alpine

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD wget -qO- http://127.0.0.1/ >/dev/null || exit 1
~~~

Compose có thể ghi đè cấu hình healthcheck từ image:

~~~yaml
services:
  web:
    image: custom-nginx:1.0
    healthcheck:
      test: ["CMD", "wget", "-qO-", "http://127.0.0.1/"]
      interval: 10s
      timeout: 2s
      retries: 5
~~~

Nếu muốn tắt healthcheck kế thừa:

~~~yaml
services:
  web:
    image: custom-nginx:1.0
    healthcheck:
      disable: true
~~~

Chỉ tắt khi đã xác định không cần trạng thái health hoặc có cơ chế quan sát thay thế. Nếu service khác dùng condition service_healthy, tắt healthcheck sẽ khiến dependency condition không thể đạt theo mong đợi.

## 13. Quan sát trạng thái health và điều tra lỗi

Xem trạng thái service:

~~~bash
docker compose ps
~~~

Xem chi tiết health của container:

~~~bash
docker inspect orders-db --format '{{json .State.Health}}'
~~~

Xem log service:

~~~bash
docker compose logs --tail=200 db
docker compose logs --tail=200 api
~~~

Docker lưu lịch sử một số lần healthcheck gần nhất trong trạng thái health, bao gồm exit code và output. Kiểm tra output để biết probe thất bại do DNS, connection refused, authentication, timeout hay endpoint trả mã lỗi.

Các câu hỏi điều tra:

1. Container có đang running không?
2. Healthcheck có được khai báo và có chạy được binary cần thiết không?
3. Lệnh probe chạy trong đúng network namespace và dùng đúng hostname/port không?
4. Service có đang trong start_period không?
5. Timeout/retries có phù hợp với startup time không?
6. Probe có kiểm tra readiness thực tế hay chỉ kiểm tra process?
7. Log ứng dụng có lỗi cấu hình, migration hoặc kết nối dependency không?
8. Ứng dụng có retry khi dependency mất kết nối sau startup không?

### Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| API start trước khi DB sẵn sàng | depends_on dạng ngắn chỉ bảo đảm thứ tự | Dùng service_healthy và healthcheck |
| DB running nhưng API không kết nối được | Process DB đã chạy nhưng chưa nhận query | Kiểm tra healthcheck và readiness |
| Healthcheck luôn unhealthy | Thiếu curl/wget/pg_isready hoặc sai command | Kiểm tra công cụ trong image và chạy probe thủ công |
| DB healthy nhưng API vẫn lỗi | Probe chỉ kiểm tra server, chưa kiểm tra schema/credential cần thiết | Tạo readiness check phù hợp và retry ở ứng dụng |
| Migration thất bại nhưng API vẫn start | Không dùng service_completed_successfully hoặc migration không báo exit code đúng | Ràng buộc dependency và trả exit code chính xác |
| Container unhealthy nhưng không restart | Healthcheck không tự restart process | Dùng app recovery/monitoring hoặc orchestrator phù hợp |
| Compose chờ quá lâu | Startup chậm, probe sai hoặc retries/timeout không hợp lý | Xem health log, điều chỉnh start_period và timeout |
| Healthcheck gây tải lớn | Probe chạy quá thường xuyên hoặc truy vấn nặng | Dùng endpoint nhẹ và tăng interval phù hợp |

## 14. Những giới hạn của depends_on và healthcheck

depends_on chỉ điều phối dependency được khai báo trong cùng Compose application. Nó không tự quản lý mọi dependency bên ngoài, ví dụ database managed service, API bên thứ ba hoặc hệ thống message broker không nằm trong project. Với dependency bên ngoài, ứng dụng phải retry và kiểm tra readiness theo cơ chế riêng.

Healthcheck cũng không phải monitoring đầy đủ. Nó thường chạy từ bên trong container và kiểm tra một điều kiện đơn giản. Một service có thể healthy theo probe nhưng vẫn lỗi một chức năng nghiệp vụ; ngược lại, probe có thể unhealthy vì một dependency phụ không thiết yếu.

Không nên tạo dependency cycle, ví dụ api phụ thuộc db trong khi db lại cần api để được đánh dấu healthy. Dependency graph nên có hướng rõ ràng và startup order có thể xác định.

Nếu nhiều replica cùng chạy migration, cần đảm bảo chỉ một migration coordinator hoặc công cụ migration có locking. depends_on không phải distributed lock và không ngăn một pipeline khác chạy migration đồng thời.

Compose không thay thế orchestrator production khi cần scheduling trên nhiều node, self-healing, rolling update, readiness/liveness probe riêng, autoscaling hoặc policy điều phối nâng cao.

## 15. Checklist thiết kế startup dependency

| Câu hỏi | Điều cần xác nhận |
| --- | --- |
| Dependency nào phải start trước? | Khai báo depends_on đúng service |
| Chỉ cần thứ tự start hay phải chờ readiness? | Chọn service_started hoặc service_healthy |
| Dependency có healthcheck không? | Probe phải chạy được trong image |
| Probe có kiểm tra điều kiện cần cho client không? | Ưu tiên readiness thật, không chỉ process tồn tại |
| Startup có thể kéo dài không? | Cấu hình start_period, interval, timeout, retries |
| Có job migration/seed một lần không? | Dùng service_completed_successfully |
| Migration có báo lỗi bằng exit code không? | Không cho API start nếu migration thất bại |
| Ứng dụng có retry không? | Xử lý dependency chậm hoặc mất kết nối sau startup |
| Shutdown có graceful không? | Xử lý SIGTERM và stop_grace_period |
| Có quan sát health/log không? | Kiểm tra compose ps, inspect và logs |
| Có dependency ngoài Compose không? | Xử lý readiness và retry trong ứng dụng |
| Có chạy nhiều replica/job đồng thời không? | Thiết kế locking hoặc migration coordinator |

## Những ngộ nhận thường gặp

**“depends_on bảo đảm database đã sẵn sàng.”** Dạng ngắn chỉ bảo đảm dependency được start trước. Muốn chờ health phải dùng condition service_healthy và khai báo healthcheck.

**“Container running nghĩa là ứng dụng ready.”** Process có thể đang recovery, migrate hoặc nạp dữ liệu. Running và healthy là hai trạng thái khác nhau.

**“Healthcheck thất bại sẽ tự restart container.”** Docker ghi nhận unhealthy nhưng không tự restart process chỉ vì healthcheck thất bại. Restart policy chủ yếu phản ứng khi process kết thúc.

**“service_healthy bảo đảm mọi truy vấn nghiệp vụ đều thành công.”** Healthcheck chỉ kiểm tra điều kiện được viết trong probe. Probe cần đủ sát với readiness mà service phụ thuộc cần.

**“depends_on xử lý mọi lỗi kết nối trong suốt vòng đời.”** Compose điều phối lúc khởi động. Ứng dụng vẫn cần retry/reconnect khi dependency mất kết nối sau đó.

**“Migration có thể chạy đồng thời an toàn vì Compose đã có depends_on.”** depends_on không cung cấp distributed locking. Migration cần cơ chế chống chạy đồng thời và xử lý lỗi.

**“docker compose up --wait thay thế healthcheck.”** Wait chỉ có thể chờ trạng thái mà Compose quan sát được. Muốn biết service healthy, phải có healthcheck phù hợp.

## Kết luận

depends_on mô tả quan hệ giữa các service và thứ tự Compose khởi động hoặc dừng chúng. Dạng ngắn chỉ chờ dependency được start; dạng dài có thể chờ service_healthy hoặc service_completed_successfully. Healthcheck chạy lệnh kiểm tra trong container và cập nhật trạng thái healthy/unhealthy, nhưng không tự restart container khi probe thất bại.

Để stack khởi động ổn định, hãy xác định rõ dependency cần điều kiện nào, viết healthcheck kiểm tra readiness có ý nghĩa, dùng migration job với service_completed_successfully khi cần và cấu hình startup timeout phù hợp. Ứng dụng vẫn phải retry/reconnect vì dependency có thể mất kết nối sau khi toàn stack đã chạy. Kết hợp điều phối Compose, healthcheck, graceful shutdown và khả năng phục hồi ở tầng ứng dụng giúp phân biệt rõ thứ tự chạy với khả năng sẵn sàng phục vụ.
