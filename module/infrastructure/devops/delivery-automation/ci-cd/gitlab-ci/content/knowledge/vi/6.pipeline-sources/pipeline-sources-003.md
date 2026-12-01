# Pipeline chạy từ giao diện người dùng

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

GitLab CI/CD có thể tự tạo pipeline khi có sự kiện như push, merge request hoặc lịch chạy. Trong một số tình huống, người dùng cần chủ động khởi chạy pipeline, chẳng hạn chạy lại quy trình kiểm thử trên một branch, xác minh một bản sửa trước khi merge hoặc yêu cầu triển khai một môi trường theo quyền được cấp. Giao diện GitLab cung cấp chức năng tạo pipeline mới, chọn ref và truyền tham số đầu vào cho lần chạy đó.

Sau bài học, người học có thể khởi chạy pipeline từ giao diện project, chọn branch hoặc tag phù hợp, phân biệt pipeline inputs với CI/CD variables, giải thích giá trị `CI_PIPELINE_SOURCE=web`, và chẩn đoán những trường hợp pipeline không được tạo hoặc không chạy job như mong đợi.

## 1. Khởi chạy pipeline từ giao diện GitLab

Trong project, mở khu vực **Build > Pipelines** rồi chọn **New pipeline** hoặc nút **Run pipeline** tùy phiên bản và bố cục giao diện. GitLab hiển thị biểu mẫu để chọn ref và nhập tham số nếu cấu hình project cho phép.

Luồng thao tác cơ bản:

1. Mở đúng project cần chạy pipeline.
2. Vào **Build > Pipelines** và mở chức năng tạo pipeline mới.
3. Chọn branch hoặc tag muốn chạy. Ref này quyết định phiên bản repository và file `.gitlab-ci.yml` được dùng để tạo pipeline.
4. Nếu project khai báo pipeline inputs, điền các giá trị được yêu cầu. Nếu được phép dùng pipeline variables, nhập tên và giá trị biến cần truyền.
5. Kiểm tra ref và các tham số, sau đó chọn **Run pipeline** để tạo pipeline.
6. Mở pipeline vừa tạo, theo dõi trạng thái các job, log, artifact và kết quả.

Tên mục và vị trí nút có thể thay đổi theo phiên bản GitLab hoặc cấu hình giao diện. Hãy xác nhận project và ref trước khi khởi chạy, đặc biệt khi pipeline có job triển khai hoặc thao tác lên môi trường dùng chung.

### Chọn branch hoặc tag

Ref là branch hoặc tag mà pipeline sẽ chạy. GitLab dùng nội dung repository tại ref đó, bao gồm `.gitlab-ci.yml`. Vì vậy, nếu branch chưa có cấu hình pipeline mới nhất, pipeline sẽ chạy theo cấu hình hiện diện trong branch đó.

- Chọn branch phát triển khi muốn kiểm tra thay đổi chưa phát hành.
- Chọn branch mặc định khi muốn chạy quy trình tích hợp chính của project.
- Chọn tag khi muốn kiểm tra hoặc xử lý một phiên bản đã được đánh dấu.

Không nên nhầm ref với môi trường triển khai. Chọn branch `main` không tự động có nghĩa job sẽ deploy production; việc triển khai còn phụ thuộc `rules`, biến, môi trường, quyền và script trong cấu hình.

## 2. Điều gì xảy ra sau khi nhấn Run pipeline?

Khi người dùng gửi biểu mẫu, GitLab tạo một pipeline mới dựa trên ref đã chọn và các tham số hợp lệ. Pipeline được khởi tạo từ giao diện có nguồn `web`, thể hiện qua predefined variable `CI_PIPELINE_SOURCE`.

GitLab đọc cấu hình CI/CD của ref, đánh giá `workflow:rules` để quyết định có tạo pipeline hay không, sau đó xác định các job theo `rules`, stage và quan hệ phụ thuộc. Các job đủ điều kiện được đưa vào hàng đợi; GitLab Runner phù hợp nhận và thực thi chúng.

```mermaid
flowchart TD
    A[Người dùng mở New pipeline] --> B[Chọn branch hoặc tag]
    B --> C[Nhập inputs hoặc variables nếu có]
    C --> D[Nhấn Run pipeline]
    D --> E[GitLab tạo pipeline source web]
    E --> F[Đọc .gitlab-ci.yml tại ref]
    F --> G{workflow:rules cho phép?}
    G -- Không --> H[Pipeline không được tạo]
    G -- Có --> I[Đánh giá rules của từng job]
    I --> J[Đưa job đủ điều kiện vào hàng đợi]
    J --> K[Runner phù hợp nhận và chạy job]
    K --> L[Theo dõi trạng thái, log và artifact]
```

`CI_PIPELINE_SOURCE` giúp cấu hình phân biệt nguồn khởi chạy:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - when: never

show-pipeline-source:
  script:
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "Ref: $CI_COMMIT_REF_NAME"
```

Ví dụ này cho phép tạo pipeline từ giao diện, merge request và push. Những nguồn khác bị chặn bởi quy tắc cuối. Trong cấu hình thực tế, hãy sắp xếp `workflow:rules` sao cho phù hợp với chính sách project và tránh tạo pipeline trùng lặp ngoài ý muốn.

## 3. Pipeline inputs và CI/CD variables trên biểu mẫu

Khi chạy pipeline từ giao diện, người dùng có thể cung cấp tham số. Có hai cơ chế thường gặp là pipeline inputs và pipeline variables. Chúng đều giúp điều chỉnh lần chạy, nhưng có cách khai báo và kiểm soát khác nhau.

### Pipeline inputs

Pipeline inputs được khai báo trong cấu hình CI/CD bằng `spec:inputs`. Chúng mô tả những giá trị mà người khởi chạy được phép chọn, có thể kèm kiểu, giá trị mặc định hoặc danh sách lựa chọn. Khi project hỗ trợ inputs trong giao diện, GitLab hiển thị các trường tương ứng để người dùng nhập khi tạo pipeline.

Ví dụ:

```yaml
spec:
  inputs:
    target_environment:
      description: "Môi truong can kiem thu"
      options:
        - staging
        - production
      default: staging
---

deploy-preview:
  script:
    - echo "Target: $[[ inputs.target_environment ]]"
    - ./deploy.sh "$[[ inputs.target_environment ]]"
```

Phần `spec:inputs` khai báo một lựa chọn có hai giá trị cho phép. Nếu người dùng không đổi, giá trị mặc định là `staging`. Biểu thức `$[[ inputs.target_environment ]]` được GitLab thay thế khi xử lý cấu hình pipeline. Vì lựa chọn đã được giới hạn, người dùng không thể nhập tùy ý một giá trị ngoài danh sách `options` cho input này.

Inputs phù hợp với tham số có ý nghĩa rõ ràng, cần kiểm tra trước khi pipeline được tạo, ví dụ môi trường đích, phiên bản phát hành hoặc chế độ kiểm thử. Chỉ khai báo những lựa chọn mà người dùng được phép yêu cầu; input không thay thế cơ chế phân quyền cho môi trường.

### Pipeline variables

Pipeline variables là các cặp tên/giá trị được truyền khi tạo pipeline. Ví dụ, một biểu mẫu có thể cho phép nhập `RUN_INTEGRATION_TESTS=true`, sau đó job sử dụng biến đó trong `rules` hoặc script.

```yaml
integration-tests:
  rules:
    - if: '$RUN_INTEGRATION_TESTS == "true"'
    - when: never
  script:
    - ./tests/integration.sh
```

Nếu người dùng truyền `RUN_INTEGRATION_TESTS=true` từ biểu mẫu, job được tạo theo quy tắc trên. Nếu không truyền hoặc giá trị khác `true`, quy tắc cuối loại job khỏi pipeline.

Pipeline variables thường linh hoạt hơn inputs nhưng giá trị chủ yếu là chuỗi và cần được kiểm tra trong cấu hình. Việc cho phép người dùng truyền biến có thể bị giới hạn bởi cài đặt project/group/instance, bao gồm mức vai trò tối thiểu được phép cung cấp pipeline variables. Nếu biểu mẫu không cho nhập biến hoặc GitLab từ chối tạo pipeline, hãy kiểm tra chính sách này và quyền của người dùng.

| Đặc điểm | Pipeline inputs | Pipeline variables |
| --- | --- | --- |
| Cách khai báo | `spec:inputs` trong cấu hình CI/CD | Biến CI/CD hoặc giá trị truyền khi tạo pipeline |
| Mục đích | Tham số có tên, mô tả và quy tắc đầu vào rõ ràng | Giá trị môi trường linh hoạt cho job và cấu hình |
| Kiểm tra giá trị | Có thể giới hạn bằng type, options, regex hoặc quy tắc input hỗ trợ | Cần xác thực trong cấu hình/script và tuân theo chính sách biến |
| Cách tham chiếu | `$[[ inputs.name ]]` trong cấu hình | `$NAME` trong script và các vị trí hỗ trợ biến |
| Phù hợp với | Lựa chọn có kiểm soát như môi trường hoặc chế độ chạy | Cấu hình tương thích, tham số vận hành và biến CI/CD |

Khi thiết kế pipeline mới, ưu tiên inputs cho tham số mà người dùng cần chọn lúc tạo pipeline nếu GitLab instance hỗ trợ. Dùng variables cho cấu hình môi trường và các tích hợp CI/CD phù hợp. Không đưa secrets vào biểu mẫu như một cách chia sẻ thông tin xác thực.

## 4. Kiểm soát pipeline chạy từ giao diện bằng rules

Một pipeline được tạo từ UI có `CI_PIPELINE_SOURCE=web`. Có thể dùng giá trị này để điều khiển việc tạo pipeline hoặc tạo job.

Ví dụ chỉ tạo job kiểm thử thủ công từ giao diện:

```yaml
manual-validation:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - when: never
  script:
    - ./scripts/validate-release.sh
```

Job chỉ xuất hiện trong pipeline được khởi chạy từ giao diện. Pipeline push hoặc merge request sẽ không có job này. Điều kiện nguồn pipeline hữu ích khi cần thao tác kiểm tra riêng, nhưng không nên dùng nó làm cơ chế bảo vệ production duy nhất.

`workflow:rules` và job `rules` có phạm vi khác nhau:

- `workflow:rules` quyết định pipeline có được tạo hay không. Nếu không có quy tắc nào cho phép, GitLab có thể từ chối tạo pipeline dù người dùng đã nhấn Run pipeline.
- `rules` trong job quyết định job có được thêm vào pipeline và các thuộc tính áp dụng cho job đó. Pipeline có thể được tạo thành công nhưng một số job không xuất hiện.

Ví dụ, chỉ cho phép tạo pipeline UI từ branch mặc định:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never

deploy-check:
  script:
    - ./scripts/check-deploy.sh
```

Điều kiện này chỉ cho phép nguồn `web` khi ref là branch mặc định. Khi người dùng chọn branch khác hoặc tag, pipeline không được tạo theo quy tắc trên. Nếu project cần cho phép tag phát hành, hãy bổ sung điều kiện tag một cách tường minh.

## 5. Phân biệt Run pipeline với chạy job manual

Trong GitLab có hai thao tác giao diện dễ nhầm:

**Run pipeline / New pipeline** tạo một pipeline mới. GitLab đọc `.gitlab-ci.yml` tại ref được chọn, đánh giá `workflow:rules`, tạo job và khởi chạy pipeline với nguồn `web`.

**Play job** chạy một job đang ở trạng thái manual trong một pipeline đã tồn tại. Thao tác này tiếp tục pipeline hiện tại và không tạo một pipeline mới. Ví dụ:

```yaml
deploy-staging:
  stage: deploy
  when: manual
  script:
    - ./deploy.sh staging
```

Job `deploy-staging` xuất hiện dưới dạng thao tác thủ công. Người dùng có quyền có thể nhấn nút Play để yêu cầu thực thi job. Pipeline vẫn là pipeline ban đầu; nguồn pipeline không đổi thành `web` chỉ vì người dùng nhấn Play trên job.

| Thao tác | Kết quả | Ngữ cảnh |
| --- | --- | --- |
| New pipeline / Run pipeline | Tạo pipeline mới | Chọn ref và cung cấp inputs/variables khi được phép |
| Play trên job manual | Chạy job đang chờ trong pipeline hiện tại | Tiếp tục luồng đã được tạo trước đó |
| Retry job | Thực thi lại một job đã chạy | Tạo lần thử mới của job trong pipeline hiện có |
| Retry pipeline | Tùy chọn thao tác trên pipeline hiện có theo giao diện GitLab | Không đồng nghĩa với việc chọn ref và tạo pipeline mới từ biểu mẫu Run pipeline |

Hãy xác định đúng mục tiêu trước khi thao tác: cần chạy lại toàn bộ quy trình trên một ref hoặc bộ tham số mới thì tạo pipeline mới; chỉ cần phê duyệt một bước đang chờ thì dùng Play cho job manual.

## 6. Quyền truy cập và an toàn khi chạy pipeline

Không phải mọi người dùng project đều có thể chạy mọi pipeline hoặc truyền mọi loại biến. Khả năng thao tác phụ thuộc vai trò, quyền project, trạng thái ref, chính sách pipeline variables và cấu hình bảo vệ môi trường.

Một số điểm cần kiểm tra:

1. **Quyền tạo pipeline:** người dùng phải có quyền phù hợp trong project. Nếu không thấy nút New pipeline hoặc không thể khởi chạy, kiểm tra vai trò và trạng thái project.
2. **Branch/tag được bảo vệ:** pipeline trên ref được bảo vệ có thể nhận các protected variables và protected runners theo chính sách GitLab. Việc chọn một ref không được bảo vệ có thể khiến các secrets này không khả dụng.
3. **Quyền truyền variables:** project hoặc group có thể đặt mức vai trò tối thiểu được phép cung cấp pipeline variables. Không nên hạ giới hạn chỉ để tiện thao tác nếu biến có thể ảnh hưởng đến triển khai hoặc bảo mật.
4. **Secrets:** không nhập mật khẩu, token hoặc private key vào trường biến thông thường. Quản lý secrets trong CI/CD variables hoặc secret manager được tổ chức phê duyệt, đặt protected và scope phù hợp.
5. **Giá trị đầu vào:** xác thực branch, môi trường, phiên bản và đường dẫn trước khi dùng trong shell. Không ghép dữ liệu không tin cậy vào lệnh shell mà không kiểm tra và trích dẫn đúng cách.
6. **Job triển khai:** giới hạn ai được chạy job production, dùng protected environment và approval nếu quy trình yêu cầu. `CI_PIPELINE_SOURCE=web` chỉ nhận diện nguồn, không chứng minh người dùng có quyền triển khai.

Giá trị `masked` giúp hạn chế secrets xuất hiện nguyên dạng trong log, nhưng không ngăn script đọc và gửi chúng ra ngoài hoặc biến đổi chúng trước khi ghi log. Quyền truy cập và độ tin cậy của mã pipeline vẫn là lớp kiểm soát quan trọng.

## 7. Theo dõi pipeline vừa khởi chạy

Sau khi nhấn Run pipeline, GitLab chuyển đến trang chi tiết pipeline hoặc hiển thị pipeline mới trong danh sách. Hãy kiểm tra:

- **Ref và commit:** xác nhận pipeline chạy đúng branch/tag và commit dự kiến.
- **Pipeline source:** xem `CI_PIPELINE_SOURCE` trong log job hoặc thông tin pipeline; với pipeline tạo từ UI, giá trị là `web`.
- **Job được tạo:** nếu một job không xuất hiện, kiểm tra `workflow:rules`, `rules`, `only/except` cũ và điều kiện biến.
- **Trạng thái job:** `pending` thường liên quan runner chưa nhận job; `running` cho biết job đã được thực thi; `failed` cần xem log bước lỗi.
- **Artifact và báo cáo:** mở job tương ứng để kiểm tra artifact, báo cáo test và log được lưu.
- **Manual job:** nếu job chờ thao tác, xác nhận đúng môi trường và quyền trước khi nhấn Play.

Một job chẩn đoán đơn giản có thể in các thông tin không nhạy cảm:

```yaml
show-run-context:
  script:
    - echo "Source: $CI_PIPELINE_SOURCE"
    - echo "Ref: $CI_COMMIT_REF_NAME"
    - echo "Commit: $CI_COMMIT_SHA"
    - echo "User: $GITLAB_USER_LOGIN"
```

Không in toàn bộ môi trường bằng `env` hoặc `printenv` trong pipeline có secrets, vì output có thể làm lộ thông tin xác thực hoặc dữ liệu nhạy cảm.

## 8. Lỗi thường gặp khi chạy từ UI

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không thấy nút New pipeline | Thiếu quyền, project không hoạt động hoặc vị trí menu khác theo phiên bản | Kiểm tra vai trò và mở mục Pipelines trong project |
| Nhấn Run pipeline nhưng không tạo được pipeline | `workflow:rules` chặn nguồn `web`, ref không hợp lệ hoặc cấu hình CI không hợp lệ | Kiểm tra thông báo GitLab, CI Lint và điều kiện workflow |
| Pipeline tạo thành công nhưng thiếu job | `rules` của job không khớp ref, nguồn hoặc biến | Kiểm tra `CI_PIPELINE_SOURCE`, ref và thứ tự rules |
| Không nhập được pipeline variable | Chính sách mức vai trò tối thiểu hoặc pipeline variables bị hạn chế | Kiểm tra cài đặt CI/CD variables và quyền của người dùng |
| Input không chấp nhận giá trị | Giá trị không khớp type, options hoặc quy tắc đã khai báo | Chọn giá trị hợp lệ hoặc cập nhật khai báo input theo yêu cầu được phê duyệt |
| Job triển khai không thấy secret | Ref không được bảo vệ, variable scope không khớp hoặc job không nằm trong môi trường được phép | Kiểm tra protected ref, protected variable và environment scope |
| Job `pending` sau khi tạo pipeline | Không có runner phù hợp, runner đang bận hoặc thiếu tags | Kiểm tra runner, tags, trạng thái và concurrency |
| Nhấn Play nhưng pipeline source không đổi | Play chỉ chạy job manual trong pipeline hiện tại | Tạo pipeline mới từ UI nếu cần nguồn `web` hoặc ref/inputs khác |

Khi xử lý lỗi, phân biệt ba giai đoạn: **khởi tạo pipeline**, **tạo danh sách job** và **thực thi job**. Lỗi ở giai đoạn đầu thường liên quan ref, quyền, inputs hoặc `workflow:rules`; job bị thiếu thường liên quan `rules`; job đã xuất hiện nhưng không chạy thường liên quan runner hoặc trạng thái phụ thuộc.

## 9. Ghi nhớ khi vận hành

- New pipeline/Run pipeline tạo một pipeline mới từ giao diện project; chọn ref quyết định phiên bản cấu hình và mã nguồn.
- Pipeline khởi chạy từ UI có `CI_PIPELINE_SOURCE=web`.
- Pipeline inputs cung cấp tham số có cấu trúc và có thể giới hạn giá trị; pipeline variables cung cấp các giá trị CI/CD linh hoạt hơn và chịu chính sách quyền.
- `workflow:rules` quyết định pipeline có được tạo; `rules` của job quyết định job nào xuất hiện.
- Play chạy một job manual trong pipeline hiện tại, không tạo pipeline mới.
- Bảo vệ secrets bằng CI/CD variables/secrets, protected refs, environment scope và quyền phù hợp; không dùng nguồn `web` làm cơ chế phân quyền.
- Sau khi chạy, xác minh ref, commit, nguồn pipeline, job, runner, log và artifact.

Chạy pipeline từ giao diện hữu ích khi cần chủ động kiểm tra một ref hoặc yêu cầu một quy trình có tham số. Khi cấu hình rõ nguồn pipeline, inputs, quyền và điều kiện job, thao tác thủ công vẫn có thể lặp lại, kiểm soát được và phù hợp với quy trình giao phần mềm an toàn.
