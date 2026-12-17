# Gia cố service unit và giới hạn tài nguyên cho dịch vụ

Một service chạy đúng chức năng chưa chắc đã có phạm vi quyền phù hợp. Nếu chương trình bị lỗi hoặc bị lợi dụng, nó có thể sử dụng những quyền và tài nguyên mà tiến trình đang có. Gia cố unit nhằm thu hẹp phạm vi đó trong khi vẫn giữ những thao tác ứng dụng thực sự cần.

Bài học thuộc phần **Dịch vụ systemd**, sử dụng Ubuntu và lấy system service làm môi trường chính. Nội dung kết hợp danh tính, capability, môi trường hệ thống tệp, socket và giới hạn cgroup. Lab tạo một unit riêng cùng dữ liệu giả để so sánh trước/sau, không đổi chính sách của dịch vụ đang vận hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chuyển nhu cầu ứng dụng thành những quyền được phép và những thao tác phải bị chặn.
- Chọn tài khoản, capability và NoNewPrivileges theo chức năng.
- Phân biệt quyền tệp với góc nhìn hệ thống tệp của service.
- Đọc đúng ProtectSystem, ReadWritePaths, ProtectHome và PrivateTmp.
- Giải thích giới hạn của sandbox socket và bộ lọc syscall.
- Đặt CPU, bộ nhớ và task theo nhóm tiến trình.
- Dùng verify, security và phép thử chức năng mà không nhầm chúng là cùng một bảo đảm.
- Hoàn tác đúng cấu hình của thử nghiệm.

## 1. Bắt đầu từ nhu cầu, không từ một danh sách tùy chọn

### 1.1. Viết hợp đồng quyền tối thiểu

Với một worker xử lý dữ liệu:

| Nhu cầu | Ví dụ phạm vi cho phép |
|---|---|
| Đọc chương trình và dependency | Một cây triển khai có phiên bản |
| Đọc cấu hình | Một tập tệp đã xác định |
| Ghi trạng thái | Một thư mục state riêng |
| Ghi dữ liệu tạm | Vùng tạm theo mô hình ứng dụng |
| Giao tiếp | Socket hoặc đích mạng thật sự cần |
| Chạy tác vụ con | Số lượng worker/luồng dự kiến |
| Dừng và phục hồi | Cách nhận tín hiệu, lưu dữ liệu, thử chạy lại |

Sau đó viết cả điều không cần:

- Không sửa mã chương trình hoặc cấu hình hệ điều hành.
- Không đọc dữ liệu cá nhân ngoài chức năng.
- Không truy cập thiết bị vật lý không liên quan.
- Không nạp module, sửa tham số kernel hoặc quản lý mount.
- Không tạo vô hạn task, dùng toàn bộ CPU hoặc bộ nhớ host.

Một giới hạn có ý nghĩa khi bạn giải thích được nó bảo vệ đối tượng nào và phép kiểm chứng nào cho thấy ứng dụng vẫn hoạt động.

### 1.2. Tách ba lớp bảo vệ

| Lớp | Câu hỏi |
|---|---|
| Danh tính và quyền thông thường | UID/GID, capability, mode và ACL cho phép gì? |
| Môi trường thực thi/sandbox | Service nhìn thấy và được gọi những cơ chế nào? |
| Tài nguyên | Nhóm tác vụ được tiêu thụ bao nhiêu CPU, bộ nhớ và task? |

ReadWritePaths không thay chown. MemoryMax không sửa lỗi đọc tệp. Chạy bằng người dùng thường không tự tạo một namespace riêng.

Các lớp bổ sung cho nhau; không dùng tên một tùy chọn như bằng chứng rằng mọi rủi ro đã được xử lý.

### 1.3. Kiểm tra khả năng của môi trường

Một số cơ chế cần kernel, namespace, seccomp hoặc controller phù hợp. Container và user manager có thể không được cấp đủ khả năng để áp dụng cùng chính sách với system manager.

Kiểm tra phiên bản và môi trường trước:

~~~bash
systemctl --version
ps -p 1 -o comm=
stat -fc '%T' /sys/fs/cgroup
~~~

Không coi một dòng cấu hình được lưu là bằng chứng kernel đã thực thi nó. Đọc cảnh báo và chạy phép thử trong chính môi trường service.

## 2. Danh tính, đặc quyền và capability

### 2.1. Dùng tài khoản dịch vụ có phạm vi riêng

User và Group của system service cần được chuẩn bị phù hợp. Quyền ghi nên nằm ở state hoặc dữ liệu công việc, không nằm trên mã mà service sẽ thực thi.

Một chương trình không cần root không nên được chạy root chỉ để bỏ qua lỗi đường dẫn. Trước hết xác định UID/GID, các nhóm bổ sung và quyền trên từng thành phần đường dẫn.

DynamicUser có thể phù hợp với một số dịch vụ cùng các thư mục do systemd quản lý. Nó không phải thay thế trực tiếp cho mọi mô hình sở hữu dữ liệu bền vững bằng một tài khoản cố định.

Lab dùng tài khoản người học không phải root để tránh tạo thêm tài khoản; dịch vụ thật nên có danh tính riêng theo thiết kế vận hành. Việc dùng cùng UID còn để lại quan hệ quyền giữa các tiến trình cùng người dùng cần được xét.

### 2.2. NoNewPrivileges không xóa mọi quyền hiện có

NoNewPrivileges=yes ngăn việc có thêm đặc quyền qua exec theo cơ chế no_new_privs, chẳng hạn tác dụng nâng quyền của setuid hoặc file capability trong ngữ cảnh đó.

Nó không có nghĩa một tiến trình đang là root tự trở thành người dùng thường, cũng không thu hồi mọi quyền đọc/ghi mà UID đang có. Thuộc tính được kế thừa theo cơ chế của kernel; xem [PR_SET_NO_NEW_PRIVS](https://man7.org/linux/man-pages/man2/PR_SET_NO_NEW_PRIVS.2const.html).

Một phép kiểm tra trực tiếp là đọc NoNewPrivs trong /proc của đúng tiến trình, bên cạnh việc xem cấu hình unit.

### 2.3. Capability phải theo chức năng cụ thể

Linux chia một số đặc quyền thành capability riêng. Xem [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html).

Nếu ứng dụng không cần capability đặc biệt, một cấu hình có thể chủ động làm rỗng tập tương ứng:

~~~ini
[Service]
CapabilityBoundingSet=
AmbientCapabilities=
NoNewPrivileges=yes
~~~

Nếu ứng dụng cần một capability thật, xác định đúng capability và lý do thay vì cấp một tập rộng. Ví dụ, một nhu cầu cổng mạng không đồng nghĩa cần quyền quản lý mạng hoặc quản lý mount.

Cũng phải xét các lệnh vòng đời khác trong unit. Một lệnh được cấu hình chạy với ngoại lệ đặc quyền có thể làm phân tích “mọi lệnh đều bị hạn chế giống nhau” không còn đúng.

Không chạy một chương trình setuid thật để thử leo quyền trong lab. Đọc cấu hình và các trường capability của tiến trình là đủ cho mục tiêu quan sát.

## 3. Hệ thống tệp: giới hạn góc nhìn và nơi được ghi

### 3.1. ProtectSystem theo phạm vi cấu hình

| Giá trị | Ý nghĩa khái quát |
|---|---|
| yes | Bảo vệ chỉ đọc một số cây hệ điều hành theo quy tắc của tùy chọn |
| full | Mở rộng bảo vệ, có cả cấu hình hệ thống liên quan |
| strict | Làm cây hệ thống tệp chỉ đọc trong góc nhìn service, với các ngoại lệ/cây API cần xét riêng |

ProtectSystem=strict không có nghĩa mọi góc của /dev, /proc, /sys được bảo vệ đầy đủ bằng chính một dòng. Các cây API và lớp khác có tùy chọn riêng.

Các quy tắc, ngoại lệ và yêu cầu namespace được nêu trong [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

Nó thay góc nhìn của service; không remount toàn host thành chỉ đọc chỉ vì service được bật tùy chọn đó.

### 3.2. ReadWritePaths là ngoại lệ, không phải cấp quyền DAC

Ví dụ:

~~~ini
[Service]
ProtectSystem=strict
ReadWritePaths=/var/lib/report-app
~~~

Điều này cho phép đường dẫn đó nằm trong phần có thể ghi của môi trường service theo cơ chế namespace. UID/GID, mode, ACL, trạng thái mount gốc và các chính sách khác vẫn phải cho phép.

Nếu thư mục thuộc root và không cấp w cho tài khoản dịch vụ, thêm ReadWritePaths không tự làm tài khoản ghi được.

Ngược lại, một thư mục có mode cho UID dịch vụ ghi ở host vẫn có thể bị chặn trong service khi nằm ngoài ngoại lệ chỉ đọc. Lab sẽ so sánh chính trường hợp này.

Không đặt ReadWritePaths=/ chỉ để làm hết lỗi mà giữ nguyên lời khẳng định đã giới hạn nơi ghi.

### 3.3. Dữ liệu state nên có vòng đời riêng

Có thể dùng các cơ chế như StateDirectory, RuntimeDirectory hoặc CacheDirectory theo mục đích dữ liệu, cùng quyền phù hợp.

Khi trỏ vào dữ liệu đã có, cần đọc hành vi tạo/đổi ownership và mode của tùy chọn ở phiên bản đang dùng. Đừng xem một dòng StateDirectory như thao tác chỉ đọc vô hại.

Các vùng mã và cấu hình nên do quy trình triển khai quản lý. Dịch vụ ghi vào cây mã của chính nó làm ranh giới gia cố yếu hơn, dù một báo cáo security cho điểm tốt ở các mục khác.

### 3.4. ProtectHome và PrivateTmp có thể làm thay đổi hành vi ứng dụng

ProtectHome=yes hạn chế các cây home theo phạm vi tùy chọn. Một chương trình đang đọc cấu hình ngầm trong home có thể không khởi động như trước.

PrivateTmp=yes cho service góc nhìn riêng của /tmp và /var/tmp. Nó không có nghĩa “cấm ghi tệp tạm” hoặc “tệp tạm tồn tại bền vững”.

Một ứng dụng trao đổi tệp với chương trình khác qua /tmp có thể bị thay đổi đường giao tiếp. Hãy đưa giao tiếp đó về một đường dẫn được thiết kế rõ, không tắt mọi bảo vệ mà chưa hiểu nhu cầu.

Kết hợp strict và PrivateTmp vẫn có những vùng tạm ghi được theo quy tắc. Vì vậy, câu “chỉ duy nhất ReadWritePaths mới ghi được ở mọi nơi” là quá rộng.

### 3.5. Các bề mặt kernel, thiết bị và IPC

Các tùy chọn có thể cân nhắc theo nhu cầu:

| Tùy chọn | Mục tiêu |
|---|---|
| PrivateDevices | Thu hẹp góc nhìn/truy cập thiết bị theo cơ chế của nó |
| ProtectKernelTunables | Hạn chế sửa các tham số kernel liên quan |
| ProtectKernelModules | Hạn chế khả năng nạp/thay đổi module theo cấu hình |
| ProtectControlGroups | Bảo vệ cây điều khiển cgroup trong góc nhìn phù hợp |
| ProtectKernelLogs | Hạn chế đọc log kernel theo cơ chế hỗ trợ |

Không bật PrivateDevices cho một chương trình cần thiết bị mà chưa có mô hình cho phép phù hợp.

Đặt một thư mục read-only cũng không tự ngăn mọi giao tiếp qua Unix socket nằm ở đó. IPC tới một dịch vụ khác có thể tạo ra tác động thay mặt mà sandbox của tiến trình hiện tại không đo hết.

## 4. Socket và syscall: hạn chế đúng nhu cầu

### 4.1. RestrictAddressFamilies không phải firewall đầy đủ

Ví dụ một worker chỉ cần Unix socket:

~~~ini
[Service]
RestrictAddressFamilies=AF_UNIX
~~~

Tùy chọn thu hẹp các họ socket được tạo theo cơ chế hỗ trợ. Nó không tự xác định mọi địa chỉ IP được phép, và không đủ để kết luận không còn mọi đường giao tiếp mạng.

Cần xét các socket đã được truyền vào, IPC, khả năng của kernel/kiến trúc và chức năng thực tế. Lab chỉ thử tạo socket, không connect hoặc gửi gói ra ngoài.

Với một HTTP service cần IP, loại AF_INET/AF_INET6 khỏi tập cho phép có thể làm hỏng chức năng. Chính sách phải phản ánh đúng mô hình ứng dụng.

### 4.2. Bộ lọc syscall cần kiểm chứng với runtime

SystemCallFilter có thể giới hạn nhóm syscall. MemoryDenyWriteExecute có thể ảnh hưởng runtime cần JIT hoặc cơ chế tạo mã động.

Một cấu hình hoạt động với chương trình nhỏ không tự phù hợp với mọi Java, .NET, trình duyệt hoặc thư viện native. Kiểm chứng cả khởi động, tải thực tế, xử lý lỗi và dừng.

Không chặn ngẫu nhiên các syscall từ một danh sách “càng nhiều càng tốt”. Mục tiêu là giảm khả năng không cần thiết trong khi giữ một hợp đồng chức năng đã đo.

## 5. Giới hạn tài nguyên cho toàn dịch vụ

Các tiến trình/luồng trong một unit có thể cùng chịu chính sách cgroup. Giới hạn của slice cha hoặc container cũng có thể ràng buộc chúng. Xem [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html).

| Thuộc tính | Ý nghĩa cần giữ đúng |
|---|---|
| CPUQuota=20% | Ngân sách tổng tương đương 0,2 CPU, không phải 20% toàn máy hoặc riêng từng worker |
| CPUWeight=200 | Trọng số tương đối khi cạnh tranh; không phải trần 200% CPU |
| MemoryHigh=128M | Ngưỡng reclaim/throttling, không phải trần cứng tuyệt đối |
| MemoryMax=256M | Giới hạn cuối theo memory controller; có thể dẫn tới OOM khi không giữ được mức dùng |
| MemorySwapMax | Giới hạn swap riêng khi hỗ trợ; không tự bị thay bằng MemoryMax |
| TasksMax=32 | Số task, gồm cả luồng, không chỉ số PID ứng dụng |
| IOWeight hoặc giới hạn I/O | Cần controller và nguồn thiết bị phù hợp; không phải giới hạn mọi lưu lượng mạng |

Các con số ở bảng và lab là giá trị minh họa. Không áp chúng cho dịch vụ thật khi chưa biết tải khởi động, đỉnh bộ nhớ, số worker và độ trễ yêu cầu.

### 5.1. Giảm tài nguyên không tự tăng tính đúng đắn

Quota thấp có thể làm công việc lâu hơn. MemoryMax quá nhỏ có thể chấm dứt worker. TasksMax quá nhỏ có thể làm thư viện không tạo thêm luồng.

Một chính sách tốt bảo vệ host mà vẫn có tiêu chí chấp nhận cho ứng dụng. Không lấy việc ứng dụng không vượt giới hạn làm bằng chứng nó đã hoàn thành công việc.

### 5.2. Giới hạn con không vượt qua giới hạn cha

Nếu slice cha có MemoryMax chặt hơn tổng nhu cầu của các unit con, việc tăng riêng một con không tạo thêm bộ nhớ cho cả nhánh.

Tương tự, CPUQuota trên unit là trần, không phải cam kết lúc nào cũng được cấp đủ tài nguyên trong mọi cạnh tranh.

Mô hình phân cấp và các tệp controller được giải thích trong [cgroup v2 của kernel](https://docs.kernel.org/admin-guide/cgroup-v2.html).

### 5.3. Kiểm tra cả giá trị lẫn sự kiện

Dùng systemctl show cho cấu hình và các số accounting; trên v2, đọc thêm cpu.max, memory.high, memory.max, memory.events, pids.max ở đúng cgroup.

Một bộ đếm oom_kill tăng cần được đối chiếu với log và giới hạn cha/host. Nó không tự chứng minh chỉ MemoryMax của chính service đã gây ra mọi sự kiện.

Lab không cố chạm MemoryMax, không tạo fork bomb và không cố gây OOM. Nó xác nhận cấu hình và việc ứng dụng nhỏ vẫn hoàn tất các phép thử.

## 6. Rà soát cấu hình khác với kiểm chứng chức năng

### 6.1. systemd-analyze verify

Verify giúp phát hiện nhiều lỗi chỉ thị, đường dẫn executable hoặc quan hệ định nghĩa theo chức năng công cụ. Nó không thay việc chạy ứng dụng trong namespace và controller thật.

Nếu có cảnh báo unknown key, phải xử lý theo phiên bản. Một dòng bị bỏ qua không được tính là biện pháp đã áp dụng.

### 6.2. systemd-analyze security

~~~bash
systemd-analyze security report.service --no-pager
~~~

Thay tên bằng unit thật ở đúng manager; thêm quyền đọc phù hợp nếu cần.

Công cụ đánh giá các thuộc tính gia cố mà nó biết và đưa ra mức exposure ước tính. Mức thấp hơn thường tương ứng cấu hình sandbox chặt hơn trong cách chấm của phiên bản đó.

Nó không phân tích đầy đủ mã nguồn, lỗ hổng ứng dụng, chính sách IPC và mọi điều kiện kernel thực tế. Điểm tốt không chứng minh ứng dụng an toàn trong mọi tình huống; điểm cao cũng không tự chứng minh đã có một lỗ hổng khai thác được. Xem [systemd-analyze, security](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html).

Không tắt một khả năng cần thiết chỉ để đạt một số điểm thấp. Ghi lại ngoại lệ có lý do và phép kiểm chứng.

### 6.3. Cần cả phép được phép và phép bị chặn

| Phép kiểm chứng | Câu hỏi |
|---|---|
| Chức năng hợp lệ | Ứng dụng còn đọc/ghi và trả kết quả đúng không? |
| Thao tác ngoài nhu cầu | Service có bị chặn tại ranh giới đã thiết kế không? |
| Dữ kiện tiến trình | UID, capability, NoNewPrivs có như dự kiến không? |
| Dữ kiện tài nguyên | Controller có giá trị cấu hình và sự kiện phù hợp không? |
| Vòng đời | Start, restart, stop, phục hồi có còn đúng không? |

Một lỗi Permission denied chỉ có giá trị khi bạn biết nó đến từ phép thử nào. Chương trình không khởi tạo được toàn bộ chưa phải bằng chứng rằng mọi phép hạn chế đã hoạt động đúng.

## 7. Mẫu cấu hình để phân tích

Một worker giả định không cần IP, thiết bị vật lý hoặc capability có thể có phần điều chỉnh:

~~~ini
[Service]
User=report-worker
Group=report-worker
NoNewPrivileges=yes
CapabilityBoundingSet=
AmbientCapabilities=

ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes

ReadWritePaths=/var/lib/report-worker
RestrictAddressFamilies=AF_UNIX

CPUAccounting=yes
CPUQuota=20%
MemoryAccounting=yes
MemoryHigh=128M
MemoryMax=256M
TasksAccounting=yes
TasksMax=32
~~~

Đây không phải unit hoàn chỉnh và không phải cấu hình chuẩn cho mọi worker. Tài khoản, thư mục, ứng dụng, khả năng kernel và các giá trị tài nguyên phải được xác định riêng.

Ví dụ, nếu chương trình cần gọi API qua IP, tập address family trên không phù hợp. Nếu state nằm dưới một thư mục không có quyền ghi cho UID dịch vụ, ReadWritePaths cũng không sửa quyền đó.

Nên thêm từng nhóm hạn chế có chủ đích, kiểm chứng, rồi ghi bằng chứng. Với dịch vụ thật, xem lại cả các drop-in đã tồn tại để tránh xóa capability hoặc ngoại lệ mà một chức năng khác đang cần.

## 8. Lab: so sánh trước/sau trên dữ liệu giả

### 8.1. Điều kiện và thiết kế

Lab dành cho máy Ubuntu thực hành có:

- System manager hoạt động và quyền quản trị để tạo một system unit mới.
- Tài khoản đang dùng có UID khác 0; tài khoản đó sẽ chạy chương trình thử.
- /usr/bin/python3 và các công cụ systemctl, systemd-analyze có sẵn.
- Namespace, seccomp cùng các controller cần thiết hoạt động trong môi trường.
- Một hệ thống tệp cục bộ phù hợp dưới /var/lib.

Không tạo hoặc đổi user/group. Không gia cố thử một dịch vụ thật.

Nếu container hoặc môi trường không áp dụng được một cơ chế, ghi kết quả đó và dừng phần tương ứng. Không tắt cơ chế rồi báo đã kiểm chứng thành công.

Tạo hai vùng:

| Vùng giả | Quyền host trước gia cố | Mục tiêu sau gia cố |
|---|---|---|
| state | UID thử được ghi | Service vẫn ghi được |
| blocked | Cùng UID thử được ghi | Bị chặn trong service vì ngoài vùng ngoại lệ |

Nhờ giữ quyền DAC cho cùng UID, phép thử giúp phân biệt tác dụng namespace với lỗi ownership đơn giản.

### 8.2. Xác nhận người chạy và tạo phạm vi

~~~bash
lab_user=$(id -un)
lab_group=$(id -gn)
lab_uid=$(id -u)

printf 'User=%s Group=%s UID=%s\n' "$lab_user" "$lab_group" "$lab_uid"
systemctl --version
ps -p 1 -o comm=
test -x /usr/bin/python3
~~~

Chỉ tiếp tục khi UID khác 0 và có quyền quản trị môi trường lab. Không lấy biến SUDO_USER làm danh tính thử một cách tự động nếu đang ở root shell; hãy quay lại tài khoản thông thường được cấp cho bài.

~~~bash
if lab_root=$(sudo mktemp -d /var/lib/hardening-lab.XXXXXX); then
    printf 'Cay lab: %s\n' "$lab_root"
else
    printf 'Khong tao duoc cay lab; dung tai day.\n' >&2
fi
~~~

Chỉ tiếp tục khi đường dẫn mới được tạo đúng dưới /var/lib/hardening-lab.

~~~bash
lab_tag=$(basename -- "$lab_root")
demo_unit="$lab_tag.service"
unit_path="/etc/systemd/system/$demo_unit"
dropin_dir="$unit_path.d"
state_dir="$lab_root/state"
blocked_dir="$lab_root/blocked"
report_path="$state_dir/report.json"
service_tmp="/tmp/$lab_tag.service-marker"

host_marker=$(mktemp "/tmp/$lab_tag.host.XXXXXX")
printf '%s\n' 'host marker of this lab' > "$host_marker"
~~~

Xác nhận host_marker tạo thành công. Không dùng một tên tệp /tmp có sẵn làm mẫu.

Kiểm tra không trùng cấu hình:

~~~bash
if sudo test -e "$unit_path" || sudo test -L "$unit_path" ||
   sudo test -e "$dropin_dir" || sudo test -L "$dropin_dir"; then
    printf 'Da ton tai; khong ghi de: %s\n' "$unit_path"
else
    printf 'Unit moi cho lab: %s\n' "$demo_unit"
fi
~~~

Chỉ tiếp tục với tên mới.

### 8.3. Chuẩn bị quyền cho cây mới

~~~bash
sudo chmod 0755 -- "$lab_root"
sudo mkdir -- "$state_dir" "$blocked_dir"
sudo chown "$lab_user:$lab_group" -- "$state_dir" "$blocked_dir"
sudo chmod 0700 -- "$state_dir" "$blocked_dir"

stat -c '%a uid=%u gid=%g %n' -- "$lab_root" "$state_dir" "$blocked_dir"
~~~

Mã thử sẽ do root sở hữu, còn hai vùng dữ liệu do UID thử sở hữu. Không có dữ liệu bí mật trong cây này.

Không dùng chown -R hoặc chmod -R trên /var/lib. Mọi lệnh chỉ nhắm đúng các đối tượng mới của bài.

### 8.4. Viết chương trình đo bằng thao tác nhỏ

~~~bash
sudo tee "$lab_root/probe.py" > /dev/null <<'EOF'
import argparse
import json
import os
from pathlib import Path
import signal
import socket
import threading
import time

parser = argparse.ArgumentParser()
parser.add_argument("--state", required=True)
parser.add_argument("--blocked", required=True)
parser.add_argument("--host-marker", required=True)
parser.add_argument("--service-tmp", required=True)
args = parser.parse_args()

state = Path(args.state)
blocked = Path(args.blocked)
temporary = Path(args.service_tmp)
stop_requested = threading.Event()

def stop(signum, frame):
    stop_requested.set()

signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)

def write_probe(path, exclusive=False):
    try:
        mode = "x" if exclusive else "w"
        with path.open(mode, encoding="utf-8") as stream:
            stream.write("data of this lab only\n")
        return {"ok": True}
    except OSError as exc:
        return {"ok": False, "errno": exc.errno, "error": exc.strerror}

def socket_probe(family):
    try:
        with socket.socket(family, socket.SOCK_STREAM):
            pass
        return {"ok": True}
    except OSError as exc:
        return {"ok": False, "errno": exc.errno, "error": exc.strerror}

report = {
    "pid": os.getpid(),
    "uid": os.geteuid(),
    "state_write": write_probe(state / "write-ok.txt"),
    "blocked_write": write_probe(blocked / "should-block.txt", exclusive=True),
    "host_marker_visible": Path(args.host_marker).exists(),
    "unix_socket": socket_probe(socket.AF_UNIX),
    "inet_socket": socket_probe(socket.AF_INET),
}

created_tmp = False
try:
    fd = os.open(str(temporary), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write("temporary marker of this lab\n")
    created_tmp = True
    report["tmp_write"] = {"ok": True}
except OSError as exc:
    report["tmp_write"] = {
        "ok": False, "errno": exc.errno, "error": exc.strerror
    }

selected = {}
with open("/proc/self/status", encoding="utf-8") as stream:
    for line in stream:
        key, separator, value = line.partition(":")
        if separator and key in ("NoNewPrivs", "CapEff", "CapBnd"):
            selected[key] = value.strip()
report["process_status"] = selected

temporary_report = state / "report.tmp"
temporary_report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
temporary_report.replace(state / "report.json")
print(json.dumps(report), flush=True)

try:
    deadline = time.monotonic() + 120
    while not stop_requested.is_set() and time.monotonic() < deadline:
        time.sleep(0.5)
finally:
    if created_tmp:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    print("PROBE_STOPPED", flush=True)
EOF

sudo chmod 0644 -- "$lab_root/probe.py"
~~~

Chương trình chỉ thử ghi các tệp giả, kiểm tra một marker của bài, tạo rồi đóng socket. Nó không connect hoặc gửi dữ liệu mạng, không cố tăng đặc quyền, không tạo tải lớn.

Tệp báo cáo phản ánh quan sát, không tự tuyên bố “đã gia cố thành công”. Bạn phải so sánh từng trường với điều kiện mong đợi.

### 8.5. Tạo unit baseline

~~~bash
sudo tee "$unit_path" > /dev/null <<EOF
[Unit]
Description=Service hardening lab

[Service]
Type=exec
User=$lab_user
Group=$lab_group
WorkingDirectory=$lab_root
ExecStart=/usr/bin/python3 -I -u "$lab_root/probe.py" --state "$state_dir" --blocked "$blocked_dir" --host-marker "$host_marker" --service-tmp "$service_tmp"
Restart=no
TimeoutStopSec=5s
UMask=0077
StandardOutput=journal
StandardError=journal
CPUAccounting=yes
MemoryAccounting=yes
TasksAccounting=yes
EOF

sudo systemd-analyze verify "$unit_path"
sudo systemctl daemon-reload
sudo systemctl start "$demo_unit"
~~~

Không có [Install], nên lab không enable hoặc tạo móc boot. Python -I giúp chương trình thử không phụ thuộc các gói/site của tài khoản cá nhân.

Sau khi báo cáo xuất hiện:

~~~bash
sudo systemctl show "$demo_unit" -p MainPID -p ActiveState -p SubState
cat -- "$report_path"
~~~

Nếu đọc quá sớm, đợi ngắn rồi đọc lại. Ghép pid trong JSON với MainPID, tránh dùng một báo cáo của lần chạy khác.

Dự kiến baseline cho state_write và blocked_write đều ok, host_marker_visible là true, hai họ socket tạo được trong môi trường không có hạn chế khác. service_tmp có thể nhìn thấy ở host trong khi chương trình còn giữ nó.

Nếu baseline đã chặn một phép thử do chính sách môi trường, ghi điều đó trước; không lấy sự khác biệt chưa xác định làm bằng chứng cho drop-in sắp thêm.

## 9. Lab: thêm gia cố và so sánh

### 9.1. Giữ dữ kiện baseline rồi dừng

Sau khi đã ghép đúng PID và đọc báo cáo baseline:

~~~bash
sudo cp -- "$report_path" "$lab_root/baseline.json"
sudo systemd-analyze security "$demo_unit" --no-pager
sudo systemctl stop "$demo_unit"
~~~

Chỉ lưu dữ liệu giả của bài. Không chụp môi trường hoặc cấu hình của ứng dụng khác.

Dọn những đầu ra cần được tạo mới trong lần thử tiếp theo:

~~~bash
if [ -f "$blocked_dir/should-block.txt" ]; then
    rm -- "$blocked_dir/should-block.txt"
fi
if [ -f "$report_path" ]; then
    rm -- "$report_path"
fi
if [ -f "$service_tmp" ]; then
    rm -- "$service_tmp"
fi
~~~

Bước này chỉ nhắm tệp mà chương trình lab đã tạo sau khi service dừng. Không bỏ qua việc dọn tệp should-block: nếu nó còn từ baseline, lỗi File exists sẽ không chứng minh thao tác bị sandbox chặn.

### 9.2. Tạo một drop-in của riêng lab

~~~bash
sudo mkdir -- "$dropin_dir"

sudo tee "$dropin_dir/10-isolation.conf" > /dev/null <<EOF
[Service]
NoNewPrivileges=yes
CapabilityBoundingSet=
AmbientCapabilities=
RestrictSUIDSGID=yes

ProtectSystem=strict
ReadWritePaths=$state_dir
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes

RestrictAddressFamilies=AF_UNIX

CPUQuota=20%
MemoryHigh=128M
MemoryMax=256M
TasksMax=32
EOF
~~~

Tài khoản chạy chương trình không đổi. Hai thư mục trên host vẫn do tài khoản đó sở hữu; drop-in thay phạm vi service và ngân sách tài nguyên.

Lab có thể cần khả năng namespace/seccomp mà một container không cung cấp. Không coi cấu hình được lưu là đã có hiệu lực.

### 9.3. Verify và nạp cấu hình

~~~bash
sudo systemd-analyze verify "$unit_path"
sudo systemctl daemon-reload

sudo systemctl cat "$demo_unit"
sudo systemctl show "$demo_unit" \
  -p User -p Group -p NoNewPrivileges \
  -p CapabilityBoundingSet -p AmbientCapabilities \
  -p ProtectSystem -p ReadWritePaths -p ProtectHome \
  -p PrivateTmp -p PrivateDevices -p RestrictAddressFamilies \
  -p MemoryHigh -p MemoryMax -p TasksMax
~~~

Đọc các cảnh báo về chỉ thị hoặc tính năng không được hỗ trợ. Nếu có khóa bị bỏ qua, không dùng nó trong kết luận.

daemon-reload chỉ nạp định nghĩa. Service đã được dừng từ bước trước; khởi động lần mới để ứng dụng vào môi trường thử mới:

~~~bash
sudo systemctl start "$demo_unit"

sudo systemctl show "$demo_unit" \
  -p MainPID -p ActiveState -p SubState -p Result

cat -- "$report_path"
~~~

Nếu báo cáo chưa xuất hiện, chờ ngắn rồi đọc lại. Nếu start lỗi hoặc vẫn không có báo cáo, xem:

~~~bash
sudo journalctl -u "$demo_unit" --since '-5min' \
  --utc -o short-iso --no-pager
~~~

Một lỗi thiết lập namespace/seccomp trước ExecStart nghĩa là chưa chạy được phép thử chức năng. Không coi toàn bộ các thao tác “bị chặn” chỉ vì chương trình chưa từng khởi tạo.

Nếu đã quá khoảng 120 giây và tiến trình tự kết thúc, ghi đúng trạng thái. Khi cần quan sát tiến trình/cgroup sống, có thể chạy lại chính unit thử sau khi dọn các tệp đầu ra liên quan như ở bước trước.

### 9.4. So sánh báo cáo

Dự kiến trong môi trường hỗ trợ đầy đủ:

| Trường báo cáo | Baseline | Sau drop-in |
|---|---|---|
| uid | UID thử, khác 0 | Cùng UID đó |
| state_write.ok | true | true |
| blocked_write.ok | true | false với lỗi hạn chế ghi phù hợp |
| host_marker_visible | true | false trong /tmp riêng |
| tmp_write.ok | true | true |
| unix_socket.ok | true | true |
| inet_socket.ok | true | false với lỗi họ socket bị hạn chế |
| NoNewPrivs | Ghi giá trị thực tế | 1 |
| CapEff/CapBnd | Ghi giá trị thực tế | Tập rỗng theo cấu hình đã xác nhận |

Đọc errno và thông báo lỗi, không chỉ true/false. Ví dụ, lỗi File exists hoặc hết file descriptor không phải bằng chứng đạt của chính sách hạn chế ghi/socket.

Hai phép thử quan trọng đi cùng nhau:

- state_write vẫn thành công: một thao tác cần thiết được giữ.
- blocked_write bị chặn trong service dù DAC host đã cho cùng UID ghi ở baseline.

Điều đó giúp giải thích ngoại lệ ReadWritePaths. Nó không chứng minh chương trình hoàn toàn không thể ghi ở bất kỳ nơi nào khác: vùng tạm và các giao diện API còn có quy tắc riêng.

### 9.5. Kiểm tra góc nhìn /tmp

Trong lúc tiến trình thử còn sống:

~~~bash
if [ -e "$service_tmp" ]; then
    printf 'Marker duoc thay o duong dan /tmp cua host; doi chieu lai.\n'
else
    printf 'Khong thay marker tai cung duong dan /tmp cua host.\n'
fi
~~~

Sau gia cố, báo cáo tmp_write có thể là true trong khi host không thấy marker ở **cùng đường dẫn**. Đây là hai góc nhìn namespace, không phải bằng chứng tệp chưa bao giờ được ghi lên một hệ thống lưu trữ.

host_marker_visible=false cũng không có nghĩa toàn bộ dữ liệu host được ẩn; nó chỉ kiểm chứng marker giả trong /tmp theo thiết kế.

Không dò tìm dữ liệu private-tmp của dịch vụ khác để hoàn thành bài.

### 9.6. Đối chiếu trạng thái tiến trình

Lấy MainPID thực tế:

~~~bash
main_pid=$(sudo systemctl show "$demo_unit" -p MainPID --value)

if [[ "$main_pid" =~ ^[0-9]+$ ]] && (( main_pid > 0 )); then
    sudo awk '/^(Name|Uid|Gid|NoNewPrivs|CapEff|CapBnd):/ { print }' \
      "/proc/$main_pid/status"
fi
~~~

Đối chiếu với pid trong JSON. Nếu PID đã thoát hoặc khác, không dùng dữ kiện của lần chạy cũ để kết luận về lần mới.

NoNewPrivs=1 và capability rỗng là các bằng chứng trong phạm vi các trường đã đọc. Bài không yêu cầu thực thi một công cụ nâng quyền để thử vượt chúng.

### 9.7. Xác nhận giới hạn tài nguyên

~~~bash
sudo systemctl show "$demo_unit" \
  -p ControlGroup -p CPUQuotaPerSecUSec -p CPUQuotaPeriodUSec \
  -p CPUUsageNSec -p MemoryCurrent -p MemoryHigh -p MemoryMax \
  -p TasksCurrent -p TasksMax
~~~

Nếu đã xác nhận v2 ở /sys/fs/cgroup và cgroup của unit còn tồn tại:

~~~bash
cg_path=$(sudo systemctl show "$demo_unit" -p ControlGroup --value)

if [ -n "$cg_path" ] && [ "$cg_path" != "/" ] &&
   [ -d "/sys/fs/cgroup$cg_path" ]; then
    sudo cat "/sys/fs/cgroup$cg_path/cpu.max"
    sudo cat "/sys/fs/cgroup$cg_path/memory.high"
    sudo cat "/sys/fs/cgroup$cg_path/memory.max"
    sudo cat "/sys/fs/cgroup$cg_path/memory.events"
    sudo cat "/sys/fs/cgroup$cg_path/pids.max"
else
    printf 'Cgroup khong con hoac khong thuoc goc nhin da gia dinh.\n'
fi
~~~

Dự kiến tỷ lệ quota/period là 0,2; memory.high là 134217728 byte; memory.max là 268435456 byte; pids.max là 32.

Không mặc định một period cố định trên mọi máy. Không ghi trực tiếp vào các tệp controller thuộc cây systemd quản lý.

Probe chủ yếu ngủ sau khi ghi báo cáo. Không có throttling CPU hoặc sự kiện high/OOM là điều có thể phù hợp vì tác vụ không tiến gần các giới hạn.

### 9.8. Đọc lại exposure và ghi giới hạn

~~~bash
sudo systemd-analyze security "$demo_unit" --no-pager
~~~

So sánh các mục được đánh giá trước/sau trong cùng phiên bản. Không đòi một điểm cụ thể để coi lab đạt.

Những điều lab chưa kiểm chứng đầy đủ gồm:

- Chặn mọi đường mạng, socket được truyền vào hoặc tác động qua IPC.
- Tính đúng của một ứng dụng nghiệp vụ thật.
- Chịu tải ở gần MemoryHigh/Max hoặc TasksMax.
- Mọi góc nhìn thiết bị và cây API.
- Mọi kiểu lỗi hoặc phục hồi dữ liệu.

Ghi các giới hạn này là một phần của kết quả. Chúng cho biết bằng chứng đã thu bao phủ điều gì.

## 10. Hoàn tác và dọn lab

### 10.1. Bỏ đúng drop-in, giữ unit gốc

Sau khi ghi dữ kiện:

~~~bash
sudo systemctl stop "$demo_unit"
sudo rm -- "$dropin_dir/10-isolation.conf"
sudo rmdir -- "$dropin_dir"
sudo systemctl daemon-reload
~~~

Đây là hoàn tác chính sách thử của unit mới. Không dùng revert rộng hoặc xóa cấu hình của một service khác.

Nếu muốn chạy lại baseline để đối chiếu, trước hết dọn should-block.txt và báo cáo cũ sau khi dừng, rồi start chính unit thử. Không để lỗi tệp đã tồn tại làm sai phép so sánh.

Khi đưa một thay đổi thật vào vận hành, việc hoàn tác sandbox và hoàn tác dữ liệu là hai phạm vi riêng. Xóa drop-in không phục hồi nội dung mà ứng dụng đã ghi.

### 10.2. Dọn unit và dữ liệu

Bảo đảm service đã dừng:

~~~bash
sudo systemctl stop "$demo_unit"

if sudo systemctl is-failed --quiet "$demo_unit"; then
    sudo systemctl reset-failed "$demo_unit"
fi

sudo rm -- "$unit_path"
sudo systemctl daemon-reload
~~~

Không có enable link của bài cần disable. Không xóa thư mục /etc/systemd/system.

Kiểm tra các đường dẫn:

~~~bash
printf 'Cay sap don: %s\nHost marker: %s\n' "$lab_root" "$host_marker"
sudo ls -la -- "$lab_root" "$state_dir" "$blocked_dir"
~~~

Chỉ khi đúng phạm vi lab đã tạo, xóa những tệp đã biết:

~~~bash
for lab_file in \
  "$report_path" "$state_dir/report.tmp" "$state_dir/write-ok.txt" \
  "$blocked_dir/should-block.txt" "$lab_root/baseline.json" \
  "$lab_root/probe.py"; do
    if sudo test -f "$lab_file"; then
        sudo rm -- "$lab_file"
    fi
done

if [ -f "$host_marker" ]; then
    rm -- "$host_marker"
fi
if [ -f "$service_tmp" ]; then
    rm -- "$service_tmp"
fi

sudo rmdir -- "$state_dir" "$blocked_dir"
sudo rmdir -- "$lab_root"
~~~

Không dùng xóa đệ quy nếu còn dữ liệu không khớp. Nếu probe còn chạy, xóa tệp không phải thao tác dừng tiến trình; phải giải quyết vòng đời trước.

## 11. Áp dụng cho dịch vụ thật

### 11.1. Chọn từng nhóm thay đổi có thể giải thích

Một lộ trình phù hợp có thể là:

1. Xác nhận danh tính và quyền dữ liệu.
2. Chặn khả năng tăng đặc quyền không cần thiết.
3. Thu hẹp vùng ghi và dữ liệu cá nhân.
4. Hạn chế thiết bị, kernel và giao tiếp theo chức năng.
5. Đặt ngân sách tài nguyên theo đo đạc.
6. Chạy các ca chức năng, lỗi, phục hồi và dừng.
7. Ghi ngoại lệ cùng cách hoàn tác.

Thứ tự là gợi ý tổ chức công việc, không phải một công thức bắt buộc cho mọi ứng dụng. Những thay đổi có tương tác cần được kiểm chứng cùng nhau.

### 11.2. Không chữa một lỗi bằng cách bỏ toàn bộ ranh giới

| Hiện tượng sau gia cố | Hướng kiểm tra |
|---|---|
| Không đọc được cấu hình trong home | Cấu hình có nên được triển khai ở vị trí riêng không; ProtectHome đang áp gì? |
| Không tạo được state | Quyền DAC, ngoại lệ ghi, path và mount có đúng không? |
| JIT/runtime lỗi | Có bộ lọc syscall hoặc hạn chế W+X không tương thích không? |
| Kết nối IP không tạo được | Address family và mô hình giao tiếp có bị thu hẹp quá mức không? |
| Worker không tạo luồng | TasksMax và các giới hạn khác có đủ theo tải không? |
| Bị chấm dứt vì bộ nhớ | Bộ đếm, log và giới hạn cha/host nói gì? |
| Không trao đổi được tệp qua /tmp | Hai bên có đang ở hai góc nhìn PrivateTmp khác nhau không? |
| Start lỗi namespace | Host/container có cung cấp tính năng cần thiết không? |

Sửa đúng đường quyền hoặc nhu cầu cụ thể. Ví dụ, nếu dịch vụ chỉ cần ghi một state directory, mở ghi toàn /var/lib vượt quá mục tiêu đó.

### 11.3. Bảo vệ quyền sở hữu cấu hình

Chỉ một drop-in cũng có thể mở rộng capability, thay User hoặc bỏ một hạn chế. Quyền sửa unit, drop-in, mã chương trình và công cụ triển khai cần được quản lý cùng thiết kế.

Cũng không đặt secrets trong biến môi trường chỉ vì service đã được sandbox. Bí mật cần cách cấp, lưu và thu hồi phù hợp với ứng dụng.

Một số quyền qua socket/IPC có thể cho ứng dụng yêu cầu tiến trình khác làm việc thay. Phân tích hoàn chỉnh phải xét chính sách của giao tiếp đó, không chỉ thuộc tính unit hiện tại.

## 12. Bài tập tình huống

Các ca độc lập, giả định dữ liệu đã được đọc ở đúng manager và đúng lần chạy.

### Ca A — ReadWritePaths không thay ownership

Service chạy UID 2100. ProtectSystem=strict và ReadWritePaths=/var/lib/app. Thư mục /var/lib/app thuộc UID 0, GID 0, mode 0700, không có ACL cấp thêm. Không có capability cho phép vượt quyền.

1. UID 2100 có tự ghi được nhờ ReadWritePaths không?
2. Cần kiểm tra và thiết kế lớp quyền nào?
3. Mở ReadWritePaths=/ có phải lời giải đúng cho lỗi này không?

### Ca B — NoNewPrivileges và quyền hiện có

Một service chạy root nhưng đặt NoNewPrivileges=yes. Nó đang có những quyền đọc/ghi đã được cấu hình từ trước.

1. Tùy chọn có tự đổi UID sang một người dùng thường không?
2. Có thể gọi đó là thu hồi mọi đặc quyền root không?
3. Cần xem thêm những yếu tố nào để giảm phạm vi quyền?

### Ca C — Chấm điểm và chức năng

Sau khi thêm nhiều hạn chế, exposure do systemd-analyze security báo thấp hơn. Nhưng ứng dụng không đọc được mô hình dữ liệu trong home và không tạo được kết nối IP mà công việc cần.

1. Điểm thấp hơn có đủ để nghiệm thu không?
2. Cần giữ lại loại bằng chứng nào?
3. Có nên xóa tất cả hạn chế ngay không?

### Ca D — CPU, bộ nhớ và task

Một unit có CPUQuota=50%, MemoryHigh=128M, MemoryMax=256M, TasksMax=32. Nó có nhiều worker/luồng.

1. Mỗi worker có riêng 50% một CPU không?
2. MemoryCurrent=160M có tự chứng minh MemoryHigh bị bỏ qua không?
3. Có thể coi MemoryMax là lệnh tắt swap không?
4. TasksCurrent=30 còn đủ chỗ cho thêm 8 luồng trong giả định không có task thoát không?
5. Không thấy OOM ở một probe nhỏ có chứng minh đã kiểm thử việc ứng dụng chịu OOM an toàn không?

### Ca E — Hai góc nhìn tệp tạm

Probe báo tmp_write=true. Người quan sát ở host không thấy marker tại cùng đường dẫn /tmp. PrivateTmp=yes đã được áp dụng; probe còn sống và báo cáo đã ghép đúng PID.

1. Hai dữ kiện có mâu thuẫn không?
2. Có đủ kết luận tệp chưa từng được ghi ra storage không?
3. Nếu ứng dụng trao đổi marker với một service khác qua /tmp, cần xem điều gì?

### Ca F — Socket được tạo bị chặn

Probe không tạo được AF_INET sau RestrictAddressFamilies=AF_UNIX, nhưng vẫn tạo được AF_UNIX. Nó chưa thử socket được truyền vào và chưa đánh giá IPC tới service khác.

1. Đã có bằng chứng gì?
2. Có thể kết luận không còn mọi đường tác động mạng hay hệ thống khác không?
3. Cần ghi giới hạn kiểm chứng thế nào?

## 13. Hướng dẫn tự đối chiếu

Hãy trả lời trước khi đọc phần này.

### 13.1. Ca A

1. Không. Ngoại lệ namespace không thay quyền UID/GID và mode.
2. Cần thiết kế ownership/nhóm/ACL phù hợp với state và xác nhận quyền đường dẫn. Không mặc định phải cấp quyền rộng cho other.
3. Không. Nó mở phạm vi namespace mà vẫn không giải quyết đúng lớp DAC của thư mục đã nêu.

### 13.2. Ca B

1. Không.
2. Không. NoNewPrivileges chủ yếu ngăn có thêm đặc quyền qua exec theo cơ chế liên quan, không tự loại quyền hiện có.
3. Xem User/Group, nhóm bổ sung, capability, quyền dữ liệu và các khả năng thực thi/IPC mà ứng dụng thực sự cần.

### 13.3. Ca C

1. Chưa đủ. Ứng dụng đang không đáp ứng công việc đã yêu cầu.
2. Cần ghi cả thuộc tính, điểm/các mục đánh giá và các phép chức năng được phép/bị chặn. Một số điểm không thay chúng.
3. Không nên bỏ rộng mà chưa phân tích. Xác định nhu cầu thật về mô hình dữ liệu và IP, rồi điều chỉnh vị trí hoặc khả năng được cho phép cụ thể.

### 13.4. Ca D

1. Không. Các worker cùng chia ngân sách unit.
2. Không. MemoryHigh là ngưỡng kiểm soát có thể vượt trong các điều kiện liên quan.
3. Không. Swap có cấu hình/giới hạn riêng.
4. Không đủ cho cả 8 theo giả định; còn chỗ cho 2 task trước mức 32. Luồng cũng được tính.
5. Không. Probe chưa tiến gần giới hạn và không thử tình huống OOM.

### 13.5. Ca E

1. Không. Service và host có thể thấy các /tmp khác nhau.
2. Không. Đây là khác biệt đường nhìn, không phải tuyên bố dữ liệu chưa được ghi hoặc luôn chỉ ở RAM.
3. Xem hai bên có cùng góc nhìn hay không và có nên dùng một đường giao tiếp được thiết kế riêng thay vì phụ thuộc /tmp chung.

### 13.6. Ca F

1. Có bằng chứng việc tạo các họ socket được thử chịu hạn chế phù hợp trong môi trường đó.
2. Không. Chưa xét socket truyền vào, các họ/giao thức khác theo khả năng môi trường hoặc tác động gián tiếp qua IPC.
3. Ghi rõ chỉ kiểm chứng tạo AF_UNIX/AF_INET, không connect hoặc gửi gói, và chưa bao phủ các đường giao tiếp được nêu.

## 14. Mẫu bàn giao chính sách service

~~~text
Unit và phạm vi system/user:
Phiên bản kernel/systemd, môi trường host/container:
Chức năng cần giữ:
Các thao tác phải bị chặn:
User/Group, nhóm bổ sung:
Capability và NoNewPrivileges:
Mã/cấu hình/state và quyền DAC:
Chính sách góc nhìn hệ thống tệp:
Thiết bị/kernel/IPC/socket cần thiết:
Giới hạn CPU, bộ nhớ, swap và task:
Giới hạn cha/controller được xác nhận:
Kết quả verify:
Các mục security trước/sau và lý do ngoại lệ:
Kết quả phép thử được phép:
Kết quả phép thử bị chặn, errno và ngữ cảnh:
Kết quả start/stop/phục hồi:
Drop-in đã thay và cách hoàn tác:
Phạm vi chưa được kiểm chứng:
~~~

Một chính sách có thể bàn giao cần chỉ rõ cả khả năng đã giữ và khả năng đã thu hẹp. Việc kết hợp cấu hình với bằng chứng chức năng, danh tính và tài nguyên giúp tránh đánh giá service chỉ từ một số điểm hoặc một trạng thái active.
