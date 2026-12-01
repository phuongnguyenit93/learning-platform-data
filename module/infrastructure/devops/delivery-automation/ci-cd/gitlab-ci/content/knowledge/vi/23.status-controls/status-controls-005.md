# Timeout của project, runner và từng job

Một pipeline GitLab CI/CD có thể gồm job kiểm thử vài phút, job build kéo dài hàng giờ và job triển khai cần một khoảng thời gian riêng. Nếu mọi job dùng cùng một giới hạn, job ngắn có thể giữ runner quá lâu khi gặp lỗi, còn job dài có thể bị dừng trước khi hoàn tất. GitLab cho phép đặt timeout ở nhiều cấp để cân bằng thời gian thực thi, tài nguyên runner và yêu cầu của từng công việc.

Bài học thuộc chương **Trạng thái và điều khiển** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml**. Người học sẽ cấu hình timeout mặc định của project, giới hạn tối đa của runner và timeout riêng trong từng job; hiểu cách các giới hạn phối hợp; dành thời gian cho after_script, artifact và cache; đồng thời chẩn đoán job bị timeout, pending quá lâu hoặc không có log output.

## 1. Timeout là gì và vì sao cần nhiều cấp?

Timeout là giới hạn thời gian GitLab cho phép một công việc tiếp tục thực thi. Khi job vượt giới hạn hiệu lực, GitLab đánh dấu job thất bại và dừng quá trình chạy theo cơ chế timeout.

Một pipeline có thể có các công việc với thời lượng khác nhau:

- Lint và kiểm tra định dạng thường hoàn thành nhanh.
- Unit test có thể chạy lâu hơn khi bộ test lớn.
- Build image, compile hoặc kiểm thử tích hợp có thể cần nhiều thời gian.
- Deploy hoặc migration cần giới hạn đủ dài để hoàn tất nhưng vẫn phải có điểm dừng khi hệ thống gặp sự cố.

GitLab cung cấp ba cấp timeout chính:

| Cấp | Cấu hình | Vai trò |
|---|---|---|
| Project | Settings → CI/CD → General pipelines → Timeout | Giá trị mặc định cho job trong project |
| Runner | Maximum job timeout | Trần thời gian runner chấp nhận cho một job |
| Job | timeout trong .gitlab-ci.yml | Ghi đè timeout project cho một job cụ thể |

Ngoài ba cấp trên, GitLab Runner còn có thể giới hạn riêng thời gian chạy script, after_script, chuẩn bị executor hoặc lấy source code. Những giới hạn theo giai đoạn này giúp kiểm soát từng phần của quá trình chạy job; chúng không làm tăng trần timeout tổng thể.

## 2. Timeout của project

Project timeout là giá trị mặc định được áp dụng cho các job nếu job không khai báo timeout riêng. Người có quyền Owner của project có thể cấu hình tại:

1. Mở project trên GitLab.
2. Chọn **Settings → CI/CD**.
3. Mở mục **General pipelines**.
4. Tìm trường **Timeout**.
5. Nhập số phút hoặc giá trị thời gian dễ đọc, sau đó lưu thay đổi.

Theo tài liệu GitLab hiện hành, giá trị mặc định là **60 phút**. Project timeout phải từ **10 phút trở lên** và nhỏ hơn **một tháng**. Job vượt thời gian này sẽ được đánh dấu failed.

Ví dụ, project đặt timeout là 45 phút:

```text
Project timeout = 45 minutes
```

Nếu job lint, unit_tests và package không khai báo timeout, mỗi job dùng 45 phút làm giới hạn mặc định. Job integration_tests có thể khai báo timeout riêng để được phép chạy lâu hơn.

```yaml
stages:
  - verify
  - test
  - package

lint:
  stage: verify
  image: node:22-alpine
  script:
    - npm ci
    - npm run lint

unit_tests:
  stage: test
  image: node:22-alpine
  script:
    - npm ci
    - npm test

integration_tests:
  stage: test
  image: node:22-alpine
  timeout: 90 minutes
  script:
    - npm ci
    - npm run test:integration
```

Trong ví dụ, lint và unit_tests dùng project timeout 45 phút. integration_tests yêu cầu 90 phút theo cấu hình job, miễn là runner được chọn cho phép thời lượng đó.

Project timeout là giá trị mặc định của project, không phải giới hạn tối đa bắt buộc cho mọi job. Keyword timeout của job có thể ghi đè giá trị project. Trần tối đa của runner vẫn được áp dụng.

## 3. Maximum job timeout của runner

Runner có thể được cấu hình một giới hạn tối đa để project không sử dụng runner cho các job có thời lượng vượt quá chính sách của runner. GitLab gọi giới hạn này là **Maximum job timeout**.

Ví dụ:

| Maximum job timeout của runner | Project timeout | Thời gian job được phép chạy |
|---:|---:|---:|
| 24 giờ | 2 giờ | 2 giờ |
| Không cấu hình | 2 giờ | 2 giờ |
| 30 phút | 2 giờ | 30 phút |

Nếu runner có maximum timeout thấp hơn timeout hiệu lực của job, runner timeout được áp dụng. Một job không thể chạy lâu hơn trần mà runner chấp nhận.

### Cấu hình maximum job timeout

Vị trí chỉnh sửa tùy loại runner:

| Loại runner | Đường dẫn cấu hình | Quyền cần có |
|---|---|---|
| Instance runner trên Self-Managed | Admin → CI/CD → Runners → Edit runner | Administrator |
| Group runner | Group → Build → Runners → Edit runner | Owner của group |
| Project runner | Project → Settings → CI/CD → Runners → Edit runner | Owner của project |

Trường **Maximum job timeout** nhận giá trị theo giây và có mức tối thiểu 600 giây (10 phút). Với project runner, nếu không đặt maximum timeout thì timeout của project được sử dụng.

Runner property này cũng có thể được cập nhật qua Runners API bằng trường maximum_timeout của endpoint PUT /runners/:id. Giá trị được truyền theo giây:

```bash
curl --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_ADMIN_TOKEN" \
  --url "https://gitlab.example.com/api/v4/runners/123" \
  --form "maximum_timeout=10800"
```

Ví dụ đặt maximum_timeout=10800 tương đương 3 giờ. Token trong ví dụ là biến môi trường; không ghi token thật trực tiếp vào script hoặc repository.

maximum_timeout là thuộc tính của runner được quản lý qua GitLab UI/API. Không nhầm nó với các tùy chọn timeout theo giai đoạn trong file config.toml của GitLab Runner.

Với GitLab.com hosted instance runners, người dùng không thể ghi đè maximum timeout của runner được GitLab lưu trữ; hãy dùng project-defined timeout và giới hạn mà dịch vụ cung cấp. Với GitLab Self-Managed, administrator có thể quản lý giới hạn của instance runner.

## 4. Timeout riêng cho từng job

Keyword timeout cho phép đặt thời lượng riêng cho một job trong .gitlab-ci.yml. Giá trị có thể viết bằng ngôn ngữ tự nhiên hoặc dạng viết tắt:

```yaml
compile:
  stage: build
  timeout: 2 hours
  script:
    - ./gradlew assemble

unit_tests:
  stage: test
  timeout: 35 minutes
  script:
    - ./gradlew test

publish:
  stage: deploy
  timeout: 20 minutes
  script:
    - ./scripts/publish.sh
```

Các cách viết sau tương đương:

| Cách viết | Thời lượng |
|---|---:|
| 3600 seconds | 1 giờ |
| 60 minutes | 1 giờ |
| one hour | 1 giờ |
| 2 hours 30 minutes | 2 giờ 30 phút |
| 2h 30m | 2 giờ 30 phút |

Nên chọn thời lượng theo đặc điểm công việc:

- Job lint nên có giới hạn ngắn vì thời gian chạy bình thường rất thấp.
- Unit test cần dựa trên thời gian của bộ test và mức độ biến động giữa các lần chạy.
- Build hoặc integration test có thể cần timeout dài hơn.
- Deploy và migration cần giới hạn rõ ràng để job không treo vô thời hạn.

Không nên đặt timeout rất dài cho mọi job chỉ để tránh lỗi timeout. Một job bị treo có thể giữ slot runner, chiếm CPU/memory và làm chậm pipeline khác. Hãy đo thời gian chạy thực tế, xác định nguyên nhân chậm và đặt một khoảng dự phòng hợp lý.

## 5. Ba cấp timeout phối hợp như thế nào?

Cần hiểu project timeout là giá trị mặc định, job timeout là giá trị ghi đè, và runner maximum timeout là trần áp dụng cho job.

Có thể mô hình hóa thời gian hiệu lực như sau:

\[
T_{\text{effective}} =
\min(T_{\text{job-or-project}}, T_{\text{runner-max}})
\]

Trong đó:

- T_job-or-project là timeout của job nếu job khai báo timeout; nếu không, dùng project timeout.
- T_runner-max là maximum job timeout của runner nếu được cấu hình.
- Nếu runner không đặt maximum timeout riêng, giới hạn runner không làm giảm project/job timeout.

Ví dụ:

| Project timeout | Job timeout | Runner maximum | Kết quả |
|---:|---:|---:|---:|
| 60 phút | Không khai báo | 120 phút | 60 phút |
| 60 phút | 90 phút | 120 phút | 90 phút |
| 60 phút | 90 phút | 45 phút | 45 phút |
| 60 phút | 30 phút | 45 phút | 30 phút |
| 2 giờ | 3 giờ | Không cấu hình | 3 giờ |

Ví dụ thứ ba cho thấy job yêu cầu 90 phút nhưng runner chỉ cho phép tối đa 45 phút. Job sẽ bị giới hạn ở 45 phút. Ví dụ cuối cho thấy job có thể đặt thời lượng dài hơn project timeout nếu runner không có trần thấp hơn.

```mermaid
flowchart TD
    A[Job được tạo] --> B{Job có khai báo timeout?}
    B -- Có --> C[Dùng timeout của job]
    B -- Không --> D[Dùng timeout của project]
    C --> E{Runner có maximum timeout?}
    D --> E
    E -- Không --> F[Áp dụng timeout job/project]
    E -- Có --> G{Runner maximum thấp hơn?}
    G -- Có --> H[Áp dụng runner maximum]
    G -- Không --> F
    F --> I[Thực thi job đến khi xong hoặc hết giờ]
    H --> I
```

Trước khi tăng timeout của một job, hãy kiểm tra runner mà job có thể được gán. Nếu nhiều runner cùng có thể nhận job, cần bảo đảm các runner đó có chính sách maximum timeout phù hợp. Một cấu hình job hợp lệ vẫn có thể không chạy đủ thời gian nếu runner được chọn có trần thấp hơn.

## 6. Timeout của script và after_script

Timeout tổng thể của job có thể được chia nhỏ để giới hạn thời gian chạy lệnh chính và vẫn dành thời gian cho dọn dẹp, tạo báo cáo hoặc upload artifact.

GitLab Runner hỗ trợ hai biến:

- RUNNER_SCRIPT_TIMEOUT: giới hạn thời gian chạy phần script.
- RUNNER_AFTER_SCRIPT_TIMEOUT: giới hạn thời gian chạy phần after_script; mặc định là 5 phút.

Hai biến này dùng định dạng thời gian của Go, ví dụ 40s, 1h20m hoặc 2h. Giá trị của chúng phải nhỏ hơn timeout tổng thể của job. Để after_script có thể hoàn tất, tổng thời gian script và after_script không được vượt quá timeout của job.

Ví dụ job có giới hạn tổng cộng một giờ:

```yaml
build_with_cleanup:
  stage: build
  image: alpine:3.21
  timeout: 1h
  variables:
    RUNNER_SCRIPT_TIMEOUT: 50m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 5m
  script:
    - ./scripts/build.sh
  after_script:
    - ./scripts/collect-diagnostics.sh
    - ./scripts/cleanup.sh
  artifacts:
    when: on_failure
    paths:
      - build/logs/
      - diagnostics/
    expire_in: 1 week
```

Trong ví dụ:

1. Phần script được phép chạy tối đa 50 phút.
2. Nếu script chạm giới hạn 50 phút, nó bị dừng và job được xem là thất bại.
3. after_script có tối đa 5 phút để thu thập thông tin và dọn dẹp.
4. Khoảng thời gian còn lại trong job timeout dành cho các bước cuối như upload cache và artifact.

Cấu hình thời lượng phải chừa đủ thời gian cho upload. Nếu RUNNER_SCRIPT_TIMEOUT cộng RUNNER_AFTER_SCRIPT_TIMEOUT bằng đúng job timeout, không còn khoảng dự phòng cho các bước cuối. Hãy dành thêm một khoảng hợp lý cho artifact/cache, đặc biệt khi file báo cáo lớn hoặc kết nối tới GitLab không ổn định.

Nếu job hết toàn bộ timeout trước khi after_script bắt đầu, after_script không chạy theo mặc định. Vì vậy, giới hạn script sớm hơn timeout tổng thể là cách hữu ích để bảo đảm bước dọn dẹp có cơ hội thực hiện.

## 7. Timeout ở các giai đoạn chuẩn bị của runner

Một job không chỉ chạy script. Runner còn phải chuẩn bị môi trường và lấy source code trước khi chạy lệnh của người học.

Với các phiên bản GitLab Runner mới, quản trị viên có thể đặt giới hạn riêng cho hai giai đoạn:

| Cấu hình trong config.toml | Giai đoạn | Phiên bản giới thiệu |
|---|---|---|
| prepare_timeout | Khởi tạo executor và thiết lập shell environment | GitLab Runner 19.0 |
| get_sources_timeout | Clone/fetch repository và submodule | GitLab Runner 19.1 |

Ví dụ:

```toml
[[runners]]
  name = "ci-runner"
  executor = "docker"
  prepare_timeout = "5m"
  get_sources_timeout = "10m"
```

prepare_timeout hữu ích khi việc tạo container, pod hoặc môi trường thực thi thường bị treo. get_sources_timeout hữu ích khi clone/fetch chậm do mạng, repository lớn hoặc submodule không phản hồi.

Nếu các giá trị này không được đặt, bằng 0 hoặc lớn hơn timeout của job, Runner dùng timeout job làm giới hạn cho giai đoạn tương ứng. Các timeout theo giai đoạn không cộng thêm vào timeout tổng thể; chúng chỉ làm một giai đoạn thất bại sớm hơn khi vượt giới hạn.

Đây là cấu hình của GitLab Runner do người quản trị vận hành. Người viết .gitlab-ci.yml không thể tự thay đổi prepare_timeout hoặc get_sources_timeout bằng keyword timeout của job.

## 8. Pending timeout và job không có log output

Không phải mọi job timeout đều đang chạy script. Có hai tình huống cần phân biệt:

**Job pending quá lâu:** Job đã được tạo nhưng chưa được runner nhận. GitLab có thể loại bỏ pending job sau 24 giờ không hoạt động. Nguyên nhân thường là runner offline, không có runner phù hợp với tag, runner bị pause hoặc hết năng lực nhận job.

**Job chạy nhưng không có log output:** Theo cấu hình GitLab hiện hành, job không tạo output trong một giờ có thể bị loại bỏ bất kể timeout tổng thể. Một lệnh dài không ghi log có thể gặp giới hạn này dù project timeout được đặt nhiều giờ.

Khi một công việc cần chạy lâu, hãy để script phát ra tiến độ có ý nghĩa, ví dụ giai đoạn đang xử lý, số mục đã hoàn thành hoặc trạng thái chờ từ hệ thống bên ngoài. Tránh in dữ liệu nhạy cảm hoặc tạo log vô nghĩa chỉ để giữ job sống.

Hai giới hạn này không thay thế project timeout, runner maximum timeout hoặc job timeout. Chúng xử lý các tình huống queue bị bỏ quên và job không có hoạt động quan sát được.

## 9. Ví dụ thiết kế timeout cho một pipeline hoàn chỉnh

Giả sử project có pipeline gồm lint, test, build image và deploy. Project timeout được đặt là 60 phút; runner build có maximum timeout 3 giờ; runner deploy có maximum timeout 45 phút.

```yaml
stages:
  - verify
  - test
  - package
  - deploy

lint:
  stage: verify
  image: node:22-alpine
  timeout: 10m
  script:
    - npm ci
    - npm run lint

unit_tests:
  stage: test
  image: node:22-alpine
  timeout: 40m
  script:
    - npm ci
    - npm test

build_image:
  stage: package
  image: docker:27.5.1-cli
  tags:
    - long-build
  timeout: 2h
  variables:
    RUNNER_SCRIPT_TIMEOUT: 1h 45m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 5m
  script:
    - ./scripts/build-image.sh
  after_script:
    - ./scripts/save-build-diagnostics.sh
  artifacts:
    when: on_failure
    paths:
      - build/logs/
    expire_in: 1 week

deploy_staging:
  stage: deploy
  image: alpine:3.21
  tags:
    - deploy
  timeout: 30m
  script:
    - ./scripts/deploy-staging.sh
```

Kết quả:

| Job | Timeout job/project | Runner maximum | Timeout hiệu lực |
|---|---:|---:|---:|
| lint | 10 phút | Không giới hạn riêng | 10 phút |
| unit_tests | 40 phút | Không giới hạn riêng | 40 phút |
| build_image | 2 giờ | 3 giờ | 2 giờ |
| deploy_staging | 30 phút | 45 phút | 30 phút |

Nếu runner build chỉ có maximum timeout 90 phút, build_image sẽ bị giới hạn ở 90 phút dù YAML yêu cầu 2 giờ. Nếu deploy job không khai báo timeout, nó sẽ dùng project timeout 60 phút nhưng runner deploy chỉ cho tối đa 45 phút, nên thời gian hiệu lực là 45 phút.

Cấu hình này thể hiện cách đặt giới hạn sát với loại công việc. Job lint kết thúc nhanh, unit test có khoảng dự phòng, build được cấp thời gian dài hơn và deploy có giới hạn phù hợp với runner triển khai.

## 10. Cách chọn timeout hợp lý

Một timeout tốt cần dựa trên dữ liệu vận hành thay vì chọn một con số tùy ý.

Quy trình đề xuất:

1. **Đo thời gian chạy bình thường.** Thu thập thời lượng job qua nhiều lần chạy, bao gồm cả ngày tải cao.
2. **Xác định biến động.** Kiểm tra khi cache miss, tải dependency, build cold hoặc chạy integration test.
3. **Đặt khoảng dự phòng.** Chọn timeout cao hơn thời lượng thông thường đủ để hấp thụ biến động có thể dự đoán.
4. **Xác định giới hạn runner.** Kiểm tra runner nào nhận job và maximum timeout của từng runner.
5. **Chừa thời gian hậu xử lý.** Dành thời gian cho after_script, upload artifact, cache và log.
6. **Theo dõi job thường xuyên chạm giới hạn.** Điều tra nguyên nhân chậm trước khi tăng timeout liên tục.
7. **Rà soát định kỳ.** Điều chỉnh khi codebase, bộ test hoặc tài nguyên runner thay đổi.

Không nên dùng timeout dài để che giấu deadlock, retry vô hạn, network không phản hồi hoặc lệnh chờ không có giới hạn. Các lệnh gọi dịch vụ bên ngoài cũng nên có timeout riêng ở cấp công cụ, để script có thể xử lý lỗi trước khi job bị GitLab dừng.

## 11. Chẩn đoán lỗi timeout thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Job luôn dừng sau 60 phút | Project timeout vẫn ở giá trị mặc định | Kiểm tra Settings → CI/CD → General pipelines |
| Job có timeout: 2h nhưng dừng sau 45 phút | Runner maximum timeout là 45 phút | Kiểm tra Maximum job timeout của runner nhận job |
| YAML yêu cầu lâu hơn project nhưng job không chạy đủ | Runner có trần thấp hơn hoặc job dùng runner khác | Kiểm tra runner tag, runner được gán và maximum timeout |
| Job pending rồi bị loại | Runner offline, tag không khớp hoặc hết capacity | Kiểm tra trạng thái runner, tags, concurrency và queue |
| Job bị dừng dù timeout còn nhiều | Không có log output trong một giờ | Kiểm tra lệnh đang chờ và khả năng ghi tiến độ |
| Artifact không được upload sau timeout | Job hết toàn bộ timeout trước bước upload | Giảm RUNNER_SCRIPT_TIMEOUT và chừa thời gian cuối job |
| after_script không chạy | Job timeout tổng thể trước khi phần này bắt đầu | Đặt RUNNER_SCRIPT_TIMEOUT và RUNNER_AFTER_SCRIPT_TIMEOUT phù hợp |
| Clone repository thất bại do quá chậm | Giai đoạn lấy source dùng hết timeout | Kiểm tra mạng, submodule, Git depth và get_sources_timeout |
| Runner không khởi tạo môi trường kịp | Executor/pod/container chuẩn bị quá lâu | Kiểm tra log runner và prepare_timeout |
| Job thường xuyên vừa chạm timeout | Timeout quá sát hoặc tác vụ thực sự bị chậm | So sánh thời lượng, cache, tải runner và log từng bước |

Khi điều tra, xem thời điểm job chuyển sang running, log cuối cùng, runner đã nhận job và các bước đang thực thi. Phân biệt rõ job bị server timeout, runner maximum timeout, script timeout hay lỗi do không có output. Tăng timeout chỉ khi thời lượng công việc hợp lý và các giới hạn ở project/runner được đặt tương ứng.

## 12. Bài thực hành: cấu hình và kiểm tra timeout

Thực hiện trong project thử nghiệm hoặc trên nhánh riêng. Không thay đổi timeout của runner production nếu chưa được người quản trị cho phép.

**Bước 1 — Ghi nhận cấu hình hiện tại.**

Mở Settings → CI/CD → General pipelines và ghi lại project timeout. Kiểm tra các runner có thể nhận job, tag của chúng và maximum job timeout.

**Bước 2 — Thử project timeout.**

Tạo job không có timeout và chạy một lệnh mất khoảng thời gian ngắn. Đổi project timeout trong project thử nghiệm và quan sát giá trị mặc định mới.

**Bước 3 — Thử timeout riêng của job.**

Tạo hai job, một job không khai báo timeout và một job có timeout: 15m. So sánh giới hạn của chúng khi project timeout được đặt thấp hơn.

**Bước 4 — Thử runner maximum timeout.**

Trên runner thử nghiệm, đặt maximum timeout thấp hơn job timeout. Chạy job dài và xác nhận runner maximum là trần thực tế. Sau đó bỏ maximum timeout để quan sát job dùng timeout project/job.

**Bước 5 — Thử script timeout.**

Tạo job có timeout: 10m, RUNNER_SCRIPT_TIMEOUT: 5m và RUNNER_AFTER_SCRIPT_TIMEOUT: 2m. Dùng một lệnh chờ có giới hạn trong môi trường thử nghiệm, rồi ghi nhận cách after_script được thực thi.

**Bước 6 — Kiểm tra artifact sau khi script timeout.**

Tạo một file log trước khi script kết thúc. Đặt artifacts:when: on_failure và xác nhận artifact được upload khi job thất bại do script timeout, nếu còn thời gian upload.

**Bước 7 — Phân biệt pending với running timeout.**

Tạo một job dùng tag không có runner để quan sát trạng thái pending. So sánh trạng thái này với một job đã được runner nhận nhưng chạy quá thời gian.

**Bước 8 — Viết chính sách timeout cho project.**

Đề xuất project timeout mặc định, maximum timeout của runner và timeout cho lint, test, build, deploy. Giải thích thời gian dự phòng dành cho cleanup và artifact.

Khi hoàn thành, người học cần giải thích được:

1. Project timeout khác runner maximum timeout ở điểm nào?
2. Job-level timeout có thể dài hơn project timeout trong trường hợp nào?
3. Nếu job timeout dài hơn maximum timeout của runner thì thời gian hiệu lực là bao lâu?
4. Vì sao nên giới hạn script trước khi hết timeout tổng thể?
5. RUNNER_AFTER_SCRIPT_TIMEOUT có vai trò gì?
6. Job pending lâu và job chạy không có log output khác nhau như thế nào?
7. Khi nào cần prepare_timeout hoặc get_sources_timeout?
8. Vì sao không nên tăng timeout chỉ để che giấu một job bị treo?

## 13. Nguyên tắc thiết kế

Dùng project timeout làm mặc định hợp lý cho phần lớn job. Đặt runner maximum timeout để bảo vệ tài nguyên và thực thi chính sách của runner. Dùng job-level timeout cho công việc cần thời lượng khác biệt, đồng thời bảo đảm runner nhận job có trần phù hợp.

Với job dài, giới hạn script sớm hơn timeout tổng thể để còn thời gian chạy after_script, upload artifact và cache. Theo dõi log output, queue, thời gian chuẩn bị executor và thời gian lấy source để tìm đúng nguyên nhân. Timeout nên là giới hạn vận hành có chủ đích, gắn với loại công việc và dữ liệu thực tế của pipeline.

## 14. Kết luận

GitLab có ba cấp timeout chính: project cung cấp giá trị mặc định, job có thể ghi đè cho từng công việc, và runner đặt maximum job timeout làm trần. Thời gian hiệu lực của job là giá trị nhỏ hơn giữa timeout job/project và giới hạn runner nếu runner có cấu hình giới hạn.

RUNNER_SCRIPT_TIMEOUT và RUNNER_AFTER_SCRIPT_TIMEOUT kiểm soát thời gian của các bước script riêng, giúp giữ thời gian cho cleanup và upload artifact. prepare_timeout và get_sources_timeout kiểm soát các giai đoạn chuẩn bị/tải source trên phiên bản Runner hỗ trợ. Hiểu rõ các lớp này giúp job chạy đủ lâu khi cần, dừng đúng lúc khi bị treo và không chiếm tài nguyên runner quá mức.

## Tài liệu tham khảo

- [GitLab Docs: Customize pipeline configuration — Set a limit for how long jobs can run](https://docs.gitlab.com/ci/pipelines/settings/#set-a-limit-for-how-long-jobs-can-run)
- [GitLab Docs: Configuring runners — Maximum job timeout and script timeouts](https://docs.gitlab.com/ci/runners/configure_runners/)
- [GitLab Docs: CI/CD YAML syntax reference — timeout](https://docs.gitlab.com/ci/yaml/#timeout)
- [GitLab Docs: Runners API](https://docs.gitlab.com/api/runners/)
- [GitLab Runner Docs: Advanced configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)

