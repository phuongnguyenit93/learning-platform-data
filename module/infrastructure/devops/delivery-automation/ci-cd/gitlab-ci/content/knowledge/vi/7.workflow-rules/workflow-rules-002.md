# `rules` ở job quyết định đưa job vào pipeline

Trong GitLab CI/CD, một pipeline có thể được kích hoạt bởi nhiều sự kiện: push commit, tạo merge request, chạy lịch, gọi API hoặc khởi chạy thủ công. Không phải job nào cũng cần xuất hiện trong mọi loại pipeline. `rules` ở cấp job cho phép xác định job có được thêm vào pipeline hay không, dựa trên nguồn pipeline, nhánh, tag, thay đổi trong repository hoặc sự tồn tại của file.

Bài học thuộc chương **workflow và rules** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói, triển khai, quản lý artifact, cache, secrets, merge request và môi trường phát hành. Sử dụng job rules đúng cách giúp pipeline chỉ chứa những công việc phù hợp với từng thay đổi, đồng thời giữ các bước kiểm tra và phê duyệt cần thiết.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích thời điểm GitLab đánh giá `rules` và cách rule quyết định job có xuất hiện trong pipeline.
- Dùng `if`, `changes` và `exists` để mô tả điều kiện thêm job.
- Kết hợp nhiều điều kiện trong một rule và sắp xếp rule theo thứ tự ưu tiên.
- Phân biệt job-level `rules` với `workflow:rules` điều khiển việc tạo pipeline.
- Tránh lỗi cấu hình phổ biến như rule không khớp, pipeline trùng hoặc phụ thuộc vào biến chỉ có sau khi job chạy.

## 1. Job rules quyết định điều gì?

GitLab đánh giá `rules` khi tạo pipeline, trước khi runner bắt đầu thực thi các job. Với mỗi job có `rules`, GitLab xét các rule từ trên xuống. Rule đầu tiên khớp sẽ quyết định job được thêm vào pipeline cùng các thuộc tính của rule đó, chẳng hạn `when` và `allow_failure`.

Có ba kết quả thường gặp:

- Có rule khớp và không đặt `when: never`: job được thêm vào pipeline.
- Rule đầu tiên khớp đặt `when: never`: job không được thêm vào pipeline.
- Không có rule nào khớp: job không được thêm vào pipeline.

Job không được thêm vào pipeline sẽ không xuất hiện trong pipeline graph. Đây là quyết định lúc tạo pipeline, khác với job đã được thêm nhưng sau đó bị bỏ qua do điều kiện thực thi hoặc phụ thuộc.

Ví dụ đơn giản:

```yaml
unit_tests:
  stage: test
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Job `unit_tests` được thêm vào pipeline merge request hoặc pipeline chạy trên nhánh mặc định. Nếu pipeline là push trên một nhánh feature và không phải merge request, không rule nào khớp nên job không xuất hiện.

Khi một rule khớp mà không khai báo `when`, giá trị mặc định là `on_success`. Job sẽ được lên lịch theo thứ tự và trạng thái của pipeline như các job thông thường.

## 2. Cấu trúc một rule và thứ tự đánh giá

`rules` là một danh sách. Mỗi phần tử mô tả một tập điều kiện và các thuộc tính áp dụng nếu điều kiện khớp:

```yaml
job_name:
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
      allow_failure: false
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: on_success
    - when: never
```

GitLab xét danh sách từ trên xuống và dừng ở rule đầu tiên khớp. Trong ví dụ, job trên nhánh `main` được thêm dưới dạng manual. Nếu điều kiện nhánh không khớp nhưng pipeline là merge request, job được thêm và chạy tự động. Nếu cả hai điều kiện đều không khớp, rule cuối loại job khỏi pipeline.

Không phải tất cả thuộc tính của các rule khớp đều được kết hợp. GitLab chỉ dùng rule đầu tiên khớp. Vì vậy, thứ tự rule có thể thay đổi kết quả. Hãy đặt điều kiện cụ thể hoặc có ưu tiên cao trước, sau đó mới tới điều kiện tổng quát và rule dự phòng.

### Kết hợp nhiều điều kiện

Trong cùng một phần tử rule, các điều kiện được khai báo cùng nhau phải đồng thời đúng. Ví dụ:

```yaml
deploy_staging:
  stage: deploy
  script:
    - ./scripts/deploy-staging.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == "develop"'
      changes:
        - "src/**/*"
        - "config/staging/**/*"
      when: on_success
    - when: never
```

Job chỉ được thêm nếu pipeline chạy trên nhánh `develop` và có file phù hợp trong các đường dẫn đã khai báo thay đổi. Hai điều kiện `if` và `changes` trong cùng rule có quan hệ AND.

Nếu muốn một trong nhiều trường hợp được chấp nhận, có thể dùng nhiều rule riêng. Ví dụ một job kiểm tra được thêm vào pipeline merge request hoặc pipeline của nhánh mặc định:

```yaml
quality_check:
  script:
    - ./scripts/quality-check.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Các rule riêng được xét theo thứ tự; chỉ cần một rule khớp trước khi kết thúc danh sách là job được thêm. Hãy hiểu đây là lựa chọn theo thứ tự, không phải phép gộp thuộc tính của mọi rule khớp.

## 3. Dùng `if` với biến CI/CD

`if` cho phép kiểm tra biến CI/CD mà GitLab đã cung cấp tại thời điểm tạo pipeline. Có thể so sánh chuỗi, kiểm tra biến có giá trị và kết hợp biểu thức logic.

| Biểu thức | Ý nghĩa |
| --- | --- |
| `$CI_COMMIT_BRANCH == "main"` | Pipeline gắn với nhánh `main` |
| `$CI_COMMIT_TAG` | Pipeline được tạo cho một tag |
| `$CI_PIPELINE_SOURCE == "merge_request_event"` | Pipeline có nguồn là merge request |
| `$CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH` | Nhánh hiện tại khác nhánh mặc định |
| `$CI_COMMIT_BRANCH =~ /^release\/.+$/` | Tên nhánh khớp mẫu `release/...` |
| `$CI_COMMIT_BRANCH == "main" && $CI_PIPELINE_SOURCE == "push"` | Đồng thời là push trên nhánh `main` |

Ví dụ chỉ chạy job đóng gói khi push một tag phiên bản:

```yaml
package_release:
  stage: package
  script:
    - ./scripts/package-release.sh
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
    - when: never
```

Mẫu regex ở đây nhận tag theo dạng `v1.2.3`. GitLab sử dụng cú pháp biểu thức regular expression tương thích RE2 cho toán tử `=~` và `!~`; regex cần được đặt giữa hai dấu `/`. Nếu không cần biểu thức chính quy, phép so sánh `==` thường dễ đọc và dễ bảo trì hơn.

Một số giá trị `CI_PIPELINE_SOURCE` thường dùng:

| Giá trị | Nguồn kích hoạt |
| --- | --- |
| `push` | Push commit hoặc tag lên repository |
| `merge_request_event` | Sự kiện merge request |
| `schedule` | Pipeline chạy theo lịch |
| `web` | Người dùng chạy pipeline từ giao diện GitLab |
| `api` | Gọi API tạo pipeline |
| `trigger` | Trigger token tạo pipeline |
| `parent_pipeline` | Pipeline con được tạo bởi parent-child pipeline |
| `pipeline` | Multi-project pipeline được kích hoạt từ project khác |

Hãy chọn đúng nguồn pipeline theo mục đích. Ví dụ, một job kiểm tra thay đổi dành riêng cho merge request nên kiểm tra `CI_PIPELINE_SOURCE`, thay vì chỉ kiểm tra tên nhánh.

## 4. Dùng `changes` để chỉ chạy job khi file liên quan thay đổi

`rules:changes` kiểm tra các đường dẫn có thay đổi so với phạm vi so sánh mà GitLab sử dụng. Đây là cách hữu ích để tránh chạy job tốn thời gian khi một thay đổi không liên quan đến phần ứng dụng mà job phụ trách.

Ví dụ chỉ chạy kiểm thử giao diện khi có thay đổi trong thư mục frontend:

```yaml
frontend_tests:
  stage: test
  script:
    - cd frontend
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - "frontend/**/*"
        - "package-lock.json"
    - when: never
```

Job chỉ được thêm vào pipeline merge request nếu thay đổi chạm tới một trong các đường dẫn. Điều kiện `if` và danh sách `changes` trong cùng rule phải cùng khớp.

### Chú ý phạm vi so sánh của `changes`

Kết quả `changes` phụ thuộc loại pipeline và commit cơ sở mà GitLab dùng để so sánh. Trong pipeline merge request, GitLab so sánh với nhánh đích của merge request. Trong một số pipeline không gắn với push event, chẳng hạn pipeline schedule, manual hoặc tag, `changes` có thể đánh giá là đúng vì không có push diff thông thường để so sánh. Với pipeline nhánh mới, kết quả cũng có thể là đúng do chưa có commit trước đó trên nhánh để so sánh.

Nếu cần so sánh với một ref cố định, có thể dùng `compare_to`:

```yaml
docs_check:
  script:
    - ./scripts/check-docs.sh
  rules:
    - changes:
        compare_to: 'refs/heads/main'
        paths:
          - "docs/**/*"
```

Ở ví dụ này, GitLab so sánh thay đổi với nhánh `main`. Chọn ref phù hợp với quy trình nhánh của nhóm; nếu repository dùng tên nhánh mặc định khác, hãy thay giá trị tương ứng. Đối với pipeline merge request, hãy cân nhắc việc so sánh với nhánh đích để điều kiện phản ánh đúng thay đổi của merge request.

## 5. Dùng `exists` để kiểm tra file trong repository

`rules:exists` cho phép thêm job khi một hoặc nhiều đường dẫn tồn tại trong repository. Cách này hữu ích với monorepo hoặc project có nhiều thành phần tùy chọn.

Ví dụ chỉ thêm job build service nếu thư mục service có manifest:

```yaml
build_billing:
  stage: build
  script:
    - ./scripts/build-service.sh billing
  rules:
    - exists:
        - "services/billing/package.json"
    - when: never
```

Nếu file `services/billing/package.json` tồn tại, job được thêm vào pipeline. Nếu không tồn tại, rule dự phòng loại job. Có thể dùng glob patterns để kiểm tra nhiều file theo cấu trúc repository; hãy giữ mẫu đường dẫn cụ thể để tránh vô tình kích hoạt quá nhiều job.

`exists` kiểm tra sự hiện diện của file theo phạm vi repository/ref được GitLab áp dụng cho pipeline. Nó không kiểm tra file có được tạo bởi job trước hay không. Nếu cần kiểm tra đầu ra do một job tạo trong lúc pipeline chạy, hãy thực hiện kiểm tra trong `script` của job phụ thuộc và truyền file bằng artifact.

## 6. Thuộc tính `when` và `allow_failure` trong rule

Rule khớp có thể đặt `when` để xác định cách job được thực thi:

| `when` | Hành vi |
| --- | --- |
| `on_success` | Chạy khi các prerequisite trước đó thành công; đây là mặc định nếu không khai báo |
| `manual` | Chờ người dùng kích hoạt thủ công |
| `always` | Chạy bất kể trạng thái thành công/thất bại của các job trước, theo điều kiện pipeline |
| `never` | Không thêm job vào pipeline khi rule này là rule đầu tiên khớp |

Ví dụ yêu cầu người vận hành xác nhận triển khai production:

```yaml
deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy-production.sh
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
    - when: never
```

Job chỉ xuất hiện trên nhánh mặc định và cần được kích hoạt thủ công. `allow_failure: false` làm cho bước manual này là một cổng chặn: pipeline chờ quyết định triển khai thay vì xem việc chưa chạy job là chấp nhận được. Với `when: manual` được khai báo bên trong `rules`, mặc định `allow_failure` là `false`; khai báo tường minh giúp người đọc hiểu ý định. Nếu muốn manual job không chặn pipeline, có thể đặt `allow_failure: true`.

Không đặt bước kiểm tra chất lượng bắt buộc thành manual optional nếu quy trình phát hành yêu cầu nó phải thành công. Hãy xác định rõ job là cổng phê duyệt hay thao tác tùy chọn.

## 7. Mẫu thực tế: chọn job theo loại pipeline

Một project có thể cần kiểm tra merge request, chạy pipeline đầy đủ trên nhánh mặc định và chỉ đóng gói khi tạo tag. Có thể viết:

```yaml
stages:
  - validate
  - test
  - package
  - deploy

lint:
  stage: validate
  script:
    - npm ci
    - npm run lint
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'

unit_tests:
  stage: test
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'

package_release:
  stage: package
  script:
    - npm ci
    - npm run build
    - ./scripts/package-release.sh
  artifacts:
    paths:
      - dist/
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
    - when: never

deploy_production:
  stage: deploy
  needs:
    - job: package_release
      artifacts: true
    - job: lint
      artifacts: false
    - job: unit_tests
      artifacts: false
  script:
    - ./scripts/deploy-production.sh
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
      when: manual
      allow_failure: false
    - when: never
```

Trong ví dụ:

- `lint` và `unit_tests` được thêm vào pipeline merge request, pipeline nhánh mặc định hoặc pipeline tag phiên bản.
- `package_release` chỉ được thêm cho tag theo định dạng phiên bản.
- `deploy_production` chỉ xuất hiện với tag phù hợp và chờ phê duyệt thủ công.
- `needs` buộc job triển khai chờ gói phát hành, lint và unit test; chỉ tải artifact từ `package_release`.

Các điều kiện ở job khác nhau độc lập. Vì vậy, cần bảo đảm điều kiện tạo job upstream và downstream tương thích. Nếu `deploy_production` được thêm nhưng một job bắt buộc trong `needs` không được thêm, pipeline có thể không tạo được vì tham chiếu một job không tồn tại. Trong ví dụ, `package_release`, `lint`, `unit_tests` và `deploy_production` đều có rule cho cùng mẫu tag phiên bản, nên các prerequisite đều hiện diện trong pipeline phát hành.

## 8. Phân biệt job `rules` và `workflow:rules`

`rules` ở cấp job quyết định một job cụ thể có được thêm vào pipeline hay không. `workflow:rules` quyết định pipeline có được tạo ngay từ đầu hay không.

| Cấu hình | Phạm vi quyết định | Kết quả khi không có rule khớp |
| --- | --- | --- |
| `workflow:rules` | Toàn bộ pipeline | Pipeline không được tạo |
| Job-level `rules` | Một job | Job không được thêm vào pipeline |

Ví dụ `workflow:rules` chỉ cho phép tạo pipeline merge request, pipeline push trên nhánh mặc định hoặc pipeline tag phiên bản:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
    - when: never
```

Khi workflow cho phép tạo pipeline, từng job tiếp tục được đánh giá theo `rules` riêng. `workflow:rules` không thay thế job-level `rules`; hai cấp có mục đích khác nhau và có thể dùng cùng nhau.

### Tránh pipeline trùng cho push và merge request

Một push lên nhánh đang có merge request có thể tạo cả branch pipeline và merge request pipeline nếu cấu hình không kiểm soát nguồn pipeline. Điều này dễ dẫn đến chạy trùng lint hoặc test. Hãy quyết định loại pipeline mà project cần và giới hạn bằng `workflow:rules` phù hợp. Sau đó, dùng job-level `rules` để chọn công việc bên trong pipeline đã được phép tạo.

## 9. Những giới hạn và lỗi thường gặp

### Rules được đánh giá trước khi job chạy

`rules` không thể đọc giá trị được một job trước tạo ra trong lúc pipeline thực thi. Ví dụ, một job ghi `VERSION=1.2.3` vào dotenv artifact không thể dùng giá trị đó để quyết định job khác có được thêm vào cùng pipeline hay không, vì quyết định tạo pipeline đã diễn ra trước khi job đầu tiên chạy.

Nếu cần quyết định dựa trên kết quả runtime, hãy tạo một job kiểm tra và để job sau phụ thuộc bằng `needs` hoặc stage/artifact phù hợp. Job sau có thể đọc file hoặc biến dotenv và quyết định hành động trong `script`, nhưng bản thân job đó đã phải được thêm vào pipeline từ đầu.

### Không trộn `rules` với `only`/`except`

`only` và `except` là cơ chế cũ để chọn pipeline/job. Không nên kết hợp chúng với `rules` trong cùng một job vì hai cơ chế có cách đánh giá và mặc định khác nhau, dễ tạo hành vi khó dự đoán. Khi chuyển đổi, hãy chuyển toàn bộ điều kiện của job sang `rules` và kiểm tra các loại pipeline cần hỗ trợ.

### Các tình huống thường gặp

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| Job không xuất hiện trong pipeline graph | Không rule nào khớp hoặc rule đầu tiên khớp đặt `when: never` | Kiểm tra biến pipeline, nguồn kích hoạt, nhánh, tag và thứ tự rule |
| Job chạy trong merge request nhưng không chạy ở branch pipeline | Điều kiện chỉ kiểm tra `merge_request_event` | Thêm rule riêng cho branch pipeline nếu đó là hành vi mong muốn |
| Job chạy dù thư mục không liên quan thay đổi | `changes` so sánh với ref không như dự kiến hoặc pipeline không có push diff thông thường | Dùng `compare_to` với ref phù hợp và kiểm tra loại pipeline |
| Pipeline không tạo được vì `needs` trỏ tới job không có mặt | Rule của job upstream và downstream không tương thích | Đồng bộ điều kiện hoặc dùng `optional: true` nếu job thực sự có thể vắng mặt |
| Job chạy hai lần cho cùng một commit | Cả branch pipeline và merge request pipeline đều được tạo | Thiết kế `workflow:rules` để kiểm soát nguồn pipeline |
| Job được thêm nhưng lệnh bên trong không có dữ liệu cần thiết | Điều kiện runtime bị nhầm với điều kiện tạo job | Truyền dữ liệu qua artifact/dotenv và kiểm tra trong `script` |

## 10. Kiểm tra kết quả rule

Khi thiết kế rule, hãy kiểm tra từng loại pipeline mà project dự kiến hỗ trợ:

1. Push commit lên nhánh feature không có merge request.
2. Push commit lên nhánh có merge request đang mở.
3. Tạo hoặc cập nhật merge request.
4. Push tag phiên bản.
5. Chạy pipeline theo lịch hoặc thủ công nếu project sử dụng các nguồn này.
6. Thay đổi file trong và ngoài các thư mục được khai báo trong `changes`.

Với mỗi trường hợp, ghi lại job nào phải xuất hiện, job nào phải vắng mặt và job nào cần chờ manual approval. Dùng CI Lint hoặc Pipeline Editor để kiểm tra cấu hình và biểu thức; sau đó chạy pipeline thực tế để xác nhận hành vi theo từng nguồn. CI Lint giúp kiểm tra cấu hình nhưng không thay thế việc thử các sự kiện và thay đổi file thật.

## Checklist hoàn thành

- [ ] Giải thích được job-level `rules` quyết định việc thêm job trước khi runner thực thi.
- [ ] Biết rule đầu tiên khớp quyết định thuộc tính của job.
- [ ] Dùng `if`, `changes` và `exists` đúng mục đích.
- [ ] Kết hợp điều kiện AND trong cùng rule và nhiều trường hợp bằng các rule riêng.
- [ ] Cấu hình `when` và `allow_failure` phù hợp với manual gate.
- [ ] Phân biệt job-level `rules` với `workflow:rules`.
- [ ] Không dùng dữ liệu runtime từ job trước để quyết định job có được tạo trong cùng pipeline.
- [ ] Kiểm tra các loại pipeline để tránh job bị thiếu hoặc pipeline chạy trùng.

Khi hiểu cách GitLab đánh giá job rules, bạn có thể tạo pipeline phù hợp với từng loại thay đổi, giảm công việc không cần thiết và vẫn giữ đầy đủ các bước kiểm tra, artifact và phê duyệt trước khi phát hành.
