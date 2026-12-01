# `services` để cung cấp cơ sở dữ liệu hoặc dịch vụ phụ trợ

Trong một pipeline GitLab CI/CD, ứng dụng thường cần những thành phần bên ngoài để chạy kiểm thử hoặc build, chẳng hạn PostgreSQL, MySQL, Redis, MongoDB hoặc message broker. Từ khóa `services` cho phép khai báo các image dịch vụ được khởi chạy cùng job. Job chính kết nối đến các dịch vụ này qua mạng nội bộ của môi trường thực thi.

Service container giúp tạo môi trường kiểm thử có thể tái lập mà không phải cài database hoặc broker trực tiếp vào image của ứng dụng. Mỗi job có vòng đời dịch vụ riêng; service được khởi chạy để phục vụ job và được dọn dẹp khi job kết thúc. Vì vậy, service phù hợp với dependency tạm thời của một job như integration test, contract test hoặc kiểm thử ứng dụng cần cache/broker.

## 1. `services` là gì và hoạt động ra sao?

`services` là từ khóa cấu hình ở cấp job. Mỗi phần tử trong danh sách chỉ định một container image bổ trợ chạy bên cạnh image chính của job.

```yaml
integration_tests:
  stage: test
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
  script:
    - npm ci
    - npm run test:integration
```

Trong ví dụ:

- `image: node:22-alpine` là môi trường chính chạy các lệnh trong `script`.
- `services` yêu cầu Runner khởi chạy thêm container từ image `postgres:16-alpine`.
- `alias: db` đặt hostname để ứng dụng trong job tìm thấy PostgreSQL trên mạng nội bộ.
- `script` cài dependency và chạy integration test, trong đó ứng dụng kết nối đến database.

Service không phải một job độc lập và không có stage, `script` hay trạng thái pipeline riêng. Nó là dependency của job đang khai báo. Khi job kết thúc, Runner dừng và dọn dẹp service container theo cơ chế của executor.

```mermaid
flowchart TD
    J["GitLab job"] --> R["GitLab Runner"]
    R --> B["Build container<br/>image của job"]
    R --> S1["Service container<br/>PostgreSQL: alias db"]
    R --> S2["Service container<br/>Redis: alias redis"]
    B -->|db:5432| S1
    B -->|redis:6379| S2
    B --> T["Script và integration tests"]
    S1 --> T
    S2 --> T
    T --> E["Job kết thúc: dọn service"]
```

Mô hình hostname trong sơ đồ minh họa mạng kiểu Docker executor. Với Kubernetes executor, build và service containers nằm trong cùng pod và chia sẻ network namespace; job thường kết nối service qua `localhost` cùng cổng tương ứng. Hãy dùng hostname phù hợp với executor của runner.

## 2. Khai báo service và đặt alias

Một service tối thiểu có thể khai báo bằng tên image:

```yaml
services:
  - postgres:16-alpine
```

Để cấu hình rõ ràng, nên dùng dạng mapping với `name` và `alias`:

```yaml
services:
  - name: postgres:16-alpine
    alias: db
```

Alias là hostname mà job sử dụng để kết nối đến service trong mạng nội bộ. Nên đặt alias ngắn, dễ nhớ và ổn định như `db`, `redis`, `mq` hoặc `search`. Tránh phụ thuộc vào hostname tự sinh từ tên image vì tên image có thể chứa registry, namespace hoặc dấu phân cách khiến hostname khó đoán.

Khi khai báo nhiều service, mỗi dịch vụ nên có alias riêng:

```yaml
services:
  - name: postgres:16-alpine
    alias: db
  - name: redis:7-alpine
    alias: redis
  - name: rabbitmq:3-management
    alias: mq
```

Trong ví dụ, job có thể kết nối PostgreSQL tại `db:5432`, Redis tại `redis:6379` và RabbitMQ tại `mq` cùng cổng giao thức phù hợp. Các cổng này là cổng dịch vụ bên trong mạng của job; thông thường không cần công khai chúng ra Internet hoặc cấu hình port mapping như khi chạy ứng dụng trên máy cá nhân.

## 3. Cung cấp cấu hình cho database service

Nhiều image database chính thức đọc biến môi trường để khởi tạo database, user hoặc mật khẩu khi container bắt đầu. Ví dụ với PostgreSQL:

```yaml
integration_tests:
  stage: test
  image: registry.example.com/ci/node-postgres:22
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app_test_user
    POSTGRES_PASSWORD: "$CI_TEST_DB_PASSWORD"
    DB_HOST: db
    DB_PORT: "5432"
    DB_NAME: app_test
    DB_USER: app_test_user
    DB_PASSWORD: "$CI_TEST_DB_PASSWORD"
  script:
    - npm ci
    - npm run test:integration
```

Image job trong ví dụ là image CI tùy chỉnh có Node.js và các công cụ cần thiết. `CI_TEST_DB_PASSWORD` phải được khai báo trong CI/CD variables của GitLab; không ghi mật khẩu thật vào `.gitlab-ci.yml` hoặc repository. Các biến `POSTGRES_*` được image PostgreSQL sử dụng để khởi tạo database; các biến `DB_*` là cấu hình mà ứng dụng kiểm thử đọc.

Mỗi image có bộ biến khởi tạo riêng. Ví dụ MySQL thường dùng `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD` và một biến mật khẩu root theo yêu cầu của image. MongoDB cũng có biến riêng để tạo user ban đầu. Cần đọc tài liệu của image đang dùng để xác định tên biến, điều kiện bắt buộc và cách khởi tạo dữ liệu.

### Dữ liệu khởi tạo và schema

Service database chỉ cung cấp tiến trình database. Nó không tự biết schema, migration hoặc dữ liệu mẫu của ứng dụng. Job cần thực hiện các bước chuẩn bị phù hợp trước khi test:

```yaml
script:
  - npm ci
  - npm run db:migrate
  - npm run db:seed:test
  - npm run test:integration
```

Migration và seed nên có tính lặp lại trong môi trường kiểm thử. Tránh dùng dữ liệu sản xuất hoặc credential sản xuất cho service tạm thời. Khi test song song, mỗi job nên có database/schema riêng hoặc cách cô lập dữ liệu để các job không ghi đè lẫn nhau.

## 4. Kết nối nhiều dịch vụ phụ trợ

Một ứng dụng có thể cần database, cache và message broker cùng lúc. Khai báo tất cả trong `services` giúp job dựng một môi trường integration nhất quán:

```yaml
integration_tests:
  stage: test
  image: registry.example.com/ci/node-postgres:22
  services:
    - name: postgres:16-alpine
      alias: db
    - name: redis:7-alpine
      alias: redis
    - name: rabbitmq:3-alpine
      alias: mq
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app_test_user
    POSTGRES_PASSWORD: "$CI_TEST_DB_PASSWORD"
    DB_HOST: db
    DB_PORT: "5432"
    REDIS_HOST: redis
    REDIS_PORT: "6379"
    AMQP_HOST: mq
    AMQP_PORT: "5672"
  script:
    - npm ci
    - npm run test:integration
```

Job chính kết nối từng dịch vụ bằng alias và cổng. Nếu chạy bằng Kubernetes executor, hãy điều chỉnh host theo network namespace chung của pod, thường là `localhost`, đồng thời bảo đảm các service dùng các cổng khác nhau.

Chỉ khai báo những dependency mà test thực sự cần. Mỗi service làm tăng thời gian tải image, mức sử dụng CPU/memory và độ phức tạp khi chẩn đoán. Một job unit test thuần túy thường không cần khởi chạy cả database và broker; dành các service nặng cho integration test hoặc contract test.

## 5. Chờ service sẵn sàng trước khi chạy test

Container đã được tạo hoặc đang ở trạng thái running không có nghĩa ứng dụng bên trong đã sẵn sàng nhận kết nối. Database có thể còn đang khởi tạo data directory, áp dụng cấu hình hoặc tạo user; broker cũng cần thời gian mở cổng và khôi phục trạng thái.

GitLab Runner có cơ chế chờ service thông qua các cổng được image công bố. Cơ chế này giúp phát hiện một số trường hợp container chưa mở cổng, nhưng không thay thế health check ở mức ứng dụng. Một cổng có thể mở trước khi database hoàn tất khởi tạo hoặc trước khi user/schema có thể sử dụng.

Nên có bước chờ với thời gian giới hạn và thông báo rõ nguyên nhân khi hết hạn. Ví dụ, nếu image job có PostgreSQL client:

```yaml
script:
  - npm ci
  - |
    deadline=$((SECONDS + 45))
    until pg_isready -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER"; do
      if [ "$SECONDS" -ge "$deadline" ]; then
        echo "Database did not become ready within 45 seconds" >&2
        exit 1
      fi
      sleep 1
    done
  - npm run test:integration
```

Đoạn lệnh giả định shell là Bash và image CI có `pg_isready`. Nếu runner dùng `sh` hoặc image không có PostgreSQL client, hãy dùng script chờ phù hợp với shell và công cụ có sẵn. Có thể thay bằng retry có backoff trong chính ứng dụng test, miễn là thời gian chờ có giới hạn và lỗi kết nối cuối cùng vẫn làm job thất bại.

Một health check tốt nên kiểm tra đúng điều kiện mà test cần: database chấp nhận kết nối bằng user dự kiến, schema đã sẵn sàng hoặc broker có thể nhận request. Chỉ kiểm tra TCP port đôi khi chưa đủ.

## 6. Tùy chỉnh lệnh khởi động của service

Một số image cho phép truyền tham số khởi động để thay đổi cấu hình tiến trình. GitLab hỗ trợ thuộc tính `command` trong phần tử service:

```yaml
services:
  - name: redis:7-alpine
    alias: redis
    command: ["redis-server", "--appendonly", "no"]
```

`command` thay đổi tham số được truyền cho chương trình trong container theo cách image hỗ trợ. Cú pháp và hiệu lực thực tế phụ thuộc `ENTRYPOINT`/`CMD` của image. Hãy kiểm tra cách image chính thức xử lý tham số trước khi dùng cấu hình tùy chỉnh.

Nếu cần thay đổi sâu hơn, chẳng hạn file cấu hình, plugin hoặc chứng thư, hãy tạo image service riêng hoặc mount cấu hình bằng cơ chế mà Runner administrator cho phép. Không nên dựa vào việc sửa file bên trong container từ job chính, vì hai container thường không chia sẻ filesystem trừ khi có volume mount chung.

## 7. Khác biệt mạng giữa các executor

Hostname để truy cập service phụ thuộc executor và cấu hình network:

| Executor | Cách kết nối phổ biến | Điều cần kiểm tra |
|---|---|---|
| Docker executor | Job kết nối service bằng alias, ví dụ `db:5432`. | Runner phải cấu hình mạng cho job và service cùng nhìn thấy alias DNS. |
| Kubernetes executor | Build và service containers trong cùng pod chia sẻ network namespace; thường kết nối qua `localhost` và cổng dịch vụ. | Các service không được chiếm cùng một cổng; cấu hình service và pod phải được Runner hỗ trợ. |
| Shell executor | Không tự tạo service container từ image bằng `services`. | Cần dịch vụ có sẵn trên máy runner hoặc một cách khởi chạy dependency riêng bên ngoài keyword này. |

Ví dụ `DB_HOST: db` phù hợp với Docker executor khi service có alias `db`. Nếu chuyển job sang Kubernetes executor, cần kiểm tra lại host và thường đổi thành `localhost`. Không nên sao chép nguyên cấu hình kết nối giữa các executor mà không kiểm tra topology mạng.

## 8. Biến môi trường và bảo vệ thông tin nhạy cảm

Job variables thường được truyền vào môi trường thực thi và có thể được service container sử dụng để khởi tạo dịch vụ. Điều này rất tiện cho database test, nhưng cũng có nghĩa service image có thể nhận dữ liệu cấu hình nhạy cảm.

Thực hành phù hợp:

- Lưu mật khẩu, token và key trong CI/CD variables hoặc secret manager tích hợp.
- Dùng biến dành riêng cho môi trường test; không tái sử dụng credential production.
- Đánh dấu biến nhạy cảm là masked và protected khi phù hợp với phạm vi branch/tag.
- Chỉ chạy service image từ registry và nhà cung cấp đáng tin cậy.
- Ghim version hoặc digest của image để tránh thay đổi ngoài dự kiến.
- Không in toàn bộ môi trường bằng `env`, `printenv` hoặc log cấu hình có chứa secret.
- Không truyền secret cho job hoặc service không cần đến nó.

Masking giúp che giá trị trong log theo quy tắc của GitLab, nhưng không ngăn tiến trình trong container đọc biến môi trường. Một service image không đáng tin cậy có thể gửi dữ liệu ra ngoài. Hãy xem service container là một phần của workload nhận quyền và dữ liệu mà job cung cấp.

## 9. Vòng đời dữ liệu và tính cô lập giữa các job

Service container thường được tạo mới cho mỗi job và bị dọn dẹp khi job kết thúc. Database data directory, Redis state hoặc queue trong service tạm không tự động tồn tại để job ở stage sau sử dụng.

Nếu hai job cần cùng một loại database, mỗi job nên tự khởi chạy service và tự tạo dữ liệu kiểm thử của mình. Không dùng service của job trước như một server dùng chung cho pipeline. Nếu cần lưu kết quả giữa các job, hãy dùng artifacts, cache hoặc một hệ thống lưu trữ bên ngoài được quản lý riêng.

Đối với kiểm thử song song, cần tránh chia sẻ cùng một database/schema có thể ghi đè dữ liệu. Có thể tạo database theo job ID, dùng namespace/schema riêng, hoặc reset dữ liệu trước mỗi lượt test. Dữ liệu fixture nên có thể tái tạo để việc chạy lại job không phụ thuộc trạng thái cũ.

## 10. Những lỗi thường gặp khi dùng services

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `connection refused` | Service chưa sẵn sàng hoặc ứng dụng dùng sai cổng. | Thêm bước chờ có timeout; xác nhận cổng service lắng nghe. |
| `getaddrinfo ENOTFOUND db` | Alias không đúng hoặc executor/network không phân giải hostname đó. | Kiểm tra `alias`, network của Docker executor hoặc dùng `localhost` với Kubernetes executor. |
| `ImagePullBackOff` hoặc lỗi tải service image | Sai tên/tag, registry riêng thiếu thông tin xác thực hoặc registry không truy cập được. | Kiểm tra image reference, pull credentials và quyền truy cập registry. |
| Database khởi động nhưng test báo authentication failed | User/password hoặc database name không khớp biến khởi tạo của image. | Kiểm tra biến môi trường và cách image chính thức khởi tạo user/database. |
| Test chạy không ổn định | Job bắt đầu trước khi service sẵn sàng hoặc test phụ thuộc dữ liệu còn sót. | Dùng readiness check, seed/reset dữ liệu và timeout rõ ràng. |
| Service hết bộ nhớ hoặc bị dừng | Resource runner/node không đủ hoặc cấu hình service quá nặng. | Theo dõi log và metrics; dùng image phù hợp, giới hạn concurrency hoặc điều chỉnh tài nguyên runner. |
| Job không thấy file cấu hình service | Hai container không chia sẻ filesystem. | Truyền cấu hình qua biến, image riêng hoặc volume mount được hỗ trợ. |
| Service hoạt động ở Docker nhưng lỗi ở Kubernetes | Khác biệt hostname/network namespace. | Kiểm tra executor và dùng đúng host/port theo môi trường. |

Khi điều tra, hãy xem log service container nếu Runner cung cấp, log job, trạng thái pod/container và thời điểm service mở cổng. Một lỗi kết nối có thể đến từ DNS, port, readiness, authentication hoặc network policy; cần phân loại trước khi thay đổi script.

## 11. Ví dụ hoàn chỉnh: integration test với PostgreSQL và Redis

Ví dụ sau minh họa một job cần database và cache để kiểm thử tích hợp:

```yaml
stages:
  - verify

integration_tests:
  stage: verify
  image: registry.example.com/ci/node-postgres:22
  services:
    - name: postgres:16-alpine
      alias: db
    - name: redis:7-alpine
      alias: redis
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app_test_user
    POSTGRES_PASSWORD: "$CI_TEST_DB_PASSWORD"
    DB_HOST: db
    DB_PORT: "5432"
    DB_NAME: app_test
    DB_USER: app_test_user
    DB_PASSWORD: "$CI_TEST_DB_PASSWORD"
    REDIS_HOST: redis
    REDIS_PORT: "6379"
  script:
    - npm ci
    - npm run db:migrate
    - npm run db:seed:test
    - npm run test:integration
```

Ví dụ giả định repository có các script npm tương ứng, image CI chứa Node.js cùng PostgreSQL client, runner dùng Docker executor với alias DNS hoạt động, và biến `CI_TEST_DB_PASSWORD` đã được cấu hình trong GitLab. Nếu dùng Kubernetes executor, cần điều chỉnh `DB_HOST` và `REDIS_HOST` theo network namespace của pod. Trong pipeline thực tế, nên bổ sung bước chờ database/Redis sẵn sàng trước migration và test.

Luồng xử lý:

1. Runner tạo môi trường job từ image CI và khởi chạy PostgreSQL cùng Redis.
2. Job sử dụng alias `db` và `redis` để kết nối tới hai service.
3. Các biến `POSTGRES_*` khởi tạo database; biến `DB_*` và `REDIS_*` cấu hình ứng dụng.
4. Job cài dependency, chạy migration, tạo dữ liệu test rồi chạy integration test.
5. Khi job kết thúc, Runner dừng các service container; job khác sẽ tạo môi trường riêng khi cần.

## 12. Ghi nhớ

`services` bổ sung database, cache hoặc broker cho một job bằng các container chạy cùng môi trường thực thi. Hãy khai báo image rõ ràng, đặt alias ổn định, cấu hình biến môi trường theo tài liệu của service và chờ readiness trước khi chạy test. Host kết nối phụ thuộc executor: Docker thường dùng alias DNS, Kubernetes thường dùng `localhost`, còn Shell executor không tự tạo service container từ image. Dữ liệu service có vòng đời theo job, vì vậy mỗi job cần tự chuẩn bị dữ liệu kiểm thử. Bảo vệ secret, tin cậy image và theo dõi log service sẽ giúp integration pipeline ổn định, an toàn và dễ điều tra.
