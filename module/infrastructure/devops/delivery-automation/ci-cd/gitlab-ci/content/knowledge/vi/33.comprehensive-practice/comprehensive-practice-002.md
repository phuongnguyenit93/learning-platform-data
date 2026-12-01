# Bổ sung service cơ sở dữ liệu và báo cáo kiểm thử tích hợp

Một ứng dụng thường cần cơ sở dữ liệu để kiểm tra luồng nghiệp vụ thực tế. Unit test có thể chạy nhanh mà không cần dịch vụ bên ngoài, nhưng integration test cần xác minh ứng dụng kết nối, truy vấn, ghi dữ liệu và xử lý transaction đúng với hệ quản trị cơ sở dữ liệu mà hệ thống sử dụng. GitLab CI/CD hỗ trợ khởi chạy các service container cùng job để tạo môi trường kiểm thử tạm thời, sau đó thu thập kết quả kiểm thử thành báo cáo mà nhóm có thể xem ngay trong pipeline và merge request.

Bài thực hành này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Người học sẽ bổ sung PostgreSQL service vào `.gitlab-ci.yml`, chờ database sẵn sàng, áp dụng migration, chạy integration test và xuất báo cáo JUnit cùng Cobertura. Quy trình giúp tự động hóa kiểm thử và đóng gói bằng pipeline có thể lặp lại, đồng thời giữ secrets và dữ liệu kiểm thử trong phạm vi an toàn.

## Kết quả cần đạt

Sau khi hoàn thành, người học có thể:

- Khai báo một database service bằng `services` và đặt hostname ổn định bằng `alias`.
- Cấu hình biến môi trường để ứng dụng trong job kết nối đến database service.
- Phân biệt việc service container đã khởi động với việc database đã sẵn sàng nhận kết nối.
- Chuẩn bị schema bằng migration hoặc fixture trước khi chạy integration test.
- Xuất JUnit XML và Cobertura coverage report thành GitLab job artifacts.
- Đọc báo cáo khi job thất bại và xử lý các lỗi kết nối, migration hoặc kiểm thử.

## Mô hình job và database service

Trong ví dụ, job chạy trong container Python và PostgreSQL chạy trong một service container riêng. GitLab Runner kết nối job container và service container vào mạng của job. Tên alias `db` trở thành hostname mà tiến trình trong job dùng để kết nối đến PostgreSQL.

```mermaid
flowchart LR
    P[GitLab pipeline] --> J[Integration test job]
    J -->|DNS: db:5432| DB[(PostgreSQL service)]
    J --> M[Apply migrations]
    M --> DB
    J --> T[Run integration tests]
    T --> DB
    J --> R[JUnit XML and Cobertura]
    R --> A[GitLab artifacts and test report]
```

Job container và database service có vòng đời gắn với job. Mỗi lần chạy pipeline, GitLab Runner tạo môi trường service tương ứng; khi job kết thúc, service tạm thời được dọn theo vòng đời runner. Dữ liệu được ghi vào database trong job không phải dữ liệu bền vững để dùng cho pipeline khác. Hãy tạo schema và dữ liệu mẫu từ migration, fixture hoặc seed script ở mỗi lần chạy.

### Khai báo service

Một service được khai báo trong `services` của job:

```yaml
integration_test:
  stage: test
  image: python:3.12-bookworm
  services:
    - name: postgres:16
      alias: db
```

`image` là container chứa công cụ chạy job; `services` là các container phụ trợ mà job cần, ví dụ PostgreSQL, Redis hoặc một dịch vụ giả lập API. `alias` tạo hostname dễ nhớ để ứng dụng kết nối. Với alias `db`, cấu hình kết nối cần dùng host `db` và cổng mặc định `5432`.

Không dùng `localhost` hoặc `127.0.0.1` làm host của service trong mô hình Docker executor thông thường: các địa chỉ đó trỏ về chính job container. Nếu runner sử dụng executor hoặc cấu hình mạng đặc biệt, cần đối chiếu cách runner cung cấp network và service hostname trước khi áp dụng ví dụ.

### Truyền cấu hình cho PostgreSQL

Image PostgreSQL chính thức hỗ trợ các biến khởi tạo như `POSTGRES_DB`, `POSTGRES_USER` và `POSTGRES_PASSWORD`. Khai báo chúng ở cấp job để service nhận được cấu hình khi khởi động:

```yaml
variables:
  POSTGRES_DB: app_test
  POSTGRES_USER: ci_app
  POSTGRES_PASSWORD: ci-only-password
```

Mật khẩu tĩnh trong ví dụ chỉ dành cho database tạm thời được tạo riêng trong job kiểm thử. Không dùng giá trị này cho môi trường dùng chung hoặc production. Nếu môi trường kiểm thử có yêu cầu bí mật riêng, dùng CI/CD variable được giới hạn theo project, environment và protected ref phù hợp. Tránh in biến môi trường hoặc connection string có mật khẩu ra log.

Ứng dụng kết nối qua hostname service:

```text
postgresql://ci_app:ci-only-password@db:5432/app_test
```

Tùy thư viện database, ứng dụng có thể nhận URL qua `DATABASE_URL` hoặc các biến riêng như `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`. Chọn một quy ước nhất quán với cấu hình của ứng dụng.

## Chờ database sẵn sàng

Runner có thể chờ service mở các cổng được khai báo trước khi chạy script. Tuy nhiên, việc cổng TCP đã mở chưa chắc đồng nghĩa database đã hoàn tất khởi tạo và sẵn sàng nhận truy vấn. PostgreSQL có thể cần thêm thời gian để tạo database, user và áp dụng thiết lập ban đầu.

Vì vậy, job nên có bước readiness check bằng `pg_isready` hoặc một phép thử kết nối tương đương. Lệnh `pg_isready` được cung cấp bởi PostgreSQL client; image Python mẫu cần cài `postgresql-client` trước khi sử dụng.

```yaml
before_script:
  - apt-get update -qq
  - apt-get install -y --no-install-recommends postgresql-client
  - python -m pip install -r requirements-dev.txt
  - mkdir -p reports
script:
  - |
    attempt=0
    until pg_isready -h db -p 5432 -U "$POSTGRES_USER" -d "$POSTGRES_DB"; do
      attempt=$((attempt + 1))
      if [ "$attempt" -ge 30 ]; then
        echo "PostgreSQL did not become ready" >&2
        exit 1
      fi
      sleep 2
    done
```

Vòng lặp chờ tối đa khoảng một phút. Khi database không sẵn sàng, job kết thúc với lỗi rõ ràng thay vì treo vô hạn hoặc để hàng loạt test thất bại vì cùng một nguyên nhân kết nối. Với pipeline chạy thường xuyên, có thể tạo CI image đã cài sẵn `postgresql-client` và các dependency cần thiết để giảm thời gian cài đặt ở mỗi job.

Readiness check chỉ xác nhận database chấp nhận kết nối. Nó chưa xác nhận schema mới nhất đã được tạo, migration thành công hay dữ liệu nghiệp vụ đã sẵn sàng. Những điều kiện đó thuộc bước migration và chuẩn bị fixture.

## Áp dụng migration và chuẩn bị dữ liệu kiểm thử

Integration test nên chạy trên schema được tạo từ chính migration của ứng dụng. Điều này giúp phát hiện trường hợp migration bị thiếu, sai thứ tự hoặc không tương thích với database mới.

Với ứng dụng Python sử dụng Alembic, lệnh migration thường có dạng:

```bash
python -m alembic upgrade head
```

Đặt lệnh sau readiness check và trước test. Với framework hoặc ngôn ngữ khác, thay bằng lệnh migration tương ứng của dự án, chẳng hạn migration command của Django, Rails hoặc công cụ nội bộ. Không bỏ qua migration bằng cách dùng một database đã được chuẩn bị thủ công từ trước, vì cách đó có thể che giấu lỗi trong quy trình khởi tạo môi trường.

Sau migration, chuẩn bị dữ liệu kiểm thử bằng fixture hoặc seed script có thể chạy lặp lại. Mỗi test nên tạo dữ liệu riêng, dùng transaction/rollback hoặc dọn dữ liệu sau khi chạy. Không để các test phụ thuộc vào thứ tự thực thi hoặc vào dữ liệu còn sót lại từ lần chạy trước.

Ví dụ một integration test Python kiểm tra kết nối và truy vấn cơ bản bằng `psycopg`:

```python
import os

import psycopg


def test_database_accepts_queries():
    database_url = os.environ["DATABASE_URL"]

    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            assert cursor.fetchone() == (1,)
```

Đảm bảo `psycopg`, `pytest` và `pytest-cov` đã được khai báo trong dependency dành cho kiểm thử. Test thực tế nên kiểm tra hành vi của repository hoặc service layer của ứng dụng, ví dụ tạo một bản ghi, đọc lại bản ghi và xác nhận constraint hoặc transaction hoạt động đúng. Tránh chỉ kiểm tra `SELECT 1` rồi xem đó là bằng chứng đầy đủ cho toàn bộ tích hợp database.

## Tạo báo cáo kiểm thử và coverage

GitLab có thể đọc báo cáo JUnit XML để hiển thị số test thành công, thất bại và bị bỏ qua trong giao diện pipeline hoặc merge request. Với Python và pytest, dùng tùy chọn `--junitxml`:

```bash
python -m pytest tests/integration \
  --junitxml=reports/integration-junit.xml
```

Nếu cần báo cáo coverage, `pytest-cov` có thể xuất XML tương thích Cobertura:

```bash
python -m pytest tests/integration \
  --junitxml=reports/integration-junit.xml \
  --cov=app \
  --cov-report=xml:reports/coverage.xml \
  --cov-report=term
```

Trong đó `app` là package cần đo coverage; thay bằng package thực tế của dự án. `--cov-report=term` in tổng quan ra log, còn `--cov-report=xml` tạo file để GitLab hiển thị thông tin coverage theo dòng trong merge request nếu phiên bản và giao diện GitLab hỗ trợ.

Khai báo báo cáo trong `.gitlab-ci.yml`:

```yaml
artifacts:
  when: always
  expire_in: 1 week
  paths:
    - reports/
  reports:
    junit: reports/integration-junit.xml
    coverage_report:
      coverage_format: cobertura
      path: reports/coverage.xml
```

Hai cấu hình có vai trò khác nhau:

- `artifacts:reports:junit` đăng ký file JUnit để GitLab phân tích kết quả test và hiển thị báo cáo.
- `artifacts:reports:coverage_report` đăng ký file Cobertura để GitLab xử lý thông tin coverage theo dòng.
- `artifacts:paths` lưu file để người dùng tải hoặc kiểm tra trực tiếp. `when: always` giúp lưu các file đã tạo ngay cả khi test thất bại; `expire_in` giới hạn thời gian lưu artifact.

Nếu muốn hiển thị phần trăm coverage tổng thể trong pipeline hoặc merge request, có thể khai báo thêm thuộc tính `coverage` với regular expression khớp dòng tổng kết trong log. Đây là cơ chế đọc phần trăm từ output của job, độc lập với `coverage_report` dùng để hiển thị coverage theo dòng.

```yaml
coverage: '/TOTAL\s+\d+\s+\d+\s+(\d+%)/'
```

Regular expression phải khớp định dạng output thực tế của công cụ coverage. Nếu thay phiên bản pytest-cov hoặc định dạng báo cáo, hãy kiểm tra lại log để tránh trường hợp job tạo được XML nhưng GitLab không trích xuất được phần trăm.

## Pipeline mẫu hoàn chỉnh

Ví dụ dưới đây giả định dự án dùng Python, pytest, pytest-cov, psycopg và Alembic. Nếu dự án có stage `test` và dependency đã được quản lý trong `requirements-dev.txt`, có thể bổ sung job sau vào `.gitlab-ci.yml` hiện tại. Nếu chưa có stage tương ứng, thêm `test` vào danh sách `stages` theo thứ tự pipeline của dự án.

```yaml
stages:
  - test

integration_test:
  stage: test
  image: python:3.12-bookworm
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: ci_app
    POSTGRES_PASSWORD: ci-only-password
  before_script:
    - apt-get update -qq
    - apt-get install -y --no-install-recommends postgresql-client
    - python -m pip install -r requirements-dev.txt
    - mkdir -p reports
  script:
    - |
      attempt=0
      until pg_isready -h db -p 5432 -U "$POSTGRES_USER" -d "$POSTGRES_DB"; do
        attempt=$((attempt + 1))
        if [ "$attempt" -ge 30 ]; then
          echo "PostgreSQL did not become ready" >&2
          exit 1
        fi
        sleep 2
      done
    - export DATABASE_URL="postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@db:5432/${POSTGRES_DB}"
    - python -m alembic upgrade head
    - python -m pytest tests/integration --junitxml=reports/integration-junit.xml --cov=app --cov-report=xml:reports/coverage.xml --cov-report=term
  coverage: '/TOTAL\s+\d+\s+\d+\s+(\d+%)/'
  artifacts:
    when: always
    expire_in: 1 week
    paths:
      - reports/
    reports:
      junit: reports/integration-junit.xml
      coverage_report:
        coverage_format: cobertura
        path: reports/coverage.xml
```

Job thực hiện các bước theo thứ tự: tạo PostgreSQL service, cài công cụ và dependency, chờ database nhận kết nối, tạo `DATABASE_URL`, áp dụng migration, chạy test và tải báo cáo lên GitLab. Job vẫn thất bại nếu migration hoặc test trả mã lỗi khác 0; `when: always` chỉ điều khiển việc lưu artifact, không biến kiểm thử thất bại thành thành công.

Trong dự án thực tế, nên pin image theo phiên bản hoặc digest đã được kiểm thử, dùng phiên bản PostgreSQL tương thích với production, và quản lý dependency bằng lock file. Ví dụ dùng tag `postgres:16` để minh họa; nhóm có thể thay bằng phiên bản cụ thể đang hỗ trợ. Tránh dùng `latest` cho service database vì phiên bản có thể thay đổi giữa các lần chạy.

## Đọc kết quả và xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| `could not translate host name "db"` | Service chưa được khai báo, alias sai hoặc runner không cung cấp mạng service như dự kiến | Kiểm tra `services`, `alias`, executor và cấu hình network của runner |
| `connection refused` | Database chưa mở cổng hoặc chưa hoàn tất khởi tạo | Kiểm tra log service và readiness loop; tăng thời gian chờ có giới hạn nếu cần |
| `password authentication failed` | User/password của job không khớp biến khởi tạo service hoặc ứng dụng đang đọc nhầm biến | Đối chiếu `POSTGRES_USER`, `POSTGRES_PASSWORD`, `DATABASE_URL`; không in password ra log |
| `database does not exist` | `POSTGRES_DB` không đúng hoặc ứng dụng kết nối sai tên database | Kiểm tra biến cấu hình và URL kết nối |
| Migration thất bại | Migration phụ thuộc extension, quyền hoặc schema chưa được chuẩn bị | Xem log migration, kiểm tra phiên bản PostgreSQL và dependency; sửa migration hoặc bước chuẩn bị |
| Test chạy được riêng lẻ nhưng thất bại khi chạy cả suite | Test dùng chung dữ liệu, phụ thuộc thứ tự hoặc không dọn dữ liệu | Cô lập fixture, dùng transaction, tạo dữ liệu riêng và kiểm tra song song |
| Job thất bại nhưng không có JUnit XML | Test chưa chạy tới bước xuất report, thư mục chưa tồn tại hoặc đường dẫn report sai | Tạo thư mục trước khi test, kiểm tra lệnh pytest và đường dẫn trong `artifacts:reports:junit` |
| GitLab không hiển thị coverage | XML không được tạo, sai định dạng hoặc đường dẫn không khớp | Kiểm tra `pytest-cov`, file `coverage.xml`, `coverage_format` và `path` |

Khi test thất bại, mở job log để xác định lỗi xảy ra ở bước khởi tạo service, readiness, migration hay assertion. Sau đó mở mục Tests hoặc báo cáo artifact để xem test case nào lỗi. Nếu job thất bại trước khi tạo report, artifact có thể không chứa file JUnit hoặc coverage; khi đó cần xử lý lỗi khởi tạo trước.

## Thực hành kiểm chứng thay đổi

Sau khi thêm job, kiểm tra lần lượt các tình huống sau:

1. Chạy pipeline trên một branch thông thường và xác nhận job resolve được hostname `db`.
2. Xác nhận readiness check kết thúc trước khi migration chạy.
3. Tạm thời làm một test thất bại có chủ đích trong branch thử nghiệm; xác nhận job có trạng thái failed và JUnit report vẫn được tải nếu file đã tạo.
4. Mở báo cáo Tests để kiểm tra tên test, trạng thái và thông tin lỗi.
5. Kiểm tra artifact có `integration-junit.xml` và `coverage.xml`; xác nhận GitLab nhận diện định dạng báo cáo.
6. Khôi phục test, chạy pipeline thành công và kiểm tra phần trăm coverage nếu đã cấu hình regex.
7. Xác nhận database service chỉ chứa dữ liệu kiểm thử của job và không dùng chung credential với môi trường triển khai.

Không đánh dấu pipeline thành công chỉ vì report được tải lên. Điều kiện thành công vẫn là migration hoàn tất và toàn bộ integration test bắt buộc vượt qua. Báo cáo giúp quan sát chất lượng; nó không thay thế exit code của test.

## Checklist bàn giao

- [ ] Database service dùng phiên bản tương thích và có alias rõ ràng.
- [ ] Job kết nối qua hostname service, không nhầm sang `localhost`.
- [ ] Biến cấu hình database được truyền nhất quán và không làm lộ credential.
- [ ] Có readiness check với giới hạn thời gian chờ.
- [ ] Migration và fixture chạy trước integration test.
- [ ] Test cô lập dữ liệu và không phụ thuộc thứ tự chạy.
- [ ] JUnit XML được khai báo trong `artifacts:reports:junit`.
- [ ] Cobertura XML được khai báo trong `artifacts:reports:coverage_report` nếu cần coverage theo dòng.
- [ ] Artifact có thời hạn lưu phù hợp và vẫn được thu thập khi test thất bại.
- [ ] Đã kiểm tra cả pipeline thành công và pipeline thất bại có report.

Khi hoàn tất, mỗi lần chạy pipeline đều có một database tạm thời được khởi tạo theo cấu hình đã khai báo, migration và integration test được thực thi trong cùng môi trường, còn kết quả được lưu thành báo cáo để nhóm xem xét trước khi hợp nhất thay đổi hoặc triển khai.
