# Rà soát thay đổi .gitlab-ci.yml như mã có quyền thực thi

Bài học thuộc chương **Bảo mật pipeline** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

File **.gitlab-ci.yml** quyết định lệnh nào được chạy, Runner nào nhận job, biến nào được đưa vào môi trường, artifact nào được lưu và job nào có thể triển khai. Vì vậy, một thay đổi trong cấu hình CI/CD có thể trao thêm quyền cho mã nguồn, làm lộ secret hoặc bỏ qua bước kiểm soát phát hành. Cần rà soát file này như mã ứng dụng có quyền thực thi, với người review hiểu pipeline, quyền Runner và đường đi của secrets.

Không chỉ dòng YAML mới có thể thay đổi hành vi pipeline. Cấu hình có thể include file khác, gọi script trong repository, dùng Dockerfile, Makefile, package scripts hoặc image do bên ngoài cung cấp. Một thay đổi tưởng như nhỏ trong include, rules hoặc runner tags cũng có thể làm thay đổi toàn bộ phạm vi công việc được thực thi.

Sau bài học, bạn có thể:

- Nhận diện các điểm trong CI/CD có thể thực thi mã hoặc truy cập tài nguyên nhạy cảm.
- Bảo vệ .gitlab-ci.yml và các file pipeline liên quan bằng CODEOWNERS, protected branches và merge request approvals.
- Rà soát include, component, image, script và runner trước khi chấp nhận thay đổi.
- Đánh giá tác động của workflow, rules, needs, when và allow_failure đối với các bước bảo mật.
- Kiểm tra việc truyền secrets, artifacts, cache và quyền triển khai.
- Dùng CI Lint để xác nhận cấu hình hợp lệ và hiểu giới hạn của bước kiểm tra này.
- Xây dựng checklist review để ngăn thay đổi pipeline làm giảm mức bảo vệ của dự án.

## 1. Vì sao .gitlab-ci.yml là mã có quyền thực thi?

Khi pipeline chạy, GitLab phân tích cấu hình và giao job cho Runner. Runner thực thi script trong job container, shell hoặc môi trường executor tương ứng. Lệnh có thể đọc source, biến CI/CD, file được mount, cache và artifact; một số job còn có quyền push image, deploy hoặc gọi API.

Một merge request thay đổi pipeline có thể:

- Thêm lệnh gửi CI/CD variables hoặc file cấu hình tới một máy chủ bên ngoài.
- Thay image nền bằng image không đáng tin cậy có thể thực thi mã khi job khởi động.
- Chuyển job sang Runner có Docker socket hoặc privileged mode.
- Thay đổi rules để bỏ qua kiểm thử, scan hoặc approval gate.
- Làm artifact chứa dữ liệu nhạy cảm hoặc binary chưa được xác minh được chuyển sang job phát hành.
- Thêm include từ một repository hoặc URL bên ngoài có nội dung thay đổi ngoài quy trình review của dự án.
- Thay đổi môi trường deploy, branch/tag đích hoặc credential được sử dụng.

Do đó, review cấu hình pipeline cần xem xét cả **lệnh thực thi**, **danh tính và quyền của Runner**, **dữ liệu đầu vào/đầu ra** và **điều kiện tạo job**.

~~~mermaid
flowchart TD
    A[Thay đổi .gitlab-ci.yml hoặc file liên quan] --> B[GitLab hợp nhất cấu hình]
    B --> C[workflow và rules chọn pipeline/job]
    C --> D[Runner nhận job và chuẩn bị image/service]
    D --> E[script và mã trong repository được thực thi]
    E --> F[Đọc variables, secrets, cache và artifacts]
    E --> G[Push package/image hoặc deploy]
    F --> H[Nguy cơ lộ dữ liệu hoặc chiếm quyền]
    G --> I[Ảnh hưởng registry và môi trường]
~~~

Một pipeline có thể bắt đầu chạy ngay khi có commit hoặc merge request mới, trước khi merge request được phê duyệt. Vì vậy, yêu cầu Code Owner approval trước khi merge không tự ngăn mã chưa được review chạy trên Runner. Cần kết hợp bảo vệ secrets, Runner cô lập và quy tắc xử lý pipeline từ fork hoặc nguồn chưa tin cậy.

## 2. Phạm vi review phải bao gồm những file nào?

Rà soát .gitlab-ci.yml một mình có thể bỏ sót mã được gọi gián tiếp. Khi cấu hình thay đổi, hãy lần theo mọi file và thành phần mà pipeline sử dụng.

| Thành phần | Tác động cần xem xét |
|---|---|
| .gitlab-ci.yml | Khai báo workflow, stages, jobs, rules, variables, include và quyền deploy. |
| File YAML được include | Có thể thêm job, thay default, thay workflow hoặc cấu hình bảo mật. |
| Script trong ci/, scripts/ hoặc thư mục khác | Chứa lệnh thực tế được Runner thực thi. |
| Dockerfile và image entrypoint | Có thể chạy mã khi build hoặc khi job container khởi động. |
| Makefile, package scripts, build.gradle, pom.xml | Có thể thực thi lệnh trong các bước build/test. |
| File cấu hình deploy | Xác định cluster, namespace, cloud account, environment và quyền triển khai. |
| CODEOWNERS và cấu hình branch protection | Xác định ai phải review và có thể thay đổi pipeline. |
| Runner configuration và tags | Xác định executor, mức cô lập, quyền truy cập host và tài nguyên. |
| Component hoặc template bên ngoài | Có thể thay đổi hành vi pipeline khi phiên bản nguồn thay đổi. |

Ví dụ, một thay đổi chỉ thêm dòng sau vẫn cần review:

~~~yaml
include:
  - project: platform/ci-templates
    ref: main
    file: /templates/deploy.yml
~~~

Nội dung deploy thực tế nằm trong repository khác. Nếu nhánh main thay đổi, pipeline của dự án hiện tại có thể thay đổi hành vi dù merge request không sửa file YAML này. Với template quan trọng, nên tham chiếu phiên bản hoặc commit bất biến đã được review.

## 3. Bảo vệ file pipeline bằng CODEOWNERS

CODEOWNERS chỉ định nhóm hoặc người chịu trách nhiệm review những đường dẫn nhất định. Ví dụ ở file CODEOWNERS tại root:

~~~text
[Pipeline configuration]
/.gitlab-ci.yml @platform-security
/.gitlab/ @platform-security
/ci/ @platform-security
/scripts/deploy/ @release-engineering
~~~

Trong ví dụ:

- Thay đổi file pipeline chính cần người thuộc nhóm platform-security review.
- Các file YAML trong thư mục .gitlab/ và script trong ci/ cũng cần review bảo mật.
- Script triển khai thuộc trách nhiệm của nhóm release-engineering.

Để Code Owners trở thành yêu cầu phê duyệt, cần bật yêu cầu Code Owner approval trong cấu hình protected branch/merge request của dự án. Chỉ thêm CODEOWNERS không tự bảo đảm rằng merge request bị chặn nếu Code Owner chưa phê duyệt.

### Bảo vệ chính file CODEOWNERS

Nếu người sửa được phép xóa hoặc thay đổi quy tắc CODEOWNERS trong cùng merge request, họ có thể loại nhóm bảo mật khỏi luồng review. Vì vậy, chính file CODEOWNERS cũng phải được bảo vệ bằng quy tắc ownership thích hợp, và thay đổi về quyền review cần được kiểm tra bởi quản trị viên hoặc nhóm chịu trách nhiệm.

Các điểm cần xác minh:

1. CODEOWNERS được đặt tại vị trí GitLab nhận diện trong repository.
2. Pattern bao phủ .gitlab-ci.yml, thư mục include và script có thể được pipeline gọi.
3. Nhóm owner tồn tại và thành viên có thể nhận review.
4. Protected branch yêu cầu Code Owner approval.
5. Quy tắc không cho phép người không phù hợp tự bỏ qua approval.
6. Thay đổi CODEOWNERS cũng đi qua review bảo mật.

## 4. Bảo vệ nhánh và quy trình merge request

Pipeline cần được bảo vệ bằng quy trình thay đổi có kiểm soát:

- Bảo vệ default branch và các branch phát hành.
- Hạn chế push trực tiếp và force push; yêu cầu thay đổi qua merge request.
- Bật merge request approvals theo chính sách của nhóm.
- Bắt buộc Code Owner approval cho các file cấu hình và script nhạy cảm.
- Chỉ cho phép merge khi các pipeline bắt buộc đã thành công.
- Quy định ai được phép sửa approval rules và branch protection.
- Yêu cầu review lại khi có commit mới làm thay đổi phần đã được phê duyệt.

Review cần diễn ra trước khi merge vào branch được bảo vệ. Tuy nhiên, pipeline của merge request vẫn có thể chạy trước thời điểm merge. Với mã từ fork hoặc contributor chưa tin cậy, hãy cấu hình Runner và secrets theo mô hình không tin cậy; không cấp production credential chỉ vì merge request có reviewer.

### Phân biệt phê duyệt mã và phê duyệt triển khai

Code Owner approval cho thay đổi .gitlab-ci.yml xác nhận cấu hình đã được review. Protected environment và deployment approvals kiểm soát ai được triển khai vào môi trường nhạy cảm. Đây là hai lớp khác nhau:

| Lớp kiểm soát | Câu hỏi được trả lời |
|---|---|
| CODEOWNERS và MR approval | Ai phải xem xét thay đổi pipeline trước khi merge? |
| Protected branch/tag | Ai được cập nhật ref dùng cho phát hành? |
| Protected environment | Ai được triển khai vào môi trường cụ thể? |
| Deployment approval | Những ai phải phê duyệt một lần triển khai? |
| Runner protection | Job từ ref nào được phép dùng Runner bảo vệ? |

Không dùng một lớp thay thế cho lớp khác. Ví dụ, phê duyệt merge request không tự cấp quyền deploy production, và protected environment không ngăn mã độc chạy trong một job test không có quyền deploy.

## 5. Rà soát include, component và template bên ngoài

Include cho phép chia pipeline thành nhiều file hoặc dùng lại template. Nó cũng mở rộng phạm vi review vì cấu hình hiệu lực được tạo từ nhiều nguồn.

### Kiểm tra nguồn include

Với mỗi include, xác định:

- File đến từ local repository, project khác, remote URL hay component.
- Ai sở hữu repository hoặc URL nguồn.
- Ai có quyền thay đổi nội dung được include.
- Phiên bản/ref được chọn có thể thay đổi hay không.
- Có quy trình review và kiểm tra tương đương ở nguồn không.
- Thay đổi ở nguồn có thể thêm job, thay rules, thay image hoặc truy cập secret không.

Ví dụ include từ project khác:

~~~yaml
include:
  - project: platform/ci-templates
    ref: 4f3c2a1b9d8e7f6a5b4c3d2e1f0a987654321abc
    file: /templates/security-scan.yml
~~~

Tham chiếu commit SHA giúp cố định nội dung template cho lần chạy. Nếu dùng tag, hãy bảo đảm tag không thể bị di chuyển bởi người không có thẩm quyền. Không nên dùng nhánh thay đổi liên tục cho template nhạy cảm nếu dự án cần khả năng tái lập và review rõ ràng.

### Kiểm tra cách cấu hình được hợp nhất

GitLab hợp nhất các file include với cấu hình chính để tạo cấu hình pipeline cuối cùng. Một job có thể được định nghĩa ở nhiều nguồn; giá trị được hợp nhất theo quy tắc cấu hình GitLab và một số trường dạng danh sách có thể bị thay thế thay vì nối như người review dự đoán.

Khi review:

1. Mở cấu hình merged YAML hoặc dùng CI Lint để xem cấu hình sau include.
2. Kiểm tra job trùng tên, default, variables, stages và workflow.
3. Kiểm tra local config có ghi đè hoặc làm mất thuộc tính bảo mật từ template không.
4. Kiểm tra template mới có thêm quyền, service hoặc script nào.
5. Ghi nhận phiên bản include đã được review.

CI Lint giúp xác nhận cú pháp và cấu hình đã hợp nhất, nhưng không chứng minh nguồn include đáng tin cậy hoặc script an toàn.

## 6. Rà soát workflow, rules và các job bảo mật

Một thay đổi trong điều kiện chạy có thể vô hiệu hóa kiểm soát bảo mật mà không xóa job. Review không chỉ tìm job có tên security; cần xem job có thực sự được tạo trong đúng pipeline và có thể chặn phát hành khi phát hiện lỗi hay không.

### Kiểm tra workflow:rules

workflow:rules quyết định pipeline có được tạo hay không. Một rule mới có thể vô tình loại merge request pipeline, schedule hoặc pipeline từ nguồn cần kiểm tra.

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
~~~

Ví dụ này chỉ cho phép MR pipeline và pipeline của default branch. Nếu dự án cần tag, schedule hoặc trigger pipeline, các nguồn đó cần được bổ sung có chủ đích. Không sao chép rules mà không hiểu danh sách nguồn pipeline thực tế của dự án.

### Kiểm tra rules của từng job

~~~yaml
dependency_scan:
  stage: test
  script:
    - ./ci/dependency-scan.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

Khi review job scan, kiểm tra:

- Job có được tạo cho mọi nguồn pipeline cần bảo vệ không?
- Có rule nào làm job bị bỏ qua trên default branch hoặc release tag không?
- Có thay đổi nào chuyển job thành manual hoặc optional ngoài chủ đích không?
- Job có thể bị skip do dependency trong needs hoặc stage trước đó không?
- Job có thực sự làm pipeline thất bại khi phát hiện vấn đề nghiêm trọng không?

### Chú ý when và allow_failure

Các trường này có thể thay đổi ý nghĩa của một kiểm soát:

| Cấu hình | Tác động cần review |
|---|---|
| when: manual | Job cần thao tác thủ công; kiểm tra có được chạy trước khi merge/deploy hay không. |
| allow_failure: true | Job thất bại có thể không làm pipeline thất bại; không phù hợp cho gate bắt buộc nếu không có lý do rõ ràng. |
| when: always | Job có thể chạy ngay cả khi job trước đó thất bại; kiểm tra có thể tạo side effect hoặc deploy ngoài dự kiến. |
| rules:when | Có thể đặt hành vi manual/always/on_success theo từng điều kiện. |
| needs:optional | Job phụ thuộc có thể không tồn tại mà pipeline vẫn tiếp tục; kiểm tra có làm bỏ qua gate không. |

Nếu job scan chuyển từ bắt buộc sang optional, cần xác định ai phê duyệt thay đổi và biện pháp kiểm soát thay thế. Không coi việc job xuất hiện trong YAML là bằng chứng nó thực sự bảo vệ pipeline.

## 7. Rà soát image, script và dịch vụ được chạy

Job có thể thực thi mã ngay khi image được tải và khởi động, trước khi script chính bắt đầu. Vì vậy, cần review image, services và lệnh được gọi.

~~~yaml
test_application:
  image: node:22.11.0
  services:
    - name: postgres:16.6
      alias: database
  script:
    - npm ci
    - npm test
~~~

Các câu hỏi khi review:

- Image có nguồn đáng tin cậy và phiên bản được pin không?
- Có dùng tag di động như latest cho job nhạy cảm không?
- Image có chạy entrypoint hoặc mã không được kiểm soát không?
- Service có cần thiết và có mở cổng hoặc quyền truy cập không?
- Script được gọi có thay đổi trong cùng merge request không?
- Package manager có thể chạy lifecycle scripts khi cài dependency không?
- Có tải script trực tiếp từ internet rồi thực thi không?

Ưu tiên image từ registry được kiểm soát, phiên bản cụ thể hoặc digest khi cần tái lập. Nếu sử dụng script tải từ xa, hãy xác minh nguồn và tính toàn vẹn trước khi thực thi; không dùng lệnh tải rồi pipe trực tiếp vào shell mà không kiểm tra.

## 8. Rà soát Runner và mức cô lập

Runner là nơi mã pipeline thực sự chạy. Thay đổi tags hoặc executor có thể chuyển job sang máy có quyền cao hơn hoặc chia sẻ tài nguyên với workload khác.

~~~yaml
build_image:
  stage: package
  tags:
    - docker-privileged
  script:
    - docker build -t "$IMAGE_TAG" .
~~~

Tag trong YAML chỉ chọn Runner có tag tương ứng; nó không tự chứng minh Runner an toàn. Cần kiểm tra cấu hình Runner trong GitLab và hạ tầng:

- Runner có protected và chỉ nhận job từ ref được bảo vệ không?
- Runner có bị khóa vào đúng project/group cần thiết không?
- Executor là Docker, Kubernetes, shell hay loại khác?
- Có bật privileged mode hoặc mount Docker socket không?
- Job có thể truy cập host filesystem, network nội bộ hoặc credential của Runner không?
- Workspace và cache có được làm sạch hoặc cô lập giữa các job không?
- Có dùng Runner riêng cho mã từ fork hoặc contributor chưa tin cậy không?

### Rủi ro của privileged mode và Docker socket

Privileged container có quyền rộng hơn container thông thường. Docker socket binding có thể cho phép job điều khiển daemon trên host, tạo container với volume mount hoặc truy cập tài nguyên mà job bình thường không có.

Không chuyển job chạy mã từ merge request không tin cậy sang Runner privileged chỉ để build image nhanh hơn. Cân nhắc builder rootless, Runner ephemeral hoặc Runner chuyên dụng với quyền tối thiểu và chỉ nhận protected refs.

### Kiểm tra thay đổi tags

Nếu merge request đổi:

~~~yaml
tags:
  - shared-linux
~~~

thành:

~~~yaml
tags:
  - production-deployer
~~~

hãy xác định Runner mới có quyền truy cập gì, ai quản trị và job có thực sự cần chuyển môi trường hay không. Việc thay đổi tag có thể làm job chạy trên hạ tầng có credential khác.

## 9. Rà soát secrets và biến pipeline

Pipeline có thể nhận secret từ project/group CI/CD variables, external secret provider, file-type variable hoặc credential do Runner cung cấp. Một thay đổi script có thể đọc và gửi secret ra ngoài.

### Các kiểm tra bắt buộc

- Không hardcode token, password, private key hoặc kubeconfig trong YAML hay script.
- Chỉ cấp secret cho job cần sử dụng.
- Dùng protected variables cho ref được bảo vệ và masked/hidden khi phù hợp.
- Không giả định masked variable ngăn mọi cách rò rỉ; script vẫn có thể mã hóa, chia nhỏ hoặc gửi giá trị qua network.
- Không in toàn bộ environment, bật CI_DEBUG_TRACE hoặc shell tracing trong job có secret.
- Không lưu secret vào artifact, cache, dotenv report hoặc build image.
- Xoay vòng secret nếu merge request hoặc log đã làm lộ giá trị.

Masked chỉ giúp GitLab che giá trị khớp trong log theo quy tắc masking. Nó không ngăn mã độc sử dụng secret hoặc gửi dữ liệu qua một kênh khác. Protected controls giới hạn ref đủ điều kiện nhận biến; chúng cũng không thay thế việc cô lập pipeline từ fork.

### Không để tham số bên ngoài ghi đè kiểm soát

Pipeline variables được truyền từ API hoặc giao diện có thể có độ ưu tiên cao. Nếu bên gọi được phép đặt biến điều khiển rules, deploy hoặc bảo mật, họ có thể làm thay đổi hành vi pipeline.

Với tham số đầu vào có cấu trúc, cân nhắc pipeline inputs có type, options và validation. Hạn chế ai được truyền pipeline variables và không cho phép ghi đè predefined variables hoặc tên biến dùng làm ranh giới bảo mật.

## 10. Rà soát artifacts và cache

Artifacts và cache có thể chuyển dữ liệu từ job này sang job khác. Một thay đổi nhỏ trong paths, expiry, needs hoặc cache key có thể khiến dữ liệu không đáng tin cậy được sử dụng trong bước phát hành.

### Artifacts

~~~yaml
build_package:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
~~~

Kiểm tra:

- Artifact có chứa file cấu hình, credential, log nhạy cảm hoặc dữ liệu người dùng không?
- Job deploy có lấy artifact từ đúng job và đúng pipeline không?
- Có job nào tải artifact từ pipeline/ref không đáng tin cậy rồi phát hành không?
- Thời hạn lưu có phù hợp với mục đích và chính sách dữ liệu không?
- Artifact có được kiểm tra, quét hoặc ký trước khi triển khai không?

### Cache

Cache được thiết kế để tăng tốc, không phải nguồn dữ liệu phát hành đáng tin cậy. Job không tin cậy có thể thay đổi cache dùng chung nếu các pipeline chia sẻ key và storage.

- Tách cache theo project, nhánh hoặc mức độ tin cậy khi cần.
- Không lưu secrets, private keys hoặc file credential trong cache.
- Không dùng cache như nguồn duy nhất cho binary được triển khai.
- Kiểm tra thay đổi cache key, paths và policy push/pull.
- Build phải vẫn đúng khi cache trống hoặc bị xóa.

Nếu một job MR có thể ghi cache mà job release tin cậy đọc lại, hãy đánh giá nguy cơ cache poisoning. Đầu ra phát hành nên được build hoặc xác minh trong pipeline/ref đáng tin cậy.

## 11. Kiểm tra thay đổi có thể ảnh hưởng đến triển khai

Một thay đổi pipeline có thể mở rộng quyền deploy mà không sửa trực tiếp lệnh deploy. Rà soát các trường:

| Trường hoặc thành phần | Tác động |
|---|---|
| environment:name | Xác định môi trường được ghi nhận và có thể ảnh hưởng environment-scoped variables. |
| environment:url | Thay đổi đích reviewer hoặc nơi người dùng truy cập. |
| environment:action | Có thể tạo deployment hoặc stop environment. |
| resource_group | Điều phối job có thể cùng thay đổi một tài nguyên. |
| rules | Xác định ref và nguồn pipeline được phép deploy. |
| trigger | Có thể khởi chạy pipeline ở project khác. |
| id_tokens | Có thể cấp OIDC token để xác thực với dịch vụ ngoài. |
| secrets | Xác định credential được job yêu cầu từ secret provider. |
| tags | Chọn Runner và mức quyền thực thi. |

Với OIDC/id_tokens, kiểm tra audience, subject/claims và trust policy ở cloud provider. Không chỉ nhìn tên biến token; xác nhận cloud role chỉ cho phép project, ref, environment và job phù hợp.

## 12. CI Lint và giới hạn của kiểm tra cú pháp

CI Lint có thể phát hiện YAML không hợp lệ, lỗi cấu hình GitLab CI/CD và giúp xem cấu hình đã hợp nhất sau include. Có thể dùng giao diện CI Lint trong GitLab hoặc API để kiểm tra nội dung.

Ví dụ gọi CI Lint API với token có quyền phù hợp:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  --form "content=<.gitlab-ci.yml" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/ci/lint"
~~~

CI Lint hữu ích để:

- Xác nhận YAML có thể được phân tích.
- Phát hiện một số lỗi cú pháp và cấu hình job.
- Kiểm tra cấu hình đã hợp nhất trong các trường hợp API/phiên bản hỗ trợ.
- Thử cấu hình trước khi merge.

CI Lint **không** chứng minh:

- Script không chứa mã độc hoặc lệnh rò rỉ secret.
- Image và include đến từ nguồn đáng tin cậy.
- Runner có mức cô lập phù hợp.
- Job scan không bị bỏ qua trong các pipeline thực tế.
- Deployment chỉ chạy trên protected refs.
- Artifact và cache không chứa dữ liệu độc hại.

Vì vậy, CI Lint là một bước xác thực cấu hình, không thay thế review bảo mật của người có chuyên môn.

## 13. Checklist review một merge request thay đổi pipeline

Sử dụng checklist dưới đây khi merge request thay đổi .gitlab-ci.yml hoặc thành phần pipeline được gọi gián tiếp.

| Nhóm | Câu hỏi review |
|---|---|
| Phạm vi | Đã review tất cả include, script, Dockerfile, build file và config deploy liên quan chưa? |
| Ownership | CODEOWNERS có yêu cầu đúng nhóm review không? Chính file CODEOWNERS có được bảo vệ không? |
| Branch | Thay đổi có đi qua protected branch và approval rules không? |
| Workflow | Có nguồn pipeline nào bị loại ngoài chủ đích không? |
| Security jobs | Scan/test bắt buộc có còn chạy và có thể chặn pipeline khi cần không? |
| Includes | Nguồn và phiên bản include có đáng tin cậy, cố định và được review không? |
| Images | Image/service có nguồn đáng tin cậy và phiên bản được pin không? |
| Scripts | Lệnh mới có tải và thực thi mã bên ngoài, in secrets hoặc thay đổi quyền không? |
| Runner | Tags/executor có làm job chuyển sang Runner privileged hoặc có quyền cao hơn không? |
| Secrets | Job nào nhận secret? Protected/masked có phù hợp? Có nguy cơ lộ qua log/artifact/cache không? |
| Artifacts | Đầu ra có đến từ đúng job/ref và được xác minh trước khi deploy không? |
| Cache | Cache key/path/policy có tạo nguy cơ ghi đè hoặc poisoning không? |
| Deploy | Ref, environment, trigger, OIDC claims và approval có đúng phạm vi không? |
| Validation | CI Lint đã pass? Cấu hình merged YAML đã được xem? Các nhánh pipeline quan trọng đã được kiểm tra? |

### Ví dụ quyết định review

Một merge request thêm job sau:

~~~yaml
security_scan:
  stage: test
  script:
    - ./ci/security-scan.sh
  allow_failure: true
~~~

Tên job gợi ý đây là bước bảo mật, nhưng allow_failure cho phép pipeline tiếp tục khi scan thất bại. Reviewer cần hỏi liệu scan có phải gate bắt buộc hay chỉ là thông tin tham khảo. Nếu đây là gate phát hành, cần giữ hành vi thất bại chặn pipeline hoặc ghi rõ cơ chế phê duyệt ngoại lệ được quản lý ở nơi khác.

Một merge request khác thêm:

~~~yaml
before_script:
  - ./ci/prepare.sh
~~~

Đây là dấu hiệu đáng ngờ nếu prepare.sh đọc toàn bộ biến môi trường rồi gửi chúng tới máy chủ không tin cậy. Cần đọc nội dung script, xác định dữ liệu được truy cập và truyền đi, loại bỏ hành vi không cần thiết và kiểm tra log/pipeline đã chạy trước đó để đánh giá khả năng lộ secret.

## 14. Quy trình review và xử lý thay đổi rủi ro

Khi nhận merge request sửa pipeline:

1. Xác định mục đích thay đổi và job/môi trường chịu tác động.
2. Mở diff của .gitlab-ci.yml, tất cả file include và script liên quan.
3. Xem cấu hình merged YAML để hiểu job hiệu lực sau khi include.
4. Kiểm tra CODEOWNERS, protected branch và approval rules.
5. Theo dõi thay đổi workflow/rules để xác nhận các nguồn pipeline và gate bảo mật vẫn hoạt động.
6. Kiểm tra image, services, Runner tags, privileged mode, Docker socket và network.
7. Kiểm tra đường đi của variables, secrets, artifacts và cache.
8. Kiểm tra deployment, trigger, OIDC claims và protected environments.
9. Chạy CI Lint và các kiểm thử cấu hình an toàn.
10. Yêu cầu sửa hoặc giải trình mọi thay đổi làm giảm kiểm soát trước khi phê duyệt.
11. Sau khi merge, theo dõi pipeline đầu tiên và xác nhận các job bảo mật/deploy chạy đúng.

Nếu phát hiện secret đã bị gửi vào log, artifact hoặc endpoint không tin cậy, hãy coi đó là sự cố lộ credential: thu hồi hoặc xoay vòng secret, giới hạn truy cập log/artifact theo quy trình và kiểm tra các pipeline liên quan. Xóa dòng lệnh khỏi repository không làm secret đã lộ trở nên an toàn trở lại.

## 15. Tự kiểm tra

**Tình huống 1:** Merge request chỉ thay đổi một file include trong project khác. Vì sao vẫn cần review bảo mật ở dự án sử dụng template?

Đáp án: file include có thể thêm job, thay workflow/rules, image, variables hoặc quyền deploy. Nội dung đó trở thành một phần cấu hình hiệu lực của dự án; cần review nguồn, phiên bản và cấu hình merged.

**Tình huống 2:** CODEOWNERS chỉ định nhóm security cho .gitlab-ci.yml nhưng merge request vẫn được merge khi nhóm chưa phê duyệt. Cần kiểm tra gì?

Đáp án: xác nhận protected branch đã bật yêu cầu Code Owner approval, pattern CODEOWNERS khớp file và approval rules không cho phép bỏ qua yêu cầu.

**Tình huống 3:** Một job security scan được chuyển thành allow_failure: true. Điều gì cần xác định trước khi chấp nhận?

Đáp án: xác định scan là gate bắt buộc hay chỉ báo cáo. Nếu kết quả scan phải chặn merge hoặc phát hành, allow_failure có thể làm mất tác dụng của gate; cần có ngoại lệ được phê duyệt nếu thật sự cần.

**Tình huống 4:** Merge request từ fork cần build image nên được chuyển sang Runner có privileged mode. Rủi ro là gì?

Đáp án: mã không tin cậy có thể khai thác quyền privileged hoặc Docker socket để ảnh hưởng host và workload khác. Dùng Runner cô lập/ephemeral hoặc builder ít quyền hơn, không cấp credential production.

**Tình huống 5:** CI Lint báo cấu hình hợp lệ. Có thể kết luận script an toàn và không thể làm lộ secret không?

Đáp án: không. CI Lint kiểm tra cấu trúc và một số quy tắc cấu hình; nó không phân tích đầy đủ hành vi script, độ tin cậy image, quyền Runner hoặc đường đi của secret. Vẫn cần review bảo mật.

**Tình huống 6:** Một job MR có thể ghi cache mà job release tin cậy dùng lại. Nguy cơ và cách giảm thiểu là gì?

Đáp án: job không tin cậy có thể đầu độc cache để thay đổi dữ liệu đầu vào của job release. Tách cache theo mức độ tin cậy, không lưu secret và build/xác minh đầu ra phát hành trong pipeline/ref tin cậy.

Rà soát .gitlab-ci.yml như mã có quyền thực thi giúp phát hiện thay đổi có thể làm lộ secrets, mở rộng quyền Runner hoặc bỏ qua gate bảo mật trước khi chúng ảnh hưởng đến hệ thống. Kết hợp CODEOWNERS, protected branches, review cấu hình merged, CI Lint, cô lập Runner và kiểm soát đường đi của dữ liệu sẽ tạo quy trình thay đổi pipeline có thể kiểm tra và chịu trách nhiệm rõ ràng.

## Tài liệu tham khảo

- [GitLab: Code Owners](https://docs.gitlab.com/user/project/codeowners/)
- [GitLab: Protected branches](https://docs.gitlab.com/user/project/repository/branches/protected/)
- [GitLab: Merge request approvals](https://docs.gitlab.com/user/project/merge_requests/approvals/)
- [GitLab: CI/CD YAML syntax](https://docs.gitlab.com/ci/yaml/)
- [GitLab: CI Lint API](https://docs.gitlab.com/api/lint/)
- [GitLab: Secure your CI/CD](https://docs.gitlab.com/ci/pipeline_security/)
- [GitLab: Runner security](https://docs.gitlab.com/runner/security/)
