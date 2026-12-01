# Cân bằng tốc độ phản hồi với mức bao phủ kiểm tra

Bài học thuộc chương **Monorepo và ma trận** của mô-đun DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong monorepo, một repository có thể chứa nhiều service, thư viện dùng chung, ứng dụng web, công cụ và cấu hình hạ tầng. Chạy toàn bộ test suite sau mỗi thay đổi giúp phát hiện lỗi xuyên thành phần nhưng có thể khiến pipeline kéo dài, làm chậm vòng phản hồi của developer. Chỉ chạy test cho thư mục vừa sửa thì nhanh hơn, nhưng có thể bỏ sót tác động gián tiếp tới service phụ thuộc vào thư viện đó.

Thiết kế pipeline hiệu quả cần cân bằng hai mục tiêu: đưa phản hồi đáng tin cậy tới developer sớm và giữ mức bao phủ đủ rộng trước khi hợp nhất hoặc phát hành. Cách làm thực tế là phân tầng kiểm tra, xác định phạm vi ảnh hưởng theo dependency graph, chạy song song những phần độc lập và duy trì các lượt kiểm tra toàn diện ở những mốc phù hợp.

## 1. Vì sao monorepo cần chiến lược kiểm tra theo tầng?

Giả sử repository có cấu trúc:

~~~text
.
├── services/
│   ├── api/
│   ├── billing/
│   └── web/
├── libs/
│   ├── auth/
│   └── contracts/
├── infra/
└── tools/
~~~

Một thay đổi trong services/api/ thường tác động trực tiếp tới API. Tuy nhiên, thay đổi trong libs/contracts/ có thể ảnh hưởng tới API, billing và web. Một thay đổi trong tools/ cũng có thể tác động đến cách build hoặc kiểm tra tất cả service.

Nếu mọi commit đều chạy tất cả unit, integration, end-to-end và security test, chi phí CI có thể tăng gần theo tổng quy mô repository. Nếu chỉ chạy test theo thư mục đã đổi, pipeline có thể bỏ sót quan hệ phụ thuộc và regression ở thành phần khác.

Chiến lược cân bằng thường có bốn tầng:

1. **Phản hồi nhanh:** lint, format, type check, unit test nhỏ và validate cấu hình; chạy trên mọi thay đổi có liên quan.
2. **Kiểm tra theo phạm vi ảnh hưởng:** test của service/thư viện bị thay đổi và các thành phần phụ thuộc trực tiếp hoặc gián tiếp.
3. **Kiểm tra tích hợp:** contract test, integration test và một phần end-to-end ở ranh giới giữa các thành phần.
4. **Kiểm tra toàn diện:** full suite, security scan và kiểm tra release trên default branch, lịch định kỳ hoặc trước khi phát hành.

~~~mermaid
flowchart TD
    A[Commit hoặc merge request] --> B[Lint, type check, unit test nhanh]
    B --> C{Các kiểm tra nhanh đạt?}
    C -->|Không| D[Phản hồi lỗi sớm]
    C -->|Có| E[Phân tích file thay đổi và dependency]
    E --> F[Test thành phần bị ảnh hưởng]
    F --> G[Contract và integration test]
    G --> H[Merge gate]
    H --> I[Full suite, security và release validation]
    I --> J[Phát hành]
    K[Scheduled full suite] --> I
~~~

Không phải mọi tầng đều phải chạy tuần tự trong một pipeline. Các job độc lập có thể chạy song song; điều quan trọng là xác định tầng nào là điều kiện bắt buộc trước khi merge và tầng nào là kiểm tra bổ sung theo lịch hoặc trước release.

## 2. Xác định mục tiêu đo lường

Không thể đánh giá pipeline chỉ bằng tổng thời gian chạy. Một pipeline nhanh nhưng bỏ sót lỗi không phải là tối ưu. Nên theo dõi đồng thời:

| Chỉ số | Ý nghĩa | Câu hỏi cần trả lời |
| --- | --- | --- |
| Time to first feedback | Thời gian từ lúc push tới kết quả kiểm tra đầu tiên | Developer biết lỗi sớm đến đâu? |
| Pipeline duration | Thời gian từ lúc pipeline bắt đầu tới khi hoàn tất | Mất bao lâu để có kết quả cuối cùng? |
| Queue time | Thời gian job chờ Runner | Nút thắt nằm ở năng lực Runner hay ở test? |
| Impacted test coverage | Phần kiểm tra đã chạy trên các thành phần bị ảnh hưởng | Thay đổi có được kiểm tra ở các consumer liên quan không? |
| Full-suite pass rate | Tỷ lệ full suite đạt trên default branch/schedule | Có regression chỉ xuất hiện khi tích hợp toàn repository không? |
| Flaky test rate | Tỷ lệ test lúc đạt lúc lỗi với cùng điều kiện | Kết quả có đủ tin cậy để làm merge gate không? |
| CI cost per change | Chi phí Runner, storage và dịch vụ test cho mỗi thay đổi | Mức phản hồi có tương xứng chi phí không? |

Mục tiêu thường là giảm time to first feedback và pipeline duration trong khi giữ độ tin cậy của các merge gate. Theo dõi riêng queue time giúp phân biệt test chạy chậm với việc thiếu Runner. Nếu job mất 20 phút vì chờ máy, tăng tốc test code sẽ không giải quyết được nguyên nhân chính.

## 3. Phân loại test theo tốc độ và phạm vi

Các loại test có chi phí và khả năng phát hiện lỗi khác nhau:

| Loại kiểm tra | Phạm vi | Đặc điểm | Vị trí thường phù hợp |
| --- | --- | --- | --- |
| Format/lint | File hoặc package | Nhanh, phát hiện lỗi quy ước và cấu trúc | Mọi MR có file liên quan |
| Type/static analysis | Package hoặc workspace | Phát hiện lỗi kiểu và một số lỗi logic | Mọi MR có file liên quan |
| Unit test | Hàm/module | Nhanh, cô lập dependency | Mọi MR của thành phần bị ảnh hưởng |
| Component test | Một service hoặc ứng dụng | Kiểm tra hành vi của thành phần gần với runtime | MR có thay đổi thành phần đó |
| Contract test | Ranh giới producer/consumer | Phát hiện lệch API, schema hoặc event contract | Khi thay đổi interface hoặc dependency |
| Integration test | Nhiều thành phần/dịch vụ | Phát hiện lỗi tương tác và cấu hình | Theo dependency graph hoặc nhóm thay đổi rủi ro |
| End-to-end test | Luồng người dùng xuyên hệ thống | Bao phủ hành trình thực tế nhưng thường chậm và dễ flaky hơn | Một tập nhỏ trên MR; mở rộng ở default branch/release |
| Full regression | Toàn repository | Bao phủ rộng, chi phí cao | Default branch, schedule và trước release |

Không nên xem unit test là thay thế cho integration test. Unit test có thể xác minh logic một service nhưng không chứng minh service đó tương thích với schema, message hoặc API của consumer. Ngược lại, chạy toàn bộ end-to-end cho mọi thay đổi thường tạo thời gian chờ dài mà không tăng giá trị tương ứng.

## 4. Lập bản đồ thành phần và quan hệ phụ thuộc

Để chọn test đúng, repository cần có bản đồ thành phần. Với mỗi service hoặc package, xác định:

- Đường dẫn sở hữu source và test.
- Các thư viện nội bộ mà thành phần sử dụng.
- Các service/API/event contract mà thành phần cung cấp.
- Các consumer phụ thuộc vào contract đó.
- Build tool và lệnh test tương ứng.
- Nhóm chịu trách nhiệm và mức độ quan trọng khi phát hành.

Ví dụ đồ thị phụ thuộc:

~~~mermaid
flowchart TD
    A[libs/contracts] --> B[services/api]
    A --> C[services/billing]
    A --> D[services/web]
    E[libs/auth] --> B
    E --> C
    B --> F[api integration tests]
    C --> G[billing integration tests]
    D --> H[web e2e tests]
~~~

Nếu libs/contracts thay đổi, phạm vi kiểm tra cần bao gồm cả ba consumer. Nếu chỉ services/api thay đổi mà không đụng interface dùng chung, có thể ưu tiên test API và các contract/integration test liên quan. Khi dependency graph không đầy đủ hoặc không xác định được phạm vi ảnh hưởng, chọn phương án an toàn là mở rộng test thay vì bỏ qua.

Một file thay đổi không phải lúc nào cũng đồng nghĩa với một thành phần thay đổi. Ví dụ file root như package-lock.json, gradle/libs.versions.toml, Dockerfile dùng chung, build script hoặc pipeline template có thể tác động tới nhiều package. Hãy phân loại các file nền tảng này thành nhóm ảnh hưởng rộng.

## 5. Dùng rules:changes để chạy job theo file thay đổi

GitLab CI có thể dùng rules:changes để quyết định tạo job khi các đường dẫn được chỉ định thay đổi. Đây là cách đơn giản để tránh chạy test không liên quan.

Ví dụ một job kiểm tra API:

~~~yaml
test_api:
  stage: test
  script:
    - ./services/api/scripts/test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/api/**/*
          - libs/auth/**/*
          - libs/contracts/**/*
          - tools/api-test/**/*
    - when: never
~~~

Job chỉ được thêm vào merge request pipeline khi thay đổi chạm vào API, các thư viện API dùng hoặc công cụ test API. Các pattern phải phản ánh dependency thực tế; nếu bỏ sót libs/contracts, một thay đổi interface có thể không kích hoạt test API.

rules được đánh giá theo thứ tự và GitLab dùng rule đầu tiên khớp. Trong ví dụ, điều kiện pipeline source và changes phải cùng thỏa mãn trong rule đầu. when: never ở cuối bảo đảm job không được tạo khi không có rule trước đó phù hợp.

### Phân biệt merge request pipeline và branch pipeline

Đối với merge request pipeline, rules:changes so sánh thay đổi của merge request với target branch. Với pipeline do push trên branch, GitLab thường so sánh với commit trước đó. Với pipeline không gắn với push event như schedule, tag hoặc pipeline thủ công, rules:changes có thể đánh giá là true nếu không có compare_to vì không có push diff mặc định.

Do đó, không nên viết một rule changes chung rồi giả định nó luôn có cùng ý nghĩa cho mọi loại pipeline. Hãy giới hạn theo CI_PIPELINE_SOURCE hoặc đặt compare_to khi cần mốc so sánh rõ ràng.

Ví dụ một job chạy mặc định trên default branch, chạy theo file thay đổi trong MR và so sánh branch thường với main:

~~~yaml
test_billing:
  stage: test
  script:
    - ./services/billing/scripts/test.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/billing/**/*
          - libs/contracts/**/*
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - services/billing/**/*
          - libs/contracts/**/*
    - when: never
~~~

Trong project có default branch tên khác main, cần thay mốc compare_to cho đúng. Rule đầu giữ kiểm tra trên default branch; rule tiếp theo xử lý MR; rule thứ ba xử lý push lên branch thường. Các pipeline source khác không được tạo job này.

## 6. Những giới hạn của lọc theo đường dẫn

rules:changes là bộ lọc dựa trên file path, không phải dependency analyzer. Nó không tự biết một package nào phụ thuộc vào thư viện vừa sửa. Nhóm phải duy trì danh sách đường dẫn liên quan hoặc dùng công cụ phân tích dependency để sinh phạm vi kiểm tra.

Các trường hợp cần chú ý:

- **Thay đổi thư viện dùng chung:** phải kích hoạt test cho các consumer bị ảnh hưởng.
- **Thay đổi build/toolchain:** có thể tác động mọi thành phần dù file source không đổi.
- **Thay đổi root config:** package manifest, lockfile, compiler config, pipeline include hoặc base Docker image có thể ảnh hưởng rộng.
- **Đổi tên/di chuyển file:** pattern cũ có thể không còn khớp đường dẫn mới.
- **Pipeline schedule/tag/manual:** cần xác định rõ mốc so sánh hoặc chủ động chạy full suite.
- **Quy mô thay đổi lớn:** với repository rất lớn, pattern list thủ công có thể khó duy trì và giới hạn đánh giá changes của GitLab cần được xem xét theo phiên bản.

Nên có một rule hoặc job fallback cho thay đổi nền tảng, file không được phân loại hoặc lỗi khi phân tích dependency. Không để script chọn impacted projects thất bại rồi trả về danh sách rỗng và vô tình bỏ qua mọi test.

## 7. Tính impacted components bằng dependency graph

Khi monorepo có nhiều thành phần, duy trì hàng chục danh sách rules:changes dễ tạo trùng lặp và sai lệch. Một cách mở rộng là sử dụng build system hoặc script phân tích dependency graph.

Quy trình tổng quát:

1. Lấy danh sách file thay đổi so với merge base hoặc target branch.
2. Ánh xạ file tới package/service sở hữu.
3. Tìm các package phụ thuộc trực tiếp và gián tiếp vào package thay đổi.
4. Mở rộng phạm vi nếu có thay đổi root config hoặc build tool.
5. Chọn lệnh lint/test/build tương ứng.
6. Nếu không thể xác định chắc chắn, chạy full suite hoặc nhóm test rộng hơn.

Ví dụ script có thể in ra danh sách component bị ảnh hưởng:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

base_sha="$CI_MERGE_REQUEST_DIFF_BASE_SHA"
if [ -z "$base_sha" ]; then
  echo "Không có merge request base SHA; cần dùng fallback full suite" >&2
  exit 2
fi

git cat-file -e "$CI_MERGE_REQUEST_DIFF_BASE_SHA^{commit}"
git diff --name-only "$CI_MERGE_REQUEST_DIFF_BASE_SHA" "$CI_COMMIT_SHA" > changed-files.txt

./tools/monorepo/affected-components \
  --changed-files changed-files.txt \
  --include-dependents \
  --format json > affected-components.json

test -s affected-components.json
~~~

Đây là giao diện minh họa cho một công cụ nội bộ, không phải lệnh có sẵn của GitLab. affected-components cần đọc dependency graph đã được kiểm tra và trả về cả consumer phụ thuộc. Nếu base SHA không tồn tại hoặc kết quả rỗng bất thường, job phải báo lỗi để pipeline chọn fallback thay vì coi như không có gì cần test.

Các build system có thể cung cấp chức năng tương tự, ví dụ Gradle task graph, Nx affected, Bazel query hoặc công cụ workspace của hệ sinh thái JavaScript. Hãy dùng đúng mốc so sánh và đảm bảo dependency graph phản ánh cả dependency runtime, build-time và test-time.

## 8. Chạy test theo ma trận thành phần và môi trường

Sau khi xác định thành phần bị ảnh hưởng, pipeline có thể chạy nhiều tổ hợp độc lập bằng parallel:matrix. Điều này giúp kiểm tra nhiều phiên bản runtime hoặc database mà không phải viết nhiều job gần giống nhau.

Ví dụ:

~~~yaml
test_api_matrix:
  stage: test
  parallel:
    matrix:
      - RUNTIME: ["node20", "node22"]
        DATABASE: ["postgres", "mysql"]
  script:
    - ./tools/test-component.sh api "$RUNTIME" "$DATABASE"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/api/**/*
          - libs/contracts/**/*
~~~

Ma trận trên tạo bốn job: hai runtime nhân với hai database. Mỗi job có biến riêng để script chọn toolchain và dịch vụ test phù hợp.

Không nên nhân ma trận theo mọi chiều ngay trên mỗi MR. Nếu có 5 runtime, 4 database và 3 hệ điều hành, một thành phần có thể tạo 60 job. Chọn một tập tổ hợp đại diện trên MR, còn ma trận đầy đủ có thể chạy theo lịch hoặc trên default branch.

## 9. Chia shard để giảm thời gian chạy test

Một test suite lớn có thể được chia thành nhiều shard chạy song song. Với GitLab CI, parallel tạo nhiều bản sao job và cung cấp CI_NODE_INDEX cùng CI_NODE_TOTAL để script biết shard hiện tại.

Ví dụ:

~~~yaml
api_unit_tests:
  stage: test
  parallel: 4
  script:
    - ./services/api/scripts/test-shard.sh "$CI_NODE_INDEX" "$CI_NODE_TOTAL"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/api/**/*
          - libs/contracts/**/*
~~~

Script test-shard.sh cần phân chia test ổn định, không bỏ sót và không chạy trùng quá nhiều. Có thể phân shard theo file, theo lịch sử thời gian chạy hoặc theo test ID. Nếu một shard thường lâu hơn các shard khác, tổng thời gian pipeline vẫn bị quyết định bởi shard chậm nhất.

Để cân bằng tải, đo thời gian từng test và phân phối lại theo lịch sử duration. Cần đảm bảo mỗi shard tạo report riêng, sau đó tổng hợp JUnit/coverage nếu muốn hiển thị kết quả chung. Không để các shard ghi đè cùng một file report hoặc cùng một thư mục artifact.

## 10. Dùng needs để tạo DAG và phản hồi sớm

Stages mặc định chạy theo thứ tự: job ở stage sau chờ stage trước hoàn tất. Trong monorepo, điều này có thể làm job độc lập phải chờ nhau. needs cho phép tạo quan hệ phụ thuộc trực tiếp giữa các job và chạy theo DAG.

Ví dụ:

~~~yaml
stages:
  - validate
  - test
  - package

lint_api:
  stage: validate
  script:
    - ./services/api/scripts/lint.sh

lint_web:
  stage: validate
  script:
    - ./services/web/scripts/lint.sh

test_api:
  stage: test
  needs: ["lint_api"]
  script:
    - ./services/api/scripts/test.sh

test_web:
  stage: test
  needs: ["lint_web"]
  script:
    - ./services/web/scripts/test.sh

package_api:
  stage: package
  needs: ["test_api"]
  script:
    - ./services/api/scripts/package.sh
~~~

API test không cần chờ lint web; web lint/test cũng không cần chờ API. needs rút ngắn critical path nếu các job thực sự độc lập. Nếu job cần artifact từ job khác, khai báo quan hệ artifact phù hợp và đảm bảo artifact đã được tạo trước khi consumer chạy.

Không thêm needs chỉ để pipeline trông song song hơn. Một DAG sai có thể cho phép package/deploy chạy trước test bắt buộc hoặc làm job không tìm thấy artifact. Hãy vẽ dependency graph và xác định rõ các merge gate trước khi thay đổi.

## 11. Tách pipeline theo thành phần bằng child pipeline

Khi monorepo có nhiều nhóm độc lập, có thể tách cấu hình CI thành child pipeline theo service hoặc nhóm domain. Parent pipeline điều phối; child pipeline chứa logic build/test cụ thể của thành phần.

Ví dụ parent pipeline:

~~~yaml
stages:
  - dispatch

api_pipeline:
  stage: dispatch
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
    strategy: depend
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/api/**/*
          - libs/contracts/**/*
    - when: never

web_pipeline:
  stage: dispatch
  trigger:
    include:
      - local: services/web/.gitlab-ci.yml
    strategy: depend
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/web/**/*
          - libs/contracts/**/*
    - when: never
~~~

strategy: depend làm trạng thái trigger job phụ thuộc vào kết quả child pipeline. Cần kiểm tra cách tổ chức workflow:rules và rules:changes để parent không tạo child pipeline trùng hoặc bỏ sót thành phần. Các cấu hình con cần dùng đúng context của parent/child pipeline và không giả định mọi biến pipeline source giống nhau.

Child pipeline giúp chia cấu hình và quyền sở hữu theo domain, nhưng không tự động giải quyết dependency selection. Parent vẫn cần biết khi nào phải kích hoạt child pipeline của consumer. Nếu libs/contracts thay đổi, ví dụ trên kích hoạt cả API và web; nếu còn billing phụ thuộc, phải thêm billing vào danh sách.

## 12. Chọn mức kiểm tra theo rủi ro thay đổi

Không phải thay đổi nào cũng có cùng mức rủi ro. Có thể phân loại:

| Loại thay đổi | Mức kiểm tra gợi ý trên MR | Kiểm tra bổ sung |
| --- | --- | --- |
| Sửa tài liệu trong một service | Markdown/link validation nếu có | Không cần full integration trừ khi docs chứa cấu hình được thực thi |
| Sửa logic nội bộ service | Lint, type check, unit và component test | Integration liên quan trên default branch |
| Sửa public API/schema/event | Unit, contract producer/consumer, integration | Full regression trước release |
| Sửa thư viện dùng chung | Test thư viện và toàn bộ consumer bị ảnh hưởng | Full suite nếu dependency graph không đầy đủ |
| Sửa build tool, lockfile hoặc pipeline template | Validate và build các thành phần liên quan hoặc toàn repo | Full suite trên default branch |
| Sửa auth, permission, payment hoặc dữ liệu nhạy cảm | Test bảo mật và integration rộng hơn | Security/regression gate trước release |

Việc phân loại phải được quy định và review cùng code. Không dùng nhãn docs-only để bỏ qua test nếu thay đổi thực tế ảnh hưởng cấu hình, generated code hoặc contract.

## 13. Giữ full suite làm lớp bảo vệ

Test theo phạm vi ảnh hưởng giúp phản hồi nhanh nhưng phụ thuộc chất lượng dependency graph và path mapping. Full suite trên default branch, lịch định kỳ và trước release giúp phát hiện lỗi mà bộ lọc MR chưa chọn được.

Ví dụ job chạy full suite trên default branch hoặc schedule:

~~~yaml
full_monorepo_regression:
  stage: regression
  script:
    - ./tools/ci/run-full-suite.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never
~~~

Nếu project cần full suite trên tag/release pipeline, thêm rule rõ ràng cho CI_COMMIT_TAG. Không giả định schedule tự động có cùng diff như push pipeline.

Full suite định kỳ nên tạo report có thể theo dõi, phân biệt regression mới với flaky test đã biết và gắn commit SHA cụ thể. Khi phát hiện lỗi chỉ có ở full suite, cần bổ sung test hoặc cải thiện impact analysis để lần sau phản hồi sớm hơn.

## 14. Đo coverage và kết quả test

Coverage là một tín hiệu hữu ích nhưng không chứng minh mọi hành vi đều được kiểm tra. Nên theo dõi cả line/branch coverage, test report, test duration và test bị bỏ qua.

Ví dụ job xuất JUnit và Cobertura report:

~~~yaml
api_tests:
  stage: test
  script:
    - ./services/api/scripts/test-with-coverage.sh
  coverage: '/TOTAL.* ([0-9.]+)%/'
  artifacts:
    when: always
    reports:
      junit: services/api/reports/junit.xml
      coverage_report:
        coverage_format: cobertura
        path: services/api/reports/coverage.xml
    expire_in: 1 week
~~~

Ví dụ giả định script tạo đúng hai report ở các đường dẫn đã khai báo và log có dòng phù hợp regex. Regex coverage cần điều chỉnh theo định dạng output thực tế của test tool. JUnit report giúp GitLab hiển thị kết quả test; Cobertura report hỗ trợ hiển thị coverage theo file/line trong giao diện phù hợp.

Với shard, mỗi job nên xuất report riêng hoặc dùng tên file khác nhau. Sau đó có thể có job tổng hợp để gộp report. Không cho nhiều shard ghi đồng thời vào cùng một file trên workspace dùng chung.

## 15. Quản lý flaky test để không làm chậm mọi người

Flaky test tạo kết quả không ổn định và làm developer mất thời gian rerun. Không nên dùng retry rộng rãi để che giấu lỗi.

- Gắn owner cho test flaky và ghi nhận tần suất fail/rerun.
- Tách lỗi môi trường, race condition, test data và lỗi ứng dụng.
- Ưu tiên sửa nguyên nhân thay vì tăng số lần retry.
- Chỉ dùng retry cho lỗi hạ tầng tạm thời đã phân loại; theo dõi tỷ lệ retry.
- Nếu phải quarantine test, công khai phạm vi và đặt thời hạn xử lý.
- Giữ một tập test ổn định làm merge gate; không cho test critical bị quarantine vô thời hạn.

Test flaky trong tầng nhanh gây tác động lớn vì chặn mọi MR. Test flaky trong full suite cũng cần xử lý vì có thể che mất regression thật. Theo dõi flaky rate theo package giúp ưu tiên sửa ở nơi ảnh hưởng nhiều nhất.

## 16. Tránh trùng lặp pipeline và job không cần thiết

Monorepo thường có nhiều pipeline source: push, merge request, schedule, trigger và tag. workflow:rules có thể quyết định pipeline nào được tạo; rules ở job quyết định job nào xuất hiện trong pipeline.

Nếu vừa tạo branch pipeline khi push vừa tạo MR pipeline cho cùng commit, một số job có thể chạy hai lần. Hãy xác định rõ chiến lược: khi MR đã mở, có thể chỉ dùng MR pipeline cho phản hồi thay đổi; vẫn giữ pipeline default branch sau merge và schedule full suite.

Không nên dùng một rule rộng when: always để khắc phục job bị thiếu nếu nó vô tình tạo thêm pipeline hoặc job cho mọi nguồn. Kiểm tra CI_PIPELINE_SOURCE, CI_COMMIT_BRANCH, CI_COMMIT_TAG và CI_OPEN_MERGE_REQUESTS theo mục tiêu của project.

## 17. Ví dụ pipeline tổng hợp cho monorepo

Ví dụ sau kết hợp kiểm tra nhanh, test theo path và full suite trên default branch/schedule:

~~~yaml
stages:
  - validate
  - test
  - integration
  - regression

default:
  interruptible: true

validate_ci:
  stage: validate
  script:
    - ./tools/ci/validate-config.sh
  rules:
    - changes:
        paths:
          - .gitlab-ci.yml
          - .gitlab/ci/**/*
          - tools/ci/**/*
    - when: never

test_api:
  stage: test
  script:
    - ./services/api/scripts/test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/api/**/*
          - libs/auth/**/*
          - libs/contracts/**/*
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never

test_billing:
  stage: test
  script:
    - ./services/billing/scripts/test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - services/billing/**/*
          - libs/contracts/**/*
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never

integration_contracts:
  stage: integration
  needs: ["test_api", "test_billing"]
  script:
    - ./tools/ci/contract-tests.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never

full_regression:
  stage: regression
  script:
    - ./tools/ci/full-regression.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never
~~~

Đây là cấu hình minh họa để giải thích cách chia tầng. Trong ví dụ, integration job chỉ chạy trên default branch nên hai test job cũng có mặt theo rule default branch. Nếu một dependency có thể bị loại bởi rules, chỉ dùng needs:optional khi job đó thực sự không bắt buộc; với contract test cần API và billing cùng lúc, phải giữ needs bắt buộc để không chạy thiếu đầu vào.

Nếu muốn chạy integration test trên MR, cần tạo rule và dependency phù hợp với các job component. Một cách là có integration job riêng cho API và billing, mỗi job dùng needs tương ứng; cách khác là tạo một job điều phối luôn tồn tại và nhận danh sách impacted components. Không khai báo needs bắt buộc tới job có thể bị loại bởi rules.

## 18. Quy tắc fallback khi không xác định được phạm vi

Impact analysis là một phép tối ưu. Nếu dữ liệu đầu vào thiếu hoặc tool phân tích không chắc chắn, pipeline cần chọn phương án an toàn.

Các trường hợp nên mở rộng phạm vi:

- Không lấy được merge base hoặc diff base SHA.
- Dependency graph không tồn tại, không parse được hoặc không khớp phiên bản source.
- Thay đổi file root, build plugin, shared CI template hoặc dependency lockfile.
- File bị di chuyển hoặc thay đổi ownership.
- Tool impact analysis trả danh sách rỗng bất thường.
- Một consumer quan trọng chưa được đưa vào dependency map.

Có thể dùng một biến điều khiển như RUN_FULL_TESTS=true do script phân tích tạo ra, hoặc job kiểm tra phạm vi trả trạng thái yêu cầu full suite. Không để lỗi parser biến thành “không có component nào bị ảnh hưởng”.

## 19. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Thay đổi shared library nhưng consumer không được test | rules:changes chỉ liệt kê thư mục library hoặc thiếu consumer | Cập nhật dependency map và thêm test cho consumer trực tiếp/gián tiếp |
| Job chạy ở schedule dù không có file mới | rules:changes không có push diff mặc định cho nguồn pipeline này | Giới hạn CI_PIPELINE_SOURCE hoặc dùng compare_to |
| Job MR không chạy dù đã đổi file | Pattern path sai, source rule không khớp hoặc file rename | Kiểm tra diff, glob và thứ tự rules |
| Pipeline lỗi needs job không tồn tại | Job dependency bị loại bởi rules | Dùng needs:optional khi phù hợp hoặc đồng bộ điều kiện tạo job |
| Full suite quá chậm | Chạy toàn bộ test trên mọi MR hoặc thiếu parallelism | Tách tầng, chọn impacted tests, shard và chạy full suite ở mốc phù hợp |
| MR pipeline nhanh nhưng regression lọt vào main | Impact analysis thiếu dependency hoặc không có full suite | Bổ sung consumer map, contract tests và scheduled/default-branch regression |
| Ma trận tạo quá nhiều job | Kết hợp quá nhiều runtime/OS/database ở mọi pipeline | Dùng ma trận nhỏ trên MR và ma trận rộng trên schedule/release |
| Shard có thời gian không cân bằng | Phân chia theo số file thay vì duration | Dùng lịch sử thời gian chạy và phân phối lại test |
| Coverage report không hiển thị | Sai định dạng, path hoặc regex | Xác minh file report và output log; kiểm tra định dạng Cobertura/JUnit |
| Flaky test làm MR bị rerun nhiều lần | Test phụ thuộc thời gian, dữ liệu hoặc trạng thái chia sẻ | Cô lập test data, sửa race condition và theo dõi retry/quarantine |
| Job chạy hai lần cho cùng thay đổi | Branch và MR pipeline cùng được tạo | Thiết kế workflow:rules và phân loại CI_PIPELINE_SOURCE |
| Tool affected trả về danh sách rỗng khi lỗi | Lỗi parser bị coi như không có thay đổi | Fail closed và kích hoạt full suite/fallback |

## 20. Tình huống tự kiểm tra

**Tình huống 1:** libs/contracts được dùng bởi API, billing và web. Khi file trong thư viện này thay đổi, nên chạy test nào?

**Trả lời:** Chạy test thư viện và test của cả API, billing, web vì cả ba là consumer. Nếu contract public thay đổi, bổ sung contract/integration test để xác minh producer và consumer tương thích.

**Tình huống 2:** Một job có rules:changes chạy đúng trên push pipeline nhưng luôn được thêm vào schedule pipeline dù không có file thay đổi. Vì sao?

**Trả lời:** Schedule không có push diff mặc định để GitLab so sánh, nên rules:changes có thể đánh giá true. Hãy giới hạn CI_PIPELINE_SOURCE hoặc đặt compare_to khi cần mốc so sánh cố định.

**Tình huống 3:** integration_contracts khai báo needs tới test_api và test_billing, nhưng MR chỉ sửa API và test_billing không được tạo. Cần xử lý thế nào?

**Trả lời:** Đồng bộ điều kiện để integration job chỉ chạy khi các dependency cần thiết tồn tại, dùng needs:optional nếu dependency thật sự có thể vắng mặt, hoặc tách integration job theo nhóm. Không bỏ qua dependency bắt buộc.

**Tình huống 4:** Một pipeline MR chỉ chạy impacted tests và đạt, nhưng full suite trên default branch thất bại. Điều này cho biết điều gì?

**Trả lời:** Bộ lọc impacted tests có thể thiếu dependency hoặc lỗi chỉ xuất hiện khi tích hợp rộng. Cần bổ sung test/quan hệ phụ thuộc và giữ full suite trên default branch/schedule làm lớp bảo vệ.

**Tình huống 5:** Một ma trận gồm 4 runtime, 3 database và 2 hệ điều hành tạo bao nhiêu job? Có nên chạy toàn bộ trên mọi MR không?

**Trả lời:** Có 4 × 3 × 2 = 24 job cho mỗi thành phần. Nên chọn tổ hợp đại diện trên MR và chạy ma trận đầy đủ trên default branch, schedule hoặc trước release nếu chi phí cho phép.

## Kết luận

Cân bằng tốc độ phản hồi và mức bao phủ kiểm tra trong monorepo cần phân tầng test, hiểu dependency graph và chọn đúng phạm vi cho từng thay đổi. rules:changes giúp bỏ qua job không liên quan nhưng chỉ so sánh file path, vì vậy phải xử lý shared library, root configuration, loại pipeline và fallback khi impact analysis không chắc chắn. needs, child pipeline, parallel matrix và test sharding giúp rút ngắn critical path khi dependency được khai báo chính xác. Duy trì full suite trên default branch, schedule hoặc trước release để phát hiện regression mà bộ lọc nhanh có thể bỏ sót.
