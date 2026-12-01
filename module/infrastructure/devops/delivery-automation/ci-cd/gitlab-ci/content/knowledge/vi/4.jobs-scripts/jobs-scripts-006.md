# Giới hạn chia sẻ trạng thái giữa script và after_script

Trong một GitLab CI job, `script` thực hiện công việc chính như cài phụ thuộc, build, kiểm thử hoặc đóng gói. `after_script` chạy các lệnh hậu xử lý sau phần script chính, thường dùng để thu thập thông tin chẩn đoán, dọn file tạm hoặc chuẩn bị báo cáo. Hai phần này thuộc cùng một job nhưng không dùng chung một phiên shell.

Điểm này ảnh hưởng trực tiếp đến cách thiết kế pipeline: biến shell và thư mục làm việc thay đổi trong `script` không tự động xuất hiện trong `after_script`, trong khi file được ghi vào workspace của job vẫn có thể được đọc ở cả hai phần. Bài học thuộc chương **Job và script** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, tập trung vào thiết kế pipeline bằng `.gitlab-ci.yml` để tự động hóa build, kiểm thử, đóng gói, triển khai và quản lý đầu ra an toàn.

## Mục tiêu

Sau bài học, bạn có thể:

- Mô tả thứ tự thực thi của `before_script`, `script`, `after_script` và bước upload artifact/cache.
- Giải thích vì sao biến shell, hàm shell và thư mục hiện tại không được chia sẻ từ `script` sang `after_script`.
- Dùng file trong workspace để chuyển dữ liệu giữa hai phần của cùng một job.
- Hiểu tác động của lỗi trong `script` và `after_script` đến trạng thái job.
- Chọn đúng cơ chế khi cần truyền dữ liệu sang job khác hoặc lưu kết quả build.

## 1. Vòng đời thực thi của một job

Ở mức khái quát, một job GitLab CI đi qua các bước sau:

1. Runner chuẩn bị môi trường và lấy mã nguồn.
2. Runner khôi phục cache và tải artifact từ các job trước nếu cấu hình yêu cầu.
3. Các lệnh trong `before_script` chạy.
4. Các lệnh trong `script` chạy.
5. Các lệnh trong `after_script` chạy trong một shell context mới.
6. Runner tải artifact và lưu cache theo cấu hình của job.
7. Runner thực hiện bước dọn dẹp môi trường.

`before_script` và `script` được ghép để chạy trong cùng một shell context. Vì vậy, biến shell được tạo trong `before_script` có thể được sử dụng trong `script`, và các thay đổi thư mục trong `before_script` còn hiệu lực khi `script` bắt đầu.

`after_script` chạy trong một shell context riêng. GitLab khởi tạo lại shell cho phần này và đặt thư mục làm việc về thư mục mặc định của project. Do đó, `after_script` không tiếp tục phiên shell mà `script` vừa sử dụng.

Ví dụ cấu hình:

```yaml
build:
  stage: build
  image: alpine:3.21
  before_script:
    - export BUILD_KIND="release"
  script:
    - echo "Build kind: $BUILD_KIND"
    - mkdir -p output
    - printf '%s\n' "$CI_COMMIT_SHORT_SHA" > output/revision.txt
    - cd output
    - pwd
  after_script:
    - echo "Collecting post-job information"
    - pwd
    - cat output/revision.txt
  artifacts:
    paths:
      - output/revision.txt
```

Trong ví dụ này, `BUILD_KIND` được khai báo ở `before_script` nên có thể dùng trong `script`. File `output/revision.txt` được ghi vào workspace và có thể được `after_script` đọc. Lệnh `pwd` trong `after_script` hiển thị lại thư mục project mặc định, không phải thư mục `output` mà `script` đã chuyển vào.

## 2. Những trạng thái không được chia sẻ

Vì `after_script` chạy trong shell mới, các thay đổi chỉ tồn tại trong bộ nhớ của shell `script` sẽ mất khi chuyển sang `after_script`.

| Trạng thái tạo hoặc thay đổi trong `script` | Có sẵn trong `after_script`? | Lý do |
| --- | --- | --- |
| Biến shell được gán hoặc `export` | Không | Shell mới không kế thừa môi trường do shell trước tạo ra |
| Hàm shell, alias | Không | Định nghĩa chỉ tồn tại trong shell đã khai báo |
| Thư mục hiện tại sau lệnh `cd` | Không | `after_script` bắt đầu tại thư mục mặc định của project |
| Thay đổi shell option hoặc trap | Không | Đây là trạng thái của tiến trình shell trước |
| File được ghi trong workspace của job | Có | Hai phần làm việc trên workspace của cùng job |
| Thay đổi nội dung file trong workspace | Có | File vẫn tồn tại để phần sau đọc hoặc chỉnh sửa |

Ví dụ sau minh họa giới hạn của biến shell:

```yaml
report:
  script:
    - export RELEASE_LABEL="v1.4.0"
    - echo "script sees: $RELEASE_LABEL"
  after_script:
    - echo "after_script sees: ${RELEASE_LABEL:-not-set}"
```

Lệnh đầu tiên in `v1.4.0`. Lệnh ở `after_script` in `not-set`, vì biến `RELEASE_LABEL` được tạo trong shell của `script`, không phải biến CI/CD được GitLab cung cấp cho job.

Nếu cần cùng một giá trị ở cả hai phần, hãy khai báo nó thành CI/CD variable ở cấp project, group, instance hoặc trong cấu hình job, tùy phạm vi sử dụng:

```yaml
report:
  variables:
    RELEASE_LABEL: "v1.4.0"
  script:
    - echo "script sees: $RELEASE_LABEL"
  after_script:
    - echo "after_script sees: $RELEASE_LABEL"
```

Biến được GitLab đưa vào môi trường job có thể được sử dụng trong cả `script` và `after_script`. Hãy phân biệt chúng với biến được tạo bằng `export` trong lúc script đang chạy.

## 3. Chia sẻ trạng thái qua file trong workspace

Khi `after_script` cần dùng kết quả do `script` tạo ra, cách đơn giản và dễ kiểm tra là ghi dữ liệu vào file trong workspace của job. Dùng đường dẫn tương đối từ thư mục project hoặc đường dẫn dựa trên `$CI_PROJECT_DIR` để tránh phụ thuộc vào thư mục hiện tại.

Ví dụ: script tạo file thông tin build, sau đó after_script đọc và bổ sung thông tin chẩn đoán:

```yaml
package:
  stage: build
  image: alpine:3.21
  script:
    - mkdir -p .ci-state dist
    - printf 'commit=%s\n' "$CI_COMMIT_SHORT_SHA" > .ci-state/build.env
    - printf 'created_by=script\n' >> .ci-state/build.env
    - printf 'sample package\n' > dist/app.txt
  after_script:
    - echo "Build metadata created by script:"
    - cat .ci-state/build.env
    - printf 'post_processed=true\n' >> .ci-state/build.env
  artifacts:
    paths:
      - .ci-state/build.env
      - dist/app.txt
```

`after_script` đọc được `.ci-state/build.env` vì file được ghi trong workspace. Sau đó nó có thể nối thêm dòng vào file. Vì upload artifact diễn ra sau `after_script`, artifact sẽ chứa cả dòng `post_processed=true`.

Khi thiết kế file trung gian, hãy lưu ý:

- Tạo thư mục trước khi ghi file và dùng đường dẫn ổn định.
- Chọn định dạng dễ phân tích như JSON, dotenv hoặc văn bản có cấu trúc rõ ràng.
- Kiểm tra file tồn tại trước khi đọc, vì `script` có thể dừng trước bước tạo file.
- Không ghi mật khẩu, access token, private key hoặc dữ liệu nhạy cảm vào file sẽ được đóng gói thành artifact.
- Tránh đặt file tạm trong thư mục được artifact thu thập nếu file đó không nên được lưu hoặc chia sẻ.

Ví dụ kiểm tra sự tồn tại trước khi đọc:

```yaml
diagnostics:
  script:
    - mkdir -p .ci-state
    - printf 'ready\n' > .ci-state/result.txt
  after_script:
    - |
      if [ -f .ci-state/result.txt ]; then
        cat .ci-state/result.txt
      else
        echo "No result file was produced"
      fi
```

Kiểm tra file trước khi đọc giúp phần hậu xử lý vẫn có thể chạy khi một lệnh trước đó thất bại hoặc file đầu ra chưa được tạo.

## 4. `after_script` và trạng thái thành công/thất bại của job

`after_script` chủ yếu phục vụ hậu xử lý. Các lệnh trong phần này chạy sau `script`, kể cả khi một lệnh trong `script` làm job thất bại, miễn là runner còn có thể thực hiện phần hậu xử lý và job không bị dừng theo cách bỏ qua bước này.

Một điểm quan trọng: lỗi của lệnh trong `after_script` không làm thay đổi exit code của phần `script` và không tự biến một job thành failed. Vì vậy, không đặt bước kiểm thử bắt buộc, xác nhận chất lượng hoặc quyết định cho phép phát hành duy nhất trong `after_script`.

| Kết quả phần `script` | Kết quả phần `after_script` | Trạng thái job |
| --- | --- | --- |
| Thành công | Thành công | Thành công |
| Thành công | Thất bại | Vẫn thành công |
| Thất bại | Thành công | Thất bại |
| Thất bại | Thất bại | Thất bại do lỗi trong phần script chính |

Nếu một điều kiện hậu xử lý phải quyết định job có đạt hay không, hãy đặt điều kiện đó trong `script` hoặc tạo một job kiểm tra riêng. `after_script` phù hợp hơn cho việc ghi log, thu thập thông tin, dọn file tạm và các tác vụ không nên ghi đè kết quả chính.

Ví dụ không phù hợp:

```yaml
security_scan:
  script:
    - ./scan.sh --generate-report
  after_script:
    - ./check-policy.sh report.json
```

Nếu `check-policy.sh` phát hiện vi phạm và trả về mã lỗi, job vẫn có thể được đánh dấu thành công vì lỗi trong `after_script` không quyết định kết quả job. Hãy chuyển bước kiểm tra policy vào `script`:

```yaml
security_scan:
  script:
    - ./scan.sh --generate-report
    - ./check-policy.sh report.json
  after_script:
    - echo "Security scan finished; collecting diagnostics"
```

### Biến trạng thái job trong `after_script`

GitLab cung cấp biến `CI_JOB_STATUS` để biểu thị trạng thái job. Trong `after_script`, biến này có thể được dùng để ghi nhận trạng thái mà job đang có ở thời điểm hậu xử lý:

```yaml
diagnostics:
  script:
    - ./run-checks.sh
  after_script:
    - echo "Job status during after_script: $CI_JOB_STATUS"
```

Biến này hữu ích khi ghi log hoặc đặt tên báo cáo. Không dùng nó thay cho exit code của bước kiểm tra chất lượng; hãy để các lệnh kiểm tra bắt buộc chạy trong `script`.

## 5. `after_script` chạy trước khi upload artifact và cache

Thứ tự thực thi có ý nghĩa khi job cần thu thập file được tạo trong quá trình build. GitLab chạy `after_script` trước bước upload artifact và cache. Vì vậy, file được tạo hoặc cập nhật trong `after_script` vẫn có thể được đưa vào artifact nếu đường dẫn của nó khớp với `artifacts:paths`.

```yaml
test:
  stage: test
  image: alpine:3.21
  script:
    - mkdir -p reports
    - echo "unit tests passed" > reports/summary.txt
  after_script:
    - echo "Collected after script" >> reports/summary.txt
  artifacts:
    when: always
    paths:
      - reports/summary.txt
    expire_in: 1 week
```

Ở đây, artifact `reports/summary.txt` chứa cả nội dung từ `script` và dòng được thêm bởi `after_script`. `when: always` yêu cầu GitLab thử upload artifact bất kể job thành công hay thất bại, trong phạm vi runner còn hoàn tất được các bước cuối của job.

Không nhầm lẫn artifact với cache:

| Cơ chế | Mục đích chính | Ví dụ |
| --- | --- | --- |
| Artifact | Lưu đầu ra của job để tải xuống hoặc chuyển cho job sau | File build, báo cáo test, gói phát hành |
| Cache | Tái sử dụng dữ liệu giữa các lần chạy để giảm thời gian | Thư mục dependency như `.npm/` |

Nếu dữ liệu là kết quả cần lưu hoặc chuyển giao, dùng artifact. Nếu dữ liệu chỉ giúp tăng tốc lần chạy sau, cân nhắc cache. Cả hai đều dựa trên đường dẫn file, nên thay đổi file trước bước upload có thể ảnh hưởng nội dung được lưu.

## 6. Khi cần truyền dữ liệu sang job khác

Workspace của một job không phải vùng chia sẻ trạng thái trực tiếp giữa các job. Một job khác có thể chạy trên runner hoặc máy khác. Muốn truyền dữ liệu sang job tiếp theo, hãy khai báo artifact và thiết lập quan hệ phụ thuộc phù hợp.

### Truyền file đầu ra bằng artifact

```yaml
stages:
  - build
  - test

build_app:
  stage: build
  script:
    - mkdir -p dist
    - echo "compiled output" > dist/app.txt
  artifacts:
    paths:
      - dist/

test_app:
  stage: test
  script:
    - test -f dist/app.txt
    - cat dist/app.txt
```

Theo mặc định, job ở stage sau tải artifact từ các stage trước. Khi dùng `needs` hoặc `dependencies`, cần cấu hình rõ job nào sẽ nhận artifact để tránh giả định mọi file đều có sẵn.

### Truyền biến bằng dotenv report

Nếu cần chia sẻ một số giá trị dạng biến môi trường với job sau, có thể tạo file dotenv và khai báo dưới `artifacts:reports:dotenv`:

```yaml
stages:
  - prepare
  - deploy

prepare_release:
  stage: prepare
  script:
    - mkdir -p reports
    - printf 'RELEASE_VERSION=%s\n' "$CI_COMMIT_SHORT_SHA" > reports/release.env
  artifacts:
    reports:
      dotenv: reports/release.env

deploy_release:
  stage: deploy
  script:
    - echo "Deploying version $RELEASE_VERSION"
```

GitLab đọc file dotenv được upload và đưa các biến hợp lệ vào môi trường của job sau khi artifact được tải. File dotenv phải tuân theo định dạng dotenv mà GitLab hỗ trợ; không đưa secrets vào file này vì nội dung report được lưu như artifact và có thể được cung cấp cho các job nhận artifact.

## 7. Những giới hạn và lưu ý khi dùng `after_script`

`after_script` là một phần của vòng đời job nhưng không phải cơ chế đảm bảo dọn dẹp trong mọi tình huống. Job có thể bị hủy, runner có thể mất kết nối hoặc hết thời gian thực thi trước khi hoàn thành hậu xử lý. Nếu cần đảm bảo đóng tài nguyên ngay trong cùng shell, hãy cân nhắc `trap` trong script và vẫn giữ `after_script` cho các tác vụ hậu xử lý phù hợp.

Các lệnh trong `after_script` có giới hạn thời gian thực thi riêng theo cấu hình runner và phiên bản GitLab Runner. Nếu tác vụ hậu xử lý dài, hãy xem timeout của job và cấu hình runner để bảo đảm còn đủ thời gian cho phần này và bước upload artifact.

Không dùng `after_script` làm nơi duy nhất để xóa thông tin bí mật với giả định rằng lệnh cleanup chắc chắn luôn chạy. Cách an toàn hơn là không ghi secrets ra workspace hoặc log, dùng CI/CD variables với quyền và scope phù hợp, giới hạn quyền truy cập artifact, và chỉ lưu những file cần thiết.

## 8. Cách chọn cơ chế chia sẻ phù hợp

| Nhu cầu | Cách thực hiện |
| --- | --- |
| Dùng chung biến trong `before_script` và `script` | Gán biến shell trong cùng shell context |
| Dùng một giá trị cấu hình ở cả `script` và `after_script` | Khai báo CI/CD variable ở cấp phù hợp |
| Chuyển kết quả do `script` tạo sang `after_script` | Ghi file trong workspace của job |
| Dùng kết quả sau khi job kết thúc | Lưu file bằng artifact |
| Truyền biến môi trường sang job sau | Artifact report dạng dotenv |
| Tái sử dụng dependency để tăng tốc pipeline | Cache |
| Thực hiện kiểm tra quyết định job đạt hay thất bại | Đặt lệnh kiểm tra trong `script` hoặc job riêng |

Trước khi thêm biến hoặc file trung gian, hãy xác định dữ liệu cần sống trong phạm vi nào: một shell, một job, hay nhiều job. Phạm vi đó quyết định cơ chế phù hợp và tránh phụ thuộc vào trạng thái không được chia sẻ.

## Checklist hoàn thành

- [ ] Giải thích được `before_script` và `script` chạy cùng shell context, còn `after_script` chạy trong shell mới.
- [ ] Biết biến shell, alias, hàm và thư mục hiện tại trong `script` không tự động được giữ lại.
- [ ] Biết file trong workspace có thể được `after_script` đọc và cập nhật.
- [ ] Hiểu lỗi của `after_script` không làm thay đổi trạng thái thành công/thất bại của job.
- [ ] Biết `after_script` chạy trước bước upload artifact và cache.
- [ ] Chọn artifact hoặc dotenv report khi cần chuyển dữ liệu sang job khác.
- [ ] Không đưa secrets vào log, file trung gian hoặc artifact ngoài chủ đích.

Khi hiểu ranh giới chia sẻ trạng thái này, bạn có thể thiết kế job dễ dự đoán hơn: phần script chính chịu trách nhiệm cho kết quả build và kiểm thử, còn after_script xử lý hậu kỳ dựa trên những file và biến mà GitLab thực sự cung cấp trong shell mới.
