# Biến cấu hình, thông tin xác thực và dữ liệu thử nghiệm của service

Trong GitLab CI/CD, `services` cho phép job sử dụng các container phụ trợ như PostgreSQL, MySQL hoặc Redis trong lúc build và kiểm thử. Job chạy trong container được khai báo bằng `image`; mỗi service chạy trong một container riêng và được truy cập qua mạng bằng hostname hoặc alias. Để kiểm thử ổn định, nhóm cần cấu hình đúng biến môi trường của service, cung cấp thông tin xác thực phù hợp và chuẩn bị dữ liệu thử nghiệm có thể tái tạo.

Bài học thuộc chương **Image và services** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml**, nơi người học thực hành job, stage, runner, build, kiểm thử, đóng gói và triển khai. Bài này tập trung vào ba phần gắn với service: biến cấu hình, credentials và test data.

## 1. Phân biệt image của job và service

`image` xác định container nơi runner thực thi `before_script`, `script` và `after_script`. `services` khai báo các container phụ trợ mà job cần kết nối qua mạng. Service không cài thêm công cụ vào container của job và không thay thế image của job.

Ví dụ, một ứng dụng cần PostgreSQL để chạy integration test:

```yaml
test_api:
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
  script:
    - npm ci
    - npm test
```

Trong ví dụ này:

- `node:22-alpine` là môi trường chạy lệnh của job. Nó cần có Node.js và npm.
- `postgres:16-alpine` là service chạy cơ sở dữ liệu.
- `db` là hostname mà job dùng để kết nối tới PostgreSQL.
- Lệnh `npm test` chạy trong container của job, nhưng có thể kết nối tới database trong service.

Nếu khai báo service PostgreSQL, lệnh `psql` không tự xuất hiện trong container Node.js. Muốn gọi `psql`, hãy chọn image job có PostgreSQL client, cài client vào image job hoặc đóng gói công cụ cần thiết trong image riêng.

Service container được runner khởi tạo trước khi chạy các bước `before_script` và `script`; service dừng khi job kết thúc. Khả năng sử dụng services phụ thuộc executor và cấu hình runner. Hãy dùng executor hỗ trợ service containers, chẳng hạn Docker hoặc Kubernetes, và xác nhận runner có thể tải image, tạo mạng và khởi động service.

## 2. Địa chỉ kết nối: hostname, alias và cổng

Job và service là hai container riêng. Trong Docker executor, job kết nối tới service qua hostname được tạo từ tên image hoặc alias được khai báo. Không dùng `localhost` để kết nối tới database service, vì `localhost` trỏ tới chính container job.

Đặt alias tường minh giúp cấu hình dễ đọc và không phụ thuộc quy tắc tạo hostname mặc định:

```yaml
services:
  - name: postgres:16-alpine
    alias: db
  - name: redis:7-alpine
    alias: cache
```

Job có thể dùng:

- `db:5432` để kết nối PostgreSQL.
- `cache:6379` để kết nối Redis.

Với nhiều service dùng cùng một image hoặc tên image dài, alias tường minh tránh nhầm hostname. Nếu dùng nhiều service phụ thuộc nhau, hãy cấu hình mạng để chúng có thể phân giải hostname và kết nối qua các cổng cần thiết. Với Docker executor, có thể bật mạng riêng cho từng job bằng biến `FF_NETWORK_PER_BUILD`:

```yaml
variables:
  FF_NETWORK_PER_BUILD: "true"
```

Mạng riêng theo job giúp các container của job giao tiếp qua alias và giới hạn việc chia sẻ mạng giữa các job. Cấu hình cụ thể cần phù hợp với executor, phiên bản GitLab Runner và chính sách mạng của tổ chức.

| Thành phần | Nơi chạy | Ví dụ hostname/cổng | Vai trò |
|---|---|---|---|
| Job container | Container được khai báo bằng `image` | Trong Docker executor, `localhost` là chính container job | Chạy script, test và client |
| PostgreSQL service | Container phụ trợ | `db:5432` | Lưu dữ liệu quan hệ cho test |
| Redis service | Container phụ trợ | `cache:6379` | Cung cấp cache hoặc hàng đợi thử nghiệm |

## 3. Truyền biến cấu hình vào service

Service thường đọc biến môi trường để khởi tạo database, user, password, cổng hoặc chế độ hoạt động. Ví dụ, image PostgreSQL chính thức sử dụng các biến như:

- `POSTGRES_DB`: tên database được tạo khi khởi tạo.
- `POSTGRES_USER`: user được tạo khi khởi tạo; với image PostgreSQL chính thức, user này có quyền superuser trong instance thử nghiệm.
- `POSTGRES_PASSWORD`: mật khẩu của user đó.
- `PGDATA`: thư mục dữ liệu PostgreSQL.

Các biến được khai báo trong `.gitlab-ci.yml` ở cấp pipeline hoặc job được truyền tới service container. Vì vậy, biến dùng để cấu hình service có thể được khai báo trong job:

```yaml
test_api:
  image: postgres:16-alpine
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    FF_NETWORK_PER_BUILD: "true"
    POSTGRES_DB: "app_test"
    POSTGRES_USER: "ci_user"
    POSTGRES_PASSWORD: "ci-only-password"
    DB_HOST: "db"
    DB_PORT: "5432"
  script:
    - echo "Chạy kiểm thử với database app_test"
```

Trong ví dụ này, các biến YAML của job được cung cấp cho job và service. `POSTGRES_DB`, `POSTGRES_USER` và `POSTGRES_PASSWORD` cấu hình PostgreSQL; `DB_HOST` và `DB_PORT` là thông tin kết nối mà script ứng dụng có thể sử dụng.

Mật khẩu minh họa `ci-only-password` chỉ dành cho database dùng một lần trong job. Không dùng mật khẩu này cho môi trường dùng chung hoặc production. Giá trị khai báo trong `.gitlab-ci.yml` được lưu cùng repository và người có quyền đọc mã nguồn có thể xem được.

### Dùng services:variables cho từng service

Khi cần đặt biến chỉ dành cho một service, có thể khai báo `variables` ngay trong phần tử service:

```yaml
test_api:
  image: postgres:16-alpine
  services:
    - name: postgres:16-alpine
      alias: db
      variables:
        POSTGRES_DB: "app_test"
        POSTGRES_USER: "ci_user"
        POSTGRES_PASSWORD: "ci-only-password"
  script:
    - echo "Service db được khởi tạo với database app_test"
```

Các biến trong `services:variables` chỉ được chuyển tới container service tương ứng; chúng không tự xuất hiện trong container job. Cú pháp này phù hợp với cấu hình service tĩnh và tách riêng biến khởi tạo service khỏi môi trường job.

Lưu ý: giá trị trong `services:variables` không hỗ trợ tham chiếu hoặc nội suy biến. Không viết `POSTGRES_PASSWORD: "$TEST_DB_PASSWORD"` ở vị trí này với kỳ vọng GitLab tự thay thế biến. Nếu cần dùng giá trị động từ CI/CD variable, hãy dùng cách ánh xạ biến YAML được mô tả ở phần tiếp theo.

## 4. Cung cấp credentials mà không ghi mật khẩu thật vào YAML

Thông tin xác thực của service phải có phạm vi và vòng đời phù hợp. Với database tạm thời tạo cho mỗi job, có thể dùng một mật khẩu thử nghiệm không nhạy cảm. Với hệ thống bên ngoài hoặc dữ liệu cần bảo vệ, hãy lưu credentials trong **Settings > CI/CD > Variables** hoặc dùng cơ chế secrets phù hợp của tổ chức.

Có một khác biệt quan trọng: biến được tạo trong GitLab UI không mặc định được truyền trực tiếp vào service container. Service container không được xem là đáng tin cậy. Biến được khai báo trong `.gitlab-ci.yml` mới mặc định được chuyển tới service.

Nếu service thực sự cần một UI-defined variable, có thể ánh xạ nó sang một biến khác được khai báo trong YAML:

```yaml
variables:
  POSTGRES_PASSWORD: "$TEST_DB_PASSWORD"
```

Trong ví dụ, `TEST_DB_PASSWORD` là CI/CD variable được quản lý trong GitLab UI; `POSTGRES_PASSWORD` là biến YAML tham chiếu tới nó. Tên biến ánh xạ phải khác tên biến gốc để GitLab có thể mở rộng tham chiếu. Cần kiểm tra cài đặt variable expansion và giới hạn của biến được masked trong phiên bản GitLab đang dùng. Không in giá trị ra log để kiểm tra.

Khi ánh xạ một UI variable sang YAML, giá trị đó trở nên khả dụng trong môi trường service. Chỉ làm vậy khi service image được tin cậy và thực sự cần credentials. Bất kỳ mã nào chạy trong service container đều có thể đọc biến môi trường được cấp cho container đó; do đó, việc chuyển secret sang service làm tăng phạm vi nơi secret có thể bị lộ.

### Nguyên tắc bảo vệ credentials

- Không lưu mật khẩu production, token thật hoặc khóa riêng trong `.gitlab-ci.yml`.
- Dùng credentials riêng cho database thử nghiệm; giới hạn quyền của user ở đúng database và thao tác cần kiểm thử.
- Chỉ chuyển secret vào service thực sự cần nó.
- Dùng protected variables cho các pipeline và nhánh đáp ứng chính sách bảo vệ.
- Không cấp secret production cho pipeline chạy mã chưa được review hoặc merge request từ nguồn không tin cậy.
- Không in biến môi trường, lệnh có chứa mật khẩu hoặc nội dung file secret vào log.
- Xóa hoặc luân chuyển credentials thử nghiệm nếu chúng được tái sử dụng ngoài phạm vi job.

## 5. Chuẩn bị dữ liệu thử nghiệm cho service

Một database service mới thường bắt đầu với dữ liệu rỗng. Job cần tạo schema và nạp dữ liệu thử nghiệm trước khi chạy integration test. Cách dễ kiểm soát là lưu script seed trong repository, ví dụ `ci/seed.sql`.

```sql
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);

INSERT INTO customers (id, name)
VALUES
    (1, 'Test customer A'),
    (2, 'Test customer B')
ON CONFLICT (id)
DO UPDATE SET name = EXCLUDED.name;
```

Script này tạo bảng nếu chưa có và chèn hai bản ghi thử nghiệm. `ON CONFLICT` làm thao tác seed có thể chạy lại mà không tạo bản ghi trùng theo khóa chính. Dữ liệu có thể được điều chỉnh theo schema của ứng dụng.

Sau khi service sẵn sàng, job chạy seed script bằng `psql`:

```sh
export PGPASSWORD="$POSTGRES_PASSWORD"

psql \
  --host="$DB_HOST" \
  --port="$DB_PORT" \
  --username="$POSTGRES_USER" \
  --dbname="$POSTGRES_DB" \
  --set=ON_ERROR_STOP=1 \
  --file=ci/seed.sql
```

Tùy chọn `ON_ERROR_STOP=1` yêu cầu `psql` dừng và trả lỗi khi câu lệnh SQL gặp vấn đề. Nhờ đó, job không tiếp tục chạy test với dữ liệu chỉ được nạp một phần.

Dữ liệu thử nghiệm nên:

- Được tạo từ đầu hoặc reset theo cách xác định cho mỗi job.
- Không chứa dữ liệu cá nhân hoặc bản sao dữ liệu production.
- Có giá trị ổn định để test có thể dự đoán kết quả.
- Được seed bằng script có thể review và chạy lại.
- Không phụ thuộc vào thứ tự ngẫu nhiên của các test khác.
- Được dọn dẹp cùng service khi job kết thúc.

Không nên tải bản sao database production về runner chỉ để tạo dữ liệu test. Hãy tạo fixture tổng hợp, dữ liệu giả lập hoặc tập dữ liệu đã được ẩn danh theo chính sách của tổ chức.

## 6. Chờ service sẵn sàng trước khi kết nối

Runner kiểm tra các cổng được service image công bố và có thể cảnh báo nếu service không mở cổng đúng thời gian. Tuy nhiên, một cổng đã mở chưa chắc database đã hoàn tất khởi tạo, tạo user hoặc nạp schema.

Hãy kiểm tra readiness từ job bằng công cụ chuyên dụng, ví dụ `pg_isready` cho PostgreSQL:

```sh
attempt=0

until pg_isready --host="$DB_HOST" --port="$DB_PORT" --username="$POSTGRES_USER"; do
  attempt=$((attempt + 1))

  if [ "$attempt" -ge 30 ]; then
    echo "PostgreSQL chưa sẵn sàng sau 30 lần thử" >&2
    exit 1
  fi

  sleep 1
done

echo "PostgreSQL đã sẵn sàng"
```

Vòng lặp có giới hạn tránh chờ vô thời hạn nếu service không khởi động được. Nếu hết số lần thử, job trả mã lỗi và log cho biết nguyên nhân gần nhất.

Một khoảng `sleep 10` cố định có thể chạy được trên máy nhanh nhưng thất bại trên runner bận hoặc khi database khởi tạo lâu. Kiểm tra readiness theo giao thức của service đáng tin cậy hơn.

## 7. Ví dụ hoàn chỉnh: PostgreSQL service với credentials và seed data

Ví dụ sau dùng image PostgreSQL làm môi trường job để có sẵn `psql` và `pg_isready`. `entrypoint: [""]` bỏ entrypoint mặc định của image trong container job để runner gọi shell script. Service PostgreSQL vẫn dùng entrypoint mặc định để khởi tạo database.

```yaml
stages:
  - test

integration_tests:
  stage: test
  image:
    name: postgres:16-alpine
    entrypoint: [""]
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    FF_NETWORK_PER_BUILD: "true"
    DB_HOST: "db"
    DB_PORT: "5432"
    POSTGRES_DB: "app_test"
    POSTGRES_USER: "ci_user"
    POSTGRES_PASSWORD: "ci-only-password"
  script:
    - export PGPASSWORD="$POSTGRES_PASSWORD"
    - |
      attempt=0
      until pg_isready --host="$DB_HOST" --port="$DB_PORT" --username="$POSTGRES_USER"; do
        attempt=$((attempt + 1))
        if [ "$attempt" -ge 30 ]; then
          echo "PostgreSQL chưa sẵn sàng" >&2
          exit 1
        fi
        sleep 1
      done
    - psql --host="$DB_HOST" --port="$DB_PORT" --username="$POSTGRES_USER" --dbname="$POSTGRES_DB" --set=ON_ERROR_STOP=1 --file=ci/seed.sql
    - |
      customer_count="$(psql --host="$DB_HOST" --port="$DB_PORT" --username="$POSTGRES_USER" --dbname="$POSTGRES_DB" --tuples-only --no-align --command='SELECT COUNT(*) FROM customers;')"
      if [ "$customer_count" != "2" ]; then
        echo "Dữ liệu thử nghiệm không đúng: mong đợi 2 customers, nhận được $customer_count" >&2
        exit 1
      fi
    - ./ci/run-integration-tests.sh
```

Trong ví dụ:

1. Runner khởi động job container và PostgreSQL service.
2. Service nhận cấu hình database từ các biến YAML.
3. Job kết nối tới hostname `db` trên cổng `5432`.
4. `pg_isready` xác nhận PostgreSQL đã nhận kết nối.
5. `psql` tạo dữ liệu từ `ci/seed.sql`.
6. Job kiểm tra số bản ghi mong đợi rồi chạy integration test.
7. Khi job kết thúc, runner dừng các container service được tạo cho job.

Mật khẩu trong ví dụ chỉ dùng để minh họa cho database tạm thời. Nếu sử dụng credentials từ GitLab UI, hãy ánh xạ chúng theo hướng dẫn ở phần 4 và đánh giá kỹ việc đưa secret vào service container.

Trong dự án thực tế, image job thường là image ứng dụng có sẵn runtime và database client. Khi đó thay `postgres:16-alpine` ở `image` bằng image phù hợp với ứng dụng, cài PostgreSQL client trong image đó và giữ PostgreSQL chỉ ở `services`.

## 8. Dùng nhiều service trong cùng một job

Một integration test có thể cần cả database và cache. Mỗi service nên có alias và cấu hình riêng để ứng dụng kết nối đúng đích:

```yaml
integration_tests:
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
      variables:
        POSTGRES_DB: "app_test"
        POSTGRES_USER: "ci_user"
        POSTGRES_PASSWORD: "ci-only-password"
    - name: redis:7-alpine
      alias: cache
  variables:
    FF_NETWORK_PER_BUILD: "true"
    DB_HOST: "db"
    DB_PORT: "5432"
    DB_NAME: "app_test"
    DB_USER: "ci_user"
    DB_PASSWORD: "ci-only-password"
    REDIS_HOST: "cache"
    REDIS_PORT: "6379"
  script:
    - npm ci
    - npm run test:integration
```

Ứng dụng có thể đọc `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` và `REDIS_HOST` từ job variables. Các biến trong `services:variables` của PostgreSQL chỉ được cung cấp cho service database, nên ví dụ khai báo riêng bộ thông tin kết nối dành cho ứng dụng. Mật khẩu lặp lại ở đây chỉ là credentials dùng một lần cho database thử nghiệm. Redis sử dụng cấu hình mặc định trong ví dụ; nếu cần password hoặc chế độ riêng, hãy đọc tài liệu image Redis được chọn và khai báo cấu hình tương ứng.

Nếu có nhiều service, hãy xác định rõ service nào cần biến nào. Không đưa mọi credentials vào biến toàn cục nếu chỉ một service cần chúng. Cấu hình nhỏ, có alias và trách nhiệm rõ ràng giúp chẩn đoán kết nối dễ hơn.

## 9. Chẩn đoán lỗi cấu hình service

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `could not translate host name` | Alias sai hoặc service chưa nằm trong mạng job | Kiểm tra `alias`, executor và cấu hình mạng |
| `connection refused` | Service chưa sẵn sàng hoặc sai cổng | Dùng công cụ readiness, kiểm tra cổng và log service |
| `password authentication failed` | User/password giữa job và service không khớp | Kiểm tra tên biến, giá trị được ánh xạ và cấu hình image |
| `database does not exist` | Sai tên database hoặc service chưa khởi tạo database như mong đợi | Kiểm tra `POSTGRES_DB` và log khởi tạo |
| Lệnh `psql` không tìm thấy | Job image không có PostgreSQL client | Dùng image có client hoặc cài client vào job image |
| Test chạy trước khi seed hoàn tất | Thiếu bước readiness hoặc seed không được chờ | Chạy seed tuần tự và bật `ON_ERROR_STOP=1` |
| UI secret không xuất hiện trong service | UI variables không được truyền tới service theo mặc định | Ánh xạ sang biến YAML khác nếu service thực sự cần và được tin cậy |

Khi bật `CI_DEBUG_SERVICES` để thu thập log service, log service được đưa vào job trace song song với log của job. Cơ chế này có thể làm lộ cả biến đã masked nếu service ghi giá trị đó ra log, vì vậy chỉ bật khi chủ động chẩn đoán trong môi trường thử nghiệm và bảo đảm service không ghi password, token hoặc dữ liệu nhạy cảm ra log.

## 10. Bài thực hành: kiểm thử ứng dụng với database service

Thực hiện trong project thử nghiệm hoặc nhánh riêng. Không sử dụng dữ liệu production và không cấp quyền truy cập production cho job.

**Bước 1 — Khai báo PostgreSQL service.**

Thêm service `postgres:16-alpine` với alias `db`. Khai báo database, user và password dùng riêng cho job.

**Bước 2 — Kiểm tra kết nối.**

Từ job container, chạy `pg_isready` với host `db` và cổng `5432`. Thử thay alias sai để quan sát lỗi phân giải hostname, sau đó khôi phục.

**Bước 3 — Nạp dữ liệu thử nghiệm.**

Tạo `ci/seed.sql`, tạo bảng và chèn một số bản ghi giả lập. Chạy bằng `psql` với `ON_ERROR_STOP=1`.

**Bước 4 — Kiểm tra dữ liệu.**

Truy vấn số lượng bản ghi và so sánh với giá trị mong đợi. Thử làm sai một câu lệnh SQL để xác nhận job dừng trước khi chạy test.

**Bước 5 — Thêm credentials từ GitLab UI.**

Tạo một biến thử nghiệm trong Settings > CI/CD > Variables. Không dùng mật khẩu thật hoặc biến production. Thử quan sát rằng UI variable không tự xuất hiện trong service; sau đó ánh xạ sang biến YAML khác theo tài liệu GitLab và xác minh service có thể sử dụng mà không in giá trị ra log.

**Bước 6 — Thêm service thứ hai.**

Khai báo Redis với alias `cache` và cấu hình ứng dụng kết nối tới hai hostname. Xác nhận test dùng đúng database và cache.

**Bước 7 — Kiểm tra tính tái lập.**

Chạy pipeline nhiều lần và xác nhận mỗi lần có môi trường service mới, seed data cho kết quả nhất quán, không phụ thuộc trạng thái của lần chạy trước.

Khi hoàn thành, người học cần giải thích được:

1. Vì sao job phải dùng alias `db` thay vì `localhost`?
2. Biến YAML được truyền tới service khác gì biến được tạo trong GitLab UI?
3. `services:variables` có thể tham chiếu biến khác hay không?
4. Vì sao không nên chuyển credentials production vào service của merge request chưa được tin cậy?
5. Tại sao cần readiness check và seed script trước khi chạy integration test?
6. Vì sao dữ liệu thử nghiệm cần được tạo lại và có kết quả xác định ở mỗi lần chạy?

## 11. Nguyên tắc thiết kế

Service là một phần của môi trường kiểm thử, vì vậy cấu hình phải có thể tái tạo và giới hạn quyền. Hãy ghim phiên bản image thay vì dùng `latest`, chọn alias rõ ràng, khai báo biến đúng phạm vi, dùng credentials riêng và chuẩn bị dữ liệu thử nghiệm có thể chạy lại.

Chỉ cấp cho service những biến và quyền nó cần. Đặc biệt, hãy nhớ service container có thể đọc những biến YAML được chuyển tới nó. Không chuyển secret nhạy cảm cho service image chưa được tin cậy, không dùng dữ liệu production làm fixture và không để job kiểm thử có đường truy cập tới môi trường phát hành.

## 12. Kết luận

Trong GitLab CI/CD, `image` cung cấp môi trường thực thi cho job, còn `services` khởi chạy các container phụ trợ như database và cache. Job kết nối tới service bằng hostname hoặc alias, sử dụng biến môi trường để cấu hình service và script ứng dụng.

Biến khai báo trong YAML được truyền tới service; UI-defined variables không được truyền mặc định vì service container không được tin cậy. Khi service cần một secret, hãy ánh xạ có chủ đích và chỉ cấp cho service đã được tin cậy. Kết hợp readiness check, seed data có thể tái tạo và credentials chỉ dùng cho kiểm thử giúp integration test ổn định, dễ chẩn đoán và an toàn.

## Tài liệu tham khảo

- [GitLab Docs: Services](https://docs.gitlab.com/ci/services/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Use CI/CD variables in job scripts](https://docs.gitlab.com/ci/variables/job_scripts/)
- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)

