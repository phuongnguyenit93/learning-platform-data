# Gọi API tạo pipeline và lựa chọn danh tính phù hợp

Một pipeline GitLab có thể được khởi chạy từ giao diện, lịch chạy, webhook, hệ thống CI khác hoặc một job đang chạy. Khi gọi REST API để tạo pipeline, điều quan trọng không chỉ là gửi đúng project và ref. Cần chọn đúng endpoint, loại token và danh tính đứng sau yêu cầu để pipeline có đúng quyền truy cập, nguồn kích hoạt và khả năng truy vết.

GitLab có hai API thường gặp: **Pipeline Triggers API** để kích hoạt pipeline bằng trigger token hoặc `CI_JOB_TOKEN`, và **Pipelines API** để tạo pipeline bằng access token có quyền API. Hai API có mục đích và cách xác thực khác nhau. Chọn sai token có thể khiến yêu cầu bị từ chối hoặc pipeline chạy dưới danh tính không như mong muốn.

## 1. Phân biệt hai API tạo pipeline

| Nhu cầu | Endpoint | Cách xác thực | Nguồn pipeline thường thấy |
|---|---|---|---|
| Hệ thống ngoài GitLab hoặc webhook kích hoạt branch/tag bằng token chuyên dụng | `POST /projects/:id/trigger/pipeline` | Pipeline trigger token | `trigger` |
| Job trong một pipeline kích hoạt pipeline ở project khác | `POST /projects/:id/trigger/pipeline` | `CI_JOB_TOKEN` | `pipeline` |
| Dịch vụ tự động hóa tạo pipeline bằng quyền API của một bot/user | `POST /projects/:id/pipeline` | Project/group access token, personal access token hoặc OAuth token có quyền API phù hợp | `api` |
| Pipeline trong cùng cấu hình cần downstream có quan hệ rõ trong graph | Từ khóa `trigger` trong `.gitlab-ci.yml` | GitLab điều phối job trigger | `pipeline` với multi-project downstream |

Pipeline Triggers API và Pipelines API đều tạo pipeline, nhưng không thể thay token của API này vào API kia một cách tùy ý. Ví dụ, pipeline trigger token được thiết kế cho endpoint `/trigger/pipeline`; không dùng nó thay access token để gọi `POST /projects/:id/pipeline`.

Nếu một job GitLab chỉ cần gọi downstream project và muốn quan hệ upstream/downstream xuất hiện trong pipeline graph, ưu tiên từ khóa `trigger:project` hoặc Pipeline Triggers API với `CI_JOB_TOKEN`. Nếu một hệ thống bên ngoài cần tạo pipeline độc lập và kiểm soát thêm dữ liệu đầu vào qua API, Pipelines API với access token bot có thể phù hợp hơn.

## 2. Xác định danh tính trước khi chọn token

Token là thông tin xác thực; quyền thực tế còn phụ thuộc danh tính hoặc chủ thể được token đại diện, vai trò của chủ thể, ref đích và chính sách project.

| Loại token | Danh tính/quyền được sử dụng | Khi phù hợp | Điểm cần lưu ý |
|---|---|---|---|
| Pipeline trigger token | Đại diện quyền truy cập project của người tạo token. | Hệ thống ngoài, webhook hoặc công cụ đơn giản cần kích hoạt branch/tag. | Chỉ dành cho Pipeline Triggers API; token bị lộ có thể kích hoạt pipeline trái phép. |
| `CI_JOB_TOKEN` | Token ngắn hạn của job, có quyền gắn với người khởi chạy pipeline và chỉ truy cập một tập endpoint được hỗ trợ. | Job đang chạy cần kích hoạt multi-project pipeline. | Chỉ sống trong thời gian job; project đích có thể cần allowlist; không phải access token API tổng quát. |
| Project access token | Danh tính bot gắn với một project, có role và scope được cấp. | Dịch vụ cần gọi Pipelines API cho một project. | Chọn role/scope tối thiểu, đặt hạn dùng và thu hồi khi không còn cần. |
| Group access token | Danh tính bot ở phạm vi group. | Dịch vụ cần thao tác trên nhiều project trong group. | Phạm vi ảnh hưởng lớn hơn project token; không dùng nếu chỉ một project cần quyền. |
| Personal access token (PAT) | Danh tính người dùng sở hữu token. | Tích hợp cũ hoặc tình huống không có lựa chọn bot phù hợp. | Gắn với vòng đời người dùng, thường có phạm vi rộng; tránh dùng cho automation dài hạn. |
| OAuth access token | Quyền được cấp qua ứng dụng OAuth và luồng ủy quyền tương ứng. | Tích hợp đã có OAuth application và cần danh tính/ủy quyền theo OAuth. | Scope và thời hạn phụ thuộc cấu hình OAuth; phải quản lý refresh/token lifecycle. |

Nguyên tắc chọn nhanh:

- Từ một GitLab job sang project khác: ưu tiên `CI_JOB_TOKEN` qua Pipeline Triggers API hoặc từ khóa `trigger`.
- Từ hệ thống ngoài chỉ cần kích hoạt ref: dùng pipeline trigger token riêng cho project.
- Từ dịch vụ quản trị cần gọi Pipelines API: ưu tiên project access token của bot; chỉ dùng group token nếu thật sự cần nhiều project.
- Chỉ dùng PAT khi có lý do cụ thể và có chủ sở hữu, thời hạn, scope và quy trình xoay vòng rõ ràng.

## 3. Pipeline trigger token: kích hoạt branch hoặc tag

Pipeline trigger token được tạo trong project đích. Người tạo token cần quyền Maintainer hoặc Owner để tạo token. Token đại diện quyền truy cập project của người tạo, vì vậy pipeline được kích hoạt theo quyền của danh tính gắn với token.

Trong giao diện GitLab, vào project đích, mở **Settings > CI/CD > Pipeline trigger tokens**, tạo token với mô tả dễ nhận biết và lưu token vào hệ thống quản lý secret của bên gọi. Tên mục có thể khác đôi chút theo phiên bản GitLab.

Ví dụ gọi endpoint bằng cURL:

```bash
curl --fail --silent --show-error --request POST \
  --form "token=${PIPELINE_TRIGGER_TOKEN}" \
  --form "ref=main" \
  "${GITLAB_URL}/api/v4/projects/${TARGET_PROJECT_ID}/trigger/pipeline"
```

Trong đó:

- `GITLAB_URL` là URL GitLab instance, ví dụ `https://gitlab.example.com`.
- `TARGET_PROJECT_ID` là ID project đích.
- `PIPELINE_TRIGGER_TOKEN` là trigger token lưu trong secret store hoặc masked CI/CD variable.
- `ref` là branch hoặc tag tồn tại trong project đích.

Project ID có thể được thay bằng project path đã URL-encode, ví dụ `platform%2Fpayments`. Dùng ID thường đơn giản hơn khi tích hợp.

Pipeline trigger token không cần scope `api` như access token. Nó chỉ phục vụ luồng trigger pipeline. Nếu dùng PAT để gọi nhầm endpoint `/trigger/pipeline`, GitLab có thể trả về `404`; hãy chọn đúng loại token cho endpoint.

## 4. Truyền biến hoặc input khi trigger pipeline

Pipeline Triggers API cho phép truyền biến dạng `variables[key]=value`:

```bash
curl --fail --silent --show-error --request POST \
  --form "token=${PIPELINE_TRIGGER_TOKEN}" \
  --form "ref=main" \
  --form "variables[DEPLOY_ENV]=staging" \
  --form "variables[CHANGE_ID]=CHG-4821" \
  "${GITLAB_URL}/api/v4/projects/${TARGET_PROJECT_ID}/trigger/pipeline"
```

Các biến được truyền qua API có precedence cao và có thể ghi đè biến cùng tên được cấu hình ở những phạm vi khác. Do đó, không nhận tên biến tùy ý từ request không tin cậy và không để caller tự ghi đè các biến kiểm soát quyền hoặc đường dẫn triển khai.

### Ưu tiên pipeline inputs khi phiên bản hỗ trợ

Pipeline inputs cung cấp giao diện tham số có kiểu dữ liệu, mô tả và ràng buộc. Thay vì truyền mọi giá trị dưới dạng biến môi trường tùy ý, có thể khai báo input trong cấu hình pipeline:

```yaml
spec:
  inputs:
    environment:
      type: string
      description: "Môi trường cần triển khai"
      options: [dev, staging, production]
      default: staging
    run_security_scan:
      type: boolean
      default: true
---

deploy_application:
  stage: deploy
  environment:
    name: $[[ inputs.environment ]]
  script:
    - ./ci/deploy.sh "$[[ inputs.environment ]]"
```

Khi gọi Trigger API, truyền input theo dạng `inputs[name]=value`:

```bash
curl --fail --silent --show-error --request POST \
  --form "token=${PIPELINE_TRIGGER_TOKEN}" \
  --form "ref=main" \
  --form "inputs[environment]=staging" \
  --form "inputs[run_security_scan]=true" \
  "${GITLAB_URL}/api/v4/projects/${TARGET_PROJECT_ID}/trigger/pipeline"
```

GitLab kiểm tra giá trị theo `spec:inputs`, ví dụ type và options. Inputs không phải secret store; không truyền password, private key hoặc access token qua input.

**Phiên bản:** Inputs cho Trigger API được giới thiệu trong GitLab 17.10, được bật mặc định trên GitLab.com/Self-Managed/Dedicated từ 17.11 và generally available từ 18.1. Nếu instance cũ hơn, cần kiểm tra feature flag và tài liệu đúng phiên bản. Nếu chưa hỗ trợ inputs, có thể dùng variables nhưng phải tự kiểm tra giá trị trong pipeline.

## 5. Dùng `CI_JOB_TOKEN` để kích hoạt multi-project pipeline

Khi một job đang chạy trong project nguồn cần kích hoạt pipeline của project đích, `CI_JOB_TOKEN` thường là lựa chọn phù hợp. Token được GitLab tạo riêng cho job và bị thu hồi sau khi job kết thúc. Token có quyền gắn với người đã khởi chạy pipeline, nhưng chỉ được phép gọi một tập endpoint được GitLab hỗ trợ.

Ví dụ job gọi Pipeline Triggers API của project đích:

```yaml
stages:
  - trigger

trigger_downstream:
  stage: trigger
  image: curlimages/curl:8.10.1
  variables:
    TARGET_PROJECT_ID: "24680"
    TARGET_REF: "main"
  script:
    - >-
      curl --fail --silent --show-error --request POST
      --header "JOB-TOKEN: ${CI_JOB_TOKEN}"
      --form "ref=${TARGET_REF}"
      --form "inputs[environment]=staging"
      "${CI_API_V4_URL}/projects/${TARGET_PROJECT_ID}/trigger/pipeline"
```

Khi xác thực bằng `CI_JOB_TOKEN`, pipeline đích được xem là multi-project pipeline. Job gửi yêu cầu được liên kết với upstream pipeline và quan hệ này có thể hiển thị trong pipeline graph. `CI_PIPELINE_SOURCE` của pipeline đích là `pipeline`.

### Allowlist và quyền project đích

Project đích mặc định giới hạn job token truy cập từ project khác. Để cho phép project nguồn kích hoạt pipeline:

1. Mở project đích và vào **Settings > CI/CD > Job token permissions**.
2. Trong **CI/CD job token allowlist**, thêm project nguồn hoặc group nguồn thật sự cần truy cập.
3. Xác nhận người khởi chạy job ở project nguồn là thành viên của project đích và có quyền thực hiện thao tác.
4. Kiểm tra ref đích, đặc biệt nếu đó là protected branch hoặc protected tag.

Allowlist chỉ cho phép project nguồn dùng job token để yêu cầu truy cập; nó không tự cấp thêm role cho người khởi chạy. Người đó vẫn cần có quyền cần thiết ở project đích. Không tắt allowlist trên diện rộng chỉ để khắc phục nhanh lỗi 403.

### Giới hạn của `CI_JOB_TOKEN`

- Token chỉ có hiệu lực trong thời gian job chạy.
- Token chỉ truy cập endpoint được hỗ trợ; nó không phải PAT và không có toàn bộ quyền API.
- Dùng token qua Pipeline Triggers API để kích hoạt multi-project pipeline; không dùng nó để gọi `POST /projects/:id/pipeline` như một access token API tổng quát.
- Khi truy cập project khác, kiểm tra allowlist, quyền người khởi chạy và endpoint hỗ trợ.
- Không ghi token ra log, artifact hoặc cache; không chuyển token sang job không cần nó.

## 6. Tạo pipeline bằng Pipelines API

Pipelines API sử dụng endpoint:

```text
POST /projects/:id/pipeline
```

Endpoint này phù hợp khi một dịch vụ có access token với quyền API cần tạo pipeline theo ref và truyền variables hoặc inputs. Token thường được gửi qua header `PRIVATE-TOKEN`; với OAuth access token, dùng cơ chế Bearer theo tài liệu xác thực của GitLab.

Ví dụ dùng project access token của bot:

```bash
curl --fail --silent --show-error --request POST \
  --header "PRIVATE-TOKEN: ${PROJECT_API_TOKEN}" \
  --header "Content-Type: application/json" \
  --url "${GITLAB_URL}/api/v4/projects/${TARGET_PROJECT_ID}/pipeline?ref=main" \
  --data '{
    "inputs": {
      "environment": "staging",
      "run_security_scan": true
    },
    "variables": [
      {"key": "CHANGE_ID", "value": "CHG-4821"}
    ]
  }'
```

Trong ví dụ:

- `PROJECT_API_TOKEN` là project access token có scope API phù hợp.
- Bot gắn với token cần role cho phép tạo pipeline trên project và ref đích.
- `ref` có thể là branch hoặc tag tồn tại.
- `inputs` là hash các pipeline inputs đã khai báo trong cấu hình.
- `variables` là danh sách key/value bổ sung nếu thật sự cần biến môi trường.

Đối với project path thay cho ID, cần URL-encode dấu `/`, ví dụ `platform%2Fpayments`. Với merge request pipeline, API tạo pipeline thông thường theo branch/tag không thay thế endpoint dành riêng cho merge request; cần dùng API merge request tương ứng.

### Project access token hay group access token?

Project access token gắn với một project và danh tính bot riêng. Đây thường là lựa chọn dễ giới hạn phạm vi nhất nếu dịch vụ chỉ cần tạo pipeline ở một project. Group access token phù hợp khi cùng một dịch vụ cần gọi nhiều project trong group; vì phạm vi rộng hơn, cần giới hạn role/scope và quản lý vòng đời cẩn thận.

Token phải có scope API phù hợp và danh tính bot cần đủ quyền cho ref đích. Nếu ref là protected branch/tag, chính sách bảo vệ ref vẫn được áp dụng. Có access token không đồng nghĩa tự động được phép chạy pipeline trên mọi ref.

## 7. Khi nào dùng PAT và OAuth token?

### Personal access token

PAT gắn với tài khoản người dùng. Nếu người đó rời tổ chức, bị khóa hoặc thay đổi quyền, automation có thể ngừng hoạt động. PAT với scope `api` có thể truy cập nhiều endpoint hơn mức một tác vụ trigger pipeline cần.

Nếu hệ thống cũ buộc phải dùng PAT:

- Dùng tài khoản service/bot chuyên dụng theo chính sách tổ chức, không dùng token cá nhân của developer.
- Chọn scope nhỏ nhất có thể; với Pipelines API thường cần quyền API.
- Đặt expiration date, theo dõi chủ sở hữu và xoay vòng trước khi hết hạn.
- Lưu trong secret manager hoặc protected/masked CI/CD variable.
- Thu hồi token khi tích hợp dừng hoặc có dấu hiệu bị lộ.

### OAuth access token

OAuth phù hợp khi hệ thống đã có OAuth application và cần cơ chế ủy quyền, consent hoặc token ngắn hạn theo chính sách. Client credentials/authorization flow và scope cụ thể phụ thuộc cấu hình GitLab instance. Không xem OAuth token là một loại PAT khác tên; hãy tuân theo flow, audience và lifecycle do OAuth application quy định.

## 8. Pipeline source và cách lọc job

Loại xác thực ảnh hưởng đến `CI_PIPELINE_SOURCE` trong pipeline đích. Có thể dùng biến này để chạy đúng nhóm job:

| Cách tạo pipeline | `CI_PIPELINE_SOURCE` |
|---|---|
| Pipeline Triggers API với pipeline trigger token | `trigger` |
| Pipeline Triggers API với `CI_JOB_TOKEN` | `pipeline` |
| Pipelines API `POST /projects/:id/pipeline` | `api` |
| Trigger job multi-project bằng từ khóa `trigger` | `pipeline` |
| Người dùng chạy từ giao diện | `web` |
| Pipeline do schedule tạo | `schedule` |
| Push commit | `push` |

Ví dụ chỉ cho phép các nguồn trigger/API đã dự kiến:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'
    - if: '$CI_PIPELINE_SOURCE == "api"'
    - when: never

deploy_staging:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger" || $CI_PIPELINE_SOURCE == "pipeline" || $CI_PIPELINE_SOURCE == "api"'
  script:
    - ./ci/deploy-staging.sh
```

Ví dụ chỉ minh họa lọc nguồn. Pipeline thực tế cần kết hợp ref, input, protected environment và quyền credential để xác định thao tác nào được phép. `workflow:rules` có thể ngăn pipeline được tạo nếu nguồn không nằm trong danh sách; vì vậy hãy kiểm tra khi thêm một cách kích hoạt mới.

Với trigger token, biến `CI_PIPELINE_TRIGGERED` cũng được đặt thành `true`. Tuy nhiên, `CI_PIPELINE_SOURCE` thường là điều kiện rõ ràng hơn để phân loại pipeline.

## 9. Inputs, variables và kiểm tra dữ liệu đầu vào

Khi một caller tạo pipeline, dữ liệu truyền vào nên được chia thành hai nhóm:

- **Inputs**: tham số điều khiển pipeline như môi trường, chế độ build, bật/tắt scan. Khai báo trong `spec:inputs` với type, options, default, regex hoặc description phù hợp.
- **Variables**: giá trị môi trường tương thích với script/tool cũ hoặc dữ liệu bổ sung cần thiết. Không dùng variables tùy ý để thay thế một giao diện input có kiểm tra.

Ví dụ kiểm soát input:

```yaml
spec:
  inputs:
    environment:
      type: string
      options: [dev, staging]
      default: dev
    deploy_mode:
      type: string
      options: [rolling, blue-green]
      default: rolling
---

deploy:
  stage: deploy
  script:
    - ./ci/deploy.sh "$[[ inputs.environment ]]" "$[[ inputs.deploy_mode ]]"
```

Không cho caller truyền `environment=production` nếu pipeline đó chỉ được phép deploy dev/staging. Nếu production cần quy trình khác, dùng project/ref/environment được bảo vệ riêng và kiểm soát quyền độc lập. Input validation giúp kiểm tra dữ liệu, nhưng không thay thế authorization.

Không truyền secret qua variables hoặc inputs trong API request. Các biến truyền vào pipeline có thể xuất hiện trong metadata/job UI theo quyền xem của người dùng và có precedence cao. Secret nên được cấp từ protected CI/CD variables, external secrets hoặc secret manager với phạm vi phù hợp.

## 10. Theo dõi kết quả API sau khi tạo pipeline

Một yêu cầu tạo pipeline thành công thường trả về HTTP `201 Created` cùng thông tin pipeline, ví dụ:

```json
{
  "id": 98765,
  "project_id": 24680,
  "sha": "abc123...",
  "ref": "main",
  "status": "pending",
  "web_url": "https://gitlab.example.com/platform/app/-/pipelines/98765"
}
```

HTTP 201 chỉ xác nhận pipeline đã được tạo. Nó không có nghĩa các job đã chạy hoặc pipeline đã thành công. Lưu `id`, `web_url`, `ref`, `sha` và `status` để theo dõi.

Có thể truy vấn trạng thái bằng:

```bash
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: ${PROJECT_API_TOKEN}" \
  "${GITLAB_URL}/api/v4/projects/${TARGET_PROJECT_ID}/pipelines/${PIPELINE_ID}"
```

Response trả về trạng thái như `created`, `pending`, `running`, `success`, `failed`, `canceled` hoặc `skipped`. Dịch vụ gọi API nên chờ theo polling có khoảng nghỉ tăng dần, giới hạn tổng thời gian chờ và dừng khi pipeline ở trạng thái kết thúc.

Nếu chỉ có trigger token, hệ thống ngoài có thể dùng pipeline ID nhận từ response để theo dõi bằng một credential đọc API riêng. Không cần mở rộng quyền của trigger token chỉ để đọc trạng thái.

## 11. Xử lý retry, timeout và yêu cầu trùng lặp

API request có thể bị timeout sau khi GitLab đã tạo pipeline nhưng trước khi caller nhận response. Nếu caller gửi lại POST ngay, có thể tạo pipeline thứ hai.

Thiết kế caller nên:

1. Tạo correlation ID duy nhất cho mỗi yêu cầu nghiệp vụ.
2. Truyền correlation ID dưới dạng input hoặc biến không nhạy cảm.
3. Lưu request state và pipeline ID khi nhận được response.
4. Nếu kết nối bị ngắt sau POST, tra cứu theo correlation ID/ref/time window trước khi gửi lại.
5. Chỉ retry khi xác định yêu cầu trước chưa tạo pipeline hoặc đã có chính sách chấp nhận duplicate.
6. Đặt timeout, backoff và giới hạn số lần retry để tránh tạo tải đột biến.

Không giả định endpoint tạo pipeline cung cấp idempotency key cho mọi phiên bản. Nếu nghiệp vụ không chấp nhận chạy trùng, cần cơ chế deduplication ở hệ thống điều phối hoặc job đầu pipeline kiểm tra correlation ID trước khi thực hiện side effect.

## 12. Bảo mật token và quyền ref

Token có thể kích hoạt build, publish hoặc deploy. Một token bị lộ có thể khiến pipeline chạy ngoài lịch, sử dụng tài nguyên runner, đọc dữ liệu mà danh tính sở hữu token có quyền truy cập hoặc thực hiện thao tác phát hành.

Các thực hành cần áp dụng:

- Lưu token trong secret manager hoặc masked/protected CI/CD variable; không commit vào repository.
- Không đặt token trong URL query string vì URL dễ xuất hiện trong proxy log, access log hoặc lịch sử shell.
- Không dùng `curl -v`, `set -x` hoặc lệnh in biến môi trường trong job có secret.
- Chỉ truyền token trong request cần thiết và dùng HTTPS.
- Tạo token riêng cho từng tích hợp/mục đích để có thể thu hồi độc lập.
- Chọn role và scope tối thiểu; tránh group token nếu project token đủ dùng.
- Đặt expiration date và lịch xoay vòng; thu hồi token cũ sau khi xác nhận tích hợp dùng token mới.
- Giới hạn branch/tag đích; bảo vệ ref và environment có quyền publish/deploy.
- Không cho pipeline từ fork hoặc source không tin cậy tiếp cận token trigger/deploy.
- Rà soát audit event và pipeline history để biết token nào đã kích hoạt pipeline.

Trigger token impersonates quyền project của người tạo. Khi người tạo thay đổi vai trò hoặc rời project, quyền của token có thể thay đổi hoặc không còn đáp ứng nhu cầu. Vì vậy, chọn chủ sở hữu token là quyết định vận hành quan trọng.

## 13. Phân biệt API trigger với pipeline schedule

Gọi API trigger pipeline tạo một lần chạy ngay khi request được chấp nhận. Nếu cần chạy định kỳ theo cron, hãy tạo **Pipeline Schedule** thay vì để một dịch vụ bên ngoài gọi trigger API liên tục.

Pipeline schedule có owner riêng. Pipeline được chạy theo quyền của schedule owner; nếu owner mất quyền hoặc bị xóa, schedule có thể bị ảnh hưởng. Hãy chọn owner/service account ổn định, giới hạn quyền và rà soát schedule variables.

Pipeline Schedules API là endpoint khác, dùng để tạo/cập nhật lịch chạy và variables của lịch. Trigger token không thay thế schedule owner và không biến một lần trigger thành lịch định kỳ.

## 14. Chọn API hay từ khóa `trigger` trong `.gitlab-ci.yml`

| Tiêu chí | REST API | Từ khóa `trigger` |
|---|---|---|
| Bên khởi tạo | Hệ thống ngoài, webhook hoặc job tự gọi HTTP. | GitLab Runner/GitLab điều phối từ pipeline hiện tại. |
| Liên kết pipeline graph | Phụ thuộc cách xác thực; `CI_JOB_TOKEN` tạo multi-project relation. | Tích hợp tự nhiên vào parent/downstream pipeline graph. |
| Truyền dữ liệu | Form parameters, variables hoặc inputs theo endpoint. | `trigger:inputs`, variables hoặc chiến lược truyền phù hợp. |
| Theo dõi | Caller lưu pipeline ID và truy vấn API. | GitLab thể hiện quan hệ trigger trong pipeline graph. |
| Trường hợp phù hợp | Hệ thống ngoài hoặc orchestration động cần API. | Downstream project đã biết và luồng được mô tả trong cấu hình CI. |

Nếu quan hệ downstream đã biết khi viết `.gitlab-ci.yml`, từ khóa `trigger` thường dễ đọc và dễ quan sát hơn. Dùng REST API khi caller thực sự cần tạo pipeline qua HTTP hoặc cần tích hợp với hệ thống ngoài.

## 15. Lỗi thường gặp và cách xử lý

| HTTP/kết quả | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `400 Bad Request` | Ref không tồn tại, input sai kiểu/options hoặc request thiếu tham số. | Kiểm tra `ref`, `spec:inputs`, tên input và định dạng body/form. |
| `401 Unauthorized` | Token thiếu, sai, hết hạn hoặc gửi sai header/field. | Xác minh token type và cách truyền đúng endpoint. |
| `403 Forbidden` | Danh tính không đủ quyền, ref được bảo vệ hoặc thiếu job token allowlist. | Kiểm tra role của token owner/bot, protected ref và allowlist. |
| `404 Not Found` khi gọi `/trigger/pipeline` | Dùng nhầm PAT/access token thay trigger token, sai project ID/path hoặc endpoint. | Dùng trigger token hoặc `CI_JOB_TOKEN` đúng API; xác minh project đích. |
| `404` hoặc `400` khi tạo pipeline | Project/ref sai hoặc endpoint không phù hợp. | Kiểm tra `POST /projects/:id/pipeline`, project ID và ref tồn tại. |
| Pipeline được tạo nhưng không có job mong muốn | `workflow:rules` hoặc job `rules` không cho phép `CI_PIPELINE_SOURCE` tương ứng. | Kiểm tra source là `trigger`, `pipeline` hay `api`. |
| Pipeline chạy dưới quyền không mong muốn | Token đại diện user/bot khác với dự kiến. | Xác minh trigger token owner, project/group token bot hoặc OAuth principal. |
| Pipeline bị tạo trùng | Caller retry POST sau timeout mà không tra cứu request trước. | Dùng correlation ID và deduplication trước khi retry. |
| `429 Too Many Requests` | Vượt rate limit của API hoặc instance. | Tôn trọng `Retry-After`, backoff và giới hạn concurrency. |

Khi điều tra, ghi lại endpoint, HTTP status, project ID, ref, token type (không ghi giá trị token), `CI_PIPELINE_SOURCE`, pipeline ID và correlation ID. Không bật debug làm lộ header xác thực.

## 16. Checklist trước khi tích hợp API tạo pipeline

- Chọn đúng endpoint: Trigger API hay Pipelines API.
- Xác định danh tính cần xuất hiện trong lịch sử pipeline.
- Chọn token có phạm vi nhỏ nhất đáp ứng nhu cầu.
- Xác nhận bot/token owner có quyền trên project và ref đích.
- Nếu dùng `CI_JOB_TOKEN`, cấu hình allowlist ở project đích và kiểm tra quyền người khởi chạy.
- Dùng inputs có type/options/default khi GitLab version hỗ trợ; không gửi secret qua input/variables.
- Kiểm tra `workflow:rules` và job `rules` cho `CI_PIPELINE_SOURCE` tương ứng.
- Gửi request qua HTTPS, không đưa token vào URL hoặc log.
- Lưu pipeline ID và web URL; không coi HTTP 201 là pipeline đã thành công.
- Có polling, timeout, backoff và xử lý duplicate request.
- Bảo vệ branch/tag/environment có quyền publish/deploy.
- Đặt hạn dùng, xoay vòng, audit và thu hồi token.

## 17. Ghi nhớ

Gọi API tạo pipeline cần chọn đúng endpoint và danh tính. Pipeline trigger token dành cho `POST /trigger/pipeline` và đại diện quyền của người tạo token; `CI_JOB_TOKEN` dùng từ job để tạo multi-project pipeline, chịu giới hạn endpoint, allowlist và quyền người khởi chạy; project/group access token hoặc OAuth token có quyền API phù hợp dùng cho `POST /projects/:id/pipeline`. Inputs giúp kiểm tra tham số theo `spec:inputs`, còn variables có precedence cao và cần được giới hạn. Sau khi nhận HTTP 201, hãy lưu pipeline ID và theo dõi trạng thái; thiết kế retry có correlation ID để tránh tạo trùng. Bảo vệ token, ref và environment để mỗi pipeline được khởi chạy bởi đúng danh tính với đúng quyền.

## Tài liệu tham khảo

- [GitLab: Trigger pipelines with the API](https://docs.gitlab.com/ci/triggers/)
- [GitLab: Pipeline Triggers API](https://docs.gitlab.com/api/pipeline_triggers/)
- [GitLab: Pipelines API](https://docs.gitlab.com/api/pipelines/)
- [GitLab: CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
