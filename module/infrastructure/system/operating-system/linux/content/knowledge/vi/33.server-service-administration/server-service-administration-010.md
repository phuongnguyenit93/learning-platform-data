# Thiết lập health check, giám sát tài nguyên và cảnh báo cơ bản

## Mục tiêu và phạm vi

Trong chương **Dịch vụ máy chủ** của module **OPERATING_SYSTEM_LINUX**, bài này xây dựng một lớp quan sát tối thiểu cho dịch vụ Linux do bạn quản trị: biết dịch vụ còn đáp ứng hay không, nhận ra tài nguyên đang cạn và ghi nhận cảnh báo có thể xử lý.

Môi trường thực hành là Ubuntu Server dùng systemd. Các ý tưởng áp dụng được cho nhiều bản phân phối, nhưng tên gói, phiên bản tiện ích và cách lưu log cần kiểm tra tại máy. Chỉ kiểm tra máy, cổng và dịch vụ bạn sở hữu hoặc được phép vận hành. Không quét mạng, tạo tải lớn, làm đầy đĩa hay cố tình dừng dịch vụ thật để thử cảnh báo.

Sau bài này, bạn cần phân biệt được:

- Tiến trình đang chạy với dịch vụ thực sự phục vụ được yêu cầu.
- Số đo hiện tại với lịch sử số đo.
- Điều kiện bất thường với cảnh báo đã đến được người chịu trách nhiệm.
- Dịch vụ được giám sát hỏng với chính bộ kiểm tra hỏng.

## 1. Xác định thế nào là khỏe

Một health check có ích phải có **đối tượng, phép thử, điều kiện thành công và thời hạn**. Câu “máy vẫn ping được” không chứng minh ứng dụng hoạt động.

| Lớp kiểm tra | Câu hỏi cần trả lời | Giới hạn |
| --- | --- | --- |
| Máy chủ | Máy có thể được liên lạc từ vị trí quan sát không? | ICMP có thể bị chặn; phản hồi ICMP không chứng minh HTTP hoặc cơ sở dữ liệu khỏe |
| Trình quản lý dịch vụ | Unit có ở trạng thái mong muốn không? | `active` không đồng nghĩa ứng dụng nhận và xử lý đúng yêu cầu |
| Cổng | Có tiến trình lắng nghe đúng địa chỉ/cổng không? | Kết nối TCP thành công chưa xác nhận nghiệp vụ |
| HTTP/giao thức ứng dụng | Yêu cầu kiểm tra có thành công trong thời hạn không? | Trang tĩnh có thể trả 200 dù phụ thuộc phía sau đã hỏng |
| Luồng người dùng | Một thao tác đọc an toàn có hoàn tất qua đường truy cập thực tế không? | Phải giới hạn chi phí, tránh ghi dữ liệu hoặc tạo giao dịch |

Phân biệt hai mục đích:

- **Liveness**: tiến trình còn hoạt động hay bị kẹt? Không nên gắn mọi sự cố phụ thuộc tạm thời với hành động khởi động lại.
- **Readiness**: phiên bản này đã sẵn sàng nhận yêu cầu chưa? Có thể cần kiểm tra một số phụ thuộc thiết yếu với thời hạn ngắn.

Endpoint kiểm tra nên nhỏ, không có tác dụng phụ và không trả bí mật, chuỗi kết nối hay stack trace. Quy ước rõ rằng HTTP 200 có nghĩa gì; 302 đến trang đăng nhập, 401 do thiếu quyền và 503 do chưa sẵn sàng là các kết quả khác nhau. Với HTTPS, xác thực chứng chỉ bình thường; không thêm `-k` để biến lỗi TLS thành kết quả khỏe.

Kiểm tra tại `127.0.0.1` giúp cô lập ứng dụng trên máy. Nó không đi qua DNS công cộng, cân bằng tải, đường mạng của khách hàng hoặc chứng chỉ ở proxy phía trước. Vì vậy cần thêm điểm quan sát bên ngoài khi dịch vụ được công bố ra mạng.

## 2. Thu thập tài nguyên theo câu hỏi chẩn đoán

Bắt đầu bằng một bộ số đo nhỏ, gắn với đường phục vụ của ứng dụng. Các lệnh dưới đây chỉ đọc trạng thái. Thay `myapp.service` bằng unit thực tế đã được phép quản trị.

```bash
systemctl is-active myapp.service
systemctl show myapp.service -p ActiveState -p SubState -p Result
systemctl --failed
ss -lnt
uptime
nproc
free -h
vmstat 1 5
df -h / /var
df -i / /var
```

Dùng `systemctl show` khi cần lấy thuộc tính cho công cụ, thay vì phân tích bảng hiển thị dành cho con người. `systemctl --failed` chỉ liệt kê unit đã thất bại; nó không phải danh sách mọi dịch vụ không khỏe. Xem [tài liệu systemctl chính thức](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

| Nhóm | Nên theo dõi | Cách đọc và bước tiếp theo |
| --- | --- | --- |
| CPU | Mức sử dụng theo thời gian, hàng đợi chạy, độ trễ ứng dụng | Đợt tăng ngắn khi chạy tác vụ có thể bình thường. Load average không phải phần trăm CPU; cần đối chiếu số CPU và hoạt động chờ I/O |
| RAM | Bộ nhớ khả dụng, hoạt động swap, sự kiện hết bộ nhớ | Không kết luận thiếu RAM chỉ từ cột `free` thấp; Linux dùng RAM làm cache |
| Dung lượng | Phần trăm sử dụng và dung lượng còn lại trên từng filesystem cần thiết | Kiểm tra cả nơi chứa dữ liệu, log và thư mục tạm thực tế; đừng chỉ kiểm tra `/` |
| Inode | Tỷ lệ inode còn lại | Có thể hết khả năng tạo file dù vẫn còn dung lượng theo byte |
| I/O | Độ trễ đọc/ghi, hàng đợi, tác động đến yêu cầu | Nhiều I/O chưa chắc là lỗi; ưu tiên xác minh độ trễ và tiến độ công việc |
| Mạng | Lỗi kết nối, mất gói, lỗi DNS/TLS ở đường truy cập đã xác định | Cổng đang mở không đủ để kết luận đường truy cập người dùng khỏe |
| Ứng dụng | Tỷ lệ lỗi, độ trễ, lượng yêu cầu và độ mới của kết quả | Các số đo này cho biết người dùng có bị ảnh hưởng hay không |

`MemAvailable` trong `/proc/meminfo` là ước lượng RAM còn dùng được cho ứng dụng mới mà chưa cần swap, không đơn thuần là RAM hoàn toàn trống. Định nghĩa này được mô tả trong [tài liệu /proc của nhân Linux](https://www.kernel.org/doc/html/latest/filesystems/proc.html). Trên container, cần đối chiếu thêm giới hạn bộ nhớ của container; số liệu toàn máy có thể không phản ánh phần tài nguyên ứng dụng được phép dùng.

Một ảnh chụp không cho biết xu hướng. Với máy chủ, lưu số đo cùng thời điểm, đơn vị, hostname, dịch vụ và vị trí kiểm tra. Lấy mẫu theo nhịp phù hợp, chẳng hạn mỗi phút cho dung lượng, rồi so với giờ cao điểm và chu kỳ sao lưu. Không cộng tỷ lệ phần trăm của các filesystem khác nhau thành một tỷ lệ chung.

## 3. Đặt chính sách cảnh báo trước khi viết script

Mỗi cảnh báo cần trả lời: **ai xử lý, xử lý trong bao lâu và bắt đầu từ đâu?** Một ngưỡng không có người nhận hoặc hành động tiếp theo chỉ tạo tiếng ồn.

Các giá trị sau là **đề xuất cho phòng thực hành**, không phải ngưỡng chuẩn của Ubuntu:

| Điều kiện | Cách chống nhiễu | Hướng xử lý |
| --- | --- | --- |
| Endpoint sai mã HTTP hoặc vượt thời hạn | Ba lần kiểm tra liên tiếp thất bại; chỉ phát sự kiện khi chuyển sang bất thường | Kiểm tra log ứng dụng, phụ thuộc và thay đổi gần nhất |
| Filesystem đạt 85% | Ba mẫu liên tiếp ở mức từ 85%; chỉ đóng cảnh báo sau hai mẫu không quá 80% | Xác định tốc độ tăng, hạn lưu dữ liệu và phương án mở rộng |
| RAM khả dụng dưới 10% trong 5 phút | Đối chiếu swap, lỗi cấp phát và độ trễ | Tìm tiến trình tăng bộ nhớ; không tự động xóa cache |
| Bộ kiểm tra không chạy hoặc không có dữ liệu mới | Một hệ thống độc lập theo dõi thời điểm mẫu gần nhất | Kiểm tra timer, quyền, lỗi script và khả năng ghi trạng thái |

Ba mẫu cách nhau khoảng một phút không có nghĩa đã quan sát liên tục đủ ba phút. Sự cố có thể bắt đầu ngay trước hoặc sau một lần lấy mẫu. Thời gian phát hiện còn gồm thời hạn của phép thử, lịch thực thi và độ trễ gửi thông báo.

Hai cơ chế khác nhau cần dùng đúng:

- **Duy trì điều kiện**: chỉ báo sau nhiều mẫu xấu, tránh phản ứng với một lỗi thoáng qua.
- **Hysteresis**: dùng ngưỡng mở và đóng khác nhau, như 85% và 80%, tránh cảnh báo bật tắt quanh một mốc.

Thông báo nên có tên máy, dịch vụ, phép kiểm tra, giá trị và đơn vị, thời điểm, mức độ, thời gian duy trì và đường dẫn hướng dẫn xử lý. Không đưa token, nội dung phản hồi nhạy cảm hoặc dữ liệu khách hàng vào thông báo.

Ưu tiên triệu chứng tác động đến người dùng; không gọi người trực cho mọi đợt CPU tăng nếu dịch vụ vẫn đáp ứng tốt. Tài liệu [thực hành cảnh báo của Prometheus](https://prometheus.io/docs/practices/alerting/) cũng nhấn mạnh cảnh báo đơn giản, có hành động xử lý và giám sát chính hệ thống giám sát.

## 4. Ví dụ xuyên suốt: kiểm tra HTTP nội bộ và dung lượng gốc

### 4.1. Điều kiện thực hành và thiết kế

Ví dụ dành cho một VM Ubuntu thử nghiệm:

- systemd là trình quản lý dịch vụ.
- Có ứng dụng thử nghiệm do bạn quản trị tại `http://127.0.0.1:8080/healthz`; hợp đồng của endpoint là trả đúng HTTP 200 khi sẵn sàng.
- Có Bash, `curl`, `df`, `awk` và `mv`. Nếu thiếu curl, cài từ kho Ubuntu đã cấu hình bằng `sudo apt update` rồi `sudo apt install curl`.
- Các tên `linux-healthcheck` dưới đây chưa thuộc về cấu hình khác. Nếu đã tồn tại, dừng và đối chiếu trước khi chỉnh sửa.

Không cần cài một web server mới để hiểu ví dụ. Nếu chưa có endpoint được phép kiểm tra, chuẩn bị ứng dụng thử nghiệm trước hoặc chỉ dùng chế độ mô phỏng ở phần kiểm chứng. Không tự thay URL bằng hệ thống của người khác.

Luồng thực thi:

```text
linux-healthcheck.timer
          |
          v
linux-healthcheck.service (oneshot, tài khoản động)
          |
          +--> HTTP GET cục bộ, giới hạn 5 giây
          +--> đọc mức sử dụng filesystem /
          |
          v
hai bộ đếm riêng + trạng thái lưu qua các lần chạy
          |
          v
journal: mẫu đo, chuyển sang cảnh báo, phục hồi
```

Đây là **cảnh báo cục bộ qua journal**, chưa phải thông báo email, chat hay gọi người trực. Nó không tự khởi động lại ứng dụng hoặc xóa file.

### 4.2. Script kiểm tra

Tạo `/usr/local/libexec/linux-healthcheck` bằng trình soạn thảo có quyền quản trị. Nội dung đầy đủ:

```bash
#!/bin/bash
set -Eeuo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
export LC_ALL=C
umask 077

trap 'printf "<3>event=checker_error line=%s\n" "$LINENO" >&2' ERR
: "${STATE_DIRECTORY:?Run through linux-healthcheck.service}"

# Mỗi phép kiểm tra giữ trạng thái riêng.
update_check() {
    local name="$1" observation="$2"
    local file="$STATE_DIRECTORY/$name.state"
    local state=ok failures=0 successes=0

    if [[ -f "$file" ]]; then
        read -r state failures successes < "$file"
    fi
    if [[ ! "$state" =~ ^(ok|firing)$ ||
          ! "$failures" =~ ^[0-3]$ ||
          ! "$successes" =~ ^[0-2]$ ]]; then
        printf '<3>event=checker_error check=%s reason=invalid_state\n' "$name"
        exit 2
    fi

    case "$observation" in
        bad)
            successes=0
            if (( failures < 3 )); then failures=$((failures + 1)); fi
            if (( failures == 3 )) && [[ "$state" == ok ]]; then
                state=firing
                printf '<3>event=alert check=%s state=firing\n' "$name"
            fi
            ;;
        good)
            failures=0
            if (( successes < 2 )); then successes=$((successes + 1)); fi
            if (( successes == 2 )) && [[ "$state" == firing ]]; then
                state=ok
                printf '<6>event=recovered check=%s state=ok\n' "$name"
            fi
            ;;
        hold)
            failures=0
            successes=0
            ;;
        *) exit 2 ;;
    esac

    printf '%s %s %s\n' "$state" "$failures" "$successes" > "$file.tmp"
    mv -- "$file.tmp" "$file"
}

mode="${HC_TEST_MODE:-live}"
http_observation=bad
curl_exit=0

case "$mode" in
    live)
        http_code=000
        if http_code=$(curl -q --silent --output /dev/null \
            --write-out '%{http_code}' --noproxy '*' \
            --connect-timeout 2 --max-time 5 \
            'http://127.0.0.1:8080/healthz' 2>/dev/null); then
            if [[ "$http_code" == 200 ]]; then http_observation=good; fi
        else
            curl_exit=$?
        fi
        disk_pct=$(df --output=pcent / | awk 'NR == 2 {gsub(/%/, ""); print $1}')
        ;;
    bad)
        http_code=503
        disk_pct=90
        ;;
    good)
        http_code=200
        http_observation=good
        disk_pct=70
        ;;
    *) printf '<3>event=checker_error reason=invalid_mode\n'; exit 2 ;;
esac

if [[ ! "$disk_pct" =~ ^[0-9]{1,3}$ ]] || (( disk_pct > 100 )); then
    printf '<3>event=checker_error reason=invalid_disk_sample\n'
    exit 2
fi

disk_observation=hold
if (( disk_pct >= 85 )); then
    disk_observation=bad
elif (( disk_pct <= 80 )); then
    disk_observation=good
fi

printf '<6>event=sample mode=%s http_code=%s curl_exit=%s disk_root_pct=%s\n' \
    "$mode" "$http_code" "$curl_exit" "$disk_pct"
update_check http "$http_observation"
update_check disk_root "$disk_observation"
```

Các điểm quan trọng:

- Dùng GET đúng endpoint; không thay bằng HEAD nếu ứng dụng chưa hỗ trợ.
- Kiểm tra cả mã thoát curl lẫn mã HTTP. Curl mặc định không xem mọi mã HTTP lỗi là lỗi truyền tải.
- Không tự theo chuyển hướng; 302 không bị hiểu thành 200 cuối chuỗi.
- `--connect-timeout 2` giới hạn pha kết nối; `--max-time 5` giới hạn toàn bộ lượt truyền. `-q` ở vị trí đầu bỏ cấu hình curl mặc định; `--noproxy '*'` giữ phép thử loopback không đi qua proxy. Xem [tài liệu curl](https://curl.se/docs/manpage.html).
- Hai bộ đếm độc lập tránh cộng lỗi HTTP và lỗi đĩa thành ba lần thất bại của một phép kiểm tra.
- Trong khoảng 81–84%, trạng thái cảnh báo đĩa được giữ, nhưng các chuỗi đếm bị ngắt.
- Script trả thành công khi đã lấy và đánh giá mẫu, kể cả mẫu xấu. Lỗi chạy script hoặc lỗi đọc/ghi là một loại sự cố khác.
- Chế độ `bad` và `good` chỉ sinh dữ liệu mô phỏng, không gây lỗi ứng dụng hay thay dung lượng thật.

Sau khi lưu, đặt quyền và kiểm tra cú pháp:

```bash
sudo chown root:root /usr/local/libexec/linux-healthcheck
sudo chmod 0755 /usr/local/libexec/linux-healthcheck
sudo /bin/bash -n /usr/local/libexec/linux-healthcheck
```

Không chạy script trực tiếp song song với service. Thư mục trạng thái và tính tuần tự trong ví dụ được giao cho systemd.

### 4.3. Service và timer

Tạo `/etc/systemd/system/linux-healthcheck.service`:

```ini
[Unit]
Description=Local HTTP and root filesystem health check

[Service]
Type=oneshot
ExecStart=/usr/local/libexec/linux-healthcheck
TimeoutStartSec=15s
DynamicUser=yes
StateDirectory=linux-healthcheck
StateDirectoryMode=0700
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
StandardOutput=journal
StandardError=journal
SyslogLevelPrefix=yes
```

`StateDirectory=` cung cấp thư mục ghi trạng thái và biến môi trường `STATE_DIRECTORY`. Khác với thư mục runtime mặc định, nó không bị xóa khi một lượt oneshot kết thúc. `DynamicUser=` tránh cho script chạy với tài khoản root; các hạn chế ghi không ngăn script ghi vào thư mục trạng thái được khai báo. `SyslogLevelPrefix=yes` cho phép tiền tố `<3>` và `<6>` chọn mức lỗi và thông tin cho từng dòng. Đây là các cơ chế của [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

Không thêm `PrivateNetwork=yes` trong cấu hình này: nó sẽ tách mạng và làm loopback của bộ kiểm tra khác với loopback chứa ứng dụng trên máy.

Tạo `/etc/systemd/system/linux-healthcheck.timer`:

```ini
[Unit]
Description=Run local health check periodically

[Timer]
OnBootSec=1min
OnUnitInactiveSec=1min
AccuracySec=5s
Unit=linux-healthcheck.service

[Install]
WantedBy=timers.target
```

Timer chờ khoảng một phút sau khi lượt service trước kết thúc. Đây không phải lịch chính xác theo từng phút đồng hồ. `AccuracySec=` cho phép một cửa sổ thực thi; systemd không tạo lượt service mới nếu unit mục tiêu vẫn đang hoạt động. Xem [systemd.timer](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html).

Không dùng `RemainAfterExit=yes`: một oneshot đã kết thúc cần quay về trạng thái không hoạt động để có thể được kích hoạt lại theo thiết kế này. `TimeoutStartSec=` đặt giới hạn cho cả lượt kiểm tra. Xem [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

### 4.4. Nạp và xác minh

```bash
sudo systemd-analyze verify \
  /etc/systemd/system/linux-healthcheck.service \
  /etc/systemd/system/linux-healthcheck.timer
sudo systemctl daemon-reload
sudo systemctl start linux-healthcheck.service
sudo journalctl -u linux-healthcheck.service -n 30 --no-pager
sudo systemctl enable --now linux-healthcheck.timer
systemctl list-timers --all linux-healthcheck.timer
```

Chỉ bật timer sau khi kiểm tra cú pháp và lượt chạy thủ công hoàn tất. `systemd-analyze verify` không chứng minh URL đúng hoặc thông báo đã đến người nhận.

Sau lượt chạy tốt, oneshot có thể hiện `inactive (dead)`. Đối chiếu `Result=success`, mã thoát của tiến trình và log thay vì đòi unit này luôn `active`:

```bash
systemctl show linux-healthcheck.service -p Result -p ExecMainStatus
sudo journalctl -u linux-healthcheck.service --since '15 minutes ago' --no-pager
sudo journalctl -u linux-healthcheck.service -p err --since '15 minutes ago' --no-pager
```

`journalctl` hỗ trợ lọc theo unit, khoảng thời gian và mức ưu tiên; chi tiết tại [tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Một dòng mẫu khi chạy thật có dạng:

```text
event=sample mode=live http_code=200 curl_exit=0 disk_root_pct=42
```

Giá trị trên chỉ minh họa định dạng, không phải kết quả đã đo trên máy của bạn.

### 4.5. Thử cảnh báo mà không gây sự cố

Chỉ làm trên VM thực hành và khi chưa nối các sự kiện này vào kênh thông báo thật. Tạm dừng timer để không có lượt tự động xen giữa phép thử:

```bash
sudo systemctl stop linux-healthcheck.timer
sudo install -d -m 0755 /run/systemd/system/linux-healthcheck.service.d
sudo tee /run/systemd/system/linux-healthcheck.service.d/test.conf >/dev/null <<'EOF'
[Service]
Environment=HC_TEST_MODE=bad
EOF
sudo systemctl daemon-reload
for i in 1 2 3; do
    sudo systemctl start linux-healthcheck.service
done
sudo journalctl -u linux-healthcheck.service -n 30 --no-pager
```

Kỳ vọng: mẫu có `mode=bad`; khi đạt chuỗi ba mẫu xấu, mỗi phép kiểm tra phát một dòng `event=alert`. Nếu trạng thái từ lần thử trước đã là `firing`, không có cảnh báo mở mới. Chạy lại thêm một lượt xấu không được phát lại cùng sự kiện chuyển trạng thái.

Chuyển sang dữ liệu tốt:

```bash
sudo tee /run/systemd/system/linux-healthcheck.service.d/test.conf >/dev/null <<'EOF'
[Service]
Environment=HC_TEST_MODE=good
EOF
sudo systemctl daemon-reload
for i in 1 2; do
    sudo systemctl start linux-healthcheck.service
done
sudo journalctl -u linux-healthcheck.service -n 30 --no-pager
```

Kỳ vọng: sau hai mẫu tốt, có `event=recovered` cho từng phép kiểm tra từng bị cảnh báo. Các mẫu mô phỏng vẫn ghi rõ `mode=good`.

**Bắt buộc bỏ chế độ thử** rồi xác nhận quay lại mẫu thật:

```bash
sudo rm -- /run/systemd/system/linux-healthcheck.service.d/test.conf
sudo systemctl daemon-reload
sudo systemctl start linux-healthcheck.service
sudo journalctl -u linux-healthcheck.service -n 10 --no-pager
sudo systemctl start linux-healthcheck.timer
```

Chỉ xóa đúng file thử vừa tạo, không xóa các drop-in khác. Kiểm tra log có `mode=live` trước khi coi việc thử đã kết thúc. Nếu chưa có endpoint thật, không bật lại timer cho đến khi chuẩn bị xong.

## 5. Từ log cảnh báo đến người xử lý

Ví dụ vừa rồi thực hiện khâu phát hiện và lưu sự kiện. Để thành hệ thống cảnh báo vận hành, cần thêm:

1. **Thu thập**: chuyển log hoặc số đo đến nơi độc lập với máy đang được theo dõi.
2. **Đánh giá và định tuyến**: phân biệt sự cố ứng dụng, tài nguyên và lỗi bộ kiểm tra; chọn người nhận theo dịch vụ và mức độ.
3. **Gửi và theo dõi**: kiểm tra việc gửi thành công, có cơ chế thử lại và biết ai chịu trách nhiệm.
4. **Phục hồi và bảo trì**: gửi trạng thái đã phục hồi; tạm ngưng thông báo có thời hạn khi bảo trì có chủ đích.

Nếu chỉ đọc journal sau khi có sự cố, bạn chưa có cảnh báo chủ động. Một dòng log đã ghi cũng không chứng minh email hoặc tin nhắn đã được giao. Không ghi webhook hoặc mật khẩu trực tiếp vào script; đặt thông tin xác thực trong cơ chế quản lý bí mật với quyền đọc tối thiểu.

Ví dụ chỉ ghi sự kiện khi chuyển trạng thái và có thể mất sự kiện ra ngoài nếu nơi nhận ngừng hoạt động đúng lúc đó. Một hệ thống thật cần giữ trạng thái cảnh báo hiện tại, lặp nhắc có kiểm soát và xác nhận đường thông báo. Cũng cần chính sách lưu log phù hợp dung lượng và thời gian điều tra.

Đối với nhiều máy, nên dùng bộ thu thập số đo và bộ quản lý cảnh báo tập trung thay vì nhân bản script với nhiều webhook. Chọn công cụ sau khi xác định yêu cầu lưu lịch sử, quyền truy cập và chi phí vận hành.

## 6. Khi cảnh báo xuất hiện, kiểm tra theo thứ tự

| Biểu hiện | Xác minh trước | Tránh làm ngay |
| --- | --- | --- |
| HTTP lỗi nhưng unit vẫn active | Mã HTTP, mã thoát curl, log ứng dụng và endpoint có đúng hợp đồng không | Khởi động lại vô điều kiện |
| HTTP nội bộ tốt nhưng người dùng không truy cập được | Điểm quan sát bên ngoài, DNS, proxy, TLS và luật mạng được phép quản trị | Kết luận ứng dụng hoàn toàn khỏe chỉ từ loopback |
| Đĩa báo cao | Filesystem thực tế, inode, xu hướng tăng và chính sách lưu dữ liệu | Xóa log hoặc dữ liệu không rõ chủ sở hữu |
| Không có mẫu mới | Timer có được lên lịch không, service có lỗi cú pháp/quyền không, nơi lưu trạng thái có ghi được không | Xem im lặng là khỏe |
| Cảnh báo đĩa chưa đóng dù xuống 83% | Ngưỡng đóng là không quá 80% trong hai mẫu liên tiếp | Hạ ngưỡng chỉ để làm mất thông báo |
| Service kiểm tra thất bại | `Result`, `ExecMainStatus`, log lỗi script, trạng thái lưu và thời hạn thực thi | Đồng nhất lỗi bộ kiểm tra với lỗi ứng dụng |

Lưu bằng chứng trước khi thay đổi: thời điểm, phạm vi ảnh hưởng, log liên quan và thay đổi gần nhất. Tự động phục hồi là chủ đề riêng: phải có điều kiện, giới hạn số lần, lưu dấu vết và phương án dừng. Bài này không thiết lập cơ chế tự sửa.

## 7. Tiêu chí hoàn thành

Một cấu hình cơ bản chỉ được coi là sẵn sàng khi bạn trả lời được:

- Endpoint kiểm tra có đúng dịch vụ, đúng ý nghĩa và giới hạn thời gian không?
- Mẫu tài nguyên có đơn vị và lấy từ đúng filesystem hoặc phạm vi tài nguyên không?
- Cảnh báo mở và đóng đúng số mẫu, không cộng lỗi giữa các phép kiểm tra?
- Thử mô phỏng đã tạo được cả sự kiện cảnh báo và phục hồi, rồi trở lại chế độ thật?
- Lượt oneshot thành công có được phân biệt với dịch vụ ứng dụng khỏe không?
- Có người nhận và hướng xử lý, hay hiện chỉ mới có log cục bộ?
- Khi cả máy bị tắt hoặc timer ngừng chạy, hệ thống độc lập nào phát hiện được?
- Khi thêm kênh thông báo, bạn đã thử trọn đường đến người nhận bằng dữ liệu vô hại chưa?

Health check tốt giúp phát hiện triệu chứng. Lịch sử tài nguyên giúp giải thích xu hướng. Cảnh báo chỉ hoàn thành vai trò khi đúng người nhận được tín hiệu đủ rõ để hành động.

