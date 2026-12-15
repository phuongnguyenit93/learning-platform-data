# Sử dụng service container cho cơ sở dữ liệu và phụ thuộc kiểm thử

Một unit test có thể chạy hoàn toàn trong bộ nhớ, nhưng **integration test** thường cần kết nối với những hệ thống mà ứng dụng thực sự sử dụng: PostgreSQL/MySQL để lưu dữ liệu, Redis để cache, một message broker để phát sự kiện hoặc API giả lập để kiểm tra giao tiếp HTTP. Nếu nhóm dùng chung database staging hoặc một dịch vụ đang chạy trên laptop của lập trình viên, kết quả kiểm thử có thể phụ thuộc dữ liệu cũ, cấu hình mạng hoặc tình trạng của người khác. **Service container** trong **Bitbucket Pipelines Cloud** là cách tạo **phụ thuộc tạm thời cho từng bước build**, làm bài kiểm tra dễ tái hiện hơn.

Bài học thuộc chương **Pipeline nâng cao** của mô-đun **COLLABORATION_BITBUCKET**. Người học kết hợp service container với workspace/repository Git, branch, pull request (PR), code review, merge checks, Pipelines, webhook, self-hosted runner và bảo mật để kiểm tra thay đổi mã trước khi nhóm tích hợp hoặc phát hành.

> **Điểm cần nhớ:** Service container được khai báo dưới `definitions: services` nhưng **chỉ thực sự khởi chạy khi step dùng `services: - <tên>`**. Trong môi trường Linux Docker được hỗ trợ, build container và các service container của **cùng step** chia sẻ network và ứng dụng thường kết nối qua **`127.0.0.1:<port>`**. Bitbucket **không tự đợi PostgreSQL/Redis/MySQL hoàn tất khởi tạo**; phải thêm readiness check có timeout trước khi chạy migration và integration tests.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa **build container**, **service container**, **Docker-in-Docker service**, **cache**, **artifact** và database staging.
2. Khai báo đúng service dưới `definitions.services` và gắn nó vào một step bằng `step.services`.
3. Kết nối ứng dụng tới PostgreSQL, MySQL và Redis bằng host/port phù hợp với môi trường Pipelines.
4. Viết readiness check có **deadline và thông báo lỗi**, tránh dùng `sleep` cố định rồi giả định dịch vụ đã sẵn sàng.
5. Sử dụng **secured repository variables** cho thông tin đăng nhập, phân biệt biến chạy trong service với biến trong build container.
6. Tính ngân sách bộ nhớ khi một step chạy nhiều services, biết giới hạn số container và lựa chọn `size` phù hợp.
7. Giải thích vòng đời **service theo step**, các hệ quả với parallel steps, migration, fixture, cache và test isolation.
8. Phân biệt self-hosted **Linux Docker runner** với **Linux Shell/Windows/macOS shell runners** về khả năng hỗ trợ service containers.
9. Phân tích lỗi startup, DNS, connection refused, authentication, OOM, port collision và lỗi test không ổn định.
10. Tích hợp kiểm thử với PR, Code Insights/commit status và merge checks mà không đánh đồng “đã kết nối DB” với “mã đã được chấp thuận”.

## 2. Kiến trúc: build container và service container

Khi Pipelines chạy một step dùng database service, nền tảng tạo **môi trường build** cho lệnh trong `script` và **container riêng** cho dịch vụ đã khai báo. Hai thành phần có vòng đời gắn với step và có cơ chế giao tiếp mạng do Bitbucket cấu hình.

~~~mermaid
flowchart TD
    G["Push hoặc Pull Request trên Bitbucket"] --> P["Bitbucket Pipelines: integration-test step"]
    P --> B["Build container: Node.js / Java / Python + test runner"]
    P --> D["Service: PostgreSQL port 5432"]
    P --> R["Service: Redis port 6379"]
    P --> W["Service: API stub port 8080, nếu cần"]
    B -->|"127.0.0.1:5432"| D
    B -->|"127.0.0.1:6379"| R
    B -->|"127.0.0.1:8080"| W
    B --> T["Test result + logs + build status"]
    T --> M["PR review / merge checks"]
~~~

### 2.1. Những khái niệm cần phân biệt

| Khái niệm | Vai trò | Có giữ dữ liệu sau khi step kết thúc? |
| --- | --- | --- |
| **Build container** | Chạy lệnh trong `script`, cài dependencies, migration và test runner | Không nên dựa vào filesystem container để giữ dữ liệu cho step khác |
| **Service container** | Chạy PostgreSQL, Redis, MySQL, MongoDB, stub API hoặc broker phụ trợ | **Không**; là phụ thuộc tạm thời của step |
| **`definitions.services`** | Mô tả image, memory và variables của service có thể tái sử dụng | Chỉ là cấu hình, chưa tạo container |
| **`step.services`** | Chọn những service chạy với **step hiện tại** | Gắn theo step |
| **Docker service / DinD** | Cho phép chạy lệnh `docker build`, `docker run`, pipes... theo runtime | **Khác** database service |
| **Cache** | Tăng tốc dependency downloads, ví dụ npm/Maven | Có thể tái sử dụng giữa các lần build, không phải database state |
| **Artifact** | Truyền file kết quả giữa các steps, ví dụ coverage/JUnit XML | Có cơ chế lưu theo cấu hình; không phải một DB server chạy xuyên steps |
| **Staging database** | Database triển khai dài hạn ngoài pipeline | Không nên dùng chung làm nguồn dữ liệu cho test PR không tin cậy |

Ví dụ Redis được định nghĩa trong YAML không đồng nghĩa một Redis đang chạy ở tất cả steps. Một bước chỉ chạy lint có thể **không khai báo service**, tiết kiệm tài nguyên. Bước integration test mới khai báo PostgreSQL/Redis.

### 2.2. Vòng đời của service

~~~text
PR tạo/cập nhật
   ↓
Pipelines chọn step integration
   ↓
Bitbucket khởi tạo build container và service containers
   ↓
script đợi services sẵn sàng → chạy migration/seed → chạy test
   ↓
step kết thúc → services của step không còn là DB có thể kết nối
   ↓
step khác (nếu cần DB) được cấp service instance của chính nó
~~~

**Không dùng một bước `npm run db:migrate` có PostgreSQL service rồi mong bước `npm run test:integration` kế tiếp truy cập lại database ấy nếu bước sau không khai báo service.** Kể cả khi cùng tên service được dùng ở hai bước, không nên giả định dữ liệu khởi tạo của bước trước còn tồn tại.

## 3. Điều kiện tiên quyết và phạm vi sản phẩm

### 3.1. Bitbucket Cloud và Pipelines

- Có repository Bitbucket Cloud đã bật **Bitbucket Pipelines**.
- File cấu hình `bitbucket-pipelines.yml` nằm ở **root repository** và hợp lệ.
- Có quyền sửa repository/branch, tạo PR và đọc log build theo quy định.
- Image build và image service có thể được pull từ registry tương ứng.
- Bộ công cụ test thực sự tồn tại trong dự án: ví dụ `npm run test:integration`, Flyway, Alembic, Prisma, Maven hay Gradle.
- Có **test data/schema/migrations** an toàn, không cần dữ liệu production.
- Có đủ bộ nhớ và runner tương thích (mục 11).

Nội dung bài tập giả sử môi trường **Linux Docker chạy Pipelines Cloud**. Cấu hình `services` ở đây là thuộc **Bitbucket Pipelines Cloud**; nếu dùng **Bitbucket Data Center**, tổ chức thường triển khai CI bằng Jenkins/Bamboo/giải pháp khác và dùng service containers theo cú pháp của chính hệ thống CI đó, **không sao chép YAML Pipelines Cloud sang Data Center**.

### 3.2. Chọn loại test đúng mức

| Loại test | Có cần service container? | Ví dụ |
| --- | --- | --- |
| Unit test thuần | Thường **không** | Hàm tính phí vận chuyển, validation |
| Contract/schema test | Tùy trường hợp | Kiểm tra JSON schema không cần DB |
| Integration test | Thường **có** | Repository/DAO truy vấn PostgreSQL thật |
| Cache integration test | Có khi hành vi Redis quan trọng | TTL, invalidation, key collision |
| Messaging integration test | Có nếu cần broker thật | Publish/consume RabbitMQ |
| External API contract test | Có thể dùng **stub HTTP service** | Timeout, lỗi 429/500 và payload từ nhà cung cấp |
| End-to-end production-like test | Có thể dùng hệ thống riêng, không nhất thiết mỗi service container | Kiểm tra deployment staging có kiểm soát |

**Không đưa mọi phụ thuộc bên ngoài vào service chỉ để bắt chước production.** Chọn dịch vụ cung cấp tín hiệu kiểm thử có giá trị; mock những API phải trả phí, phụ thuộc mạng không ổn định hoặc có dữ liệu nhạy cảm.

## 4. Cú pháp cơ bản của service container

Đây là ví dụ tối giản đúng cấu trúc file `bitbucket-pipelines.yml`:

~~~yaml
image: node:22-bookworm

definitions:
  services:
    redis:
      image: redis:7-alpine

pipelines:
  default:
    - step:
        name: Check Redis connectivity
        services:
          - redis
        script:
          - apt-get update -qq
          - apt-get install -y --no-install-recommends redis-tools
          - redis-cli -h 127.0.0.1 -p 6379 ping
~~~

**Giải thích từng phần:**

- `image: node:22-bookworm` là **build image**: chạy lệnh shell/redis-cli.
- `definitions.services.redis.image` là **service image**: khởi chạy Redis riêng.
- `step.services: - redis` là phần **kích hoạt** service trong step.
- Lệnh `redis-cli -h 127.0.0.1 -p 6379 ping` liên lạc Redis ở cùng step; khi service đã sẵn sàng, trả `PONG`.
- Ví dụ này chưa có readiness retry; Redis có thể chưa khởi động xong. Phần sau sẽ xử lý đúng.

**Không cần `ports:` của Docker Compose** và không sử dụng host `redis` theo mặc định trong Linux Docker Pipelines: Atlassian mô tả các service và build container dùng **localhost/127.0.0.1**. Với PostgreSQL/MySQL, `127.0.0.1` tránh trường hợp client hiểu `localhost` thành Unix socket hoặc thử IPv6.

### 4.1. Các thành phần cấu hình

| Nơi khai báo | Khóa | Tác dụng |
| --- | --- | --- |
| Top-level | `image` | Chọn build image |
| `definitions.services.<service>` | `image` | Chọn Docker image của service |
| `definitions.services.<service>` | `variables` | Đưa biến môi trường vào service container |
| `definitions.services.<service>` | `memory` | Giới hạn RAM của service theo MB |
| `pipelines...step` | `services` | Chọn service nào được khởi chạy |
| `pipelines...step` | `size` | Cấp ngân sách tổng RAM/CPU cho step |
| `pipelines...step` | `script` | Chờ sẵn sàng, migration, fixture và chạy test |
| `pipelines...step` | `runs-on` | Chọn self-hosted runner khi cần |

**Lưu ý:** `type: docker` trong `definitions.services` dùng cho **Docker-in-Docker service** có tên tùy chỉnh theo tài liệu; **không thêm `type: docker` vào PostgreSQL/Redis** như thể mọi service đều cần nó.

## 5. PostgreSQL service cho integration test

### 5.1. Chọn image và thông tin kết nối

Ví dụ dùng PostgreSQL 16 image trên Docker Hub và database chỉ dùng cho kiểm thử:

~~~text
Docker image      : postgres:16-alpine
Database          : checkout_test
User              : ci_test
Password          : biến secured CI_DB_PASSWORD
Network host      : 127.0.0.1
Network port      : 5432
Data persistence  : không dựa vào giữa steps
~~~

Đây là **thông số ví dụ**, không phải credential cố định của dự án. Chọn tag image có chủ đích, không dùng `latest` khi muốn build lặp lại ổn định. Với yêu cầu reproducibility cao, cân nhắc pin **image digest** kèm quy trình cập nhật bản vá.

### 5.2. Cấu hình một bước PostgreSQL hoàn chỉnh

Giả sử dự án Node.js có `package-lock.json` và các scripts `db:migrate:test`, `test:integration` được định nghĩa trong `package.json`. Đây là cấu hình:

~~~yaml
image: node:22-bookworm

definitions:
  services:
    postgres:
      image: postgres:16-alpine
      memory: 1024
      variables:
        POSTGRES_DB: checkout_test
        POSTGRES_USER: ci_test
        POSTGRES_PASSWORD: $CI_DB_PASSWORD

pipelines:
  pull-requests:
    '**':
      - step:
          name: PostgreSQL integration tests
          services:
            - postgres
          script:
            - test -n "$CI_DB_PASSWORD" || { echo "Missing test DB password"; exit 1; }
            - apt-get update -qq
            - apt-get install -y --no-install-recommends postgresql-client
            - |
              ready=0
              for attempt in $(seq 1 30); do
                if pg_isready -h 127.0.0.1 -p 5432 -U ci_test -d checkout_test >/dev/null 2>&1; then
                  ready=1
                  break
                fi
                sleep 2
              done
              if [ "$ready" != "1" ]; then
                echo "PostgreSQL not ready after 60s"
                exit 1
              fi
            - export PGHOST=127.0.0.1
            - export PGPORT=5432
            - export PGUSER=ci_test
            - export PGDATABASE=checkout_test
            - export PGPASSWORD="$CI_DB_PASSWORD"
            - psql -X -v ON_ERROR_STOP=1 -Atqc "SELECT current_database()"
            - npm ci
            - npm run db:migrate:test
            - npm run test:integration
~~~

**Điều gì xảy ra khi chạy?**

1. PR nội bộ kích hoạt pipeline vì key `pull-requests: '**'`.
2. Step được cấp build container Node và service container PostgreSQL.
3. Image PostgreSQL khởi tạo database/user từ `POSTGRES_*`.
4. Script đảm bảo `CI_DB_PASSWORD` có giá trị, cài PostgreSQL client và **đợi port dịch vụ đáp ứng**.
5. Các biến `PGHOST`, `PGPORT`, `PGUSER`, `PGDATABASE`, `PGPASSWORD` giúp `psql` và những ứng dụng PostgreSQL hỗ trợ libpq kết nối.
6. Lệnh `SELECT current_database()` là bước **kiểm tra đăng nhập thực**, không chỉ kiểm tra port mở.
7. Dự án chạy migration/schema test, rồi integration tests.
8. Nếu lệnh test thất bại, step được đánh dấu failed theo hành vi Pipeline; kết quả xuất hiện trong PR/build.

**Điều kiện để ví dụ chạy thật:** repository phải có scripts trên; mã ứng dụng phải đọc những biến kết nối thích hợp (hoặc ánh xạ chúng sang `DATABASE_URL` an toàn); Pipelines phải được bật; secured variable `CI_DB_PASSWORD` phải được cấu hình. Không copy nguyên mẫu rồi kết luận service sai nếu `npm run db:migrate:test` chưa tồn tại.

### 5.3. Tại sao readiness chưa đủ nếu password sai?

`pg_isready` cho biết PostgreSQL **có chấp nhận kết nối hay không**, **không xác nhận user/password/database đã đúng trong mọi trường hợp**. Vì thế ví dụ tiếp tục dùng:

~~~bash
psql -X -v ON_ERROR_STOP=1 -Atqc "SELECT current_database()"
~~~

Lệnh này phải thực sự kết nối vào `checkout_test` bằng user đã chọn; nếu sai mật khẩu hoặc DB không tồn tại, step dừng. **Không in `PGPASSWORD` hoặc URL database chứa password ra log.**

### 5.4. Migrations, fixtures và cleanup

Khi database sẵn sàng:

~~~text
1. Verify database connection
2. Apply migrations từ repository hiện tại
3. Seed bộ fixture nhỏ và xác định được
4. Run integration tests
5. Xuất JUnit/coverage nếu có
6. Kết thúc step; không cần giữ DB dùng lâu dài
~~~

Tránh hardcode các câu SQL “DROP DATABASE” trên staging/production. Script migration dành cho CI phải **kiểm tra tên DB/test environment** trước khi dọn dữ liệu; tốt nhất dùng database riêng do service container tạo, không có đường mạng tới DB thật.

## 6. Redis service cho cache và kiểm thử TTL

Redis thường dùng để cache session, mã giảm giá, rate-limit counter hoặc pub/sub. Nếu unit test chỉ kiểm tra interface, một fake in-memory có thể đủ; nhưng integration test hành vi **TTL, key expiry, atomic operations hoặc Redis protocol** cần Redis thật.

### 6.1. Ví dụ pipeline Redis

~~~yaml
image: node:22-bookworm

definitions:
  services:
    redis-cache:
      image: redis:7-alpine
      memory: 256

pipelines:
  pull-requests:
    '**':
      - step:
          name: Redis cache integration tests
          services:
            - redis-cache
          script:
            - apt-get update -qq
            - apt-get install -y --no-install-recommends redis-tools
            - |
              ready=0
              for attempt in $(seq 1 30); do
                if [ "$(redis-cli -h 127.0.0.1 -p 6379 ping 2>/dev/null)" = "PONG" ]; then
                  ready=1
                  break
                fi
                sleep 1
              done
              if [ "$ready" != "1" ]; then
                echo "Redis not ready"
                exit 1
              fi
            - export REDIS_HOST=127.0.0.1
            - export REDIS_PORT=6379
            - npm ci
            - npm run test:cache
~~~

**Lưu ý:** Redis image mặc định có thể không yêu cầu mật khẩu. Mẫu này chỉ phù hợp **service tạm thời, cô lập trong step thử**, không phải cấu hình Redis production được phép mở trên Internet. Nếu bài test yêu cầu ACL/TLS/password hoặc Redis Cluster, cần service image/entrypoint và thông tin kết nối phù hợp hơn.

### 6.2. Ví dụ kiểm thử hành vi

Giả sử test muốn xác minh cache tự hết hạn:

~~~text
1. Set key coupon:PAY-241 với TTL 2 giây.
2. GET ngay sau SET -> nhận giá trị.
3. Đợi TTL hết + khoảng an toàn, GET -> không còn giá trị.
4. Kiểm tra ứng dụng fallback sang database.
~~~

**Không viết bài test phụ thuộc chính xác từng mili giây** của lịch hệ điều hành/CI. Tránh sleep quá ngắn và xử lý bất định; với nhiều logic có thể test TTL theo cơ chế polling hoặc fake clock ở lớp unit, chỉ kiểm chứng phần tương tác Redis thật ở integration test.

## 7. Một step dùng đồng thời PostgreSQL và Redis

Ứng dụng Checkout có thể đọc đơn hàng từ PostgreSQL và cache coupon trong Redis. Khi đó nên chạy cả hai services **trong cùng step** để một test kiểm tra đường dữ liệu end-to-end ở mức ứng dụng.

### 7.1. Ví dụ nhiều service có ngân sách RAM rõ ràng

~~~yaml
image: node:22-bookworm

definitions:
  services:
    db:
      image: postgres:16-alpine
      memory: 2048
      variables:
        POSTGRES_DB: checkout_test
        POSTGRES_USER: ci_test
        POSTGRES_PASSWORD: $CI_DB_PASSWORD
    cache:
      image: redis:7-alpine
      memory: 256

pipelines:
  pull-requests:
    '**':
      - step:
          name: Checkout DB + Redis integration
          size: 2x
          services:
            - db
            - cache
          script:
            - test -n "$CI_DB_PASSWORD" || { echo "Missing CI_DB_PASSWORD"; exit 1; }
            - apt-get update -qq
            - apt-get install -y --no-install-recommends postgresql-client redis-tools
            - |
              db_ready=0
              cache_ready=0
              for attempt in $(seq 1 30); do
                pg_isready -h 127.0.0.1 -p 5432 -U ci_test -d checkout_test >/dev/null 2>&1 && db_ready=1
                [ "$(redis-cli -h 127.0.0.1 -p 6379 ping 2>/dev/null)" = "PONG" ] && cache_ready=1
                [ "$db_ready" = "1" ] && [ "$cache_ready" = "1" ] && break
                sleep 2
              done
              if [ "$db_ready" != "1" ] || [ "$cache_ready" != "1" ]; then
                echo "Required service(s) unavailable"
                exit 1
              fi
            - export PGHOST=127.0.0.1
            - export PGPORT=5432
            - export PGUSER=ci_test
            - export PGDATABASE=checkout_test
            - export PGPASSWORD="$CI_DB_PASSWORD"
            - export REDIS_HOST=127.0.0.1
            - export REDIS_PORT=6379
            - psql -X -v ON_ERROR_STOP=1 -Atqc "SELECT 1"
            - npm ci
            - npm run db:migrate:test
            - npm run test:integration
~~~

**Điểm khác với Docker Compose thường thấy:** app không dùng `db:5432` hay `cache:6379` mà dùng `127.0.0.1:5432` và `127.0.0.1:6379` trong Pipelines Linux Docker. **Tên `db` và `cache` ở đây là tên service trong YAML, không phải hostname DNS tự động.**

**Kịch bản sau khi mã thay đổi:**

1. Developer push branch hoặc cập nhật PR.
2. Pipeline chạy integration step có cả PostgreSQL và Redis.
3. Migration tạo schema trên database tạm.
4. Test ghi đơn hàng vào PostgreSQL, cache trạng thái coupon ở Redis, xóa/invalidate và đọc lại.
5. Nếu Redis chưa sẵn sàng hay DB auth sai, step **fail rõ ràng** thay vì chạy test trên môi trường cũ.
6. Reviewer kiểm tra trạng thái build của **commit cuối** trước khi Approve/Merge.

### 7.2. Vì sao `size: 2x` ở ví dụ?

Step 2x có **8192 MB** RAM tổng theo tài liệu Bitbucket. Ở đây:

~~~text
Memory budget của step 2x           : 8192 MB
PostgreSQL service                  : 2048 MB
Redis service                       :  256 MB
Build container + agent overhead    : 5888 MB
---------------------------------------------
Tổng                                 8192 MB
~~~

Đây là **ngân sách phân bổ tối đa**, không phải lượng RAM thực tế đã sử dụng. Dù ví dụ 1x với DB 2048 + Redis 256 vẫn có thể vừa ngân sách, 2x cho phép build/test runner có thêm headroom khi chạy bộ test nặng; chi phí/giới hạn gói cần được cân nhắc.

### 7.3. Khi cần thêm dịch vụ

Có thể thêm stub API, message broker hoặc search engine nếu test thật cần. Nhưng:

- Pipelines có **tối đa 5 service containers cho một step** theo tài liệu Atlassian.
- Các service trong step chia sẻ **ngân sách RAM chung** với build container.
- Nếu hai services cùng mở **một port localhost**, sẽ xảy ra tranh chấp cổng; đổi port trong service hoặc tách test thành steps khác.
- Không phải cứ nâng `size` là dịch vụ tự khởi động nhanh hơn hoặc hết lỗi schema.
- Nếu cần hàng chục dịch vụ, cân nhắc **Docker Compose/Testcontainers** hoặc môi trường integration chuyên dụng, nhưng phải tính khả năng Docker runtime/runner và độ phức tạp mới.

## 8. MySQL service: khác PostgreSQL về user và socket

Bitbucket Pipelines cũng hỗ trợ database image MySQL. Ví dụ dùng image MySQL 8.4 (LTS) và tài khoản riêng chỉ dùng test:

~~~yaml
image: node:22-bookworm

definitions:
  services:
    mysql:
      image: mysql:8.4
      variables:
        MYSQL_DATABASE: checkout_test
        MYSQL_USER: ci_test
        MYSQL_PASSWORD: $CI_MYSQL_PASSWORD
        MYSQL_ROOT_PASSWORD: $CI_MYSQL_ROOT_PASSWORD

pipelines:
  pull-requests:
    '**':
      - step:
          name: MySQL integration
          services:
            - mysql
          script:
            - test -n "$CI_MYSQL_PASSWORD" || { echo "Missing MySQL user password"; exit 1; }
            - test -n "$CI_MYSQL_ROOT_PASSWORD" || { echo "Missing MySQL root password"; exit 1; }
            - apt-get update -qq
            - apt-get install -y --no-install-recommends default-mysql-client
            - |
              ready=0
              for attempt in $(seq 1 40); do
                if MYSQL_PWD="$CI_MYSQL_PASSWORD" mysql --protocol=TCP -h 127.0.0.1 -P 3306 -u ci_test -D checkout_test -N -e "SELECT 1" >/dev/null 2>&1; then
                  ready=1
                  break
                fi
                sleep 2
              done
              if [ "$ready" != "1" ]; then
                echo "MySQL not ready or authentication failed"
                exit 1
              fi
            - export DB_HOST=127.0.0.1
            - export DB_PORT=3306
            - export DB_NAME=checkout_test
            - export DB_USER=ci_test
            - export DB_PASSWORD="$CI_MYSQL_PASSWORD"
            - npm ci
            - npm run db:migrate:test
            - npm run test:integration
~~~

### MySQL khác ở đâu?

- Dùng **`127.0.0.1:3306`** để ép TCP; nhiều MySQL clients coi `localhost` là Unix socket.
- Với MySQL Docker image, việc tạo user thường cần `MYSQL_USER`, `MYSQL_PASSWORD` và database phù hợp, trong khi root được cấu hình riêng.
- Việc tạo database lúc startup có thể chậm hơn việc service port mở, nên readiness phải **thử query xác thực thật**, không chỉ `sleep 5`.
- Không chạy migration với tài khoản root nếu app chỉ cần account có quyền trên database test.
- Password variables nằm trong secured variables; không ghi nguyên giá trị vào YAML hoặc log.

**Lưu ý:** `default-mysql-client` trên Debian có thể cung cấp client tương thích MySQL/MariaDB. Phiên bản client/server phải được kiểm tra theo dự án thực tế; thay image/tool nếu có khác biệt về authentication plugins hoặc SQL dialect.

## 9. Dịch vụ phụ thuộc khác: broker và stub HTTP API

### 9.1. Khi cần RabbitMQ hoặc Kafka

Một hệ thống event-driven có thể cần kiểm thử publish/consume thực tế qua broker. Ví dụ lựa chọn:

| Service | Image ví dụ | Port thường dùng | Test có ích |
| --- | --- | --- | --- |
| RabbitMQ | `rabbitmq:3.13-alpine` | `5672` | Exchange, queue binding, ack/nack, retry |
| MongoDB | `mongo:7` | `27017` | Query, indexes, schema documents |
| Redis | `redis:7-alpine` | `6379` | TTL, cache invalidation, atomic counters |
| PostgreSQL | `postgres:16-alpine` | `5432` | SQL transactions, migrations, constraints |
| MySQL | `mysql:8.4` | `3306` | SQL migrations, isolation, indexes |
| Stub HTTP server | `wiremock/wiremock:3` khi image/tag khả dụng | `8080` | API errors, latency và contract |

**Mỗi service có nhu cầu khởi động và bộ nhớ khác nhau.** Kafka/Search engine thường nặng hơn Redis; không đưa chúng vào step 1x với cấu hình mặc định rồi quy kết mọi OOM là bug ứng dụng. Cũng không giả định một Docker image/tag cụ thể còn được duy trì vĩnh viễn; hãy pin phiên bản đã thử và theo dõi CVE.

### 9.2. Service stub API

Trong integration test, có thể thay một hệ thống thanh toán thật bằng **HTTP stub** chạy trong service container. Mục tiêu là xác minh ứng dụng:

- Gửi đúng request path, headers và body.
- Xử lý response `200` và lỗi nghiệp vụ `400/409`.
- Có timeout/retry giới hạn khi nhận `429/500`.
- Không log payment token hoặc dữ liệu cá nhân trong lỗi.

Ví dụ mô tả service:

~~~yaml
definitions:
  services:
    payment-stub:
      image: wiremock/wiremock:3
      memory: 512

pipelines:
  pull-requests:
    '**':
      - step:
          name: HTTP contract tests
          services:
            - payment-stub
          script:
            - apt-get update -qq
            - apt-get install -y --no-install-recommends curl
            - |
              ready=0
              for attempt in $(seq 1 30); do
                if curl --fail --silent --show-error http://127.0.0.1:8080/__admin/ >/dev/null 2>&1; then
                  ready=1
                  break
                fi
                sleep 1
              done
              [ "$ready" = "1" ] || { echo "Stub API not ready"; exit 1; }
            - export PAYMENT_API_BASE_URL=http://127.0.0.1:8080
            - echo "Register WireMock stub mappings through API or pre-baked image"
            - echo "Run tests after mappings are configured; this is a scaffold"
~~~

Đây là **khung cấu hình** chứ không phải bài contract test hoàn chỉnh: cần có stub mappings hoặc image đã chứa responses, và build image phải có công cụ test thật. Nếu image/tag WireMock không khả dụng trong registry của tổ chức, thay bằng image được duyệt. Mặc dù stub chạy dưới HTTP trong network step, **không dùng HTTP không xác thực để gọi payment production**.

### 9.3. Đừng kiểm thử mạng thật khi không cần

Hạn chế gọi dịch vụ thứ ba đang hoạt động thật từ PR pipeline:

- Dễ vượt quota/rate limit hoặc phát sinh phí.
- Dữ liệu thử có thể gây giao dịch, gửi email hoặc thông báo ngoài ý muốn.
- Kết quả phụ thuộc mạng bên ngoài và thời gian phản hồi.
- Secrets được cấp cho PR không tin cậy có nguy cơ bị lộ.

Thay bằng **stub** cho contract tests, đồng thời có một bộ smoke tests riêng có quyền và môi trường staging khi cần xác minh tương thích end-to-end.

## 10. Readiness: giải quyết lỗi khởi động không đồng bộ

Atlassian mô tả **không có cơ chế built-in chờ service startup**. Khi Pipelines vừa khởi chạy step, container database có thể còn:

- Tạo database/user ban đầu.
- Chạy entrypoint/init scripts.
- Replay write-ahead logs hoặc khởi tạo indexes.
- Bắt đầu mở TCP socket nhưng chưa cho kết nối có xác thực.

### 10.1. Vì sao `sleep 5` không đáng tin?

~~~bash
# Dễ bị flaky:
sleep 5
npm run test:integration
~~~

Năm giây có thể đủ trên một runner lúc rảnh, nhưng không đủ khi image lần đầu được pull, DB migration lâu hay CPU bị cạnh tranh. Ngược lại, nếu service sẵn sàng sau 0,5 giây, việc luôn sleep 5 làm lãng phí thời gian CI.

### 10.2. Pattern tốt: kiểm tra, timeout, fail rõ

~~~bash
ready=0
for attempt in $(seq 1 30); do
  if pg_isready -h 127.0.0.1 -p 5432 -U ci_test -d checkout_test >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 2
done

if [ "$ready" != "1" ]; then
  echo "PostgreSQL unavailable within 60 seconds"
  exit 1
fi

# Tiếp tục xác minh credentials bằng một query thật.
psql -X -v ON_ERROR_STOP=1 -Atqc "SELECT 1"
~~~

Những yếu tố cần có:

1. **Deadline** (ví dụ 30 lần × 2 giây) thay vì đợi mãi.
2. **Thử được điều test thật cần**: authentication, database và query, không chỉ port open.
3. **Không echo password/connection string**.
4. **Exit nonzero** khi vượt thời gian, để pipeline fail và không tạo thành build xanh giả.
5. Có log “service not ready” giúp phân biệt lỗi hạ tầng với lỗi logic bài test.

### 10.3. TCP chỉ là tín hiệu thấp nhất

| Cấp readiness | Ví dụ | Có đủ không? |
| --- | --- | --- |
| Container đang chạy | Service process đã start | Chưa đủ |
| TCP port mở | `127.0.0.1:5432` accepting | Chưa xác minh credentials/schema |
| Database protocol ready | `pg_isready` | Chưa chắc user/database đúng |
| Authentication/query ready | `psql ... SELECT 1` | Đảm bảo có thể query database |
| Schema/migration ready | Migration thành công | Đảm bảo test có cấu trúc dữ liệu |
| Business fixture ready | Seed dữ liệu và kiểm tra | Đảm bảo test có ngữ cảnh đúng |

**Readiness không đồng nghĩa health lâu dài.** Service có thể chết sau khi bắt đầu test; cần xử lý retry ở ứng dụng khi phù hợp nhưng **không che lỗi test** bằng retry không giới hạn.

## 11. Tài nguyên: memory, step size và giới hạn service

### 11.1. Ngân sách RAM là tổng, không phải mỗi container một pool riêng

Theo tài liệu Atlassian, trong môi trường Cloud/Linux Docker được hỗ trợ:

- Step **1x** có **4096 MB** RAM tổng.
- Step **2x** có **8192 MB** RAM tổng.
- Có thể chọn step size lớn hơn theo gói/hạ tầng, nhưng phải đối chiếu giới hạn hiện hành.
- Build container cần **ít nhất 1024 MB** để script và overhead chạy.
- Mỗi service có `memory` mặc định **1024 MB** nếu không tùy chỉnh.
- Các service chia sẻ ngân sách RAM với build container; không cộng thêm ngoài step.
- Giới hạn **tối đa 5 service containers cho một step**.

### 11.2. Ví dụ tính toán

| Cấu hình | Step RAM | Tổng service RAM | RAM còn lại cho build |
| --- | ---: | ---: | ---: |
| 1x, chỉ PostgreSQL mặc định | 4096 MB | 1024 MB | 3072 MB |
| 1x, PostgreSQL 2048 + Redis 512 | 4096 MB | 2560 MB | 1536 MB |
| 2x, PostgreSQL 2048 + Redis 256 | 8192 MB | 2304 MB | 5888 MB |
| 1x, PostgreSQL 2048 + Redis 2048 | 4096 MB | 4096 MB | **0 MB: không hợp lệ** |
| 2x, PostgreSQL 4096 + Redis 1024 | 8192 MB | 5120 MB | 3072 MB |

**Công thức:**

~~~text
RAM cho build = RAM của step - tổng(memory các service)

Điều kiện tối thiểu:
RAM cho build >= 1024 MB
Số service containers <= 5
~~~

Không coi số này là hiệu năng thực tế: mỗi service có workload, heap, connection pool, logging và overhead khác nhau. Một Docker-in-Docker service được thêm cho Docker commands/pipes cũng có thể chiếm bộ nhớ trong step.

### 11.3. Định nghĩa memory ở đúng nơi

~~~yaml
definitions:
  services:
    postgres:
      image: postgres:16-alpine
      memory: 2048
      variables:
        POSTGRES_PASSWORD: $CI_DB_PASSWORD
    redis:
      image: redis:7-alpine
      memory: 256

pipelines:
  custom:
    integration:
      - step:
          name: Integration
          size: 2x
          services:
            - postgres
            - redis
          script:
            - echo "Replace with DB readiness and integration tests"
~~~

Ở đây `size: 2x` nằm trên **step**, trong khi `memory` nằm ở **service definitions**. Không đặt `memory` dưới `step.services` rồi mong Bitbucket áp đúng nếu cấu hình không hợp schema.

### 11.4. Cách xử lý OOM

Khi nhận thông báo như `Container 'postgres' exceeded memory limit`:

1. Xem **Pipelines step/service logs**, không chỉ phần npm test.
2. Tìm service nào OOM (PostgreSQL, Redis, Docker service hay build container).
3. Kiểm tra `memory` của service và tổng budget với step `size`.
4. Giảm parallel workers, connection pools, dữ liệu seed và số process không cần thiết.
5. Tăng memory **cho đúng service**, nhưng vẫn giữ ≥1024 MB cho build.
6. Nếu cần, tăng `size` theo giới hạn gói và chi phí; test lại.

**Không giải quyết bằng cách tắt tests hoặc chuyển build thành xanh giả.** Nếu OOM chỉ do dữ liệu thật bị chép vào CI, cần thay fixtures bằng dữ liệu nhỏ và an toàn.

## 12. Service variables, credentials và tính cách ly dữ liệu

### 12.1. Biến của service khác biến của build

Trong `definitions.services.db.variables`:

~~~yaml
POSTGRES_DB: checkout_test
POSTGRES_USER: ci_test
POSTGRES_PASSWORD: $CI_DB_PASSWORD
~~~

Các biến đó được đưa vào **process của PostgreSQL service** để khởi tạo user/db. Nhưng ứng dụng chạy trong **build container** cũng cần thông tin kết nối và credentials để truy vấn; ví dụ `export PGHOST=...`, `export PGUSER=...` và `export PGPASSWORD="$CI_DB_PASSWORD"`.

**Không giả định biến `POSTGRES_PASSWORD` trong service tự xuất hiện dưới cùng tên trong shell chạy `npm test`.** Dùng secured variable làm nguồn chung và ánh xạ có chủ đích.

### 12.2. Tạo secured variable trong Bitbucket Cloud

Theo Atlassian:

1. Mở **Repository settings → Pipelines → Repository variables**.
2. Chọn **Add variable**.
3. Đặt tên `CI_DB_PASSWORD`, nhập giá trị ngẫu nhiên mạnh cho DB test.
4. Bật **Secured** (biểu tượng padlock), chọn **Add**.
5. Dùng giá trị đó cho service và build container theo ví dụ.
6. Không thêm `CI_DB_PASSWORD` thật vào `bitbucket-pipelines.yml` hoặc file `.env` đã commit.

Có thể dùng workspace/deployment variables hoặc hệ thống quản lý secrets bên ngoài, tùy tổ chức. **Secured variable không biến PR pipeline từ người đóng góp không tin cậy thành môi trường an toàn tuyệt đối**; mã test và script chạy trong step có thể truy cập credentials ở runtime. Tách quyền, kiểm soát PR và giới hạn secrets cần thiết.

### 12.3. Tài khoản và dữ liệu kiểm thử

- Dùng **user test** chỉ có quyền trên database test, không dùng superuser production.
- Không sử dụng connection string chứa endpoint production trong PR pipeline.
- Không seed email/số điện thoại/đơn hàng thật vào test.
- Không upload toàn bộ SQL dump private như một artifact mặc định.
- Không in DSN chứa password khi test thất bại.
- Không trao credential cloud deployment cho database service không cần truy cập Internet.
- Với runner tự quản lý, xem quyền Docker daemon, host networking và khả năng đọc filesystem/secret của container.

**Khi test thất bại, dữ liệu service có thể biến mất lúc step dừng**. Muốn debug, lưu logs đã làm sạch, migration version và test artifacts, không giữ database tạm như nơi lưu chứng cứ duy nhất.

## 13. Self-hosted runners: loại nào dùng được service container?

Theo bảng so sánh Bitbucket Cloud Runners của Atlassian:

| Runner | Runtime | `definitions.services` database containers? |
| --- | --- | --- |
| **Atlassian Cloud Linux Docker** | Container runtime | **Có** |
| **Self-hosted Linux Docker** | Docker | **Có** |
| **Self-hosted Linux Docker ARM64** | Docker | **Có**, theo phiên bản/khả năng nền tảng |
| **Self-hosted Linux Shell** | Bash trên host | **Không hỗ trợ** service containers Pipelines |
| **Self-hosted Windows** | PowerShell trên host | **Không hỗ trợ** service containers Pipelines |
| **Self-hosted macOS Shell** | Shell trên host | **Không hỗ trợ** service containers Pipelines |

**Không đồng nhất “có Docker cài trên Windows/Mac/Linux” với “Pipelines Shell Runner có hỗ trợ `services:`”.** Shell runners chạy scripts trực tiếp trên host, trong khi service containers dựa trên loại Docker runtime mà Bitbucket hỗ trợ.

### 13.1. Chọn Linux Docker self-hosted runner

Khi cần dữ liệu/CPU gần hệ thống nội bộ, có thể dùng runner Linux Docker:

~~~yaml
pipelines:
  custom:
    integration-self-hosted:
      - step:
          name: Run integration on private infrastructure
          runs-on:
            - self.hosted
            - linux
          services:
            - postgres
          script:
            - echo "Use correct runner labels and full readiness/tests"

definitions:
  services:
    postgres:
      image: postgres:16-alpine
      variables:
        POSTGRES_PASSWORD: $CI_DB_PASSWORD
~~~

Nhãn `linux` ở đây là **ví dụ**: phải thay bằng label thực tế được gắn cho **Linux Docker runner**, theo thiết lập runner của repository/workspace. Nếu chạy trên shell runner, cấu hình service sẽ không được hỗ trợ.

### 13.2. Giới hạn an toàn của runner tự quản lý

- Người quản trị chịu trách nhiệm cập nhật Docker engine, runner agent, OS và image.
- Host runner có thể nhìn thấy network nội bộ; không cho code từ PR fork không tin cậy tự truy cập production DB.
- Dùng runner labels để phân tách build thường, security scans và deployment.
- Không dùng chung runner với tác vụ production có quyền cao khi chưa cô lập.
- Cấu hình tài nguyên/CPU/memory phù hợp, theo dõi OOM/disk space và cleanup sau run.
- Với **Linux Shell runner**, nếu cần chạy database phải tự quản lý lifecycle bên ngoài cơ chế `services`; không coi đó là cùng cách ly mặc định.

## 14. Các giới hạn thường bị bỏ qua

### 14.1. Tối đa 5 service containers

Một step không được vượt quá giới hạn **5 service containers** theo tài liệu Bitbucket. Nếu có PostgreSQL, Redis, RabbitMQ, stub API và search engine, cần tính cả nhu cầu Docker service bổ sung của pipes/build commands.

**Đừng tách thành nhiều step chỉ để vượt limit rồi kỳ vọng chúng chia sẻ cùng database state.** Mỗi step có lifecycle riêng. Nếu cần cùng một hệ sinh thái dịch vụ dài hạn, thiết kế môi trường integration riêng hoặc Compose/Testcontainers trên runtime phù hợp.

### 14.2. Không có cơ chế built-in đợi startup

Cấu hình:

~~~yaml
services:
  - postgres
~~~

không bảo đảm một lệnh test chạy ngay ở dòng đầu có thể kết nối. Phải có readiness polling như mục 10.

### 14.3. Không truy xuất service logs bằng REST API như build logs

Atlassian nêu **service logs có thể xem trong Pipelines UI**, nhưng chưa có REST API để truy xuất **service logs dưới pipeline results** theo phần giới hạn service containers. Vì vậy khi tích hợp giám sát CI, không thiết kế bot dựa vào một endpoint service-log chưa được nền tảng công bố; có thể đọc build logs và xuất evidence an toàn từ step nếu thực sự cần.

### 14.4. Port và network

- Service containers của cùng step mở cổng trên **localhost** trong mô hình network được Atlassian mô tả.
- **Không cần `ports:` hoặc `links:` như Docker Compose**.
- **Port `29418` không thể sử dụng** trong mô hình service containers theo tài liệu Atlassian.
- Hai services tranh cùng TCP port sẽ gây lỗi binding hoặc kết nối sai.
- Khi dùng libpq/MySQL client, ưu tiên `127.0.0.1` để tránh DNS IPv6/Unix socket.
- Không giả định service network của step tồn tại sau khi step hoàn tất hoặc được truy cập từ một step khác.

### 14.5. Build images và architecture

Một service image x86_64 có thể không chạy trên runner ARM64 nếu image không có bản build cho kiến trúc đó. Kiểm tra Docker manifest/tag và platform của runner; không dùng `--platform` tùy tiện rồi tưởng hệ thống tự có QEMU.

## 15. Cấu hình nhiều bước: unit, integration, build

Một pipeline có thể tách **unit** và **integration** để chỉ bước cần service mới khởi chạy DB.

~~~yaml
image: node:22-bookworm

definitions:
  services:
    postgres:
      image: postgres:16-alpine
      variables:
        POSTGRES_DB: checkout_test
        POSTGRES_USER: ci_test
        POSTGRES_PASSWORD: $CI_DB_PASSWORD

pipelines:
  pull-requests:
    '**':
      - step:
          name: Unit tests - no database
          script:
            - npm ci
            - npm run test:unit
      - step:
          name: Integration tests - PostgreSQL
          services:
            - postgres
          script:
            - echo "Insert bounded readiness, migrations and integration tests"
            - npm ci
            - npm run test:integration
      - step:
          name: Build
          script:
            - npm ci
            - npm run build
~~~

**Cấu hình này là khung mô tả cấu trúc, chưa thay thế readiness/migration ở mục 5.** Nếu repository có `test:integration` cần schema/data, phải bổ sung đầy đủ phần đó. Bước unit và build **không khởi chạy PostgreSQL**; bước integration có một PostgreSQL **riêng**.

### 15.1. Chạy song song có tiết kiệm không?

Nếu một pipeline có:

~~~text
parallel:
  step A: integration PostgreSQL
  step B: integration PostgreSQL
~~~

mỗi step sử dụng **service container của riêng nó**. Không có chuyện hai steps ngầm cùng kết nối một database state trong cùng `definitions.services.postgres`. Điều này tốt cho cô lập kiểm thử, nhưng **tăng tài nguyên và thời gian image pull**. Khi chạy matrix test, tính ngân sách theo **mỗi step** và giới hạn đồng thời của workspace/runner.

### 15.2. Artifacts và caches

- **Cache:** dùng cho packages (npm/Maven/Gradle), không nên cache **PostgreSQL data directory** để tái sử dụng giữa PR.
- **Artifact:** dùng cho `coverage/`, test reports, logs đã làm sạch, không phải DB service vẫn sống.
- **Không dùng artifact chứa password hoặc SQL dump private** chỉ để debug một test fail.
- **Không mong database migration của step A xuất hiện ở step B** nếu không chạy migration lại trên service instance mới.

## 16. Kiểm thử local trước khi push YAML

Pipelines services có thể mô phỏng **về mặt nghiệp vụ** với Docker Compose ở local, nhưng Docker Compose **khác cấu trúc mạng và vòng đời** của Pipelines.

### 16.1. Compose cho PostgreSQL/Redis tại local

Ví dụ file `compose.test.yml` đặt trong workspace thực hành:

~~~yaml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: checkout_test
      POSTGRES_USER: ci_test
      POSTGRES_PASSWORD: local-only-test
    ports:
      - "127.0.0.1:5432:5432"
  redis:
    image: redis:7-alpine
    ports:
      - "127.0.0.1:6379:6379"
~~~

Chạy trên laptop được phép cài Docker:

~~~bash
docker compose -f compose.test.yml up -d
docker compose -f compose.test.yml ps
docker compose -f compose.test.yml logs --tail=40 postgres redis

# Sau khi kiểm thử xong:
docker compose -f compose.test.yml down -v
~~~

**Lưu ý:** Password `local-only-test` chỉ dành cho môi trường dev local, không được tái sử dụng production. `down -v` xóa volume do Compose tạo cho môi trường thử; **không chạy tùy tiện trên project Compose chứa dữ liệu cần giữ**. Trong Compose, một container app chạy trên cùng Docker network có thể gọi `postgres:5432`; trong Pipelines build/service model, ví dụ dùng `127.0.0.1:5432`.

### 16.2. Độ tương đồng và khác biệt

| Nội dung | Docker Compose local | Bitbucket Pipelines service |
| --- | --- | --- |
| File cấu hình | `compose.test.yml` | `bitbucket-pipelines.yml` |
| Định nghĩa DB | `services.postgres` | `definitions.services.postgres` |
| Cách kích hoạt | `docker compose up` | `step.services: - postgres` |
| App chạy trên host | Kết nối `127.0.0.1:5432` nếu publish port | Build container `127.0.0.1:5432` |
| App chạy trong Compose network | Thường dùng `postgres:5432` | Không dùng tên service như DNS mặc định |
| Đợi startup | Có thể dùng healthchecks/`depends_on` theo Compose | Phải tự viết readiness trong script |
| Persistence | Có thể dùng volumes | Service tạm theo step; không dựa vào DB state qua steps |

Local test giúp xác minh image versions và migrations, nhưng vẫn phải **chạy Pipelines thật trên branch/PR thử** để kiểm tra cú pháp YAML, runner, startup và networking của Bitbucket.

## 17. Tương tác với pull request và merge checks

### 17.1. Cách PR pipeline được kích hoạt

~~~yaml
pipelines:
  pull-requests:
    '**':
      - step:
          name: Integration tests
          script:
            - echo "Run tests with services when configured"
~~~

Theo tài liệu Atlassian, `pull-requests` là trigger dành cho PR nội bộ có source branch khớp pattern. Trong cơ chế PR pipeline, Bitbucket **hợp nhất destination vào working branch của pipeline trước khi chạy** để kiểm tra thay đổi trong ngữ cảnh nhánh đích. PR từ **fork repository không tự kích hoạt** loại pipeline này theo tài liệu; cần thiết kế phương án riêng cho cộng tác từ fork.

PR pipelines có thể chạy **cùng lúc với branch/default pipelines** nếu cấu hình overlap, tạo hai builds; cân nhắc chi phí, build status nào là bắt buộc, và tránh tăng tải DB services không cần thiết.

### 17.2. Kết quả kiểm thử và merge checks

Một quy trình nhóm có thể yêu cầu:

~~~text
Pull request → Reviewers + CI integration tests
              ↓
      PostgreSQL/Redis services
              ↓
      Test result on PR commit
              ↓
      Minimum successful builds + review checks
              ↓
      Người có quyền mới được Merge
~~~

**Service container không phải merge check.** Nó chỉ cung cấp phụ thuộc cho test. PR có được merge hay không còn phụ thuộc:

- Trạng thái build của commit cuối/PR pipeline.
- Approvals từ reviewer đủ điều kiện.
- Không còn Changes requested hoặc unresolved review tasks.
- Branch permissions, conflict và chiến lược merge.
- Gói **Bitbucket Cloud**: trên Free/Standard, built-in merge checks có thể chỉ là **khuyến nghị**; Premium cần bật **Prevent a merge with unresolved merge checks** để bắt buộc.

Không dùng lệnh cuối cùng `echo "Tests passed"` để che exit code test thất bại. CI phải trả status thật, và người review cần đọc test logs khi build lỗi.

### 17.3. Code Insights và webhook

- **Code Insights** có thể hiển thị kết quả static analysis và annotations cạnh diff khi integration upload report; không phải bản thân service container đã tạo Code Insights.
- **Webhook** nhận `repo:push` hoặc `pullrequest:created` có thể đánh thức CI bên ngoài; Bitbucket Pipelines có **trigger nội tại** nên không bắt buộc dùng webhook để chạy PostgreSQL/Redis tests.
- Nếu webhook kích hoạt thêm cùng bộ test bên ngoài, cần **dedup** theo repo/SHA/job type để tránh build trùng.
- Khi nhận webhook CI “build succeeded”, một bot không nên auto-merge chỉ dựa vào event cũ; phải kiểm tra PR hiện hành và merge checks trước hành động ghi.

## 18. Bảo mật: service container là dependency không đáng tin cậy

### 18.1. Phân tách CI test và production

- Không nối PR pipeline vào **database production** dù mạng self-hosted runner cho phép.
- Dùng **test-only credentials** cho database trong service, không dùng chung password với production.
- Không cho image service pull từ registry không tin cậy mà không review; image có thể đọc môi trường hoặc thực hiện kết nối outbound.
- Kiểm tra vulnerability/CVE của image và pin version/digest; cập nhật theo lịch quản trị.
- Giới hạn Internet egress và network nội bộ từ runner khi tổ chức có yêu cầu bảo mật.
- Không cấp cloud deployment token, Jira admin token hoặc webhook secret cho step chỉ cần đọc database test.

### 18.2. Secured variables không phải biện pháp bảo vệ duy nhất

Secured variables được Atlassian **mask trong logs** khi có thể, nhưng mã/script chạy trong build container vẫn có thể sử dụng giá trị lúc runtime. Do đó:

- Review thay đổi vào `bitbucket-pipelines.yml`, test script và dependency install hooks.
- Đánh giá PR từ fork/người ngoài theo chính sách secrets.
- Tách token cho việc upload artifacts, báo Code Insights và deploy; không dùng chung quyền admin.
- Không chạy `env` hoặc `set -x` trong step chứa credentials nhạy cảm.
- Không gửi DSN/password làm comment tự động lên PR.

### 18.3. Không vô hiệu hóa TLS để tiện kết nối

Việc service PostgreSQL trong một test step có thể dùng TCP localhost không có TLS **không có nghĩa** nên tắt xác minh TLS khi kết nối tới registry, artifact store hoặc external API. Với self-hosted runner, nên cấu hình CA nội bộ đúng nếu tổ chức dùng chứng chỉ riêng.

### 18.4. Kiểm tra dữ liệu fixture

Các migration/seed nên:

1. Tạo dữ liệu giả **đủ nhỏ, đủ đại diện**.
2. Reset state giữa tests khi cần.
3. Dùng random/test namespace có kiểm soát để giảm collision.
4. Không dùng thông tin khách hàng thật hoặc dữ liệu thanh toán không được làm sạch.
5. Không chạy lệnh destructive trên database ngoài service container thử.
6. Không đưa raw SQL dump containing credentials vào artifacts.

## 19. Bảng chẩn đoán lỗi service container

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và xử lý |
| --- | --- | --- |
| `Connection refused 127.0.0.1:5432` | PostgreSQL chưa startup, service chưa gắn step | Kiểm tra `step.services`, logs, thêm readiness retry |
| `could not translate host name "postgres"` | Dùng tên service như hostname Docker Compose | Đổi `PGHOST=127.0.0.1` trong Pipelines Linux Docker |
| MySQL báo socket không tồn tại | Client dùng `localhost` để kết nối Unix socket | Dùng `127.0.0.1`, ép TCP |
| `password authentication failed` | Password build khác service hoặc user sai | Kiểm tra secured vars và `POSTGRES_USER`, xác minh query thật |
| `database ... does not exist` | `POSTGRES_DB` chưa tạo, sai tên hoặc startup chưa xong | Kiểm tra init logs, DB name, readiness/migration |
| Test có connection timeout ngẫu nhiên | Race startup hoặc runner quá tải | Retry có deadline, điều chỉnh RAM/CPU, ghi latency |
| Redis trả `NOAUTH` | Redis service được bật auth nhưng app không gửi credential | Đồng bộ auth/test config, không tắt bảo mật production |
| Redis luôn trả PONG nhưng test fail | Service sống, test fixture/logic sai | Kiểm tra key, TTL, namespace và test assertion |
| `Cannot resolve service host mysql` | Tưởng tên service là hostname DNS | Kết nối `127.0.0.1:3306` |
| `Container 'postgres' exceeded memory limit` | Service `memory` quá nhỏ | Tăng đúng service memory và ngân sách step |
| Build container bị OOM | Dồn quá nhiều RAM cho services | Đảm bảo ≥1024MB cho build, giảm dịch vụ hoặc tăng step size |
| Service limit exceeded | Có hơn 5 containers trong step | Tách suite, giảm dependencies hoặc đổi cách tổ chức |
| Port already allocated | Hai services cùng mở TCP port | Chọn port riêng hoặc tách steps |
| MongoDB test thử `localhost` bị IPv6 lỗi | Client nối `::1` nhưng service nghe IPv4 | Dùng `127.0.0.1` khi thích hợp |
| Service logs không tìm thấy qua REST | Atlassian không cung cấp service logs API như kỳ vọng | Xem Pipelines UI, xuất logs an toàn từ build nếu cần |
| Bước thứ hai không thấy dữ liệu bước thứ nhất | Service theo từng step, không chia sẻ state | Chạy migration/seed lại trong step sử dụng service |
| Parallel tests ảnh hưởng nhau | Các tests trong cùng một step dùng chung DB/schema/keyspace | Dùng schema/transaction/namespace riêng |
| Test PR chạy hai lần | Chồng lấn `pull-requests` và `default/branches` | Tối ưu trigger hoặc chấp nhận có chủ đích |
| Pipeline không chạy cho fork PR | Giới hạn PR triggers của Bitbucket | Thiết kế quy trình test an toàn riêng cho fork |
| `Docker feature is not supported on this runner` | Chọn Linux Shell/Windows/macOS shell runner | Dùng Cloud/Linux Docker runner hoặc đổi cách cung cấp dependency |
| Chạy Linux Docker ARM runner không pull được image | Image không có kiến trúc phù hợp | Chọn image multi-arch hoặc loại runner phù hợp |
| `npm run test:integration` not found | Script chưa có trong `package.json` | Cấu hình test script thật; không đổ lỗi service |
| 401/403 khi pull service image private | Registry credentials thiếu/sai | Cấu hình image auth và scopes tối thiểu |
| DB schema không tương thích | Migration bị bỏ qua/đổi thứ tự | Chạy migration từ commit đang test, fail khi lỗi |
| CI luôn xanh dù SQL test fail | Script nuốt exit code hoặc dùng `|| true` | Trả exit nonzero theo kết quả test |

### Thứ tự gỡ lỗi hiệu quả

1. **Loại runner:** Cloud/Linux Docker hay shell runner?
2. **YAML:** đã định nghĩa service đúng tên và thêm vào đúng step?
3. **Container:** image có pull/start thành công, logs có lỗi init không?
4. **Mạng:** host `127.0.0.1`, port đúng, không collision?
5. **Readiness:** có polling bounded, kiểm tra protocol/query?
6. **Auth:** secured variable tồn tại; service và test dùng cùng credentials?
7. **Schema/data:** migrations, seed và test fixtures có đúng?
8. **Resources:** memory service + build có vừa budget của step?
9. **Kết quả CI:** test thật có chạy và trả exit code chuẩn không?
10. **PR policy:** build status cuối đã xuất hiện và merge checks có được enforce đúng gói?

## 20. Bài tập thực hành: đơn hàng và coupon cache

**Bối cảnh giả lập:** nhóm `commerce` quản lý repository `checkout-api`. Một PR `PAY-241` thay đổi xử lý coupon hết hạn, cần kiểm tra:

- PostgreSQL lưu đơn hàng và coupon.
- Redis cache trạng thái coupon.
- API phải từ chối coupon hết hạn ngay cả khi cache đang giữ dữ liệu cũ.
- CI không được merge code có test thất bại.

### 20.1. Chuẩn bị

1. Trong repository thử, xác nhận Pipelines được bật.
2. Tạo secured variable `CI_DB_PASSWORD` chỉ dùng test.
3. Chọn Node.js build image và PostgreSQL/Redis image versions được duyệt.
4. Thêm migration/schema test và scripts tương ứng (ví dụ `db:migrate:test`, `test:integration`).
5. Tạo branch `feature/PAY-241-coupon-expiry` và PR vào `main`.
6. Không kết nối test với dữ liệu production, không đưa token thật vào branch.

### 20.2. Triển khai từng bước

1. Dùng cấu hình nhiều service ở mục 7, chú ý `size: 2x` và memory budget.
2. Đảm bảo script có readiness cho PostgreSQL và Redis.
3. Chạy query `SELECT 1` với credentials thực của test DB.
4. Chạy migrations và seed hai coupon: một chưa hết hạn, một hết hạn.
5. Chạy test kiểm tra coupon hết hạn bị từ chối; sau đó kiểm tra cache invalidation.
6. Ghi lại commit SHA, kết quả build và log tối thiểu có thể chia sẻ.
7. Tạo một test fail có chủ ý trong sandbox; xác minh pipeline **đỏ** và PR hiển thị build failed.
8. Sửa mã, push commit mới; xác minh **build trên commit mới** xanh.
9. Reviewer đọc diff và kết quả CI trước Approve; merge checks và quyền merge áp dụng theo gói.

### 20.3. Tiêu chí hoàn thành

| Điều kiện | Bằng chứng |
| --- | --- |
| Service được gắn đúng step | `services: - db - cache` trong YAML theo cú pháp danh sách |
| PostgreSQL ready | `pg_isready`, `SELECT 1` thành công |
| Redis ready | `redis-cli ping` trả `PONG` |
| DB migrations chạy | Schema của commit hiện tại tồn tại |
| Tests có ý nghĩa | Có negative case coupon hết hạn |
| Test fail dẫn tới pipeline fail | Không bị `|| true` che |
| PR update chạy lại | Build status của SHA mới có kết quả |
| Merge vẫn an toàn | Reviewers, tasks, builds và branch restrictions đúng |
| Bảo mật | Không log password, không dùng dữ liệu production |

## 21. Câu hỏi tự kiểm tra

1. **Khai báo service dưới `definitions.services` có làm nó tự chạy trong mọi step không?** Không; phải thêm `step.services`.
2. **PostgreSQL trong Pipelines service thường được gọi bằng hostname nào?** `127.0.0.1` cùng port `5432` ở Linux Docker Pipelines.
3. **Vì sao MySQL nên kết nối qua `127.0.0.1` thay vì `localhost`?** Một số MySQL clients dùng Unix socket với `localhost`.
4. **Bitbucket có tự đợi DB hoàn tất startup không?** Không; phải tự thêm readiness check có timeout.
5. **`pg_isready` thành công có chứng minh password/schema đúng chưa?** Chưa; kiểm tra query thật và migration.
6. **Một step 1x có bao nhiêu RAM tổng theo tài liệu?** 4096 MB.
7. **Service mặc định được cấp bao nhiêu RAM?** 1024 MB nếu không tùy chỉnh.
8. **Tối thiểu phải để lại bao nhiêu RAM cho build container?** 1024 MB.
9. **Một step có tối đa bao nhiêu service containers?** Năm theo tài liệu Atlassian.
10. **Service đã chạy ở step trước có giữ dữ liệu cho step sau không?** Không được dựa vào; mỗi step có service lifecycle riêng.
11. **Redis mặc định không có password trong test image có an toàn để mở public không?** Không. Mẫu chỉ dành cho network test cô lập.
12. **Linux Shell runner có hỗ trợ `services:` như Linux Docker runner không?** Không.
13. **Một PR pipeline có thể chạy cùng branch pipeline không?** Có, nếu trigger bị chồng lấn.
14. **PR từ fork có tự kích hoạt PR pipeline theo tài liệu Atlassian không?** Không.
15. **Service container thành công có đồng nghĩa PR đã được duyệt không?** Không; chỉ là phụ thuộc test.
16. **Vì sao không nên cache data directory PostgreSQL?** Nó làm test phụ thuộc dữ liệu cũ và không đảm bảo DB state chính xác.
17. **Nếu service OOM, có nên chỉ tăng `size` mà không xem `memory`?** Không; điều chỉnh đúng ngân sách và nguồn OOM.
18. **Vì sao cần secured variables?** Tránh ghi credentials vào YAML/repo và giảm lộ qua log, nhưng vẫn phải bảo vệ runtime.
19. **Docker service (`docker`) có giống PostgreSQL service không?** Không; Docker-in-Docker hỗ trợ Docker commands/pipes.
20. **Build xanh có tự chặn merge ở mọi gói?** Không; merge checks và khả năng enforce phụ thuộc gói/cấu hình.

## 22. Checklist dành cho nhóm triển khai

**Cấu hình**

- [ ] `bitbucket-pipelines.yml` tồn tại ở repository root, syntax hợp lệ.
- [ ] Services khai báo đúng dưới `definitions.services`.
- [ ] Chỉ bước cần phụ thuộc mới dùng `step.services`.
- [ ] Service images được pin version/digest theo chính sách.
- [ ] Host/port đúng `127.0.0.1:<port>`, không dùng Compose hostname mặc định.
- [ ] Không quá năm service containers/step, không tranh port.

**Ready và dữ liệu**

- [ ] PostgreSQL/MySQL/Redis có readiness check bounded.
- [ ] Authentication/query test thành công trước migration.
- [ ] Migrations và fixtures được tạo từ commit đang test.
- [ ] Không dùng DB production/staging shared làm nguồn data của PR.
- [ ] Tests reset schema/namespace khi chạy song song trong cùng step.
- [ ] Không giữ DB state giữa steps bằng kỳ vọng không được hỗ trợ.

**Tài nguyên và môi trường**

- [ ] Tổng RAM của build + services nằm trong step size.
- [ ] Build container còn ít nhất 1024 MB và đủ headroom.
- [ ] Đã xác định Cloud/Linux Docker vs shell runner.
- [ ] Image hỗ trợ architecture của runner.
- [ ] Đã thử trên PR thực tế, không chỉ Docker Compose local.

**CI/CD và bảo mật**

- [ ] Secured variables và scopes được giới hạn, không hardcode password.
- [ ] Không log DSN/token/SQL dump nhạy cảm.
- [ ] Pipeline thực thi test thật, fail đúng khi test fail.
- [ ] PR commit mới có build status mới; reviewer không dùng kết quả cũ.
- [ ] Merge checks, branch restrictions và quyền merge được cấu hình theo gói.
- [ ] Chỉ deploy production khi có điều kiện riêng và người được quyền phê duyệt.
- [ ] Logs/artifacts đã làm sạch và retention theo chính sách nhóm.

## 23. Tổng kết và tài liệu tham khảo

**Service container là cách đưa dependency thật vào integration test mà không phụ thuộc database dùng chung.** Một thiết kế tốt cần:

1. **Đúng cú pháp:** `definitions.services` khai báo, `step.services` kích hoạt.
2. **Đúng network:** build/service cùng step giao tiếp bằng `127.0.0.1` và port dịch vụ; không copy networking Docker Compose.
3. **Đúng readiness:** chờ có timeout, kiểm tra login/query/migration trước test.
4. **Đúng tài nguyên:** tối đa 5 services, memory của services cộng với build nằm trong budget step.
5. **Đúng môi trường:** Cloud và Linux Docker runners hỗ trợ; Shell runners không có cùng cơ chế.
6. **Đúng bảo mật:** secrets trong secured variables, image tin cậy và test data không chứa thông tin thật.
7. **Đúng quy trình nhóm:** kết quả integration tests hỗ trợ PR code review và merge checks, không tự thay thế phê duyệt hay quyền merge.

**Tài liệu chính thức đã đối chiếu:**

1. [Atlassian — Databases and service containers](https://support.atlassian.com/bitbucket-cloud/docs/databases-and-service-containers/) — lifecycle, local network, PostgreSQL/MySQL/Redis/MongoDB, giới hạn 5 service, service memory, readiness và logs.
2. [Atlassian — Cache, service container, step config, and export pipelines definitions](https://support.atlassian.com/bitbucket-cloud/docs/cache-and-service-container-definitions/) — schema `definitions.services`, `image`, `variables` và `memory`.
3. [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — `step.services`, `size`, resources và artifacts.
4. [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/) — `pull-requests`, branch/default overlap, fork behavior.
5. [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — repository variables, secured variables và scope.
6. [Atlassian — Bitbucket Runners Comparison](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-runners-comparison/) — loại runner nào hỗ trợ service containers.
7. [Atlassian — Set up runners for Linux Docker](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/) — kiến trúc self-hosted runner và quyền host Docker.
8. [Atlassian — Set up runners for Linux Shell](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/) — các giới hạn của shell runner.
9. [Atlassian — Configure runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/) — `runs-on`, labels và Docker service tùy chỉnh.
10. [Atlassian — Run Docker commands in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/) — phân biệt Docker-in-Docker service với database services.
11. [Atlassian — Enable and use Runtime v3](https://support.atlassian.com/bitbucket-cloud/docs/enable-and-use-runtime-v3/) — thay đổi Docker runtime, CLI và build image.
12. [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — build status/PR review và yêu cầu enforcement Premium.
13. [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/) — tài liệu cấu hình YAML đầy đủ.

*Lưu ý phiên bản:* Nội dung được biên soạn theo tài liệu Bitbucket Cloud đối chiếu vào **tháng 12/2026**. Image versions, runner support, step sizes, hạn mức gói và cách chạy container có thể thay đổi. Hãy kiểm tra lại tài liệu và thử trên **repository/PR sandbox** trước khi cập nhật pipeline production; không dùng test này để kết nối/xóa dữ liệu ở cơ sở dữ liệu thật.
