# YAML hợp lệ nhưng cấu hình CI không hợp lệ

Bài học thuộc chương **Xử lý sự cố** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Một file .gitlab-ci.yml có thể đúng cú pháp YAML nhưng vẫn bị GitLab từ chối vì cấu trúc không tuân theo schema CI/CD, tham chiếu tới job hoặc stage không tồn tại, dùng keyword sai vị trí, hoặc tạo ra một đồ thị phụ thuộc không hợp lệ. Khi đó, YAML parser đã đọc được file, nhưng GitLab chưa thể tạo pipeline từ cấu hình.

Để xử lý đúng, cần phân biệt ba lớp lỗi:

1. **Lỗi cú pháp YAML:** file không thể được phân tích thành cấu trúc YAML.
2. **Lỗi cấu hình GitLab CI/CD:** YAML hợp lệ nhưng keyword, kiểu dữ liệu, tham chiếu hoặc quan hệ job không hợp lệ.
3. **Lỗi khi chạy job:** pipeline đã được tạo, nhưng Runner, shell, image, network, script hoặc dịch vụ phụ thuộc gặp lỗi.

Sau bài học, bạn có thể:

- Phân biệt lỗi YAML, lỗi schema/semantic của GitLab và lỗi runtime.
- Dùng CI Lint để kiểm tra cấu hình trước khi commit hoặc merge.
- Đọc merged YAML để truy vết lỗi đến file include hoặc cấu hình kế thừa.
- Chẩn đoán lỗi stage, needs, rules, workflow, extends và variables.
- Kiểm tra artifact, cache, image, service, environment và parallel matrix.
- Thu hẹp cấu hình lỗi bằng cách kiểm tra từng lớp thay đổi.
- Xác minh pipeline thực tế sau khi sửa và tránh tạo ra lỗi mới.

## 1. Ba lớp kiểm tra của một pipeline

GitLab không chỉ đọc file như một tài liệu YAML thông thường. Nó phải hiểu các keyword CI/CD, hợp nhất các file include, xác định job, tạo dependency graph và quyết định pipeline/job nào được tạo.

~~~mermaid
flowchart TD
    A[.gitlab-ci.yml và các file include] --> B{YAML parse được?}
    B -->|Không| C[Lỗi cú pháp YAML]
    B -->|Có| D[GitLab kiểm tra schema và cấu hình]
    D -->|Không hợp lệ| E[Lỗi keyword, kiểu dữ liệu, tham chiếu hoặc DAG]
    D -->|Hợp lệ| F[GitLab tạo pipeline và job]
    F --> G[Runner nhận job]
    G -->|Lỗi| H[Lỗi runtime: script, image, network, service]
    G -->|Thành công| I[Job hoàn tất]
~~~

| Lớp | Ví dụ | Nơi tìm nguyên nhân |
|---|---|---|
| YAML syntax | Thụt lề sai, dấu hai chấm hoặc quote không cân bằng, tab không hợp lệ. | YAML parser hoặc thông báo CI Lint về parsing. |
| GitLab CI configuration | Job dùng stage không tồn tại, needs tham chiếu job sai, extends không tìm thấy template. | CI Lint, merged YAML và thông báo validation. |
| Runtime | npm test trả mã lỗi, image không pull được, service chưa sẵn sàng. | Job log, Runner log, container/pod events và hệ thống phụ thuộc. |

Một lỗi runtime không làm cấu hình trở thành YAML không hợp lệ. Ngược lại, pipeline có thể bị GitLab từ chối trước khi Runner được gọi, nên không có job log để điều tra.

## 2. Bắt đầu bằng CI Lint

CI Lint là bước đầu tiên khi GitLab báo cấu hình không hợp lệ. Nó kiểm tra nội dung CI/CD theo parser và quy tắc cấu hình của GitLab, giúp phát hiện lỗi trước khi chạy pipeline.

Có thể mở CI Lint từ project:

1. Mở project GitLab.
2. Vào **Build → Pipeline editor** hoặc công cụ **CI Lint** theo giao diện phiên bản đang dùng.
3. Dán hoặc mở nội dung .gitlab-ci.yml.
4. Chạy validation.
5. Đọc lỗi đầu tiên và vị trí GitLab báo.
6. Nếu cấu hình dùng include, kiểm tra merged YAML/configuration để thấy cấu hình sau khi hợp nhất.

Tên và vị trí menu có thể thay đổi theo phiên bản GitLab. Có thể dùng CI Lint API trong tự động hóa nếu cần kiểm tra cấu hình trong CI hoặc công cụ nội bộ.

### CI Lint kiểm tra được gì?

- YAML có thể được phân tích hay không.
- Cấu trúc CI/CD và các keyword có hợp lệ theo GitLab hay không.
- Một số tham chiếu job/stage, quan hệ needs và cách hợp nhất include.
- Cấu hình có thể tạo pipeline theo ngữ cảnh kiểm tra hay không, nếu dùng chế độ mô phỏng phù hợp.

### CI Lint không chứng minh điều gì?

- Không chứng minh script thực thi thành công.
- Không chứng minh Runner có đủ tag, CPU, RAM hoặc quyền.
- Không chứng minh image/service tồn tại hoặc có thể tải.
- Không xác nhận secret, registry, network hay cloud credential hoạt động.
- Không chứng minh pipeline an toàn hoặc test có chất lượng.

Vì vậy, kết quả CI Lint thành công là điều kiện cần cho cấu hình, nhưng vẫn phải chạy pipeline và kiểm tra log sau khi sửa.

## 3. Ví dụ: YAML hợp lệ nhưng GitLab không chấp nhận stage

Xét cấu hình:

~~~yaml
stages:
  - build
  - test
  - deploy

unit_test:
  stage: testing
  script:
    - npm test
~~~

Đây là YAML hợp lệ. Tuy nhiên, job unit_test khai báo stage testing, trong khi danh sách stages chỉ có build, test và deploy. GitLab không tìm thấy stage testing, nên không thể tạo pipeline.

Sửa bằng cách dùng đúng tên stage:

~~~yaml
stages:
  - build
  - test
  - deploy

unit_test:
  stage: test
  script:
    - npm test
~~~

Tên stage phải khớp chính xác, kể cả chữ hoa/chữ thường. Nếu không khai báo stages, GitLab dùng thứ tự stage mặc định. Một job có thể bỏ trường stage và mặc định chạy ở stage test; tuy nhiên, khi dự án tự định nghĩa stages, hãy dùng tên nằm trong danh sách đó.

### Checklist kiểm tra stage

- Job có khai báo stage không?
- Tên stage có nằm trong danh sách stages không?
- Có lỗi chính tả hoặc khác biệt chữ hoa/chữ thường không?
- Stage có bị thay đổi bởi include hoặc cấu hình kế thừa không?
- Có job nào tham chiếu stage đã bị xóa hoặc đổi tên không?

## 4. Lỗi needs và dependency graph

needs tạo quan hệ phụ thuộc giữa các job để pipeline có thể chạy theo đồ thị thay vì chỉ chờ toàn bộ stage trước hoàn tất. Một tham chiếu sai hoặc quan hệ không hợp lệ có thể khiến GitLab từ chối cấu hình.

### Job được tham chiếu không tồn tại

~~~yaml
build_app:
  stage: build
  script:
    - ./ci/build.sh

test_app:
  stage: test
  needs:
    - build_application
  script:
    - ./ci/test.sh
~~~

Job được khai báo là build_app, nhưng needs lại tham chiếu build_application. GitLab không tìm thấy job có tên đó.

Sửa:

~~~yaml
test_app:
  stage: test
  needs:
    - build_app
  script:
    - ./ci/test.sh
~~~

### Job phụ thuộc bị loại khỏi pipeline bởi rules

Một job có thể được đưa vào pipeline trong khi job mà nó cần lại bị loại bởi rules, only/except hoặc điều kiện workflow. Khi dependency là tùy chọn theo nguồn pipeline, dùng needs:optional nếu đúng với ý nghĩa của luồng.

~~~yaml
build_preview:
  stage: build
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./ci/build-preview.sh

publish_preview:
  stage: deploy
  needs:
    - job: build_preview
      optional: true
  script:
    - ./ci/publish-preview.sh
~~~

optional: true cho phép pipeline hợp lệ khi build_preview không được tạo. Tuy nhiên, nếu job build là bắt buộc để publish, đánh dấu optional có thể che giấu lỗi thiết kế. Chỉ dùng khi job thực sự có thể vắng mặt trong một số loại pipeline.

Nếu tất cả dependency trong needs đều optional và không được tạo, job có thể chạy ngay như không có dependency. Hãy kiểm tra điều này để tránh publish khi không có artifact cần thiết.

### Kiểm tra thứ tự stage

needs thường liên kết job ở stage trước hoặc cùng stage để tạo DAG. Không dùng needs để phụ thuộc vào job ở stage phía sau. Nếu muốn chạy job không chờ stage trước, có thể dùng needs: [] khi thật sự không có dependency.

### Kiểm tra vòng phụ thuộc

Ví dụ sau tạo vòng:

~~~yaml
job_a:
  stage: test
  needs: [job_b]
  script: ./ci/a.sh

job_b:
  stage: test
  needs: [job_a]
  script: ./ci/b.sh
~~~

job_a chờ job_b, còn job_b chờ job_a. Không job nào có thể bắt đầu. Hãy vẽ dependency graph và bảo đảm quan hệ needs không tạo chu trình.

### Phân biệt needs và dependencies

- needs xác định quan hệ chạy và có thể điều khiển artifact được tải từ job nào.
- dependencies điều khiển artifact được tải từ các job stage trước trong mô hình stage-based.

Không nên dùng hai cơ chế một cách tùy tiện trong cùng job. Nếu dùng needs, khai báo artifacts: true/false rõ ràng cho từng dependency khi cần kiểm soát việc tải artifact.

## 5. Lỗi workflow:rules và job rules

workflow:rules quyết định pipeline có được tạo hay không. rules ở cấp job quyết định job có được đưa vào pipeline hay không và có hành vi when nào.

Hai lớp này có thể khiến pipeline không xuất hiện hoặc thiếu một job quan trọng dù YAML hợp lệ.

### Workflow loại bỏ mọi nguồn pipeline

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      when: never
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: never
~~~

Nếu không có rule nào cho phép pipeline và không có rule mặc định phù hợp, GitLab có thể không tạo pipeline cho sự kiện đang xảy ra. Xác định các nguồn cần hỗ trợ: push, merge request, schedule, tag, trigger hoặc pipeline từ project khác.

Ví dụ cho phép merge request và default branch:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
~~~

Đây chỉ là ví dụ. Dự án cần thêm rule cho tag hoặc schedule nếu các luồng đó là một phần của quy trình phát hành.

### Job không xuất hiện dù pipeline đã tạo

~~~yaml
deploy_staging:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == "develop"'
  script:
    - ./ci/deploy-staging.sh
~~~

Job chỉ được tạo khi branch là develop. Nếu pipeline chạy trên merge request hoặc tag, job có thể không xuất hiện. Điều này không phải lỗi YAML; đó là kết quả của điều kiện rules.

Khi debug:

1. Kiểm tra CI_PIPELINE_SOURCE.
2. Kiểm tra CI_COMMIT_BRANCH, CI_COMMIT_TAG và các biến được dùng trong biểu thức.
3. Xem thứ tự rules; GitLab áp dụng rule đầu tiên khớp.
4. Kiểm tra when và allow_failure trong rule khớp.
5. Kiểm tra workflow:rules có cho phép tạo pipeline hay không.

### Manual job và allow_failure

Một job có when: manual có thể được tạo nhưng chờ người dùng bấm chạy. Nếu job bắt buộc trước deploy mà cấu hình allow_failure không đúng, pipeline có thể tiếp tục hoặc chờ theo hành vi khác với mong đợi. Đọc trạng thái job trong pipeline graph và kiểm tra when/allow_failure ở đúng cấp cấu hình.

## 6. Lỗi extends, default và include

Pipeline có thể kế thừa cấu hình từ hidden jobs hoặc file include. Khi YAML hợp lệ nhưng template không tồn tại, extends không hợp lệ hoặc merge tạo ra giá trị ngoài dự kiến, GitLab sẽ báo lỗi cấu hình.

### extends tham chiếu template không tồn tại

~~~yaml
unit_test:
  extends: .node_test
  stage: test
  script:
    - npm test
~~~

Nếu không có job/template .node_test trong file hiện tại hoặc các include đã được nạp, GitLab không thể áp dụng cấu hình kế thừa.

Ví dụ template:

~~~yaml
.node_test:
  image: node:22
  before_script:
    - npm ci

unit_test:
  extends: .node_test
  stage: test
  script:
    - npm test
~~~

Tên hidden job bắt đầu bằng dấu chấm và không tự tạo job độc lập. Nó cung cấp cấu hình để job khác kế thừa.

### Hiểu cách merge cấu hình

Khi dùng extends, GitLab thực hiện reverse deep merge theo các quy tắc của nó. Hash/map có thể được hợp nhất theo key, trong khi một số giá trị dạng array như script, before_script, rules hoặc tags có thể bị thay thế bởi giá trị ở lớp kế thừa sau cùng thay vì nối theo mong đợi.

Ví dụ:

~~~yaml
.base:
  before_script:
    - echo "prepare"
  script:
    - echo "base command"

build:
  extends: .base
  before_script:
    - echo "custom prepare"
  script:
    - ./ci/build.sh
~~~

Job build dùng các array được khai báo trực tiếp ở job. Nếu cần giữ lệnh của template, hãy tổ chức template rõ ràng hoặc dùng YAML anchors/!reference theo cú pháp được GitLab hỗ trợ.

### Include không tải được

Các nguyên nhân thường gặp:

- Đường dẫn local sai hoặc file không tồn tại.
- Project include không tồn tại hoặc GitLab không có quyền đọc.
- Branch/tag/ref include không tồn tại.
- Remote URL không truy cập được hoặc trả về nội dung không phải YAML.
- Template dùng keyword không tương thích với phiên bản GitLab hiện tại.

Kiểm tra nguồn include và ref. Với template quan trọng, pin ref bất biến hoặc version đã được review thay vì dùng nhánh thay đổi liên tục.

### Xem merged YAML

Khi cấu hình có nhiều include, không chỉ đọc file .gitlab-ci.yml chính. Mở merged YAML/configuration trong Pipeline editor hoặc CI Lint để xem kết quả hợp nhất. Kiểm tra:

- Job có bị định nghĩa trùng tên không?
- default, variables, stages và workflow cuối cùng là gì?
- extends có nhận đúng template không?
- rules/script có bị thay thế ngoài dự kiến không?
- Include có ghi đè hoặc thêm job có cùng tên không?

## 7. Lỗi kiểu dữ liệu và vị trí keyword

YAML parser có thể chấp nhận một cấu trúc nhưng GitLab yêu cầu một kiểu cụ thể ở từng keyword.

### Script phải có dạng GitLab hỗ trợ

Ví dụ không đúng:

~~~yaml
build:
  stage: build
  script:
    command: npm run build
~~~

script không phải một map tùy ý. Dùng chuỗi hoặc danh sách lệnh:

~~~yaml
build:
  stage: build
  script:
    - npm run build
~~~

### Variables nên là giá trị chuỗi

~~~yaml
variables:
  ENABLE_CACHE: "true"
  RETRY_COUNT: "2"
  DEPLOY_REGION: "ap-southeast-1"
~~~

Biến CI/CD được truyền vào job dưới dạng chuỗi. Dùng quote cho giá trị giống boolean hoặc số để thể hiện rõ ý định và tránh khác biệt cách parser diễn giải scalar.

### Keyword đúng cấp

Một số keyword hợp lệ ở cấp root, một số ở cấp job. Ví dụ stages và workflow là cấu hình cấp pipeline; script, stage, needs là thuộc tính job. Đặt đúng tên nhưng sai cấp vẫn có thể khiến GitLab không nhận cấu hình như mong muốn.

~~~yaml
stages:
  - test

unit_test:
  stage: test
  script:
    - npm test
  variables:
    NODE_ENV: "test"
~~~

Không đặt script ở root với ý định dùng chung cho tất cả job. Nếu muốn dùng cấu hình mặc định, xem xét default:before_script hoặc hidden job kết hợp extends.

## 8. Lỗi artifacts, cache và dependencies

Các keyword artifact/cache có cấu trúc riêng. YAML hợp lệ không đảm bảo đường dẫn hoặc quan hệ job đúng.

### Artifact path sai hoặc không tồn tại

~~~yaml
build:
  stage: build
  script:
    - npm run build
  artifacts:
    paths:
      - build-output/
~~~

Nếu lệnh build tạo dist/ thay vì build-output/, job có thể thành công nhưng không upload được artifact mong đợi. Đây thường là lỗi runtime hoặc logic đường dẫn, không phải lỗi schema. Kiểm tra output thật trong workspace và log upload artifact.

### Job cần artifact nhưng không tải

~~~yaml
package:
  stage: package
  needs:
    - job: build
      artifacts: true
  script:
    - ./ci/package.sh dist/
~~~

Xác nhận job build khai báo artifact path đúng và job package lấy artifact từ đúng pipeline. Nếu dùng needs, kiểm tra artifacts: true/false theo mục đích.

### Cache key và paths

Cache không phải artifact và không bảo đảm luôn có mặt. Cấu hình cache path sai có thể khiến cache không được lưu hoặc khôi phục; thường cần kiểm tra log cache và filesystem của Runner. Build phải vẫn đúng khi cache trống.

## 9. Lỗi image, services và environment

Một số cấu hình được GitLab chấp nhận nhưng job thất bại khi Runner thực thi.

### Image không tồn tại hoặc không pull được

~~~yaml
test:
  image: registry.example.com/ci/node-test:22
  script:
    - npm test
~~~

Nếu registry yêu cầu authentication, Runner không có quyền đọc image hoặc tag không tồn tại, job có thể thất bại trước khi chạy script. Kiểm tra image reference, registry credential, certificate và network.

### Service alias hoặc readiness

~~~yaml
integration_test:
  image: alpine:3.20
  services:
    - name: postgres:16
      alias: db
  script:
    - ./ci/wait-for-db.sh db:5432
    - ./ci/integration-test.sh
~~~

GitLab có thể tạo job với service, nhưng ứng dụng vẫn lỗi nếu dùng hostname khác alias, service chưa sẵn sàng hoặc credential/database name không đúng. Kiểm tra service log và cơ chế readiness thay vì chỉ kiểm tra YAML.

### Environment name và URL

environment:name ghi nhận môi trường triển khai; environment:url cung cấp liên kết. Một URL hợp lệ về mặt cấu hình không bảo đảm DNS, ingress hoặc ứng dụng đã hoạt động. Nếu dùng dynamic URL qua dotenv report, kiểm tra report được tạo đúng và tên biến khớp với environment:url.

## 10. Lỗi parallel và matrix

parallel và parallel:matrix nhân số lượng job. Cấu hình có thể đúng cú pháp YAML nhưng matrix có thể dùng biến không hợp lệ, khai báo tổ hợp không như dự kiến hoặc tạo ra tên job trùng nhau.

Ví dụ:

~~~yaml
test_matrix:
  stage: test
  parallel:
    matrix:
      - NODE_VERSION: ["20", "22"]
        DATABASE: ["postgres", "mysql"]
  script:
    - ./ci/test.sh
~~~

Ví dụ tạo bốn job theo tổ hợp NODE_VERSION và DATABASE. Khi debug:

- Kiểm tra tên biến matrix hợp lệ theo quy tắc GitLab.
- Kiểm tra danh sách giá trị không rỗng và đúng kiểu.
- Kiểm tra tên job được tạo ra không va chạm với job khác.
- Kiểm tra needs có tham chiếu đúng job hoặc dùng cú pháp matrix dependency phù hợp.
- Kiểm tra tổng job không vượt giới hạn pipeline/project/instance.

Nếu chỉ muốn chia một job thành N bản sao không cần biến, dùng parallel: N. Nếu cần kết hợp biến, dùng parallel:matrix và kiểm tra preview pipeline sau khi thay đổi.

## 11. Quy trình debug từ lỗi đầu tiên đến pipeline chạy được

Khi GitLab báo .gitlab-ci.yml không hợp lệ, đi theo thứ tự sau để tránh sửa nhiều thứ cùng lúc:

1. **Lưu nguyên thông báo lỗi:** ghi message, file và dòng GitLab chỉ ra.
2. **Kiểm tra YAML parse:** sửa indentation, quote, colon hoặc cấu trúc YAML trước.
3. **Chạy CI Lint:** xác nhận lỗi còn lại thuộc cấu hình GitLab hay không.
4. **Xem merged YAML:** mở rộng các include và cấu hình extends.
5. **Kiểm tra root keywords:** stages, workflow, default, variables, include.
6. **Kiểm tra từng job:** tên, stage, script, image, services, rules, needs.
7. **Kiểm tra dependency graph:** job tồn tại, không tạo vòng và không tham chiếu job bị loại ngoài ý muốn.
8. **Kiểm tra kiểu dữ liệu:** map/list/string đúng với schema của keyword.
9. **Mô phỏng pipeline:** chọn nguồn pipeline/ref phù hợp nếu CI Lint hoặc Pipeline editor hỗ trợ simulation.
10. **Chạy pipeline thử:** xác nhận job được tạo và Runner có thể thực thi.
11. **Đọc job log:** nếu cấu hình hợp lệ nhưng job thất bại, chuyển sang điều tra runtime.
12. **Giữ diff nhỏ:** sửa một nhóm lỗi, lint lại và ghi nhận kết quả trước khi tiếp tục.

Không sửa đồng thời stage, rules, Runner tags và image nếu chưa biết lỗi nằm ở đâu. Một diff nhỏ giúp xác định nguyên nhân và tránh che lỗi cấu hình ban đầu.

## 12. Bảng tra cứu lỗi thường gặp

| Thông báo/dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| chosen stage does not exist | Job dùng stage chưa khai báo hoặc sai chính tả. | So sánh stage với danh sách stages. |
| undefined need hoặc job need không tồn tại | Tên job trong needs sai hoặc job không được tạo. | Kiểm tra tên job và rules; dùng optional: true chỉ khi dependency thực sự tùy chọn. |
| Job không xuất hiện trong pipeline | rules, only/except hoặc workflow:rules loại job/pipeline. | Kiểm tra pipeline source, ref và thứ tự rules. |
| extends không tìm thấy parent | Hidden job/template chưa được include hoặc sai tên. | Kiểm tra include và tên template trong merged YAML. |
| Include không tải được | Sai project/file/ref/URL hoặc quyền truy cập. | Xác minh nguồn include và quyền đọc. |
| script config should be a string or a nested array | script dùng sai kiểu hoặc cấu trúc lồng quá mức. | Dùng string hoặc array các lệnh hợp lệ. |
| Job tạo được nhưng artifact không có | Artifact path không đúng hoặc file không được tạo. | Kiểm tra output thật và artifacts:paths. |
| Job không pull được image | Image/tag sai, registry auth, CA hoặc network lỗi. | Kiểm tra image reference và quyền truy cập registry. |
| Service không kết nối được | Alias, port, readiness hoặc credential sai. | Kiểm tra service logs, alias và wait-for-service. |
| Pipeline không tạo do workflow | Không có rule cho nguồn pipeline hiện tại. | Thêm rule có chủ đích cho push/MR/tag/schedule cần hỗ trợ. |
| Matrix tạo job bất thường | Biến matrix hoặc tổ hợp giá trị không như dự kiến. | Kiểm tra preview, tên biến và giới hạn job. |
| YAML lint pass nhưng job fail | Lỗi runtime sau khi Runner nhận job. | Đọc job log và kiểm tra executor/dependencies. |

Thông báo cụ thể có thể khác theo phiên bản GitLab. Hãy ưu tiên message CI Lint và merged configuration của project thay vì chỉ tìm một chuỗi lỗi trên Internet.

## 13. Ví dụ thực hành: sửa một pipeline có nhiều lỗi cấu hình

Xét cấu hình sau:

~~~yaml
stages:
  - build
  - test
  - deploy

build_app:
  stage: compile
  script:
    command: npm run build

unit_test:
  stage: test
  needs:
    - build_application
  script:
    - npm test

deploy:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
  script:
    - ./ci/deploy.sh
~~~

YAML parser có thể đọc cấu trúc trên, nhưng GitLab không thể tạo pipeline đúng vì:

1. build_app dùng stage compile, không có trong stages.
2. script của build_app là map, không phải chuỗi hoặc danh sách lệnh.
3. unit_test tham chiếu build_application, trong khi job thực tế tên build_app.

Một phiên bản đã sửa:

~~~yaml
stages:
  - build
  - test
  - deploy

build_app:
  stage: build
  script:
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

unit_test:
  stage: test
  needs:
    - job: build_app
      artifacts: true
  script:
    - npm test

deploy:
  stage: deploy
  needs:
    - job: build_app
      artifacts: true
    - job: unit_test
      artifacts: false
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./ci/deploy.sh dist/
~~~

Sau khi sửa, chạy CI Lint và xem merged YAML. Tiếp theo chạy pipeline trên nhánh thử nghiệm để xác nhận dist/ thực sự được tạo, unit_test nhận đúng artifact nếu cần, và deploy chỉ chạy trên default branch. Nếu script test không cần artifact build, có thể tách dependency hoặc điều chỉnh test command theo cấu trúc dự án; không giữ needs chỉ vì muốn dùng cú pháp mới.

## 14. Phòng ngừa lỗi cấu hình

Để giảm lỗi trước khi merge:

- Dùng Pipeline editor/CI Lint khi thay đổi .gitlab-ci.yml.
- Giữ cấu trúc job nhất quán và dùng template đã được review.
- Pin include ref cho template quan trọng.
- Đặt tên stage và job rõ ràng, tránh trùng lặp.
- Kiểm tra rules cho push, merge request, tag và schedule.
- Dùng needs chỉ khi dependency được xác định rõ.
- Lưu artifact ở đúng path và kiểm tra output build.
- Tách cấu hình môi trường nhạy cảm khỏi job test thông thường.
- Review merged YAML khi dùng include hoặc extends.
- Thử cấu hình trên branch hoặc project thử nghiệm trước khi áp dụng rộng.

## 15. Tự kiểm tra

**Tình huống 1:** YAML parser báo thành công nhưng CI Lint báo job dùng stage package không tồn tại. Đây là lỗi lớp nào?

Đáp án: lỗi cấu hình GitLab CI/CD. YAML hợp lệ nhưng tên stage của job không nằm trong danh sách stages.

**Tình huống 2:** Job deploy có trong pipeline nhưng job build_app không xuất hiện. deploy dùng needs: [build_app]. Cần kiểm tra gì?

Đáp án: kiểm tra rules/only/except và workflow của build_app. Nếu build_app có thể vắng mặt theo thiết kế, dùng needs:optional chỉ khi deploy vẫn hợp lệ khi không có build output. Nếu build là bắt buộc, sửa điều kiện để build được tạo.

**Tình huống 3:** CI Lint pass nhưng job báo no such file or directory: dist/. Lỗi nằm ở đâu?

Đáp án: cấu hình đã qua bước lint; lỗi nằm ở runtime hoặc logic build/artifact. Kiểm tra build command có tạo dist hay không, working directory và artifact paths.

**Tình huống 4:** File chính không có job .node_test, nhưng job unit_test extends .node_test. Cần xem ở đâu?

Đáp án: kiểm tra include và merged YAML để xác nhận template có được nạp không, ref có đúng và tên parent có khớp không.

**Tình huống 5:** Pipeline không xuất hiện khi mở merge request, nhưng push pipeline vẫn chạy. Cần kiểm tra thành phần nào?

Đáp án: kiểm tra workflow:rules có cho phép CI_PIPELINE_SOURCE == merge_request_event hay không, đồng thời kiểm tra rule của job và cấu hình MR pipeline.

**Tình huống 6:** Pipeline tạo được nhưng hai job cùng ghi vào một môi trường staging và ghi đè lẫn nhau. Đây có phải lỗi YAML không?

Đáp án: không. Đây là lỗi thiết kế/đồng bộ khi chạy. Dùng resource_group để tuần tự hóa các job cùng tác động một tài nguyên và kiểm tra rules để tránh deploy ngoài dự kiến.

Khi YAML hợp lệ nhưng GitLab không tạo được pipeline, hãy kiểm tra schema và ngữ nghĩa CI/CD: stage, job references, rules, include, extends và kiểu dữ liệu. Khi pipeline đã được tạo, chuyển sang job log và Runner để điều tra lỗi runtime. Phân biệt đúng ba lớp này giúp sửa lỗi nhanh, giảm thay đổi không cần thiết và giữ cho pipeline hoạt động đúng với luồng phát hành của dự án.

## Tài liệu tham khảo

- [GitLab: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab: CI Lint](https://docs.gitlab.com/ci/yaml/lint/)
- [GitLab: CI Lint API](https://docs.gitlab.com/api/lint/)
- [GitLab: Pipeline editor](https://docs.gitlab.com/ci/pipeline_editor/)
- [GitLab: needs keyword](https://docs.gitlab.com/ci/yaml/needs/)
- [GitLab: Include configuration](https://docs.gitlab.com/ci/yaml/includes/)
- [GitLab: CI/CD expressions and rules](https://docs.gitlab.com/ci/jobs/job_rules/)
