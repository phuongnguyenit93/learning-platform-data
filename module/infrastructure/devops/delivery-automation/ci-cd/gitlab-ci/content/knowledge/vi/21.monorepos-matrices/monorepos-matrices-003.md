# rules:changes cùng giới hạn phát hiện ảnh hưởng gián tiếp

## Mục tiêu

Sau bài này, bạn có thể dùng `rules:changes` để chỉ tạo job cho những thành phần monorepo có liên quan đến các tệp vừa thay đổi, đồng thời nhận biết những ảnh hưởng mà GitLab không thể suy ra từ đường dẫn. Bạn sẽ biết cách khai báo các dependency dùng chung, xử lý lock file và cấu hình gốc, chọn baseline bằng `compare_to`, và khi nào cần một bước phân tích dependency graph để tạo pipeline theo phạm vi ảnh hưởng.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Monorepo có thể chứa nhiều ứng dụng và package dùng chung. Một thay đổi trong package nền có thể ảnh hưởng đến nhiều ứng dụng dù các thư mục ứng dụng không đổi. Muốn pipeline vừa tiết kiệm vừa đáng tin cậy, cần phân biệt việc so khớp đường dẫn trực tiếp với việc phân tích quan hệ phụ thuộc.

## `rules:changes` phát hiện điều gì?

`rules:changes` kiểm tra xem có tệp nào trong diff khớp với một hoặc nhiều đường dẫn được khai báo hay không. Nó làm việc dựa trên danh sách đường dẫn thay đổi trong phạm vi so sánh của pipeline.

Ví dụ, một monorepo có cấu trúc:

```text
.
├── apps/
│   ├── api/
│   └── web/
├── packages/
│   ├── auth/
│   ├── contracts/
│   └── ui/
├── package.json
├── package-lock.json
└── .gitlab-ci.yml
```

Job kiểm thử API có thể chỉ chạy khi mã API hoặc package mà API sử dụng thay đổi:

```yaml
api_tests:
  stage: test
  image: node:22-alpine
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - "apps/api/**/*"
          - "packages/auth/**/*"
          - "packages/contracts/**/*"
          - "package.json"
          - "package-lock.json"
          - "tsconfig.base.json"
          - "ci/api/**/*"
    - when: never
  script:
    - npm ci
    - npm run test --workspace=apps/api
```

Trong danh sách `paths`, các đường dẫn được kết hợp theo logic OR: chỉ cần một đường dẫn khớp là điều kiện `changes` đúng. Trong cùng một rule, `if` và `changes` phải cùng đúng. GitLab xét rules từ trên xuống và dùng rule đầu tiên khớp.

Ví dụ này nói rằng API cần được kiểm thử khi thư mục API, một package phụ thuộc đã liệt kê hoặc cấu hình build liên quan thay đổi. GitLab không tự biết API đang import package nào; danh sách đường dẫn thể hiện kiến thức dependency mà nhóm đã đưa vào cấu hình.

## Phạm vi diff phụ thuộc loại pipeline

Cùng một khai báo `rules:changes` có thể cho kết quả khác nhau tùy nguồn pipeline:

| Loại pipeline | Phạm vi so sánh mặc định |
| --- | --- |
| Merge request pipeline | Thay đổi của source branch so với target branch của merge request. |
| Branch pipeline do push | Commit hiện tại so với commit trước đó trên branch. |
| Pipeline của branch mới | Không có commit trước đó trên branch để so sánh; `changes` mặc định được đánh giá là đúng. |
| Pipeline không gắn với push event, như schedule, web, API hoặc tag | Không có push diff mặc định tương ứng; `changes` mặc định được đánh giá là đúng. |

Vì vậy, một job có thể được thêm vào schedule dù không có tệp liên quan vừa thay đổi. Nếu muốn so sánh với một baseline cụ thể, hãy dùng `compare_to`.

Ví dụ branch feature so sánh với default branch:

```yaml
api_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - "apps/api/**/*"
          - "packages/auth/**/*"
          - "packages/contracts/**/*"
          - "package-lock.json"
    - when: never
  script:
    - npm ci
    - npm run test --workspace=apps/api
```

Với cấu hình này, job chỉ được thêm khi pipeline là push trên branch khác default branch và diff giữa branch hiện tại với `main` có ít nhất một đường dẫn khớp. Nếu dự án dùng tên default branch khác, hãy thay `refs/heads/main` bằng ref phù hợp. Có thể dùng branch, tag hoặc commit SHA làm baseline.

Trong merge request thông thường, mặc định so sánh với target branch thường đã phù hợp. Dùng `compare_to` khi muốn thay đổi baseline có chủ đích, chẳng hạn kiểm tra branch mới hoặc schedule trên branch `nightly` so với `main`.

## Giới hạn quan trọng: đường dẫn trực tiếp không phải dependency graph

`rules:changes` không đọc mã nguồn để phân tích import, không hiểu package nào gọi package nào và không truy vết dependency bắc cầu. Nó chỉ kiểm tra tên đường dẫn trong diff.

Giả sử dependency graph của monorepo là:

```mermaid
flowchart TD
    API[apps/api] --> AUTH[packages/auth]
    AUTH --> CONTRACTS[packages/contracts]
    WEB[apps/web] --> UI[packages/ui]
    UI --> CONTRACTS
```

Khi `packages/contracts` thay đổi, ảnh hưởng có thể truyền qua `packages/auth` tới API và qua `packages/ui` tới Web. Nhưng nếu job `api_tests` chỉ theo dõi `apps/api/**/*`, GitLab sẽ không biết API bị ảnh hưởng. Thư mục `apps/api` không thay đổi nên job có thể bị bỏ qua dù API không còn tương thích với contract mới.

Đây là giới hạn phát hiện ảnh hưởng gián tiếp: GitLab không tự suy luận quan hệ giữa file thay đổi và consumer. Nếu không khai báo đường dẫn của dependency dùng chung, pipeline có thể bỏ sót kiểm thử cần thiết.

## Khai báo dependency dùng chung theo consumer

Một cách đơn giản là lập bản đồ package dùng chung và thêm đường dẫn đó vào `changes` của mọi consumer liên quan.

Ví dụ:

| Thành phần thay đổi | Job cần chạy | Lý do |
| --- | --- | --- |
| `apps/api/**/*` | `api_tests` | Mã API thay đổi trực tiếp. |
| `packages/auth/**/*` | `api_tests` | API sử dụng package xác thực. |
| `packages/contracts/**/*` | `api_tests`, `web_tests` | Cả API và Web phụ thuộc contract. |
| `packages/ui/**/*` | `web_tests` | Web sử dụng package UI. |
| `package-lock.json` | Các job Node.js liên quan | Dependency resolution của workspace có thể thay đổi. |
| `.gitlab-ci.yml`, `ci/**/*`, `tsconfig.base.json` | Các job chịu ảnh hưởng của cấu hình | Cách build hoặc kiểm thử có thể thay đổi dù mã ứng dụng không đổi. |

Job Web có thể khai báo:

```yaml
web_tests:
  stage: test
  image: node:22-alpine
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - "apps/web/**/*"
          - "packages/ui/**/*"
          - "packages/contracts/**/*"
          - "package.json"
          - "package-lock.json"
          - "tsconfig.base.json"
          - "ci/web/**/*"
    - when: never
  script:
    - npm ci
    - npm run test --workspace=apps/web
```

Đường dẫn `packages/contracts/**/*` được liệt kê trong cả hai job vì cả API và Web đều phụ thuộc package đó. Khi package thay đổi, cả hai job được tạo. Khi chỉ `packages/ui/**/*` thay đổi, chỉ job Web khớp.

Cách này dễ hiểu và dùng được với monorepo nhỏ hoặc dependency map ít thay đổi. Đổi lại, nhóm phải duy trì danh sách paths. Khi quan hệ phụ thuộc phức tạp hoặc thay đổi thường xuyên, danh sách thủ công có thể bị lỗi thời.

## Đừng quên tệp gốc và cấu hình ảnh hưởng toàn repository

Một số tệp nằm ở root có thể ảnh hưởng nhiều ứng dụng dù không nằm trong thư mục của chúng:

- `package.json`, `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock` hoặc lock file dùng chung.
- `pom.xml`, `build.gradle`, `settings.gradle` hoặc catalog phiên bản dependency của workspace Java.
- `tsconfig.base.json`, cấu hình bundler, compiler hoặc lint dùng chung.
- Dockerfile nền, script build, script test và file cấu hình CI.
- File include dùng chung, template hoặc component mà các job kế thừa.
- Công cụ sinh mã, schema, API contract hoặc file định nghĩa protocol.

Nếu một tệp có thể thay đổi cách build/test của nhiều thành phần, hãy thêm nó vào danh sách `changes` của các consumer liên quan hoặc tạo một rule chung để chạy các kiểm tra cần thiết.

Ví dụ, thay đổi `package-lock.json` có thể thay đổi dependency của toàn workspace. Nếu job API và Web đều cài từ lock file gốc, cả hai cần được xem xét ngay cả khi chỉ một package trong lock file đổi phiên bản.

## Giới hạn số pattern và chi phí kiểm tra

`rules:changes` có các giới hạn nhằm kiểm soát chi phí đánh giá:

- Mỗi section `rules:changes` hỗ trợ tối đa 50 patterns.
- GitLab giới hạn số phép so khớp đường dẫn; khi số lần kiểm tra vượt 50.000, các pattern glob được xem là khớp để tránh chi phí kiểm tra không giới hạn.
- Một glob rộng như `**/*` có thể khiến nhiều job chạy hơn dự kiến.

Với monorepo lớn, số tệp thay đổi nhân với số pattern có thể nhanh chóng tăng. Khi vượt ngưỡng kiểm tra, glob có thể được coi là khớp và tạo thêm job. Đây là hành vi dự phòng về hiệu năng, không phải bằng chứng rằng mọi thành phần thực sự bị ảnh hưởng.

Để quản lý giới hạn:

- Dùng glob theo thư mục có ý nghĩa thay vì liệt kê hàng trăm file riêng lẻ.
- Tách danh sách paths theo consumer và theo nhóm trách nhiệm.
- Hạn chế pattern `**/*` ở job chỉ cần kiểm tra một phần repository.
- Nếu có quá nhiều quan hệ dependency, chuyển việc phân tích ảnh hưởng sang một công cụ dependency graph thay vì cố nhồi mọi đường dẫn vào YAML.
- Theo dõi số job được tạo và thời gian pipeline sau khi thay đổi pattern.

## Ma trận job không tự phân tích dependency

`parallel:matrix` giúp chạy nhiều biến thể của cùng một job, ví dụ nhiều phiên bản runtime hoặc database. Tuy nhiên, matrix không tự biết thành phần nào bị ảnh hưởng.

Ví dụ:

```yaml
api_tests:
  stage: test
  parallel:
    matrix:
      - NODE_VERSION: ["20", "22"]
        DATABASE: ["postgres16", "postgres17"]
  image: "node:$NODE_VERSION-alpine"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - "apps/api/**/*"
          - "packages/auth/**/*"
          - "packages/contracts/**/*"
    - when: never
  script:
    - ./ci/test-api.sh "$NODE_VERSION" "$DATABASE"
```

Trong ví dụ, nếu một path khớp, GitLab tạo các biến thể matrix của job. `rules:changes` ở đây không tự tạo riêng ma trận cho package nào bị ảnh hưởng; tất cả biến thể của job cùng chia sẻ điều kiện path.

Nếu muốn chạy matrix chỉ cho các component thực sự bị ảnh hưởng, có thể tách job theo component với paths riêng hoặc dùng một bước phân tích dependency graph để tạo danh sách job cần thiết.

## Dùng dependency graph để phát hiện ảnh hưởng bắc cầu

Với monorepo lớn, công cụ build hoặc workspace có thể biết quan hệ dependency giữa ứng dụng và package. Một bước impact analysis có thể:

1. Lấy danh sách file thay đổi trong merge request hoặc giữa commit hiện tại và baseline.
2. Xác định component sở hữu từng file thay đổi.
3. Tra cứu reverse dependency graph để tìm consumer trực tiếp.
4. Tiếp tục đi ngược đồ thị để tìm consumer bắc cầu.
5. Thêm các thành phần dùng chung và cấu hình gốc có phạm vi ảnh hưởng rộng.
6. Sinh danh sách job hoặc child pipeline cho các thành phần bị ảnh hưởng.

Ví dụ, nếu `packages/contracts` thay đổi, công cụ có thể xác định `packages/auth` và `packages/ui` phụ thuộc nó, sau đó xác định `apps/api` và `apps/web` là các consumer cần kiểm tra.

Các công cụ như Nx, Turborepo, Bazel hoặc script riêng có thể hỗ trợ phân tích affected targets tùy hệ sinh thái và cách repository khai báo dependency. Công cụ cần được cấu hình để hiểu cả dependency tĩnh, generated code, shared configuration và các quan hệ không được thể hiện trực tiếp trong source import.

### Tạo dynamic child pipeline từ kết quả impact analysis

Một mẫu nâng cao là chạy analyzer trong parent pipeline, sau đó tạo YAML child pipeline chỉ chứa job của các thành phần bị ảnh hưởng:

```yaml
stages:
  - prepare
  - test

generate_affected_config:
  stage: prepare
  image: node:22-alpine
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - npm ci
    - ./ci/generate-affected-pipeline.sh > child-pipeline.yml
    - test -s child-pipeline.yml
  artifacts:
    paths:
      - child-pipeline.yml

run_affected_pipeline:
  stage: test
  needs:
    - job: generate_affected_config
      artifacts: true
  trigger:
    include:
      - artifact: child-pipeline.yml
        job: generate_affected_config
```

Script `generate-affected-pipeline.sh` cần phân tích diff và dependency graph rồi sinh một file YAML hợp lệ. File có thể chứa `api_tests`, `web_tests` hoặc các job package tương ứng. Nếu không có component nào bị ảnh hưởng, script vẫn cần sinh cấu hình child pipeline hợp lệ theo chính sách của repository, chẳng hạn một job thông báo không có component cần kiểm tra.

Job analyzer phải chạy trong mọi merge request mà chính sách yêu cầu impact analysis. Nếu đặt `rules:changes` quá hẹp cho chính analyzer, chính bước phát hiện ảnh hưởng có thể bị bỏ qua. Một lựa chọn an toàn là chạy analyzer cho mọi MR hoặc dùng một tập paths bao phủ tất cả mã nguồn, dependency manifests và cấu hình có thể ảnh hưởng.

Child pipeline có `CI_PIPELINE_SOURCE` là `parent_pipeline`. Đây không phải push pipeline thông thường; không nên dựa vào `rules:changes` mặc định trong child pipeline để quyết định component nào cần chạy. Hãy để analyzer sinh đúng danh sách job trong YAML động, hoặc truyền rõ thông tin cần thiết và chọn baseline có chủ đích.

Dynamic child pipeline làm cấu hình phức tạp hơn và cần được kiểm thử như mã nguồn. Hãy bảo đảm generator không thể bỏ qua required tests do lỗi phân tích, và có phương án chạy toàn bộ kiểm thử khi không xác định được phạm vi ảnh hưởng.

## Tránh bỏ sót khi không xác định được ảnh hưởng

Trong hệ thống CI, false negative thường nguy hiểm hơn false positive:

- **False positive:** job chạy dù thành phần thực tế không bị ảnh hưởng; pipeline chậm hơn nhưng kiểm tra vẫn được thực hiện.
- **False negative:** job không chạy dù thành phần bị ảnh hưởng; lỗi có thể lọt qua merge request.

Khi dependency graph không đầy đủ, có generated code, plugin động hoặc cấu hình dùng chung khó truy vết, nên mở rộng phạm vi kiểm tra hoặc chạy toàn bộ test liên quan. Không nên loại job chỉ vì analyzer không tìm thấy quan hệ nếu dữ liệu đầu vào không đầy đủ.

Những trường hợp nên chuyển sang full validation:

- Dependency manifest hoặc lock file gốc thay đổi.
- Build tool, compiler, plugin hoặc script chung thay đổi.
- Schema, API contract hoặc file sinh mã thay đổi.
- Cấu hình CI hoặc shared template thay đổi.
- Analyzer không lấy được merge base hoặc không đọc được dependency graph.
- Có thay đổi ở root mà nhóm chưa phân loại được phạm vi ảnh hưởng.

## Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| API tests không chạy khi package dùng chung thay đổi | Path package chưa được liệt kê trong `changes` của API job. | Rà soát reverse dependency map và thêm path của package liên quan. |
| Tất cả job đều chạy sau một thay đổi nhỏ | Glob quá rộng, root lock/config thay đổi hoặc đã vượt ngưỡng 50.000 checks. | Kiểm tra diff, patterns và job trace; thu hẹp glob khi an toàn. |
| Schedule luôn tạo job dù không có thay đổi | Pipeline không có push diff mặc định. | Dùng `compare_to` với baseline phù hợp. |
| Branch mới luôn chạy các job `changes` | Không có commit trước đó để so sánh. | Dùng `compare_to` nếu muốn so sánh với default branch. |
| Job bị bỏ qua dù source file không đổi nhưng dependency gián tiếp đổi | GitLab chỉ match paths, không phân tích dependency graph. | Thêm shared dependency paths hoặc dùng impact analyzer. |
| Matrix chạy mọi biến thể dù chỉ một component thay đổi | Các matrix instances dùng chung điều kiện `rules:changes`. | Tách job theo component hoặc sinh dynamic child pipeline theo affected targets. |
| Child pipeline bỏ qua kiểm tra hoặc chạy sai job | Generator tính affected set sai hoặc child pipeline dựa vào changes mặc định. | Kiểm thử generator, kiểm tra YAML artifact và sinh job trực tiếp từ affected set. |
| Pipeline không tạo được do quá nhiều patterns | Một section `rules:changes` vượt giới hạn pattern. | Nhóm paths bằng glob có ý nghĩa hoặc chuyển sang impact analysis. |

Khi điều tra, lưu lại loại pipeline, baseline, danh sách paths thay đổi, pattern nào khớp và dependency graph được dùng. Nhờ đó có thể phân biệt lỗi do diff context, khai báo paths thiếu hay analyzer tính sai.

## Bài thực hành

1. Tạo monorepo thử nghiệm gồm `apps/api`, `apps/web`, `packages/auth`, `packages/contracts` và `packages/ui`.
2. Viết bảng dependency: API dùng auth và contracts; Web dùng UI và contracts.
3. Tạo `api_tests` và `web_tests` với `rules:changes`; đưa shared package paths vào đúng consumer.
4. Thay đổi riêng `packages/ui`; xác nhận chỉ Web tests được tạo.
5. Thay đổi `packages/contracts`; xác nhận cả API và Web tests được tạo.
6. Thay đổi lock file hoặc cấu hình build gốc; xác nhận các job liên quan chạy theo chính sách full validation.
7. Thử branch mới và schedule; dùng `compare_to` để chọn baseline rõ ràng.
8. Tạo matrix job và quan sát mọi biến thể cùng được tạo khi điều kiện path khớp.
9. Nếu có công cụ dependency graph, viết analyzer sinh dynamic child pipeline và so sánh affected jobs với cách khai báo paths thủ công.
10. Cố tình bỏ sót một shared dependency trong danh sách paths, quan sát false negative rồi cập nhật rule hoặc analyzer để khắc phục.

Khi hoàn thành, bạn có thể dùng `rules:changes` để lọc job theo đường dẫn và hiểu rõ giới hạn của cách lọc này. Với dependency bắc cầu, hãy duy trì bản đồ paths theo consumer hoặc dùng impact analysis dựa trên dependency graph; khi không chắc chắn, mở rộng kiểm thử để tránh bỏ sót thay đổi có ảnh hưởng.
