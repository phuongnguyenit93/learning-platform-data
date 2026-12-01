# Tên môi trường tĩnh và môi trường động

Trong GitLab CI/CD, một job có thể khai báo môi trường mà nó triển khai tới. Tên môi trường giúp GitLab ghi nhận lịch sử deployment, trạng thái, URL và liên kết tới các job liên quan. Khi mọi lần phát hành đều đi tới một môi trường cố định như `staging` hoặc `production`, ta dùng tên môi trường tĩnh. Khi mỗi merge request hoặc branch cần một môi trường xem trước riêng, ta dùng tên môi trường động được tạo từ biến CI/CD.

Bài học thuộc chương **Môi trường triển khai** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào cách đặt tên môi trường tĩnh và động, chọn định danh ổn định, gắn URL và quản lý vòng đời môi trường xem trước.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vai trò của environment trong GitLab CI/CD.
- Phân biệt môi trường tĩnh và môi trường động.
- Khai báo `environment:name`, `url` và `deployment_tier`.
- Dùng biến predefined để tạo tên môi trường theo branch hoặc merge request.
- Chọn tên ổn định, tránh trùng lặp do slug và nhiều pipeline chạy đồng thời.
- Tạo review app và cập nhật URL bằng dotenv report.
- Cấu hình job dừng môi trường với `on_stop` và `action: stop`.
- Tự động dọn môi trường động bằng `auto_stop_in` và kiểm soát quyền truy cập.

## 1. Environment trong GitLab là gì?

Environment là bản ghi trong GitLab đại diện cho một nơi ứng dụng được triển khai, ví dụ development, testing, staging hoặc production. Job khai báo `environment` để GitLab liên kết lần chạy với môi trường đó và ghi nhận thông tin deployment.

Ví dụ đơn giản:

```yaml
deploy_staging:
  stage: deploy
  script:
    - ./ci/deploy-staging.sh
  environment:
    name: staging
    url: https://staging.example.com
```

Khi job chạy, GitLab ghi nhận deployment tới environment `staging`. Người dùng có thể xem lịch sử deployment và mở URL đã khai báo từ giao diện Environments.

Environment là đối tượng quản lý trong GitLab; khai báo tên environment không tự tạo máy chủ, namespace Kubernetes, database hay tài nguyên cloud. Script hoặc công cụ triển khai trong job mới thực hiện việc tạo/cập nhật hạ tầng thực tế. GitLab lưu quan hệ giữa job, commit và environment để theo dõi hoạt động đó.

## 2. Môi trường tĩnh

Môi trường tĩnh có tên cố định, được dùng lại qua nhiều pipeline và nhiều lần triển khai. Các tên thường gặp:

- `development`
- `testing`
- `staging`
- `production`

Ví dụ:

```yaml
stages:
  - deploy

deploy_staging:
  stage: deploy
  script:
    - ./ci/deploy.sh staging
  environment:
    name: staging
    url: https://staging.example.com
    deployment_tier: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_production:
  stage: deploy
  script:
    - ./ci/deploy.sh production
  environment:
    name: production
    url: https://app.example.com
    deployment_tier: production
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
      allow_failure: false
```

Mỗi lần job `deploy_staging` chạy, GitLab tiếp tục ghi deployment vào cùng environment `staging`. Tương tự, các lần phát hành production dùng lại environment `production`.

Môi trường tĩnh phù hợp khi:

- Có một staging chung cho nhóm kiểm thử.
- Production là môi trường đích ổn định của sản phẩm.
- Nhiều pipeline phát hành tới cùng một môi trường có quy trình tuần tự hóa.
- Cần lịch sử deployment liên tục để xem phiên bản hiện tại và các lần phát hành trước.

Tên tĩnh nên ngắn, có ý nghĩa và nhất quán giữa các project. Tránh tạo các biến thể không cần thiết như `prod`, `production-env`, `live` cho cùng một môi trường vì chúng có thể tạo các environment record riêng biệt.

## 3. Môi trường động

Môi trường động có tên được tạo từ biến CI/CD khi pipeline chạy. Thay vì mọi merge request cùng triển khai vào `staging`, mỗi MR có thể có một review app riêng để contributor, tester và reviewer kiểm tra thay đổi độc lập.

Ví dụ tên environment theo source branch:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    url: https://$CI_COMMIT_REF_SLUG.review.example.com
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Nếu source branch là `feature/new-checkout`, GitLab tạo environment có tên tương tự `review/feature-new-checkout`. Giá trị slug đã được chuẩn hóa để phù hợp với tên ref/URL; nó không nhất thiết giữ nguyên chính xác tên branch ban đầu.

Môi trường động phù hợp với:

- Review app cho mỗi merge request.
- Preview environment cho từng branch.
- Môi trường kiểm thử tạm theo phiên bản hoặc commit.
- Môi trường demo tách biệt cho từng nhóm công việc.

Job khai báo environment name động sẽ tạo hoặc cập nhật environment tương ứng khi job triển khai được thực thi. Nếu nhiều pipeline dùng cùng một tên, chúng cùng cập nhật một environment record và có thể cùng tác động tới một hạ tầng đích nếu script deploy không phân tách tài nguyên.

## 4. Chọn biến để tạo tên môi trường

GitLab cung cấp các biến predefined hữu ích để đặt tên environment:

| Biến | Giá trị đại diện | Cách dùng |
| --- | --- | --- |
| `CI_COMMIT_REF_NAME` | Tên branch hoặc tag đang được build | Dùng khi cần tên ref gốc, nhưng có thể chứa dấu `/` |
| `CI_COMMIT_REF_SLUG` | Tên ref đã chuẩn hóa thành slug | Phù hợp làm một phần của environment name hoặc hostname |
| `CI_MERGE_REQUEST_IID` | Số thứ tự merge request trong project | Định danh review app theo MR |
| `CI_COMMIT_SHORT_SHA` | Một phần ngắn của commit SHA | Phân biệt bản preview theo commit nếu thật sự cần mỗi commit một environment |
| `CI_PROJECT_PATH_SLUG` | Đường dẫn project đã chuẩn hóa | Hữu ích khi tên cần thể hiện project trong hệ thống ngoài GitLab |
| `CI_ENVIRONMENT_NAME` | Tên environment của job hiện tại | Dùng trong script sau khi environment được khai báo |
| `CI_ENVIRONMENT_SLUG` | Tên environment đã chuẩn hóa thành slug | Dùng cho hệ thống cần định danh ngắn, phù hợp hostname hoặc resource name |
| `CI_ENVIRONMENT_URL` | URL được liên kết với environment | Dùng trong script hoặc log để tham chiếu URL đã cấu hình |

### Dùng branch slug

```yaml
environment:
  name: review/$CI_COMMIT_REF_SLUG
```

Cách này hữu ích khi mỗi branch cần một preview riêng và mọi commit mới trên cùng branch sẽ cập nhật cùng preview.

### Dùng merge request IID

```yaml
environment:
  name: review/$CI_MERGE_REQUEST_IID
```

IID ổn định trong vòng đời MR và thường phù hợp hơn nếu mỗi MR chỉ cần một review app được cập nhật sau mỗi lần push. IID chỉ duy nhất trong phạm vi project; GitLab quản lý environment theo project nên đây thường là định danh đủ dùng cho review app của project đó.

### Kết hợp tên dịch vụ và MR IID

Nếu một project có nhiều service hoặc child pipeline cùng tạo review environment, thêm thành phần service để tránh các job cùng ghi vào một environment:

```yaml
environment:
  name: review/api/$CI_MERGE_REQUEST_IID
```

Ví dụ service web có thể dùng `review/web/$CI_MERGE_REQUEST_IID`. Cùng một MR khi đó có thể có preview API và preview Web riêng.

## 5. Chọn định danh ổn định và tránh trùng tên

Tên môi trường động là một phần của định danh deployment. Nếu thay đổi tên giữa các pipeline, GitLab có thể tạo nhiều environment record cho cùng một ứng dụng và gây khó khăn khi dọn dẹp.

Một số lưu ý:

- Dùng `CI_MERGE_REQUEST_IID` nếu muốn một môi trường ổn định trong suốt vòng đời MR.
- Dùng `CI_COMMIT_REF_SLUG` nếu môi trường gắn với branch và branch slug đủ phân biệt trong project.
- Chỉ dùng `CI_COMMIT_SHORT_SHA` nếu thật sự muốn mỗi commit có preview riêng; cần có chính sách dọn các environment cũ.
- Không dùng tiêu đề MR vì tiêu đề có thể thay đổi và chứa ký tự không phù hợp.
- Không nối raw branch name vào hostname hoặc resource name mà không chuẩn hóa.
- Nếu nhiều service cùng triển khai, thêm service/component vào tên để tránh va chạm.
- Không đặt token, username, customer data hoặc thông tin nhạy cảm trong environment name.

`CI_COMMIT_REF_SLUG` và `CI_ENVIRONMENT_SLUG` là giá trị đã chuẩn hóa; slug có thể bị giới hạn độ dài và các branch khác nhau có thể tạo slug giống nhau. Khi cần uniqueness, hãy kết hợp với IID hoặc thành phần định danh khác thay vì chỉ dựa vào slug.

## 6. Phân cấp tên environment

GitLab hỗ trợ tên environment có dấu `/` để tổ chức theo nhóm. Ví dụ:

```text
development
staging
production
review/42
review/43
review/api/42
review/web/42
```

Nhóm tên có tiền tố `review/` giúp phân biệt preview environment với môi trường lâu dài. Cấu trúc phân cấp cũng hữu ích khi một sản phẩm có nhiều thành phần hoặc nhiều vùng triển khai.

Nên chọn một quy ước nhất quán:

| Loại môi trường | Quy ước tên ví dụ |
| --- | --- |
| Phát triển chung | `development` |
| Kiểm thử tích hợp | `testing` |
| Tiền phát hành | `staging` |
| Sản xuất | `production` |
| Review app theo MR | `review/$CI_MERGE_REQUEST_IID` |
| Review app theo service và MR | `review/api/$CI_MERGE_REQUEST_IID` |
| Preview theo branch | `preview/$CI_COMMIT_REF_SLUG` |

Không tạo một environment riêng cho mỗi job nếu chúng cùng triển khai một môi trường thực tế. Tên nên phản ánh nơi ứng dụng chạy, không phản ánh tên bước CI như `build-job-1` hoặc `test-job-2`.

## 7. Phân loại môi trường bằng `deployment_tier`

`deployment_tier` cho GitLab biết loại môi trường mà job đang triển khai tới. Các giá trị chuẩn thường dùng gồm `production`, `staging`, `testing`, `development` và `other`.

Ví dụ:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    deployment_tier: development
```

Tên environment và tier phục vụ hai mục đích khác nhau:

- `name` xác định environment cụ thể, ví dụ `review/42`.
- `deployment_tier` phân loại môi trường theo vai trò, ví dụ `development`.

Nhiều review environment có tên khác nhau vẫn có thể dùng cùng tier `development`. Tương tự, nhiều environment staging ở các vùng khác nhau có thể dùng tier `staging`. Không dùng tier thay cho tên định danh.

## 8. Gắn URL cho môi trường

Thuộc tính `environment:url` lưu địa chỉ có thể mở từ giao diện GitLab. Với môi trường tĩnh, URL thường cố định:

```yaml
deploy_staging:
  script:
    - ./ci/deploy-staging.sh
  environment:
    name: staging
    url: https://staging.example.com
```

Với môi trường động, URL có thể được tạo trong lúc deploy. Nếu hostname phụ thuộc tài nguyên mà script vừa tạo, dùng dotenv report để cập nhật URL sau khi job hoàn tất.

Ví dụ:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh
    - ./ci/get-review-url.sh > review-url.txt
    - printf 'DYNAMIC_ENVIRONMENT_URL=%s\n' "$(cat review-url.txt)" > deploy.env
  artifacts:
    reports:
      dotenv: deploy.env
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: $DYNAMIC_ENVIRONMENT_URL
    deployment_tier: development
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

GitLab đọc biến từ dotenv report sau khi job hoàn tất và cập nhật URL của environment. `environment:name` cần được xác định khi GitLab tạo pipeline; không thể dựa vào một biến chỉ được tạo bên trong script để đổi tên environment của chính job đó.

Giá trị URL phải là URL hợp lệ và không nên chứa credential. Không ghi token vào query string hoặc URL vì địa chỉ có thể xuất hiện trong giao diện và log.

## 9. Tạo review app với môi trường động

Review app là một instance ứng dụng tạm thời dành cho một merge request hoặc branch. Mỗi lần contributor push commit mới, pipeline có thể cập nhật review app hiện tại để reviewer xem thay đổi mới nhất.

Ví dụ triển khai theo MR IID:

```yaml
stages:
  - build
  - deploy

build_review:
  stage: build
  script:
    - ./ci/build-review.sh
  artifacts:
    paths:
      - dist/
    expire_in: 3 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

deploy_review:
  stage: deploy
  needs:
    - job: build_review
      artifacts: true
  script:
    - ./ci/deploy-review.sh "dist/" "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: https://mr-$CI_MERGE_REQUEST_IID.review.example.com
    deployment_tier: development
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Khi MR `42` được cập nhật nhiều lần, các pipeline tiếp theo dùng lại environment `review/42` và cập nhật review app tương ứng. Điều này tránh tạo một environment mới cho mỗi commit.

Trong môi trường thật, script deploy cần dùng cùng quy ước định danh với environment name. Ví dụ, namespace Kubernetes hoặc cloud resource có thể mang nhãn `mr-42`. Nếu tên trong GitLab là `review/42` nhưng script tạo namespace `review-<branch>`, cần bảo đảm có mapping rõ ràng để stop/cleanup tìm đúng tài nguyên.

## 10. Dừng môi trường động bằng `on_stop`

Review app thường cần được dọn khi MR đóng hoặc khi người dùng chủ động dừng môi trường. Khai báo `on_stop` trên job triển khai để liên kết với job chịu trách nhiệm dừng environment.

Ví dụ:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: https://mr-$CI_MERGE_REQUEST_IID.review.example.com
    on_stop: stop_review
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stop_review:
  stage: deploy
  script:
    - ./ci/stop-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    action: stop
  when: manual
  allow_failure: true
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Các điểm cần khớp:

- `on_stop: stop_review` tham chiếu đúng tên job dừng môi trường.
- Job dừng khai báo cùng `environment:name` với job triển khai.
- `action: stop` đánh dấu job là hành động dừng environment.
- Stop job cần được tạo trong pipeline có deploy job tương ứng; vì vậy rules của hai job cần tương thích.
- Stop job phải nằm ở cùng stage hoặc stage sau job triển khai để GitLab có thể thực thi theo luồng pipeline.

`when: manual` cho phép người có quyền dừng review app từ giao diện. `allow_failure: true` làm bước dừng thủ công không chặn pipeline triển khai. Với chính sách cleanup bắt buộc, cần chọn trạng thái job và quy trình phù hợp thay vì mặc định để bước dọn dẹp tùy chọn.

Job stop phải thực sự xóa hoặc tắt tài nguyên do script triển khai tạo ra. `action: stop` cập nhật trạng thái environment trong GitLab; nó không tự xóa namespace, VM, DNS hoặc cloud resource.

## 11. Tự động dừng môi trường động bằng `auto_stop_in`

`auto_stop_in` đặt thời gian tồn tại trước khi GitLab tự động yêu cầu dừng environment. Điều này giúp tránh review app bị bỏ quên và tiếp tục tiêu thụ tài nguyên.

Ví dụ:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: https://mr-$CI_MERGE_REQUEST_IID.review.example.com
    on_stop: stop_review
    auto_stop_in: 3 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stop_review:
  stage: deploy
  script:
    - ./ci/stop-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    action: stop
  when: manual
  allow_failure: true
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Sau khoảng thời gian đã cấu hình, GitLab thực hiện hành động auto-stop theo liên kết `on_stop`. Job stop cần có trong pipeline phù hợp và script cần dọn tài nguyên thật. Hãy kiểm tra hành vi auto-stop trên phiên bản GitLab đang dùng, đặc biệt khi job stop bị loại khỏi pipeline bởi `rules` hoặc pipeline ban đầu đã bị xóa/không còn khả dụng.

Khi environment được triển khai lại, thời hạn auto-stop có thể được tính lại theo lần triển khai mới và cấu hình hiện tại. Do đó, review app đang được cập nhật liên tục sẽ tiếp tục tồn tại; các MR không hoạt động sẽ được dọn sau khoảng thời gian đã chọn.

## 12. Dừng environment khi merge hoặc đóng MR

Review app thường có vòng đời gắn với merge request. Khi MR được merge hoặc đóng, nhóm nên dừng môi trường tương ứng để giải phóng tài nguyên.

Có thể thực hiện theo các cách:

- Người dùng chọn Stop trên trang Environments hoặc chạy manual stop job.
- Cấu hình `on_stop` để GitLab biết job nào dừng environment.
- Dùng `auto_stop_in` làm thời hạn tối đa cho environment tạm.
- Kết hợp quy trình webhook/automation của tổ chức để gọi cleanup khi MR đóng, nếu cần kiểm soát vòng đời chặt hơn.

Đừng giả định chỉ khai báo `on_stop` là hạ tầng sẽ tự bị xóa ngay khi MR đóng trong mọi cấu hình. Hãy kiểm tra cài đặt auto-stop của GitLab, sự tồn tại của stop job trong pipeline và cách project xử lý MR merged/closed. Cơ chế cleanup bên ngoài nên idempotent và có thể chạy lại nếu lần dọn đầu tiên thất bại.

## 13. Phân biệt tên environment, URL và hạ tầng thực tế

Ba khái niệm này liên quan nhưng không đồng nhất:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Environment name | Định danh bản ghi deployment trong GitLab | `review/42` |
| Environment URL | Địa chỉ để người dùng mở ứng dụng | `https://mr-42.review.example.com` |
| Infrastructure resource | Nơi ứng dụng thực sự chạy | Kubernetes namespace `mr-42`, preview app hoặc VM |

Có thể đổi URL mà không đổi tên environment; có thể giữ tên environment ổn định trong khi script cập nhật image/version bên trong namespace. Cần bảo đảm script deploy, stop và monitoring dùng cùng một mapping định danh.

GitLab không xác minh rằng URL đang trỏ tới ứng dụng khỏe mạnh. Nếu cần kiểm tra, thêm health check job hoặc monitoring sau deploy. Environment URL chỉ là liên kết được lưu và hiển thị.

## 14. Environment scope và quyền truy cập

Tên environment còn có thể được dùng làm phạm vi áp dụng CI/CD variables. Ví dụ, variable `STAGING_API_TOKEN` có environment scope `staging`, còn biến dành cho review app có scope `review/*` nếu instance hỗ trợ pattern phù hợp.

Nguyên tắc:

- Chỉ cung cấp credential cho đúng environment cần sử dụng.
- Dùng protected variables cho môi trường production và bảo vệ nhánh/tag phát hành.
- Không cấp production token cho job triển khai review app.
- Đặt scope khớp với quy ước tên environment; thay đổi tên có thể làm biến không còn được cung cấp như mong đợi.
- Kiểm tra job có nhận đúng variable mà không in giá trị ra log.

Protected environments có thể giới hạn ai được phép deploy tới production. Điều này độc lập với việc environment có tên tĩnh hay động. Một tên `production` không tự động được bảo vệ nếu project chưa cấu hình protected environment và quyền triển khai.

## 15. So sánh môi trường tĩnh và động

| Tiêu chí | Môi trường tĩnh | Môi trường động |
| --- | --- | --- |
| Tên | Cố định như `staging`, `production` | Tạo từ branch, MR IID hoặc định danh khác |
| Số lượng | Thường ít và tồn tại lâu dài | Có thể nhiều, thay đổi theo MR/branch |
| Lịch sử | Nhiều lần deployment nối tiếp trong cùng environment | Mỗi preview có lịch sử riêng |
| Hạ tầng | Thường dùng tài nguyên ổn định/chung | Thường tạo namespace hoặc instance tạm riêng |
| Vòng đời | Quản lý dài hạn, theo vận hành sản phẩm | Cần stop/auto-stop/cleanup |
| Quyền | Có thể áp dụng protected environment rõ ràng | Thường cần giới hạn theo project/MR và scope credential |
| Ví dụ | `staging`, `production` | `review/42`, `preview/feature-new-api` |

Một dự án có thể dùng cả hai: staging/production là môi trường tĩnh, còn mỗi MR có một review environment động.

## 16. Các lỗi thường gặp khi đặt tên môi trường

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| Xuất hiện nhiều environment gần giống nhau | Dùng nhiều quy ước tên cho cùng một đích | Chuẩn hóa `environment:name` và migration các job cũ |
| Hai MR cập nhật cùng review app | Tên chỉ dựa vào branch slug bị trùng hoặc dùng tên cố định | Dùng MR IID và thêm service prefix khi cần |
| URL environment rỗng | URL phụ thuộc giá trị chỉ có sau deploy nhưng chưa dùng dotenv report | Xuất biến URL bằng dotenv artifact và khai báo `environment:url` |
| Stop job không dừng đúng môi trường | `environment:name` của stop job khác deploy job | Dùng cùng biểu thức tên và cùng quy ước resource ID |
| Environment không tự dừng | Thiếu `on_stop`, stop job không tồn tại hoặc bị rules loại | Kiểm tra liên kết on_stop, rules và `auto_stop_in` |
| Tài nguyên cloud vẫn tồn tại sau khi environment stopped | Stop job chỉ cập nhật trạng thái GitLab, script chưa xóa hạ tầng | Bổ sung lệnh cleanup và kiểm tra kết quả thực tế |
| CI/CD variable không được cấp | Environment scope không khớp tên mới | Kiểm tra scope và quy ước tên environment |
| Slug/hostname bị trùng | Slug bị chuẩn hóa hoặc rút gọn | Thêm IID hoặc định danh duy nhất khác |
| Production deploy không bị hạn chế | Chưa cấu hình protected environment/branch | Thiết lập quyền deploy và protected refs trong project |

## 17. Quy trình thiết kế naming và lifecycle

Khi thiết kế environment cho một project, hãy thực hiện theo trình tự:

1. Liệt kê các đích triển khai thật: development, testing, staging, production và preview.
2. Chọn tên tĩnh cho môi trường dùng chung, tên động cho môi trường cần tách biệt theo MR/branch.
3. Chọn định danh ổn định: MR IID cho review app hoặc branch slug cho preview theo branch.
4. Thêm service/component vào tên nếu nhiều ứng dụng có thể tạo environment song song.
5. Khai báo `deployment_tier` để phân loại vai trò môi trường.
6. Khai báo URL cố định hoặc tạo URL động bằng dotenv report.
7. Với môi trường tạm, khai báo `on_stop`, `action: stop` và `auto_stop_in`.
8. Bảo đảm stop job dùng cùng environment name và được tạo bởi rules phù hợp.
9. Kiểm tra environment scope, protected environment và quyền truy cập credential.
10. Thử deploy, cập nhật, stop thủ công và auto-stop trong project sandbox.
11. Xác nhận cả GitLab environment record lẫn hạ tầng thực tế đã được dọn đúng.

## Checklist hoàn thành

- [ ] Giải thích được environment là bản ghi theo dõi deployment trong GitLab.
- [ ] Phân biệt tên môi trường tĩnh với tên môi trường động.
- [ ] Khai báo `environment:name`, `url` và `deployment_tier`.
- [ ] Chọn `CI_COMMIT_REF_SLUG` hoặc `CI_MERGE_REQUEST_IID` phù hợp.
- [ ] Tránh trùng tên khi có nhiều MR hoặc nhiều service.
- [ ] Dùng dotenv report để cập nhật URL được tạo trong lúc deploy.
- [ ] Liên kết stop job bằng `on_stop` và `environment:action: stop`.
- [ ] Cấu hình `auto_stop_in` để giới hạn vòng đời review app.
- [ ] Phân biệt việc GitLab đánh dấu stopped với việc script dọn hạ tầng thật.
- [ ] Kiểm tra environment scope, protected environment và quyền deploy.

Khi chọn tên ổn định cho môi trường dùng chung và tên động có định danh rõ ràng cho review app, GitLab có thể theo dõi từng lần triển khai chính xác hơn, đồng thời giúp nhóm cập nhật và dọn các môi trường tạm theo đúng vòng đời của thay đổi.
