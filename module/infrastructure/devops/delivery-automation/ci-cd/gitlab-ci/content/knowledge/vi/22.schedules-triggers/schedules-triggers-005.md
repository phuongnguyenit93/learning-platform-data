# Kích hoạt từ pipeline khác hoặc hệ thống bên ngoài

GitLab CI/CD có thể nhận yêu cầu chạy pipeline từ nhiều nguồn: một pipeline ở project khác, một hệ thống build như Jenkins, một webhook hoặc một dịch vụ điều phối phát hành. Để chọn đúng cách tích hợp, cần phân biệt **trigger token**, **CI_JOB_TOKEN** và token dùng với Pipelines API. Ba cơ chế đều có thể tạo pipeline nhưng khác nhau về quyền, thời hạn, trạng thái nguồn và cách GitLab liên kết pipeline mới với công việc đã gọi nó.

Trong module thực hành thiết kế pipeline bằng **.gitlab-ci.yml**, việc chọn đúng cơ chế kích hoạt giúp job nhận đúng đầu vào, chạy trên ref dự kiến và giữ được lịch sử truy vết. Bài này tập trung vào pipeline-to-pipeline và hệ thống bên ngoài; lịch chạy định kỳ được cấu hình riêng bằng Pipeline schedules.

## 1. Chọn cơ chế kích hoạt theo nguồn gọi

Không phải mọi yêu cầu chạy pipeline đều cần cùng một loại token:

| Nguồn gọi | Cơ chế phù hợp | CI_PIPELINE_SOURCE | Quan hệ với pipeline gọi |
|---|---|---|---|
| Job trong project A kích hoạt project B bằng trigger:project | Từ khóa trigger trong .gitlab-ci.yml | pipeline | GitLab biểu diễn downstream pipeline trong pipeline graph của A. |
| Job trong project A gọi API để kích hoạt project B | CI_JOB_TOKEN qua Pipeline trigger API | pipeline | Pipeline mới được liên kết với pipeline chứa job gọi API. |
| Jenkins, hệ thống phát hành hoặc máy ngoài GitLab | Pipeline trigger token qua Pipeline trigger API | trigger | Pipeline được tạo trong project đích, không tự liên kết với một upstream pipeline của GitLab. |
| Webhook từ hệ thống khác | Trigger token qua webhook trigger URL | trigger | Payload webhook có thể được đọc trong pipeline qua TRIGGER_PAYLOAD. |
| Dịch vụ cần tạo pipeline và dùng quyền API rộng hơn | Access token qua Pipelines API | api | Pipeline được tạo như một API pipeline; không phải downstream được liên kết bằng CI_JOB_TOKEN. |

Với tích hợp chỉ cần yêu cầu một branch hoặc tag chạy pipeline, **Pipeline trigger token** thường là đủ. Khi một job GitLab gọi project khác và cần giữ quan hệ upstream/downstream, **CI_JOB_TOKEN** là lựa chọn phù hợp hơn. Chỉ dùng access token có API scope khi tích hợp thực sự cần các thao tác API khác ngoài việc kích hoạt pipeline.

## 2. Kích hoạt project khác bằng trigger trong .gitlab-ci.yml

Nếu cả hai project đều dùng GitLab CI/CD, có thể khai báo downstream pipeline ngay trong cấu hình. GitLab tạo một trigger job (bridge job) và khởi chạy pipeline ở project đích.

Ví dụ project ứng dụng kích hoạt pipeline triển khai:

~~~yaml
stages:
  - test
  - deploy

unit_tests:
  stage: test
  script:
    - ./scripts/test.sh

trigger_staging_deploy:
  stage: deploy
  variables:
    RELEASE_COMMIT: "$CI_COMMIT_SHA"
    UPSTREAM_PROJECT: "$CI_PROJECT_PATH"
  trigger:
    project: platform/deployment
    branch: main
    strategy: mirror
    inputs:
      environment: staging
      version: "$CI_COMMIT_SHA"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

Trong ví dụ:

- **project** là đường dẫn đầy đủ của project downstream.
- **branch** chọn branch hoặc tag trong project đích để tạo pipeline.
- **variables** ở cấp trigger job truyền các giá trị CI/CD variables sang downstream.
- **inputs** truyền các tham số có khai báo và kiểm tra kiểu trong cấu hình downstream.
- **strategy: mirror** làm trigger job chờ và phản ánh trạng thái của downstream pipeline. Tùy chọn này được hỗ trợ từ GitLab 18.2; với instance cũ hơn, hãy kiểm tra YAML reference của đúng phiên bản.

Người khởi chạy pipeline upstream phải có quyền tạo pipeline trong project downstream. Nếu không, trigger job thất bại khi GitLab tạo downstream pipeline. Việc thêm project vào job token allowlist không tự cấp quyền tạo pipeline cho người dùng.

### Khai báo inputs ở project downstream

Project platform/deployment có thể khai báo đầu vào trong file .gitlab-ci.yml:

~~~yaml
spec:
  inputs:
    environment:
      type: string
      options:
        - staging
        - production
      default: staging
    version:
      type: string
      description: "Commit SHA hoặc phiên bản image cần triển khai"
---
stages:
  - deploy

deploy_application:
  stage: deploy
  script:
    - ./scripts/deploy.sh "$[[ inputs.environment ]]" "$[[ inputs.version ]]"
  environment:
    name: "$[[ inputs.environment ]]"
~~~

**spec:inputs** định nghĩa tên, kiểu, mô tả, giá trị mặc định và các lựa chọn hợp lệ. GitLab kiểm tra giá trị trước khi tạo pipeline, giúp phát hiện lỗi như gửi **prod** trong khi chỉ chấp nhận **staging** hoặc **production**.

**trigger:inputs** được hỗ trợ từ GitLab 17.11. Nếu project downstream chưa khai báo input tương ứng, không gửi input đó từ upstream. Với tích hợp cần chạy trên nhiều phiên bản GitLab, xác nhận khả năng hỗ trợ **inputs** ở cả project nguồn và project đích.

### Khi nào dùng variables và khi nào dùng inputs?

| Tiêu chí | CI/CD variables | Pipeline inputs |
|---|---|---|
| Mục đích | Truyền giá trị môi trường hoặc tương thích với cấu hình cũ. | Tham số hóa cấu hình pipeline có hợp đồng rõ ràng. |
| Kiểm tra kiểu và lựa chọn | Chủ yếu do script hoặc cấu hình job kiểm tra. | Có type, options, default và validation. |
| Phạm vi | Có thể được dùng bởi nhiều job theo quy tắc kế thừa. | Được tham chiếu tường minh bằng cú pháp input. |
| Độ ưu tiên | Variables được truyền từ upstream có thể ghi đè giá trị cùng tên ở downstream. | Không hoạt động như một biến môi trường thông thường cho đến khi được tham chiếu. |
| Dữ liệu bí mật | Không nên truyền secret theo cách này. | Không dùng input để truyền secret; dùng secret manager hoặc biến bảo vệ ở project đích. |

Với pipeline mới, ưu tiên inputs cho các lựa chọn như môi trường, phiên bản, chế độ kiểm thử hoặc nhóm dịch vụ. Dùng variables khi downstream thực sự cần biến môi trường hoặc cần tương thích với pipeline đã có.

## 3. Tạo Pipeline trigger token cho hệ thống bên ngoài

Pipeline trigger token cho phép một hệ thống bên ngoài yêu cầu project GitLab tạo pipeline cho một branch hoặc tag. Token gắn với project và hoạt động theo quyền truy cập của người tạo token. Người tạo cần role Maintainer hoặc Owner trong project.

### Tạo token trong giao diện GitLab

1. Mở project cần được kích hoạt.
2. Vào **Settings > CI/CD**.
3. Mở phần **Pipeline trigger tokens**.
4. Chọn **Add new token**.
5. Đặt mô tả cho hệ thống gọi, ví dụ **jenkins-release**.
6. Tạo token và sao chép giá trị đầy đủ để lưu vào secret store của hệ thống bên ngoài.

GitLab chỉ cho người tạo xem toàn bộ token; thành viên khác chỉ thấy bốn ký tự đầu. Hãy tạo token riêng cho từng tích hợp để có thể xác định nguồn sử dụng và thu hồi độc lập.

### Gọi API bằng cURL

Endpoint kích hoạt pipeline là:

~~~text
POST /api/v4/projects/:id/trigger/pipeline
~~~

Request cần có token và ref. Ví dụ lệnh chạy từ Jenkins hoặc một máy phát hành:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --form "token=$GITLAB_TRIGGER_TOKEN" \
  --form "ref=main" \
  --form "inputs[environment]=staging" \
  --form "inputs[version]=$RELEASE_VERSION" \
  "$GITLAB_URL/api/v4/projects/$GITLAB_PROJECT_ID/trigger/pipeline"
~~~

Các biến trong ví dụ được cung cấp bởi secret store hoặc cấu hình an toàn của hệ thống gọi:

- **GITLAB_URL**: **https://gitlab.com** hoặc URL GitLab Self-Managed.
- **GITLAB_PROJECT_ID**: ID số của project đích.
- **GITLAB_TRIGGER_TOKEN**: Pipeline trigger token đã tạo.
- **RELEASE_VERSION**: phiên bản cần đưa vào pipeline.

**ref** là tên branch hoặc tag trong project đích. Branch/tag phải tồn tại và người tạo token phải có quyền cần thiết đối với ref được bảo vệ. Nếu tên ref chứa dấu gạch chéo, hãy truyền bằng form field để cURL mã hóa dữ liệu đúng cách.

Đối với hệ thống cũ chưa dùng inputs, có thể truyền CI/CD variables:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --form "token=$GITLAB_TRIGGER_TOKEN" \
  --form "ref=main" \
  --form "variables[UPSTREAM_SYSTEM]=jenkins" \
  --form "variables[RELEASE_VERSION]=$RELEASE_VERSION" \
  "$GITLAB_URL/api/v4/projects/$GITLAB_PROJECT_ID/trigger/pipeline"
~~~

Variables được gửi trong request có độ ưu tiên cao và có thể ghi đè biến cùng tên ở pipeline đích. Không cho hệ thống bên ngoài tự đặt các biến có ảnh hưởng đến quyền, điều kiện bảo vệ hoặc hành vi phát hành nếu project chưa kiểm soát chặt dữ liệu đó. Với cấu hình mới, dùng inputs đã định nghĩa rõ sẽ dễ kiểm tra hơn.

Không truyền masked variables bằng cách forwarding variables sang multi-project pipeline: cấu hình masking của project nguồn không được chuyển sang project đích, nên giá trị có thể xuất hiện nguyên dạng trong log downstream. Hãy để secret trong project đích hoặc secret manager mà job đích được cấp quyền truy cập.

API trigger hỗ trợ inputs từ GitLab 17.10 dưới dạng tính năng có feature flag; inputs được bật trên các offering từ GitLab 17.11 và trở thành khả dụng chính thức từ GitLab 18.1. Nếu instance cũ hơn, dùng cách truyền được phiên bản đó hỗ trợ.

## 4. Trigger token khác CI_JOB_TOKEN và access token thế nào?

Ba loại token thường bị nhầm vì đều có thể tham gia vào việc tạo pipeline:

| Token | Vòng đời và quyền | API/cách dùng | Nguồn pipeline |
|---|---|---|---|
| Pipeline trigger token | Dùng để kích hoạt pipeline trong project; thực hiện theo quyền project của người tạo token. | POST /projects/:id/trigger/pipeline, gửi token và ref. | trigger |
| CI_JOB_TOKEN | Token ngắn hạn được tạo cho job, hết hiệu lực khi job kết thúc; quyền giới hạn theo người kích hoạt và allowlist. | Dùng với Pipeline trigger API để kích hoạt project khác. | pipeline |
| PAT hoặc Project/Group Access Token có API scope | Token có quyền API rộng hơn tùy scope và role; cần quản lý vòng đời như credential dài hạn. | POST /projects/:id/pipeline của Pipelines API. | api |

Nếu gọi Pipeline trigger API bằng **CI_JOB_TOKEN**, GitLab liên kết pipeline mới với pipeline chứa job đã thực hiện request. Downstream xuất hiện trong pipeline graph và **CI_PIPELINE_SOURCE** của pipeline đích là **pipeline**.

Nếu dùng Pipeline trigger token trong một job để gọi cùng endpoint, downstream không được liên kết với upstream pipeline. **CI_PIPELINE_SOURCE** là **trigger** và biến **CI_PIPELINE_TRIGGERED** được đặt thành **true**.

Vì vậy:

- Dùng trigger token cho Jenkins, webhook hoặc hệ thống ngoài không có CI_JOB_TOKEN.
- Dùng CI_JOB_TOKEN cho job GitLab cần kích hoạt project khác và muốn có quan hệ upstream/downstream rõ ràng.
- Dùng Pipelines API với access token khi cần tạo pipeline cùng các thao tác API khác mà trigger token không đáp ứng.

Không gửi PAT vào endpoint trigger token chỉ vì token đó có quyền API. Endpoint này yêu cầu pipeline trigger token hoặc CI_JOB_TOKEN; PAT/Access Token dùng với endpoint tạo pipeline của Pipelines API.

## 5. Kích hoạt project khác từ job bằng CI_JOB_TOKEN

Khi job trong project A cần kích hoạt pipeline project B, có thể gọi Pipeline trigger API bằng CI_JOB_TOKEN:

~~~yaml
trigger_deployment_project:
  stage: deploy
  image: curlimages/curl:8.12.1
  script:
    - |
      curl --fail --silent --show-error \
        --request POST \
        --header "JOB-TOKEN: $CI_JOB_TOKEN" \
        --form "ref=main" \
        --form "inputs[environment]=staging" \
        --form "inputs[version]=$CI_COMMIT_SHA" \
        "$CI_API_V4_URL/projects/$DEPLOY_PROJECT_ID/trigger/pipeline"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

Dùng header **JOB-TOKEN** để gửi CI_JOB_TOKEN. Token chỉ hợp lệ khi job đang chạy và không thể được lưu lại để dùng cho lần phát hành sau.

Để project B chấp nhận token từ project A:

1. Mở project B, tức project đích.
2. Vào **Settings > CI/CD > Job token permissions**.
3. Trong **CI/CD job token allowlist**, thêm project A hoặc group chứa project A.
4. Xác nhận người kích hoạt pipeline ở project A là thành viên project B và có quyền tạo pipeline tại đó.
5. Nếu project dùng fine-grained permissions, cấp đúng quyền API cần thiết.

Allowlist chỉ cho phép job token từ project nguồn được xác thực đến project đích. Nó không tự cấp quyền cho người dùng. Người khởi chạy job vẫn phải có quyền cần thiết ở project đích. Mặc định, allowlist của project chỉ bao gồm chính project đó; không mở rộng thành mọi project nếu không có lý do vận hành rõ ràng.

### Khi nào nên dùng trigger:project thay vì API?

Nếu mục đích chỉ là kích hoạt một project downstream và cấu hình đã nằm trong **.gitlab-ci.yml**, từ khóa **trigger:project** thường dễ đọc hơn một lệnh cURL. Nó làm rõ quan hệ trong pipeline graph và không cần tự quản lý endpoint API.

Dùng CI_JOB_TOKEN qua API khi cần gọi động theo project ID, chọn ref hoặc tham số từ dữ liệu runtime, hoặc khi cần thực hiện request từ script. Không dùng trigger token dài hạn trong job nội bộ nếu CI_JOB_TOKEN đã đáp ứng yêu cầu.

## 6. Tạo pipeline bằng Pipelines API với access token

Pipelines API có endpoint tạo pipeline thông thường:

~~~text
POST /api/v4/projects/:id/pipeline
~~~

Endpoint này phù hợp khi hệ thống điều phối cần tạo pipeline và đồng thời dùng các chức năng API khác. Nó yêu cầu access token có scope API phù hợp và quyền tạo pipeline trong project đích.

Ví dụ:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --form "ref=main" \
  --form "variables[RELEASE_VERSION]=$RELEASE_VERSION" \
  "$GITLAB_URL/api/v4/projects/$GITLAB_PROJECT_ID/pipeline"
~~~

Pipelines API cũng hỗ trợ **inputs** để tạo pipeline với các giá trị được xác thực theo **spec:inputs**:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"ref":"main","inputs":{"environment":"staging","run_smoke_tests":true}}' \
  "$GITLAB_URL/api/v4/projects/$GITLAB_PROJECT_ID/pipeline"
~~~

Inputs của Pipelines API được hỗ trợ chính thức từ GitLab 18.1. Hãy kiểm tra phiên bản instance và schema của project đích trước khi gửi dữ liệu.

Access token có thể mang quyền lớn hơn nhu cầu kích hoạt pipeline. Nếu chỉ cần khởi chạy branch/tag, ưu tiên trigger token. Nếu dùng access token, tạo token có scope tối thiểu, giới hạn project, lưu trong secret manager và đặt quy trình xoay vòng/thu hồi.

## 7. Kích hoạt pipeline bằng webhook

Một hệ thống khác có thể gửi webhook khi có push hoặc tag. GitLab hỗ trợ URL webhook trigger theo dạng:

~~~text
https://gitlab.example.com/api/v4/projects/<project_id>/ref/<ref_name>/trigger/pipeline?token=<trigger_token>
~~~

Trong URL này:

- **project_id** là ID của project đích.
- **ref_name** là branch hoặc tag sẽ chạy pipeline.
- **trigger_token** là Pipeline trigger token của project đích.

Nếu ref chứa dấu gạch chéo, phải URL-encode ref. Giá trị ref trong URL có ưu tiên hơn **ref_name** trong webhook payload.

Khi pipeline được tạo từ webhook trigger, GitLab cung cấp biến **TRIGGER_PAYLOAD** dưới dạng file-type variable. Biến này chứa toàn bộ request body, cùng variables và inputs của API call. Script có thể đọc file bằng JSON parser để lấy các trường cần thiết:

~~~yaml
process_external_event:
  stage: verify
  image: alpine:3.22
  before_script:
    - apk add --no-cache jq
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
  script:
    - test -f "$TRIGGER_PAYLOAD"
    - jq -r '.project.path_with_namespace // "unknown-project"' "$TRIGGER_PAYLOAD"
    - jq -r '.ref // "unknown-ref"' "$TRIGGER_PAYLOAD"
~~~

Không in toàn bộ payload vào log nếu webhook có thể chứa thông tin nhạy cảm hoặc dữ liệu cá nhân. Chỉ trích xuất trường cần thiết, kiểm tra kiểu và giới hạn kích thước đầu vào. **TRIGGER_PAYLOAD** chịu giới hạn kích thước của file-type variable; nếu payload quá lớn, pipeline có thể không được tạo. Với payload lớn, cân nhắc dùng Pipelines API thay cho trigger webhook.

Không dùng pipeline events làm nguồn webhook để kích hoạt lại pipeline một cách không kiểm soát. GitLab có thể từ chối request nhằm tránh vòng lặp webhook/pipeline. Nếu workflow cần thông báo kết quả ngược lại, hãy gửi event tới hệ thống điều phối hoặc endpoint riêng, không kích hoạt lại cùng pipeline bằng một event dễ lặp.

## 8. Điều khiển job theo nguồn pipeline

**CI_PIPELINE_SOURCE** cho phép cấu hình job chạy theo nguồn đã tạo pipeline. Các giá trị quan trọng trong bài này:

| Giá trị | Nguồn tạo pipeline |
|---|---|
| **trigger** | Pipeline trigger token gọi Pipeline trigger API hoặc webhook trigger. |
| **pipeline** | Multi-project pipeline từ **trigger:project** hoặc CI_JOB_TOKEN gọi Pipeline trigger API. |
| **api** | Pipelines API tạo pipeline bằng access token. |
| **parent_pipeline** | Child pipeline được tạo từ parent-child trigger. |
| **push** | Push branch hoặc tag. |
| **web** | Người dùng chạy pipeline từ giao diện GitLab. |
| **schedule** | Pipeline schedule. |

Ví dụ tách job kiểm tra từ webhook và job kiểm thử từ pipeline khác:

~~~yaml
external_event_checks:
  stage: test
  script:
    - ./scripts/check-external-event.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger"'

downstream_integration_tests:
  stage: test
  script:
    - ./scripts/integration-tests.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'

api_created_validation:
  stage: test
  script:
    - ./scripts/validate-release-request.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "api"'
~~~

Nếu job không có rule phù hợp với nguồn mới, pipeline có thể được tạo nhưng job không xuất hiện. Kiểm tra cả **workflow:rules** ở cấp pipeline và **rules** ở từng job. Một điều kiện **when: never** khớp trước có thể ngăn pipeline được tạo, kể cả khi token và ref hợp lệ.

## 9. Bảo vệ token và giới hạn quyền kích hoạt

Pipeline trigger token là credential có thể làm hệ thống chạy công việc theo quyền của người tạo token. Nếu bị lộ, người khác có thể kích hoạt pipeline ngoài lịch dự kiến, cố truy cập CI/CD variables hoặc khởi chạy job triển khai. Hãy quản lý token như một bí mật vận hành:

- Chỉ tạo token ở project thực sự cần nhận trigger.
- Tạo token riêng cho từng hệ thống gọi; đặt mô tả thể hiện chủ sở hữu và mục đích.
- Lưu token trong secret manager của Jenkins, hệ thống phát hành hoặc vault; không commit vào repository.
- Nếu lưu trong GitLab CI/CD Variables, bật **Masked** và **Protected** khi job chỉ chạy trên protected refs.
- Không đưa token vào URL query string nếu có thể gửi bằng POST form; URL thường xuất hiện trong access log và lịch sử request.
- Không in token, biến môi trường hoặc toàn bộ lệnh đã mở rộng ra log.
- Giới hạn **ref** được phép chạy ở phía hệ thống gọi; dùng protected branch/tag cho pipeline phát hành.
- Trong **.gitlab-ci.yml**, dùng **rules** để giới hạn job publish/deploy theo protected ref, nhưng vẫn kiểm soát quyền ở project settings.
- Thu hồi token ngay khi tích hợp không còn dùng hoặc nghi ngờ bị lộ; sau đó tạo token mới và cập nhật secret store.

Masked variable chỉ che giá trị theo quy tắc log masking. Nó không ngăn script có quyền đọc biến gửi token ra ngoài. Vì vậy, chỉ cấp token cho job và Runner mà tổ chức tin cậy.

Với CI_JOB_TOKEN, thời hạn ngắn hơn nhưng token vẫn có quyền theo người kích hoạt job. Bảo vệ Runner, không dùng shell executor chia sẻ giữa các project không cùng mức tin cậy và không mở allowlist rộng hơn yêu cầu.

## 10. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| API trả **400 Bad Request** | **ref** không tồn tại, input sai kiểu/options hoặc request thiếu trường bắt buộc. | Xác nhận branch/tag, **ref**, schema **spec:inputs** và định dạng form/JSON. |
| API trả **401 Unauthorized** | Trigger token hoặc access token sai, đã bị thu hồi hoặc gửi sai trường xác thực. | Xác nhận dùng đúng loại token cho đúng endpoint; cập nhật secret store. |
| API trả **403 Forbidden** | Người tạo token hoặc người kích hoạt không đủ quyền với project/ref; allowlist hoặc chính sách project chặn request. | Kiểm tra role, protected branch/tag, job token allowlist và quyền của pipeline user. |
| API trả **404 Not Found** | Dùng PAT với Pipeline trigger API, sai project ID hoặc dùng GET thay vì POST. | Dùng trigger token/CI_JOB_TOKEN với **/trigger/pipeline**; dùng access token với **/projects/:id/pipeline**; xác nhận ID và POST. |
| Multi-project trigger báo ref ambiguous | Project đích có branch và tag trùng tên ref được yêu cầu. | Chọn tên branch hoặc tag không trùng nhau, rồi gửi lại trigger. |
| Pipeline được tạo nhưng không có job | **workflow:rules** hoặc **rules** không khớp **CI_PIPELINE_SOURCE**. | Kiểm tra source (**trigger**, **pipeline** hoặc **api**) và thứ tự rule. |
| Downstream pipeline không xuất hiện trong graph | Dùng trigger token thay vì CI_JOB_TOKEN, hoặc pipeline được tạo độc lập qua API. | Dùng **CI_JOB_TOKEN** nếu cần liên kết downstream; trigger token không tạo quan hệ upstream. |
| Trigger job pending lâu | GitLab không tạo được downstream pipeline, thường do quyền, project path hoặc ref. | Mở bridge job, đọc thông báo lỗi và kiểm tra project đích/ref. Trigger job không dùng Runner. |
| Job token bị từ chối ở project đích | Project nguồn chưa được thêm vào allowlist hoặc người kích hoạt thiếu quyền. | Thêm đúng project/group vào allowlist của project đích và xác nhận role. |
| **TRIGGER_PAYLOAD** không tồn tại | Pipeline được tạo bằng cách khác webhook trigger hoặc request không có payload. | Kiểm tra nguồn trigger và chỉ đọc biến này trong job có thể nhận webhook payload. |
| Webhook kích hoạt lặp | Pipeline event tạo webhook mới và webhook lại gọi pipeline. | Tránh dùng pipeline events làm trigger; thêm điều kiện idempotency ở hệ thống điều phối. |

Khi debug, ghi lại HTTP status, endpoint (ẩn token), project ID, ref, loại token, **CI_PIPELINE_SOURCE** và thông báo lỗi. Không gửi token hoặc request URL có token vào ticket hỗ trợ.

## 11. Bài thực hành

Tạo hai project thử nghiệm: **application** và **deployment**, cùng một hệ thống bên ngoài giả lập bằng shell hoặc Jenkins. Không sử dụng token production.

1. Trong project **deployment**, khai báo **spec:inputs** cho **environment** và **version**.
2. Từ project **application**, tạo job **trigger:project** để kích hoạt branch **main** của **deployment**, truyền inputs **staging** và commit SHA.
3. Quan sát downstream pipeline trong graph của project nguồn và kiểm tra **CI_PIPELINE_SOURCE** ở project đích là **pipeline**.
4. Thêm project **application** vào CI/CD job token allowlist của **deployment**; gọi Pipeline trigger API bằng **CI_JOB_TOKEN** và so sánh với **trigger:project**.
5. Tạo Pipeline trigger token riêng cho hệ thống bên ngoài; gọi API bằng POST form với **ref** và inputs.
6. Kiểm tra **CI_PIPELINE_SOURCE** là **trigger** và **CI_PIPELINE_TRIGGERED** là **true** trong pipeline được tạo bằng trigger token.
7. Tạo một webhook trigger thử nghiệm, đọc một vài trường từ **TRIGGER_PAYLOAD** mà không in toàn bộ payload.
8. Thử gửi input sai lựa chọn hoặc ref không tồn tại; ghi lại HTTP status và cách khắc phục.
9. Thu hồi trigger token thử nghiệm, cập nhật hoặc xóa secret trong hệ thống gọi và xác nhận token cũ không còn kích hoạt được pipeline.

Ghi lại nguồn gọi, project đích, ref, loại token, source variable, trạng thái pipeline và người chịu trách nhiệm cho credential. Bài thực hành chỉ hoàn tất khi có thể phân biệt pipeline được tạo bằng trigger token, CI_JOB_TOKEN và access token.

## 12. Tự kiểm tra

- [ ] Tôi chọn được giữa **trigger:project**, Pipeline trigger API và Pipelines API.
- [ ] Tôi phân biệt trigger token, **CI_JOB_TOKEN** và access token có API scope.
- [ ] Tôi biết trigger token cần **ref** và được gửi qua POST request.
- [ ] Tôi biết dùng inputs và khai báo **spec:inputs** ở project downstream.
- [ ] Tôi hiểu variables truyền từ upstream có thể ghi đè biến cùng tên ở downstream.
- [ ] Tôi biết CI_JOB_TOKEN chỉ có hiệu lực trong thời gian job và cần allowlist khi truy cập project khác.
- [ ] Tôi phân biệt **CI_PIPELINE_SOURCE=trigger**, **pipeline** và **api**.
- [ ] Tôi biết khi nào pipeline mới được liên kết với upstream trong pipeline graph.
- [ ] Tôi biết webhook trigger cung cấp **TRIGGER_PAYLOAD** dưới dạng file-type variable.
- [ ] Tôi bảo vệ token bằng secret store, masking, protected refs và quy trình thu hồi.
- [ ] Tôi kiểm tra **workflow:rules**, **rules**, ref và quyền khi pipeline không có job hoặc không được tạo.

## Tài liệu tham khảo

- [GitLab Docs: Trigger pipelines with the API](https://docs.gitlab.com/ci/triggers/)
- [GitLab Docs: Pipeline trigger tokens API](https://docs.gitlab.com/api/pipeline_triggers/)
- [GitLab Docs: Pipelines API](https://docs.gitlab.com/api/pipelines/)
- [GitLab Docs: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [GitLab Docs: CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
- [GitLab Docs: CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
