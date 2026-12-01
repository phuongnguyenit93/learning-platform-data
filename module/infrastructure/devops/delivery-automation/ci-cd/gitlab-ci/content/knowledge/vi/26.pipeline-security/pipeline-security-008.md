# Hạn chế quyền tải artifact, cache và báo cáo có dữ liệu nhạy cảm

Pipeline CI/CD thường tạo ra nhiều dữ liệu ngoài mã nguồn: file build, log kiểm thử, coverage report, kết quả quét bảo mật, file cấu hình sinh ra trong lúc deploy và cache dependency. Những dữ liệu này có thể chứa thông tin nội bộ, đường dẫn hệ thống, dữ liệu kiểm thử hoặc thậm chí credential nếu job ghi nhầm biến môi trường vào file. Vì vậy, bảo mật pipeline cần kiểm soát cả ai có thể tải dữ liệu, job nào được chia sẻ dữ liệu và dữ liệu được lưu trong bao lâu.

Bài học thuộc chương **Bảo mật pipeline** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào việc giới hạn quyền tải artifact, phân tách cache và bảo vệ report có dữ liệu nhạy cảm.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt artifact, cache, report artifact và dữ liệu truyền giữa các job.
- Dùng `artifacts:access` để giới hạn người được tải artifact theo vai trò.
- Chọn file cần lưu bằng `artifacts:paths`, `exclude`, `when` và `expire_in`.
- Hiểu report có thể xuất hiện trong merge request và cần được làm sạch trước khi upload.
- Thiết kế cache key và cache policy để giảm nguy cơ lộ dữ liệu hoặc cache poisoning.
- Tách cache giữa mã tin cậy và pipeline từ fork/branch chưa tin cậy.
- Không dùng artifact, cache hoặc dotenv report làm kho chứa secrets.
- Kiểm soát quyền job token, CI/CD variables, runner và log.
- Kiểm thử quyền tải bằng các vai trò người dùng khác nhau.

## 1. Phân biệt artifact, cache và report

Ba cơ chế này đều lưu dữ liệu từ job nhưng có mục đích khác nhau:

| Cơ chế | Mục đích chính | Ví dụ | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| Job artifact | Lưu đầu ra của job để tải xuống hoặc truyền cho job khác | Binary, archive, file test, package | Người không phù hợp tải được file; file tồn tại lâu hơn cần thiết |
| Cache | Tái sử dụng dependency hoặc dữ liệu có thể tạo lại để tăng tốc pipeline | npm cache, Maven repository, compiler cache | Pipeline không tin cậy ghi đè cache hoặc đọc dữ liệu cache của nhóm khác |
| Report artifact | Cung cấp dữ liệu có cấu trúc cho GitLab hiển thị/đánh giá | JUnit, coverage, Code Quality, SAST | Nội dung nhạy cảm xuất hiện trong widget, diff hoặc report download |

Artifact thường là đầu ra cần giữ lại hoặc chuyển tiếp. Cache là dữ liệu tối ưu hiệu năng và phải có khả năng tạo lại. Report artifact là một loại artifact được GitLab phân tích theo schema cụ thể; report có thể hiển thị trực tiếp trong merge request hoặc pipeline.

Không coi cache là nơi lưu sản phẩm phát hành. Không coi artifact là kho bí mật. Không đưa token, private key, mật khẩu hoặc dữ liệu production vào bất kỳ loại dữ liệu nào trong bảng trên.

## 2. Xác định ai được tải artifact

GitLab hỗ trợ `artifacts:access` để giới hạn quyền tải job artifacts theo vai trò project. Các giá trị thường dùng:

| Giá trị | Người có thể truy cập theo vai trò |
| --- | --- |
| `all` | Mọi người có quyền truy cập project, kể cả Guest nếu project/visibility cho phép |
| `developer` | Developer và các vai trò cao hơn |
| `maintainer` | Maintainer và Owner |
| `none` | Không cho người dùng tải artifact qua các giao diện được kiểm soát bởi thiết lập này |

Ví dụ giới hạn file build nội bộ cho Developer trở lên:

```yaml
build_internal:
  stage: build
  script:
    - ./ci/build-internal.sh
  artifacts:
    access: developer
    paths:
      - dist/internal/
    expire_in: 3 days
```

Ví dụ chỉ cho Maintainer tải report điều tra bảo mật:

```yaml
security_evidence:
  stage: security
  script:
    - ./ci/run-internal-security-review.sh
  artifacts:
    access: maintainer
    paths:
      - reports/internal-security/
    expire_in: 1 week
```

`artifacts:access` kiểm soát quyền truy cập artifact của job theo khả năng và phiên bản GitLab đang sử dụng. Hãy xác minh phạm vi áp dụng cho trang job, artifact browser, API và report widget trên instance của tổ chức; không suy luận rằng một thiết lập UI tự động thay thế mọi quyền truy cập qua API hoặc token. Nếu dữ liệu thực sự nhạy cảm, kết hợp với project visibility, quyền thành viên, token scope và kiểm thử bằng tài khoản có vai trò thấp nhất.

### Khi nào dùng `none`?

Nếu artifact không cần người dùng tải trực tiếp, có thể cân nhắc `access: none`:

```yaml
internal_transfer:
  stage: build
  script:
    - ./ci/create-intermediate-output.sh
  artifacts:
    access: none
    paths:
      - build-output/
    expire_in: 1 day
```

Trước khi áp dụng, kiểm tra job downstream có còn nhận được artifact qua `needs:artifacts` hoặc `dependencies` theo phiên bản GitLab hiện tại không. Quyền người dùng tải artifact và cơ chế truyền artifact nội bộ giữa các job là hai luồng khác nhau; cần kiểm thử pipeline sau khi thay đổi access level.

## 3. Chỉ lưu file thật sự cần thiết

Một job có thể tạo nhiều file tạm: cấu hình đã render, file `.env`, log verbose, database dump, file credential, thư mục home hoặc cache. Khai báo `artifacts:paths` rộng như `.` hoặc `**/*` có thể vô tình upload cả những file này.

Ví dụ chọn allowlist:

```yaml
package_app:
  stage: package
  script:
    - ./ci/package.sh
  artifacts:
    access: developer
    paths:
      - dist/app.tar.gz
      - dist/SHA256SUMS
    expire_in: 1 week
```

Chỉ liệt kê file cần cho người dùng hoặc job downstream. Khi cần loại trừ file cụ thể, dùng `artifacts:exclude`:

```yaml
artifacts:
  paths:
    - dist/
  exclude:
    - dist/**/*.map
    - dist/**/.env
    - dist/**/debug-logs/**
  expire_in: 3 days
```

`exclude` cần được kiểm tra với cấu trúc thư mục thực tế; không giả định một pattern đã loại trừ mọi file nhạy cảm. Cách an toàn hơn là tạo một thư mục staging riêng chỉ chứa file được phép upload, rồi khai báo đúng các file đó trong `paths`.

Không đưa vào artifact:

- `.env`, file cấu hình có mật khẩu hoặc token.
- Private key, kubeconfig, cloud credential, Docker config có auth.
- Database dump hoặc bản sao dữ liệu khách hàng thật.
- Log chứa Authorization header, session cookie hoặc request body nhạy cảm.
- File cấu hình sinh ra từ secret variable mà không được làm sạch.
- Thư mục home, `.ssh`, `.aws`, `.kube` hoặc thư mục cache người dùng.

## 4. Dùng `expire_in` để giới hạn thời gian lưu

`expire_in` xác định thời hạn lưu job artifacts trước khi GitLab xóa chúng theo chính sách lưu trữ. Ví dụ:

```yaml
artifacts:
  paths:
    - reports/test-summary.xml
  expire_in: 2 days
```

Chọn thời hạn theo mục đích:

| Loại artifact | Thời hạn gợi ý để bắt đầu thiết kế |
| --- | --- |
| Log debug tạm | Vài giờ đến vài ngày |
| JUnit/coverage của merge request | Đủ thời gian review và điều tra, ví dụ 1 tuần |
| Artifact trung gian giữa job | Chỉ đủ lâu để downstream hoàn tất |
| Package release chính thức | Lưu trong Package Registry hoặc kho phát hành có retention phù hợp |
| Báo cáo kiểm toán | Theo chính sách lưu trữ và tuân thủ của tổ chức |

Thời hạn trong bảng chỉ là ví dụ; hãy chọn theo nhu cầu vận hành và chính sách của tổ chức. `expire_in` là kiểm soát vòng đời, không phải kiểm soát quyền. Artifact vẫn có thể được tải trong thời gian còn tồn tại bởi người có quyền. Một số cấu hình GitLab còn giữ artifact của pipeline mới nhất trên ref theo mặc định; kiểm tra thiết lập giữ artifact mới nhất trước khi dựa vào `expire_in` để xóa dữ liệu nhạy cảm.

Nếu một file không được phép lưu, đừng upload rồi trông chờ expiration xóa nó sau này. Không tạo artifact là biện pháp tốt nhất.

## 5. Hiểu `when: always` và report được upload khi job thất bại

Job artifact thông thường mặc định được upload khi job thành công. `artifacts:when: always` yêu cầu GitLab upload artifact paths cả khi job thất bại, miễn là runner hoàn tất được bước upload.

Ví dụ lưu log để điều tra test failure:

```yaml
integration_tests:
  stage: test
  script:
    - ./ci/run-integration-tests.sh --log test-output.log
  artifacts:
    when: always
    access: developer
    paths:
      - test-output.log
    expire_in: 3 days
```

Điều này hữu ích cho log chẩn đoán, nhưng log có thể chứa dữ liệu nhạy cảm. Hãy làm sạch output trước khi lưu và giới hạn access level. Không dùng `when: always` cho cả workspace hoặc log thô nếu chưa đánh giá nội dung.

Các report artifact khai báo dưới `artifacts:reports` được GitLab thu thập theo cơ chế riêng và thường được upload ngay cả khi job thất bại. Điều này giúp xem test failure hoặc security finding của job không thành công. Vì report có thể được hiển thị trong giao diện merge request, phải làm sạch nội dung trước khi upload, kể cả khi không khai báo `when: always`.

## 6. Bảo vệ JUnit, coverage và Code Quality report

Report kiểm thử thường chứa tên test, thông báo lỗi, stack trace, đường dẫn file, dữ liệu đầu vào và đôi khi cả giá trị thực tế từ fixture. Nếu test dùng dữ liệu khách hàng hoặc token thật, report có thể vô tình tiết lộ chúng.

Ví dụ giới hạn report cho Developer trở lên:

```yaml
unit_tests:
  stage: test
  script:
    - mkdir -p reports
    - ./ci/run-tests.sh --junit reports/junit.xml
    - ./ci/sanitize-junit.sh reports/junit.xml
  artifacts:
    access: developer
    reports:
      junit: reports/junit.xml
    expire_in: 1 week
```

`sanitize-junit.sh` là script của repository. Nó cần loại bỏ token, cookie, dữ liệu cá nhân và nội dung nhạy cảm khỏi failure message trước khi file được upload. Tốt hơn nữa, dùng dữ liệu giả lập hoặc fixture đã ẩn danh ngay từ đầu.

Coverage report có thể chứa đường dẫn nội bộ, tên module hoặc thông tin cấu trúc repository. Code Quality report có thể chứa mô tả finding, path, line number và code context. Chỉ đưa thông tin cần thiết vào report; tránh đính kèm toàn bộ source hoặc file cấu hình.

Nếu report được hiển thị trong MR widget hoặc diff annotation, người có quyền xem MR có thể đọc một phần dữ liệu đã phân tích. Hạn chế tải file không đồng nghĩa nội dung đã được hiển thị trong widget cũng bị che. Thiết kế report với giả định rằng người xem MR có thể nhìn thấy nội dung của nó.

## 7. Bảo vệ security reports và SBOM

SAST, dependency scanning, secret detection, container scanning và DAST report có thể chứa:

- Tên package, phiên bản và đường dẫn dependency.
- File, dòng và code context có vấn đề.
- URL nội bộ, endpoint hoặc hostname môi trường.
- Mô tả bằng chứng khai thác hoặc request/response mẫu.
- Phát hiện secret hoặc chuỗi giống credential.
- Thông tin cấu trúc hệ thống và phiên bản thành phần.

Ví dụ khai báo report bảo mật:

```yaml
sast_scan:
  stage: security
  script:
    - ./ci/run-sast.sh --output gl-sast-report.json
    - ./ci/validate-security-report.sh gl-sast-report.json
  artifacts:
    access: maintainer
    reports:
      sast: gl-sast-report.json
    paths:
      - gl-sast-report.json
    expire_in: 1 week
```

File report phải tuân thủ schema mà GitLab hỗ trợ. `artifacts:access` có thể giới hạn quyền tải artifact theo cấu hình; việc report được xử lý và hiển thị trong widget vẫn cần được đánh giá theo quyền xem MR và phiên bản GitLab.

Không giả định report scan là nơi an toàn để lưu bằng chứng khai thác đầy đủ. Hãy làm sạch token và dữ liệu người dùng, giới hạn thông tin kỹ thuật chi tiết, và lưu bằng chứng nhạy cảm trong hệ thống quản lý bảo mật riêng có audit/access control phù hợp.

SBOM cũng có thể tiết lộ dependency nội bộ hoặc thành phần chưa công bố. Nếu SBOM chỉ dùng nội bộ, đặt access phù hợp và chỉ liên kết trong Release cho đối tượng có quyền đọc.

## 8. Không truyền secrets qua dotenv report

Dotenv report cho phép job tạo file biến môi trường để GitLab đưa các biến đó vào job downstream. Cơ chế này hữu ích để truyền URL preview hoặc metadata deploy, nhưng không nên dùng để truyền password, access token hoặc private key.

Ví dụ phù hợp:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh
    - printf 'REVIEW_APP_URL=%s\n' "$(./ci/get-review-url.sh)" > deploy.env
  artifacts:
    reports:
      dotenv: deploy.env
    expire_in: 1 day
```

Ví dụ không an toàn:

```dotenv
DATABASE_PASSWORD=real-production-password
DEPLOY_TOKEN=secret-token-value
```

Các biến dotenv được chuyển tiếp như biến môi trường cho job downstream và file dotenv cũng là report artifact. Chúng có thể xuất hiện qua artifact/report hoặc log nếu bị tải/in ra. Chỉ truyền metadata không bí mật như URL, deployment ID hoặc tên image. Dùng CI/CD variables hoặc secret manager cho credential và chỉ cấp chúng cho job cần thiết.

## 9. Cache không phải kho bí mật hay ranh giới bảo mật

Cache được thiết kế để tăng tốc pipeline. GitLab có thể lưu cache theo key và khôi phục nó trong job khác có cùng key. Nếu hai pipeline có thể ghi/đọc cùng cache, nội dung cache có thể được chia sẻ giữa các branch hoặc job theo cấu hình.

Không lưu vào cache:

- `.env`, token, private key hoặc credential file.
- `~/.docker/config.json`, `.npmrc` có token, `.pypirc`, cloud config.
- File chứa session, cookie hoặc dữ liệu production.
- Output build cần xác minh tính toàn vẹn như package release cuối cùng.

Chỉ cache dependency có thể tải lại hoặc tạo lại. Ví dụ cache npm:

```yaml
node_tests:
  image: node:22
  cache:
    key:
      prefix: "npm-v1"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Cache key có lockfile giúp thay đổi dependency tạo key mới. `policy: pull-push` cho phép job khôi phục và cập nhật cache. Dữ liệu trong cache vẫn phải được xem là có thể lỗi thời hoặc bị thay đổi; package manager cần xác minh integrity theo lockfile/checksum của hệ sinh thái tương ứng.

## 10. Phân tách cache giữa pipeline tin cậy và không tin cậy

Một rủi ro quan trọng là cache poisoning: job từ branch hoặc fork không tin cậy ghi nội dung độc hại vào cache mà job tin cậy sau đó khôi phục. Ví dụ, một script có thể thay đổi executable trong thư mục cache hoặc chèn file cấu hình làm thay đổi hành vi build.

Các biện pháp:

- Bật và duy trì tùy chọn tách cache giữa protected và non-protected branches nếu instance cung cấp.
- Dùng cache key có namespace theo loại pipeline, project, nền tảng và lockfile khi cần.
- Không cho job từ fork ghi cache dùng chung với job release.
- Với pipeline không tin cậy, cân nhắc `policy: pull` để chỉ đọc cache đã được tạo bởi job tin cậy.
- Dùng runner tách biệt cho pipeline từ fork và pipeline phát hành.
- Xóa/rotate cache nếu nghi ngờ cache đã bị ghi nội dung không tin cậy.
- Xác minh package bằng checksum/lockfile và không thực thi file cache tùy tiện.

Ví dụ job chỉ khôi phục cache:

```yaml
untrusted_mr_tests:
  stage: test
  cache:
    key:
      prefix: "npm-untrusted"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Key `npm-untrusted` là namespace minh họa. Trong hệ thống thực tế, cần bảo đảm job trusted không khôi phục cache do untrusted pipeline ghi. Nếu cần dùng chung cache để tiết kiệm thời gian, hãy chỉ chia sẻ nội dung package cache đã được xác minh và giữ quyền ghi trong pipeline tin cậy.

## 11. Tách cache key theo nội dung và nền tảng

Cache key quá chung có thể khiến job dùng nhầm dependency hoặc binary được tạo bởi phiên bản runtime/OS khác.

Ví dụ:

```yaml
cache:
  key:
    prefix: "node22-linux-x64"
    files:
      - package-lock.json
  paths:
    - .npm/
```

Khi runtime hoặc nền tảng thay đổi, prefix mới giúp tạo vùng cache khác. Nếu dùng cache compiler hoặc native dependency, cần đưa toolchain/platform vào key. Với dependency cache thuần nội dung, lockfile là một phần quan trọng của key.

Không dùng branch name thô làm key nếu branch có thể chứa ký tự đặc biệt hoặc bị chuẩn hóa trùng nhau. Có thể dùng `CI_COMMIT_REF_SLUG` làm một thành phần, nhưng cần cân nhắc độ dài và khả năng collision. Cache key phải phản ánh dữ liệu được cache, không phải chỉ tên người chạy job.

## 12. Dùng `policy: pull`, `push` và `pull-push`

`cache:policy` kiểm soát cách job sử dụng cache:

| Policy | Hành vi | Khi phù hợp |
| --- | --- | --- |
| `pull` | Khôi phục cache, không upload cache mới | Nhiều job consumer; pipeline không tin cậy |
| `push` | Upload cache sau job, không khôi phục cache trước đó | Một job producer được chọn để làm mới cache |
| `pull-push` | Khôi phục và upload cache | Job tin cậy vừa dùng vừa cập nhật cache |

Có thể dùng một job trusted để cập nhật cache và các job khác chỉ đọc:

```yaml
warm_dependency_cache:
  stage: prepare
  cache:
    key:
      prefix: "trusted-npm"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: push
  script:
    - npm ci --cache .npm --prefer-offline
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

tests_use_cache:
  stage: test
  cache:
    key:
      prefix: "trusted-npm"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Trong ví dụ, job producer chạy trên default branch và job consumer chỉ đọc cache cùng key. Hãy bổ sung điều kiện protected branch và runner policy phù hợp với project. Không để pipeline MR từ fork có thể ghi vào namespace `trusted-npm`.

## 13. Bảo vệ artifacts truyền giữa các job

Job downstream thường nhận artifact từ upstream qua `needs:artifacts` hoặc `dependencies`. Chỉ truyền file cần thiết:

```yaml
build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    access: developer
    paths:
      - dist/app.tar.gz
    expire_in: 2 days

scan_package:
  stage: security
  needs:
    - job: build_app
      artifacts: true
  script:
    - ./ci/scan-package.sh dist/app.tar.gz
```

`needs:artifacts: true` yêu cầu tải artifact từ job được chỉ định. Với job chỉ cần chờ một job khác nhưng không cần file, đặt `artifacts: false`. Tránh tải tất cả artifacts không cần thiết vì chúng có thể chứa file nhạy cảm hoặc làm tăng bề mặt tiếp xúc.

Khi một job phát hành nhận artifact từ pipeline MR, đặc biệt là MR từ fork, phải coi nội dung đó là đầu vào không tin cậy. Không dùng artifact từ untrusted pipeline để triển khai production hoặc publish package chỉ vì file đã được upload thành công.

## 14. Bảo vệ dữ liệu trong CI/CD variables và job log

Artifact/cache là một phần của bề mặt lộ dữ liệu. Một nguồn phổ biến khác là log của job.

Các nguyên tắc:

- Lưu credential trong CI/CD variables được masked và protected khi phù hợp, hoặc secret manager tích hợp.
- Đặt environment scope hẹp để token chỉ xuất hiện trong job triển khai đúng môi trường.
- Không dùng `echo`, `env`, `printenv` hoặc `set -x` trên biến có secret.
- Không in HTTP request header, token, cookie hoặc nội dung file cấu hình.
- Không ghi secret vào dotenv, JUnit, JSON report hoặc file được upload.
- Tránh `CI_DEBUG_TRACE` trên job có secrets; trace chi tiết có thể làm lộ giá trị sau khi biến đổi.
- Masking là lớp giảm rủi ro, không bảo đảm che được mọi dạng encode/substring hoặc output được biến đổi.
- Thu hồi credential ngay khi nghi ngờ đã lộ; xóa log/artifact không làm credential cũ mất hiệu lực.

Ví dụ dùng biến mà không in giá trị:

```yaml
deploy_staging:
  stage: deploy
  script:
    - ./ci/deploy.sh
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Script `deploy.sh` đọc biến cần thiết trong môi trường tiến trình nhưng không được ghi chúng ra log hoặc file artifact. Cấp đúng token scope và quyền tối thiểu cho job.

## 15. Ranh giới tin cậy của merge request và fork

Pipeline của merge request có thể chạy code do contributor cung cấp. Code đó có thể sửa script CI, build tool, test, dependency hook hoặc lệnh chạy trong job. Vì vậy, việc một biến được đánh dấu masked không có nghĩa an toàn khi đưa vào job chạy code không tin cậy.

Đặc biệt với MR từ fork:

- Không cấp production secret, deploy token hoặc cloud credential cho pipeline từ fork.
- Không cho phép fork ghi cache mà pipeline protected branch/release dùng lại.
- Không chạy job privileged trên runner có quyền truy cập host hoặc mạng nội bộ nhạy cảm.
- Dùng runner ephemeral hoặc môi trường cô lập cho code chưa được review.
- Kiểm tra cài đặt cho phép chạy fork pipeline trong project đích; người có quyền chạy pipeline trong ngữ cảnh project đích có thể làm thay đổi ranh giới quyền.
- Chỉ promote artifact sau khi xác minh source commit, checksum và quy trình build tin cậy.

Protected variables và protected runners giúp giới hạn quyền, nhưng cần hiểu chính xác điều kiện GitLab cho phép chúng xuất hiện trong MR pipeline của phiên bản instance. Không dùng một cấu hình mặc định làm bằng chứng duy nhất rằng fork không thể tiếp cận credential.

## 16. Bảo vệ runner và workspace

Runner thực thi script của repository. Nếu runner dùng workspace hoặc cache persistent giữa job, file còn sót lại có thể bị job tiếp theo đọc.

Thực hành phù hợp:

- Tách runner cho pipeline untrusted, CI thông thường và release/deploy.
- Dùng ephemeral executor hoặc xóa workspace sau job nếu có thể.
- Không mount Docker socket hoặc host filesystem cho job không tin cậy.
- Tắt privileged mode trừ khi có nhu cầu đã được đánh giá.
- Giới hạn network egress tới các dịch vụ cần thiết.
- Không chạy đồng thời job có mức tin cậy khác nhau trên cùng host persistent.
- Quản lý runner tags và quyền sử dụng runner; tag không phải cơ chế xác thực độc lập.
- Cập nhật runner/executor và giới hạn quyền của service account.

Nếu runner bị nghi xâm nhập, xem xét cả cache, workspace, artifact và credential mà runner từng truy cập. Xóa cache và thu hồi token liên quan trước khi tiếp tục phát hành.

## 17. Ví dụ tổng hợp: pipeline có artifact và cache giới hạn

Ví dụ dưới đây minh họa cách tách cache dependency, giới hạn artifact và làm sạch report trước khi upload. Các script sanitizer và test là script của repository.

```yaml
stages:
  - prepare
  - test
  - security
  - package

warm_cache:
  stage: prepare
  image: node:22
  cache:
    key:
      prefix: "trusted-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: push
  script:
    - npm ci --cache .npm --prefer-offline
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'

unit_tests:
  stage: test
  image: node:22
  cache:
    key:
      prefix: "mr-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - mkdir -p reports
    - ./ci/run-tests.sh --junit reports/junit.xml
    - ./ci/sanitize-junit.sh reports/junit.xml
  artifacts:
    access: developer
    reports:
      junit: reports/junit.xml
    expire_in: 1 week
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

security_scan:
  stage: security
  script:
    - ./ci/run-sast.sh --output gl-sast-report.json
    - ./ci/sanitize-security-report.sh gl-sast-report.json
  artifacts:
    access: maintainer
    reports:
      sast: gl-sast-report.json
    expire_in: 1 week
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

package_app:
  stage: package
  script:
    - ./ci/package.sh
  artifacts:
    access: developer
    paths:
      - dist/app.tar.gz
      - dist/SHA256SUMS
    exclude:
      - dist/**/*.env
      - dist/**/debug-logs/**
    expire_in: 3 days
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
```

Đây là ví dụ khung; `run-tests.sh` và các script sanitizer là script của repository. Job `warm_cache` tạo cache riêng cho pipeline protected trên default branch. Nếu bổ sung job kiểm thử default branch, job đó có thể khôi phục cache `trusted-node22` bằng `policy: pull`. MR test dùng namespace `mr-node22` riêng và có thể cập nhật cache đó mà không ghi vào cache tin cậy. Nếu bật cơ chế tách cache protected/non-protected, hãy giữ các namespace và kỳ vọng cache nhất quán với suffix/phân tách mà GitLab áp dụng trên instance.

`artifacts:access` giới hạn người tải theo vai trò trong phạm vi GitLab hỗ trợ; report widget, API và quyền truyền artifact nội bộ cần được kiểm thử riêng trên phiên bản instance. Không đưa dữ liệu nhạy cảm vào report với giả định rằng access level sẽ che mọi trường hiển thị.

## 18. Kiểm thử quyền truy cập và khả năng rò rỉ

Không chỉ đọc YAML rồi kết luận artifact/cache đã được bảo vệ. Hãy kiểm tra bằng các tài khoản và loại pipeline đại diện.

| Kịch bản kiểm tra | Kết quả mong đợi |
| --- | --- |
| Guest mở artifact đặt `access: developer` | Không tải được file qua đường truy cập bị giới hạn |
| Developer mở artifact `access: maintainer` | Không tải được nếu quyền yêu cầu Maintainer trở lên |
| Maintainer mở artifact nội bộ | Tải được theo policy |
| Job downstream dùng `needs:artifacts` | Nhận được đúng file cần thiết sau khi access policy được áp dụng |
| MR từ fork chạy test | Không nhận production secrets và không ghi vào trusted cache |
| Job report thất bại | Report cần thiết vẫn được upload nhưng đã được làm sạch |
| Người xem MR mở test/security widget | Chỉ thấy nội dung đã được chấp nhận để hiển thị cho đối tượng đó |
| Artifact hết hạn | File bị xóa theo retention policy; release package chính thức vẫn còn ở registry |
| Job log được bật debug | Không có token hoặc credential xuất hiện trong trace |

Quy trình kiểm tra:

1. Tạo artifact thử nghiệm với file không nhạy cảm và khai báo access level dự kiến.
2. Dùng tài khoản Guest, Developer và Maintainer để thử tải qua UI.
3. Nếu API được sử dụng trong tổ chức, thử đúng API endpoint bằng token của từng vai trò.
4. Kiểm tra report hiển thị trong MR và pipeline widget.
5. Kiểm tra downstream artifact transfer sau khi đổi `artifacts:access`.
6. Tạo MR thử từ fork hoặc branch untrusted và xác nhận secrets/cache được cô lập.
7. Kiểm tra cache key, policy và thiết lập tách protected/non-protected cache.
8. Xem log, artifact archive và report để tìm token, dữ liệu cá nhân hoặc file cấu hình ngoài ý muốn.
9. Xác minh `expire_in` và chính sách giữ artifact mới nhất trên instance.

Không dùng credential thật hoặc dữ liệu production để thử rò rỉ. Tạo token thử có quyền tối thiểu và dữ liệu giả lập, sau đó thu hồi token khi hoàn tất.

## 19. Xử lý khi nghi ngờ artifact hoặc cache bị lộ

Nếu phát hiện credential hoặc dữ liệu nhạy cảm trong artifact, cache, report hay log:

1. Dừng pipeline/job có thể tiếp tục phát tán dữ liệu.
2. Thu hồi hoặc rotate credential tại hệ thống phát hành credential.
3. Xác định project, pipeline, job, artifact và người có thể đã tải dữ liệu.
4. Xóa artifact/cache theo quy trình quản trị và retention của GitLab; nếu cần, yêu cầu quản trị viên xử lý dữ liệu lưu trữ.
5. Kiểm tra report widget, job log, package registry và bản sao downstream.
6. Xác định nguyên nhân: path quá rộng, log không được làm sạch, cache key dùng chung hay runner persistent.
7. Sửa pipeline và thêm kiểm tra để ngăn tái diễn.
8. Ghi nhận sự cố và thông báo theo quy trình nội bộ.

Xóa artifact không thay thế việc thu hồi credential. Nếu file đã được tải hoặc token đã xuất hiện trong log, giả định dữ liệu có thể đã bị sao chép.

## 20. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| Guest tải được file build | `artifacts:access` để mặc định `all` hoặc project visibility rộng | Đặt access level phù hợp và thử lại bằng tài khoản Guest |
| Report nhạy cảm vẫn thấy trong MR | Report được render trong widget hoặc diff | Làm sạch report trước upload và kiểm soát quyền xem MR |
| Artifact chứa `.env` | `paths` quá rộng hoặc exclude không khớp | Dùng allowlist thư mục staging và kiểm tra archive |
| Artifact tồn tại lâu hơn dự kiến | `expire_in` chưa đặt hoặc latest artifact retention giữ lại | Kiểm tra expiration và project setting giữ artifact mới nhất |
| MR pipeline ghi đè cache của default branch | Cache key dùng chung và job untrusted có policy push | Tách key, bật protected cache separation, dùng `pull` cho consumer untrusted |
| Build khác nhau giữa các job | Cache key không chứa lockfile/runtime/platform | Thêm `cache:key:files` và prefix phù hợp |
| Secret xuất hiện trong dotenv | Dùng dotenv để truyền credential | Xóa biến secret khỏi dotenv, rotate credential và dùng secret manager/CI variable |
| Job downstream không nhận artifact | `needs`/`dependencies` sai hoặc access policy ảnh hưởng đường truyền | Kiểm tra dependency và test internal transfer trên phiên bản GitLab |
| API tải được dù UI bị chặn | Khác biệt quyền API/token hoặc endpoint/version | Kiểm tra API scope và cấu hình access thực tế; không dựa riêng vào UI |
| Token xuất hiện trong trace | `set -x`, debug trace hoặc script in biến | Tắt trace, làm sạch log và rotate token |

## Checklist hoàn thành

- [ ] Phân biệt artifact, cache và report artifact.
- [ ] Chọn `artifacts:access` theo vai trò người cần tải.
- [ ] Chỉ upload file cần thiết bằng `artifacts:paths` và loại trừ file không được phép.
- [ ] Đặt `expire_in` theo nhu cầu và kiểm tra latest artifact retention.
- [ ] Làm sạch JUnit, Code Quality, security và coverage report trước khi upload.
- [ ] Không dùng dotenv report để truyền secrets.
- [ ] Chỉ cache dependency có thể tạo lại, không cache credential.
- [ ] Tách cache giữa pipeline protected và untrusted; dùng `policy` phù hợp.
- [ ] Truyền artifact tối thiểu qua `needs:artifacts` hoặc `dependencies`.
- [ ] Giới hạn CI/CD variables, job token, runner và job log.
- [ ] Kiểm thử UI, API, report widget và downstream transfer theo vai trò.
- [ ] Có quy trình thu hồi credential và xử lý khi dữ liệu bị lộ.

Khi giới hạn đúng người được tải, chỉ lưu file cần thiết, phân tách cache theo ranh giới tin cậy và làm sạch report trước khi upload, pipeline có thể cung cấp đủ bằng chứng cho build/review mà giảm nguy cơ lộ dữ liệu nội bộ.
