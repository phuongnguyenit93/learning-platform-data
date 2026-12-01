# Artifact là đầu ra cần bàn giao hoặc lưu lại từ job

Một job trong GitLab CI/CD có thể tạo ra nhiều loại kết quả: thư mục build, gói cài đặt, image metadata, báo cáo kiểm thử hoặc file phân tích chất lượng. Khi job kết thúc, workspace của runner có thể bị dọn dẹp và job tiếp theo có thể chạy trên một runner khác. Nếu cần lưu kết quả hoặc bàn giao cho job sau, hãy khai báo **artifact**.

Bài học thuộc chương **Artifact và báo cáo** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào cách lưu đầu ra của job và chuyển chúng tới nơi cần sử dụng.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích artifact là gì và vì sao cần lưu đầu ra của job.
- Khai báo `artifacts:paths`, `name`, `expire_in` và `when`.
- Chọn job nào được nhận artifact bằng `needs` hoặc `dependencies`.
- Phân biệt artifact với cache và file tạm trong workspace.
- Lưu báo cáo kiểm thử dưới dạng artifact và báo cáo có cấu trúc.
- Giới hạn quyền truy cập, thời gian lưu và nội dung artifact.

## 1. Artifact là gì?

Artifact là file hoặc thư mục được GitLab Runner thu thập từ workspace của job và tải lên GitLab để lưu giữ sau khi job kết thúc. Artifact có thể được tải xuống từ giao diện job/pipeline (nếu người dùng có quyền), hoặc được job khác tải về để tiếp tục xử lý.

Ví dụ về artifact thường gặp:

- Thư mục `dist/` chứa ứng dụng đã build.
- File `.jar`, `.war`, `.zip` hoặc gói cài đặt.
- Gói phát hành được tạo từ mã nguồn đã kiểm thử.
- Báo cáo JUnit, coverage, bảo mật hoặc chất lượng mã.
- File metadata như phiên bản, commit SHA hoặc manifest phát hành.

Artifact tạo ra một điểm bàn giao rõ ràng giữa các job. Job build chịu trách nhiệm tạo đầu ra; job test, package hoặc deploy có thể nhận đúng file cần dùng mà không phải build lại từ đầu.

## 2. Khai báo artifact bằng `artifacts:paths`

Khóa `artifacts:paths` liệt kê những file hoặc thư mục mà GitLab cần thu thập sau khi job chạy. Đường dẫn được tính tương đối từ thư mục gốc của project (`$CI_PROJECT_DIR`). Hãy tạo file trước khi job kết thúc và chỉ liệt kê những đầu ra thực sự cần lưu.

Ví dụ một job Node.js build ứng dụng vào `dist/`:

```yaml
build_app:
  stage: build
  image: node:22-alpine
  script:
    - npm ci
    - npm run build
    - test -d dist
  artifacts:
    paths:
      - dist/
```

Sau khi `build_app` hoàn tất thành công, GitLab thu thập thư mục `dist/` và lưu thành artifact của job. Người có quyền có thể tải artifact để kiểm tra hoặc job ở stage sau có thể tải nó về.

Có thể chỉ định một file:

```yaml
artifacts:
  paths:
    - dist/app.tar.gz
    - reports/build-summary.json
```

Hoặc chỉ định cả thư mục:

```yaml
artifacts:
  paths:
    - dist/
    - reports/
```

Đường dẫn cần tồn tại trong workspace của job. Nếu script ghi đầu ra ở vị trí khác, hãy đưa file vào thư mục project hoặc cấu hình đường dẫn tương ứng trước khi upload. Không giả định GitLab có thể thu thập tùy ý file bên ngoài project directory.

### Dùng glob và loại trừ file

`paths` hỗ trợ pattern để chọn nhiều file. Có thể dùng `exclude` để loại file không muốn đưa vào archive:

```yaml
package_app:
  script:
    - npm run build
  artifacts:
    paths:
      - dist/
    exclude:
      - dist/**/*.map
      - dist/debug/**
```

Trong ví dụ, source map và file debug bị loại khỏi artifact. Pattern loại trừ cần chỉ rõ các đường dẫn con cần bỏ; nếu muốn loại toàn bộ nội dung trong một thư mục con, dùng pattern phù hợp như `dist/debug/**/*`. Hãy kiểm tra archive thực tế để xác nhận không có file ngoài dự kiến.

### Lưu file chưa được Git track

Có thể dùng `artifacts:untracked: true` để đưa các file chưa được Git track vào artifact. Tùy chọn này có thể hữu ích khi công cụ build sinh ra file mới mà bạn không muốn liệt kê từng đường dẫn. Tuy nhiên, file chưa track có thể bao gồm file tạm hoặc file nhạy cảm; cần kiểm tra nội dung và kết hợp `exclude` nếu sử dụng. Không bật tùy chọn này một cách mặc định cho workspace có thể chứa secrets.

## 3. Đặt tên artifact và thời gian lưu

### Tên archive với `artifacts:name`

Có thể đặt tên archive để dễ nhận biết theo job, branch hoặc commit:

```yaml
build_app:
  script:
    - npm run build
  artifacts:
    name: "app-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
```

`CI_COMMIT_REF_SLUG` tạo tên ref phù hợp hơn cho tên file so với tên branch có thể chứa dấu `/`. Tên artifact giúp phân biệt đầu ra của các pipeline, nhưng không thay đổi quyền truy cập hoặc nội dung được lưu.

### Thời hạn với `expire_in`

Artifact chiếm dung lượng lưu trữ. Dùng `expire_in` để đặt thời gian lưu phù hợp:

```yaml
artifacts:
  paths:
    - dist/
  expire_in: 1 week
```

Một số giá trị thường dùng là `30 minutes`, `2 days`, `1 week` hoặc `1 month`. Nếu không khai báo `expire_in`, GitLab sử dụng thời hạn mặc định do instance cấu hình. Artifact hết hạn có thể được xóa bởi cơ chế dọn dẹp của GitLab; không nên dựa vào artifact ngắn hạn làm kho lưu trữ lâu dài cho bản phát hành.

GitLab có thiết lập giữ artifact của pipeline thành công mới nhất trên mỗi ref trong nhiều cấu hình mặc định. Hành vi này có thể được thay đổi ở project hoặc instance và có thể khiến artifact còn tồn tại lâu hơn `expire_in`. Hãy kiểm tra chính sách giữ artifact của GitLab nơi project đang chạy, đặc biệt nếu cần kiểm soát chi phí hoặc vòng đời dữ liệu.

Chọn thời hạn theo mục đích:

| Loại artifact | Thời hạn gợi ý để cân nhắc | Lý do |
| --- | --- | --- |
| Đầu ra test trung gian | Ngắn, ví dụ vài ngày | Chủ yếu phục vụ debug và pipeline gần nhất |
| Gói build cho merge request | Theo thời gian review | Không cần lưu lâu sau khi merge hoặc đóng MR |
| Gói release chính thức | Theo chính sách phát hành và lưu trữ | Có thể cần truy xuất để rollback hoặc kiểm toán |
| Báo cáo coverage/test | Theo chu kỳ phân tích | Giữ đủ lâu để so sánh và điều tra lỗi |

Nếu cần lưu trữ lâu dài, hãy chuyển bản phát hành tới package/container registry hoặc hệ thống lưu trữ được thiết kế cho mục đích đó. Artifact của job thường phù hợp với luồng bàn giao trong pipeline và lưu giữ ngắn/trung hạn.

## 4. Chọn khi nào upload artifact

Theo mặc định, artifact thông thường được upload khi job thành công (`when: on_success`). Có thể thay đổi bằng `artifacts:when`:

| Giá trị | Hành vi |
| --- | --- |
| `on_success` | Upload artifact khi job thành công; đây là mặc định |
| `on_failure` | Upload artifact khi job thất bại |
| `always` | Cố gắng upload artifact bất kể job thành công hay thất bại |

Ví dụ lưu log và báo cáo khi test thất bại:

```yaml
unit_tests:
  stage: test
  script:
    - mkdir -p reports
    - ./scripts/run-tests.sh --junit reports/junit.xml
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 1 week
```

`when: always` hữu ích khi cần điều tra lỗi, nhưng vẫn cần bảo đảm runner hoàn tất được bước upload. Job bị hủy hoặc timeout trước bước cuối có thể không tạo được artifact. Không dùng `always` như cách lưu mọi file trong workspace; hãy liệt kê đường dẫn cần thiết và loại trừ dữ liệu nhạy cảm.

## 5. Artifact được chuyển tới job khác như thế nào?

Các job ở stage sau mặc định có thể tải artifact từ các job ở stage trước. Ví dụ:

```yaml
stages:
  - build
  - test

build_app:
  stage: build
  script:
    - mkdir -p dist
    - echo "compiled application" > dist/app.txt
  artifacts:
    paths:
      - dist/

test_app:
  stage: test
  script:
    - test -f dist/app.txt
    - cat dist/app.txt
```

`test_app` có thể đọc `dist/app.txt` vì job ở stage sau tải artifact từ stage `build`. Đây là cơ chế bàn giao file, không phải chia sẻ trực tiếp filesystem giữa hai runner. Job nhận artifact có thể chạy trên máy khác và GitLab tải file đã lưu về workspace của job đó.

### Giới hạn artifact tải về bằng `dependencies`

Nếu stage trước có nhiều job, job sau mặc định tải artifact từ tất cả job ở các stage trước. Dùng `dependencies` để chỉ tải artifact từ những job được chỉ định:

```yaml
stages:
  - build
  - test

build_frontend:
  stage: build
  script:
    - ./scripts/build-frontend.sh
  artifacts:
    paths:
      - frontend/dist/

build_backend:
  stage: build
  script:
    - ./scripts/build-backend.sh
  artifacts:
    paths:
      - backend/target/

test_frontend:
  stage: test
  dependencies:
    - build_frontend
  script:
    - ./scripts/test-frontend-output.sh frontend/dist/
```

`test_frontend` chỉ tải artifact từ `build_frontend`, không tải đầu ra backend. Nếu không muốn tải artifact từ bất kỳ job trước nào, có thể khai báo `dependencies: []`. `dependencies` điều khiển artifact được tải; nó không bỏ qua rào cản thứ tự stage.

### Dùng `needs` để nhận artifact theo đồ thị DAG

Khi job dùng `needs`, GitLab tải artifact từ các job được liệt kê trong `needs` theo mặc định. Có thể bật/tắt tải artifact riêng cho từng dependency:

```yaml
package_release:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: unit_tests
      artifacts: false
  script:
    - tar -czf release.tar.gz dist/
  artifacts:
    paths:
      - release.tar.gz
```

Job `package_release` nhận file từ `build_app`, đồng thời chờ `unit_tests` hoàn tất nhưng không tải artifact từ job kiểm thử. Nhờ `needs`, job có thể bắt đầu ngay khi các prerequisite được liệt kê hoàn tất, không cần chờ toàn bộ job ở stage trước.

Khi dùng `needs`, hãy khai báo rõ tất cả job mà job hiện tại phải chờ và những artifact cần nhận. Không kết hợp `needs` và `dependencies` trong cùng một job; dùng `needs:artifacts` để kiểm soát artifact khi thiết kế DAG.

## 6. Phân biệt artifact với cache

Artifact và cache đều lưu file, nhưng phục vụ mục tiêu khác nhau:

| Tiêu chí | Artifact | Cache |
| --- | --- | --- |
| Mục đích | Bàn giao hoặc lưu đầu ra của job | Tái sử dụng dữ liệu để giảm thời gian chạy |
| Ví dụ | `dist/`, gói `.jar`, báo cáo test | Thư mục npm cache, dependency tải về |
| Quan hệ giữa job | Có thể tải artifact từ job được chỉ định | Job dùng cùng cache key có thể chia sẻ dữ liệu cache theo cấu hình |
| Vòng đời | Có `expire_in` và chính sách giữ artifact | Được tái sử dụng hoặc thay thế theo key/chính sách cache |
| Tính đúng đắn | Thường là đầu ra cần đúng với pipeline/commit | Cache có thể bị thiếu hoặc hết hiệu lực; job phải tái tạo được khi cache miss |

Quy tắc lựa chọn:

- Nếu file là kết quả build cần chuyển sang test/deploy hoặc tải xuống, dùng artifact.
- Nếu file là dependency có thể tải lại và chỉ nhằm tăng tốc, dùng cache.
- Không dùng cache làm nơi lưu gói phát hành chính thức.
- Không giả định cache luôn tồn tại hoặc có nội dung mới nhất.

Ví dụ dùng cache cho dependency nhưng artifact cho đầu ra build:

```yaml
build_app:
  image: node:22-alpine
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

`.npm/` là dữ liệu có thể tái sử dụng để tăng tốc cài đặt; `dist/` là đầu ra cần bàn giao. Nếu cache không có, `npm ci` vẫn phải có khả năng cài dependency đầy đủ.

## 7. Lưu báo cáo có cấu trúc

Ngoài archive file thông thường qua `artifacts:paths`, GitLab hỗ trợ `artifacts:reports` để nhận diện các định dạng báo cáo như JUnit, coverage hoặc báo cáo bảo mật. GitLab có thể hiển thị dữ liệu báo cáo trong giao diện merge request, pipeline hoặc khu vực tương ứng.

Ví dụ khai báo JUnit report:

```yaml
unit_tests:
  stage: test
  script:
    - mkdir -p reports
    - ./scripts/run-tests.sh --junit reports/junit.xml
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml
    expire_in: 1 week
```

`reports:junit` giúp GitLab phân tích kết quả kiểm thử để hiển thị test case, test failure và thông tin liên quan. `paths` lưu thêm file báo cáo trong artifact archive để người có quyền tải xuống. Report artifact được xử lý riêng và GitLab cố gắng thu thập report ngay cả khi job thất bại; `artifacts:when` chủ yếu điều khiển artifact thông thường trong `paths`.

Các loại report khác cần đúng định dạng mà GitLab hỗ trợ. Không thể chỉ đổi phần mở rộng file rồi mong GitLab phân tích được; công cụ test/scan phải tạo nội dung theo schema tương ứng.

## 8. Quyền truy cập artifact

Artifact có thể chứa mã đã build, báo cáo nội bộ hoặc dữ liệu có mức độ nhạy cảm. Hãy xem xét ai có thể tải artifact từ giao diện hoặc API và ai cần nhận artifact trong pipeline.

Có thể giới hạn quyền tải artifact bằng `artifacts:access`:

```yaml
package_release:
  script:
    - ./scripts/package.sh
  artifacts:
    access: maintainer
    paths:
      - release/
    expire_in: 2 weeks
```

Giá trị `access` cho phép giới hạn nhóm người dùng có thể tải artifact qua giao diện/API, tùy lựa chọn GitLab hỗ trợ như `all`, `developer`, `maintainer` hoặc `none`. Chọn mức thấp nhất đáp ứng nhu cầu vận hành. Quyền nhận artifact giữa các job trong pipeline cần được xem xét riêng qua `needs` hoặc `dependencies`; không dùng `access` thay cho thiết kế luồng dữ liệu tối thiểu.

Một số lưu ý:

- Không đưa `.env`, private key, cloud credential hoặc file cấu hình chứa token vào `artifacts:paths`.
- Không xuất secrets trong JUnit, coverage hoặc security report.
- Đặt `expire_in` phù hợp và xóa artifact không còn cần theo chính sách lưu trữ.
- Kiểm tra quyền xem/tải artifact của thành viên project và quyền truy cập pipeline/job.
- Không coi artifact private là kho bí mật; job downstream có thể nhận file nếu pipeline cho phép.

## 9. Bàn giao gói phát hành giữa build, test và deploy

Ví dụ tổng hợp dưới đây tạo ứng dụng, kiểm tra đầu ra, đóng gói và triển khai. Các script được giả định tồn tại trong repository:

```yaml
stages:
  - build
  - test
  - package
  - deploy

build_app:
  stage: build
  image: node:22-alpine
  script:
    - npm ci
    - npm run build
    - test -d dist
  artifacts:
    name: "build-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 1 week

test_build:
  stage: test
  image: node:22-alpine
  needs:
    - job: build_app
      artifacts: true
  script:
    - test -f dist/index.html
    - ./scripts/smoke-test-build.sh dist/

package_release:
  stage: package
  image: alpine:3.21
  needs:
    - job: build_app
      artifacts: true
    - job: test_build
      artifacts: false
  script:
    - tar -czf release.tar.gz dist/
  artifacts:
    name: "release-$CI_COMMIT_SHORT_SHA"
    paths:
      - release.tar.gz
    expire_in: 2 weeks

deploy_staging:
  stage: deploy
  image: alpine:3.21
  needs:
    - job: package_release
      artifacts: true
  environment:
    name: staging
  script:
    - ./scripts/deploy-staging.sh release.tar.gz
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Luồng dữ liệu:

1. `build_app` tạo `dist/` và upload thành artifact.
2. `test_build` tải artifact từ `build_app`, kiểm tra đầu ra và chạy smoke test.
3. `package_release` nhận lại `dist/` từ `build_app`, đồng thời chờ `test_build` thành công; nó không cần tải artifact của test.
4. `package_release` tạo `release.tar.gz` và upload gói phát hành.
5. `deploy_staging` nhận gói từ `package_release` rồi triển khai staging.

Việc khai báo `needs` làm rõ job nào cung cấp file và job nào chỉ là điều kiện phải hoàn tất. Nếu một prerequisite không tạo file cần dùng, đặt `artifacts: false` để tránh tải dữ liệu thừa.

## 10. Lỗi thường gặp khi dùng artifact

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| Artifact không được tạo | Đường dẫn sai, file chưa được tạo hoặc job kết thúc trước khi tạo file | Kiểm tra log, `pwd`, `ls` và `artifacts:paths` |
| Job sau không thấy file | Job không tải artifact từ job tạo file hoặc dependency không đúng | Kiểm tra stage, `needs`, `dependencies` và tùy chọn `artifacts` |
| Artifact chứa quá nhiều file | Khai báo cả workspace hoặc glob quá rộng | Thu hẹp `paths`, thêm `exclude` và kiểm tra archive |
| Artifact hết hạn trước khi deploy | `expire_in` quá ngắn hoặc pipeline bị trì hoãn | Tăng thời hạn theo vòng đời pipeline hoặc chuyển gói sang registry |
| Artifact không upload khi job fail | Đang dùng mặc định `on_success` | Dùng `when: always` hoặc `on_failure` nếu cần chẩn đoán |
| Artifact quá lớn hoặc upload lâu | Gói chứa file không cần thiết hoặc đầu ra không được nén/tối ưu | Chỉ lưu file cần bàn giao; dùng registry cho gói lớn/lưu dài hạn |
| Lộ dữ liệu nhạy cảm | Artifact chứa `.env`, token, key hoặc log debug | Loại bỏ file nhạy cảm, giới hạn access và thu hồi secret nếu đã lộ |
| Job dùng `needs` nhưng không nhận artifact mong muốn | Không liệt kê job cung cấp file hoặc đặt `artifacts: false` | Thêm dependency và bật `artifacts: true` cho đúng job |

Khi điều tra, hãy kiểm tra artifact ngay trong trang job và log phần upload/download. Đừng chỉ nhìn trạng thái job thành công; job có thể thành công nhưng không khai báo đường dẫn artifact, hoặc artifact đã hết hạn trước khi job sau chạy.

## Checklist hoàn thành

- [ ] Giải thích được artifact là đầu ra được lưu từ job để bàn giao hoặc tải xuống.
- [ ] Khai báo đúng `artifacts:paths` với đường dẫn trong project workspace.
- [ ] Biết dùng `name`, `expire_in`, `when`, `exclude` và `untracked` phù hợp.
- [ ] Phân biệt artifact với cache.
- [ ] Biết mặc định tải artifact từ stage trước và giới hạn bằng `dependencies`.
- [ ] Dùng `needs` để nhận artifact theo quan hệ DAG.
- [ ] Biết khai báo report có cấu trúc như JUnit.
- [ ] Giới hạn quyền tải và thời gian lưu artifact.
- [ ] Không đưa secrets hoặc file không cần thiết vào artifact.

Khi chọn đúng đầu ra, thời hạn và job nhận artifact, bạn có thể tạo luồng bàn giao rõ ràng từ build đến test, package và deploy, đồng thời giữ pipeline dễ kiểm tra và tiết kiệm dung lượng lưu trữ.
