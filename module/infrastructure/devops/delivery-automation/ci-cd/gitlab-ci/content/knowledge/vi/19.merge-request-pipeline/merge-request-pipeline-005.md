# Ngăn cập nhật được merge khi các kiểm tra bắt buộc chưa đạt

## Mục tiêu

Sau bài này, bạn có thể cấu hình merge request pipeline để các kiểm tra bắt buộc phải hoàn tất thành công trước khi thay đổi được merge vào nhánh đích. Bạn sẽ biết cách bảo đảm pipeline được tạo cho merge request, giữ lỗi kiểm thử ở trạng thái thất bại, phân biệt job bắt buộc với job tùy chọn và bật merge check trong project GitLab.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Merge request là điểm kiểm soát quan trọng trước khi thay đổi đi vào nhánh dùng chung. Pipeline chỉ có tác dụng làm cổng chất lượng khi GitLab tạo đúng pipeline, các job bắt buộc thực sự xuất hiện và lỗi của chúng được phản ánh vào trạng thái pipeline.

## Luồng kiểm soát trước khi merge

Để ngăn thay đổi chưa đạt yêu cầu được merge, cần phối hợp ba lớp:

1. **Tạo merge request pipeline:** GitLab phải chạy pipeline gắn với merge request để kiểm tra thay đổi đang được đề xuất.
2. **Định nghĩa required jobs:** lint, unit test, integration test hoặc security scan bắt buộc phải xuất hiện và phải thành công.
3. **Bật merge check:** project yêu cầu pipeline liên quan đến merge request phải thành công trước khi cho phép merge.

```mermaid
flowchart TD
    A[Developer mở merge request] --> B[GitLab tạo MR pipeline]
    B --> C[Required jobs: lint, test, security]
    C --> D{Tất cả required jobs thành công?}
    D -->|Không| E[Pipeline failed hoặc running]
    E --> F[Không được merge]
    D -->|Có| G[Pipeline success]
    G --> H{Approval và branch rules đạt?}
    H -->|Không| F
    H -->|Có| I[Cho phép merge]
```

Pipeline thành công là một điều kiện của quy trình merge. Approval rules, quyền người dùng, protected branch và các chính sách khác vẫn được kiểm tra riêng. Không nên xem một pipeline xanh là sự thay thế cho review hoặc phê duyệt cần thiết.

## Bảo đảm GitLab tạo merge request pipeline

Merge request pipeline có `CI_PIPELINE_SOURCE` bằng `merge_request_event`. Có thể dùng `workflow: rules` để chỉ tạo pipeline cho merge request:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - when: never

stages:
  - validate
  - test
  - security
```

Trong cấu hình này, pipeline chỉ được tạo khi nguồn là merge request event. Nếu project cần cả branch pipeline hoặc pipeline schedule, hãy thêm các rule tương ứng và bảo đảm không vô tình tạo hai pipeline trùng lặp cho cùng một lần push.

Job cũng cần có rule khớp với merge request pipeline. Ví dụ, một job chỉ có rule `if: '$CI_PIPELINE_SOURCE == "push"'` sẽ không xuất hiện trong MR pipeline. Khi đó, pipeline có thể xanh dù job kiểm tra mà bạn nghĩ là bắt buộc chưa hề chạy.

## Định nghĩa các kiểm tra bắt buộc

Ví dụ sau tạo ba job bắt buộc: lint, unit tests và security scan. Các lệnh trong script là tên lệnh minh họa; hãy thay bằng script thực tế của repository.

```yaml
lint:
  stage: validate
  image: node:22-alpine
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  allow_failure: false
  script:
    - npm ci
    - npm run lint

unit_tests:
  stage: test
  image: node:22-alpine
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  allow_failure: false
  script:
    - npm ci
    - npm run test:ci
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml

security_scan:
  stage: security
  image: alpine:3.21
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  allow_failure: false
  script:
    - ./ci/security-scan.sh
```

Trong ví dụ:

- Cả ba job đều có rule cho `merge_request_event`, vì vậy chúng xuất hiện trong MR pipeline.
- `allow_failure: false` làm rõ rằng job thất bại sẽ khiến pipeline thất bại.
- Các stage chạy theo thứ tự `validate`, `test`, `security`; stage sau chờ stage trước hoàn tất theo quy tắc pipeline.
- `artifacts:reports:junit` cho GitLab hiển thị kết quả test. `when: always` giúp report được upload khi test thất bại nếu job đi đến bước upload artifacts.

Không khai báo `allow_failure: true` cho kiểm tra đang được dùng làm merge gate. Với `allow_failure: true`, job có thể thất bại nhưng pipeline vẫn được xem là thành công. Khi đó, merge check không còn chặn thay đổi theo kiểm tra đó.

## Lỗi của script phải truyền thành lỗi của job

GitLab dựa vào kết quả thực thi job để xác định job thành công hay thất bại. Lệnh kiểm tra phải trả mã thoát khác 0 khi phát hiện vấn đề.

Ví dụ, nếu lệnh test thất bại nhưng script dùng `|| true`, job có thể trả mã thoát 0 và được đánh dấu thành công:

```yaml
unit_tests:
  script:
    - npm test || true
```

Đây là cấu hình không phù hợp cho required check vì nó bỏ qua tín hiệu thất bại. Hãy để test runner trả mã lỗi thật:

```yaml
unit_tests:
  script:
    - npm ci
    - npm test
```

Nếu cần chạy bước thu thập log hoặc report sau khi test thất bại, hãy lưu mã thoát ban đầu, chạy bước thu thập bằng cách có kiểm soát rồi trả lại mã thoát test. Không biến lỗi test thành thành công chỉ để giữ pipeline màu xanh.

## Tránh required job bị bỏ qua

GitLab chỉ đánh giá các job được đưa vào pipeline. Nếu một required job không xuất hiện do `rules`, `workflow:rules`, `only/except` cũ hoặc điều kiện `changes`, job đó không thể làm merge gate cho pipeline hiện tại.

Ví dụ, nếu security scan chỉ chạy khi thư mục `src/` thay đổi, một merge request chỉ sửa file cấu hình có thể không có job scan. Điều đó chỉ phù hợp nếu chính sách chất lượng xác định rõ thay đổi đó không cần scan. Nếu kiểm tra là bắt buộc cho mọi merge request, hãy dùng rule luôn khớp với MR pipeline.

Kiểm tra các trường hợp sau:

- Mỗi required job có rule tạo job trong MR pipeline.
- `workflow:rules` không loại nguồn `merge_request_event`.
- Không có điều kiện `rules:changes` khiến required job biến mất ngoài ý muốn.
- `needs` không tham chiếu job có thể bị loại khỏi pipeline, trừ khi được thiết kế đúng với `needs:optional`.
- Job không bị cấu hình `when: manual` theo cách khiến nó trở thành bước tùy chọn.

Job không được tạo, job bị skipped và job thành công là ba trạng thái khác nhau. Hãy xem pipeline graph để xác nhận required job thực sự chạy, thay vì chỉ nhìn nhãn tổng thể màu xanh.

## Cẩn thận với manual job và `allow_failure`

Job manual có thể là một bước phê duyệt hoặc thao tác do người dùng kích hoạt. Nhưng manual job không tự động tương đương với một kiểm tra đã chạy.

- Manual job khai báo ngoài `rules` thường mặc định là optional (`allow_failure: true`). Pipeline có thể thành công dù job chưa được chạy.
- Manual job được khai báo trong một rule có hành vi mặc định khác; để tránh mơ hồ, hãy đặt rõ `allow_failure`.
- Nếu một thao tác manual thật sự phải hoàn tất trước merge, cấu hình `allow_failure: false` và kiểm tra pipeline ở trạng thái blocked cho tới khi job chạy xong.
- Không dùng manual job làm cách thay thế cho automated tests có thể chạy tự động.

Với kiểm tra tự động bắt buộc, lựa chọn rõ ràng nhất thường là job chạy tự động và `allow_failure: false`. Giữ phê duyệt của con người trong approval rules hoặc protected environment theo đúng mục đích.

## Bật merge check `Pipelines must succeed`

Việc cấu hình job trong YAML chưa đủ để tự nó ngăn merge. Project cần bật merge check yêu cầu pipeline thành công.

Trong project GitLab, mở phần **Settings > Merge requests** (tên hoặc vị trí có thể khác theo phiên bản), tìm nhóm **Merge checks** và bật **Pipelines must succeed**. Khi bật, GitLab yêu cầu pipeline liên quan đến merge request đạt trạng thái thành công trước khi cho phép merge.

Sau khi bật, kiểm tra một merge request thử nghiệm:

1. Mở merge request từ branch thử nghiệm vào nhánh đích.
2. Xác nhận pipeline được tạo và gắn với merge request.
3. Làm cho một required job thất bại; nút merge phải bị chặn theo merge check.
4. Sửa lỗi và push commit mới; xác nhận pipeline mới chạy lại.
5. Khi tất cả required jobs thành công, kiểm tra các điều kiện approval và branch policy khác trước khi merge.

Đừng chỉ dựa vào trạng thái pipeline của branch bất kỳ. Hãy xác nhận GitLab đang dùng pipeline phù hợp với merge request đó và merge check được bật trên đúng project.

## Bảo vệ nhánh đích

Để quy trình merge request có hiệu lực, cần bảo vệ nhánh đích như `main` hoặc `release/*`:

- Thiết lập branch rule/protected branch để hạn chế quyền push trực tiếp.
- Chỉ cho phép nhóm hoặc vai trò phù hợp merge vào nhánh được bảo vệ.
- Yêu cầu merge request và approvals theo chính sách của project.
- Bật **Pipelines must succeed** để kiểm tra CI là điều kiện trước merge.
- Nếu dùng protected variables hoặc protected runners, xác nhận pipeline MR có quyền cần thiết mà không mở secrets production cho mã nguồn không tin cậy.

Approval rules và pipeline success là các điều kiện độc lập. Một merge request có thể có pipeline xanh nhưng vẫn chưa đủ approval; ngược lại, đủ approval nhưng pipeline thất bại thì merge check vẫn phải chặn.

## MR pipeline và merged results pipeline

MR pipeline thông thường kiểm tra nội dung của source branch. Khi target branch thay đổi sau khi pipeline chạy, kết quả trước đó có thể không phản ánh chính xác trạng thái hợp nhất mới.

GitLab hỗ trợ merged results pipelines trên các phiên bản và cấu hình phù hợp. Cơ chế này tạo một merge commit tạm thời giữa source và target branch rồi chạy pipeline trên kết quả hợp nhất. Nó giúp phát hiện lỗi chỉ xuất hiện khi hai nhánh được kết hợp.

Với project cần kiểm tra chặt trước merge, hãy cân nhắc merged results pipelines và merge trains nếu instance hỗ trợ. Merge train xếp các merge request theo thứ tự và kiểm tra kết quả tích hợp dự kiến trước khi đưa thay đổi vào nhánh đích. Các tính năng này bổ sung cho required jobs và merge check; chúng không thay thế việc cấu hình job đúng.

## Phân biệt pipeline thành công với chất lượng thực sự đạt

Pipeline success chỉ cho biết các job được đưa vào pipeline đã hoàn tất theo cấu hình. Nó không chứng minh mọi kiểm tra mong muốn đã được khai báo.

| Cấu hình hoặc tình huống | Kết quả có thể xảy ra | Cách kiểm soát |
| --- | --- | --- |
| Required job chạy và thất bại, `allow_failure: false` | Pipeline failed; merge check chặn merge. | Sửa nguyên nhân và chạy lại pipeline. |
| Job thất bại nhưng `allow_failure: true` | Pipeline vẫn có thể success. | Chỉ dùng cho kiểm tra thực sự không bắt buộc; không dùng cho merge gate. |
| Required job không được tạo do `rules` | Pipeline có thể success dù kiểm tra chưa chạy. | Đảm bảo job luôn xuất hiện trong MR pipeline nếu là bắt buộc. |
| Script bỏ qua lỗi bằng `|| true` | Job có thể success dù test thất bại. | Trả mã thoát chính xác từ test runner. |
| Job manual optional chưa được chạy | Pipeline có thể success mà thao tác chưa diễn ra. | Dùng automated job hoặc manual blocking với `allow_failure: false` nếu thật sự bắt buộc. |
| Không có MR pipeline | Merge check không có kết quả kiểm tra phù hợp để dựa vào. | Kiểm tra `workflow:rules`, job rules và nguồn pipeline. |

Định nghĩa required checks cần được review như một phần của chính sách repository. Khi thêm một công nghệ mới hoặc thư mục mới, cập nhật pipeline để kiểm tra vẫn bao phủ đúng phạm vi.

## Chẩn đoán khi merge vẫn được phép dù kiểm tra chưa đạt

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Nút merge vẫn bật dù một job cảnh báo thất bại | Job có `allow_failure: true` hoặc được coi là optional. | Kiểm tra cấu hình `allow_failure` và trạng thái job. |
| Pipeline xanh nhưng không thấy job test | Rule không khớp, job bị skipped hoặc `workflow` tạo pipeline không đúng nguồn. | Kiểm tra `CI_PIPELINE_SOURCE`, `workflow:rules` và `rules` của job. |
| Push pipeline chạy nhưng MR pipeline không chạy | Job chỉ có rule cho `push` hoặc workflow loại `merge_request_event`. | Thêm rule cho MR và kiểm tra pipeline source. |
| Merge request không có pipeline | `workflow:rules` loại MR, cấu hình không tạo job hoặc pipeline không được kích hoạt. | Kiểm tra cấu hình đã hợp nhất và pipeline creation errors. |
| Job test xanh dù test có lỗi | Script nuốt exit code, wrapper trả 0 hoặc lệnh test không chạy. | Xem log, bỏ `|| true` và xác nhận test runner trả mã lỗi. |
| Merge bị chặn dù pipeline xanh | Thiếu approval, branch rule khác chưa đạt hoặc pipeline cần cập nhật theo target branch. | Kiểm tra merge requirements, approvals và trạng thái pipeline mới nhất. |
| Pipeline kiểm tra source branch nhưng merge commit có thể lỗi | Chưa bật merged results pipeline hoặc target branch đã thay đổi. | Bật merged results pipelines/merge trains nếu phù hợp và được hỗ trợ. |

Khi điều tra, kiểm tra theo thứ tự: pipeline có được tạo cho MR không, required jobs có xuất hiện không, từng job có thực sự chạy không, failure có được truyền đúng không và project có bật merge check không.

## Bài thực hành

1. Tạo pipeline chỉ chạy cho merge request bằng `workflow:rules`.
2. Thêm các job lint, unit test và security scan; bảo đảm mỗi job có rule khớp MR và `allow_failure: false`.
3. Làm một test thất bại có chủ đích; xác nhận job và pipeline chuyển failed.
4. Trong project thử nghiệm, bật **Pipelines must succeed** trong merge checks.
5. Tạo merge request và xác nhận GitLab không cho merge khi required job thất bại.
6. Sửa lỗi, push commit mới và xác nhận pipeline thành công thì merge check được đáp ứng.
7. Thử thêm `allow_failure: true` hoặc làm job biến mất qua `rules`; quan sát vì sao pipeline có thể xanh dù kiểm tra không chạy hoặc không còn bắt buộc, sau đó khôi phục cấu hình an toàn.
8. Nếu instance hỗ trợ, bật merged results pipelines và so sánh kết quả source branch với kết quả merge tạm thời.

Khi hoàn thành, bạn có thể dùng merge request pipeline như một cổng chất lượng có thể kiểm chứng: pipeline phải được tạo, required jobs phải chạy và thất bại phải được truyền thành trạng thái pipeline thất bại. Kết hợp với `Pipelines must succeed`, protected branch và approvals, GitLab sẽ ngăn thay đổi được merge khi các điều kiện bắt buộc chưa đạt.
