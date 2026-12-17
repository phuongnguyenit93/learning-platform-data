# Xoay vòng nhật ký bằng logrotate và kiểm tra cấu hình

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vì sao đổi tên tệp chưa đủ để một dịch vụ chuyển sang ghi nhật ký mới.
- Chọn điều kiện xoay theo thời gian hoặc dung lượng mà không nhầm với lịch chạy.
- Đọc một cấu hình logrotate, kiểm tra thử không thay đổi dữ liệu và nhận biết lỗi vận hành.
- Thực hiện hai lần xoay trên nhật ký giả, rồi chứng minh các bản ghi vẫn còn nguyên.

Môi trường thực hành là Ubuntu dùng Bash và gói `logrotate`. Các nguyên tắc cũng hữu ích trên những bản phân phối khác, nhưng đường dẫn, phiên bản gói và cách lập lịch có thể khác.

> Chỉ quản lý nhật ký thuộc phạm vi được giao. Chính sách lưu giữ phải được duyệt trước khi triển khai. Khi có yêu cầu bảo toàn dữ liệu phục vụ điều tra hoặc kiểm toán, không rút ngắn lưu giữ, ép xoay nhiều lần hay loại bỏ bản cũ để giải phóng đĩa. Bài thực hành chỉ tạo dữ liệu giả trong một thư mục riêng, không sửa nhật ký hệ thống.

## 1. Xoay vòng giải quyết vấn đề gì?

Một tệp nhật ký tăng liên tục có thể chiếm hết phân vùng, khiến cả dịch vụ ghi log lẫn những thành phần dùng chung đĩa gặp lỗi. Chia lịch sử thành những phần nhỏ giúp quản trị viên đọc, chuyển vào kho lưu trữ và theo dõi dung lượng dễ hơn.

logrotate quản lý các tệp log theo quy tắc. Nó không thay thế hệ thống sao lưu, bộ thu thập tập trung hoặc cơ chế phát hiện sự kiện. Dự án mô tả công cụ dùng cho việc xoay, nén và quản lý các phiên bản nhật ký. [Giới thiệu chính thức của logrotate](https://github.com/logrotate/logrotate/blob/main/README.md).

Cần phân biệt ba khái niệm:

| Khái niệm | Câu hỏi cần trả lời |
| --- | --- |
| Lịch gọi chương trình | Khi nào cron hoặc systemd chạy logrotate? |
| Điều kiện xoay | Khi được gọi, tệp này đã đủ điều kiện chưa? |
| Chính sách lưu giữ | Giữ bao nhiêu phiên bản, và bản lịch sử cần được chuyển đi đâu? |

Ví dụ, cấu hình có ngưỡng dung lượng nhưng chương trình chỉ được gọi mỗi ngày thì không có ai kiểm tra ngưỡng trong suốt phần còn lại của ngày.

Không áp dụng quy tắc tệp văn bản cho mọi thứ bên dưới `/var/log`. Journal nhị phân của systemd có cấu hình dung lượng và lưu giữ riêng trong `journald.conf`; không đưa `*.journal` vào một stanza logrotate. [Tài liệu systemd về journald.conf](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html).

## 2. Đường dẫn, inode và tiến trình đang ghi

Hình dung một dịch vụ đang giữ file descriptor trỏ đến nội dung của `app.log`. Trong kiểu xoay đổi tên thông thường:

```text
Trước:
  app.log ------> inode A <------ tiến trình đang ghi

Sau đổi tên và tạo tệp:
  app.log.1 ----> inode A <------ tiến trình có thể vẫn ghi tại đây
  app.log ------> inode B

Sau khi dịch vụ đóng và mở lại log:
  app.log.1 ----> inode A
  app.log ------> inode B <------ tiến trình ghi mới
```

Tên tệp là một lối truy cập, không phải lời ra lệnh cho tiến trình mở lại file descriptor. Vì vậy, nhìn thấy `app.log` mới xuất hiện chưa chứng minh hoạt động ghi đã chuyển sang tệp mới.

Với dịch vụ thực, cần một cơ chế mở lại log do dịch vụ hỗ trợ. Cơ chế đó có thể là lệnh chuyên biệt hoặc tín hiệu được tài liệu của dịch vụ quy định. Không mặc định mọi dịch vụ đều mở lại log bằng `SIGHUP`, và không dùng `reload` chỉ vì tên lệnh có vẻ phù hợp.

Nếu đầu ra có tệp chữ ký, chỉ mục hoặc mã hóa đi kèm, phải xem chúng như một bộ dữ liệu. Tài liệu rsyslog lưu ý rằng việc xoay riêng từng phần có thể làm bộ nhật ký không nhất quán. [Lưu ý của mô-đun omfile](https://docs.rsyslog.com/doc/configuration/modules/omfile.html#caveats-known-bugs).

### Vì sao không chọn copytruncate làm mặc định?

`copytruncate` có khoảng đua giữa sao chép và thu ngắn tệp, có thể mất bản ghi. Do đó bài này ưu tiên đổi tên và mở lại log. `delaycompress` chỉ hoãn nén, không sửa được việc dịch vụ tiếp tục giữ tệp cũ. Đây là các giới hạn được ghi trong [hướng dẫn logrotate](https://github.com/logrotate/logrotate/blob/main/logrotate.8.in).

Nếu dịch vụ không hỗ trợ chuyển tệp an toàn, cần đánh giá lại cách thu thập log thay vì âm thầm chấp nhận mất dữ liệu.

## 3. Đọc cấu hình trên Ubuntu

Những vị trí thường gặp:

- `/etc/logrotate.conf`: cấu hình đầu vào cấp hệ thống.
- `/etc/logrotate.d/`: các quy tắc theo gói hoặc dịch vụ, khi được cấu hình chính đưa vào.
- Tệp trạng thái: ghi mốc xoay đã biết; trên Ubuntu thường là `/var/lib/logrotate/status`, nhưng cần đối chiếu bản cài thực tế.

Các lệnh khảo sát chỉ đọc:

```bash
logrotate --version
man logrotate
sed -n '1,200p' /etc/logrotate.conf
ls -l /etc/logrotate.d/
```

Đừng sao chép quy tắc của một gói sang tệp mới rồi để cả hai cùng quản lý một đường dẫn. Cũng đừng đặt bản sao cấu hình dự phòng lẫn trong thư mục được include; nên lưu nó ở nơi riêng được quản lý.

Một quy tắc có dạng:

```text
"/duong/dan/chinh-xac/app.log" {
    cac_chi_thi
}
```

Đường dẫn trên chỉ minh họa cú pháp, không phải cấu hình để cài đặt. Dùng đường dẫn hẹp, dễ kiểm tra. Mẫu `*` quá rộng dễ gom cả tệp đã xoay, bản sao hoặc dữ liệu không thuộc dịch vụ.

### Những chỉ thị cần đọc được

| Chỉ thị | Ý nghĩa ngắn |
| --- | --- |
| `daily` | Chu kỳ theo ngày. |
| `rotate 14` | Giữ 14 phiên bản đã xoay, không tính tệp đang ghi. |
| `compress` | Nén bản cũ. |
| `delaycompress` | Hoãn nén bản vừa xoay đến lần kế tiếp. |
| `notifempty` | Bỏ qua tệp rỗng. |
| `missingok` | Chấp nhận tệp không tồn tại. |
| `create 0640 USER GROUP` | Tạo tệp mới với quyền và chủ sở hữu chỉ định. |
| `su USER GROUP` | Chọn danh tính thực hiện thao tác xoay. |
| `dateext` / `nodateext` | Chọn hậu tố ngày hoặc hậu tố số. |

`postrotate` đến `endscript` chứa thao tác sau xoay; `sharedscripts` gom chạy hook một lần cho nhóm có tệp cần xoay. Hook chạy theo người gọi logrotate, không theo `su`. [Tham chiếu cú pháp chính thức](https://github.com/logrotate/logrotate/blob/main/logrotate.8.in).

Những quyết định cần đánh giá thêm khi đọc bảng:

- `missingok` hợp lý khi ứng dụng có thể chưa sinh log. Với một nguồn bắt buộc phải tồn tại, chấp nhận tệp thiếu có thể che giấu lỗi đường dẫn.
- Quyền `0640` chưa đủ nếu chủ sở hữu sai hoặc dịch vụ không đi qua được thư mục cha.
- Quy tắc chạy bằng root không được nằm trong tệp mà người dùng không tin cậy có thể sửa. Một hook có quyền cao là một phần của cấu hình vận hành cần được kiểm soát.
- Quyền ghi của thư mục và quyền ghi của tệp là hai kiểm tra khác nhau. Đổi tên cần quyền thích hợp trên thư mục.
- Không thêm `su` chỉ để làm mất thông báo lỗi. Danh tính được chọn phải phù hợp cả thao tác đổi tên lẫn việc tạo tệp mới.

## 4. Chọn điều kiện thời gian và dung lượng

Ba cách sau thể hiện ba ý định khác nhau:

```text
# A: chỉ dựa vào dung lượng
size 100M

# B: phải đủ chu kỳ ngày và vượt dung lượng tối thiểu
daily
minsize 10M

# C: đến chu kỳ ngày thì xoay; có thể xoay sớm khi vượt ngưỡng
daily
maxsize 100M
```

Không đặt cả ba nhóm vào cùng một stanza. `size` không có nghĩa là điều kiện bổ sung cho `daily`; hai lựa chọn này có quan hệ ưu tiên theo thứ tự. Dùng `minsize` hoặc `maxsize` để diễn đạt sự kết hợp chủ ý. [Mục Frequency và File selection của logrotate](https://manpages.ubuntu.com/manpages/noble/man8/logrotate.8.html).

Tự suy ra kết quả cho ba chính sách A, B, C. Giả sử log không rỗng, trạng thái trước đó đã có và không còn điều kiện chặn nào khác:

| Đã đến chu kỳ ngày? | Dung lượng hiện tại | A | B | C |
| --- | --- | --- | --- | --- |
| Chưa | 20M | Không | Không | Không |
| Chưa | 120M | Có | Không | Có |
| Rồi | 20M | Không | Có | Có |
| Rồi | 5M | Không | Không | Có |

Bảng là phép áp dụng các quy tắc vào dữ kiện giả định, không phải đầu ra đã chạy trên máy của bạn.

### Ngưỡng dung lượng không phải hạn mức cứng

Giả sử một hệ thống chỉ kiểm tra mỗi 24 giờ và ứng dụng có thể sinh 40 MiB/giờ. Phần tăng thêm giữa hai lần kiểm tra có thể là:

```text
40 MiB/giờ × 24 giờ = 960 MiB
```

Đó là 960 MiB có thể xuất hiện trước lần kiểm tra kế tiếp, dù người quản trị dự kiến những tệp nhỏ hơn nhiều. Cách xử lý là tính lại tần suất kiểm tra, dự phòng đĩa và cảnh báo tốc độ tăng, không chỉ giảm con số trong cấu hình.

### Số phiên bản không bảo đảm số ngày

Nếu một chính sách giữ 14 bản nhưng tải cao gây khoảng 6 lần xoay mỗi ngày, lịch sử cục bộ chỉ ở mức vài ngày, xấp xỉ `14 / 6 ≈ 2,3` ngày trong giả định đều tải. Đây không phải bảo đảm lưu đủ 14 ngày.

Khi cần lịch sử theo một khoảng thời gian đã cam kết, phải thiết kế kho lưu trữ và kiểm chứng khả năng truy xuất. Đừng thay đổi số bản chỉ dựa vào chỗ trống hiện tại.

## 5. Kiểm tra cấu hình khác với thực hiện xoay

Tham chiếu chính thức phân biệt các chế độ: `--debug` không thay đổi log hoặc trạng thái; `--verbose` chỉ tăng thông tin, không biến lệnh thành mô phỏng; `--force` yêu cầu xoay thật; `--state` chọn tệp trạng thái khác. [Các tùy chọn logrotate](https://manpages.ubuntu.com/manpages/noble/man8/logrotate.8.html).

Quy trình nên có hai lớp:

1. Kiểm tra thử để đọc cách chương trình hiểu cấu hình.
2. Kiểm tra vận hành trên dữ liệu giả hoặc môi trường được phép thay đổi.

Một lần kiểm tra thử không chứng minh được rằng tài khoản có thể tạo tệp thật, chương trình nén chạy được hoặc hook mở lại log thành công.

### Kiểm tra một quy tắc và kiểm tra toàn bộ cấu hình

Trên máy được giao quản trị, lệnh sau là kiểm tra thử:

```bash
sudo logrotate --debug /etc/logrotate.conf
```

Có thể kiểm tra riêng một tệp, chẳng hạn `/etc/logrotate.d/ten-dich-vu`, nhưng nó không tự nhận mọi mặc định trong cấu hình chính. Vì vậy sau kiểm tra riêng vẫn phải kiểm tra đầu vào tổng thể.

Đọc cả mã thoát lẫn thông báo. Không chỉ tìm dòng “reading config file” rồi kết luận đạt. Cần xác nhận đường dẫn đã khớp đúng, các quy tắc không trùng, và lý do “cần xoay” hoặc “chưa cần xoay” phù hợp kỳ vọng.

Tệp trạng thái là dữ liệu vận hành, không phải tệp tạm để xóa cho chương trình chạy lại. Cũng không dùng một tệp trạng thái khác như cách thử an toàn trên log thật: trạng thái tách biệt không làm tách biệt các tệp log mà cấu hình trỏ tới.

## 6. Thực hành có lời giải: hai lần xoay, giữ đủ năm bản ghi

### 6.1. Đề bài và giới hạn an toàn

Bạn cần tạo một nhật ký giả gồm ba bản ghi, xoay một lần, ghi tiếp hai bản ghi, rồi xoay lần thứ hai. Kết quả phải:

- Có một tệp hiện hành mới và các bản cũ đúng thứ tự.
- Bản cũ nhất đọc lại được sau nén.
- Khôi phục được đúng năm dòng theo thứ tự ban đầu.
- Không sửa cấu hình hệ thống, không dùng nhật ký thật, không chạy bằng root.

Dùng một phiên Bash thường trên Ubuntu. Các khối lệnh sau dùng chung biến `LAB`; không mở shell mới giữa bài. Nếu thiếu `logrotate`, `gzip` hoặc `cmp`, chuẩn bị gói tương ứng trên máy thực hành trước.

Các kết quả dưới đây là kỳ vọng để tự đối chiếu. Chúng không phải kết quả đo từ máy của bạn.

### 6.2. Tạo vùng dữ liệu mới

```bash
command -v logrotate
command -v gzip
command -v cmp
id -u

umask 077
LAB=$(mktemp -d "$HOME/logrotate-lab.XXXXXX")
printf 'Thu muc thuc hanh: %s\n' "$LAB"

printf '%s\n' \
  'record-001 start' \
  'record-002 request-ok' \
  'record-003 checkpoint' > "$LAB/seed.log"

cp -- "$LAB/seed.log" "$LAB/app.log"
LAB_USER=$(id -un)
LAB_GROUP=$(id -gn)
```

`id -u` phải khác `0`. Kiểm tra `mktemp` thành công và `LAB` có đường dẫn cụ thể trước khi tiếp tục. `seed.log` là bản đối chiếu do chính bài tạo ra; nó không nằm trong mẫu xoay.

Không đặt thư mục thử bên trong `/var/log`, không thay `app.log` bằng log của dịch vụ đang chạy.

### 6.3. Viết cấu hình độc lập

```bash
cat > "$LAB/lab.conf" <<EOF
"$LAB/app.log" {
    size 1
    rotate 3
    compress
    delaycompress
    nodateext
    notifempty
    nomissingok
    create 0600 $LAB_USER $LAB_GROUP
}
EOF

cat "$LAB/lab.conf"
```

Ngưỡng `size 1` được chọn riêng cho dữ liệu giả vài dòng để khỏi chờ lịch ngày hoặc dùng ép xoay. `rotate 3` cho đủ chỗ giữ hai bản của bài; chỉ thực hiện đúng hai lần xoay như hướng dẫn.

Đây là cấu hình độc lập, không include quy tắc hệ thống. Mỗi lệnh `printf` đóng tệp sau khi ghi xong nên không có tiến trình lâu dài cần hook mở lại log. Kết quả bài này không kiểm chứng việc mở lại log của một dịch vụ thực.

### 6.4. Kiểm tra thử trước

```bash
logrotate --debug --state "$LAB/state" "$LAB/lab.conf" \
  > "$LAB/debug.txt" 2>&1
rc=$?
cat "$LAB/debug.txt"
printf 'Ma thoat debug: %s\n' "$rc"

cmp -- "$LAB/seed.log" "$LAB/app.log"
ls -la "$LAB"
```

Tự đối chiếu:

- Mã thoát là `0`; nếu khác, dừng để xử lý thông báo.
- `cmp` không in gì và trả `0`, nghĩa là nội dung chưa đổi.
- Chưa có `app.log.1`; `state` chưa được ghi bởi lần kiểm tra thử.
- Báo cáo phải nhắc đúng đường dẫn bên trong `LAB`, không phải nhật ký khác.

Thông báo mô phỏng có thể mô tả thao tác dự kiến, nhưng việc được mô tả không có nghĩa đã xảy ra.

### 6.5. Xoay thật lần thứ nhất

Chỉ tiếp tục khi các kiểm tra phía trên đạt.

```bash
logrotate --verbose --state "$LAB/state" "$LAB/lab.conf" \
  > "$LAB/run-1.txt" 2>&1
rc=$?
cat "$LAB/run-1.txt"
printf 'Ma thoat lan 1: %s\n' "$rc"
```

Nếu mã thoát khác `0`, dừng, giữ báo cáo và kiểm tra hiện trạng trước khi chạy lại. Nếu bằng `0`, tiếp tục:

```bash
ls -li "$LAB"/app.log*
wc -l "$LAB/app.log" "$LAB/app.log.1"
cmp -- "$LAB/seed.log" "$LAB/app.log.1"
stat -c '%a %U %G %n' "$LAB/app.log"
```

Kỳ vọng:

- `app.log`: 0 dòng, quyền `600`, thuộc tài khoản thực hành.
- `app.log.1`: 3 dòng, giống hệt `seed.log`.
- Bản `.1` chưa nén vì đã chọn hoãn nén.
- Tệp trạng thái riêng đã được tạo.

Khi xem inode qua `ls -li`, bạn đang đối chiếu việc có hai tệp, không dùng con số inode cụ thể làm đáp án cố định.

### 6.6. Ghi thêm và xoay lần thứ hai

```bash
printf '%s\n' \
  'record-004 request-ok' \
  'record-005 stop' >> "$LAB/app.log"

logrotate --verbose --state "$LAB/state" "$LAB/lab.conf" \
  > "$LAB/run-2.txt" 2>&1
rc=$?
cat "$LAB/run-2.txt"
printf 'Ma thoat lan 2: %s\n' "$rc"
```

Nếu mã thoát bằng `0`, kiểm tra:

```bash
ls -l "$LAB"/app.log*
gzip -t "$LAB/app.log.2.gz"

gzip -cd "$LAB/app.log.2.gz" > "$LAB/older-restored.log"
cmp -- "$LAB/seed.log" "$LAB/older-restored.log"

cat "$LAB/older-restored.log" "$LAB/app.log.1" "$LAB/app.log" \
  > "$LAB/reconstructed.log"

wc -l "$LAB/reconstructed.log"
cat "$LAB/reconstructed.log"
```

Kỳ vọng của lần thứ hai:

| Tệp | Nội dung |
| --- | --- |
| `app.log` | Rỗng, chờ lượt ghi mới |
| `app.log.1` | `record-004` và `record-005` |
| `app.log.2.gz` | Ba bản ghi đầu, đã nén |
| `reconstructed.log` | Đủ năm dòng, từ `record-001` đến `record-005` |

`gzip -t` và `cmp` phải trả `0`. Chỉ thấy tên tệp `.gz` chưa đủ: kiểm tra nội dung và thứ tự mới cho thấy bài thực hành đã bảo toàn dữ liệu.

Giữ lại thư mục để đối chiếu cấu hình, trạng thái và hai báo cáo. Bài không yêu cầu thao tác dọn dữ liệu.

## 7. Kiểm tra lịch chạy thực tế

Trên hệ thống dùng systemd, khảo sát:

```bash
systemctl list-timers --all logrotate.timer
systemctl cat logrotate.timer logrotate.service
systemctl status logrotate.timer logrotate.service --no-pager
journalctl -u logrotate.service --since today --no-pager
```

`list-timers` cho biết các mốc trước và kế tiếp; `cat` giúp xem định nghĩa unit và phần ghi đè đang có. [Tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Dự án logrotate có ví dụ timer theo ngày, có trì hoãn ngẫu nhiên và cơ chế chạy bù. Đây chỉ là ví dụ upstream, không phải bằng chứng mọi máy Ubuntu chạy cùng một giờ. [Ví dụ logrotate.timer](https://github.com/logrotate/logrotate/blob/main/examples/logrotate.timer).

Nếu không có unit, khảo sát cơ chế cron và gói đã cài thay vì bật thêm một lịch mới ngay. Tránh để hai lịch quản lý cùng một tập log.

Dịch vụ kiểu oneshot có thể ở trạng thái `inactive` sau khi chạy thành công. Hãy đối chiếu kết quả lần chạy và nhật ký thực thi, không kết luận lỗi chỉ từ chữ `inactive`.

Khi lệnh thủ công chạy được nhưng lần định kỳ thất bại, so sánh:

- Tài khoản chạy và quyền truy cập.
- Đường dẫn chương trình trong hook.
- Môi trường chạy, thư mục làm việc và quyền hạn chế của unit.
- Tệp trạng thái và các cấu hình đầu vào mà mỗi cách gọi sử dụng.

Không gỡ cơ chế bảo vệ của unit chỉ để làm một bài thử trong thư mục cá nhân chạy được.

## 8. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Hướng kiểm tra ưu tiên |
| --- | --- |
| `duplicate log entry` | Tìm hai stanza hoặc hai mẫu cùng chọn một tệp; kiểm tra cả chuỗi include. |
| `Permission denied` | Kiểm tra chủ sở hữu, quyền thư mục cha, danh tính xoay và ràng buộc của dịch vụ. |
| Báo thư mục cha không an toàn | Xem ai có thể sửa thư mục; xác định mô hình sở hữu trước khi chọn `su`. Không mở quyền rộng hơn để né lỗi. |
| Tệp hiện hành không tăng, bản cũ vẫn tăng | Kiểm tra tiến trình có mở lại log chưa; so sánh inode và thông tin file descriptor. |
| Debug hợp lệ nhưng xoay thật lỗi | Xem bước tạo tệp, nén hoặc hook; giữ nguyên hiện trạng để chẩn đoán. |
| “Không cần xoay” dù vừa thêm cấu hình | Đối chiếu điều kiện, tệp trạng thái, dung lượng và việc log có rỗng hay không. |
| Tên đích đã tồn tại | Kiểm tra quy tắc đặt tên và những lần chạy trước; không xóa bản đích để chạy ép lại. |
| Không lấy được khóa trạng thái | Kiểm tra có lần chạy khác đang hoạt động; không xóa trạng thái hoặc bỏ khóa như cách sửa mặc định. |

Với quyền phù hợp, các lệnh chỉ đọc sau hỗ trợ xem tệp và tiến trình giữ nó:

```bash
ls -li /var/log/ten-dich-vu/app.log*
namei -l /var/log/ten-dich-vu/app.log
sudo lsof /var/log/ten-dich-vu/app.log
```

Thay đường dẫn bằng đúng tệp được phép kiểm tra. Một dòng từ `lsof` không thay thế việc kiểm tra toàn bộ tập tệp đang xoay; hãy xác định tệp cũ cụ thể khi nghi tiến trình còn ghi vào đó. Không dùng lệnh thay đổi dữ liệu để “thử xem có hết lỗi không”.

## 9. Đưa thay đổi vào vận hành

Trước khi triển khai một quy tắc thật, hoàn thành các kiểm tra sau:

1. Xác định ai ghi log, ai đọc log và ai được sửa cấu hình.
2. Kiểm tra gói dịch vụ đã có quy tắc hay chưa; không quản lý trùng.
3. Ghi rõ điều kiện xoay, tần suất gọi và yêu cầu giữ lịch sử.
4. Tính dung lượng dự phòng cho tệp hiện hành, bản chưa nén, bản đã nén và dữ liệu chờ chuyển kho.
5. Xác minh cơ chế mở lại log theo tài liệu dịch vụ; kiểm tra trong môi trường thử.
6. Kiểm tra thử cả quy tắc riêng lẫn cấu hình tổng thể.
7. Theo dõi lần chạy được phê duyệt: mã thoát, quyền tệp mới, bản ghi xuất hiện đúng nơi và khả năng đọc lại bản cũ.
8. Thiết lập cảnh báo lỗi xoay, nguồn log ngừng cập nhật và đĩa sắp đầy.

Nếu cần quay lại cấu hình cũ, chỉ khôi phục cấu hình đã được quản lý rồi kiểm tra lại. Không coi việc hoàn tác cấu hình là hoàn tác lịch sử tệp: một lần xoay đã thực hiện có thể đã đổi tên hoặc nén dữ liệu.

## 10. Tự kiểm tra kiến thức

**Câu 1.** Đặt `daily` có làm logrotate tự chạy hàng ngày không?

**Đối chiếu:** Không. Vẫn cần lịch gọi. Cấu hình xoay và bộ lập lịch là hai lớp riêng.

**Câu 2.** Vì sao `--verbose` không phù hợp để kiểm tra an toàn trên log thật?

**Đối chiếu:** Nó có thể thực hiện thay đổi; chỉ tăng mức thông tin. Chọn `--debug` cho bước kiểm tra thử.

**Câu 3.** Hai lần xoay trong bài không cần `--force` vì sao?

**Đối chiếu:** Mỗi lần tệp đều có dữ liệu vượt ngưỡng `size 1`. Cấu hình không cần chờ chu kỳ ngày.

**Câu 4.** Sau xoay, tệp mới đúng quyền nhưng không nhận bản ghi. Cần kiểm tra gì?

**Đối chiếu:** Đường ghi thực tế của tiến trình và cơ chế mở lại log. Tạo tệp mới không tự chuyển file descriptor.

**Câu 5.** Giữ 14 phiên bản đã đủ để cam kết 14 ngày chưa?

**Đối chiếu:** Chưa. Cần xem số lần xoay thực tế, thời gian phủ của dữ liệu và kho lưu trữ. Không suy số ngày trực tiếp từ số bản.

## Kết luận

Một cấu hình logrotate đáng tin cậy phải thỏa cả bốn điều: chọn đúng tệp, xoay đúng điều kiện, không làm gián đoạn ghi và giữ lại lịch sử theo yêu cầu. Kiểm tra thử là bước đầu; bằng chứng vận hành nằm ở bản ghi mới, bản cũ đọc lại được và báo cáo lần chạy thành công.

