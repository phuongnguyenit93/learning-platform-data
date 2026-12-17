# Thu thập trạng thái hệ thống trước khi khởi động lại hoặc sửa cấu hình

## 1. Mục tiêu và phạm vi

Trong chương **Chẩn đoán sự cố** của module **OPERATING_SYSTEM_LINUX**, bài này xây dựng một bước làm việc thường bị bỏ qua: lưu lại hiện trạng **trước** khi khởi động lại máy, khởi động lại dịch vụ hoặc sửa cấu hình.

Môi trường minh họa là Ubuntu 24.04 LTS dùng systemd, trên máy trạm hoặc máy chủ mà người học được phép quản trị. Đây là quy trình chẩn đoán vận hành, không phải quy trình điều tra pháp chứng và không bảo đảm giữ nguyên mọi dấu vết. Các lệnh quan sát cũng tiêu thụ CPU, RAM, I/O; việc đăng nhập, dùng sudo và lưu kết quả có thể tạo thêm bản ghi.

Sau bài học, người học có thể:

- Chọn dữ liệu dễ mất cần lấy trước, thay vì chạy một danh sách lệnh không có mục tiêu.
- Tạo bộ hồ sơ có máy nguồn, phiên khởi động, thời gian, lệnh và lỗi thu thập.
- Tách quan sát khỏi giả thuyết, để lần sửa tiếp theo có thể kiểm chứng.
- Bàn giao kết quả đủ dùng nhưng không phát tán mật khẩu, khóa hoặc dữ liệu cá nhân.

Bài này không yêu cầu cài thêm gói APT/Snap, nâng cấp nhân hay nâng cấp LTS trong lúc máy đang lỗi. Những thay đổi đó vừa tăng tải vừa làm thay đổi đối tượng đang quan sát.

## 2. Vì sao phải lấy dữ liệu trước?

Một câu như “máy chậm, reboot thì hết” mô tả cách khôi phục tạm thời, chưa giải thích nguyên nhân. Sau can thiệp, người xử lý có thể không còn biết tiến trình nào chiếm tài nguyên, dịch vụ trả mã lỗi gì hoặc địa chỉ IP thực tế trước khi sửa.

| Loại dữ liệu | Nên lưu gì? | Rủi ro khi can thiệp trước |
| --- | --- | --- |
| Ngữ cảnh sự cố | Triệu chứng, phạm vi ảnh hưởng, thời điểm phát hiện, thay đổi gần nhất đã xác nhận | Dễ ghép nhầm lỗi cũ với thao tác mới |
| Trạng thái đang chạy | PID, RAM, mẫu CPU/I/O, địa chỉ mạng, socket | Tiến trình kết thúc, kết nối biến mất, bộ đếm thay đổi |
| Dịch vụ | Trạng thái lỗi, mã thoát, số lần khởi động lại | Lần chạy mới thay hiện trạng cần tìm hiểu |
| Nhật ký | Khoảng thời gian quanh lỗi, đúng boot, đúng dịch vụ | Log có thể không tồn tại qua reboot hoặc bị xoay vòng |
| Cấu hình liên quan | Bản trước sửa, đường dẫn, thời gian và mã băm | Không còn biết chính xác đã đổi gì |

Đặc biệt, không mặc định rằng journal đã nằm bền vững trên đĩa. `Storage=volatile` lưu dưới `/run/log/journal`; `persistent` ưu tiên `/var/log/journal` nhưng có trường hợp dùng nơi lưu tạm. `auto` phụ thuộc sự tồn tại của thư mục journal bền vững. Không đổi chế độ lưu ngay giữa sự cố chỉ để “bảo đảm có log”. [Tài liệu chính thức journald.conf](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html).

**Nguyên tắc:** lấy một lát cắt nhỏ, có thời gian và đủ phân biệt các giả thuyết; không cố xuất mọi thứ trên máy.

## 3. Quyết định phạm vi trước khi chạy lệnh

### 3.1. Ghi sáu dữ kiện ngắn

1. Máy nào, môi trường nào: máy trạm, máy ảo, máy chủ thật hay container?
2. Người dùng gặp lỗi gì, qua đường truy cập nào?
3. Lỗi bắt đầu khi nào, múi giờ nào? Đây là thời điểm phát hiện hay đã xác nhận là lúc bắt đầu?
4. Toàn máy lỗi hay chỉ một dịch vụ, tài khoản hoặc đường mạng?
5. Có thay đổi gần nhất nào **đã xác nhận**: triển khai, sửa cấu hình, cập nhật gói, đổi mạng?
6. Hạn thời gian cho thu thập là bao lâu và ai quyết định khôi phục?

Nếu chỉ một API hỏng nhưng SSH và các dịch vụ khác vẫn hoạt động, bắt đầu từ API và tài nguyên nó phụ thuộc. Không quét toàn bộ ổ đĩa hoặc sao chép toàn bộ `/etc` theo thói quen.

### 3.2. Thứ tự ưu tiên

```text
Đánh giá mức khẩn cấp và quyền truy cập
                  |
                  v
Ghi máy + giờ + boot + triệu chứng
                  |
                  v
Chụp trạng thái dịch vụ, tiến trình, tài nguyên
                  |
                  v
Lấy log quanh lỗi và cấu hình đúng phạm vi
                  |
                  v
Kiểm tra hồ sơ -> quyết định một thay đổi -> đo lại
```

Đặt ngân sách thu thập, chẳng hạn một đến hai phút đầu cho bộ tối thiểu. Đây là lựa chọn vận hành, không phải cam kết thời gian chạy của lệnh. Nếu hệ thống đang mất dữ liệu hoặc việc chờ đợi gây thiệt hại nghiêm trọng, ghi những gì kịp lấy, ghi lý do thiếu rồi thực hiện quy trình khôi phục đã được phê duyệt.

Nếu nghi bị xâm nhập, ổ lưu trữ có lỗi I/O liên tục hoặc máy treo cứng, không dùng bài này thay cho quy trình ứng cứu chuyên biệt. Không lặp lại lệnh nặng chỉ để hoàn thành đủ biểu mẫu.

## 4. Chuẩn bị nơi lưu và cách ghi kết quả

### 4.1. Chọn nơi lưu không làm sự cố nặng hơn

Trước khi tạo hồ sơ, kiểm tra đích dự kiến:

```bash
findmnt -T "$HOME" -o TARGET,SOURCE,FSTYPE,OPTIONS
df -hT "$HOME"
df -i "$HOME"
```

`findmnt -T` tìm filesystem chứa đường dẫn. `df -hT` hiển thị dung lượng theo cách dễ đọc và loại filesystem; `df -i` xem inode thay vì số khối dữ liệu. [Ubuntu findmnt(8)](https://manpages.ubuntu.com/manpages/noble/man8/findmnt.8.html), [Ubuntu df(1)](https://manpages.ubuntu.com/manpages/noble/man1/df.1.html).

Chỉ dùng `$HOME` nếu đích còn chỗ, còn inode, ghi được và đáp ứng yêu cầu lưu giữ. Nếu nó cùng nằm trên filesystem đang đầy hoặc đang báo lỗi, chọn đích khác đã được phép sử dụng và kiểm tra lại. Không mặc định `/tmp`, `/run` hoặc thư mục bên trong container sẽ tồn tại sau reboot. Nếu không có đích an toàn, dùng bản ghi terminal trên máy quản trị đã được cấu hình từ trước; tránh dựng thêm dịch vụ truyền log trong lúc lỗi.

### 4.2. Bộ khung Bash để tránh mất lỗi thu thập

Mở Bash bằng tài khoản quản trị được cấp quyền. Chạy phần dưới **sau khi** xác nhận đích lưu; nếu tạo thư mục thất bại, dừng và chọn lại đích. Không chạy toàn bộ phiên shell bằng root nếu không cần.

```bash
export LC_ALL=C
umask 077

BASE="$HOME"  # Thay bằng đích đã kiểm tra nếu HOME không phù hợp
OUT=$(mktemp -d "$BASE/linux-incident-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")
printf 'Evidence directory: %s\n' "$OUT"

capture() {
    local name="$1"
    local rc
    shift
    {
        printf 'start_utc='
        date -u +%Y-%m-%dT%H:%M:%SZ
        printf 'command='
        printf '%q ' "$@"
        printf '\n'

        if timeout --kill-after=2s 10s "$@"; then
            rc=0
        else
            rc=$?
        fi

        printf '\nexit_status=%s\nend_utc=' "$rc"
        date -u +%Y-%m-%dT%H:%M:%SZ
    } > "$OUT/$name.txt" 2>&1
}
```

Hàm ghi cả stdout và stderr, không chỉ phần kết quả “đẹp”. Nó được dùng cho các lệnh quan sát hữu hạn bên dưới, **không** bọc lệnh sửa cấu hình hoặc khởi động lại dịch vụ.

`timeout` gửi TERM khi quá hạn và có thể gửi KILL sau khoảng `--kill-after`. Mã 124 thường chỉ hết thời gian; 127 chỉ không tìm thấy lệnh; 137 liên quan tín hiệu KILL. Đọc cả stderr, không quy tất cả mã khác 0 thành lỗi dịch vụ. [Ubuntu timeout(1)](https://manpages.ubuntu.com/manpages/noble/man1/timeout.1.html).

Giới hạn này không bảo đảm thu thập hoàn tất nếu kernel hoặc thiết bị bị kẹt. Nó cũng không giới hạn tuyệt đối số byte đầu ra. Quan sát dung lượng đích, bỏ bước không liên quan và không liên tục sinh thêm tiến trình khi máy đã quá tải. Hàm không tự báo “mọi thứ thành công”; phải đọc từng file và mã thoát.

## 5. Chụp hiện trạng tối thiểu

Các khối sau dùng chung biến `OUT` và hàm `capture` trong cùng phiên Bash. Dữ liệu được lấy tuần tự, không phải ảnh chụp nguyên tử tại một thời điểm.

### 5.1. Nhận diện máy và phiên khởi động

```bash
capture 01-host hostname
capture 02-os cat /etc/os-release
capture 03-kernel uname -a
capture 04-boot-id cat /proc/sys/kernel/random/boot_id
capture 05-uptime uptime
capture 06-local-time date --iso-8601=seconds
```

Khi bàn giao, ghi cả thời gian UTC ở đầu file và múi giờ địa phương. Nếu đồng hồ máy có thể sai, ghi nhận nghi vấn, đối chiếu với nguồn giám sát bên ngoài; chưa chỉnh giờ ngay trong bước thu thập.

Không trộn dữ liệu của hai máy chỉ vì hostname giống nhau. Ghi mã máy trong hệ thống quản lý của đơn vị và môi trường chạy. Trong container, kết quả có thể chỉ phản ánh namespace hiện tại; đừng tự suy ra đó là toàn bộ trạng thái máy chủ.

### 5.2. RAM, mẫu hoạt động và tiến trình

```bash
capture 10-memory free -h
capture 11-sample vmstat 1 5
capture 12-processes ps -eo pid,ppid,stat,etimes,pcpu,pmem,rss,comm --sort=-rss
```

- Với `free`, xem `available` thay vì kết luận hết RAM chỉ từ `free` thấp. Đây là ước tính bộ nhớ có thể dùng cho ứng dụng mới mà không cần swap. [Ubuntu free(1)](https://manpages.ubuntu.com/manpages/noble/man1/free.1.html).
- `vmstat 1 5` lấy năm báo cáo. Báo cáo đầu có các giá trị trung bình từ lúc boot; các báo cáo sau mô tả khoảng lấy mẫu. Các cột `si/so` phản ánh swap vào/ra; `wa` là thời gian chờ I/O. [Ubuntu vmstat(8)](https://manpages.ubuntu.com/manpages/jammy/man8/vmstat.8.html).
- `ps` cho ảnh chụp tiến trình; `rss` tính bằng KiB, `etimes` là tuổi tiến trình tính theo giây. `pcpu` là tỷ lệ CPU theo thời gian sống của tiến trình, không phải phép đo riêng một giây vừa qua. Dùng `comm` để tránh thu toàn bộ đối số lệnh có thể chứa bí mật. [Ubuntu ps(1)](https://manpages.ubuntu.com/manpages/noble/man1/ps.1.html).

Một giá trị cao là đầu mối, chưa phải nguyên nhân gốc. Cần ghép thời gian, triệu chứng và nhiều mẫu. Ví dụ, RAM khả dụng thấp cùng swap ra liên tục đáng điều tra hơn một giá trị cache lớn đơn lẻ.

Dữ liệu `/proc` phản ánh cấu trúc bên trong kernel; một số nhánh có thể thay đổi cấu hình chứ không chỉ đọc. Bài này chỉ đọc đúng đường dẫn nêu rõ, không ghi vào `/proc/sys`. [Tài liệu Linux kernel về proc](https://docs.kernel.org/filesystems/proc.html).

### 5.3. Filesystem liên quan đến lỗi

Ví dụ ứng dụng ghi dữ liệu vào `/var/lib`:

```bash
capture 20-space df -hT / /var "$BASE"
capture 21-inodes df -i / /var "$BASE"
capture 22-var-mount findmnt -T /var/lib -o TARGET,SOURCE,FSTYPE,OPTIONS
```

Thay đường dẫn theo vị trí dữ liệu thực của ứng dụng. Hai đường dẫn có thể cùng trỏ đến một filesystem; không cộng các dòng đó như những ổ độc lập. Đối chiếu cả dung lượng, inode và tùy chọn mount. Các kết quả trên chỉ nói về filesystem được quan sát, chưa xác định tệp nào tăng bất thường.

Không mở đầu bằng `du` đệ quy trên toàn bộ `/`, tìm mọi tệp hoặc chạy kiểm tra filesystem đang mount. Những bước chuyên sâu cần được chọn sau khi đã có đầu mối và đánh giá tải.

## 6. Giữ trạng thái dịch vụ và nhật ký đúng thời điểm

### 6.1. Dịch vụ cụ thể trước, tổng quan sau

`report-api.service` dưới đây là tên minh họa; thay bằng unit thật trước khi chạy:

```bash
UNIT="report-api.service"

capture 30-unit-status systemctl status "$UNIT" --no-pager --full -n 20
capture 31-unit-state systemctl show "$UNIT" \
    -p Id -p LoadState -p ActiveState -p SubState -p MainPID \
    -p Result -p ExecMainCode -p ExecMainStatus -p NRestarts
capture 32-failed-units systemctl --failed --no-pager --full
```

`status` phục vụ đọc nhanh; `show` lấy thuộc tính có cấu trúc. Trạng thái hiện tại không thay thế lịch sử các lần chạy cũ. Một dịch vụ đã failed có thể khiến lệnh `status` trả khác 0 dù việc đọc trạng thái đã thành công. [Tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Với dịch vụ người dùng, dùng đúng phạm vi `systemctl --user`; không chuyển sang sudo một cách máy móc vì như vậy có thể hỏi một service manager khác.

### 6.2. Lấy đoạn log quanh sự cố

Chỉ dùng các lệnh có sudo nếu tài khoản được cấp quyền. Nếu cần xác thực, thực hiện riêng theo quy định của đơn vị trước khi thu thập; `sudo -n` trong hàm không chờ nhập mật khẩu. Nếu quyền không đủ, giữ thông báo lỗi trong hồ sơ.

```bash
capture 40-unit-log sudo -n journalctl -b -u "$UNIT" \
    --since "20 minutes ago" -n 400 --utc -o short-iso-precise --no-pager
capture 41-kernel-log sudo -n journalctl -b -k \
    --since "20 minutes ago" -n 300 --utc -o short-iso-precise --no-pager
capture 42-boots sudo -n journalctl --list-boots --no-pager
```

`-b` chọn boot hiện tại, `-u` chọn unit, `-k` chọn thông điệp kernel. `-n` chỉ giữ số bản ghi cuối trong phạm vi lọc, nên phải ghi rõ phần bị giới hạn. Không chỉ lấy mức “error”: thông báo trước lỗi có thể quan trọng. [Tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Chọn lại cửa sổ theo thời điểm lỗi thực tế. “20 minutes ago” ở mỗi lệnh không tạo cùng một khoảng tuyệt đối; khi cần so khớp chặt, dùng cùng cặp `--since` và `--until` có ngày giờ, múi giờ rõ ràng. Nhật ký ứng dụng nằm ngoài journal chỉ được lấy đúng đoạn liên quan, không tự sao chép cả lịch sử.

Nếu journal trống, ghi “không thu được bản ghi trong phạm vi và quyền hiện tại”, không ghi “không có lỗi”. Nguyên nhân có thể là chọn sai thời gian, sai unit, thiếu quyền hoặc dữ liệu không còn được lưu.

## 7. Chỉ mở rộng theo giả thuyết

### 7.1. Khi nghi mạng

```bash
capture 50-addresses ip -brief address show
capture 51-links ip -s link show
capture 52-routes4 ip -4 route show table main
capture 53-routes6 ip -6 route show table main
capture 54-listeners sudo -n ss -lntup
```

`ip -brief` rút gọn thông tin địa chỉ; `-s` thêm thống kê liên kết. Các lệnh trên dùng nhánh `show`, không đổi trạng thái mạng. [Ubuntu ip(8)](https://manpages.ubuntu.com/manpages/noble/man8/ip.8.html).

`ss -lntup` xem socket TCP/UDP đang lắng nghe, giữ số cổng và thông tin tiến trình trong phạm vi quyền cho phép. Có listener không chứng minh dịch vụ truy cập được từ bên ngoài. [Ubuntu ss(8)](https://manpages.ubuntu.com/manpages/noble/man8/ss.8.html).

Bảng main không bao quát mọi policy routing; nếu máy dùng nhiều bảng, VRF hoặc container, ghi rõ phạm vi thiếu và thu thêm theo thiết kế mạng đã biết. Trên Ubuntu dùng systemd-resolved, có thể ghi `resolvectl status` nếu vấn đề liên quan phân giải tên; không cài thêm công cụ chỉ để hoàn thành danh sách.

Không chạy `netplan apply`, đổi route hoặc khởi động lại mạng trước khi lưu địa chỉ và đường đi hiện tại. Khi làm qua SSH, phải có đường truy cập dự phòng được xác nhận trước bất kỳ thay đổi mạng nào.

### 7.2. Khi chuẩn bị sửa cấu hình

Giữ riêng ba lớp thông tin:

1. **Tệp trên đĩa:** bản cấu hình và drop-in trước khi sửa.
2. **Trạng thái mà trình quản lý đang biết:** thuộc tính unit và đường dẫn nạp.
3. **Hiện trạng vận hành:** tiến trình, listener và lỗi thực tế.

Ví dụ quan sát nguồn cấu hình của unit:

```bash
capture 60-unit-files systemctl cat "$UNIT" --no-pager
capture 61-unit-paths systemctl show "$UNIT" -p FragmentPath -p DropInPaths
```

`systemctl cat` in tệp unit và drop-in trên đĩa; chúng có thể khác cấu hình manager đã nạp nếu tệp vừa đổi mà chưa daemon-reload. [systemctl: lệnh cat](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Chỉ sao lưu tệp đã xác định là liên quan, vào thư mục riêng được bảo vệ; ghi đường dẫn gốc và mã băm. Không thu tràn lan biến môi trường, nội dung khóa riêng, toàn bộ home hoặc toàn bộ cấu hình mạng. Unit, Netplan và log đều có thể chứa thông tin nhạy cảm. Mã băm hỗ trợ nhận biết thay đổi nội dung, không tự chứng minh tính xác thực của nguồn.

Không dùng “đồng bộ lại” cấu hình như một thao tác quan sát. `daemon-reload`, reload dịch vụ và áp dụng Netplan đều là các bước can thiệp, cần có lý do riêng.

## 8. Ví dụ xuyên suốt: API lỗi khi ghi dữ liệu

### 8.1. Đề bài

Một máy Ubuntu 24.04 LTS tên `app-01` chạy `report-api.service`. Lúc **09:40 ngày 15/06/2026, UTC+07:00**, người vận hành phát hiện API không xử lý được yêu cầu. SSH vẫn hoạt động. Dữ liệu ứng dụng nằm dưới `/var/lib/report-api`.

Người vận hành chưa xác nhận thay đổi cấu hình gần nhất. Đề xuất ban đầu là “restart dịch vụ, nếu chưa hết thì reboot”. Bạn có quyền đọc trạng thái hệ thống và có hai phút để thu thập trước khi nhóm quyết định biện pháp khôi phục.

Đích `/home/operator` đã được kiểm tra là filesystem riêng, còn đủ chỗ và không có cảnh báo I/O. Không có yêu cầu lấy nội dung dữ liệu khách hàng.

**Yêu cầu:** chọn bằng chứng tối thiểu, giải thích giả thuyết ưu tiên và nêu điều gì chưa được chứng minh. Không thực hiện sửa chữa.

### 8.2. Dữ liệu thu được

Các dòng dưới là **dữ liệu mô phỏng đã rút gọn**, không phải kết quả chạy trên một máy thật.

Thời gian bắt đầu thu thập: `2026-06-15T02:42:00Z`, tức 09:42 UTC+07:00. Boot ID được lưu trong hồ sơ và không đổi giữa các lần lấy mẫu.

```text
# systemctl show report-api.service
ActiveState=failed
SubState=failed
MainPID=0
Result=exit-code
ExecMainStatus=1

# journal của report-api.service, hiển thị UTC
2026-06-15T02:39:58.120000+00:00 app-01 report-api[2418]:
cannot write /var/lib/report-api/state.json: No space left on device

# df -hT /var /home/operator
Filesystem            Type  Size  Used Avail Use% Mounted on
/dev/mapper/vg-var    ext4   20G   20G     0 100% /var
/dev/mapper/vg-home   ext4   40G  3.0G   35G   8% /home

# df -i /var
Filesystem            Inodes  IUsed   IFree IUse% Mounted on
/dev/mapper/vg-var    1310720 140000 1170720   11% /var

# findmnt -T /var/lib/report-api -o TARGET,SOURCE,FSTYPE,OPTIONS
TARGET SOURCE              FSTYPE OPTIONS
/var   /dev/mapper/vg-var   ext4   rw,relatime

# free -h, phần liên quan
Mem:  total=7.7Gi  available=5.8Gi
```

### 8.3. Tự đối chiếu

**Bằng chứng nên giữ trước restart:**

- Unit failed và mã thoát, thay vì chỉ lời báo “API không chạy”.
- Đoạn log trước thời điểm phát hiện, không chỉ log sau 09:40.
- Dung lượng và inode của đúng filesystem chứa đường dẫn ghi.
- Mẫu bộ nhớ, tiến trình, log kernel ngắn để không bỏ sót vấn đề đồng thời.
- Mốc giờ, boot ID, lệnh đã chạy và các giới hạn thu thập.

**Suy luận ưu tiên từ dữ liệu mô phỏng:** ứng dụng thất bại khi ghi vào `/var`, đồng thời filesystem đó không còn dung lượng khả dụng trong kết quả `df`. Inode chưa đầy. Vì vậy, ưu tiên điều tra thiếu dung lượng trên `/var`, không ưu tiên sửa cấu hình ứng dụng chỉ vì dịch vụ failed.

**Chưa chứng minh được:**

- Tệp hoặc tiến trình nào làm tăng dung lượng.
- Vì sao cơ chế lưu giữ, xoay vòng hoặc cảnh báo không ngăn sự cố.
- Có quota, giới hạn riêng hay lỗi đồng thời nào khác hay không.
- Khởi động lại có khôi phục được ứng dụng hay chỉ làm mất thêm dấu vết.

Số RAM khả dụng trong mẫu không ủng hộ giả thuyết thiếu RAM **ở thời điểm lấy mẫu**; nó không loại trừ một đợt thiếu RAM trước đó. Tùy chọn `rw` cũng không chứng minh ổ đĩa hoàn toàn khỏe.

Bản bàn giao có thể viết:

> 09:42 UTC+07:00: report-api failed, exit status 1. Log lúc 09:39:58 báo không ghi được state.json vì hết chỗ. /var có Avail=0, inode dùng 11%, đang mount rw. Chưa xác định nguồn tăng dung lượng; chưa sửa cấu hình, restart hoặc xóa dữ liệu. Hồ sơ nằm ở đích lưu riêng đã kiểm tra.

Bước tiếp theo là điều tra tăng trưởng dung lượng có giới hạn, thống nhất cách giải phóng hoặc mở rộng phù hợp chính sách, rồi đo lại. Không xóa log hay dữ liệu ứng dụng một cách tùy tiện. Reboot không thay thế việc tìm nguyên nhân filesystem đầy.

## 9. Kiểm tra hồ sơ trước khi can thiệp

Không coi việc tạo được thư mục là đã thu thập thành công.

```bash
ls -lh "$OUT"
grep -H '^exit_status=' "$OUT"/*.txt
```

Đọc các file quan trọng, kiểm tra kết quả không rỗng ngoài phần tiêu đề, không chỉ chứa “permission denied”, “command not found” hoặc thông báo timeout. Nếu một lệnh thiếu, ghi rõ rồi tiếp tục phần có thể làm; không cài gói để che chỗ thiếu.

Thêm bản ghi ngắn, có thể bằng trình soạn thảo, theo mẫu:

```text
Máy / môi trường:
Triệu chứng và phạm vi ảnh hưởng:
Phát hiện lúc / múi giờ:
Thay đổi gần nhất đã xác nhận:
Bắt đầu - kết thúc thu thập:
Boot ID:
Quan sát đã xác nhận:
Giả thuyết ưu tiên và bằng chứng:
Điều chưa biết / lệnh lỗi / dữ liệu bị giới hạn:
Đích lưu và người được phép đọc:
Can thiệp dự kiến / người quyết định / tiêu chí kiểm tra:
```

Giữ bản gốc trong phạm vi được phép. Khi cần gửi cho nhóm hỗ trợ, tạo bản sao đã che dữ liệu nhạy cảm và ghi rõ đã che trường nào. Không đăng cả hồ sơ lên diễn đàn công khai; tên máy, IP nội bộ, đường dẫn, tài khoản và log có thể tiết lộ thông tin riêng.

Nếu sắp reboot và hồ sơ chỉ nằm ở nơi lưu tạm, phải chuyển sang đích bền vững đã được phê duyệt, rồi xác nhận bản chuyển đọc được. Không tuyên bố đã lưu an toàn chỉ vì lệnh sao chép không hiện lỗi.

## 10. So sánh sau thay đổi

1. Ghi chính xác thay đổi gì, ai thực hiện và lúc nào.
2. Chỉ đổi một yếu tố mỗi lần nếu tình huống cho phép.
3. Thu lại cùng phép đo vào **thư mục mới**, không ghi đè dữ liệu trước sửa.
4. Đánh giá cả trạng thái dịch vụ lẫn chức năng mà người dùng thực sự cần.
5. Ghi kết quả khôi phục và phần nguyên nhân vẫn chưa rõ.

Sau reboot, có thể thử đọc boot trước bằng `journalctl -b -1` **nếu journal còn giữ dữ liệu**. Không xem đây là phương án thay thế việc lấy bằng chứng trước reboot. [journalctl: lựa chọn boot](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Một dịch vụ chuyển sang active chưa đủ để kết luận đã sửa xong. Ví dụ xuyên suốt cần kiểm tra ứng dụng ghi được theo phép thử đã được phép, dung lượng còn ổn định và triệu chứng của người dùng đã hết. Phép thử có tạo dữ liệu phải được chuẩn bị riêng, không lẫn vào bộ lệnh quan sát.

## 11. Lỗi thường gặp

| Thói quen | Cách làm phù hợp hơn |
| --- | --- |
| Reboot ngay vì muốn “làm sạch” | Lấy bộ tối thiểu trước, hoặc ghi lý do khẩn cấp không thể chờ |
| Chụp màn hình một dòng lỗi | Giữ bản chữ có thời gian, câu lệnh và đoạn ngữ cảnh |
| Chỉ lưu stdout | Giữ stderr và mã thoát, kể cả thiếu quyền |
| Coi một mẫu tài nguyên là nguyên nhân | Đặt cạnh thời gian, log và mẫu kế tiếp |
| Thu cả hệ thống cho mọi lỗi | Đi từ dịch vụ và tài nguyên liên quan |
| Xóa log để có chỗ xuất log | Chọn đích khác, bảo toàn dữ liệu trước |
| Sao lưu cấu hình sau khi đã sửa | Lưu bản trước sửa, rồi ghi thay đổi riêng |
| Chia sẻ nguyên bản cho mọi người | Kiểm tra người nhận, tối thiểu hóa và che bản sao |

## 12. Bài tập ngắn

Một đồng nghiệp gửi đúng hai thông tin: “dịch vụ failed” và “sau reboot thì chạy lại”.

1. Thiếu những dữ kiện nào để phân biệt lỗi ứng dụng, tài nguyên và phụ thuộc?
2. Nếu chỉ có 60 giây, bạn bỏ bước nào và giữ bước nào?
3. Vì sao không thể kết luận reboot đã giải quyết nguyên nhân?
4. Hồ sơ lưu ở `/run` cần được xử lý thế nào trước reboot?

**Gợi ý tự kiểm tra:** ưu tiên giờ, boot, trạng thái và log của đúng dịch vụ, cùng phép đo tài nguyên liên quan. Bỏ mở rộng chưa có giả thuyết, không bỏ việc ghi giới hạn. Khôi phục hoạt động và xác định nguyên nhân là hai kết quả khác nhau. Hồ sơ cần được đưa sang đích bền vững được phép và xác nhận đọc lại.

**Điểm nhớ:** trước khi thay đổi hệ thống, hãy giữ đủ hiện trạng để giải thích vì sao mình thay đổi nó và cách kiểm chứng thay đổi có hiệu quả.

