# Biến định nghĩa trước của GitLab và các ngữ cảnh sử dụng

Khi một pipeline chạy, GitLab tự cung cấp nhiều biến chứa thông tin về commit, nhánh, tag, project, pipeline, job, runner và môi trường triển khai. Các biến này được gọi là **predefined CI/CD variables**. Chúng giúp một tệp `.gitlab-ci.yml` dùng được ở nhiều project và nhiều loại pipeline mà không phải khai báo lại các thông tin GitLab đã biết.

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, người học dùng job, stage, rule và runner để tự động hóa build, kiểm thử, đóng gói và triển khai. Biết biến nào tồn tại ở thời điểm nào và trong loại pipeline nào giúp viết điều kiện chính xác, đặt tên artifact nhất quán, phân biệt merge request với push, và tránh phụ thuộc vào biến chưa được tạo.

## 1. Predefined variables là gì?

Predefined variables là các biến môi trường do GitLab tạo sẵn cho CI/CD. Bạn có thể dùng chúng trong `.gitlab-ci.yml` và job script mà không cần khai báo bằng keyword `variables`.

Ví dụ:

```yaml
show_context:
  stage: test
  script:
    - 'printf "Project: %s\n" "$CI_PROJECT_PATH"'
    - 'printf "Commit: %s\n" "$CI_COMMIT_SHORT_SHA"'
    - 'printf "Pipeline: %s\n" "$CI_PIPELINE_IID"'
    - 'printf "Job: %s\n" "$CI_JOB_NAME"'
```

Khi job chạy, GitLab cung cấp giá trị phù hợp với project, commit, pipeline và job hiện tại. Cùng một cấu hình có thể chạy ở nhiều branch hoặc project mà không cần thay thủ công tên project hay commit.

Predefined variables thường có tên bắt đầu bằng `CI_`; một số biến dùng tiền tố `GITLAB_`. Không phải mọi biến đều có mặt trong mọi pipeline. Một biến có thể chỉ xuất hiện khi:

- Pipeline chạy từ một nguồn cụ thể, chẳng hạn merge request, tag hoặc schedule.
- Job khai báo một keyword như `environment`, `parallel` hoặc `image`.
- Runner đã nhận job và bắt đầu thực thi.
- Instance bật một tính năng hoặc tích hợp tương ứng.

Danh sách chính thức được GitLab cập nhật theo phiên bản. Hãy dùng [Predefined CI/CD variables reference](https://docs.gitlab.com/ci/variables/predefined_variables/) để kiểm tra mô tả và điều kiện khả dụng của từng biến trước khi phụ thuộc vào nó.

## 2. Ba giai đoạn khả dụng của biến

GitLab chia predefined variables thành ba nhóm theo thời điểm chúng có giá trị. Đây là điểm quan trọng nhất khi dùng biến trong `include`, `workflow`, `rules` và script.

| Giai đoạn | Thời điểm có giá trị | Nơi có thể sử dụng |
| --- | --- | --- |
| **Pre-pipeline** | Trước khi GitLab tạo pipeline | Có thể dùng trong `include:rules`; cũng có thể dùng trong cấu hình pipeline và job khi phù hợp. |
| **Pipeline** | Trong lúc GitLab tạo pipeline | Có thể dùng trong job `rules` để quyết định job nào được thêm vào pipeline. |
| **Job-only** | Khi Runner nhận job và bắt đầu chạy | Dùng trong job script và các ngữ cảnh thực thi tương ứng; không dùng để quyết định `workflow`, `include` hoặc `rules`. |

### Pre-pipeline

Pre-pipeline variables có sẵn trước khi GitLab tạo pipeline. Đây là nhóm duy nhất có thể dùng trong `include:rules` để chọn tệp cấu hình cần nạp.

Một số ví dụ:

- `CI_PIPELINE_SOURCE`: nguồn kích hoạt pipeline.
- `CI_COMMIT_BRANCH`: tên nhánh trong branch pipeline.
- `CI_COMMIT_TAG`: tên tag trong tag pipeline.
- `CI_DEFAULT_BRANCH`: tên nhánh mặc định.
- `CI_PROJECT_PATH`: namespace và tên project.
- `CI_COMMIT_SHA`: commit đang được build.

Ví dụ, chỉ nạp cấu hình merge request khi pipeline được tạo từ merge request event:

```yaml
include:
  - local: "/ci/merge-request.yml"
    rules:
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

GitLab cần biết điều kiện này trước khi hợp nhất cấu hình, vì vậy biến dùng ở đây phải có sẵn từ giai đoạn pre-pipeline.

### Pipeline

Pipeline variables có giá trị khi GitLab đang tạo pipeline. Chúng có thể được dùng cùng pre-pipeline variables trong `rules` của job để quyết định job có xuất hiện hay không.

Ví dụ:

```yaml
deploy_review:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == "develop"'
      when: manual
  script:
    - ./scripts/deploy-review.sh
```

`CI_JOB_MANUAL` là pipeline variable cho biết job đã được khởi chạy thủ công. Nếu muốn tạo một manual job, hãy cấu hình `when: manual` trong rule như ví dụ trên; không dùng `CI_JOB_MANUAL` để quyết định chính job đó có được thêm vào pipeline hay không.

### Job-only

Job-only variables chỉ được cung cấp khi Runner nhận job. Chúng thường mô tả lần thực thi cụ thể hoặc cung cấp thông tin cần thiết cho script.

Ví dụ:

- `CI_JOB_ID`: ID duy nhất của job.
- `CI_JOB_TOKEN`: token xác thực có thời hạn trong lúc job chạy.
- `CI_JOB_URL`: URL trang chi tiết job.
- `CI_PROJECT_DIR`: thư mục làm việc chứa repository trên Runner.
- `CI_RUNNER_VERSION`: phiên bản Runner thực thi job.
- `CI_RUNNER_ID`: ID của Runner đã nhận job.

Các biến này không thể quyết định một job có được thêm vào pipeline hay không, vì GitLab đánh giá rules trước khi Runner bắt đầu chạy. Ví dụ, `CI_JOB_ID` không thể dùng trong `rules:if` để chọn job.

### Vì sao phân biệt giai đoạn quan trọng?

Giả sử một nhóm muốn chỉ nạp cấu hình Docker khi pipeline có Dockerfile, sau đó chạy job build. Việc kiểm tra file phải thực hiện trước khi pipeline được tạo. Một script chạy trên Runner không thể tạo biến rồi dùng biến đó để thay đổi kết quả của `include:rules` hoặc `rules` đã được đánh giá.

Quy trình có thể hình dung như sau:

```mermaid
flowchart TD
  A["GitLab nhận sự kiện"] --> B["Pre-pipeline variables"]
  B --> C["Đọc workflow và include"]
  C --> D["Pipeline được tạo"]
  D --> E["Pipeline variables và job rules"]
  E --> F["Runner nhận job"]
  F --> G["Job-only variables"]
  G --> H["before_script và script"]
```

## 3. Nhận diện nguồn pipeline bằng CI_PIPELINE_SOURCE

`CI_PIPELINE_SOURCE` cho biết pipeline được tạo bằng cách nào. Đây là biến pre-pipeline và thường được dùng trong `workflow:rules`, `include:rules` hoặc `rules:if`.

Một số giá trị nguồn thường gặp:

| Giá trị | Ngữ cảnh |
| --- | --- |
| `push` | Push commit lên branch hoặc push tag. |
| `merge_request_event` | Pipeline được tạo hoặc cập nhật cho merge request; cũng là nguồn dùng cho merged results pipeline và merge train. |
| `schedule` | Pipeline được chạy theo lịch. |
| `web` | Người dùng chọn New pipeline trong giao diện GitLab. |
| `api` | Pipeline được tạo qua Pipelines API. |
| `trigger` | Pipeline được tạo bằng trigger token. |
| `pipeline` | Multi-project pipeline được kích hoạt từ project khác. |
| `parent_pipeline` | Child pipeline được kích hoạt từ parent pipeline. |
| `chat` | Pipeline được tạo bằng lệnh GitLab ChatOps. |
| `webide` | Pipeline được tạo từ Web IDE. |
| `external` | Pipeline được kích hoạt bởi dịch vụ CI bên ngoài GitLab. |
| `external_pull_request_event` | External pull request pipeline, ví dụ pull request từ GitHub. |

Giá trị nguồn là một chuỗi, nên so sánh chính xác:

```yaml
unit_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
  script:
    - ./scripts/test.sh
```

Job trên được thêm vào merge request pipeline hoặc push pipeline. Nó không tự động được thêm vào pipeline được tạo từ Web, API, schedule hay trigger.

Một lỗi thường gặp là kiểm tra riêng `CI_COMMIT_BRANCH` để kết luận đây là push pipeline. Biến này cũng có thể tồn tại trong scheduled pipeline chạy theo branch. Nếu yêu cầu là chỉ chạy khi có push event, hãy kết hợp hai điều kiện:

```yaml
branch_push:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - ./scripts/verify.sh
```

Tương tự, schedule có thể được cấu hình chạy trên tag. Nếu chỉ muốn xử lý tag được push, dùng cả `CI_PIPELINE_SOURCE == "push"` và `CI_COMMIT_TAG`.

## 4. Biến về commit, branch và tag

Các biến nhóm này giúp xác định mã nguồn mà pipeline đang xử lý.

| Biến | Ý nghĩa và ngữ cảnh |
| --- | --- |
| `CI_COMMIT_SHA` | SHA đầy đủ của commit đang được build. |
| `CI_COMMIT_SHORT_SHA` | Tám ký tự đầu của SHA commit. |
| `CI_COMMIT_REF_NAME` | Tên branch hoặc tag đang được build. |
| `CI_COMMIT_REF_SLUG` | Tên ref được chuyển thành dạng chữ thường, thay ký tự không phù hợp bằng dấu gạch ngang và giới hạn 63 byte. |
| `CI_COMMIT_BRANCH` | Tên branch trong branch pipeline; không có trong merge request pipeline hoặc tag pipeline. |
| `CI_COMMIT_TAG` | Tên tag; chỉ có trong tag pipeline. |
| `CI_COMMIT_REF_PROTECTED` | `true` nếu ref đang chạy là protected branch hoặc protected tag. |
| `CI_COMMIT_TITLE` | Dòng đầu của commit message. |
| `CI_COMMIT_MESSAGE` | Commit message đầy đủ, có thể bị cắt theo giới hạn cấu hình instance. |
| `CI_COMMIT_TIMESTAMP` | Thời điểm commit theo định dạng ISO 8601. |
| `CI_COMMIT_BEFORE_SHA` | SHA của commit trước đó theo ngữ cảnh push; có thể là chuỗi SHA bằng 0 trong các trường hợp như MR, schedule, commit đầu tiên hoặc chạy pipeline thủ công. |

Không dùng `CI_COMMIT_REF_NAME` để phân biệt branch với tag vì biến này có thể chứa một trong hai loại tên. Dùng `CI_COMMIT_BRANCH` hoặc `CI_COMMIT_TAG` để nhận diện rõ ràng.

Ví dụ:

```yaml
build_image:
  stage: build
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA" .
```

`CI_COMMIT_REF_SLUG` hữu ích khi tạo tên image, cache key hoặc URL vì tên branch có thể chứa dấu gạch chéo và ký tự không phù hợp. Tuy nhiên, slug bị rút gọn và có thể trùng giữa các ref khác nhau; nếu cần định danh commit chính xác, kết hợp với `CI_COMMIT_SHORT_SHA` hoặc SHA đầy đủ.

Với tag pipeline, có thể dùng `CI_COMMIT_TAG` làm phiên bản phát hành:

```yaml
package_release:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
  script:
    - ./scripts/package.sh "$CI_COMMIT_TAG"
```

## 5. Biến về project và GitLab instance

Các biến project và server giúp job biết mình đang chạy trong repository nào và kết nối đến GitLab instance nào.

| Biến | Ý nghĩa |
| --- | --- |
| `CI_PROJECT_ID` | ID duy nhất của project trên GitLab instance. |
| `CI_PROJECT_NAME` | Tên project. |
| `CI_PROJECT_PATH` | Namespace/group và tên project, ví dụ `group/app`. |
| `CI_PROJECT_PATH_SLUG` | Dạng slug của project path, phù hợp cho tên host hoặc domain. |
| `CI_PROJECT_NAMESPACE` | Namespace chứa project. |
| `CI_PROJECT_ROOT_NAMESPACE` | Namespace gốc của project. |
| `CI_PROJECT_URL` | URL của project. |
| `CI_DEFAULT_BRANCH` | Tên nhánh mặc định. |
| `CI_PROJECT_DIR` | Đường dẫn workspace của job trên Runner; job-only. |
| `CI_SERVER_URL` | URL cơ sở của GitLab instance. |
| `CI_SERVER_VERSION` | Phiên bản GitLab server. |
| `CI_API_V4_URL` | Địa chỉ gốc của GitLab REST API v4. |

Ví dụ, có thể dùng nhánh mặc định làm điều kiện triển khai:

```yaml
deploy_production:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_PIPELINE_SOURCE == "push"'
  script:
    - ./scripts/deploy.sh production
```

Không ghi cứng tên nhánh `main` nếu project có thể dùng tên nhánh mặc định khác. `CI_DEFAULT_BRANCH` giúp cấu hình thích ứng với từng project.

`CI_PROJECT_DIR` là đường dẫn trên máy Runner, chỉ có khi job bắt đầu chạy. Dùng biến này trong script để thao tác với file:

```yaml
inspect_workspace:
  script:
    - 'printf "Workspace: %s\n" "$CI_PROJECT_DIR"'
    - 'find "$CI_PROJECT_DIR" -maxdepth 2 -type f'
```

Không dùng `CI_PROJECT_DIR` trong `workflow` hoặc `rules` vì đây là job-only variable.

## 6. Biến về pipeline và job

Các biến pipeline và job giúp liên kết log, artifact, báo cáo và lần chạy cụ thể.

| Biến | Ý nghĩa và thời điểm |
| --- | --- |
| `CI_PIPELINE_IID` | Số thứ tự pipeline trong phạm vi project; pipeline variable. |
| `CI_PIPELINE_ID` | ID pipeline duy nhất trên GitLab instance; job-only. |
| `CI_PIPELINE_URL` | URL trang chi tiết pipeline; job-only. |
| `CI_PIPELINE_SOURCE` | Nguồn tạo pipeline; pre-pipeline. |
| `CI_PIPELINE_NAME` | Tên pipeline được đặt bằng `workflow:name`; pre-pipeline. |
| `CI_JOB_NAME` | Tên job; pipeline variable. |
| `CI_JOB_STAGE` | Stage của job; pipeline variable. |
| `CI_JOB_ID` | ID duy nhất của job; job-only. |
| `CI_JOB_STATUS` | Trạng thái job khi các giai đoạn Runner được thực thi; job-only. |
| `CI_JOB_TOKEN` | Token xác thực có hiệu lực trong thời gian job chạy; job-only. |
| `CI_JOB_URL` | URL trang chi tiết job; job-only. |
| `CI_JOB_TIMEOUT` | Thời gian timeout của job, tính bằng giây; job-only. |

Một khác biệt dễ nhầm là `CI_PIPELINE_IID` và `CI_PIPELINE_ID`. IID chỉ duy nhất trong một project; ID duy nhất trên toàn GitLab instance. Khi đặt tên artifact để lưu trong project, IID thường dễ đọc; khi cần liên kết qua nhiều project, ID toàn instance hữu ích hơn.

Ví dụ:

```yaml
package:
  stage: package
  script:
    - mkdir -p dist
    - ./scripts/package.sh
    - 'printf "pipeline=%s\njob=%s\n" "$CI_PIPELINE_IID" "$CI_JOB_ID" > dist/build-info.txt'
  artifacts:
    name: "build-$CI_PIPELINE_IID-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
```

Các biến được dùng trong script khi job chạy; `artifacts:name` được Runner mở rộng theo cơ chế riêng. Không phải mọi biến job-only đều dùng được trong mọi keyword. Nếu cần đưa biến vào `artifacts:name`, `cache:key`, `image` hoặc `environment:name`, kiểm tra tài liệu về vị trí hỗ trợ và cơ chế mở rộng biến.

## 7. Biến về merge request

Các biến có tiền tố `CI_MERGE_REQUEST_` cung cấp thông tin của merge request. Chúng chỉ khả dụng trong merge request pipeline khi merge request đang mở. Chúng có thể được dùng trong job script; các biến được phân loại pre-pipeline có thể dùng trong `include:rules`.

Một số biến thường gặp:

| Biến | Ý nghĩa |
| --- | --- |
| `CI_MERGE_REQUEST_IID` | Số merge request trong project hiện tại, cũng là số hiển thị trên URL. |
| `CI_MERGE_REQUEST_ID` | ID merge request duy nhất trên instance. |
| `CI_MERGE_REQUEST_TITLE` | Tiêu đề merge request. |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Tên branch nguồn. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Tên branch đích. |
| `CI_MERGE_REQUEST_SOURCE_PROJECT_PATH` | Project chứa branch nguồn. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_PROTECTED` | `true` nếu branch đích được bảo vệ. |
| `CI_MERGE_REQUEST_LABELS` | Danh sách label của merge request, nếu có. |
| `CI_MERGE_REQUEST_DRAFT` | `true` nếu merge request đang ở trạng thái draft. |
| `CI_MERGE_REQUEST_EVENT_TYPE` | Loại sự kiện: `detached`, `merged_result` hoặc `merge_train`. |

### Detached, merged results và merge train

`CI_MERGE_REQUEST_EVENT_TYPE` cho biết loại merge request pipeline:

- **detached:** pipeline kiểm tra commit của branch nguồn. Đây là loại merge request pipeline thông thường.
- **merged_result:** pipeline kiểm tra kết quả merge tạm thời giữa branch nguồn và branch đích.
- **merge_train:** pipeline chạy trong merge train để kiểm tra commit theo thứ tự dự kiến được merge.

Một số SHA có điều kiện theo loại pipeline. Ví dụ, `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` và `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` có giá trị trong merged results pipeline; trong detached merge request pipeline, các biến này có thể rỗng. `CI_MERGE_REQUEST_DIFF_BASE_SHA` cung cấp base SHA của diff và có thể dùng để hiểu phạm vi thay đổi.

Ví dụ, chạy bộ kiểm thử bổ sung cho merge request:

```yaml
mr_checks:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - 'printf "MR: !%s\n" "$CI_MERGE_REQUEST_IID"'
    - 'printf "Source: %s\n" "$CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"'
    - 'printf "Target: %s\n" "$CI_MERGE_REQUEST_TARGET_BRANCH_NAME"'
    - ./scripts/test.sh
```

Trong merge request pipeline, `CI_COMMIT_BRANCH` không có. Hãy dùng các biến `CI_MERGE_REQUEST_*` để lấy branch nguồn và đích thay vì dựa vào `CI_COMMIT_BRANCH`.

### Merge request từ fork

Pipeline chạy trong fork mặc định không truy cập được các CI/CD variables của project cha. Tuy nhiên, nếu người có quyền chạy merge request pipeline của fork trong project cha, các biến của project cha có thể được cung cấp cho pipeline đó. Vì vậy, cần review thay đổi trong `.gitlab-ci.yml` và script của merge request trước khi chạy pipeline có quyền truy cập secrets.

## 8. Biến về Runner và môi trường triển khai

### Runner

Các biến Runner chỉ có khi job đã được một Runner nhận:

- `CI_RUNNER_ID`: ID Runner.
- `CI_RUNNER_DESCRIPTION`: mô tả Runner.
- `CI_RUNNER_VERSION`: phiên bản GitLab Runner.
- `CI_RUNNER_TAGS`: danh sách tag của Runner dưới dạng JSON.
- `CI_RUNNER_EXECUTABLE_ARCH`: hệ điều hành và kiến trúc của binary Runner; có thể khác môi trường executor thực thi job.

Có thể ghi nhận thông tin Runner để hỗ trợ chẩn đoán:

```yaml
runner_info:
  script:
    - 'printf "Runner ID: %s\n" "$CI_RUNNER_ID"'
    - 'printf "Runner version: %s\n" "$CI_RUNNER_VERSION"'
    - 'printf "Runner tags: %s\n" "$CI_RUNNER_TAGS"'
```

Không suy luận chính xác kiến trúc container hoặc máy đích chỉ từ `CI_RUNNER_EXECUTABLE_ARCH`; biến mô tả binary Runner và có thể khác executor.

### Environment

Các biến environment chỉ có khi job khai báo thông tin `environment` tương ứng:

- `CI_ENVIRONMENT_ID`: ID environment.
- `CI_ENVIRONMENT_NAME`: tên environment.
- `CI_ENVIRONMENT_SLUG`: tên đã chuẩn hóa cho URL, DNS hoặc Kubernetes label; tối đa 24 ký tự.
- `CI_ENVIRONMENT_URL`: URL nếu job khai báo `environment:url`.
- `CI_ENVIRONMENT_TIER`: tier của environment như development, testing, staging hoặc production.

Ví dụ:

```yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
    url: https://staging.example.com
    deployment_tier: staging
  script:
    - ./scripts/deploy.sh "$CI_ENVIRONMENT_NAME"
    - 'printf "Environment URL: %s\n" "$CI_ENVIRONMENT_URL"'
```

Nếu job không khai báo `environment:name`, các biến `CI_ENVIRONMENT_*` tương ứng có thể không tồn tại. Hãy khai báo environment rõ ràng nếu job thực hiện deploy và cần GitLab theo dõi deployment.

## 9. Biến registry và token xác thực

Một số predefined variables chứa thông tin xác thực. Chúng cần được xử lý như bí mật, dù GitLab tự tạo và cấp chúng cho job.

| Biến | Mục đích |
| --- | --- |
| `CI_REGISTRY` | Địa chỉ GitLab Container Registry, nếu registry được bật. |
| `CI_REGISTRY_IMAGE` | Đường dẫn image gốc của project. |
| `CI_REGISTRY_USER` | Username dùng để push image vào registry của project. |
| `CI_REGISTRY_PASSWORD` | Password có hiệu lực trong lúc job chạy; giá trị giống `CI_JOB_TOKEN`. |
| `CI_JOB_TOKEN` | Token tạm thời để xác thực với một số API và tài nguyên GitLab. |
| `CI_DEPLOY_USER`, `CI_DEPLOY_PASSWORD` | Thông tin Deploy Token nếu project có cấu hình. |

Ví dụ đăng nhập registry:

```yaml
container_build:
  stage: build
  script:
    - 'printf "%s" "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" -u "$CI_REGISTRY_USER" --password-stdin'
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA"
```

Dùng `--password-stdin` để tránh đặt password trực tiếp trong tham số dòng lệnh. Không in token, password hoặc toàn bộ môi trường ra log bằng `echo`, `env`, `printenv` hay debug trace.

`CI_JOB_TOKEN` và `CI_REGISTRY_PASSWORD` có thời hạn theo job. Không dùng chúng như credential dài hạn bên ngoài pipeline. Với quyền truy cập dài hạn, chọn loại token hoặc secrets manager phù hợp và giới hạn quyền tối thiểu cần thiết.

## 10. Dùng predefined variables trong rules và workflow

Một số biến được GitLab đánh giá trước khi Runner thực thi. Có thể kiểm tra biến đã được định nghĩa, biến rỗng hoặc giá trị cụ thể:

```yaml
rules:
  - if: '$CI_COMMIT_TAG'
```

Điều kiện trên đúng khi `CI_COMMIT_TAG` có giá trị. Có thể kiểm tra giá trị cụ thể:

```yaml
rules:
  - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Kiểm tra nguồn pipeline:

```yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "schedule"'
```

Kiểm tra biến chưa được định nghĩa hoặc rỗng:

```yaml
rules:
  - if: '$OPTIONAL_FLAG == null'
```

Kiểm tra biến được định nghĩa nhưng rỗng:

```yaml
rules:
  - if: '$OPTIONAL_FLAG == ""'
```

Kiểm tra biến có giá trị không rỗng:

```yaml
rules:
  - if: '$OPTIONAL_FLAG'
```

Lưu ý, chuỗi `"false"` và `"0"` vẫn là chuỗi không rỗng. Nếu cần kiểm tra giá trị boolean dạng text, hãy so sánh rõ:

```yaml
rules:
  - if: '$RUN_DEPLOY == "true"'
```

Ví dụ dùng `workflow:rules` để giới hạn loại pipeline:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - when: never
```

Cấu hình này cho phép merge request pipeline và pipeline từ push lên branch/tag. Các nguồn khác như web, API và schedule bị loại. Chỉ dùng khi đó là chính sách mong muốn của project.

Không phải biến nào có trong script cũng có thể dùng trong rules. Đặc biệt, biến do script tạo ra bằng `export` hoặc dotenv report không thể quyết định job có được thêm vào pipeline vì rules được đánh giá trước khi job chạy.

## 11. Bảo mật và giới hạn sử dụng

Predefined variables giúp cung cấp metadata và token cho job, nhưng sự tồn tại của biến không đồng nghĩa mọi job đều nên được phép đọc nó.

- **Không ghi đè predefined variables.** Dùng tên riêng như `APP_ENV`, `DEPLOY_TARGET` hoặc `BUILD_CHANNEL` cho cấu hình của dự án. Ghi đè biến hệ thống có thể khiến điều kiện và hành vi pipeline khó đoán.
- **Không đưa secret vào YAML.** Biến khai báo trong repository có thể được người có quyền đọc mã nguồn xem. Dùng CI/CD variables trong Settings hoặc external secrets manager cho dữ liệu nhạy cảm.
- **Không xem Masked là ranh giới bảo mật.** Masking giúp che giá trị trong log khi khớp đúng định dạng, nhưng script độc hại vẫn có thể gửi giá trị ra ngoài.
- **Bảo vệ secrets theo ref.** Dùng Protected variables để giới hạn biến cho protected branch/tag. Kiểm tra chính sách khi chạy merge request pipeline hoặc merged results pipeline.
- **Review thay đổi pipeline.** Thay đổi `.gitlab-ci.yml` có thể đọc và gửi biến đến dịch vụ ngoài. Review mã pipeline trước khi chạy job có quyền truy cập secrets, đặc biệt với merge request từ fork.
- **Giới hạn quyền token.** `CI_JOB_TOKEN` chỉ dùng được với một số API/tài nguyên và chịu quyền truy cập/allowlist của project. Không giả định token có quyền như Personal Access Token.
- **Không xuất log toàn bộ môi trường.** Tránh `env`, `printenv`, `set -x` và lệnh in token khi debug.

GitLab có thể thay đổi tên, thời điểm khả dụng hoặc điều kiện của biến theo phiên bản. Khi một biến mới được giới thiệu, kiểm tra cột Availability và ghi chú phiên bản trong tài liệu chính thức; không mặc định instance cũ đã có biến đó.

## 12. Ví dụ tổng hợp: kiểm thử merge request, build branch và đóng gói tag

Giả sử nhóm muốn dùng cùng một `.gitlab-ci.yml` để:

- Chạy test cho merge request.
- Chạy lint và test khi push lên branch.
- Đóng gói image khi push tag.
- Đặt tên image bằng ref slug và commit SHA ngắn.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - when: never

stages:
  - verify
  - build
  - package

merge_request_tests:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/test.sh
    - 'printf "Merge request: !%s\n" "$CI_MERGE_REQUEST_IID"'

branch_checks:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - ./scripts/lint.sh
    - ./scripts/test.sh

build_image:
  stage: build
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA" .

package_release:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
  script:
    - ./scripts/package.sh "$CI_COMMIT_TAG"
```

Kết quả dự kiến:

| Sự kiện | Biến nhận diện chính | Job được thêm |
| --- | --- | --- |
| Push commit lên branch | `CI_PIPELINE_SOURCE=push`, `CI_COMMIT_BRANCH` có giá trị | `branch_checks`, `build_image` |
| Push tag | `CI_PIPELINE_SOURCE=push`, `CI_COMMIT_TAG` có giá trị | `package_release` |
| Tạo/cập nhật merge request | `CI_PIPELINE_SOURCE=merge_request_event`, `CI_MERGE_REQUEST_IID` có giá trị | `merge_request_tests` |
| Run pipeline từ giao diện | `CI_PIPELINE_SOURCE=web` | Không tạo pipeline vì workflow không cho phép |
| Schedule | `CI_PIPELINE_SOURCE=schedule` | Không tạo pipeline vì workflow không cho phép |

Nếu nhánh có merge request đang mở, GitLab có thể tạo cả branch pipeline và merge request pipeline từ cùng một lần push. Cấu hình thực tế cần quyết định có muốn chạy cả hai hay dùng workflow để tránh pipeline trùng. Ví dụ trên minh họa cách phân biệt ngữ cảnh; hãy bổ sung chính sách tránh trùng nếu project cần.

## 13. Chẩn đoán lỗi liên quan đến predefined variables

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Biến rỗng trong job | Biến chỉ có ở một loại pipeline hoặc yêu cầu keyword cụ thể | Kiểm tra nguồn pipeline, branch/tag/MR và điều kiện như `environment:name`. |
| `rules:if` không khớp | Dùng biến job-only hoặc so sánh sai giá trị | Kiểm tra Availability; thay bằng pre-pipeline/pipeline variable phù hợp. |
| `include:rules` không hoạt động | Dùng biến chỉ có trong giai đoạn pipeline hoặc job-only | Chỉ dùng pre-pipeline variables trong `include:rules`. |
| Branch pipeline không có `CI_COMMIT_BRANCH` | Pipeline thực tế là MR hoặc tag pipeline | Dùng `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` cho MR hoặc `CI_COMMIT_TAG` cho tag. |
| Tag schedule bị hiểu là tag push | Chỉ kiểm tra `CI_COMMIT_TAG` | Kết hợp với `CI_PIPELINE_SOURCE == "push"`. |
| `CI_ENVIRONMENT_*` rỗng | Job không khai báo `environment` hoặc không khai báo URL | Kiểm tra `environment:name` và `environment:url`. |
| `CI_JOB_ID` không dùng được trong rules | Đây là job-only variable | Chỉ dùng trong script hoặc ngữ cảnh job phù hợp. |
| Giá trị token không có quyền truy cập API | `CI_JOB_TOKEN` bị giới hạn theo quyền và allowlist | Kiểm tra endpoint được hỗ trợ, quyền người khởi chạy và job token allowlist. |

Khi debug, trước tiên in các metadata không nhạy cảm như nguồn pipeline, branch/tag, SHA, project path và job name. Tránh in toàn bộ environment vì có thể chứa token hoặc secrets.

## 14. Checklist chọn đúng predefined variable

- [ ] Xác định loại pipeline: push branch, push tag, merge request, schedule, web, API, trigger hay downstream.
- [ ] Kiểm tra biến cần dùng thuộc pre-pipeline, pipeline hay job-only.
- [ ] Dùng pre-pipeline variables cho `include:rules`.
- [ ] Chỉ dùng biến đã có trước thời điểm tạo pipeline trong `workflow` và job `rules`.
- [ ] Không dùng job-only variables trong `rules`, `workflow` hoặc `include`.
- [ ] Dùng `CI_COMMIT_BRANCH` cho branch, `CI_COMMIT_TAG` cho tag và `CI_MERGE_REQUEST_*` cho merge request.
- [ ] Kết hợp `CI_PIPELINE_SOURCE` khi cần phân biệt push với schedule hoặc các nguồn khác.
- [ ] Dùng `CI_DEFAULT_BRANCH` thay cho tên nhánh mặc định viết cứng.
- [ ] Dùng `CI_COMMIT_REF_SLUG` và SHA để tạo tên artifact/image an toàn.
- [ ] Kiểm tra điều kiện của `CI_ENVIRONMENT_*`, `CI_RUNNER_*` và token variables.
- [ ] Không ghi đè predefined variables, không in secrets và review thay đổi CI/CD trước khi chạy pipeline.
- [ ] Đối chiếu tài liệu đúng phiên bản GitLab đang sử dụng.

## 15. Tài liệu tham khảo

- [Predefined CI/CD variables reference](https://docs.gitlab.com/ci/variables/predefined_variables/) — danh sách biến, giai đoạn khả dụng, biến theo pipeline source và biến merge request.
- [CI/CD variables](https://docs.gitlab.com/ci/variables/) — cách sử dụng biến, bảo mật, protected variables và CI_JOB_TOKEN.
- [Where variables can be used](https://docs.gitlab.com/ci/variables/where_variables_can_be_used/) — vị trí hỗ trợ, cơ chế mở rộng và giai đoạn mở rộng biến.
- [Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — dùng `CI_PIPELINE_SOURCE`, biến predefined và điều kiện chọn job.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — cú pháp `.gitlab-ci.yml` và các keyword sử dụng biến.

