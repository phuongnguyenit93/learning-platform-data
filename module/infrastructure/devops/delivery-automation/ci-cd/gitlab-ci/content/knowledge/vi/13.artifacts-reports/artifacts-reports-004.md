# `artifacts:when` khi job thành công hoặc thất bại

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Một job có thể thành công hoặc thất bại, nhưng trong cả hai trường hợp nhóm phát triển đều có thể cần giữ lại log, báo cáo kiểm thử hoặc file chẩn đoán để điều tra. GitLab cung cấp `artifacts:when` để lựa chọn thời điểm tải artifact dạng file của job.

Bài học này giải thích ba giá trị `on_success`, `on_failure` và `always`, cách chúng tương tác với kết quả job, và cách kết hợp với `after_script`, report artifacts cùng job cleanup. Sau bài học, người học có thể:

- Chọn đúng `artifacts:when` theo mục tiêu lưu giữ dữ liệu.
- Phân biệt điều kiện tải artifact với điều kiện chạy job.
- Lưu log hoặc file chẩn đoán khi job thất bại.
- Hiểu vì sao report artifacts được tải bất kể kết quả job.
- Kết hợp `after_script` với artifact để thu thập dữ liệu sau lỗi.
- Nhận diện giới hạn khi job timeout hoặc bị hủy.
- Quản lý thời hạn lưu và quyền truy cập artifact phù hợp.

## 1. Vì sao cần chọn thời điểm tải artifact?

Artifact là file hoặc thư mục do job tạo ra và gửi về GitLab sau khi job kết thúc. Artifact có thể là gói build, log, file kiểm thử, báo cáo coverage hoặc dữ liệu chẩn đoán. Thông thường, GitLab chỉ tải các artifact được khai báo bằng `artifacts:paths` khi job thành công.

Quy tắc mặc định phù hợp với đầu ra chỉ có ý nghĩa khi công việc hoàn tất, ví dụ gói phát hành. Nhưng khi job thất bại, nhóm có thể cần giữ log để tìm nguyên nhân. Ngược lại, một số file chỉ nên lưu khi có lỗi để tránh tạo quá nhiều artifact không cần thiết.

`artifacts:when` cho phép chọn thời điểm tải artifact dạng file:

- `on_success`: tải khi job thành công; đây là mặc định.
- `on_failure`: tải khi job thất bại.
- `always`: tải bất kể kết quả job, ngoại trừ trường hợp job timeout.

Ví dụ, gói build chính thức thường dùng mặc định `on_success`, trong khi log kiểm thử có thể dùng `always` để nhóm có dữ liệu ngay cả khi test thất bại.

## 2. Ba giá trị của `artifacts:when`

| Giá trị | Khi nào artifact được tải? | Trường hợp phù hợp |
| --- | --- | --- |
| `on_success` | Chỉ khi job thành công. | Gói build, binary, thư mục `dist/` hoặc file chỉ được dùng khi bước tạo hoàn tất. |
| `on_failure` | Khi job thất bại. | Log lỗi, dump chẩn đoán hoặc dữ liệu debug chỉ cần khi có lỗi. |
| `always` | Khi job thành công hoặc thất bại; không bảo đảm tải nếu job timeout. | Log và dữ liệu điều tra cần giữ ở cả lần chạy thành công lẫn thất bại. |

Ví dụ khai báo mặc định:

```yaml
build:
  stage: package
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Vì không khai báo `when`, GitLab dùng `on_success`. Nếu `npm run build` thất bại, artifact `dist/` không được tải theo cấu hình này. Nếu build thành công, thư mục `dist/` được lưu trong thời hạn một tuần.

## 3. Lưu log chỉ khi job thất bại

Với log chẩn đoán chỉ cần khi build lỗi, dùng `on_failure`:

```yaml
build:
  stage: package
  image: node:22-alpine
  script:
    - mkdir -p diagnostics
    - npm ci
    - npm run build > diagnostics/build.log 2>&1
  artifacts:
    when: on_failure
    paths:
      - diagnostics/build.log
    expire_in: 7 days
```

Nếu lệnh build trả mã thoát khác `0`, job thất bại và GitLab tải `diagnostics/build.log`. Nếu job thành công, file log không được tải theo cấu hình `on_failure`.

Lưu ý: file phải được tạo trước khi job kết thúc. Nếu job thất bại ở bước `npm ci`, trước khi lệnh build tạo `build.log`, GitLab không thể tải file chưa tồn tại. Nếu cần log của nhiều bước, hãy chuyển hướng output của từng bước vào file riêng hoặc dùng một script điều phối tạo log từ đầu.

`on_failure` hữu ích khi log lớn hoặc chỉ có giá trị trong tình huống lỗi. Tuy nhiên, nếu nhóm muốn so sánh log giữa lần chạy thành công và thất bại, nên cân nhắc `always`.

## 4. Lưu log ở cả lần chạy thành công và thất bại

Đặt `when: always` khi nhóm cần giữ log cho mọi lần chạy:

```yaml
unit_test:
  stage: test
  image: node:22-alpine
  script:
    - mkdir -p reports
    - npm ci
    - npm test > reports/test.log 2>&1
  artifacts:
    when: always
    paths:
      - reports/test.log
    expire_in: 1 week
```

Nếu test thất bại, job vẫn có trạng thái failed nhưng GitLab cố gắng tải `reports/test.log`. Nếu test thành công, log cũng được tải để phục vụ so sánh và kiểm tra. `artifacts:when: always` chỉ thay đổi điều kiện tải artifact; nó không làm cho `npm test` tiếp tục chạy sau lỗi và không biến job thất bại thành thành công.

Không nên dùng `always` một cách máy móc cho mọi thư mục. Log có thể chứa đường dẫn nội bộ, thông tin người dùng, command line hoặc dữ liệu nhạy cảm. Hãy chọn chính xác `paths`, đặt thời hạn lưu phù hợp và giới hạn quyền truy cập artifact.

## 5. Phân biệt `artifacts:when` với `artifacts:reports`

`artifacts:paths` lưu file để tải xuống hoặc chuyển cho job khác. `artifacts:reports` khai báo định dạng báo cáo để GitLab phân tích và hiển thị kết quả, chẳng hạn JUnit test report, coverage, code quality hoặc security report.

Các artifact được khai báo bằng `artifacts:reports` được tải lên bất kể job thành công hay thất bại. `artifacts:when` không thay đổi hành vi này. Nếu cần duyệt hoặc tải file báo cáo trực tiếp như file thông thường, hãy thêm đường dẫn vào `artifacts:paths`.

Khi khai báo cùng một file ở cả `reports` và `paths`, GitLab lưu report artifact và file artifact thông thường riêng; dữ liệu có thể được lưu hai lần. Chỉ thêm `paths` khi người dùng thực sự cần duyệt hoặc tải file báo cáo như một file thông thường.

Ví dụ job kiểm thử tạo cả JUnit report và log:

```yaml
unit_test:
  stage: test
  image: node:22-alpine
  script:
    - mkdir -p reports
    - npm ci
    - ./scripts/run-tests.sh --junit reports/junit.xml > reports/test.log 2>&1
  artifacts:
    when: always
    expire_in: 1 week
    paths:
      - reports/test.log
      - reports/junit.xml
    reports:
      junit: reports/junit.xml
```

Trong ví dụ:

- `reports:junit` gửi báo cáo kiểm thử cho GitLab để hiển thị kết quả.
- `paths` cho phép người dùng duyệt hoặc tải log và file XML như artifact thông thường.
- `when: always` làm cho các file trong `paths` được tải khi job thành công hoặc thất bại, nếu job kết thúc đủ điều kiện upload.
- JUnit report được tải bất kể kết quả job theo hành vi riêng của `artifacts:reports`.

Report chỉ có thể được phân tích nếu file thực sự được tạo và có định dạng hợp lệ. Nếu test runner dừng trước khi ghi XML, GitLab không thể hiển thị kết quả kiểm thử dù cấu hình report đã có.

Với một số security report, cần phân biệt việc upload file với việc GitLab tiếp nhận findings. Artifact có thể được tải lên khi job thất bại, nhưng một số loại findings chỉ được ingest khi job tạo report thành công. Vì vậy, thấy file report tồn tại không đồng nghĩa mọi kết quả đã được đưa vào dashboard bảo mật.

## 6. Phân biệt `artifacts:when` với `when` của job

Hai cấu hình có tên gần giống nhau nhưng kiểm soát hai việc khác nhau:

| Cấu hình | Kiểm soát điều gì? | Ví dụ |
| --- | --- | --- |
| `artifacts:when` | Điều kiện tải file artifact do job tạo. | Tải log khi job thất bại. |
| `when` ở cấp job | Điều kiện để job được chạy trong pipeline. | Chạy job cleanup khi một stage trước thất bại. |

Ví dụ `when: on_failure` ở cấp job:

```yaml
stages:
  - test
  - cleanup

unit_test:
  stage: test
  script:
    - npm test

cleanup_after_failure:
  stage: cleanup
  when: on_failure
  script:
    - ./scripts/cleanup-test-environment.sh
```

`cleanup_after_failure` là một job riêng. GitLab chạy job này khi có job ở stage trước thất bại theo quy tắc đánh giá của pipeline. Cấu hình đó không quyết định artifact của `unit_test` có được tải hay không.

Ngược lại, nếu đặt `artifacts:when: on_failure` trong `unit_test`, job vẫn được chạy theo điều kiện bình thường; chỉ việc tải artifact thay đổi theo kết quả của chính job đó.

Khi đánh giá `when: on_failure` của job downstream, cần nhớ rằng job upstream có `allow_failure: true` được xem là thành công đối với luồng pipeline. Vì vậy, một job downstream `when: on_failure` có thể không chạy khi job trước chỉ thất bại theo dạng allowed failure.

## 7. Thu thập dữ liệu bằng `after_script`

`after_script` chạy sau `script` và trước thao tác tải artifact. Vì vậy, nó có thể tạo hoặc cập nhật file nằm trong `artifacts:paths`, kể cả khi lệnh trong `script` đã thất bại.

```yaml
integration_test:
  stage: test
  script:
    - mkdir -p diagnostics
    - ./scripts/run-integration-tests.sh
  after_script:
    - echo "Job status: $CI_JOB_STATUS" > diagnostics/job-status.txt
    - ./scripts/collect-test-diagnostics.sh diagnostics/ || true
  artifacts:
    when: always
    paths:
      - diagnostics/
    expire_in: 7 days
```

Trong ví dụ, nếu test thất bại, `after_script` vẫn có thể thu thập trạng thái và dữ liệu chẩn đoán. GitLab tải thư mục `diagnostics/` sau khi `after_script` hoàn tất.

Một số điểm cần nhớ:

- `after_script` chạy trong shell context riêng; biến shell được tạo trong `script` không tự tồn tại trong `after_script`.
- Các file được tạo hoặc sửa trong `after_script` vẫn có thể được đưa vào artifact vì bước này chạy trước upload.
- Lỗi trong `after_script` không thay đổi exit code của phần `script`; nếu script đã thành công, lỗi `after_script` không tự làm job chuyển thành failed.
- Job timeout thường không chạy `after_script` theo mặc định. Có thể cấu hình timeout riêng cho phần script và after_script để dành thời gian thu thập, nhưng tổng thời gian vẫn phải nằm trong giới hạn job.

Không đặt thao tác cleanup quan trọng duy nhất trong `after_script` nếu cần bảo đảm thực hiện ngay cả khi runner bị mất kết nối hoặc job bị timeout. Với tài nguyên dùng chung hoặc môi trường tạm, hãy cân nhắc job cleanup riêng và cơ chế hết hạn ở hệ thống đích.

## 8. Giới hạn khi job timeout hoặc bị hủy

`artifacts:when: always` có nghĩa là tải artifact bất kể kết quả job, nhưng GitLab không thể bảo đảm upload nếu job timeout. Khi runner bị dừng đột ngột, máy mất điện, tiến trình bị kill hoặc kết nối bị ngắt trước bước upload, file có thể không được gửi về GitLab.

Khi cần dữ liệu chẩn đoán cho các trường hợp timeout:

- Đặt timeout job đủ dài để script và bước thu thập dữ liệu có thể hoàn tất.
- Nếu dùng `after_script`, cấu hình thời gian dành riêng cho script và after_script theo tài liệu runner/GitLab đang dùng.
- Ghi log định kỳ ra file thay vì chỉ giữ trong bộ nhớ đến cuối job.
- Với hệ thống dài hạn, gửi log tới hệ thống logging bên ngoài có cơ chế lưu độc lập với vòng đời job.
- Thiết kế cleanup ở môi trường đích có TTL hoặc cơ chế tự hết hạn, phòng trường hợp job cleanup không được chạy.

Hủy job và timeout là những tình huống vận hành khác với lỗi lệnh thông thường. Khi job bị hủy, runner có thể còn thực hiện được `after_script` nếu job đã bắt đầu và quá trình hủy cho phép hoàn tất, nhưng không nên xem artifact upload là bảo đảm. Cần kiểm tra trạng thái job và log runner khi điều tra trường hợp này.

## 9. Thời hạn lưu và quyền truy cập artifact

Artifact có thể chứa mã nguồn, log, dữ liệu kiểm thử hoặc thông tin môi trường. Việc chọn `when` cần đi cùng chính sách lưu giữ:

```yaml
diagnostics:
  stage: test
  script:
    - ./scripts/check-system.sh > diagnostics.log 2>&1
  artifacts:
    when: on_failure
    paths:
      - diagnostics.log
    expire_in: 3 days
```

`expire_in` đặt thời hạn lưu sau khi artifact được tải lên. Nếu artifact cần tồn tại lâu hơn pipeline, hãy chọn thời hạn phù hợp hoặc lưu gói phát hành trong package/container registry. Không nên dùng job artifacts làm kho lưu trữ lâu dài cho binary phát hành.

Hãy kiểm soát ai có thể tải artifact bằng thiết lập quyền truy cập artifact phù hợp với phiên bản GitLab và chính sách project. Đặc biệt, artifact tạo từ pipeline của merge request không tin cậy không nên chứa secrets hoặc dữ liệu nội bộ. Việc đặt `masked` cho CI/CD variable không tự bảo vệ giá trị nếu script cố tình ghi nó vào file artifact.

## 10. Ví dụ tổng hợp: lưu log khi thất bại và dọn môi trường

Pipeline sau chạy kiểm thử, lưu log dù thành công hay thất bại và thực hiện cleanup ở một job riêng:

```yaml
stages:
  - test
  - cleanup

integration_test:
  stage: test
  image: node:22-alpine
  script:
    - mkdir -p reports
    - npm ci
    - ./scripts/integration-test.sh > reports/integration.log 2>&1
  after_script:
    - echo "Final status: $CI_JOB_STATUS" > reports/job-status.txt
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 7 days

cleanup_test_environment:
  stage: cleanup
  when: always
  script:
    - ./scripts/cleanup-test-environment.sh
```

Luồng hoạt động:

1. `integration_test` tạo thư mục báo cáo và chạy kiểm thử.
2. Nếu test thất bại, job có trạng thái failed nhưng `after_script` vẫn có cơ hội ghi trạng thái.
3. `artifacts:when: always` yêu cầu tải thư mục báo cáo khi job thành công hoặc thất bại, miễn là job không timeout và runner còn thực hiện được bước upload.
4. `cleanup_test_environment` là job riêng với `when: always`, nên được chạy bất kể kết quả job ở stage test theo điều kiện của pipeline.

Job cleanup cần có quyền và cơ chế xác định đúng tài nguyên của pipeline hiện tại. Nếu cleanup thất bại hoặc runner bị mất, môi trường đích nên có TTL để tài nguyên tạm không tồn tại vô thời hạn.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Job thất bại nhưng không có log artifact | `when` vẫn là `on_success`, hoặc file không được tạo. | Dùng `on_failure`/`always` phù hợp và xác minh file tồn tại trước khi job kết thúc. |
| Job thành công nhưng không có artifact | Đang đặt `on_failure`. | Đổi sang `on_success` hoặc `always` nếu cần lưu cả lần chạy thành công. |
| Job timeout không có artifact | Upload không hoàn tất vì timeout. | Điều chỉnh timeout, thu thập log định kỳ hoặc gửi log ra hệ thống bên ngoài. |
| JUnit report vẫn được tải dù job lỗi | Đây là hành vi mặc định của `artifacts:reports`. | Kiểm tra file report và trạng thái job; `artifacts:when` không điều khiển report artifacts. |
| Không tìm thấy file do `after_script` tạo | Sai đường dẫn artifact hoặc `after_script` không được thực thi. | Kiểm tra working directory, `paths`, log và timeout/cancel state. |
| Cleanup job không chạy | Job-level `when` bị ghi đè bởi `rules`, stage hoặc điều kiện khác. | Kiểm tra cấu hình job cuối cùng và điều kiện `rules`. |
| Artifact chứa dữ liệu không nên chia sẻ | `paths` quá rộng hoặc log in ra secrets. | Thu hẹp đường dẫn, che dữ liệu nhạy cảm và giới hạn quyền tải. |
| Artifact chiếm nhiều dung lượng | Dùng `always` cho file lớn hoặc thời hạn quá dài. | Chỉ lưu file cần thiết, đặt `expire_in` và dùng registry cho gói phát hành. |

Khi điều tra, kiểm tra theo thứ tự: job kết thúc với trạng thái nào; `artifacts:when` là gì; file có được tạo không; đường dẫn có khớp `paths` không; `after_script` có chạy không; và runner có đủ thời gian hoàn tất upload không.

## 12. Nguyên tắc lựa chọn `artifacts:when`

- Dùng mặc định `on_success` cho gói build chỉ hợp lệ khi job thành công.
- Dùng `on_failure` cho log hoặc dữ liệu chẩn đoán chỉ cần khi job thất bại.
- Dùng `always` khi cần lưu file ở cả lần chạy thành công và thất bại, đồng thời chấp nhận giới hạn timeout.
- Nhớ rằng `artifacts:reports` được tải bất kể kết quả job; `artifacts:when` không thay đổi hành vi này.
- Phân biệt `artifacts:when` với `when` ở cấp job: một cái điều khiển upload, một cái điều khiển lịch chạy job.
- Dùng `after_script` để thu thập file trước bước upload; không coi nó là bảo đảm khi job timeout hoặc runner bị dừng đột ngột.
- Đặt `expire_in`, giới hạn `paths` và quyền truy cập artifact phù hợp với dữ liệu.
- Không đưa secrets vào log, report hoặc artifact.

`artifacts:when` giúp nhóm chủ động lưu lại đúng dữ liệu theo kết quả thực thi. Khi hiểu rõ sự khác nhau giữa artifact thông thường, report artifacts, `after_script` và điều kiện chạy job, người phát triển có thể vừa giữ đủ bằng chứng để điều tra lỗi, vừa kiểm soát dung lượng và quyền truy cập của dữ liệu CI/CD.

## Tài liệu tham khảo

- [GitLab CI/CD YAML syntax reference — `artifacts:when`](https://docs.gitlab.com/ci/yaml/)
- [GitLab job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab CI/CD artifacts reports types](https://docs.gitlab.com/ci/yaml/artifacts_reports/)
- [GitLab unit test reports](https://docs.gitlab.com/ci/testing/unit_test_reports/)
