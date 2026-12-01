# Phân chia cấu hình theo dịch vụ hoặc nhóm module

Trong một monorepo, nhiều dịch vụ và module cùng nằm trong một repository. Ví dụ, một sản phẩm có thể chứa API, giao diện web, worker xử lý nền, thư viện dùng chung và công cụ triển khai. Nếu đặt toàn bộ job vào một file `.gitlab-ci.yml`, file này nhanh chóng dài, khó review và khó xác định job nào thuộc dịch vụ nào. Nếu mỗi dịch vụ có cấu hình riêng nhưng pipeline gốc không biết cách kết nối, nhóm lại phải duy trì nhiều quy trình rời rạc.

GitLab CI/CD cho phép chia cấu hình thành nhiều file YAML và nạp chúng bằng `include`. Có thể kết hợp `include:rules:changes` để chỉ nạp cấu hình của dịch vụ có file thay đổi. Khi cần tách cả vòng đời thực thi thành các pipeline độc lập, có thể dùng parent-child pipelines.

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Bài này tập trung vào cách tổ chức cấu hình theo dịch vụ hoặc nhóm module, chọn đúng cơ chế phân chia và giữ các dependency dùng chung được kiểm tra đầy đủ.

## 1. Vì sao nên chia cấu hình theo dịch vụ hoặc module?

Giả sử một monorepo có cấu trúc:

~~~text
product/
├── .gitlab-ci.yml
├── ci/
│   ├── shared/
│   │   ├── defaults.yml
│   │   └── templates.yml
│   └── services/
│       ├── api.yml
│       ├── web.yml
│       └── worker.yml
├── services/
│   ├── api/
│   ├── web/
│   └── worker/
├── libs/
│   ├── contracts/
│   └── ui-kit/
└── docs/
~~~

Mỗi dịch vụ có quy trình riêng:

- API dùng Java và Gradle.
- Web dùng Node.js và npm.
- Worker dùng Python.
- Các dịch vụ dùng chung contract hoặc thư viện UI.
- Tất cả dùng chung một số quy tắc về artifact, bảo mật và quy ước pipeline.

Nếu mọi job nằm trong một file, nhóm phải quản lý nhiều loại image, cache, script và rules trong cùng một vùng cấu hình. Việc đổi cách build API có thể khiến người review khó nhận ra phần nào ảnh hưởng đến web hoặc worker.

Chia cấu hình theo dịch vụ mang lại các lợi ích:

1. **Ranh giới rõ ràng:** mỗi file mô tả job và dependency của một dịch vụ hoặc module.
2. **Review dễ hơn:** thay đổi trong `services/api` thường đi cùng `ci/services/api.yml`.
3. **Tái sử dụng:** template chung nằm trong `ci/shared/`, tránh sao chép cấu hình.
4. **Chạy có chọn lọc:** thay đổi ở một dịch vụ không cần nạp job của tất cả dịch vụ khác.
5. **Mở rộng có kiểm soát:** thêm dịch vụ mới bằng cách thêm một file cấu hình và khai báo quan hệ dependency.

Việc chia file không tự động giảm số job hoặc thời gian pipeline. Muốn giảm công việc không liên quan, cần kết hợp cách tổ chức file với điều kiện nạp cấu hình hoặc điều kiện tạo job.

## 2. Hai cách phân chia: include hay child pipeline?

Có hai mức độ tách biệt chính.

| Tiêu chí | Nhiều file bằng `include` | Parent-child pipeline |
| --- | --- | --- |
| Kết quả | Các file được hợp nhất thành một pipeline | Mỗi child là một pipeline riêng trong cùng project |
| Stage và DAG | Dùng chung stage list và pipeline graph | Mỗi child có stage list và graph riêng |
| Điều phối | Job từ nhiều file có thể dùng `needs` trực tiếp nếu dependency hợp lệ | Dùng trigger job và cơ chế downstream pipeline |
| Phù hợp | Monorepo cần chia file để dễ bảo trì nhưng vẫn muốn một pipeline chung | Dịch vụ cần pipeline độc lập, graph riêng hoặc cấu hình được tạo động |
| Trạng thái | Một pipeline tổng | Parent có thể phản ánh trạng thái child nếu cấu hình strategy phù hợp |
| Độ phức tạp | Thấp hơn | Cao hơn, cần quản lý pipeline hierarchy và cách truyền dữ liệu |

Hãy bắt đầu bằng `include` nếu mục tiêu chính là chia cấu hình thành file theo dịch vụ hoặc module. Dùng child pipeline khi dịch vụ cần ranh giới thực thi rõ ràng, nhiều stage độc lập hoặc parent pipeline cần kích hoạt nhiều quy trình riêng.

Có thể kết hợp hai cách: một child pipeline cho API vẫn có thể dùng nhiều file `include` để chia cấu hình nội bộ của API.

## 3. include nạp và hợp nhất cấu hình như thế nào?

Keyword `include` nạp cấu hình YAML từ file khác. Với `include:local`, file nằm trong cùng repository và cùng branch với file cấu hình chứa câu lệnh include.

Ví dụ:

~~~yaml
include:
  - local: '/ci/shared/defaults.yml'
  - local: '/ci/services/api.yml'
  - local: '/ci/services/web.yml'
~~~

GitLab đọc các file include, hợp nhất chúng theo thứ tự khai báo, rồi hợp nhất cấu hình trong file `.gitlab-ci.yml` gốc. Các file include được xử lý trước file gốc, bất kể vị trí của keyword `include` trong YAML.

Cách merge có một số hệ quả quan trọng:

- Các map/hash được deep merge ở nhiều cấp.
- Nếu cùng một khóa có giá trị map ở cả hai phía, GitLab tiếp tục merge map.
- Nếu giá trị trùng khóa là scalar hoặc array, giá trị được merge sau sẽ thay thế giá trị trước.
- File `.gitlab-ci.yml` gốc được merge sau các file include, nên có thể override cấu hình đã include.

Ví dụ, file dùng chung khai báo:

~~~yaml
variables:
  LOG_LEVEL: "info"
  API_TIMEOUT: "30"

api:test:
  stage: test
  script:
    - ./scripts/test-api.sh
~~~

File gốc có thể ghi đè một biến:

~~~yaml
include:
  - local: '/ci/services/api.yml'

variables:
  LOG_LEVEL: "debug"
~~~

Sau khi merge, `LOG_LEVEL` có giá trị `debug`, còn `API_TIMEOUT` vẫn giữ giá trị `30`.

### Tránh trùng tên job giữa các dịch vụ

Các file include không tạo namespace riêng. Nếu `api.yml` và `web.yml` cùng khai báo job tên `test`, GitLab xem đó là cùng một job và merge các thuộc tính theo quy tắc cấu hình. Điều này có thể tạo ra script, rules hoặc artifact ngoài dự kiến.

Đặt tên job có tiền tố dịch vụ:

~~~yaml
api:test:
  stage: test
  script:
    - ./scripts/test-api.sh

web:test:
  stage: test
  script:
    - ./scripts/test-web.sh
~~~

Giữ các keyword global như `stages`, `workflow` và các biến toàn pipeline ở một nơi có chủ sở hữu rõ ràng, thường là file gốc hoặc file common được thiết kế riêng. Đặc biệt, không chia nhỏ danh sách `stages` thành nhiều array trong các file include rồi kỳ vọng GitLab tự nối chúng; array có thể bị thay thế trong quá trình merge.

## 4. Thiết kế thư mục cấu hình theo dịch vụ

Một cấu trúc có thể mở rộng:

~~~text
.gitlab-ci.yml
ci/
├── shared/
│   ├── defaults.yml
│   ├── java.yml
│   ├── node.yml
│   └── security.yml
└── services/
    ├── api.yml
    ├── web.yml
    └── worker.yml
services/
├── api/
├── web/
└── worker/
libs/
├── contracts/
└── ui-kit/
~~~

Vai trò của từng vùng:

| Vùng | Nội dung nên đặt |
| --- | --- |
| `.gitlab-ci.yml` | `workflow`, thứ tự stage, danh sách include và chính sách pipeline cấp repository |
| `ci/shared/` | Hidden jobs, default image, cache, script chuẩn bị môi trường và cấu hình bảo mật dùng chung |
| `ci/services/api.yml` | Job lint, test, build, package và deploy của API |
| `ci/services/web.yml` | Job lint, test, build asset và package của web |
| `ci/services/worker.yml` | Job kiểm thử và đóng gói worker |
| `services/` | Mã nguồn và tài nguyên của từng dịch vụ |
| `libs/` | Thư viện dùng chung; thay đổi ở đây có thể kích hoạt nhiều dịch vụ phụ thuộc |

Không bắt buộc cấu trúc phải có đủ mọi thư mục. Hãy tổ chức theo ranh giới module thực tế và dependency của repository. Một thư viện dùng chung có thể được quản lý bởi một nhóm riêng, nhưng pipeline của các dịch vụ tiêu thụ thư viện đó vẫn phải kiểm tra khi thư viện thay đổi.

## 5. Dùng file dùng chung cho defaults và templates

File shared có thể khai báo cấu hình nền để các file dịch vụ kế thừa bằng `extends`, hoặc cung cấp các biến và script dùng chung.

Ví dụ `ci/shared/defaults.yml`:

~~~yaml
variables:
  GIT_DEPTH: "20"

.java_job:
  image: eclipse-temurin:21-jdk
  before_script:
    - java -version
    - ./gradlew --version
  cache:
    key:
      files:
        - gradle/wrapper/gradle-wrapper.properties
    paths:
      - .gradle/wrapper/
      - .gradle/caches/

.node_job:
  image: node:22
  before_script:
    - node --version
  cache:
    key:
      files:
        - services/web/package-lock.json
    paths:
      - .npm/
~~~

File dịch vụ API có thể kế thừa template Java:

~~~yaml
api:test:
  extends: .java_job
  stage: test
  script:
    - ./gradlew :services:api:test

api:package:
  extends: .java_job
  stage: package
  script:
    - ./gradlew :services:api:bootJar
  artifacts:
    paths:
      - services/api/build/libs/*.jar
    expire_in: 1 week
~~~

File dịch vụ web có thể kế thừa template Node:

~~~yaml
web:test:
  extends: .node_job
  stage: test
  script:
    - npm ci --prefix services/web --cache .npm
    - npm --prefix services/web test

web:build:
  extends: .node_job
  stage: package
  script:
    - npm ci --prefix services/web --cache .npm
    - npm --prefix services/web run build
  artifacts:
    paths:
      - services/web/dist/
    expire_in: 1 week
~~~

Các ví dụ giả định Gradle root project có module `:services:api` và web có package.json trong `services/web`. Hãy điều chỉnh task và đường dẫn theo build tool thực tế của repository.

### Chọn nội dung nào là global, nội dung nào là template?

- Dùng `default` cho giá trị mặc định thực sự phù hợp với hầu hết job.
- Dùng hidden job và `extends` cho nhóm job có cùng image, cache hoặc before_script.
- Dùng `!reference` khi cần lấy riêng một keyword hoặc đoạn array từ section khác.
- Dùng CI/CD inputs khi template cần tham số có kiểu và giá trị do bên gọi cung cấp.
- Để logic riêng của dịch vụ trong file dịch vụ đó.

Không đặt mọi thứ vào một template tổng quát với hàng chục biến điều khiển. Template quá nhiều nhánh điều kiện thường khó hiểu hơn các template nhỏ theo runtime hoặc vai trò.

## 6. Chỉ include cấu hình dịch vụ khi file liên quan thay đổi

Trong monorepo, GitLab có thể dùng `include:rules` để chỉ nạp một file cấu hình khi có điều kiện phù hợp. Các subkey được hỗ trợ gồm `rules:if`, `rules:exists` và `rules:changes`.

Ví dụ file gốc:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never

stages:
  - validate
  - test
  - package
  - deploy

include:
  - local: '/ci/shared/defaults.yml'

  - local: '/ci/services/api.yml'
    rules:
      - if: '$CI_COMMIT_TAG'
      - if: '$CI_PIPELINE_SOURCE == "schedule"'
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        changes:
          paths:
            - 'services/api/**/*'
            - 'libs/contracts/**/*'
            - 'ci/services/api.yml'
            - 'ci/shared/**/*'
            - 'settings.gradle'
            - 'settings.gradle.kts'
            - 'build.gradle'
            - 'build.gradle.kts'
            - 'gradle.properties'
            - 'gradle/**/*'
      - if: '$CI_PIPELINE_SOURCE == "push"'
        changes:
          paths:
            - 'services/api/**/*'
            - 'libs/contracts/**/*'
            - 'ci/services/api.yml'
            - 'ci/shared/**/*'
            - 'settings.gradle'
            - 'settings.gradle.kts'
            - 'build.gradle'
            - 'build.gradle.kts'
            - 'gradle.properties'
            - 'gradle/**/*'

  - local: '/ci/services/web.yml'
    rules:
      - if: '$CI_COMMIT_TAG'
      - if: '$CI_PIPELINE_SOURCE == "schedule"'
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        changes:
          paths:
            - 'services/web/**/*'
            - 'libs/ui-kit/**/*'
            - 'ci/services/web.yml'
            - 'ci/shared/**/*'
            - 'package-lock.json'
      - if: '$CI_PIPELINE_SOURCE == "push"'
        changes:
          paths:
            - 'services/web/**/*'
            - 'libs/ui-kit/**/*'
            - 'ci/services/web.yml'
            - 'ci/shared/**/*'
            - 'package-lock.json'
~~~

Cách hoạt động:

- File shared luôn được include.
- Cấu hình API được nạp nếu tag pipeline hoặc scheduled pipeline chạy, hoặc nếu merge request/push có thay đổi thuộc API hay dependency của API.
- Cấu hình web được nạp theo nguyên tắc tương tự.
- Khi tag hoặc schedule, ví dụ trên cố ý nạp tất cả cấu hình dịch vụ để chạy kiểm tra đầy đủ.
- Với merge request và push trên branch đã có lịch sử, chỉ cấu hình của dịch vụ có path khớp được nạp. Trên branch mới, `rules:changes` có thể trả về true cho mọi service include vì chưa có push diff để so sánh; xem phần giới hạn bên dưới.

Trong mỗi service file, các job vẫn có thể dùng `rules` riêng để giới hạn deploy, ví dụ chỉ deploy từ nhánh mặc định. Điều kiện include quyết định dịch vụ nào xuất hiện trong pipeline; điều kiện job quyết định từng công việc của dịch vụ đó chạy khi nào.

### Vì sao phải đưa thư viện dùng chung vào path list?

Nếu API phụ thuộc `libs/contracts`, thay đổi ở thư viện này có thể làm API không biên dịch hoặc test được. Nếu path list chỉ chứa `services/api/**/*`, pipeline API sẽ bị bỏ qua dù đầu vào của API đã thay đổi.

Với mỗi dịch vụ, lập bản đồ dependency:

| Dịch vụ | Path của dịch vụ | Dependency có thể kích hoạt lại |
| --- | --- | --- |
| API | `services/api/**/*` | `libs/contracts/**/*`, Gradle root files, Java templates |
| Web | `services/web/**/*` | `libs/ui-kit/**/*`, root lockfile, Node templates |
| Worker | `services/worker/**/*` | `libs/contracts/**/*`, Python shared package, shared CI scripts |

Đưa cả file cấu hình dịch vụ vào path list để thay đổi riêng `ci/services/api.yml` cũng tạo pipeline kiểm tra cấu hình mới. Nếu có file build root ảnh hưởng nhiều dịch vụ, thêm file đó vào path list của tất cả dịch vụ bị ảnh hưởng.

## 7. Hiểu đúng rules:changes và giới hạn của path filtering

`rules:changes` kiểm tra file thay đổi và trả về true nếu **ít nhất một** đường dẫn khớp. Đây là phép OR, không phải yêu cầu mọi path cùng thay đổi.

Một số quy tắc cần nhớ:

- Dùng đường dẫn tương đối từ repository root.
- Không thêm `./`, dấu gạch chéo kép hoặc đường dẫn shell tương đối.
- Có thể dùng `*` và `**` để khớp file hoặc thư mục con.
- Pattern bắt đầu bằng `*` nên đặt trong dấu nháy kép.
- Mỗi `rules:changes` hỗ trợ tối đa 50 path/pattern.
- Sau 50.000 lần kiểm tra, các pattern glob được xem là khớp để bảo đảm hiệu năng.
- Trên pipeline nhánh mới hoặc pipeline không gắn với Git push event như tag, schedule và manual, `rules:changes` có thể luôn trả về true nếu không chỉ định `compare_to`.

Trong ví dụ ở phần trước, schedule và tag được xử lý rõ ràng bằng rule riêng để nạp toàn bộ service configs. Điều này tránh phụ thuộc vào hành vi mặc định của `changes` đối với pipeline không phải push.

Nếu cần chạy một pipeline web/manual chỉ cho các file thay đổi, hãy thiết kế điều kiện `include:rules` và ref so sánh phù hợp. Không giả định một rule path-based được viết cho merge request/push sẽ tự hoạt động như mong muốn trên schedule hoặc pipeline thủ công.

### Kết hợp if và changes

Khi cùng đặt `if` và `changes` trong một rule, cả hai điều kiện phải đúng:

~~~yaml
include:
  - local: '/ci/services/api.yml'
    rules:
      - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        changes:
          paths:
            - 'services/api/**/*'
            - 'libs/contracts/**/*'
~~~

Rule trên chỉ include cấu hình API khi pipeline là merge request pipeline **và** có ít nhất một path khớp. Các rule khác trong cùng danh sách được xét theo thứ tự; rule đầu tiên khớp quyết định kết quả.

Không dùng path filtering làm ranh giới bảo mật hoặc điều kiện duy nhất để bảo vệ release. Một file path không thay thế protected branches, protected environments, approvals hay quyền Runner.

## 8. Ví dụ đầy đủ: một pipeline chung cho API và web

Với cấu trúc include, các job từ API và web được hợp nhất thành một pipeline. File gốc định nghĩa stage một lần:

~~~yaml
stages:
  - validate
  - test
  - package
  - deploy
~~~

File `ci/services/api.yml`:

~~~yaml
api:validate:
  extends: .java_job
  stage: validate
  script:
    - ./gradlew :services:api:check

api:package:
  extends: .java_job
  stage: package
  script:
    - ./gradlew :services:api:bootJar
  artifacts:
    paths:
      - services/api/build/libs/*.jar
    expire_in: 7 days

api:deploy-staging:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  needs:
    - job: api:package
      artifacts: true
  script:
    - ./scripts/deploy-api.sh services/api/build/libs/
~~~

Task `bootJar` thường được cung cấp bởi Spring Boot Gradle plugin. Với ứng dụng Java không dùng Spring Boot, thay bằng task `jar` hoặc task đóng gói thực tế của module.

File `ci/services/web.yml`:

~~~yaml
web:validate:
  extends: .node_job
  stage: validate
  script:
    - npm ci --prefix services/web --cache .npm
    - npm --prefix services/web run lint

web:test:
  extends: .node_job
  stage: test
  script:
    - npm ci --prefix services/web --cache .npm
    - npm --prefix services/web test

web:package:
  extends: .node_job
  stage: package
  script:
    - npm ci --prefix services/web --cache .npm
    - npm --prefix services/web run build
  artifacts:
    paths:
      - services/web/dist/
    expire_in: 7 days

web:deploy-staging:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  needs:
    - job: web:package
      artifacts: true
  script:
    - ./scripts/deploy-web.sh services/web/dist/
~~~

Nếu chỉ API thay đổi, file API được include và các job API xuất hiện. Nếu chỉ web thay đổi, các job web xuất hiện. Nếu thư viện dùng chung thay đổi, cả hai file cấu hình được include theo dependency map.

Các job API và web dùng chung stage list nhưng có thể chạy song song trong cùng stage nếu không có dependency chặn. Job deploy chỉ xuất hiện trên nhánh mặc định và chỉ tải artifact từ job package tương ứng.

Ví dụ dùng script triển khai minh họa; project thực tế cần cấu hình môi trường, credential và approval phù hợp. Không để các job deploy production chạy trong mọi pipeline merge request.

## 9. Khi nào nên dùng parent-child pipeline?

Nếu muốn mỗi dịch vụ có pipeline graph riêng, có thể dùng parent-child pipeline. Parent pipeline có một trigger job cho từng dịch vụ. Khi path thay đổi, trigger tương ứng tạo child pipeline trong cùng project, ref và commit SHA.

Ví dụ file gốc:

~~~yaml
stages:
  - fanout

api_pipeline:
  stage: fanout
  trigger:
    include:
      - local: '/services/api/.gitlab-ci.yml'
    strategy: mirror
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - 'services/api/**/*'
          - 'libs/contracts/**/*'
          - 'services/api/.gitlab-ci.yml'
    - if: '$CI_PIPELINE_SOURCE == "push"'
      changes:
        paths:
          - 'services/api/**/*'
          - 'libs/contracts/**/*'
          - 'services/api/.gitlab-ci.yml'

web_pipeline:
  stage: fanout
  trigger:
    include:
      - local: '/services/web/.gitlab-ci.yml'
    strategy: mirror
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - 'services/web/**/*'
          - 'libs/ui-kit/**/*'
          - 'services/web/.gitlab-ci.yml'
    - if: '$CI_PIPELINE_SOURCE == "push"'
      changes:
        paths:
          - 'services/web/**/*'
          - 'libs/ui-kit/**/*'
          - 'services/web/.gitlab-ci.yml'
~~~

Child pipeline của API có thể tự định nghĩa stage riêng:

~~~yaml
stages:
  - validate
  - test
  - package

api:validate:
  stage: validate
  script:
    - ./gradlew :services:api:check

api:test:
  stage: test
  script:
    - ./gradlew :services:api:test

api:package:
  stage: package
  script:
    - ./gradlew :services:api:bootJar
  artifacts:
    paths:
      - services/api/build/libs/*.jar
~~~

Với `strategy: mirror`, trigger job phản ánh trạng thái của downstream pipeline. Nếu bỏ strategy, trigger job có thể thành công ngay sau khi tạo child pipeline mà không chờ toàn bộ job con hoàn tất; parent pipeline khi đó không phản ánh đầy đủ kết quả kiểm thử của dịch vụ.

Trigger job không dùng Runner. GitLab tạo child pipeline dựa trên file cấu hình được chỉ định. Nếu trigger job ở trạng thái pending quá lâu, kiểm tra khả năng GitLab tạo pipeline, quyền truy cập file include và cấu hình child.

### CI_PIPELINE_SOURCE trong child pipeline

Trong child pipeline, `CI_PIPELINE_SOURCE` có giá trị `parent_pipeline`, không phải `merge_request_event`. Vì vậy, nếu child được tạo từ merge request pipeline, không dùng điều kiện sau trong child:

~~~yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

Thay vào đó, có thể dùng:

~~~yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
~~~

Hoặc nếu job chỉ chạy khi parent pipeline có merge request context:

~~~yaml
rules:
  - if: '$CI_MERGE_REQUEST_ID'
~~~

Các biến `CI_MERGE_REQUEST_*` từ parent merge request pipeline được chuyển tới child pipeline. Điều này cho phép child biết mình được kích hoạt từ một merge request, dù `CI_PIPELINE_SOURCE` đã đổi thành `parent_pipeline`.

Parent-child pipeline có thể lồng tối đa hai cấp child. Một parent có thể tạo nhiều child pipeline ở cùng cấp. Nếu hệ thống cần nhiều tầng hơn hoặc cần pipeline ở project khác, xem xét kiến trúc downstream pipeline phù hợp.

## 10. Chia theo module hay theo dịch vụ?

Không phải mọi thư mục đều cần pipeline riêng. Chọn ranh giới theo cách build, kiểm thử, phát hành và sở hữu mã nguồn.

| Ranh giới | Khi phù hợp | Ví dụ |
| --- | --- | --- |
| Theo dịch vụ | Dịch vụ có build, test, artifact và deploy độc lập | API, web, worker |
| Theo nhóm module | Nhiều module cùng runtime hoặc cùng lifecycle | Các module Gradle trong một backend |
| Theo thư viện dùng chung | Thư viện có kiểm thử và phát hành riêng | contracts, UI kit, shared SDK |
| Theo nền tảng | Cùng mã nguồn nhưng build cho nhiều runtime/OS | Linux package, Windows package, mobile targets |
| Theo môi trường | Quy trình deploy khác nhau | staging, production |

Nếu nhiều module luôn được build và release cùng nhau, có thể gom chúng vào một file cấu hình nhóm thay vì tạo nhiều pipeline nhỏ. Nếu một module được nhiều dịch vụ sử dụng, đưa nó vào dependency map và chạy kiểm thử các consumer có liên quan khi module thay đổi.

Không tách pipeline theo từng thư mục một cách máy móc. Quá nhiều child pipeline nhỏ có thể làm pipeline graph phức tạp, tăng thời gian khởi tạo và khiến việc theo dõi kết quả khó hơn.

## 11. Khi nào cần dynamic child pipeline?

Với số dịch vụ nhỏ và cấu trúc ổn định, cấu hình include hoặc child pipeline tĩnh thường dễ review và dự đoán hơn.

Dynamic child pipeline hữu ích khi danh sách module cần build được xác định lúc pipeline chạy, ví dụ:

- Một công cụ phân tích dependency graph và tìm các module bị ảnh hưởng.
- Danh sách kiến trúc hoặc target được tạo từ manifest.
- Số lượng package cần build thay đổi theo cấu hình sản phẩm.
- Cần tạo matrix job từ dữ liệu đầu vào thay vì viết tay từng job.

Luồng cơ bản:

1. Job phân tích repository hoặc dependency graph.
2. Job sinh file YAML chứa cấu hình child pipeline.
3. Job lưu YAML đó thành artifact.
4. Trigger job dùng `trigger:include:artifact` để nạp YAML đã sinh.
5. GitLab tạo child pipeline từ cấu hình trong artifact.

Ví dụ khung:

~~~yaml
generate_service_pipeline:
  stage: validate
  script:
    - ./scripts/generate-ci-config.sh > generated-services.yml
  artifacts:
    paths:
      - generated-services.yml

run_generated_services:
  stage: test
  trigger:
    include:
      - artifact: generated-services.yml
        job: generate_service_pipeline
    strategy: mirror
~~~

Script sinh YAML phải tạo cấu hình hợp lệ và chỉ đưa vào những module đã được xác định. Artifact YAML phải nằm trong giới hạn instance. Trong cấu hình dynamic child pipeline, không thể dùng CI/CD variables trong phần `include`; hãy thiết kế cấu hình sinh ra theo các giới hạn đó.

Không dùng dynamic child pipeline chỉ để tránh viết vài dòng include. Nó phù hợp khi tập job thực sự phụ thuộc dữ liệu được tính trong runtime.

## 12. Quản lý dependency giữa các dịch vụ và file cấu hình

Chia file theo dịch vụ chỉ chính xác khi nhóm hiểu dependency giữa chúng. Một thay đổi ở thư viện hoặc cấu hình gốc có thể ảnh hưởng nhiều dịch vụ cùng lúc.

Nên lập dependency map ở cấp repository:

~~~text
libs/contracts
   ├── services/api
   └── services/worker

libs/ui-kit
   └── services/web

ci/shared/defaults.yml
   ├── services/api
   ├── services/web
   └── services/worker
~~~

Từ dependency map, xây dựng path list cho từng dịch vụ. Ví dụ, thay đổi `libs/contracts` phải kích hoạt cả API và worker; thay đổi `libs/ui-kit` chỉ cần kích hoạt web nếu không có consumer khác.

Với build tool có dependency graph, có thể dùng công cụ build để xác định module bị ảnh hưởng. Tuy nhiên, path filtering của GitLab chỉ nhìn thấy file thay đổi và pattern được cấu hình; nó không tự hiểu dependency graph của Maven, Gradle, npm hoặc Bazel.

Khi dependency phức tạp, cân nhắc:

- Một script kiểm tra dependency graph và tạo child pipeline động.
- Một job chung chạy kiểm thử thư viện, sau đó kích hoạt các consumer liên quan.
- Chạy full pipeline trong những trường hợp thay đổi ở build root, lockfile hoặc dependency catalog.
- Giữ một lịch chạy full validation định kỳ để phát hiện path map bị thiếu.

## 13. Giới hạn và quy tắc vận hành của include

Một số điểm kỹ thuật cần tính đến khi chia nhiều file:

**Đường dẫn include**

- `include:local` dùng đường dẫn từ root repository, bắt đầu bằng `/` hoặc dạng ngắn.
- File phải có đuôi `.yml` hoặc `.yaml`.
- File local phải ở cùng branch với file cấu hình đang include.
- Có thể dùng wildcard `*` và `**`, nhưng chỉ dùng khi tất cả file được khớp đều thực sự cần nạp.

**Thứ tự và snapshot**

- GitLab resolve include khi pipeline được tạo và lưu snapshot cấu hình cho pipeline đó.
- Retry một job dùng cấu hình đã resolve lúc pipeline được tạo.
- Nếu file include thay đổi, cần tạo pipeline mới để dùng cấu hình mới.

**Giới hạn số lượng**

- Mặc định tối đa 150 file include trong một pipeline, tính cả include lồng nhau.
- GitLab Self-Managed có thể điều chỉnh giới hạn này.
- Tránh include vòng lặp, ví dụ file A include B rồi B include lại A.

**Giới hạn biến**

- Include được resolve trước khi job chạy, nên không thể dùng biến được tạo trong script của job để quyết định file include.
- Chỉ một số loại predefined variables và CI/CD variables được hỗ trợ trong include.
- Không dùng biến job hoặc biến trong global `variables` để dựng đường dẫn include tùy ý.

Các quy tắc này cũng là lý do nên giữ file gốc dễ đọc, danh sách include rõ ràng và hạn chế cấu trúc include lồng nhau quá sâu.

## 14. Những lỗi thường gặp khi chia cấu hình

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Job của dịch vụ không xuất hiện | Path list thiếu thư mục, file shared hoặc file cấu hình dịch vụ | So sánh dependency map với `rules:changes`; thêm các path thực sự ảnh hưởng dịch vụ. |
| Mọi dịch vụ đều chạy khi chỉ sửa một service | Cấu hình service được include vô điều kiện hoặc rule path quá rộng | Dùng `include:rules:changes` và thu hẹp path list. |
| Schedule/tag pipeline thiếu job | Dựa vào `rules:changes` mà không xử lý pipeline không có push event | Thêm rule rõ ràng cho schedule/tag hoặc dùng `compare_to` khi phù hợp. |
| Pipeline trống sau khi include bị bỏ qua | Không có job nào luôn tồn tại và không path nào khớp | Bổ sung job kiểm tra repository hoặc cấu hình path cho các thay đổi hợp lệ; xác định chính sách cho docs-only changes. |
| Job API và web bị merge ngoài ý muốn | Hai file include khai báo cùng tên job | Đặt tên job có tiền tố dịch vụ và kiểm tra Full configuration. |
| Stage không tồn tại | File service dùng stage không được khai báo trong stage list cuối cùng | Quản lý `stages` ở một nơi và xác nhận tên stage của từng service. |
| Script hoặc rules bị ghi đè | Hai file định nghĩa cùng job hoặc cùng array keyword | Hiểu quy tắc merge; tránh trùng tên và để một file sở hữu array cần thiết. |
| Include local báo không tìm thấy file | Sai path, file chưa có trên branch hoặc sai vị trí file nested include | Dùng đường dẫn root-relative, kiểm tra cùng branch và nơi resolve include. |
| Child pipeline không phản ánh lỗi lên parent | Trigger job không dùng strategy phù hợp | Dùng `strategy: mirror` khi parent phải chờ và phản ánh trạng thái child. |
| Job trong child không chạy cho MR | Kiểm tra `CI_PIPELINE_SOURCE == "merge_request_event"` trong child | Dùng `parent_pipeline` hoặc `CI_MERGE_REQUEST_ID`. |
| Pipeline có quá nhiều include | Include lồng nhau hoặc wildcard nạp quá nhiều file | Giảm include, loại vòng lặp và tổ chức shared config theo tầng rõ ràng. |
| Thay đổi file include nhưng retry job vẫn dùng cấu hình cũ | Pipeline đang dùng snapshot cấu hình lúc tạo | Tạo pipeline mới để resolve lại include. |

Khi debug, dùng **CI Lint** và **Pipeline Editor > Full configuration** để xem cấu hình sau khi include và merge. Kiểm tra pipeline graph để xác nhận job nào được tạo, job nào bị loại bởi rules và dependency nào đang chặn.

## 15. Checklist thiết kế cấu hình theo dịch vụ hoặc module

- [ ] Đã xác định ranh giới dịch vụ/module theo lifecycle và ownership.
- [ ] File `.gitlab-ci.yml` gốc chỉ giữ workflow, stage list và điểm kết nối.
- [ ] File shared chỉ chứa default/template thực sự dùng chung.
- [ ] Mỗi dịch vụ có file cấu hình riêng với tên job không trùng dịch vụ khác.
- [ ] Các stage được quản lý thống nhất và tồn tại trong cấu hình cuối cùng.
- [ ] Đã chọn rõ dùng include chung hay parent-child pipeline.
- [ ] Nếu dùng `include`, đã hiểu thứ tự merge và hành vi thay thế array.
- [ ] Nếu dùng `include:rules:changes`, path list bao gồm mã nguồn, build file, config file và dependency dùng chung.
- [ ] Đã xử lý schedule, tag, branch mới và pipeline thủ công theo chính sách.
- [ ] Đã kiểm tra giới hạn 50 path/pattern và hành vi sau 50.000 checks.
- [ ] Đã có cách xử lý docs-only hoặc thay đổi không thuộc dịch vụ.
- [ ] Nếu dùng child pipeline, đã cấu hình `strategy: mirror` khi cần phản ánh trạng thái.
- [ ] Child pipeline dùng `parent_pipeline` hoặc `CI_MERGE_REQUEST_ID` để nhận diện ngữ cảnh MR.
- [ ] Không truyền secrets qua biến hoặc log theo cách không an toàn.
- [ ] Đã chạy CI Lint và xem Full configuration.
- [ ] Đã thử thay đổi riêng từng dịch vụ, thư viện dùng chung, file build root và file cấu hình CI.
- [ ] Có lịch full validation để phát hiện dependency path bị bỏ sót.

## 16. Tài liệu tham khảo

- [Use CI/CD configuration from other files](https://docs.gitlab.com/ci/yaml/includes/) — include nhiều file, include có điều kiện, merge cấu hình và include local.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — `include`, `rules:changes`, `workflow`, `trigger` và giới hạn cấu hình.
- [Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/) — parent-child pipeline, trigger, dynamic child pipeline và truyền ngữ cảnh.
- [Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — điều kiện tạo job, path filtering và tránh duplicate pipelines.
- [Pipeline editor](https://docs.gitlab.com/ci/pipeline_editor/) — xác thực cấu hình và xem Full configuration sau khi merge.

