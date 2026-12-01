# Chạy ứng dụng thử nghiệm với service cơ sở dữ liệu

## Mục tiêu

Sau bài này, bạn có thể cấu hình GitLab CI/CD chạy kiểm thử tích hợp cho ứng dụng Java với một service cơ sở dữ liệu riêng. Bạn sẽ biết cách khai báo PostgreSQL service, kết nối từ job qua hostname alias, truyền cấu hình JDBC, chờ cơ sở dữ liệu sẵn sàng, chuẩn bị schema và chạy bộ kiểm thử.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline bằng `.gitlab-ci.yml` từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Một ứng dụng Java thường cần database hoặc dịch vụ phụ trợ để kiểm tra luồng xử lý gần với lúc chạy thật. GitLab service containers giúp tạo các dịch vụ đó cho job mà không cần dùng một database production hay duy trì máy chủ thử nghiệm riêng.

## Job container và database service

Trong GitLab CI/CD, `image` xác định container chứa công cụ chạy lệnh của job. `services` khai báo các container phụ trợ chạy cùng job, ví dụ PostgreSQL, Redis hoặc một message broker. Job và service được kết nối qua mạng do runner thiết lập.

Với ví dụ PostgreSQL:

```mermaid
flowchart LR
    A[GitLab Runner] --> B[Job container: Maven + JDK]
    A --> C[Service container: PostgreSQL]
    B -->|JDBC qua hostname db:5432| C
    B --> D[Maven integration tests]
```

Job container chạy Maven và ứng dụng thử nghiệm. PostgreSQL service chạy database riêng. Khi khai báo alias `db`, ứng dụng trong job kết nối tới `db:5432`.

**Không dùng `localhost` để kết nối tới service container.** Trong job container, `localhost` trỏ về chính job container. Hãy dùng alias của service, ví dụ `db`, cùng cổng mà database lắng nghe.

Service container thuộc phạm vi job. Khi job kết thúc, service container do runner tạo cho job đó cũng được dọn theo vòng đời thực thi. Dữ liệu trong database này là dữ liệu thử nghiệm tạm thời, không phải nơi lưu trữ lâu dài.

## Chuẩn bị ứng dụng Java

Ví dụ sử dụng một ứng dụng Java với Maven và Spring Boot, kết nối PostgreSQL qua JDBC. Dự án cần có:

- `pom.xml` khai báo driver PostgreSQL và các dependency kiểm thử cần thiết.
- Cấu hình datasource đọc URL, username và password từ biến môi trường.
- Bộ integration test có thể khởi động ứng dụng hoặc gọi repository/service và truy cập database.
- Cơ chế tạo schema, chẳng hạn Flyway, Liquibase hoặc script SQL dành cho môi trường kiểm thử.

Ví dụ cấu hình trong `src/test/resources/application-ci.yml`:

```yaml
spring:
  datasource:
    url: ${SPRING_DATASOURCE_URL}
    username: ${SPRING_DATASOURCE_USERNAME}
    password: ${SPRING_DATASOURCE_PASSWORD}
  jpa:
    hibernate:
      ddl-auto: validate
```

Ứng dụng đọc thông tin kết nối từ biến môi trường do job cung cấp. `ddl-auto: validate` chỉ kiểm tra schema đã có; nó không tự tạo bảng. Nếu dự án dùng Flyway hoặc Liquibase, hãy cấu hình migration chạy trước khi test truy cập database.

Ví dụ này giả định project có profile `ci` và integration tests được cấu hình để chạy trong Maven lifecycle `verify`. Nếu dự án dùng cấu hình khác, hãy điều chỉnh tên profile và goal Maven tương ứng.

## Khai báo PostgreSQL service trong `.gitlab-ci.yml`

Ví dụ dưới đây tạo một database dùng riêng cho job kiểm thử tích hợp:

```yaml
stages:
  - test

integration_tests:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: orders_test
    POSTGRES_USER: ci_user
    POSTGRES_PASSWORD: ci-only-password
    SPRING_PROFILES_ACTIVE: ci
    SPRING_DATASOURCE_URL: jdbc:postgresql://db:5432/orders_test
    SPRING_DATASOURCE_USERNAME: ci_user
    SPRING_DATASOURCE_PASSWORD: ci-only-password
  script:
    - mvn --batch-mode verify
```

Giải thích các phần chính:

- `image` chọn môi trường có Maven và JDK để biên dịch, chạy test.
- `services` khởi chạy PostgreSQL cùng job.
- `alias: db` tạo hostname để job truy cập PostgreSQL.
- `POSTGRES_DB`, `POSTGRES_USER` và `POSTGRES_PASSWORD` cấu hình database khởi tạo của image PostgreSQL chính thức.
- `SPRING_DATASOURCE_URL` dùng hostname `db`, cổng `5432` và tên database `orders_test`.
- `SPRING_PROFILES_ACTIVE: ci` yêu cầu Spring Boot nạp cấu hình dành cho CI.
- `mvn --batch-mode verify` chạy Maven lifecycle tới phase `verify`.

Mật khẩu `ci-only-password` chỉ là giá trị minh họa dùng cho database tạm của job. Không tái sử dụng nó cho môi trường thật. Với dữ liệu hoặc dịch vụ bên ngoài cần credential thực, hãy dùng CI/CD variables hoặc secret manager với scope phù hợp.

Image PostgreSQL khởi tạo database và user từ các biến `POSTGRES_*` khi tạo data directory lần đầu. Job variables được cung cấp cho service container và job container trong cấu hình này; các biến `SPRING_DATASOURCE_*` được ứng dụng dùng để kết nối.

## Kết nối tới service bằng alias

URL JDBC có cấu trúc:

```text
jdbc:postgresql://<host>:<port>/<database>
```

Với service ở trên, giá trị là:

```text
jdbc:postgresql://db:5432/orders_test
```

`db` là alias do GitLab Runner thiết lập từ `services`. `5432` là cổng PostgreSQL bên trong mạng job. Không cần publish cổng database ra máy host để job container truy cập service.

Nếu không khai báo alias, runner có thể tạo hostname mặc định dựa trên image name. Để cấu hình ứng dụng dễ đọc và ổn định, nên đặt alias tường minh rồi dùng đúng alias đó trong JDBC URL.

## Chờ database sẵn sàng

Runner có cơ chế chờ service container mở các cổng được khai báo, nhưng việc cổng TCP mở không đảm bảo schema đã được tạo hoặc ứng dụng có thể chạy truy vấn thành công. Database có thể cần thời gian khởi tạo data directory, tạo user, chạy migration hoặc nạp dữ liệu mẫu.

Có thể thêm bước kiểm tra cổng trước khi chạy Maven:

```yaml
script:
  - |
    for attempt in $(seq 1 30); do
      if bash -c 'echo > /dev/tcp/db/5432' >/dev/null 2>&1; then
        echo "PostgreSQL port is reachable"
        break
      fi
      sleep 2
    done
    if ! bash -c 'echo > /dev/tcp/db/5432' >/dev/null 2>&1; then
      echo "PostgreSQL did not become reachable" >&2
      exit 1
    fi
  - mvn --batch-mode verify
```

Đoạn chờ này kiểm tra kết nối TCP tới cổng `5432`; nó không xác thực username/password, database name hoặc schema. Ứng dụng vẫn cần xử lý lỗi kết nối tạm thời và migration phải hoàn tất trước khi test chạy truy vấn.

Nếu dùng health check hoặc công cụ như `pg_isready`, hãy bảo đảm công cụ đó có trong image job và kiểm tra đúng database/user cần sử dụng. Không giả định image Maven đã cài sẵn PostgreSQL client.

## Migration và dữ liệu kiểm thử

Database service mới thường bắt đầu với schema rỗng. Trước khi kiểm thử repository hoặc API, cần chuẩn bị cấu trúc bảng và dữ liệu phù hợp.

Có thể dùng một trong các cách:

- **Flyway:** đặt migration SQL trong `src/main/resources/db/migration` và để ứng dụng hoặc Maven task chạy migration.
- **Liquibase:** khai báo changelog và chạy update trước khi test.
- **SQL fixture:** chạy script tạo bảng và dữ liệu mẫu dành riêng cho test.
- **Test fixture của framework:** dùng setup/teardown để tạo và xóa dữ liệu trước hoặc sau mỗi test.

Với Spring Boot và Flyway, ứng dụng có thể tự chạy migration khi khởi động nếu dependency và cấu hình được bật. Hãy xác nhận migration đã hoàn tất trước khi test bắt đầu truy vấn. Nếu test tự quản lý schema, tránh để migration và test fixture tạo cùng một bảng theo hai cách khác nhau.

Dữ liệu test nên nhỏ, có thể tái tạo và không chứa thông tin thật của khách hàng. Test cần dọn dữ liệu sau khi chạy hoặc dùng transaction/namespace phù hợp để các lần chạy không phụ thuộc thứ tự.

## Chạy integration test bằng Maven

Unit test thường kiểm tra logic trong bộ nhớ và có thể dùng mock cho repository. Integration test kiểm tra nhiều thành phần hoạt động cùng nhau, ví dụ ứng dụng mở kết nối JDBC, chạy migration, ghi dữ liệu và đọc lại từ PostgreSQL.

Nếu dự án dùng Maven Failsafe cho integration tests, các lớp test có thể theo quy ước tên như `*IT` và được chạy trong các phase `integration-test` và `verify`. Cần cấu hình plugin trong `pom.xml` để Maven lifecycle thực sự chạy các test này; chỉ chạy `mvn verify` không tự biến mọi test class thành integration test.

Ví dụ lệnh:

```bash
mvn --batch-mode verify -Dspring.profiles.active=ci
```

Nếu profile đã được đặt qua `SPRING_PROFILES_ACTIVE`, không cần truyền lại `-Dspring.profiles.active=ci`. Hãy thống nhất một cách cấu hình để tránh profile bị ghi đè ngoài dự kiến.

Để dễ chẩn đoán, integration test nên kiểm tra một luồng thực tế: tạo một entity, lưu qua repository, đọc lại bằng truy vấn và xác nhận dữ liệu. Kiểm thử này chứng minh ứng dụng đã kết nối tới database service, thay vì chỉ kiểm tra rằng container đã khởi động.

## Phân biệt unit test và integration test trong pipeline

Bạn có thể tách hai nhóm kiểm thử thành job riêng:

```yaml
stages:
  - test

unit_tests:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode test

integration_tests:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: orders_test
    POSTGRES_USER: ci_user
    POSTGRES_PASSWORD: ci-only-password
    SPRING_PROFILES_ACTIVE: ci
    SPRING_DATASOURCE_URL: jdbc:postgresql://db:5432/orders_test
    SPRING_DATASOURCE_USERNAME: ci_user
    SPRING_DATASOURCE_PASSWORD: ci-only-password
  script:
    - mvn --batch-mode verify -DskipUnitTests
```

Đây là mẫu minh họa cách tách job; `-DskipUnitTests` chỉ có tác dụng nếu `pom.xml` và plugin test của dự án định nghĩa property này. Hãy dùng đúng property của dự án hoặc tách Maven profiles để tránh chạy unit tests hai lần.

Unit test không cần database service nên khởi động nhanh hơn. Integration test cần PostgreSQL và kiểm tra hành vi giữa các thành phần. Tách job giúp bạn thấy rõ chi phí, trạng thái và nguyên nhân lỗi của từng nhóm.

## Runner và executor cần hỗ trợ services

GitLab service containers cần executor có khả năng tạo container hoặc pod và kết nối mạng giữa job với service. Docker executor và Kubernetes executor là những lựa chọn phổ biến khi dùng `services`.

Shell executor chạy script trực tiếp trên host, không tự tạo service container từ `services:` trong `.gitlab-ci.yml`. Nếu job chạy trên Shell executor, cần dùng database đã được cài hoặc một database bên ngoài có thể truy cập từ host; khi đó phải quản lý vòng đời, quyền truy cập và dọn dữ liệu riêng.

| Executor | Cách dùng database trong job |
| --- | --- |
| Docker | Dùng `services` để tạo PostgreSQL container và alias trong mạng job. |
| Kubernetes | Runner tạo pod/job container và service theo cấu hình executor. |
| Shell | Kết nối tới database cài trên host hoặc dịch vụ ngoài; `services:` không tạo container database. |

Tags chỉ giúp định tuyến job đến runner. Tag `docker` không tự biến Shell executor thành Docker executor. Khi job không thấy hostname `db`, hãy xác nhận runner thực sự dùng executor hỗ trợ service containers.

## Cô lập dữ liệu giữa các pipeline

Với Docker executor, service container thường được tạo riêng cho job, vì vậy hai pipeline có thể chạy hai PostgreSQL service độc lập cùng lúc. Điều này giảm xung đột dữ liệu giữa các lần chạy.

Nếu dùng database ngoài hoặc database dùng chung cho nhiều job, hãy tạo database/schema riêng theo pipeline hoặc job, ví dụ dựa trên `CI_PIPELINE_ID` hoặc `CI_JOB_ID`. Dọn dữ liệu sau khi test để tránh một pipeline đọc dữ liệu của pipeline khác.

Không trỏ integration test vào database production. Không dùng dữ liệu thật hoặc credential production trong service thử nghiệm. Dữ liệu kiểm thử cần có thể xóa và tạo lại mà không ảnh hưởng hệ thống đang phục vụ người dùng.

## Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `UnknownHostException: db` | Service chưa được khai báo hoặc alias không khớp JDBC URL. | Kiểm tra `services`, `alias` và hostname trong `SPRING_DATASOURCE_URL`. |
| Connection refused | Database chưa mở cổng, service khởi động lỗi hoặc job dùng sai port. | Đọc log service, kiểm tra cổng `5432` và thêm bước chờ phù hợp. |
| Authentication failed | Username/password trong job khác với `POSTGRES_USER`/`POSTGRES_PASSWORD` khi service khởi tạo. | Đồng bộ biến, kiểm tra log khởi tạo và tránh tái sử dụng data directory cũ. |
| Database does not exist | Tên database trong JDBC URL khác `POSTGRES_DB`. | Đồng bộ tên database và kiểm tra log service. |
| Relation/table does not exist | Migration hoặc fixture chưa chạy, profile CI chưa được nạp. | Kiểm tra migration, thứ tự setup và cấu hình Spring profile. |
| Test pass local nhưng fail trong CI | Khác phiên bản Java/PostgreSQL, timezone, locale hoặc dữ liệu khởi tạo. | Ghim image/runtime, ghi log phiên bản và làm fixture có thể tái tạo. |
| Job không thấy service dù YAML có `services` | Runner dùng executor không hỗ trợ service container hoặc cấu hình mạng bị lỗi. | Kiểm tra executor, runner log và network của job. |
| Test ảnh hưởng lẫn nhau | Dữ liệu không được dọn hoặc database dùng chung. | Dùng database/schema riêng, transaction và cleanup sau test. |

Khi đọc lỗi, phân loại theo tầng: DNS/hostname, network/port, xác thực, database/schema, migration hoặc logic test. Cách phân loại này giúp tránh sửa JDBC URL khi nguyên nhân thực tế là migration chưa chạy.

## Bài thực hành

1. Chuẩn bị một ứng dụng Java/Maven có integration test ghi và đọc dữ liệu qua PostgreSQL.
2. Khai báo PostgreSQL trong `services`, đặt alias `db` và cấu hình JDBC URL dùng hostname này.
3. Tạo profile `ci` và cấu hình datasource đọc từ biến môi trường.
4. Bổ sung migration hoặc fixture để tạo schema và dữ liệu thử nghiệm.
5. Chạy `mvn --batch-mode verify` trên runner hỗ trợ service containers; xác nhận test kết nối và truy vấn thành công.
6. Thử thay alias, password hoặc tên database trong môi trường thử nghiệm để quan sát lỗi và tìm đúng tầng nguyên nhân.
7. Chạy hai pipeline đồng thời và xác nhận dữ liệu test được cô lập; nếu dùng database ngoài, tạo schema riêng cho từng pipeline.

Khi hoàn thành, bạn có thể chạy ứng dụng thử nghiệm với database service trong GitLab CI/CD, kiểm soát cấu hình kết nối và chuẩn bị dữ liệu trước khi test. Hãy giữ database CI tạm thời, cô lập và có thể tái tạo để mỗi pipeline cho kết quả đáng tin cậy.
