# Pipeline từ API, trigger token và pipeline khác

Bài học thuộc chương **Nguồn pipeline** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Pipeline có thể bắt đầu từ nhiều nguồn: một lần push, merge request, lịch chạy, thao tác trên giao diện, lời gọi API hoặc một pipeline khác. Khi tích hợp GitLab với hệ thống bên ngoài, cần chọn đúng cách xác thực và endpoint để tạo pipeline. Khi chia quy trình thành nhiều dự án hoặc nhiều pipeline con, cần hiểu quan hệ cha-con, quyền truy cập và trạng thái mà pipeline nguồn nhận được.

Sau bài học, bạn có thể:

- Phân biệt tạo pipeline bằng Pipelines API với kích hoạt pipeline bằng trigger token.
- Gửi yêu cầu trigger an toàn, truyền ref và biến đầu vào có kiểm soát.
- Nhận diện giá trị CI_PIPELINE_SOURCE tương ứng với từng loại pipeline.
- Thiết kế child pipeline và multi-project pipeline bằng từ khóa trigger.
- Chọn cơ chế phù hợp cho tích hợp bên ngoài, phân chia cấu hình và triển khai qua dự án khác.

## 1. Nguồn tạo pipeline và CI_PIPELINE_SOURCE

GitLab gắn mỗi pipeline với một nguồn kích hoạt. Biến CI_PIPELINE_SOURCE cho biết pipeline được tạo bằng cách nào. Bạn có thể dùng biến này trong rules:if để chọn job phù hợp với từng loại sự kiện.

| Nguồn kích hoạt | Giá trị CI_PIPELINE_SOURCE thường dùng | Ví dụ |
|---|---|---|
| Push commit hoặc tag | push | Developer push mã lên repository. |
| Chạy pipeline từ giao diện | web | Người dùng chọn Run pipeline. |
| Tạo pipeline bằng Pipelines API | api | Hệ thống tích hợp gọi API tạo pipeline với API access token. |
| Kích hoạt bằng pipeline trigger token | trigger | Hệ thống bên ngoài gọi endpoint trigger pipeline. |
| Pipeline từ dự án khác | pipeline | Một multi-project pipeline kích hoạt pipeline ở dự án đích. |
| Child pipeline | parent_pipeline | Job trigger tạo pipeline con trong cùng dự án. |
| Lịch chạy | schedule | Pipeline được khởi chạy theo lịch. |
| Merge request | merge_request_event | Pipeline chạy cho một merge request. |

Các giá trị này giúp cấu hình phản ứng theo ngữ cảnh. Ví dụ, job chỉ chạy khi pipeline được kích hoạt bởi hệ thống bên ngoài có thể dùng:

~~~yaml
external_request_job:
  stage: validate
  script:
    - echo "Handling an externally requested pipeline"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
~~~

Điều kiện trên dành cho pipeline được tạo qua trigger token. Nếu hệ thống gọi Pipelines API để tạo pipeline, nguồn là api và điều kiện cần đổi tương ứng. Nếu một dự án khác kích hoạt pipeline bằng cơ chế multi-project, pipeline đích có nguồn pipeline. Child pipeline có nguồn parent_pipeline.

Không suy luận nguồn chỉ từ việc có biến CI/CD do hệ thống ngoài truyền vào. Hãy kiểm tra CI_PIPELINE_SOURCE và thông tin pipeline trên giao diện để xác định chính xác cách pipeline được tạo.

## 2. Hai API khác nhau: tạo pipeline và trigger pipeline

GitLab cung cấp hai endpoint có mục đích gần nhau nhưng cơ chế xác thực và giá trị nguồn pipeline khác nhau.

| Cơ chế | Endpoint | Xác thực | CI_PIPELINE_SOURCE |
|---|---|---|---|
| Tạo pipeline qua Pipelines API | POST /projects/:id/pipeline | API access token có quyền phù hợp và scope api | api |
| Trigger pipeline bằng trigger token | POST /projects/:id/trigger/pipeline | Pipeline trigger token của dự án | trigger |

Pipelines API phù hợp khi một ứng dụng tích hợp cần tạo pipeline bằng API access token có quyền gọi API. Trigger endpoint phù hợp khi hệ thống bên ngoài chỉ cần yêu cầu dự án chạy pipeline trên một ref với các biến đầu vào được cung cấp. Trigger token có phạm vi sử dụng hẹp hơn API access token.

Trong cả hai trường hợp, dự án phải tồn tại, ref phải hợp lệ và người dùng hoặc token phải có quyền cần thiết. Nếu ref là protected branch hoặc protected tag, quyền chạy pipeline còn phụ thuộc chính sách bảo vệ của dự án.

### Tạo pipeline bằng Pipelines API

Ví dụ dưới đây gọi endpoint tạo pipeline bằng API access token. Thay địa chỉ GitLab, project ID và ref bằng giá trị của môi trường triển khai:

~~~sh
curl --request POST \
  --header "PRIVATE-TOKEN: $API_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "ref": "main",
    "variables": [
      {"key": "DEPLOY_ENV", "value": "staging"}
    ]
  }' \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline"
~~~

API access token cần scope api và phải thuộc người dùng hoặc tài khoản có quyền tạo pipeline trong dự án. Endpoint trả về thông tin pipeline được tạo, trong đó có thể dùng ID, ref, SHA, trạng thái và web_url để theo dõi kết quả. Bảo vệ API_TOKEN như một bí mật có quyền truy cập API; không ghi token vào repository hoặc log.

### Trigger pipeline bằng trigger token

Khi chỉ cần kích hoạt một pipeline, có thể tạo pipeline trigger token trong phần Settings > CI/CD > Pipeline triggers của dự án. Đặt tên để nhận diện hệ thống tích hợp, tạo token và lưu token ở nơi quản lý secrets. Giao diện có thể thay đổi theo phiên bản GitLab.

Endpoint trigger pipeline nhận project ID, token và ref. Ví dụ:

~~~sh
curl --request POST \
  --form "token=$TRIGGER_TOKEN" \
  --form "ref=$TARGET_REF" \
  --form "variables[DEPLOY_ENV]=staging" \
  --form "variables[RELEASE_REASON]=external-request" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/trigger/pipeline"
~~~

Trong đó:

- TRIGGER_TOKEN là pipeline trigger token của dự án đích.
- TARGET_REF là tên branch hoặc tag mà pipeline cần chạy.
- PROJECT_ID là ID số của dự án; endpoint cũng hỗ trợ đường dẫn dự án đã URL encode.
- Các trường variables truyền biến pipeline theo dạng variables[KEY].

Request dùng POST và truyền token trong phần thân form. Tránh đưa token vào query string hoặc URL vì URL có thể bị ghi lại trong lịch sử, proxy, log truy cập hoặc hệ thống giám sát. Không bật chế độ debug của curl trong môi trường có thể lưu lại header hoặc dữ liệu nhạy cảm.

Trigger token không phải API access token và không cấp quyền gọi toàn bộ GitLab API. Nó được dùng để kích hoạt pipeline trong dự án gắn với token. Token có liên hệ với người tạo; nếu người đó mất quyền cần thiết trong dự án, tích hợp có thể ngừng hoạt động. Hãy quản lý chủ sở hữu token và kiểm tra quyền khi thay đổi thành viên dự án.

Endpoint trigger cũng có thể nhận CI_JOB_TOKEN từ một job đang chạy nếu dự án và phiên bản GitLab cho phép. Trường hợp này khác với pipeline trigger token: pipeline được tạo theo mô hình multi-project và CI_PIPELINE_SOURCE ở pipeline đích là pipeline. CI_JOB_TOKEN có thời hạn ngắn và quyền giới hạn theo job, nhưng vẫn phải kiểm tra quyền truy cập của job token, allowlist và quyền của người chạy pipeline.

## 3. Truyền biến đầu vào cho pipeline được kích hoạt

Pipeline trigger có thể nhận biến để điều chỉnh hành vi job. Ví dụ, hệ thống phát hành có thể gửi tên môi trường hoặc mã yêu cầu:

~~~yaml
deploy_requested_environment:
  stage: deploy
  script:
    - ./deploy.sh "$DEPLOY_ENV"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
~~~

Khi trigger endpoint nhận variables[DEPLOY_ENV]=staging, biến DEPLOY_ENV có thể được job đọc trong script. Cần thống nhất tên biến và ý nghĩa giữa hệ thống gửi yêu cầu với dự án nhận pipeline.

Biến truyền lúc tạo pipeline có thể có độ ưu tiên cao hơn biến được định nghĩa ở các cấp thấp hơn trong dự án. Vì vậy, đừng để biến đầu vào tùy ý ghi đè tên biến quan trọng như môi trường đích, cờ bảo mật hoặc thông tin triển khai mà không kiểm tra. Một số nguyên tắc nên áp dụng:

- Chỉ chấp nhận tập giá trị đã định trước, ví dụ staging hoặc production.
- Kiểm tra ref và môi trường ở phía pipeline nhận; không tin dữ liệu từ request chỉ vì request có token hợp lệ.
- Không truyền mật khẩu, private key hoặc token như biến thông thường nếu có thể dùng CI/CD variables được bảo vệ hoặc secret provider.
- Không in toàn bộ môi trường hoặc giá trị biến nhạy cảm trong job log.
- Hạn chế quyền sửa pipeline và quyền chạy trên protected branch.

Nếu cần dữ liệu đầu vào có cấu trúc và muốn xác định hợp đồng đầu vào rõ ràng, hãy xem tính năng pipeline inputs của phiên bản GitLab đang sử dụng. Inputs có kiểu và ràng buộc khai báo trong cấu hình, phù hợp để giới hạn các giá trị mà pipeline chấp nhận. Khả năng hỗ trợ và cú pháp phụ thuộc phiên bản GitLab; kiểm tra tài liệu của phiên bản triển khai trước khi dùng. Variables vẫn hữu ích cho cấu hình môi trường và tương thích tích hợp hiện có.

### Kiểm tra biến đầu vào trước khi triển khai

Ví dụ sau giới hạn môi trường triển khai:

~~~yaml
deploy:
  stage: deploy
  script:
    - |
      case "$DEPLOY_ENV" in
        staging)
          ./deploy.sh staging
          ;;
        production)
          ./deploy.sh production
          ;;
        *)
          echo "Unsupported DEPLOY_ENV"
          exit 1
          ;;
      esac
  rules:
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
~~~

Danh sách cho phép trong script giúp chặn các giá trị ngoài dự kiến. Với môi trường production, nên bổ sung các điều kiện bảo vệ như protected environment, phê duyệt triển khai và quyền chạy job theo chính sách của dự án.

## 4. Dùng trigger token từ hệ thống bên ngoài

Một hệ thống ngoài GitLab có thể gọi trigger endpoint khi có sự kiện cần build hoặc phát hành, chẳng hạn:

- Hệ thống quản lý yêu cầu tạo bản thử nghiệm.
- Công cụ phát hành muốn yêu cầu dự án triển khai một phiên bản đã được phê duyệt.
- Hệ thống điều phối cần chạy kiểm tra tích hợp sau khi một thành phần khác hoàn tất.

Luồng tổng quát:

~~~mermaid
sequenceDiagram
    participant X as Hệ thống bên ngoài
    participant G as GitLab Trigger API
    participant P as Pipeline dự án
    participant R as Runner
    X->>G: POST token, ref, variables
    G->>G: Xác thực token và kiểm tra ref
    G->>P: Tạo pipeline source=trigger
    G-->>X: Trả thông tin pipeline
    P->>R: Lập lịch các job
    R->>P: Cập nhật trạng thái job
    X->>G: Tra cứu pipeline theo ID (nếu cần)
~~~

Phản hồi từ API xác nhận pipeline đã được tạo và cung cấp ID hoặc đường dẫn để theo dõi. Điều đó không đồng nghĩa các job đã thành công. Nếu hệ thống bên ngoài cần biết kết quả cuối cùng, nó phải theo dõi pipeline theo ID bằng API phù hợp hoặc nhận callback từ một cơ chế tích hợp được thiết kế riêng.

Không nên gọi API lặp liên tục khi chưa có phản hồi rõ ràng. Lưu ID pipeline đã tạo và sử dụng ID đó để truy vấn trạng thái. Nếu request bị timeout sau khi GitLab đã tạo pipeline, hãy kiểm tra lịch sử hoặc trạng thái liên quan trước khi gửi lại để tránh tạo nhiều pipeline trùng lặp.

### Quản lý trigger token

Trigger token là bí mật có thể kích hoạt pipeline, vì vậy cần quản lý như một credential:

1. Tạo token riêng cho từng tích hợp hoặc mục đích để có thể thu hồi độc lập.
2. Lưu token trong secret manager của hệ thống ngoài hoặc CI/CD variable được bảo vệ; tránh commit token vào mã nguồn.
3. Giới hạn quyền truy cập vào token và log của hệ thống gửi request.
4. Theo dõi hoạt động bất thường và thay token theo quy trình quản lý credential.
5. Thu hồi token khi tích hợp ngừng sử dụng hoặc khi nghi ngờ token bị lộ.

Nếu token bị lộ, người khác có thể kích hoạt pipeline theo quyền và chính sách của dự án. Họ có thể gây tiêu tốn runner, tạo artifact hoặc khởi chạy job có tác động đến môi trường. Vì vậy, pipeline nhận trigger phải kiểm tra đầu vào và bảo vệ các bước có tác động bên ngoài.

## 5. Pipeline con trong cùng dự án

Child pipeline là một pipeline riêng được tạo bởi job trigger trong pipeline cha. Hai pipeline thuộc cùng dự án và thường cùng commit/ref, nhưng có cấu hình pipeline riêng. Mô hình này hữu ích khi cấu hình lớn, có thể chia theo thành phần hoặc cần sinh cấu hình pipeline động.

Ví dụ pipeline cha gọi một cấu hình con nằm trong repository:

~~~yaml
stages:
  - validate
  - components

validate:
  stage: validate
  script:
    - echo "Validate repository"

run_component_pipeline:
  stage: components
  trigger:
    include:
      - local: ci/component-pipeline.yml
    strategy: mirror
~~~

File ci/component-pipeline.yml là cấu hình của child pipeline. Job trong pipeline con có thể nhận biết nguồn bằng:

~~~yaml
child_job:
  script:
    - echo "Running child pipeline job"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
~~~

Trong parent-child pipeline, CI_PIPELINE_SOURCE của pipeline con là parent_pipeline. Job trigger ở pipeline cha tạo quan hệ giữa hai pipeline; pipeline con có thể có stage và job riêng.

Với GitLab hỗ trợ strategy: mirror, trạng thái của job trigger phản ánh trạng thái pipeline con và pipeline cha có thể chờ pipeline con hoàn tất. Trên phiên bản cũ hơn, strategy: depend được dùng cho mục đích chờ và truyền trạng thái; hãy kiểm tra khả năng hỗ trợ của phiên bản đang vận hành. Nếu bỏ strategy, job trigger mặc định có thể hoàn tất sau khi pipeline con được tạo, không nhất thiết chờ toàn bộ pipeline con kết thúc.

### Pipeline con được sinh động

Một job có thể tạo file cấu hình YAML rồi dùng artifact của job đó để khởi chạy child pipeline:

~~~yaml
generate_child_config:
  stage: validate
  script:
    - ./generate-ci-config.sh > generated-child.yml
  artifacts:
    paths:
      - generated-child.yml

run_generated_child:
  stage: components
  needs:
    - job: generate_child_config
      artifacts: true
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: mirror
~~~

Trong ví dụ này, job đầu tiên tạo cấu hình và lưu file thành artifact. Job trigger tải artifact đó thông qua needs rồi GitLab dùng file cấu hình làm định nghĩa pipeline con. Cần bảo đảm file sinh ra là YAML hợp lệ và chỉ chứa cấu hình được phép; không đưa dữ liệu không tin cậy trực tiếp vào nội dung YAML có thể thực thi.

## 6. Multi-project pipeline: kích hoạt pipeline ở dự án khác

Multi-project pipeline cho phép một pipeline ở dự án nguồn kích hoạt pipeline trong dự án đích. Đây là cách tổ chức phù hợp khi nhiều repository cùng tham gia một sản phẩm hoặc khi một dự án chuyên trách triển khai.

Ví dụ dự án ứng dụng gọi dự án triển khai:

~~~yaml
trigger_deployment_project:
  stage: deploy
  trigger:
    project: platform/deployment
    branch: main
    strategy: mirror
~~~

Trong cấu hình:

- project là đường dẫn dự án đích, gồm namespace và tên dự án.
- branch là ref được chạy ở dự án đích.
- strategy: mirror yêu cầu job trigger phản ánh trạng thái pipeline đích trên các phiên bản GitLab hỗ trợ tùy chọn này.

Pipeline đích là một pipeline riêng, có ID, job, runner và artifact của chính nó. CI_PIPELINE_SOURCE trong pipeline đích là pipeline. Pipeline nguồn và pipeline đích có thể được theo dõi riêng trên giao diện GitLab.

### Quyền truy cập trong multi-project pipeline

Người dùng hoặc cơ chế khởi tạo pipeline nguồn phải có quyền phù hợp để tạo pipeline ở dự án đích. Hãy kiểm tra quyền của người chạy pipeline, quyền truy cập dự án đích và chính sách CI_JOB_TOKEN của instance/dự án khi cấu hình tích hợp giữa các dự án. Không giả định rằng có quyền Developer ở dự án nguồn đồng nghĩa có quyền chạy pipeline ở dự án đích.

Multi-project pipeline dùng quan hệ trigger giữa các dự án. Nếu pipeline nguồn cần truyền thông tin như commit SHA, phiên bản artifact hoặc môi trường triển khai, hãy khai báo biến rõ ràng trong job trigger và kiểm tra cách pipeline đích nhận chúng. Không truyền secrets qua biến không được bảo vệ hoặc ghi giá trị bí mật vào log.

~~~yaml
trigger_deployment_project:
  stage: deploy
  variables:
    SOURCE_PROJECT: "$CI_PROJECT_PATH"
    SOURCE_COMMIT: "$CI_COMMIT_SHA"
  trigger:
    project: platform/deployment
    branch: main
    strategy: mirror
~~~

Nếu cần pipeline đích truy cập tài nguyên của dự án nguồn bằng CI_JOB_TOKEN, kiểm tra allowlist và các quyền truy cập job token tương ứng. Các quyền này được quản lý ở cấp dự án/instance và có thể thay đổi theo phiên bản GitLab.

## 7. Chọn đúng mô hình tích hợp

| Nhu cầu | Cơ chế phù hợp | Điểm cần cân nhắc |
|---|---|---|
| Ứng dụng ngoài GitLab cần tạo pipeline và gọi nhiều chức năng API. | Pipelines API với API access token | Token có quyền rộng hơn; cấp scope và vai trò tối thiểu cần thiết. |
| Hệ thống ngoài chỉ cần kích hoạt pipeline trên ref và truyền biến. | Trigger endpoint với pipeline trigger token | Token chuyên dụng cho trigger; bảo vệ token và kiểm soát biến đầu vào. |
| Chia pipeline lớn thành cấu hình con trong cùng repository. | Child pipeline với trigger:include | Dễ tách theo thành phần; pipeline con có source parent_pipeline. |
| Một dự án cần kích hoạt build hoặc deploy ở repository khác. | Multi-project pipeline với trigger:project | Kiểm tra quyền ở dự án đích và trạng thái pipeline downstream. |
| Một job cần gọi pipeline khác bằng credential tạm thời của job. | Trigger API với CI_JOB_TOKEN, nếu endpoint và chính sách dự án hỗ trợ | Token ngắn hạn; cần kiểm tra quyền và nguồn pipeline tương ứng. |

Một cách chọn nhanh:

- Chọn child pipeline khi muốn chia cấu hình của cùng một repository thành các phần có thể chạy độc lập.
- Chọn multi-project pipeline khi ranh giới trách nhiệm hoặc quyền sở hữu nằm ở các dự án khác nhau.
- Chọn trigger token khi hệ thống bên ngoài cần một credential đơn giản để yêu cầu chạy pipeline.
- Chọn Pipelines API khi tích hợp cần khả năng quản lý pipeline rộng hơn và có thể bảo vệ API access token.

## 8. Theo dõi và xử lý lỗi pipeline được kích hoạt

Sau khi gọi API hoặc job trigger, hãy theo dõi cả quá trình tạo pipeline và quá trình chạy job:

1. **Xác nhận request:** kiểm tra HTTP status và nội dung phản hồi. Lỗi xác thực, ref không hợp lệ hoặc project ID sai cần được xử lý ở phía request.
2. **Lưu định danh pipeline:** ghi lại pipeline ID, project, ref và commit SHA để truy vết.
3. **Kiểm tra nguồn:** xác nhận CI_PIPELINE_SOURCE có đúng api, trigger, pipeline hoặc parent_pipeline theo cơ chế đã chọn.
4. **Kiểm tra điều kiện job:** xem rules:if, workflow:rules và biến đầu vào có khiến job cần thiết bị bỏ qua hay không.
5. **Theo dõi job downstream:** mở pipeline và job liên quan để đọc trạng thái, runner và log.
6. **Xác minh sản phẩm:** nếu pipeline build hoặc deploy, kiểm tra artifact và môi trường đích trước khi coi yêu cầu hoàn tất.

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| API trả lỗi xác thực hoặc quyền | Token sai, hết hạn, bị thu hồi hoặc người tạo token mất quyền. | Kiểm tra loại token, scope, project và quyền trên ref. |
| API không tìm thấy dự án hoặc ref | Project ID/path sai, ref chưa tồn tại hoặc chưa được encode đúng. | Đối chiếu project ID, branch/tag và URL encode nếu dùng đường dẫn dự án. |
| Pipeline được tạo nhưng job cần thiết không xuất hiện | rules hoặc workflow:rules loại job khỏi pipeline. | Kiểm tra CI_PIPELINE_SOURCE, ref và các biến đầu vào. |
| Pipeline đích không chạy trong multi-project | Người khởi tạo không có quyền ở dự án đích hoặc cấu hình trigger sai. | Kiểm tra quyền người dùng, đường dẫn project, branch và chính sách job token. |
| Job trigger hoàn tất nhưng pipeline con vẫn đang chạy | Không dùng strategy chờ kết quả downstream. | Dùng strategy: mirror trên phiên bản hỗ trợ nếu cần trạng thái cha phản ánh pipeline con. |
| Pipeline được tạo nhiều lần | Hệ thống gửi lại request sau timeout hoặc retry mà không kiểm tra lần tạo trước. | Lưu pipeline ID và kiểm tra trạng thái trước khi gửi lại. |

API phản hồi thành công chỉ chứng minh GitLab đã chấp nhận hoặc tạo pipeline theo request. Muốn xác nhận triển khai thành công, phải theo dõi job và kiểm tra môi trường đích.

## 9. Tự kiểm tra

**Tình huống 1:** Một hệ thống ngoài gọi POST /projects/:id/trigger/pipeline với pipeline trigger token. Giá trị CI_PIPELINE_SOURCE của pipeline là gì?

Đáp án: trigger. Nếu dùng endpoint Pipelines API để tạo pipeline bằng API access token, nguồn thường là api.

**Tình huống 2:** Một job trigger gọi file ci/child.yml trong cùng repository bằng trigger:include. Pipeline con có nguồn nào?

Đáp án: parent_pipeline. Đây là child pipeline được tạo từ pipeline cha.

**Tình huống 3:** Dự án ứng dụng kích hoạt pipeline trong dự án platform/deployment bằng trigger:project. Pipeline đích có nguồn nào?

Đáp án: pipeline. Đây là multi-project pipeline.

**Tình huống 4:** API trả về thông tin pipeline và ID. Có thể kết luận ứng dụng đã triển khai thành công không?

Đáp án: chưa. Phản hồi xác nhận pipeline đã được tạo. Cần theo dõi trạng thái pipeline, job triển khai và kiểm tra môi trường đích.

**Tình huống 5:** Vì sao không nên đặt trigger token trong query string?

Đáp án: URL có thể xuất hiện trong lịch sử, proxy hoặc log truy cập. Truyền token trong phần thân POST và lưu nó trong secret store hoặc CI/CD variable được bảo vệ.

Khi phân biệt được API tạo pipeline, trigger token, child pipeline và multi-project pipeline, bạn có thể kết nối GitLab với hệ thống bên ngoài và chia quy trình CI/CD qua nhiều repository. Việc kiểm soát nguồn pipeline, ref, biến đầu vào và quyền truy cập giúp các luồng kích hoạt có thể truy vết và vận hành an toàn.
