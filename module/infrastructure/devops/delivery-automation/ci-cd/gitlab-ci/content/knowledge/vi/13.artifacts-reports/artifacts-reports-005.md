# Truyền artifact giữa các job và kiểm soát tải không cần thiết

Trong pipeline GitLab CI/CD, một job build thường tạo ra file mà job kiểm thử, đóng gói hoặc triển khai cần sử dụng. GitLab Job Artifacts cho phép lưu những file đó cùng job và chuyển chúng sang các job tiếp theo. Tuy nhiên, theo mặc định, job ở stage sau tải artifact từ tất cả job ở các stage trước. Với pipeline có nhiều nhánh build hoặc file đầu ra lớn, cách mặc định này có thể làm tăng thời gian tải, dung lượng lưu trữ và nguy cơ các file ghi đè lên nhau.

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, người học thiết kế pipeline bằng `.gitlab-ci.yml` để tự động hóa build, kiểm thử, đóng gói và triển khai. Bài này giải thích cách tạo artifact, truyền đúng đầu ra giữa các job, chọn `dependencies` hoặc `needs:artifacts`, và giảm tải dữ liệu không cần thiết.

## 1. Job Artifact là gì?

Job Artifact là một archive chứa file hoặc thư mục do job tạo ra và được GitLab lưu sau khi job kết thúc. Ví dụ:

- Job build tạo file thực thi, thư mục `dist/` hoặc image archive.
- Job test tạo báo cáo JUnit, log hoặc kết quả coverage.
- Job package tạo gói cài đặt cần được job deploy tải về.
- Job scan tạo báo cáo bảo mật để GitLab hiển thị trong pipeline hoặc merge request.

Artifact phù hợp với đầu ra gắn với một pipeline, commit hoặc lần chạy cụ thể. Các job sau trong cùng pipeline có thể tải artifact từ job trước để tiếp tục xử lý.

Ví dụ đơn giản:

```yaml
build_app:
  stage: build
  script:
    - mkdir -p dist
    - ./scripts/build.sh --output dist/
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

test_app:
  stage: test
  script:
    - ./scripts/test-built-app.sh dist/
```

Job `build_app` khai báo `artifacts:paths` để GitLab lưu thư mục `dist/`. Khi `test_app` chạy ở stage sau, GitLab tải artifact của job build và giải nén vào working directory của job test.

Artifact không phải là bản sao toàn bộ workspace. Chỉ những đường dẫn được khai báo trong `artifacts:paths` mới được đưa vào archive, cùng các loại report được khai báo riêng bằng `artifacts:reports`.

## 2. Khai báo artifact đúng cách

### Chọn đường dẫn cần lưu

`artifacts:paths` nhận danh sách file hoặc thư mục tương đối với thư mục gốc của repository. Có thể dùng wildcard để chọn nhiều file.

```yaml
package_app:
  stage: package
  script:
    - ./scripts/package.sh
  artifacts:
    paths:
      - dist/
      - reports/package-summary.json
      - "*.tar.gz"
```

Một số lưu ý:

- Đường dẫn phải nằm trong workspace của project; không dùng đường dẫn tuyệt đối trên máy Runner hoặc trỏ ra ngoài repository.
- Chỉ đưa vào archive những file mà job sau hoặc người dùng thực sự cần.
- Có thể dùng glob để chọn nhiều file, nhưng nên giới hạn phạm vi để tránh đóng gói log tạm, file cache hoặc dữ liệu lớn không cần thiết.
- Nếu không khai báo `artifacts:name`, archive tải xuống mặc định có tên `artifacts.zip`.

### Đặt tên artifact

Có thể đặt tên archive bằng `artifacts:name`. Các CI/CD variables được hỗ trợ trong tên và đường dẫn artifact.

```yaml
build:
  stage: build
  script:
    - ./scripts/build.sh
  artifacts:
    name: "build-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
```

Dùng `CI_COMMIT_REF_SLUG` khi tên branch có dấu gạch chéo, chẳng hạn `feature/payment`. Biến này chuyển tên ref sang dạng phù hợp hơn cho tên file. Kết hợp với SHA commit giúp phân biệt artifact của các lần build.

### Loại bỏ file không cần thiết

Dùng `artifacts:exclude` để loại file khỏi archive:

```yaml
build:
  script:
    - ./scripts/build.sh
  artifacts:
    paths:
      - dist/
    exclude:
      - dist/**/*.map
      - dist/tmp/**/*
```

`exclude` không tìm kiếm đệ quy chỉ từ tên thư mục. Nếu muốn loại nội dung trong một thư mục con, hãy khai báo glob cho các file bên trong như `dist/tmp/**/*`. Tránh dùng `artifacts:untracked: true` nếu workspace có nhiều file tạm hoặc dữ liệu chưa được kiểm soát; tùy chọn này thêm các file Git chưa track vào archive.

### Thời gian lưu giữ

`artifacts:expire_in` đặt thời gian GitLab giữ artifact trước khi xóa:

```yaml
artifacts:
  paths:
    - dist/
  expire_in: 1 week
```

Nếu không khai báo `expire_in`, GitLab dùng thiết lập thời hạn mặc định ở cấp instance. Giá trị mặc định có thể khác giữa GitLab.com và GitLab Self-Managed.

GitLab mặc định giữ artifact của pipeline mới nhất trên mỗi ref và pipeline thành công gần nhất nếu đó là pipeline khác, bất kể `expire_in`. Vì vậy, đặt thời hạn ngắn không đồng nghĩa mọi artifact sẽ bị xóa ngay sau thời hạn đó. Với project có nhiều job hoặc archive lớn, hãy kiểm tra thiết lập giữ artifact mới nhất và dung lượng lưu trữ thực tế.

### Chọn điều kiện upload

Artifact thông thường chỉ được upload khi job thành công (`on_success`). Có thể đổi hành vi bằng `artifacts:when`:

```yaml
diagnostic_log:
  stage: test
  script:
    - ./scripts/test.sh > test.log 2>&1
  artifacts:
    when: on_failure
    paths:
      - test.log
    expire_in: 3 days
```

- `on_success`: chỉ upload khi job thành công; đây là giá trị mặc định.
- `on_failure`: chỉ upload khi job thất bại, phù hợp với log chẩn đoán.
- `always`: upload artifact thông thường bất kể trạng thái job, hữu ích khi cần kiểm tra đầu ra của một lần chạy lỗi.

Các file khai báo bằng `artifacts:reports` được upload bất kể job thành công hay thất bại. Nếu đồng thời muốn tải file report như một file thông thường, thêm nó vào `artifacts:paths` và chọn `when: always` nếu cần giữ file khi job thất bại.

## 3. Hành vi tải artifact mặc định giữa các stage

Nếu một job không khai báo `dependencies` hoặc `needs`, GitLab mặc định tải tất cả artifact từ các job ở mọi stage trước đó. Artifact được giải nén vào working directory của job nhận.

Ví dụ:

```yaml
stages:
  - build
  - test
  - deploy

build_api:
  stage: build
  script:
    - ./scripts/build-api.sh
  artifacts:
    paths:
      - dist/api/

build_web:
  stage: build
  script:
    - ./scripts/build-web.sh
  artifacts:
    paths:
      - dist/web/

test_api:
  stage: test
  script:
    - ./scripts/test-api.sh dist/api/

deploy:
  stage: deploy
  script:
    - ./scripts/deploy.sh
```

Theo mặc định:

- `test_api` tải artifact của cả `build_api` và `build_web`, dù chỉ cần `dist/api/`.
- `deploy` tải artifact từ cả hai job build và các job có artifact ở những stage trước.
- Nếu nhiều archive chứa file cùng đường dẫn tương đối, khi giải nén có thể xảy ra ghi đè và kết quả phụ thuộc thứ tự tải.

Cách mặc định tiện cho pipeline nhỏ, nhưng gây tải thừa khi nhiều job tạo artifact độc lập. Job test API không cần toàn bộ bundle frontend; job lint chỉ kiểm tra mã nguồn có thể không cần artifact build nào.

Để giảm tải, hãy khai báo rõ job cung cấp artifact mà job hiện tại thực sự cần.

## 4. Dùng dependencies để chọn artifact từ stage trước

`dependencies` chỉ định các job ở stage trước mà job hiện tại sẽ tải artifact. Nó thay đổi phạm vi tải artifact, nhưng không thay đổi thứ tự stage: job vẫn chờ các stage trước hoàn thành theo cơ chế pipeline dạng stage.

Ví dụ:

```yaml
stages:
  - build
  - test
  - deploy

build_api:
  stage: build
  script:
    - ./scripts/build-api.sh
  artifacts:
    paths:
      - dist/api/

build_web:
  stage: build
  script:
    - ./scripts/build-web.sh
  artifacts:
    paths:
      - dist/web/

test_api:
  stage: test
  dependencies:
    - build_api
  script:
    - ./scripts/test-api.sh dist/api/

test_web:
  stage: test
  dependencies:
    - build_web
  script:
    - ./scripts/test-web.sh dist/web/

lint:
  stage: test
  dependencies: []
  script:
    - ./scripts/lint.sh

deploy:
  stage: deploy
  dependencies:
    - build_api
    - build_web
  script:
    - ./scripts/deploy.sh dist/
```

Kết quả:

| Job nhận | Artifact được tải |
| --- | --- |
| `test_api` | Chỉ từ `build_api` |
| `test_web` | Chỉ từ `build_web` |
| `lint` | Không tải artifact nào |
| `deploy` | Từ `build_api` và `build_web` |

Nếu `dependencies` không được khai báo, job tải artifact từ tất cả job ở stage trước. Nếu khai báo danh sách rỗng `dependencies: []`, job không tải artifact từ job upstream nào.

Những điểm cần nhớ:

- Các job được liệt kê trong `dependencies` phải thuộc stage trước job hiện tại.
- `dependencies` chỉ chọn artifact; nó không tạo quan hệ DAG để job bắt đầu sớm hơn.
- Nếu job upstream không tạo artifact hoặc là manual job chưa được chạy, job phụ thuộc vẫn có thể chạy mà không báo lỗi chỉ vì thiếu artifact.
- Nếu artifact đã hết hạn hoặc bị xóa, job cần artifact có thể thất bại khi tải.
- Để lấy artifact từ job trong cùng stage, dùng `needs:artifacts`, không dùng `dependencies`.

## 5. Dùng needs:artifacts để chọn artifact và rút ngắn thời gian chờ

`needs` khai báo các job mà job hiện tại phụ thuộc. GitLab có thể khởi chạy job ngay khi các dependency được liệt kê hoàn tất, ngay cả khi những job khác ở stage trước vẫn đang chạy. Cách tổ chức này tạo pipeline dạng DAG (directed acyclic graph).

Khi một job dùng `needs`, nó không còn tự động tải tất cả artifact từ các stage trước. Job chỉ tải artifact từ những job được liệt kê trong `needs`. Với từng dependency, dùng `artifacts: true` hoặc `artifacts: false` để điều khiển việc tải.

```yaml
stages:
  - build
  - test

build_api:
  stage: build
  script:
    - ./scripts/build-api.sh
  artifacts:
    paths:
      - dist/api/

build_web:
  stage: build
  script:
    - ./scripts/build-web.sh
  artifacts:
    paths:
      - dist/web/

test_api:
  stage: test
  needs:
    - job: build_api
      artifacts: true
  script:
    - ./scripts/test-api.sh dist/api/

integration_check:
  stage: test
  needs:
    - job: build_api
      artifacts: true
    - job: build_web
      artifacts: false
  script:
    - ./scripts/check-api-contract.sh dist/api/
```

Trong ví dụ:

- `test_api` chờ `build_api` và tải artifact của job đó.
- `integration_check` chờ cả `build_api` và `build_web`, nhưng chỉ tải artifact của `build_api`.
- `artifacts: false` không bỏ quan hệ phụ thuộc về thứ tự thực thi; nó chỉ ngăn tải archive từ job đó.

Nếu bỏ thuộc tính `artifacts`, giá trị mặc định là `true`. Vì vậy, khi chỉ cần đợi job hoàn tất mà không cần file đầu ra, ghi rõ `artifacts: false` để tránh tải dữ liệu không cần thiết.

Có thể dùng `needs` để lấy artifact từ job cùng stage, điều mà `dependencies` không hỗ trợ. Tuy nhiên, không kết hợp `needs` và `dependencies` trong cùng một job. Chọn một cơ chế theo cách pipeline cần điều phối.

### Khi job phụ thuộc có thể không tồn tại

Nếu job được liệt kê trong `needs` có thể bị loại khỏi pipeline bởi `rules`, pipeline có thể không tạo được vì dependency không tồn tại. Dùng `optional: true` khi job thực sự là tùy chọn:

```yaml
test_optional_component:
  stage: test
  needs:
    - job: build_optional_component
      optional: true
      artifacts: true
  script:
    - ./scripts/test-if-present.sh
```

Chỉ dùng `optional: true` khi script xử lý được trường hợp không có artifact. Nếu artifact là đầu vào bắt buộc, hãy bảo đảm job tạo artifact luôn có mặt và chạy thành công.

## 6. Chọn giữa dependencies và needs:artifacts

Hai keyword này đều kiểm soát artifact được tải, nhưng có hành vi điều phối khác nhau.

| Tiêu chí | `dependencies` | `needs:artifacts` |
| --- | --- | --- |
| Chọn job cung cấp artifact | Có | Có |
| Tắt toàn bộ tải artifact | `dependencies: []` | Dùng danh sách `needs` với `artifacts: false` cho từng job; hoặc không khai báo dependency nếu phù hợp |
| Lấy artifact từ job cùng stage | Không | Có |
| Thay đổi thứ tự chờ giữa các stage | Không | Có; job có thể chạy ngay khi dependency hoàn tất |
| Có thể chờ job mà không tải artifact | Không có cơ chế độc lập tương đương | Có, dùng `artifacts: false` |
| Dùng chung với keyword còn lại | Không kết hợp với `needs` trong cùng job | Không kết hợp với `dependencies` trong cùng job |

Chọn `dependencies` khi pipeline vẫn chạy theo stage và mục tiêu chính là giảm số archive được tải. Chọn `needs:artifacts` khi muốn khai báo chính xác dependency, tải artifact có chọn lọc và cho phép job chạy sớm theo DAG.

Ví dụ, job lint chỉ cần source code đã checkout, không cần đầu ra build. Nếu job chạy theo stage thông thường, `dependencies: []` là cách ngắn gọn. Nếu job còn phải đợi một job kiểm tra khác nhưng không cần artifact từ job đó, `needs` với `artifacts: false` thể hiện rõ quan hệ này.

## 7. Tránh tải trùng và xung đột file

Artifact được giải nén vào working directory của job nhận. Nếu nhiều job cung cấp file có cùng đường dẫn tương đối, các file có thể ghi đè lên nhau.

Ví dụ, hai job build cùng tạo `dist/app.tar.gz`. Nếu job deploy tải artifact từ cả hai, archive tải sau có thể ghi đè file của archive tải trước. Kết quả có thể không đúng nền tảng hoặc phiên bản mong muốn.

Có thể tránh bằng cách:

- Mỗi job tạo đầu ra trong thư mục riêng, chẳng hạn `dist/linux/` và `dist/windows/`.
- Chỉ liệt kê artifact cần thiết trong `dependencies` hoặc `needs`.
- Đặt tên archive có phân biệt job, nền tảng hoặc commit.
- Khi hợp nhất đầu ra, dùng một job package rõ ràng để nhận và tổ chức file.

Ví dụ:

```yaml
build_linux:
  stage: build
  script:
    - mkdir -p dist/linux
    - ./scripts/build.sh linux dist/linux/
  artifacts:
    name: "linux-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/linux/

build_windows:
  stage: build
  script:
    - mkdir -p dist/windows
    - ./scripts/build.sh windows dist/windows/
  artifacts:
    name: "windows-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/windows/

package_all:
  stage: package
  dependencies:
    - build_linux
    - build_windows
  script:
    - mkdir -p release
    - cp -R dist/linux release/linux
    - cp -R dist/windows release/windows
    - tar -czf release.tar.gz release/
  artifacts:
    paths:
      - release.tar.gz
```

Hai job build lưu kết quả vào thư mục khác nhau. Job package chỉ tải hai artifact được chỉ định, sau đó tạo một gói hợp nhất để job deploy sử dụng.

## 8. Artifact và cache có vai trò khác nhau

Artifact và cache đều có thể truyền file giữa các lần thực thi, nhưng mục tiêu khác nhau.

| Tiêu chí | Artifact | Cache |
| --- | --- | --- |
| Mục đích | Lưu đầu ra của job để job khác hoặc người dùng tải | Tái sử dụng dependency để giảm thời gian cài đặt |
| Ví dụ | Binary, thư mục `dist/`, báo cáo test | `node_modules`, package download, thư mục dependency |
| Phạm vi | Được GitLab lưu gắn với job/pipeline | Được Runner lưu và có thể dùng lại giữa pipeline |
| Độ tin cậy | Đầu ra xác định của job và commit cụ thể | Dữ liệu tối ưu hiệu năng; có thể bị mất hoặc cần tạo lại |
| Điều khiển tải | `dependencies`, `needs:artifacts` | `cache:key`, `cache:policy` và cấu hình cache |

Không dùng cache thay cho artifact khi job sau cần đúng binary được build ở job trước. Cache có thể được chia sẻ hoặc ghi lại theo key và không phải cơ chế bàn giao đầu ra chính xác. Ngược lại, không dùng artifact để lưu package dependency chỉ nhằm tăng tốc nhiều pipeline; cache phù hợp hơn cho trường hợp đó.

## 9. Truyền báo cáo test và kết quả kiểm tra

Ngoài file build, job có thể tạo report để GitLab hiển thị kết quả trong pipeline, merge request hoặc security dashboard. Dùng `artifacts:reports` để khai báo loại report.

Ví dụ JUnit:

```yaml
unit_tests:
  stage: test
  script:
    - ./scripts/test.sh --junit reports/junit.xml
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml
    expire_in: 1 week
```

`artifacts:reports` được tải lên bất kể job thành công hay thất bại. `artifacts:paths` bổ sung khả năng duyệt hoặc tải file report trong archive. Nếu muốn giữ bản file để kiểm tra khi test thất bại, `when: always` áp dụng cho phần artifact paths thông thường.

Có thể kết hợp nhiều loại report nếu công cụ tạo ra đúng định dạng mà GitLab hỗ trợ, chẳng hạn JUnit, coverage, code quality hoặc security reports. Đọc đúng schema và định dạng của từng loại trong tài liệu GitLab; chỉ khai báo đuôi file không làm cho nội dung trở thành report hợp lệ.

Nếu một job cần tải artifact report của job khác để xử lý tiếp, hãy xác định rõ artifact archive và đường dẫn cần truyền. Đừng giả định mọi report đều được tự động giải nén hoặc hiển thị như file thông thường nếu chưa khai báo `paths`.

## 10. Giới hạn quyền truy cập artifact

Artifact có thể chứa binary nội bộ, log, file cấu hình hoặc kết quả kiểm thử. Không nên mặc định mọi người có thể tải mọi artifact.

Dùng `artifacts:access` để giới hạn quyền tải qua GitLab UI hoặc API:

```yaml
package_internal:
  stage: package
  script:
    - ./scripts/package.sh
  artifacts:
    access: maintainer
    paths:
      - dist/
    expire_in: 1 week
```

Các giá trị thường dùng:

| Giá trị | Ai có thể tải qua UI/API |
| --- | --- |
| `all` | Theo visibility và quyền truy cập của project; có thể bao gồm người dùng ẩn danh trong public pipeline |
| `developer` | Developer, Maintainer và Owner |
| `maintainer` | Maintainer và Owner |
| `none` | Không ai tải qua UI/API |

`artifacts:access` áp dụng cho cả report artifacts. Nó không ngăn artifact được chuyển tiếp sang downstream pipeline. Ngoài ra, thiết lập này không tự chặn job token truy cập artifact qua Runner API; nếu cần giới hạn truy cập của job token, hãy cấu hình visibility của tính năng CI/CD phù hợp.

Không đưa password, token, private key hoặc file chứa secrets vào artifact. Nếu file đầu ra có thông tin nhạy cảm, hãy giảm nội dung, giới hạn quyền truy cập và đặt thời hạn lưu ngắn.

## 11. Kiểm soát thời gian lưu và dung lượng tải

Artifact lớn làm tăng thời gian upload/download, dung lượng lưu trữ và thời gian chờ Runner. Một số biện pháp thực tế:

- Chỉ lưu thư mục đầu ra thực sự cần thiết, không lưu toàn bộ workspace.
- Dùng `artifacts:exclude` để bỏ file debug, source map hoặc file trung gian không cần bàn giao.
- Chọn `expire_in` phù hợp với thời gian pipeline cần artifact.
- Dùng `dependencies: []` cho job không cần artifact.
- Dùng `dependencies` hoặc `needs:artifacts` để giới hạn nguồn tải.
- Tách artifact theo nền tảng hoặc thành phần nếu archive vượt giới hạn kích thước.
- Dùng package registry hoặc container registry cho gói phát hành có version và cần tồn tại lâu sau pipeline.

GitLab áp dụng giới hạn kích thước artifact theo cấu hình instance, group hoặc project. Trên GitLab.com, giới hạn archive mặc định hiện hành có thể khác với Self-Managed; với Self-Managed, quản trị viên có thể điều chỉnh. Hãy kiểm tra giới hạn thực tế của instance thay vì giả định mọi archive đều có thể upload.

Đừng dùng job artifact làm kho phát hành dài hạn. Artifact gắn với pipeline và có thể hết hạn; URL lấy artifact mới nhất theo branch có thể trỏ tới file khác sau pipeline tiếp theo. Với binary phát hành có version, dùng package registry hoặc container registry.

## 12. Ví dụ hoàn chỉnh: build nhiều thành phần và chỉ tải đầu ra cần thiết

Giả sử ứng dụng có API và frontend. Pipeline cần:

- Build hai thành phần độc lập.
- Test API chỉ nhận artifact API.
- Test frontend chỉ nhận artifact frontend.
- Lint không tải artifact.
- Package nhận cả hai đầu ra.
- Deploy chỉ nhận gói đã đóng gói.

```yaml
stages:
  - build
  - test
  - package
  - deploy

build_api:
  stage: build
  script:
    - mkdir -p dist/api
    - ./scripts/build-api.sh dist/api/
  artifacts:
    name: "api-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/api/
    expire_in: 1 week

build_web:
  stage: build
  script:
    - mkdir -p dist/web
    - ./scripts/build-web.sh dist/web/
  artifacts:
    name: "web-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/web/
    expire_in: 1 week

test_api:
  stage: test
  dependencies:
    - build_api
  script:
    - ./scripts/test-api.sh dist/api/

test_web:
  stage: test
  dependencies:
    - build_web
  script:
    - ./scripts/test-web.sh dist/web/

lint:
  stage: test
  dependencies: []
  script:
    - ./scripts/lint.sh

package_release:
  stage: package
  dependencies:
    - build_api
    - build_web
  script:
    - mkdir -p release
    - cp -R dist/api release/api
    - cp -R dist/web release/web
    - tar -czf release.tar.gz release/
  artifacts:
    name: "release-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    paths:
      - release.tar.gz
    expire_in: 30 days
    access: developer

deploy:
  stage: deploy
  dependencies:
    - package_release
  script:
    - ./scripts/deploy.sh release.tar.gz
```

Luồng artifact:

```mermaid
flowchart TD
  A["build_api"] -->|"dist/api/"| B["test_api"]
  A -->|"dist/api/"| P["package_release"]
  C["build_web"] -->|"dist/web/"| D["test_web"]
  C -->|"dist/web/"| P
  P -->|"release.tar.gz"| E["deploy"]
  L["lint"] -->|"Không tải artifact"| T["Hoàn tất kiểm tra"]
```

Các job test chỉ tải artifact của thành phần tương ứng. Job lint không tải artifact. Job package nhận cả hai đầu ra để tạo một archive phát hành; job deploy chỉ nhận archive đó thay vì tải lại mọi file build và test từ các stage trước.

Nếu muốn test API bắt đầu ngay khi build API hoàn tất, không phải đợi build frontend, có thể chuyển job đó sang `needs`:

```yaml
test_api:
  stage: test
  needs:
    - job: build_api
      artifacts: true
  script:
    - ./scripts/test-api.sh dist/api/
```

Khi dùng cách này, `test_api` chạy theo dependency DAG. Không thêm `dependencies` vào cùng job.

## 13. Chẩn đoán lỗi truyền artifact

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Job báo `No files to upload` | Đường dẫn sai hoặc script chưa tạo file | Kiểm tra log build, thư mục làm việc và nội dung file trước khi job kết thúc. |
| Job sau không thấy file từ job trước | Job tạo artifact chưa khai báo `paths`, job nhận không tải đúng dependency hoặc artifact đã hết hạn | Kiểm tra `artifacts:paths`, `dependencies`, `needs:artifacts` và `expire_in`. |
| Job tải nhiều archive không cần thiết | Không khai báo `dependencies` hoặc `needs` | Chọn danh sách nguồn cần thiết hoặc dùng `dependencies: []`. |
| Job thất bại khi tải artifact cần thiết | Artifact đã bị xóa/hết hạn, dependency không tồn tại hoặc quyền truy cập không đủ | Kiểm tra job nguồn, thời hạn, rules của pipeline và quyền truy cập. |
| File bị ghi đè sau khi tải nhiều artifact | Nhiều archive chứa cùng đường dẫn tương đối | Tách thư mục đầu ra theo job hoặc chỉ tải một nguồn phù hợp. |
| Job có `needs` không lấy artifact từ stage trước | Job chỉ tải từ các dependency trong `needs` | Thêm job cung cấp artifact vào `needs` và đặt `artifacts: true`. |
| Job không cần artifact vẫn tải file lớn | Dùng mặc định hoặc khai báo `needs` với `artifacts: true` | Dùng `dependencies: []` hoặc `artifacts: false` cho dependency tương ứng. |
| Artifact không hết hạn như dự kiến | Thiết lập giữ artifact của pipeline mới nhất đang bật | Kiểm tra Keep artifacts from most recent successful jobs ở project/instance. |
| Report có trong giao diện nhưng không tải được file gốc | Chỉ khai báo `artifacts:reports`, chưa khai báo `artifacts:paths` | Thêm đường dẫn file report vào `paths` nếu cần duyệt hoặc tải archive. |

Khi điều tra, bắt đầu từ job tạo artifact: xác nhận file có tồn tại, đường dẫn có đúng tương đối với project root và log có báo upload thành công. Sau đó kiểm tra job nhận: xác nhận dependency và ref/stage phù hợp, artifact chưa hết hạn và quyền truy cập không bị giới hạn.

## 14. Checklist trước khi truyền artifact

- [ ] Job tạo artifact đã khai báo đúng `artifacts:paths`.
- [ ] Chỉ lưu file và thư mục cần thiết cho job sau hoặc người dùng.
- [ ] Đường dẫn artifact tương đối với thư mục gốc repository.
- [ ] Đặt tên archive phù hợp khi có nhiều nền tảng hoặc nhiều biến thể build.
- [ ] Chọn `expire_in` theo thời gian cần sử dụng và kiểm tra chính sách giữ artifact mới nhất.
- [ ] Dùng `dependencies` để chọn job ở stage trước.
- [ ] Dùng `dependencies: []` cho job không cần tải artifact.
- [ ] Dùng `needs:artifacts` nếu cần dependency DAG hoặc lấy artifact từ job cùng stage.
- [ ] Đặt `artifacts: false` cho dependency chỉ cần chờ hoàn tất mà không cần file.
- [ ] Không kết hợp `needs` và `dependencies` trong cùng job.
- [ ] Tránh nhiều artifact giải nén vào cùng đường dẫn và ghi đè file.
- [ ] Dùng `artifacts:reports` cho report có định dạng được GitLab hỗ trợ và thêm `paths` nếu cần tải file gốc.
- [ ] Giới hạn quyền tải và thời gian lưu đối với artifact nhạy cảm.
- [ ] Dùng cache cho dependency có thể tạo lại; dùng artifact cho đầu ra cần bàn giao chính xác.
- [ ] Dùng package registry hoặc container registry cho bản phát hành có version và vòng đời dài.

## 15. Tài liệu tham khảo

- [Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/) — tạo artifact, đường dẫn, đặt tên, thời hạn, truy cập, tải và giữ artifact mới nhất.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — cú pháp `artifacts`, `dependencies`, `needs:artifacts` và các keyword liên quan.
- [Make jobs start earlier with needs](https://docs.gitlab.com/ci/yaml/needs/) — dependency DAG và cách job bắt đầu ngay khi các dependency hoàn tất.
- [CI/CD artifacts reports types](https://docs.gitlab.com/ci/yaml/artifacts_reports/) — JUnit, coverage, code quality, security và các loại report được hỗ trợ.
- [Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/) — khác biệt giữa cache và artifact, cách dùng cache cho dependency.
- [Troubleshooting job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts_troubleshooting/) — lỗi upload, tải, hết hạn và thiếu artifact.

