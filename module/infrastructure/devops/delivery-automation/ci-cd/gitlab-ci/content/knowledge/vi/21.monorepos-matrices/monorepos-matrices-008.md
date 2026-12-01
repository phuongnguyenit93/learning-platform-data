# Quản lý phụ thuộc, artifact và giới hạn số job khi mở rộng

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Khi một repository phát triển thành monorepo với nhiều service, thư viện dùng chung và nhiều tổ hợp kiểm thử, số job có thể tăng nhanh. Pipeline lúc này không chỉ cần chạy đúng mà còn phải truyền đúng sản phẩm giữa các job, tránh tải dữ liệu thừa và giữ số job trong giới hạn tài nguyên của GitLab và Runner.

Bài học này hướng dẫn cách mô hình hóa phụ thuộc giữa các service, chọn `needs` và artifact đúng mục đích, sử dụng cache hiệu quả, tạo ma trận build/test và giới hạn fan-out khi mở rộng. Người học cũng thực hành phân chia pipeline bằng child pipeline và đọc các giới hạn có thể làm pipeline không tạo được hoặc bị xếp hàng lâu.

Sau bài học, người học có thể:

- Xây dựng dependency graph cho service và thư viện dùng chung trong monorepo.
- Chỉ chạy các job liên quan tới phần mã nguồn thay đổi.
- Dùng `needs` để tạo DAG và cho job bắt đầu ngay khi dependency hoàn tất.
- Kiểm soát artifact được tải bằng `needs:artifacts` hoặc `dependencies`.
- Phân biệt artifact, cache, package registry và container registry.
- Tránh artifact collision khi job chạy song song hoặc theo matrix.
- Dùng `parallel` và `parallel:matrix` mà không tạo quá nhiều job.
- Chọn đúng shard với `needs:parallel:matrix`.
- Tách pipeline thành child pipelines khi cần cô lập service hoặc tạo cấu hình động.
- Theo dõi giới hạn `needs`, matrix permutations, pipeline hierarchy và Runner concurrency.

## 1. Vì sao monorepo cần quản lý phụ thuộc và số job?

Một monorepo có thể chứa nhiều thành phần:

```text
repo/
  services/
    api/
    web/
    billing/
  libs/
    common/
    auth/
  tools/
  deploy/
```

Nếu mỗi commit đều chạy toàn bộ build/test/deploy cho mọi service, thời gian pipeline và số job sẽ tăng theo số thành phần. Một thay đổi nhỏ ở `services/web/` không nhất thiết cần build `services/billing/`. Ngược lại, thay đổi ở `libs/common/` có thể ảnh hưởng nhiều service và cần kích hoạt các nhánh kiểm thử tương ứng.

Các vấn đề thường gặp khi mở rộng:

- Nhiều job tải cùng dependency hoặc artifact lớn dù không sử dụng.
- Job test bắt đầu muộn vì chờ toàn bộ stage trước hoàn tất.
- Matrix tạo hàng trăm job cho các tổ hợp không cần thiết.
- Các job song song ghi đè artifact có cùng tên hoặc đường dẫn.
- Cache dùng chung không phù hợp làm mất hiệu quả hoặc gây nhiễm dữ liệu.
- Runner không đủ concurrency khiến phần lớn job nằm ở trạng thái pending.
- Pipeline chạm giới hạn số `needs`, số job hoạt động hoặc kích thước hierarchy.

Mục tiêu là tạo một đồ thị phụ thuộc nhỏ, rõ và đúng: chỉ chạy phần cần thiết, chỉ truyền dữ liệu cần thiết và chỉ mở rộng song song trong giới hạn có thể phục vụ.

## 2. Mô hình hóa dependency graph của monorepo

Trước khi viết `.gitlab-ci.yml`, hãy xác định quan hệ giữa service và thư viện dùng chung. Ví dụ:

```mermaid
flowchart TD
    COMMON[libs/common] --> API[services/api]
    COMMON --> WEB[services/web]
    AUTH[libs/auth] --> API
    API --> API_BUILD[Build API]
    WEB --> WEB_BUILD[Build Web]
    API_BUILD --> API_TEST[Test API]
    WEB_BUILD --> WEB_TEST[Test Web]
    API_TEST --> API_IMAGE[Package API image]
    WEB_TEST --> WEB_IMAGE[Package Web image]
```

Đồ thị này cho biết thay đổi nào có thể ảnh hưởng đến thành phần nào. Có thể quản lý dependency graph trong công cụ build như Nx, Bazel, Turborepo hoặc một manifest do nhóm duy trì. Nếu không có công cụ chuyên dụng, có thể bắt đầu bằng bảng phụ thuộc:

| Thành phần thay đổi | Job cần chạy |
| --- | --- |
| `services/api/**` | Build, test và package API. |
| `services/web/**` | Build, test và package Web. |
| `libs/common/**` | Build/test API và Web vì cả hai dùng thư viện. |
| `libs/auth/**` | Build/test API. |
| `deploy/**` | Validate deployment configuration và kiểm tra release liên quan. |
| `tools/**` | Chạy test cho tool hoặc các thành phần phụ thuộc vào tool. |

Không nên chỉ ánh xạ thư mục trực tiếp tới job. Một thay đổi trong thư viện dùng chung phải kích hoạt các consumer phụ thuộc vào nó. Nếu dependency graph phức tạp, dùng công cụ xác định affected projects thay vì duy trì danh sách glob ngày càng dài.

## 3. Chỉ chạy job liên quan bằng rules:changes

`rules:changes` cho phép job chạy khi các đường dẫn được chỉ định thay đổi. Với monorepo nhỏ hoặc dependency graph đơn giản, đây là cách giảm job nhanh và dễ đọc.

Ví dụ:

```yaml
stages:
  - build
  - test

build_api:
  stage: build
  rules:
    - changes:
        - services/api/**/*
        - libs/common/**/*
        - libs/auth/**/*
  script:
    - ./ci/build.sh api

build_web:
  stage: build
  rules:
    - changes:
        - services/web/**/*
        - libs/common/**/*
  script:
    - ./ci/build.sh web
```

Trong ví dụ, thay đổi `libs/common/` kích hoạt cả API và Web; thay đổi `libs/auth/` chỉ kích hoạt API. Những job không khớp rule sẽ không được đưa vào pipeline.

### 3.1. Cẩn thận với loại pipeline

`rules:changes` mặc định so sánh thay đổi theo ngữ cảnh pipeline. Với pipeline chạy do push, GitLab so sánh với commit trước đó. Với merge request pipeline, GitLab so sánh với target branch. Với pipeline không có push event như schedule, tag, manual hoặc pipeline chạy từ web, `changes` có thể được đánh giá là true vì không có commit trước đó để so sánh.

Nếu cần so sánh rõ với một ref chuẩn, dùng `compare_to`:

```yaml
test_api:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - services/api/**/*
          - libs/common/**/*
  script:
    - ./ci/test.sh api
```

Ví dụ chỉ chạy scheduled test API khi nội dung khác `main`. Hãy chọn ref so sánh phù hợp với nhánh và quy trình của project; không dùng một ref đã bị xóa hoặc không tồn tại.

### 3.2. Các giới hạn của path rules

`rules:changes` phù hợp với thay đổi theo đường dẫn, nhưng không tự hiểu quan hệ dependency của source code. Nếu một thư viện dùng chung ảnh hưởng nhiều service, cần liệt kê consumer hoặc để công cụ build graph xác định chúng. Các pattern phải được kiểm tra kỹ, đặc biệt với file cấu hình gốc như `pom.xml`, `package-lock.json`, `gradle/libs.versions.toml` hoặc Dockerfile chung.

Khi dùng rule kết hợp `needs`, bảo đảm các job phụ thuộc có cùng điều kiện xuất hiện. Nếu job dependency có thể bị loại khỏi pipeline trong khi job downstream vẫn được tạo, pipeline có thể lỗi khi tạo. Có thể dùng `needs:optional` nếu dependency thực sự là tùy chọn; nếu không, hãy đồng bộ rules để dependency và consumer cùng được tạo.

## 4. Dùng needs để tạo DAG thay vì chờ hết stage

Theo mặc định, GitLab chạy pipeline theo stage: mọi job trong stage trước phải hoàn tất trước khi stage sau bắt đầu. `needs` tạo quan hệ phụ thuộc trực tiếp giữa các job. Khi tất cả dependency đã hoàn tất, job có thể chạy ngay dù các job khác trong stage trước vẫn đang chạy.

Ví dụ:

```yaml
stages:
  - build
  - test
  - package

build_api:
  stage: build
  script:
    - ./ci/build.sh api

build_web:
  stage: build
  script:
    - ./ci/build.sh web

test_api:
  stage: test
  needs:
    - build_api
  script:
    - ./ci/test.sh api

test_web:
  stage: test
  needs:
    - build_web
  script:
    - ./ci/test.sh web
```

`test_api` không phải chờ `build_web`; nó chỉ chờ `build_api`. Tương tự, `test_web` không phải chờ API. Đây là cách tạo hai luồng độc lập trong cùng pipeline.

```mermaid
flowchart LR
    BA[Build API] --> TA[Test API]
    BW[Build Web] --> TW[Test Web]
    TA --> PA[Package API]
    TW --> PW[Package Web]
```

`needs: []` cho phép job chạy ngay khi pipeline được tạo, không chờ job nào khác. Dùng cho lint hoặc kiểm tra cấu hình độc lập nếu thực sự không cần source artifact từ job khác.

## 5. Quản lý artifact download bằng needs:artifacts

Khi job dùng `needs`, GitLab chỉ tải artifact từ các job được liệt kê trong `needs`. Có thể bật/tắt việc tải artifact bằng `artifacts: true` hoặc `artifacts: false`.

```yaml
build_api:
  stage: build
  script:
    - ./ci/build.sh api
  artifacts:
    paths:
      - dist/api/
    expire_in: 2 days

test_api:
  stage: test
  needs:
    - job: build_api
      artifacts: true
  script:
    - ./ci/test-built.sh dist/api/

lint_api:
  stage: test
  needs:
    - job: build_api
      artifacts: false
  script:
    - ./ci/lint-source.sh services/api/
```

`test_api` cần binary đã build nên tải artifact. `lint_api` chỉ cần source code đã được checkout, nên không cần tải output từ build. Việc đặt `artifacts: false` giảm network transfer và dung lượng workspace.

Khi dùng `needs`, artifact không tự động được tải từ mọi job ở stage trước. Chỉ những job được khai báo mới được dùng làm nguồn artifact. Không khai báo đồng thời `dependencies` và `needs` trong cùng một job; chọn một cơ chế theo luồng pipeline.

## 6. Khi nào dùng dependencies?

Nếu pipeline vẫn sử dụng stage ordering và chỉ muốn kiểm soát artifact từ các stage trước, có thể dùng `dependencies`:

```yaml
test_api:
  stage: test
  dependencies:
    - build_api
  script:
    - ./ci/test-built.sh dist/api/
```

`dependencies` chỉ kiểm soát job nào cung cấp artifact. Nó không tạo DAG và không giúp job bắt đầu sớm hơn stage ordering. Nếu cần cả quan hệ chạy sớm và chọn artifact source, dùng `needs` với `artifacts: true/false`.

Để không tải artifact từ job nào trong các stage trước, có thể dùng:

```yaml
lint:
  stage: test
  dependencies: []
  script:
    - ./ci/lint-source.sh
```

Đừng nhầm `dependencies` với dependency graph của source code. Nó chỉ điều khiển artifact transfer giữa các job.

## 7. Phân biệt artifact, cache và package registry

Ba cơ chế này phục vụ mục đích khác nhau:

| Cơ chế | Dùng cho | Đặc điểm |
| --- | --- | --- |
| Job artifacts | Output chính xác của một job cần chuyển cho job khác trong pipeline. | Gắn với pipeline/job, có retention, dùng làm bằng chứng build/test. |
| Cache | Dependency tải về hoặc dữ liệu có thể tái tạo để tăng tốc job sau. | Có thể bị thiếu hoặc bị ghi đè; không nên là nguồn dữ liệu duy nhất bảo đảm build. |
| Package registry | Package hoặc release có phiên bản cần dùng lại qua nhiều pipeline/project. | Có version, quyền truy cập và lifecycle độc lập với job artifacts. |
| Container registry | Container image được tag hoặc định danh bằng digest. | Phù hợp để lưu image build một lần và promote qua môi trường. |

Ví dụ:

- `dist/api/app.jar` được build trong pipeline và cần test ngay: artifact.
- `.m2/repository/` hoặc `.npm/` giúp tránh tải dependency lại: cache.
- `com.example:api:2.7.0` được nhiều project sử dụng: Maven Package Registry.
- `registry.example.com/api@sha256:...` được deploy lên staging rồi production: Container Registry.

Không dùng cache để chuyển binary bắt buộc giữa build và deploy. Cache có thể không tồn tại trên runner khác hoặc bị eviction. Không dùng artifact ngắn hạn làm kho phát hành lâu dài cho khách hàng hoặc pipeline khác.

## 8. Tạo cache key theo dependency manifest

Cache nên thay đổi khi lockfile hoặc môi trường dependency thay đổi. Dùng `cache:key:files` để tạo key dựa trên nội dung file:

```yaml
cache:
  key:
    files:
      - package-lock.json
    prefix: "npm-node20"
  paths:
    - .npm/

test_web:
  stage: test
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Khi `package-lock.json` thay đổi, key thay đổi và cache cũ không được sử dụng như cache chính. `prefix` giúp tách cache theo runtime hoặc hệ điều hành, ví dụ `npm-node20-linux-amd64`.

Một số nguyên tắc:

- Cache đúng thư mục dependency, tránh cache toàn bộ workspace.
- Tách key theo lockfile, runtime và nền tảng nếu dependency có binary native.
- Không dùng chung cache không tin cậy giữa nhánh protected và unprotected nếu dữ liệu cache có thể bị thao túng.
- Cache không phải nguồn dữ liệu an toàn để lưu secret hoặc credential.
- Runner cần dùng chung cache backend hoặc distributed cache nếu nhiều runner cùng đọc/ghi.
- Nếu cache miss, job vẫn phải cài dependency và chạy đúng; cache chỉ tăng tốc.

## 9. Dùng cache policy để tránh nhiều job cùng ghi

Nếu nhiều job chạy song song và đều dùng cache cùng key, chúng có thể cùng upload cache ở cuối job. Việc này tăng băng thông và tạo race khi archive được cập nhật.

Có thể dùng một job chuẩn bị cache với `policy: push`, còn các job tiêu thụ dùng `policy: pull`:

```yaml
stages:
  - prepare
  - test

prepare_npm_cache:
  stage: prepare
  cache:
    key:
      files:
        - package-lock.json
      prefix: npm-node20
    paths:
      - .npm/
    policy: push
  script:
    - npm ci --cache .npm

test_web:
  stage: test
  cache:
    key:
      files:
        - package-lock.json
      prefix: npm-node20
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Job chuẩn bị cache chỉ upload; test jobs chỉ tải cache và không ghi đè. Nếu `test_web` cần thay đổi cache, hãy cân nhắc một job riêng làm cache producer hoặc dùng `pull-push` khi chỉ có một job sở hữu key đó.

Cache availability phụ thuộc runner và backend. Với nhiều autoscaled runners, cần distributed cache như object storage hoặc cơ chế chia sẻ phù hợp; không giả định cache local của runner này có mặt ở runner khác.

## 10. Thu hẹp artifact và thời hạn lưu

Artifact chỉ nên chứa file downstream thực sự cần. Tránh đưa toàn bộ thư mục workspace, `.git`, dependency cache hoặc file tạm vào artifact.

```yaml
package_api:
  stage: package
  script:
    - ./ci/package.sh api
  artifacts:
    name: "api-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/api/app.jar
      - dist/api/checksum.txt
    exclude:
      - dist/api/tmp/**
    expire_in: 7 days
```

`artifacts:paths` xác định những file được upload; `exclude` loại các file không cần thiết. Đặt `expire_in` theo thời gian downstream cần truy cập. Nếu pipeline dài hoặc có manual approval chờ nhiều ngày, artifact phải còn hạn khi deploy job bắt đầu.

Artifact paths tương đối với `$CI_PROJECT_DIR`. Không ghi secret, file `.env` production, token hoặc credential vào artifact. Các job/downstream có thể tải artifact tùy quyền truy cập project.

Theo mặc định, artifact từ job thành công được upload. Dùng `artifacts:when: always` để giữ log hoặc kết quả chẩn đoán kể cả khi job thất bại. Với `artifacts:reports`, GitLab luôn upload report dù job success hay failure; tuy nhiên, một số loại findings chỉ được ingest khi job tạo report thành công.

Lưu ý thêm: cài đặt giữ artifact của pipeline mới nhất trên mỗi ref có thể giữ artifact lâu hơn `expire_in`. Trong project có nhiều job hoặc artifact lớn, cần tính dung lượng lưu trữ và cân nhắc tắt giữ artifact mới nhất nếu không cần.

## 11. Tránh artifact collision ở job song song

Một job dùng `parallel` hoặc `parallel:matrix` tạo nhiều job instance. Nếu các instance upload cùng artifact name/path, khi downstream tải tất cả artifacts, file có thể ghi đè lẫn nhau; cuối cùng chỉ còn một bản.

Ví dụ tránh collision bằng đường dẫn và tên artifact riêng:

```yaml
build_service:
  stage: build
  parallel:
    matrix:
      - SERVICE: [api, web]
  script:
    - ./ci/build.sh "$SERVICE" --output "dist/$SERVICE/"
  artifacts:
    name: "$SERVICE-$CI_COMMIT_SHORT_SHA"
    paths:
      - "dist/$SERVICE/"
    expire_in: 2 days
```

Mỗi instance tạo thư mục `dist/api/` hoặc `dist/web/` và artifact name có biến `SERVICE`. Khi downstream cần cả hai, hãy tải vào cấu trúc không trùng đường dẫn hoặc đóng gói output theo từng service.

## 12. Dùng parallel:matrix để kiểm thử nhiều tổ hợp

`parallel:matrix` tạo nhiều job từ các giá trị biến. Đây là cách kiểm thử nhiều runtime, OS, architecture hoặc service với cùng script.

```yaml
test_matrix:
  stage: test
  parallel:
    matrix:
      - SERVICE: [api, web]
        RUNTIME: [node20, node22]
  script:
    - ./ci/test.sh "$SERVICE" "$RUNTIME"
```

Hai biến có hai giá trị mỗi biến, nên tạo (2 \times 2 = 4) job:

| Job | SERVICE | RUNTIME |
| --- | --- | --- |
| 1 | api | node20 |
| 2 | api | node22 |
| 3 | web | node20 |
| 4 | web | node22 |

Có thể kết hợp các nhóm biến khác nhau để tạo ma trận không đồng nhất:

```yaml
test_matrix:
  parallel:
    matrix:
      - OS: [ubuntu, alpine]
        ARCH: [amd64, arm64]
      - OS: [windows]
        ARCH: [amd64]
```

Ma trận này tạo năm tổ hợp, không phải sáu, vì Windows chỉ có một kiến trúc được khai báo. Hãy liệt kê đúng tổ hợp có ý nghĩa thay vì tạo tích Descartes lớn rồi bỏ qua job không cần thiết.

## 13. Giới hạn ma trận và số job

GitLab giới hạn số job instance được tạo từ `parallel` trong khoảng 1 đến 200. Với `parallel:matrix`, số permutations tối đa là 200. Các giới hạn khác cũng ảnh hưởng pipeline:

| Giới hạn | Giá trị mặc định/tài liệu hiện hành | Tác động |
| --- | --- | --- |
| `parallel` | 1–200 job instances cho một job khai báo. | Không thể mở rộng một job thành hàng nghìn shard. |
| `parallel:matrix` | Tối đa 200 permutations. | Ma trận lớn hơn không tạo được pipeline theo cấu hình đó. |
| Số dependency trong `needs` của một job | Mặc định 50; GitLab Self-Managed/Dedicated có thể điều chỉnh. | Một job không thể khai báo tùy ý hàng trăm upstream jobs. |
| Job activity limit | Do instance/project/group cấu hình. | Có thể từ chối tạo pipeline với `job_activity_limit_exceeded`. |
| Runner concurrency | Theo cấu hình Runner và số runner sẵn sàng. | Job được tạo nhưng xếp hàng pending khi thiếu slot. |
| Pipeline hierarchy | Mặc định tối đa 1000 downstream pipelines. | Giới hạn tổng số pipeline trong cây parent/child. |

Các con số có thể thay đổi theo phiên bản, tier và cấu hình GitLab Self-Managed. Kiểm tra giới hạn thực tế trên instance trước khi thiết kế ma trận lớn. Số job được tạo ra không đồng nghĩa số job chạy đồng thời: Runner concurrency và capacity mới quyết định mức song song thực tế.

## 14. Dùng needs:parallel:matrix để chỉ phụ thuộc shard tương ứng

Nếu một job downstream khai báo `needs` tới job matrix mà không chọn subset, nó phụ thuộc vào tất cả matrix instances. Điều này có thể khiến mỗi test job phải đợi mọi build shard và tải artifacts từ tất cả shard.

`needs:parallel:matrix` cho phép chỉ định instance cần thiết:

```yaml
build:
  stage: build
  parallel:
    matrix:
      - OS: [ubuntu, alpine]
        ARCH: [amd64, arm64]
  script:
    - ./ci/build.sh "$OS" "$ARCH"
  artifacts:
    name: "$OS-$ARCH"
    paths:
      - "dist/$OS/$ARCH/"

test:
  stage: test
  parallel:
    matrix:
      - OS: [ubuntu, alpine]
        ARCH: [amd64, arm64]
  needs:
    - job: build
      parallel:
        matrix:
          - OS: ['$[[ matrix.OS ]]']
            ARCH: ['$[[ matrix.ARCH ]]']
  script:
    - ./ci/test.sh "$OS" "$ARCH"
```

Mỗi `test` instance chỉ đợi `build` instance có cùng OS và ARCH. Cách này giảm thời gian chờ và tải artifact không liên quan. Matrix expressions được giới thiệu trong GitLab 18.6; chúng được giải quyết khi tạo pipeline, chỉ tham chiếu matrix identifiers và không hỗ trợ phép biến đổi chuỗi hoặc logic tùy ý. Nếu GitLab instance cũ hơn, khai báo mapping cụ thể hoặc dùng pipeline tĩnh phù hợp.

Thứ tự identifier trong `needs:parallel:matrix` phải khớp với định nghĩa matrix được tham chiếu. Kiểm tra pipeline configuration trong CI Lint khi thay đổi cấu trúc matrix.

## 15. Quản lý artifact trong needs matrix

Khi `needs` tham chiếu tới một job matrix mà không dùng `needs:parallel:matrix`, GitLab mặc định phụ thuộc vào tất cả instance của job đó và tải artifacts từ tất cả instance. Nếu artifact files có cùng tên/đường dẫn, nội dung có thể ghi đè.

Để tránh lỗi:

- Dùng đường dẫn riêng theo service, OS, architecture hoặc shard.
- Đặt `artifacts:name` có chứa biến matrix.
- Chỉ khai báo dependency tới shard downstream thực sự cần.
- Dùng `artifacts: false` nếu cần đợi job nhưng không cần tải output.
- Nếu cần hợp nhất output, tạo job tổng hợp rõ ràng và đặt artifact output riêng.

Không dựa vào thứ tự tải artifact để quyết định file nào thắng khi có trùng tên. Hãy làm tên/đường dẫn duy nhất ngay từ producer.

## 16. Tách monorepo thành child pipelines

Khi có nhiều service độc lập, parent pipeline có thể phát hiện phần thay đổi rồi kích hoạt child pipeline cho từng service. Cách này giúp mỗi service quản lý stage, rules, matrix và artifacts riêng.

Ví dụ child pipeline tĩnh:

```yaml
stages:
  - detect
  - services

api_pipeline:
  stage: services
  rules:
    - changes:
        - services/api/**/*
        - libs/common/**/*
        - libs/auth/**/*
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
    strategy: mirror

web_pipeline:
  stage: services
  rules:
    - changes:
        - services/web/**/*
        - libs/common/**/*
  trigger:
    include:
      - local: services/web/.gitlab-ci.yml
    strategy: mirror
```

`strategy: mirror` khiến trigger job phản ánh trạng thái downstream pipeline, giúp parent pipeline không kết thúc thành công trước khi child pipeline hoàn tất. Nếu không cần đợi kết quả child, có thể chọn chiến lược trigger phù hợp với yêu cầu tổng hợp trạng thái.

### 16.1. Dynamic child pipeline

Với dependency graph lớn, một job có thể xác định affected services rồi sinh file YAML chỉ chứa pipeline của các service đó:

```yaml
generate_child_config:
  stage: detect
  script:
    - ./ci/detect-affected-services.sh > generated-child.yml
  artifacts:
    paths:
      - generated-child.yml

run_affected_services:
  stage: services
  needs:
    - job: generate_child_config
      artifacts: true
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: mirror
```

Generated YAML có thể chứa job cho các service bị ảnh hưởng, mỗi service có ma trận hoặc dependency riêng. Artifact cấu hình phải nằm trong giới hạn kích thước instance. GitLab phân tích path artifact trên server, vì vậy dùng dấu `/` trong đường dẫn cấu hình child kể cả khi trigger job dùng Windows runner.

Không thể dùng CI/CD variables trong `include` của dynamic child pipeline. Nếu cần giá trị động, hãy đưa giá trị vào chính file YAML được sinh ra hoặc dùng cơ chế input/variable ở vị trí được hỗ trợ.

Child pipeline giúp tổ chức và chia nhỏ pipeline, nhưng không làm biến mất tổng số job. Một pipeline hierarchy có giới hạn mặc định 1000 downstream pipelines; child pipeline lồng nhau tối đa hai cấp. Hãy tránh sinh một child pipeline cho mỗi file hoặc mỗi thay đổi nhỏ; nhóm theo service hoặc bounded batch.

## 17. Lấy artifact giữa các pipeline hoặc project

Trong cùng pipeline, dùng `needs` hoặc `dependencies`. Với parent/child pipeline, có thể dùng `needs:pipeline:job` để lấy artifact từ job đã hoàn tất thành công trong cùng pipeline hierarchy.

Ví dụ child pipeline lấy artifact từ parent:

```yaml
consume_parent_build:
  script:
    - ./ci/test-built-app.sh dist/app.tar.gz
  needs:
    - pipeline: $PARENT_PIPELINE_ID
      job: build_app
```

`PARENT_PIPELINE_ID` phải được truyền từ parent pipeline bằng biến phù hợp. `needs:pipeline:job` chỉ lấy artifact từ job đã thành công trong hierarchy tương ứng.

Để lấy artifact từ project/pipeline khác, có thể dùng `needs:project`:

```yaml
consume_shared_library:
  stage: build
  needs:
    - project: platform/shared-library
      job: publish_snapshot
      ref: main
      artifacts: true
  script:
    - ./ci/build-consumer.sh
```

`needs:project` lấy artifact từ pipeline thành công gần nhất của job/ref được chỉ định; nó không chờ pipeline bên ngoài đang chạy hoàn tất. Vì vậy, không dùng nó như một cơ chế khóa đồng bộ giữa hai pipeline. Nếu cần đúng phiên bản dependency, ưu tiên package version bất biến hoặc truyền artifact/version cụ thể qua release metadata.

## 18. Giới hạn Runner concurrency và áp lực tài nguyên

Một pipeline có thể tạo 100 job nhưng runner chỉ có khả năng chạy 10 job cùng lúc. Các job còn lại ở trạng thái pending. Tăng `parallel` không tự làm pipeline nhanh hơn nếu runner, CPU, memory, network hoặc registry đã là nút thắt.

Khi tối ưu concurrency, theo dõi:

- Số job pending và queued duration.
- Runner `concurrent` và `limit` theo cấu hình.
- CPU/memory của runner host và container executor.
- Network throughput tới GitLab, registry, package registry và object storage.
- Thời gian tải artifact/cache và số lần cache miss.
- Tài nguyên dùng chung như database test, môi trường staging và API quota.
- Số pipeline đồng thời của cùng project/group.

Nếu nhiều job cùng tải một dependency lớn, tăng concurrency có thể làm network và registry chậm hơn. Nếu mỗi job chạy integration test tạo database riêng, concurrency quá cao có thể làm database test cạn connection. Chọn giới hạn theo throughput đo được, không chỉ theo số job tối đa có thể tạo.

## 19. Chiến lược giới hạn job khi mở rộng

Một số cách kiểm soát fan-out:

1. Dùng `rules:changes` hoặc affected-project analysis để bỏ job không liên quan.
2. Chỉ đưa các tổ hợp runtime/OS/architecture cần hỗ trợ vào matrix.
3. Chia matrix thành nhóm hợp lý, không tạo mọi tổ hợp có thể.
4. Dùng `needs:parallel:matrix` để downstream chỉ đợi shard tương ứng.
5. Tách child pipeline theo service hoặc bounded group thay vì tạo pipeline cho từng file.
6. Giới hạn Runner concurrency phù hợp với CPU, memory và dịch vụ phụ trợ.
7. Dùng `resource_group` cho môi trường/tài nguyên triển khai không thể cập nhật đồng thời; lưu ý nó không giảm số job được tạo, chỉ tuần tự hóa job cùng key.
8. Tránh chạy nhiều schedule cùng thời điểm; phân tán lịch để giảm burst clone/build.
9. Dùng `interruptible: true` cho job build/test có thể dừng an toàn khi pipeline mới thay thế pipeline cũ.
10. Theo dõi job activity limits và pipeline hierarchy limits trên GitLab instance.

Khi một job có quá nhiều upstream dependencies, hãy xem xét tạo job tổng hợp hoặc nhóm artifact thay vì khai báo hàng trăm entries trong `needs`. Giới hạn mặc định của `needs` là 50 dependency trên một job; GitLab Self-Managed và Dedicated có thể điều chỉnh giá trị này trong CI/CD limits.

## 20. Pipeline mẫu cho monorepo có dependency và artifact

Ví dụ dưới đây dùng rules để chọn service, needs để tạo DAG và artifacts để chuyển output build tới test/package:

```yaml
stages:
  - build
  - test
  - package

build_api:
  stage: build
  rules:
    - changes:
        - services/api/**/*
        - libs/common/**/*
        - libs/auth/**/*
  script:
    - ./ci/build.sh api --output dist/api/
  artifacts:
    name: "api-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/api/app.jar
      - dist/api/manifest.json
    expire_in: 3 days

build_web:
  stage: build
  rules:
    - changes:
        - services/web/**/*
        - libs/common/**/*
  script:
    - ./ci/build.sh web --output dist/web/
  artifacts:
    name: "web-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/web/
    expire_in: 3 days

test_api:
  stage: test
  rules:
    - changes:
        - services/api/**/*
        - libs/common/**/*
        - libs/auth/**/*
  needs:
    - job: build_api
      artifacts: true
  script:
    - ./ci/test-built.sh api dist/api/app.jar

test_web:
  stage: test
  rules:
    - changes:
        - services/web/**/*
        - libs/common/**/*
  needs:
    - job: build_web
      artifacts: true
  script:
    - ./ci/test-built.sh web dist/web/

package_api:
  stage: package
  rules:
    - changes:
        - services/api/**/*
        - libs/common/**/*
        - libs/auth/**/*
  needs:
    - job: test_api
      artifacts: false
    - job: build_api
      artifacts: true
  script:
    - ./ci/package-image.sh api dist/api/app.jar

package_web:
  stage: package
  rules:
    - changes:
        - services/web/**/*
        - libs/common/**/*
  needs:
    - job: test_web
      artifacts: false
    - job: build_web
      artifacts: true
  script:
    - ./ci/package-image.sh web dist/web/
```

Trong ví dụ:

- API và Web chỉ được tạo khi đường dẫn tương ứng thay đổi.
- Thay đổi `libs/common/` kích hoạt cả hai service.
- Test API chỉ đợi build API; test Web chỉ đợi build Web.
- Package job đợi test tương ứng và tải artifact từ build job.
- Artifact paths tách riêng theo service để không ghi đè lẫn nhau.
- Job không liên quan bị loại khỏi pipeline nên không tiêu tốn runner slot.

Ví dụ giả định các script build/test/package tồn tại. Trong project thật, nếu một dependency job có thể bị loại bởi rule khác với consumer, hãy đồng bộ rules hoặc dùng `needs:optional` khi dependency thực sự không bắt buộc. Hãy chạy CI Lint và kiểm tra pipeline graph với các tình huống thay đổi API, Web, common library và auth library.

## 21. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Job downstream không bắt đầu dù dependency đã xong | `needs` tham chiếu sai job hoặc dependency bị rule loại khỏi pipeline. | Kiểm tra tên job, rules và dùng `needs:optional` chỉ khi phù hợp. |
| Pipeline không tạo được với `job needs ... does not exist` | Job dependency không được tạo trong pipeline đó. | Đồng bộ rules của producer/consumer hoặc khai báo optional dependency. |
| Job tải quá nhiều artifacts | Dùng stage default hoặc `needs` tới cả matrix job. | Dùng `needs:artifacts` chọn nguồn và `artifacts: false` cho dependency không cần file. |
| File artifact bị ghi đè | Nhiều parallel jobs upload cùng tên/đường dẫn. | Đặt artifact path/name duy nhất theo service/shard. |
| Job báo không tìm thấy artifact | Artifact hết hạn, producer fail hoặc path không được upload. | Kiểm tra producer status, `artifacts:paths`, `expire_in` và retention. |
| Cache không được hit trên runner khác | Cache local, key khác hoặc runner không dùng distributed cache. | Kiểm tra cache key/backend và cấu hình runner. |
| Cache tạo kết quả không ổn định | Key quá rộng hoặc cache chứa output phụ thuộc branch/runtime. | Tách key theo lockfile, runtime, OS và architecture. |
| Matrix không tạo được pipeline | Vượt 200 permutations hoặc job activity limit. | Giảm tổ hợp, chia child pipelines hoặc điều chỉnh giới hạn instance. |
| Nhiều job pending | Runner concurrency thấp hoặc thiếu tài nguyên. | Đo queued duration và tăng capacity có kiểm soát. |
| `job_activity_limit_exceeded` | Tổng số job đang hoạt động vượt giới hạn instance. | Giảm fan-out, phân tán pipeline và kiểm tra CI/CD limits. |
| `needs` vượt giới hạn | Một job phụ thuộc quá nhiều upstream jobs. | Nhóm dependency hoặc dùng job tổng hợp; kiểm tra giới hạn mặc định 50. |
| Child pipeline không phản ánh trạng thái về parent | Trigger không chờ downstream theo chiến lược mong muốn. | Chọn `strategy: mirror` hoặc chiến lược trigger phù hợp. |
| `needs:project` lấy artifact cũ | Endpoint lấy pipeline thành công gần nhất và không chờ pipeline đang chạy. | Dùng version bất biến hoặc đồng bộ publish trước khi consumer chạy. |

## 22. Quy trình mở rộng pipeline có kiểm soát

1. Vẽ dependency graph của service và shared libraries.
2. Đo thời gian build/test, artifact transfer, cache restore và queue time.
3. Thêm `rules:changes` hoặc affected-project detection để giảm job không liên quan.
4. Chuyển quan hệ cần thiết sang `needs` để tạo DAG.
5. Chọn artifact producers và consumers cụ thể; bỏ tải artifact không cần.
6. Tách cache dependency khỏi artifact build output.
7. Dùng matrix cho các tổ hợp có ý nghĩa và đặt tên output riêng.
8. Chọn shard dependency bằng `needs:parallel:matrix` khi phiên bản GitLab hỗ trợ.
9. Tách child pipeline theo service khi cấu hình hoặc số job quá lớn.
10. Kiểm tra số job, số `needs`, hierarchy size và Runner capacity.
11. Chạy CI Lint, kiểm tra pipeline graph và thử các loại thay đổi đại diện.
12. So sánh thời gian và tài nguyên trước/sau khi mở rộng.

## 23. Nguyên tắc quản lý phụ thuộc, artifact và giới hạn job

- Mô hình hóa dependency graph trước khi quyết định job nào cần chạy.
- Chỉ build/test service bị ảnh hưởng; nhớ kích hoạt consumer khi shared library thay đổi.
- Dùng `needs` cho dependency thực sự cần và để job bắt đầu sớm.
- Dùng `needs:artifacts` hoặc `dependencies` để kiểm soát dữ liệu được tải.
- Không kết hợp `needs` và `dependencies` trong cùng job.
- Dùng artifact cho output chính xác trong pipeline; cache cho dependency có thể tái tạo; registry cho package/image có phiên bản.
- Đặt artifact paths, names và cache keys rõ ràng theo service, runtime và shard.
- Đặt `expire_in` đủ dài cho downstream nhưng tránh lưu output không cần thiết.
- Tránh artifact collision ở parallel/matrix jobs.
- Giữ matrix trong giới hạn 200 permutations và `needs` trong giới hạn của instance.
- Phân biệt số job được tạo với số job chạy đồng thời trên Runner.
- Dùng child pipelines để cô lập service và cấu hình động, nhưng vẫn tính tổng pipeline hierarchy.
- Theo dõi queued duration, cache hit, artifact transfer, runner utilization và job activity limits.
- Kiểm tra pipeline graph và CI Lint trước khi mở rộng quy mô.

Một pipeline monorepo có thể mở rộng mà vẫn nhanh nếu dependency được mô hình hóa đúng, job chỉ chạy khi cần và dữ liệu được truyền có chọn lọc. `needs`, artifact, cache, matrix và child pipeline là các công cụ phối hợp với nhau; giới hạn của GitLab và Runner giúp xác định mức song song an toàn để pipeline không tạo nhiều công việc hơn khả năng xử lý.

## Tài liệu tham khảo

- [GitLab Docs: Improving monorepo performance](https://docs.gitlab.com/user/project/repository/monorepos/)
- [GitLab Docs: Make jobs start earlier with `needs`](https://docs.gitlab.com/ci/yaml/needs/)
- [GitLab Docs: CI/CD YAML syntax — `needs`, `parallel` and `parallel:matrix`](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Matrix expressions](https://docs.gitlab.com/ci/yaml/matrix_expressions/)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/)
- [GitLab Docs: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [GitLab Docs: CI/CD limits](https://docs.gitlab.com/administration/cicd/limits/)
