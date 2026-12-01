# `allow_failure` và hệ quả đối với trạng thái tổng thể

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Một job có thể thất bại vì kiểm tra cảnh báo, công cụ phân tích chưa ổn định hoặc điều kiện tùy chọn không đạt. Nhóm cần quyết định lỗi đó có được phép xảy ra mà pipeline vẫn tiếp tục hay phải chặn các bước phía sau.

GitLab cung cấp `allow_failure` để xác định cách một job thất bại ảnh hưởng đến trạng thái pipeline. Bài học này giải thích trạng thái allowed failure, cách cấu hình ở cấp job và `rules`, giới hạn theo exit code, ảnh hưởng tới job downstream và cách sử dụng manual job làm cổng phê duyệt.

Sau bài học, người học có thể:

- Phân biệt job thất bại bắt buộc với job được phép thất bại.
- Dự đoán trạng thái job, pipeline và commit khi `allow_failure` bật hoặc tắt.
- Dùng `allow_failure` ở cấp job và cấp rule đúng thứ tự ưu tiên.
- Giới hạn lỗi được chấp nhận bằng `allow_failure:exit_codes`.
- Hiểu ảnh hưởng của allowed failure tới `when: on_failure`, `needs` và các stage sau.
- Phân biệt manual job tùy chọn với manual job bắt buộc.
- Dùng trạng thái pipeline làm gate phù hợp cho kiểm thử, bảo mật và phát hành.

## 1. `allow_failure` giải quyết vấn đề gì?

Không phải mọi job đều có cùng mức độ quan trọng. Một số job là điều kiện bắt buộc để phát hành, chẳng hạn unit test, kiểm tra build hoặc xác minh migration. Nếu các job này thất bại, pipeline cần dừng và phản ánh lỗi.

Một số job khác chỉ cung cấp thông tin tham khảo, ví dụ:

- Phân tích chất lượng mã với ngưỡng cảnh báo chưa bắt buộc.
- Kiểm tra khả năng tương thích với một runtime phụ.
- Thử nghiệm công cụ mới trong giai đoạn rollout.
- Báo cáo hiệu năng hoặc kích thước bundle để nhóm theo dõi xu hướng.

Nếu một job tư vấn như vậy thất bại, nhóm có thể muốn pipeline vẫn chạy tiếp để không chặn công việc chính. `allow_failure` cho phép thể hiện quyết định đó một cách rõ ràng.

`allow_failure` không làm cho script chạy thành công và cũng không sửa nguyên nhân lỗi. Nó thay đổi cách GitLab tính trạng thái của job thất bại đối với luồng pipeline.

## 2. Hai trạng thái cơ bản: bắt buộc và được phép thất bại

| Cấu hình | Khi script thất bại | Ảnh hưởng tới pipeline |
| --- | --- | --- |
| `allow_failure: false` | Job thất bại bình thường. | Pipeline bị đánh dấu failed; các job phụ thuộc theo luồng `on_success` không chạy. |
| `allow_failure: true` | Job được ghi nhận failed with warning/allowed failure. | Pipeline vẫn có thể tiếp tục và được xem là success nếu các job bắt buộc khác thành công. |

Ví dụ job kiểm tra chất lượng không bắt buộc:

```yaml
quality_advisory:
  stage: test
  script:
    - ./ci/quality-check.sh
  allow_failure: true
```

Nếu `quality-check.sh` trả mã thoát khác 0, GitLab hiển thị job với trạng thái cảnh báo. Các job ở stage sau vẫn có thể chạy. Nếu mọi job bắt buộc khác đều thành công, pipeline tổng thể vẫn có thể xanh.

Ngược lại, một bài kiểm thử bắt buộc nên giữ `allow_failure: false` hoặc bỏ hẳn khóa này vì mặc định là `false` đối với job thông thường:

```yaml
unit_test:
  stage: test
  script:
    - ./mvnw --batch-mode test
  allow_failure: false
```

Khai báo `false` tường minh có thể giúp người review nhận ra đây là gate bắt buộc, dù về mặt hành vi giống mặc định.

## 3. Trạng thái job khác trạng thái pipeline

Khi một job có `allow_failure: true` thất bại, job vẫn cho thấy đã gặp lỗi. GitLab thường hiển thị trạng thái cảnh báo màu cam, nhưng pipeline và commit có thể được đánh dấu thành công. Điều này giúp người xem biết có vấn đề ở job mà không nhầm nó với lỗi chặn phát hành.

Ví dụ một pipeline có ba job:

```yaml
stages:
  - verify
  - package

unit_test:
  stage: verify
  script:
    - ./ci/unit-test.sh

quality_advisory:
  stage: verify
  script:
    - ./ci/quality-check.sh
  allow_failure: true

package_app:
  stage: package
  script:
    - ./ci/package.sh
```

Kết quả có thể xảy ra:

- `unit_test` thành công, `quality_advisory` thành công: pipeline tiếp tục bình thường.
- `unit_test` thành công, `quality_advisory` thất bại: job tư vấn hiển thị cảnh báo; `package_app` vẫn chạy.
- `unit_test` thất bại, `quality_advisory` thành công: pipeline bị failed; `package_app` không chạy theo luồng mặc định.
- Cả hai job thất bại: lỗi của `unit_test` vẫn chặn pipeline; lỗi của `quality_advisory` vẫn là allowed failure.

Vì vậy, không nên chỉ nhìn một job màu cam để kết luận pipeline đã thất bại. Hãy xem trạng thái tổng thể và xác định job nào được phép thất bại.

## 4. Giá trị mặc định của allow_failure

GitLab áp dụng các giá trị mặc định khác nhau tùy cách khai báo manual job:

| Cách khai báo | Giá trị mặc định của `allow_failure` | Ý nghĩa |
| --- | --- | --- |
| Job thông thường, không dùng `when: manual` | `false` | Lỗi job chặn pipeline theo luồng mặc định. |
| `when: manual` ở cấp job | `true` | Manual job là tùy chọn; pipeline không phải chờ người dùng chạy job đó. |
| `when: manual` trong `rules` | `false` | Manual job là bắt buộc; pipeline bị blocked cho đến khi job được chạy và hoàn tất. |

Ví dụ manual job tùy chọn ở cấp job:

```yaml
deploy_preview:
  stage: deploy
  script:
    - ./ci/deploy-preview.sh
  when: manual
```

Job này mặc định có `allow_failure: true`. Pipeline có thể thành công ngay cả khi người dùng không kích hoạt `deploy_preview`.

Ví dụ manual job bắt buộc trong `rules`:

```yaml
approve_production:
  stage: deploy
  script:
    - ./ci/deploy-production.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
```

Với `when: manual` nằm trong `rules`, `allow_failure` mặc định là `false`. Pipeline bị blocked tại job này cho đến khi người có quyền chạy job và job hoàn tất thành công. Nếu muốn manual job trong `rules` là tùy chọn, phải đặt `allow_failure: true` trong rule tương ứng.

## 5. Đặt allow_failure trong rules

`allow_failure` có thể được đặt trực tiếp ở cấp job hoặc trong từng rule. Khi một rule khớp, giá trị `rules:allow_failure` của rule đó ghi đè giá trị `allow_failure` cấp job.

Ví dụ cùng một job có chính sách khác nhau theo nguồn pipeline:

```yaml
dependency_scan:
  stage: security
  script:
    - ./ci/dependency-scan.sh
  allow_failure: false
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      allow_failure: true
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      allow_failure: false
```

Trong ví dụ:

- Ở MR pipeline, rule đầu khớp và cho phép scan thất bại mà không chặn pipeline.
- Ở pipeline nhánh mặc định, rule thứ hai khớp và scan là gate bắt buộc.
- Ở các nguồn khác, nếu không có rule nào khớp thì job không được thêm vào pipeline.

`rules` được đánh giá từ trên xuống và rule đầu tiên phù hợp quyết định cấu hình của job. Vì vậy, hãy đặt rule cụ thể trước rule tổng quát và tránh viết hai rule có thể cùng phù hợp nhưng mang chính sách khác nhau.

## 6. Chỉ cho phép một số exit code

Đôi khi chỉ một loại kết quả mới được xem là cảnh báo. Các lỗi khác vẫn phải chặn pipeline. `allow_failure:exit_codes` cho phép chỉ định một hoặc nhiều mã thoát được chấp nhận:

```yaml
compatibility_check:
  stage: test
  script:
    - ./ci/compatibility-check.sh
  allow_failure:
    exit_codes:
      - 2
```

Ví dụ này giả định script của dự án quy ước exit code `2` là cảnh báo tương thích không bắt buộc. Khi script trả `2`, job được phép thất bại. Khi trả bất kỳ mã lỗi nào khác, job vẫn thất bại và chặn pipeline.

Có thể chỉ định một mã duy nhất:

```yaml
allow_failure:
  exit_codes: 2
```

Hoặc một danh sách:

```yaml
allow_failure:
  exit_codes: [2, 5]
```

Chỉ dùng các mã thoát đã được tài liệu hóa trong chính script hoặc công cụ. Không tùy tiện cho phép các mã phổ biến như `137` hoặc `255` chỉ để pipeline xanh; chúng có thể biểu thị tiến trình bị kill, thiếu tài nguyên hoặc lỗi kết nối nghiêm trọng. Nếu công cụ thay đổi quy ước exit code, cần cập nhật chính sách tương ứng.

## 7. Ảnh hưởng tới các job ở stage sau

Job có `allow_failure: true` được xem là thành công khi GitLab tính điều kiện chạy các job sau. Vì vậy, một job ở stage sau với `when: on_success` vẫn có thể chạy sau khi job allowed failure thất bại.

Ngược lại, lỗi allowed failure không được xem là lỗi chặn để kích hoạt job `when: on_failure`.

Ví dụ:

```yaml
stages:
  - test
  - follow_up

optional_scan:
  stage: test
  script:
    - ./ci/optional-scan.sh
  allow_failure: true

notify_on_failure:
  stage: follow_up
  script:
    - ./ci/notify-failure.sh
  when: on_failure

continue_pipeline:
  stage: follow_up
  script:
    - ./ci/continue.sh
  when: on_success
```

Nếu chỉ `optional_scan` thất bại, GitLab xem job đó là thành công đối với luồng pipeline: `continue_pipeline` có thể chạy, còn `notify_on_failure` không chạy. Nếu một job bắt buộc khác ở stage trước thất bại, `notify_on_failure` có thể chạy.

Điều này quan trọng khi thiết kế thông báo lỗi. Nếu muốn thông báo cả allowed failure, hãy tạo thông báo ngay trong job đó hoặc dùng một cơ chế thu thập trạng thái riêng; không dựa vào `when: on_failure` để bắt mọi job có trạng thái lỗi hiển thị.

## 8. Ảnh hưởng khi dùng needs và DAG

`needs` cho phép job bắt đầu ngay khi các dependency được khai báo hoàn tất, không cần chờ toàn bộ stage trước. Khi một dependency có `allow_failure: true` thất bại, dependency đó được xem là hoàn tất thành công đối với luồng pipeline, vì vậy job downstream có thể tiếp tục.

Ví dụ:

```yaml
stages:
  - verify
  - deploy

build_app:
  stage: verify
  script:
    - ./ci/build.sh

optional_license_report:
  stage: verify
  script:
    - ./ci/license-report.sh
  allow_failure: true

deploy_staging:
  stage: deploy
  needs:
    - build_app
    - optional_license_report
  script:
    - ./ci/deploy-staging.sh
```

Nếu `optional_license_report` thất bại nhưng được phép thất bại, `deploy_staging` vẫn có thể chạy sau khi các dependency hoàn tất. Điều này chỉ phù hợp nếu báo cáo license thực sự không phải gate bắt buộc. Nếu phát hành không được phép khi license scan chưa đạt, hãy bỏ `allow_failure: true` hoặc đặt rule phù hợp để scan là bắt buộc trong pipeline phát hành.

## 9. Ảnh hưởng tới trigger job và downstream pipeline

Trigger job có thể dùng `strategy: mirror` hoặc `strategy: depend` để chờ downstream pipeline. Nếu downstream thất bại, trigger job cũng có thể thất bại. Tuy nhiên, nếu trigger job được đặt `allow_failure: true`, lỗi downstream có thể trở thành allowed failure trong parent pipeline.

Ví dụ:

```yaml
optional_docs_pipeline:
  stage: verify
  allow_failure: true
  trigger:
    include:
      - local: '/ci/docs-checks.yml'
    strategy: mirror
```

Trong trường hợp này, parent chờ child pipeline hoàn tất và trigger job phản ánh kết quả downstream. Nếu child thất bại, trigger job thất bại nhưng parent vẫn có thể tiếp tục vì lỗi của trigger job được cho phép.

Nếu child pipeline thực hiện unit test, security gate hoặc bước bắt buộc trước khi deploy, không đặt `allow_failure: true` cho trigger job. Hãy để lỗi downstream làm parent thất bại và chặn các stage phát hành.

## 10. Dùng manual job làm cổng phê duyệt

Manual job có thể là thao tác tùy chọn hoặc gate bắt buộc. Sự khác biệt nằm ở `allow_failure`:

```yaml
stages:
  - test
  - deploy

unit_test:
  stage: test
  script:
    - ./ci/unit-test.sh

approve_production:
  stage: deploy
  script:
    - ./ci/deploy-production.sh
  when: manual
  allow_failure: false
  environment:
    name: production
```

`approve_production` là manual job bắt buộc. Pipeline hiển thị trạng thái blocked cho tới khi người có quyền kích hoạt job. Khi job hoàn tất thành công, pipeline mới tiếp tục và có thể được đánh dấu success.

Nếu muốn manual job tùy chọn, có thể dùng:

```yaml
optional_preview:
  stage: deploy
  script:
    - ./ci/deploy-preview.sh
  when: manual
  allow_failure: true
```

Với production, nên kết hợp protected environment để giới hạn người được phép triển khai. `allow_failure: false` tạo gate trong pipeline, còn quyền ai được chạy gate cần được kiểm soát bằng thiết lập môi trường được bảo vệ và quyền project.

## 11. Ảnh hưởng tới merge request và trạng thái commit

Nếu một job trong MR pipeline có `allow_failure: true` thất bại, GitLab có thể vẫn đánh dấu pipeline tổng thể thành công. Nếu project yêu cầu pipeline thành công trước khi merge, một allowed failure đơn lẻ không nhất thiết chặn merge.

Vì vậy, hãy xác định rõ:

- Job nào là điều kiện bắt buộc để merge.
- Job nào chỉ tạo cảnh báo hoặc thông tin tham khảo.
- Có yêu cầu security scan hoặc license check phải đạt hay không.
- Manual job nào phải được phê duyệt trước khi merge hoặc deploy.
- Pipeline nào được dùng làm trạng thái kiểm tra chính của MR.

Không dùng `allow_failure: true` cho test quan trọng chỉ để tránh làm đỏ MR. Nếu nhóm muốn thử một công cụ mới, có thể cho phép lỗi trong giai đoạn đánh giá, theo dõi kết quả và sau đó chuyển thành gate bắt buộc khi đã ổn định.

## 12. Chọn allow_failure theo mức độ rủi ro

| Loại job | Chính sách thường phù hợp | Lý do |
| --- | --- | --- |
| Unit test bắt buộc | `false` | Lỗi logic phải chặn phát hành. |
| Compile/package | `false` | Không có sản phẩm hợp lệ để triển khai nếu build lỗi. |
| Security scan bắt buộc theo chính sách | `false` | Finding vượt ngưỡng phải chặn merge hoặc deploy. |
| Báo cáo chất lượng thử nghiệm | Có thể `true` | Cung cấp tín hiệu trong giai đoạn rollout. |
| Kiểm tra compatibility phụ không bắt buộc | Có thể `true` hoặc `exit_codes` | Chỉ cảnh báo một số điều kiện đã xác định. |
| Manual deploy production | `false` | Pipeline phải chờ phê duyệt có chủ đích. |
| Preview environment tùy chọn | `true` | Không cần chặn kết quả kiểm thử chính. |

Quyết định cuối cùng phụ thuộc chính sách của tổ chức. Hãy đánh giá hậu quả nếu job không chạy hoặc thất bại: nếu hậu quả có thể làm phát hành sai, lộ dữ liệu hoặc vi phạm yêu cầu kiểm soát, job đó cần là gate bắt buộc.

## 13. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Job màu cam nhưng pipeline xanh | Job thất bại với `allow_failure: true`. | Kiểm tra xem đây có phải job tùy chọn đúng chủ đích không. |
| Deploy vẫn chạy sau khi scan thất bại | Scan được phép thất bại hoặc job downstream dùng luồng `on_success`. | Đổi scan thành gate bắt buộc nếu kết quả phải chặn deploy. |
| `when: on_failure` không chạy | Job thất bại trước đó có `allow_failure: true` nên được xem là thành công. | Dùng thông báo riêng cho allowed failure hoặc điều chỉnh chính sách. |
| Manual job không chặn pipeline | Job dùng `when: manual` ở cấp job nên mặc định `allow_failure: true`. | Đặt `allow_failure: false`. |
| Manual job bất ngờ làm pipeline blocked | `when: manual` được khai báo trong `rules`, mặc định `allow_failure: false`. | Đặt `rules:allow_failure: true` nếu muốn tùy chọn. |
| Job luôn allowed dù đã đặt cấp job là false | Rule khớp có `allow_failure: true` và ghi đè cấp job. | Kiểm tra rule đầu tiên khớp và giá trị `rules:allow_failure`. |
| Mọi lỗi đều được bỏ qua | Dùng `allow_failure: true` thay vì giới hạn exit code. | Dùng `allow_failure:exit_codes` nếu chỉ một số mã được phép. |
| Pipeline cha xanh dù child pipeline lỗi | Trigger job không chờ hoặc trigger job được cho phép thất bại. | Dùng strategy chờ phù hợp và kiểm tra `allow_failure` ở trigger job. |
| MR được merge dù job kiểm tra thất bại | Job đó được cấu hình allowed failure. | Xem lại danh sách gate bắt buộc và merge checks. |

Khi điều tra, hãy kiểm tra trạng thái job, giá trị `allow_failure`, rule đầu tiên khớp, exit code thực tế và trạng thái tổng thể của pipeline. Sau đó kiểm tra `when`, `needs` hoặc trigger strategy của job downstream để hiểu vì sao pipeline tiếp tục hay dừng.

## 14. Ví dụ tổng hợp: cảnh báo tùy chọn và gate bắt buộc

Pipeline sau cho phép báo cáo license ở MR thất bại mà không chặn phản hồi ban đầu, nhưng yêu cầu test và kiểm tra phát hành ở nhánh mặc định phải thành công:

```yaml
stages:
  - test
  - policy
  - deploy

unit_test:
  stage: test
  script:
    - ./ci/unit-test.sh

license_report:
  stage: policy
  script:
    - ./ci/license-scan.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      allow_failure: true
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      allow_failure: false

deploy_staging:
  stage: deploy
  script:
    - ./ci/deploy-staging.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Kết quả mong đợi:

- Nếu unit test thất bại, pipeline thất bại và deploy không chạy.
- Nếu license scan thất bại trong MR pipeline, job hiển thị cảnh báo nhưng pipeline có thể tiếp tục.
- Nếu license scan thất bại trên nhánh mặc định, job là gate bắt buộc và pipeline thất bại.
- Nếu mọi job bắt buộc thành công, pipeline có thể tiếp tục đến deploy.

Ví dụ giả định project muốn scan license ở MR như một tín hiệu tư vấn, còn ở nhánh mặc định là chính sách bắt buộc. Nếu quy định thực tế yêu cầu license scan chặn merge ngay từ MR, hãy đặt `allow_failure: false` cho rule MR.

## 15. Nguyên tắc sử dụng allow_failure

- Chỉ cho phép thất bại với job có kết quả không phải điều kiện bắt buộc.
- Giữ `allow_failure: false` cho build, test, security và deploy gate quan trọng.
- Nhớ rằng allowed failure vẫn hiển thị cảnh báo ở job, nhưng không làm pipeline thất bại.
- Dùng `rules:allow_failure` khi chính sách thay đổi theo nguồn pipeline hoặc nhánh; rule khớp ghi đè cấp job.
- Dùng `allow_failure:exit_codes` khi chỉ một số mã thoát cụ thể được phép.
- Hiểu rằng lỗi allowed failure được xem là thành công khi tính `on_success`/`on_failure` và điều kiện chạy job sau.
- Phân biệt manual job tùy chọn ở cấp job với manual job bắt buộc trong `rules`.
- Kiểm tra `allow_failure` ở trigger job nếu downstream pipeline là một gate.
- Xem lại merge checks để bảo đảm các job bắt buộc thực sự chặn merge.
- Ghi rõ lý do và owner khi một job được cấu hình allowed failure; có kế hoạch chuyển thành gate nếu cần.

`allow_failure` giúp pipeline tiếp tục khi một bước không bắt buộc gặp lỗi, nhưng cũng có thể làm mất tác dụng của một gate nếu dùng sai. Khi mỗi job được phân loại rõ ràng, rule và exit code được cấu hình có chủ đích, trạng thái tổng thể của pipeline phản ánh đúng mức độ rủi ro mà nhóm chấp nhận.

## Tài liệu tham khảo

- [GitLab Docs: CI/CD YAML syntax reference — `allow_failure`](https://docs.gitlab.com/ci/yaml/#allow_failure)
- [GitLab Docs: Control how jobs run](https://docs.gitlab.com/ci/jobs/job_control/)
- [GitLab Docs: Specify when jobs run with `rules`](https://docs.gitlab.com/ci/jobs/job_rules/)
