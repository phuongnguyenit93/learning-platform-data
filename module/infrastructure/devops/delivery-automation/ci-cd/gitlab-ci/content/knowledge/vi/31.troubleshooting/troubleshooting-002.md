# Không tạo pipeline hoặc job bị loại do workflow và rules

Trong GitLab CI/CD, một lần push có thể không tạo pipeline, hoặc pipeline đã xuất hiện nhưng thiếu một số job. Hai hiện tượng này thường liên quan đến cấu hình `workflow:rules` và `rules`. Muốn tìm đúng nguyên nhân, trước hết cần xác định GitLab dừng ở bước tạo pipeline hay ở bước chọn job.

`workflow:rules` quyết định một pipeline có được tạo hay không. Sau khi pipeline được chấp nhận, `rules` của từng job quyết định job đó có được đưa vào pipeline hay không. Cả hai loại điều kiện được đánh giá khi GitLab tạo pipeline, trước khi runner thực thi script. Vì vậy, một job không thể tạo ra biến dotenv rồi dùng biến đó để quyết định chính job hoặc job khác có được đưa vào pipeline hay không.

## 1. Phân biệt pipeline không được tạo và job không được thêm

Quy trình xử lý cấu hình có thể hình dung theo các bước sau:

```mermaid
flowchart TD
    A[GitLab nhận sự kiện hoặc yêu cầu tạo pipeline] --> B[Đọc và hợp nhất cấu hình CI/CD]
    B --> C{workflow:rules có cho phép không?}
    C -->|Không có rule khớp hoặc when: never| D[Không tạo pipeline]
    C -->|Có rule cho phép| E[Đánh giá rules của từng job]
    E --> F{Rule đầu tiên khớp?}
    F -->|Không có rule khớp| G[Loại job khỏi pipeline]
    F -->|Khớp với when: never| G
    F -->|Khớp và được thêm| H[Job xuất hiện trong pipeline]
    H --> I[Runner thực thi job theo stage và needs]
```

| Hiện tượng quan sát được | Lớp cần kiểm tra trước | Câu hỏi chẩn đoán |
|---|---|---|
| Push hoặc tạo tag nhưng không có pipeline mới | `workflow:rules`, sự kiện và ref | Có rule cấp pipeline nào khớp với nguồn sự kiện này không? |
| Merge request không có pipeline | `workflow:rules` và điều kiện bật MR pipeline | Cấu hình gốc `.gitlab-ci.yml` có rule khớp `merge_request_event` không? |
| Pipeline có nhưng thiếu một job | `rules` của job | Rule đầu tiên nào khớp, hoặc vì sao không có rule nào khớp? |
| Job có mặt nhưng đang chờ thủ công | `when: manual`, `allow_failure` | Đây có phải hành vi đã cấu hình có chủ đích không? |
| Pipeline báo job cần thiết không tồn tại | `needs` kết hợp với `rules` | Job được tham chiếu có thể bị loại trong cùng loại pipeline không? |
| Có hai pipeline cho cùng một lần push | `workflow:rules` và rule bao quát của job | Branch pipeline và merge request pipeline có cùng được cho phép không? |

Không nên bắt đầu bằng việc sửa script của job khi job chưa xuất hiện. Script chỉ chạy sau khi GitLab đã tạo pipeline và chọn job. Hãy xác định đúng tầng quyết định trước khi thay đổi điều kiện.

## 2. Hiểu nguồn pipeline và các biến dùng trong điều kiện

`CI_PIPELINE_SOURCE` cho biết sự kiện nào đã yêu cầu tạo pipeline. Một rule so sánh sai giá trị của biến này có thể loại pipeline hoặc job dù branch và commit đều hợp lệ.

| Giá trị thường gặp | Ý nghĩa | Tình huống kiểm tra |
|---|---|---|
| `push` | Pipeline được tạo bởi Git push, gồm push lên branch và tag | Phân biệt branch với tag bằng `CI_COMMIT_BRANCH` và `CI_COMMIT_TAG` |
| `merge_request_event` | Pipeline của merge request, gồm các loại MR pipeline được hỗ trợ | Kiểm tra rule bật MR pipeline ở cấu hình gốc |
| `schedule` | Pipeline được kích hoạt bởi lịch | Kiểm tra rule có vô tình chỉ cho phép `push` hay không |
| `web` | Người dùng chọn New pipeline trong giao diện GitLab | Kiểm tra rule có cho phép chạy thủ công từ giao diện không |
| `api` | Pipeline được tạo qua Pipelines API | Kiểm tra rule có cho phép nguồn API không |
| `trigger` | Pipeline được tạo bằng trigger token | Không nhầm với pipeline downstream thông thường |
| `pipeline` | Pipeline đa dự án được kích hoạt từ dự án khác | Kiểm tra điều kiện dành cho downstream pipeline |
| `parent_pipeline` | Pipeline con được kích hoạt bởi parent pipeline | Dùng nguồn này trong cấu hình pipeline con |
| `external_pull_request_event` | Sự kiện pull request từ một nền tảng bên ngoài được hỗ trợ | Kiểm tra nếu dự án tích hợp GitHub pull request |

Một số biến liên quan thường được dùng cùng `CI_PIPELINE_SOURCE`:

- `CI_COMMIT_BRANCH` có tên branch trong branch pipeline và schedule chạy trên branch. Biến này không có trong merge request pipeline hoặc tag pipeline, vì vậy điều kiện chỉ kiểm tra `CI_COMMIT_BRANCH` sẽ không bao gồm hai loại pipeline đó.
- `CI_COMMIT_TAG` có tên tag trong tag pipeline. Dùng biến này để nhận diện pipeline chạy trên tag.
- `CI_DEFAULT_BRANCH` là tên branch mặc định của dự án. So sánh với biến này giúp tránh ghi cứng `main` hoặc `master` khi cấu hình dùng được ở nhiều dự án.
- `CI_OPEN_MERGE_REQUESTS` chứa thông tin các merge request đang mở liên quan đến branch hiện tại. Biến này thường được dùng để chuyển từ branch pipeline sang merge request pipeline và tránh chạy cả hai cho cùng lần push.
- `CI_COMMIT_REF_PROTECTED` cho biết ref hiện tại có được bảo vệ hay không. Có thể kết hợp biến này với tag hoặc branch để giới hạn job phát hành.
- `CI_MERGE_REQUEST_ID` giúp nhận diện ngữ cảnh merge request. Trong child pipeline, `CI_PIPELINE_SOURCE` là `parent_pipeline`; không nên mong đợi nó giữ giá trị `merge_request_event` của pipeline cha.

Hãy đọc giá trị thực tế của nguồn và ref trong trang chi tiết pipeline hoặc log chẩn đoán an toàn. Đừng suy luận nguồn chỉ từ việc người dùng vừa push commit: pipeline có thể được tạo bởi lịch, API, trigger hoặc một pipeline khác.

## 3. Cách GitLab đánh giá workflow:rules

`workflow` là cấu hình cấp pipeline và được đánh giá trước các job. Khi có `workflow:rules`, GitLab duyệt danh sách rule theo thứ tự từ trên xuống. Rule đầu tiên khớp sẽ quyết định kết quả. Nếu không có rule nào khớp, pipeline không được tạo. Nếu rule khớp có `when: never`, pipeline cũng bị chặn.

Trong `workflow:rules`, `when` chỉ nên dùng với `always` hoặc `never`. Các thuộc tính dành cho job như `needs`, `allow_failure` và `start_in` không có tác dụng ở cấp workflow; không đặt chúng vào đây để điều khiển dependency hoặc cách chạy job.

Ví dụ sau cho phép pipeline merge request, branch push không gắn với merge request đang mở, tag push và pipeline theo lịch:

```yaml
workflow:
  rules:
    # Luôn cho phép pipeline của merge request.
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

    # Khi branch đã có MR, bỏ branch pipeline do push để tránh chạy trùng.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never

    # Cho phép push lên branch chưa có MR đang mở.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'

    # Cho phép pipeline được tạo bởi push tag.
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'

    # Cho phép pipeline theo lịch.
    - if: '$CI_PIPELINE_SOURCE == "schedule"'

    # Các nguồn chưa được liệt kê sẽ không tạo pipeline.
    - when: never
```

Đây là chính sách cho phép có chủ đích. Nếu nhóm cần tạo pipeline bằng giao diện, API, trigger token, multi-project pipeline hoặc child pipeline, hãy bổ sung rule cho nguồn tương ứng. Ví dụ:

```yaml
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - if: '$CI_PIPELINE_SOURCE == "api"'
    - if: '$CI_PIPELINE_SOURCE == "trigger"'
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
```

Đặt các rule cho phép này trước rule cuối `when: never`. Chỉ thêm nguồn mà quy trình phát hành thực sự sử dụng; danh sách cho phép quá rộng có thể tạo pipeline ngoài dự kiến.

### 3.1. Vì sao thứ tự rule quan trọng?

GitLab dừng ở rule đầu tiên khớp. Hãy đặt điều kiện loại trừ cụ thể trước điều kiện cho phép rộng. Ví dụ, nếu rule `if: '$CI_COMMIT_BRANCH'` đứng trước rule chặn branch đã có merge request, branch pipeline đã được cho phép và rule chặn phía dưới không còn được xét.

```yaml
workflow:
  rules:
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_OPEN_MERGE_REQUESTS'
      when: never
```

Trong ví dụ sai thứ tự này, rule đầu tiên có thể khớp với branch push có merge request đang mở. GitLab dừng ngay tại đó, vì vậy rule `when: never` không được áp dụng. Hãy đổi thứ tự như ví dụ workflow ở phần trước.

### 3.2. Bật merge request pipeline đúng vị trí

Để GitLab tạo merge request pipeline, file `.gitlab-ci.yml` của dự án phải có job rule hoặc workflow rule khớp với `CI_PIPELINE_SOURCE == "merge_request_event"`. Đặt điều kiện này trực tiếp trong file cấu hình gốc. Một rule chỉ xuất hiện bên trong file được `include` không đáp ứng yêu cầu bật merge request pipeline.

Ví dụ tối thiểu:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
```

Trong cấu hình thực tế, cần kết hợp ví dụ này với chính sách nguồn pipeline của dự án. Nếu chỉ cho phép MR và branch như trên, tag, schedule, API hoặc trigger có thể không được chạy.

## 4. Cách GitLab đánh giá rules của job

`rules` ở cấp job quyết định job có được thêm vào pipeline hay không. GitLab đánh giá từng rule theo thứ tự và dừng tại rule đầu tiên khớp. Nếu không có rule nào khớp, job bị loại khỏi pipeline. Nếu rule đầu tiên khớp đặt `when: never`, job cũng bị loại dù một rule phía sau có thể cho phép nó.

Ví dụ, job kiểm thử sau chạy trong merge request pipeline và branch mặc định:

```yaml
unit_tests:
  stage: test
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
```

Hai rule đầu là hai trường hợp cho phép độc lập. Rule cuối loại các nguồn hoặc ref còn lại. Khi thay đổi điều kiện, cần kiểm tra rằng mỗi loại pipeline mong muốn có ít nhất một rule cho phép.

### 4.1. Điều kiện trong cùng một rule và nhiều rule

Các điều kiện `if`, `changes` và `exists` đặt chung trong một rule được kết hợp theo phép AND: tất cả phải đúng thì rule mới khớp. Nhiều rule riêng biệt được xét theo thứ tự; mỗi rule có thể là một trường hợp cho phép khác nhau.

```yaml
frontend_tests:
  stage: test
  script:
    - npm ci
    - npm test
  rules:
    # Cần đồng thời là MR pipeline và có thay đổi ở frontend.
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - "frontend/**/*"

    # Hoặc là push vào branch mặc định.
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

    - when: never
```

Trong ví dụ, một merge request chỉ thêm tài liệu ngoài `frontend/` sẽ không tạo `frontend_tests`. Một push lên branch mặc định vẫn thêm job theo rule thứ hai, bất kể file thay đổi. Nếu muốn điều kiện file áp dụng cho cả hai trường hợp, phải đặt `changes` vào từng rule tương ứng.

### 4.2. Các biểu thức if thường dùng

```yaml
rules:
  - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  - if: '$CI_COMMIT_BRANCH =~ /^release-/'
  - if: '$CI_PIPELINE_SOURCE == "schedule"'
```

Các phép so sánh thường gặp:

- `==` và `!=` so sánh chuỗi, có phân biệt chữ hoa và chữ thường.
- `=~` và `!~` kiểm tra biểu thức chính quy. Với `rules:if`, biểu thức chính quy dùng cú pháp RE2 và được đặt giữa dấu `/`.
- `&&` biểu thị AND; `||` biểu thị OR. Có thể dùng ngoặc để làm rõ thứ tự đánh giá.
- `if: '$VARIABLE'` kiểm tra biến đã được đặt và có giá trị không rỗng.
- `if: '$VARIABLE == null'` kiểm tra biến chưa được định nghĩa; `if: '$VARIABLE == ""'` kiểm tra giá trị rỗng.

Giữ biến ở vế trái khi so sánh với chuỗi, ví dụ `$CI_COMMIT_BRANCH == "main"`. Bao biểu thức bằng dấu nháy đơn của YAML khi biểu thức có dấu hai chấm, ký tự đặc biệt hoặc dấu nháy lồng nhau để tránh lỗi phân tích YAML.

### 4.3. Điều kiện khi chạy thủ công

`when: manual` có nghĩa job được thêm vào pipeline nhưng chờ người dùng bấm chạy. Đây không phải trường hợp job bị loại. Khi `when: manual` được đặt trong một rule, `allow_failure` mặc định là `false`, khiến pipeline có thể chờ job thủ công. Hãy đặt giá trị rõ ràng để thể hiện ý định.

```yaml
deploy_production:
  stage: deploy
  script:
    - ./deploy.sh production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
```

Job này chỉ xuất hiện dưới dạng thủ công với tag được bảo vệ. Nếu muốn pipeline tiếp tục khi người dùng bỏ qua job, có thể đặt `allow_failure: true`; cần cân nhắc tác động đến trạng thái thành công của pipeline.

## 5. Kiểm tra rules:changes và rules:exists

Hai điều kiện này thường gây hiểu nhầm vì chúng phụ thuộc vào ref và loại pipeline.

### 5.1. rules:changes

`rules:changes` thêm job khi có ít nhất một đường dẫn trong danh sách thay đổi. Cách GitLab xác định thay đổi phụ thuộc loại pipeline:

- Với merge request pipeline, GitLab so sánh thay đổi với target branch của merge request.
- Với branch pipeline do push, GitLab so sánh với commit trước đó trên branch.
- Với pipeline không gắn với sự kiện Git push như schedule, tag hoặc pipeline chạy thủ công, `rules:changes` không có `compare_to` có thể đánh giá là đúng. Pipeline trên branch mới cũng có thể đánh giá là đúng.

Ví dụ chỉ xây dựng image khi file Docker có thay đổi trong merge request hoặc branch push:

```yaml
build_container:
  stage: build
  script:
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - Dockerfile
        - "docker/**/*"
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - Dockerfile
        - "docker/**/*"
    - when: never
```

Nếu job chạy theo schedule nhưng chỉ nên chạy khi branch khác branch chuẩn, hãy chỉ định ref so sánh bằng `compare_to`:

```yaml
scheduled_change_scan:
  stage: test
  script:
    - ./scripts/scan-changes.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - "**/*"
    - when: never
```

`compare_to` phải kết hợp với `paths`. Có thể dùng tên branch, tag hoặc ref đầy đủ như `refs/heads/main`. Nếu branch mặc định không phải `main`, hãy dùng tên đúng của dự án hoặc một biến được hỗ trợ. Với merged results pipeline, ref so sánh có thể bao gồm commit hợp nhất tạm thời; kết quả vì thế có thể khác kỳ vọng. Hãy thử với loại pipeline thực tế trước khi áp dụng rộng.

Các glob như `"**/*"` bắt đầu bằng `*` cần được đặt trong dấu nháy để YAML không hiểu nhầm là alias. Dùng `directory/**/*` khi muốn khớp file trong cả thư mục con.

### 5.2. rules:exists

`rules:exists` kiểm tra file hoặc đường dẫn có tồn tại trong repository tại ref đang được xét. Nó hữu ích khi một job chỉ áp dụng cho thành phần có cấu trúc hoặc manifest riêng.

```yaml
deploy_service:
  stage: deploy
  script:
    - ./deploy-service.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      exists:
        - services/catalog/deploy.yaml
    - when: never
```

Trong ví dụ này, job chỉ được thêm khi pipeline chạy trên branch mặc định và file `services/catalog/deploy.yaml` tồn tại. `exists` không kiểm tra artifact do job khác tạo ra vì rules được đánh giá trước khi job chạy. Với `include` từ dự án hoặc ref khác, cần chú ý ngữ cảnh repository mà GitLab dùng để tìm file; ngữ cảnh của file include có thể khác dự án đang chạy pipeline.

## 6. Tránh pipeline trùng giữa branch và merge request

Khi branch có merge request đang mở, một lần push có thể đồng thời kích hoạt branch pipeline và merge request pipeline. Nếu cả hai đều được cho phép, GitLab có thể tiêu tốn runner hai lần cho cùng một thay đổi.

Một chính sách phổ biến là:

1. Khi sự kiện là `merge_request_event`, tạo merge request pipeline.
2. Khi sự kiện là `push`, branch có merge request đang mở thì bỏ branch pipeline.
3. Khi sự kiện là `push`, branch chưa có merge request đang mở thì tạo branch pipeline.
4. Cho phép riêng tag, schedule và các nguồn khác mà dự án cần.

Ví dụ phần cốt lõi:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never
```

Điều kiện `CI_PIPELINE_SOURCE == "push"` trong rule chặn giúp tránh vô tình chặn schedule hoặc pipeline được kích hoạt qua API trên branch có merge request. Nếu nhóm muốn những nguồn này chạy, cần thêm rule cho chúng trước rule cuối.

Tránh dùng một rule cuối `- when: always` trong job để bao phủ mọi tình huống khi chưa có chính sách workflow rõ ràng. Rule bao quát này có thể thêm job vào cả branch pipeline và merge request pipeline. Khi cần giới hạn nguồn pipeline, hãy khai báo `workflow:rules` ở cấp pipeline và điều kiện cụ thể ở từng job.

## 7. Các lỗi cấu hình thường gặp

| Lỗi | Vì sao gây ra hiện tượng | Cách xử lý |
|---|---|---|
| Chỉ có rule cho `push`, nhưng đang xem MR pipeline | MR pipeline có `CI_PIPELINE_SOURCE=merge_request_event` | Thêm rule MR ở cấu hình gốc và các job cần chạy trong MR |
| Chỉ kiểm tra `CI_COMMIT_BRANCH` nhưng đang chạy tag | Tag pipeline không có `CI_COMMIT_BRANCH` | Kiểm tra `CI_COMMIT_TAG` hoặc `CI_PIPELINE_SOURCE == "push"` tùy mục tiêu |
| Rule `when: never` đứng sau một rule rộng đã khớp | GitLab dừng ở rule đầu tiên khớp | Đặt điều kiện loại trừ cụ thể trước điều kiện cho phép rộng |
| Không có rule cuối cho loại pipeline mong muốn | Không rule nào khớp nên job bị loại | Bổ sung điều kiện cho nguồn và ref thực tế |
| Dùng biến dotenv trong `rules:if` | Biến chỉ tồn tại sau khi job tạo dotenv artifact | Dùng predefined/project/group variable có sẵn khi tạo pipeline hoặc chuyển quyết định vào script |
| Dùng `changes` trong schedule mà không có `compare_to` | Không có push diff để so sánh; điều kiện có thể luôn đúng | Thêm `compare_to` và `paths`, hoặc giới hạn job theo nguồn pipeline |
| Dùng `exists` để kiểm tra artifact | Artifact chưa được tạo khi GitLab đánh giá rules | Kiểm tra file trong repository hoặc dùng dependency/script để kiểm tra artifact sau đó |
| Job downstream `needs` một job có thể bị loại | Job được tham chiếu không tồn tại trong pipeline hiện tại | Đồng bộ rules hoặc dùng `needs:optional` khi dependency thực sự là tùy chọn |
| Trộn `only/except` với `rules` | Hai cơ chế có hành vi mặc định khác nhau | Chuẩn hóa pipeline sang `rules` và kiểm tra các job không có điều kiện rõ ràng |
| Dùng `when: manual` nhưng tưởng job bị mất | Job có trong pipeline nhưng chờ thao tác thủ công | Mở rộng job trong pipeline và kiểm tra trạng thái manual cùng `allow_failure` |
| Chỉ thêm điều kiện MR trong file include | Cấu hình include không đáp ứng điều kiện bật MR pipeline | Đặt ít nhất một rule khớp `merge_request_event` trực tiếp trong `.gitlab-ci.yml` gốc |

### 7.1. Job được tham chiếu trong needs có thể không tồn tại

Nếu một job có `needs` tham chiếu đến job khác, nhưng job được tham chiếu bị loại bởi `rules`, GitLab có thể báo lỗi cấu hình vì dependency không tồn tại trong pipeline. Khi dependency là tùy chọn theo thiết kế, dùng `optional: true`:

```yaml
publish_docs:
  stage: deploy
  needs:
    - job: build_docs
      optional: true
  script:
    - ./publish-docs.sh
```

Chỉ dùng `optional: true` khi `publish_docs` vẫn có thể chạy đúng mà không cần `build_docs`. Nếu dữ liệu đầu vào bắt buộc, hãy sửa rules để hai job luôn cùng xuất hiện trong các loại pipeline cần thiết. `optional` không tạo lại job đã bị loại và cũng không thay thế việc thiết kế dependency.

### 7.2. Không trộn only/except và rules

`only` và `except` là cách cấu hình cũ. Một số job không khai báo điều kiện có mặc định khác với job dùng `rules`; trộn hai kiểu trong cùng pipeline có thể tạo branch pipeline và merge request pipeline với tập job không nhất quán. Khi bảo trì cấu hình, nên chuyển các job liên quan sang `rules` một cách có kiểm soát, sau đó xác nhận các nguồn pipeline cần hỗ trợ.

## 8. Quy trình chẩn đoán theo thứ tự

Thực hiện lần lượt các bước sau để khoanh vùng nguyên nhân mà không thay đổi nhiều điều kiện cùng lúc.

### Bước 1: Xác nhận pipeline có được tạo hay không

Mở Build > Pipelines và xác định có pipeline mới cho commit hoặc ref đang kiểm tra không. Nếu không có pipeline, ưu tiên kiểm tra `workflow:rules`, sự kiện kích hoạt và thiết lập cấu hình CI/CD của dự án. Nếu pipeline đã tồn tại, chuyển sang kiểm tra job.

### Bước 2: Ghi nhận nguồn và ref thực tế

Ghi lại branch hoặc tag, commit, loại pipeline và trạng thái merge request. Đối chiếu với các biến `CI_PIPELINE_SOURCE`, `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, `CI_OPEN_MERGE_REQUESTS` và `CI_DEFAULT_BRANCH`. Hãy phân biệt push lên branch với push tag; cả hai đều có thể có `CI_PIPELINE_SOURCE=push`.

### Bước 3: Đọc workflow từ trên xuống

Đánh dấu từng rule theo thứ tự: điều kiện có đúng với nguồn/ref hiện tại không, rule nào là rule đầu tiên khớp, rule đó có `when: never` không. Nếu không có rule khớp, kiểm tra xem chính sách có cố ý từ chối nguồn đó không. Nếu cần nguồn mới, thêm rule cho nguồn đó trước rule chặn cuối cùng.

### Bước 4: Xem cấu hình đã hợp nhất

Nếu dự án dùng `include`, `extends`, YAML anchors hoặc `!reference`, hãy mở Pipeline Editor và xem Full configuration để biết cấu hình cuối cùng GitLab đánh giá. Kiểm tra các file include có thay đổi `workflow`, tên job hoặc rules được kế thừa không. Cùng một job có thể nhận rules từ cấu hình được mở rộng, vì vậy đọc riêng đoạn YAML ban đầu có thể chưa đủ.

### Bước 5: Đánh giá rules của job bị thiếu

Với từng job, ghi lại rule đầu tiên khớp. Kiểm tra `if`, `changes`, `exists`, `when` và các thuộc tính được gắn cùng rule. Xác nhận job có thể xuất hiện trong loại pipeline đang chạy hay chỉ trong MR, branch mặc định, tag hoặc schedule. Nếu không rule nào khớp, job bị loại là kết quả đúng theo cấu hình.

### Bước 6: Kiểm tra điều kiện file và dependency

Với `changes`, xác định GitLab đang so sánh với target branch, commit trước đó hay ref trong `compare_to`. Với `exists`, xác nhận file nằm trong đúng repository/ref và không phải artifact. Với `needs`, kiểm tra job upstream có cùng xuất hiện trong pipeline hiện tại không; thêm `optional: true` chỉ khi upstream có thể vắng mặt hợp lệ.

### Bước 7: Xác thực và thử đúng loại sự kiện

Trong dự án, mở Build > Pipeline editor. Tab Validate kiểm tra cú pháp và cấu hình được include; phần Full configuration giúp kiểm tra cấu hình đã hợp nhất. CI Lint có thể mô phỏng tạo pipeline để phát hiện lỗi logic như `rules` và `needs`. Mô phỏng mặc định của CI Lint chạy theo sự kiện Git push trên branch mặc định, vì vậy vẫn cần kiểm thử riêng merge request, tag, schedule, web, API hoặc child pipeline nếu dự án sử dụng các nguồn đó.

Sau khi sửa, chỉ thay đổi một nhóm điều kiện mỗi lần. Tạo thử pipeline trên đúng ref và nguồn sự kiện, rồi so sánh tập job được tạo với mục tiêu. Một cấu hình hợp lệ về cú pháp vẫn có thể không tạo pipeline cho nguồn sự kiện mong muốn.

## 9. Job chẩn đoán an toàn

Khi pipeline đã được tạo nhưng khó xác định ngữ cảnh, có thể thêm tạm một job chỉ in các biến không nhạy cảm. Job này không thể chẩn đoán trường hợp workflow chặn toàn bộ pipeline, vì khi đó nó cũng không được tạo.

```yaml
show_pipeline_context:
  stage: .pre
  script:
    - printf 'source=%s\n' "$CI_PIPELINE_SOURCE"
    - printf 'branch=%s\n' "${CI_COMMIT_BRANCH:-<none>}"
    - printf 'tag=%s\n' "${CI_COMMIT_TAG:-<none>}"
    - printf 'default_branch=%s\n' "$CI_DEFAULT_BRANCH"
    - printf 'open_merge_requests=%s\n' "${CI_OPEN_MERGE_REQUESTS:-<none>}"
  rules:
    - when: always
```

Chỉ thêm job chẩn đoán trong thời gian cần thiết và gỡ bỏ sau khi xác định nguyên nhân. Không in toàn bộ môi trường, token, mật khẩu, nội dung biến bảo mật hoặc header xác thực vào log. Nếu cần kiểm tra một biến tùy chỉnh, hãy chỉ in giá trị không nhạy cảm và xác nhận biến đó được cấp ở thời điểm tạo pipeline.

## 10. Tình huống thực hành

### Tình huống A: Push lên branch có MR nhưng không muốn chạy hai pipeline

**Hiện tượng:** Mỗi lần push vào branch có merge request đang mở, trang Pipelines hiển thị cả branch pipeline và merge request pipeline.

**Phân tích:** Cả hai nguồn `push` và `merge_request_event` đều được workflow cho phép. Job có rule rộng như `- when: always` cũng có thể xuất hiện trong cả hai pipeline.

**Cách xử lý:** Cho phép `merge_request_event`, sau đó chặn branch pipeline do `push` khi `CI_OPEN_MERGE_REQUESTS` có giá trị. Giữ rule cho branch push không có MR và thêm rule riêng cho tag/schedule nếu cần. Xác nhận rule chặn có điều kiện `CI_PIPELINE_SOURCE == "push"` để không ảnh hưởng đến API hoặc schedule.

### Tình huống B: Pipeline chạy nhưng job kiểm thử frontend biến mất

**Hiện tượng:** Merge request chỉ sửa file backend; job `frontend_tests` không xuất hiện.

**Phân tích:** Job có điều kiện `if` cho MR và `changes` chỉ theo dõi `frontend/**/*`. Hai điều kiện nằm trong cùng rule nên cả hai phải đúng.

**Cách xử lý:** Nếu mục tiêu là chỉ chạy kiểm thử frontend khi frontend thay đổi, đây là hành vi đúng. Nếu nhóm muốn chạy frontend tests trên mọi MR, bỏ `changes` hoặc thêm một rule MR riêng không có `changes`. Đừng đổi `workflow:rules`, vì pipeline đã được tạo.

### Tình huống C: Job dùng changes luôn chạy trong schedule

**Hiện tượng:** Job kiểm tra Docker chạy mỗi đêm dù không có commit mới trong các file Docker.

**Phân tích:** Schedule không có Git push event để tính diff mặc định, nên `rules:changes` không có `compare_to` có thể đánh giá là đúng.

**Cách xử lý:** Thêm `compare_to` trỏ đến ref phù hợp và khai báo `paths`, hoặc dùng một cơ chế kiểm tra thay đổi trong script sau khi job chạy. Kiểm thử với schedule thực tế và chú ý hành vi của merged results pipeline.

### Tình huống D: Merge request không có pipeline dù file include đã có rule MR

**Hiện tượng:** File được include chứa job với `rules: if: '$CI_PIPELINE_SOURCE == "merge_request_event"'`, nhưng merge request không có pipeline.

**Phân tích:** Điều kiện bật merge request pipeline phải xuất hiện trực tiếp trong `.gitlab-ci.yml` gốc. Rule chỉ nằm trong cấu hình include không đáp ứng yêu cầu này.

**Cách xử lý:** Thêm một `workflow:rules` hoặc job `rules` khớp `merge_request_event` trực tiếp vào file gốc. Sau đó xác nhận workflow không có rule phía trước chặn MR pipeline.

## 11. Bài tập tự kiểm tra

Một dự án muốn có các hành vi sau:

1. Merge request pipeline chạy khi merge request được tạo hoặc cập nhật.
2. Branch pipeline chạy khi push vào branch chưa có merge request đang mở.
3. Khi branch đã có merge request, push mới chỉ tạo merge request pipeline.
4. Tag pipeline chạy để kiểm tra bản phát hành.
5. Pipeline theo lịch vẫn chạy, kể cả khi branch có merge request.
6. Job `build_container` chỉ xuất hiện khi `Dockerfile` hoặc thư mục `docker/` thay đổi trong push hoặc merge request.

**Yêu cầu:** Viết `workflow:rules` để đáp ứng năm hành vi đầu, sau đó viết rules cho `build_container`. Kiểm tra rằng rule chặn branch pipeline chỉ áp dụng cho nguồn `push`; kiểm tra rằng job build có rule riêng cho `merge_request_event` và `push`; thêm `when: never` cuối danh sách để loại các trường hợp còn lại.

**Gợi ý tự đánh giá:**

- Với push lên branch không có MR, rule nào cho phép pipeline?
- Với push lên branch có MR, rule nào khớp đầu tiên và kết quả là gì?
- Với pipeline `schedule` trên branch có MR, vì sao rule chặn push không áp dụng?
- Với tag, biến nào có giá trị trong khi `CI_COMMIT_BRANCH` không có giá trị?
- Nếu `Dockerfile` không thay đổi trong MR, điều kiện nào khiến `build_container` bị loại?

## 12. Danh sách kiểm tra khi xử lý sự cố

- [ ] Đã xác nhận pipeline có được tạo hay không.
- [ ] Đã ghi nhận `CI_PIPELINE_SOURCE` và branch/tag đang chạy.
- [ ] Đã kiểm tra `workflow:rules` từ trên xuống và xác định rule đầu tiên khớp.
- [ ] Đã kiểm tra điều kiện bật MR pipeline trong `.gitlab-ci.yml` gốc.
- [ ] Đã xem cấu hình đầy đủ sau khi hợp nhất `include`, `extends` và `!reference`.
- [ ] Đã xác định rule đầu tiên khớp của job bị thiếu, hoặc xác nhận không có rule nào khớp.
- [ ] Đã kiểm tra `changes`, `exists`, `when: manual` và các dependency `needs`.
- [ ] Đã kiểm tra nguy cơ chạy trùng branch pipeline và merge request pipeline.
- [ ] Đã xác thực cấu hình bằng CI Lint/Pipeline Editor và thử đúng nguồn sự kiện cần hỗ trợ.
- [ ] Đã gỡ job chẩn đoán tạm thời và bảo đảm log không chứa bí mật.

## Tài liệu tham khảo

- [GitLab Docs: Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — thứ tự đánh giá, điều kiện `if`, `changes`, `exists`, nguồn pipeline và cách tránh pipeline trùng.
- [GitLab Docs: workflow keyword](https://docs.gitlab.com/ci/yaml/workflow/) — điều khiển việc tạo pipeline và chuyển giữa branch pipeline với merge request pipeline.
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — cú pháp `rules`, `rules:changes`, `compare_to`, `needs` và cấu hình CI/CD.
- [GitLab Docs: Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/) — điều kiện bật MR pipeline trong file `.gitlab-ci.yml` gốc.
- [GitLab Docs: Validate GitLab CI/CD configuration](https://docs.gitlab.com/ci/yaml/lint/) — kiểm tra cú pháp và mô phỏng tạo pipeline bằng CI Lint.
- [GitLab Docs: Pipeline editor](https://docs.gitlab.com/ci/pipeline_editor/) — xem cấu hình đầy đủ sau include, trực quan hóa và xác thực pipeline.
- [GitLab Docs: Debugging CI/CD pipelines](https://docs.gitlab.com/ci/debugging/) — các nguyên nhân thường gặp khi pipeline hoặc job không chạy như dự kiến.
