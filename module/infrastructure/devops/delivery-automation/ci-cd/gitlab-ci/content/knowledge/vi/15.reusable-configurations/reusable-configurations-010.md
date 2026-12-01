# Kiểm tra cấu hình sau hợp nhất để tránh kế thừa ngoài dự kiến

Một file **.gitlab-ci.yml** có thể trông rất ngắn nhưng pipeline thực tế lại chứa nhiều job và thuộc tính được lấy từ file include, hidden job, **extends**, YAML anchor hoặc cấu hình mặc định. Khi một job chạy sai image, thiếu lệnh chuẩn bị, nhận sai biến hoặc có rule ngoài dự kiến, chỉ đọc file khai báo ban đầu thường không đủ để tìm nguyên nhân.

GitLab cung cấp chế độ xem cấu hình đầy đủ và CI Lint để kiểm tra cấu hình sau khi các phần được kết hợp. Bài này hướng dẫn đọc cấu hình đã hợp nhất, hiểu cách GitLab kế thừa mapping và sequence, nhận diện nguồn ghi đè và đối chiếu kết quả với pipeline thực tế.

## 1. Cấu hình nguồn và cấu hình sau hợp nhất

File **.gitlab-ci.yml** có thể tham chiếu nhiều nguồn cấu hình. Trước khi Runner nhận job, GitLab phải phân tích YAML, nạp các file **include**, giải quyết anchor và alias, áp dụng **extends**, **!reference**, **default**, **inherit** cùng các quy tắc hợp nhất.

Ví dụ, file chính có thể chỉ khai báo:

~~~yaml
include:
  - local: .gitlab/ci/common.yml

unit_tests:
  extends: .node_test
  script:
    - npm run test:unit
~~~

Nhưng job **unit_tests** có thể nhận **image**, **before_script**, **stage**, biến và các thuộc tính khác từ **.gitlab/ci/common.yml**. Cấu hình sau hợp nhất cho biết job cuối cùng có những thuộc tính nào sau khi GitLab áp dụng các quy tắc kế thừa.

Hãy phân biệt ba lớp:

| Lớp | Nội dung | Cách kiểm tra |
|---|---|---|
| Cấu hình nguồn | Những gì được khai báo trong .gitlab-ci.yml và các file include. | Mở từng file cấu hình trong repository. |
| Cấu hình sau hợp nhất | Kết quả sau khi nạp include, kế thừa và thay thế tham chiếu. | Pipeline editor, tab **Full configuration**, CI Lint hoặc GitLab CLI. |
| Pipeline thực tế | Job và hành vi được chọn cho một sự kiện, ref, biến và quyền cụ thể. | Tạo pipeline thử nghiệm và xem danh sách job, log cùng trạng thái. |

Một cấu hình sau hợp nhất hợp lệ vẫn có thể tạo tập job khác nhau tùy branch, tag, merge request, schedule hoặc biến đầu vào. Vì vậy, cần kiểm tra cả cấu hình đã mở rộng và pipeline được tạo trong ngữ cảnh cần hỗ trợ.

## 2. Xem Full configuration trong Pipeline editor

Trong GitLab, mở project rồi vào **Build > Pipeline editor**. Chọn tab **Full configuration** để xem cấu hình CI/CD đã được mở rộng thành một file kết hợp.

Tab này giúp kiểm tra:

- Nội dung từ các file **include** đã được đưa vào cấu hình.
- Job dùng **extends** đã hiển thị phần cấu hình được kế thừa và hợp nhất.
- YAML anchor và alias được thay bằng nội dung được tham chiếu.
- Các thẻ **!reference** được thay bằng phần cấu hình tương ứng.
- Cấu hình được trình bày thành một nội dung đầy đủ để dễ tìm kiếm và đối chiếu.

Có một giới hạn quan trọng: trong chế độ xem Full configuration, các điều kiện được đánh giá theo giả định một sự kiện push trên default branch. Đây là cách hiển thị hữu ích để kiểm tra cấu trúc, nhưng không đại diện cho mọi trường hợp runtime. Nếu **rules**, **include:rules**, **changes** hoặc biến pipeline làm thay đổi cấu hình theo sự kiện, hãy kiểm tra thêm bằng CI Lint và pipeline của đúng ref hoặc nguồn sự kiện.

Tab **Visualize** trong Pipeline editor có thể giúp xem stage, job và quan hệ **needs**. Nó bổ sung góc nhìn về luồng thực thi; tab này không thay thế việc đọc cấu hình đầy đủ khi cần tìm nguồn của một thuộc tính được kế thừa.

## 3. Dùng CI Lint để xác thực cấu hình

CI Lint kiểm tra cú pháp và tính hợp lệ của cấu hình GitLab CI/CD, đồng thời có thể giúp phát hiện lỗi trong cấu hình đã include hoặc kế thừa. Có thể mở CI Lint từ Pipeline editor hoặc khu vực CI/CD của project tùy phiên bản GitLab.

Quy trình kiểm tra cơ bản:

1. Mở CI Lint.
2. Chọn hoặc dán cấu hình cần kiểm tra theo khả năng của giao diện.
3. Chạy validation và đọc lỗi hoặc cảnh báo.
4. Mở phần cấu hình đã mở rộng nếu giao diện cung cấp.
5. Đối chiếu các job và thuộc tính quan trọng với ý định ban đầu.
6. Tạo pipeline thử trên branch hoặc sự kiện cần hỗ trợ để kiểm tra điều kiện runtime.

Nếu muốn biên dịch cấu hình ngay trong repository, GitLab CLI có lệnh:

~~~sh
glab ci config compile
~~~

Lệnh này chạy trong repository GitLab, giải quyết các **include** và làm phẳng job đã kế thừa thành YAML kết hợp để in ra standard output. Nó hữu ích khi review thay đổi hoặc so sánh cấu hình trước và sau một commit. Việc biên dịch không thay thế pipeline thử nghiệm với các biến, quyền và sự kiện thực tế.

Không nên chỉ dựa vào việc CI Lint báo hợp lệ để kết luận pipeline có hành vi đúng. CI Lint xác nhận cấu hình có thể được phân tích và tạo pipeline theo ngữ cảnh kiểm tra; nó không chứng minh lệnh trong job chạy thành công trên Runner.

## 4. Hiểu thứ tự hợp nhất của include

GitLab xử lý các file được khai báo trong **include** trước, rồi mới hợp nhất cấu hình chính từ **.gitlab-ci.yml**. Nếu nhiều file include khai báo cùng khóa, thứ tự include có ý nghĩa: file include sau có thể ghi đè cấu hình từ file trước. Cuối cùng, cấu hình trong file **.gitlab-ci.yml** chính được hợp nhất và có ưu tiên so với nội dung include.

Ví dụ có hai file:

**.gitlab/ci/base.yml**

~~~yaml
variables:
  LOG_LEVEL: info

build_app:
  stage: build
  script:
    - ./scripts/build.sh
~~~

**.gitlab-ci.yml**

~~~yaml
include:
  - local: .gitlab/ci/base.yml

variables:
  LOG_LEVEL: debug

build_app:
  script:
    - ./scripts/build.sh
    - ./scripts/write-manifest.sh
~~~

Trong cấu hình cuối:

- **LOG_LEVEL** ở file chính ghi đè giá trị **info** từ file include.
- Job **build_app** vẫn có **stage: build** từ file include.
- Danh sách **script** của file chính thay thế danh sách **script** từ include. Hai danh sách không tự động nối với nhau.

Khi cần thêm lệnh vào một **script** có sẵn, phải khai báo danh sách đầy đủ hoặc dùng cơ chế tham chiếu mảng phù hợp. Không giả định rằng GitLab tự nối từng phần tử của array khi merge include.

Các file include lồng nhau cũng được giải quyết đệ quy. Với nhiều nguồn cấu hình, hãy ghi lại thứ tự include và nguồn của mỗi job quan trọng để tránh một file được nạp sau âm thầm thay đổi giá trị đã khai báo trước.

## 5. Kiểm tra extends và quy tắc reverse deep merge

**extends** cho phép một job kế thừa cấu hình từ một hoặc nhiều job mẫu. GitLab thực hiện **reverse deep merge theo khóa**: các mapping được kết hợp theo từng khóa, trong khi giá trị của khóa không tự động được hợp nhất nếu chúng là sequence hoặc kiểu dữ liệu khác.

Ví dụ:

~~~yaml
.node_base:
  image: node:22-bookworm
  stage: test
  variables:
    NODE_ENV: test
    LOG_LEVEL: info
  before_script:
    - npm ci
  script:
    - npm test
    - npm run report

unit_tests:
  extends: .node_base
  variables:
    TEST_SUITE: unit
    LOG_LEVEL: debug
  script:
    - npm run test:unit
~~~

Job sau hợp nhất có các thuộc tính:

~~~yaml
unit_tests:
  image: node:22-bookworm
  stage: test
  variables:
    NODE_ENV: test
    LOG_LEVEL: debug
    TEST_SUITE: unit
  before_script:
    - npm ci
  script:
    - npm run test:unit
~~~

Đọc kết quả:

- **image**, **stage** và **before_script** được kế thừa từ **.node_base**.
- Mapping **variables** được merge theo khóa. **NODE_ENV** vẫn còn, **LOG_LEVEL** bị ghi đè và **TEST_SUITE** được thêm.
- **script** là sequence nên danh sách mới của job thay thế toàn bộ danh sách của template. Hai lệnh **npm test** và **npm run report** không còn trong job cuối.

Đây là nguồn gây lỗi thường gặp: người viết chỉ thêm một lệnh vào **script** của job con nhưng vô tình loại bỏ lệnh thiết lập hoặc kiểm tra quan trọng từ template.

### Nhiều parent trong extends

Một job có thể kế thừa từ nhiều parent:

~~~yaml
.base:
  image: alpine:3.22
  variables:
    APP_MODE: test
    LOG_LEVEL: info

.docker:
  tags:
    - docker
  variables:
    CONTAINER_MODE: "true"

container_tests:
  extends:
    - .base
    - .docker
  stage: test
  script:
    - ./scripts/test-container.sh
~~~

GitLab hợp nhất các parent theo thứ tự khai báo. Khi nhiều parent định nghĩa cùng một khóa, parent đứng sau có thể ghi đè parent trước; các khóa không xung đột vẫn được giữ lại. Job con lại có thể ghi đè các giá trị của parent.

**extends** hỗ trợ nhiều tầng kế thừa, nhưng nên giữ tối đa khoảng ba tầng để người review dễ lần theo nguồn. Nếu một job có nhiều parent, hãy kiểm tra tab Full configuration để xác nhận parent nào đang quyết định **image**, **tags**, **variables**, **rules** và các mảng lệnh.

## 6. Kiểm tra array có bị thay thế không

**extends** merge mapping nhưng không nối array. Các trường thường gặp có giá trị dạng sequence gồm:

- **script**
- **before_script**
- **after_script**
- **rules**
- **tags**
- **needs**
- **services**

Ví dụ template có rules:

~~~yaml
.branch_policy:
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: manual

release_check:
  extends: .branch_policy
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
  script:
    - ./scripts/check-release.sh
~~~

**release_check** chỉ còn rule kiểm tra tag. Hai rule từ **.branch_policy** bị thay thế vì job con khai báo một array **rules** mới. Nếu cần giữ các điều kiện cũ và thêm điều kiện mới, hãy chủ động kết hợp danh sách bằng **!reference** hoặc YAML anchor phù hợp, rồi xem lại cấu hình sau hợp nhất.

Không giả định mọi khóa đều có cùng quy tắc merge. Khi thay đổi một trường dạng danh sách, hãy kiểm tra kiểu dữ liệu của khóa trong tài liệu GitLab và xem kết quả cuối trong Full configuration.

## 7. Kiểm tra default và inherit

**default** cung cấp các giá trị mặc định cho job chưa khai báo keyword tương ứng. GitLab sao chép một keyword mặc định vào job nếu job chưa có keyword đó. Giá trị trong **default** không merge với giá trị cùng keyword được khai báo trong job.

Ví dụ:

~~~yaml
default:
  image: node:22-bookworm
  before_script:
    - npm ci
  retry: 1

lint:
  stage: test
  before_script:
    - npm run prepare-lint
  script:
    - npm run lint

unit_tests:
  stage: test
  script:
    - npm test
~~~

Kết quả:

- **unit_tests** nhận **image**, **before_script** và **retry** từ **default**.
- **lint** nhận **image** và **retry**, nhưng dùng **before_script** riêng. Lệnh **npm ci** trong **default** không được tự nối vào danh sách **before_script** của job.

**inherit:default** cho phép job chọn keyword mặc định nào được kế thừa:

~~~yaml
job_without_defaults:
  inherit:
    default: false
  script:
    - echo "No global default keywords"

job_with_selected_defaults:
  inherit:
    default:
      - image
      - retry
  script:
    - npm test
~~~

**inherit:variables** kiểm soát biến khai báo ở cấp cao nhất trong **.gitlab-ci.yml**:

~~~yaml
variables:
  GLOBAL_MODE: test
  LOG_LEVEL: info

isolated_job:
  inherit:
    variables: false
  script:
    - echo "Run without top-level YAML variables"

selected_variables_job:
  inherit:
    variables:
      - GLOBAL_MODE
  script:
    - echo "$GLOBAL_MODE"
~~~

Lưu ý: **inherit:variables** điều khiển việc nhận các biến mặc định từ khóa **variables** cấp cao nhất trong YAML. Nó không phải công tắc tắt mọi project, group, instance hoặc predefined variables.

## 8. Kiểm tra YAML anchor và !reference

Anchor và alias là cú pháp YAML để tham chiếu một nút dữ liệu trong cùng tài liệu YAML. Chúng hữu ích để tái sử dụng mapping hoặc sequence, nhưng không tạo cơ chế merge sâu của GitLab.

~~~yaml
.common_commands:
  script: &common_script
    - npm ci
    - npm run lint

lint_frontend:
  stage: test
  image: node:22-bookworm
  script: *common_script
~~~

Job **lint_frontend** nhận nguyên sequence được gắn anchor. Nếu job cần thêm lệnh riêng, sequence được khai báo tại job sẽ thay thế toàn bộ sequence được tham chiếu; hãy kiểm tra thứ tự lệnh sau khi hợp nhất.

**!reference** là cơ chế của GitLab để tham chiếu một phần cấu hình, kể cả cấu hình trong file được include:

~~~yaml
.shared_setup:
  before_script:
    - npm ci
    - node --version

unit_tests:
  stage: test
  before_script:
    - !reference [.shared_setup, before_script]
    - echo "Run unit test setup"
  script:
    - npm run test:unit
~~~

Khi dùng **!reference**, xem cấu hình Full configuration để hiểu danh sách sau khi GitLab thay tham chiếu. Trong một số trường hợp, phần mở rộng có thể hiển thị sequence lồng nhau với nhiều dấu gạch đầu dòng; hãy kiểm tra kiểu dữ liệu và kết quả job thay vì tự kết luận chỉ từ cách thụt dòng.

## 9. Quy trình truy vết một thuộc tính bất ngờ

Khi một job nhận cấu hình khác dự kiến, hãy truy vết theo trình tự:

1. **Xác định job và ngữ cảnh pipeline.** Ghi lại tên job, branch/tag, nguồn pipeline, biến đầu vào và ref của pipeline.
2. **Mở cấu hình nguồn.** Tìm định nghĩa job, **extends**, **default**, **inherit**, anchor, **!reference** và các file **include** có liên quan.
3. **Mở Full configuration.** Tìm job trong cấu hình sau hợp nhất và kiểm tra keyword đang có giá trị nào.
4. **Lần ngược nguồn của keyword.** Đối chiếu giá trị với file include, parent template, cấu hình job con hoặc **default**.
5. **Kiểm tra quy tắc array.** Nếu keyword là **script**, **rules**, **tags** hoặc **needs**, xác định array nào đã thay thế array trước.
6. **Kiểm tra include order.** Xác định file nào được nạp sau và liệu cấu hình gốc có ghi đè include hay không.
7. **Kiểm tra rule theo ngữ cảnh thực.** Full configuration giả định default branch push; chạy pipeline thử cho merge request, tag hoặc schedule nếu đó là trường hợp cần hỗ trợ.
8. **Sửa đúng nguồn.** Chỉ thay đổi template hoặc job sở hữu giá trị cần điều chỉnh, tránh tạo thêm override không cần thiết ở nhiều lớp.
9. **Chạy lại CI Lint và pipeline thử.** So sánh cấu hình trước/sau và xác nhận log của job thể hiện đúng image, biến, lệnh cùng điều kiện chạy.

Ví dụ bảng truy vết:

| Keyword bất ngờ | Nguồn cần kiểm tra trước |
|---|---|
| **image** | Job, extends parents, default:image, include |
| **before_script** | Job, template, default:before_script, !reference |
| **script** | Job con và array trong parent hoặc include |
| **rules** | Job con, parent template, include và nguồn pipeline |
| **variables** | Biến job, parent mappings, biến cấp cao nhất và CI/CD Variables trong Settings |
| **tags** | Job, parent template và default:tags |
| **needs** | Job con, template và các include định nghĩa job |

## 10. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Job mất lệnh chuẩn bị sau khi thêm extends | Job con khai báo before_script hoặc script mới, làm thay thế array của parent. | Dùng !reference, anchor hoặc khai báo đầy đủ danh sách lệnh. |
| Job nhận image khác dự kiến | Một parent hoặc file include khác ghi đè image; job có image riêng cũng bỏ qua default:image. | Kiểm tra Full configuration và lần theo thứ tự parent/include. |
| Biến từ template biến mất | Mapping variables ở cấp job hoặc parent bị ghi đè không đúng cấp. | Xem kết quả merge mapping và kiểm tra tên biến trùng nhau. |
| Job không còn chạy ở merge request | rules của job con thay thế toàn bộ rules từ template. | Kết hợp các rule cần thiết và kiểm tra pipeline merge request thật. |
| before_script mặc định không chạy | Job tự khai báo before_script; default không merge với keyword đó. | Đưa lệnh mặc định vào template hoặc tham chiếu lại trong job. |
| Cấu hình trong file chính không có hiệu lực | Một cấu hình khác hoặc cấu trúc YAML sai khiến người đọc hiểu nhầm nguồn ghi đè. | Xem thứ tự include và Full configuration; kiểm tra CI Lint. |
| Job chạy lại vẫn dùng cấu hình cũ | Job retry dùng snapshot cấu hình của pipeline được tạo trước đó. | Tạo pipeline mới sau khi sửa file include hoặc .gitlab-ci.yml. |
| Cấu hình hợp lệ nhưng tập job không đúng | Rule hoặc include có điều kiện được đánh giá theo nguồn/ref khác. | Kiểm tra pipeline với đúng nguồn sự kiện, ref và biến cần hỗ trợ. |

Một pipeline lưu cấu hình tại thời điểm được tạo. Khi chỉ retry một job, GitLab sử dụng cấu hình của pipeline đó; thay đổi file include sau khi pipeline đã tạo không tự cập nhật job retry. Tạo pipeline mới để kiểm tra thay đổi cấu hình.

## 11. Bài thực hành

Tạo repository thử nghiệm với các file:

~~~text
.gitlab-ci.yml
.gitlab/ci/
  defaults.yml
  test-templates.yml
~~~

Thực hiện các nhiệm vụ:

1. Đặt **default:image** và **default:before_script** trong **defaults.yml**, sau đó include file vào **.gitlab-ci.yml**.
2. Tạo hidden job **.node_test** trong **test-templates.yml** với **stage**, **variables**, **before_script** và **script**.
3. Tạo job **unit_tests** dùng **extends**, ghi đè một biến và thay danh sách **script**. Mở Full configuration để xác định các giá trị còn được kế thừa.
4. Thêm một parent thứ hai có **tags** và biến cùng tên, sau đó đổi thứ tự parent để quan sát nguồn nào thắng.
5. Khai báo **before_script** riêng ở một job và kiểm tra lệnh trong **default** còn xuất hiện hay không.
6. Thử **inherit:default: false** và **inherit:variables: false**; xác định chính xác những giá trị nào không còn được kế thừa.
7. Thêm **rules** vào job con để quan sát array rules của parent bị thay thế. Sau đó kết hợp lại rule cần dùng bằng **!reference**.
8. Chạy CI Lint, xem Full configuration và tạo pipeline riêng cho push branch, merge request và tag để so sánh.
9. Thay đổi file include rồi retry job cũ; sau đó tạo pipeline mới và xác nhận cấu hình mới được nạp.

Sau mỗi lần thử, ghi lại keyword, giá trị trước hợp nhất, nguồn cung cấp, giá trị cuối và cách bạn xác nhận kết quả.

## 12. Tự kiểm tra

- [ ] Tôi phân biệt được file cấu hình nguồn, cấu hình sau hợp nhất và pipeline thực tế.
- [ ] Tôi biết mở tab Full configuration trong Pipeline editor.
- [ ] Tôi hiểu Full configuration đánh giá điều kiện theo giả định default branch push.
- [ ] Tôi biết CI Lint kiểm tra cấu hình và vì sao vẫn cần pipeline thử nghiệm.
- [ ] Tôi giải thích được thứ tự merge của các file include.
- [ ] Tôi hiểu extends merge sâu mapping nhưng thay thế array.
- [ ] Tôi biết default không merge với keyword cùng tên khai báo ở job.
- [ ] Tôi phân biệt inherit:default và inherit:variables.
- [ ] Tôi biết cách kiểm tra anchor, alias và !reference sau khi mở rộng.
- [ ] Tôi truy vết được nguồn ghi đè của image, script, rules, variables và tags.

## Tài liệu tham khảo

- [GitLab Docs: Pipeline editor và Full configuration](https://docs.gitlab.com/ci/pipeline_editor/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Optimize GitLab CI/CD configuration files](https://docs.gitlab.com/ci/yaml/yaml_optimization/)
- [GitLab Docs: Use CI/CD configuration from other files](https://docs.gitlab.com/ci/yaml/includes/)
- [GitLab Docs: glab ci config compile](https://docs.gitlab.com/cli/ci/config/compile/)
