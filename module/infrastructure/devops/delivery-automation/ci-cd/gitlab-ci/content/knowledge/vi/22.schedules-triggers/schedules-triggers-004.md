# Pipeline trigger token và phạm vi sử dụng

Bài học thuộc chương **Lịch chạy và kích hoạt** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Pipeline trigger token cho phép một hệ thống bên ngoài yêu cầu GitLab chạy pipeline cho một branch hoặc tag của dự án. Ví dụ, Jenkins, một webhook hoặc một dịch vụ phát hành có thể gọi GitLab API sau khi hoàn thành một sự kiện. Token xác thực yêu cầu ở phạm vi pipeline trigger của dự án; GitLab tạo pipeline và gắn nguồn kích hoạt là **trigger**.

Điểm quan trọng là token này đại diện cho quyền truy cập dự án của người tạo token. Vì vậy, phạm vi sử dụng của nó phụ thuộc vào dự án gắn token, ref được yêu cầu và quyền mà chủ sở hữu token có trong dự án. Nếu token bị lộ, người khác có thể kích hoạt pipeline ngoài lịch dự kiến và tác động đến những công việc mà pipeline được phép thực hiện.

Sau bài học, bạn có thể:

- Tạo, sử dụng, kiểm tra và thu hồi pipeline trigger token.
- Gọi endpoint **POST /projects/:id/trigger/pipeline** với token và ref.
- Giải thích token được gắn với dự án và quyền của người tạo như thế nào.
- Phân biệt trigger token với **CI_JOB_TOKEN**, personal access token và pipeline schedule.
- Truyền tham số qua pipeline inputs hoặc CI/CD variables.
- Dùng **CI_PIPELINE_SOURCE** để nhận diện pipeline được kích hoạt bằng trigger token.
- Bảo vệ token, giới hạn ref và xử lý các lỗi API thường gặp.

## 1. Pipeline trigger token dùng để làm gì?

Trigger token là credential dành cho endpoint Pipeline Triggers API. Hệ thống có token có thể gửi yêu cầu POST để tạo pipeline trong dự án chứa token. Request chỉ định branch hoặc tag cần chạy bằng trường **ref**.

Các tình huống thường gặp:

- Một hệ thống CI khác hoàn tất build và muốn yêu cầu GitLab chạy kiểm thử hoặc triển khai tiếp.
- Một webhook nhận sự kiện từ hệ thống ngoài và kích hoạt pipeline của dự án.
- Một hệ thống phát hành muốn yêu cầu pipeline chạy trên tag phiên bản đã tạo.
- Một bộ điều phối nội bộ muốn truyền lựa chọn môi trường hoặc chế độ kiểm thử vào pipeline.

Trigger token phù hợp khi bên gọi nằm ngoài GitLab hoặc cần một credential riêng chỉ để kích hoạt pipeline của dự án đích. Nó không phải token tổng quát để đọc source, sửa issue hoặc gọi mọi API của GitLab.

## 2. Phạm vi và quyền của trigger token

Mỗi trigger token được tạo trong một dự án cụ thể. Khi gọi API, trường project ID hoặc đường dẫn URL-encoded xác định dự án đích; token phải thuộc dự án đó.

Token **mô phỏng quyền truy cập dự án và quyền của người dùng đã tạo token**. Điều này có một số hệ quả:

- Token được tạo bởi một người có quyền trong dự án và yêu cầu được xử lý theo quyền của người đó.
- Quyền truy cập branch/tag được bảo vệ và các điều kiện bảo vệ môi trường vẫn cần được tôn trọng.
- Token không tự cấp quyền cao hơn quyền của chủ sở hữu.
- Khi người tạo token mất quyền hoặc vai trò của họ thay đổi, cần rà soát lại token và các pipeline đang phụ thuộc vào nó.
- Một token của dự án A không trở thành credential dùng chung để kích hoạt pipeline của dự án B; hãy tạo token trong dự án đích B.

Để tạo trigger token qua giao diện, người dùng cần vai trò **Maintainer** hoặc **Owner** trong dự án. Token được tạo tại:

**Project → Settings → CI/CD → Pipeline trigger tokens → Add new token**

Nhập mô tả để nhận diện hệ thống sử dụng token, sau đó tạo và lưu giá trị token vào nơi quản lý secret phù hợp. Giao diện cho phép người tạo xem đầy đủ token do mình tạo; token do thành viên khác tạo chỉ hiển thị bốn ký tự đầu để nhận diện.

### Phạm vi token không đồng nghĩa quyền deploy

Một trigger token có thể tạo pipeline cho ref mà chủ sở hữu token có quyền sử dụng, nhưng điều đó không tự động bỏ qua mọi kiểm soát phát hành. Protected branches, protected tags, protected environments, approval rules, quyền deploy và điều kiện trong pipeline vẫn áp dụng.

Ví dụ, nếu pipeline có job triển khai production, hãy giới hạn job bằng rules theo ref đáng tin cậy và cấu hình môi trường production được bảo vệ. Không xem việc sở hữu trigger token là lý do để bỏ qua phê duyệt hoặc quyền triển khai.

## 3. Tạo trigger token và quản lý vòng đời

Có thể tạo token từ giao diện dự án hoặc qua API quản lý trigger token. Các endpoint quản lý phổ biến:

| Thao tác | Endpoint | Mục đích |
|---|---|---|
| Liệt kê token | **GET /projects/:id/triggers** | Xem các trigger token của dự án; thông tin token hiển thị theo quyền của người gọi. |
| Tạo token | **POST /projects/:id/triggers** | Tạo token mới với trường mô tả. |
| Xem một token | **GET /projects/:id/triggers/:trigger_id** | Xem thông tin token theo ID. |
| Cập nhật mô tả | **PUT /projects/:id/triggers/:trigger_id** | Đổi mô tả để phản ánh hệ thống đang dùng. |
| Xóa token | **DELETE /projects/:id/triggers/:trigger_id** | Thu hồi token không còn sử dụng. |

Ví dụ tạo token qua API quản lý:

~~~sh
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_ADMIN_TOKEN" \
  --form "description=external-release-service" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/triggers"
~~~

API quản lý cần một access token có quyền phù hợp để quản trị trigger token. Đây là bước quản trị, khác với việc dùng trigger token để tạo pipeline. Response khi tạo chứa giá trị token; hãy chuyển nó trực tiếp vào secret manager hoặc kho CI/CD variable được bảo vệ, không lưu response vào log hoặc artifact.

Khi token không còn cần thiết, thu hồi trong **Settings → CI/CD → Pipeline trigger tokens** hoặc dùng endpoint DELETE. Token đã thu hồi không thể được thêm lại; nếu cần tiếp tục tích hợp, hãy tạo token mới và cập nhật hệ thống gọi trước khi xóa token cũ.

Nên đặt mô tả rõ theo hệ thống và mục đích, ví dụ **nightly-integration-gateway** hoặc **release-orchestrator**. Định kỳ rà soát mô tả, thời điểm sử dụng gần nhất và chủ sở hữu để tìm token không còn được dùng.

## 4. Gọi Pipeline Triggers API

Endpoint kích hoạt pipeline:

**POST /api/v4/projects/:id/trigger/pipeline**

Request cần có:

| Trường | Bắt buộc | Ý nghĩa |
|---|---|---|
| **id** | Có | Project ID hoặc đường dẫn dự án đã URL-encode. |
| **ref** | Có | Tên branch hoặc tag cần chạy. |
| **token** | Có | Trigger token của dự án đích. |
| **inputs** | Không | Các pipeline inputs được khai báo trong cấu hình. |
| **variables** | Không | Các pipeline variables dạng cặp tên/giá trị. |

Ví dụ dùng cURL với dữ liệu multipart:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --form "token=$PIPELINE_TRIGGER_TOKEN" \
  --form "ref=main" \
  "$GITLAB_URL/api/v4/projects/$TARGET_PROJECT_ID/trigger/pipeline"
~~~

Request gửi token trong phần form body. Không dùng GET để tạo pipeline. Có thể dùng project ID dạng số hoặc đường dẫn dự án đã URL-encode; ref phải là branch hoặc tag tồn tại trong dự án đích.

Nếu request thành công, API trả về thông tin pipeline vừa tạo, gồm pipeline ID, ref, trạng thái ban đầu và nguồn. Với trigger token, trường **source** có giá trị **trigger**.

### Truyền biến cho pipeline được kích hoạt

Có thể truyền CI/CD variables dưới dạng **variables[KEY]=VALUE**:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --form "token=$PIPELINE_TRIGGER_TOKEN" \
  --form "ref=main" \
  --form "variables[RUN_SMOKE_TESTS]=true" \
  --form "variables[DEPLOY_REGION]=ap-southeast-1" \
  "$GITLAB_URL/api/v4/projects/$TARGET_PROJECT_ID/trigger/pipeline"
~~~

Các biến được truyền trong trigger request có độ ưu tiên cao và có thể ghi đè biến cùng tên ở những cấp khác. Vì vậy:

- Tránh đặt tên trùng với predefined variables như **CI_COMMIT_SHA** hoặc **CI_PIPELINE_SOURCE**.
- Không cho bên gọi tự đặt các biến điều khiển quyền hoặc bỏ qua kiểm tra bảo mật.
- Không truyền password hoặc token khác qua pipeline variables nếu có secret store phù hợp.
- Lưu ý các biến được truyền có thể xuất hiện trong thông tin pipeline/job đối với người có quyền xem.

### Ưu tiên pipeline inputs cho tham số có cấu trúc

GitLab hỗ trợ truyền **pipeline inputs** qua Pipeline Triggers API. Inputs được khai báo trong **spec:inputs** của cấu hình pipeline và được xác thực theo kiểu, options hoặc regex đã định nghĩa.

Ví dụ cấu hình pipeline:

~~~yaml
spec:
  inputs:
    environment:
      type: string
      description: "Môi trường chạy"
      options: [staging, production]
      default: staging
    run-smoke-tests:
      type: boolean
      default: true
---

deploy:
  stage: deploy
  script:
    - ./deploy.sh "$[[ inputs.environment ]]"
    - if [ "$[[ inputs.run-smoke-tests ]]" = "true" ]; then ./smoke-test.sh; fi
~~~

Request truyền inputs:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --form "token=$PIPELINE_TRIGGER_TOKEN" \
  --form "ref=main" \
  --form "inputs[environment]=staging" \
  --form "inputs[run-smoke-tests]=true" \
  "$GITLAB_URL/api/v4/projects/$TARGET_PROJECT_ID/trigger/pipeline"
~~~

Giá trị input được GitLab xác thực theo khai báo. Nếu truyền environment=production nhưng cấu hình chỉ cho phép staging, request không tạo pipeline hợp lệ. Inputs phù hợp với tham số điều khiển có kiểu và tập giá trị rõ ràng; CI/CD variables vẫn hữu ích cho dữ liệu môi trường hoặc tích hợp tương thích cũ.

Hỗ trợ inputs trong trigger API được giới thiệu ở GitLab 17.10, bật trên các offering từ 17.11 và generally available từ 18.1. Với GitLab Self-Managed, kiểm tra phiên bản instance trước khi sử dụng. Inputs không phải nơi lưu secrets.

## 5. Nhận diện pipeline được kích hoạt bằng trigger token

GitLab cung cấp các predefined variables để cấu hình job theo nguồn pipeline:

| Biến | Giá trị hoặc ý nghĩa |
|---|---|
| **CI_PIPELINE_SOURCE** | **trigger** khi pipeline được tạo bằng Pipeline Triggers API với trigger token. |
| **CI_PIPELINE_TRIGGERED** | **true** trong pipeline được kích hoạt bằng trigger token. |
| **CI_COMMIT_REF_NAME** | Tên branch hoặc tag được yêu cầu chạy. |
| **CI_COMMIT_SHA** | Commit SHA mà pipeline chạy trên đó. |

Ví dụ chỉ chạy một job đồng bộ khi pipeline được gọi từ hệ thống bên ngoài bằng trigger token:

~~~yaml
external_sync:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
    - when: never
  script:
    - ./ci/external-sync.sh
~~~

Rules được đánh giá khi GitLab tạo pipeline. Hãy bảo đảm **workflow:rules** ở cấp pipeline không loại nguồn trigger nếu dự án cần nhận loại request này.

Không nhầm nguồn **trigger** với **pipeline**:

- **trigger**: Pipeline Triggers API được gọi bằng pipeline trigger token.
- **pipeline**: multi-project pipeline được khởi chạy bằng **CI_JOB_TOKEN** hoặc trigger keyword trong cấu hình CI/CD.
- **parent_pipeline**: child pipeline được tạo từ pipeline cha trong cùng dự án.
- **schedule**: pipeline được tạo theo lịch chạy.

Sự phân biệt này giúp job chỉ chạy trong đúng loại pipeline. Ví dụ, nếu một job cần xác định downstream pipeline do một job GitLab khác kích hoạt, điều kiện CI_PIPELINE_SOURCE bằng pipeline phù hợp hơn trigger.

## 6. Trigger token, CI_JOB_TOKEN và access token khác nhau thế nào?

Các loại token này có phạm vi và cách dùng khác nhau. Chọn loại token theo nguồn gọi và mức quyền cần thiết.

| Cơ chế | Mục đích chính | Phạm vi và đặc điểm |
|---|---|---|
| Pipeline trigger token | Hệ thống bên ngoài yêu cầu chạy branch/tag pipeline trong dự án gắn token. | Gắn với dự án và quyền của người tạo; pipeline có source trigger; không phải credential API tổng quát. |
| **CI_JOB_TOKEN** | Job đang chạy tương tác với dự án hoặc kích hoạt multi-project pipeline. | Token ngắn hạn do GitLab cấp cho job; quyền bị giới hạn theo allowlist và endpoint được hỗ trợ; downstream pipeline được liên kết với upstream. |
| Personal access token (PAT) | Gọi GitLab API thay mặt người dùng cho nhiều thao tác. | Quyền phụ thuộc scope và vai trò; thường rộng hơn mức cần thiết nếu chỉ muốn trigger pipeline. |
| Project/group access token | Tích hợp tự động hóa cần quyền API trong phạm vi project/group. | Có role và scope; phù hợp khi hệ thống cần nhiều thao tác API ngoài việc tạo pipeline. |
| Pipeline schedule | Chạy pipeline theo thời gian định kỳ. | Dùng lịch và danh tính owner của schedule; không cần dịch vụ ngoài gọi API mỗi lần đến giờ. |

### Khi nào dùng trigger token?

Dùng trigger token khi một dịch vụ bên ngoài cần gọi một endpoint đơn giản để chạy pipeline trên branch hoặc tag của dự án đích. Token được tạo riêng cho tích hợp và có thể thu hồi độc lập.

### Khi nào dùng CI_JOB_TOKEN?

Nếu một job GitLab cần kích hoạt pipeline của dự án khác, hãy cân nhắc **trigger** keyword hoặc Pipeline Triggers API với **CI_JOB_TOKEN**. Cách này giữ quan hệ upstream/downstream trong GitLab và token chỉ tồn tại trong thời gian job chạy. Quyền truy cập dự án đích còn phụ thuộc cấu hình allowlist và các quyền CI_JOB_TOKEN được hỗ trợ.

Khi dùng CI_JOB_TOKEN với Pipeline Triggers API, pipeline được kích hoạt là multi-project pipeline và có source **pipeline**. Nếu dùng trigger token trong một job để gọi API, pipeline mới có source **trigger** và job gọi không được liên kết với upstream pipeline theo cùng cách.

### Khi nào dùng PAT hoặc access token?

Nếu hệ thống cần tạo issue, đọc repository, quản lý release hoặc gọi nhiều API khác, một access token với scope tối thiểu có thể phù hợp hơn. Nếu chỉ cần kích hoạt pipeline, không nên cấp PAT với quyền API rộng khi trigger token đã đáp ứng nhu cầu.

## 7. Kích hoạt pipeline qua webhook

Một webhook có thể gọi endpoint trigger theo ref:

~~~text
https://gitlab.example.com/api/v4/projects/123/ref/main/trigger/pipeline?token=<trigger-token>
~~~

Trong dạng URL này, main là ref của dự án nhận trigger. Nếu tên ref có dấu gạch chéo, cần URL-encode ref. Token nằm trong query string nên có nguy cơ xuất hiện trong log proxy, lịch sử URL hoặc hệ thống giám sát; chỉ dùng dạng này khi webhook sender yêu cầu và có biện pháp bảo vệ log phù hợp. Khi có thể kiểm soát request, ưu tiên POST form body như các ví dụ trước.

Trong pipeline được tạo từ webhook, GitLab cung cấp biến file **TRIGGER_PAYLOAD** chứa payload webhook và các giá trị variables/inputs của request. Có thể đọc nội dung bằng:

~~~sh
cat "$TRIGGER_PAYLOAD"
~~~

Payload được cung cấp dưới dạng file-type variable và chịu giới hạn kích thước của file-type variables. Nếu payload quá lớn, pipeline có thể không được tạo. Hãy giảm nội dung webhook hoặc dùng endpoint phù hợp khác khi cần truyền dữ liệu lớn.

Không dùng webhook **pipeline events** để kích hoạt pipeline khác một cách trực tiếp nếu điều đó tạo vòng lặp: pipeline được tạo có thể phát sinh một pipeline event mới. GitLab có thể từ chối request để ngăn trigger loop. Hãy chọn sự kiện webhook có chủ đích như push hoặc tag event và thiết kế điều kiện chống lặp.

## 8. Bảo vệ trigger token

Trigger token là secret có thể cho phép người sở hữu nó yêu cầu GitLab thực thi pipeline dưới quyền dự án của chủ sở hữu token. Nếu pipeline có job đọc biến CI/CD, deploy, publish package hoặc push image, token bị lộ có thể trở thành đường vào các hoạt động đó.

Áp dụng các nguyên tắc sau:

1. **Lưu bằng secret manager hoặc CI/CD variable được masked.** Với token chỉ dùng ở protected refs, đánh dấu variable là protected.
2. **Không commit token vào repository.** Không ghi token trong Dockerfile, shell script, .gitlab-ci.yml, issue hoặc tài liệu công khai.
3. **Ưu tiên POST body.** Tránh đặt token trong query string vì URL có thể được ghi log.
4. **Không bật shell tracing khi dùng token.** Tránh set -x, echo hoặc in toàn bộ môi trường.
5. **Tạo token riêng theo tích hợp.** Không dùng chung một token cho nhiều hệ thống không liên quan; như vậy có thể thu hồi riêng khi một tích hợp bị ngừng hoặc lộ.
6. **Giới hạn ref và job.** Dùng rules, protected branches/tags và protected environments để chỉ cho phép công việc nhạy cảm chạy từ ref phù hợp.
7. **Không truyền secret khác qua variables.** Dùng secret provider hoặc protected variables cho credential mà job thực sự cần.
8. **Rà soát và thu hồi.** Kiểm tra mô tả, owner và lần sử dụng gần nhất; thu hồi token không còn cần.

Ví dụ dùng token lưu trong masked variable của một job ở dự án nguồn:

~~~yaml
request_target_pipeline:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - >
      curl --fail --silent --show-error
      --request POST
      --form "token=$TARGET_PIPELINE_TRIGGER_TOKEN"
      --form "ref=main"
      --form "inputs[environment]=staging"
      "$TARGET_GITLAB_URL/api/v4/projects/$TARGET_PROJECT_ID/trigger/pipeline"
~~~

TARGET_PIPELINE_TRIGGER_TOKEN, TARGET_GITLAB_URL và TARGET_PROJECT_ID được cung cấp qua CI/CD variables. Token chỉ nên được cấp cho job và ref cần sử dụng. Nếu job chạy từ merge request không đáng tin cậy, không đưa biến protected hoặc quyền trigger nhạy cảm vào môi trường đó.

## 9. Chẩn đoán lỗi khi gọi trigger API

| Kết quả hoặc dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| 401 Unauthorized | Token sai, bị thu hồi hoặc không được gửi đúng. | Kiểm tra secret variable, token của đúng dự án và cách gửi form. |
| 404 Not Found | Dùng sai endpoint, project ID/path hoặc dùng PAT thay cho trigger token ở endpoint này. | Dùng đúng Pipeline Triggers API, project đích và trigger token. |
| 400 Bad Request | Ref không tồn tại, input không hợp lệ hoặc cấu hình workflow loại nguồn trigger. | Kiểm tra branch/tag, spec:inputs và workflow:rules. |
| 403 Forbidden với webhook | Có thể webhook pipeline event tạo vòng lặp hoặc request không được phép. | Dùng sự kiện webhook phù hợp và kiểm tra quyền của token owner. |
| Pipeline được tạo nhưng job cần thiết không chạy. | rules dựa trên CI_PIPELINE_SOURCE không khớp giá trị trigger. | Kiểm tra CI_PIPELINE_SOURCE, CI_PIPELINE_TRIGGERED và rules của job. |
| Job nhận giá trị biến ngoài dự kiến. | Trigger variables có độ ưu tiên cao và ghi đè biến cùng tên. | Dùng pipeline inputs có xác thực; tránh trùng tên biến quan trọng. |
| Pipeline không có quyền deploy production. | Token owner không có quyền tương ứng hoặc protected environment yêu cầu phê duyệt. | Rà soát quyền owner, protected refs và deployment approvals. |
| Request thành công nhưng pipeline không gắn với pipeline nguồn. | Trigger token được dùng từ một job khác để gọi API. | Nếu cần quan hệ downstream, cân nhắc CI_JOB_TOKEN và trigger keyword. |

Khi kiểm tra response, lưu lại mã HTTP, thông báo lỗi và pipeline URL/ID nếu có; không ghi token hoặc toàn bộ request chứa secret vào log. Nếu API trả về lỗi 400, kiểm tra cả workflow:rules: một rule loại CI_PIPELINE_SOURCE bằng trigger có thể khiến pipeline không được tạo dù token hợp lệ.

## 10. Quy trình triển khai trigger token

Khi tích hợp một hệ thống ngoài với GitLab:

1. **Chọn dự án đích và ref:** xác định chính xác nơi pipeline cần chạy.
2. **Xác định quyền cần thiết:** chọn người tạo token có quyền phù hợp, đặc biệt với protected branch/tag và environment.
3. **Tạo token riêng:** đặt mô tả theo hệ thống tích hợp và mục đích.
4. **Lưu secret:** đưa token vào secret manager hoặc masked/protected CI/CD variable.
5. **Khai báo inputs:** dùng spec:inputs cho các tham số pipeline cần xác thực; chỉ dùng variables khi phù hợp.
6. **Gọi POST endpoint:** truyền token, ref và inputs/variables theo request body.
7. **Kiểm tra response:** xác nhận pipeline ID, ref, trạng thái và source trigger.
8. **Kiểm tra rules:** bảo đảm workflow và job cho phép nguồn trigger cần thiết.
9. **Kiểm tra quyền phát hành:** protected refs, protected environments và approval rules vẫn được áp dụng.
10. **Kiểm tra vận hành:** theo dõi log và lần sử dụng gần nhất; thu hồi token khi tích hợp kết thúc hoặc có dấu hiệu lộ.

## 11. Tự kiểm tra

**Tình huống 1:** Một dịch vụ ngoài cần chạy pipeline trên branch main của dự án deployment. Token nên được tạo ở dự án nào?

Đáp án: tạo token trong dự án deployment, vì token gắn với dự án đích mà endpoint trigger sẽ tạo pipeline.

**Tình huống 2:** Một Maintainer tạo trigger token, sau đó vai trò của người này trong dự án bị hạ xuống Developer. Pipeline cần triển khai vào protected environment chỉ cho Maintainer được deploy. Token có tự vượt qua giới hạn đó không?

Đáp án: không. Trigger token mô phỏng quyền dự án của người tạo. Protected environment và quyền deploy vẫn áp dụng; token không tự nâng quyền.

**Tình huống 3:** Một request trigger truyền variables[CI_PIPELINE_SOURCE]=push. Vì sao đây là thiết kế nguy hiểm?

Đáp án: pipeline variables có độ ưu tiên cao và có thể ghi đè biến cùng tên, làm job hiểu sai nguồn pipeline và chạy nhánh logic ngoài dự kiến. Không ghi đè predefined variables; dùng inputs có kiểu và ràng buộc cho tham số điều khiển.

**Tình huống 4:** Một job GitLab cần kích hoạt pipeline ở dự án khác và muốn thể hiện quan hệ upstream/downstream trong GitLab. Nên cân nhắc cơ chế nào?

Đáp án: dùng trigger keyword với CI_JOB_TOKEN hoặc Pipeline Triggers API được xác thực bằng CI_JOB_TOKEN. Cơ chế này tạo multi-project pipeline và liên kết với upstream job.

**Tình huống 5:** Vì sao nên truyền token trong POST form body thay vì query string?

Đáp án: URL có thể xuất hiện trong access log, proxy log, lịch sử hoặc hệ thống giám sát. POST body giảm nguy cơ token bị lộ qua URL; vẫn cần masked variable và tránh shell tracing.

**Tình huống 6:** API trả 400 dù token hợp lệ và branch tồn tại. Một nguyên nhân trong .gitlab-ci.yml có thể là gì?

Đáp án: workflow:rules có thể loại pipeline khi CI_PIPELINE_SOURCE bằng trigger. Hãy kiểm tra workflow rules và cho phép nguồn trigger nếu tích hợp cần chạy.

Pipeline trigger token tạo cầu nối đơn giản giữa hệ thống bên ngoài và GitLab CI/CD. Token gắn với dự án và quyền của người tạo; request chọn ref và có thể truyền inputs hoặc variables. Khi chọn đúng loại token, giữ secret an toàn và để protected refs/environment tiếp tục kiểm soát quyền phát hành, pipeline có thể được kích hoạt tự động mà vẫn giữ được ranh giới quyền phù hợp.

## Tài liệu tham khảo

- [GitLab: Trigger pipelines with the API](https://docs.gitlab.com/ci/triggers/)
- [GitLab Pipeline Triggers API](https://docs.gitlab.com/api/pipeline_triggers/)
- [GitLab Pipelines API](https://docs.gitlab.com/api/pipelines/)
- [GitLab CI/CD variables](https://docs.gitlab.com/ci/variables/)
- [GitLab CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
- [GitLab CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
