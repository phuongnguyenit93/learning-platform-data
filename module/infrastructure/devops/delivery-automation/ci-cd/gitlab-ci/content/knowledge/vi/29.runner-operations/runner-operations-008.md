# Bảo trì runner mà không làm gián đoạn công việc ngoài dự kiến

Bài học thuộc chương **Vận hành runner** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

GitLab Runner là năng lực thực thi của pipeline. Khi Runner cần nâng cấp, vá hệ điều hành, thay chứng chỉ, chỉnh cấu hình executor hoặc bảo trì máy chủ, việc dừng dịch vụ ngay có thể làm job đang chạy thất bại, mất thời gian build và tạo hàng đợi mới. Bảo trì an toàn cần biết Runner đang phục vụ project nào, có job nào đang chạy, năng lực thay thế có đủ hay không và cách cho Runner ngừng nhận job mới trước khi xử lý máy.

Quy trình cốt lõi là **lập kế hoạch → kiểm tra năng lực thay thế → pause nhận job mới → drain job đang chạy → bảo trì → xác minh → resume → theo dõi**. Mục tiêu là kiểm soát thời điểm ngừng nhận job và giới hạn tác động tới pipeline.

Sau bài học, bạn có thể:

- Lập danh sách Runner, project sử dụng và các job phụ thuộc trước khi bảo trì.
- Phân biệt pause Runner, drain job và dừng tiến trình Runner.
- Kiểm tra hàng đợi, job đang chạy và năng lực Runner thay thế.
- Dừng GitLab Runner một cách graceful để job hiện tại hoàn tất.
- Bảo trì Runner theo Docker, Kubernetes hoặc Shell executor.
- Nâng cấp phiên bản, thay đổi config, chứng chỉ và dung lượng lưu trữ có kiểm soát.
- Xác minh Runner sau bảo trì và khôi phục nhận job theo từng bước.
- Chuẩn bị rollback và thông báo bảo trì để giảm gián đoạn ngoài dự kiến.

## 1. Những việc có thể làm gián đoạn pipeline

Runner có thể cần bảo trì vì nhiều lý do:

| Công việc | Rủi ro nếu làm ngay khi Runner đang nhận job |
|---|---|
| Nâng cấp GitLab Runner | Tiến trình có thể bị dừng hoặc khởi động lại khi job đang chạy. |
| Vá hệ điều hành hoặc reboot host | Container, shell process và job trên máy có thể bị ngắt. |
| Nâng cấp Docker/container runtime | Executor có thể không tạo được container mới; container hiện tại có thể bị ảnh hưởng. |
| Nâng cấp Kubernetes node hoặc cluster | Pod job có thể bị eviction, reschedule hoặc gián đoạn. |
| Sửa config.toml | Cấu hình mới có thể không hợp lệ hoặc làm thay đổi executor, concurrency và đường dẫn. |
| Xoay chứng chỉ CA/TLS | Runner có thể mất kết nối tới GitLab, registry hoặc dịch vụ nội bộ. |
| Dọn disk/cache/container images | Có thể xóa workspace, layer hoặc dữ liệu mà job đang dùng. |
| Thay Runner token hoặc đăng ký lại | Runner có thể mất khả năng xác thực hoặc bị nhân đôi trong thời gian chuyển đổi. |

Một lần bảo trì có thể tác động tới nhiều project nếu Runner được chia sẻ ở cấp group hoặc instance. Vì vậy, trước khi thay đổi máy, phải xác định phạm vi sử dụng và người chịu trách nhiệm cho các pipeline phụ thuộc.

### Ba trạng thái cần phân biệt

- **Paused:** GitLab không phân phối job mới cho Runner đó. Runner vẫn tồn tại và có thể được resume sau bảo trì.
- **Draining:** Runner không nhận thêm job và đang chờ các job đã nhận hoàn tất.
- **Stopped:** tiến trình hoặc service GitLab Runner đã dừng; máy không thực thi job mới.

Pause là trạng thái điều phối ở GitLab. Drain là quy trình vận hành để chờ job kết thúc. Stop là thao tác ở máy chạy Runner. Chỉ pause chưa có nghĩa tiến trình Runner đã dừng, và stop đột ngột không thay thế cho drain.

## 2. Kiểm kê trước khi lên lịch bảo trì

Trước khi tác động tới Runner, thu thập thông tin về Runner và các phụ thuộc:

- Runner ID, description, scope (project, group hoặc instance) và trạng thái.
- Các project/group đang dùng Runner.
- Tags, protected status, khả năng nhận untagged jobs và executor.
- Số job đồng thời, concurrency và giới hạn tài nguyên.
- Host, VM, Kubernetes namespace/cluster hoặc autoscaling group liên quan.
- Phiên bản GitLab Runner, hệ điều hành, Docker/container runtime và cấu hình.
- Đường dẫn config.toml, chứng chỉ, cache, build directory và dữ liệu cần backup.
- Các job dài như integration test, deploy, release hoặc job cần thao tác thủ công.
- Runner thay thế có cùng tags, kiến trúc CPU, network, quyền và năng lực hay không.

Runner scope ảnh hưởng phạm vi bảo trì. Nếu pause một group Runner đang được nhiều project dùng, các project đó đều không nhận job mới từ Runner này. Instance Runner có thể phục vụ nhiều group và project hơn nữa. Hãy kiểm tra phạm vi trước khi chọn pause.

### Lập baseline trước bảo trì

Ghi nhận các chỉ số để so sánh sau khi hoàn tất:

| Chỉ số | Mục đích |
|---|---|
| Số job đang chạy | Biết số công việc cần drain. |
| Số job pending theo tag | Xác định hàng đợi có thể tăng khi pause. |
| Thời gian pending trung vị/p95 | Phát hiện Runner thay thế bị quá tải. |
| Job failure/cancel gần đây | Có baseline để phân biệt lỗi có trước và lỗi sau bảo trì. |
| CPU, RAM, disk và network | Kiểm tra sức khỏe máy trước/sau. |
| Runner contact/online status | Xác nhận kết nối GitLab. |
| Artifact/cache upload/download | Phát hiện lỗi helper hoặc storage sau bảo trì. |

Không chỉ kiểm tra số job tổng. Một Runner có thể chỉ chạy một loại job đặc biệt với tag riêng; nếu không có Runner khác đáp ứng tag đó, các job tương ứng sẽ pending ngay khi Runner bị pause.

## 3. Kiểm tra năng lực thay thế

Nếu có Runner dự phòng, hãy xác nhận nó thực sự có thể nhận các job của Runner sắp bảo trì.

Kiểm tra:

1. Runner thay thế online và không bị pause.
2. Tags đáp ứng yêu cầu của job.
3. Runner có được gán cho đúng project/group không.
4. Protected status phù hợp với protected branch/tag của pipeline.
5. Kiến trúc CPU, hệ điều hành và executor tương thích.
6. Có quyền truy cập registry, package repository, network và dịch vụ cần thiết.
7. Có đủ CPU, RAM, disk, concurrency và quota để nhận thêm job.
8. Có quyền truy cập secrets theo chính sách và không dùng chung credential vượt phạm vi.

Ví dụ job có tag riêng:

~~~yaml
build_release:
  stage: build
  tags:
    - linux-amd64
    - release-builder
  script:
    - ./ci/build-release.sh
~~~

Runner thay thế phải thỏa mãn các tag cần thiết của job. Một Runner chỉ có tag linux-amd64 sẽ không nhận job yêu cầu cả linux-amd64 và release-builder.

### Tính tải bổ sung

Giả sử Runner A thường chạy 4 job cùng lúc và Runner B đang chạy 3 job. Nếu B có concurrency tối đa 6, B chỉ còn tối đa 3 slot trống trước khi tính CPU/RAM của từng job. Chuyển toàn bộ job của A sang B có thể làm tăng hàng đợi hoặc gây quá tải.

Không đánh giá capacity chỉ bằng số slot. Nếu các job build image đều cần 4 CPU và 6 GiB RAM, một Runner còn 3 slot nhưng chỉ còn 4 CPU allocatable không thể thay thế đủ cho ba job đó.

Nếu không có Runner thay thế, thông báo trước thời gian dự kiến job sẽ pending. Với job có deadline hoặc release quan trọng, hãy lên lịch ngoài giờ cao điểm hoặc chuẩn bị Runner dự phòng trước khi bắt đầu.

## 4. Pause Runner để ngừng nhận job mới

GitLab có thao tác pause/resume Runner. Khi paused, Runner không nhận job mới từ các project được gán; có thể resume sau khi bảo trì hoàn tất. Pause không xóa Runner và không thay đổi cấu hình đăng ký trên máy.

Đối với project Runner, người có quyền Maintainer của project hoặc administrator có thể quản lý Runner tại:

1. Mở project.
2. Vào **Settings → CI/CD**.
3. Mở phần **Runners**.
4. Tìm Runner trong danh sách Assigned project runners.
5. Chọn **Pause from accepting jobs**.

Đối với group Runner, mở group và vào **Build → Runners**. Việc pause group Runner ảnh hưởng tất cả project và subgroup sử dụng Runner đó. Với instance Runner, thao tác nằm trong **Admin → CI/CD → Runners** và cần quyền administrator.

Sau khi pause:

- Kiểm tra trạng thái Runner trong GitLab.
- Theo dõi job pending và xác nhận Runner thay thế nhận job nếu có.
- Ghi lại số job còn đang chạy trên máy cần bảo trì.
- Không bắt đầu nâng cấp hoặc reboot chỉ vì trạng thái GitLab đã hiển thị Paused.

Pause ngăn GitLab phân phối job mới, nhưng các job đã được nhận cần được theo dõi riêng. Hãy đợi chúng hoàn tất hoặc xử lý theo kế hoạch đã thông báo.

## 5. Drain các job đang chạy

Drain là giai đoạn chờ Runner hoàn thành những job đã nhận trước khi dừng service hoặc thay đổi host.

### Quy trình drain

1. Pause Runner trong GitLab.
2. Mở danh sách job đang chạy và xác định job thuộc Runner đó.
3. Ghi lại job dài, job deploy, job cần service hoặc job đang chờ thao tác thủ công.
4. Theo dõi log và trạng thái cho đến khi job hoàn tất.
5. Xác nhận không còn job active trên Runner.
6. Kiểm tra không có tiến trình con hoặc thao tác upload/download artifact còn dang dở.
7. Chỉ chuyển sang bước stop service khi đã đạt điều kiện drain.

Job pending không phải job đang chạy. Khi Runner bị pause, job mới có thể ở trạng thái pending để chờ Runner khác. Hãy theo dõi riêng hàng đợi để biết mức ảnh hưởng tới người dùng.

### Đặt thời hạn drain

Một số job có thể chạy hàng giờ hoặc bị giữ ở manual action. Trước maintenance window, đặt thời hạn drain và quy tắc xử lý:

- Job hoàn tất trước thời hạn: tiếp tục bảo trì.
- Job dự kiến không hoàn tất: trao đổi với owner để chuyển hoặc chạy lại trên Runner khác.
- Job bị treo: xác minh có thể cancel an toàn hay không; không tự ý kill tiến trình.
- Job deploy/release đang thực hiện: phối hợp với người phụ trách ứng dụng trước khi hủy.

Nếu phải hủy job, lưu lại pipeline/job ID và lý do. Người dùng cần biết job nào phải chạy lại sau bảo trì.

## 6. Dừng GitLab Runner theo cách graceful

Với GitLab Runner chạy bằng lệnh run trên Linux, tín hiệu SIGQUIT yêu cầu Runner ngừng nhận build mới và thoát sau khi các build đang chạy hoàn tất. SIGTERM hoặc SIGINT yêu cầu abort các build đang chạy và thoát sớm; không dùng chúng thay cho graceful shutdown khi cần bảo toàn job.

Tài liệu GitLab Runner quy định:

| Signal | Hành vi |
|---|---|
| SIGQUIT | Ngừng nhận build mới; chờ build hiện tại hoàn tất rồi thoát. |
| SIGTERM/SIGINT | Abort các build đang chạy và thoát sớm. |
| SIGHUP | Nạp lại cấu hình Runner trong tiến trình run. |

Chỉ gửi tín hiệu tới tiến trình Runner chính. Với Shell hoặc Docker executor, không dùng pkill/killall cho graceful shutdown vì có thể gửi tín hiệu tới tiến trình con xử lý artifact/cache và làm thao tác đó thất bại.

### Dùng SIGQUIT trực tiếp

Nếu vận hành tiến trình trực tiếp, tìm PID của tiến trình Runner chính từ service status hoặc startup log, sau đó:

~~~sh
sudo kill -SIGQUIT <MAIN_RUNNER_PID>
~~~

Không thay MAIN_RUNNER_PID bằng PID của tiến trình con hoặc dùng lệnh killall trên mọi tiến trình có tên gitlab-runner. Xác nhận đúng PID trước khi gửi tín hiệu.

### Cấu hình systemd để stop graceful

Khi GitLab Runner được quản lý bởi systemd, service cần gửi SIGQUIT và chờ đủ lâu để job hoàn tất. Một drop-in minh họa:

~~~ini
[Service]
KillMode=mixed
TimeoutStopSec=7200
KillSignal=SIGQUIT
~~~

Lưu cấu hình tại:

~~~text
/etc/systemd/system/gitlab-runner.service.d/kill.conf
~~~

Sau đó nạp lại systemd:

~~~sh
sudo systemctl daemon-reload
~~~

TimeoutStopSec=7200 cho phép chờ tối đa hai giờ trong ví dụ này. Hãy chọn thời hạn phù hợp với thời gian job tối đa và chính sách vận hành. Khi timeout hết, systemd có thể kết thúc tiến trình còn lại; điều đó có thể làm job thất bại.

Sau khi Runner đã drain và service được cấu hình đúng, có thể dùng:

~~~sh
sudo systemctl stop gitlab-runner.service
sudo systemctl status gitlab-runner.service
~~~

Không giả định mọi hệ thống cài đặt GitLab Runner đều đã cấu hình SIGQUIT. Kiểm tra service unit và hành vi thực tế trước maintenance window. Nếu service manager dùng SIGTERM mặc định, lệnh stop có thể abort job đang chạy.

## 7. Bảo trì theo loại executor

Runner manager và executor có vòng đời khác nhau. Dừng service Runner có thể ảnh hưởng quá trình điều phối job; dừng Docker daemon, Kubernetes node hoặc host có thể tác động trực tiếp đến workload.

### Docker executor

Trước khi nâng cấp Docker Engine hoặc reboot host:

- Pause Runner và drain job.
- Xác nhận không còn container job đang chạy.
- Backup config.toml và các chứng chỉ/cấu hình Docker cần thiết.
- Kiểm tra disk image layers, volumes và build directories.
- Nâng cấp Docker/Runner theo thứ tự đã thử nghiệm.
- Khởi động lại service và xác nhận Runner tạo được container thử nghiệm.

Không chạy dọn dẹp toàn bộ Docker resources trong khi job còn hoạt động. Đặc biệt, không dùng docker system prune --all --volumes như lệnh dọn dẹp thường quy trên host Runner dùng chung; lệnh có thể xóa image, volume hoặc cache mà job khác cần.

### Kubernetes executor

Với Kubernetes executor, cần phân biệt Runner manager với pod job. Runner manager giao tiếp với GitLab và tạo pod; pod job thực hiện build/test.

Trước khi nâng cấp node hoặc bảo trì cluster:

1. Pause Runner để ngừng nhận job mới.
2. Drain job và kiểm tra các pod job đã kết thúc.
3. Kiểm tra namespace, quota, service account và RBAC.
4. Nếu nâng cấp Runner manager deployment, dùng rolling strategy và termination grace period đủ dài cho graceful shutdown.
5. Nếu bảo trì node, kiểm tra PodDisruptionBudget, eviction policy và job pod đang chạy.
6. Không xóa pod job đang chạy chỉ để làm node trống; phối hợp với owner hoặc chờ job kết thúc.
7. Sau bảo trì, xác nhận Runner manager tạo được pod và helper/service container hoạt động.

Nếu job pod bị eviction do node maintenance, job có thể thất bại và cần retry. Pause Runner manager không tự bảo đảm các pod job đã tạo trước đó được bảo vệ khỏi việc node bị drain.

### Shell executor

Shell executor chạy script trực tiếp trên host. Vì vậy, bảo trì OS, reboot hoặc dọn thư mục làm việc cần đặc biệt thận trọng:

- Pause và drain tất cả job trên host.
- Kiểm tra tiến trình con, service test và process còn sót.
- Không xóa build directory hoặc cache khi chưa xác nhận job đã kết thúc.
- Backup file config và các công cụ cài đặt riêng.
- Vá OS, reboot và kiểm tra quyền user chạy job.
- Xác nhận PATH, toolchain, shell, disk mount và network sau khởi động.

Shell executor chia sẻ môi trường host với job. Không dùng host này cho mã không tin cậy nếu có credential hoặc dữ liệu hệ thống mà job có thể truy cập.

## 8. Bảo trì cấu hình, chứng chỉ và thông tin xác thực

### Thay đổi config.toml

Trước khi sửa config:

1. Xác định cấu hình đang chạy và đường dẫn file thực tế.
2. Sao lưu file cùng quyền truy cập và owner.
3. Tạo diff rõ ràng cho các trường thay đổi.
4. Kiểm tra tags, executor, concurrency, timeout, resource limits, volumes và network.
5. Xác nhận giá trị phù hợp với phiên bản Runner.
6. Nạp lại cấu hình bằng SIGHUP nếu thay đổi hỗ trợ reload; nếu không, pause/drain và restart theo quy trình.
7. Đọc log sau reload/restart và xác nhận Runner vẫn online.

Ví dụ backup trước khi sửa:

~~~sh
sudo cp -p /etc/gitlab-runner/config.toml \
  /etc/gitlab-runner/config.toml.backup
~~~

Không sao chép config chứa token hoặc secret vào ticket, log hoặc repository công khai. Bản backup cần được bảo vệ như credential.

### Xoay chứng chỉ CA/TLS

Khi thay CA hoặc certificate cho GitLab, registry hay dịch vụ nội bộ:

- Xác định endpoint nào dùng certificate đó.
- Kiểm tra ngày hết hạn, issuer và chain hiện tại.
- Cài trust chain mới trước khi loại bỏ CA cũ nếu có giai đoạn chuyển tiếp.
- Kiểm tra kết nối từ đúng host/Runner manager.
- Thử clone source, pull image và upload artifact sau thay đổi.
- Chỉ restart nếu cấu hình hoặc thư viện TLS yêu cầu.
- Giữ phương án rollback certificate còn hiệu lực trong thời gian chuyển tiếp.

Một Runner có thể online với GitLab nhưng vẫn thất bại khi pull image hoặc upload artifact do CA khác nhau giữa các endpoint.

### Xoay Runner authentication token

Không cần thay token chỉ vì đang bảo trì định kỳ. Chỉ xoay khi có kế hoạch bảo mật, token bị lộ hoặc quy trình đăng ký cần thay đổi. Nếu phải chuyển sang Runner mới:

1. Tạo Runner mới với scope và tags tương đương theo quy trình quản trị.
2. Cài đặt và xác minh Runner mới trước khi chuyển workload.
3. Chuyển job thử nghiệm sang Runner mới và kiểm tra quyền.
4. Pause Runner cũ và drain các job còn lại.
5. Sau khi xác nhận không còn project/job phụ thuộc, xóa hoặc unregister Runner cũ theo quy trình.
6. Thu hồi token cũ nếu không còn sử dụng và lưu hồ sơ thay đổi.

Không gửi token qua chat, commit vào file hoặc ghi ra terminal log. Token có thể cấp quyền kết nối Runner với GitLab và cần được bảo vệ như secret.

## 9. Dọn dung lượng mà không làm hỏng job

Runner có thể tích lũy build directory, cache, container images, volumes, logs và temporary files. Dọn dung lượng là việc bảo trì thường gặp nhưng cũng dễ làm hỏng job nếu thực hiện khi có workload đang chạy.

### Trước khi dọn

- Pause Runner và drain job.
- Xác định filesystem đang đầy bằng df -h và thư mục chiếm dung lượng bằng công cụ phù hợp.
- Phân biệt build workspace, cache, artifact local, Docker layer và log.
- Xác định retention hoặc cleanup policy đang áp dụng.
- Backup dữ liệu cần giữ cho điều tra hoặc audit.

Ví dụ kiểm tra disk trên Linux:

~~~sh
df -h
sudo du -xhd1 /var/lib/gitlab-runner 2>/dev/null
sudo du -xhd1 /var/lib/docker 2>/dev/null
~~~

Đường dẫn thực tế phụ thuộc config.toml, user chạy Runner và executor. Không xóa theo ví dụ nếu chưa xác nhận đúng thư mục trên host.

### Dọn theo chính sách

- Ưu tiên cơ chế cleanup của executor và Runner.
- Xóa workspace cũ chỉ khi đã xác nhận không thuộc job đang chạy.
- Quản lý Docker images/layers theo retention, không xóa volume dùng chung một cách tùy tiện.
- Giữ cache cần thiết hoặc chấp nhận cache miss có kiểm soát sau khi dọn.
- Thiết lập log rotation và giới hạn thời gian lưu log.
- Theo dõi dung lượng sau khi Runner nhận job trở lại.

Cache miss thường làm job chậm hơn nhưng không nên làm thay đổi tính đúng đắn của build. Nếu job chỉ thành công khi cache tồn tại, cần xem lại quy trình build và dependency.

## 10. Nâng cấp GitLab Runner có kiểm soát

Nâng cấp Runner cần tương thích với phiên bản GitLab, executor, OS và các tính năng pipeline đang sử dụng.

### Trước khi nâng cấp

1. Đọc release notes của phiên bản đích và phiên bản hiện tại.
2. Kiểm tra compatibility và thay đổi cấu hình đã bị loại bỏ hoặc đổi tên.
3. Kiểm tra Runner đang dùng package, binary, container image hay Helm chart.
4. Xác định cách rollback về phiên bản trước.
5. Sao lưu config.toml, chứng chỉ, systemd drop-in và thông tin triển khai.
6. Kiểm tra Runner thay thế hoặc lên lịch maintenance window.
7. Pause và drain Runner.

### Thực hiện nâng cấp

- Dừng tiến trình theo graceful shutdown.
- Cài phiên bản mới hoặc thay image/container theo cách triển khai của tổ chức.
- Giữ nguyên config, system ID state và quyền file cần thiết.
- Khởi động Runner.
- Kiểm tra version và service status.
- Kiểm tra log khởi động, kết nối GitLab và trạng thái Runner.
- Chạy job smoke test không có quyền production.

Ví dụ kiểm tra sau khi khởi động:

~~~sh
gitlab-runner --version
gitlab-runner status
gitlab-runner verify
~~~

gitlab-runner verify giúp kiểm tra Runner đã đăng ký có kết nối được GitLab hay không. Kết quả verify thành công không chứng minh executor, Docker daemon, Kubernetes RBAC, cache và artifact đều hoạt động; cần job smoke test để kiểm tra các đường đi đó.

### Smoke test tối thiểu

Một pipeline thử nghiệm có thể xác nhận:

- Runner nhận job từ đúng project/ref.
- Checkout source thành công.
- Image/service được tải hoặc khởi chạy.
- Script đơn giản thực thi.
- Artifact được upload và download.
- Cache hoạt động nếu job cần cache.
- Job có thể truy cập dependency mirror hoặc registry theo quyền được cấp.
- Runner không ghi log secret.

Chỉ dùng test job phù hợp với môi trường; không chạy smoke test có quyền deploy production nếu chưa có phê duyệt vận hành.

## 11. Resume và theo dõi sau bảo trì

Khi Runner đã hoạt động và smoke test đạt, mới resume nhận job.

1. Kiểm tra Runner online trong GitLab.
2. Xác nhận tags, protected status, scope và executor đúng như trước.
3. Xác nhận service/manager không còn restart loop hoặc lỗi xác thực.
4. Resume Runner trong GitLab.
5. Theo dõi job đầu tiên thuộc từng nhóm workload quan trọng.
6. So sánh pending time, job duration, failure rate và tài nguyên với baseline.
7. Kiểm tra artifact/cache, registry, service containers và deploy job nếu Runner phụ trách các tác vụ đó.
8. Chỉ đóng maintenance window khi hàng đợi ổn định và không còn lỗi liên quan.

Nếu Runner được dùng chung bởi nhiều project, thông báo cho các project owner khi hoàn tất và xác nhận các tag đặc biệt đã nhận job trở lại.

## 12. Rollback khi bảo trì thất bại

Nếu Runner không online hoặc job smoke test thất bại, đừng resume toàn bộ workload ngay. Giữ Runner paused trong lúc xác định nguyên nhân.

| Sự cố | Hành động khôi phục |
|---|---|
| Runner không khởi động | Kiểm tra service log, quyền file, config và system ID; khôi phục config backup nếu cần. |
| Runner online nhưng không verify | Kiểm tra URL GitLab, DNS, proxy, TLS chain, firewall và authentication token. |
| Job không tạo được container | Kiểm tra Docker/container runtime, executor config, image pull và quyền socket. |
| Kubernetes job pod không tạo được | Kiểm tra namespace, RBAC, quota, scheduler và service account. |
| Job bị OOM hoặc disk full | Kiểm tra resource limits, ephemeral storage, workspace và dung lượng node. |
| Artifact/cache upload thất bại | Kiểm tra helper image, object storage, certificate và network. |
| Phiên bản mới gây lỗi | Dừng Runner graceful, quay về package/image version trước và xác minh config tương thích. |
| Certificate mới không được tin cậy | Khôi phục trust chain đã biết còn hiệu lực và kiểm tra endpoint cụ thể. |

Rollback không chỉ là cài lại binary. Cần khôi phục cả cấu hình, chứng chỉ, biến môi trường của service và các dependency của executor nếu chúng đã thay đổi.

## 13. Runbook mẫu cho maintenance window

| Giai đoạn | Người thực hiện | Điều kiện hoàn tất |
|---|---|---|
| T-1 ngày | Runner owner thông báo project/tag bị ảnh hưởng, thời gian và phương án thay thế. | Các team biết job có thể pending và deadline liên quan. |
| T-30 phút | Operator kiểm tra baseline, Runner dự phòng, job active và disk. | Đủ năng lực thay thế hoặc đã thống nhất thời gian chờ. |
| Bắt đầu | Operator pause Runner trong GitLab. | Runner không nhận job mới. |
| Drain | Operator theo dõi job active và chờ hoàn tất. | Không còn job cần bảo toàn trên Runner. |
| Bảo trì | Operator backup, nâng cấp/vá/sửa config hoặc certificate. | Thay đổi hoàn tất và có rollback point. |
| Khởi động | Operator start service/manager và kiểm tra trạng thái. | Runner online và verify được. |
| Kiểm thử | Operator chạy smoke test. | Checkout, script, artifact/cache và executor hoạt động. |
| Resume | Operator resume Runner. | Job mới được phân phối trở lại. |
| Theo dõi | Runner owner kiểm tra hàng đợi và failure rate. | Metric trở về mức bình thường; đóng maintenance. |

### Checklist trước khi bấm Pause

- [ ] Đã xác định Runner scope và tất cả project phụ thuộc.
- [ ] Đã thông báo maintenance window và tác động dự kiến.
- [ ] Đã kiểm tra Runner thay thế hoặc kế hoạch xử lý job pending.
- [ ] Đã ghi nhận job đang chạy và các job có deadline.
- [ ] Đã backup config, certificate và dữ liệu cần giữ.
- [ ] Đã xác nhận cách graceful shutdown và thời gian drain.
- [ ] Đã chuẩn bị rollback và người chịu trách nhiệm.

### Checklist trước khi Resume

- [ ] Runner service/manager hoạt động ổn định.
- [ ] Runner online và verify được.
- [ ] Tags, scope, protected status và executor đúng.
- [ ] Smoke test thành công.
- [ ] Artifact/cache và network hoạt động.
- [ ] Không có lỗi lặp lại trong service log.
- [ ] Các project owner đã được thông báo khi cần.

## 14. Tự kiểm tra

**Tình huống 1:** Runner đã được pause trong GitLab. Có thể reboot host ngay không?

Đáp án: chưa. Pause ngăn job mới được phân phối, nhưng cần kiểm tra và drain các job đã nhận, chờ upload/download artifact hoàn tất rồi mới dừng service hoặc reboot.

**Tình huống 2:** Một Runner Linux đang chạy job bằng Docker executor. Operator gửi SIGTERM để dừng service. Điều gì có thể xảy ra?

Đáp án: SIGTERM/SIGINT yêu cầu abort các build đang chạy. Với graceful shutdown, cần dùng SIGQUIT cho tiến trình Runner chính và cấu hình service manager để gửi đúng tín hiệu, chờ đủ lâu.

**Tình huống 3:** Group Runner được dùng bởi 12 project. Điều gì xảy ra khi pause Runner?

Đáp án: Runner ngừng nhận job mới từ tất cả project/subgroup đang sử dụng nó. Cần kiểm tra phạm vi tác động và capacity Runner thay thế trước khi pause.

**Tình huống 4:** Runner đã online sau nâng cấp nhưng job không upload được artifact. Nên kiểm tra gì?

Đáp án: kiểm tra helper container/image, network, certificate và object storage; job checkout thành công không chứng minh đường upload artifact đã hoạt động.

**Tình huống 5:** Disk Runner gần đầy. Có thể chạy docker system prune --all --volumes trong lúc job đang chạy để giải phóng dung lượng không?

Đáp án: không. Lệnh có thể xóa image, volume hoặc dữ liệu mà job đang sử dụng. Pause, drain, xác định filesystem và dọn theo chính sách sau khi xác nhận không còn workload.

**Tình huống 6:** Runner mới verify thành công nhưng job smoke test không tạo được Kubernetes pod. Có nên resume Runner không?

Đáp án: chưa. Verify chỉ kiểm tra kết nối Runner với GitLab. Cần xử lý namespace, RBAC, quota, service account hoặc scheduler và chạy lại smoke test trước khi resume.

Bảo trì Runner an toàn là kiểm soát vòng đời nhận job và thực thi job. Pause ngăn việc phân phối thêm, drain bảo vệ công việc đang chạy, graceful shutdown giúp tiến trình thoát đúng cách, còn smoke test xác nhận executor và đường đi artifact/cache hoạt động sau thay đổi. Khi có inventory, capacity dự phòng, maintenance window và rollback rõ ràng, nhóm có thể nâng cấp và sửa chữa Runner với tác động được dự đoán và kiểm soát.

## Tài liệu tham khảo

- [GitLab: Manage runners](https://docs.gitlab.com/ci/runners/runners_scope/)
- [GitLab Runner commands and signals](https://docs.gitlab.com/runner/commands/)
- [GitLab Runner system services](https://docs.gitlab.com/runner/configuration/init/)
- [GitLab Runner: Docker executor](https://docs.gitlab.com/runner/executors/docker/)
- [GitLab Runner: Kubernetes executor](https://docs.gitlab.com/runner/executors/kubernetes/)
- [GitLab Runner advanced configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
