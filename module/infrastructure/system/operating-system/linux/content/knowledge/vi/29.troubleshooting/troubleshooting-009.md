# Kiểm tra crash, core dump và thông tin lỗi của tiến trình

## Mục tiêu và phạm vi

Trong chương **Chẩn đoán sự cố** của module **OPERATING_SYSTEM_LINUX**, bài này hướng dẫn điều tra tiến trình dừng bất thường trên Ubuntu, từ trạng thái dịch vụ đến phân tích bộ nhớ bằng GDB. Trọng tâm là thu thập bằng chứng trước khi thay đổi hệ thống, không phải khởi động lại cho hết thông báo lỗi.

Sau bài học, bạn có thể:

- Phân biệt mã thoát, signal và core dump.
- Ghép đúng tiến trình, thời điểm, bản build và log của một lần lỗi.
- Xác định máy dùng Apport, systemd-coredump hay ghi core trực tiếp.
- Đọc backtrace và tìm frame thuộc mã ứng dụng.
- Giải thích vì sao có thông báo crash nhưng không có core để mở.

Chỉ kiểm tra máy và tiến trình bạn được phép quản trị. Các lệnh đọc log có thể cần quyền quản trị; chỉ dùng quyền đó trong phạm vi được giao. Phần thực hành duy nhất ở cuối bài tạo một tiến trình thử nghiệm của chính bạn, không gây lỗi dịch vụ thật.

## 1. Crash không đồng nghĩa với mọi lần chương trình thất bại

### 1.1. Đọc cách tiến trình kết thúc

Một chương trình có thể tự trả về mã lỗi vì thiếu cấu hình mà không bị signal kết thúc. Ngược lại, signal có thể làm chương trình dừng mà không để lại core.

| Dấu hiệu | Cách hiểu ban đầu | Điều chưa thể kết luận |
|---|---|---|
| `code=exited, status=1/FAILURE` | Chương trình trả mã thoát khác 0 | Không tự chứng minh lỗi bộ nhớ |
| `SIGSEGV` | Signal liên quan truy cập bộ nhớ không hợp lệ | Chưa biết lỗi bắt nguồn ở đâu |
| `SIGABRT` | Tiến trình bị hủy; có thể do `abort()` hoặc kiểm tra nội bộ | Không mặc định là lỗi của libc |
| `SIGKILL` | Bị kết thúc cưỡng bức, không có core theo hành động mặc định | Không tự chứng minh bị OOM killer |
| `SIGTERM` | Yêu cầu kết thúc; ứng dụng có thể xử lý signal này | Có thể là dừng dịch vụ có chủ đích |

Theo hành động mặc định, `SIGSEGV` và `SIGABRT` thuộc nhóm tạo core; `SIGKILL` không thuộc nhóm này và không thể bị bắt hay bỏ qua. Ứng dụng có thể cài bộ xử lý cho nhiều signal khác. Vì vậy phải đọc cả log ứng dụng và ngữ cảnh vận hành. [Nguồn: Linux man-pages, signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html)

### 1.2. Core dump cung cấp gì?

Core là ảnh chụp trạng thái tiến trình, gồm những vùng bộ nhớ được thu thập và trạng thái như thanh ghi. Nó giúp điều tra sau khi tiến trình đã chết. Đây không phải bản ghi liên tục toàn bộ lịch sử thực thi; một snapshot không cho biết mọi thao tác diễn ra trước đó. GDB cũng có thể chủ động tạo snapshot của tiến trình đang được gỡ lỗi. [Nguồn: GDB, Core File Generation](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Core-File-Generation.html)

Bài này nói về **core của tiến trình người dùng**, không hướng dẫn phân tích kernel panic hay `vmcore`.

## 2. Thu thập thông tin trước khi sửa

### 2.1. Chốt danh tính sự cố

Ghi lại tối thiểu:

1. Thời điểm và múi giờ, máy hoặc container xảy ra lỗi.
2. Tên chương trình, đường dẫn executable, phiên bản hoặc mã bản build.
3. PID tại thời điểm lỗi, user chạy chương trình, tên systemd unit nếu có.
4. Thao tác hoặc đầu vào ngay trước lỗi, thay đổi triển khai gần nhất.
5. Mức ảnh hưởng và việc ứng dụng có tự khởi động lại hay không.

PID có thể được dùng lại. Đừng dùng riêng một con số PID để ghép log từ nhiều ngày hoặc nhiều lần khởi động máy.

### 2.2. Đọc trạng thái systemd

Với dịch vụ hệ thống, thay tên mẫu bằng unit thực tế đã được phép kiểm tra:

```bash
unit='ten-dich-vu.service'
systemctl status "$unit" --no-pager --full
systemctl show "$unit" \
  -p Result -p ExecMainCode -p ExecMainStatus \
  -p MainPID -p NRestarts
```

`status` cho cái nhìn dễ đọc; `show` trả các thuộc tính phù hợp để ghi lại và so sánh. Dịch vụ `failed` có thể do thoát lỗi, crash, timeout hoặc khởi động lại quá nhiều, không chỉ do segmentation fault. [Nguồn: systemctl(1)](https://www.freedesktop.org/software/systemd/man/255/systemctl.html)

Đọc `ExecMainCode` cùng `ExecMainStatus`: trường thứ hai có thể biểu diễn mã thoát hoặc signal tùy cách tiến trình kết thúc. Đừng coi tất cả giá trị số là mã lỗi ứng dụng.

Chính sách `Restart=` có thể khiến dịch vụ đang `active` dù một tiến trình trước đó vừa crash. Watchdog của systemd cũng có thể phát `SIGABRT`; cần xem thông báo trước lần dừng để phân biệt với `abort()` do ứng dụng tự gọi. [Nguồn: systemd.service(5)](https://www.freedesktop.org/software/systemd/man/255/systemd.service.html)

### 2.3. Đọc log trong đúng khoảng thời gian

```bash
journalctl -u "$unit" -b --since "1 hour ago" \
  -o short-iso-precise --no-pager
journalctl -k -b --since "1 hour ago" --no-pager
```

Lệnh đầu đọc log của unit; lệnh sau đọc log kernel ở lần boot hiện tại. Tìm thông báo ứng dụng trước khi chết và dấu hiệu như `segfault`, `Out of memory` hoặc `Killed process`.

Nếu lỗi thuộc lần boot trước, dùng `journalctl --list-boots` rồi chọn đúng boot, chẳng hạn `-b -1`. Với user service, dùng `systemctl --user` và `journalctl --user -u`. Quyền đọc journal ảnh hưởng những gì bạn nhìn thấy. [Nguồn: journalctl(1)](https://www.freedesktop.org/software/systemd/man/255/journalctl.html)

**Cách suy luận:** chỉ nghiêng về OOM khi có bằng chứng phù hợp cùng thời điểm và tiến trình. Riêng chữ `Killed` không đủ. Không thấy log cũng chưa loại trừ lỗi: có thể sai boot, sai unit, log đã hết thời gian lưu hoặc thiếu quyền.

## 3. Xác định core được chuyển đi đâu

Không giả định mọi Ubuntu đều có `coredumpctl`, hoặc core luôn nằm cạnh executable. Đọc cấu hình đang có:

```bash
cat /proc/sys/kernel/core_pattern
command -v coredumpctl
command -v apport-unpack
```

`kernel.core_pattern` quyết định mẫu tên core hoặc chương trình nhận dữ liệu:

- Bắt đầu bằng `|`: kernel chuyển core vào đầu vào chuẩn của một chương trình xử lý.
- Phần sau dấu `|` trỏ đến Apport: kiểm tra nhánh Apport.
- Trỏ đến `systemd-coredump`: kiểm tra nhánh systemd-coredump.
- Không có `|`: đó là mẫu tên/đường dẫn ghi file; không mặc định là thư mục đang mở trong terminal của bạn.

Trong mẫu tên, `%p` biểu diễn PID và `%t` biểu diễn thời gian UNIX. [Nguồn: Linux kernel, core_pattern](https://docs.kernel.org/admin-guide/sysctl/kernel.html#core-pattern)

Một máy chỉ có một giá trị `core_pattern` đang hiệu lực tại một thời điểm. Không đổi nó toàn hệ thống chỉ để làm theo một hướng dẫn. Việc công cụ có trong `PATH` cũng không chứng minh nó đang nhận crash.

### 3.1. Khi máy dùng systemd-coredump

systemd-coredump có thể ghi metadata và backtrace vào journal, đồng thời lưu core riêng dưới `/var/lib/systemd/coredump/`. Thời gian lưu file và journal độc lập: còn bản ghi không có nghĩa còn dữ liệu bộ nhớ. [Nguồn: systemd-coredump(8)](https://www.freedesktop.org/software/systemd/man/255/systemd-coredump.html)

```bash
coredumpctl --since "1 hour ago" list
```

Chọn đúng bản ghi dựa trên thời điểm, PID, executable và user, rồi đọc chi tiết. Số `2468` dưới đây là PID minh họa, phải thay bằng PID đã xác minh:

```bash
pid=2468
coredumpctl --since "1 hour ago" info "$pid"
```

Các trạng thái `COREFILE` đáng chú ý:

| Giá trị | Ý nghĩa |
|---|---|
| `present` | Người gọi có thể truy cập file core |
| `missing` | File từng được lưu nhưng đã bị xóa |
| `none` | Core không được lưu |
| `truncated` | Core không đầy đủ |
| `error` | Lỗi truy cập, có thể do quyền |
| `journal` | Core được lưu trong journal |

Để xuất core vào **thư mục điều tra riêng** có đủ chỗ trống:

```bash
umask 077
coredumpctl --since "1 hour ago" \
  --output=./incident.core dump "$pid"
```

`dump` xuất bản ghi khớp mới nhất; siết thêm thời gian nếu có nhiều kết quả. `coredumpctl debug "$pid"` có thể mở debugger trực tiếp, nhưng vẫn phải chọn đúng sự cố. [Nguồn: coredumpctl(1), systemd 255](https://www.freedesktop.org/software/systemd/man/255/coredumpctl.html)

### 3.2. Khi máy dùng Apport

Apport có thể tạo báo cáo `.crash` trong `/var/crash/`, chứa metadata và có thể có core được mã hóa/nén. Báo cáo cũng có thể đến từ exception của ứng dụng, nên không coi mọi `.crash` là một file core ELF. Kiểm tra cấu hình thực tế, không suy từ bản phân phối hoặc giao diện có hiện hộp thoại hay không. [Nguồn: Ubuntu, Apport](https://ubuntu.com/project/docs/contributors/debugging/apport/)

```bash
ls -lt /var/crash/
```

Chọn đúng file theo executable, chủ sở hữu và thời điểm. Không đưa trực tiếp file `.crash` vào GDB. Nếu đã được phép đọc báo cáo, giải nén vào thư mục mới hoặc rỗng:

```bash
umask 077
workdir=$(mktemp -d "$HOME/apport-inspect.XXXXXX")
report='/var/crash/TEN_BAO_CAO.crash'
apport-unpack "$report" "$workdir"
ls -l "$workdir"
```

Thay `TEN_BAO_CAO.crash` bằng tên thật trước khi chạy. Xem các trường có tồn tại như `ExecutablePath`, `Signal`, `Package`, `Stacktrace`, `CoreDump`. Thiếu trường nào thì ghi nhận thiếu, không tự suy diễn giá trị. `apport-unpack` tách các trường báo cáo thành file riêng và yêu cầu thư mục đích mới hoặc rỗng. [Nguồn: mã nguồn Canonical của apport-unpack](https://github.com/canonical/apport/blob/main/bin/apport-unpack)

Chỉ mở `CoreDump` bằng GDB nếu file đó tồn tại và có đúng executable tương ứng. Giải nén cục bộ không phải gửi báo cáo lên mạng; bài này không yêu cầu tải lên hay công khai báo cáo.

## 4. Nếu không tìm thấy core

Đi theo thứ tự sau, thay vì lập tức bật ghi core không giới hạn.

### 4.1. Xác nhận tiến trình và điều kiện ghi

- Tiến trình có thực sự bị signal thuộc nhóm tạo core không?
- Đích ghi có tồn tại, được phép ghi, còn dung lượng, inode và quota không?
- Filesystem có chỉ đọc không?
- Tiến trình có bị hạn chế dump do đặc quyền, file capabilities hoặc trạng thái dumpable không?

Các điều kiện này có thể ngăn tạo core. Khi ghi qua pipe, kernel không áp dụng `RLIMIT_CORE` như trường hợp ghi core trực tiếp; chương trình nhận core còn có chính sách riêng. [Nguồn: Linux man-pages, core(5)](https://www.man7.org/linux/man-pages/man5/core.5.html)

Có thể đọc dung lượng ở filesystem đích đã xác định:

```bash
df -h /var /tmp
df -i /var /tmp
```

Nếu core ghi ở filesystem khác, kiểm tra filesystem đó, không chỉ `/var`.

### 4.2. Phân biệt limit của shell và dịch vụ

```bash
ulimit -Sc
ulimit -Hc
systemctl show "$unit" -p LimitCORE -p LimitCORESoft
```

Hai lệnh `ulimit` đọc giới hạn của shell hiện tại. Chúng không chứng minh giới hạn của dịch vụ do systemd khởi chạy. `LimitCORE=` là cấu hình resource limit cho tiến trình của unit; thay đổi shell không tự sửa cấu hình này. Nếu tiến trình còn sống và bạn được phép, `/proc/PID/limits` cho biết giới hạn của chính nó. [Nguồn: systemd.exec(5), Process Properties](https://www.freedesktop.org/software/systemd/man/255/systemd.exec.html#Process%20Properties)

Không khắc phục bằng cách tắt bảo vệ setuid, mở quyền thư mục cho mọi người hoặc sửa limit toàn hệ thống. Chỉ thay đổi chính sách thu thập sau khi có kế hoạch giới hạn kích thước, thời gian lưu và hoàn tác.

### 4.3. Kiểm tra chính sách của bộ thu thập

Với systemd-coredump, xem `/etc/systemd/coredump.conf` cùng các drop-in có hiệu lực:

- `Storage=`: nơi lưu hoặc không lưu lâu dài.
- `ProcessSizeMax=`: giới hạn xử lý để tạo backtrace.
- `ExternalSizeMax=`, `JournalSizeMax=`: giới hạn kích thước lưu.

Core lớn có thể được lưu nhưng không được xử lý thành backtrace. `Storage=none` riêng lẻ cũng không đảm bảo hoàn toàn không có ghi tạm để xử lý. [Nguồn: coredump.conf(5)](https://www.freedesktop.org/software/systemd/man/255/coredump.conf.html)

Với container hoặc Snap, ghi nhận môi trường cô lập và phiên bản ứng dụng. Đừng giả định đường dẫn hay thư viện trên host khớp với môi trường xảy ra lỗi.

## 5. Phân tích bằng GDB: cần đúng hiện vật trước

### 5.1. Giữ đúng executable, thư viện và debug symbols

Core phải được phân tích cùng executable của **đúng bản build tại thời điểm crash**, cùng thư viện liên quan. Tên file giống nhau không đủ nếu phần mềm đã được cập nhật.

Debug symbols giúp nối địa chỉ với tên hàm, dòng nguồn và biến. Chúng có thể nằm trong file riêng; GDB có cơ chế đối chiếu bằng build ID hoặc debug link. Giữ hiện vật triển khai gốc, đừng biên dịch lại một bản khác rồi coi đó là executable của core cũ. [Nguồn: GDB, Separate Debug Files](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Separate-Debug-Files.html)

Khởi động phân tích với đường dẫn thực tế thay cho hai đường dẫn mẫu:

```bash
gdb -q -nx -iex 'set auto-load off' \
  /duong-dan/executable-dung-build /duong-dan/incident.core
```

GDB có thể đọc executable và core để điều tra sau khi tiến trình chết. Trong phiên phân tích core, không dùng `run` để “tiếp tục” sự cố: `run` khởi chạy một tiến trình mới. [Nguồn: GDB, Files](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Files.html)

`-nx` bỏ đọc các file khởi tạo; `-iex 'set auto-load off'` tắt tự nạp các file liên quan trước khi mở hiện vật. Đây là biện pháp hạn chế tự chạy script, không phải sandbox cho file không tin cậy. Phân tích với tài khoản thường và nguồn hiện vật đã xác minh. [Nguồn: GDB, Auto-loading](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Auto_002dloading.html)

### 5.2. Đọc stack có chủ đích

```text
(gdb) bt
(gdb) info threads
(gdb) thread apply all bt
```

`bt` liệt kê chuỗi frame từ vị trí dừng hiện tại đến các hàm gọi nó. Với chương trình nhiều luồng, xem các luồng khác để có ngữ cảnh. Đừng kết luận thư viện bị lỗi chỉ vì frame đầu ở `abort`, `raise` hay một hàm cấp phát: tìm tiếp frame thuộc ứng dụng và đối chiếu log. [Nguồn: GDB, Backtrace](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Backtrace.html)

Dùng `frame` với số lấy từ backtrace, hoặc `up` để đi về phía hàm gọi, rồi `list` để xem đoạn nguồn. Việc chọn frame quyết định ngữ cảnh của các lệnh xem biến tiếp theo. [Nguồn: GDB, Selecting a Frame](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Selection.html)

`print ten_bien` xem một giá trị cụ thể. Chỉ xem những biến cần để kiểm tra giả thuyết; tránh in toàn bộ chuỗi chứa token hoặc dữ liệu khách hàng. [Nguồn: GDB, Examining Data](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Data.html)

Nếu thấy `??`, `<optimized out>` hoặc cảnh báo executable không khớp, ghi lại hạn chế đó. Thiếu symbol và tối ưu hóa có thể làm việc đọc biến, dòng nguồn khó hơn; không coi một backtrace thiếu thông tin là bằng chứng chắc chắn của nguyên nhân.

## 6. Ví dụ xuyên suốt: chương trình tự hủy vì thiếu biến cấu hình

### 6.1. Đề bài và chuẩn bị

Bạn có một chương trình thử nghiệm báo thiếu `DEMO_CONFIG` rồi dừng. Mục tiêu là xác định:

1. Signal nào xuất hiện?
2. Hàm ứng dụng nào dẫn tới việc dừng?
3. Giá trị nào giải thích nhánh lỗi?
4. Làm sao giữ snapshot và kiểm tra lại mà không đổi `core_pattern`?

Dùng Ubuntu lab, tài khoản thường, có sẵn `gcc` và `gdb`. Nếu cần cài chúng, thực hiện qua APT theo chính sách của máy lab; không cài hay thay bộ thu core trên máy sản xuất chỉ để làm bài này.

Tạo thư mục riêng và mã nguồn:

```bash
umask 077
lab=$(mktemp -d "$HOME/crash-lab.XXXXXX")
cd "$lab" || exit 1
cat > crash-demo.c <<'EOF'
#include <stdio.h>
#include <stdlib.h>

static void check_config(void)
{
    const char *config = getenv("DEMO_CONFIG");
    if (config == NULL) {
        fputs("missing DEMO_CONFIG\n", stderr);
        abort();
    }
    puts("configuration variable is present");
}

int main(void)
{
    check_config();
    return 0;
}
EOF
gcc -g -O0 -Wall -Wextra -o crash-demo crash-demo.c
```

`-g` sinh thông tin gỡ lỗi. Ví dụ dùng `-O0` để giữ đường đi dễ theo dõi; không yêu cầu bỏ tối ưu hóa của phần mềm sản xuất. GCC cũng hỗ trợ debug mã có tối ưu hóa, nhưng biến và thứ tự thực thi có thể khó đọc hơn. [Nguồn: GCC, Debugging Options](https://gcc.gnu.org/onlinedocs/gcc/Debugging-Options.html)

### 6.2. Bắt đúng lần lỗi

```bash
gdb -q -nx -iex 'set auto-load off' ./crash-demo
```

Trong GDB:

```text
(gdb) unset environment DEMO_CONFIG
(gdb) run
(gdb) bt
```

Việc xóa biến ở đây chỉ tác động môi trường tiến trình thử nghiệm được GDB khởi chạy. Đầu ra mong đợi có `missing DEMO_CONFIG` và thông báo nhận `SIGABRT`. Phần đầu stack có thể thuộc libc; bên dưới phải tìm được `check_config` và `main`.

Đây là **kết quả dự kiến của mã mẫu**, không phải log đo từ máy của bạn. Địa chỉ, số frame và tên hàm nội bộ libc có thể khác.

Gõ `up` nhiều lần đến khi frame được chọn là `check_config`, rồi:

```text
(gdb) list
(gdb) print config
```

Giá trị dự kiến là con trỏ null, thường hiển thị `0x0`. Đối chiếu nguồn cho thấy nhánh `config == NULL` gọi `abort()`. Trong ca này, kết luận có bằng chứng là **chương trình tự hủy khi biến môi trường không tồn tại**, không phải libc tự nhiên bị hỏng.

### 6.3. Giữ snapshot rồi mở lại

Khi tiến trình thử nghiệm vẫn đang dừng ở signal trong GDB:

```text
(gdb) generate-core-file ./crash-demo.core
(gdb) kill
(gdb) quit
```

Xác nhận câu hỏi `kill` nếu GDB đưa ra. Lệnh này chỉ kết thúc tiến trình thử nghiệm đang nằm dưới debugger. Snapshot được GDB tạo chủ động ở thời điểm dừng, không phải bằng chứng rằng Apport hay systemd-coredump đã thu nhận một crash ngoài debugger.

Mở lại snapshot, vẫn dùng đúng binary vừa biên dịch:

```bash
gdb -q -nx -iex 'set auto-load off' \
  ./crash-demo ./crash-demo.core
```

Dùng `bt`, đi tới `check_config` và `print config` để đối chiếu. Nếu GDB không hỗ trợ tạo core trong môi trường lab, ghi lại lỗi thực tế; không tự đổi sysctl hay nới quyền bảo vệ để ép thành công.

### 6.4. Kiểm tra giả thuyết

Thoát phiên đọc core, rồi chạy lại trong shell:

```bash
DEMO_CONFIG=./demo.conf ./crash-demo
printf 'exit_status=%s\n' "$?"
```

Kỳ vọng chương trình in `configuration variable is present` và mã thoát `0`. Mã mẫu chỉ kiểm tra **sự tồn tại của biến**, không mở hay xác thực file `demo.conf`.

Kết quả này xác nhận nhánh lỗi đã phân tích trong ví dụ. Với dịch vụ thật, còn phải xác minh cấu hình được cấp cho đúng unit và bản triển khai; một lần chạy thành công trong shell chưa chứng minh dịch vụ đã được sửa.

## 7. Bảo vệ dữ liệu và bàn giao kết luận

Core và báo cáo crash có thể chứa mật khẩu, thông tin cá nhân hoặc dữ liệu ứng dụng. Ngay cả stack trace và log cũng có thể nhạy cảm. [Nguồn: Ubuntu, Apport, lưu ý về dữ liệu nhạy cảm](https://ubuntu.com/project/docs/contributors/debugging/apport/)

Áp dụng các nguyên tắc vận hành:

- Dùng thư mục riêng, quyền tối thiểu và nơi lưu được phê duyệt.
- Không đính kèm core hoặc toàn bộ `bt full` vào kênh công khai.
- Lưu bản gốc an toàn; chỉ tạo bản trích đã che dữ liệu để chia sẻ.
- Ghi lại ai được truy cập và thời điểm hết hạn lưu.
- Không xóa core hoặc log để làm sạch cảnh báo trước khi bảo toàn bằng chứng.
- Không gửi signal gây crash, attach debugger hay tạo dump của dịch vụ thật nếu chưa được phép và chưa đánh giá tác động.

Một kết luận tốt tách ba phần:

| Phần | Nội dung cần ghi |
|---|---|
| Đã quan sát | Thời điểm, tiến trình, signal/mã thoát, log, frame ứng dụng |
| Giả thuyết và giới hạn | Nguyên nhân nghi ngờ; thiếu core, symbol hoặc hiện vật nào |
| Kiểm chứng tiếp theo | Thay đổi hẹp cần thử, tiêu chí đạt và cách hoàn tác |

Trong ví dụ, “`config` là null và nhánh đó gọi `abort()`” là quan sát có thể đối chiếu. “Mọi crash của ứng dụng đều do thiếu cấu hình” là khái quát vượt quá bằng chứng.

## 8. Checklist tự đối chiếu

Trước khi kết thúc một lượt điều tra, hãy trả lời:

- [ ] Đã phân biệt mã thoát với signal chưa?
- [ ] Đã ghép đúng PID, thời điểm, boot, executable và user chưa?
- [ ] Đã đọc log trước lỗi, thay vì chỉ dòng thông báo cuối chưa?
- [ ] Đã xác định handler bằng `core_pattern` chưa?
- [ ] Đã phân biệt còn metadata với còn file core chưa?
- [ ] Đã dùng executable, thư viện và symbol phù hợp chưa?
- [ ] Đã tìm frame ứng dụng và kiểm tra một giả thuyết cụ thể chưa?
- [ ] Đã ghi rõ điều chưa biết và bảo vệ dữ liệu thu thập chưa?

**Điểm cần nhớ:** chẩn đoán crash đáng tin cậy dựa trên việc ghép đúng hiện vật và ngữ cảnh. Có core giúp nhìn sâu hơn, nhưng không thay thế log, danh tính bản build và phép kiểm chứng nguyên nhân.
