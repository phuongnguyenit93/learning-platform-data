# Phụ thuộc vào job có thể không được tạo và nhu cầu optional

Trong GitLab CI/CD, một job có thể chỉ được thêm vào pipeline khi thỏa mãn điều kiện như loại pipeline, nhánh, thay đổi file hoặc biến được truyền vào. Khi một job khác khai báo `needs` tới job có điều kiện đó, pipeline cần xử lý trường hợp job được tham chiếu không xuất hiện.

Mặc định, một dependency trong `needs` là bắt buộc. Nếu job được tham chiếu không được tạo trong pipeline, GitLab không thể thỏa mãn đồ thị phụ thuộc và có thể từ chối tạo pipeline. Thuộc tính `optional: true` cho phép một dependency cụ thể được vắng mặt. Khi job đó có mặt, quan hệ phụ thuộc vẫn có hiệu lực; khi job không được tạo, GitLab bỏ qua riêng quan hệ đó.

## 1. Vì sao job có thể không xuất hiện trong pipeline?

GitLab không nhất thiết tạo mọi job được khai báo trong `.gitlab-ci.yml` cho mọi lần chạy. Các điều kiện cấu hình quyết định job nào được đưa vào pipeline. Những nguyên nhân thường gặp gồm:

- `rules` chỉ thêm job khi biểu thức điều kiện đúng, ví dụ chỉ chạy kiểm tra bảo mật trong merge request.
- `rules:changes` chỉ thêm job khi những đường dẫn được theo dõi có thay đổi.
- `rules:exists` chỉ thêm job khi file hoặc đường dẫn được chỉ định tồn tại.
- `only` và `except` trong cấu hình cũ giới hạn nhánh hoặc loại pipeline được phép tạo job.
- Cấu hình được nạp qua `include` có điều kiện, nên định nghĩa job có thể không có trong một số pipeline.

Ví dụ, job `security-scan` chỉ được tạo cho merge request:

```yaml
security-scan:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run security scan"
```

Khi pipeline được tạo từ merge request, điều kiện đúng và `security-scan` được thêm vào pipeline. Khi pipeline được tạo từ một lần push thông thường, điều kiện không đúng và GitLab không tạo job `security-scan` trong pipeline đó. Job bị loại khỏi pipeline khác với một job đã được tạo nhưng chạy thất bại: trường hợp đầu tiên là không có job để lập lịch hoặc chờ.

## 2. Dependency mặc định là bắt buộc

Xét cấu hình sau:

```yaml
stages:
  - build
  - test
  - report

build-app:
  stage: build
  script:
    - echo "Build application"

security-scan:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run security scan"

publish-report:
  stage: report
  needs:
    - build-app
    - security-scan
  script:
    - echo "Publish pipeline report"
```

`publish-report` khai báo phụ thuộc bắt buộc vào cả `build-app` và `security-scan`. Trong pipeline merge request, cả hai job có mặt nên GitLab có thể xây dựng đồ thị phụ thuộc. Trong pipeline push thông thường, `security-scan` không được tạo, nhưng `publish-report` vẫn tham chiếu tới nó. GitLab không thể tìm thấy job bắt buộc đó và có thể báo lỗi khi tạo pipeline.

Đây là lỗi cấu hình xảy ra ở giai đoạn tạo pipeline, trước khi Runner thực thi các lệnh. Vì vậy, có thể không có job log để điều tra; cần xem thông báo lỗi tạo pipeline và đối chiếu những job được thêm bởi `rules`, `only` hoặc `except`.

## 3. Dùng `needs:optional` cho dependency có thể vắng mặt

Để cho phép `security-scan` không xuất hiện trong một số pipeline, khai báo dependency dưới dạng object và đặt `optional: true`:

```yaml
stages:
  - build
  - test
  - report

build-app:
  stage: build
  script:
    - echo "Build application"

security-scan:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run security scan"

publish-report:
  stage: report
  needs:
    - job: build-app
    - job: security-scan
      optional: true
      artifacts: false
  script:
    - echo "Publish pipeline report"
```

Trong cấu hình này:

- `build-app` là dependency bắt buộc. `publish-report` luôn phải chờ job build hoàn tất.
- `security-scan` là dependency tùy chọn. Nếu job được tạo, `publish-report` chờ job đó hoàn tất theo quan hệ `needs`.
- Nếu `security-scan` không được tạo, GitLab bỏ qua quan hệ phụ thuộc đó và vẫn tạo được pipeline.
- `artifacts: false` thể hiện `publish-report` chỉ cần quan hệ thứ tự với `security-scan`, không cần tải artifact của job này.

Thuộc tính `optional` nằm trên từng mục trong danh sách `needs`. Nó áp dụng cho đúng dependency được khai báo, không biến toàn bộ `needs` của job thành tùy chọn. Các dependency khác vẫn bắt buộc nếu không có `optional: true`.

## 4. Hành vi trong từng trường hợp

Với ví dụ trên, cách GitLab xử lý có thể tóm tắt như sau:

| Trường hợp | Hành vi của `publish-report` |
| --- | --- |
| `build-app` và `security-scan` đều được tạo | Chờ cả hai dependency hoàn tất rồi mới chạy. |
| `build-app` được tạo, `security-scan` không được tạo | Chờ `build-app`; bỏ qua dependency tùy chọn bị thiếu. |
| `build-app` không được tạo | Pipeline vẫn có dependency bắt buộc không tồn tại và có thể không được tạo thành công. |
| `security-scan` được tạo nhưng thất bại | `optional: true` không bỏ qua lỗi của job đã tồn tại; job phụ thuộc vẫn tuân theo quy tắc thất bại thông thường. |

Điểm cuối rất quan trọng: `optional: true` chỉ xử lý sự vắng mặt của job trong pipeline. Nó không có nghĩa “job này thất bại cũng được”. Nếu muốn cho phép một job hiện diện nhưng có thể thất bại mà không chặn pipeline, đó là mục đích của `allow_failure`, một thuộc tính khác với `needs:optional`.

## 5. Cẩn thận khi mọi dependency tùy chọn đều vắng mặt

Nếu một job chỉ có các dependency tùy chọn và tất cả những job đó đều không được tạo, danh sách phụ thuộc hiệu lực trở thành rỗng. Khi đó job hoạt động như khi khai báo `needs: []`: nó có thể bắt đầu ngay khi pipeline được tạo, không phải chờ ranh giới stage thông thường.

Ví dụ sau có thể gây bất ngờ:

```yaml
stages:
  - build
  - report

optional-metadata:
  stage: build
  rules:
    - if: '$CI_COMMIT_BRANCH == "release"'
  script:
    - echo "Create release metadata"

publish-summary:
  stage: report
  needs:
    - job: optional-metadata
      optional: true
  script:
    - echo "Publish summary"
```

Trên nhánh `release`, `publish-summary` chờ `optional-metadata`. Trên nhánh khác, job metadata không được tạo; vì không còn dependency hiệu lực, `publish-summary` có thể chạy ngay, dù nó được gán vào stage `report`.

Nếu `publish-summary` vẫn phải chờ một công việc nền tảng, hãy khai báo công việc đó như dependency bắt buộc:

```yaml
publish-summary:
  stage: report
  needs:
    - job: build-app
    - job: optional-metadata
      optional: true
  script:
    - echo "Publish summary after build"
```

Trong ví dụ này, `build-app` là điểm neo bắt buộc để bảo đảm job báo cáo không chạy trước khi build hoàn tất. `optional-metadata` chỉ bổ sung điều kiện chờ khi nó thực sự xuất hiện.

## 6. Optional dependency và artifact

Khi một job dùng `needs` để phụ thuộc vào job khác, GitLab mặc định tải artifact từ job được liệt kê nếu artifact có sẵn. Với dependency tùy chọn, cần quyết định rõ job tiêu thụ có cần file do job tùy chọn tạo ra hay không.

Nếu không cần file, đặt `artifacts: false` cho dependency đó:

```yaml
publish-report:
  stage: report
  needs:
    - job: build-app
      artifacts: true
    - job: security-scan
      optional: true
      artifacts: false
  script:
    - ./scripts/publish-report.sh
```

Nếu cần artifact khi job tùy chọn có mặt, có thể giữ `artifacts: true` (giá trị mặc định) và thiết kế script để xử lý trường hợp file không tồn tại:

```yaml
publish-report:
  stage: report
  needs:
    - job: build-app
      artifacts: true
    - job: security-scan
      optional: true
      artifacts: true
  script:
    - if [ -f security-report.json ]; then echo "Use security report"; else echo "No security report for this pipeline"; fi
    - ./scripts/publish-report.sh
```

Ví dụ shell trên phù hợp với Runner dùng shell kiểu Unix. Nếu Runner sử dụng PowerShell hoặc một môi trường khác, cần viết lệnh kiểm tra file tương ứng. Quan trọng là script không giả định artifact của dependency tùy chọn luôn tồn tại.

Khi job tiêu thụ bắt buộc phải có artifact, không nên chỉ đánh dấu dependency là tùy chọn rồi tiếp tục như thể file luôn có mặt. Có thể bảo đảm job tạo artifact luôn được thêm vào pipeline, đồng bộ `rules` của job tiêu thụ với job tạo artifact, hoặc cung cấp một job thay thế tạo đầu ra tương thích.

## 7. Chọn cách xử lý đúng cho từng quan hệ

Không phải dependency nào cũng nên đặt `optional: true`. Hãy xác định vai trò của job được tham chiếu:

| Nhu cầu | Cách cấu hình phù hợp |
| --- | --- |
| Job tiêu thụ luôn cần kết quả của job tạo dữ liệu | Giữ dependency bắt buộc và bảo đảm job tạo dữ liệu luôn được thêm khi job tiêu thụ được thêm. |
| Job tiêu thụ có thể tiếp tục khi một bước kiểm tra bổ sung không được tạo | Dùng `optional: true` cho đúng dependency đó. |
| Job tiêu thụ chỉ có ý nghĩa khi job tạo dữ liệu xuất hiện | Dùng điều kiện `rules` tương ứng cho job tiêu thụ, hoặc tổ chức lại cấu hình để hai job được thêm cùng điều kiện. |
| Job tiêu thụ cần một artifact dù một nhánh điều kiện không tạo job gốc | Tạo job thay thế hoặc artifact mặc định; không để script giả định file tùy chọn luôn có mặt. |
| Job tiêu thụ phải chờ một bước nền tảng và có thể chờ thêm bước bổ sung | Giữ bước nền tảng là dependency bắt buộc, đánh dấu bước bổ sung là tùy chọn. |

`optional: true` nên phản ánh một quyết định nghiệp vụ: pipeline thực sự có thể tiếp tục mà không cần công việc đó hay không. Đừng dùng nó chỉ để làm biến mất lỗi tạo pipeline nếu job tiêu thụ vẫn cần kết quả của job bị thiếu.

## 8. Kiểm tra cấu hình và chẩn đoán lỗi

Khi GitLab báo một job cần job khác nhưng job đó không có trong pipeline, hãy kiểm tra theo trình tự:

1. Xác định job tiêu thụ khai báo `needs` tới job nào.
2. Mở cấu hình của job được tham chiếu và kiểm tra `rules`, `only`, `except` hoặc nguồn `include`.
3. Xác định điều kiện nào đúng với loại pipeline đang chạy, nhánh, biến và thay đổi file hiện tại.
4. Quyết định dependency là bắt buộc hay tùy chọn theo nhu cầu đầu vào thực tế.
5. Nếu tùy chọn, thêm `optional: true` vào đúng mục `needs`; nếu bắt buộc, điều chỉnh điều kiện tạo job để job tiêu thụ không tồn tại khi thiếu đầu vào.
6. Kiểm tra artifact và script của job tiêu thụ trong cả trường hợp dependency có mặt lẫn vắng mặt.
7. Dùng CI Lint và tạo các loại pipeline đại diện, chẳng hạn push và merge request, để xác nhận đồ thị phụ thuộc được tạo đúng.

CI Lint giúp phát hiện lỗi cấu trúc và một số lỗi cấu hình, nhưng cần kiểm tra các biến thể pipeline thực tế để xác nhận từng nhánh `rules` cho ra đúng tập job. Một pipeline push thành công không chứng minh pipeline merge request hoặc pipeline trên nhánh release cũng có đồ thị đúng.

## 9. Thực hành

Tạo job `build-app` luôn được thêm vào pipeline và job `security-scan` chỉ được thêm khi `CI_PIPELINE_SOURCE` là `merge_request_event`. Tạo `publish-report` ở stage sau, với `needs` bắt buộc tới `build-app` và `needs` tùy chọn tới `security-scan`. Chạy một pipeline push và một pipeline merge request để quan sát sự khác nhau trong danh sách job và thời điểm `publish-report` bắt đầu.

Tiếp theo, bỏ `optional: true` khỏi dependency `security-scan`, chạy lại pipeline push và quan sát lỗi khi job được tham chiếu không xuất hiện. Khôi phục `optional: true`, rồi thử bỏ dependency bắt buộc `build-app` để kiểm tra hành vi khi tất cả dependency tùy chọn đều vắng mặt. So sánh với trường hợp có `build-app` làm dependency bắt buộc.

Cuối cùng, cho `security-scan` tạo một file báo cáo. Thử cấu hình `artifacts: true` và `artifacts: false` trên dependency tùy chọn. Chỉnh script `publish-report` để xử lý khi file không tồn tại, sau đó ghi lại trong tình huống nào dependency tùy chọn là an toàn và tình huống nào cần đồng bộ điều kiện tạo job hoặc cung cấp đầu ra thay thế.
