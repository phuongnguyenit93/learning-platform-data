# `environment`: liên kết job với môi trường và địa chỉ ứng dụng

Bài học này thuộc chương **Môi trường triển khai** của module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong GitLab CI/CD, một job có thể thực hiện thao tác triển khai ứng dụng lên staging, production hoặc một review environment tạm thời. Khai báo `environment` liên kết job đó với một môi trường có tên trong GitLab. Thuộc tính `url` gắn địa chỉ ứng dụng để người dùng mở trực tiếp từ trang môi trường hoặc deployment. Nhờ vậy, pipeline thể hiện rõ phiên bản nào được triển khai ở đâu, ai thực hiện, trạng thái deployment ra sao và ứng dụng có thể truy cập tại địa chỉ nào.

Sau bài học, người học có thể khai báo môi trường bằng `environment:name`, gắn URL bằng `environment:url`, phân loại deployment bằng `deployment_tier`, tạo môi trường review động, cập nhật URL sau khi provision, cấu hình job dừng môi trường bằng `on_stop` và `auto_stop_in`, đồng thời quản lý quyền và thứ tự triển khai phù hợp.

## 1. Environment trong GitLab có ý nghĩa gì?

Environment là đối tượng GitLab dùng để theo dõi nơi ứng dụng được triển khai. Một environment có thể đại diện cho môi trường cố định như `staging` hoặc `production`, hay một môi trường tạm thời được tạo riêng cho branch/merge request như `review/feature-search`.

Khi job khai báo `environment`, GitLab có thể liên kết job với environment và ghi nhận deployment theo cấu hình action. Trang Environments trong project giúp xem các môi trường đã khai báo, deployment gần đây và liên kết đến ứng dụng nếu URL được cung cấp.

Ví dụ một job deploy staging:

```yaml
deploy-staging:
  stage: deploy
  script:
    - ./scripts/deploy.sh staging
  environment:
    name: staging
    url: https://staging.example.com
    deployment_tier: staging
```

Trong ví dụ:

- `name: staging` xác định environment mà job triển khai tới.
- `url` là địa chỉ ứng dụng sau khi triển khai; GitLab có thể hiển thị liên kết mở ứng dụng.
- `deployment_tier: staging` phân loại môi trường theo vai trò của nó.
- Vì không khai báo `action`, job dùng hành vi mặc định `start`, tức là job triển khai bắt đầu một deployment cho environment.

```mermaid
flowchart TD
    A[Pipeline tạo deploy job] --> B[environment:name]
    B --> C[Job triển khai ứng dụng]
    C --> D[GitLab ghi nhận deployment]
    C --> E[environment:url]
    E --> F[Liên kết mở ứng dụng]
    C --> G[Dotenv report nếu URL động]
    G --> E
```

Tên environment nên ổn định và có ý nghĩa vận hành. Dùng cùng tên `staging` cho các lần triển khai lên cùng môi trường staging giúp GitLab gom lịch sử vào một environment. Nếu mỗi branch có một môi trường riêng, dùng tên động để chúng không ghi đè trạng thái của nhau.

## 2. `environment:name`: xác định nơi triển khai

`environment:name` là tên environment mà job quản lý. Có thể khai báo tên cố định hoặc tạo tên từ biến CI/CD.

### Môi trường cố định

```yaml
deploy-production:
  stage: deploy
  script:
    - ./scripts/deploy.sh production
  environment:
    name: production
    url: https://app.example.com
    deployment_tier: production
```

Mọi lần chạy job này đều liên kết với environment `production`. GitLab có thể ghi nhận các deployment liên tiếp của cùng môi trường, giúp xem lịch sử phiên bản đã triển khai.

### Môi trường theo branch hoặc merge request

```yaml
deploy-review:
  stage: deploy
  script:
    - ./scripts/deploy-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    url: https://$CI_COMMIT_REF_SLUG.review.example.com
    deployment_tier: testing
```

`CI_COMMIT_REF_SLUG` tạo phần tên an toàn từ branch/ref, thường dùng để xây dựng tên environment và hostname. Ví dụ branch `feature/search-page` có thể tạo environment `review/feature-search-page` và URL tương ứng. Hãy bảo đảm quy tắc hostname và nền tảng triển khai chấp nhận giá trị slug được tạo.

### Chọn định danh phù hợp

| Mục tiêu | Tên environment gợi ý | Lý do |
| --- | --- | --- |
| Môi trường tích hợp dùng chung | `staging` | Nhiều lần deploy cập nhật cùng một môi trường |
| Môi trường production | `production` | Tên ổn định, dễ áp dụng quyền và approval |
| Review app theo branch | `review/$CI_COMMIT_REF_SLUG` | Mỗi branch có một môi trường riêng |
| Review app theo merge request | `review/$CI_MERGE_REQUEST_IID` | Dễ gắn môi trường với số MR và dọn theo MR |
| Môi trường kiểm thử theo pipeline | `test/$CI_PIPELINE_ID` | Mỗi pipeline có một môi trường độc lập |

Không tạo tên environment ngẫu nhiên nếu mục tiêu là theo dõi lâu dài một môi trường cố định. Ngược lại, không dùng một tên `review` chung cho tất cả merge request nếu các ứng dụng cần chạy đồng thời; chúng có thể ghi đè deployment và URL của nhau.

## 3. `environment:url`: gắn địa chỉ ứng dụng

`environment:url` cung cấp URL của ứng dụng đã triển khai. GitLab có thể hiển thị liên kết này trên trang environment hoặc thông tin deployment, giúp developer, reviewer và QA mở ứng dụng mà không phải tìm URL trong log.

URL có thể là giá trị tĩnh:

```yaml
deploy-staging:
  stage: deploy
  script:
    - ./scripts/deploy.sh staging
  environment:
    name: staging
    url: https://staging.example.com
```

Hoặc được tạo từ biến:

```yaml
deploy-review:
  stage: deploy
  script:
    - ./scripts/deploy-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    url: https://$CI_COMMIT_REF_SLUG.review.example.com
```

Trong trường hợp URL phụ thuộc vào hostname do nền tảng cấp, không nên đoán URL từ tên branch. Hãy lấy địa chỉ thực tế từ lệnh provision hoặc API triển khai rồi cập nhật environment bằng dotenv report.

### URL và tên environment là hai thông tin khác nhau

- `environment:name` là định danh environment trong GitLab.
- `environment:url` là địa chỉ người dùng truy cập ứng dụng.

Hai environment khác nhau có thể trỏ tới các URL khác nhau; một environment cố định có thể giữ cùng tên nhưng URL được cập nhật sau mỗi deployment. Không dùng URL làm tên environment hoặc ngược lại.

URL nên là địa chỉ có thể truy cập từ mạng của người dùng dự kiến. Nếu ứng dụng chỉ có thể mở qua VPN hoặc mạng nội bộ, hãy ghi nhận điều đó trong quy trình vận hành; việc GitLab hiển thị URL không làm cho ứng dụng tự trở nên public.

## 4. URL động được tạo sau khi triển khai

Nhiều nền tảng cấp URL chỉ sau khi tạo ứng dụng, namespace hoặc review environment. GitLab hỗ trợ cập nhật `environment:url` từ biến được xuất trong dotenv report của job deploy.

Ví dụ job triển khai tạo hostname thực tế:

```yaml
deploy-review:
  stage: deploy
  script:
    - DYNAMIC_ENVIRONMENT_URL="$(./scripts/deploy-review.sh)"
    - test -n "$DYNAMIC_ENVIRONMENT_URL"
    - printf 'DYNAMIC_ENVIRONMENT_URL=%s\n' "$DYNAMIC_ENVIRONMENT_URL" > deploy.env
  artifacts:
    reports:
      dotenv: deploy.env
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    url: $DYNAMIC_ENVIRONMENT_URL
    deployment_tier: testing
```

Trong ví dụ, script deploy trả về URL đã provision. Job ghi URL vào file `deploy.env` theo định dạng dotenv, sau đó khai báo file bằng `artifacts:reports:dotenv`. GitLab đọc biến từ report và cập nhật URL của environment sau khi job hoàn tất.

### Định dạng dotenv cần hợp lệ

File dotenv cần có dạng `KEY=value`, mỗi biến trên một dòng:

```text
DYNAMIC_ENVIRONMENT_URL=https://review-1234.example.net
```

Không ghi `export KEY=value`, không dùng cú pháp shell nhiều dòng hoặc command substitution trong file dotenv. Giá trị URL nên được kiểm tra trước khi ghi. Không đưa token, password hoặc dữ liệu bí mật vào dotenv report vì report là artifact được lưu và có thể được job downstream truy cập.

### Biến dotenv có thời điểm khả dụng riêng

Biến do dotenv report tạo ra chỉ có sau khi job producer hoàn tất và GitLab xử lý artifact report. Vì vậy, nó phù hợp để cập nhật URL động của environment sau deployment hoặc truyền dữ liệu cho job downstream. Không dựa vào biến này trong `rules` hoặc để quyết định tạo chính job producer trước khi nó chạy.

Nếu job khác cần URL, hãy khai báo quan hệ `needs` hoặc `dependencies` phù hợp để nhận dotenv report. Không giả định biến được export trong shell của job deploy tự động tồn tại ở job tiếp theo.

## 5. `deployment_tier`: phân loại vai trò môi trường

Tên environment do project tự đặt, vì vậy `test`, `qa`, `preprod` hoặc `live` có thể mang ý nghĩa khác nhau giữa các nhóm. `deployment_tier` cung cấp phân loại chuẩn để GitLab hiểu vai trò của môi trường trong các tính năng và báo cáo liên quan đến deployment.

Các tier thường dùng:

| Tier | Ý nghĩa thường gặp | Ví dụ environment name |
| --- | --- | --- |
| `production` | Môi trường phục vụ người dùng thật | `production`, `live` |
| `staging` | Môi trường gần production để kiểm thử trước phát hành | `staging`, `preprod` |
| `testing` | Môi trường QA, integration hoặc review | `qa`, `review/feature-x` |
| `development` | Môi trường phát triển | `dev`, `development` |
| `other` | Môi trường không thuộc nhóm trên | `sandbox`, `demo` |

Ví dụ một project gọi environment là `live`, nhưng muốn GitLab phân loại nó là production:

```yaml
deploy-live:
  stage: deploy
  script:
    - ./scripts/deploy.sh live
  environment:
    name: live
    url: https://app.example.com
    deployment_tier: production
```

`deployment_tier` không thay thế `environment:name`. Tên dùng để định danh môi trường; tier mô tả vai trò của nó. Chọn tier đúng giúp dữ liệu deployment và các báo cáo liên quan phản ánh đúng môi trường thực tế.

## 6. `environment:action`: phân biệt deploy, prepare và stop

Một job có thể tương tác với environment theo nhiều mục đích. `environment:action` cho GitLab biết job đang thực hiện hành động gì.

| Action | Mục đích | Ví dụ |
| --- | --- | --- |
| `start` | Bắt đầu deployment vào environment; đây là action mặc định | Deploy ứng dụng lên staging |
| `prepare` | Chuẩn bị môi trường mà không tạo deployment mới | Tạo namespace, cấu hình dịch vụ hoặc chuẩn bị dữ liệu |
| `verify` | Thực hiện kiểm tra/xác minh môi trường sau deployment | Smoke test hoặc kiểm tra health |
| `access` | Ghi nhận job truy cập environment | Job thao tác hoặc truy cập môi trường đã triển khai |
| `stop` | Dừng hoặc đóng environment | Xóa review app hoặc namespace tạm |

Ví dụ job chuẩn bị và kiểm tra staging:

```yaml
prepare-staging:
  stage: deploy
  script:
    - ./scripts/prepare-staging.sh
  environment:
    name: staging
    action: prepare

verify-staging:
  stage: verify
  script:
    - ./scripts/smoke-test.sh https://staging.example.com
  environment:
    name: staging
    action: verify
```

Các job `prepare` và `verify` liên kết với environment để thể hiện hoạt động hỗ trợ. Khi muốn ghi nhận một deployment mới, dùng action `start` (hoặc bỏ `action` để dùng mặc định). Không đổi job deploy thành `prepare` chỉ để tránh tạo deployment record; hãy chọn action đúng với công việc thực tế.

## 7. Tạo review environment và liên kết URL

Review environment cho phép reviewer mở một bản ứng dụng riêng được triển khai từ branch hoặc MR. Một tên environment động giúp mỗi MR có thể được kiểm tra độc lập.

Ví dụ dùng URL tĩnh theo slug:

```yaml
deploy-review:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/deploy-review.sh "$CI_COMMIT_REF_SLUG"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: https://$CI_COMMIT_REF_SLUG.review.example.com
    deployment_tier: testing
    on_stop: stop-review
    auto_stop_in: 1 week
```

Trong ví dụ, tên environment dựa trên MR IID để gắn với một merge request; URL dùng ref slug. Hệ thống deploy cần thực sự tạo hostname tương ứng. Nếu hostname do nền tảng cấp động, dùng dotenv report như phần trước.

### Job dừng review environment

```yaml
stop-review:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: manual
      allow_failure: true
  script:
    - ./scripts/stop-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    action: stop
```

`on_stop: stop-review` liên kết environment với job có trách nhiệm dừng nó. Job stop cần khai báo cùng tên environment và `action: stop`. Các điều kiện `rules` của job stop nên tương thích với job deploy để GitLab có thể thêm stop action vào pipeline phù hợp. `when: manual` cho phép người dùng chủ động dừng review app; `allow_failure: true` tránh việc job manual chưa chạy làm pipeline bị coi là thất bại theo cấu hình mặc định.

### `auto_stop_in`: tự động hết hạn review environment

`auto_stop_in` đặt khoảng thời gian sau đó environment được lên lịch dừng, ví dụ `1 day`, `1 week` hoặc `2 hours`:

```yaml
environment:
  name: review/$CI_MERGE_REQUEST_IID
  url: https://review.example.net
  on_stop: stop-review
  auto_stop_in: 1 week
```

Khi có deployment mới vào environment, thời hạn tự dừng có thể được làm mới theo cấu hình. Job stop vẫn cần được định nghĩa để GitLab biết cách dừng tài nguyên thực tế. Nếu chỉ đánh dấu environment là stopped mà script không xóa workload, namespace hoặc tài nguyên cloud, chi phí hạ tầng vẫn có thể tiếp tục phát sinh.

## 8. Environment-scoped variables và secrets

GitLab CI/CD variables có thể được giới hạn theo environment scope. Ví dụ credential staging chỉ được cấp cho job có environment `staging`, còn credential production chỉ cấp cho environment `production`.

| Variable | Environment scope | Mục đích |
| --- | --- | --- |
| `STAGING_DEPLOY_TOKEN` | `staging` | Deploy vào staging |
| `PRODUCTION_DEPLOY_TOKEN` | `production` | Deploy production |
| `REVIEW_DEPLOY_TOKEN` | `review/*` | Provision review environment |

Job cần khai báo environment để GitLab xác định scope phù hợp:

```yaml
deploy-staging:
  stage: deploy
  environment:
    name: staging
  script:
    - ./scripts/deploy.sh --token "$STAGING_DEPLOY_TOKEN"
```

Scope giúp giảm số job có thể nhận credential. Tuy nhiên, nó không thay thế `protected` variables, quyền deploy environment, quyền sửa `.gitlab-ci.yml` hoặc kiểm soát runner. Không cấp token production cho review pipeline chỉ vì job có một environment name.

Environment-scoped variables có một số giới hạn về thời điểm được resolve; không dựa vào chúng để quyết định `rules` hoặc tạo cấu hình pipeline trước khi job được gắn environment. Khi chẩn đoán, chỉ kiểm tra sự hiện diện của biến, không in giá trị secret.

## 9. Giới hạn deployment đồng thời bằng `resource_group`

Hai pipeline có thể cùng deploy vào một environment nếu chúng chạy đồng thời. `resource_group` giúp tuần tự hóa các job dùng chung một tài nguyên:

```yaml
deploy-staging:
  stage: deploy
  resource_group: staging
  environment:
    name: staging
    url: https://staging.example.com
  script:
    - ./scripts/deploy.sh staging
```

Các job có cùng resource group `staging` không chạy đồng thời trên tài nguyên đó. Điều này tránh hai deployment cùng ghi vào một môi trường. Với production, dùng resource group riêng như `production`.

`resource_group` không tự bảo đảm job mới nhất luôn được triển khai trước. Nếu cần thứ tự cụ thể, hãy xem xét process mode của resource group và chính sách bỏ qua commit lỗi thời. Trước khi deploy, có thể kiểm tra commit/ref còn được phép phát hành. Kết hợp resource group với deploy idempotent và rollback strategy để xử lý trường hợp job trước đã thay đổi môi trường nhưng job sau thất bại.

## 10. Bảo vệ môi trường production

Production thường cần kiểm soát quyền chặt hơn staging hoặc review environment. GitLab hỗ trợ protected environments để giới hạn ai được deploy và có thể kết hợp deployment approvals tùy phiên bản/plan/cấu hình project.

Một số nguyên tắc:

- Chỉ protected branch/tag hoặc pipeline phát hành đã được phê duyệt mới có quyền deploy production.
- Dùng protected environment để giới hạn vai trò được phép triển khai.
- Tách credential production khỏi credential staging/review.
- Dùng environment-scoped variables và protected variables với phạm vi nhỏ.
- Bắt buộc approval hoặc manual gate trước deployment nếu quy trình tổ chức yêu cầu.
- Dùng `resource_group: production` để tránh các deployment đồng thời.
- Ghi nhận version, commit SHA, package/image digest và người thực hiện.
- Không chạy deploy production trên runner dùng chung với pipeline untrusted nếu runner có quyền truy cập hạ tầng nhạy cảm.

Ví dụ job production có manual gate:

```yaml
deploy-production:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  allow_failure: false
  resource_group: production
  environment:
    name: production
    url: https://app.example.com
    deployment_tier: production
  script:
    - ./scripts/deploy-production.sh "$CI_COMMIT_TAG"
```

Job chỉ được thêm theo điều kiện protected tag và cần thao tác manual. Protected environment có thể bổ sung quyền người dùng được phép nhấn deploy. `when: manual` và protected environment giải quyết hai lớp khác nhau: một lớp yêu cầu bước xác nhận, lớp kia giới hạn ai có quyền thực hiện.

## 11. Predefined variables liên quan đến environment

Trong job có environment, GitLab cung cấp một số biến hữu ích để script biết mình đang thao tác ở đâu:

| Biến | Ý nghĩa |
| --- | --- |
| `CI_ENVIRONMENT_NAME` | Tên environment được gắn với job |
| `CI_ENVIRONMENT_SLUG` | Dạng slug của tên environment, hữu ích cho hostname hoặc resource name |
| `CI_ENVIRONMENT_URL` | URL của environment theo cấu hình GitLab |
| `CI_ENVIRONMENT_ACTION` | Action của job đối với environment, như start/stop/prepare |
| `CI_DEPLOY_FREEZE` | Cho biết thời điểm pipeline có nằm trong deploy freeze nếu project cấu hình deploy freeze |

Ví dụ log metadata không nhạy cảm:

```yaml
inspect-environment:
  stage: verify
  environment:
    name: staging
    url: https://staging.example.com
    action: verify
  script:
    - echo "Environment: $CI_ENVIRONMENT_NAME"
    - echo "Slug: $CI_ENVIRONMENT_SLUG"
    - echo "URL: $CI_ENVIRONMENT_URL"
    - echo "Action: $CI_ENVIRONMENT_ACTION"
```

Không dùng `env` hoặc `printenv` để dump toàn bộ biến trong job; môi trường có thể chứa credential. Một số biến chỉ có khi job khai báo environment hoặc trong ngữ cảnh phù hợp, vì vậy hãy kiểm tra tên và giá trị có sẵn trước khi dùng trong script.

## 12. Chẩn đoán khi environment hoặc URL không hiển thị đúng

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Job chạy thành công nhưng không có environment | Job không khai báo `environment` hoặc cấu hình action không tạo deployment | Kiểm tra `environment:name` và `environment:action` |
| Deployment xuất hiện dưới environment sai | Tên environment động khác dự kiến hoặc biến slug rỗng | In `CI_ENVIRONMENT_NAME` và kiểm tra biến dùng trong name |
| Không có liên kết mở ứng dụng | Thiếu `environment:url`, URL không hợp lệ hoặc dotenv report không được tạo | Kiểm tra URL và `artifacts:reports:dotenv` |
| URL động vẫn rỗng | Script deploy không xuất URL, file dotenv sai định dạng hoặc job không upload report | Kiểm tra `deploy.env`, log script và artifact report |
| URL hiển thị hostname cũ | Job không cập nhật dotenv hoặc deployment mới chưa hoàn tất | Kiểm tra job deployment gần nhất và giá trị URL được xuất |
| Stop job không xuất hiện | `on_stop` sai tên, stop job bị rules loại hoặc environment name không khớp | Kiểm tra liên kết `on_stop`, rules và cùng tên environment |
| Environment không tự dừng | Thiếu `auto_stop_in`, stop job không hợp lệ hoặc script cleanup lỗi | Kiểm tra thời hạn, stop job và tài nguyên thật trên nền tảng |
| Credential không được cấp | Environment scope không khớp hoặc protected variable không khả dụng ở ref hiện tại | Kiểm tra tên environment, scope và protected ref |
| Hai deployment ghi đè nhau | Thiếu hoặc dùng sai `resource_group` | Chuẩn hóa resource group theo môi trường |
| Job không được phép deploy production | Protected environment, protected ref hoặc quyền người dùng không đáp ứng | Kiểm tra quyền deploy và approval policy |

Quy trình điều tra:

1. Mở job và xác nhận có khai báo environment.
2. Đối chiếu `CI_ENVIRONMENT_NAME`, action và URL với cấu hình mong đợi.
3. Nếu URL động, kiểm tra file dotenv và artifact report của job deploy.
4. Mở trang Environments để xem deployment gần nhất và trạng thái.
5. Nếu stop không hoạt động, kiểm tra `on_stop`, job stop và log cleanup.
6. Nếu secret thiếu, kiểm tra environment scope và trạng thái protected của ref.
7. Nếu deployment tranh chấp, kiểm tra resource group và thứ tự chạy.

## 13. Pipeline mẫu: staging cố định và review app động

Ví dụ tổng hợp:

```yaml
stages:
  - build
  - deploy
  - verify

build-app:
  stage: build
  script:
    - ./scripts/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

deploy-staging:
  stage: deploy
  needs:
    - job: build-app
      artifacts: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  resource_group: staging
  script:
    - ./scripts/deploy-staging.sh dist/
  environment:
    name: staging
    url: https://staging.example.com
    deployment_tier: staging

deploy-review:
  stage: deploy
  needs:
    - job: build-app
      artifacts: true
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  resource_group: review/$CI_MERGE_REQUEST_IID
  script:
    - DYNAMIC_ENVIRONMENT_URL="$(./scripts/deploy-review.sh dist/)"
    - test -n "$DYNAMIC_ENVIRONMENT_URL"
    - printf 'DYNAMIC_ENVIRONMENT_URL=%s\n' "$DYNAMIC_ENVIRONMENT_URL" > deploy.env
  artifacts:
    reports:
      dotenv: deploy.env
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: $DYNAMIC_ENVIRONMENT_URL
    deployment_tier: testing
    on_stop: stop-review
    auto_stop_in: 1 week

stop-review:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: manual
      allow_failure: true
  resource_group: review/$CI_MERGE_REQUEST_IID
  script:
    - ./scripts/stop-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    action: stop

verify-staging:
  stage: verify
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  environment:
    name: staging
    action: verify
  script:
    - ./scripts/smoke-test.sh https://staging.example.com
```

Pipeline này có một staging environment dùng chung và một review environment riêng cho mỗi MR. Staging được cập nhật từ default branch và tuần tự hóa bằng resource group. Review app nhận URL động từ script deploy, gửi qua dotenv report và có job stop thủ công cùng thời hạn tự dừng một tuần. `verify-staging` ghi nhận job xác minh trên environment staging mà không tạo deployment mới.

Trong project thật, kiểm tra các job stop có được đưa vào pipeline cùng với deploy job và rules tương ứng; bảo đảm script trả URL theo định dạng dotenv hợp lệ; đồng thời triển khai cơ chế TTL ở nền tảng để dọn tài nguyên ngay cả khi GitLab không thể chạy stop job.

## 14. Checklist thiết kế environment

- Mỗi job deploy khai báo đúng `environment:name`.
- Environment name ổn định cho staging/production và duy nhất cho review app đồng thời.
- `environment:url` trỏ đến địa chỉ ứng dụng thực tế, không chỉ là URL suy đoán.
- URL động được truyền qua dotenv report và không chứa secrets.
- `deployment_tier` phản ánh đúng vai trò môi trường.
- Job phụ trợ dùng `action: prepare`, `verify` hoặc `access` khi phù hợp; deploy dùng `start` mặc định.
- Review environment có `on_stop`, stop job cùng tên environment và cleanup idempotent.
- `auto_stop_in` phù hợp vòng đời review app; tài nguyên thật có TTL/cleanup.
- Environment-scoped variables và protected variables có phạm vi nhỏ.
- Production dùng protected environment, approval và protected ref theo chính sách.
- `resource_group` ngăn deployment đồng thời vào cùng môi trường.
- Log chỉ hiển thị metadata không nhạy cảm; không dump toàn bộ environment.
- Deployment được gắn với commit, package version hoặc image digest để truy vết.

`environment` kết nối pipeline với nơi ứng dụng đang chạy. `name` cho GitLab biết job đang quản lý môi trường nào; `url` giúp người dùng mở đúng ứng dụng; các thuộc tính như tier, action, stop và auto-stop bổ sung vòng đời vận hành. Khi tên môi trường, URL, quyền và thứ tự deployment được cấu hình nhất quán, GitLab trở thành nơi theo dõi đáng tin cậy cho cả quy trình triển khai lẫn ứng dụng sau triển khai.
