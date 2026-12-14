# Giới hạn đường dẫn gắn ngoài và quyền truy cập hệ thống tệp

## Mục tiêu và phạm vi

Runner CI/CD thường cần truy cập workspace chứa mã nguồn, cache dependency, artifact, công cụ build và đôi khi là tài nguyên nằm trên host hoặc hệ thống lưu trữ bên ngoài. Cách gắn các đường dẫn đó vào container hoặc job quyết định dữ liệu nào có thể được đọc, sửa, xóa hay thực thi. Một mount quá rộng có thể làm lộ credential của host, cho phép job sửa cấu hình runner, đọc workspace của job khác hoặc truy cập socket điều khiển hạ tầng. Một mount có quyền ghi có thể trở thành đường đưa mã độc vào job kế tiếp hoặc làm thay đổi artifact trước khi phát hành.

Bài học này thuộc module **DEVSECOPS_PIPELINE_SECURITY**, tập trung vào **giới hạn đường dẫn gắn ngoài và quyền truy cập hệ thống tệp** trong môi trường thực thi pipeline. Nội dung bao gồm mô hình mount, allowlist đường dẫn, quyền read-only/read-write, phân quyền UID/GID và ACL, symlink và path traversal, mount propagation, socket và thiết bị đặc biệt, secret volume, cache, workspace, hostPath, cleanup và kiểm chứng cô lập.

Mục tiêu là bảo đảm mỗi job chỉ nhìn thấy đúng phần dữ liệu cần thiết, với quyền tối thiểu và trong thời gian cần thiết. Ranh giới filesystem phải được thiết kế theo trust level của workload. Một container không tự động trở thành vùng an toàn nếu nó được gắn thư mục nhạy cảm của host, chạy với quyền root, nhận Docker socket hoặc có thể truy cập volume dùng chung.

Sau khi học, người học có thể:

- Nhận diện các loại mount và tài nguyên hệ thống tệp mà runner cung cấp cho job.
- Xây dựng allowlist đường dẫn host và giới hạn mount theo từng workload.
- Phân biệt quyền đọc, ghi, thực thi và quyền quản trị filesystem.
- Thiết kế workspace, cache, artifact và secret mount có phạm vi riêng.
- Ngăn path traversal, symlink escape và truy cập ngoài thư mục gốc.
- Giảm rủi ro từ hostPath, Docker socket, thiết bị và filesystem đặc biệt.
- Cấu hình quyền sở hữu, mode, ACL và user namespace phù hợp.
- Kiểm chứng read-only mount, cleanup, isolation và khả năng chống truy cập chéo giữa job.

## 1. Hệ thống tệp là ranh giới bảo mật

### 1.1. Dữ liệu nào xuất hiện trên runner?

Trong một lần chạy pipeline, runner có thể tiếp xúc với:

- Workspace chứa mã nguồn được checkout.
- Thư mục build output và file tạm.
- Cache package manager hoặc compiler.
- Artifact tải từ job trước hoặc registry.
- Secret được mount thành file hoặc đưa qua environment.
- Cấu hình runner agent và credential đăng ký.
- Socket của container runtime hoặc dịch vụ nội bộ.
- Thư mục hệ điều hành, log và dữ liệu giám sát.
- Volume dùng chung giữa container hoặc job.
- Thư mục trên host được mount vào container.

Mỗi đường dẫn cần được xem là một quyền truy cập. Khi một thư mục được mount vào job, job có thể nhìn thấy nội dung theo quyền filesystem của process và mount. Nếu mount cho phép ghi, job có thể sửa hoặc xóa dữ liệu trong phạm vi đó. Nếu mount chứa socket, file thiết bị hoặc credential, quyền tác động có thể vượt xa thao tác đọc/ghi file thông thường.

### 1.2. Tác động của mount quá rộng

Các cấu hình nguy hiểm thường gặp:

- Mount toàn bộ thư mục home của runner vào container.
- Mount root filesystem của host.
- Mount thư mục chứa cấu hình runner, SSH key hoặc cloud credential.
- Mount Docker/container runtime socket vào job không tin cậy.
- Mount workspace dùng chung giữa các job khác trust level.
- Mount thư mục cache có thể ghi bởi pull request rồi được job phát hành sử dụng.
- Mount thư mục artifact có quyền ghi cho cả job build và job deploy.
- Mount thư mục cha thay vì một thư mục con chuyên dụng.
- Mount thiết bị hoặc pseudo-filesystem mà job không cần.

Một mount rộng có thể tạo đường đi từ container tới dữ liệu hoặc khả năng điều khiển host. Quyền root bên trong container, khi kết hợp với host mount hoặc socket đặc quyền, có thể làm suy yếu ranh giới cô lập.

### 1.3. Các thuộc tính cần đánh giá cho mỗi mount

Với từng mount, ghi lại:

| Thuộc tính | Câu hỏi |
|---|---|
| Nguồn | Đường dẫn hoặc volume nào được gắn? |
| Đích | Job nhìn thấy mount tại đường dẫn nào? |
| Loại | Bind mount, named volume, tmpfs, secret volume hay socket? |
| Access mode | Read-only hay read-write? |
| Owner | Principal hoặc nhóm nào sở hữu dữ liệu? |
| Consumer | Job, container hoặc workflow nào sử dụng? |
| Trust level | Dữ liệu đến từ nguồn nào và được tin cậy đến đâu? |
| Lifetime | Mount tồn tại trong bao lâu? |
| Propagation | Mount con có thể xuất hiện ở phía còn lại không? |
| Cleanup | Ai xóa dữ liệu và xác minh việc xóa? |
| Evidence | Log hoặc policy nào chứng minh mount đúng cấu hình? |

Không chấp nhận một mount chỉ vì job chạy thành công. Cần xác định chính xác dữ liệu nào được lộ và hành động nào được cho phép qua mount đó.

### 1.4. Quyền truy cập filesystem ảnh hưởng tới chuỗi cung ứng

Filesystem có thể tác động tới tính toàn vẹn của artifact:

1. Job build ghi binary vào workspace.
2. Job khác sử dụng cùng workspace hoặc volume.
3. Job có quyền ghi trước đó sửa file hoặc script.
4. Job phát hành đọc lại nội dung đã bị thay đổi.
5. Artifact được publish hoặc ký theo quy trình hợp lệ về mặt cú pháp nhưng chứa nội dung sai.

Do đó, ranh giới giữa workspace của build, artifact đã xác minh và môi trường ký/phát hành cần được kiểm soát bằng quyền, digest và provenance. Không dùng quyền filesystem chung để thay thế bước xác minh artifact.

## 2. Phân biệt các loại mount

### 2.1. Bind mount

Bind mount gắn một đường dẫn cụ thể trên host vào một đường dẫn trong container. Nó hữu ích khi job cần truy cập workspace, toolchain hoặc dữ liệu được chuẩn bị sẵn.

Rủi ro phụ thuộc vào:

- Đường dẫn host được chọn.
- Quyền read/write.
- Owner và mode của thư mục.
- Symlink và mount con bên trong đường dẫn.
- Việc host path có chứa credential hoặc dữ liệu khác hay không.
- Job nào có thể yêu cầu hoặc thay đổi đường dẫn nguồn.

Ưu tiên mount một thư mục con chuyên dụng đã được tạo cho job, thay vì thư mục cha rộng. Đường dẫn host nên được tạo bởi runner controller hoặc hệ thống điều phối tin cậy; không để pull request hoặc input tùy ý chọn host path.

### 2.2. Named volume hoặc managed volume

Volume do container runtime hoặc nền tảng điều phối quản lý có thể tách vòng đời dữ liệu khỏi đường dẫn host mà workflow nhìn thấy. Tuy vậy, volume vẫn cần:

- Owner và consumer rõ ràng.
- Quyền truy cập và lifecycle.
- Tách biệt theo repository/job/trust level.
- Giới hạn dung lượng.
- Chính sách cleanup hoặc retention.
- Kiểm soát snapshot/backup nếu chứa dữ liệu nhạy cảm.

Không mặc định volume được quản lý là riêng tư giữa các job. Xác minh cách runtime hoặc orchestrator xử lý quyền và việc tái sử dụng.

### 2.3. tmpfs và filesystem tạm trong bộ nhớ

tmpfs có thể phù hợp cho file tạm nhạy cảm hoặc dữ liệu cần vòng đời ngắn. Dữ liệu thường được lưu trong bộ nhớ và biến mất khi mount bị hủy, nhưng không nên coi tmpfs là bảo đảm tuyệt đối rằng dữ liệu không thể xuất hiện trên swap, dump hoặc telemetry.

Cần giới hạn:

- Kích thước tối đa.
- User/group có thể truy cập.
- Thời gian tồn tại.
- Quyền đọc/ghi.
- Khả năng ghi dữ liệu ra nơi khác.
- Cách cleanup khi job bị cancel hoặc runner crash.

Không dùng tmpfs để né yêu cầu retention hoặc audit. Nếu dữ liệu là bằng chứng phát hành, lưu bằng chứng riêng theo chính sách.

### 2.4. Secret volume

Một số nền tảng mount secret thành file trong container. Đây là cách hữu ích khi ứng dụng cần file credential, certificate hoặc cấu hình có chứa bí mật.

Kiểm soát:

- Chỉ mount vào container/job cần dùng.
- Chọn đường dẫn đích không bị upload hoặc cache.
- Dùng mode và owner hạn chế.
- Không mount secret vào workspace có thể được đóng gói thành artifact.
- Không để process không liên quan đọc file.
- Xóa hoặc hủy mount sau khi sử dụng.
- Ghi audit metadata về secret ID/version, không ghi nội dung.

Secret volume read-only vẫn có thể bị đọc bởi mọi process có quyền truy cập. Read-only chỉ ngăn sửa qua mount, không ngăn rò rỉ dữ liệu.

### 2.5. Socket mount

Socket là giao diện điều khiển dịch vụ, không phải file dữ liệu thông thường. Ví dụ Docker socket hoặc socket của agent quản lý host có thể cho phép client yêu cầu dịch vụ thực hiện hành động với quyền của daemon.

Không mount socket có quyền cao vào job không tin cậy. Nếu job cần build image, cân nhắc dịch vụ build riêng, rootless builder hoặc cơ chế build không yêu cầu quyền điều khiển daemon host. Khi bắt buộc dùng socket:

- Giới hạn job và repository được phép.
- Tách daemon/pool theo trust level.
- Không cho job pull request bên ngoài truy cập.
- Kiểm soát API và network endpoint.
- Audit yêu cầu từ client.
- Không coi socket mount read-only là đủ để ngăn lệnh điều khiển; quyền gọi API vẫn có thể thay đổi trạng thái daemon.

### 2.6. Pseudo-filesystem và thiết bị

Các đường dẫn như /proc, /sys, /dev, /run và một số thư mục runtime chứa giao diện tới kernel, process, thiết bị hoặc dịch vụ host. Việc chia sẻ chúng có thể mở rộng quyền vượt khỏi file thông thường.

Chỉ cung cấp những mount cần thiết cho workload. Tránh mount toàn bộ pseudo-filesystem của host hoặc cho phép truy cập thiết bị đặc quyền nếu không có yêu cầu đã được phê duyệt. Dùng cấu hình container runtime và security profile để giới hạn capability, device access và syscall.

## 3. Xây dựng allowlist đường dẫn host

### 3.1. Chỉ cho phép đường dẫn cần thiết

Tạo danh sách các thư mục host được phép mount theo loại job. Ví dụ:

| Loại dữ liệu | Đường dẫn/pool khái niệm | Quyền phù hợp |
|---|---|---|
| Workspace của job | Thư mục riêng theo run ID | Read-write nếu job cần tạo output |
| Dependency cache | Cache namespace theo trust level | Read-only khi restore; ghi qua bước cache riêng |
| Artifact đầu vào | Thư mục staging theo digest | Read-only |
| Toolchain chuẩn | Thư mục image/toolchain được quản lý | Read-only |
| Secret file tạm | Thư mục tạm riêng của job | Read-only cho consumer |
| Log spool | Thư mục log được quản lý | Ghi theo agent, không cho job truy cập trực tiếp nếu không cần |

Đây là ví dụ cấu trúc, không phải đường dẫn cố định cho mọi hệ thống. Chọn đường dẫn theo kiến trúc runner và xác minh quyền thực tế.

### 3.2. Từ chối mount root và thư mục nhạy cảm

Các nguồn sau thường không nên được mount vào job thông thường:

- Root filesystem như /.
- Thư mục home của tài khoản runner hoặc administrator.
- /etc, /root, /home hoặc thư mục chứa credential.
- /var/run, /run và socket quản trị.
- /var/lib/docker hoặc thư mục dữ liệu runtime.
- /proc, /sys, /dev của host ở chế độ rộng.
- Thư mục chứa private key, cloud config hoặc runner registration.
- Workspace của job khác.
- Thư mục log hoặc audit có thể bị sửa.

Có thể có ngoại lệ kỹ thuật, nhưng ngoại lệ phải gắn với owner, mục đích, phạm vi và thời hạn. Không tạo một allowlist rộng như /var/* hoặc /home/* để tiện cấu hình.

### 3.3. Kiểm tra đường dẫn theo ranh giới thư mục gốc

Khi runner controller nhận một đường dẫn, cần xác định đường dẫn thực sau khi chuẩn hóa và resolve. Một kiểm tra chuỗi đơn giản như “bắt đầu bằng /workspace” có thể sai nếu đường dẫn chứa symlink hoặc thành phần đặc biệt.

Quy trình an toàn:

1. Xác định root directory được phép do hệ thống tin cậy cấu hình.
2. Từ chối đường dẫn rỗng hoặc đường dẫn tuyệt đối do caller cung cấp nếu không cần.
3. Kết hợp đường dẫn tương đối với root.
4. Chuẩn hóa separator và các thành phần . và ..
5. Resolve symlink theo policy.
6. Xác minh đường dẫn cuối cùng vẫn nằm bên trong root.
7. Kiểm tra quyền owner/mode và loại file.
8. Mở file hoặc mount theo cách giảm race condition.
9. Ghi nhận đường dẫn logic, không ghi dữ liệu nhạy cảm trong file.

Không chỉ kiểm tra prefix dạng văn bản. Ví dụ, /workspace-evil có thể bắt đầu bằng chuỗi /workspace nhưng không nằm trong thư mục /workspace. So sánh theo component boundary hoặc API path-aware của hệ điều hành.

### 3.4. Chặn path traversal

Path traversal có thể dùng:

- Thành phần ..
- Đường dẫn tuyệt đối.
- Separator khác nhau giữa nền tảng.
- Encoding hoặc Unicode normalization.
- Tên thiết bị hoặc reserved name.
- Symlink trỏ ra ngoài thư mục gốc.
- Junction/reparse point trên Windows.

Nếu input chỉ cần chọn một workspace hoặc artifact, ưu tiên nhận ID rồi tra đường dẫn từ inventory tin cậy thay vì nhận đường dẫn tùy ý. Nếu phải nhận relative path, xác minh đường dẫn sau khi resolve và trước khi mở hoặc mount.

### 3.5. Symlink, hard link và race condition

Symlink có thể khiến một đường dẫn nằm dưới workspace trỏ tới file bên ngoài. Hard link có thể làm một tên file trong thư mục trỏ tới cùng inode với dữ liệu khác, tùy filesystem và quyền tạo link. Race condition có thể xảy ra khi attacker thay symlink giữa lúc validator kiểm tra và lúc tiến trình mở file.

Biện pháp:

- Không tin cấu trúc thư mục do job không tin cậy tạo ra.
- Dùng thư mục gốc riêng với quyền sở hữu phù hợp.
- Không theo symlink khi thao tác nhạy cảm nếu không cần.
- Kiểm tra file type và canonical path.
- Dùng API mở file an toàn theo root directory/handle nếu nền tảng hỗ trợ.
- Giảm khoảng thời gian giữa kiểm tra và sử dụng.
- Không chạy bước có quyền cao trên workspace mà job không tin cậy có thể sửa.
- Với artifact, xác minh digest và copy vào vùng staging do hệ thống tin cậy sở hữu.

### 3.6. Khác biệt đường dẫn Windows

Trên Windows, cần xem xét thêm:

- Drive letter và volume mount.
- UNC path như đường dẫn mạng.
- Junction và reparse point.
- Alternate Data Streams.
- Reserved device names.
- Phân biệt chữ hoa/chữ thường theo filesystem.
- Separator backslash và slash.
- Quyền NTFS ACL và inheritance.

Không dùng phép so sánh chuỗi đơn giản để kiểm tra path containment. Dùng API chuẩn hóa và handle-based validation, kiểm tra reparse point và quyền ACL. Từ chối UNC hoặc network path nếu job không có nhu cầu truy cập chia sẻ mạng.

## 4. Quyền read-only và read-write

### 4.1. Read-only là lựa chọn mặc định cho dữ liệu đầu vào

Nếu job chỉ cần đọc dữ liệu, mount nên là read-only. Ví dụ:

- Source snapshot được tạo trước job.
- Toolchain chuẩn.
- Artifact đã được xác minh.
- Dependency cache đã được phê duyệt.
- Certificate hoặc secret file chỉ cần đọc.

Read-only giảm khả năng job sửa nguồn dữ liệu dùng chung. Tuy nhiên, nó không ngăn job sao chép dữ liệu ra ngoài qua network hoặc log; cần kết hợp với kiểm soát dữ liệu và egress.

### 4.2. Read-write chỉ cho thư mục output riêng

Chỉ cấp quyền ghi vào thư mục được tạo riêng cho job và chỉ khi cần:

- Build output.
- Test report.
- File tạm.
- Cache staging trước khi xác minh.
- Artifact staging trước khi tính digest.

Không mount cả thư mục cha read-write nếu chỉ một thư mục con cần ghi. Không cho job build ghi trực tiếp vào thư mục artifact release hoặc thư mục mà job deploy tin cậy sẽ sử dụng mà không xác minh.

### 4.3. Read-only mount không đồng nghĩa file không thể thay đổi ở nơi khác

Một file có thể được mount read-only trong container nhưng host hoặc một mount khác vẫn có quyền ghi cùng dữ liệu. Nếu dữ liệu được chia sẻ với process khác, thay đổi từ phía host có thể xuất hiện trong container.

Do đó:

- Kiểm tra mọi mount trỏ tới cùng nguồn.
- Hạn chế writer trên host.
- Không cho job khác ghi đồng thời.
- Dùng snapshot bất biến hoặc copy đã xác minh khi cần tính nhất quán.
- Xác minh digest trước và sau khi sử dụng dữ liệu quan trọng.

Read-only là một thuộc tính của mount view, không tự biến dữ liệu nguồn thành bất biến trên toàn hệ thống.

### 4.4. Mount option phòng vệ bổ sung

Trên Linux, tùy runtime và filesystem, có thể dùng các tùy chọn như:

- ro: mount chỉ đọc.
- nosuid: không cho set-user-ID/set-group-ID có hiệu lực qua mount.
- nodev: không diễn giải device node qua mount.
- noexec: hạn chế thực thi trực tiếp file trên mount.
- private hoặc propagation phù hợp: hạn chế lan truyền mount.

Các tùy chọn này là lớp phòng vệ bổ sung. noexec không ngăn interpreter đọc và thực thi nội dung script theo cách khác; nodev không loại bỏ mọi đường truy cập thiết bị qua API khác; nosuid không thay thế việc giảm capability. Hãy đánh giá theo runtime và hệ điều hành cụ thể.

### 4.5. Ví dụ bind mount chỉ đọc

Ví dụ Docker minh họa việc gắn một thư mục đầu vào riêng vào container ở chế độ read-only và dùng filesystem root chỉ đọc:

~~~bash
docker run --rm --read-only --mount type=bind,src=/srv/ci/jobs/run-0042/input,dst=/input,readonly --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m --user 10001:10001 --cap-drop ALL --security-opt no-new-privileges registry.corp.internal/ci/build-tool@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Controller tin cậy tạo sẵn thư mục input cho run-0042 và xác nhận image digest theo manifest đã phê duyệt. Thư mục này chỉ chứa dữ liệu đầu vào của job, không chứa workspace hoặc credential của runner. Container chỉ được ghi vào vùng tạm được cấp riêng; nếu cần output bền vững, mount một thư mục output riêng với quyền ghi và owner phù hợp.

Cú pháp và khả năng của các tùy chọn phụ thuộc Docker/runtime và nền tảng. Kiểm tra phiên bản runtime, mount option thực tế và quyền của host trước khi áp dụng.

## 5. Quyền sở hữu và quyền truy cập filesystem

### 5.1. UID/GID và user namespace

Process trong container chạy với UID/GID nhất định. Nếu chạy root trong container và không có user namespace hoặc cơ chế cô lập phù hợp, process có thể có quyền rộng hơn dự kiến trên tài nguyên được mount.

Khuyến nghị:

- Chạy non-root khi ứng dụng hỗ trợ.
- Dùng UID/GID riêng cho workload.
- Tránh dùng chung UID giữa job khác trust level.
- Dùng user namespace hoặc rootless container khi phù hợp.
- Không cấp Linux capabilities không cần thiết.
- Đảm bảo file trên host có owner/mode tương ứng.
- Kiểm tra mapping UID/GID giữa host và container.

Không giả định UID 0 trong container luôn tương đương hoặc không tương đương root trên host. Hành vi phụ thuộc user namespace, runtime, capability và mount. Cần xác minh cấu hình thực tế.

### 5.2. File mode và quyền thư mục

Quyền file và thư mục cần được đặt theo nhu cầu:

- Thư mục workspace chỉ job sở hữu mới được ghi.
- Input mount chỉ đọc với user chạy job.
- Secret file có quyền đọc giới hạn.
- Thư mục output không cho job khác ghi.
- Thư mục cache có namespace và owner riêng.
- Log/audit không cho job ghi đè.

Tránh chmod 777 hoặc ACL rộng để xử lý lỗi permission. Hãy sửa owner, group, mode hoặc mapping identity theo đúng mục đích.

### 5.3. Umask và quyền file được tạo

Umask ảnh hưởng tới quyền mặc định của file và thư mục mới. Đặt umask phù hợp trong job hoặc runner để tránh file output nhạy cảm được tạo với quyền quá rộng.

Kiểm tra:

- Umask của runner agent.
- Umask trong script build.
- Quyền file được tạo bởi toolchain.
- Quyền artifact trước khi upload.
- Quyền secret file và file tạm.
- Quyền sau khi copy hoặc extract archive.

Một archive có thể mang mode hoặc symlink không mong muốn. Trước khi giải nén artifact không tin cậy, kiểm tra tên file, path, link và quyền; không giải nén trực tiếp vào thư mục có dữ liệu quan trọng.

### 5.4. ACL và quyền kế thừa

Trên Windows và một số filesystem, ACL có thể cấp quyền chi tiết hơn mode bit. Kiểm tra cả quyền kế thừa từ thư mục cha. Một thư mục con tưởng như hạn chế có thể vẫn nhận quyền rộng từ parent ACL.

Trên Windows:

- Chạy runner bằng service account chuyên dụng.
- Chỉ cấp quyền NTFS cho workspace/job cần thiết.
- Hạn chế quyền quản trị và quyền thay đổi service.
- Kiểm tra reparse point và quyền owner.
- Không dùng tài khoản tương tác của người dùng để chạy runner production nếu không cần.

Trên Linux:

- Kiểm tra owner, group, mode và ACL mở rộng.
- Dùng group riêng theo runner pool.
- Hạn chế quyền ghi thư mục cha.
- Kiểm tra sticky bit và quyền tạo/xóa file trong thư mục dùng chung.
- Dùng mount namespace và user namespace theo khả năng runtime.

### 5.5. Quyền xóa và quyền ghi cần xem xét riêng

Trong thư mục, quyền ghi và quyền execute/search quyết định khả năng tạo, đổi tên và xóa entry. Một job không cần sửa nội dung file vẫn có thể cần tạo file trong output directory; ngược lại, quyền ghi thư mục có thể cho phép thay thế file mà job khác dựa vào.

Thiết kế theo thư mục riêng cho từng job, tránh chia sẻ một thư mục có nhiều writer. Với dữ liệu cần giữ tính toàn vẹn, chỉ controller tin cậy mới được thay đổi entry hoặc publish nội dung.

## 6. Cô lập workspace, cache và artifact

### 6.1. Workspace riêng theo job

Workspace nên được tạo theo run/job ID hoặc định danh duy nhất do controller tạo. Không lấy tên thư mục trực tiếp từ input không tin cậy mà không xác minh.

Yêu cầu:

- Một job không thể đoán và đọc workspace của job khác.
- Owner và permission chỉ cho job hiện tại.
- Không mount workspace host rộng.
- Không tái sử dụng workspace giữa trust level khác nhau.
- Cleanup sau khi job kết thúc hoặc runner bị hủy.
- Không lưu secret trong workspace lâu hơn cần thiết.
- Kiểm tra symlink và file đặc biệt trước khi upload.

Nếu cần reuse workspace để tăng tốc, phải có chính sách tin cậy, reset và kiểm chứng trạng thái. Không dùng chung workspace giữa pull request không tin cậy và job phát hành.

### 6.2. Cache tách theo trust level

Cache thường được ghi bởi job build và restore bởi job sau. Nếu cache key không phân biệt nguồn, job không tin cậy có thể ghi dữ liệu mà job tin cậy sử dụng.

- Tách namespace theo repository và trust level.
- Không cho fork ghi cache dùng trong release.
- Hạn chế quyền ghi cache.
- Giới hạn dung lượng và retention.
- Xác minh checksum/digest của dependency sau restore.
- Không cache secret hoặc credential.
- Xóa cache khi nghi ngờ bị đầu độc.
- Không mount cache toàn host vào container.

Cache là tối ưu hiệu năng, không phải nguồn dữ liệu tin cậy. Với dependency quan trọng, xác minh package từ registry và lockfile thay vì chỉ dựa vào cache.

### 6.3. Artifact staging và release

Dùng vùng staging để job build ghi output. Sau đó:

1. Controller hoặc bước xác minh kiểm tra file và kích thước.
2. Tính digest và lưu metadata.
3. Chạy scan và kiểm tra provenance.
4. Đưa artifact đã xác minh vào vùng read-only hoặc registry bất biến.
5. Job publish/deploy đọc artifact theo digest.
6. Không cho job không tin cậy sửa artifact sau khi đã xác minh.

Không mount một thư mục artifact read-write đồng thời vào build, signing và deploy. Mỗi giai đoạn cần quyền và giao diện dữ liệu riêng.

### 6.4. Giải nén file không tin cậy

Artifact archive có thể chứa:

- Đường dẫn traversal.
- Symlink trỏ ra ngoài đích.
- Hard link.
- Tên file trùng lặp hoặc khác nhau theo case.
- File rất lớn hoặc số lượng file quá nhiều.
- File đặc biệt hoặc mode thực thi bất thường.

Trước khi extract:

- Giới hạn tổng kích thước và số entry.
- Kiểm tra path sau khi resolve.
- Từ chối absolute path và traversal.
- Xử lý symlink/hard link theo policy.
- Từ chối device node và file đặc biệt không cần thiết.
- Giải nén vào thư mục tạm riêng.
- Không ghi đè file hiện có ngoài phạm vi.
- Xác minh digest và nguồn artifact.
- Dọn thư mục tạm sau xử lý.

Không giải nén artifact chưa xác minh vào workspace chứa secret hoặc cấu hình runner.

## 7. Hạn chế hostPath và quyền truy cập host

### 7.1. Vì sao hostPath có rủi ro cao?

Trong Kubernetes, hostPath gắn một đường dẫn trên node vào Pod. Nó có thể cần cho một số agent hạ tầng, nhưng thường không phù hợp với workload build thông thường vì Pod có thể nhìn thấy dữ liệu hoặc giao diện của host.

Rủi ro tăng khi mount:

- / hoặc thư mục cha rộng.
- /var/run hoặc socket container runtime.
- /var/lib/kubelet hoặc dữ liệu kubelet.
- Thư mục chứa credential, log hoặc cấu hình host.
- /proc, /sys, /dev hoặc thiết bị.
- Workspace của node dùng chung giữa nhiều Pod.

Ưu tiên emptyDir, PVC, CSI volume hoặc storage service có quyền và lifecycle rõ ràng. Nếu phải dùng hostPath, chỉ cho phép đường dẫn cụ thể, loại path rõ ràng, read-only khi có thể và policy admission giới hạn workload được sử dụng.

### 7.2. Kiểm soát hostPath bằng policy

Một policy admission hoặc cấu hình cluster nên:

- Từ chối hostPath mặc định cho workload pipeline.
- Cho phép ngoại lệ theo namespace, service account và path cụ thể.
- Cấm mount root filesystem và socket quản trị.
- Cấm read-write mount vào thư mục host nhạy cảm.
- Giới hạn loại path được phép.
- Yêu cầu owner và mục đích cho ngoại lệ.
- Audit mọi thay đổi policy hoặc Pod spec.
- Kiểm tra symlink và path trên node nếu có cơ chế hỗ trợ.

Không dựa vào review YAML đơn lẻ nếu user có thể tạo Pod qua API khác. Enforcement cần nằm ở cluster admission và quyền tạo workload.

### 7.3. Ví dụ Pod với filesystem root chỉ đọc

Ví dụ sau minh họa một Pod chạy non-root, filesystem root read-only, không tự mount service account token và dùng volume tạm riêng:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: ci-build-run-0042
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: build
      image: registry.corp.internal/ci/build-tool@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: workspace
          mountPath: /workspace
        - name: input
          mountPath: /input
          readOnly: true
        - name: temp
          mountPath: /tmp
  volumes:
    - name: workspace
      emptyDir:
        sizeLimit: 4Gi
    - name: input
      persistentVolumeClaim:
        claimName: input-snapshot-run-0042
    - name: temp
      emptyDir:
        medium: Memory
        sizeLimit: 256Mi
~~~

Ví dụ sử dụng image build-tool đã pin bằng digest và PVC input-snapshot-run-0042 được provision riêng cho run-0042. PVC cần được provision và gắn quyền phù hợp; cấu hình Pod không tự bảo đảm volume chỉ thuộc một job. Trong thực tế, tạo claim hoặc volume riêng theo job, cấu hình owner/mode phù hợp, kiểm soát storage class và cleanup. Nếu build cần ghi output, chỉ cấp vùng ghi cụ thể và không mở filesystem root.

### 7.4. Không dùng privileged Pod cho build thông thường

Pod privileged hoặc container có capability rộng có thể vượt qua nhiều ranh giới filesystem và kernel. Nếu cần build container image, ưu tiên builder không đặc quyền hoặc dịch vụ build chuyên dụng. Tránh:

- privileged: true.
- Mount container runtime socket.
- Thêm SYS_ADMIN hoặc capability rộng mà không có đánh giá.
- Host PID/network namespace không cần thiết.
- Host device mount.
- HostPath read-write.
- Service account có quyền quản trị cluster.

Ngoại lệ cần được phê duyệt, cô lập trên pool riêng và có thời hạn. Không chạy pull request từ fork trên runner cần quyền privileged.

## 8. Mount propagation và mount lồng nhau

### 8.1. Mount propagation là gì?

Trên Linux, mount propagation quyết định sự kiện mount/unmount có thể được lan truyền giữa các mount namespace hay không. Các chế độ phổ biến gồm private, shared và slave (cùng các biến thể recursive). Cấu hình propagation rộng có thể khiến mount được tạo trong một namespace xuất hiện ở namespace khác hoặc ngược lại.

Job thông thường hiếm khi cần propagation. Dùng chế độ riêng tư phù hợp để hạn chế mount con lan ra host hoặc sang job khác.

### 8.2. Tránh propagation rộng cho workload không tin cậy

Rà soát:

- Có sử dụng rshared hoặc shared không?
- Mount con do container tạo có thể xuất hiện ở host không?
- Host mount mới có thể xuất hiện trong container không?
- Có mount namespace riêng không?
- Runtime có hỗ trợ propagation như cấu hình mong đợi không?
- Job có quyền tạo mount hoặc capability quản trị không?

Không cấp CAP_SYS_ADMIN chỉ để một script có thể mount filesystem. Nếu workload thực sự cần mount, tách nó vào môi trường chuyên dụng với policy, quyền và cleanup rõ ràng.

### 8.3. Kiểm tra mount lồng nhau

Một đường dẫn allowlist có thể chứa mount con được thêm sau khi policy kiểm tra. Ví dụ, workspace được phép có một volume khác được mount vào thư mục con. Nếu không kiểm tra mount table và propagation, job có thể nhìn thấy dữ liệu ngoài dự kiến.

- Kiểm tra mount tree trước khi giao runner cho job.
- Hạn chế tạo mount mới trong job.
- Dùng namespace riêng.
- Không chia sẻ parent mount rộng.
- Kiểm tra mount con khi cleanup.
- Không cho job đặc quyền sửa mount của host.

## 9. Bảo vệ socket, thiết bị và file hệ thống

### 9.1. Docker/container runtime socket

Docker socket thường cho phép client gửi lệnh tới daemon. Nếu daemon có quyền cao trên host, quyền truy cập socket có thể gần tương đương quyền điều khiển host.

Không mount socket vào job chỉ vì build cần tạo image. Cân nhắc:

- Rootless build tool.
- Build service tách biệt.
- Remote builder có authentication và authorization.
- Runner riêng không chứa secret hoặc dữ liệu khác.
- Daemon dùng một lần theo job.
- Policy giới hạn API và network.

Read-only bind mount của socket không đồng nghĩa API daemon chỉ cho đọc. Quyền thao tác phụ thuộc protocol và daemon authorization.

### 9.2. Device node và thiết bị host

Không cấp thiết bị host cho job thông thường. Nếu cần GPU hoặc thiết bị chuyên dụng, dùng device plugin hoặc cơ chế phân bổ của nền tảng để cấp đúng thiết bị, giới hạn workload và audit.

Không cho phép tạo hoặc truy cập device node tùy ý. Kết hợp nodev, device cgroup, capability và policy runtime theo hệ điều hành.

### 9.3. Procfs, sysfs và thông tin host

Một số thông tin trong /proc hoặc /sys có thể tiết lộ process, kernel, thiết bị hoặc cấu hình host. Container runtime thường cung cấp các pseudo-filesystem cần thiết trong namespace riêng; tránh bind mount trực tiếp các cây host rộng.

Kiểm tra:

- PID namespace.
- Mount namespace.
- Quyền đọc process khác.
- Thông tin kernel và device.
- Interface quản trị.
- File chứa token hoặc metadata.

Không dựa vào đường dẫn container giống nhau để kết luận dữ liệu được cô lập. Cần kiểm tra namespace và mount source thực tế.

## 10. Secret và dữ liệu nhạy cảm trên filesystem

### 10.1. Không để secret trong workspace

Secret không nên được ghi vào source tree, build output, cache hoặc artifact. Nếu công cụ cần file credential:

- Mount riêng vào đường dẫn chuyên dụng.
- Chỉ job cần mới nhận.
- Đặt quyền file và owner tối thiểu.
- Không đưa thư mục secret vào artifact upload path.
- Không cache thư mục chứa secret.
- Không copy sang workspace chung.
- Hủy mount và file tạm sau khi dùng.
- Kiểm tra process không giữ bản sao.

Masking log không ngăn process đọc file hoặc gửi nội dung qua network. Cần giảm quyền và trust level của job.

### 10.2. Tách secret mount khỏi output mount

Không đặt secret và output trong cùng một thư mục gốc có thể được upload. Ví dụ, mount secret vào /workspace/.credentials rồi upload toàn bộ workspace có thể vô tình phát hành credential.

Tách rõ:

- /input: dữ liệu đầu vào chỉ đọc.
- /workspace: source và file làm việc của job.
- /output: artifact được chọn để xuất.
- /run/secrets: secret file riêng, không được upload.
- /tmp: dữ liệu tạm có giới hạn.

Các đường dẫn chỉ là ví dụ. Policy cần xác định thư mục nào có thể đọc, ghi, upload và cleanup.

### 10.3. Ngăn rò rỉ qua cache và log

Trước khi cache hoặc upload:

- Xác định file được chọn.
- Loại trừ secret path và credential file.
- Kiểm tra symbolic link.
- Giới hạn kích thước và số lượng file.
- Quét secret theo policy.
- Tính digest.
- Ghi danh sách file hoặc manifest nếu cần kiểm toán.

Không upload toàn bộ workspace bằng wildcard rộng nếu job có thể tạo file nhạy cảm hoặc file tạm không mong muốn.

## 11. Cleanup và vòng đời mount

### 11.1. Cleanup phải chạy ở mọi đường kết thúc

Job có thể kết thúc theo nhiều cách:

- Thành công.
- Thất bại.
- Timeout.
- Người dùng hủy.
- Runner mất kết nối.
- Host reboot hoặc crash.
- Container bị kill đột ngột.

Cleanup chỉ nằm trong một bước cuối của workflow có thể không chạy khi runner bị kill. Cần kết hợp cleanup trong job, runtime lifecycle và controller/hạ tầng.

### 11.2. Quy trình cleanup

Sau job:

1. Thu hồi hoặc để hết hạn credential ngắn hạn.
2. Dừng process và container còn chạy.
3. Unmount volume theo thứ tự phụ thuộc.
4. Xóa secret file và workspace tạm.
5. Xóa hoặc đánh dấu cache theo policy.
6. Kiểm tra không còn mount con hoặc process giữ file.
7. Hủy runner nếu không thể chứng minh trạng thái sạch.
8. Ghi audit về cleanup thành công/thất bại.

Không xóa artifact cần giữ theo retention hoặc bằng chứng audit. Phân biệt dữ liệu tạm, cache, artifact phát hành và log kiểm toán.

### 11.3. Xử lý file bị giữ bởi process

Một process có thể giữ file descriptor hoặc current working directory trong mount. Xóa tên file không nhất thiết giải phóng nội dung ngay. Với runner persistent, cần kiểm tra process còn sống và mount namespace trước khi tái sử dụng.

Nếu cleanup không hoàn tất:

- Đánh dấu runner không đủ điều kiện nhận job mới.
- Cô lập runner.
- Thu thập bằng chứng cần thiết.
- Hủy hoặc tái tạo runner từ image tin cậy.
- Không chuyển workspace cũ sang job có mức tin cậy cao hơn.

## 12. Giám sát và audit filesystem

### 12.1. Metadata cần lưu

Mỗi job hoặc runner pool nên có bằng chứng về:

- Runner ID, image và job/run ID.
- Mount source và destination ở dạng metadata.
- Loại mount và access mode.
- Owner, UID/GID hoặc service identity.
- Runner/workload trust level.
- Thời điểm tạo và hủy mount.
- Volume hoặc workspace ID.
- Policy quyết định allow/deny.
- Cleanup status.
- Artifact digest và nguồn dữ liệu.

Không ghi nội dung secret hoặc danh sách file nhạy cảm vào log công khai. Với mount chứa secret, ghi secret ID/version và consumer thay vì giá trị.

### 12.2. Phát hiện bất thường

Các dấu hiệu cần điều tra:

- Job yêu cầu mount ngoài allowlist.
- Mount read-write vào thư mục host nhạy cảm.
- Container truy cập socket không được phê duyệt.
- Runner có mount propagation bất thường.
- Workspace hoặc cache được dùng chéo trust level.
- Job đọc file credential ngoài scope.
- Thư mục hoặc symlink thay đổi giữa validation và sử dụng.
- Mount còn tồn tại sau job.
- Runner persistent có file hoặc process từ job trước.
- Artifact được tạo từ workspace có writer không được kiểm soát.

Cảnh báo nên gắn với runner, workflow, repository, owner và policy đã vi phạm để đội vận hành xử lý.

### 12.3. Bằng chứng cho kiểm toán

Có thể lưu:

- Runner configuration và mount policy version.
- Admission policy cho container/Pod.
- Image digest và security context.
- Danh sách mount đã resolve.
- File permission/ACL baseline.
- Cleanup result.
- Audit event của volume/secret access.
- Test report cho isolation và path containment.
- Exception approval và expiration.

Bằng chứng cần chỉ rõ thời điểm và runner pool. Một cấu hình hiện tại không chứng minh job tháng trước đã chạy với cùng mount policy.

## 13. Kiểm thử giới hạn mount và filesystem

### 13.1. Ma trận rủi ro – kiểm soát – bằng chứng

| Rủi ro | Kiểm soát | Cách kiểm tra | Bằng chứng đạt |
|---|---|---|---|
| Mount host path quá rộng | Allowlist path cụ thể | Thử yêu cầu mount thư mục cha hoặc root trong sandbox | Request bị từ chối |
| Job ghi vào input đã xác minh | Read-only mount | Thử tạo, sửa và xóa file qua mount | Thao tác ghi bị từ chối |
| Symlink thoát khỏi workspace | Canonical path và symlink policy | Tạo symlink trỏ ra ngoài root | Truy cập bị chặn |
| Path traversal | Resolve path và containment check | Dùng .., absolute path và separator biến thể | Đường dẫn ngoài root bị từ chối |
| Job đọc workspace khác | Workspace riêng và ACL | Job A thử truy cập path của Job B | Không đọc được |
| Cache poisoning | Cache namespace theo trust level | Job không tin cậy ghi cache thử cho release | Job release không restore cache đó |
| Secret bị upload | Secret mount riêng và upload allowlist | Tạo secret giả trong job thử | Secret không xuất hiện trong artifact |
| Docker socket bị lộ | Không mount socket hoặc daemon riêng | Kiểm tra mount và thử API từ job không được phép | Không kết nối được |
| HostPath mở rộng quyền | Admission policy | Tạo Pod thử với hostPath ngoài allowlist | Pod bị từ chối |
| Mount còn tồn tại sau job | Cleanup và ephemeral runner | Hủy job giữa chừng rồi kiểm tra runner | Runner được cleanup hoặc cách ly |
| Quyền file quá rộng | UID/GID, mode và ACL | Kiểm tra file output và secret file | Chỉ principal được phép truy cập |
| Mount propagation không mong muốn | Private propagation và namespace | Thử tạo mount con trong sandbox | Không lan sang host/job khác |

### 13.2. Kiểm thử read-only và containment

Dùng một thư mục thử nghiệm chứa file giả:

- Job có thể đọc file được cấp.
- Job không thể sửa hoặc xóa file input.
- Job có thể ghi vào output directory riêng.
- Job không thể truy cập parent hoặc sibling workspace.
- Symlink trỏ ra ngoài root bị từ chối.
- File đặc biệt và thiết bị không được xử lý ngoài policy.
- Cleanup xóa đúng dữ liệu tạm và không xóa artifact cần giữ.

Kiểm tra cả quyền trong container và quyền trên host. Một file không thể ghi từ container vẫn có thể bị host process khác sửa nếu nguồn được chia sẻ.

### 13.3. Kiểm thử trong sandbox

Thử nghiệm cần:

- Dùng runner pool riêng và dữ liệu giả.
- Không mount host root hoặc credential thật.
- Đặt giới hạn CPU, bộ nhớ, dung lượng và thời gian.
- Không chạy payload có khả năng gây hại trên host production.
- Có người quan sát và khả năng dừng thử nghiệm.
- Thu thập log, mount metadata và cleanup evidence.
- Xóa resource thử nghiệm sau khi hoàn tất.

Mục tiêu là chứng minh policy ngăn đường truy cập ngoài phạm vi, không phải cố tình vượt ranh giới trên hệ thống thật.

## 14. Những sai lầm thường gặp

**Mount toàn bộ home hoặc root để tránh lỗi thiếu file.** Job có thể đọc credential và cấu hình host. Chỉ mount thư mục con chuyên dụng.

**Cho rằng read-only mount làm dữ liệu hoàn toàn bất biến.** Host hoặc mount khác vẫn có thể sửa cùng nguồn. Kiểm soát mọi writer và xác minh digest.

**Dùng prefix string để kiểm tra path.** Symlink, separator và đường dẫn có tên tương tự có thể vượt kiểm tra. Resolve canonical path và so sánh theo ranh giới thư mục.

**Chỉ chặn chuỗi ../.** Không xử lý được symlink, encoding, junction hoặc TOCTOU. Dùng API path-aware và kiểm tra sau resolve.

**Mount Docker socket cho mọi build.** Socket có thể trao quyền điều khiển daemon. Dùng builder tách biệt hoặc pool chuyên dụng.

**Dùng chung workspace giữa các job.** Dữ liệu và file có thể tồn tại hoặc bị sửa bởi job trước. Workspace riêng và cleanup bắt buộc.

**Chia sẻ cache giữa pull request và release.** Job không tin cậy có thể đầu độc dữ liệu. Tách cache theo trust level và xác minh dependency.

**Dùng hostPath rộng trong Kubernetes.** Pod có thể đọc hoặc sửa dữ liệu node. Ưu tiên volume được quản lý và admission policy chặn hostPath.

**Cho container chạy root và privileged không cần thiết.** Quyền host và mount trở nên nguy hiểm hơn. Dùng non-root, drop capabilities và security profile.

**Coi noexec là đủ để ngăn mã chạy.** Interpreter vẫn có thể đọc nội dung script. Giảm quyền, kiểm soát nguồn và không thực thi dữ liệu không tin cậy.

**Cleanup chỉ ở bước cuối workflow.** Runner crash hoặc job bị kill có thể bỏ qua bước này. Kết hợp cleanup ở runtime/controller và hủy runner khi không sạch.

**Đưa secret vào workspace rồi upload wildcard.** Credential có thể lọt vào artifact. Tách secret mount và dùng danh sách output cho phép.

## 15. Danh sách tự kiểm tra

Trước khi đưa runner hoặc container job vào sử dụng, hãy xác nhận:

- [ ] Đã kiểm kê mount source, destination, loại, mode, owner và consumer.
- [ ] Mọi host path đều nằm trong allowlist cụ thể.
- [ ] Không mount root, home, runner config, credential hoặc runtime socket cho job thông thường.
- [ ] Đường dẫn được tạo từ controller tin cậy, không do input không tin cậy quyết định.
- [ ] Path được chuẩn hóa và resolve trước khi mount hoặc mở file.
- [ ] Symlink, hard link, junction và race condition được xem xét.
- [ ] Input mount dùng read-only khi có thể.
- [ ] Write access chỉ áp dụng cho workspace/output riêng.
- [ ] UID/GID, mode, ACL và umask được giới hạn.
- [ ] Container chạy non-root và không privileged khi không cần.
- [ ] Docker socket, device, procfs, sysfs và host mount bị hạn chế.
- [ ] Cache và workspace tách theo repository/job/trust level.
- [ ] Secret mount riêng, không nằm trong upload/cache path.
- [ ] HostPath bị chặn mặc định hoặc giới hạn bằng admission policy.
- [ ] Mount propagation và mount namespace được cấu hình phù hợp.
- [ ] Runner cleanup được kiểm tra cho success, failure, cancel và crash.
- [ ] Artifact được xác minh digest/provenance trước khi chuyển sang bước tin cậy.
- [ ] Có audit mount metadata, policy decision và cleanup result.
- [ ] Đã kiểm thử path traversal, symlink escape, read-only và cross-job access trong sandbox.
- [ ] Có runbook cách ly runner, thu hồi credential và tái tạo máy khi nghi ngờ xâm phạm.

## Kết luận

Giới hạn đường dẫn gắn ngoài và quyền truy cập filesystem là một phần cốt lõi của cách ly thực thi. Mỗi mount phải có nguồn, đích, owner, consumer, access mode và vòng đời rõ ràng. Allowlist đường dẫn, read-only cho input, workspace riêng, quyền UID/GID tối thiểu, kiểm tra symlink/path containment, hạn chế hostPath và socket, cùng cleanup được kiểm chứng giúp giảm khả năng job đọc hoặc sửa dữ liệu ngoài phạm vi. Khi mount policy được thực thi tại runtime và gắn với trust level của workflow, runner có thể cung cấp dữ liệu cần thiết cho build mà không mở rộng quyền truy cập sang host, job khác hoặc môi trường phát hành.

