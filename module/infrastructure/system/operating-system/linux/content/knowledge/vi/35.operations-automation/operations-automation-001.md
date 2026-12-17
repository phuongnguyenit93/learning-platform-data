# Lên lịch tác vụ bằng crontab và phân biệt cron của người dùng, hệ thống

## 1. Mục tiêu và phạm vi thực hành

Trong quản trị Linux, một lệnh chạy đúng trong terminal chưa chắc chạy đúng khi được lên lịch. Tác vụ có thể dùng sai tài khoản, thiếu biến môi trường, không ghi được kết quả hoặc bị chạy chồng. Bài này hướng dẫn chọn đúng loại crontab, diễn giải lịch và kiểm chứng một tác vụ vận hành cục bộ.

Sau bài học, bạn có thể:

- Đọc và viết lịch năm trường thời gian.
- Phân biệt crontab của người dùng, crontab của root, `/etc/crontab` và `/etc/cron.d`.
- Chuẩn bị script không phụ thuộc phiên đăng nhập.
- Xác minh cả việc cron gọi lệnh và việc lệnh tạo ra kết quả đúng.
- Gỡ riêng tác vụ thử nghiệm mà không xóa lịch khác.

**Môi trường:** máy ảo Ubuntu LTS dùng gói `cron` truyền thống của Debian/Ubuntu, chẳng hạn Ubuntu 22.04 LTS. Không giả định các phần mở rộng của Cronie hoặc `systemd-cron` cũng có trên máy này. Khi chuyển bản phân phối hoặc nâng cấp LTS, đối chiếu `man 1 crontab`, `man 5 crontab` và `man 8 cron` được cài trên chính máy.

Ví dụ xuyên suốt chỉ đọc dung lượng phân vùng `/` và ghi báo cáo vào thư mục riêng. Không cần quyền root để chạy báo cáo, không quét mạng, không gửi dữ liệu ra ngoài và không tự cập nhật hay xóa dữ liệu hệ thống.

## 2. Cron, crontab và script có vai trò gì?

- **Cron** là dịch vụ kiểm tra các lịch và khởi chạy lệnh đến hạn.
- **Crontab** là bảng lịch. Tên này cũng chỉ lệnh `crontab` dùng để quản lý bảng lịch của một tài khoản.
- **Script** chứa công việc thật: thu thập thông tin, kiểm tra lỗi, tạo báo cáo và ghi kết quả.

Tách lịch khỏi nội dung công việc giúp thay đổi giờ chạy mà không phải sửa logic, đồng thời chạy thử script trực tiếp trước khi đưa vào cron.

```text
Dịch vụ cron
    └── Đến phút khớp lịch
          └── Chạy lệnh bằng tài khoản đã xác định
                └── Script đọc dữ liệu và ghi kết quả
```

Không dùng cron làm bằng chứng rằng công việc đã thành công. Một dòng log khởi chạy chỉ chứng minh rằng lệnh đã được gọi; cần kiểm tra thêm kết quả hoặc trạng thái kết thúc.

## 3. Chọn đúng nơi đặt lịch

### 3.1. Bảng phân biệt quan trọng

| Nơi quản lý | Cách sửa điển hình | Tài khoản chạy | Định dạng dòng tác vụ |
|---|---|---|---|
| Crontab của người dùng hiện tại | `crontab -e` | Người sở hữu crontab | 5 trường thời gian + lệnh |
| Crontab riêng của root | `sudo crontab -e` | `root` | 5 trường thời gian + lệnh |
| Crontab của tài khoản khác | `sudo crontab -u linh -e` | `linh` | 5 trường thời gian + lệnh |
| Crontab hệ thống | `sudoedit /etc/crontab` | Tên người dùng ghi trên từng dòng | 5 trường thời gian + người dùng + lệnh |
| Tệp cấu hình trong `/etc/cron.d/` | `sudoedit /etc/cron.d/ten-tac-vu` | Tên người dùng ghi trên từng dòng | 5 trường thời gian + người dùng + lệnh |

Điểm dễ nhầm: **crontab của root vẫn là crontab người dùng về mặt cú pháp**. Chỉ vì mở bằng `sudo` không có nghĩa là phải thêm cột `root`.

Ví dụ về hai dòng tương đương khi chạy dưới tài khoản `linh`:

```cron
# Trong crontab riêng của linh: không có cột username
15 9 * * 1-5 /home/linh/cron-lab/bin/disk-report

# Trong /etc/cron.d/cron-lab-disk: có cột username
15 9 * * 1-5 linh /home/linh/cron-lab/bin/disk-report
```

Chỉ đọc ví dụ trên để so sánh; không cài đồng thời cả hai.

Dùng `crontab` để quản lý lịch người dùng, không sửa trực tiếp tệp trong `/var/spool/cron/crontabs`. Các tùy chọn `-l`, `-e` và `-u` được mô tả trong [tài liệu chính thức crontab(1) của Debian](https://manpages.debian.org/bookworm/cron/crontab.1.en.html).

### 3.2. Các thư mục cron định kỳ không chứa cùng loại tệp

`/etc/cron.hourly`, `/etc/cron.daily`, `/etc/cron.weekly` và `/etc/cron.monthly` thường chứa **script thực thi**, không phải các dòng có năm trường lịch. Chúng được gọi thông qua cấu hình của hệ thống, thường bằng `run-parts`; việc có Anacron có thể thay đổi cơ chế gọi tác vụ ngày, tuần, tháng.

Ngược lại, `/etc/cron.d` chứa **tệp cấu hình lịch**, không cần bit thực thi. Với gói `cron` đang xét, tệp lịch hệ thống phải thuộc root và không được cho nhóm hoặc người khác ghi. Mỗi tệp trong `/etc/cron.d` có môi trường cấu hình riêng, không kế thừa các khai báo biến trong `/etc/crontab`. Xem [cron(8) của Debian](https://manpages.debian.org/bookworm/cron/cron.8.en.html).

Với quy tắc đặt tên mặc định, chọn tên như `disk-report`, không đặt `disk-report.sh` trong các thư mục được `run-parts` xử lý. Dấu chấm làm tên không được chọn theo quy tắc mặc định. Có thể xem trước mà không chạy script:

```bash
run-parts --test /etc/cron.daily
```

Lệnh này chỉ kiểm tra việc chọn script của `run-parts`, **không kiểm tra cú pháp lịch trong `/etc/cron.d`**. Quy tắc tên và `--test` được mô tả tại [run-parts(8)](https://manpages.debian.org/bookworm/debianutils/run-parts.8.en.html).

### 3.3. Nguyên tắc lựa chọn

- Tác vụ chỉ dùng dữ liệu và quyền của bạn: bắt đầu bằng `crontab -e`.
- Tác vụ được quản trị tập trung cho máy chủ: dùng vị trí hệ thống theo quy ước của đội vận hành, ghi rõ tài khoản chạy.
- Chỉ chạy dưới root khi công việc thật sự cần quyền đó. Việc “dễ hết lỗi permission” không phải lý do đủ để nâng quyền.

Không để tác vụ root gọi script mà người dùng thường có thể sửa. Kiểm tra cả quyền trên tệp và các thư mục cha. Trong bài này, ngay cả lịch đặt ở `/etc/cron.d` cũng chạy báo cáo bằng `linh`, không phải root.

## 4. Đọc biểu thức lịch năm trường

### 4.1. Thứ tự các trường

```text
phút   giờ   ngày-trong-tháng   tháng   ngày-trong-tuần   lệnh
  │     │           │             │             │
 0-59  0-23        1-31          1-12           0-7
                                             0/7: Chủ nhật
```

Thứ hai là `1`, thứ sáu là `5`. Đây không phải cú pháp sáu trường có giây thường gặp trong một số thư viện lập lịch.

| Ký hiệu | Ví dụ trong một trường | Cách hiểu |
|---|---|---|
| `*` | `*` ở trường giờ | Mọi giờ |
| `,` | `5,35` ở trường phút | Phút 5 và phút 35 |
| `-` | `1-5` ở trường thứ | Thứ hai đến thứ sáu |
| `/` | `*/15` ở trường phút | Phút 0, 15, 30, 45 |

Các ví dụ dưới đây chỉ là **phần lịch**, cần thêm lệnh để thành một tác vụ:

| Phần lịch | Ý nghĩa |
|---|---|
| `*/15 * * * *` | Phút 0, 15, 30, 45 của mỗi giờ |
| `10 2 * * *` | Hằng ngày lúc 02:10 |
| `0,30 8-18 * * 1-5` | Phút 0 và 30, trong các giờ 08 đến 18, từ thứ hai đến thứ sáu |
| `20 7 1 * *` | 07:20 ngày đầu mỗi tháng |
| `0 6 * * 0` | 06:00 mỗi Chủ nhật |

Cú pháp trường, danh sách, khoảng và bước được mô tả trong [crontab(5) của Debian](https://manpages.debian.org/bookworm/cron/crontab.5.en.html).

### 4.2. Bước không phải bộ đếm thời gian từ lần chạy trước

`*/15` ở trường phút khớp các mốc trên đồng hồ. Nếu bạn cài lịch lúc 10:07, mốc tiếp theo là 10:15, không phải 10:22.

`*/17` khớp phút 0, 17, 34, 51 trong mỗi giờ. Khoảng từ 10:51 đến 11:00 chỉ có 9 phút. Vì vậy, “cứ 17 phút kể từ lần hoàn tất trước” không được diễn đạt chính xác bằng biểu thức này.

### 4.3. Bẫy kết hợp hai trường ngày

Với cron truyền thống đang xét, khi **cả ngày trong tháng và ngày trong tuần đều bị giới hạn**, điều kiện giữa hai trường này là **HOẶC**, không phải VÀ:

```cron
0 9 1 * 1 /home/linh/cron-lab/bin/disk-report
```

Dòng trên chạy lúc 09:00 vào ngày 1 của tháng **và vào mọi thứ hai**. Nó không có nghĩa “chỉ chạy khi ngày 1 là thứ hai”. Phút, giờ và tháng vẫn phải khớp. Quy tắc này được ghi rõ trong [crontab(5), phần điều kiện hai trường ngày](https://manpages.debian.org/bookworm/cron/crontab.5.en.html).

Nếu yêu cầu là “thứ hai đầu tiên của tháng”, hãy lên lịch mỗi thứ hai rồi kiểm tra ngày `1` đến `7` trong script. Logic ngày phức tạp nên nằm trong script có thể kiểm thử, thay vì ghép một dòng cron khó đọc.

### 4.4. Múi giờ, thời điểm máy tắt và lịch đặc biệt

Trước khi diễn giải một mốc như 02:10, kiểm tra đồng hồ và múi giờ máy:

```bash
timedatectl status
date --iso-8601=seconds
```

Với triển khai `cron` truyền thống này, không lấy việc đặt `TZ` trong môi trường của lệnh làm bằng chứng rằng lịch đã chuyển múi giờ. Cũng không mặc định `CRON_TZ` được hỗ trợ như ở một triển khai khác. [Tài liệu cron của Ubuntu](https://manpages.ubuntu.com/manpages/focal/man8/cron.8.html) nêu cơ chế cron này xử lý lịch theo một múi giờ.

Cron thông thường không tự phát lại từng mốc đã lỡ trong thời gian máy tắt. Nếu laptop tắt lúc 02:10, không thể dựa vào lịch 02:10 để bảo đảm báo cáo đã chạy trong ngày đó. Chuyển giờ mùa hè hoặc điều chỉnh đồng hồ còn có quy tắc riêng của từng triển khai, nên không suy rộng một hành vi cho mọi Linux.

Một số tên rút gọn như `@daily` hoặc `@reboot` thay phần năm trường thời gian. Đặc biệt, `@reboot` gắn với lúc dịch vụ cron khởi động, không phải cam kết mạng, ổ đĩa hoặc dịch vụ ứng dụng đã sẵn sàng. Xem [crontab(5) của Ubuntu, ghi chú về startup](https://manpages.ubuntu.com/manpages/focal/man5/crontab.5.html).

## 5. Môi trường chạy: lý do terminal thành công nhưng cron thất bại

### 5.1. Không dựa vào cấu hình shell tương tác

Cron không cung cấp nguyên vẹn môi trường terminal của bạn. Không giả định alias, hàm shell, môi trường Python đã kích hoạt hoặc cấu hình trong `.bashrc` có sẵn.

Cách chuẩn bị:

1. Dùng đường dẫn rõ ràng cho script và dữ liệu.
2. Khai báo `PATH` tối thiểu mà script cần.
3. Dùng `#!/bin/sh` nếu script tuân theo cú pháp shell POSIX.
4. Nếu cần Bash, dùng shebang `#!/bin/bash` và kiểm tra script bằng Bash.
5. Chỉ định thư mục làm việc bằng `cd` nếu chương trình cần đường dẫn tương đối.

Ví dụ, `cd /srv/report && /usr/local/bin/make-report` dừng phần sau khi không vào được thư mục. Viết `cd /srv/report; ...` có thể khiến chương trình tiếp tục chạy trong thư mục khác.

Cron mặc định dùng `/bin/sh` cho phần lệnh; `HOME` lấy từ tài khoản và `SHELL` có thể khai báo trong crontab. Những thiết lập này được mô tả trong [crontab(5), phần môi trường](https://manpages.debian.org/bookworm/cron/crontab.5.en.html).

### 5.2. Ký tự phần trăm được cron xử lý trước shell

Trong phần lệnh của crontab, `%` không được escape có ý nghĩa đặc biệt đối với cron. Đặt nó trong dấu nháy của shell chưa đủ để tránh việc xử lý đó.

Nếu viết trực tiếp trong crontab:

```cron
0 8 * * * /usr/bin/date +\%F >> "$HOME/cron-lab/log/date.log" 2>&1
```

Trong một script riêng, viết `date +%F` bình thường. Đưa logic vào script giảm lỗi escape khi lệnh có nhiều ký tự đặc biệt. Quy tắc `%` được mô tả tại [crontab(5), phần command](https://manpages.debian.org/bookworm/cron/crontab.5.en.html).

### 5.3. Đầu ra, lỗi và thư

`>> logfile 2>&1` nối stdout vào tệp rồi đưa stderr đến cùng đích. Thứ tự chuyển hướng có ý nghĩa; không đổi thành `2>&1 >> logfile` nếu muốn cả hai cùng vào tệp.

Thư mục log phải tồn tại và tài khoản chạy phải ghi được vào đó. Shell mở tệp chuyển hướng trước khi chạy script; nếu không mở được log, script có thể chưa được gọi.

Cron có cơ chế gửi đầu ra qua thư, nhưng điều đó phụ thuộc hệ thống chuyển thư đã được cấu hình. Đừng coi “không nhận email” là “không có lỗi”. `MAILTO=""` tắt thư đầu ra, không tạo ra nơi lưu log thay thế. Xem [crontab(5), MAILTO](https://manpages.debian.org/bookworm/cron/crontab.5.en.html).

Trong phòng lab, dùng log cục bộ rõ ràng. Khi đưa vào vận hành thật, bổ sung giới hạn kích thước hoặc xoay vòng log và cơ chế phát hiện lần chạy thất bại. Không đưa mật khẩu hay token vào dòng lịch hoặc in chúng ra log.

## 6. Ví dụ hoàn chỉnh: báo cáo dung lượng đĩa bằng tài khoản thường

### 6.1. Đề bài và tiêu chí đạt

Bạn quản trị một máy Ubuntu và muốn cập nhật báo cáo dung lượng phân vùng `/` mỗi 15 phút. Yêu cầu:

- Chạy bằng tài khoản đăng nhập thường, không dùng root.
- Chỉ ghi vào `$HOME/cron-lab`.
- Chạy thử mỗi phút trước khi chuyển sang lịch chính thức.
- Nếu một bản đang chạy, bản tiếp theo không ghi đè đồng thời.
- Chỉ công bố báo cáo mới sau khi thu thập thành công.
- Có thể tháo lịch thử mà không ảnh hưởng tác vụ khác.

Các lệnh sau chạy trong terminal của **tài khoản thường**. Nếu đang ở shell root, chuyển sang tài khoản lab trước. Chúng không phải các lệnh cần dán nguyên khối vào crontab.

### 6.2. Kiểm tra điều kiện

```bash
id -un
printf 'HOME=%s\n' "$HOME"
dpkg-query -W cron
systemctl status cron --no-pager
command -v flock
```

Cần có dịch vụ `cron` đang hoạt động và `flock` của util-linux. Nếu chưa cài cron, trên máy ảo thực hành do bạn quản trị có thể chuẩn bị:

```bash
sudo apt update
sudo apt install cron
sudo systemctl enable --now cron
```

Đây là bước cài dịch vụ của máy, không phải lý do để chạy script báo cáo bằng root. Nếu máy sử dụng bộ lập lịch khác theo chính sách quản trị, xác nhận cấu hình trước, không thay thế dịch vụ một cách tùy tiện.

### 6.3. Tạo script cục bộ

Kiểm tra trước để tránh ghi đè một bản lab đã có:

```bash
ls -ld "$HOME/cron-lab"
```

Nếu thư mục đã tồn tại, kiểm tra nội dung và giữ lại phần đang cần dùng trước khi tiếp tục. Trong một thư mục lab mới:

```bash
mkdir -p "$HOME/cron-lab/bin" "$HOME/cron-lab/state" "$HOME/cron-lab/log"
chmod 700 "$HOME/cron-lab" "$HOME/cron-lab/bin" \
  "$HOME/cron-lab/state" "$HOME/cron-lab/log"

cat > "$HOME/cron-lab/bin/disk-report" <<'EOF'
#!/bin/sh
set -eu
umask 077
PATH=/usr/bin:/bin
export PATH

base="$HOME/cron-lab"

# Thu muc state da duoc chuan bi va chi tai khoan lab duoc ghi.
exec 9>"$base/state/disk-report.lock"
if ! /usr/bin/flock -n 9; then
    printf 'SKIP: cannot acquire disk-report lock\n' >&2
    exit 75
fi

# Ghi vao tep tam cung thu muc; chi thay bao cao sau khi thanh cong.
tmp=$(/usr/bin/mktemp "$base/state/.disk-report.XXXXXX")
trap '/usr/bin/rm -f -- "$tmp"' 0
trap 'exit 1' HUP INT TERM

{
    printf 'time='
    /usr/bin/date --iso-8601=seconds
    /usr/bin/df -h -- /
} > "$tmp"

/usr/bin/mv -f -- "$tmp" "$base/state/disk-report.txt"
printf 'OK: disk-report updated\n'
EOF

chmod 700 "$HOME/cron-lab/bin/disk-report"
```

Giải thích thiết kế của ví dụ:

- `umask 077` giới hạn quyền của tệp mới.
- Khóa `flock` không chờ (`-n`) giúp bản đến sau kết thúc thay vì xếp hàng vô hạn.
- Mã `75` là quy ước của script này khi không lấy được khóa, không phải mã mà cron tự tạo.
- `mktemp` tạo tệp tạm; `mv` trong cùng thư mục công bố bản mới sau khi `df` thành công. Đây không phải cơ chế sao lưu chống mất điện.
- `trap` dọn tệp tạm khi shell thoát bình thường hoặc xử lý các tín hiệu đã khai báo. Nó không xử lý được `SIGKILL` hoặc sự cố mất điện.
- Báo cáo chỉ giữ một bản mới nhất; log là nơi lưu các dòng kết quả của nhiều lần chạy.

`flock` chỉ ngăn các tiến trình cùng tuân theo khóa đó. Không xóa tệp khóa khi tác vụ còn chạy; một tệp khóa khác được tạo lại không còn bảo vệ cùng đối tượng khóa. Phòng lab nên đặt trên hệ thống tệp cục bộ; hành vi khóa trên NFS/CIFS có giới hạn riêng. Xem [flock(1) của util-linux](https://manpages.debian.org/bookworm/util-linux/flock.1.en.html).

### 6.4. Chạy thử ngoài cron với môi trường tối thiểu

```bash
/bin/sh -n "$HOME/cron-lab/bin/disk-report"

/usr/bin/env -i HOME="$HOME" LOGNAME="$(id -un)" PATH=/usr/bin:/bin \
  /bin/sh -c 'cd / && exec "$HOME/cron-lab/bin/disk-report"'

cat "$HOME/cron-lab/state/disk-report.txt"
```

`sh -n` chỉ kiểm tra cú pháp shell, không chứng minh quyền ghi hay kết quả đúng. Lần chạy tiếp theo dùng môi trường rút gọn và thư mục làm việc `/` để phát hiện phụ thuộc ngoài ý muốn vào terminal. Nó không mô phỏng đầy đủ PAM hoặc mọi điều kiện của cron.

Kết quả cần có:

- Terminal xuất `OK: disk-report updated`.
- Báo cáo chứa `time=...` và kết quả `df` cho `/`.
- Tài khoản thường sở hữu báo cáo và ghi được log.

Thời gian, tên thiết bị và dung lượng phụ thuộc máy thật; không đối chiếu với một con số cố định trong bài.

Có thể thử khóa bằng hai terminal. Ở terminal A, giữ khóa 60 giây:

```bash
/usr/bin/flock "$HOME/cron-lab/state/disk-report.lock" /bin/sleep 60
```

Trong lúc đó, ở terminal B:

```bash
"$HOME/cron-lab/bin/disk-report"
printf 'exit=%s\n' "$?"
```

Kỳ vọng terminal B ghi `SKIP` và trả `75`; báo cáo cũ không bị thay bởi lần này. Khi lệnh `sleep` kết thúc, khóa tự được nhả. Ví dụ này kiểm tra chính sách bỏ qua lần trùng, không kiểm tra việc tự thử lại sau lỗi.

### 6.5. Cài lịch thử và kiểm chứng

Trước hết xem lịch hiện có:

```bash
crontab -l
```

Thông báo chưa có crontab trên tài khoản mới là bình thường. Nếu đã có lịch, lưu bản sao ở nơi riêng tư trước khi sửa và không thay thế các dòng khác. `crontab some-file` cài lại **toàn bộ bảng lịch**, không phải thao tác thêm một dòng.

Mở trình soạn thảo:

```bash
crontab -e
```

Thêm dòng sau, giữ nguyên các lịch khác:

```cron
# BEGIN cron-lab-disk
* * * * * "$HOME/cron-lab/bin/disk-report" >> "$HOME/cron-lab/log/disk-report.log" 2>&1
# END cron-lab-disk
```

Đảm bảo có ký tự xuống dòng ở cuối tệp. Viết chú thích trên dòng riêng. Sau khi lưu, kiểm tra lại:

```bash
crontab -l
```

Giữ máy bật và dịch vụ cron hoạt động. Sau ít nhất hai mốc sang phút mới, kiểm tra:

```bash
tail -n 10 "$HOME/cron-lab/log/disk-report.log"
stat "$HOME/cron-lab/state/disk-report.txt"
cat "$HOME/cron-lab/state/disk-report.txt"
```

Đạt khi có nhiều dòng `OK` do các lần cron gọi, thời gian trong báo cáo được cập nhật và nội dung `df` hợp lý. Một lần chạy tay trước đó chưa chứng minh lịch cron hoạt động.

Sau khi kiểm chứng, dùng `crontab -e` **thay dòng thử**, không thêm một dòng lịch thứ hai:

```cron
# BEGIN cron-lab-disk
*/15 * * * * "$HOME/cron-lab/bin/disk-report" >> "$HOME/cron-lab/log/disk-report.log" 2>&1
# END cron-lab-disk
```

Nếu kết thúc bài thực hành, xóa riêng ba dòng thuộc khối `cron-lab-disk` bằng `crontab -e` rồi đọc lại `crontab -l`. Không dùng `crontab -r` để gỡ một tác vụ vì tùy chọn đó xóa toàn bộ crontab của tài khoản. Ý nghĩa cài bảng lịch, `-e` và `-r` có trong [crontab(1)](https://manpages.debian.org/bookworm/cron/crontab.1.en.html).

## 7. Chuyển cùng tác vụ sang lịch hệ thống

Phần này là phương án thay thế để quan sát sự khác biệt cú pháp, không phải yêu cầu chạy thêm bản thứ hai.

Giả sử tài khoản lab thực tế là `linh` và home của tài khoản là `/home/linh`. Nếu máy dùng tên khác, thay **đồng bộ tên tài khoản và mọi đường dẫn** bên dưới. Xóa dòng lịch người dùng của ví dụ trước trước khi cài lịch hệ thống.

### 7.1. Xác nhận tài khoản và chạy thử đúng quyền

```bash
id linh

sudo -u linh /usr/bin/env -i HOME=/home/linh LOGNAME=linh PATH=/usr/bin:/bin \
  /bin/sh -c 'cd / && exec /home/linh/cron-lab/bin/disk-report'
```

Nếu thất bại vì quyền hoặc đường dẫn, sửa đúng nguyên nhân trước. Không đổi username thành `root` để bỏ qua lỗi.

### 7.2. Tạo tệp lịch hệ thống riêng

Dùng một tên mới không trùng tệp đã có:

```bash
sudoedit /etc/cron.d/cron-lab-disk
```

Nội dung tệp, có xuống dòng ở cuối:

```cron
SHELL=/bin/sh
PATH=/usr/bin:/bin

# m h dom mon dow user command
*/15 * * * * linh /home/linh/cron-lab/bin/disk-report >> /home/linh/cron-lab/log/disk-report.log 2>&1
```

Kiểm tra quyền:

```bash
sudo chown root:root /etc/cron.d/cron-lab-disk
sudo chmod 0644 /etc/cron.d/cron-lab-disk
sudo cat /etc/cron.d/cron-lab-disk
ls -l /etc/cron.d/cron-lab-disk
```

Tệp lịch thuộc root, nhưng **tiến trình báo cáo chạy bằng linh**. Tệp này không cần `chmod +x`. Script báo cáo vẫn cần quyền thực thi cho `linh`.

Không chạy `crontab /etc/cron.d/cron-lab-disk`: lệnh đó sẽ cố cài nội dung vào crontab người dùng, là định dạng khác. Dịch vụ cron theo dõi thay đổi cấu hình; với gói đang xét, không cần khởi động lại dịch vụ mỗi lần sửa lịch. Các quy tắc này được mô tả tại [cron(8)](https://manpages.debian.org/bookworm/cron/cron.8.en.html).

Để thử nhanh, có thể tạm đổi riêng phần lịch sang `* * * * *`, kiểm chứng như phần trước rồi đổi lại. Khi dừng thử nghiệm, comment riêng dòng tác vụ bằng `#` ở đầu dòng và kiểm tra lại tệp. Không dừng cả dịch vụ cron vì điều đó ảnh hưởng các lịch khác. Vô hiệu hóa lịch chỉ ngăn các lần gọi mới; không tự dừng tiến trình đang chạy.

## 8. Quy trình chẩn đoán khi tác vụ không chạy

Đi theo thứ tự để tránh sửa quyền hoặc lịch một cách ngẫu nhiên.

### Bước 1: Đúng lịch, đúng tài khoản, đúng tệp?

```bash
crontab -l
sudo crontab -u linh -l
sudo cat /etc/cron.d/cron-lab-disk
```

Chỉ dùng các lệnh liên quan đến nơi đã cài tác vụ của bạn. Chạy `crontab -l` bằng tài khoản hiện tại không hiển thị mọi tác vụ của máy. Kiểm tra cột username chỉ xuất hiện ở định dạng hệ thống.

### Bước 2: Dịch vụ và đồng hồ có đúng không?

```bash
systemctl is-active cron
timedatectl status
```

Kiểm tra máy có bật ở mốc đến hạn không và lịch đang được hiểu theo múi giờ nào. Không đặt lịch quá xa rồi kết luận từ việc chưa thấy kết quả; thử một lịch mỗi phút trong thời gian ngắn.

### Bước 3: Cron có ghi nhận việc gọi lệnh không?

```bash
sudo journalctl -u cron --since "15 minutes ago" --no-pager
sudo journalctl -t CRON --since "15 minutes ago" --no-pager
```

Nếu máy cấu hình rsyslog ghi `/var/log/syslog`, có thể xem thêm:

```bash
sudo grep CRON /var/log/syslog | tail -n 30
```

Cách lưu và giữ log phụ thuộc cấu hình máy. Không thấy thông tin ở một nguồn duy nhất chưa đủ kết luận cron không chạy. Log cron không mặc định chứa toàn bộ stdout/stderr đã chuyển hướng của script.

### Bước 4: Đầu ra của chương trình nói gì?

| Hiện tượng | Điều cần kiểm tra trước |
|---|---|
| `command not found` | Đường dẫn chương trình, `PATH`, môi trường ảo có được gọi rõ ràng không |
| `Permission denied` | Tài khoản chạy, quyền thực thi script, quyền đi qua thư mục cha, quyền ghi log |
| Không có tệp log | Thư mục log đã tồn tại chưa, shell có mở được tệp chuyển hướng không |
| Có log gọi lệnh nhưng báo cáo không đổi | Lỗi trong script, khóa đang bị giữ, chương trình kết thúc trước khi công bố báo cáo |
| Tác vụ chạy nhiều lần ngoài dự kiến | Hai lịch trùng nhau, lịch thử chưa gỡ, hiểu sai hai trường ngày hoặc bước thời gian |
| Script trong `cron.daily` không được chọn | Tên tệp, bit thực thi, kết quả `run-parts --test` |
| Lỗi shell dù lệnh chạy được trong Bash | Shebang, `SHELL` và cú pháp thực tế của script |

Không dùng `chmod 777` làm cách chữa chung. Với ví dụ này, xác nhận đúng tài khoản có quyền trên `$HOME/cron-lab` là đủ; không mở quyền ghi cho người khác.

## 9. Khi cron không phải lựa chọn phù hợp

- Nếu máy thường tắt và bạn cần công việc theo chu kỳ ngày vẫn được thực hiện khi máy hoạt động trở lại, cân nhắc **Anacron**. Nó theo dõi việc chạy bằng dấu thời gian theo ngày, không thay thế cron cho yêu cầu chính xác từng phút. Xem [anacron(8)](https://manpages.debian.org/bookworm/anacron/anacron.8.en.html).
- Nếu cần quan hệ phụ thuộc dịch vụ, trạng thái thực thi dễ theo dõi hoặc xử lý lịch bị lỡ, cân nhắc **systemd timer**. Với lịch `OnCalendar=`, `Persistent=true` có thể kích hoạt một lần chạy bù khi timer được kích hoạt lại sau thời gian không hoạt động; nó không phát lại mọi mốc đã lỡ thành từng lần riêng. Xem [tài liệu chính thức systemd.timer](https://www.freedesktop.org/software/systemd/man/256/systemd.timer.html).
- Nếu cần “chạy lại ngay khi lỗi”, giới hạn thời gian, hàng đợi hoặc bảo đảm xử lý đúng một lần, phải thiết kế thêm cơ chế phù hợp. Một dòng crontab đơn lẻ không cung cấp các bảo đảm đó.

## 10. Tự kiểm tra và đối chiếu

### Câu hỏi

1. Vì sao thêm `root` vào sau năm trường của `sudo crontab -e` là sai?
2. Lịch `0 10 1 * 1` chạy vào những ngày nào?
3. Cài `*/20 * * * *` lúc 10:07 thì mốc tiếp theo là 10:20 hay 10:27?
4. Cron đã ghi log khởi chạy nhưng không có báo cáo mới. Cần kiểm tra gì?
5. Đổi lịch người dùng sang `/etc/cron.d` cần thay đổi những gì?

### Đối chiếu

1. Đó vẫn là crontab riêng của root. Không có cột username; từ `root` sẽ bị hiểu là phần đầu của lệnh.
2. Lúc 10:00 ngày 1 mỗi tháng và mọi thứ hai, theo quy tắc HOẶC khi hai trường ngày bị giới hạn.
3. 10:20. Lịch khớp các mốc phút 0, 20, 40 trên đồng hồ.
4. Kiểm tra đúng tài khoản, stderr/log của script, quyền ghi, khóa và nội dung báo cáo. Log khởi chạy chưa chứng minh công việc hoàn tất.
5. Gỡ lịch cũ để tránh trùng; thêm username; khai báo môi trường cần thiết; dùng đường dẫn đúng; kiểm tra root sở hữu tệp cấu hình và không cho nhóm/người khác ghi; xác minh kết quả dưới đúng tài khoản.

## 11. Checklist trước khi giữ một lịch lâu dài

- [ ] Đã chọn đúng loại crontab và đúng tài khoản chạy.
- [ ] Đã diễn giải năm trường bằng lời, kiểm tra múi giờ và các mốc sắp tới.
- [ ] Script chạy được bằng đúng tài khoản trong môi trường tối thiểu.
- [ ] Không phụ thuộc alias, shell tương tác hoặc thư mục terminal.
- [ ] Có chỗ lưu kết quả, lỗi và cách biết một lần chạy thất bại.
- [ ] Có chính sách khi chạy chồng, chạy quá lâu hoặc bỏ lỡ lịch.
- [ ] Không để root thực thi nội dung do tài khoản thường có thể sửa.
- [ ] Đã kiểm chứng ít nhất một lần cron thật sự tạo kết quả mới.
- [ ] Đã thay hoặc gỡ lịch thử, không để hai bản lịch hoạt động song song.
- [ ] Đã dự kiến dung lượng log và cách vô hiệu hóa riêng tác vụ.

**Kết luận:** bắt đầu bằng tài khoản ít quyền nhất, đưa logic vào script có thể chạy thử, giữ dòng lịch ngắn và kiểm chứng đầu ra. Sự khác biệt quyết định giữa cron người dùng và cron hệ thống là nơi quản lý lịch, cách chỉ định tài khoản và trách nhiệm về quyền, không phải chỉ là có dùng `sudo` hay không.
