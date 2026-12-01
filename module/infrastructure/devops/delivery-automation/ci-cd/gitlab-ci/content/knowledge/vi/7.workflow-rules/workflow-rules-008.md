# when, allow_failure và biến được đặt theo từng rule

Bài học thuộc chương **workflow và rules** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong GitLab CI/CD, rules không chỉ quyết định job có xuất hiện trong pipeline hay không. Rule khớp đầu tiên còn có thể đặt thời điểm job chạy bằng when, quyết định mức ảnh hưởng của lỗi bằng allow_failure và cung cấp biến riêng cho job bằng variables. Hiểu cách các thuộc tính này phối hợp giúp bạn tạo job kiểm thử tùy chọn, bước triển khai cần phê duyệt và cấu hình khác nhau theo branch hoặc nguồn pipeline.

Sau bài học, bạn có thể:

- Giải thích thứ tự đánh giá rule và nguyên tắc chỉ áp dụng rule khớp đầu tiên.
- Chọn when phù hợp với điều kiện và trạng thái pipeline.
- Phân biệt job manual tùy chọn với job manual chặn pipeline.
- Đặt allow_failure ở cấp job hoặc từng rule và dự đoán ảnh hưởng đến trạng thái pipeline.
- Đặt biến theo rule để chọn môi trường, chiến lược hoặc tham số chạy job.

## 1. Rule khớp đầu tiên quyết định thuộc tính của job

GitLab đánh giá các mục trong rules theo thứ tự từ trên xuống. Mục đầu tiên có điều kiện khớp sẽ quyết định job có được thêm vào pipeline và các thuộc tính được áp dụng. GitLab dừng đánh giá sau mục khớp đầu tiên; các rule phía dưới không được kết hợp với rule đó.

Một rule có thể chứa nhiều điều kiện như if, changes hoặc exists. Khi một rule có nhiều điều kiện, tất cả điều kiện trong rule phải đúng để rule khớp. Khi đã khớp, các thuộc tính như when, allow_failure và variables của chính rule đó được áp dụng.

~~~yaml
run_checks:
  stage: test
  script:
    - ./run-checks.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
      when: on_success
      variables:
        CHECK_SCOPE: "push"
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: on_success
      variables:
        CHECK_SCOPE: "full"
    - when: never
~~~

Trong ví dụ:

- Nếu pipeline được tạo bởi push, rule đầu tiên khớp. Job chạy theo on_success và nhận CHECK_SCOPE=push.
- Nếu pipeline không phải push nhưng chạy trên default branch, rule thứ hai khớp. Job nhận CHECK_SCOPE=full.
- Nếu không rule nào phía trên khớp, rule cuối với when: never loại job khỏi pipeline.

Vì rule đầu tiên dừng quá trình đánh giá, nếu một pipeline push chạy trên default branch thì cả hai điều kiện đều đúng, nhưng job vẫn dùng CHECK_SCOPE=push. Nếu muốn trường hợp default branch được ưu tiên, hãy đổi thứ tự các rule.

~~~mermaid
flowchart TD
    A[Bắt đầu đánh giá rules] --> B{Rule 1 khớp?}
    B -->|Có| C[Áp dụng when, allow_failure, variables của Rule 1]
    B -->|Không| D{Rule 2 khớp?}
    D -->|Có| E[Áp dụng thuộc tính của Rule 2]
    D -->|Không| F{Rule tiếp theo khớp?}
    F -->|Có| G[Áp dụng thuộc tính của rule đó]
    F -->|Không| H[Không thêm job nếu không có rule khớp]
~~~

Đừng đặt các rule cùng một ý nghĩa ở nhiều vị trí với kỳ vọng GitLab sẽ ghép when của rule này với variables của rule khác. Hãy đặt các thuộc tính cần dùng cạnh điều kiện của rule tương ứng.

## 2. when quyết định thời điểm và điều kiện job chạy

when mô tả thời điểm GitLab cho phép job bắt đầu trong luồng pipeline. Nếu không chỉ định, job thường dùng on_success.

Trong rules:when, các giá trị thường dùng là:

| Giá trị | Hành vi |
|---|---|
| on_success | Chạy khi các job cần thiết trước đó hoàn tất thành công. Đây là giá trị mặc định nếu không có when khác. |
| on_failure | Chạy khi có job trước đó thất bại theo cách làm pipeline chuyển sang nhánh xử lý lỗi. |
| always | Chạy bất kể trạng thái thành công hay thất bại của các job trước đó, miễn các điều kiện phụ thuộc và cấu hình pipeline cho phép. |
| manual | Chờ người dùng có quyền bấm chạy job. |
| never | Không thêm job vào pipeline khi rule này khớp. |

when có thể đặt ở cấp job hoặc bên trong từng rule. Nếu rule khớp có when, giá trị đó được ưu tiên. Nếu rule khớp không đặt when, GitLab dùng when ở cấp job nếu có; nếu không có thì mặc định là on_success.

~~~yaml
deploy:
  stage: deploy
  when: on_success
  script:
    - ./deploy.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
    - when: never
~~~

Ở đây, when: manual trong rule khớp trên default branch ghi đè when: on_success ở cấp job. Các branch khác khớp rule never nên job không xuất hiện.

### Phân biệt on_failure và always

on_failure phù hợp cho bước xử lý khi pipeline thất bại, chẳng hạn gửi thông báo hoặc thu thập thông tin phục vụ điều tra. always phù hợp cho bước cần chạy sau cả thành công và thất bại, chẳng hạn lưu thông tin chẩn đoán hoặc dọn dẹp có kiểm soát.

~~~yaml
notify_failure:
  stage: report
  script:
    - ./notify-failure.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
      when: on_failure

collect_diagnostics:
  stage: report
  script:
    - ./collect-diagnostics.sh
  rules:
    - when: always
~~~

Lưu ý: job thất bại nhưng được đánh dấu allow_failure: true không làm pipeline chuyển sang trạng thái thất bại. Vì vậy, một job on_failure không được kích hoạt chỉ vì một job tùy chọn như vậy có trạng thái failed. Hãy phân biệt lỗi thực sự làm pipeline thất bại với lỗi được cho phép.

always cũng không có nghĩa job bỏ qua mọi quan hệ phụ thuộc. Nếu job khai báo needs, job vẫn phải đáp ứng các quan hệ cần chờ đó. Ngoài ra, job có thể không được chạy nếu bị hủy hoặc pipeline không thể tiếp tục do các điều kiện vận hành khác.

## 3. allow_failure quyết định lỗi có làm pipeline thất bại không

allow_failure cho GitLab biết lỗi của job có được phép xảy ra mà không làm pipeline thất bại hay không:

- allow_failure: false: lỗi job làm pipeline thất bại theo luồng thông thường.
- allow_failure: true: pipeline có thể tiếp tục dù job lỗi; GitLab thường hiển thị job với trạng thái cảnh báo hoặc failed được cho phép.

~~~yaml
optional_quality_check:
  stage: test
  script:
    - ./experimental-check.sh
  allow_failure: true
~~~

Job trên có thể thất bại mà pipeline vẫn tiếp tục. Cách này hữu ích khi thử nghiệm một kiểm tra mới hoặc chạy công cụ bổ sung chưa phải điều kiện phát hành. Với kiểm thử bắt buộc như unit test hoặc kiểm tra bảo mật phải chặn phát hành, hãy giữ allow_failure: false.

allow_failure có thể khai báo ở cấp job hoặc từng rule. Khi thuộc tính này được khai báo trong rule khớp, giá trị trong rule được ưu tiên so với giá trị ở cấp job. Nếu rule không khai báo, GitLab dùng giá trị ở cấp job hoặc giá trị mặc định tương ứng.

~~~yaml
security_scan:
  stage: test
  script:
    - ./security-scan.sh
  allow_failure: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      allow_failure: false
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      allow_failure: true
    - when: never
~~~

Trong ví dụ, job được cấu hình cho phép lỗi ở cấp job. Tuy nhiên, khi chạy trên default branch, rule đầu tiên đặt allow_failure: false, nên lỗi scan sẽ làm pipeline thất bại. Với merge request không thuộc trường hợp rule đầu tiên, rule thứ hai cho phép job thất bại mà pipeline vẫn tiếp tục.

### Manual job và giá trị mặc định của allow_failure

Đây là khác biệt quan trọng cần nhớ:

| Cách khai báo manual | Giá trị mặc định của allow_failure | Ý nghĩa |
|---|---:|---|
| when: manual ở cấp job, bên ngoài rules | true | Job manual tùy chọn; pipeline có thể tiếp tục mà không cần chạy job. |
| when: manual bên trong rule | false | Job manual chặn pipeline cho đến khi được chạy hoặc xử lý theo trạng thái phù hợp. |

Do giá trị mặc định khác nhau, nên khai báo tường minh allow_failure khi dùng when: manual trong rule.

~~~yaml
optional_preview:
  stage: deploy
  script:
    - ./deploy-preview.sh
  rules:
    - if: '$CI_COMMIT_BRANCH =~ /^feature\/.+$/'
      when: manual
      allow_failure: true

production_release:
  stage: deploy
  script:
    - ./deploy-production.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
~~~

optional_preview là bước tùy chọn: người dùng có thể chạy khi cần, nhưng pipeline không phải chờ bước này để được coi là hoàn tất. production_release là bước phê duyệt thủ công có tính bắt buộc: pipeline chờ người có quyền kích hoạt job; các bước sau trong luồng cũng bị chặn cho đến khi job được xử lý.

Không nên chỉ nhìn nhãn manual để kết luận pipeline có bị chặn hay không. Hãy kiểm tra allow_failure của rule khớp hoặc giá trị kế thừa từ cấp job.

## 4. Đặt biến theo từng rule bằng rules:variables

Khi một job cần chạy với tham số khác nhau theo branch, tag hoặc nguồn pipeline, có thể đặt variables trực tiếp trong rule. Chỉ các biến thuộc rule khớp đầu tiên mới được áp dụng cho job.

~~~yaml
deploy:
  stage: deploy
  variables:
    DEPLOY_ENV: "staging"
    DEPLOY_METHOD: "rolling"
  script:
    - ./deploy.sh --environment "$DEPLOY_ENV" --method "$DEPLOY_METHOD"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
      variables:
        DEPLOY_ENV: "production"
        DEPLOY_METHOD: "blue-green"
    - if: '$CI_COMMIT_BRANCH == "develop"'
      variables:
        DEPLOY_ENV: "staging"
        DEPLOY_METHOD: "rolling"
    - if: '$CI_COMMIT_BRANCH =~ /^release\/.+$/'
      variables:
        DEPLOY_ENV: "preproduction"
        DEPLOY_METHOD: "canary"
    - when: never
~~~

Job có hai biến mặc định ở cấp job. Khi branch là default branch, rule đầu tiên khớp và ghi đè hai biến đó thành cấu hình production. Rule này cũng đặt job thành manual bắt buộc. Khi branch là develop hoặc branch release phù hợp, các rule tương ứng chọn môi trường và phương thức triển khai khác. Branch không thuộc các trường hợp trên không có job deploy.

Các biến trong rule được thêm vào môi trường của job. Nếu cùng một tên biến được khai báo ở cấp job và trong rule khớp, giá trị trong rule được ưu tiên. Các biến này có phạm vi của job được tạo; chúng không tự động trở thành biến dùng chung cho tất cả job trong pipeline.

### Biến theo rule không phải nơi lưu secret

rules:variables phù hợp cho giá trị cấu hình không nhạy cảm như tên môi trường, chế độ kiểm thử, vùng triển khai hoặc cờ bật tính năng. Không đặt token, mật khẩu, private key hay thông tin xác thực vào YAML vì nội dung repository có thể được người có quyền đọc.

Với bí mật, hãy dùng CI/CD variables được bảo vệ, masked hoặc secret provider theo chính sách của hệ thống. Biến truyền từ pipeline hoặc nguồn có độ ưu tiên cao hơn có thể ghi đè một số giá trị được khai báo trong job; do đó, đừng dùng rules:variables như cơ chế duy nhất để khóa môi trường production. Hãy kết hợp kiểm soát ref, protected environment, quyền triển khai và phê duyệt phù hợp.

## 5. Kết hợp when, allow_failure và variables

Ba thuộc tính có thể cùng xuất hiện trong một rule. Mỗi thuộc tính giải quyết một câu hỏi khác nhau:

| Thuộc tính | Câu hỏi | Tác động |
|---|---|---|
| when | Job chạy lúc nào hoặc cần thao tác gì? | Chọn điều kiện chạy, chờ manual hoặc loại job khỏi pipeline. |
| allow_failure | Nếu job lỗi thì pipeline phản ứng ra sao? | Cho phép pipeline tiếp tục hoặc đánh dấu pipeline thất bại. |
| variables | Job cần chạy với cấu hình nào? | Cung cấp biến môi trường riêng cho job theo rule khớp. |

Ví dụ sau kết hợp cả ba thuộc tính cho quy trình triển khai:

~~~yaml
deploy_app:
  stage: deploy
  script:
    - ./deploy.sh "$DEPLOY_ENV" "$CI_COMMIT_SHORT_SHA"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
      variables:
        DEPLOY_ENV: "production"
    - if: '$CI_COMMIT_BRANCH == "develop"'
      when: on_success
      allow_failure: false
      variables:
        DEPLOY_ENV: "staging"
    - when: never
~~~

Ở default branch, job xuất hiện dưới dạng manual và chặn pipeline cho đến khi được chạy. Script nhận DEPLOY_ENV=production và đọc commit SHA trực tiếp từ biến CI_COMMIT_SHORT_SHA có sẵn trong môi trường job. Ở develop, job chạy tự động khi các bước trước thành công và nhận DEPLOY_ENV=staging. Các branch còn lại không có job deploy. Cách này giữ biến theo rule đơn giản, đồng thời tránh phụ thuộc vào việc một biến do rule đặt có tham chiếu đến biến khác hay không.

## 6. Những lỗi cấu hình thường gặp

| Cấu hình hoặc dấu hiệu | Vì sao xảy ra? | Cách xử lý |
|---|---|---|
| Rule cụ thể nằm sau rule tổng quát. | Rule tổng quát khớp trước và GitLab dừng đánh giá. | Đặt rule cụ thể trước rule bao quát; giữ fallback when: never ở cuối nếu cần. |
| Manual job bất ngờ chặn pipeline. | when: manual trong rule mặc định có allow_failure: false. | Đặt allow_failure: true nếu job thực sự tùy chọn. |
| Manual job không chặn pipeline dù là bước release. | Manual job ngoài rules mặc định cho phép lỗi (allow_failure: true) hoặc rule đã đặt true. | Đặt allow_failure: false rõ ràng cho bước cần phê duyệt. |
| Job lỗi nhưng pipeline vẫn thành công. | Job có allow_failure: true ở cấp job hoặc rule khớp. | Kiểm tra cả hai vị trí và giá trị của rule khớp. |
| Job nhận sai môi trường. | Rule khác khớp trước, hoặc biến của rule không được áp dụng vì điều kiện không đúng. | Kiểm tra thứ tự rule và xem giá trị biến trong job log mà không in secrets. |
| Job dùng biến mặc định thay vì biến theo rule. | Rule không khớp, hoặc biến không nằm trong rule khớp. | Kiểm tra điều kiện và vị trí khai báo variables. |
| Job thông báo lỗi không chạy sau một job lỗi. | Job nguồn được đánh dấu allow_failure: true, nên lỗi đó không làm pipeline đi vào nhánh on_failure. | Kiểm tra trạng thái cho phép lỗi của job nguồn. |
| Job không xuất hiện. | Không rule nào khớp hoặc rule khớp đặt when: never. | Đối chiếu CI_PIPELINE_SOURCE, branch, tag, changes và các biến được dùng trong điều kiện. |

Khi kiểm tra, hãy mở pipeline và xác định rule nào có khả năng khớp dựa trên nguồn, branch hoặc tag. Sau đó đọc when, allow_failure và variables ngay trong rule đó. Đừng chỉ nhìn giá trị ở cấp job vì thuộc tính trong rule khớp có thể ghi đè chúng.

## 7. Quy trình thiết kế rule cho job có nhiều chế độ

Khi một job có hành vi khác nhau theo môi trường hoặc loại pipeline, hãy thực hiện theo trình tự:

1. **Xác định các trường hợp:** liệt kê branch, tag, merge request hoặc nguồn pipeline cần hỗ trợ.
2. **Sắp xếp độ ưu tiên:** đặt trường hợp cụ thể trước trường hợp tổng quát vì GitLab dùng rule khớp đầu tiên.
3. **Chọn when:** quyết định job chạy tự động, chỉ khi có lỗi, luôn chạy, chờ manual hay không được đưa vào pipeline.
4. **Chọn allow_failure:** xác định lỗi có được phép hay phải chặn pipeline. Với manual job trong rule, ghi rõ giá trị để tránh nhầm mặc định.
5. **Đặt biến riêng:** khai báo rules:variables cho môi trường hoặc chế độ chạy; giữ secrets trong hệ thống quản lý bí mật.
6. **Thêm fallback:** dùng rule cuối when: never nếu job chỉ được phép xuất hiện trong các trường hợp đã liệt kê.
7. **Kiểm tra pipeline:** dùng CI Lint để xác nhận cú pháp, sau đó tạo pipeline trên các branch/ref đại diện và quan sát job, trạng thái manual, biến và kết quả lỗi.

Nên thử ít nhất một trường hợp mỗi rule, một trường hợp không khớp rule nào và một trường hợp có nhiều điều kiện cùng đúng. Cách kiểm tra này giúp phát hiện rule tổng quát che mất rule cụ thể hoặc biến môi trường được chọn sai.

## 8. Tự kiểm tra

**Tình huống 1:** Hai rule đều có thể khớp với pipeline hiện tại. GitLab áp dụng thuộc tính từ cả hai hay chỉ một?

Đáp án: chỉ rule khớp đầu tiên. GitLab dừng đánh giá khi tìm được rule đầu tiên thỏa điều kiện.

**Tình huống 2:** Job có when: manual trong rule nhưng không khai báo allow_failure. Job có mặc định tùy chọn không?

Đáp án: không. Manual job được tạo bởi rules:when mặc định có allow_failure: false, nên thường chặn pipeline cho đến khi được chạy. Đặt allow_failure: true nếu muốn job tùy chọn.

**Tình huống 3:** Job có allow_failure: true ở cấp job, nhưng rule khớp đặt allow_failure: false. Nếu job thất bại, pipeline có thất bại không?

Đáp án: có. Giá trị trong rule khớp được ưu tiên và lỗi job sẽ làm pipeline thất bại.

**Tình huống 4:** Job có biến DEPLOY_ENV=staging ở cấp job. Rule khớp khai báo DEPLOY_ENV=production. Script nhận giá trị nào?

Đáp án: production. Biến trong rule khớp ghi đè biến cùng tên ở cấp job.

**Tình huống 5:** Một job on_failure không chạy dù job kiểm thử trước đó hiển thị failed. Một khả năng cần kiểm tra là gì?

Đáp án: job kiểm thử có thể được đặt allow_failure: true. Khi đó lỗi được cho phép và không làm pipeline chuyển sang nhánh thất bại để kích hoạt job on_failure.

**Tình huống 6:** Bạn muốn job triển khai production cần người dùng phê duyệt, và lỗi triển khai phải làm pipeline thất bại. Cần khai báo gì trong rule?

Đáp án: đặt when: manual và allow_failure: false, đồng thời giới hạn rule vào ref hoặc điều kiện được phép triển khai production.

Khi đặt when, allow_failure và variables cạnh điều kiện của từng rule, cấu hình trở nên rõ ràng: job chạy khi nào, lỗi ảnh hưởng ra sao và môi trường nào được sử dụng. Đây là nền tảng để điều khiển pipeline GitLab CI/CD theo branch, merge request và quy trình phát hành có phê duyệt.
