# Tổ chức monorepo bằng child pipeline hoặc ma trận phù hợp

Một monorepo lưu nhiều dịch vụ, thư viện hoặc ứng dụng trong cùng một repository. Cách tổ chức này giúp nhóm chia sẻ mã nguồn, quy tắc kiểm tra và thay đổi liên quan trong cùng một lần commit. Tuy nhiên, khi mọi thay đổi đều kích hoạt toàn bộ quy trình build và test, pipeline nhanh chóng trở nên dài, tốn runner và khó xác định dịch vụ nào thực sự bị ảnh hưởng.

Trong GitLab CI/CD, có hai cách thường dùng để chia nhỏ công việc trong monorepo. Child pipeline tách quy trình của từng nhóm thành pipeline con, phù hợp khi dịch vụ có cấu hình và vòng đời riêng. `parallel:matrix` tạo nhiều bản chạy của cùng một job theo các tổ hợp biến, phù hợp khi các tác vụ có cùng cấu trúc nhưng cần chạy trên nhiều dịch vụ, bộ kiểm thử hoặc môi trường. Một dự án cũng có thể kết hợp hai cách này: pipeline cha chọn các thành phần bị ảnh hưởng, child pipeline điều phối từng thành phần, còn ma trận tạo các lượt kiểm thử lặp lại bên trong từng thành phần.

## 1. Mục tiêu thiết kế pipeline cho monorepo

Giả sử repository có cấu trúc sau:

```text
.
├── .gitlab-ci.yml
├── services/
│   ├── catalog/
│   │   ├── src/
│   │   ├── tests/
│   │   └── .gitlab-ci.yml
│   ├── billing/
│   │   ├── src/
│   │   ├── tests/
│   │   └── .gitlab-ci.yml
│   └── notification/
│       ├── src/
│       ├── tests/
│       └── .gitlab-ci.yml
├── libs/
│   ├── shared/
│   └── observability/
└── ci/
    ├── scripts/
    └── generate-child-config.py
```

Pipeline cha nằm ở `.gitlab-ci.yml`. Mỗi dịch vụ có thể sở hữu pipeline con riêng; thư viện dùng chung được khai báo như một phần phụ thuộc ảnh hưởng đến những dịch vụ sử dụng nó. Thư mục `ci/` chứa script và cấu hình điều phối.

Một thiết kế tốt cần trả lời được năm câu hỏi:

1. Thay đổi ở đường dẫn nào sẽ ảnh hưởng đến dịch vụ nào?
2. Những dịch vụ nào có thể build và test độc lập?
3. Công việc nào lặp lại cùng một cấu trúc trên nhiều giá trị biến?
4. Pipeline cha cần chờ pipeline con hoàn tất để quyết định trạng thái hay chỉ cần khởi chạy?
5. Artifact, cache, biến và quyền triển khai được quản lý ở cấp nào?

Không nên chia pipeline chỉ theo số lượng thư mục. Ranh giới phù hợp thường là ranh giới sở hữu và triển khai: một dịch vụ có thể build, test, đóng gói và phát hành với đầu vào được xác định rõ. Nếu hai thư mục luôn phải build cùng nhau và không có vòng đời độc lập, tách chúng thành hai pipeline con có thể làm cấu hình phức tạp hơn mà không đem lại lợi ích.

## 2. Chọn giữa child pipeline và parallel:matrix

| Tiêu chí | Child pipeline | `parallel:matrix` |
|---|---|---|
| Mục đích | Chia quy trình thành pipeline con có cấu hình riêng | Chạy cùng một job với nhiều tổ hợp biến |
| Cấu trúc | Có thể có stages, jobs, rules và dependency riêng | Các lượt chạy dùng chung định nghĩa job |
| Điều phối | Pipeline cha tạo một hoặc nhiều pipeline con | GitLab tạo nhiều job song song trong cùng pipeline |
| Lọc theo thư mục | Có thể đặt `rules:changes` trên từng trigger job; cấu hình động có thể chọn dịch vụ bị ảnh hưởng | Rule ở job ma trận thường quyết định việc tạo cả nhóm ma trận; không nên giả định mỗi tổ hợp tự nhận một bộ `changes` riêng |
| Phù hợp khi | Mỗi dịch vụ có quy trình khác nhau hoặc cần ranh giới rõ ràng | Các lượt chạy khác nhau chủ yếu ở dịch vụ, phiên bản, hệ điều hành hoặc bộ kiểm thử |
| Chi phí điều phối | Có thêm pipeline con và quan hệ cha-con | Có thêm job nhưng không tạo pipeline riêng cho từng tổ hợp |

### 2.1. Dùng child pipeline khi nào?

Child pipeline phù hợp khi mỗi dịch vụ có quy trình tương đối độc lập. Ví dụ, `catalog` cần build image và chạy integration test với cơ sở dữ liệu, trong khi `notification` cần đóng gói worker và kiểm tra mẫu email. Pipeline cha quyết định dịch vụ nào cần chạy; pipeline con sở hữu các bước chi tiết của dịch vụ đó.

Child pipeline chạy trong cùng project, cùng commit và ref với pipeline cha. Nó được tạo bởi một job dạng trigger. Trong pipeline con, `CI_PIPELINE_SOURCE` có giá trị `parent_pipeline`. Vì thế, rule trong file pipeline con cần nhận diện nguồn này; không nên kiểm tra `merge_request_event` ở pipeline con để suy ra trực tiếp nguồn của pipeline cha.

### 2.2. Dùng parallel:matrix khi nào?

Ma trận phù hợp khi cùng một thao tác phải chạy trên nhiều giá trị. Ví dụ, kiểm thử các dịch vụ `catalog` và `billing` với hai bộ test `unit` và `integration`, hoặc kiểm thử một thư viện trên nhiều phiên bản runtime. GitLab tạo một job cho mỗi tổ hợp biến trong `parallel:matrix`.

Ma trận không tự phát hiện quan hệ giữa thư mục và dịch vụ. Nếu một job ma trận được thêm vào pipeline, tất cả tổ hợp của job đó có thể được tạo theo định nghĩa ma trận. Nếu chỉ muốn chạy những dịch vụ có thay đổi, hãy cân nhắc trigger job riêng với `rules:changes` hoặc tạo cấu hình child pipeline động chứa đúng các dịch vụ bị ảnh hưởng.

### 2.3. Dùng kết hợp hai cách

Một cách tổ chức thường hiệu quả là:

- Pipeline cha xác định nguồn sự kiện và những dịch vụ bị ảnh hưởng.
- Mỗi trigger job tạo child pipeline cho một dịch vụ hoặc một nhóm dịch vụ liên quan.
- Pipeline con dùng `parallel:matrix` cho các lượt kiểm thử có cùng cấu trúc, chẳng hạn nhiều bộ test hoặc nhiều nền tảng.

Nhờ vậy, pipeline cha điều phối phạm vi công việc, pipeline con quản lý vòng đời dịch vụ, còn ma trận xử lý phần việc lặp lại.

## 3. Xác định phạm vi thay đổi trong monorepo

Trước khi viết YAML, hãy lập bản đồ đường dẫn. Ví dụ:

| Đường dẫn thay đổi | Thành phần cần chạy |
|---|---|
| `services/catalog/**/*` | `catalog` |
| `services/billing/**/*` | `billing` |
| `services/notification/**/*` | `notification` |
| `libs/shared/**/*` | Cả ba dịch vụ nếu cùng sử dụng thư viện này |
| `libs/observability/**/*` | Các dịch vụ có tích hợp thư viện observability |
| `.gitlab-ci.yml`, `ci/**/*` | Các kiểm tra cấu hình chung; có thể cần chạy lại toàn bộ thành phần |

Đây là bản đồ phụ thuộc cần được duy trì cùng mã nguồn. Nếu `catalog` và `billing` cùng sử dụng `libs/shared`, thay đổi trong thư viện phải kích hoạt cả hai quy trình. Nếu `notification` không sử dụng thư viện đó, không cần chạy notification chỉ vì đường dẫn chung thay đổi.

### 3.1. Quy tắc của rules:changes

`rules:changes` thêm job khi ít nhất một đường dẫn khớp có thay đổi. GitLab xác định tập thay đổi theo loại pipeline:

- Trong merge request pipeline, GitLab so sánh thay đổi với target branch của merge request.
- Trong branch pipeline do push, GitLab so sánh với commit trước đó trên branch.
- Với pipeline không gắn với Git push như schedule hoặc pipeline chạy thủ công, `rules:changes` không có `compare_to` có thể đánh giá là đúng. Pipeline trên branch mới cũng có thể không có commit trước để so sánh.

Vì vậy, hãy luôn xác định pipeline nào cần được hỗ trợ trước khi viết rule. Nếu job chỉ chạy khi có thay đổi so với một ref chuẩn, dùng `compare_to` và `paths` cho những nguồn không có diff mặc định. Với pipeline đầu tiên trên branch hoặc pipeline theo lịch, hãy chọn rõ chính sách: chạy toàn bộ, so sánh với branch mặc định, hoặc bỏ qua.

Các mẫu glob thường dùng:

```yaml
rules:
  - changes:
      - "services/catalog/**/*"
      - "libs/shared/**/*"
```

Đặt các mẫu bắt đầu bằng `*` trong dấu nháy để YAML không hiểu nhầm chúng là alias. Dùng `/**/*` khi cần bao gồm file ở các thư mục con.

### 3.2. Tổ chức thay đổi dùng chung

Không nên sao chép danh sách đường dẫn dùng chung vào nhiều nơi mà không có quy ước. Một thay đổi trong thư viện nền tảng có thể ảnh hưởng nhiều dịch vụ; nếu thiếu một đường dẫn, pipeline sẽ xanh dù dịch vụ chưa được kiểm thử với mã mới.

Có thể lập một bảng phụ thuộc được review cùng thay đổi mã nguồn. Ví dụ:

| Thư viện | Dịch vụ phụ thuộc | Hành động khi thay đổi |
|---|---|---|
| `libs/shared` | catalog, billing, notification | Chạy kiểm tra của cả ba |
| `libs/observability` | catalog, notification | Chạy kiểm tra của catalog và notification |
| `ci/scripts` | Tất cả | Chạy kiểm tra cấu hình và các pipeline liên quan |

Khi bảng phụ thuộc trở nên phức tạp, cấu hình child pipeline động có thể dễ bảo trì hơn một danh sách `rules:changes` dài trong file gốc.

## 4. Thiết kế pipeline cha

Pipeline cha cần có chính sách `workflow:rules` để xác định những sự kiện nào được phép tạo pipeline. Sau đó, từng trigger job chọn dịch vụ tương ứng.

Ví dụ sau cho phép merge request, branch push không gắn với merge request đang mở, tag push và pipeline theo lịch. Nó bỏ branch pipeline khi branch đã có merge request để tránh chạy trùng với merge request pipeline:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never

stages:
  - prepare
  - fanout

root_pipeline_marker:
  stage: prepare
  image: alpine:3.20
  script:
    - echo "Root pipeline accepted; service fan-out is evaluated below"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'

trigger_catalog:
  stage: fanout
  trigger:
    include:
      - local: services/catalog/.gitlab-ci.yml
    strategy: mirror
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - "services/catalog/**/*"
        - "libs/shared/**/*"
        - "libs/observability/**/*"
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - "services/catalog/**/*"
        - "libs/shared/**/*"
        - "libs/observability/**/*"
    - when: never

trigger_billing:
  stage: fanout
  trigger:
    include:
      - local: services/billing/.gitlab-ci.yml
    strategy: mirror
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - "services/billing/**/*"
        - "libs/shared/**/*"
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - "services/billing/**/*"
        - "libs/shared/**/*"
    - when: never

trigger_notification:
  stage: fanout
  trigger:
    include:
      - local: services/notification/.gitlab-ci.yml
    strategy: mirror
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - "services/notification/**/*"
        - "libs/shared/**/*"
        - "libs/observability/**/*"
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - "services/notification/**/*"
        - "libs/shared/**/*"
        - "libs/observability/**/*"
    - when: never
```

Ví dụ tập trung vào merge request và branch push. Workflow cho phép tag và schedule, nhưng các trigger job chưa có rule chạy cho hai nguồn đó. Nếu quy trình phát hành cần build dịch vụ theo tag, hãy thêm rule tag dựa trên quy ước đặt tên tag của dự án. Nếu schedule cần kiểm tra toàn bộ monorepo, hãy thêm rule schedule có chủ đích và quyết định cách so sánh thay đổi.

`root_pipeline_marker` giữ lại một job trong pipeline tag và schedule ở ví dụ này, dù không có child pipeline dịch vụ nào được chọn. Trong dự án thật, có thể thay job đánh dấu bằng kiểm tra cấu hình hoặc báo cáo phạm vi thay đổi.

`strategy: mirror` làm cho trạng thái của pipeline cha phản ánh trạng thái pipeline con và khiến trigger job chờ pipeline con hoàn tất. Tùy chọn này có từ GitLab 18.2. Với phiên bản GitLab cũ hơn, kiểm tra khả năng dùng `strategy: depend` hoặc chọn cách điều phối phù hợp với phiên bản đang vận hành. Nếu không đặt strategy, trigger job có thể kết thúc ngay sau khi tạo pipeline con; khi đó trạng thái lỗi về sau của pipeline con không nhất thiết làm pipeline cha thất bại theo cách mong muốn.

### 4.1. Tại sao trigger job dùng rules riêng?

Mỗi trigger job đại diện cho một đơn vị công việc. Khi thay đổi chỉ nằm trong `services/catalog/`, GitLab chỉ cần tạo child pipeline catalog. Khi thay đổi ở `libs/shared/`, cả catalog và billing đều được kích hoạt theo bản đồ phụ thuộc.

Điều kiện `CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH` giúp rule branch chỉ áp dụng cho branch push. Nếu chỉ kiểm tra `CI_COMMIT_BRANCH`, schedule chạy trên branch cũng có thể khớp. Tương tự, tag pipeline cần được xử lý bằng `CI_COMMIT_TAG`, vì tag không có `CI_COMMIT_BRANCH`.

### 4.2. Child pipeline riêng cho dịch vụ

File `services/catalog/.gitlab-ci.yml` có thể định nghĩa quy trình đầy đủ của catalog:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
    - when: never

stages:
  - build
  - test
  - package

catalog_build:
  stage: build
  image: node:22
  script:
    - npm ci
    - npm run build --workspace=catalog
  artifacts:
    paths:
      - services/catalog/dist/
    expire_in: 1 day

catalog_unit_tests:
  stage: test
  image: node:22
  script:
    - npm ci
    - npm run test:unit --workspace=catalog

catalog_package:
  stage: package
  image: docker:27
  services:
    - docker:27-dind
  script:
    - docker build -t "$CI_REGISTRY_IMAGE/catalog:$CI_COMMIT_SHA" services/catalog
```

`workflow` trong ví dụ giới hạn file này ở vai trò child pipeline. Khi child pipeline được tạo bởi trigger job, `CI_PIPELINE_SOURCE` là `parent_pipeline`. Biến `CI_PIPELINE_SOURCE` trong child không giữ giá trị `merge_request_event` của parent. Nếu cần điều kiện riêng cho merge request, có thể dùng các biến merge request được truyền trong ngữ cảnh child pipeline, chẳng hạn `CI_MERGE_REQUEST_ID`:

```yaml
catalog_mr_checks:
  stage: test
  image: node:22
  script:
    - npm run test:mr --workspace=catalog
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline" && $CI_MERGE_REQUEST_ID'
    - when: never
```

Không đặt `rules: if: '$CI_PIPELINE_SOURCE == "merge_request_event"'` trong child pipeline để nhận diện MR của parent; điều kiện đó sẽ không khớp vì nguồn child là `parent_pipeline`.

Các ví dụ trên minh họa ranh giới pipeline. Trong dự án thật, cần bảo đảm lệnh build, Docker daemon, runner tag và dependency phù hợp với hạ tầng. Không đưa token hoặc mật khẩu trực tiếp vào YAML; dùng CI/CD variables được bảo vệ và quyền truy cập registry phù hợp.

## 5. Tổ chức công việc lặp lại bằng parallel:matrix

Giả sử catalog và billing có cùng cấu trúc kiểm thử. Ta có thể tạo ma trận theo dịch vụ và bộ test:

```yaml
service_tests:
  stage: test
  image: node:22
  parallel:
    matrix:
      - SERVICE: [catalog, billing]
        TEST_SUITE: [unit, integration]
  script:
    - npm ci
    - npm run "test:${TEST_SUITE}" --workspace="${SERVICE}"
  artifacts:
    when: always
    paths:
      - "services/${SERVICE}/test-results/"
    expire_in: 1 week
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
```

Ma trận trên tạo bốn job:

| SERVICE | TEST_SUITE | Job thực hiện |
|---|---|---|
| catalog | unit | Unit test cho catalog |
| catalog | integration | Integration test cho catalog |
| billing | unit | Unit test cho billing |
| billing | integration | Integration test cho billing |

Mỗi job nhận các giá trị `SERVICE` và `TEST_SUITE` tương ứng. Tên artifact có đường dẫn chứa biến dịch vụ để kết quả của các job không ghi đè cùng một thư mục khi tải xuống hoặc tổng hợp.

### 5.1. Mở rộng ma trận

Ma trận có thể chứa nhiều chiều, chẳng hạn dịch vụ, runtime và bộ test:

```yaml
parallel:
  matrix:
    - SERVICE: [catalog, billing]
      NODE_VERSION: ["20", "22"]
      TEST_SUITE: [unit, integration]
```

Tổ hợp trên tạo (2 \times 2 \times 2 = 8) lượt chạy. Số chiều tăng nhanh làm số job tăng theo tích số phần tử của từng chiều. Trước khi mở rộng ma trận, hãy xác định tổ hợp nào thật sự cần thiết; ví dụ không nhất thiết chạy integration test trên mọi runtime nếu dự án chỉ hỗ trợ một runtime cho môi trường tích hợp.

Các tên biến trong ma trận trở thành biến môi trường của từng job. Hãy dùng giá trị có quy ước rõ ràng, tránh khoảng trắng hoặc ký tự khiến tên job sinh ra khó đọc. Các tổ hợp cần có tên phân biệt để GitLab tạo job riêng.

### 5.2. Giới hạn của ma trận khi lọc theo file thay đổi

Một `rules:changes` gắn vào job ma trận quyết định việc tạo job theo định nghĩa job đó. Không nên mặc định rằng mỗi giá trị `SERVICE` trong ma trận sẽ tự động được so khớp với một thư mục riêng và chỉ tạo đúng các phần tử thay đổi.

Ví dụ, nếu job ma trận gồm `catalog` và `billing`, rule theo `services/catalog/**/*` có thể làm cả nhóm ma trận được thêm vào khi catalog thay đổi. Nếu cần tạo riêng job catalog mà bỏ billing, hãy dùng trigger job riêng cho mỗi dịch vụ hoặc sinh child pipeline động với các job được chọn từ danh sách đường dẫn thay đổi.

### 5.3. Kết hợp matrix với child pipeline

Trong child pipeline catalog, ma trận có thể kiểm thử catalog trên nhiều bộ test:

```yaml
catalog_tests:
  stage: test
  image: node:22
  parallel:
    matrix:
      - TEST_SUITE: [unit, integration, contract]
  script:
    - npm ci
    - npm run "test:${TEST_SUITE}" --workspace=catalog
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
```

Pipeline cha chỉ tạo child pipeline catalog khi đường dẫn catalog hoặc thư viện phụ thuộc thay đổi. Khi đã được tạo, child pipeline chạy ba bộ test song song. Đây là cách kết hợp hai cơ chế: lọc dịch vụ ở cấp cha, lặp lại công việc ở cấp con.

## 6. Tạo child pipeline động khi số dịch vụ lớn

Với vài dịch vụ, các trigger job tĩnh dễ đọc và dễ review. Khi repository có hàng chục hoặc hàng trăm thành phần, duy trì danh sách rule thủ công có thể tốn công và dễ bỏ sót phụ thuộc. Child pipeline động cho phép một job phân tích danh sách file thay đổi, xác định dịch vụ bị ảnh hưởng và sinh cấu hình YAML cho pipeline con.

Quy trình gồm ba bước:

1. Job `generate_child_config` lấy diff giữa commit hiện tại và commit cơ sở phù hợp.
2. Script ánh xạ file thay đổi sang các dịch vụ, sau đó sinh `generated-child.yml`.
3. Job trigger tải artifact đó và dùng nó làm cấu hình child pipeline.

Pipeline cha có thể khai báo:

```yaml
stages:
  - prepare
  - fanout

variables:
  GIT_DEPTH: "0"

generate_child_config:
  stage: prepare
  image: python:3.12
  script:
    - python ci/generate-child-config.py
    - test -s generated-child.yml
  artifacts:
    paths:
      - generated-child.yml
    expire_in: 1 hour
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never

run_selected_children:
  stage: fanout
  needs:
    - job: generate_child_config
      artifacts: true
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: mirror
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
```

`GIT_DEPTH: "0"` yêu cầu checkout đầy đủ lịch sử để script có thể đọc commit cơ sở. Trong repository lớn, có thể tối ưu bằng cách fetch đúng ref và commit cần so sánh, nhưng phải xác nhận chúng tồn tại trước khi gọi `git diff`.

### 6.1. Chọn commit cơ sở

Không dùng cùng một biến làm commit cơ sở cho mọi loại pipeline:

- Với merge request pipeline, có thể dùng `CI_MERGE_REQUEST_DIFF_BASE_SHA` làm điểm bắt đầu so sánh.
- Với branch pipeline do push, `CI_COMMIT_BEFORE_SHA` thường đại diện commit trước đó trên branch.
- Với pipeline đầu tiên trên branch, một số nguồn pipeline hoặc lần chạy không gắn với push có thể có `CI_COMMIT_BEFORE_SHA` bằng chuỗi SHA toàn số 0.

Nếu commit cơ sở rỗng, bằng SHA số 0 hoặc không có trong lịch sử đã fetch, script cần có fallback rõ ràng. Một lựa chọn an toàn là coi tất cả dịch vụ là bị ảnh hưởng và chạy đầy đủ. Chỉ bỏ qua pipeline khi nhóm chắc chắn không có công việc cần thực hiện.

Ví dụ logic chọn base trong script:

```python
import os

source = os.environ.get("CI_PIPELINE_SOURCE", "")
if source == "merge_request_event":
    base_sha = os.environ.get("CI_MERGE_REQUEST_DIFF_BASE_SHA", "")
else:
    base_sha = os.environ.get("CI_COMMIT_BEFORE_SHA", "")

zero_sha = "0" * 40
if not base_sha or base_sha == zero_sha:
    # Không có điểm so sánh đáng tin cậy: chạy tất cả dịch vụ.
    selected_services = {"catalog", "billing", "notification"}
else:
    # Tiếp tục bằng git diff và bản đồ phụ thuộc của repository.
    selected_services = find_affected_services(base_sha, os.environ["CI_COMMIT_SHA"])
```

`find_affected_services` là hàm của dự án, đọc danh sách đường dẫn thay đổi và áp dụng bản đồ phụ thuộc. Trước khi so sánh, cần xác nhận base và commit hiện tại đều có trong repository. Nếu `git diff` thất bại hoặc không thể xác định phạm vi, script nên báo lỗi để pipeline không âm thầm bỏ qua kiểm thử.

### 6.2. Sinh cấu hình child pipeline

Script có thể sinh một job build cho từng dịch vụ đã chọn. Dưới đây là ví dụ rút gọn về cấu trúc YAML đầu ra:

```yaml
stages:
  - build
  - test

build_catalog:
  stage: build
  script:
    - ./ci/build-service.sh catalog

test_catalog:
  stage: test
  needs: [build_catalog]
  script:
    - ./ci/test-service.sh catalog

build_billing:
  stage: build
  script:
    - ./ci/build-service.sh billing

test_billing:
  stage: test
  needs: [build_billing]
  script:
    - ./ci/test-service.sh billing
```

Nếu chỉ catalog bị ảnh hưởng, generator chỉ cần sinh `build_catalog` và `test_catalog`. Nếu không có dịch vụ nào bị ảnh hưởng, generator vẫn nên sinh một cấu hình hợp lệ với job thông báo, ví dụ `no_relevant_changes`, để child pipeline kết thúc thành công và có dấu vết trong giao diện.

```yaml
stages: [report]

no_relevant_changes:
  stage: report
  script:
    - echo "No service requires a pipeline for this change"
```

GitLab tải artifact cấu hình từ job generator để tạo child pipeline. Đường dẫn artifact trong `include:artifact` phải khớp chính xác với đường dẫn đã khai báo trong `artifacts:paths`. GitLab phân tích đường dẫn artifact ở phía máy chủ; dùng dấu gạch chéo `/` trong tên artifact, kể cả khi runner sử dụng Windows.

Không đặt biến CI/CD vào phần `include` của cấu hình child pipeline được sinh động để mong GitLab thay thế chúng tại thời điểm phân tích. Cấu hình sinh ra cần tự chứa và có thể kiểm tra như một file YAML độc lập. Nếu cần chọn đường dẫn include, hãy sinh trực tiếp các mục include cụ thể vào YAML thay vì dựa vào biến runtime.

### 6.3. Bảo vệ generator

Generator quyết định công việc nào sẽ được bỏ qua, vì vậy cần được xem như một phần quan trọng của hệ thống CI:

- Dùng danh sách dịch vụ cho phép trong mã nguồn; không biến tên file tùy ý thành tên job hoặc lệnh shell.
- Chuẩn hóa đường dẫn và kiểm tra prefix theo ranh giới thư mục để tránh nhầm `services/api` với `services/api-v2`.
- Ánh xạ thư viện dùng chung sang đầy đủ dịch vụ phụ thuộc.
- Khi diff không xác định được, chọn chạy rộng hơn hoặc dừng pipeline với thông báo rõ ràng.
- Sinh YAML có cấu trúc và kiểm tra file không rỗng trước khi lưu artifact.
- Không đưa token, nội dung secret hoặc dữ liệu nhạy cảm vào YAML được sinh.

## 7. Truyền artifact, biến và trạng thái giữa pipeline cha-con

Pipeline con là pipeline riêng. Nó có thể dùng artifact và cache theo cơ chế CI/CD thông thường, nhưng không nên giả định mọi dữ liệu trong bộ nhớ của job cha tự động xuất hiện trong job con.

### 7.1. Truyền dữ liệu bằng artifact

Nếu parent job tạo file manifest hoặc danh sách dịch vụ, hãy lưu file thành artifact và dùng job trigger với `needs` hoặc cơ chế tải artifact phù hợp. Với dynamic child pipeline, artifact chứa chính file cấu hình được dùng trong `trigger:include`.

Nếu child pipeline cần file build từ parent pipeline, hãy thiết kế đường truyền artifact rõ ràng. Các job trong child pipeline có thể tải artifact từ parent bằng `needs:pipeline:job` trong các trường hợp được hỗ trợ; cần truyền đúng ID pipeline cha và tên job tạo artifact. Không dùng `needs:project` như thể nó là cơ chế tải artifact từ parent-child: `needs:project` dành cho artifact từ job của project khác và có các điều kiện riêng.

Khi có thể, để child pipeline tự build đầu vào của nó. Cách này giúp mỗi pipeline con có thể chạy lại độc lập và giảm sự phụ thuộc vào trạng thái của job cha.

### 7.2. Truyền biến

Biến định nghĩa ở project/group và các predefined variables có thể được dùng theo phạm vi hỗ trợ trong child pipeline. Để truyền biến tùy chỉnh từ trigger job, có thể khai báo `variables` trong trigger job:

```yaml
trigger_catalog:
  stage: fanout
  variables:
    SERVICE_NAME: "catalog"
    BUILD_PROFILE: "release"
  trigger:
    include:
      - local: services/catalog/.gitlab-ci.yml
    strategy: mirror
```

Trong pipeline con, đọc các biến đó như biến CI/CD thông thường. Không truyền secret bằng cách ghi giá trị vào file YAML sinh động hoặc in biến ra log. Dùng masked/protected variables và kiểm soát protected refs, environment permissions cùng quyền runner theo chính sách dự án.

### 7.3. Trạng thái pipeline cha-con

Khi pipeline cha cần phản ánh kết quả của pipeline con, dùng strategy phù hợp. `mirror` giúp trạng thái child pipeline được phản ánh lên trigger job và parent pipeline. Điều này hữu ích khi merge request chỉ được phép merge nếu tất cả dịch vụ bị ảnh hưởng đều vượt qua kiểm thử.

Nếu parent chỉ có nhiệm vụ khởi chạy tác vụ nền và không cần chờ kết quả, hãy quyết định rõ cách theo dõi trạng thái sau đó. Không nên vô tình để parent xanh ngay sau khi tạo child pipeline trong khi quy trình phát hành yêu cầu tất cả child phải thành công.

## 8. Quản lý dependency và thứ tự thực thi

Trong monorepo, có hai loại dependency cần tách bạch:

- Dependency giữa các job trong cùng pipeline, ví dụ build phải hoàn tất trước test. Dùng `stages`, `needs` và artifact.
- Dependency giữa các dịch vụ, ví dụ billing cần phiên bản thư viện shared mới. Thể hiện quan hệ này trong bản đồ phụ thuộc và quyết định dịch vụ nào cần chạy khi thư viện thay đổi.

Nếu catalog và billing không phụ thuộc đầu ra build của nhau, hai child pipeline có thể chạy song song. Nếu một dịch vụ cần artifact do dịch vụ khác tạo, hãy xác định nơi lưu artifact, phiên bản và cách tải xuống. Tránh dựa vào thứ tự trigger job trong một stage để giả định child pipeline trước đã hoàn tất; dùng `strategy: mirror` hoặc dependency phù hợp để thể hiện điều kiện chờ.

### 8.1. needs trong job ma trận

Trong một pipeline có nhiều job ma trận, `needs` có thể tạo quan hệ giữa các job. Nếu một job cần tất cả kết quả của job ma trận upstream, cần hiểu rằng một dependency tới job ma trận có thể kéo theo các phần tử song song tương ứng. Nếu chỉ cần một phần tử, hãy sử dụng cú pháp lựa chọn ma trận được phiên bản GitLab hỗ trợ và kiểm tra thứ tự biến ma trận khớp với khai báo.

Không tạo `needs` tới một job có thể bị loại bởi `rules` mà không xử lý trường hợp job vắng mặt. Nếu dependency là tùy chọn theo thiết kế, `needs:optional` có thể phù hợp; nếu đầu vào là bắt buộc, hãy đồng bộ rules để job upstream và downstream cùng xuất hiện.

## 9. Cache, artifact và hiệu quả runner

Monorepo thường dùng chung package manager và thư viện. Cache giúp tránh tải lại dependency, còn artifact lưu kết quả cần chuyển giữa các job. Hai cơ chế có mục đích khác nhau:

| Cơ chế | Dùng cho | Ví dụ |
|---|---|---|
| Cache | Dữ liệu có thể tái tạo để tăng tốc job sau | Package manager cache, compiler cache |
| Artifact | Đầu ra cần giữ lại hoặc truyền cho job khác | Thư mục `dist/`, test report, file cấu hình child pipeline |

Ví dụ cache npm theo lockfile:

```yaml
default:
  image: node:22
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push

install_dependencies:
  stage: build
  script:
    - npm ci --cache .npm --prefer-offline
```

Nếu mỗi dịch vụ có lockfile riêng, cache key nên phản ánh lockfile của dịch vụ hoặc tập dependency liên quan. Cache dùng chung không đúng key có thể làm job ghi đè hoặc tái sử dụng dữ liệu không tương thích. Với nhiều job chạy song song, cân nhắc một job tạo cache trước rồi các job còn lại dùng `policy: pull` để tránh nhiều job đồng thời ghi vào cùng cache.

Đặt `expire_in` phù hợp cho artifact. Test report và log có thể cần giữ ngắn hơn gói phát hành; image hoặc package được phát hành cần được lưu ở registry với chính sách retention riêng. Không dùng artifact tạm thời làm kho lưu trữ phiên bản lâu dài.

## 10. Secrets và quyền triển khai trong monorepo

Pipeline con không tự động làm cho secret an toàn hơn. Quyền truy cập vẫn phụ thuộc project, ref, protected variables, runner và environment. Khi một monorepo chứa dịch vụ có mức độ nhạy cảm khác nhau, hãy phân quyền theo môi trường và job:

- Chỉ cung cấp biến triển khai production cho protected branch hoặc protected tag.
- Dùng protected environments và approval nếu quy trình yêu cầu người có thẩm quyền xác nhận phát hành.
- Không đưa secret vào artifact cấu hình child pipeline, file log hoặc biến thường không được bảo vệ.
- Tách job build/test không cần credential khỏi job deploy có quyền ghi vào registry hoặc môi trường thật.
- Dùng `environment` để khai báo môi trường triển khai và theo dõi deployment.

Ví dụ job deploy thủ công trên tag được bảo vệ:

```yaml
deploy_catalog_production:
  stage: deploy
  script:
    - ./ci/deploy-service.sh catalog production
  environment:
    name: production/catalog
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
```

Quyền truy cập production cần được cấu hình ở project/environment settings. YAML chỉ mô tả điều kiện và môi trường của job; nó không thay thế thiết lập quyền trên GitLab.

## 11. Bài thực hành tổng hợp

Một nhóm phát triển monorepo có ba dịch vụ `catalog`, `billing` và `notification`. `catalog` và `billing` sử dụng `libs/shared`; `catalog` và `notification` sử dụng `libs/observability`. Mỗi dịch vụ có pipeline riêng với build, unit test và package. Catalog còn có ba bộ test: unit, integration và contract.

Nhóm cần đáp ứng các yêu cầu:

1. Merge request pipeline chạy khi merge request được tạo hoặc cập nhật.
2. Branch pipeline chạy khi push vào branch chưa có merge request đang mở.
3. Khi branch có merge request, push mới chỉ tạo merge request pipeline.
4. Thay đổi trong thư mục dịch vụ chỉ kích hoạt dịch vụ đó.
5. Thay đổi trong thư viện dùng chung kích hoạt mọi dịch vụ phụ thuộc thư viện đó.
6. Pipeline con của mỗi dịch vụ sở hữu các bước build, test và package.
7. Catalog chạy ba bộ test song song bằng `parallel:matrix`.
8. Parent pipeline chỉ thành công khi các child pipeline được kích hoạt hoàn tất thành công.
9. Deploy production chỉ được chạy thủ công trên protected tag.

### Nhiệm vụ

**Phần A — Bản đồ phụ thuộc:** Viết bảng ánh xạ từng thư mục với các dịch vụ cần chạy. Xác định hành vi khi thay đổi `.gitlab-ci.yml` hoặc `ci/scripts/`.

**Phần B — Pipeline cha:** Viết `workflow:rules` và ba trigger job. Mỗi trigger job dùng `include:local`, `strategy: mirror` và `rules:changes` theo bản đồ phụ thuộc. Kiểm tra rule chặn branch pipeline có giới hạn `CI_PIPELINE_SOURCE == "push"`.

**Phần C — Pipeline con:** Viết file `.gitlab-ci.yml` cho catalog, billing và notification. Mỗi file có workflow nhận `parent_pipeline`, các stage build/test/package và artifact cần thiết.

**Phần D — Ma trận:** Trong child pipeline catalog, tạo ma trận `TEST_SUITE` gồm unit, integration và contract. Đảm bảo mỗi lượt chạy tạo báo cáo riêng.

**Phần E — Kiểm soát:** Thêm job deploy production thủ công trên protected tag. Xác định biến nào cần protected, environment nào cần bảo vệ và ai được quyền triển khai.

**Phần F — Kiểm thử thiết kế:** Lập bảng tình huống để chứng minh chỉ đúng dịch vụ được kích hoạt và parent pipeline phản ánh kết quả của các child pipeline.

### Ma trận tình huống kiểm thử

| Sự kiện | File thay đổi | Child pipeline kỳ vọng |
|---|---|---|
| Merge request | `services/catalog/src/item.ts` | catalog |
| Merge request | `libs/shared/src/date.ts` | catalog, billing |
| Merge request | `libs/observability/logger.ts` | catalog, notification |
| Branch push không có MR | `services/billing/tests/payment.test.ts` | billing |
| Branch push có MR đang mở | `services/notification/src/mail.ts` | Chỉ merge request pipeline; child notification trong pipeline đó |
| Merge request | `README.md` | Không có child dịch vụ nếu README không ảnh hưởng quy trình build |
| Merge request | `.gitlab-ci.yml` | Chạy kiểm tra cấu hình chung và các dịch vụ theo chính sách CI chung |

Nếu nhóm quyết định mọi thay đổi cấu hình chung phải kích hoạt cả ba dịch vụ, hãy ghi rõ quy tắc đó trong bản đồ phụ thuộc và thêm đường dẫn tương ứng vào trigger jobs hoặc generator. Không để hành vi này phụ thuộc vào một giả định ngầm.

## 12. Quy trình kiểm chứng trước khi áp dụng

Thực hiện kiểm tra theo thứ tự để tìm lỗi ở đúng tầng:

1. **Kiểm tra YAML:** Dùng CI Lint hoặc Pipeline Editor để xác thực `.gitlab-ci.yml`, các file child pipeline và cấu hình được include.
2. **Kiểm tra workflow:** Thử merge request, branch push, tag, schedule và các nguồn mà dự án cần hỗ trợ. Xác nhận parent pipeline có được tạo.
3. **Kiểm tra rules:changes:** Thử một file trong từng dịch vụ, một file thư viện dùng chung và một file không liên quan. Xác nhận đúng tập trigger job được thêm.
4. **Kiểm tra child pipeline:** Xác nhận trigger job tạo đúng pipeline con, child nhận `CI_PIPELINE_SOURCE=parent_pipeline` và trạng thái được phản ánh về parent theo strategy đã chọn.
5. **Kiểm tra ma trận:** Đếm số tổ hợp mong muốn, kiểm tra biến của từng job, tên artifact và khả năng chạy song song của runner.
6. **Kiểm tra dependency:** Xác nhận `needs` chỉ tham chiếu job có thể xuất hiện trong cùng pipeline; xử lý dependency tùy chọn bằng `needs:optional` khi phù hợp.
7. **Kiểm tra dữ liệu:** Đảm bảo artifact được truyền đúng, cache key không xung đột và artifact có thời hạn lưu phù hợp.
8. **Kiểm tra bảo mật:** Xác nhận job không in secret, chỉ job deploy nhận credential cần thiết và protected environment có đúng quyền.
9. **Kiểm tra fallback:** Thử branch mới, diff không có base SHA, generator lỗi và trường hợp không có dịch vụ bị ảnh hưởng. Không để generator thất bại âm thầm rồi bỏ qua test.

CI Lint mô phỏng theo một ngữ cảnh pipeline nhất định; một lần validate thành công không chứng minh mọi loại sự kiện đều tạo đúng tập job. Hãy kiểm tra thực tế với từng loại pipeline được hỗ trợ, đặc biệt merge request, tag, schedule và child pipeline.

## 13. Các lỗi thường gặp và cách xử lý

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Mọi dịch vụ đều chạy sau một thay đổi nhỏ | Trigger job không có `changes` hoặc rule quá rộng | Tách rule theo dịch vụ và bản đồ phụ thuộc |
| Không dịch vụ nào chạy khi sửa thư viện chung | Thiếu đường dẫn thư viện trong trigger job hoặc generator | Cập nhật bản đồ phụ thuộc và kiểm thử thay đổi dùng chung |
| Child pipeline không chạy rule MR | Child có `CI_PIPELINE_SOURCE=parent_pipeline` | Dùng nguồn parent và biến MR được truyền trong ngữ cảnh child |
| Parent pipeline xanh trước khi child hoàn tất | Trigger job không chờ child theo strategy mong muốn | Dùng `strategy: mirror` trên phiên bản hỗ trợ hoặc cấu hình chờ phù hợp |
| Child pipeline lỗi vì file include không tồn tại | Sai đường dẫn hoặc file không có ở commit đang chạy | Kiểm tra đường dẫn tương đối project và ref của parent |
| Dynamic child pipeline báo không có job | Generator sinh YAML rỗng hoặc không có job phù hợp | Sinh job no-op khi không có dịch vụ bị ảnh hưởng |
| Generator không tìm thấy base commit | Shallow clone hoặc biến base là SHA số 0 | Fetch đủ lịch sử, chọn base theo nguồn và có fallback chạy toàn bộ |
| Matrix tạo quá nhiều job | Số tổ hợp tăng theo tích các chiều | Giảm chiều, loại tổ hợp không cần thiết hoặc tách theo dịch vụ |
| Artifact bị ghi đè | Nhiều job ma trận dùng chung đường dẫn đầu ra | Thêm biến dịch vụ/bộ test vào đường dẫn artifact |
| Job downstream cần job upstream đã bị loại | Rules không đồng bộ giữa hai job | Đồng bộ rules hoặc dùng `needs:optional` nếu dependency thực sự tùy chọn |
| Pipeline con không nhận secret | Biến protected không khả dụng trên ref hiện tại hoặc quyền chưa đúng | Kiểm tra protected branch/tag, environment và chính sách biến |

## 14. Checklist thiết kế monorepo

- [ ] Đã lập bản đồ đường dẫn và dependency giữa dịch vụ với thư viện dùng chung.
- [ ] Đã chọn child pipeline cho quy trình độc lập và matrix cho tác vụ lặp lại.
- [ ] Đã xác định chính sách workflow cho merge request, branch, tag và schedule.
- [ ] Đã đặt `rules:changes` theo đúng loại pipeline và có chính sách cho trường hợp không có diff base.
- [ ] Đã kiểm tra rằng thay đổi thư viện chung kích hoạt đủ dịch vụ phụ thuộc.
- [ ] Đã xác nhận child pipeline dùng `CI_PIPELINE_SOURCE=parent_pipeline`.
- [ ] Đã chọn strategy để parent phản ánh trạng thái child theo yêu cầu.
- [ ] Đã giới hạn số tổ hợp matrix và tách artifact theo từng lượt chạy.
- [ ] Đã thiết kế đường truyền artifact, cache và biến giữa các cấp pipeline.
- [ ] Đã có fallback an toàn khi generator không xác định được diff.
- [ ] Đã bảo vệ secret, runner và production environment.
- [ ] Đã kiểm tra bằng CI Lint và thử từng nguồn pipeline thực tế.

## Tài liệu tham khảo

- [GitLab Docs: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/) — parent-child pipeline, multi-project pipeline, trigger strategy và truyền dữ liệu.
- [GitLab Docs: YAML syntax reference — trigger](https://docs.gitlab.com/ci/yaml/#trigger) — cấu hình job tạo downstream pipeline.
- [GitLab Docs: Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — thứ tự rule, nguồn pipeline và `rules:changes`.
- [GitLab Docs: parallel:matrix](https://docs.gitlab.com/ci/yaml/#parallelmatrix) — tạo job theo tổ hợp biến.
- [GitLab Docs: needs](https://docs.gitlab.com/ci/yaml/needs/) — dependency và thực thi job theo DAG.
- [GitLab Docs: CI/CD artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/) — lưu trữ và truyền artifact giữa các job.
- [GitLab Docs: CI/CD caching](https://docs.gitlab.com/ci/caching/) — thiết kế cache key và chính sách cache.
- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/) — biến nguồn pipeline, commit, branch, tag và merge request.
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — cú pháp và các thuộc tính cấu hình pipeline.
