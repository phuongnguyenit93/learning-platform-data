# Dùng include có điều kiện và child pipeline theo thành phần

Trong một monorepo, frontend, backend, thư viện dùng chung và công cụ triển khai có thể nằm trong cùng repository nhưng có vòng đời kiểm thử khác nhau. Nếu mọi thay đổi đều kích hoạt toàn bộ job, pipeline sẽ tốn thời gian và runner cho những thành phần không bị ảnh hưởng. GitLab CI/CD cung cấp hai cơ chế phối hợp: **include có điều kiện** chọn cấu hình cần nạp, còn **parent-child pipeline** tách quy trình của từng thành phần thành pipeline con có thể chạy độc lập.

Bài học thuộc chương **Monorepo và ma trận** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml**. Người học sẽ tổ chức pipeline gốc để nhận diện thành phần thay đổi, dùng `include:rules` và `rules:changes` để lựa chọn cấu hình, tạo child pipeline tĩnh hoặc động theo thành phần, truyền dữ liệu giữa pipeline cha và con, đồng bộ trạng thái và kiểm soát số lượng job được tạo.

## 1. Vì sao monorepo cần phân tách pipeline?

Một monorepo có thể có cấu trúc như sau:

```text
.
├── .gitlab-ci.yml
├── frontend/
│   ├── .gitlab-ci.yml
│   └── src/
├── backend/
│   ├── .gitlab-ci.yml
│   └── src/
├── packages/
│   ├── ui/
│   └── contracts/
├── infra/
└── ci/
```

Một thay đổi trong `frontend/` thường cần lint, unit test và build frontend. Thay đổi trong `backend/` cần kiểm thử API, migration hoặc build service. Nếu thay đổi `packages/contracts/` ảnh hưởng cả frontend và backend, hai quy trình phải cùng chạy.

Pipeline gốc có nhiệm vụ điều phối:

- Xác định các đường dẫn thay đổi.
- Quyết định thành phần nào cần kiểm thử.
- Kích hoạt pipeline con tương ứng.
- Theo dõi trạng thái các pipeline con.
- Tổng hợp artifact hoặc báo cáo cần dùng ở bước tiếp theo.

Mỗi child pipeline chịu trách nhiệm cho một thành phần. Nhờ vậy, nhóm có thể duy trì cấu hình, stage, runner và quy trình test riêng mà vẫn giữ một điểm khởi đầu chung tại repository.

```mermaid
flowchart TD
    A[Push hoặc Merge Request] --> B[Pipeline gốc]
    B --> C{Xác định đường dẫn thay đổi}
    C -->|frontend hoặc UI dùng chung| D[Child pipeline Frontend]
    C -->|backend hoặc contract| E[Child pipeline Backend]
    C -->|infra| F[Child pipeline Infrastructure]
    D --> G[Lint, test, build]
    E --> H[API test, build]
    F --> I[Validate, plan]
    G --> J[Trạng thái pipeline gốc]
    H --> J
    I --> J
```

Không phải mọi thay đổi đều cần tạo pipeline con. Ví dụ, cập nhật tài liệu có thể chỉ chạy kiểm tra Markdown ở pipeline gốc. Các đường dẫn chung cần được ánh xạ tới tất cả thành phần phụ thuộc vào chúng.

## 2. Phân biệt include có điều kiện và child pipeline

Hai cơ chế đều giúp chia nhỏ cấu hình nhưng hoạt động ở thời điểm và phạm vi khác nhau.

| Cơ chế | Vai trò | Kết quả |
|---|---|---|
| `include:rules` | Chọn file cấu hình được nạp khi GitLab tạo pipeline | Các job trong file được ghép vào cùng pipeline |
| `rules:changes` trên job trigger | Chọn khi nào job kích hoạt pipeline con | Một child pipeline được tạo nếu rule khớp |
| Parent-child pipeline | Tách quy trình thành pipeline riêng trong cùng project | Pipeline con có trạng thái và đồ thị job riêng |
| Dynamic child pipeline | Dùng file YAML do job tạo ra làm cấu hình pipeline con | Số lượng và nội dung job có thể được sinh theo thay đổi |

`include:rules` không tự tạo pipeline con. Nếu include được chọn, các job trong file sẽ thuộc pipeline gốc. Muốn tạo một child pipeline, cần một job dùng keyword `trigger` và `trigger:include`.

Ví dụ include có điều kiện:

```yaml
include:
  - local: '/ci/frontend-jobs.yml'
    rules:
      - changes:
          - 'frontend/**/*'
          - 'packages/ui/**/*'
```

File `ci/frontend-jobs.yml` được ghép vào pipeline gốc khi rule khớp. Các job frontend vẫn xuất hiện trong cùng pipeline đó.

Ví dụ child pipeline:

```yaml
run_frontend_pipeline:
  stage: fanout
  trigger:
    include:
      - local: 'frontend/.gitlab-ci.yml'
    strategy: mirror
  rules:
    - changes:
        - 'frontend/**/*'
        - 'packages/ui/**/*'
```

Job `run_frontend_pipeline` yêu cầu GitLab tạo một pipeline con từ file frontend. Các job lint, test và build trong file đó thuộc child pipeline.

Chọn include khi các job chỉ cần được gom vào cùng pipeline. Chọn child pipeline khi muốn tách quy trình, quản lý trạng thái, chạy nhiều nhóm công việc độc lập hoặc cho phép nhóm thành phần sở hữu cấu hình riêng.

## 3. Parent-child pipeline có đặc điểm gì?

Parent-child pipeline là pipeline con được kích hoạt từ một job trong pipeline cha và chạy trong cùng project.

Các đặc điểm quan trọng:

- Pipeline con dùng cùng project, ref và commit SHA với pipeline cha.
- Pipeline con có đồ thị job riêng và được hiển thị trong trang chi tiết của pipeline cha.
- Pipeline con không xuất hiện như một pipeline độc lập trong danh sách pipeline thông thường của project.
- Trigger job không sử dụng runner; GitLab tạo pipeline con trực tiếp.
- Mặc định, trigger job thành công ngay khi pipeline con được tạo thành công. Muốn chờ kết quả của pipeline con, cần cấu hình `trigger:strategy`.
- Pipeline con có thể được tự động hủy cùng pipeline cha khi cấu hình interruptible phù hợp.
- Một pipeline hierarchy có giới hạn số pipeline con; mặc định GitLab cho phép tối đa 1.000 downstream pipelines trong hierarchy.
- Độ sâu child pipeline tối đa là hai cấp child: pipeline cha có thể tạo pipeline con, và pipeline con có thể tạo thêm một cấp con nữa.

Parent-child pipeline phù hợp khi frontend, backend và infrastructure thuộc cùng repository, dùng chung commit và cần một trang tổng hợp trạng thái.

Nếu cần kích hoạt pipeline trong một project GitLab khác, đó là **multi-project pipeline**. Pipeline loại này có quyền truy cập, ref, danh tính và vòng đời riêng; người kích hoạt phải có quyền chạy pipeline ở project đích. Không nên dùng multi-project pipeline chỉ để chia nhỏ một monorepo nếu parent-child đã đáp ứng nhu cầu.

## 4. Kích hoạt child pipeline tĩnh theo thành phần thay đổi

Cách đơn giản nhất là tạo một file cấu hình cho mỗi thành phần và một trigger job tương ứng trong `.gitlab-ci.yml` gốc.

Ví dụ pipeline gốc:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'

stages:
  - verify
  - fanout

repository_checks:
  stage: verify
  image: alpine:3.21
  script:
    - echo "Run repository-wide checks here"

trigger_frontend:
  stage: fanout
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - 'frontend/**/*'
        - 'packages/ui/**/*'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - 'frontend/**/*'
        - 'packages/ui/**/*'
  trigger:
    include:
      - local: 'frontend/.gitlab-ci.yml'
    strategy: mirror
  variables:
    COMPONENT_NAME: frontend

trigger_backend:
  stage: fanout
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - 'backend/**/*'
        - 'packages/contracts/**/*'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - 'backend/**/*'
        - 'packages/contracts/**/*'
  trigger:
    include:
      - local: 'backend/.gitlab-ci.yml'
    strategy: mirror
  variables:
    COMPONENT_NAME: backend
```

Cấu hình trên minh họa các điểm sau:

- Pipeline gốc chạy cho merge request và branch pipeline.
- Khi có merge request, `rules:changes` so sánh thay đổi với nhánh đích.
- Với branch push, `rules:changes` so sánh với commit trước đó trên nhánh.
- Trigger frontend chạy khi frontend hoặc UI dùng chung thay đổi.
- Trigger backend chạy khi backend hoặc contract dùng chung thay đổi.
- `strategy: mirror` khiến trigger job chờ và phản ánh trạng thái pipeline con.

Hai rule trong mỗi trigger job là hai trường hợp thay thế nhau. Bên trong mỗi rule, điều kiện `if` và `changes` phải cùng khớp. Các đường dẫn trong cùng danh sách `changes` được hiểu theo quan hệ OR.

Ví dụ có một file `packages/contracts/openapi.yml` thay đổi, trigger backend sẽ chạy. Nếu frontend cũng phụ thuộc contract này, hãy thêm đường dẫn đó vào trigger frontend hoặc tạo một nhóm phụ thuộc dùng chung để cả hai child pipeline cùng được kích hoạt.

Các rule trên cố ý giới hạn nguồn pipeline là merge request hoặc push trên branch. Nếu bổ sung schedule, tag, web hoặc pipeline API, cần xác định baseline so sánh rõ ràng. Với các pipeline không có push event, `rules:changes` có thể luôn khớp nếu không chỉ định `compare_to`. Pipeline tag cũng cần được xử lý riêng vì `CI_COMMIT_BRANCH` không có giá trị trong tag pipeline.

## 5. Tổ chức cấu hình bên trong child pipeline

File `frontend/.gitlab-ci.yml` có thể sở hữu toàn bộ bước kiểm tra frontend:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
    - when: never

stages:
  - verify
  - test
  - package

frontend_lint:
  stage: verify
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm run lint

frontend_unit_tests:
  stage: test
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm test

frontend_build:
  stage: package
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm run build
  artifacts:
    paths:
      - frontend/dist/
    expire_in: 1 day
```

Trong child pipeline, `CI_PIPELINE_SOURCE` có giá trị `parent_pipeline`. Không dùng `CI_PIPELINE_SOURCE == "merge_request_event"` trong child pipeline để nhận biết merge request cha, vì child pipeline luôn có source là `parent_pipeline`.

Các biến `CI_MERGE_REQUEST_*` của pipeline cha được chuyển tới job trong child pipeline. Nếu chỉ muốn chạy một job khi child pipeline được kích hoạt từ merge request, dùng:

```yaml
frontend_mr_checks:
  stage: test
  image: node:22-alpine
  script:
    - cd frontend
    - npm run test:integration
  rules:
    - if: '$CI_MERGE_REQUEST_ID'
```

Nếu muốn một job chạy trong mọi child pipeline, dùng:

```yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
```

Điều kiện nguồn pipeline ở file con giúp tránh vô tình dùng cấu hình child pipeline như một branch pipeline độc lập. Nếu project còn cần chạy file đó trực tiếp, hãy thiết kế thêm rule cho nguồn pipeline độc lập một cách rõ ràng.

## 6. Truyền dữ liệu và tham số giữa pipeline cha, con

Pipeline con chạy trong cùng project và commit với pipeline cha, nhưng không tự động nhận mọi dữ liệu runtime từ job cha. Cần phân biệt các loại dữ liệu:

| Dữ liệu | Cách truyền | Lưu ý |
|---|---|---|
| Giá trị cấu hình đơn giản | `variables` trong trigger job | Dùng cho tên thành phần, chế độ test hoặc phiên bản |
| Tham số có kiểu và validation | `trigger:include:inputs` | Phù hợp với cấu hình tái sử dụng |
| Artifact của job cha | `needs:pipeline:job` trong job con | Phải chỉ rõ pipeline ID và job tạo artifact |
| CI/CD variables được forward | `trigger:forward` | Cần kiểm soát phạm vi và precedence |
| Secret | Secret manager hoặc CI/CD variable được bảo vệ theo project | Không truyền secret chỉ vì child pipeline cần chạy |

Ví dụ truyền thông tin thành phần và pipeline ID:

```yaml
trigger_frontend:
  stage: fanout
  variables:
    COMPONENT_NAME: frontend
    PARENT_PIPELINE_ID: '$CI_PIPELINE_ID'
  trigger:
    include:
      - local: 'frontend/.gitlab-ci.yml'
    strategy: mirror
  rules:
    - changes:
        - 'frontend/**/*'
```

Job trong child pipeline có thể đọc `COMPONENT_NAME` để hiển thị ngữ cảnh. Không truyền token, mật khẩu hoặc private key như một biến cấu hình thông thường nếu có thể dùng cơ chế secrets phù hợp.

### Dùng CI/CD inputs cho cấu hình tái sử dụng

Inputs cung cấp tham số có kiểu, giá trị mặc định và kiểm tra lựa chọn. Ví dụ file `ci/component-child.yml`:

```yaml
spec:
  inputs:
    component:
      description: "Tên thành phần cần kiểm thử"
      options:
        - frontend
        - backend
---
stages:
  - test

component_tests:
  stage: test
  image: alpine:3.21
  script:
    - echo "Run tests for $[[ inputs.component ]]"
```

Trigger job truyền input:

```yaml
trigger_frontend:
  stage: fanout
  trigger:
    include:
      - local: 'ci/component-child.yml'
        inputs:
          component: frontend
    strategy: mirror
  rules:
    - changes:
        - 'frontend/**/*'
```

`trigger:include:inputs` được hỗ trợ từ GitLab 17.11. Với GitLab cũ hơn, cần kiểm tra khả năng hỗ trợ của instance và có thể dùng biến theo cách truyền thống. Inputs phù hợp cho tham số cấu hình; variables phù hợp cho dữ liệu cần có trong môi trường thực thi của job.

### Chuyển artifact từ pipeline cha sang con

Artifact không tự động xuất hiện trong workspace của child pipeline. Nếu child pipeline cần dùng file do job cha tạo, hãy truyền pipeline ID rồi dùng `needs:pipeline:job`.

Trong pipeline cha:

```yaml
build_shared_contract:
  stage: verify
  script:
    - mkdir -p build
    - echo "contract bundle" > build/contracts.txt
  artifacts:
    paths:
      - build/contracts.txt

trigger_backend:
  stage: fanout
  variables:
    PARENT_PIPELINE_ID: '$CI_PIPELINE_ID'
  trigger:
    include:
      - local: 'backend/.gitlab-ci.yml'
    strategy: mirror
```

Trong file `backend/.gitlab-ci.yml`:

```yaml
backend_contract_tests:
  stage: test
  image: alpine:3.21
  needs:
    - pipeline: '$PARENT_PIPELINE_ID'
      job: build_shared_contract
  script:
    - cat build/contracts.txt
```

Job trong child pipeline chỉ tải artifact từ job cha đã hoàn thành thành công. `pipeline` là ID pipeline cha và `job` là tên job tạo artifact. Cách này dành cho pipeline trong cùng hierarchy; với multi-project pipeline, cơ chế truy xuất artifact khác.

Tài liệu GitLab hiện liệt kê khả năng lấy artifact upstream bằng `needs:pipeline:job` ở tier Premium và Ultimate. Với GitLab Self-Managed, hãy kiểm tra tier và phiên bản của instance trước khi chọn cách truyền artifact này.

## 7. Dynamic child pipeline: sinh cấu hình từ danh sách thành phần thay đổi

Child pipeline tĩnh phù hợp khi số thành phần ít và cấu trúc ít thay đổi. Với monorepo lớn, có thể cần sinh file YAML từ danh sách đường dẫn thay đổi. Đây là dynamic child pipeline.

Luồng hoạt động:

1. Một job xác định các file thay đổi giữa baseline và commit hiện tại.
2. Script ánh xạ đường dẫn tới danh sách thành phần cần chạy.
3. Script tạo file YAML chỉ chứa job cho các thành phần đó.
4. Job upload YAML như artifact.
5. Trigger job dùng `trigger:include:artifact` để tạo child pipeline từ file được sinh.

```mermaid
flowchart TD
    A[Pipeline cha] --> B[Job phân tích diff]
    B --> C[Danh sách thành phần thay đổi]
    C --> D[Sinh generated-child.yml]
    D --> E[Upload artifact]
    E --> F[Trigger dynamic child pipeline]
    F --> G[Chạy job của các thành phần]
```

Ví dụ pipeline cha:

```yaml
stages:
  - prepare
  - fanout

generate_component_config:
  stage: prepare
  image: alpine:3.21
  variables:
    GIT_DEPTH: "0"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  before_script:
    - apk add --no-cache git
  script:
    - chmod +x ci/generate-component-config.sh
    - ci/generate-component-config.sh
  artifacts:
    paths:
      - generated-child.yml
    expire_in: 1 hour

trigger_generated_components:
  stage: fanout
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_component_config
    strategy: mirror
```

Ví dụ script `ci/generate-component-config.sh`:

```bash
#!/bin/sh
set -eu

ZERO_SHA="0000000000000000000000000000000000000000"

if [ "$CI_PIPELINE_SOURCE" = "merge_request_event" ] &&
   [ -n "$CI_MERGE_REQUEST_DIFF_BASE_SHA" ]; then
  BASE_SHA="$CI_MERGE_REQUEST_DIFF_BASE_SHA"
elif [ "$CI_COMMIT_BEFORE_SHA" != "$ZERO_SHA" ]; then
  BASE_SHA="$CI_COMMIT_BEFORE_SHA"
else
  git fetch origin "+refs/heads/$CI_DEFAULT_BRANCH:refs/remotes/origin/$CI_DEFAULT_BRANCH"
  BASE_SHA="$(git merge-base "$CI_COMMIT_SHA" "origin/$CI_DEFAULT_BRANCH")"
fi

git diff --name-only "$BASE_SHA" "$CI_COMMIT_SHA" > changed-files.txt

cat > generated-child.yml <<'YAML'
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
    - when: never

stages:
  - test
YAML

FOUND_COMPONENT=0

if grep -qE '^(frontend/|packages/ui/)' changed-files.txt; then
  FOUND_COMPONENT=1
  cat >> generated-child.yml <<'YAML'

frontend_tests:
  stage: test
  image: node:22-alpine
  script:
    - cd frontend
    - npm ci
    - npm test
YAML
fi

if grep -qE '^(backend/|packages/contracts/)' changed-files.txt; then
  FOUND_COMPONENT=1
  cat >> generated-child.yml <<'YAML'

backend_tests:
  stage: test
  image: golang:1.24-alpine
  script:
    - cd backend
    - go test ./...
YAML
fi

if [ "$FOUND_COMPONENT" -eq 0 ]; then
  cat >> generated-child.yml <<'YAML'

no_component_changes:
  stage: test
  image: alpine:3.21
  script:
    - echo "No component requires tests"
YAML
fi
```

Trong ví dụ:

- Merge request dùng `CI_MERGE_REQUEST_DIFF_BASE_SHA` làm baseline.
- Branch push dùng `CI_COMMIT_BEFORE_SHA`; nếu là lần push đầu tiên, script tìm merge base với nhánh mặc định.
- `git diff --name-only` tạo danh sách file thay đổi.
- Các biểu thức `grep` chỉ ánh xạ những prefix đã được cho phép.
- Nếu không có thành phần cần test, child config vẫn có một job thông báo thay đổi không ảnh hưởng thành phần đã khai báo.

Ví dụ là bộ khung để minh họa cách sinh cấu hình. Repository thực tế cần điều chỉnh baseline cho schedule, tag, pipeline thủ công hoặc merge results; bảo đảm các commit cần so sánh có trong checkout. `GIT_DEPTH: "0"` giúp script có lịch sử cần thiết nhưng có thể làm thời gian clone tăng.

Không đưa tên job, câu lệnh shell hoặc nội dung tùy ý từ commit vào YAML mà không kiểm soát. Hãy dùng danh sách thành phần cho phép và ánh xạ mỗi thành phần sang một đoạn cấu hình cố định. Điều này ngăn nội dung commit hoặc tên đường dẫn được đưa trực tiếp vào cấu hình có thể thực thi.

Dynamic child pipeline có một giới hạn quan trọng: không thể dùng CI/CD variables trong phần `include` của file cấu hình động được sinh. Hãy tạo sẵn nội dung cấu hình đầy đủ hoặc dùng các tham số phù hợp ở trigger job. File YAML sinh ra phải hợp lệ và nằm trong giới hạn artifact của GitLab.

Đường dẫn trong `trigger:include:artifact` được GitLab server phân tích, không phải runner. Vì vậy, dùng dấu `/` theo hệ điều hành của GitLab server khi chỉ định đường dẫn artifact, kể cả khi job chạy trên Windows runner.

## 8. Kết hợp child pipeline với parallel:matrix

Sau khi pipeline con đã được chọn theo thành phần, các job bên trong nó có thể tiếp tục chạy theo ma trận phiên bản runtime, nền tảng hoặc cấu hình.

Ví dụ kiểm thử frontend trên hai phiên bản Node.js:

```yaml
frontend_unit_tests:
  stage: test
  parallel:
    matrix:
      - NODE_VERSION:
          - "20"
          - "22"
  image: "node:$NODE_VERSION-alpine"
  script:
    - cd frontend
    - npm ci
    - npm test
```

Nếu child pipeline frontend chỉ được kích hoạt khi frontend thay đổi, ma trận chỉ được tạo trong những lần pipeline cần kiểm thử frontend. Cách này kết hợp chọn thành phần ở cấp pipeline với kiểm thử nhiều cấu hình ở cấp job.

Ma trận làm tăng số lượng job theo tích của các giá trị được khai báo. Nếu có nhiều thành phần, nhiều phiên bản runtime và nhiều hệ điều hành, số job có thể tăng rất nhanh. Hãy chỉ đưa các tổ hợp thực sự cần thiết vào ma trận, giới hạn concurrency và dùng cache phù hợp.

## 9. Đồng bộ trạng thái và xử lý lỗi

Mặc định, trigger job được đánh dấu thành công khi GitLab tạo được downstream pipeline. Nó không đợi tất cả job trong pipeline con hoàn thành. Nếu pipeline cha có bước phát hành phụ thuộc kết quả kiểm thử của pipeline con, cần chọn strategy phù hợp.

| Strategy | Hành vi |
|---|---|
| Không khai báo | Trigger job hoàn thành khi pipeline con được tạo |
| `depend` | Chờ pipeline con và phản ánh trạng thái theo cơ chế cũ |
| `mirror` | Chờ pipeline con và phản ánh trạng thái downstream chính xác |

`strategy: mirror` được giới thiệu trong GitLab 18.2 và là lựa chọn được khuyến nghị cho cấu hình mới. Với instance cũ chưa hỗ trợ, hãy kiểm tra phiên bản; `depend` có thể dùng như phương án tương thích tạm thời nhưng không được khuyến nghị cho thiết kế mới.

Trigger job không cần runner. Nếu trigger job bị pending lâu, thường cần kiểm tra lỗi tạo downstream pipeline, file cấu hình không hợp lệ, quyền truy cập hoặc ref của file include.

Nếu child pipeline cần artifact của parent, hãy dùng `needs:pipeline:job` như phần trước. Từ GitLab 18.6, một số báo cáo child pipeline như JUnit, code quality, Terraform và metric có thể xuất hiện trong merge request widget; security reports được hỗ trợ từ GitLab 18.9. Để pipeline cha đợi báo cáo được tạo xong, dùng strategy chờ downstream hoàn tất, ưu tiên `strategy: mirror` trên phiên bản có hỗ trợ.

## 10. Giới hạn, quyền và chi phí vận hành

Tách pipeline giúp giảm số job không liên quan, nhưng việc tạo quá nhiều child pipeline cũng có chi phí.

Cần kiểm soát:

- **Số pipeline con:** một hierarchy có giới hạn số downstream pipeline; mặc định là 1.000.
- **Độ sâu:** child pipeline tối đa hai cấp child. Tránh tạo cấu trúc lồng nhau quá sâu.
- **Concurrency:** nhiều child pipeline có thể chạy song song và cạnh tranh runner, database, registry hoặc dịch vụ test.
- **Artifacts:** giữ artifact đủ lâu để downstream tải, nhưng tránh upload file lớn không cần thiết.
- **Runner tags:** gắn runner phù hợp cho từng thành phần; không để job test nhẹ chờ runner build image đặc biệt.
- **Secrets:** chỉ cấp secret cho thành phần và môi trường cần dùng. Không forward toàn bộ pipeline variables chỉ để truyền một tham số.
- **Quyền pipeline:** parent-child trong cùng project kế thừa phạm vi project; multi-project pipeline cần quyền ở project đích.
- **Template:** khi child pipeline dùng cấu hình từ project khác, pin ref bằng tag hoặc commit SHA để kết quả tái lập.

Nếu pipeline cha có `interruptible: true` và project bật auto-cancel pipeline redundant, child pipeline cũng có thể bị hủy khi một pipeline mới được tạo trên cùng ref. Cần cân nhắc điều này với job triển khai, migration hoặc thao tác không thể hủy giữa chừng.

## 11. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Trigger job không xuất hiện | `rules:changes` không khớp đường dẫn hoặc pipeline source không đúng | Kiểm tra path mapping, loại pipeline và baseline |
| Child pipeline không được tạo | Sai đường dẫn include hoặc YAML con không hợp lệ | Dùng CI Lint và xác minh file đã được commit |
| Job con không chạy trong merge request | Kiểm tra `CI_PIPELINE_SOURCE == "merge_request_event"` trong child | Dùng `CI_PIPELINE_SOURCE == "parent_pipeline"` hoặc `CI_MERGE_REQUEST_ID` |
| Trigger job xanh dù test con thất bại | Không khai báo strategy chờ downstream | Dùng `strategy: mirror` |
| Child job không tìm thấy artifact cha | Artifact không tự được chuyển sang child | Dùng `needs:pipeline:job` với pipeline ID cha và job nguồn |
| Dynamic child pipeline không đọc được biến trong include | GitLab không hỗ trợ CI/CD variables trong include của dynamic config | Sinh cấu hình đầy đủ hoặc truyền input/variable ở trigger phù hợp |
| Dynamic child pipeline báo không tìm thấy YAML | Sai artifact name, job producer hoặc đường dẫn | Đối chiếu `trigger:include:artifact` và `job` với `artifacts:paths` |
| Child pipeline không có job | File động không sinh job nào hoặc rules của tất cả job đều loại | Sinh job no-op hoặc kiểm tra điều kiện chọn thành phần |
| Pipeline tạo quá nhiều job | Mapping path rộng hoặc ma trận có quá nhiều tổ hợp | Giới hạn prefix, rút gọn ma trận và concurrency |
| Job test thành phần bị bỏ sót | Thư viện dùng chung chưa được ánh xạ tới thành phần phụ thuộc | Duy trì dependency map và thêm test cho consumer |

Một lỗi đặc biệt phổ biến là dùng sai `CI_PIPELINE_SOURCE`. Với child pipeline, giá trị luôn là `parent_pipeline`; với multi-project pipeline, giá trị là `pipeline`. Hai loại downstream pipeline cần rule khác nhau.

## 12. Bài thực hành: tách monorepo thành child pipeline

Thực hiện trên project thử nghiệm hoặc nhánh riêng.

**Bước 1 — Tạo cấu trúc thành phần.**

Tạo các thư mục `frontend/`, `backend/`, `packages/ui/` và `packages/contracts/`. Mỗi thành phần có một file `.gitlab-ci.yml` riêng.

**Bước 2 — Tạo pipeline cha.**

Khai báo stage `fanout` và các trigger job cho frontend, backend. Dùng `rules:changes` để chọn thành phần cần chạy.

**Bước 3 — Tạo pipeline con frontend.**

Trong `frontend/.gitlab-ci.yml`, khai báo workflow chỉ nhận source `parent_pipeline`, rồi thêm job lint, unit test và build.

**Bước 4 — Tạo pipeline con backend.**

Trong `backend/.gitlab-ci.yml`, khai báo job test API và build. Thêm đường dẫn `packages/contracts/**/*` vào rule trigger backend.

**Bước 5 — Kiểm tra merge request.**

Tạo merge request chỉ thay đổi frontend. Xác nhận frontend child pipeline được tạo và backend child pipeline không xuất hiện. Sau đó thay đổi contract dùng chung và xác nhận các thành phần phụ thuộc được kích hoạt.

**Bước 6 — Đồng bộ trạng thái.**

Thử bỏ `strategy` ở trigger job để quan sát trạng thái mặc định. Sau đó dùng `strategy: mirror` và tạo một test thất bại trong child pipeline để xác nhận pipeline cha nhận trạng thái thất bại.

**Bước 7 — Truyền artifact.**

Tạo job cha xuất artifact contract bundle. Truyền `CI_PIPELINE_ID` qua biến `PARENT_PIPELINE_ID`, sau đó dùng `needs:pipeline:job` trong child pipeline backend để tải artifact.

**Bước 8 — Sinh child config động.**

Tạo job phân tích diff, sinh `generated-child.yml`, upload artifact và kích hoạt dynamic child pipeline bằng `trigger:include:artifact`. Thử trường hợp chỉ frontend thay đổi, chỉ backend thay đổi và không có thành phần nào thay đổi.

**Bước 9 — Mở rộng bằng ma trận.**

Trong frontend child pipeline, chạy test trên hai phiên bản Node.js. Quan sát số job được tạo và giới hạn concurrency để tránh sử dụng quá nhiều runner.

Khi hoàn thành, người học cần giải thích được:

1. `include:rules` khác trigger job dùng `rules:changes` như thế nào?
2. Khi nào nên dùng child pipeline tĩnh và khi nào nên sinh dynamic child pipeline?
3. Vì sao child pipeline có `CI_PIPELINE_SOURCE` là `parent_pipeline`?
4. Làm thế nào để child pipeline nhận biết nó được kích hoạt từ merge request?
5. Vì sao `strategy: mirror` cần thiết khi pipeline cha phụ thuộc kết quả test con?
6. Làm thế nào để child pipeline tải artifact từ job cha?
7. Vì sao không thể dùng CI/CD variables trong `include` của dynamic child config?
8. Làm thế nào để tránh tạo quá nhiều pipeline con và job trong ma trận?

## 13. Nguyên tắc thiết kế

Hãy bắt đầu bằng dependency map giữa thư mục và thành phần. Dùng `rules:changes` để kích hoạt đúng trigger job; dùng child pipeline tĩnh khi cấu trúc thành phần ổn định và dynamic child pipeline khi danh sách job cần chạy được xác định lúc pipeline thực thi.

Giữ mỗi child pipeline sở hữu các bước verify, test và package của thành phần. Dùng inputs cho tham số cấu hình, variables cho dữ liệu runtime, `needs:pipeline:job` cho artifact cha và `strategy:mirror` để đồng bộ trạng thái. Kiểm tra baseline khi so sánh thay đổi, giới hạn số pipeline/job và chỉ cấp quyền runner hoặc secret cần thiết.

## 14. Kết luận

`include:rules` chọn cấu hình được ghép vào pipeline hiện tại; trigger job với `rules:changes` tạo child pipeline cho thành phần cần xử lý. Child pipeline tĩnh phù hợp với monorepo có các thành phần và cấu hình ổn định. Dynamic child pipeline phù hợp khi cần sinh danh sách job từ diff hoặc dependency map tại thời điểm chạy.

Khi thiết kế, cần hiểu source `parent_pipeline`, cách truyền input/variable và artifact, trạng thái trigger job, giới hạn hierarchy và quyền runner. Tổ chức tốt các ranh giới này giúp pipeline monorepo chỉ chạy kiểm thử liên quan, đồng thời giữ trạng thái và kết quả của từng thành phần rõ ràng.

## Tài liệu tham khảo

- [GitLab Docs: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
- [GitLab Docs: Use CI/CD configuration from other files](https://docs.gitlab.com/ci/yaml/includes/)
- [GitLab Docs: Job rules](https://docs.gitlab.com/ci/jobs/job_rules/)

