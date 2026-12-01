# Parent-child pipeline để tổ chức các phần cấu hình trong cùng project

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Khi project có nhiều thành phần hoặc nhiều luồng build độc lập, một file `.gitlab-ci.yml` duy nhất có thể trở nên dài và khó bảo trì. Có thể chia cấu hình thành nhiều file bằng `include`, hoặc tách một phần công việc thành child pipeline. Hai cách này không giống nhau: `include` ghép các cấu hình vào cùng một pipeline, còn parent-child pipeline tạo một pipeline con riêng trong cùng project, được khởi chạy bởi một trigger job của pipeline cha.

Sau bài học, người học có thể thiết kế parent-child pipeline, tổ chức cấu hình con bằng `trigger:include:local`, phân biệt child pipeline với `include` tĩnh và multi-project pipeline, truyền biến và artifact giữa cha-con, kiểm soát trạng thái bằng `strategy`, và chẩn đoán lỗi thường gặp.

## 1. Parent-child pipeline là gì?

Parent-child pipeline là mô hình trong đó một job của pipeline cha tạo một pipeline con trong cùng project. Job đó được khai báo bằng `trigger` và chỉ định cấu hình pipeline con. Pipeline con có các job, stage, rules và trạng thái riêng; pipeline cha có thể chờ kết quả của pipeline con theo chiến lược trigger được chọn.

Một project có thể dùng parent-child pipeline để chia pipeline theo thành phần, ví dụ frontend, backend, mobile, tài liệu hoặc hạ tầng. Mỗi phần có file cấu hình riêng, nhưng vẫn thuộc cùng repository và cùng project GitLab.

```mermaid
flowchart TD
    A[Commit vào repository] --> B[Parent pipeline]
    B --> C[Validate và chuẩn bị]
    C --> D[Trigger frontend child]
    C --> E[Trigger backend child]
    C --> F[Trigger docs child]
    D --> G[Frontend build và test]
    E --> H[Backend build và test]
    F --> I[Docs lint và build]
    G --> J[Child pipeline status]
    H --> K[Child pipeline status]
    I --> L[Child pipeline status]
    J --> M[Parent tổng hợp kết quả]
    K --> M
    L --> M
```

Pipeline cha có thể khởi chạy nhiều child pipeline. Các child có thể chạy song song nếu không có dependency buộc chúng phải chờ nhau và runner còn năng lực. Mỗi child pipeline có pipeline ID riêng, nhưng vẫn gắn với cùng project và ref/commit đã tạo pipeline cha.

### Những đặc điểm cần nhớ

- Child pipeline thuộc cùng project với parent pipeline.
- Child pipeline được tạo từ một trigger job của parent.
- Child pipeline có cấu hình, job graph, pipeline ID và trạng thái riêng.
- Child pipeline chạy trên cùng ref và commit của parent pipeline.
- Trong child pipeline, `CI_PIPELINE_SOURCE` có giá trị `parent_pipeline`.
- Child pipeline không phải là một lần push mới; nó được tạo bởi pipeline cha.

## 2. Phân biệt `include` cấu hình với parent-child pipeline

GitLab cho phép chia YAML thành nhiều file theo hai cách thường gặp. Chọn đúng cách giúp pipeline dễ đọc và có luồng thực thi rõ ràng.

| Cách tổ chức | Cơ chế | Kết quả |
| --- | --- | --- |
| `include:local` ở cấp cấu hình | Ghép YAML từ file khác vào cấu hình hiện tại | Vẫn là một pipeline, các job nằm trong cùng graph |
| `trigger:include:local` trong job | Trigger một pipeline con bằng file YAML trong repository | Tạo child pipeline riêng với graph và trạng thái riêng |
| `trigger:project` | Khởi chạy pipeline ở project khác | Tạo downstream multi-project pipeline |

Ví dụ `include:local` chỉ chia file cấu hình:

```yaml
include:
  - local: '.gitlab/ci/frontend-jobs.yml'
  - local: '.gitlab/ci/backend-jobs.yml'

stages:
  - build
  - test
```

Các job từ hai file được ghép vào cùng pipeline với `.gitlab-ci.yml`. Không có pipeline con mới và không có trigger job để theo dõi một pipeline khác.

Ví dụ parent-child pipeline:

```yaml
stages:
  - components

frontend-pipeline:
  stage: components
  trigger:
    include:
      - local: '.gitlab/ci/frontend-child.yml'
    strategy: mirror
```

Ở ví dụ này, GitLab tạo child pipeline từ `frontend-child.yml`. Trigger job có trạng thái phản ánh child pipeline theo `strategy: mirror`.

Hãy chọn `include` khi chỉ muốn chia nhỏ file YAML mà vẫn giữ một pipeline graph. Chọn parent-child khi mỗi thành phần cần pipeline graph, trạng thái, luồng thực thi hoặc quyền điều phối riêng.

## 3. Cấu trúc thư mục cấu hình

Một cách tổ chức thường dùng trong monorepo:

```text
project/
├── .gitlab-ci.yml
├── .gitlab/
│   └── ci/
│       ├── frontend-child.yml
│       ├── backend-child.yml
│       ├── docs-child.yml
│       └── shared/
│           └── test-template.yml
├── frontend/
├── backend/
└── docs/
```

File `.gitlab-ci.yml` là parent pipeline. Các file `*-child.yml` mô tả graph riêng cho từng phần. File cấu hình con có thể tiếp tục dùng `include` để tái sử dụng template, nhưng cần bảo đảm mọi đường dẫn `local` được giải quyết từ repository/ref phù hợp.

Đường dẫn trong `trigger:include:local` được tính từ repository của project, không phải thư mục hiện tại của runner. File phải tồn tại trong commit/ref mà parent pipeline đang sử dụng. Không dùng đường dẫn trên máy runner như `/builds/...` vì GitLab cần đọc cấu hình từ repository hoặc nguồn include được hỗ trợ.

## 4. Tạo child pipeline bằng `trigger:include:local`

Ví dụ tối thiểu gồm parent và child:

File `.gitlab-ci.yml`:

```yaml
stages:
  - components

backend-child:
  stage: components
  trigger:
    include:
      - local: '.gitlab/ci/backend-child.yml'
    strategy: mirror
```

File `.gitlab/ci/backend-child.yml`:

```yaml
stages:
  - build
  - test

build-backend:
  stage: build
  script:
    - cd backend
    - ./mvnw -B -ntp package -DskipTests
  artifacts:
    paths:
      - backend/target/*.jar
    expire_in: 1 week

test-backend:
  stage: test
  needs:
    - job: build-backend
      artifacts: true
  script:
    - cd backend
    - ./mvnw -B -ntp test
```

Parent pipeline có một trigger job tên `backend-child`. Khi job này chạy, GitLab đọc file cấu hình con và tạo child pipeline. Các job `build-backend` và `test-backend` xuất hiện trong graph của child pipeline, không phải như các job độc lập trực tiếp trong parent graph.

`strategy: mirror` khiến trạng thái trigger job phản ánh trạng thái pipeline con và chờ pipeline con hoàn tất. Điều này giúp parent pipeline không báo thành công khi child pipeline còn đang chạy hoặc đã thất bại.

### `strategy: mirror` và `strategy: depend`

| Strategy | Hành vi | Khi dùng |
| --- | --- | --- |
| Không khai báo strategy | Trigger job có thể hoàn tất ngay sau khi pipeline con được tạo; parent không chờ toàn bộ child result theo cách mirror | Chỉ dùng khi parent không cần đồng bộ trạng thái child |
| `depend` | Trigger job chờ downstream pipeline và phản ánh kết quả theo cơ chế phụ thuộc | Tương thích với cấu hình GitLab cũ hoặc project đang dùng strategy này |
| `mirror` | Trigger job chờ và phản ánh trạng thái downstream pipeline một cách trực tiếp | Lựa chọn phù hợp trên GitLab hỗ trợ `mirror` khi muốn parent tổng hợp kết quả child |

`strategy: mirror` được hỗ trợ từ GitLab 18.2. Nếu GitLab instance cũ chưa hỗ trợ, hãy kiểm tra phiên bản và dùng `depend` theo tài liệu phiên bản đó. Không bỏ strategy nếu parent cần bảo đảm child pipeline pass trước khi các bước sau của parent được coi là hoàn tất.

## 5. Chia pipeline theo thành phần bằng `rules:changes`

Trong monorepo, không phải mọi thay đổi đều cần build tất cả thành phần. Parent pipeline có thể dùng `rules:changes` trên trigger job để chỉ tạo child pipeline liên quan đến phần mã đã thay đổi.

```yaml
stages:
  - components

frontend-child:
  stage: components
  rules:
    - changes:
        - frontend/**/*
        - shared/ui/**/*
        - .gitlab/ci/frontend-child.yml
  trigger:
    include:
      - local: '.gitlab/ci/frontend-child.yml'
    strategy: mirror

backend-child:
  stage: components
  rules:
    - changes:
        - backend/**/*
        - shared/api/**/*
        - .gitlab/ci/backend-child.yml
  trigger:
    include:
      - local: '.gitlab/ci/backend-child.yml'
    strategy: mirror

docs-child:
  stage: components
  rules:
    - changes:
        - docs/**/*
        - '**/*.md'
        - .gitlab/ci/docs-child.yml
  trigger:
    include:
      - local: '.gitlab/ci/docs-child.yml'
    strategy: mirror
```

Nếu thay đổi `shared/ui/`, frontend child có thể chạy; nếu thay đổi `backend/`, backend child được tạo. Một commit có thể tạo nhiều child pipeline nếu thay đổi chạm nhiều vùng.

### Lưu ý về `rules:changes`

`rules:changes` xác định xem các đường dẫn có thay đổi trong ngữ cảnh so sánh của pipeline hay không. Với MR pipeline, GitLab so sánh thay đổi của merge request; với pipeline push hoặc pipeline không có push event, hành vi mặc định và `compare_to` có thể khác. Hãy kiểm tra loại pipeline đang chạy và cấu hình `compare_to` nếu cần so sánh với một ref cụ thể.

Đặt điều kiện chọn thành phần ở parent trigger job thường giúp quyết định tạo child pipeline được tập trung và dễ quan sát. Nếu child pipeline được tạo rồi, các job con có thể tiếp tục áp dụng `rules` cho các mục tiêu khác, nhưng không nên vô tình để mọi job bị loại khiến child pipeline rỗng hoặc trạng thái khó hiểu.

Nếu cần chạy child pipeline trong mọi trường hợp, có thể dùng rule mặc định hoặc thêm trigger job tổng hợp. Đừng dùng glob quá rộng nếu mục tiêu là tiết kiệm thời gian build; điều đó có thể khiến mọi child luôn được tạo.

## 6. Nhận diện nguồn pipeline trong child

Trong parent pipeline, `CI_PIPELINE_SOURCE` có giá trị tương ứng với nguồn đã khởi chạy parent, ví dụ `push`, `web` hoặc `merge_request_event`. Trong child pipeline, `CI_PIPELINE_SOURCE` luôn là `parent_pipeline`, vì child được tạo bởi pipeline cha.

Ví dụ:

```yaml
child-context:
  script:
    - echo "Child source: $CI_PIPELINE_SOURCE"
    - echo "Project: $CI_PROJECT_PATH"
    - echo "Ref: $CI_COMMIT_REF_NAME"
    - echo "Commit: $CI_COMMIT_SHA"
```

Nếu child pipeline được tạo từ parent MR pipeline, các biến MR như `CI_MERGE_REQUEST_ID` có thể được truyền vào ngữ cảnh child. Vì vậy, không dùng điều kiện `CI_PIPELINE_SOURCE == "merge_request_event"` trong child để nhận diện MR. Hãy kiểm tra biến MR như `CI_MERGE_REQUEST_ID` hoặc biến MR phù hợp với mục tiêu.

Ví dụ chỉ chạy job khi child được tạo từ MR context:

```yaml
child-mr-check:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline" && $CI_MERGE_REQUEST_ID'
  script:
    - ./scripts/check-merge-request.sh
```

Để job chạy trong child pipeline bất kể parent đến từ push, web hay MR:

```yaml
child-general-check:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
  script:
    - ./scripts/check-component.sh
```

### `workflow:rules` trong file child

Một file child có thể khai báo `workflow:rules`. Nếu workflow chỉ cho phép `push` hoặc `merge_request_event`, child có thể bị chặn vì nguồn thực tế là `parent_pipeline`. Hãy cho phép nguồn parent pipeline trong cấu hình child:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
    - when: never
```

Chỉ dùng cấu hình tối giản này nếu child chỉ được chạy từ parent. Nếu file child còn được dùng độc lập hoặc có nguồn khác, bổ sung các rule cần thiết theo chính sách project.

## 7. Truyền biến từ parent sang child

Child pipeline chạy trong cùng project và ref, nhưng không nên giả định mọi biến tùy chỉnh đều được truyền theo cách mong muốn. GitLab có cơ chế `trigger:forward` để kiểm soát việc chuyển YAML variables và pipeline variables.

```yaml
backend-child:
  stage: components
  variables:
    COMPONENT_NAME: backend
    RUN_EXTENDED_TESTS: "true"
  trigger:
    include:
      - local: '.gitlab/ci/backend-child.yml'
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
```

Các biến được khai báo trên trigger job được chuyển cho child pipeline. `forward.yaml_variables` kiểm soát việc chuyển YAML variables; `forward.pipeline_variables` kiểm soát pipeline variables được truyền vào parent. Theo mặc định, YAML variables được forward, còn pipeline variables không được forward. Hãy đặt rõ giá trị khi pipeline có nhiều nguồn biến hoặc cần giới hạn phạm vi.

### Hạn chế kế thừa biến toàn cục

Nếu child chỉ cần một tập biến nhỏ, có thể dùng `inherit:variables: false` để không kế thừa các default variables từ parent, rồi truyền rõ biến cần thiết:

```yaml
backend-child:
  stage: components
  inherit:
    variables: false
  variables:
    COMPONENT_NAME: backend
    BUILD_MODE: release
  trigger:
    include:
      - local: '.gitlab/ci/backend-child.yml'
    strategy: mirror
```

`inherit:variables` giúp kiểm soát YAML variables kế thừa. Nó không phải cơ chế thay thế quyền truy cập secret hoặc phân quyền project. Hãy kiểm tra các biến predefined, project/group variables và secrets có được cung cấp trong ngữ cảnh child theo cài đặt GitLab hay không.

Không truyền secret dưới dạng biến pipeline tùy ý nếu không cần. Child pipeline trong cùng project vẫn có thể chạy script được commit trong repository; hãy bảo đảm chỉ job và ref đáng tin cậy mới nhận credential nhạy cảm. Với các tham số cấu hình, dùng giá trị không nhạy cảm và kiểm tra đầu vào trước khi đưa vào shell.

## 8. Chia sẻ artifact giữa parent và child

Artifact do job trong parent tạo có thể được job trong child sử dụng. Với parent-child pipeline, `needs:pipeline:job` cho phép child lấy artifact từ job cụ thể trong pipeline cha hoặc cùng hierarchy, khi pipeline ID và job producer được chỉ định.

Parent pipeline:

```yaml
build-common:
  stage: build
  script:
    - ./scripts/build-common.sh
  artifacts:
    paths:
      - shared-dist/
    expire_in: 1 day

backend-child:
  stage: components
  variables:
    PARENT_PIPELINE_ID: $CI_PIPELINE_ID
  trigger:
    include:
      - local: '.gitlab/ci/backend-child.yml'
    strategy: mirror
```

Child pipeline `.gitlab/ci/backend-child.yml`:

```yaml
use-parent-artifact:
  script:
    - test -d shared-dist
    - ./scripts/package-backend.sh shared-dist/
  needs:
    - pipeline: $PARENT_PIPELINE_ID
      job: build-common
```

Parent truyền `PARENT_PIPELINE_ID` qua biến trên trigger job. Child dùng `needs:pipeline:job` để tải artifact từ job `build-common` trong đúng pipeline cha. Job producer phải hoàn tất thành công và artifact còn trong thời hạn lưu. Hãy xác minh cú pháp theo phiên bản GitLab đang triển khai và bảo đảm ID pipeline được truyền dưới dạng giá trị hợp lệ.

Không dùng `needs:project` để thay thế trong trường hợp cần lấy artifact của parent-child hierarchy. `needs:project` dành cho việc tải artifact từ project/ref khác theo cơ chế cross-project và có ngữ nghĩa khác.

### Artifact không tự động được truyền chỉ vì là child

Child pipeline có pipeline graph riêng. Việc nó thuộc cùng project không có nghĩa mọi file trong workspace parent tự xuất hiện trong child. Nếu child cần artifact, hãy dùng cơ chế truyền artifact được hỗ trợ; nếu chỉ cần cùng source code, child có thể checkout cùng ref/commit của project. Không dựa vào filesystem của runner hoặc thư mục build cục bộ còn sót lại giữa các job.

## 9. Dynamic child pipeline: tạo cấu hình con trong lúc chạy

Ngoài `trigger:include:local`, GitLab có thể tạo child pipeline từ một file YAML được sinh bởi job trước đó. Cách này hữu ích khi số thành phần hoặc ma trận job được xác định từ repository, manifest hoặc công cụ sinh cấu hình.

```yaml
stages:
  - prepare
  - child

generate-child-config:
  stage: prepare
  script:
    - ./scripts/generate-ci-config.sh > generated-child.yml
    - ./scripts/validate-generated-config.sh generated-child.yml
  artifacts:
    paths:
      - generated-child.yml

run-generated-child:
  stage: child
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate-child-config
    strategy: mirror
```

Job `generate-child-config` tạo file cấu hình và upload nó thành artifact. Trigger job yêu cầu GitLab đọc file đó làm cấu hình child pipeline. Việc phân tích YAML được GitLab thực hiện; đường dẫn `artifact` là đường dẫn trong artifact của producer, không phải đường dẫn tuyệt đối trên máy runner.

Dynamic child pipeline hữu ích khi số component thay đổi theo manifest hoặc khi công cụ cần tạo job theo danh sách module. Tuy nhiên, file YAML được sinh ra trở thành cấu hình thực thi CI, nên cần kiểm tra nội dung, giới hạn nguồn dữ liệu đầu vào và tránh để dữ liệu không tin cậy chèn lệnh tùy ý vào cấu hình.

### Không nhầm file cấu hình sinh động với artifact ứng dụng

Artifact `generated-child.yml` là cấu hình pipeline, không phải binary hoặc gói phát hành. Nó được dùng ở thời điểm tạo child pipeline. Các artifact ứng dụng khác vẫn cần khai báo và truyền riêng nếu child jobs cần dùng chúng.

## 10. Parent-child pipeline và multi-project pipeline

Hai mô hình đều dùng `trigger`, nhưng phạm vi project khác nhau:

| Tiêu chí | Parent-child | Multi-project downstream |
| --- | --- | --- |
| Project | Cùng project với parent | Project khác |
| Cấu hình | Thường dùng `trigger:include` với local, template hoặc artifact | Dùng `trigger:project` và ref của project đích |
| Ref/commit | Child dùng cùng ref/commit của parent | Downstream chạy theo ref được chỉ định ở project đích |
| Mục đích | Chia pipeline monorepo hoặc phân rã công việc trong cùng project | Điều phối nhiều repository/project hoặc chuỗi triển khai liên project |
| Quyền | Theo quyền và cấu hình của cùng project | Cần kiểm soát quyền trigger và truy cập project đích |

Ví dụ multi-project pipeline:

```yaml
trigger-deployment-project:
  stage: deploy
  trigger:
    project: platform/deployment-config
    branch: main
    strategy: mirror
```

Ví dụ này khởi chạy pipeline ở project `platform/deployment-config`, không phải child pipeline của project hiện tại. Chọn parent-child khi muốn phân chia công việc trong cùng repository; chọn multi-project khi cần điều phối một project khác.

## 11. Thiết kế parent-child pipeline cho monorepo

Một monorepo có frontend, backend và docs có thể dùng parent pipeline để phát hiện vùng thay đổi và trigger child tương ứng. Mỗi child quản lý build/test riêng, trong khi parent là điểm vào thống nhất.

Một số nguyên tắc thiết kế:

1. Giữ parent pipeline ngắn: kiểm tra cấu hình chung, chọn thành phần và trigger child.
2. Đặt child YAML gần với component hoặc trong thư mục `.gitlab/ci/` có quy ước rõ.
3. Dùng `rules:changes` trên trigger job để tránh tạo child không cần thiết.
4. Dùng `strategy: mirror` khi parent phải phản ánh kết quả child.
5. Dùng biến có tên rõ ràng và chỉ forward những gì child cần.
6. Dùng `needs:pipeline:job` khi child cần artifact do parent tạo.
7. Giữ cache và artifact tách biệt theo mục đích; không dùng cache làm kênh truyền binary cần tính đúng đắn.
8. Đặt runner và secrets theo mức tin cậy của component/pipeline.
9. Theo dõi thời gian từng child để biết thành phần nào làm chậm pipeline tổng.
10. Giới hạn số child pipeline được tạo nếu monorepo có hàng trăm module hoặc matrix lớn.

### Job graph và giới hạn phụ thuộc

Child pipeline là một graph riêng. `needs` trong child thông thường mô tả dependency giữa job của child. Nếu cần artifact từ parent, dùng `needs:pipeline:job` với pipeline ID và job producer. Không khai báo `needs` như thể job parent và child nằm trong cùng graph thông thường.

Parent có thể trigger nhiều child song song, nhưng runner concurrency, giới hạn pipeline và tài nguyên dịch vụ vẫn áp dụng. Một số child có thể chờ runner dù parent trigger đã chạy; hãy phân biệt trigger job đang chờ child với job con đang pending vì thiếu runner.

## 12. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Child pipeline không được tạo | Sai đường dẫn local, file không có trong ref hoặc cấu hình trigger không hợp lệ | Kiểm tra file tồn tại trong commit/ref và đường dẫn từ repository root |
| Trigger job thành công quá sớm dù child còn chạy | Không khai báo strategy chờ kết quả | Dùng `strategy: mirror` hoặc `depend` theo phiên bản |
| Parent pipeline pass dù child fail | Trigger job không phản ánh trạng thái child hoặc downstream được chạy không đồng bộ | Cấu hình strategy chờ và kiểm tra status của trigger job |
| Child pipeline rỗng hoặc không có job | `workflow:rules`/job `rules` loại mọi job, hoặc glob thay đổi không khớp | Kiểm tra `CI_PIPELINE_SOURCE=parent_pipeline`, rules và changes |
| Child job không nhận diện MR | Dùng điều kiện `CI_PIPELINE_SOURCE == "merge_request_event"` trong child | Dùng `CI_MERGE_REQUEST_ID` để kiểm tra MR context; source của child là `parent_pipeline` |
| Biến từ parent không có trong child | Biến không được forward, bị chặn bởi `inherit:variables` hoặc chưa khai báo trên trigger job | Kiểm tra `trigger:forward`, `inherit:variables` và biến được truyền rõ |
| Child không tải được artifact parent | Thiếu pipeline ID, sai job producer hoặc artifact đã hết hạn | Dùng `needs:pipeline:job`, kiểm tra producer thành công và `expire_in` |
| Child chạy sai commit/ref | Nhầm child với multi-project downstream hoặc cấu hình nguồn trigger khác | Kiểm tra project, ref và `CI_COMMIT_SHA` của parent/child |
| Dynamic child config bị từ chối | YAML sinh ra không hợp lệ hoặc đường dẫn artifact/job sai | Validate cấu hình sinh ra trước trigger và kiểm tra artifact producer |
| Pipeline tạo quá nhiều child | Glob quá rộng hoặc rules không giới hạn component | Thu hẹp `rules:changes`, gom nhóm module và kiểm soát fan-out |

### Checklist điều tra

1. Xác nhận trigger job có được thêm vào parent pipeline hay bị `rules` loại.
2. Kiểm tra log trigger job và thông báo tạo downstream pipeline.
3. Xác nhận file cấu hình con tồn tại trong đúng ref/commit.
4. Mở child pipeline và kiểm tra source, ref, commit, graph và job rules.
5. Kiểm tra strategy nếu trạng thái parent không phản ánh child.
6. Kiểm tra biến được forward và MR context trong child.
7. Kiểm tra pipeline ID, producer job và retention nếu cần artifact parent.
8. Với dynamic config, đọc file YAML đã sinh và xác nhận artifact upload thành công.

## 13. Ví dụ tổng hợp: monorepo frontend và backend

Parent `.gitlab-ci.yml`:

```yaml
stages:
  - components

frontend:
  stage: components
  rules:
    - changes:
        - frontend/**/*
        - shared/ui/**/*
  trigger:
    include:
      - local: '.gitlab/ci/frontend-child.yml'
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false

backend:
  stage: components
  rules:
    - changes:
        - backend/**/*
        - shared/api/**/*
  trigger:
    include:
      - local: '.gitlab/ci/backend-child.yml'
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
```

Child `.gitlab/ci/frontend-child.yml`:

```yaml
stages:
  - build
  - test

frontend-build:
  stage: build
  script:
    - cd frontend
    - npm ci
    - npm run build
  artifacts:
    paths:
      - frontend/dist/
    expire_in: 1 week

frontend-test:
  stage: test
  needs:
    - job: frontend-build
      artifacts: false
  script:
    - cd frontend
    - npm test
```

Child `.gitlab/ci/backend-child.yml`:

```yaml
stages:
  - build
  - test

backend-build:
  stage: build
  script:
    - cd backend
    - ./mvnw -B -ntp package -DskipTests
  artifacts:
    paths:
      - backend/target/*.jar
    expire_in: 1 week

backend-test:
  stage: test
  needs:
    - job: backend-build
      artifacts: true
  script:
    - cd backend
    - ./mvnw -B -ntp test
```

Với cấu hình này, thay đổi trong frontend hoặc shared UI tạo frontend child; thay đổi backend hoặc shared API tạo backend child. Nếu một commit chạm cả hai vùng, hai child pipeline được trigger. `strategy: mirror` giúp trạng thái trigger job phản ánh kết quả pipeline con để parent pipeline thể hiện chất lượng của các thành phần đã chạy.

Trong project thật, hãy bảo đảm `rules:changes` bao phủ các file dùng chung có thể ảnh hưởng đến component, ví dụ root build config, lockfile, Dockerfile hoặc shared library. Nếu một thay đổi ở root ảnh hưởng cả frontend và backend, thêm đường dẫn đó vào cả hai nhóm hoặc tạo job kiểm tra tổng hợp.

## 14. Checklist trước khi đưa parent-child vào sử dụng

- Có lý do rõ ràng để tách pipeline graph, không chỉ muốn chia file YAML.
- File child nằm trong repository và có mặt ở đúng ref/commit.
- Trigger job có `rules` phù hợp để tạo child đúng lúc.
- Dùng `strategy: mirror` khi parent phải chờ và phản ánh kết quả child; xác minh phiên bản GitLab hỗ trợ.
- Child `workflow:rules` cho phép `CI_PIPELINE_SOURCE=parent_pipeline`.
- Dùng `CI_MERGE_REQUEST_ID` nếu cần nhận diện MR context trong child.
- Truyền biến có chủ đích qua trigger job và `trigger:forward`.
- Dùng `needs:pipeline:job` nếu child cần artifact từ parent.
- Tách parent-child với multi-project pipeline và `include` tĩnh.
- Giới hạn secrets, runner và cache theo mức độ tin cậy của mã được chạy.
- Theo dõi fan-out, concurrency và thời gian chạy của từng child.

Parent-child pipeline giúp chia một pipeline lớn thành các graph con có trách nhiệm rõ ràng nhưng vẫn nằm trong cùng project. Khi trigger, rules, biến và artifact được cấu hình tường minh, mỗi thành phần có thể build/test độc lập, còn parent pipeline giữ vai trò điều phối và tổng hợp kết quả trước khi phát hành.
