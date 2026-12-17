# Giữ đường truy cập dự phòng khi thay đổi SSH hoặc tường lửa

## 1. Mục tiêu là còn khả năng quản trị sau thay đổi

Một cấu hình SSH hợp lệ về cú pháp vẫn có thể loại tài khoản quản trị khỏi quyền đăng nhập. Một rule firewall hợp lệ vẫn có thể chặn nguồn quản trị hoặc chỉ cho phép sai họ địa chỉ. Vì SSH thường chính là đường dùng để sửa cấu hình, lỗi này có thể lấy mất công cụ cần để sửa nó.

Giữ đường dự phòng nghĩa là chuẩn bị khả năng quan sát và phục hồi trước khi thay đổi, sau đó kiểm chứng một kết nối mới. Không phải cứ mở thêm một cửa sổ terminal là đã có đường độc lập.

### 1.1. Ba đường có vai trò khác nhau

| Thành phần | Giá trị | Giới hạn |
| --- | --- | --- |
| Phiên SSH cũ đã xác thực | Có thể sửa source hoặc xem log ngay khi phiên mới lỗi | Vẫn phụ thuộc TCP, mạng, tiến trình và quyền sudo; có thể mất bất cứ lúc nào |
| Transport SSH mới | Kiểm tra đường mạng và xác thực sau thay đổi | Nếu đi cùng hạ tầng thì chưa phải đường phục hồi độc lập |
| Console ngoài đường SSH | Truy cập khi SSH/firewall/mạng quản trị lỗi | Chỉ hữu ích nếu đã mở được, đăng nhập được và có quyền sửa |

Console có thể là console hypervisor, serial console, out-of-band management hoặc console của nhà cung cấp VM. Phải thử đến mức thực sự thao tác được, không chỉ thấy nút “Console” trong giao diện. Xác minh rằng console không phụ thuộc chính port, bastion, VPN hay identity provider đang bị thay đổi.

Một web console mở từ laptop qua cùng VPN có thể vẫn mất nếu VPN lỗi; một serial console có thể cần bật quyền từ trước. Dự phòng được đánh giá theo phụ thuộc thực tế.

### 1.2. Vì sao phiên cũ tạo cảm giác an toàn sai

Sau đổi policy SSH, phiên đã xác thực thường không lặp lại toàn bộ quá trình đăng nhập. Sau đổi firewall, kết nối đã được conntrack theo dõi có thể tiếp tục nhờ rule cho traffic established. Vì vậy:

~~~text
Phiên cũ còn gõ được
        ≠
Kết nối TCP mới được phép
        ≠
Xác thực mới thành công
        ≠
Có thể đăng nhập lại sau reboot
~~~

Ngược lại, đừng hứa phiên cũ luôn sống: flush ruleset, đổi route/interface, tác động service/session hoặc lỗi hệ thống có thể cắt nó. Giữ phiên cũ là một lớp hỗ trợ, không phải bảo đảm.

### 1.3. Không trộn nhiều miền lỗi trong một lần

Đổi `AllowUsers`, cổng SSH, firewall, NAT và key cùng lúc làm việc xác định nguyên nhân rất khó. Chia thành các thay đổi nhỏ:

1. Chuẩn bị và kiểm chứng đường thay thế.
2. Thay một nguồn có phạm vi rõ.
3. Xác minh từ kết nối mới.
4. Chốt trạng thái hoặc hoàn tác.
5. Chỉ sau đó chuyển sang bước tiếp theo.

Mỗi lần có mục tiêu, backup, cách áp dụng, tiêu chí thành công và thời hạn quay về. Người điều phối hoặc automation phải biết ai đang giữ quyền thay đổi; tránh hai người cùng sửa rule hoặc source trong cửa sổ kiểm tra.

## 2. Dữ kiện lab và điều kiện dừng

### 2.1. Môi trường mẫu

| Dữ kiện | Giá trị minh họa |
| --- | --- |
| Server Ubuntu | `192.0.2.20` |
| Client quản trị mà server nhìn thấy | `192.0.2.10` |
| User quản trị | `labadmin`, đã thử sudo và đăng nhập mới thành công |
| SSH endpoint hiện tại | TCP 22, không đổi trong ca chính |
| Console | Đã mở và thử đăng nhập bằng đường độc lập |
| Quản lý firewall của nhánh UFW | UFW duy nhất quản lý các rule liên quan; trạng thái active |
| Tệp SSH của nhánh thực hành | `/etc/ssh/sshd_config.d/40-lab-policy.conf` là tệp thường đã tồn tại |
| Thay đổi SSH thử nghiệm | `LogLevel INFO` thành `LogLevel VERBOSE` tại global đã biết hiệu lực |

Các IP là địa chỉ dùng cho tài liệu. Thay bằng dữ kiện thật; không dùng nguyên IP này để tìm máy trên Internet. Nhánh UFW và nhánh SSH được luyện riêng, không cộng dồn trong một ca.

Nhánh SSH giả định `ssh.service` đang active, hỗ trợ reload, đọc `/etc/ssh/sshd_config` không có tham số `-f`/`-o` khác, và không thay port, socket, host key, PAM, tài khoản hay xác thực. Chọn thay đổi nhỏ để tập quy trình phục hồi mà không cố ý khóa tài khoản.

Nếu tệp do cloud-init, Ansible hoặc template khác sinh, xác định source sở hữu trước. Không áp dụng lab chép tệp trực tiếp vào một đối tượng đang được công cụ khác quản lý.

### 2.2. Dừng trước thay đổi khi thiếu điều kiện

Không thực hiện bước có khả năng làm mất đường duy nhất nếu:

- Console chưa được thử hoặc không có quyền sửa từ đó.
- Không biết nguồn IP thật sau NAT/bastion, cổng SSH hoặc interface liên quan.
- Không biết service/socket nào giữ listener.
- Baseline đã lỗi, backup chưa đọc được hoặc rollback chưa chạy được.
- Có người/công cụ khác đang sửa cùng nguồn.
- Thời hạn rollback quá ngắn để thực hiện xác thực/MFA và kiểm tra cần thiết.

Trong một máy production không có console, cần có kế hoạch dự phòng phù hợp được chủ hệ thống xác nhận trước; một timer tự viết không tự biến mọi thay đổi thành an toàn. Ở bài lab, thiếu console là lý do chuyển sang VM có khả năng phục hồi rồi mới luyện.

## 3. Ghi hiện trạng trước khi đụng vào đường quản trị

### 3.1. Ghi đúng kết nối mà server nhìn thấy

Trong phiên SSH hiện tại:

~~~bash
printf 'SSH_CONNECTION=%s\n' "$SSH_CONNECTION"
whoami
hostname
ip -brief address
ip route
sudo ss -ltnp
~~~

`SSH_CONNECTION` thường có bốn trường: IP client, cổng client, IP server và cổng server của kết nối đó. Địa chỉ nguồn có thể là NAT hoặc bastion, không phải IP laptop hiển thị trên Wi-Fi.

Không dùng `eval` để biến chuỗi thông tin kết nối thành lệnh. Ghi các giá trị cần thiết vào kế hoạch, rồi đối chiếu bằng log và inventory. Nếu đang ở console, biến có thể rỗng; đó không phải lỗi SSH.

Nếu quản trị còn qua IPv6, ghi cả địa chỉ IPv6, route và source thực. Một hostname có bản ghi A và AAAA có thể làm client đi đường khác giữa hai lần thử.

### 3.2. Đọc unit và nguồn SSH

~~~bash
systemctl status ssh.service ssh.socket --no-pager
systemctl cat ssh.service ssh.socket
systemctl show ssh.service \
    --property=ExecStart \
    --property=ExecReload \
    --property=CanReload
sudo /usr/sbin/sshd -t -f /etc/ssh/sshd_config
sudo /usr/sbin/sshd -T -f /etc/ssh/sshd_config \
    -C user=labadmin,addr=192.0.2.10,host=client.lab.example.test,laddr=192.0.2.20,lport=22
~~~

`sshd -t` kiểm tra cấu hình và sự hợp lý của key trong chức năng của công cụ. `-T -C` tính cấu hình cho ngữ cảnh được đưa vào; nó không chứng minh firewall, PAM, key của user hoặc transport mới đã hoạt động. `host` là tên nguồn client trong ngữ cảnh daemon, không phải hostname server.

Nếu service dùng source khác, những lệnh trên phải đổi theo cách khởi động thật. Không đọc một file mặc định rồi coi là đã kiểm tra daemon khác.

Cơ chế `-t`, `-T`, `-C` và đọc lại cấu hình của daemon được mô tả trong [sshd(8)](https://man.openbsd.org/sshd). Đối chiếu manual cài trên Ubuntu vì trang latest có thể có tùy chọn mới hơn.

### 3.3. Ghi cả firewall local và lớp ngoài máy

Trên nhánh UFW:

~~~bash
sudo ufw status verbose
sudo ufw status numbered
sudo ufw show added
~~~

Ghi thêm security group, network ACL, NAT, load balancer, VPN hoặc firewall ngoài máy nếu chúng nằm trên đường quản trị. UFW báo allow không thể mở một security group đang deny. Một firewall ngoài máy được đổi thành chặn cũng không thể được sửa chỉ bằng rollback local.

Đừng suy rằng UFW là owner chỉ vì lệnh tồn tại. Docker, orchestration, nftables, iptables và công cụ bảo mật có thể tạo thêm chain/rule. Cần biết ai quản lý, backend nào và luồng packet thực tế trước khi chọn cách phục hồi.

### 3.4. Manifest nguồn cần hoàn tác

Một kế hoạch ghi từng nguồn, không chỉ tên lệnh:

| Nguồn | Phải biết trước |
| --- | --- |
| Tệp SSH hiện có | Backup đúng đối tượng, owner/mode, vị trí nằm trong Include |
| Snippet SSH mới | Khi rollback phải đưa ra khỏi luồng Include thế nào |
| Unit/drop-in/socket | Source lâu dài, generator, cách áp dụng theo phiên bản |
| Firewall host | Rule sở hữu, thứ tự, họ địa chỉ, state runtime và source khởi động |
| Cloud firewall/NAT | API/UI, quyền, người giữ đường quản trị độc lập |
| Key/tài khoản/PAM | Nguồn quản lý và cách phục hồi riêng nếu nằm trong thay đổi |

Không sao chép private key vào ticket để làm “backup cấu hình”. Bài chỉ cần policy SSH; backup bí mật nếu cần phải dùng cơ chế bảo vệ phù hợp.

## 4. Một quy trình có điểm chốt rõ ràng

~~~text
Baseline tốt + console đã thử
           |
           v
Backup + rollback đã kiểm tra
           |
           v
Kích hoạt lịch phục hồi, xác minh deadline
           |
           v
Sửa một ứng viên -> validate -> áp dụng
           |
           v
Transport mới + quyền quản trị + log/runtime
      /                                \
  Chưa đạt                            Đạt
     |                                 |
Phục hồi, thử lại            Hủy lịch, xác minh không có race
     |                                 |
     +----------- ghi kết quả ---------+
~~~

Không hủy lịch ngay khi một lệnh reload trả 0. Không kéo dài deadline bằng cách xóa lịch cũ rồi quên tạo lịch mới. Nếu thời gian còn lại không đủ, ưu tiên phục hồi baseline và bắt đầu một lượt mới có đầy đủ chuẩn bị.

### 4.1. Chốt tiêu chí trước khi đổi

Một ca SSH có thể yêu cầu:

- Kết nối TCP mới từ nguồn quản trị thật tới endpoint dự kiến.
- Host key đúng.
- User quản trị xác thực bằng phương thức bắt buộc.
- Có shell hoặc command/subsystem được cấp.
- Thao tác sudo cần cho phục hồi còn hoạt động.
- Các user/nguồn chịu Match nhận đúng policy.
- Listener, journal và source trên đĩa nhất quán với mục tiêu.

Với firewall, thêm ca từ nguồn được phép và ca từ nguồn không được phép khi có môi trường kiểm chứng an toàn. Kiểm tra bị từ chối không được làm bằng cách chặn tài khoản/đường duy nhất của người thực hiện.

### 4.2. Phiên mới phải thật sự là transport mới

Từ client, terminal khác:

~~~bash
ssh -o ControlMaster=no \
    -o ControlPath=none \
    -o ConnectTimeout=10 \
    -p 22 labadmin@192.0.2.20
~~~

Giữ đúng key, bastion, VPN và MFA của môi trường. Không dùng `StrictHostKeyChecking=no`, không xóa `known_hosts` để bỏ qua cảnh báo. Nếu dùng alias client, có thể giữ alias và các tùy chọn cần thiết thay vì thay bằng một đường tắt không đại diện cho quản trị thật.

Một shell mới trên master connection cũ không kiểm tra đầy đủ quá trình xác thực và TCP mới. Tắt multiplexing trong phép thử giúp tránh nhầm lẫn này.

Trong phiên mới, ghi:

~~~bash
whoami
hostname
printf 'SSH_CONNECTION=%s\n' "$SSH_CONNECTION"
sudo -v
~~~

Chọn thao tác sudo đúng chính sách và quyền của lab; không kết luận “đủ quyền phục hồi” chỉ vì user vào được shell. Giữ phiên cũ và console trong khi xác minh.


## 5. Lab A: phục hồi một thay đổi policy SSH bằng systemd timer

Ví dụ này chỉ dành cho các giả định ở mục 2: một tệp policy thường có sẵn, service active/reload được, không đổi endpoint hay unit. Không dùng nguyên script này để rollback một đợt đổi firewall, PAM, tài khoản, port hoặc socket.

### 5.1. Backup trước, nằm ngoài Include

Chạy từng lệnh trên server Ubuntu, dừng nếu có lỗi. Đường `/root/access-change-lab` phải chưa tồn tại; không tái sử dụng một backup không rõ nguồn:

~~~bash
sudo test ! -e /root/access-change-lab
sudo install -d -m 0700 /root/access-change-lab

sudo test -f /etc/ssh/sshd_config.d/40-lab-policy.conf
sudo cp -a -- \
    /etc/ssh/sshd_config.d/40-lab-policy.conf \
    /root/access-change-lab/40-lab-policy.conf.before

sudo cmp -- \
    /etc/ssh/sshd_config.d/40-lab-policy.conf \
    /root/access-change-lab/40-lab-policy.conf.before

sudo stat -c '%a %U:%G %n' \
    /etc/ssh/sshd_config.d/40-lab-policy.conf
~~~

Backup ở ngoài wildcard Include. Một bản sao `backup.conf` để ngay trong `sshd_config.d` có thể vẫn được đọc, nên không phải cách giữ nguồn cũ tách khỏi ứng viên.

Nếu tệp là symlink hoặc có metadata/cơ chế quản lý đặc biệt, dừng và điều chỉnh theo nguồn sở hữu. Lệnh `test -f` một mình không phân biệt mọi trường hợp symlink; kiểm tra đối tượng thật trước khi dùng ca lab.

### 5.2. Script phục hồi không phụ thuộc biến shell đang mở

Tạo bằng `sudoedit /root/access-change-lab/rollback-sshd.sh` với nội dung:

~~~sh
#!/bin/sh
set -eu

PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH

exec >>/root/access-change-lab/rollback.log 2>&1

printf 'ROLLBACK_START '
date -Is

cp -a -- \
    /root/access-change-lab/40-lab-policy.conf.before \
    /etc/ssh/sshd_config.d/40-lab-policy.conf

/usr/sbin/sshd -t -f /etc/ssh/sshd_config
systemctl reload ssh.service
systemctl is-active --quiet ssh.service

printf 'ROLLBACK_END '
date -Is
~~~

Kiểm tra quyền và cú pháp script:

~~~bash
sudo chown root:root /root/access-change-lab/rollback-sshd.sh
sudo chmod 0700 /root/access-change-lab/rollback-sshd.sh
sudo sh -n /root/access-change-lab/rollback-sshd.sh
~~~

Script không hỏi mật khẩu, không cần biến của phiên SSH cũ và không tải tài nguyên qua mạng. Nó dừng nếu copy, validate hoặc reload lỗi. Không có fallback restart tự động; nếu source phục hồi vẫn lỗi, cần dùng console để tìm nguồn khác thay vì làm phạm vi tác động lớn hơn.

`sh -n` chỉ kiểm tra cú pháp shell. Nó không chứng minh backup đúng, đường file đúng, sshd validate được hay unit reload được. Cần thử thực thi khi source còn baseline tốt.

### 5.3. Diễn tập trong ngữ cảnh systemd trước khi đổi

Khi chưa sửa tệp và đã có console, chạy rehearsal dưới system manager:

~~~bash
sudo systemd-run \
    --unit=access-rollback-rehearsal \
    --property=Type=oneshot \
    --wait \
    /root/access-change-lab/rollback-sshd.sh
~~~

Tên unit phải riêng cho lượt lab, không trùng công việc đang tồn tại. Đọc mã thoát, log và thử một transport mới sau rehearsal. Lần chạy này phục hồi đúng bản giống baseline rồi reload; đó vẫn là thao tác thật, không phải dry-run.

~~~bash
sudo journalctl -b -u access-rollback-rehearsal.service --no-pager
sudo cat /root/access-change-lab/rollback.log
sudo /usr/sbin/sshd -t -f /etc/ssh/sshd_config
~~~

Nếu rehearsal không đạt, dừng. Không hẹn một script chưa chạy được với hy vọng nó sẽ có quyền khác khi mất SSH.

Một bài diễn tập timer riêng có thể hẹn cùng script khi baseline chưa đổi, chờ nó chạy và đọc kết quả. Dùng unit khác cho rehearsal, không dùng cùng tên/backup cho nhiều lượt chồng nhau. Cần xác minh cả cơ chế lập lịch lẫn nội dung phục hồi theo yêu cầu vận hành.

### 5.4. Hẹn lịch phục hồi bằng system manager

Sau rehearsal thành công, chuẩn bị deadline đủ cho thao tác, MFA và kiểm tra; ví dụ 10 phút trong VM lab:

~~~bash
sudo systemd-run \
    --unit=access-rollback-lab \
    --on-active=10m \
    --timer-property=AccuracySec=1s \
    --property=Type=oneshot \
    /root/access-change-lab/rollback-sshd.sh
~~~

Đây là timer ở system manager vì dùng sudo và không dùng `--user`. Service được chạy tách khỏi shell tương tác; việc logout phiên SSH không giống việc hủy timer. Đặc tính transient service/timer được mô tả tại [systemd-run](https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html).

Ngay sau đó kiểm tra:

~~~bash
systemctl status access-rollback-lab.timer --no-pager
systemctl list-timers --all access-rollback-lab.timer
systemctl cat access-rollback-lab.service
~~~

Xác nhận timer active/waiting, deadline tương lai, đúng command/backup và ngữ cảnh root. Một dòng “Running as unit” chưa chứng minh hành động phục hồi sau này sẽ thành công. Ghi tên timer/service, thời điểm hẹn và deadline vào phiếu thay đổi.

Giới hạn phải biết:

- Transient timer như ví dụ không phải cơ chế phục hồi bền vững qua reboot; không reboot trong cửa sổ này.
- Host tắt, system manager lỗi, filesystem không ghi được hoặc backup hỏng có thể làm rollback thất bại.
- `AccuracySec=1s` không phải lời hứa thời gian tuyệt đối chính xác; còn phụ thuộc scheduler và trạng thái máy.
- Timer monotonic có hành vi riêng khi suspend; không thử trên máy có thể ngủ mà không tính trường hợp đó.
- Timer không tự kiểm tra ứng dụng hay quyết định thành công; nó chạy nếu chưa được hủy.
- Không xóa script/backup khi lịch vẫn còn có thể kích hoạt.

Cách tính `OnActiveSec` và cửa sổ chính xác được giải thích trong [systemd.timer](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html). Không coi một alarm trên laptop là thay thế cho một cơ chế thực thi trên server.

### 5.5. Sửa ứng viên, validate rồi mới reload

Mở đúng tệp:

~~~bash
sudoedit /etc/ssh/sshd_config.d/40-lab-policy.conf
~~~

Đổi đúng dòng global đã xác nhận hiệu lực:

~~~sshdconfig
LogLevel VERBOSE
~~~

Không thêm một directive trùng ở cuối file rồi mặc định “dòng cuối thắng”. Include/Match và giá trị gặp trước có thể quyết định kết quả khác.

Đọc diff và validate:

~~~bash
sudo diff -u -- \
    /root/access-change-lab/40-lab-policy.conf.before \
    /etc/ssh/sshd_config.d/40-lab-policy.conf

sudo /usr/sbin/sshd -t -f /etc/ssh/sshd_config

sudo /usr/sbin/sshd -T -f /etc/ssh/sshd_config \
    -C user=labadmin,addr=192.0.2.10,host=client.lab.example.test,laddr=192.0.2.20,lport=22
~~~

`diff` có mã 1 khi có khác biệt là bình thường; xác minh chỉ đổi giá trị dự kiến. Nếu `-t` lỗi, phục hồi ngay; không cần đợi timer. Nếu thời gian còn ít, trở về baseline thay vì áp dụng vội.

Sau validation đạt và không có ai sửa source kể từ lần kiểm tra cuối:

~~~bash
sudo systemctl reload ssh.service
systemctl status ssh.service ssh.socket --no-pager
sudo journalctl -b -u ssh.service --since "5 minutes ago" --no-pager
sudo ss -ltnp 'sport = :22'
~~~

Chỉ dùng reload đúng ca đã biết unit hỗ trợ. `systemctl daemon-reload` nạp định nghĩa unit cho systemd, không thay yêu cầu ứng dụng đọc lại policy SSH. Không dùng `reload-or-restart` như một cách bảo đảm chỉ reload.

### 5.6. Xác minh rồi hủy lịch, không bỏ qua race

Mở transport mới từ client thật như mục 4.2. Kiểm tra user, source, quyền cần thiết và log đúng thời điểm. `sshd -T` sau reload vẫn là phép tính từ source trên đĩa, không phải dump bộ nhớ daemon; cần ghép với bằng chứng nạp và kết nối mới.

Khi mọi tiêu chí đạt và vẫn còn khoảng thời gian rõ ràng trước deadline, hủy timer:

~~~bash
sudo systemctl stop access-rollback-lab.timer
systemctl status access-rollback-lab.timer --no-pager
systemctl list-timers --all access-rollback-lab.timer
sudo journalctl -b -u access-rollback-lab.service --no-pager
sudo cat /root/access-change-lab/rollback.log
~~~

Dừng timer không tự dừng service đã được kích hoạt hoặc một job đã bắt đầu. Nếu rollback vừa chạy, source có thể đã quay lại `INFO` trước hoặc trong lúc bạn chốt thay đổi. Đọc log theo thời điểm, diff/source và trạng thái service; không chỉ nhìn timer inactive.

Nếu rollback đã bắt đầu, để thao tác phục hồi kết thúc và kiểm chứng kết quả. Không kill giữa lúc copy/validate/reload chỉ để giữ ứng viên. Muốn giữ `VERBOSE` sau đó, bắt đầu một lượt mới có baseline/backup/deadline rõ ràng.

Sau hủy, xác minh lại source còn đúng giá trị đã chốt và thử một transport mới nếu có bất kỳ nghi ngờ race. Không xóa log/backup ngay; giữ theo chính sách lưu dấu vết. Khi unit transient đã được giải phóng, “unit not found” một mình cũng không chứng minh chưa từng chạy: cần journal và source thực tế.

### 5.7. Nếu cần rollback ngay

Từ phiên cũ còn hoạt động hoặc console:

~~~bash
sudo /root/access-change-lab/rollback-sshd.sh
~~~

Không chạy đồng thời với timer đang thực thi. Đầu tiên xác định trạng thái timer/service, dừng kích hoạt tương lai nếu phù hợp rồi thực hiện một lần phục hồi có kiểm soát. Nếu script báo lỗi, giữ log và chuyển sang chẩn đoán console.

Sau phục hồi: validate lại toàn bộ source, xem unit/listener/log và thử transport mới. Ca lab không đổi tài khoản/PAM/firewall, nên nếu lỗi ở các lớp đó thì script này không đủ.

## 6. Lab B: thu hẹp nguồn SSH trong UFW mà vẫn có đường quay về

Nhánh này độc lập với lab A. Không đổi SSH policy hoặc endpoint cùng lúc. UFW đã active và là công cụ sở hữu các rule liên quan; không bật UFW lần đầu giữa ca này.

### 6.1. Baseline cụ thể và phạm vi duy nhất

Giả định rule cũ, đã được đối chiếu bằng `ufw show added`, là:

~~~bash
sudo ufw allow in proto tcp \
    from 192.0.2.0/24 to 192.0.2.20 port 22 \
    comment 'lab-old-admin-subnet'
~~~

Đây là cách biểu đạt rule baseline, không phải lệnh phải thêm vào mọi máy. Rule cũ cho phép subnet quản trị; mục tiêu thu hẹp về client `192.0.2.10/32`. Lab không có deny/reject khác chặn trước đường đó, không đổi before/after rules, default policy, interface, route, IPv6 hay firewall ngoài máy.

Nếu các giả định không đúng, dừng và lập kế hoạch theo ruleset thực tế. Một allow thêm vào không vượt mọi drop ở chain/hook khác.

### 6.2. Thêm đường mới trong khi đường cũ còn nguyên

Xem trước:

~~~bash
sudo ufw --dry-run allow in proto tcp \
    from 192.0.2.10 to 192.0.2.20 port 22 \
    comment 'lab-new-admin-host'
~~~

Đọc kết quả, rồi mới thêm:

~~~bash
sudo ufw allow in proto tcp \
    from 192.0.2.10 to 192.0.2.20 port 22 \
    comment 'lab-new-admin-host'

sudo ufw status numbered
sudo ufw show added
~~~

UFW áp dụng rule thay đổi khi đang active; không cần `ufw reload` như bước bắt buộc sau mỗi lệnh add. `--dry-run` chỉ hiển thị thay đổi dự kiến, không mô phỏng đầy đủ khả năng truy cập hay tự hẹn hoàn tác. Ubuntu mô tả cú pháp allow theo nguồn và dry-run trong [Firewall](https://ubuntu.com/server/docs/how-to/security/firewalls/).

Mở transport mới từ `192.0.2.10`. Khi rule cũ vẫn cho cả subnet, lần thành công này xác minh đường vẫn hoạt động nhưng chưa chứng minh rule hẹp đủ một mình. Kết luận đó cần lần thử sau khi rule cũ được bỏ dưới bảo vệ của console/rollback.

### 6.3. Phục hồi tối thiểu khác với restore toàn bộ ruleset

Với thay đổi duy nhất là bỏ rule subnet cũ, một hành động phục hồi tối thiểu là thêm lại chính rule cũ. Nó trả đường quản trị về phạm vi baseline và giữ rule host mới; không khẳng định đã khôi phục byte-for-byte mọi config.

Tạo script riêng trong thư mục root riêng của ca UFW, đã kiểm tra không trùng dữ liệu cũ, chẳng hạn `/root/access-ufw-lab/restore-admin-rule.sh`:

~~~sh
#!/bin/sh
set -eu

PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH

exec >>/root/access-ufw-lab/rollback.log 2>&1

printf 'UFW_RECOVERY_START '
date -Is

/usr/sbin/ufw allow in proto tcp \
    from 192.0.2.0/24 to 192.0.2.20 port 22 \
    comment 'lab-old-admin-subnet'

/usr/sbin/ufw status verbose

printf 'UFW_RECOVERY_END '
date -Is
~~~

Thư mục phải root-owned, mode 0700; script root-owned/mode 0700. Chạy `sh -n` rồi rehearsal trong ngữ cảnh root/systemd khi rule cũ còn hiện diện. Xác nhận không có rule trùng ngoài ý định và transport mới vẫn thành công.

Script này không reload SSH, không tắt UFW và không mở `Anywhere`. Nó cũng không chữa route, cloud ACL, deny ở trước hoặc file UFW khác đã bị sửa. Nếu thay đổi lớn hơn một rule, cần rollback theo toàn bộ change set và công cụ sở hữu, không mở rộng script bằng các lệnh đoán.

### 6.4. Hẹn phục hồi trước khi bỏ rule cũ

Sau rehearsal, hẹn script với unit riêng:

~~~bash
sudo systemd-run \
    --unit=access-ufw-rollback-lab \
    --on-active=10m \
    --timer-property=AccuracySec=1s \
    --property=Type=oneshot \
    /root/access-ufw-lab/restore-admin-rule.sh

systemctl status access-ufw-rollback-lab.timer --no-pager
systemctl list-timers --all access-ufw-rollback-lab.timer
systemctl cat access-ufw-rollback-lab.service
~~~

Áp dụng cùng yêu cầu về root context, deadline, kiểm tra unit không trùng, giới hạn qua reboot và race như lab A. Đừng coi chỉ việc tạo timer là đã có bằng chứng phục hồi thành công.

Khi console vẫn sẵn, rule host mới đã được thêm và timer được xác nhận chờ, bỏ đúng rule cũ bằng đặc tả:

~~~bash
sudo ufw delete allow in proto tcp \
    from 192.0.2.0/24 to 192.0.2.20 port 22 \
    comment 'lab-old-admin-subnet'
~~~

Đối chiếu cú pháp/rule thật của bản UFW đang cài. Nếu dùng số thứ tự thay vì đặc tả, đọc lại `ufw status numbered` ngay trước mỗi lần xóa vì số có thể dịch chuyển. Không dùng một số rule ghi từ trước nhiều thao tác.

### 6.5. Thử sau khi thu hẹp, rồi mới chốt

Đọc lại rule và mở transport mới từ source thật `192.0.2.10`. Giữ phiên cũ và console. Nếu có một client lab khác trong subnet cũ, có thể thử xác nhận bị chặn theo mục tiêu, với điều kiện không dùng nó làm đường phục hồi duy nhất.

Nếu chưa đạt, chạy phục hồi tối thiểu từ console hoặc chờ timer theo kế hoạch, rồi xác minh lại. Không vô hiệu hóa cả firewall để giải quyết một rule.

Nếu đạt, hủy `access-ufw-rollback-lab.timer` với kiểm tra race như mục 5.6. Đọc journal, file log và ruleset thực: nếu script đã chạy, rule subnet có thể đã được thêm lại, khiến một lần login thành công không còn chứng minh policy hẹp đang giữ.

Nếu quyết định rollback về toàn bộ baseline, sau khi rule subnet đã phục hồi và đường truy cập được thử, có thể bỏ rule host mới theo đúng đặc tả của nó. Đó là bước dọn riêng có kiểm chứng; script phục hồi tối thiểu không tự làm bước này.


## 7. Chuyển cổng SSH hoặc đường mạng: làm theo giai đoạn

Ca chính giữ port 22. Nếu cần chuyển endpoint, đó là change set khác vì có listener, firewall, NAT và client cùng tham gia.

### 7.1. Giữ cũ, thêm mới, thử mới, rồi gỡ cũ

Một trình tự có thể dùng khi môi trường hỗ trợ song song:

1. Ghi endpoint cũ, nguồn quản trị thật và owner của listener.
2. Chuẩn bị cho endpoint mới ở firewall host và các lớp ngoài máy.
3. Cấu hình listener mới đồng thời giữ endpoint cũ theo cơ chế của bản cài.
4. Validate source và áp dụng đúng service/socket.
5. Quan sát `ss`, log và kết nối mới từ client thật tới port mới.
6. Xác nhận host key, user, MFA và quyền quản trị ở port mới.
7. Hẹn rollback riêng cho bước gỡ endpoint cũ.
8. Gỡ đường cũ, thử lại từ đầu và cập nhật inventory/client/monitoring.

Không gỡ port cũ trước khi chứng minh port mới hoạt động. Chạy test từ chính server bằng `ssh localhost` chỉ kiểm tra một nhánh local, không đi qua firewall/NAT/security group giống client quản trị.

Port khác 22 vẫn cần key/MFA/policy đúng; đổi số cổng không thay thế xác thực. Cũng phải phân biệt port công bố bên ngoài với port local nếu NAT ánh xạ khác nhau.

### 7.2. Socket activation làm endpoint cần kiểm tra riêng

Trên một số phiên bản/gói Ubuntu, systemd socket giữ listener và generator hoặc drop-in quyết định địa chỉ/cổng. Reload daemon một mình không chứng minh listener đã được tạo lại.

Đọc unit, drop-in, generator và tài liệu đúng phiên bản. Không sửa file sinh trong `/run` làm source lâu dài. Không tự chuyển từ socket activation sang service thường chỉ để một lệnh restart dễ chạy.

Ubuntu mô tả các thay đổi socket activation từ 22.10 và generator của 24.04 tại [SSHd now uses socket-based activation](https://discourse.ubuntu.com/t/sshd-now-uses-socket-based-activation-ubuntu-22-10-and-later/30189/1). Thông tin này là lý do phải đọc trạng thái thực, không phải một công thức restart chung cho mọi máy.

### 7.3. Những phụ thuộc hay bị bỏ quên

| Phụ thuộc | Nguy cơ khi chỉ sửa port local |
| --- | --- |
| Security group/cloud ACL | Endpoint mới không tới được máy |
| NAT/load balancer | Cổng ngoài vẫn ánh xạ về listener cũ |
| DNS A/AAAA | Client dùng họ địa chỉ chưa mở hoặc tên trỏ sai máy |
| Bastion/ProxyJump | `PermitOpen` hoặc egress chỉ cho port cũ |
| Monitoring/config management | Báo lỗi hoặc ghi đè source trở lại |
| Client config | Alias vẫn gọi cổng cũ, key hoặc host key entry khác |
| Listener owner | Systemd socket vẫn giữ cổng cũ dù daemon policy mới |
| Đường về | Source đến được nhưng route trả lời sai |

Với đường quản trị mới qua VPN, bastion hoặc interface khác, thử bằng một transport riêng từ phía đó. Nếu cả hai đường cùng phụ thuộc một VPN hoặc cùng firewall đang sửa, ghi rằng chúng chưa độc lập.

## 8. Chọn cơ chế rollback khớp công cụ sở hữu

### 8.1. UFW, nftables và iptables không phải một giao diện duy nhất

UFW có source và logic riêng. Nftables/iptables có thể do runtime khác quản lý. Trên máy có container, xóa hoặc restore toàn bộ ruleset có thể ảnh hưởng cả NAT, forwarding và dịch vụ ngoài SSH.

Không trộn một bản restore iptables với UFW active chỉ vì thấy cả hai lệnh tồn tại. Xác định owner và backend trước, dùng workflow của owner để thay/khôi phục nguồn. Một bản chụp runtime là bằng chứng hữu ích nhưng chưa chắc là source dùng sau boot.

Với nftables tự quản lý, có thể kiểm tra cú pháp/validity của candidate bằng `nft -c -f` theo phiên bản. Khả năng kiểm tra và batch/transaction giúp tránh một số lỗi áp dụng, nhưng một ruleset hợp lệ hoặc áp dụng nguyên tử vẫn có thể chặn SSH một cách nguyên tử. Nó không tự hoàn tác vì bạn mất quyền đăng nhập. Xem [nft manual, check mode](https://netfilter.org/projects/nftables/manpage.html).

Không dùng `nft flush ruleset`, `iptables -F` hoặc `ufw reset` làm thao tác sửa mặc định khi khóa SSH. Các lệnh rộng có thể mở dịch vụ ngoài ý định, xóa rule của owner khác hoặc làm trạng thái runtime khác source trên đĩa.

### 8.2. Công cụ có xác nhận theo timeout

Một môi trường quản lý iptables trực tiếp có thể có `iptables-apply`: áp dụng candidate rồi hỏi xác nhận; không xác nhận trước timeout thì hoàn tác ruleset trước. Nhánh IPv6 dùng công cụ tương ứng theo bản cài. Hành vi được mô tả tại [iptables-apply(8)](https://manpages.debian.org/bookworm/iptables/iptables-apply.8.en.html).

Điểm phải giữ: phiên cũ có thể còn hoạt động trong khi kết nối mới bị chặn. Không xác nhận chỉ vì prompt còn nhận phím; dùng transport mới và tiêu chí đã định trước khi chấp nhận candidate. Công cụ đó cũng không tự phục hồi cloud ACL, route, SSH policy, PAM hoặc key.

Không áp dụng công cụ này vào máy đang do UFW/container runtime sở hữu ruleset nếu chưa có thiết kế tích hợp. Bài dùng timer có phạm vi hẹp để minh họa nguyên tắc; lựa chọn vận hành phụ thuộc công cụ quản lý thật.

### 8.3. Snapshot VM không thay thế đường phục hồi tức thời

Snapshot có thể hữu ích trong lab khi đã hiểu tính nhất quán dữ liệu và cách revert. Tuy nhiên, revert có thể quay lùi dữ liệu, thời gian, key hoặc trạng thái dịch vụ khác; nó không giống hoàn tác một rule.

Một snapshot không được thử khôi phục và không có quyền dùng qua console/API chưa phải kế hoạch hoàn tác đầy đủ. Với production, cần chủ hệ thống xác nhận tác động dữ liệu và phụ thuộc ngoài VM. Bài không yêu cầu revert snapshot để sửa một tệp SSH.

## 9. Khi kết nối mới thất bại

### 9.1. Còn phiên cũ hoạt động

Giữ phiên đó, không logout hoặc restart để thử. Ghi thời điểm và lỗi client, rồi kiểm tra theo thứ tự:

1. Đúng hostname/IP/port, họ địa chỉ và bastion chưa?
2. Listener có tồn tại trên endpoint đó không?
3. Firewall host và lớp ngoài cho source mới chưa?
4. Host key có đúng không?
5. Đã vào giai đoạn xác thực chưa; user/key/MFA/PAM có bị từ chối không?
6. Source/config đúng mục tiêu, timer còn bao lâu và rollback đã chạy chưa?

Một timeout có thể do nhiều lớp drop/route; connection refused có thể do không có listener hoặc một thiết bị chủ động reject. Permission denied thường cho thấy đã tới lớp SSH authentication, nhưng vẫn cần log để biết nguyên nhân. Không suy từ một câu client rằng chắc chắn chỉ firewall hoặc chỉ key.

Xem server:

~~~bash
sudo ss -ltnp
systemctl status ssh.service ssh.socket --no-pager
sudo journalctl -b -u ssh.service -u ssh.socket --since "10 minutes ago" --no-pager
sudo ufw status verbose
~~~

Chỉ chạy nhánh UFW khi nó là công cụ đang dùng. Không kéo dài thời gian chẩn đoán vô hạn; tới ngưỡng đã định thì rollback và phân tích trên baseline.

### 9.2. Mất SSH, console vẫn dùng được

Vào console đã thử, xác nhận đúng VM/host rồi:

- Ghi trạng thái và log tối thiểu trước khi sửa.
- Xác định timer/service phục hồi đã chờ, chạy hay lỗi.
- Phục hồi nguồn tối thiểu theo manifest.
- Validate source SSH trước khi reload/start.
- Đưa đúng service/socket/listener về trạng thái đã biết.
- Phục hồi đường firewall theo owner, không vô hiệu hóa mọi bảo vệ.
- Thử transport mới từ client thật, giữ console cho đến khi hoàn tất.

Nếu service inactive, reload không phải thao tác chữa chung. Sau source hợp lệ, khôi phục/start theo mô hình service/socket của máy. Một listener socket hoạt động cũng chưa chứng minh daemon sẽ được kích hoạt và xác thực thành công.

Không reboot để “làm sạch” trước khi source trên đĩa hợp lệ. Reboot có thể mất runtime tốt còn sót lại, xóa transient timer và áp dụng source đang sai.

### 9.3. Mất cả SSH lẫn console

Dùng quy trình cứu hộ của nhà cung cấp/hypervisor: quyền truy cập management plane, rescue environment hoặc hỗ trợ vận hành đã được lập trước. Nếu không có quyền đó, chuyển người có quyền với bằng chứng và change log; không thể sửa một server không còn đường điều khiển bằng một lệnh SSH giả định.

Đây là lý do chuẩn bị trước là phần chính của bài. Một phiên terminal bổ sung không bù cho việc chưa thiết lập quyền console hoặc không có người giữ management plane.

### 9.4. Sau phục hồi

Xác minh cả source lâu dài và runtime. Nếu thao tác từ console chỉ sửa runtime, công cụ quản lý cấu hình hoặc lần boot sau có thể ghi đè. Cập nhật source chuẩn, ghi nguyên nhân và thử lại theo lượt thay đổi mới.

Một sự cố không kết thúc chỉ vì lần login đầu đã được. Cần biết policy cuối là gì, timer còn có thể chạy không, rule tạm nào còn tồn tại và ai giữ trách nhiệm dọn.

## 10. Những lỗi dự phòng thường gặp

| Lỗi | Vì sao không đủ | Điều cần làm |
| --- | --- | --- |
| Mở hai tab cùng ControlMaster | Cùng transport cũ, không kiểm tra TCP/xác thực mới | Tạo transport riêng |
| Giữ tmux rồi coi là out-of-band | Tmux giữ process/session trong host, không tạo đường mạng mới | Console độc lập và kiểm tra reconnect |
| Đăng nhập console bằng cơ chế đang sửa | Có thể mất cùng phụ thuộc identity/network | Kiểm tra quyền và đường console thực |
| Chỉ sao lưu sshd_config chính | Snippet mới/sai vẫn được Include | Manifest toàn bộ tập nguồn |
| Backup nằm trong wildcard Include | Bản cũ có thể vẫn là cấu hình đang đọc | Đưa backup ra ngoài luồng Include |
| Hẹn rollback bằng sleep trong shell | Vòng đời có thể gắn phiên và khó kiểm chứng | Job được quản lý, thử ngữ cảnh chạy và deadline |
| Dùng timer user mà chưa hiểu logout | Có thể phụ thuộc user manager/lingering | Chọn context phù hợp và rehearsal |
| Chỉ kiểm tra sh -n | Không kiểm tra quyền/file/reload thực | Rehearsal toàn hành động tại baseline |
| Hủy timer sau một reload trả 0 | Chưa chứng minh transport mới/ứng dụng | Hoàn tất tiêu chí rồi hủy |
| Stop timer đúng lúc deadline | Service đã kích hoạt vẫn có thể chạy | Kiểm tra log, source và race |
| Xóa script trước khi hủy lịch | Timer có thể kích hoạt lệnh không còn | Hủy và xác minh xong rồi mới dọn |
| Thêm allow sai source laptop | Server thấy NAT/bastion khác | Ghi source thật từ server/log |
| Thêm allow sau deny mà không đọc luồng | Rule có thể không được xét tới | Kiểm tra thứ tự và owner toàn đường |
| Chỉ mở IPv4 | Client dùng AAAA/IPv6 | Kiểm tra từng họ địa chỉ đang vận hành |
| Chỉ sửa UFW | Cloud firewall/NAT còn chặn | Kiểm tra các lớp ngoài máy |
| Tắt/reset cả firewall để cứu SSH | Mở/xóa nhiều policy ngoài phạm vi | Phục hồi rule hoặc source tối thiểu |
| Reboot khi source chưa validate | Mất runtime tốt và timer transient | Phục hồi nguồn, validate, thử mới trước |
| Chốt thay đổi khi rollback đã chạy | Source đã quay về nhưng người dùng chưa nhận ra | Đọc log và trạng thái thực sau hủy |

## 11. Bài tập độc lập

### 11.1. Đề bài

Các tình huống sau độc lập. Giải bằng phân tích hoặc VM có console, không cố khóa hệ thống thật.

**Bài 1 — Phiên cũ vẫn gõ được**

Sau khi bỏ rule cho phép TCP 22, phiên SSH đang mở vẫn chạy lệnh. Người thực hiện định đóng phiên và báo firewall đạt. Cần kiểm tra điều gì? Conntrack có thể làm kết quả cũ khác transport mới thế nào?

**Bài 2 — Hai tab không phải hai đường**

Hai tab terminal đều dùng alias có ControlMaster. Người thực hiện đổi phương thức xác thực rồi mở shell mới trong tab thứ hai. Họ có thể đã bỏ qua phép thử nào? Hãy nêu cách mở transport riêng mà giữ host key checking.

**Bài 3 — Script có biến mất cùng phiên**

Một rollback script cần biến `BACKUP_FILE` chỉ đặt trong shell tương tác, không export và không ghi đường tuyệt đối. Script được systemd gọi khi phiên SSH đã mất. Tại sao rehearsal bằng `sh -n` chưa đủ? Cần sửa thiết kế và thử ở ngữ cảnh nào?

**Bài 4 — Hủy timer sát deadline**

Timer đến hạn ở phút thứ 10. Ở phút 10, người quản trị chạy stop timer và thấy inactive, rồi xóa backup. Nhưng service phục hồi đã bắt đầu. Rủi ro nào còn lại? Cần làm gì trước khi coi ứng viên đã chốt?

**Bài 5 — UFW success khi rule cũ còn**

Trong lab B, rule host mới đã thêm nhưng rule subnet cũ còn. Transport mới từ host đó thành công. Có chứng minh rule host đủ độc lập chưa? Bước kiểm chứng còn thiếu và biện pháp dự phòng là gì?

**Bài 6 — Port mới trên daemon nhưng không tới được**

Sửa `Port`, validate đạt, reload daemon thành công; client tới port mới timeout. Máy có socket activation và cloud firewall. Hãy liệt kê những nguồn/runtime cần xem, không đề xuất một restart đại trà.

**Bài 7 — Backup một tệp chưa đủ**

Change set sửa file chính và tạo `60-new-policy.conf` trong Include. Rollback chép file chính cũ nhưng không bỏ snippet. Tại sao `-t` vẫn PASS mà user quản trị có thể bị khóa? Manifest rollback cần thêm gì?

**Bài 8 — Mất mạng rồi reboot**

SSH mới lỗi, phiên cũ còn sống nhưng một người muốn reboot ngay. Source hiện chưa được validate và timer là transient. Nêu ba điều có thể xấu đi và thứ tự xử lý phù hợp.

### 11.2. Tự đối chiếu

**Bài 1:** Kết nối established có thể còn được cho qua trong khi NEW bị chặn; phiên cũ không chứng minh login mới được. Giữ phiên, console và kiểm tra transport mới từ source/endpoint thật. Nếu thất bại, khôi phục rule theo kế hoạch rồi thử lại.

**Bài 2:** Có thể chưa mở TCP và authentication mới vì shell chỉ là channel trên master cũ. Dùng `ControlMaster=no` và `ControlPath=none` với key/bastion/MFA bình thường, giữ host key checking và đường console.

**Bài 3:** `sh -n` chỉ kiểm tra cú pháp, không cấp biến, quyền hay file. Script cần dữ kiện độc lập, đường tuyệt đối và log; rehearsal dưới system manager/root với source baseline tốt để kiểm tra hành động thật. Không lưu mật khẩu vào script.

**Bài 4:** Stop timer không dừng service đã kích hoạt; source có thể đã được phục hồi hoặc đang thay. Giữ backup/log, quan sát service kết thúc, đọc source/diff và thử transport mới. Nếu cần giữ ứng viên, bắt đầu lượt mới sau khi biết trạng thái cuối.

**Bài 5:** Chưa; rule subnet cũ vẫn có thể là rule cho qua. Sau khi đã có console và rollback được hẹn/kiểm tra, bỏ đúng rule cũ, mở transport mới từ host thật rồi mới kết luận. Nếu timeout/recovery đã thêm lại rule cũ, lần login thành công tiếp theo cần được diễn giải theo ruleset thực.

**Bài 6:** Xem owner listener bằng `ss`, unit/socket/drop-in/generator theo bản Ubuntu, firewall host, security group, NAT, route và client config. Reload daemon không tự chứng minh socket hoặc cloud endpoint đã đổi. Giữ endpoint cũ cho tới khi mới đạt tiêu chí.

**Bài 7:** Policy hợp lệ vẫn có thể loại user bằng Allow/Deny/Match; cú pháp PASS không có nghĩa truy cập PASS. Manifest phải phục hồi cả file đã sửa và đưa snippet mới ra khỏi Include theo kế hoạch, rồi validate và thử transport mới.

**Bài 8:** Có thể mất phiên/runtime còn tốt, áp dụng source sai ở boot và mất transient timer. Giữ phiên/console, phục hồi hoặc validate source, khôi phục đúng runtime, kiểm tra transport mới; reboot chỉ là bước riêng có kế hoạch khi source đã an toàn.

## 12. Phiếu thay đổi và tiêu chí hoàn thành

### 12.1. Mẫu ghi trước và sau

~~~text
Máy/Ubuntu/OpenSSH/firewall owner:
Người giữ lượt thay đổi:
Thời điểm và phạm vi:
Endpoint hiện tại:
User, source IPv4/IPv6 theo server:
Bastion/VPN/NAT/cloud firewall liên quan:

Phiên cũ giữ ở đâu:
Console độc lập đã thử tới bước nào:
Backup và manifest nguồn:
Script/hành động phục hồi:
Rehearsal thực tế, mã thoát và log:
Timer/service, root context, deadline:

Diff/candidate:
Kết quả validate:
Thao tác áp dụng và mã thoát:
Listener/ruleset/log sau áp dụng:
Transport mới: source, thời gian, host key, authentication:
Quyền quản trị cần thiết:
Các ca Match/IPv6/nguồn khác:

Quyết định giữ hay hoàn tác:
Timer đã hủy, service có từng chạy không:
Source/runtime cuối:
Transport sau chốt/hoàn tác:
Rule/source tạm còn lại và người dọn:
Điểm chưa kiểm chứng:
~~~

Điền kết quả thật; không viết trước PASS. Không đưa private key, mật khẩu hoặc token vào phiếu.

### 12.2. Tiêu chí hoàn thành

Ca học đạt khi có đủ bằng chứng:

- Đường quản trị và mọi lớp liên quan đã được ghi đúng.
- Console được thử, phiên cũ được giữ và transport mới được tạo riêng.
- Baseline tốt, manifest/backup đúng phạm vi và hành động phục hồi đã rehearsal.
- Deadline được xác minh trước thao tác có thể làm mất truy cập.
- Candidate được validate, áp dụng theo đúng owner/service/socket.
- Transport mới đạt tiêu chí về mạng, danh tính, xác thực và quyền.
- Lịch phục hồi được hủy có kiểm tra race, hoặc phục hồi hoàn tất và được thử lại.
- Source lâu dài, runtime và quyết định cuối được ghi rõ.
- Các ca chưa thử được nêu giới hạn; không tuyên bố đã xác nhận reboot, IPv6 hoặc failover khi chưa kiểm chứng.

### 12.3. Tra cứu đúng phiên bản

~~~bash
man ssh
man sshd
man sshd_config
man ufw
man systemd-run
man systemd.timer
~~~

Dùng manual cài trên máy để biết hành vi cụ thể. Có thể đối chiếu [OpenSSH server của Ubuntu](https://ubuntu.com/server/docs/how-to/security/openssh-server/), [UFW manual cho Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/ufw.8.html) và tài liệu systemd đã dẫn. Tài liệu latest có thể mô tả phiên bản mới hơn; một lựa chọn chỉ nên được áp dụng sau khi bản cài và điều kiện phục hồi của máy được kiểm tra.
