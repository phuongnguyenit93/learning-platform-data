# Xác định phạm vi module bị ảnh hưởng trong repository lớn

Bài học này thuộc chương **Monorepo và ma trận** của module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong monorepo, một repository có thể chứa nhiều ứng dụng, thư viện và dịch vụ. Khi một commit chỉ thay đổi một module, chạy build và test cho toàn bộ repository có thể tốn thời gian. Nhưng chỉ nhìn vào thư mục thay đổi cũng chưa đủ: một thay đổi trong thư viện dùng chung có thể ảnh hưởng đến nhiều ứng dụng phụ thuộc vào nó. Pipeline cần xác định cả module thay đổi trực tiếp và các module bị ảnh hưởng gián tiếp, sau đó chọn đúng job, test và ma trận môi trường.

Sau bài học, người học có thể thiết kế quy tắc ánh xạ đường dẫn vào module, tính phạm vi ảnh hưởng theo đồ thị phụ thuộc, dùng `rules:changes` cho các trường hợp đơn giản, sinh child pipeline cho danh sách module động, tổ chức kiểm thử bằng `parallel:matrix` và xử lý an toàn các trường hợp không xác định được phạm vi thay đổi.

## 1. Vì sao monorepo cần xác định phạm vi ảnh hưởng?

Giả sử repository chứa các thành phần:

```text
repo/
├── apps/
│   ├── storefront/
│   ├── admin/
│   └── mobile-api/
├── services/
│   ├── orders/
│   └── payments/
├── libs/
│   ├── contracts/
│   ├── auth-client/
│   └── ui-kit/
├── infra/
├── tools/
└── .gitlab-ci.yml
```

Nếu commit chỉ sửa `apps/storefront/`, pipeline có thể chỉ cần build/test storefront và các thành phần phụ thuộc trực tiếp vào nó. Nếu commit sửa `libs/contracts/`, nhiều service và ứng dụng có thể cần kiểm thử lại vì chúng cùng sử dụng hợp đồng dữ liệu đó.

Xác định phạm vi ảnh hưởng giúp:

- Giảm thời gian pipeline bằng cách không chạy những job không liên quan.
- Tập trung tài nguyên runner cho module thực sự cần build/test.
- Chạy thêm kiểm thử cho consumer bị ảnh hưởng bởi thay đổi ở thư viện dùng chung.
- Giữ chất lượng khi thay đổi lan truyền qua nhiều tầng phụ thuộc.
- Tạo kết quả rõ ràng để reviewer biết phần nào đã được kiểm tra.

Tối ưu pipeline chỉ có ý nghĩa khi không bỏ sót kiểm thử cần thiết. Khi hệ thống không thể xác định chắc chắn phạm vi ảnh hưởng, nên mở rộng phạm vi chạy test thay vì âm thầm bỏ qua module có thể bị tác động.

## 2. Phân biệt thay đổi trực tiếp và ảnh hưởng lan truyền

Có hai bước cần tách riêng:

1. **Tìm module thay đổi trực tiếp:** ánh xạ file đã thay đổi vào module sở hữu file đó.
2. **Tính module bị ảnh hưởng:** mở rộng tập module trực tiếp sang các module phụ thuộc vào chúng, kể cả phụ thuộc bắc cầu nếu chính sách yêu cầu.

Ví dụ đồ thị phụ thuộc:

```mermaid
flowchart TD
    C[libs/contracts] --> O[services/orders]
    C --> P[services/payments]
    A[libs/auth-client] --> O
    A --> S[apps/storefront]
    U[libs/ui-kit] --> S
    U --> D[apps/admin]
    O --> S
    P --> S
```

Mũi tên biểu diễn chiều phụ thuộc: `services/orders` dùng `libs/contracts`, vì vậy khi `libs/contracts` đổi thì `services/orders` có thể bị ảnh hưởng. Nếu `apps/storefront` dùng `services/orders`, thay đổi ở `libs/contracts` có thể lan truyền tiếp đến storefront.

Nếu file thay đổi nằm trong `services/orders/`, module trực tiếp là `orders`. Các consumer như `storefront` có thể cần integration hoặc contract test, nhưng không nhất thiết phải build lại mọi thư viện không liên quan.

### Đồ thị phụ thuộc thuận và ngược

Trong manifest, thường khai báo cạnh theo hướng module phụ thuộc vào module khác:

```text
storefront -> orders
storefront -> payments
orders -> contracts
payments -> contracts
```

Khi thay đổi `contracts`, cần đi ngược các cạnh để tìm consumer: `orders`, `payments`, rồi `storefront`. Đây là phép tìm các node có thể đi tới node thay đổi trong đồ thị phụ thuộc thuận, hay tương đương duyệt đồ thị đảo chiều từ module thay đổi.

Không nên mặc định mọi cạnh đều yêu cầu build lại toàn bộ consumer. Có thể phân loại phụ thuộc:

| Loại phụ thuộc | Ví dụ | Phạm vi kiểm tra thường dùng |
| --- | --- | --- |
| Compile/runtime | Module A import thư viện B | Build và unit test A khi B thay đổi |
| API/contract | Service A gọi API của B | Contract/integration test consumer và provider |
| Test-only | A dùng fixture hoặc test utility từ B | Chạy test liên quan; có thể không cần build release |
| Tooling/build | Module dùng plugin hoặc build script chung | Kiểm tra tất cả module sử dụng tool/config đó |
| Documentation | README hoặc tài liệu riêng module | Lint/build docs; không cần chạy test runtime nếu không liên quan |

## 3. Xây dựng bản đồ đường dẫn và module ownership

Bước đầu tiên là xác định mỗi thư mục hoặc nhóm file thuộc module nào. Bản đồ cần rõ ràng, được review và cập nhật khi repository thay đổi.

Ví dụ bảng ownership:

| Đường dẫn | Module trực tiếp | Ghi chú |
| --- | --- | --- |
| `apps/storefront/**` | `storefront` | Source, test và cấu hình riêng storefront |
| `apps/admin/**` | `admin` | Source, test và cấu hình riêng admin |
| `services/orders/**` | `orders` | Service xử lý đơn hàng |
| `services/payments/**` | `payments` | Service thanh toán |
| `libs/contracts/**` | `contracts` | Thư viện dùng chung, nhiều consumer |
| `libs/auth-client/**` | `auth-client` | Client xác thực dùng chung |
| `libs/ui-kit/**` | `ui-kit` | Component giao diện dùng chung |
| `infra/**` | `platform` hoặc toàn bộ | Có thể ảnh hưởng đến nhiều module tùy phạm vi |
| `.gitlab-ci.yml`, `.gitlab/ci/**` | `pipeline-config` hoặc toàn bộ | Thay đổi quy trình CI có thể tác động mọi module |
| Root lockfile/build config | Theo build system | Thường cần kiểm tra nhiều hoặc tất cả module dùng cấu hình đó |

Các đường dẫn dùng chung cần quy tắc cụ thể. Ví dụ `libs/contracts/**` không nên bị gán nhầm cho module đầu tiên trong danh sách. Những file root như `package-lock.json`, `pom.xml`, `settings.gradle`, `gradle/libs.versions.toml`, `Dockerfile` hoặc `.gitlab-ci.yml` có thể ảnh hưởng nhiều module và cần xử lý riêng.

### Không để file nằm ngoài bản đồ

Nếu detector không ánh xạ được một đường dẫn thay đổi, có ba lựa chọn:

- Gán đường dẫn đó vào một module ownership đã xác định.
- Gán vào nhóm `shared`/`platform` và mở rộng phạm vi kiểm thử theo chính sách.
- Chạy toàn bộ pipeline như fallback an toàn.

Không bỏ qua file không được nhận diện. Một file build config hoặc script dùng chung có thể ảnh hưởng rộng hơn một file source trong module.

## 4. Xác định file thay đổi trong Git

Để tính phạm vi ảnh hưởng, pipeline cần biết tập đường dẫn thay đổi so với một mốc phù hợp. Mốc so sánh khác nhau tùy loại pipeline:

| Loại pipeline | Mốc so sánh thường dùng | Mục đích |
| --- | --- | --- |
| Merge request pipeline | Merge request diff base hoặc target branch | Lấy thay đổi của MR so với nhánh đích |
| Push pipeline trên branch | Commit trước đó của push | Lấy thay đổi trong push hiện tại |
| Pipeline chạy theo lịch/manual | Một ref so sánh rõ ràng như default branch | Tránh coi mọi file đều thay đổi do không có push event |
| Tag/release pipeline | Ref phát hành so với commit/tag nền đã chọn | Xác định thay đổi kể từ mốc release hoặc chạy full suite theo chính sách |

GitLab cung cấp `rules:changes` để kiểm tra đường dẫn thay đổi mà không cần tự chạy `git diff` cho từng job. Khi cần đồ thị phụ thuộc hoặc logic phức tạp, một job detector có thể dùng Git diff và manifest module để tạo danh sách module ảnh hưởng.

### Git diff trong job detector

Ví dụ shell minh họa cách lấy danh sách file thay đổi:

```bash
git fetch origin "$CI_DEFAULT_BRANCH"
BASE_SHA="${CI_MERGE_REQUEST_DIFF_BASE_SHA:-$CI_COMMIT_BEFORE_SHA}"
HEAD_SHA="${CI_MERGE_REQUEST_SOURCE_BRANCH_SHA:-$CI_COMMIT_SHA}"

if [ -z "$BASE_SHA" ] || [ "$BASE_SHA" = "0000000000000000000000000000000000000000" ]; then
  echo "No usable comparison base; use full validation"
  exit 2
fi

git diff --name-status --find-renames "$BASE_SHA" "$HEAD_SHA"
```

Đây là khung minh họa, cần điều chỉnh theo pipeline source và quy ước của project. Trong MR context, `CI_MERGE_REQUEST_DIFF_BASE_SHA` và `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` giúp lấy diff của thay đổi trên nhánh nguồn; trong push context, dùng commit trước đó và commit hiện tại. `CI_COMMIT_BEFORE_SHA` có thể là chuỗi zero trong một số trường hợp như branch mới. Nếu dùng shallow clone, base commit có thể chưa có trong local repository; cần fetch đủ commit hoặc tăng độ sâu clone theo cách phù hợp.

`--name-status --find-renames` giữ trạng thái thay đổi cùng đường dẫn. Với file rename, đầu ra có cả đường dẫn cũ và mới; với file delete, đường dẫn bị xóa vẫn được ghi nhận. Detector cần parse trạng thái `A`, `M`, `D`, `R` hoặc `C` và ánh xạ mọi đường dẫn liên quan vào ownership map.

### Xử lý rename và delete

Một file được chuyển từ `services/orders/` sang `services/payments/` có thể ảnh hưởng cả module cũ và mới. Nếu detector chỉ xét đường dẫn mới, nó có thể bỏ sót việc xóa file khỏi orders. Tương tự, xóa một cấu hình có thể làm thay đổi hành vi build dù không còn file mới để kiểm tra.

Vì vậy, khi tính affected modules, nên lấy cả old path và new path cho rename, và lấy path đã xóa cho delete. Sau đó hợp nhất module ownership của tất cả đường dẫn liên quan.

## 5. Dùng `rules:changes` cho monorepo nhỏ hoặc cấu trúc ổn định

Với số module vừa phải và mapping đường dẫn đơn giản, có thể khai báo trigger job riêng cho từng module. `rules:changes` giúp job chỉ xuất hiện khi có thay đổi trong các đường dẫn được liệt kê.

```yaml
stages:
  - components

storefront-pipeline:
  stage: components
  rules:
    - changes:
        - apps/storefront/**/*
        - libs/ui-kit/**/*
        - libs/auth-client/**/*
  trigger:
    include:
      - local: '.gitlab/ci/storefront.yml'
    strategy: mirror

orders-pipeline:
  stage: components
  rules:
    - changes:
        - services/orders/**/*
        - libs/contracts/**/*
  trigger:
    include:
      - local: '.gitlab/ci/orders.yml'
    strategy: mirror

payments-pipeline:
  stage: components
  rules:
    - changes:
        - services/payments/**/*
        - libs/contracts/**/*
  trigger:
    include:
      - local: '.gitlab/ci/payments.yml'
    strategy: mirror
```

Trong ví dụ, thay đổi `libs/contracts/` kích hoạt cả orders và payments. Tuy nhiên, nếu đồ thị phụ thuộc có nhiều tầng, phải liệt kê consumer trong các rule liên quan hoặc dùng detector có khả năng tính closure. `rules:changes` không tự hiểu dependency graph của ứng dụng.

### Chọn mốc so sánh bằng `compare_to`

Trong pipeline schedule, web hoặc manual không gắn với push event, `rules:changes` có thể được đánh giá là true do không có diff mặc định phù hợp. Có thể chỉ định `compare_to` để so sánh với một ref rõ ràng:

```yaml
orders-pipeline:
  rules:
    - changes:
        compare_to: 'refs/heads/main'
        paths:
          - services/orders/**/*
          - libs/contracts/**/*
  trigger:
    include:
      - local: '.gitlab/ci/orders.yml'
    strategy: mirror
```

`compare_to` giúp xác định mốc so sánh cho các pipeline không có push event hoặc khi muốn chọn baseline cụ thể. Ref cần tồn tại và có thể được GitLab so sánh. Cú pháp và khả năng dùng biến trong `compare_to` phụ thuộc phiên bản GitLab; xác minh trên instance đang triển khai.

### Giới hạn của path rules

- Rule chỉ biết đường dẫn thay đổi, không biết module nào import hoặc gọi module nào.
- Root config, file lock và script dùng chung phải được đưa vào mapping.
- Với pipeline không có push event, cần cân nhắc `compare_to`.
- Với branch mới, GitLab có thể coi mọi đường dẫn là thay đổi theo ngữ cảnh so sánh mặc định.
- Quá nhiều glob/path có thể khó bảo trì và làm cấu hình YAML phình lớn.

`rules:changes` phù hợp cho mapping tĩnh, dễ giải thích. Khi cần tính dependency bắc cầu, sinh ma trận theo danh sách module động hoặc xử lý hàng trăm module, nên cân nhắc detector và dynamic child pipeline.

## 6. Tính module bị ảnh hưởng bằng dependency graph

Đối với monorepo lớn, nên duy trì manifest mô tả module và dependency. Ví dụ dạng JSON đơn giản:

```json
{
  "modules": {
    "storefront": {
      "paths": ["apps/storefront/**"],
      "dependsOn": ["orders", "payments", "auth-client", "ui-kit"]
    },
    "orders": {
      "paths": ["services/orders/**"],
      "dependsOn": ["contracts"]
    },
    "payments": {
      "paths": ["services/payments/**"],
      "dependsOn": ["contracts"]
    },
    "contracts": {
      "paths": ["libs/contracts/**"],
      "dependsOn": []
    },
    "auth-client": {
      "paths": ["libs/auth-client/**"],
      "dependsOn": []
    },
    "ui-kit": {
      "paths": ["libs/ui-kit/**"],
      "dependsOn": []
    }
  }
}
```

`dependsOn` mô tả module hiện tại phụ thuộc vào module nào. Khi một module thay đổi, detector cần duyệt đồ thị đảo chiều để tìm các consumer trực tiếp và gián tiếp.

### Thuật toán tính affected set

1. Lấy danh sách file thay đổi giữa base và commit hiện tại.
2. Ánh xạ từng file vào module sở hữu; với rename, xét cả old path và new path.
3. Thêm module trực tiếp vào tập `changed`.
4. Tạo đồ thị ngược: nếu A phụ thuộc B thì thêm A vào danh sách consumer của B.
5. Duyệt từ từng module trong `changed` qua đồ thị ngược để lấy toàn bộ consumer cần kiểm tra.
6. Hợp nhất kết quả, loại trùng và sắp xếp ổn định.
7. Nếu có file không được ánh xạ, manifest lỗi hoặc base SHA không hợp lệ, chuyển sang full validation.

Ví dụ kết quả:

| File thay đổi | Module trực tiếp | Module ảnh hưởng sau khi mở rộng |
| --- | --- | --- |
| `apps/admin/src/page.tsx` | `admin` | `admin` |
| `libs/contracts/order.ts` | `contracts` | `contracts`, `orders`, `payments`, `storefront` |
| `services/orders/src/api.ts` | `orders` | `orders`, `storefront` |
| `libs/ui-kit/button.tsx` | `ui-kit` | `ui-kit`, `storefront`, `admin` |
| `.gitlab-ci.yml` | `pipeline-config` | Tất cả module hoặc nhóm module theo policy |

Đồ thị phải phản ánh dependency thực tế. Nếu manifest bỏ sót cạnh, detector có thể không chạy test cho consumer bị ảnh hưởng. Nên tạo manifest từ build system hoặc kiểm tra định kỳ sự đồng bộ giữa manifest và cấu hình dependency thật.

### Phân loại tác động thay vì chỉ chọn build/test tất cả

Một module bị ảnh hưởng không đồng nghĩa mọi loại kiểm thử đều cần chạy. Có thể gắn metadata cho loại tác động:

| Thay đổi | Unit test | Integration/contract | E2E | Build release |
| --- | --- | --- | --- | --- |
| Source nội bộ module | Có | Theo module | Theo luồng nghiệp vụ liên quan | Khi cần package |
| Public API/contract | Có | Consumer/provider liên quan | Các luồng phụ thuộc | Thường có |
| Test-only file | Test liên quan | Tùy nội dung | Thường không | Không nhất thiết |
| Build config/toolchain | Toàn bộ module dùng cấu hình | Theo phạm vi | Có thể cần | Có |
| Documentation riêng | Lint/build docs | Không | Không | Không |
| Pipeline config chung | Pipeline validation và module chịu ảnh hưởng | Theo policy | Theo policy | Theo policy |

Phân loại giúp pipeline chọn test đúng mức. Với thay đổi API hoặc schema dùng chung, cần kiểm tra consumer. Với thay đổi tài liệu riêng, có thể chỉ chạy docs validation.

## 7. Tổ chức module jobs bằng child pipeline

Khi mỗi module có build/test graph riêng, parent pipeline có thể trigger child pipeline cho từng module bị ảnh hưởng. Điều này giữ cấu hình từng module độc lập và cho phép parent tổng hợp trạng thái.

```yaml
stages:
  - detect
  - components

detect-changes:
  stage: detect
  script:
    - ./tools/affected-modules.sh > affected-modules.txt
    - test -s affected-modules.txt
  artifacts:
    paths:
      - affected-modules.txt
    expire_in: 1 day

storefront-child:
  stage: components
  rules:
    - changes:
        - apps/storefront/**/*
        - libs/ui-kit/**/*
        - libs/auth-client/**/*
  trigger:
    include:
      - local: '.gitlab/ci/storefront.yml'
    strategy: mirror

orders-child:
  stage: components
  rules:
    - changes:
        - services/orders/**/*
        - libs/contracts/**/*
  trigger:
    include:
      - local: '.gitlab/ci/orders.yml'
    strategy: mirror
```

Đây là cách tĩnh, phù hợp khi số module ít hoặc mapping không thường xuyên thay đổi. Job `detect-changes` ở ví dụ minh họa xuất danh sách module để quan sát; các trigger job dùng `rules:changes` độc lập. Với dependency graph phức tạp, trigger job tĩnh không tự đọc file `affected-modules.txt` để quyết định `rules` ở cùng pipeline, vì rules được đánh giá khi pipeline được tạo trước khi job detector chạy.

Để tạo chính xác danh sách child theo kết quả detector trong cùng lần chạy, dùng dynamic child pipeline.

## 8. Dynamic child pipeline cho danh sách module thay đổi

Dynamic child pipeline phù hợp khi số module lớn hoặc affected set được tính từ dependency graph. Một job detector/generator:

1. Lấy danh sách file thay đổi.
2. Đọc manifest module/dependency.
3. Tính affected set.
4. Sinh YAML child pipeline chỉ chứa trigger/job của module cần chạy.
5. Validate cấu hình YAML và upload file như artifact.
6. Trigger job đọc artifact YAML và tạo child pipeline.

```yaml
stages:
  - detect
  - components

generate-affected-pipeline:
  stage: detect
  script:
    - ./tools/detect-affected-modules.sh
    - ./tools/generate-child-config.sh affected-modules.json > child-pipeline.yml
    - ./tools/validate-ci-config.sh child-pipeline.yml
  artifacts:
    paths:
      - child-pipeline.yml
      - affected-modules.json
    expire_in: 1 day

run-affected-modules:
  stage: components
  trigger:
    include:
      - artifact: child-pipeline.yml
        job: generate-affected-pipeline
    strategy: mirror
```

File `child-pipeline.yml` được sinh ra bởi job và được GitLab đọc để tạo child pipeline. Các job trong file này có thể đại diện cho từng module bị ảnh hưởng, hoặc trigger child sâu hơn cho từng component. File YAML sinh động là cấu hình thực thi CI; cần validate và không nối trực tiếp dữ liệu không tin cậy vào shell/YAML mà không escape hoặc kiểm tra.

Nếu không có module nào cần chạy, generator vẫn phải tạo một cấu hình child hợp lệ, chẳng hạn một job thông báo `No affected modules`. Nếu detector không chắc chắn vì thiếu base, manifest lỗi hoặc path không nhận diện được, hãy sinh cấu hình full validation. Không để child config rỗng hoặc không có job rồi coi đó là kết quả kiểm thử thành công.

### Fallback khi detector không chắc chắn

Nếu detector không lấy được base SHA, không parse được manifest, gặp chu trình dependency không hợp lệ hoặc thấy file chưa được ownership mapping, hãy sinh cấu hình chạy toàn bộ module/quality gate. Không sinh child pipeline rỗng rồi báo thành công khi detector thực tế đã lỗi.

Có thể thể hiện trạng thái detector trong output không nhạy cảm:

```text
MODE=FULL
REASON=UNKNOWN_CHANGED_PATH
MODULES=admin,orders,payments,storefront
```

Hoặc khi xác định được phạm vi:

```text
MODE=SELECTIVE
REASON=DEPENDENCY_GRAPH
MODULES=contracts,orders,payments,storefront
```

Các dòng trên là metadata phục vụ log/audit; không chứa secrets. Nên lưu `affected-modules.json` cùng pipeline để reviewer biết vì sao module được chọn.

## 9. Dùng `parallel:matrix` để kiểm tra nhiều biến thể

Sau khi xác định module bị ảnh hưởng, có thể cần chạy module đó trên nhiều phiên bản runtime, hệ điều hành, kiến trúc hoặc cấu hình. `parallel:matrix` tạo nhiều job instance từ một định nghĩa job với các tổ hợp biến.

```yaml
compatibility-tests:
  stage: test
  parallel:
    matrix:
      - JAVA_VERSION: [17, 21]
        OS_FAMILY: [debian, alpine]
  image: 'registry.example.invalid/ci/java-${JAVA_VERSION}:${OS_FAMILY}'
  script:
    - java -version
    - ./scripts/test-compatibility.sh
```

GitLab tạo các job cho các tổ hợp Java 17/21 và Debian/Alpine. Các image tương ứng phải tồn tại trên registry và tương thích với project. Nếu không phải mọi tổ hợp đều hợp lệ, thiết kế matrix phù hợp hoặc dùng danh sách tổ hợp tường minh thay vì tạo tích Descartes quá lớn.

### Matrix và affected modules giải quyết hai bài toán khác nhau

- **Affected module detection** quyết định module nào cần chạy.
- **Matrix** quyết định mỗi module được kiểm tra trên những biến thể nào.

`parallel:matrix` không tự phát hiện module thay đổi. Với danh sách module động, có thể sinh child YAML chứa job cho từng module; trong mỗi child job, dùng matrix cho runtime/OS/architecture. Cách này kết hợp chọn phạm vi động với kiểm tra biến thể có kiểm soát.

Ví dụ cấu trúc child YAML được sinh cho hai module:

```yaml
stages:
  - test

test-orders:
  stage: test
  parallel:
    matrix:
      - JAVA_VERSION: [17, 21]
  image: 'registry.example.invalid/ci/java-${JAVA_VERSION}:debian'
  script:
    - ./tools/test-module.sh orders

test-payments:
  stage: test
  parallel:
    matrix:
      - JAVA_VERSION: [17, 21]
  image: 'registry.example.invalid/ci/java-${JAVA_VERSION}:debian'
  script:
    - ./tools/test-module.sh payments
```

Dynamic generator chỉ đưa `test-orders` và `test-payments` vào child nếu affected set chứa hai module này. Mỗi job sau đó mở rộng thành các biến thể Java cần kiểm tra.

### Kiểm soát kích thước matrix

Nếu có 12 module, 3 phiên bản Java, 2 hệ điều hành và 2 kiến trúc, một ma trận đầy đủ có thể tạo đến 144 job trước khi tính các biến thể khác. Số job lớn làm tăng thời gian chờ runner, chi phí và độ phức tạp báo cáo.

Hãy:

- Chỉ chạy matrix đầy đủ cho module hoặc thay đổi cần kiểm tra tương thích rộng.
- Dùng một runtime mặc định cho commit thường và matrix mở rộng cho nightly/release.
- Loại các tổ hợp không hỗ trợ hoặc không có giá trị kiểm thử.
- Giới hạn concurrency theo năng lực runner và service dùng chung.
- Chia matrix theo nhóm module để không tạo hàng trăm job trong một child duy nhất.

## 10. Phân loại file dùng chung và thay đổi toàn repository

Một số thay đổi không thuộc riêng module nào. Nếu xử lý sai, detector có thể đánh giá thấp phạm vi ảnh hưởng.

| Nhóm file | Ví dụ | Phạm vi gợi ý |
| --- | --- | --- |
| Root build config | `pom.xml`, `settings.gradle`, root `package.json` | Tất cả module dùng build system tương ứng |
| Lockfile | `package-lock.json`, `pnpm-lock.yaml`, `gradle.lockfile` | Các module chia sẻ dependency graph đó |
| Shared library | `libs/contracts/**`, `libs/auth/**` | Library và toàn bộ consumer trực tiếp/bắc cầu |
| CI config | `.gitlab-ci.yml`, `.gitlab/ci/**` | Pipeline validation và các module chịu tác động bởi logic mới |
| Container/base image | Dockerfile base, build image config | Các module dùng image đó |
| Tooling | `tools/**`, lint/test scripts | Các module gọi công cụ hoặc script đã thay đổi |
| Deployment/infra | `infra/**`, Helm chart, Terraform | Service/môi trường liên quan hoặc toàn bộ release tùy phạm vi |
| Documentation | `docs/**`, README riêng | Docs checks; có thể không cần build ứng dụng |

Với file gốc có tác động toàn cục, dùng một nhóm `global` khiến detector chạy full validation. Chỉ thu hẹp phạm vi khi có bằng chứng rằng thay đổi không ảnh hưởng module khác.

## 11. Tích hợp kết quả affected modules vào pipeline

Danh sách module ảnh hưởng nên trở thành một output có thể kiểm tra và truy vết. Ví dụ `affected-modules.json`:

```json
{
  "baseSha": "0123456789abcdef0123456789abcdef01234567",
  "headSha": "89abcdef0123456789abcdef0123456789abcdef",
  "mode": "selective",
  "directlyChanged": ["contracts"],
  "affected": ["contracts", "orders", "payments", "storefront"],
  "reason": "reverse-dependency-closure"
}
```

Metadata giúp reviewer và hệ thống audit biết detector đã so sánh commit nào, module nào thay đổi trực tiếp và vì sao consumer được thêm vào. Nếu `mode` là `full`, cần ghi lý do như `unknown-path`, `missing-base` hoặc `manifest-error`.

### Giữ artifact gắn với đúng commit

Detector và child pipeline cần dùng cùng commit/ref. Hãy ghi `CI_COMMIT_SHA`, base SHA và pipeline ID vào metadata; child pipeline parent-child chạy trên cùng ref/commit của parent. Không tải danh sách affected modules từ một pipeline cũ chỉ vì tên artifact giống nhau.

Nếu một job cần artifact từ parent, dùng cơ chế truyền artifact phù hợp như `needs:pipeline:job` với pipeline ID và job producer. Không giả định child pipeline tự kế thừa workspace của parent.

## 12. Bảo mật và độ tin cậy của change detector

Change detector quyết định job nào được chạy, vì vậy lỗi trong detector có thể bỏ qua kiểm thử quan trọng. Một số nguyên tắc:

1. Manifest module/dependency phải được review như code và có test cho logic closure.
2. Không cho input từ commit/MR chèn lệnh shell hoặc YAML tùy ý vào generator.
3. Escape tên module và đường dẫn khi sinh YAML; chỉ cho phép module nằm trong manifest đã kiểm soát.
4. Nếu không parse được diff hoặc manifest, chạy full validation.
5. Không để pipeline untrusted ghi artifact/cache mà pipeline protected sử dụng như dữ liệu tin cậy.
6. Không cấp secrets production cho detector hoặc child test không cần chúng.
7. Ghi metadata về base/head SHA và affected set để có thể điều tra khi test bị bỏ sót.
8. Giới hạn runner và network access theo loại job.

Một detector chỉ giảm job khi xác định được phạm vi bằng dữ liệu đáng tin cậy. Nếu detector thất bại, chạy thêm test có thể tốn thời gian nhưng giữ quality gate; bỏ qua module khi không rõ phạm vi có thể đưa lỗi vào nhánh chính.

## 13. Chẩn đoán khi chọn sai phạm vi module

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Module không chạy dù file đã thay đổi | Path glob sai, file nằm ngoài ownership map hoặc base SHA không đúng | Kiểm tra diff paths, rule và mapping module |
| Quá nhiều module chạy | Glob quá rộng, root file được coi là global hoặc dependency graph có cạnh dư | Kiểm tra ownership và reverse dependency closure |
| Shared library đổi nhưng consumer không chạy | Manifest thiếu dependency hoặc duyệt sai chiều đồ thị | Kiểm tra cạnh `consumer -> dependency` và duyệt đồ thị ngược |
| MR pipeline chạy tất cả module | Không có compare base phù hợp hoặc branch mới | Kiểm tra MR diff base và `rules:changes` context |
| Schedule pipeline không chạy module cần thiết | `rules:changes` không có push diff để so sánh | Dùng `compare_to` với ref baseline rõ ràng |
| Rename chỉ chạy module mới | Detector chỉ lấy new path và bỏ qua old path | Lấy cả old/new path của rename |
| Xóa file không kích hoạt module | Diff filter bỏ `D` hoặc logic chỉ xử lý file tồn tại | Xử lý deleted paths trong affected mapping |
| Child pipeline rỗng | Generator sinh YAML không có job hoặc rules loại tất cả job | Validate generated config và dùng full fallback khi cần |
| Matrix tạo quá nhiều job | Nhiều chiều matrix nhân chéo | Giới hạn chiều, module và tổ hợp có ý nghĩa |
| Job dùng sai artifact | Artifact từ pipeline/ref khác hoặc không gắn commit metadata | Đối chiếu pipeline ID, base/head SHA và producer job |

Quy trình điều tra:

1. Xác nhận pipeline source, ref, commit và mốc base đang dùng.
2. Xem danh sách changed paths, bao gồm rename/delete.
3. Xác nhận ownership mapping tạo ra các module trực tiếp nào.
4. Kiểm tra manifest dependency và reverse closure.
5. Đọc `affected-modules.json` hoặc generated child YAML.
6. Kiểm tra trigger jobs, child pipeline graph và matrix instances.
7. Xác nhận job đã chạy dùng đúng artifact của commit hiện tại.

## 14. Lộ trình triển khai theo quy mô repository

| Quy mô/tình huống | Cách tiếp cận phù hợp | Khi cần nâng cấp |
| --- | --- | --- |
| Vài module, đường dẫn ổn định | `rules:changes` trên job/trigger tĩnh | Khi mapping lặp lại hoặc dependency phức tạp |
| Nhiều module nhưng ít phụ thuộc | Manifest ownership + detector theo path | Khi cần mở rộng sang consumer bắc cầu |
| Monorepo có nhiều shared libraries | Dependency graph và reverse closure | Khi số module thay đổi động hoặc YAML tĩnh quá lớn |
| Hàng chục/hàng trăm module | Dynamic child pipeline sinh job theo affected set | Khi cần tối ưu thêm matrix, concurrency và caching |
| Nhiều runtime/OS/architecture | `parallel:matrix` cho các module được chọn | Khi matrix tạo quá nhiều tổ hợp hoặc runner không đủ năng lực |
| Pipeline release/audit nghiêm ngặt | Full validation theo lịch/tag và metadata provenance | Khi cần policy, approval và attestation chuyên sâu |

Không nhất thiết bắt đầu bằng hệ thống dependency graph phức tạp. Có thể bắt đầu với mapping đường dẫn và `rules:changes`, sau đó bổ sung manifest và dynamic child pipeline khi repository phát triển. Điều quan trọng là giữ fallback an toàn và kiểm chứng mapping thường xuyên.

## 15. Checklist thiết kế affected-module pipeline

- Mỗi module có ownership path rõ ràng.
- Shared files, root config và tooling có policy ảnh hưởng cụ thể.
- Detector dùng base/head SHA phù hợp với pipeline source.
- Rename và delete được tính vào tập đường dẫn thay đổi.
- Dependency graph mô tả đúng chiều và tính cả consumer bắc cầu khi cần.
- Không nhận diện được path, base hoặc manifest thì chạy full validation.
- `rules:changes` dùng cho mapping tĩnh; không giả định nó hiểu dependency graph.
- Dynamic child pipeline được dùng khi affected set được tính sau khi pipeline bắt đầu.
- `parallel:matrix` dùng để kiểm tra biến thể, không thay thế change detection.
- Matrix được giới hạn theo module, runtime và năng lực runner.
- Artifact và metadata gắn với đúng commit/pipeline.
- Secrets, cache và runner được phân tách theo mức độ tin cậy.
- Có báo cáo giải thích module nào chạy và lý do chọn.

Xác định phạm vi module bị ảnh hưởng là bước nối giữa thay đổi trong Git và công việc CI cần thực hiện. Khi kết hợp ownership mapping, dependency graph, `rules:changes`, dynamic child pipeline và matrix có kiểm soát, monorepo có thể chạy ít job hơn mà vẫn giữ đủ kiểm thử cho các thành phần bị tác động trực tiếp và gián tiếp.
