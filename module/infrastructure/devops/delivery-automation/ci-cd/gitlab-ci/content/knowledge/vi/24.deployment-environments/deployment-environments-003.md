# Review app cho từng nhánh hoặc merge request

Bài học thuộc chương **Môi trường triển khai** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Review app là một môi trường triển khai tạm thời dành cho một nhánh hoặc merge request. Mỗi thay đổi có thể được đưa lên một URL riêng để nhóm phát triển, kiểm thử viên và người review xem ứng dụng đang hoạt động như thế nào trước khi merge. Khi merge request được đóng hoặc môi trường hết thời hạn, pipeline có thể dừng review app và xóa tài nguyên đã tạo.

Trong GitLab CI/CD, review app được quản lý bằng **dynamic environments**. Job triển khai khai báo **environment:name**, **environment:url**, **on_stop** và tùy chọn **auto_stop_in**. Job dừng môi trường dùng cùng tên environment và khai báo **environment:action: stop**. GitLab hiển thị environment và URL trong trang Environments, đồng thời có thể hiển thị liên kết review app trong merge request.

Sau bài học, bạn có thể:

- Giải thích review app và lợi ích của môi trường riêng cho từng nhánh hoặc merge request.
- Đặt tên environment và URL ổn định, duy nhất cho từng review app.
- Viết job deploy và stop bằng environment, on_stop và action: stop.
- Dùng auto_stop_in và thao tác thủ công để dọn môi trường tạm.
- Kết nối artifact hoặc container image từ job build sang job deploy.
- Hiển thị URL review app trong GitLab và merge request.
- Kiểm soát quyền truy cập, secrets, dữ liệu và tài nguyên của review app.
- Chẩn đoán trường hợp environment không được tạo, không có liên kết hoặc không được dừng.

## 1. Review app giải quyết bài toán nào?

Trong quy trình phát triển, một thay đổi thường cần được xem trước khi merge. Nếu tất cả nhánh dùng chung một môi trường staging, các thay đổi có thể ghi đè lẫn nhau và người review khó xác định phiên bản đang được kiểm tra.

Review app tạo một môi trường tạm cho từng nhánh hoặc merge request. Ví dụ, merge request !42 có thể được triển khai tại https://mr-42.review.example.com, còn merge request !57 dùng https://mr-57.review.example.com. Hai môi trường có thể chạy song song mà không ghi đè ứng dụng của nhau.

Luồng điển hình:

1. Developer tạo hoặc cập nhật branch và mở merge request.
2. Pipeline build và kiểm thử ứng dụng.
3. Job deploy tạo hoặc cập nhật môi trường review riêng.
4. GitLab ghi nhận environment và URL của ứng dụng.
5. Người review mở liên kết từ merge request để kiểm tra thay đổi.
6. Khi merge request đóng hoặc hết thời hạn, stop job xóa tài nguyên review.

~~~mermaid
flowchart TD
    A[Push branch hoặc cập nhật merge request] --> B[Build và test]
    B --> C[Deploy review app]
    C --> D[GitLab ghi nhận environment và URL]
    D --> E[Reviewer mở link trong merge request]
    E --> F{Merge request còn mở?}
    F -->|Có| G[Cập nhật review app khi có commit mới]
    G --> C
    F -->|Đóng hoặc merge| H[Stop review app]
    H --> I[Xóa namespace, service và dữ liệu tạm]
~~~

Review app phù hợp với giao diện web, API, dịch vụ demo, thay đổi schema có thể thử trong database tạm hoặc tính năng cần người dùng nghiệp vụ xác nhận. Nếu ứng dụng chỉ cần kiểm thử logic mà không cần môi trường chạy độc lập, job test thông thường có thể đủ.

## 2. Đặt tên environment cho từng merge request

Mỗi review app cần một tên environment ổn định trong suốt vòng đời của merge request. Tên đó được dùng khi deploy, stop và hiển thị trong GitLab.

Với merge request pipeline, có thể dùng:

**review/$CI_MERGE_REQUEST_IID**

CI_MERGE_REQUEST_IID là số định danh merge request trong project. Ví dụ, merge request !42 tạo environment review/42. Đây là cách đặt tên rõ ràng và tránh nhiều branch có tên chuẩn hóa giống nhau.

Với review app theo branch pipeline, có thể dùng:

**review/$CI_COMMIT_REF_SLUG**

CI_COMMIT_REF_SLUG chuẩn hóa tên branch để dùng trong URL hoặc tên tài nguyên. Tuy nhiên, slug có giới hạn độ dài và có thể khiến những branch tên dài hoặc khác nhau sau phần bị cắt trở nên giống nhau. Nếu cần phân biệt tuyệt đối, hãy dùng một định danh duy nhất khác trong hệ thống quản lý môi trường.

Không thay đổi tên environment giữa job deploy và stop. GitLab cần nhận diện hai job đang thao tác trên cùng một environment. Ví dụ, nếu deploy dùng review/42 nhưng stop dùng review/feature-login, stop job có thể không gắn với environment đã triển khai.

### Tạo URL cho review app

Một mẫu URL phổ biến là:

**https://mr-$CI_MERGE_REQUEST_IID.review.example.com**

Hệ thống hạ tầng cần cấu hình DNS, ingress hoặc reverse proxy để định tuyến tên miền này tới ứng dụng tương ứng. GitLab chỉ lưu và hiển thị URL đã khai báo; nó không tự tạo DNS record, chứng chỉ TLS hoặc route mạng.

Mỗi review app cần:

- Một hostname riêng hoặc một đường dẫn URL có định danh duy nhất.
- TLS hợp lệ nếu ứng dụng được truy cập qua HTTPS.
- Quy tắc xác thực để chỉ reviewer được phép xem khi nội dung không công khai.
- Tài nguyên backend riêng hoặc namespace được cô lập để tránh ghi đè giữa các MR.

## 3. Khai báo environment trong job deploy

GitLab nhận diện một deployment khi job có trường environment. Ví dụ tối thiểu:

~~~yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID" "$CI_COMMIT_SHA"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: https://mr-$CI_MERGE_REQUEST_IID.review.example.com
~~~

Khi job chạy thành công, GitLab tạo hoặc cập nhật environment có tên tương ứng và lưu URL. Script deploy-review.sh chịu trách nhiệm tạo workload thực tế trên Kubernetes, VM, PaaS hoặc nền tảng triển khai của tổ chức. Khai báo environment trong YAML không tự triển khai ứng dụng.

### Chỉ deploy trong merge request pipeline

Nếu review app được tạo cho mỗi merge request, hãy giới hạn job bằng rules:

~~~yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID" "$CI_COMMIT_SHA"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: https://mr-$CI_MERGE_REQUEST_IID.review.example.com
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

CI_MERGE_REQUEST_IID có trong ngữ cảnh merge request pipeline. Nếu job chạy trong branch pipeline thông thường, biến này không được cung cấp như trong MR pipeline. Vì vậy, hãy chọn đúng nguồn pipeline cho chiến lược đặt tên environment.

Nếu dự án dùng workflow:rules, cần cho phép tạo merge request pipeline. Ví dụ sau tạo MR pipeline và tránh pipeline branch trùng lặp khi branch đã có merge request:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'
~~~

Quy tắc này là một lựa chọn cấu hình; hãy điều chỉnh theo các nguồn pipeline khác mà dự án cần hỗ trợ như schedule, tag hoặc trigger.

## 4. Tạo job dừng review app bằng on_stop

Review app là môi trường tạm thời nên cần có đường dừng và xóa tài nguyên. GitLab liên kết job deploy với job dừng thông qua environment:on_stop.

Job dừng cần:

- Dùng đúng environment:name như job deploy.
- Khai báo environment:action: stop.
- Thực thi lệnh dọn tài nguyên thật trên nền tảng triển khai.
- Có when: manual nếu muốn người dùng có thể chủ động bấm Stop.
- Có rules tương ứng với job deploy để job dừng được tạo trong cùng pipeline.

Ví dụ:

~~~yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID" "$CI_COMMIT_SHA"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: https://mr-$CI_MERGE_REQUEST_IID.review.example.com
    on_stop: stop_review
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stop_review:
  stage: deploy
  script:
    - ./ci/stop-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    action: stop
  when: manual
  allow_failure: true
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

Ở đây:

- on_stop: stop_review chỉ định job GitLab dùng để dừng environment.
- environment:action: stop đánh dấu job là hành động dừng environment, không phải deployment mới.
- when: manual cho phép người có quyền chạy stop job thủ công.
- allow_failure: true giúp manual stop job không chặn pipeline thành công khi chưa cần dọn ngay.
- Hai job dùng cùng tên environment và cùng điều kiện rules.

Job stop cần nằm trong cùng stage với job deploy hoặc ở stage phía sau. Ví dụ đặt cả hai trong stage deploy giúp stop action hiện diện trong cùng pipeline ngay sau khi stage đó được xử lý. Nếu đặt stop ở stage sau, cần cân nhắc các stage trước đó có thể bị fail hoặc skipped khiến stop job không sẵn sàng.

Stop script phải idempotent: chạy nhiều lần vẫn kết thúc an toàn khi tài nguyên đã được xóa. Ví dụ, script có thể kiểm tra namespace tồn tại trước khi xóa và trả về thành công nếu không còn namespace.

## 5. Ví dụ pipeline hoàn chỉnh cho mỗi merge request

Ví dụ sau build ứng dụng, lưu đầu ra thành artifact rồi triển khai một review app riêng cho mỗi merge request. Tên và URL dựa trên MR IID:

~~~yaml
stages:
  - build
  - test
  - deploy

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

unit_tests:
  stage: test
  script:
    - ./ci/test.sh

deploy_review:
  stage: deploy
  needs:
    - job: build_app
      artifacts: true
    - job: unit_tests
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID" "$CI_COMMIT_SHA" dist/
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: https://mr-$CI_MERGE_REQUEST_IID.review.example.com
    on_stop: stop_review
    auto_stop_in: 1 week
  resource_group: review-$CI_MERGE_REQUEST_IID
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stop_review:
  stage: deploy
  script:
    - ./ci/stop-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    action: stop
  resource_group: review-$CI_MERGE_REQUEST_IID
  when: manual
  allow_failure: true
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

Các script build.sh, test.sh, deploy-review.sh và stop-review.sh là phần tích hợp với công cụ thực tế của dự án, không phải lệnh GitLab tự cung cấp.

Pipeline hoạt động như sau:

1. build_app tạo nội dung trong dist/ và upload artifact.
2. unit_tests chạy kiểm thử.
3. deploy_review lấy artifact từ job build qua needs:artifacts, sau đó triển khai lên môi trường có ID của merge request.
4. GitLab ghi environment name, URL, stop job và thời gian tự động dừng.
5. stop_review có thể được chạy thủ công hoặc được GitLab gọi khi environment cần dừng.

resource_group tuần tự hóa các thao tác trên cùng review environment. Nếu nhiều commit của cùng MR tạo pipeline gần nhau, deploy và stop không nên đồng thời sửa hoặc xóa cùng một namespace. Các MR khác nhau dùng resource group khác nhau nên vẫn có thể triển khai song song.

Trong dự án dùng container image thay cho artifact dist/, job build có thể push image gắn tag commit SHA. Job deploy lấy image đó và triển khai theo commit SHA hoặc digest để bảo đảm review app chạy đúng phiên bản đã build.

## 6. Tự động dừng khi merge request đóng hoặc hết hạn

Có hai cách phổ biến để dọn review app:

### Dừng theo vòng đời merge request

Khi merge request được merge hoặc đóng, GitLab có thể dừng review environment nếu job deploy khai báo on_stop và stop job có mặt trong pipeline với cấu hình tương ứng. Stop script phải thực sự xóa namespace, workload, route và dữ liệu tạm trên hạ tầng.

Để cơ chế này hoạt động ổn định:

- Stop job phải được tạo trong cùng pipeline với deploy job.
- environment:name của stop job phải trùng với deploy job.
- Stop job cần environment:action: stop.
- Hai job nên có cùng điều kiện rules hoặc only/except.
- Không để stop job bị loại khỏi pipeline bởi một rule khác.

Nếu pipeline bị hủy hoặc stop job không thể chạy, GitLab có thể không dọn được tài nguyên bên ngoài. Hãy có cơ chế dọn rác độc lập trên nền tảng triển khai.

### Dừng sau một khoảng thời gian bằng auto_stop_in

Khai báo auto_stop_in trong environment:

~~~yaml
environment:
  name: review/$CI_MERGE_REQUEST_IID
  url: https://mr-$CI_MERGE_REQUEST_IID.review.example.com
  on_stop: stop_review
  auto_stop_in: 1 week
~~~

GitLab đặt thời hạn tự động dừng environment sau khoảng thời gian đã chọn. Khi hết hạn, GitLab sử dụng stop action đã liên kết. Mỗi lần deployment thành công có thể làm mới thời hạn theo cấu hình auto-stop của environment.

auto_stop_in là cơ chế quản lý trạng thái environment trong GitLab. Script stop vẫn phải xóa tài nguyên thực tế trên cluster, cloud hoặc máy chủ. Nếu script chỉ in thông báo mà không dọn hạ tầng, GitLab có thể đánh dấu environment đã dừng trong khi workload vẫn còn chạy.

## 7. Tạo review app cho branch pipeline

Nếu muốn mỗi branch có review app ngay cả khi chưa mở merge request, có thể dùng branch slug thay cho MR IID:

~~~yaml
deploy_branch_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh "$CI_COMMIT_REF_SLUG" "$CI_COMMIT_SHA"
  environment:
    name: review/branch-$CI_COMMIT_REF_SLUG
    url: https://branch-$CI_COMMIT_REF_SLUG.review.example.com
    on_stop: stop_branch_review
    auto_stop_in: 3 days
  rules:
    - if: '$CI_COMMIT_BRANCH && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH'

stop_branch_review:
  stage: deploy
  script:
    - ./ci/stop-review.sh "$CI_COMMIT_REF_SLUG"
  environment:
    name: review/branch-$CI_COMMIT_REF_SLUG
    action: stop
  when: manual
  allow_failure: true
  rules:
    - if: '$CI_COMMIT_BRANCH && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH'
~~~

Ví dụ này tạo review app cho branch khác default branch. Hai job dùng cùng điều kiện rules; job deploy chạy theo mặc định on_success, còn job stop giữ when: manual ở cấp job vì rule khớp không ghi đè trường when. Nếu dự án đồng thời tạo branch pipeline và merge request pipeline, cần quyết định pipeline nào sở hữu review app. Nếu cả hai cùng deploy vào một environment, chúng có thể ghi đè nhau. Có thể ưu tiên MR pipeline khi branch đã mở MR, hoặc dùng hai namespace riêng.

Với branch review, việc xóa branch không nên được xem là bảo đảm duy nhất rằng hạ tầng đã được dọn. Kết hợp auto_stop_in, stop job và bộ dọn rác theo nhãn/tuổi tài nguyên để tránh namespace mồ côi.

## 8. Hiển thị URL review app trong merge request

Khi job deploy khai báo environment:url và deployment thành công, GitLab ghi URL vào environment. Với merge request pipeline, liên kết review app có thể hiển thị trong widget hoặc khu vực deployment của merge request, giúp reviewer truy cập trực tiếp.

Ví dụ:

~~~yaml
environment:
  name: review/$CI_MERGE_REQUEST_IID
  url: https://mr-$CI_MERGE_REQUEST_IID.review.example.com
~~~

Nếu URL chỉ xác định được sau khi hạ tầng cấp hostname, có thể dùng dotenv report để cập nhật URL:

~~~yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID"
    - echo "DYNAMIC_ENVIRONMENT_URL=$(./ci/get-review-url.sh "$CI_MERGE_REQUEST_IID")" > deploy.env
  artifacts:
    reports:
      dotenv: deploy.env
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: $DYNAMIC_ENVIRONMENT_URL
    on_stop: stop_review
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

GitLab đọc biến trong dotenv report sau khi job chạy và cập nhật URL environment. Trong ví dụ, get-review-url.sh cần trả về một URL hợp lệ trên một dòng. Không ghi token, password hoặc thông tin nhạy cảm vào dotenv report vì artifact report có thể được người có quyền truy cập pipeline đọc.

Nếu URL không xuất hiện trong merge request:

- Xác nhận pipeline là merge request pipeline.
- Kiểm tra deploy job có khai báo environment:url.
- Xác nhận job deploy thành công.
- Kiểm tra URL hợp lệ và có thể truy cập từ mạng của reviewer.
- Nếu dùng dotenv, xác nhận artifact report được upload và biến trùng tên với environment:url.

## 9. Bảo vệ review app và dữ liệu tạm

Review app thường chạy mã mới nhất từ branch hoặc merge request, đôi khi có nguồn từ fork. Vì vậy, môi trường này cần được cô lập và chỉ nhận quyền tối thiểu.

### Không cấp production secrets cho mã chưa tin cậy

- Không expose production token, cloud credential hoặc deploy key cho pipeline từ fork hoặc merge request không đáng tin cậy.
- Không tắt protected variable chỉ để review app deploy được.
- Dùng credential riêng có thời hạn và quyền giới hạn cho namespace review.
- Dùng environment-scoped variables như review/* khi cần cấu hình riêng, nhưng vẫn kiểm tra protected status và ref đủ điều kiện truy cập.
- Nếu cần credential truy cập registry hoặc cloud, cấp quyền push/deploy tối thiểu cho đúng project và namespace.

### Cô lập dữ liệu và tài nguyên

- Tạo namespace, database schema hoặc tenant riêng cho từng MR.
- Không sao chép dữ liệu production nhạy cảm vào review app; dùng dữ liệu giả lập hoặc đã ẩn danh.
- Giới hạn CPU, memory, số replica, thời gian sống và dung lượng storage.
- Giới hạn network egress và quyền truy cập dịch vụ nội bộ.
- Dùng TLS và cơ chế xác thực nếu review app không dành cho công chúng.
- Dọn database, volume, DNS record, load balancer và secret tạm khi stop.

### Kiểm soát quyền stop và truy cập

Người có quyền truy cập môi trường trong GitLab có thể xem thông tin environment và có thể thực hiện stop theo quyền được cấp. Hãy xác định rõ ai được xem ứng dụng, ai được deploy và ai được dừng môi trường. Review app có thể chứa tính năng chưa phát hành hoặc dữ liệu thử nghiệm; không mặc định rằng URL khó đoán là cơ chế xác thực.

## 10. Dọn tài nguyên và tránh môi trường mồ côi

GitLab quản lý trạng thái deployment và environment, nhưng không trực tiếp quản lý mọi tài nguyên cloud mà script tạo ra. Một namespace vẫn có thể tồn tại sau khi GitLab đánh dấu environment đã dừng nếu lệnh cleanup thất bại.

Một stop script tốt cần:

1. Nhận định danh environment (MR IID hoặc branch slug).
2. Kiểm tra tài nguyên thuộc đúng project và đúng review environment.
3. Xóa workload, service, ingress/route, database tạm và secret được tạo cho review app.
4. Xử lý trường hợp tài nguyên đã bị xóa trước đó như một thao tác thành công.
5. Ghi log kết quả nhưng không in credential.
6. Trả mã lỗi khác 0 khi cleanup không hoàn tất để GitLab ghi nhận stop job thất bại.

Ví dụ minh họa script cleanup cho Kubernetes:

~~~sh
#!/bin/sh
set -eu

mr_iid="$1"
namespace="review-mr-$mr_iid"

if kubectl get namespace "$namespace" >/dev/null 2>&1; then
  kubectl delete namespace "$namespace" --wait=true
else
  echo "Namespace $namespace does not exist; nothing to clean."
fi
~~~

Trong hệ thống thực tế, cần xác thực mr_iid là số và bảo đảm context Kubernetes đang trỏ đúng cluster/project. Không cho dữ liệu đầu vào tùy ý quyết định namespace hoặc lệnh shell.

### Có bộ dọn rác dự phòng

Không phải mọi pipeline đều chạy stop job thành công. Runner có thể mất kết nối, pipeline bị hủy hoặc script cleanup gặp lỗi. Một bộ dọn rác định kỳ có thể tìm tài nguyên mang nhãn project, MR IID và thời điểm tạo, sau đó xóa tài nguyên quá hạn theo chính sách.

Ví dụ nhãn tài nguyên:

- managed-by=gitlab-review-app
- project-id=$CI_PROJECT_ID
- merge-request-iid=$CI_MERGE_REQUEST_IID
- commit-sha=$CI_COMMIT_SHA

Bộ dọn rác cần có chế độ dry-run hoặc báo cáo trước khi xóa, giới hạn phạm vi theo project và kiểm tra tuổi tài nguyên. Không xóa tài nguyên chỉ dựa trên tên gần giống nếu thiếu nhãn xác nhận.

## 11. Chẩn đoán lỗi review app

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Không có environment trong GitLab | Job chưa khai báo environment hoặc deploy job chưa chạy thành công. | Kiểm tra YAML, rules và trạng thái job deploy. |
| Mọi MR cùng dùng một URL | Environment name hoặc hostname không chứa định danh duy nhất. | Dùng MR IID hoặc ID duy nhất; kiểm tra DNS/route. |
| Link review app không xuất hiện trong MR | Thiếu environment:url, pipeline không phải MR pipeline hoặc deploy thất bại. | Kiểm tra pipeline source, environment URL và trạng thái deployment. |
| Stop action không xuất hiện | Thiếu on_stop, sai tên job, stop job không nằm trong pipeline hoặc rules khác deploy job. | So sánh on_stop, environment:name và rules của hai job. |
| Stop job chạy nhưng environment vẫn còn workload | Script chỉ đổi trạng thái GitLab hoặc cleanup không xóa tài nguyên thực tế. | Kiểm tra script, namespace, service, route, database và quyền cloud. |
| MR đóng nhưng review app không dừng | Stop job không có trong pipeline hoặc job không chạy được. | Kiểm tra rules giống deploy, stage và log stop job; chạy thủ công nếu cần. |
| Environment hết hạn nhưng tài nguyên vẫn tồn tại | auto_stop_in chỉ kích hoạt stop action; script cleanup thất bại hoặc không đầy đủ. | Xem log stop job và dùng bộ dọn rác theo nhãn. |
| Hai pipeline ghi đè cùng review app | Deploy/stop chạy đồng thời hoặc tên environment trùng. | Dùng tên duy nhất và resource_group theo MR IID. |
| Review app không truy cập được | DNS, ingress, TLS, firewall hoặc ứng dụng không lắng nghe đúng port. | Kiểm tra hostname, certificate, route, service và log runtime. |
| Deploy job không có artifact/image | Thiếu needs:artifacts, artifact hết hạn hoặc image tag không đúng. | Kiểm tra build job, artifact path/expiry và tag/digest image. |
| Job từ fork không có credential | Variable protected không được cung cấp cho ref không protected. | Giữ nguyên bảo vệ; dùng môi trường và credential review có quyền tối thiểu theo chính sách. |

Khi debug, phân biệt ba lớp: trạng thái environment trong GitLab, trạng thái job deploy/stop và trạng thái tài nguyên trên nền tảng chạy. Một lớp thành công không bảo đảm hai lớp còn lại đã hoàn tất.

## 12. Quy trình thiết kế review app

Khi triển khai review app cho dự án:

1. **Chọn phạm vi:** mỗi merge request hay mỗi branch; quyết định pipeline nào chịu trách nhiệm deploy.
2. **Đặt tên duy nhất:** dùng CI_MERGE_REQUEST_IID cho MR hoặc một định danh branch phù hợp.
3. **Chọn URL và định tuyến:** cấu hình DNS wildcard, ingress/reverse proxy và TLS.
4. **Build ứng dụng:** tạo artifact hoặc image có thể truy vết bằng commit SHA/digest.
5. **Khai báo deploy environment:** đặt environment:name, url, on_stop và auto_stop_in.
6. **Khai báo stop job:** dùng cùng environment name, action: stop, rules tương ứng và script cleanup idempotent.
7. **Tránh tranh chấp:** dùng resource_group theo định danh review app để tuần tự hóa deploy/stop.
8. **Hiển thị liên kết:** xác nhận URL xuất hiện trong Environments và merge request.
9. **Giới hạn quyền:** không cấp production secrets cho mã chưa tin cậy; cô lập namespace, dữ liệu và network.
10. **Kiểm thử vòng đời:** deploy, cập nhật commit, stop thủ công, đóng MR và auto-stop.
11. **Dọn rác dự phòng:** có job hoặc bộ điều phối phát hiện và xóa tài nguyên mồ côi.

## 13. Tự kiểm tra

**Tình huống 1:** Hai merge request cùng triển khai vào environment review/$CI_COMMIT_REF_SLUG và có thể dùng chung slug. Điều gì có thể xảy ra và nên chọn tên nào?

Đáp án: hai MR có thể ghi đè cùng environment hoặc URL. Với MR pipeline, dùng review/$CI_MERGE_REQUEST_IID để tạo tên theo số MR duy nhất trong project.

**Tình huống 2:** Job deploy có on_stop: stop_review, nhưng nút Stop không xuất hiện. Bạn kiểm tra gì?

Đáp án: kiểm tra stop job có nằm trong cùng pipeline, có environment:name trùng deploy job, environment:action: stop, và có cùng rules/only/except với job deploy hay không.

**Tình huống 3:** GitLab đánh dấu environment đã stopped nhưng namespace Kubernetes vẫn tồn tại. Vì sao?

Đáp án: GitLab quản lý trạng thái environment, còn script stop chịu trách nhiệm xóa workload thực tế. Cần kiểm tra lệnh cleanup, quyền Kubernetes và log stop job; bổ sung bộ dọn rác dự phòng.

**Tình huống 4:** Vì sao không nên cấp production cloud credentials cho pipeline từ fork chỉ để tạo review app?

Đáp án: mã từ fork có thể không đáng tin cậy và có thể sử dụng credential để truy cập tài nguyên production. Dùng credential riêng có quyền tối thiểu và namespace review được cô lập.

**Tình huống 5:** auto_stop_in: 1 week đã được khai báo nhưng ứng dụng vẫn chạy sau một tuần. Điều gì cần kiểm tra?

Đáp án: kiểm tra environment có liên kết đúng on_stop, stop job có được tạo và chạy không, script có xóa tài nguyên thật không và cleanup có thất bại do quyền hoặc lỗi nền tảng không.

**Tình huống 6:** Reviewer không thấy URL review app trong merge request dù deploy job đã chạy. Điều gì cần xác minh?

Đáp án: xác nhận pipeline là merge request pipeline, deploy job khai báo environment:url, job hoàn thành thành công, URL hợp lệ và nếu dùng dotenv thì report đã được upload với biến đúng tên.

Review app biến mỗi nhánh hoặc merge request thành một môi trường có thể truy cập để kiểm tra trước khi merge. GitLab quản lý tên, URL, trạng thái và stop action; script triển khai chịu trách nhiệm tạo và xóa tài nguyên thật. Khi dùng định danh duy nhất, rules nhất quán, on_stop, auto_stop_in và quyền review riêng, nhóm có thể thử thay đổi độc lập mà vẫn kiểm soát được vòng đời môi trường.

## Tài liệu tham khảo

- [GitLab: Review apps](https://docs.gitlab.com/ci/review_apps/)
- [GitLab: Environments and deployments](https://docs.gitlab.com/ci/environments/)
- [GitLab CI/CD YAML syntax: environment](https://docs.gitlab.com/ci/yaml/#environment)
- [GitLab CI/CD job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab CI/CD resource groups](https://docs.gitlab.com/ci/resource_groups/)
