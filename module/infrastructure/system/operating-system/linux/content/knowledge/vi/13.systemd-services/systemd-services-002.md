# Quản lý start, stop, restart, reload, enable và mask

Một dịch vụ có thể đang chạy nhưng disabled. Nó cũng có thể enabled mà chưa chạy, hoặc masked trong khi tiến trình cũ vẫn còn sống nếu chỉ đặt mask mà chưa dừng. Những trạng thái này không mâu thuẫn: systemd tách hoạt động hiện tại khỏi cách một unit được cho phép hoặc móc vào đường kích hoạt.

Bài thuộc chương Dịch vụ systemd của module OPERATING_SYSTEM_LINUX. Bạn sẽ chọn đúng lệnh cho mục tiêu quản trị trên Ubuntu, kiểm tra kết quả và thực hành bằng một dịch vụ demo riêng, không tác động đến SSH, mạng hay dịch vụ của ứng dụng thật.

## 1. Mục tiêu và môi trường

Sau bài, bạn cần:

- Phân biệt trạng thái runtime với trạng thái unit file.
- Chọn giữa start, stop, restart và reload theo nhu cầu thực tế.
- Phân biệt reload cấu hình ứng dụng với daemon-reload của systemd.
- Hiểu enable/disable tác động đến liên kết kích hoạt, không mặc định tác động tiến trình đang chạy.
- Dùng mask/unmask đúng phạm vi, hiểu giới hạn và khả năng xung đột với unit cục bộ.
- Đọc lại trạng thái, PID/lần chạy và log thay vì chỉ dựa vào exit code của lệnh quản trị.
- Kết thúc lab ở trạng thái không chạy, không enabled và không masked ngoài dự định.

Baseline là máy ảo Ubuntu có systemd làm system manager, terminal Bash và tài khoản quản trị thường được phép dùng sudo. Các câu lệnh có `ten-dich-vu.service` là mẫu cú pháp, cần thay bằng unit thật đã xác định; phần lab dùng tên cố định riêng.

Các lệnh trong bài là hướng dẫn cho người học, không phải báo cáo đã thực thi trên máy của bạn.

## 2. Hai trục trạng thái cần đọc độc lập

### 2.1. Runtime: unit hiện đang làm gì?

Các trạng thái thường gặp:

| Runtime state | Cách hiểu khái quát |
| --- | --- |
| active | Unit đang ở trạng thái hoạt động theo loại của nó |
| inactive | Unit không hoạt động |
| activating | Đang trong quá trình khởi động/kích hoạt |
| deactivating | Đang trong quá trình dừng |
| reloading | Đang thực hiện cơ chế reload được hỗ trợ |
| failed | Lần hoạt động có lỗi được manager ghi nhận |

Substate bổ sung chi tiết như running, dead hoặc exited. Active (exited) của một oneshot có RemainAfterExit không giống một daemon đang chạy; inactive sau oneshot thành công cũng không tự là thất bại.

Active không phải phép kiểm tra đầy đủ sức khỏe ứng dụng. Một tiến trình có thể sống nhưng chưa kết nối được backend hoặc chưa phục vụ đúng yêu cầu.

### 2.2. Unit file state: unit được móc vào hoặc bị chặn thế nào?

| Unit file state | Cách hiểu khái quát |
| --- | --- |
| enabled | Có liên kết enablement theo thiết lập cài đặt |
| disabled | Chưa có các liên kết enablement tương ứng |
| static | Không có hướng dẫn enable thông thường, vẫn có thể được kích hoạt theo phụ thuộc |
| masked | Định nghĩa bị chặn bằng cơ chế mask, không cho kích hoạt unit |
| masked-runtime | Mask chỉ cho phạm vi runtime hiện tại |
| transient/generated/alias | Những loại trạng thái khác, cần đọc đúng nguồn và cách tạo |

Đừng rút gọn mọi unit file state thành một boolean “khởi động cùng máy hay không”. Unit có thể do socket/timer/path/phụ thuộc kích hoạt, có thể là instance hoặc alias.

### 2.3. Các tổ hợp hợp lệ

| Runtime | Unit file state | Ví dụ cách đạt |
| --- | --- | --- |
| inactive | disabled | Unit mới được cài nhưng chưa enable/start |
| active | disabled | Start thủ công một unit disabled |
| inactive | enabled | Enable nhưng chưa start, hoặc đã stop |
| active | enabled | Đã enable và đang chạy |
| active | masked | Mask không kèm yêu cầu stop khi dịch vụ đang chạy |
| inactive | masked | Mask và dừng, hoặc mask khi đang inactive |

Điều cần quản trị là **cả trạng thái hiện tại lẫn đường kích hoạt sau này**, theo mục tiêu cụ thể.

## 3. Quan sát trước khi thay đổi

Với đúng tên unit đã xác định:

```bash
systemctl status ten-dich-vu.service --no-pager
systemctl is-active ten-dich-vu.service
systemctl is-enabled ten-dich-vu.service

systemctl show ten-dich-vu.service -p Id -p LoadState -p ActiveState -p SubState -p UnitFileState -p MainPID -p CanReload -p Result
systemctl cat ten-dich-vu.service
```

- Status dành cho người đọc, kết hợp trạng thái và một phần log.
- Show phù hợp khi cần những thuộc tính cụ thể.
- Cat giúp nhìn file chính/drop-in được tìm thấy theo góc nhìn cấu hình, không phải bằng chứng mọi thay đổi vừa sửa đã được áp vào PID đang sống.
- Is-active và is-enabled trả lời hai câu hỏi khác nhau.

Status/is-active có thể kết thúc khác 0 khi unit inactive; điều đó không tự nghĩa lệnh kiểm tra bị hỏng. Is-enabled còn có các trạng thái như static, không nên diễn giải chỉ bằng “exit 0 là chắc chắn enabled theo cách tôi muốn”. Khi kiểm tra nhiều unit cùng lúc, ý nghĩa tổng hợp exit code cũng cần đọc theo lệnh; bài dùng từng unit để tránh nhầm.

Ghi rõ system hay user manager. Dịch vụ của system manager dùng lệnh mặc định; user unit dùng `systemctl --user` trong ngữ cảnh user tương ứng. Sudo không tự biến một truy vấn user manager thành truy vấn đúng người dùng mục tiêu.

## 4. Start và stop: thay hoạt động hiện tại

### 4.1. Start

```bash
sudo systemctl start ten-dich-vu.service
```

Start yêu cầu manager kích hoạt unit. Với service, nó thực hiện quy trình khởi chạy theo Type, ExecStart và các quan hệ phụ thuộc/điều kiện liên quan.

Start **không tự enable** unit. Một unit disabled vẫn có thể được start thủ công nếu không có ràng buộc khác ngăn.

Nếu unit đã active, start thường không phải lệnh “khởi động lại cho chắc”. Nó không chủ đích dừng tiến trình cũ rồi tạo lần chạy mới; nếu muốn hành vi ấy, cần đánh giá restart.

Lệnh thường chờ job manager hoàn tất theo giao thức của unit. Mức “sẵn sàng” còn phụ thuộc Type và ứng dụng; thành công ở job không thay thế kiểm tra chức năng cần thiết.

### 4.2. Stop

```bash
sudo systemctl stop ten-dich-vu.service
```

Stop yêu cầu manager dừng unit theo quy trình được cấu hình, gồm các lệnh dừng nếu có, tín hiệu, timeout và KillMode liên quan.

Stop **không tự disable** hoặc mask. Một unit vẫn enabled sau khi dừng là bình thường.

Yêu cầu stop chủ động qua systemd không được hiểu đơn giản như một crash để Restart= luôn tự bật lại cùng dịch vụ. Tuy nhiên, socket, timer, path, phụ thuộc hoặc thành phần bên ngoài vẫn có thể gửi một yêu cầu kích hoạt khác sau đó.

Nếu mục tiêu là ngừng hoàn toàn một chức năng được socket kích hoạt, phải xem cả unit kích hoạt. Dừng riêng service chưa chắc loại mọi đường làm nó hoạt động lại.

### 4.3. Kiểm tra sau start/stop

```bash
systemctl show ten-dich-vu.service -p ActiveState -p SubState -p MainPID -p Result
journalctl -u ten-dich-vu.service -n 30 --no-pager
```

Không thay việc dừng qua manager bằng cách tìm một PID rồi gửi tín hiệu tùy ý: manager có thể quản lý cả nhiều worker và có chính sách phản ứng riêng. Điều tra nguyên nhân nếu stop timeout hoặc unit quay lại active thay vì lặp lệnh mù quáng.

## 5. Restart và reload: hai lựa chọn khác nhau

### 5.1. Restart là một chu kỳ dừng rồi khởi động

```bash
sudo systemctl restart ten-dich-vu.service
```

Restart thường gây một khoảng gián đoạn của service, trừ khi kiến trúc có cơ chế bên ngoài duy trì phục vụ. Nếu unit đang inactive, restart cũng có thể khởi động nó.

Thông tin cần ghi trước/sau:

```bash
systemctl show ten-dich-vu.service -p MainPID -p InvocationID -p ExecMainStartTimestamp -p ActiveState
```

Trong lab daemon, restart thường có PID/lần chạy mới. Không dùng mỗi việc “PID số khác” làm định nghĩa duy nhất: PID có thể được tái sử dụng và các loại service có vòng đời khác nhau. InvocationID/thời điểm bắt đầu giúp đối chiếu.

Nếu cần chỉ restart khi unit đang chạy, try-restart là một biến thể cần đọc theo mục tiêu; không dùng restart rồi ngạc nhiên vì một unit đang dừng bị khởi động.

### 5.2. Reload yêu cầu ứng dụng nạp lại cấu hình

```bash
sudo systemctl reload ten-dich-vu.service
```

Reload gọi cơ chế mà unit/ứng dụng hỗ trợ, ví dụ ExecReload hoặc một giao thức reload được thiết kế. Nó không mặc định biết định dạng cấu hình của mọi daemon và không tự gửi HUP cho mọi chương trình.

Một service không có cơ chế reload phù hợp thường không thể được reload theo cách đang yêu cầu. Đọc CanReload và tài liệu ứng dụng trước.

Reload thường tránh một chu kỳ dừng/khởi động đầy đủ, nhưng không có nghĩa mọi loại thay đổi đều được áp dụng, mọi worker luôn giữ nguyên hoặc không có bất kỳ ảnh hưởng nào. Ứng dụng quyết định điều gì được nạp lại và cách triển khai.

### 5.3. Gửi tín hiệu không tự chứng minh reload đã xong

ExecReload có thể chỉ gửi HUP cho MainPID. Cách đó mang tính bất đồng bộ: lệnh gửi tín hiệu trả về trước khi ứng dụng hoàn thành đọc cấu hình.

Với công việc yêu cầu xác nhận reload hoàn tất, cần một giao thức/command có phản hồi hoàn thành phù hợp. Lab dùng tín hiệu để quan sát cơ chế và sẽ kiểm tra journal, không coi exit 0 của lệnh gửi tín hiệu là bảo đảm cấu hình đã được chấp nhận. [systemd.service: ExecReload](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)

### 5.4. Reload-or-restart có thể restart thật

Reload-or-restart là tiện ích cho tình huống chấp nhận fallback restart khi không reload được theo khả năng unit. Nó không phải một biến thể luôn “nhẹ hơn restart”; với unit inactive cũng có thể làm unit được khởi động.

Nếu yêu cầu vận hành không cho phép gián đoạn, phải biết fallback làm gì trước khi chọn. Đọc các biến thể try- theo đúng phiên bản thay vì suy từ tên ngắn.

## 6. Reload ứng dụng khác daemon-reload

```bash
sudo systemctl daemon-reload
```

Daemon-reload yêu cầu **systemd manager** đọc lại unit files, drop-in và đồ thị cấu hình liên quan. Nó không phải lệnh yêu cầu mọi ứng dụng đọc lại tệp cấu hình riêng.

| Bạn đã thay gì? | Bước cần đánh giá |
| --- | --- |
| Tệp cấu hình mà daemon tự đọc | Kiểm tra cú pháp theo ứng dụng, rồi reload hoặc restart theo hỗ trợ |
| Unit file/drop-in của systemd | Daemon-reload, sau đó áp dụng vòng đời thích hợp cho các thay đổi đó |
| Tham số khởi tạo chỉ có hiệu lực khi exec | Thường cần lần chạy mới, không chỉ reload ứng dụng |
| Liên kết enable/disable qua systemctl | Lệnh quản lý có xử lý phần manager tương ứng, vẫn phải kiểm tra runtime riêng |

Daemon-reload không tự làm PID hiện tại nhận mọi biến môi trường, User, ExecStart hoặc RLIMIT khởi tạo mới. Reload ứng dụng cũng không thay thế bước manager đọc một unit vừa sửa.

Đây là hai đối tượng được reload khác nhau, không chỉ là hai cách viết cùng một lệnh.

## 7. Enable và disable: móc hoặc gỡ liên kết kích hoạt

### 7.1. Enable

```bash
sudo systemctl enable ten-dich-vu.service
```

Enable tạo các liên kết theo [Install] của unit, chẳng hạn WantedBy tới một target. Nó không mặc định start ngay.

Ví dụ [Install]:

```ini
[Install]
WantedBy=multi-user.target
```

Enable theo thiết lập này móc unit vào nơi được mô tả. Nó không tự chứng minh ứng dụng sẽ khởi động thành công, không có điều kiện nào chặn, hoặc target đó chắc chắn là đường kích hoạt duy nhất. [systemctl: enable và disable](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html)

### 7.2. Disable

```bash
sudo systemctl disable ten-dich-vu.service
```

Disable gỡ các liên kết enablement liên quan theo hành vi của công cụ. Nó không mặc định stop một unit đang chạy.

Disabled cũng không cấm start thủ công hoặc mọi đường kích hoạt qua unit khác. Nếu cần ngăn kích hoạt unit theo tên, xem mask thay vì coi disable là khóa.

Static không phải một lỗi cần chữa bằng cách thêm [Install] tùy ý. Một unit có thể được thiết kế để chỉ được dependency hoặc activation mechanism khác gọi.

### 7.3. --now kết hợp yêu cầu hiện tại

```bash
sudo systemctl enable --now ten-dich-vu.service
sudo systemctl disable --now ten-dich-vu.service
```

- Enable --now kết hợp enable và yêu cầu start.
- Disable --now kết hợp disable và yêu cầu stop.

Enable --now không có nghĩa restart một unit đã active. Hai thành phần cũng không phải lời hứa giao dịch nguyên tử: enable có thể đã thành công trong khi startup thất bại. Kiểm tra cả unit file state và runtime.

Bài không cần reboot để chứng minh symlink enablement đã được tạo. Chỉ reboot khi đó là một phần của công việc có kế hoạch riêng, không dùng nó làm phép thử đầu tiên cho một service demo.

## 8. Mask và unmask: chặn hoặc mở đường kích hoạt unit

### 8.1. Mask mạnh hơn disable trong phạm vi unit

```bash
sudo systemctl mask ten-dich-vu.service
```

Mask dùng liên kết unit tới /dev/null trong vị trí có ưu tiên tìm kiếm phù hợp. Nó chặn kích hoạt qua systemd, gồm yêu cầu thủ công và những đường gọi unit bị mask.

Mask **không mặc định dừng tiến trình đang chạy**. Nếu cần cả chặn lẫn dừng:

```bash
sudo systemctl mask --now ten-dich-vu.service
```

Đọc kết quả cả hai phần; một thao tác dừng bị timeout vẫn cần điều tra chứ không chỉ nhìn tên “mask --now”.

### 8.2. Unmask không tự start hoặc enable

```bash
sudo systemctl unmask ten-dich-vu.service
```

Lệnh gỡ mask. Unit sau đó có thể vẫn inactive và giữ trạng thái enablement được quyết định bởi những liên kết còn lại. Không hiểu unmask là “bật chạy ngay”.

Muốn start hoặc enable trở lại phải chọn riêng hành động phù hợp và kiểm tra kết quả.

### 8.3. Persistent và runtime mask

Mask thông thường tạo trạng thái quản trị dưới /etc và sống qua reboot. `--runtime` chọn phạm vi dưới /run, chỉ cho phiên boot hiện tại.

Cần xét ưu tiên đường unit: một tệp thật ở vị trí ưu tiên cao hơn không bị một link ở vị trí thấp hơn thay thế một cách kỳ diệu. Đọc FragmentPath và unit search path khi kết quả không đúng dự kiến.

### 8.4. Vì sao mask một unit cục bộ có thể lỗi?

Mask cần tạo một symlink đúng tên. Nếu tệp unit thật đã nằm ở /etc/systemd/system hoặc vị trí đích tương ứng, công cụ không đơn giản ghi đè tệp ấy bằng /dev/null.

Đây là một lý do mask hữu ích nhất với unit ở đường cung cấp có ưu tiên thấp hơn. Không xóa tệp local đang có để ép mask thành công trước khi hiểu nguồn và có bản khôi phục. [systemctl: mask/unmask](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html)

Lab đặt unit demo ở /usr/local/lib/systemd/system sau khi kiểm tra đường tìm kiếm, để /etc có chỗ tạo mask mà không phá file định nghĩa demo. Đó là lựa chọn phục vụ phép thử, không yêu cầu chuyển unit thật của bạn sang chỗ khác.

### 8.5. Mask không phải biên bảo mật cấm chạy binary

Mask chặn unit theo cơ chế quản lý systemd. Nó không tự cấm một chủ thể có quyền chạy chương trình trực tiếp hoặc một unit khác dùng cùng binary.

Nếu mục tiêu là ngăn người dùng thực hiện hành động, cần cơ chế quyền và chính sách bảo mật phù hợp. Không dùng masked như bằng chứng một executable không còn có thể chạy theo mọi cách.

## 9. Bảng chọn lệnh theo mục tiêu

| Mục tiêu | Lệnh chính cần xem |
| --- | --- |
| Chạy unit ngay, không thay enablement | start |
| Dừng hoạt động hiện tại, giữ enablement | stop |
| Tạo chu kỳ dừng rồi chạy lại | restart |
| Yêu cầu app nạp lại cấu hình theo hỗ trợ | reload |
| Cho manager đọc lại unit/drop-in | daemon-reload |
| Móc unit theo [Install], chưa yêu cầu chạy ngay | enable |
| Gỡ enablement, chưa yêu cầu dừng ngay | disable |
| Enable và start | enable --now |
| Disable và stop | disable --now |
| Chặn kích hoạt, không mặc định stop | mask |
| Chặn kích hoạt và yêu cầu stop | mask --now |
| Gỡ chặn, không mặc định start | unmask |

Trước một lệnh tác động, xác định đúng unit/instance và các trigger liên quan. Một tên .socket hoặc .timer không được thay tùy tiện bằng .service chỉ vì có cùng tiền tố.

## 10. Lab: một dịch vụ có start, reload và stop quan sát được

### 10.1. Dữ kiện và phạm vi

Lab tạo đúng các đối tượng sau trên máy ảo riêng:

| Đối tượng | Giá trị |
| --- | --- |
| Unit | `labctl-demo.service` |
| Tài khoản/nhóm hệ thống riêng | `labctl_demo` |
| Unit file | `/usr/local/lib/systemd/system/labctl-demo.service` |
| Chương trình demo | `/usr/local/libexec/labctl-demo.sh` |
| Cấu hình văn bản một dòng | `/etc/labctl-demo.conf` |
| Target dùng cho enable | multi-user.target |
| Thời hạn an toàn của lần chạy | RuntimeMaxSec=15min |
| Restart tự động | Không bật |

Chương trình chỉ đọc một nhãn văn bản và ghi journal khi start/reload/stop, còn lại ngủ. Nó không mở cổng mạng, không sửa dữ liệu dịch vụ thật và không cần đăng nhập bằng mật khẩu.

Bài đặt unit ở đường /usr/local/lib/systemd/system có ưu tiên thấp hơn /etc để thử mask mà không đè lên tệp local trong /etc. Phải kiểm tra đường này nằm trong unit search path của máy. [systemd.unit: unit search path](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)

Những lệnh kiểm tra trạng thái hoặc lệnh start khi đang masked dự kiến có thể trả khác 0. Không dán cả bài vào một script có set -e rồi coi mọi nonzero là lỗi ngoài dự định.

### 10.2. Preflight: không trùng tên hay ghi đè

```bash
id -u
ps -p 1 -o pid,comm
systemd-analyze unit-paths

getent passwd labctl_demo
getent group labctl_demo

systemctl list-units --all --no-pager 'labctl-demo*'
systemctl list-unit-files --no-pager 'labctl-demo*'
systemctl cat labctl-demo.service

sudo ls -l -- /usr/local/lib/systemd/system/labctl-demo.service /usr/local/libexec/labctl-demo.sh /etc/labctl-demo.conf
sudo ls -l -- /etc/systemd/system/labctl-demo.service /run/systemd/system/labctl-demo.service
sudo ls -l -- /etc/systemd/system/multi-user.target.wants/labctl-demo.service
```

Chỉ tiếp tục khi:

- Bạn đang dùng tài khoản thường có quyền sudo phù hợp trên máy lab.
- System manager là systemd.
- Đường /usr/local/lib/systemd/system thật sự có trong kết quả unit-paths.
- Không có tài khoản/nhóm, unit/config hoặc các tệp/link mang tên lab từ trước.

Không có file/unit là kết quả mong đợi trong bước này; phân biệt với thiếu quyền khảo sát. Nếu tên đã có, dừng và xác định chủ sở hữu công việc. Không stop, unmask, xóa hoặc ghi đè một unit chưa rõ nguồn gốc.

### 10.3. Tạo tài khoản và thư mục chứa file

```bash
sudo useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin labctl_demo
```

Tài khoản không có mật khẩu đăng nhập và không thuộc nhóm sudo. Shell nologin không ngăn systemd thực thi chương trình được cấu hình dưới UID đó; đây không phải phiên đăng nhập tương tác.

Chỉ tạo các thư mục cha nếu chưa có:

```bash
if [ ! -d /usr/local/lib/systemd/system ]; then
    sudo install -d -m 0755 /usr/local/lib/systemd/system
fi

if [ ! -d /usr/local/libexec ]; then
    sudo install -d -m 0755 /usr/local/libexec
fi
```

Không đổi quyền cả cây thư mục /usr/local. Lab chỉ cần các file mới riêng.

### 10.4. Tạo cấu hình và chương trình demo

Cấu hình chỉ có một nhãn, không phải shell code:

```bash
printf 'version-one\n' | sudo tee /etc/labctl-demo.conf > /dev/null
```

Tạo chương trình:

```bash
sudo tee /usr/local/libexec/labctl-demo.sh > /dev/null <<'EOF'
#!/bin/bash

demo_value='unset'

demo_load_config() {
    local demo_next_value

    if read -r demo_next_value < /etc/labctl-demo.conf; then
        demo_value=$demo_next_value
        return 0
    fi

    return 1
}

demo_reload() {
    if demo_load_config; then
        printf 'reloaded pid=%s value=%s\n' "$$" "$demo_value"
    else
        printf 'reload-error pid=%s keeping=%s\n' "$$" "$demo_value" >&2
    fi
}

if ! demo_load_config; then
    printf 'startup-config-error\n' >&2
    exit 1
fi

trap 'demo_reload' HUP
trap 'printf "stopping pid=%s value=%s\n" "$$" "$demo_value"; exit 0' TERM INT

printf 'started pid=%s value=%s\n' "$$" "$demo_value"

while :; do
    sleep 1
done
EOF
```

Chương trình đọc dữ liệu bằng read, không source/eval tệp cấu hình. HUP có thể được Bash xử lý sau khi lệnh sleep ngắn kết thúc, nên log reload không bắt buộc xuất hiện đúng cùng thời điểm lệnh gửi tín hiệu trả về.

### 10.5. Tạo unit và kiểm tra

```bash
sudo tee /usr/local/lib/systemd/system/labctl-demo.service > /dev/null <<'EOF'
[Unit]
Description=Training service control demo

[Service]
Type=exec
User=labctl_demo
Group=labctl_demo
ExecStart=/usr/local/libexec/labctl-demo.sh
ExecReload=/bin/kill -HUP $MAINPID
KillMode=control-group
TimeoutStopSec=5s
RuntimeMaxSec=15min
Restart=no
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

sudo chown root:root -- /usr/local/libexec/labctl-demo.sh /etc/labctl-demo.conf /usr/local/lib/systemd/system/labctl-demo.service
sudo chmod 0755 -- /usr/local/libexec/labctl-demo.sh
sudo chmod 0644 -- /etc/labctl-demo.conf /usr/local/lib/systemd/system/labctl-demo.service

sudo systemd-analyze verify /usr/local/lib/systemd/system/labctl-demo.service
sudo systemctl daemon-reload
```

Nếu verify hoặc reload manager báo lỗi, dừng bước kích hoạt và đọc nguyên nhân. Verify giúp kiểm tra cấu hình unit theo khả năng công cụ, không phải phép kiểm tra mọi hành vi ứng dụng.

Quan sát nguồn và trạng thái:

```bash
systemctl show labctl-demo.service -p FragmentPath -p LoadState -p ActiveState -p SubState -p UnitFileState -p CanReload
systemctl is-active labctl-demo.service
systemctl is-enabled labctl-demo.service
```

Mong đợi unit được tìm ở đường vừa tạo, đang inactive và disabled. CanReload dự kiến có vì ExecReload đã được cấu hình.

### 10.6. Enable trước, chứng minh chưa chạy

```bash
sudo systemctl enable labctl-demo.service

systemctl is-enabled labctl-demo.service
systemctl is-active labctl-demo.service
systemctl show labctl-demo.service -p MainPID -p ActiveState -p UnitFileState
```

Mong đợi enabled nhưng inactive, MainPID 0. Enable không tự start.

Có thể xem liên kết được tạo:

```bash
ls -l /etc/systemd/system/multi-user.target.wants/labctl-demo.service
```

Không cần reboot để thấy tác dụng lên enablement.

### 10.7. Start rồi stop, enablement vẫn giữ

Start:

```bash
sudo systemctl start labctl-demo.service

systemctl is-active labctl-demo.service
systemctl is-enabled labctl-demo.service
systemctl show labctl-demo.service -p MainPID -p InvocationID -p ExecMainStartTimestamp -p ActiveState
sudo journalctl -u labctl-demo.service -n 20 --no-pager
```

Mong đợi active, enabled và journal có dòng started với version-one. Nếu log chưa thấy, đọc lại theo thời điểm; Type=exec xác nhận thực thi binary theo giao thức, không phải một bộ kiểm tra sức khỏe tùy ứng dụng.

Stop:

```bash
sudo systemctl stop labctl-demo.service

systemctl is-active labctl-demo.service
systemctl is-enabled labctl-demo.service
sudo journalctl -u labctl-demo.service -n 20 --no-pager
```

Mong đợi inactive nhưng vẫn enabled. Journal có thể có dòng stopping cùng thông tin manager về việc dừng. KillMode control-group để manager quản lý cả thành viên của service, không chỉ một PID do người dùng đoán.

### 10.8. Disable rồi start thủ công vẫn được

```bash
sudo systemctl disable labctl-demo.service
systemctl is-enabled labctl-demo.service

sudo systemctl start labctl-demo.service
systemctl is-active labctl-demo.service
systemctl is-enabled labctl-demo.service
```

Mong đợi active nhưng disabled. Đây là tổ hợp hợp lệ, không phải systemd quên áp dụng disable.

Lab không có socket/timer/path riêng để kích hoạt nó. Với dịch vụ thật, cần xem các trigger ấy nếu muốn kiểm soát mọi đường bắt đầu lại.

### 10.9. Reload cấu hình ứng dụng, đối chiếu PID và log

Ghi danh tính trước:

```bash
demo_before_reload_pid=$(systemctl show labctl-demo.service -p MainPID --value)
systemctl show labctl-demo.service -p MainPID -p InvocationID -p ExecMainStartTimestamp
```

Thay đúng nhãn cấu hình:

```bash
printf 'version-two\n' | sudo tee /etc/labctl-demo.conf > /dev/null
sudo systemctl reload labctl-demo.service
printf 'reload_request_exit=%s\n' "$?"
```

Đọc lại:

```bash
systemctl show labctl-demo.service -p MainPID -p InvocationID -p ActiveState
sudo journalctl -u labctl-demo.service -n 25 --no-pager
```

Trong chương trình lab không tự exec/restart này, mong đợi MainPID giữ nguyên và có dòng reloaded mang version-two. Do cơ chế HUP bất đồng bộ, có thể cần đọc journal lại sau một khoảng ngắn để thấy handler đã chạy.

Đừng coi mỗi exit 0 của ExecReload gửi tín hiệu là bằng chứng app đã áp nhãn mới. Dòng log của handler và hành vi chương trình là bằng chứng bổ sung trong lab.

### 10.10. Daemon-reload không thay cho reload ứng dụng

Thay nhãn lần nữa:

```bash
printf 'version-three\n' | sudo tee /etc/labctl-demo.conf > /dev/null
sudo systemctl daemon-reload

systemctl show labctl-demo.service -p MainPID -p InvocationID -p ActiveState
sudo journalctl -u labctl-demo.service -n 25 --no-pager
```

Chương trình demo chỉ đọc cấu hình lúc start hoặc khi handler HUP chạy, nên daemon-reload không tự tạo dòng reloaded version-three.

Bây giờ yêu cầu app reload:

```bash
sudo systemctl reload labctl-demo.service
sudo journalctl -u labctl-demo.service -n 25 --no-pager
```

Mong đợi handler ghi version-three sau khi xử lý. Hai lệnh reload tác động hai chủ thể khác nhau.

### 10.11. Restart tạo lần chạy mới

```bash
systemctl show labctl-demo.service -p MainPID -p InvocationID -p ExecMainStartTimestamp

sudo systemctl restart labctl-demo.service

systemctl show labctl-demo.service -p MainPID -p InvocationID -p ExecMainStartTimestamp -p ActiveState
sudo journalctl -u labctl-demo.service -n 30 --no-pager
```

Mong đợi có chu kỳ dừng rồi started mới với version-three. PID thường khác; dùng cả InvocationID và thời điểm bắt đầu để nhận diện lần đời, không dựa vào số PID là bằng chứng duy nhất.

Restart không tự thay unit file state: unit của lab ở thời điểm này vẫn disabled nếu bạn chưa enable lại.

### 10.12. Enable --now khi đã active không phải restart

Xác nhận đang active rồi ghi PID:

```bash
systemctl is-active labctl-demo.service
demo_before_enable_now_pid=$(systemctl show labctl-demo.service -p MainPID --value)

sudo systemctl enable --now labctl-demo.service

systemctl is-enabled labctl-demo.service
systemctl show labctl-demo.service -p MainPID -p InvocationID -p ActiveState -p UnitFileState
```

Nếu vẫn là lần chạy active chưa hết thời hạn lab, mong đợi enablement thành enabled nhưng không có một chu kỳ restart do lệnh này. Nếu service đã tự hết RuntimeMaxSec trước đó, yêu cầu start là tình huống khác; phải đọc trạng thái trước lệnh.

### 10.13. Mask không có --now: chặn tương lai nhưng chưa stop

```bash
sudo systemctl mask labctl-demo.service

systemctl is-enabled labctl-demo.service
systemctl is-active labctl-demo.service
ls -l /etc/systemd/system/labctl-demo.service
```

Mong đợi mask link tới /dev/null, unit file state masked nhưng runtime vẫn active khi service chưa tự hết thời hạn.

Không gửi yêu cầu restart để “thử xem”: trước hết dừng chủ đích rồi thử start trong trạng thái không hoạt động:

```bash
sudo systemctl stop labctl-demo.service
sudo systemctl start labctl-demo.service
printf 'start_while_masked_exit=%s\n' "$?"
```

Mong đợi start bị từ chối vì masked. Giữ thông báo lỗi; đây là kết quả cần quan sát, không phải lý do xóa tệp unit gốc hoặc dùng force tùy ý.

### 10.14. Unmask mở đường, không tự chạy

```bash
sudo systemctl unmask labctl-demo.service

systemctl is-active labctl-demo.service
systemctl is-enabled labctl-demo.service
systemctl show labctl-demo.service -p FragmentPath -p ActiveState -p UnitFileState
```

Mong đợi runtime còn inactive. Trong chuỗi lab này, liên kết enable đã có từ bước trước và chưa bị disable, nên enablement có thể trở lại enabled. Đó là trạng thái liên kết còn lại, không phải unmask tự thực hiện enable.

Muốn chạy lại:

```bash
sudo systemctl start labctl-demo.service
systemctl is-active labctl-demo.service
```

### 10.15. Mask --now và trạng thái kết thúc lab

Khi unit active:

```bash
sudo systemctl mask --now labctl-demo.service

systemctl is-active labctl-demo.service
systemctl is-enabled labctl-demo.service
```

Mong đợi inactive và masked. Đọc lại cả hai, không chỉ một thông báo tạo symlink.

Cuối cùng bỏ chặn và gỡ enablement đồng thời bảo đảm dừng:

```bash
sudo systemctl unmask labctl-demo.service
sudo systemctl disable --now labctl-demo.service

systemctl is-active labctl-demo.service
systemctl is-enabled labctl-demo.service
systemctl show labctl-demo.service -p ActiveState -p SubState -p UnitFileState -p MainPID
```

Mục tiêu cuối là inactive, disabled, MainPID 0 và không còn mask do bài đặt. Tệp unit, script, cấu hình và tài khoản demo được giữ để đối chiếu. Không xóa thư mục systemd chung hoặc dùng thao tác theo mẫu tên rộng để dọn.

Nếu RuntimeMaxSec đã hết ở một bước, trạng thái failed/inactive do timeout cần được ghi nhận đúng. Chỉ thu dọn tên lab đã tạo, không chuyển thao tác sang một unit khác để có kết quả giống bảng.

## 11. Sáu tình huống quản trị thường gặp

Các tình huống độc lập, không yêu cầu thực hiện trên dịch vụ thật.

### Ca A — Enabled nhưng failed

Enable --now tạo được liên kết, nhưng ExecStart lỗi. Unit enabled và runtime failed.

Không có mâu thuẫn. Enablement thành công không bảo đảm startup thành công. Đọc Result, status và journal, sửa nguyên nhân rồi tạo lần chạy phù hợp; đừng lặp enable để chữa một lỗi chương trình.

### Ca B — Disabled nhưng active

Một người start thủ công unit disabled. Nó chạy bình thường.

Disabled không chặn manual start. Nếu nhu cầu chỉ là không tự móc vào target theo [Install], trạng thái có thể đúng; nếu cần ngăn activation, cần quyết định mạnh hơn và xem các trigger.

### Ca C — Stop rồi bị kích hoạt lại

Service bị stop, nhưng socket unit còn active. Một yêu cầu mới có thể kích hoạt service lại.

Điều tra TriggeredBy/Triggers và cơ chế kích hoạt của chức năng, không chỉ nhìn Restart=. Muốn dừng chức năng phải đánh giá cả service lẫn unit kích hoạt trong phạm vi được phép.

Có thể đọc trợ giúp bằng:

```bash
systemctl show ten-dich-vu.service -p TriggeredBy -p Triggers
```

Các thuộc tính này là một phần bằng chứng, không thay thế hiểu cấu hình ứng dụng hoặc thành phần bên ngoài manager.

### Ca D — Sửa unit nhưng chỉ reload app

ExecStart hoặc một thiết lập khởi tạo được sửa trên đĩa, nhưng người quản trị chỉ gọi reload service.

Reload app không tự yêu cầu manager đọc unit file mới và cũng không chắc áp một thay đổi chỉ có hiệu lực khi exec. Cần phân biệt bước daemon-reload và vòng đời áp dụng phù hợp sau đó.

### Ca E — Mask báo file exists

Unit thật đã nằm ở /etc/systemd/system với cùng tên; mask cần tạo link ở vị trí đó nên bị xung đột.

Không xóa unit local để ép lệnh qua. Xác định FragmentPath, nguồn cấu hình, mục tiêu chặn và phương án khôi phục trước một thay đổi có chủ đích. Lab tránh tình huống ấy bằng đường tìm kiếm đã thiết kế riêng.

### Ca F — Unmask xong vẫn chưa chạy

Unit trước đó đã stop rồi mask. Unmask trả thành công nhưng unit vẫn inactive.

Đây là hành vi phù hợp: unmask chỉ gỡ chặn. Start và enablement là các quyết định riêng cần kiểm tra, không phải hệ quả bắt buộc của unmask.

## 12. Quy trình thao tác có thể kiểm tra lại

Trước khi tác động một unit thật:

1. Xác định tên đầy đủ, instance nếu có, system/user manager và chủ thể quản trị.
2. Ghi ActiveState/SubState cùng UnitFileState, MainPID/lần chạy và trigger liên quan.
3. Nêu mục tiêu: đổi hoạt động hiện tại, đổi enablement hay chặn activation?
4. Kiểm tra cấu hình theo công cụ của unit/ứng dụng và đọc phạm vi gián đoạn.
5. Chạy lệnh phù hợp với đúng tên unit.
6. Kiểm tra cả trạng thái và chức năng, nối log theo thời điểm.
7. Ghi cách quay lại trạng thái trước, bao gồm enablement và mask nếu đã đổi.

Không nên lấy restart làm mặc định cho mọi thay đổi. Một lần restart có thể che bằng chứng lỗi, gây gián đoạn hoặc bật một unit vốn đang dừng. Ngược lại, reload không hỗ trợ thì không phải phép thay thế hợp lệ cho restart.

### 12.1. Bộ thông tin sau lệnh

```bash
systemctl show ten-dich-vu.service -p LoadState -p ActiveState -p SubState -p UnitFileState -p MainPID -p InvocationID -p Result
journalctl -u ten-dich-vu.service --since '-10 min' --no-pager
```

Dùng đúng cửa sổ thời gian và dữ kiện lần chạy. Một log lỗi từ lần cũ không tự chứng minh thao tác mới vẫn thất bại; một dòng active cũng không tự chứng minh endpoint hoạt động.

Nếu cần chia sẻ báo cáo, loại bí mật trong đối số hoặc nội dung log, nhưng giữ tên thay thế và thời điểm nhất quán để vẫn kiểm tra được chuỗi sự kiện.

## 13. Bảng chẩn đoán nhanh

| Triệu chứng | Câu hỏi cần kiểm tra |
| --- | --- |
| Start không làm gì rõ rệt | Unit đã active chưa, có đang dùng đúng unit/manager không? |
| Start thành công nhưng app chưa phục vụ | Type/readiness và kiểm tra chức năng riêng của app |
| Stop xong vẫn enabled | Đây là hai trục độc lập; có đúng mục tiêu chưa? |
| Disable xong còn chạy | Đã yêu cầu --now hoặc stop chưa? |
| Disabled mà service vẫn có thể chạy | Manual start, dependency hoặc activation khác |
| Reload không được hỗ trợ | CanReload, ExecReload/giao thức và tài liệu ứng dụng |
| Reload trả 0 nhưng chưa thấy cấu hình mới | Cơ chế bất đồng bộ, lỗi ứng dụng, log và phần cấu hình có reload được không |
| Daemon-reload không đọc config ứng dụng | Đang reload manager, không phải app |
| Enable --now để lại enabled/failed | Enablement và startup có thể có kết quả khác nhau |
| Masked nhưng vẫn active | Mask có kèm --now không, kết quả stop thế nào? |
| Mask lỗi vì tệp tồn tại | Vị trí unit local và đích link mask có xung đột không? |
| Unmask không chạy lại | Lệnh chỉ gỡ chặn; cần quyết định start riêng |
| Hành vi khác giữa root/user | System manager và user manager, đường cấu hình và quyền khác nhau |

## 14. Bài tập tự kiểm tra

Hãy tự trả lời trước phần đối chiếu. Các câu độc lập.

### Bài 1 — Dừng nhưng vẫn khởi động theo enablement

Bạn muốn dừng một service bây giờ nhưng giữ cách tự khởi động đã cấu hình cho lần sau. Chọn lệnh nào? Có cần disable không?

### Bài 2 — Không tự enable nhưng chạy ngay

Bạn muốn chạy unit thủ công để thử, chưa muốn tạo liên kết theo [Install]. Trạng thái active/disabled có hợp lệ không?

### Bài 3 — Nạp cấu hình ứng dụng

Tệp cấu hình riêng của daemon thay đổi. Unit hỗ trợ reload có phản hồi hoàn thành. Vì sao daemon-reload không thay thế yêu cầu reload của app? Cần kiểm tra gì sau lệnh?

### Bài 4 — Enable --now bị lỗi khởi động

Lệnh đã tạo symlink enable, sau đó startup thất bại. Có thể unit vẫn enabled không? Một exit code lỗi có cho phép bỏ qua việc kiểm tra enablement không?

### Bài 5 — Chặn và dừng

Một unit đang active, bạn cần ngăn nó được kích hoạt lại theo systemd và yêu cầu nó dừng ngay. Mask không có --now có đủ cho cả hai mục tiêu không?

### Bài 6 — Unmask và enablement

Unit từng enabled, sau đó stop rồi mask, các link enable chưa bị gỡ. Unmask có buộc runtime thành active không? Vì sao trạng thái unit file có thể lại hiện enabled?

### Bài 7 — Reload chỉ gửi tín hiệu

ExecReload chỉ gửi HUP. Lệnh systemctl reload trả thành công ngay nhưng chương trình xử lý HUP sau đó.

Có đủ căn cứ gọi reload hoàn tất chưa? Nêu bằng chứng hoặc thiết kế cần thêm nếu việc chờ hoàn thành quan trọng.

### Bài 8 — Static và kích hoạt

Một unit hiện static và được một unit khác kéo lên theo dependency. Người dùng cho rằng nó bị lỗi vì không enable được như một service có WantedBy.

Bạn sẽ giải thích thế nào trước khi sửa [Install]?

## 15. Gợi ý đối chiếu

**Bài 1.** Dùng stop cho hoạt động hiện tại. Không cần disable nếu mục tiêu là giữ enablement. Vẫn xem trigger khác nếu cần bảo đảm chức năng không bị kích hoạt lại ngay trong lần boot hiện tại.

**Bài 2.** Hợp lệ. Start không tự enable; disabled không cấm manual activation. Kiểm tra đúng runtime và unit file state thay vì coi một trạng thái là đại diện cho cả hai.

**Bài 3.** Daemon-reload làm manager đọc unit, không làm app đọc tệp riêng. Sau reload app, kiểm tra cơ chế hoàn thành, log chấp nhận cấu hình và chức năng liên quan; không chỉ nhìn app còn active.

**Bài 4.** Có thể vẫn enabled vì phần tạo liên kết đã thành công. Một lỗi startup không bảo đảm mọi thay đổi trước đó được hoàn tác. Đọc lại cả enablement và runtime, xử lý nguyên nhân rồi quyết định trạng thái cuối.

**Bài 5.** Chưa đủ vì mask không tự stop. Mask --now kết hợp hai yêu cầu, nhưng vẫn phải kiểm tra stop có thành công không và hiểu tác động tới phụ thuộc/trigger.

**Bài 6.** Không buộc runtime active. Enabled có thể trở lại do các link cũ vẫn còn sau khi mask được gỡ; unmask không tự thực hiện một lệnh enable/start mới.

**Bài 7.** Chưa đủ nếu chỉ biết tín hiệu gửi được. Cần phản hồi hoàn thành, command đồng bộ, giao thức phù hợp hoặc bằng chứng từ app theo mục tiêu. Với lab, journal của handler là bằng chứng bổ sung có giới hạn, không phải giao thức production tổng quát.

**Bài 8.** Static có thể là thiết kế đúng cho unit kích hoạt qua dependency. Đọc mục đích, các unit gọi nó và cấu hình cài đặt trước khi thêm WantedBy tùy ý. Không phải mọi unit đều cần enable trực tiếp.

## 16. Tiêu chí hoàn thành

Bạn đạt mục tiêu khi ghi lại được:

- Các tổ hợp enabled/inactive và disabled/active trong lab.
- Start/stop chỉ đổi hoạt động hiện tại theo yêu cầu, không tự thay enablement.
- Reload ứng dụng được xác nhận bằng log của chương trình demo và được phân biệt với daemon-reload.
- Restart được nhận diện theo lần chạy, không chỉ một số PID.
- Mask không --now khác mask --now; unmask không tự chạy lại.
- Trạng thái cuối lab là inactive, disabled và không còn mask ngoài dự định.

Tra cứu trên máy bằng `man systemctl`, `man systemd.service` và `man systemd.unit`. Mỗi thao tác nên bắt đầu từ hai câu hỏi riêng: unit đang làm gì hiện tại, và bạn muốn nó được kích hoạt như thế nào về sau.
