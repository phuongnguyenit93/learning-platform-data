# Triển khai ứng dụng tự viết dưới tài khoản dịch vụ bằng systemd

## Mục tiêu và phạm vi

Một chương trình chạy được trong cửa sổ terminal chưa phải là một dịch vụ vận hành được. Khi đưa chương trình lên máy chủ, cần xác định ai chạy nó, mã nguồn nằm ở đâu, nó được ghi vào đâu, dừng bằng cách nào và tìm lỗi ở đâu.

Bài thuộc chương **Dịch vụ máy chủ**, dùng Ubuntu làm môi trường thực hành cho quản trị Linux. Sau bài học, bạn có thể:

- Tách tài khoản triển khai khỏi tài khoản chạy ứng dụng.
- Viết một system service chạy nền dưới quyền tối thiểu.
- Kiểm tra tiến trình, đầu ra nghiệp vụ và nhật ký, thay vì chỉ nhìn trạng thái `active`.
- Cập nhật cấu hình, đổi bản phát hành và quay lại bản trước có kiểm soát.

Ví dụ xuyên suốt là **linux-demo**, một worker Python chỉ ghi nhịp sống vào tệp cục bộ. Nó không mở cổng, không truy cập Internet và không xử lý dữ liệu thật. Thực hành trên máy ảo Ubuntu 24.04 LTS có systemd làm PID 1, Python 3 tại `/usr/bin/python3` và tài khoản quản trị có quyền `sudo`. Các lệnh dưới đây là hướng dẫn để người học thực hiện; không phải kết quả đã chạy trên máy của bạn.

## 1. Thiết kế trước khi viết unit

### 1.1. Ba vai trò cần tách

| Vai trò | Trách nhiệm trong ví dụ |
| --- | --- |
| Quản trị viên triển khai | Dùng `sudo` để đặt mã, cấu hình và unit vào vị trí do root sở hữu |
| Tài khoản dịch vụ `linux-demo` | Chỉ chạy worker, không có phiên đăng nhập tương tác |
| systemd system manager | Khởi động, theo dõi và dừng nhóm tiến trình của dịch vụ |

Bài sử dụng system service trong `/etc/systemd/system/`, không sử dụng `systemctl --user`. Một system service vẫn có thể chạy chương trình bằng UID thường nhờ `User=`.

Không dùng tài khoản cá nhân: đổi mật khẩu, xóa home hoặc thay đổi nhóm của người dùng có thể ảnh hưởng dịch vụ. Cũng không dùng một tài khoản chung cho nhiều ứng dụng độc lập: nếu cùng UID, việc phân tách dữ liệu giữa chúng sẽ yếu đi.

Tài khoản không đăng nhập không phải là một vùng cách ly hoàn chỉnh. Mã ứng dụng vẫn có mọi quyền mà UID, nhóm và chính sách hệ thống cho phép. Vì vậy cần kết hợp quyền tệp với giới hạn của unit.

### 1.2. Phân chia mã, cấu hình và dữ liệu

Thiết kế của bài:

| Vị trí | Chủ sở hữu dự kiến | Mục đích |
| --- | --- | --- |
| `/opt/linux-demo/releases/v1/app.py` | `root:root` | Mã bản phát hành, dịch vụ chỉ đọc |
| `/opt/linux-demo/current` | Liên kết do root quản lý | Chọn bản đang chạy |
| `/etc/linux-demo/linux-demo.conf` | `root:root`, mode `0600` | Cấu hình không bí mật do systemd đọc |
| `/etc/systemd/system/linux-demo.service` | `root:root`, mode `0644` | Định nghĩa dịch vụ |
| `/var/lib/linux-demo/` | `linux-demo:linux-demo`, mode `0700` | Trạng thái bền vững của worker |
| Journal của unit | Do hệ thống quản lý | Log ra stdout/stderr |

**Nguyên tắc quan trọng:** tài khoản chạy ứng dụng không được sửa mã mà lần khởi động sau sẽ thực thi. Chỉ khóa tệp `app.py` là chưa đủ nếu tài khoản ấy vẫn có quyền ghi vào thư mục cha để thay thế tệp.

Ở đây dùng tài khoản tĩnh để chủ sở hữu dữ liệu dễ quan sát. `DynamicUser=` là lựa chọn khác, nhưng không trộn vào ví dụ này.

## 2. Chuẩn bị máy và tài khoản dịch vụ

### 2.1. Kiểm tra điều kiện

```bash
ps -p 1 -o comm=
systemctl --version
test -x /usr/bin/python3 && /usr/bin/python3 --version
getent passwd linux-demo
getent group linux-demo
sudo systemctl cat linux-demo.service
```

PID 1 phải là `systemd`. Hai lệnh `getent` không có đầu ra và lệnh cuối báo chưa có unit là điều bình thường trên máy thực hành mới.

Nếu tài khoản, nhóm, unit hoặc các đường dẫn của ví dụ đã có từ công việc khác, dừng lại để xác định chủ sở hữu; không chạy đè. Nếu chỉ thiếu Python, cài gói `python3` qua APT của Ubuntu rồi kiểm tra lại. Không cần Snap, trình quản lý tiến trình khác hoặc gói Python bên ngoài cho bài này.

### 2.2. Tạo một danh tính chuyên dụng

```bash
sudo adduser --system --group --no-create-home \
  --home /nonexistent --shell /usr/sbin/nologin linux-demo

getent passwd linux-demo
id linux-demo
```

`--system` tạo tài khoản hệ thống; `--group` tạo nhóm cùng tên; `--no-create-home` tránh tạo thư mục home. Không thêm tài khoản này vào `sudo`, `adm` hoặc nhóm quản trị khác. Các lựa chọn này được mô tả trong [Ubuntu adduser(8)](https://manpages.ubuntu.com/manpages/noble/man8/adduser.8.html).

`nologin` ngăn đăng nhập thông thường qua shell; nó không ngăn systemd chạy một chương trình dưới UID này. Người quản trị vẫn có thể dùng `sudo -u linux-demo` để kiểm tra một quyền cụ thể.

## 3. Cài worker cục bộ duy nhất của bài

### 3.1. Tạo vị trí triển khai

Thực hiện trên máy thực hành mới, sau khi đã bảo đảm không đụng ứng dụng có sẵn:

```bash
sudo install -d -o root -g root -m 0755 \
  /opt/linux-demo /opt/linux-demo/releases \
  /opt/linux-demo/releases/v1 /etc/linux-demo
```

Không đặt mã trong home của quản trị viên. Điều này giúp tách vòng đời tài khoản cá nhân và cho phép ẩn home khỏi dịch vụ.

### 3.2. Ghi chương trình

```bash
sudo tee /opt/linux-demo/releases/v1/app.py >/dev/null <<'PY'
import logging
import os
from pathlib import Path
import signal
import sys
import time
from datetime import datetime, timezone

stopping = False


def request_stop(signum, frame):
    global stopping
    stopping = True


def main():
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    interval = int(os.environ.get("INTERVAL_SECONDS", "10"))
    if not 1 <= interval <= 300:
        raise ValueError("INTERVAL_SECONDS must be between 1 and 300")

    state_dir = Path(os.environ["STATE_DIRECTORY"])
    destination = state_dir / "heartbeat.txt"
    temporary = state_dir / "heartbeat.tmp"

    logging.info("started uid=%s interval=%ss", os.getuid(), interval)
    while not stopping:
        stamp = datetime.now(timezone.utc).isoformat()
        temporary.write_text(stamp + "\n", encoding="utf-8")
        temporary.replace(destination)
        logging.info("heartbeat=%s", stamp)

        deadline = time.monotonic() + interval
        while not stopping and time.monotonic() < deadline:
            time.sleep(0.2)

    logging.info("stopped cleanly")
    return 0


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(message)s",
        stream=sys.stdout,
    )
    try:
        sys.exit(main())
    except Exception:
        logging.exception("worker failed")
        sys.exit(1)
PY

sudo chown root:root /opt/linux-demo/releases/v1/app.py
sudo chmod 0644 /opt/linux-demo/releases/v1/app.py
sudo ln -s releases/v1 /opt/linux-demo/current
```

Trong ví dụ tự xây dựng này:

- Worker ở foreground để systemd theo dõi trực tiếp. Không có `&`, `nohup` hay vòng lặp tự khởi động lại bên trong shell.
- Nó ghi một tệp tạm rồi thay tệp đích trong cùng thư mục, giảm khả năng người đọc gặp nội dung đang viết dở. Đây không phải cam kết dữ liệu đã bền vững khi mất điện.
- Handler chỉ đặt cờ dừng; vòng lặp chính kết thúc công việc rồi thoát mã 0. Cách đăng ký handler dựa trên [Python signal](https://docs.python.org/3.12/library/signal.html); thao tác tệp dùng [Python pathlib](https://docs.python.org/3.12/library/pathlib.html).
- Lỗi cấu hình hoặc lỗi ghi dữ liệu tạo traceback và mã thoát 1. Worker không che lỗi bằng cách trả thành công.
- `STATE_DIRECTORY` sẽ được systemd cung cấp khi unit khởi động; chạy script trực tiếp trước bước đó sẽ không có môi trường tương đương.

Không cần bit thực thi trên `app.py` vì unit gọi trình thông dịch Python bằng đường dẫn tuyệt đối.

### 3.3. Ghi cấu hình vận hành

```bash
sudo install -o root -g root -m 0600 /dev/null \
  /etc/linux-demo/linux-demo.conf

sudo tee /etc/linux-demo/linux-demo.conf >/dev/null <<'CONF'
INTERVAL_SECONDS=10
CONF
```

Đây là tệp gán biến, không phải script shell. Không viết `export`, lệnh shell hay phép thay thế `$(...)` vào đó.

Ví dụ không có mật khẩu hoặc token. Khi ứng dụng thật cần bí mật, không đặt chúng vào dòng lệnh, mã nguồn, log hoặc giả định biến môi trường là kho bí mật. Cần thiết kế riêng cách nạp credential, chẳng hạn cơ chế được mô tả trong [systemd Credentials](https://github.com/systemd/systemd-stable/blob/v255-stable/docs/CREDENTIALS.md).

## 4. Định nghĩa systemd service

```bash
sudo tee /etc/systemd/system/linux-demo.service >/dev/null <<'UNIT'
[Unit]
Description=Local heartbeat worker for Linux administration practice
StartLimitIntervalSec=60
StartLimitBurst=5

[Service]
Type=exec
User=linux-demo
Group=linux-demo
WorkingDirectory=/opt/linux-demo/current
EnvironmentFile=/etc/linux-demo/linux-demo.conf
ExecStart=/usr/bin/python3 -u /opt/linux-demo/current/app.py

StateDirectory=linux-demo
StateDirectoryMode=0700
UMask=0077

Restart=on-failure
RestartSec=5s
TimeoutStopSec=10s

StandardOutput=journal
StandardError=journal
SyslogIdentifier=linux-demo

NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
PrivateNetwork=yes
CapabilityBoundingSet=

[Install]
WantedBy=multi-user.target
UNIT

sudo chown root:root /etc/systemd/system/linux-demo.service
sudo chmod 0644 /etc/systemd/system/linux-demo.service
```

### 4.1. Hợp đồng tiến trình

`Type=exec` chờ thực thi chương trình thành công, nhưng không chứng minh ứng dụng đã sẵn sàng phục vụ. Với ứng dụng cần thông báo sẵn sàng, cân nhắc `Type=notify` khi chính ứng dụng hỗ trợ. `Restart=on-failure` phù hợp cho worker này; thao tác `systemctl stop` không bị chính sách đó tự đảo ngược. Tham khảo [systemd.service(5)](https://www.freedesktop.org/software/systemd/man/255/systemd.service.html).

`ExecStart=` không chạy qua shell. Cấu hình không cần `sudo`, chuyển hướng `>` hoặc `&` ở dòng này.

### 4.2. Danh tính, dữ liệu và giới hạn quyền

`User=`/`Group=` chọn danh tính; `StateDirectory=` tạo vùng trạng thái dưới `/var/lib`, cho phép ghi vùng ấy khi dùng `ProtectSystem=strict` và cung cấp `STATE_DIRECTORY`. `NoNewPrivileges` ngăn tăng đặc quyền qua exec; `ProtectHome` che home; `PrivateTmp` tách vùng tạm; `PrivateDevices` thu hẹp thiết bị; `PrivateNetwork` tách mạng; capability rỗng bỏ các capability khỏi tập giới hạn. Chi tiết và giới hạn nằm ở [systemd.exec(5)](https://www.freedesktop.org/software/systemd/man/255/systemd.exec.html).

Đây là lựa chọn cho **worker không dùng mạng**, không phải cấu hình sao chép nguyên xi sang web server. Với ứng dụng khác, xác định tài nguyên thật sự cần rồi điều chỉnh từng mục. Một cấu hình khởi động được không chứng minh mọi đường đi nghiệp vụ đều chạy được.

### 4.3. Khởi động cùng máy và giới hạn lặp lỗi

`WantedBy=multi-user.target` là thông tin để thao tác enable tạo liên kết khởi động. `StartLimitIntervalSec=60` và `StartLimitBurst=5` giới hạn tần suất bắt đầu, gồm cả lần bắt đầu thủ công, chứ không phải cam kết “thử lại vô hạn”. Khi vượt ngưỡng, cần sửa nguyên nhân trước khi phục hồi. Xem [systemd.unit(5)](https://www.freedesktop.org/software/systemd/man/255/systemd.unit.html).

Ví dụ không cần `network-online.target`. Không thêm phụ thuộc mạng chỉ vì đây là dịch vụ máy chủ.

## 5. Kiểm tra rồi mới bật tự khởi động

### 5.1. Kiểm tra cấu hình tĩnh

```bash
sudo -u linux-demo test -r /opt/linux-demo/current/app.py
sudo -u linux-demo test ! -w /opt/linux-demo/releases/v1
sudo systemd-analyze verify /etc/systemd/system/linux-demo.service
```

Hai lệnh `test` thành công không in gì và trả mã 0. Dừng triển khai nếu một kiểm tra thất bại.

`verify` hỗ trợ tìm lỗi unit, nhưng không chạy toàn bộ nghiệp vụ Python. Đọc thông báo có tên unit của mình và sửa trước khi khởi động; đừng bỏ qua cảnh báo khóa cấu hình không được nhận diện. Công cụ `security` dùng ở bước sau chỉ đánh giá một số thiết lập cách ly, không chứng nhận chương trình an toàn. Xem [systemd-analyze(1)](https://www.freedesktop.org/software/systemd/man/255/systemd-analyze.html).

### 5.2. Nạp unit và khởi động có giám sát

```bash
sudo systemctl daemon-reload
sudo systemctl start linux-demo.service
sudo systemctl status linux-demo.service --no-pager -l
sudo systemctl show linux-demo.service \
  -p User -p Group -p MainPID -p ActiveState -p SubState \
  -p Result -p NRestarts
```

Nếu khởi động lỗi, chuyển ngay đến phần chẩn đoán. Chưa enable trước khi xác nhận worker hoạt động đúng.

Phân biệt các thao tác:

| Lệnh | Tác dụng cần nhớ |
| --- | --- |
| `daemon-reload` | Đọc lại định nghĩa unit, không thay tiến trình đang chạy |
| `start` / `stop` | Chạy hoặc dừng ở thời điểm hiện tại |
| `restart` | Dừng rồi chạy lại |
| `enable` / `disable` | Thay liên kết tự khởi động, không mặc nhiên chạy/dừng ngay |
| `reload` | Yêu cầu ứng dụng nạp lại cấu hình nếu unit hỗ trợ |

Worker này chưa có giao thức reload, nên đổi cấu hình phải restart. Các thao tác quản lý unit được mô tả trong [systemctl(1)](https://www.freedesktop.org/software/systemd/man/255/systemctl.html).

### 5.3. Xác minh cả UID lẫn kết quả

```bash
pid=$(systemctl show linux-demo.service -p MainPID --value)
ps -o pid,user,group,args -p "$pid"

sudo stat -c '%U:%G %a %n' /var/lib/linux-demo
sudo cat /var/lib/linux-demo/heartbeat.txt
sleep 12
sudo cat /var/lib/linux-demo/heartbeat.txt

sudo journalctl -u linux-demo.service -b -n 30 --no-pager
```

Kết quả đạt yêu cầu:

1. Tiến trình chính thuộc `linux-demo`, không phải root.
2. Thư mục dữ liệu thuộc `linux-demo:linux-demo`, mode `700`.
3. Hai mốc UTC trong `heartbeat.txt` khác nhau sau khoảng chờ.
4. Log có `started`, các dòng `heartbeat`, không có traceback hoặc chuỗi khởi động lại liên tiếp.

Một `MainPID` bằng 0 hoặc PID đã biến mất nghĩa là cần kiểm tra trạng thái lại; không dùng kết quả `ps` cũ để kết luận.

Có thể theo dõi liên tục bằng `sudo journalctl -u linux-demo.service -f`; Ctrl+C chỉ dừng xem log. Tùy chọn `-u` lọc unit, `-b` lọc lần boot hiện tại và `-n` giới hạn số dòng. Journal có thể lưu tạm hoặc bền vững tùy cấu hình máy, nên không mặc định log còn sau reboot. Tham khảo [journalctl(1)](https://www.freedesktop.org/software/systemd/man/255/journalctl.html).

Sau khi kiểm tra đạt:

```bash
sudo systemctl enable linux-demo.service
systemctl is-enabled linux-demo.service
sudo systemd-analyze security linux-demo.service
```

Chỉ kiểm tra khởi động sau reboot trong cửa sổ bảo trì của máy ảo. Sau boot, lặp lại kiểm tra trạng thái, log `-b` và tệp nhịp sống.

## 6. Kiểm tra dừng và giới hạn quyền

### 6.1. Dừng có kiểm soát

```bash
sudo systemctl stop linux-demo.service
systemctl is-active linux-demo.service
sudo journalctl -u linux-demo.service -n 15 --no-pager
```

Mong đợi `inactive` và dòng `stopped cleanly`. `is-active` trả mã khác 0 khi dịch vụ không active; đây là kết quả đúng của phép thử này.

Mặc định systemd gửi SIGTERM khi dừng và quản lý cả nhóm tiến trình. Nếu quá thời gian dừng, nó có thể gửi SIGKILL. Vì vậy cần chọn timeout theo thời gian hoàn tất công việc thật, không thêm `ExecStop=kill -9 ...` như cách dừng thông thường. Xem [systemd.kill(5)](https://www.freedesktop.org/software/systemd/man/255/systemd.kill.html).

Worker này kiểm tra cờ dừng thường xuyên, nên khi I/O bình thường sẽ kết thúc nhanh. Một worker thực tế có tác vụ dài hoặc I/O treo cần thiết kế xử lý dừng riêng.

### 6.2. Kiểm tra quyền tệp không gây thay đổi dữ liệu

```bash
sudo -u linux-demo test ! -w /opt/linux-demo/releases/v1/app.py
sudo -u linux-demo test ! -w /etc/systemd/system/linux-demo.service
sudo -u linux-demo test -w /var/lib/linux-demo
```

Các kiểm tra này đo quyền của tài khoản trên hệ thống chủ. Chúng **không** tái tạo namespace và mọi hạn chế của unit; `sudo -u` không tương đương chạy trong sandbox của dịch vụ.

Khởi động lại để tiếp tục:

```bash
sudo systemctl start linux-demo.service
```

## 7. Chẩn đoán theo bằng chứng

Bắt đầu bằng một nhóm lệnh ngắn, chỉ nhắm vào dịch vụ của bài:

```bash
sudo systemctl status linux-demo.service --no-pager -l
sudo systemctl cat linux-demo.service
sudo systemctl show linux-demo.service \
  -p FragmentPath -p DropInPaths -p Result -p ExecMainStatus -p NRestarts
sudo journalctl -u linux-demo.service -b -n 60 --no-pager
```

Bảng dưới đây là hướng suy luận cho cấu hình vừa xây dựng, không phải kết luận thay cho log:

| Biểu hiện | Điều cần kiểm tra trước |
| --- | --- |
| Không tìm thấy unit | Đúng tên tệp, đúng thư mục, đã `daemon-reload` chưa |
| Lỗi thiết lập user hoặc group | `getent`, chính tả `User=`/`Group=` |
| Không chạy được executable | `/usr/bin/python3` có tồn tại; đường dẫn và quyền đi xuyên thư mục |
| Python báo không mở được `app.py` | Đích của `current`, quyền đọc và sự tồn tại của bản phát hành |
| Lỗi working directory | Liên kết `current` có trỏ tới thư mục hợp lệ không |
| Traceback khi đọc cấu hình | Giá trị `INTERVAL_SECONDS` là số nguyên từ 1 đến 300 |
| Không có `STATE_DIRECTORY` | Có đang chạy ngoài unit hoặc thiếu `StateDirectory=` không |
| Ghi dữ liệu thất bại | Đường dẫn thật, quyền dữ liệu, dung lượng đĩa và chính sách cách ly |
| `active` nhưng mốc nhịp sống không đổi | Xem log mới, thời gian chờ, worker có bị kẹt hoặc khởi động lại liên tục không |
| Báo bắt đầu quá thường xuyên | Sửa lỗi gốc trước khi xóa trạng thái lỗi và thử lại |

Không chữa lỗi bằng `chmod -R 777`, đổi `User=root` hoặc tắt toàn bộ các mục bảo vệ. Cách đó xóa bằng chứng và mở thêm quyền ngoài yêu cầu.

Nếu đã sửa nguyên nhân gây vượt giới hạn:

```bash
sudo systemctl reset-failed linux-demo.service
sudo systemctl start linux-demo.service
```

Sau đó kiểm tra lại dữ liệu và log. `reset-failed` chỉ xóa trạng thái lỗi và bộ đếm liên quan; nó không sửa mã hoặc cấu hình.

## 8. Thay đổi cấu hình và cập nhật bản phát hành

### 8.1. Chỉ đổi chu kỳ của cùng worker

Sửa `/etc/linux-demo/linux-demo.conf` thành `INTERVAL_SECONDS=5` bằng trình soạn thảo có quyền quản trị, giữ chủ sở hữu root và mode `0600`, rồi:

```bash
sudo systemctl restart linux-demo.service
sudo journalctl -u linux-demo.service -n 15 --no-pager
```

Mong đợi log khởi động mới có `interval=5s` và nhịp sống thay đổi tương ứng.

Sửa nội dung tệp môi trường không cần `daemon-reload`, vì đường dẫn `EnvironmentFile=` không đổi; tiến trình mới mới nhận giá trị mới. Nếu sửa chính unit hoặc drop-in, cần kiểm tra unit, `daemon-reload`, rồi restart. Không dùng `reload` cho worker chưa hỗ trợ nó.

### 8.2. Đổi mã nhưng giữ dữ liệu tách biệt

Quy trình cho bản tiếp theo của **chính linux-demo**:

1. Chuẩn bị bản đã kiểm thử vào thư mục mới, ví dụ `releases/v2`, do root sở hữu. Không sửa trực tiếp tệp bản đang chạy.
2. Ghi lại đích hiện tại của `current`, phiên bản cấu hình và kết quả kiểm tra nhịp sống.
3. Dừng worker trong cửa sổ bảo trì; đổi `current` sang bản đã chuẩn bị; khởi động lại.
4. Kiểm tra UID, nhịp sống mới, log và số lần tự khởi động lại.
5. Nếu thất bại, dừng, đưa liên kết về bản trước và khởi động lại; phục hồi cấu hình tương ứng nếu đã đổi.

Không cần `daemon-reload` chỉ vì đổi nội dung mã khi `ExecStart=` vẫn giữ nguyên. Dữ liệu `/var/lib/linux-demo` không bị xóa khi dừng dịch vụ.

Bài dùng tệp timestamp đơn giản, nên không có migration dữ liệu. Với ứng dụng thật, quay lại mã cũ chỉ an toàn nếu định dạng dữ liệu còn tương thích. Sao lưu và thử khôi phục dữ liệu là việc riêng, không được thay thế bằng giữ lại thư mục mã cũ.

## 9. Tự thực hành và đối chiếu

### Đề thực hành

Tiếp tục trên đúng worker của bài, không tạo thêm dịch vụ:

1. Chứng minh tiến trình không chạy dưới root và không được sửa mã.
2. Đổi chu kỳ từ 10 giây sang 5 giây; ghi lại lệnh cần dùng và bằng chứng thay đổi.
3. Dừng dịch vụ; quan sát xem nó có tự xuất hiện lại sau 5 giây hay không.
4. Giải thích tại sao một tệp `heartbeat.txt` tồn tại chưa đủ chứng minh dịch vụ đang khỏe.
5. Nêu bước bổ sung khi sửa `User=` trong unit so với chỉ sửa `INTERVAL_SECONDS` trong tệp cấu hình.

### Gợi ý tự đối chiếu

- Dùng PID hiện tại và `ps` để xác minh UID; kiểm tra quyền ghi mã và thư mục cha bằng `test`.
- Đổi cấu hình rồi restart; log startup và hai lần đọc timestamp cung cấp bằng chứng tốt hơn một dòng `active`.
- `systemctl stop` là chủ động dừng, không phải sự cố để `Restart=on-failure` bù lại.
- Tệp trạng thái có thể còn từ phiên chạy cũ. Phải xem độ mới và sự tiến triển của nội dung.
- Sửa unit cần kiểm tra và `daemon-reload` trước restart. Sửa giá trị trong tệp môi trường của ví dụ chỉ cần restart.

## 10. Danh sách kiểm tra trước khi bàn giao

- [ ] Tài khoản dịch vụ chuyên dụng, không có quyền quản trị ngoài yêu cầu.
- [ ] Mã, thư mục mã, liên kết bản phát hành và unit do bên triển khai kiểm soát.
- [ ] Dữ liệu ghi tách khỏi mã; không dùng quyền `777`.
- [ ] Tiến trình foreground, có mã thoát lỗi và xử lý dừng.
- [ ] Unit qua kiểm tra tĩnh; mọi cảnh báo liên quan đã được xử lý.
- [ ] Đã kiểm tra UID, log, đầu ra có tiến triển và thao tác stop/start.
- [ ] Chỉ bật tự khởi động sau khi xác minh thành công.
- [ ] Có cách cập nhật và quay lại bản trước; biết giới hạn của rollback dữ liệu.
- [ ] Cấu hình cách ly phù hợp tài nguyên thật, không xem điểm đánh giá là bảo đảm tuyệt đối.

**Điểm cốt lõi:** systemd quản lý vòng đời tiến trình; tài khoản dịch vụ và quyền tệp giới hạn ảnh hưởng của nó. Chỉ xem triển khai hoàn tất khi cả vòng đời, danh tính và kết quả thực tế đều đã được kiểm chứng.

