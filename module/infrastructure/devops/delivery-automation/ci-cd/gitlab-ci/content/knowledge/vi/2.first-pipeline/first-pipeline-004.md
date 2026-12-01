# Commit cấu hình rồi quan sát pipeline được tạo

## Mục tiêu

Sau bài này, bạn có thể đưa file `.gitlab-ci.yml` lên GitLab bằng một commit, nhận biết thời điểm pipeline được tạo và tìm đúng thông tin để kiểm tra lần chạy đó. Bạn cũng có thể phân biệt pipeline chưa được tạo với pipeline đã có nhưng job đang chờ runner.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`. Trong toàn module, các cấu hình job, stage, rule và runner sẽ được dùng để tự động hóa build, kiểm thử, đóng gói và triển khai; ở đây, ta tập trung vào vòng đầu tiên: commit cấu hình, push lên repository và quan sát kết quả GitLab tạo ra.

## Từ commit đến pipeline

Khi bạn tạo hoặc sửa `.gitlab-ci.yml` trên máy cá nhân, GitLab chưa nhận được thay đổi đó. Một commit chỉ nằm trong repository local cũng chưa làm GitLab chạy pipeline. GitLab có thể xử lý thay đổi sau khi commit được push lên repository từ xa và sự kiện push đáp ứng điều kiện chạy pipeline.

Quá trình cơ bản diễn ra như sau:

1. Bạn thêm `.gitlab-ci.yml` vào repository và kiểm tra cấu hình.
2. Bạn commit thay đổi rồi push commit lên một nhánh trên GitLab.
3. GitLab nhận sự kiện push, tìm file cấu hình CI/CD tại đường dẫn được thiết lập cho project. Mặc định, đường dẫn này là `.gitlab-ci.yml` ở thư mục gốc repository.
4. GitLab phân tích cấu hình và áp dụng các điều kiện tạo pipeline, chẳng hạn `workflow: rules` và `rules` của job.
5. Nếu cấu hình và điều kiện hợp lệ, GitLab tạo pipeline gắn với commit đó. Các job trong pipeline sau đó được đưa vào hàng đợi để runner thực thi.

**Pipeline và job là hai đối tượng khác nhau.** Pipeline biểu diễn một lần chạy CI/CD gắn với một commit và nguồn kích hoạt. Job là một công việc cụ thể bên trong pipeline. Vì vậy, pipeline có thể đã được tạo trong khi job vẫn ở trạng thái chờ runner.

## Chuẩn bị cấu hình tối thiểu

Tại thư mục gốc của repository, tạo file có tên chính xác là `.gitlab-ci.yml`. Ví dụ dưới đây khai báo một stage và một job đơn giản:

    stages:
      - verify

    check-pipeline:
      stage: verify
      script:
        - echo "Pipeline được tạo từ commit $CI_COMMIT_SHORT_SHA"
        - echo "Nhánh hiện tại: $CI_COMMIT_REF_NAME"

Trong cấu hình này:

- `stages` khai báo thứ tự các giai đoạn của pipeline. Pipeline mẫu chỉ có stage `verify`.
- `check-pipeline` là tên job. Tên này sẽ xuất hiện trong danh sách job trên giao diện GitLab.
- `stage` đặt job vào stage `verify`.
- `script` liệt kê các lệnh runner cần thực thi.
- `CI_COMMIT_SHORT_SHA` và `CI_COMMIT_REF_NAME` là các biến CI/CD được GitLab cung cấp, lần lượt cho biết mã commit rút gọn và tên nhánh hoặc tag đang chạy.

Ví dụ chỉ dùng lệnh `echo` để bạn dễ nhận ra job đã chạy và commit nào đã kích hoạt nó. Khi pipeline được tạo, runner phù hợp vẫn cần sẵn sàng để thực thi job. Nếu project chưa có runner khả dụng, job có thể ở trạng thái `pending` dù pipeline đã xuất hiện.

Trước khi commit, hãy kiểm tra file và nội dung thay đổi. Nếu project có công cụ CI Lint hoặc trình soạn thảo pipeline của GitLab, bạn có thể dùng chức năng kiểm tra cấu hình để phát hiện lỗi cú pháp YAML và lỗi cấu hình trước khi push.

    git status
    git diff -- .gitlab-ci.yml

## Commit và push cấu hình

Khi cấu hình đã sẵn sàng, commit file rồi push nhánh lên GitLab. Ví dụ sau dùng nhánh `main`:

    git add .gitlab-ci.yml
    git commit -m "Add first GitLab CI pipeline"
    git push -u origin main

Nếu repository dùng tên nhánh khác, thay `main` bằng tên nhánh đó. Tùy chọn `-u` thiết lập upstream khi push lần đầu; nếu nhánh đã có upstream, bạn thường chỉ cần chạy `git push`.

Sau lệnh push, kiểm tra mã commit mới nhất bằng `git log -1 --oneline` nếu cần. Mã commit này giúp bạn đối chiếu thay đổi local với pipeline trên GitLab. Nếu bạn chỉ chạy `git commit` mà chưa push, hãy push trước khi tìm pipeline trên giao diện GitLab.

## Tìm pipeline trên GitLab

Mở project vừa nhận commit và vào **Build > Pipelines**. Trong danh sách pipeline, tìm dòng có nhánh và commit tương ứng với lần push vừa thực hiện. Hãy kiểm tra các thông tin sau:

| Thông tin | Ý nghĩa |
| --- | --- |
| Pipeline ID | Mã định danh của lần chạy pipeline trên project. |
| Commit | Commit mà pipeline sử dụng; đối chiếu với mã commit bạn vừa push. |
| Branch hoặc tag | Nhánh hoặc tag gắn với pipeline. |
| Source | Sự kiện tạo pipeline, ví dụ `push` hoặc `merge_request_event`. |
| Status | Trạng thái hiện tại của pipeline. |

Nhấn vào pipeline ID để mở trang chi tiết. Sơ đồ pipeline cho biết các stage và job được cấu hình. Chọn job `check-pipeline` để xem log thực thi. Nếu job chạy thành công, log sẽ hiển thị mã commit rút gọn và tên nhánh tương ứng với pipeline.

Một lần push thông thường tạo pipeline có source là `push` khi cấu hình cho phép nguồn này. Nếu project bật pipeline cho merge request hoặc có các quy tắc nguồn khác, cùng một thay đổi có thể liên quan đến loại pipeline khác. Hãy đọc trường **Source** thay vì chỉ dựa vào tên nhánh để xác định pipeline được kích hoạt theo cách nào.

## Đọc trạng thái pipeline và job

Các trạng thái giúp bạn xác định bước tiếp theo:

| Trạng thái | Cách hiểu và việc cần kiểm tra |
| --- | --- |
| `created` | Pipeline đã được tạo; các job đang chờ được xử lý. |
| `pending` | Có job đang chờ runner. Kiểm tra runner có hoạt động, được phép dùng cho project và có tag phù hợp với job hay không. |
| `running` | Runner đang thực thi một hoặc nhiều job. Mở job để theo dõi log. |
| `success` | Các job bắt buộc đã hoàn tất thành công. Kiểm tra log để xác nhận lệnh mong đợi đã chạy. |
| `failed` | Có job thất bại. Mở job thất bại, đọc trace log và tìm lệnh trả về mã thoát khác 0 hoặc thông báo lỗi. |
| `canceled` | Pipeline hoặc job đã bị hủy. Kiểm tra ai hoặc quy trình nào đã hủy nếu cần điều tra. |
| `skipped` | Job hoặc pipeline bị bỏ qua theo điều kiện cấu hình hoặc thao tác điều khiển. Xem lại `rules`, `workflow` và ngữ cảnh kích hoạt. |

Đừng xem `pending` là bằng chứng cấu hình không tạo được pipeline. Pipeline đã tồn tại; runner chưa nhận job để chạy. Ngược lại, nếu không tìm thấy pipeline gắn với commit, hãy kiểm tra bước kích hoạt và điều kiện tạo pipeline trước khi điều tra log của runner.

## Khi push xong nhưng không thấy pipeline

Hãy kiểm tra lần lượt các nguyên nhân phổ biến sau:

1. **Commit chưa được push.** Xác nhận commit đã có trên remote và bạn đang xem đúng project, đúng nhánh.
2. **Sai tên hoặc vị trí file.** Theo mặc định, GitLab đọc `.gitlab-ci.yml` ở thư mục gốc repository. Nếu project được cấu hình dùng đường dẫn CI/CD tùy chỉnh, file phải nằm đúng vị trí đó.
3. **Cấu hình không hợp lệ.** Kiểm tra thụt lề YAML, tên key, cấu trúc job và các trường bắt buộc. Dùng CI Lint để xác thực cấu hình.
4. **Thông điệp commit yêu cầu bỏ qua CI.** Các dấu như `[ci skip]` hoặc `[skip ci]` trong commit message có thể khiến pipeline cho commit đó bị bỏ qua.
5. **Điều kiện tạo pipeline không khớp.** `workflow: rules` có thể ngăn pipeline được tạo cho sự kiện hiện tại. Điều kiện `rules` của job cũng có thể loại job khỏi pipeline; nếu không còn job phù hợp, pipeline có thể không được tạo như mong đợi.
6. **Bạn đang tìm sai loại pipeline.** Kiểm tra nhánh, commit và trường **Source**. Nếu đang kiểm tra pipeline merge request, hãy chắc rằng cấu hình và sự kiện hiện tại đáp ứng điều kiện cho loại pipeline đó.

Nếu pipeline đã xuất hiện nhưng job ở `pending`, kiểm tra runner của project. Runner phải ở trạng thái hoạt động, được phép chạy job của project và đáp ứng các tag mà job yêu cầu. Nếu job ở `failed`, mở job để đọc trace log; trạng thái tổng thể chỉ cho biết có lỗi, còn log mới chỉ ra lệnh hoặc bước gây lỗi.

## Xác nhận pipeline gắn với commit mới

Sau khi pipeline đầu tiên chạy, hãy sửa một dòng thông báo trong `script`, chẳng hạn đổi nội dung lệnh `echo`, rồi commit và push lần nữa. Mở **Build > Pipelines** và xác nhận có pipeline mới gắn với mã commit mới. Mở pipeline đó để so sánh commit, source, stage và log của job.

Thao tác này giúp bạn kiểm tra toàn bộ vòng lặp cơ bản: thay đổi cấu hình, commit, push, GitLab tạo pipeline và runner thực thi job. Khi đã quan sát được vòng lặp này, bạn có nền tảng để bổ sung nhiều stage, kiểm thử, artifact, cache, rule và các bước triển khai trong những bài tiếp theo.

Trong quá trình thực hành, chỉ lưu cấu hình pipeline và mã nguồn cần thiết vào repository. Không ghi token, mật khẩu hoặc khóa truy cập trực tiếp trong `.gitlab-ci.yml` hay lệnh `echo`; các giá trị bí mật cần được quản lý bằng CI/CD variables với phạm vi và quyền truy cập phù hợp.
