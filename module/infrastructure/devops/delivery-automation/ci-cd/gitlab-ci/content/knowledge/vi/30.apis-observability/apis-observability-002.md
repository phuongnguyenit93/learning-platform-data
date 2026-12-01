# Liên kết commit, merge request, pipeline, job và deployment

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Khi cần điều tra một bản phát hành, chỉ biết pipeline màu xanh hoặc một commit SHA thường chưa đủ. Nhóm cần lần theo toàn bộ chuỗi: thay đổi mã nguồn đến từ merge request nào, pipeline nào đã kiểm tra commit đó, job nào tạo artifact, job nào triển khai và deployment nào đang chạy trong môi trường.

GitLab cung cấp các định danh và REST API để liên kết những đối tượng này. Bài học tập trung vào cách đọc quan hệ trong giao diện, dùng predefined variables trong `.gitlab-ci.yml`, truy vấn API v4 và nối CI/CD với hệ thống observability bên ngoài. Sau bài học, người học có thể:

- Phân biệt commit SHA, project ID, merge request IID, pipeline ID, job ID và deployment ID.
- Lần từ commit tới merge request và các pipeline liên quan.
- Lấy danh sách job, trạng thái, thời gian, runner, log và artifact của pipeline.
- Xác định deployment được tạo bởi job/pipeline nào và đang gắn với environment nào.
- Truy vấn các merge request đã được đưa vào một deployment khi GitLab hỗ trợ tracking.
- Dùng `CI_COMMIT_SHA`, `CI_PIPELINE_ID`, `CI_JOB_ID`, `CI_MERGE_REQUEST_IID` và các biến environment đúng ngữ cảnh.
- Dùng `CI_TRACEPARENT` và `CI_TRACESTATE` để nối CI job với distributed tracing.
- Tạo quy trình truy vết có phân trang, quyền API tối thiểu và bằng chứng đủ để audit.

## 1. Mô hình liên kết của một lần giao phần mềm

Một luồng giao phần mềm thường bắt đầu từ commit trên nhánh nguồn. Commit đó được đưa vào một merge request, được kiểm tra bởi một hoặc nhiều pipeline, được thực thi qua các job và cuối cùng được một deployment job đưa lên environment.

```mermaid
flowchart TD
    C[Commit SHA] --> MR[Merge request]
    C --> P1[Push pipeline]
    MR --> PMR[MR pipeline]
    MR --> CM[Merge hoặc squash commit]
    CM --> PM[Pipeline trên target branch]
    P1 --> J1[Build / test jobs]
    PMR --> J2[Review / security jobs]
    PM --> J3[Package / release jobs]
    J3 --> DJ[Deployment job]
    DJ --> D[Deployment record]
    D --> E[Environment: staging / production]
    D --> DM[Merge requests được triển khai]
```

Đây là quan hệ có thể lần theo, nhưng không phải mọi đối tượng đều có quan hệ một-một:

- Một commit có thể xuất hiện trong nhiều pipeline: push, merge request, web, schedule, API hoặc pipeline bên ngoài.
- Một merge request có thể có nhiều pipeline khi source branch được cập nhật nhiều lần.
- Một pipeline có nhiều job và có thể có job retry với ID riêng.
- Một pipeline có thể kích hoạt child pipeline hoặc multi-project downstream pipeline.
- Một commit có thể được triển khai nhiều lần hoặc tới nhiều environment.
- Một deployment có thể bao gồm nhiều merge request nếu nó đưa nhiều commit mới vào environment.

Vì vậy, hãy dùng các định danh ổn định để nối quan hệ thay vì chỉ dựa vào tên branch, tên job hoặc tiêu đề commit.

## 2. Phân biệt các định danh quan trọng

| Đối tượng | Định danh nên lưu | Phạm vi và ý nghĩa |
| --- | --- | --- |
| Project | `CI_PROJECT_ID` | ID duy nhất của project trên GitLab instance. |
| Commit | `CI_COMMIT_SHA` | SHA đầy đủ của revision mà pipeline/job đang chạy. |
| Merge request | `CI_MERGE_REQUEST_IID` | Số MR hiển thị trong URL; duy nhất trong project. `CI_MERGE_REQUEST_ID` là ID toàn instance. |
| Pipeline | `CI_PIPELINE_ID` | ID pipeline duy nhất trên instance. `CI_PIPELINE_IID` chỉ duy nhất trong project. |
| Job | `CI_JOB_ID` | ID job duy nhất trên instance; retry tạo job ID mới. |
| Environment | `CI_ENVIRONMENT_ID`, `CI_ENVIRONMENT_NAME` | Định danh và tên environment gắn với deployment job. |
| Deployment | `deployment.id` từ Deployments API | ID của một lần triển khai trong project. |

Khi lưu dữ liệu ngoài GitLab, nên dùng tổ hợp `project_id + commit_sha + pipeline_id + job_id + deployment_id + environment`. Pipeline ID và job ID giúp xác định lần thực thi cụ thể; SHA cho biết mã nguồn; deployment ID và environment cho biết release đã được đưa tới đâu.

Không nhầm pipeline ID với pipeline IID. URL giao diện và một số API trả cả hai; `CI_PIPELINE_ID` là ID dùng trong endpoint `/pipelines/:pipeline_id`, còn IID là số nội bộ theo project. Tương tự, MR IID là số hiển thị trong URL `/merge_requests/:iid`.

## 3. Commit liên kết với merge request

Trong giao diện, mở commit để xem lịch sử, thông điệp và các MR có liên quan. Trong REST API, có thể lấy commit metadata và các merge request đã giới thiệu commit đó.

Lấy commit:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/repository/commits/$COMMIT_SHA"
```

Liệt kê merge request gắn với commit:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/repository/commits/$COMMIT_SHA/merge_requests"
```

Endpoint thứ hai trả về thông tin các merge request đã giới thiệu commit cụ thể. Nếu cần xem toàn bộ commit thuộc một MR, dùng endpoint lấy commit của MR:

```text
GET /projects/:id/merge_requests/:merge_request_iid/commits
```

Một số trường của merge request hữu ích khi truy vết:

- `iid`: số MR trong project.
- `source_branch`, `target_branch`: nhánh nguồn và nhánh đích.
- `sha`: SHA được MR API ghi nhận cho MR.
- `merge_commit_sha`: SHA của merge commit nếu phương thức merge tạo merge commit.
- `squash_commit_sha`: SHA của squash commit nếu bật squash.
- `state`, `merged_at`: trạng thái và thời điểm merge.
- `web_url`: liên kết trực tiếp tới MR.

Sau khi merge, SHA của commit trên target branch có thể khác SHA của commit trên source branch, đặc biệt khi squash hoặc tạo merge commit. Không suy luận rằng `CI_COMMIT_SHA` của pipeline trên `main` luôn giống SHA cuối của source branch trước khi merge. Hãy đối chiếu `merge_commit_sha`, `squash_commit_sha` và commit thực tế trong pipeline.

## 4. Merge request liên kết với pipeline

Một MR có thể có nhiều pipeline. Ví dụ, mỗi lần push lên source branch có thể tạo MR pipeline mới; project cũng có thể chạy merged results pipeline hoặc merge train pipeline.

Để lấy các pipeline của MR:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/merge_requests/$MR_IID/pipelines?per_page=100"
```

Phản hồi thường có `id`, `sha`, `ref` và `status`. So sánh `sha` với commit cần điều tra trước khi chọn pipeline. Trong merged results pipeline hoặc merge train, pipeline có thể chạy trên kết quả merge được GitLab tạo, vì vậy SHA pipeline có thể khác source branch HEAD.

Trong MR pipeline, các predefined variables quan trọng gồm:

| Biến | Ý nghĩa |
| --- | --- |
| `CI_MERGE_REQUEST_ID` | ID MR duy nhất trên instance. |
| `CI_MERGE_REQUEST_IID` | IID của MR trong project. |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Tên nhánh nguồn. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Tên nhánh đích. |
| `CI_MERGE_REQUEST_EVENT_TYPE` | `detached`, `merged_result` hoặc `merge_train`. |
| `CI_MERGE_REQUEST_REF_PATH` | Ref của MR, ví dụ `refs/merge-requests/42/head`. |

Các biến `CI_MERGE_REQUEST_*` chỉ có trong ngữ cảnh MR pipeline khi MR còn mở. Sau khi merge, một pipeline push trên `main` không còn các biến này. Khi truy vết sau merge, hãy dùng commit API, MR API hoặc deployment tracking.

## 5. Một commit có thể có nhiều pipeline

Để tìm các pipeline theo commit SHA, dùng Pipelines API:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines?sha=$COMMIT_SHA&per_page=100"
```

Có thể lọc thêm theo `ref`, `source`, `status`, `created_after` hoặc `created_before`:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines?sha=$COMMIT_SHA&ref=main&source=push&per_page=100"
```

Một pipeline response có các trường:

- `id`, `iid`, `project_id`.
- `sha`, `ref`, `source`, `tag`.
- `status`, `created_at`, `started_at`, `finished_at`.
- `duration`, `queued_duration`.
- `web_url` và `detailed_status`.

`source` giúp phân biệt push pipeline với MR pipeline, schedule, web, API, trigger hoặc child pipeline. Nếu chỉ lọc bằng SHA, có thể lấy nhầm pipeline không phải lần thực thi đang cần.

Theo mặc định, endpoint list project pipelines không trả child pipelines. Để lấy child pipelines, thêm `source=parent_pipeline`. Có thể truy vấn một child pipeline trực tiếp nếu đã biết ID.

## 6. Pipeline liên kết với job

Một pipeline có nhiều job thuộc các stage khác nhau. Dùng endpoint list jobs by pipeline:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID/jobs?per_page=100&include_retried=true"
```

`include_retried=true` rất quan trọng khi cần audit. Mặc định, GitLab không trả các job đã retry trong kết quả này; nếu chỉ lấy danh sách mặc định, có thể bỏ sót lần chạy thất bại trước khi job được retry thành công.

Job response có các trường hữu ích:

| Trường | Ý nghĩa khi điều tra |
| --- | --- |
| `id`, `name`, `stage` | Định danh và vị trí job trong pipeline. |
| `status`, `failure_reason` | Kết quả và nguyên nhân thất bại nếu có. |
| `commit.id`, `pipeline.id`, `ref` | Xác nhận job thuộc commit, pipeline và ref nào. |
| `created_at`, `started_at`, `finished_at` | Mốc thời gian thực thi. |
| `duration`, `queued_duration` | Thời gian chạy và thời gian chờ runner. |
| `runner`, `runner_manager` | Runner thực thi job. |
| `artifacts`, `artifacts_file`, `artifacts_expire_at` | Artifact được tạo và thời hạn lưu. |
| `web_url` | Liên kết job trong giao diện. |

Các trạng thái job có thể gồm `created`, `pending`, `preparing`, `running`, `success`, `failed`, `canceled`, `manual`, `skipped`, `waiting_for_resource` và `waiting_for_callback`. Phân biệt `pending` (đang chờ runner) với `waiting_for_resource` (đang chờ tài nguyên như resource group) khi phân tích độ trễ.

## 7. Lấy log, artifact và kết quả kiểm thử của job

Khi đã có `job_id`, có thể truy xuất log (trace) của job:

```bash
curl --location \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID/trace" \
  --output job-trace.log
```

Tải artifact archive:

```bash
curl --location \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID/artifacts" \
  --output job-artifacts.zip
```

Nếu chỉ cần một file trong artifact, dùng endpoint `/projects/:id/jobs/:job_id/artifacts/:artifact_path`. Artifact có thể hết hạn hoặc bị xóa theo retention policy; với bằng chứng release quan trọng, hãy đặt `expire_in` phù hợp hoặc lưu bản phát hành trong registry/package store có retention riêng.

Pipeline còn có Test Report API để lấy kết quả JUnit:

```text
GET /projects/:id/pipelines/:pipeline_id/test_report
GET /projects/:id/pipelines/:pipeline_id/test_report_summary
```

Không nhầm artifact archive với report metadata. Một pipeline có thể giữ file JUnit, coverage, security report và log ở các dạng artifact khác nhau.

## 8. Job trigger và downstream pipeline

Pipeline có thể khởi chạy child pipeline hoặc multi-project pipeline thông qua trigger job. Để truy vết các pipeline được kích hoạt từ một pipeline, dùng:

```text
GET /projects/:id/pipelines/:pipeline_id/trigger_jobs
```

Trong GitLab 19.2, route `trigger_jobs` được giới thiệu và route `bridges` cũ bị deprecated; với GitLab phiên bản mới, ưu tiên `trigger_jobs`. Từ trigger job, mở downstream pipeline được liên kết để tiếp tục truy vấn jobs.

Các biến upstream/downstream có thể hỗ trợ nối quan hệ:

- `CI_UPSTREAM_PROJECT_ID`: project đã kích hoạt pipeline hiện tại.
- `CI_UPSTREAM_PIPELINE_ID`: pipeline upstream.
- `CI_UPSTREAM_JOB_ID`: trigger job upstream.

Các biến này được giới thiệu trong GitLab 18.9. Với GitLab cũ hơn, cần dựa vào trigger job response hoặc metadata được truyền rõ ràng.

## 9. Deployment job tạo deployment record

GitLab tạo deployment record khi job khai báo `environment` và thực hiện deployment. Khai báo environment giúp GitLab ghi nhận deployment history, environment URL và trạng thái triển khai.

Ví dụ:

```yaml
deploy_production:
  stage: deploy
  environment:
    name: production
    url: https://app.example.com
    deployment_tier: production
  resource_group: production
  script:
    - ./ci/deploy.sh "$CI_COMMIT_SHA"
```

Trong job này:

- `CI_COMMIT_SHA` xác định commit được triển khai.
- `CI_PIPELINE_ID` xác định pipeline thực thi deployment.
- `CI_JOB_ID` xác định deployment job.
- `CI_ENVIRONMENT_ID`, `CI_ENVIRONMENT_NAME`, `CI_ENVIRONMENT_URL` xác định environment.
- `resource_group` điều phối deployment đồng thời; nó không thay thế environment tracking.

Deployment API trả về đối tượng `deployable` chứa job và pipeline, cùng commit và environment. Các liên kết quan trọng là:

| Deployment field | Liên kết |
| --- | --- |
| `id`, `iid`, `status` | Định danh và trạng thái lần triển khai. |
| `sha`, `ref` | Commit và ref được triển khai. |
| `environment.id`, `environment.name` | Environment nhận deployment. |
| `deployable.id`, `deployable.name` | Job tạo deployment record. |
| `deployable.pipeline.id`, `deployable.pipeline.web_url` | Pipeline sở hữu deployment job. |
| `deployable.commit.id` | Commit của deployment job. |

Nhờ đó, từ deployment record có thể quay lại job, pipeline và commit chính xác.

## 10. Liệt kê deployment theo environment

Để xem các lần triển khai production mới nhất:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/deployments?environment=production&order_by=id&sort=desc&per_page=100"
```

API hỗ trợ lọc theo environment, status và thời gian. Trường `deployable.pipeline` cho biết pipeline, còn `deployable.id` cho biết job triển khai. Hãy lưu `deployment.id` để có thể truy vấn chi tiết hoặc liên kết với hệ thống incident/change management.

Lấy một deployment cụ thể:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/deployments/$DEPLOYMENT_ID"
```

Nếu deployment được tạo bởi một công cụ ngoài GitLab, API có thể trả `deployable: null`. Trong trường hợp này, hãy giữ `sha`, `ref`, `environment`, `status` và deployment ID làm bằng chứng. Công cụ ngoài có thể tạo deployment record qua `POST /projects/:id/deployments` với các trường `environment`, `sha`, `ref`, `tag` và `status`.

## 11. Deployment liên kết với merge request

GitLab có thể xác định những merge request mới được đưa vào mỗi deployment. Khi deployment thành công, GitLab so sánh commit của deployment hiện tại với deployment trước đó trong cùng environment để xác định các MR mới được đưa vào.

Để bật tracking:

- Environment name không dùng folder `/` (environment dài hạn/top-level); hoặc
- Environment tier được xác định là `production` hoặc `staging`.

Ví dụ `production`, `production/aws` và `development` có thể được tracking; `review/$CI_COMMIT_REF_SLUG` và `testing/aws` không được tracking theo quy tắc tên/tier hiện hành. Có thể dùng `deployment_tier` trong `.gitlab-ci.yml` để khai báo tier rõ ràng. Thay đổi cấu hình chỉ áp dụng cho deployment mới, không tự bổ sung hoặc xóa liên kết của deployment cũ.

Khi deployment có tracking, truy vấn MR đã được triển khai:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/deployments/$DEPLOYMENT_ID/merge_requests"
```

Không phải deployment nào cũng có thể gắn với MR. Nếu endpoint trả danh sách rỗng, hãy kiểm tra environment tier/name, trạng thái deployment, phương thức merge và liệu deployment có phải là một deployment GitLab được theo dõi hay không. Không tự suy luận rằng một deployment không có MR vì nó không chứa thay đổi.

## 12. Predefined variables để lưu delivery context

GitLab cung cấp sẵn các biến cho pipeline và job. Một job có thể ghi chúng vào release manifest, artifact hoặc telemetry event để hệ thống khác tra cứu.

| Biến | Dùng để liên kết |
| --- | --- |
| `CI_PROJECT_ID`, `CI_PROJECT_PATH` | Project nguồn. |
| `CI_COMMIT_SHA`, `CI_COMMIT_REF_NAME`, `CI_COMMIT_TAG` | Commit, branch hoặc tag. |
| `CI_PIPELINE_ID`, `CI_PIPELINE_IID`, `CI_PIPELINE_URL` | Pipeline và liên kết giao diện. |
| `CI_PIPELINE_SOURCE` | Push, MR, schedule, web, API, trigger hoặc nguồn khác. |
| `CI_JOB_ID`, `CI_JOB_NAME`, `CI_JOB_URL`, `CI_JOB_STAGE` | Job thực thi. |
| `CI_MERGE_REQUEST_IID`, `CI_MERGE_REQUEST_ID` | MR context khi pipeline thuộc MR. |
| `CI_ENVIRONMENT_ID`, `CI_ENVIRONMENT_NAME`, `CI_ENVIRONMENT_URL`, `CI_ENVIRONMENT_TIER` | Environment của deployment job. |
| `CI_UPSTREAM_PROJECT_ID`, `CI_UPSTREAM_PIPELINE_ID`, `CI_UPSTREAM_JOB_ID` | Quan hệ với pipeline upstream. |

Không phải biến nào cũng có mặt ở mọi giai đoạn. Ví dụ `CI_JOB_ID` chỉ có khi Runner bắt đầu job; `CI_MERGE_REQUEST_IID` chỉ có trong MR pipeline; `CI_ENVIRONMENT_NAME` chỉ có khi job khai báo environment. Vì vậy, hãy kiểm tra điều kiện tồn tại trước khi ghi hoặc sử dụng biến.

## 13. Ví dụ pipeline lưu metadata của deployment

Ví dụ sau tạo artifact chứa thông tin liên kết từ deployment job. File metadata không chứa secret và có thể được lưu cùng job artifacts để audit.

```yaml
stages:
  - test
  - deploy

unit_test:
  stage: test
  script:
    - ./ci/unit-test.sh

deploy_production:
  stage: deploy
  needs:
    - unit_test
  environment:
    name: production
    url: https://app.example.com
    deployment_tier: production
  resource_group: production
  script:
    - ./ci/deploy.sh "$CI_COMMIT_SHA"
    - |
      {
        printf 'project_id=%s\n' "$CI_PROJECT_ID"
        printf 'project_path=%s\n' "$CI_PROJECT_PATH"
        printf 'commit_sha=%s\n' "$CI_COMMIT_SHA"
        printf 'ref=%s\n' "$CI_COMMIT_REF_NAME"
        printf 'pipeline_id=%s\n' "$CI_PIPELINE_ID"
        printf 'pipeline_url=%s\n' "$CI_PIPELINE_URL"
        printf 'job_id=%s\n' "$CI_JOB_ID"
        printf 'job_url=%s\n' "$CI_JOB_URL"
        printf 'environment=%s\n' "$CI_ENVIRONMENT_NAME"
        printf 'environment_url=%s\n' "$CI_ENVIRONMENT_URL"
        printf 'merge_request_iid=%s\n' "${CI_MERGE_REQUEST_IID:-}"
      } > delivery-context.txt
  artifacts:
    when: always
    paths:
      - delivery-context.txt
    expire_in: 90 days
```

Job này tạo delivery context với project, commit, pipeline, job và environment. Khi deploy từ branch pipeline sau merge, `merge_request_iid` có thể rỗng; khi đó dùng commit/MR API hoặc deployment tracking để tìm MR đã đưa thay đổi vào release.

Artifact là bằng chứng ở cấp job. Deployment record vẫn là nguồn chính để xác định deployment ID, trạng thái, commit và environment. Có thể lấy deployment record sau khi job hoàn tất rồi liên kết với `CI_JOB_ID`.

## 14. Truyền context sang hệ thống observability

Một hệ thống monitoring hoặc incident management có thể nhận metadata của release để hiển thị phiên bản đang chạy cùng lỗi và metrics. Nên gửi ít nhất:

- Project path và project ID.
- Commit SHA và tag/release version.
- Pipeline ID/URL và deployment job ID/URL.
- Environment name/tier.
- Deployment ID nếu đã truy xuất được.
- Thời điểm bắt đầu/kết thúc deployment và trạng thái.
- Image digest hoặc artifact checksum nếu ứng dụng đóng gói thành image/artifact.

GitLab cung cấp `CI_TRACEPARENT` và `CI_TRACESTATE` theo chuẩn W3C Trace Context. `CI_TRACEPARENT` có dạng `00-<trace_id>-<span_id>-01`; trace ID gắn với root pipeline và được chia sẻ giữa các job trong cùng pipeline hierarchy, còn span ID được tạo riêng cho từng job. `CI_TRACESTATE` chứa metadata GitLab theo dạng `gitlab=pipeline:<pipeline_id>;job:<job_id>`. Có thể truyền các header này tới telemetry collector hoặc API của hệ thống ngoài để nối sự kiện CI/CD với trace.

Ví dụ gửi request có trace context:

```bash
curl --fail --silent --show-error \
  --header "traceparent: $CI_TRACEPARENT" \
  --header "tracestate: $CI_TRACESTATE" \
  --header "Content-Type: application/json" \
  --data @delivery-event.json \
  "$OBSERVABILITY_INGEST_URL"
```

Ví dụ giả định endpoint nhận W3C trace headers và file `delivery-event.json` đã được tạo. Không ghi token, mật khẩu hoặc toàn bộ environment vào metadata. Chỉ gửi những trường được hệ thống quan sát cần để truy vết.

## 15. Quy trình truy vết một release từ đầu đến cuối

Khi có một deployment cần điều tra, có thể lần theo trình tự sau:

1. Từ environment, mở deployment history và lấy deployment ID mới nhất.
2. Gọi Deployments API để lấy `sha`, `ref`, `status`, `environment`, `deployable.id` và `deployable.pipeline.id`.
3. Dùng `deployable.pipeline.id` để mở pipeline và xác nhận pipeline `sha`, `ref`, `source`, `status`.
4. Lấy jobs của pipeline, bật `include_retried=true` để xem các lần retry.
5. Mở job deploy để kiểm tra log, artifact và thời gian chạy.
6. Dùng commit SHA của deployment để lấy commit metadata và merge requests liên quan.
7. Nếu deployment có MR tracking, gọi endpoint deployment/merge_requests để lấy các MR mới được đưa vào environment.
8. Mở MR và kiểm tra pipeline, approvals, commit list và thời điểm merge.
9. Nếu pipeline có downstream, lấy trigger jobs rồi tiếp tục truy vết ở project/pipeline được kích hoạt.
10. Đối chiếu release metadata với metrics, logs, traces và incident timeline.

```mermaid
sequenceDiagram
    participant O as Operator
    participant D as Deployments API
    participant P as Pipelines API
    participant J as Jobs API
    participant C as Commits/MR API
    O->>D: List deployments for production
    D-->>O: deployment id, sha, deployable job, pipeline
    O->>P: Get pipeline by pipeline id
    P-->>O: source, ref, sha, status, URL
    O->>J: List jobs include_retried=true
    J-->>O: job IDs, status, runner, duration
    O->>J: Get deploy job trace/artifacts
    J-->>O: log and evidence
    O->>C: Get commit and associated MRs
    C-->>O: commit metadata and MR references
```

## 16. Phân trang, quyền truy cập và độ tin cậy của API

REST API thường trả mặc định 20 records mỗi trang. Dùng `per_page` (tối đa thường là 100) và theo các `Link` header `rel="next"` để lấy hết kết quả. Với endpoint hỗ trợ keyset pagination, ưu tiên keyset khi đọc lượng dữ liệu lớn.

Một số điểm cần nhớ:

- Dùng project numeric ID hoặc URL-encoded project path đúng với project sở hữu đối tượng.
- Pipeline/job/deployment endpoint yêu cầu đúng project context, ngay cả khi một số ID duy nhất trên instance.
- Endpoint list jobs theo pipeline mặc định không gồm job đã retry; thêm `include_retried=true` nếu cần audit đầy đủ.
- Endpoint pipeline list mặc định bỏ child pipelines; dùng `source=parent_pipeline` khi cần.
- Commit API không trả một số total pagination headers vì lý do hiệu năng; đừng giả định luôn có `x-total-pages`.
- API có thể trả dữ liệu MR chưa hoàn tất ngay sau khi tạo; `diff_refs` và `changes_count` có thể được điền bất đồng bộ.
- Tôn trọng rate limit và retry khi gặp `429` theo `Retry-After`; tránh polling liên tục từng job.

Về xác thực:

- Dùng personal access token hoặc project access token có scope tối thiểu phù hợp cho tác vụ đọc API.
- `CI_JOB_TOKEN` chỉ được hỗ trợ cho một số endpoint; kiểm tra danh sách endpoint và job-token scope trước khi dùng.
- Lưu token dưới dạng masked/protected CI/CD variable hoặc secret manager; không commit token vào repository.
- Không in header Authorization, token hoặc toàn bộ environment vào job log.
- Khi tích hợp cross-project, cấp quyền truy cập đúng project đích và tránh dùng token có quyền rộng không cần thiết.

## 17. Lỗi thường gặp khi liên kết đối tượng

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Một SHA trả về nhiều pipeline | Cùng commit chạy push, MR, web hoặc schedule pipeline. | Lọc thêm `ref`, `source`, thời gian và đối chiếu pipeline ID. |
| Không thấy MR trong branch pipeline sau merge | `CI_MERGE_REQUEST_IID` chỉ có trong MR pipeline. | Dùng commit API hoặc MR/deployment tracking. |
| Pipeline SHA khác source branch SHA | Pipeline là merged results hoặc merge train pipeline. | Kiểm tra `CI_MERGE_REQUEST_EVENT_TYPE`, `merge_commit_sha` và `squash_commit_sha`. |
| Không tìm thấy job đã retry | API mặc định loại retried jobs. | Dùng `include_retried=true`. |
| Không thấy child pipeline | List project pipelines mặc định không bao gồm child. | Lọc `source=parent_pipeline` hoặc truy vấn child ID đã biết. |
| Deployment không có MR liên kết | Environment không đủ điều kiện tracking hoặc deployment không được GitLab theo dõi. | Kiểm tra environment name/tier và deployment record. |
| `deployable` là null | Deployment record được tạo bởi công cụ ngoài hoặc không gắn với CI job. | Dùng `sha`, `ref`, environment và metadata ngoài để truy vết. |
| Artifact không tải được | Artifact hết hạn, job bị xóa/erase hoặc thiếu quyền. | Kiểm tra retention, job ID và quyền API; lưu release evidence ở nơi có retention phù hợp. |
| API trả 404 dù đối tượng tồn tại | Sai project ID, IID/ID bị nhầm hoặc token không có quyền xem. | Xác minh project context và đúng loại ID. |
| API trả 401/403 | Token hết hạn, thiếu scope hoặc job token không được phép gọi endpoint. | Kiểm tra loại token, scope và job-token allowlist. |
| Thiếu trường MR ngay sau khi tạo | Một số metadata được tạo bất đồng bộ. | Retry có backoff và kiểm tra lại sau khi diff metadata được xử lý. |
| Trace không nối được với pipeline | Không truyền W3C trace context hoặc hệ thống ngoài không giữ header. | Truyền `CI_TRACEPARENT`/`CI_TRACESTATE` và kiểm tra trace propagation. |

## 18. Ví dụ API truy vấn theo từng bước

Ví dụ shell sau minh họa cách dùng các ID đã biết để lấy pipeline, jobs và deployments. Thay các giá trị mẫu bằng project ID, SHA, MR IID và environment thực tế.

```bash
set -euo pipefail

: "${GITLAB_URL:?GITLAB_URL is required}"
: "${GITLAB_API_TOKEN:?GITLAB_API_TOKEN is required}"
: "${PROJECT_ID:?PROJECT_ID is required}"
: "${COMMIT_SHA:?COMMIT_SHA is required}"

API="$GITLAB_URL/api/v4"
AUTH_HEADER="PRIVATE-TOKEN: $GITLAB_API_TOKEN"

echo "Commit metadata"
curl --fail --silent --show-error \
  --header "$AUTH_HEADER" \
  "$API/projects/$PROJECT_ID/repository/commits/$COMMIT_SHA" \
  | jq '{id, short_id, title, committed_date, web_url}'

echo "Merge requests that introduced this commit"
curl --fail --silent --show-error \
  --header "$AUTH_HEADER" \
  "$API/projects/$PROJECT_ID/repository/commits/$COMMIT_SHA/merge_requests?per_page=100" \
  | jq '.[] | {iid, title, state, source_branch, target_branch, web_url}'

echo "Pipelines for this commit"
curl --fail --silent --show-error \
  --header "$AUTH_HEADER" \
  "$API/projects/$PROJECT_ID/pipelines?sha=$COMMIT_SHA&per_page=100" \
  | jq '.[] | {id, iid, sha, ref, source, status, web_url}'

echo "Latest production deployments"
curl --fail --silent --show-error \
  --header "$AUTH_HEADER" \
  "$API/projects/$PROJECT_ID/deployments?environment=production&order_by=id&sort=desc&per_page=20" \
  | jq '.[] | {id, sha, ref, status, environment: .environment.name, job_id: (if .deployable then .deployable.id else null end), pipeline_id: (if .deployable and .deployable.pipeline then .deployable.pipeline.id else null end)}'
```

Ví dụ giả định `curl` và `jq` đã được cài. Khi cần truy vấn sâu hơn, lấy `pipeline_id` từ kết quả rồi gọi `/pipelines/:pipeline_id/jobs?include_retried=true`; lấy `job_id` để gọi `/jobs/:job_id/trace`; lấy `deployment_id` để gọi `/deployments/:deployment_id/merge_requests` nếu deployment hỗ trợ MR tracking.

## 19. Nguyên tắc thiết kế liên kết và quan sát delivery

- Dùng commit SHA đầy đủ để xác định mã nguồn; không chỉ dựa vào branch hoặc short SHA.
- Lưu project ID cùng pipeline, job, MR và deployment IDs.
- Phân biệt ID và IID; dùng đúng loại trong URL API.
- Lọc pipeline theo SHA, ref và source vì một commit có thể có nhiều pipeline.
- Xác định pipeline SHA của MR, merged results và merge train trước khi so sánh với source branch SHA.
- Dùng `include_retried=true` khi cần lịch sử job đầy đủ.
- Gắn deployment job với `environment` và deployment tier phù hợp.
- Dùng Deployment API để lần từ deployment tới commit, job và pipeline.
- Dùng deployment MR tracking khi environment đủ điều kiện.
- Lưu delivery metadata và artifact bằng chứng có retention phù hợp.
- Dùng `CI_TRACEPARENT`/`CI_TRACESTATE` để nối CI job với distributed tracing khi cần.
- Phân trang API, tôn trọng rate limits và cấp quyền token tối thiểu.
- Giữ URL giao diện từ `web_url` trong report để người vận hành mở nhanh đối tượng gốc.

Khi commit, merge request, pipeline, job và deployment được liên kết bằng định danh rõ ràng, nhóm có thể trả lời nhanh những câu hỏi quan trọng: thay đổi nào đã vào production, được kiểm tra bởi pipeline nào, job nào triển khai, ai thực hiện và log/bằng chứng nằm ở đâu. Đây là nền tảng để điều tra sự cố, audit release và nối GitLab CI/CD với hệ thống quan sát vận hành.

## Tài liệu tham khảo

- [GitLab Docs: Commits API](https://docs.gitlab.com/api/commits/)
- [GitLab Docs: Merge requests API](https://docs.gitlab.com/api/merge_requests/)
- [GitLab Docs: Pipelines API](https://docs.gitlab.com/api/pipelines/)
- [GitLab Docs: Jobs API](https://docs.gitlab.com/api/jobs/)
- [GitLab Docs: Deployments API](https://docs.gitlab.com/api/deployments/)
- [GitLab Docs: Deployments and merge request tracking](https://docs.gitlab.com/ci/environments/deployments/)
- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab Docs: REST API pagination](https://docs.gitlab.com/api/rest/#pagination)
