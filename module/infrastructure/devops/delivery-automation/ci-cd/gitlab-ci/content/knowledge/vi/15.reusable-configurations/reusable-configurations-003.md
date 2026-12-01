# !reference để dùng lại phần cấu hình phù hợp

Trong một module CI/CD, nhiều job thường cần cùng một nhóm lệnh chuẩn bị môi trường, quy tắc chạy hoặc biến cấu hình. Nếu sao chép các đoạn YAML này vào từng job, việc sửa một bước chung có thể phải cập nhật ở nhiều nơi. GitLab hỗ trợ custom YAML tag **!reference** để chọn một phần cấu hình đã khai báo và chèn phần đó vào vị trí cần dùng.

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thiết kế pipeline bằng **.gitlab-ci.yml**, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. **!reference** giúp tổ chức các đoạn cấu hình dùng chung, giữ các job nhất quán và giảm lỗi khi quy trình thay đổi. Bài này tập trung vào cú pháp tham chiếu, cách dùng với script, rules, variables và file include, cùng các giới hạn cần kiểm tra.

## 1. !reference giải quyết vấn đề gì?

Giả sử nhiều job Node.js đều cần:

1. Kiểm tra phiên bản Node.
2. Cài dependency bằng npm ci.
3. Chuẩn bị file cấu hình test.
4. Chạy lệnh riêng của từng job.

Nếu mỗi job tự khai báo lại ba bước đầu, cấu hình sẽ lặp lại:

~~~yaml
test_api:
  stage: test
  script:
    - node --version
    - npm ci
    - ./scripts/prepare-test-env.sh
    - npm run test:api

test_web:
  stage: test
  script:
    - node --version
    - npm ci
    - ./scripts/prepare-test-env.sh
    - npm run test:web
~~~

Khi cần đổi cách cài dependency hoặc chuẩn bị môi trường, phải sửa cả hai job. Với nhiều thành phần, sự lặp lại dễ khiến các job có hành vi khác nhau ngoài ý muốn.

Có thể đưa phần chung vào một hidden job hoặc một cấu hình dùng chung, rồi dùng **!reference** để lấy đúng keyword cần thiết:

~~~yaml
.node_setup:
  before_script:
    - node --version
    - npm ci
    - ./scripts/prepare-test-env.sh

test_api:
  stage: test
  before_script:
    - !reference [.node_setup, before_script]
  script:
    - npm run test:api

test_web:
  stage: test
  before_script:
    - !reference [.node_setup, before_script]
  script:
    - npm run test:web
~~~

.node_setup là hidden job vì tên bắt đầu bằng dấu chấm. GitLab không tạo job chạy riêng cho cấu hình này. Các job khác chọn phần before_script của nó bằng **!reference**, sau đó vẫn giữ script riêng.

**!reference** là custom YAML tag của GitLab CI/CD. Nó cho phép chọn cấu hình từ các job section khác và tái sử dụng ở một vị trí khác trong cấu hình đã hợp nhất.

## 2. Cú pháp và đường dẫn tham chiếu

Cú pháp tổng quát:

~~~yaml
!reference [<tên-section>, <keyword>, <khóa-con>, ...]
~~~

Đường dẫn là một danh sách các phần tử:

- Phần tử đầu tiên xác định job hoặc section chứa cấu hình nguồn.
- Phần tử tiếp theo xác định keyword, ví dụ script, rules, variables hoặc after_script.
- Các phần tử tiếp theo đi sâu vào cấu trúc lồng nhau để chọn một giá trị cụ thể.

Ví dụ tham chiếu toàn bộ danh sách lệnh:

~~~yaml
.shared_setup:
  before_script:
    - echo "Prepare environment"
    - ./scripts/setup.sh

test:
  before_script:
    - !reference [.shared_setup, before_script]
  script:
    - ./scripts/test.sh
~~~

Ví dụ tham chiếu một biến cụ thể trong map:

~~~yaml
.shared_variables:
  variables:
    API_URL: "https://api.example.test"
    TEST_TIMEOUT: "60"

test_api:
  variables:
    API_URL: !reference [.shared_variables, variables, API_URL]
  script:
    - ./scripts/test-api.sh
~~~

Ở ví dụ thứ hai, job chỉ lấy giá trị của API_URL từ section dùng chung. TEST_TIMEOUT không tự động được đưa vào job vì đường dẫn tham chiếu chỉ chọn một giá trị.

Đường dẫn phải trỏ đến section và keyword thực sự tồn tại trong cấu hình đã hợp nhất. Sai tên job, sai keyword hoặc sai khóa con có thể khiến GitLab không phân tích được pipeline.

## 3. Tái sử dụng before_script, script và after_script

Các đoạn lệnh chung thường được đặt trong before_script, script hoặc after_script.

- **before_script** chuẩn bị môi trường trước lệnh chính.
- **script** thực hiện công việc chính của job.
- **after_script** chạy các lệnh dọn dẹp sau phần script, kể cả trong một số trường hợp job đã thất bại hoặc bị hủy theo hành vi của Runner.

Ví dụ:

~~~yaml
.common_commands:
  before_script:
    - node --version
    - npm ci
  script:
    - npm run lint
  after_script:
    - ./scripts/cleanup-temp-files.sh

lint_api:
  stage: test
  before_script:
    - !reference [.common_commands, before_script]
    - ./scripts/prepare-api-test.sh
  script:
    - !reference [.common_commands, script]
    - npm run lint:api
  after_script:
    - !reference [.common_commands, after_script]
~~~

Job lint_api thực hiện phần chuẩn bị chung, thêm bước riêng cho API, chạy lệnh lint chung rồi chạy lint chuyên biệt. Phần dọn dẹp được lấy từ section dùng chung.

Khi thêm lệnh riêng, đặt tham chiếu và lệnh mới theo đúng thứ tự mong muốn. Ví dụ, nếu một job cần thiết lập biến môi trường trước khi cài dependency, hãy thêm lệnh đó trước tham chiếu before_script. Nếu cần chạy kiểm tra bổ sung sau lint chung, đặt lệnh sau tham chiếu trong script.

Không giả định after_script chạy trong cùng shell process với script. Runner có thể khởi chạy nó trong một shell riêng, vì vậy biến shell được gán trong script không nhất thiết còn tồn tại trong after_script. Hãy dùng file, artifact hoặc CI/CD variables phù hợp để truyền dữ liệu giữa hai phần.

## 4. Tái sử dụng rules giữa nhiều job

Một nhóm job thường có cùng điều kiện chạy, chẳng hạn:

- Không chạy trong scheduled pipeline.
- Chạy trên nhánh mặc định.
- Chạy trong merge request pipeline.
- Chỉ chạy khi có thay đổi trong một thư mục.

Có thể lưu danh sách rule trong một section riêng:

~~~yaml
.default_branch_rules:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      when: never
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

test_api:
  stage: test
  rules:
    - !reference [.default_branch_rules, rules]
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/test-api.sh

test_web:
  stage: test
  rules:
    - !reference [.default_branch_rules, rules]
  script:
    - ./scripts/test-web.sh
~~~

Job test_api dùng các rule chung rồi thêm điều kiện cho merge request. Job test_web chỉ dùng rule chung.

**Thứ tự rule rất quan trọng.** GitLab đánh giá rules từ trên xuống và dừng ở rule đầu tiên khớp. Trong ví dụ, rule loại scheduled pipeline đứng trước rule cho nhánh mặc định. Nếu đưa một rule rộng lên đầu, các rule phía sau có thể không bao giờ được xét.

Có thể tham chiếu một danh sách rule trực tiếp nếu section nguồn là một array:

~~~yaml
.rules_for_release:
  - if: '$CI_COMMIT_TAG'
  - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

publish:
  stage: deploy
  rules:
    - !reference [.rules_for_release]
  script:
    - ./scripts/publish.sh
~~~

Cách viết này hữu ích khi section nguồn chỉ chứa một danh sách rule, không bọc bên trong keyword rules. Hãy chọn một cấu trúc thống nhất trong repository để người đọc biết đường dẫn cần tham chiếu.

## 5. Kết hợp nhiều mảng cấu hình

Có thể dùng nhiều **!reference** trong một danh sách để ghép các đoạn cấu hình. GitLab hỗ trợ cách này với các array như rules, script và stages.

Ví dụ ghép rule cho môi trường staging và production:

~~~yaml
.rules_staging:
  - if: '$CI_COMMIT_BRANCH =~ /^staging-/'
  - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

.rules_production:
  - if: '$CI_COMMIT_TAG =~ /^v\d+\.\d+\.\d+$/'

deploy:
  stage: deploy
  rules:
    - !reference [.rules_staging]
    - !reference [.rules_production]
  script:
    - ./scripts/deploy.sh
~~~

Danh sách rule của job được tạo từ các phần tử ở cả hai section. Thứ tự tham chiếu xác định thứ tự đánh giá. Vì vậy, cần kiểm tra điều kiện và when của từng rule để tránh rule đầu tiên bắt mất trường hợp cần xử lý ở phía sau.

Có thể tái sử dụng danh sách stage:

~~~yaml
.common_stages:
  - validate
  - build
  - test

stages:
  - !reference [.common_stages]
  - package
  - deploy
~~~

Khi ghép array, kiểu dữ liệu phải phù hợp với keyword đích. Không đưa một danh sách vào vị trí yêu cầu scalar hoặc map. GitLab có thể báo lỗi validation như **config should be an array of** nếu tham chiếu được đặt sai kiểu hoặc dùng cách ghép mảng không được hỗ trợ cho keyword đó.

## 6. Tái sử dụng variables và giá trị lồng nhau

**!reference** có thể chọn cả map variables hoặc một biến riêng lẻ. Cách này hữu ích khi nhiều job cần cùng cấu hình không nhạy cảm, chẳng hạn URL dịch vụ test, cờ bật chế độ kiểm thử hoặc tên thư mục đầu ra.

Tái sử dụng toàn bộ map:

~~~yaml
.test_variables:
  variables:
    APP_ENV: "test"
    API_BASE_URL: "https://api.test.example"
    LOG_LEVEL: "info"

api_test:
  variables: !reference [.test_variables, variables]
  script:
    - ./scripts/test-api.sh
~~~

Tái sử dụng một giá trị và đặt tên mới:

~~~yaml
.shared_values:
  variables:
    API_BASE_URL: "https://api.test.example"

contract_test:
  variables:
    CONTRACT_TARGET: !reference [.shared_values, variables, API_BASE_URL]
  script:
    - ./scripts/contract-test.sh "$CONTRACT_TARGET"
~~~

Đường dẫn tham chiếu có thể đi sâu qua nhiều khóa để lấy giá trị cụ thể. Tuy nhiên, giữ cấu trúc đơn giản sẽ giúp người review dễ tìm nguồn và hiểu giá trị được kế thừa.

Không lưu secret như token hoặc password trong section YAML chỉ để tái sử dụng bằng **!reference**. Các giá trị trong repository có thể được người có quyền đọc mã nguồn xem. Dùng CI/CD variables được bảo vệ hoặc hệ thống external secrets cho dữ liệu nhạy cảm.

## 7. Dùng !reference với cấu hình được include

Một ưu điểm quan trọng của **!reference** là có thể tham chiếu section nằm trong file YAML được nạp bằng include. YAML anchors chỉ có hiệu lực trong file nơi chúng được khai báo, còn **!reference** có thể chọn cấu hình từ file include sau khi GitLab hợp nhất cấu hình.

Giả sử repository có hai file:

~~~text
.gitlab-ci.yml
ci/
└── common.yml
~~~

Trong ci/common.yml, định nghĩa các đoạn dùng chung:

~~~yaml
.shared_node_setup:
  before_script:
    - node --version
    - npm ci

.shared_node_cleanup:
  after_script:
    - ./scripts/remove-test-temp.sh

.shared_test_rules:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

Trong .gitlab-ci.yml, nạp file và tham chiếu section:

~~~yaml
include:
  - local: "/ci/common.yml"

stages:
  - test

api_test:
  stage: test
  before_script:
    - !reference [.shared_node_setup, before_script]
  script:
    - npm run test:api
  after_script:
    - !reference [.shared_node_cleanup, after_script]
  rules:
    - !reference [.shared_test_rules, rules]

web_test:
  stage: test
  before_script:
    - !reference [.shared_node_setup, before_script]
  script:
    - npm run test:web
  after_script:
    - !reference [.shared_node_cleanup, after_script]
  rules:
    - !reference [.shared_test_rules, rules]
~~~

GitLab nạp các file include rồi hợp nhất với cấu hình chính. Sau khi cấu hình được hợp nhất, job có thể tham chiếu section trong file include. Section dùng chung không cần trở thành job chạy riêng nếu tên bắt đầu bằng dấu chấm.

Khi tham chiếu từ file include, cần bảo đảm:

- Đường dẫn include đúng và người chạy pipeline có quyền đọc file nguồn.
- Tên section và keyword trong **!reference** khớp với cấu hình được nạp.
- Nếu có nhiều file định nghĩa cùng tên job hoặc section, hiểu cách GitLab hợp nhất và ghi đè cấu hình.
- Ref của project include được kiểm soát; với template dùng chung, nên ghim phiên bản bằng tag hoặc commit SHA phù hợp thay vì phụ thuộc vào một branch thay đổi liên tục.

Không dùng **!reference** để thay thế hoàn toàn việc thiết kế giao diện cho template. Nếu người dùng cần truyền tham số có kiểu, giá trị mặc định hoặc lựa chọn được kiểm tra, CI/CD inputs có thể phù hợp hơn.

## 8. Nesting và tham chiếu nhiều cấp

GitLab cho phép lồng **!reference** trong các phần script, before_script và after_script tối đa 10 cấp. Điều này cho phép chia các bước thành nhóm nhỏ rồi kết hợp thành một quy trình lớn.

Ví dụ:

~~~yaml
.snippets:
  install:
    - npm ci
  verify:
    - !reference [.snippets, install]
    - npm run lint
  test:
    - !reference [.snippets, verify]
    - npm test

full_check:
  script:
    - !reference [.snippets, test]
~~~

Job full_check chạy các lệnh cài dependency, lint và test. Mỗi section mô tả một cấp độ công việc, có thể được tái sử dụng trong job khác.

Nesting giúp giảm lặp lại, nhưng quá nhiều tầng khiến việc truy tìm lệnh thực tế khó hơn. Nên giới hạn số tầng ở mức người review có thể lần theo nhanh; dùng tên section thể hiện mục đích như .node_install, .run_unit_tests hoặc .cleanup_workspace.

Giới hạn 10 cấp được tài liệu GitLab nêu cho script, before_script và after_script. Không giả định giới hạn này áp dụng cho mọi keyword hoặc mọi kiểu cấu trúc YAML khác.

## 9. So sánh !reference, YAML anchors và extends

GitLab có nhiều cơ chế tái sử dụng cấu hình. Chọn đúng công cụ giúp cấu hình dễ đọc và dễ bảo trì.

| Cơ chế | Cách hoạt động | Phạm vi và điểm mạnh |
| --- | --- | --- |
| YAML anchors (&, *, <<) | Đặt tên cho một node YAML và dùng alias hoặc merge key | Tái sử dụng trong cùng file; gọn cho hash hoặc array cục bộ. |
| extends | Job kế thừa cấu hình từ một hoặc nhiều job/template khác | Có thể dùng qua file include; deep merge hash nhưng không merge array. |
| !reference | Chọn keyword hoặc giá trị lồng nhau từ section khác | Có thể tham chiếu file include; hữu ích khi cần lấy đúng một phần hoặc ghép array. |
| CI/CD inputs | Truyền giá trị có kiểu vào cấu hình tái sử dụng | Phù hợp khi template cần tham số, default, options hoặc validation. |

Ví dụ, extends phù hợp khi một job muốn kế thừa cấu hình cơ sở:

~~~yaml
.base_test:
  image: node:22
  before_script:
    - npm ci
  variables:
    NODE_ENV: "test"

api_test:
  extends: .base_test
  script:
    - npm run test:api
~~~

GitLab thực hiện reverse deep merge cho hash khi dùng extends, nhưng array như script, rules hoặc tags không được nối tự động; array của job con có thể thay thế array được kế thừa. Nếu cần lấy một phần array và thêm phần tử riêng, **!reference** thường phù hợp hơn.

YAML anchors thuận tiện khi toàn bộ cấu hình nằm trong cùng một tệp. Khi cần tái sử dụng cấu hình giữa các file include, dùng **!reference** hoặc extends.

Quy tắc lựa chọn thực tế:

- Dùng extends khi muốn kế thừa một job template và nhận cơ chế merge hash.
- Dùng YAML anchors khi cấu hình nằm trong một file và cần alias hoặc merge key đơn giản.
- Dùng **!reference** khi cần chọn một keyword, giá trị con hoặc ghép array từ section khác, nhất là qua file include.
- Dùng CI/CD inputs khi template cần tham số do bên sử dụng cung cấp và cần kiểm soát kiểu/giá trị đầu vào.

## 10. Giới hạn khi kết hợp với CI/CD inputs

**!reference** và CI/CD inputs có thứ tự xử lý khác nhau, vì vậy không thể dùng lẫn tùy ý.

Không đặt input trong đường dẫn của **!reference**:

~~~yaml
# Không hỗ trợ
script:
  - !reference [.settings, "$[[ inputs.script_key ]]"]
~~~

Đường dẫn của **!reference** được đọc khi YAML được phân tích, trước khi input được nội suy. GitLab sẽ xem đoạn $[[ inputs.script_key ]] là văn bản trong đường dẫn và không tìm được khóa tương ứng.

Cũng không đặt **!reference** làm giá trị input:

~~~yaml
# Không hỗ trợ
spec:
  inputs:
    shared-script:
      default: !reference [.shared, script]
~~~

Tag **!reference** được xử lý sau giai đoạn nội suy input, nên không thể dùng theo cách này. Nếu cần đưa danh sách cấu hình vào template qua input, dùng array input và truyền giá trị YAML hợp lệ theo quy tắc của CI/CD inputs; nếu cần tái sử dụng nội bộ trong cấu hình đã hợp nhất, dùng **!reference**.

Khi một template vừa cần phần dùng chung cố định vừa cần tham số tùy biến, có thể kết hợp hai cơ chế ở những vị trí độc lập: dùng **!reference** cho đoạn nội bộ đã xác định và inputs cho các giá trị mà người gọi cần truyền vào. Không lồng tag này vào input value hoặc reference path.

## 11. Quy trình thiết kế section dùng chung

Trước khi tạo section cho **!reference**, hãy xác định phần cấu hình nào thực sự lặp lại và nơi nào cần tùy biến.

1. **Tìm phần lặp:** ví dụ cài dependency, xác thực công cụ, quy tắc chạy, hoặc cleanup.
2. **Chọn keyword đích:** xác định cấu hình thuộc script, before_script, rules, variables hay keyword khác.
3. **Đặt tên section rõ nghĩa:** dùng hidden section như .node_setup, .release_rules hoặc .shared_variables.
4. **Chọn phạm vi file:** để trong file chính nếu chỉ một repository dùng; đặt trong file include nếu nhiều job hoặc project cần chia sẻ.
5. **Tham chiếu đúng kiểu:** array vào vị trí array, map vào vị trí map, scalar vào vị trí scalar.
6. **Kiểm tra thứ tự:** đặc biệt với rules, before_script và script.
7. **Xem cấu hình đã mở rộng:** dùng Pipeline Editor để kiểm tra nội dung sau khi GitLab giải quyết include, extends và **!reference**.
8. **Validate trước khi push:** chạy CI Lint hoặc Pipeline Editor để phát hiện đường dẫn sai, cấu trúc sai và keyword không hợp lệ.

Một section dùng chung nên nhỏ và có mục đích cụ thể. Nếu section chứa quá nhiều lệnh hoặc nhiều loại cấu hình không liên quan, mỗi job có thể phải tham chiếu một phần phức tạp và khó hiểu.

## 12. Ví dụ tổng hợp: dùng chung setup, rules và cleanup

Giả sử một repository có API và frontend. Cả hai job cần setup Node.js, không chạy trong scheduled pipeline, chạy trên merge request hoặc nhánh mặc định, và dọn thư mục tạm sau khi hoàn thành.

File ci/common.yml:

~~~yaml
.node_setup:
  before_script:
    - node --version
    - npm ci

.node_cleanup:
  after_script:
    - rm -rf .tmp/test-data

.shared_test_rules:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

File .gitlab-ci.yml:

~~~yaml
include:
  - local: "/ci/common.yml"

stages:
  - test

api_test:
  stage: test
  before_script:
    - !reference [.node_setup, before_script]
    - mkdir -p .tmp/test-data
  script:
    - npm run test:api
  after_script:
    - !reference [.node_cleanup, after_script]
  rules:
    - !reference [.shared_test_rules, rules]

web_test:
  stage: test
  before_script:
    - !reference [.node_setup, before_script]
    - mkdir -p .tmp/test-data
  script:
    - npm run test:web
  after_script:
    - !reference [.node_cleanup, after_script]
  rules:
    - !reference [.shared_test_rules, rules]
~~~

Kết quả:

- Cả hai job dùng cùng quy trình setup và cleanup.
- Rule đầu tiên loại scheduled pipeline.
- Merge request pipeline được thêm job.
- Pipeline trên nhánh mặc định được thêm job.
- Nếu cần thay đổi cách setup hoặc điều kiện chạy, chỉ cần sửa section trong ci/common.yml.
- Script test riêng của API và frontend vẫn nằm trong job tương ứng.

Trong thực tế, nếu setup thay đổi theo thành phần, hãy tạo section riêng cho API và frontend thay vì thêm nhiều điều kiện khó đọc vào một section dùng chung. Mục tiêu là chia sẻ phần thực sự giống nhau, trong khi giữ hành vi đặc thù của từng job rõ ràng.

## 13. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Pipeline báo không tìm thấy reference | Sai tên section, keyword hoặc khóa con | Kiểm tra đường dẫn **!reference** và cấu hình nguồn sau khi include được hợp nhất. |
| YAML editor báo !reference không hợp lệ | Schema YAML của editor không nhận custom tag | Cấu hình custom tag cho editor hoặc dùng Pipeline Editor/CI Lint để xác thực. |
| Báo config should be an array of | Đưa tham chiếu array vào keyword yêu cầu kiểu khác hoặc ghép array sai vị trí | Kiểm tra kiểu dữ liệu mà keyword đích yêu cầu; chỉ ghép array ở vị trí hỗ trợ. |
| Lệnh bị lặp hoặc chạy sai thứ tự | Tham chiếu nhiều section hoặc đặt lệnh riêng sai vị trí | Xem danh sách sau khi mở rộng và sắp xếp lại thứ tự. |
| Rule phía sau không được xét | Một rule phía trước đã khớp | Kiểm tra thứ tự rule; nhớ rule đầu tiên khớp sẽ quyết định. |
| Không tham chiếu được section trong file include | File include không được nạp hoặc đường dẫn/branch/ref sai | Kiểm tra include, quyền truy cập và cấu hình hợp nhất. |
| Input không hoạt động trong reference path | !reference không hỗ trợ input trong đường dẫn | Dùng đường dẫn tĩnh hoặc thiết kế template bằng CI/CD inputs theo cách được hỗ trợ. |
| Tham chiếu lồng nhau quá sâu | Vượt giới hạn 10 cấp trong script/before_script/after_script | Giảm tầng, gộp section hoặc chia lại đoạn dùng chung. |
| Full configuration có nhiều dấu gạch đầu dòng | Cách hiển thị mảng sau khi mở rộng reference | Kiểm tra cấu hình đã mở rộng và CI Lint; các dấu gạch đầu dòng lồng nhau có thể là cách hiển thị bình thường. |

Trong Pipeline Editor, tab **Full configuration** hiển thị cấu hình sau khi GitLab mở rộng include, extends, YAML anchors và **!reference**. Có thể dùng tab này để lần theo lệnh thực tế mà job nhận được. Nếu editor YAML bên ngoài đánh dấu custom tag là lỗi, điều đó chưa đủ kết luận pipeline sai; xác thực bằng công cụ của GitLab.

## 14. Checklist trước khi dùng !reference

- [ ] Section nguồn có tên rõ nghĩa và tồn tại trong cấu hình đã hợp nhất.
- [ ] Đường dẫn tham chiếu chỉ đúng job/section, keyword và khóa con.
- [ ] Kiểu dữ liệu của phần tham chiếu phù hợp với vị trí đích.
- [ ] Các array rules, script hoặc stages được ghép đúng cấu trúc và đúng thứ tự.
- [ ] Rule dùng chung được đặt trước/sau theo đúng thứ tự ưu tiên mong muốn.
- [ ] Section trong file include đã được nạp và người chạy pipeline có quyền đọc.
- [ ] Không dùng YAML anchors để tham chiếu xuyên file include.
- [ ] Không dùng input bên trong reference path hoặc dùng **!reference** làm input value.
- [ ] Tham chiếu lồng nhau trong script/before_script/after_script không vượt quá 10 cấp.
- [ ] Không đặt secrets trực tiếp trong section dùng chung của repository.
- [ ] Đã xem Full configuration để kiểm tra cấu hình sau mở rộng.
- [ ] Đã chạy CI Lint hoặc Pipeline Editor trước khi push thay đổi.

## 15. Tài liệu tham khảo

- [Optimize GitLab CI/CD configuration files](https://docs.gitlab.com/ci/yaml/yaml_optimization/) — YAML anchors, extends, **!reference**, nested references và cấu hình IDE.
- [Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — ví dụ tái sử dụng rules bằng **!reference**.
- [CI/CD inputs](https://docs.gitlab.com/ci/inputs/) — inputs có kiểu, array inputs và giới hạn khi kết hợp với **!reference**.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — cú pháp keyword trong .gitlab-ci.yml.
- [Pipeline editor](https://docs.gitlab.com/ci/pipeline_editor/) — xem cấu hình đầy đủ sau khi mở rộng các cơ chế tái sử dụng.

