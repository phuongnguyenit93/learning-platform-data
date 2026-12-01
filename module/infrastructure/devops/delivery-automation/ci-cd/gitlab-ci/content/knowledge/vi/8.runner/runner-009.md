# Thu hồi runner và thông tin xác thực khi ngừng sử dụng

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Runner thực thi mã nguồn và có thể tiếp cận mạng nội bộ, registry, artifact cùng các thông tin xác thực mà job được cấp. Khi runner không còn được sử dụng, tổ chức cần thu hồi quyền kết nối, dừng các tiến trình runner manager và xử lý credentials đã từng được sử dụng trên máy đó.

Bài học này trình bày cách ngừng một runner có kế hoạch, cách xử lý khi token hoặc máy runner bị lộ, và cách xác minh việc thu hồi đã hoàn tất. Sau bài học, người học có thể:

- Phân biệt pause runner, xóa runner record và thu hồi runner authentication token.
- Lập danh sách project, job, runner manager và credentials phụ thuộc trước khi ngừng runner.
- Thực hiện quy trình ngừng runner theo thứ tự giảm gián đoạn và thu hồi quyền truy cập.
- Phân biệt runner authentication token với secrets được cấp cho script của job.
- Thu hồi hoặc xoay vòng CI/CD variables, deploy keys, deploy tokens và thông tin xác thực cloud có liên quan.
- Dọn cấu hình, cache và tài nguyên thực thi trên máy runner một cách có kiểm soát.
- Xử lý nhanh khi runner hoặc token bị xâm phạm và xác minh không còn khả năng nhận job.

## 1. Vì sao phải thu hồi runner khi ngừng sử dụng?

Một runner đang hoạt động có thể tiếp tục nhận job nếu nó còn được GitLab cho phép và có runner manager kết nối. Máy runner cũng có thể giữ cấu hình, token, cache, workspace, file tạm và credentials mà job đã sử dụng. Nếu chỉ tắt máy hoặc gỡ ứng dụng GitLab Runner, runner record và token ở phía GitLab có thể vẫn còn tồn tại.

Việc ngừng runner thường xảy ra khi:

- Thay máy ảo, máy chủ hoặc cụm Kubernetes.
- Chuyển job sang runner dùng chung hoặc một nền tảng CI khác.
- Kết thúc dự án hoặc ngừng một môi trường triển khai.
- Runner cũ không còn được vá, không đáp ứng yêu cầu bảo mật hoặc không còn người quản trị.
- Phát hiện runner manager bị xâm nhập hoặc runner authentication token bị lộ.

Thu hồi đầy đủ giúp ngăn runner cũ nhận job trong tương lai, giảm nguy cơ token bị sử dụng lại và tránh để credentials cũ tồn tại trên máy không còn được quản lý.

## 2. Phân biệt pause, delete và revoke

Các thao tác này có mục đích khác nhau:

| Thao tác | Tác động chính | Khi nào dùng |
| --- | --- | --- |
| Pause runner | Tạm ngừng nhận job mới theo cấu hình GitLab. | Bảo trì, chuyển đổi hoặc bắt đầu giai đoạn drain job. |
| Resume runner | Cho phép runner tiếp tục nhận job phù hợp. | Khôi phục sau bảo trì khi runner vẫn được tin cậy. |
| Xóa runner record khỏi GitLab | Loại runner khỏi phạm vi quản lý và ngăn runner đó tiếp tục được dùng theo record đã xóa. | Ngừng runner vĩnh viễn hoặc thay runner bằng danh tính mới. |
| Reset/revoke runner authentication token | Làm mất hiệu lực token cũ theo cơ chế quản lý token của GitLab. | Token bị lộ hoặc cần thay token trong khi vẫn giữ runner record. |
| Dừng GitLab Runner/runner manager | Dừng tiến trình đang kết nối và thực thi job trên máy. | Ngừng một manager hoặc tắt toàn bộ hạ tầng runner. |
| Gỡ ứng dụng và xóa cấu hình cục bộ | Loại bỏ phần mềm, token và dữ liệu trên máy. | Hoàn tất thu hồi trên host, máy ảo hoặc node. |

Pause chỉ là biện pháp điều phối. Nó không tự xóa runner record, không đồng nghĩa token đã bị thu hồi và không nhất thiết dừng các job đang chạy. Xóa runner record cũng không tự động thu hồi các credentials riêng mà script đã sử dụng, chẳng hạn token cloud hoặc SSH key lưu trong CI/CD variables.

Nếu chỉ chuyển runner sang một máy mới nhưng vẫn muốn giữ danh tính runner, hãy dùng quy trình reset/rotate token và cập nhật các manager được phép tiếp tục sử dụng. Nếu ngừng vĩnh viễn, cần xóa runner record hoặc thu hồi token theo cơ chế GitLab đang dùng, đồng thời dừng và dọn mọi manager.

## 3. Những thông tin cần kiểm kê trước khi ngừng runner

Trước khi thay đổi trạng thái, hãy xác định runner đang phục vụ những gì. Một runner group hoặc instance có thể được nhiều project sử dụng; một runner record cũng có thể được phục vụ bởi nhiều runner manager. Chỉ tắt một máy không đủ nếu còn manager khác đang kết nối bằng cùng danh tính runner.

Danh sách kiểm kê nên gồm:

| Hạng mục | Cần xác định |
| --- | --- |
| Runner record | ID, tên, phạm vi project/group/instance, tags, trạng thái và protected setting. |
| Runner manager | Tất cả host, VM, container hoặc pod đang chạy GitLab Runner với cấu hình tương ứng. |
| Job và project | Project nào sử dụng runner, loại job, lịch chạy và các pipeline phụ thuộc vào tags đó. |
| Executor | Shell, Docker, Kubernetes hoặc executor khác; các volume, socket, workspace và tài nguyên được gắn. |
| Credentials của runner | Runner authentication token, vị trí `config.toml`, quyền của tài khoản dịch vụ và thông tin truy cập hạ tầng. |
| Secrets của job | CI/CD variables ở project/group/instance, deploy keys, deploy tokens, cloud credentials, SSH keys, registry credentials và service accounts. |
| Dữ liệu lưu cục bộ | Cache, workspace, file tạm, image/container, volume và log có thể chứa dữ liệu nhạy cảm. |

Kiểm tra cả runner được gán trực tiếp cho project lẫn runner dùng chung từ group hoặc instance. Nếu runner có tags như `deploy-staging` hoặc `production`, cần xác định job nào sẽ được chuyển sang runner khác và bảo đảm runner thay thế có quyền phù hợp.

## 4. Quy trình ngừng runner có kế hoạch

Với một runner vẫn đáng tin cậy và không có dấu hiệu bị xâm nhập, có thể ngừng theo trình tự sau:

1. **Lập kế hoạch chuyển job.** Chọn runner thay thế, kiểm tra phạm vi, tags, executor, image, network access và quyền triển khai.
2. **Chuyển cấu hình job.** Cập nhật tags hoặc cấu hình liên quan trong `.gitlab-ci.yml` nếu cần. Chạy thử các job đại diện trên runner mới.
3. **Pause runner cũ.** Ngăn nó nhận thêm job mới trong thời gian drain.
4. **Xử lý job đang chạy.** Chờ job hoàn tất nếu an toàn và phù hợp; nếu cần hủy, đánh giá tác động tới deployment, release hoặc dữ liệu đang ghi.
5. **Thu hồi danh tính runner.** Nếu ngừng vĩnh viễn, xóa runner record hoặc revoke token theo quy trình GitLab. Nếu giữ record để chuyển host, reset token và cấp thông tin xác thực mới cho đúng manager được phép tiếp tục hoạt động.
6. **Dừng mọi runner manager.** Dừng dịch vụ hoặc tiến trình trên tất cả host, container và pod đã kiểm kê.
7. **Thu hồi credentials của job.** Xoay vòng hoặc xóa các secrets mà job có thể truy cập, theo phạm vi thực tế.
8. **Dọn tài nguyên cục bộ.** Xóa cấu hình chứa token, workspace, cache, file tạm và tài nguyên container/VM không còn cần thiết.
9. **Xác minh và ghi nhận.** Kiểm tra trạng thái runner, manager, token, secrets và tài nguyên sau khi ngừng.

Không nên xóa máy trước khi kiểm kê và xác định credentials cần thu hồi. Khi máy đã bị xóa, log, cấu hình và thông tin điều tra có thể không còn sẵn để xác định runner đã từng truy cập hệ thống nào.

## 5. Thu hồi runner authentication token

Runner authentication token xác thực runner manager với GitLab. Token thường được lưu trong `config.toml` của GitLab Runner và cho phép manager liên kết với runner record để hỏi và nhận job. Nếu token bị lộ, người khác có thể tìm cách kết nối một manager không được phép dưới danh tính runner đó.

Khi ngừng runner vĩnh viễn:

- Dùng giao diện quản lý runner hoặc API được hỗ trợ để xóa runner record hoặc thu hồi/reset token.
- Xác minh token cũ không còn được chấp nhận và runner không còn nhận job.
- Dừng tất cả manager đang sử dụng token cũ.
- Xóa bản token trong `config.toml`, secret store, file backup và hệ thống quản lý cấu hình theo chính sách lưu giữ.

Khi thay host nhưng vẫn giữ runner record, hãy reset token và cập nhật token mới vào các manager được phép tiếp tục. Không để manager cũ và manager mới cùng sử dụng một cấu hình đã bị thu hồi. Nếu runner record được nhiều manager sử dụng, cần kiểm kê toàn bộ manager trước khi thay token để tránh làm gián đoạn những host vẫn được phép hoạt động.

Token minh họa trong cấu hình chỉ nên được che:

```toml
[[runners]]
  name = "linux-docker-runner"
  url = "https://gitlab.example.com"
  token = "glrt-REDACTED"
  executor = "docker"
```

`glrt-REDACTED` chỉ là chuỗi minh họa, không phải token hợp lệ. Không sao chép token thật vào ticket, chat, tài liệu hoặc log. Nếu nghi ngờ token đã xuất hiện ở nơi không an toàn, coi token đó là bị lộ và thực hiện thu hồi/đổi token ngay.

Runner authentication token khác với registration token kiểu cũ. Nếu GitLab instance vẫn bật cơ chế registration token cũ, quản trị viên cần xem xét tắt hoặc xoay vòng cơ chế đó theo chính sách instance để ngăn người không được phép đăng ký runner mới. Thu hồi một runner authentication token không đồng nghĩa đã vô hiệu hóa mọi cơ chế có thể tạo runner khác.

## 6. Thu hồi secrets mà job từng sử dụng

Runner authentication token chỉ xác thực runner manager. Trong khi đó, script của job có thể nhận nhiều loại credentials khác nhau. Xóa runner record không tự động thu hồi các credentials này.

Ví dụ về secrets cần kiểm tra:

| Loại credentials | Nguồn thường gặp | Hành động khi ngừng runner |
| --- | --- | --- |
| CI/CD variables | Project, group hoặc instance settings | Xóa, thay thế hoặc giới hạn scope nếu chỉ runner/job cũ được dùng. |
| Deploy token | Project hoặc group | Revoke token cũ, tạo token mới với quyền tối thiểu nếu cần. |
| Deploy key/SSH key | Repository hoặc hệ thống đích | Xóa public key khỏi máy đích và thu hồi private key đã lưu trên runner. |
| Cloud access key | IAM user, service principal hoặc secret manager | Disable key, xoay vòng credential và rà soát quyền IAM. |
| Kubernetes credentials | Kubeconfig, service account hoặc token | Thu hồi token, xóa role binding và cập nhật secret ở pipeline thay thế. |
| Registry credentials | Container/package registry | Revoke credential cũ hoặc tạo credential mới giới hạn quyền và thời hạn. |
| Certificate/private key | File trên host, secret store hoặc CI variable | Thu hồi chứng thư nếu cần và thay private key. |

Trước khi xóa biến, xác định biến có được project khác hoặc runner khác dùng chung hay không. Với credentials dùng chung, hãy phối hợp chuyển consumer sang giá trị mới rồi mới thu hồi giá trị cũ. Nếu có nguy cơ lộ secret, ưu tiên vô hiệu hóa hoặc xoay vòng ngay theo quy trình ứng phó sự cố.

Các biện pháp giảm rủi ro lâu dài gồm:

- Chỉ cấp secrets cho job và environment cần chúng.
- Dùng protected variables và protected environments khi phù hợp.
- Ưu tiên credentials ngắn hạn hoặc workload identity thay cho access key dài hạn.
- Giới hạn quyền service account theo nguyên tắc least privilege.
- Tránh lưu secret lâu dài trên host runner hoặc ghi secret vào artifact và log.
- Rà soát lịch sử sử dụng và quyền truy cập của credentials trước khi kết thúc thay đổi.

## 7. Dừng dịch vụ và dọn dữ liệu trên máy runner

Sau khi đã pause/drain job và xử lý danh tính runner, dừng các tiến trình GitLab Runner trên mọi host liên quan. Cách dừng phụ thuộc cách cài đặt: dịch vụ hệ điều hành, container, pod Kubernetes, service manager hoặc tiến trình được quản lý bởi nền tảng khác.

Ví dụ trên Linux cài runner dưới dạng system service:

```bash
sudo systemctl stop gitlab-runner
sudo systemctl status gitlab-runner
```

Ví dụ trên Windows khi runner được cài thành service:

```powershell
Stop-Service -Name gitlab-runner
Get-Service -Name gitlab-runner
```

Đây là ví dụ cho hai cách cài phổ biến. Nếu runner chạy trong container hoặc Kubernetes, hãy dừng workload và kiểm tra controller không tự tạo lại pod. Nếu dịch vụ được quản lý bằng công cụ cấu hình hoặc hệ thống autoscaling, cần cập nhật cấu hình nguồn để runner không tự được triển khai lại.

Sau khi dừng, xử lý dữ liệu cục bộ theo chính sách tổ chức:

- Xóa token và thông tin kết nối khỏi `config.toml` cùng các bản sao được quản lý.
- Xóa workspace và thư mục build có thể chứa source code, artifact hoặc file tạm.
- Dọn cache cục bộ nếu cache có thể chứa package riêng tư hoặc dữ liệu nhạy cảm.
- Xóa container, image và volume không còn được workload khác sử dụng.
- Gỡ service, package GitLab Runner và tài khoản dịch vụ nếu máy không còn chạy runner.
- Thu hồi quyền SSH, quyền truy cập mạng, cloud role và quyền quản trị được cấp riêng cho host.
- Xóa hoặc lưu giữ log theo chính sách audit, bảo mật và thời hạn lưu trữ của tổ chức.

Không xóa cache hoặc volume dùng chung khi chưa xác định owner và consumer khác. Việc dọn dữ liệu phải tránh làm mất artifact hoặc log cần thiết cho điều tra và yêu cầu lưu trữ.

## 8. Xử lý khi runner hoặc token bị xâm phạm

Nếu runner manager bị xâm nhập, token bị lộ hoặc phát hiện job không được phép chạy trên runner, cần xử lý như sự cố bảo mật. Mục tiêu đầu tiên là ngăn thực thi trái phép và thu hồi những quyền mà kẻ tấn công có thể đã tiếp cận.

Quy trình phản ứng khẩn cấp:

1. **Cô lập runner.** Pause runner để ngăn job mới; chặn kết nối hoặc dừng các manager bị nghi ngờ nếu cần ngăn thực thi tiếp.
2. **Thu hồi token.** Reset/revoke runner authentication token hoặc xóa runner record theo mức độ sự cố. Kiểm tra các manager khác có dùng cùng danh tính.
3. **Thu hồi secrets có nguy cơ.** Vô hiệu hóa hoặc xoay vòng CI/CD variables, deploy keys, cloud credentials, registry tokens và service account có thể đã xuất hiện trong job.
4. **Bảo toàn bằng chứng.** Lưu log runner, job trace, audit events, thông tin host và thời điểm liên quan theo quy trình ứng phó sự cố.
5. **Điều tra phạm vi ảnh hưởng.** Xác định job đã chạy, project được phục vụ, mạng nội bộ có thể truy cập, artifact/log bị lộ và credentials có thể bị đọc.
6. **Làm sạch hoặc thay host.** Cài lại từ image đáng tin cậy nếu cần; không đưa máy nghi ngờ bị xâm nhập trở lại pool runner khi chưa được xác minh.
7. **Khôi phục có kiểm soát.** Tạo runner record/token mới nếu cần, cấp lại quyền tối thiểu và kiểm tra pipeline trước khi mở nhận job.

Pause không bảo đảm chấm dứt job đang chạy. Nếu job đang thực thi có nguy cơ tiếp tục truy cập tài nguyên, cần dừng tiến trình hoặc cô lập host đồng thời thu hồi credentials có liên quan. Không chờ hoàn tất điều tra mới thu hồi token hoặc secret đã xác định là bị lộ.

## 9. Xác minh việc thu hồi đã hoàn tất

Sau khi ngừng runner, kiểm tra từng lớp thay vì chỉ xác nhận máy đã tắt:

| Lớp | Dấu hiệu xác minh |
| --- | --- |
| GitLab runner record | Runner đã bị xóa hoặc ở trạng thái không nhận job theo kế hoạch. |
| Authentication token | Token cũ đã bị reset/revoke hoặc runner record đã bị xóa; token cũ không thể xác thực manager mới. |
| Runner managers | Không còn manager cũ kết nối hoặc tiến trình tự khởi động lại. |
| Pipeline | Job được chuyển sang runner thay thế; không còn job mới được thực thi trên runner đã ngừng. |
| Job credentials | Secrets cần thu hồi đã được xóa, disable hoặc rotate; consumer hợp lệ đã được chuyển sang credential mới. |
| Host và tài nguyên | Service, container, pod, VM, cache và volume đã được dọn hoặc bàn giao theo kế hoạch. |
| Audit | Có ghi nhận thời điểm, người thực hiện, runner ID, token/credential đã xử lý và kết quả xác minh. |

Có thể tạo một job thử sau khi runner cũ đã bị thu hồi để xác nhận pipeline được runner thay thế nhận. Không nên cố tình gửi token cũ trong script hoặc log để thử xác thực. Hãy dùng trang quản lý runner, trạng thái manager và quy trình xác minh token được hỗ trợ bởi GitLab.

## 10. Ví dụ kế hoạch ngừng một runner dùng cho staging

Giả sử project có runner `staging-linux` với tag `deploy-staging`. Runner chạy trên một máy Linux dùng Docker executor và có quyền truy cập môi trường staging. Nhóm chuẩn bị chuyển sang runner mới.

| Giai đoạn | Hành động | Kết quả cần đạt |
| --- | --- | --- |
| Chuẩn bị | Tạo runner mới, cấu hình tag và quyền staging; chạy thử job deploy trên môi trường kiểm thử. | Runner mới nhận đúng job và triển khai thành công. |
| Chuyển đổi | Cập nhật job deploy để dùng runner mới; xác minh pipeline nhánh mặc định và quy trình phát hành. | Job không còn phụ thuộc runner cũ. |
| Drain | Pause runner cũ và chờ các job đang chạy kết thúc. | Runner cũ không nhận thêm job. |
| Thu hồi | Xóa runner record hoặc reset token theo quyết định ngừng vĩnh viễn; dừng mọi manager. | Danh tính cũ không còn được sử dụng. |
| Secrets | Xoay vòng deploy token, SSH key hoặc cloud credentials từng có trên runner cũ. | Credentials cũ không còn quyền truy cập. |
| Dọn dẹp | Xóa `config.toml`, workspace, cache và tài nguyên Docker/VM theo chính sách. | Host không còn dữ liệu hoặc cấu hình runner cũ. |
| Xác minh | Kiểm tra runner record, manager, token, secrets và pipeline mới. | Có bằng chứng runner cũ đã ngừng và runner mới vận hành. |

Nếu runner cũ có nhiều project sử dụng, cần chuyển tất cả job phụ thuộc trước khi xóa. Nếu có dấu hiệu token bị lộ, bỏ qua việc drain kéo dài và ưu tiên cô lập, thu hồi token cùng credentials có nguy cơ.

## 11. Những lỗi thường gặp khi thu hồi runner

| Sai sót | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chỉ dừng service trên một host | Manager khác vẫn có thể nhận job bằng cùng runner record. | Kiểm kê và dừng mọi runner manager. |
| Chỉ pause runner | Token và runner record vẫn tồn tại; job đang chạy có thể tiếp tục. | Xóa/revoke khi ngừng vĩnh viễn và xử lý job đang chạy. |
| Chỉ xóa runner record | Secrets mà job từng sử dụng vẫn có thể còn hiệu lực. | Thu hồi credentials của job riêng biệt. |
| Chỉ xóa `config.toml` | Token bị sao chép sang nơi khác vẫn có thể được dùng. | Thu hồi token ở phía GitLab trước hoặc cùng lúc với dọn máy. |
| Xóa host trước khi kiểm kê | Mất thông tin về manager, job, token và bằng chứng sự cố. | Lập inventory và lưu log cần thiết trước khi xóa. |
| Xóa biến dùng chung mà không kiểm tra consumer | Project hoặc runner khác bị gián đoạn. | Xác định phạm vi sử dụng và phối hợp xoay vòng. |
| Không dọn cache và volume | Dữ liệu riêng tư hoặc credentials còn trên máy cũ. | Dọn theo inventory, giữ lại dữ liệu cần audit. |
| Bỏ quên registration token cũ | Người không được phép vẫn có thể đăng ký runner mới nếu cơ chế cũ còn bật. | Kiểm tra và tắt/rotate registration token theo chính sách instance. |

## 12. Nguyên tắc quản lý vòng đời runner

- Theo dõi owner, phạm vi, manager, tags và mục đích của từng runner.
- Dùng runner riêng cho công việc nhạy cảm và giới hạn project được phép sử dụng.
- Lưu runner authentication token trong cấu hình được bảo vệ, không đưa vào repository hoặc log.
- Có quy trình pause, drain, revoke và cleanup cho việc ngừng runner có kế hoạch.
- Có quy trình ứng phó nhanh cho token bị lộ hoặc host bị xâm nhập.
- Thu hồi secrets của job độc lập với việc xóa runner record.
- Dọn workspace, cache, volume và tài nguyên hạ tầng sau khi xác minh owner.
- Ghi nhận runner ID, credentials đã xoay vòng, người thực hiện và kết quả kiểm tra.

Ngừng runner là một quy trình thu hồi quyền truy cập ở cả phía GitLab lẫn hạ tầng thực thi. Khi runner record, token, runner manager, credentials của job và dữ liệu cục bộ đều được xử lý, tổ chức có thể loại bỏ runner cũ mà vẫn duy trì pipeline trên hạ tầng thay thế và giảm nguy cơ thông tin xác thực còn hiệu lực ngoài dự kiến.
