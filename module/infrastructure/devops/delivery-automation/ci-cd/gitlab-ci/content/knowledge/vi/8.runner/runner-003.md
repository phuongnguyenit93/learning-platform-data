# Đăng ký runner bằng quy trình và token phù hợp với phiên bản

GitLab Runner là chương trình nhận job từ GitLab và thực thi chúng trong môi trường được cấu hình. Cài đặt Runner trên máy chỉ tạo ra khả năng chạy job; để GitLab giao việc cho máy đó, bạn còn phải đăng ký Runner với đúng GitLab instance, project hoặc group.

Quy trình đăng ký đã thay đổi qua các phiên bản GitLab. Quy trình hiện hành tạo Runner trong giao diện hoặc API, sau đó dùng **runner authentication token** để liên kết chương trình GitLab Runner với Runner đã tạo. Token đăng ký cũ (**runner registration token**) được đánh dấu deprecated và có thể bị vô hiệu hóa. Chọn đúng token và đúng tham số dòng lệnh giúp tránh lỗi đăng ký, đồng thời giữ được thông tin sở hữu và phạm vi hoạt động của Runner.

## 1. Phân biệt các loại token

Trong quá trình CI/CD có nhiều token với mục đích khác nhau. Không dùng chúng thay thế cho nhau:

| Loại token | Mục đích | Cách nhận diện và sử dụng |
|---|---|---|
| Runner authentication token | Xác thực Runner với GitLab khi Runner lấy job từ hàng đợi. | Token mới, thường có tiền tố glrt-; dùng với tham số --token. |
| Runner registration token (legacy) | Đăng ký một Runner mới theo quy trình cũ ở phạm vi instance, group hoặc project. | Token cũ theo phạm vi; dùng với --registration-token khi quy trình legacy còn được bật. |
| CI_JOB_TOKEN | Cấp quyền giới hạn cho một job đang chạy để truy cập một số tài nguyên GitLab. | GitLab cấp khi job bắt đầu; không dùng để đăng ký Runner. |

Runner authentication token được lưu trong cấu hình Runner, thường là file config.toml. Runner dùng token này để xác thực khi hỏi GitLab có job nào cần thực thi hay không. Sau khi Runner nhận job, môi trường job có thể sử dụng CI_JOB_TOKEN theo phạm vi quyền được GitLab hỗ trợ; job không cần và không nên nhận runner authentication token.

Hãy xem runner authentication token như một bí mật có quyền điều khiển Runner. Người có token có thể đăng ký một Runner manager khác cho cùng Runner và có thể khiến máy đó nhận mã nguồn cùng công việc của project. Không đưa token vào repository, .gitlab-ci.yml, log, ảnh chụp màn hình hoặc tài liệu chia sẻ công khai.

## 2. Chọn quy trình theo phiên bản GitLab

GitLab đã chuyển từ việc dùng registration token sang quy trình tạo Runner trước rồi mới đăng ký Runner:

| Phiên bản hoặc tình huống | Cách xử lý |
|---|---|
| GitLab 16.x và các phiên bản hỗ trợ quy trình mới | Tạo project, group hoặc instance runner trong giao diện/API để nhận runner authentication token. Đây là quy trình nên dùng. |
| GitLab 17.0 trở lên | Registration token cũ có thể bị administrator hoặc group owner vô hiệu hóa. Dùng runner authentication token cho đăng ký mới. |
| GitLab 17.0 trở lên nhưng tổ chức còn bật legacy registration | Có thể tiếp tục gặp quy trình cũ trong thời gian chuyển đổi; chỉ dùng khi quản trị viên xác nhận nó còn được bật. |
| GitLab 20.0 theo lộ trình tài liệu hiện hành | Registration token và một số tham số cấu hình legacy được lên lịch loại bỏ. Hãy chuyển sang runner authentication token trước khi nâng cấp đến phiên bản này. |
| Runner đã đăng ký từ trước khi nâng GitLab lên 17.0 | Runner hiện có tiếp tục hoạt động; thay đổi chủ yếu ảnh hưởng đến việc đăng ký Runner mới. |

GitLab Runner cũng cần tương thích với phiên bản GitLab server. Thay đổi định dạng yêu cầu đăng ký từ GitLab Runner 15.0 có thể khiến Runner không giao tiếp được với các phiên bản GitLab cũ hơn. Trước khi đăng ký, kiểm tra phiên bản đang cài:

~~~sh
gitlab-runner --version
~~~

Đối chiếu phiên bản GitLab server và GitLab Runner theo tài liệu tương thích của phiên bản đang vận hành. Nếu server Self-Managed đang ở phiên bản cũ, đừng tự động cài Runner mới nhất mà chưa xác minh khả năng tương thích; hãy nâng cấp server hoặc chọn phiên bản Runner phù hợp theo kế hoạch của quản trị viên.

## 3. Chọn phạm vi Runner

Trước khi tạo Runner, xác định project nào được phép sử dụng máy thực thi đó:

| Phạm vi | Ai có thể dùng | Khi nào nên chọn |
|---|---|---|
| Project runner | Project được gắn với Runner. | Máy có cấu hình hoặc quyền truy cập dành riêng cho một project. |
| Group runner | Các project và subgroup thuộc group. | Nhiều project cùng dùng một nhóm máy có cấu hình tương tự. |
| Instance runner | Các group và project trong GitLab instance, tùy thiết lập cho phép. | Hạ tầng Runner dùng chung do quản trị viên vận hành. |

Quyền tạo Runner phụ thuộc phạm vi. Thông thường, Maintainer có thể tạo project runner; Owner có thể tạo group runner; instance runner cần quyền administrator. Nếu không thấy nút tạo Runner, kiểm tra vai trò của tài khoản và chính sách runner registration trong tổ chức.

## 4. Chuẩn bị máy và executor

Trước khi đăng ký, chuẩn bị máy chạy Runner và xác định executor. Executor là môi trường mà Runner dùng để chạy từng job.

| Executor | Điều kiện và đặc điểm |
|---|---|
| shell | Chạy lệnh trực tiếp trên máy cài Runner. Cần cài sẵn công cụ build/test. Job có thể truy cập tài nguyên theo quyền của tài khoản chạy Runner. |
| docker | Cần Docker Engine hoạt động và Runner truy cập được Docker daemon. Mỗi job chạy trong container image đã chọn. |
| kubernetes | Cần cluster và quyền truy cập Kubernetes được cấu hình cho Runner. Job chạy trong pod. |

Đối với project thử nghiệm, Docker executor giúp tách môi trường job khỏi phần lớn phần mềm trên host. Shell executor đơn giản nhưng các lệnh của job chạy trực tiếp trên máy; chỉ dùng cho project và mã nguồn đáng tin cậy. Không bật chế độ privileged hoặc cấp quyền truy cập Docker socket rộng hơn nhu cầu thực tế.

Cài GitLab Runner theo hệ điều hành và phương thức triển khai được tổ chức hỗ trợ. Runner thường được đặt trên máy riêng với GitLab server. Nếu dùng Docker để chạy chính chương trình Runner, phải mount thư mục cấu hình bền vững vào container để file config.toml không mất khi container được tạo lại.

Sau khi cài, kiểm tra phiên bản và lệnh trợ giúp của đúng binary:

~~~sh
gitlab-runner --version
gitlab-runner register --help
~~~

Các lệnh quản trị cần dùng đúng chế độ chạy. Trên Linux, đăng ký Runner chạy như system service thường dùng sudo; nếu chạy ở user mode, cấu hình sẽ được lưu theo tài khoản hiện tại. Không đăng ký ở một tài khoản rồi khởi động service bằng tài khoản khác mà chưa xác định đúng file cấu hình.

## 5. Tạo Runner trong GitLab và lấy authentication token

Quy trình khuyến nghị bắt đầu trong giao diện GitLab. Ví dụ với project runner:

1. Mở project cần sử dụng Runner.
2. Vào **Settings > CI/CD** và mở phần **Runners**.
3. Chọn **Create project runner**.
4. Chọn hệ điều hành nơi GitLab Runner được cài.
5. Khai báo tags để job có thể chọn đúng Runner. Nếu muốn Runner nhận cả job không có tag, bật **Run untagged jobs**.
6. Đặt mô tả để nhận diện máy hoặc mục đích sử dụng. Xem lại các tùy chọn cấu hình bổ sung, chẳng hạn Runner chỉ chạy trên protected refs nếu đó là yêu cầu.
7. Chọn **Create runner** và làm theo hướng dẫn hiển thị cho hệ điều hành cùng executor đã chọn.
8. Sao chép runner authentication token trong thời gian GitLab hiển thị token.

Với group runner, tìm group rồi mở **Build > Runners**, chọn **Create group runner**. Người tạo cần vai trò Owner của group. Với instance runner, administrator mở **Admin > CI/CD > Runners** rồi chọn tạo instance runner.

GitLab chỉ hiển thị token trong thời gian ngắn ở bước đăng ký. Hãy chuyển token trực tiếp vào kho bí mật hoặc phiên terminal an toàn trên máy Runner. Không lưu nó trong file cấu hình dự án. Sau khi đăng ký, token được ghi vào config.toml của Runner.

## 6. Đăng ký bằng runner authentication token

Token mới có tiền tố thường gặp là glrt-. Dùng tham số **--token** để truyền token này cho lệnh đăng ký.

Ví dụ Linux với Docker executor:

~~~sh
sudo gitlab-runner register \
  --non-interactive \
  --url "https://gitlab.example.com" \
  --token "$RUNNER_AUTHENTICATION_TOKEN" \
  --executor "docker" \
  --docker-image "alpine:3.22" \
  --description "project-docker-runner"
~~~

Thay URL bằng địa chỉ gốc của GitLab instance. Với GitLab.com, dùng https://gitlab.com; với Self-Managed, dùng URL instance, không thêm đường dẫn project. Biến RUNNER_AUTHENTICATION_TOKEN phải được nạp an toàn vào phiên làm việc trước khi chạy lệnh. Không thay nó bằng giá trị giả trong production và không in giá trị token ra terminal.

Trong quy trình mới, hãy thiết lập phạm vi, tags, trạng thái protected, quyền nhận job không tag và các thuộc tính Runner được hỗ trợ trong bước tạo Runner ở giao diện hoặc API. Một số tham số cấu hình thuộc quy trình cũ như --tag-list, --run-untagged, --locked và --access-level không còn được áp dụng theo cách legacy khi dùng authentication token.

Bạn cũng có thể chạy lệnh tương tác:

~~~sh
sudo gitlab-runner register
~~~

Làm theo câu hỏi của phiên bản GitLab Runner đang cài: nhập GitLab instance URL, runner authentication token và executor. Nếu dùng Docker executor, nhập image mặc định phù hợp cho job. Giao diện và các câu hỏi cụ thể có thể khác giữa phiên bản Runner; ưu tiên thông tin do GitLab hiển thị trong bước tạo Runner và kiểm tra kết quả bằng lệnh gitlab-runner list.

Đối với Windows, mở PowerShell hoặc Command Prompt với quyền Administrator khi cần cài hoặc quản trị Windows service, sau đó chạy binary gitlab-runner.exe register theo hướng dẫn trên màn hình GitLab. Với Runner chạy trong Docker, dùng cùng thư mục volume đã mount lúc cài để lệnh đăng ký ghi cấu hình vào nơi service Runner sẽ đọc.

## 7. Quy trình legacy với registration token

Quy trình cũ dùng token ở phạm vi instance, group hoặc project và tham số **--registration-token**:

~~~sh
sudo gitlab-runner register \
  --non-interactive \
  --url "https://gitlab.example.com" \
  --registration-token "$RUNNER_REGISTRATION_TOKEN" \
  --executor "docker" \
  --docker-image "alpine:3.22" \
  --description "legacy-project-runner" \
  --tag-list "docker,linux" \
  --run-untagged "false" \
  --locked "true" \
  --access-level "not_protected"
~~~

Chỉ dùng ví dụ này khi quản trị viên xác nhận registration token còn được bật ở phạm vi cần đăng ký. Trong GitLab 17.0 trở lên, instance administrator hoặc group owner có thể vô hiệu hóa quy trình legacy. Tài liệu GitLab hiện hành đánh dấu registration token và một số tham số cũ là deprecated, với kế hoạch loại bỏ ở GitLab 20.0. Vì vậy, hãy dùng ví dụ legacy để hiểu hệ thống cũ hoặc hỗ trợ một môi trường đang chuyển đổi; mọi cài đặt mới nên sử dụng runner authentication token.

Không nhầm hai tham số. --token dành cho runner authentication token; --registration-token dành cho registration token cũ. Nếu đưa runner authentication token vào tham số --registration-token, GitLab Runner kích hoạt xử lý tương thích legacy. Trong chế độ này, một số tham số cũ như --locked, --access-level, --run-untagged, --tag-list, --paused, --maximum-timeout và --maintenance-note bị bỏ qua; các thuộc tính đó cần được đặt khi tạo Runner trong giao diện hoặc API.

Khi nâng cấp GitLab, hãy rà soát automation còn dùng --registration-token và chuyển sang luồng mới trước khi phiên bản server loại bỏ hỗ trợ legacy. Đừng giả định registration token tiếp tục hoạt động chỉ vì một Runner hiện có vẫn đang chạy.

## 8. Kiểm tra sau khi đăng ký

Sau khi lệnh đăng ký hoàn tất, GitLab Runner lưu một mục cấu hình trong config.toml. Trên Linux system mode, file thường ở /etc/gitlab-runner/config.toml. Nếu dùng user mode hoặc container volume riêng, đường dẫn sẽ phụ thuộc cách cài đặt. File này chứa thông tin xác thực; giới hạn quyền đọc và không đưa nội dung file vào log hỗ trợ.

Chạy các lệnh sau trên máy Runner:

~~~sh
sudo gitlab-runner list
sudo gitlab-runner verify
sudo gitlab-runner status
~~~

- list hiển thị các Runner đã cấu hình trên máy.
- verify kiểm tra Runner có thể kết nối tới GitLab hay không.
- status kiểm tra trạng thái service nếu Runner được cài như service.

Lệnh verify thành công chưa chứng minh service đang lấy và thực thi job. Mở trang **Build > Runners** hoặc **Settings > CI/CD > Runners** để xác nhận Runner xuất hiện và ở trạng thái online. Sau đó chạy một pipeline thử có tag phù hợp:

~~~yaml
runner_smoke_test:
  stage: test
  image: alpine:3.22
  tags:
    - docker
  script:
    - echo "Runner da nhan va chay job"
~~~

Tag trong job phải phù hợp với tags của Runner. Nếu Runner chỉ nhận job có tag mà job không khai báo tag, job có thể ở trạng thái pending. Nếu Runner chỉ nhận protected refs, pipeline trên branch hoặc tag không được bảo vệ cũng không thể dùng Runner đó.

## 9. Bảo vệ token và máy chạy Runner

Runner có thể đọc mã nguồn và thực thi script từ repository. Vì thế, bảo vệ máy Runner quan trọng tương đương bảo vệ token:

- Chỉ cấp project runner cho project cần dùng; chọn group hoặc instance runner khi có lý do chia sẻ rõ ràng.
- Không dùng shell executor cho project nhận mã nguồn hoặc merge request không đáng tin cậy.
- Tách Runner xử lý job không tin cậy khỏi Runner có quyền truy cập môi trường production hoặc secrets.
- Dùng protected Runner cho job cần giới hạn ở protected branches/tags và kiểm tra quy tắc bảo vệ tương ứng.
- Giới hạn quyền của tài khoản chạy service và quyền truy cập vào Docker daemon, Kubernetes credentials, file hệ thống và network nội bộ.
- Bảo vệ config.toml, không commit file này và không sao chép token vào log hoặc biến CI không cần thiết.
- Nếu token bị lộ, thu hồi hoặc xoay vòng theo quy trình quản trị Runner, sau đó cập nhật cấu hình trên các máy liên quan.

Runner authentication token có thể được GitLab xoay vòng tự động theo chính sách của instance. Nếu tổ chức dùng nhiều Runner manager cho cùng một cấu hình và gặp vấn đề sau khi xoay vòng, kiểm tra trạng thái từng manager và cập nhật token theo hướng dẫn của phiên bản GitLab đang vận hành.

## 10. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| 410 Gone - runner registration disallowed | Quy trình registration token cũ đã bị vô hiệu hóa ở instance, group hoặc project. | Tạo Runner trong giao diện/API và đăng ký bằng runner authentication token với --token. |
| Check registration token | Token sai, hết hiệu lực hoặc token không thuộc đúng phạm vi. | Kiểm tra lại URL instance, phạm vi token và quyền tạo Runner. Nếu dùng GitLab 17.0+, chuyển sang token mới. |
| Runner đã đăng ký nhưng hiển thị offline | Service chưa chạy, máy không kết nối được GitLab hoặc cấu hình URL sai. | Kiểm tra gitlab-runner status, log service, DNS, proxy, TLS và firewall. |
| Runner online nhưng job ở Pending | Tag không khớp, Runner không nhận job không tag, Runner đang paused hoặc job chạy trên ref không được bảo vệ. | Đối chiếu tags trong job và Runner; kiểm tra cài đặt run untagged, paused và protected. |
| Lệnh Docker thất bại | Docker daemon không hoạt động hoặc Runner không có quyền truy cập daemon. | Kiểm tra Docker Engine, quyền tài khoản service và cấu hình Docker executor. |
| Runner không giao tiếp được với GitLab server cũ | Phiên bản Runner không tương thích định dạng yêu cầu đăng ký của server. | Chọn GitLab Runner version phù hợp hoặc nâng cấp GitLab server theo kế hoạch. |
| Đăng ký xong nhưng service đọc cấu hình khác | Đăng ký ở user mode nhưng service chạy system mode, hoặc volume cấu hình Docker không giống nhau. | Xác định đúng config path và chạy register/list/verify trong cùng chế độ với service. |

Khi gặp lỗi, ghi lại phiên bản GitLab server, phiên bản GitLab Runner, executor, phạm vi Runner và thông báo lỗi. Không gửi token hoặc toàn bộ config.toml khi yêu cầu hỗ trợ; hãy che các giá trị nhạy cảm trước khi chia sẻ log.

## 11. Bài thực hành

1. Tạo một project runner trong project thử nghiệm, đặt tag docker và tắt nhận job không tag.
2. Trên máy có Docker Engine, kiểm tra phiên bản GitLab Runner và đăng ký bằng runner authentication token qua tham số --token.
3. Chạy gitlab-runner list, gitlab-runner verify và kiểm tra service. Xác nhận Runner online trong giao diện GitLab.
4. Tạo job có tag docker, chạy một lệnh đơn giản và quan sát log để xác nhận Runner đã thực thi job.
5. Xóa tag khỏi job hoặc thay bằng tag không khớp, quan sát trạng thái pending rồi khôi phục tag phù hợp.
6. Đọc hướng dẫn legacy, xác định điều kiện khiến registration token cũ bị từ chối và giải thích vì sao không nên dùng nó cho cài đặt mới.

## 12. Tự kiểm tra

- [ ] Tôi phân biệt được runner authentication token, runner registration token và CI_JOB_TOKEN.
- [ ] Tôi biết vì sao cần kiểm tra phiên bản GitLab server và GitLab Runner trước khi đăng ký.
- [ ] Tôi chọn đúng phạm vi project, group hoặc instance runner.
- [ ] Tôi biết tạo Runner trong GitLab và lấy token mới có tiền tố glrt-.
- [ ] Tôi dùng --token cho authentication token và nhận biết --registration-token là quy trình legacy.
- [ ] Tôi hiểu các thuộc tính tags, protected và run untagged cần được cấu hình đúng trong quy trình tạo Runner.
- [ ] Tôi biết kiểm tra Runner bằng list, verify, trạng thái service và một job thử nghiệm.
- [ ] Tôi bảo vệ token, config.toml và máy thực thi khỏi mã nguồn không đáng tin cậy.

## Tài liệu tham khảo

- [GitLab Docs: Registering runners](https://docs.gitlab.com/runner/register/)
- [GitLab Docs: Migrating to the new runner registration workflow](https://docs.gitlab.com/ci/runners/new_creation_workflow/)
- [GitLab Docs: Manage runners](https://docs.gitlab.com/ci/runners/runners_scope/)
- [GitLab Docs: GitLab Runner commands](https://docs.gitlab.com/runner/commands/)
- [GitLab Docs: Configure runners](https://docs.gitlab.com/ci/runners/configure_runners/)
