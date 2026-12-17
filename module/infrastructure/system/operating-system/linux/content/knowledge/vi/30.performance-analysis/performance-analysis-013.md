# So sánh áp lực tài nguyên của một cgroup v2 với toàn máy trước và sau khi thay đổi tải

## Mục tiêu và phạm vi

Một dịch vụ phản hồi chậm không đồng nghĩa toàn bộ máy chủ đã hết tài nguyên. Ngược lại, biểu đồ sử dụng CPU chưa đầy cũng không bảo đảm dịch vụ không phải chờ. Trong chương Hiệu năng của module Linux, bài này dùng Ubuntu để thực hành đối chiếu hai góc nhìn:

- **Toàn máy:** những tác vụ mà kernel đang quan sát.
- **Một cgroup v2:** nhóm tiến trình của dịch vụ cần điều tra.

Sau bài học, bạn có thể xác định đúng cgroup, lấy mẫu PSI đồng thời ở hai phạm vi, tính áp lực trong từng khoảng đo và giải thích thay đổi trước, trong, sau một đợt tăng tải. Ví dụ chỉ tạo tải CPU có giới hạn thời gian trên máy thực hành; không thay cấu hình kernel, mạng hay dịch vụ sản xuất.

## 1. Đọc đúng PSI, không nhầm với mức sử dụng

PSI, viết tắt của *Pressure Stall Information*, phản ánh thời gian công việc bị đình trệ vì thiếu CPU, bộ nhớ hoặc I/O.

| Trường | Ý nghĩa |
|---|---|
| `some` | Có tác vụ bị chờ tài nguyên |
| `full` | Tất cả tác vụ không nhàn rỗi trong phạm vi đo cùng bị chờ |
| `avg10`, `avg60`, `avg300` | Xu hướng phần trăm được làm trơn theo các thang 10, 60, 300 giây |
| `total` | Thời gian stall tích lũy, đơn vị microsecond, ký hiệu µs |

Các tệp toàn máy nằm trong `/proc/pressure/`; cgroup v2 có `cpu.pressure`, `memory.pressure` và `io.pressure` cùng định dạng. `cpu full` toàn máy không có ý nghĩa so sánh và được báo bằng 0 trên kernel hỗ trợ dòng này. Bài thực hành vì thế chỉ so sánh `cpu some`, nhưng giữ cả `some` và `full` cho bộ nhớ, I/O. Xem [giao diện PSI của Linux kernel](https://docs.kernel.org/accounting/psi.html#pressure-interface).

Ví dụ định dạng, không phải số đo của máy bạn:

```text
some avg10=12.50 avg60=4.30 avg300=0.90 total=2500000
full avg10=1.00 avg60=0.40 avg300=0.08 total=200000
```

Không diễn giải `avg10=12.50` thành “đang sử dụng 12,5% RAM” hay “12,5% số tiến trình bị treo”. Đây cũng không phải p95 độ trễ của ứng dụng.

### Vì sao hai phạm vi không thể cộng trừ trực tiếp?

PSI tổng hợp trạng thái qua các CPU, có chuẩn hóa và trọng số theo thời gian CPU không nhàn rỗi. Nó không cộng đơn giản mọi thời gian chờ của mọi tiến trình. Vì vậy:

- Không cộng PSI của nhiều cgroup để tạo PSI toàn máy.
- Không lấy PSI toàn máy trừ PSI dịch vụ để suy ra “phần còn lại”.
- Không chia PSI dịch vụ cho số CPU để ước lượng PSI toàn máy.
- Cgroup và toàn máy có thể cho các tỷ lệ khác nhau dù được lấy mẫu cùng lúc.

Cơ chế này được giải thích trong [phần mô hình và tổng hợp nhiều CPU của mã nguồn PSI, Linux 6.8](https://github.com/torvalds/linux/blob/v6.8/kernel/sched/psi.c). Khi viết kết luận, hãy nói “dịch vụ chịu áp lực cao hơn ở góc nhìn của nó”, không nói “dịch vụ gây ra từng ấy phần trăm áp lực toàn máy”.

## 2. Xác định phạm vi và cửa sổ so sánh

Trên Ubuntu dùng systemd, đừng đoán đường dẫn từ tên dịch vụ. Lấy thuộc tính `ControlGroup`:

```bash
UNIT=example.service
systemctl show "$UNIT" -p MainPID -p ControlGroup -p ActiveState
CG_REL=$(systemctl show "$UNIT" -p ControlGroup --value)
printf '%s\n' "$CG_REL"
```

Ví dụ `ControlGroup=/system.slice/example.service` tương ứng thư mục `/sys/fs/cgroup/system.slice/example.service` khi cgroup v2 được gắn tại `/sys/fs/cgroup`. Chỉ tiếp tục nếu giá trị không rỗng, không phải `/` và thư mục thực sự tồn tại. `systemctl show` là giao diện lấy thuộc tính có cấu trúc; xem [tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html#show%20%5BPATTERN%E2%80%A6%7CJOB%E2%80%A6%5D).

Cgroup có cấu trúc phân cấp. Hãy ghi rõ đang đo cgroup của unit hay một slice cha chứa nhiều unit. PSI ở các cấp được tổng hợp riêng, nên đo nhầm slice làm thay đổi đối tượng điều tra. Nếu `cgroup.pressure` tồn tại và bằng `0` thì accounting PSI tại cgroup đó bị tắt; không coi các số không tăng là bằng chứng hết áp lực. Tham khảo [giao diện cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html).

Trong một lần thí nghiệm, giữ nguyên cgroup và chỉ thay một yếu tố tải. Dịch vụ bị restart có thể tạo bộ đếm mới dù đường dẫn giống cũ.

### Tính từ chênh lệch total

Với hai mốc trên cùng một bộ đếm:

```text
Δstall_us = total_sau - total_trước
Δt_us    = thời_gian_thực_trôi_qua_tính_bằng_giây × 1.000.000

stall_pct = 100 × Δstall_us / Δt_us
```

Đây là tỷ lệ stall của **khoảng đo**, khác với giá trị trung bình làm trơn `avg10` tại cuối khoảng.

Quy tắc thực hành:

1. Dùng đồng hồ đơn điệu để tính thời gian trôi qua, tránh ảnh hưởng chỉnh giờ hệ thống.
2. Đọc cả hai phạm vi trong cùng vòng lấy mẫu.
3. So sánh cùng tài nguyên, cùng loại `some/full`, cùng cửa sổ.
4. Loại khoảng giao giữa hai pha tải.
5. Bộ đếm giảm, cgroup bị thay hoặc tệp mất thì ngắt chuỗi; không biến lỗi thành 0.
6. Nếu gộp nhiều khoảng, tính `100 × tổng Δstall_us / tổng Δt_us`. Không lấy trung bình không trọng số khi thời lượng khác nhau.

## 3. Chuẩn bị máy thực hành

Dùng máy Ubuntu hoặc máy ảo Ubuntu do bạn quản lý, khởi động bằng systemd. Trong máy ảo, “toàn máy” ở đây là hệ điều hành khách, không phải máy vật lý chạy hypervisor. Không chạy ví dụ trong container rồi mặc nhiên coi `/proc/pressure` là phạm vi host thật.

Kiểm tra:

```bash
stat -fc %T /sys/fs/cgroup
findmnt -n -o FSTYPE,TARGET /sys/fs/cgroup
uname -r
systemd --version | head -n 1
for r in cpu memory io; do
    test -r "/proc/pressure/$r" && cat "/proc/pressure/$r"
done
command -v python3 sha256sum timeout systemd-run systemctl
```

Yêu cầu:

- Kết quả kiểu filesystem là `cgroup2fs` hoặc `cgroup2` tùy lệnh, gắn tại `/sys/fs/cgroup`.
- Đọc được cả ba tệp PSI toàn máy.
- Có Bash, Python 3 và GNU Coreutils. Không cần cài công cụ stress riêng.
- Có quyền `sudo` tạo unit thực hành.
- Tên `psi-compare.service` và thư mục `/run/psi-compare` chưa được chương trình khác sử dụng.

Nếu thiếu giao diện PSI hoặc không dùng cgroup v2, dừng bài thực hành để kiểm tra môi trường. Đừng tự sửa tham số khởi động hay chuyển hierarchy trên một máy đang phục vụ người dùng.

## 4. Ví dụ xuyên suốt: thêm hai tác vụ tính toán trong cùng cgroup

### 4.1. Thiết kế

Ta cố định affinity của unit vào **một CPU logic hợp lệ**, rồi chạy ba pha:

| Pha | Thời lượng dự kiến | Hoạt động |
|---|---:|---|
| `before` | 30 giây | Shell giữ cgroup tồn tại, phần lớn thời gian ngủ |
| `after` | 30 giây | Hai tiến trình `sha256sum` cùng tính toán trên CPU đã chọn |
| `recovery` | 30 giây | Tải tính toán đã dừng, shell tiếp tục ngủ |

Hai tiến trình đọc `/dev/zero`, không đọc một tệp dữ liệu trên ổ đĩa. Cách này tạo cạnh tranh CPU mà không cố tình lấp RAM hoặc ghi đầy đĩa. Đây là tải tổng hợp, không phải phép đo thông lượng ứng dụng thật.

`CPUAffinity=` đặt các CPU mà tiến trình được chạy; nó không đặt phần trăm CPU và không dành độc quyền CPU đó. Các tác vụ khác vẫn có thể chạy trên cùng CPU. Xem [thiết lập affinity của systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#CPUAffinity=).

Chạy trên VM thử nghiệm, không trên máy đang có tác vụ quan trọng. Tải có thể chiếm gần trọn một CPU logic trong 30 giây. Có thể dừng ngay bằng:

```bash
sudo systemctl stop psi-compare.service
```

### 4.2. Khởi chạy unit tạm thời

Thực hiện các bước sau trong cùng một terminal Bash. Chuẩn bị sẵn đoạn lấy mẫu ở mục tiếp theo để chạy ngay sau khi unit bắt đầu.

Kiểm tra tên chưa được dùng:

```bash
systemctl show psi-compare.service -p LoadState --value
test -e /run/psi-compare && printf 'DUNG: thu muc da ton tai\n'
```

Chỉ tiếp tục nếu unit là `not-found` và thư mục chưa tồn tại. Không dừng hoặc ghi đè một unit có sẵn chỉ để dùng lại tên.

```bash
sudo -v

# Chọn CPU đầu tiên trong danh sách CPU mà terminal hiện được phép chạy.
CPU=$(awk '/^Cpus_allowed_list:/ {split($2,a,/[-,]/); print a[1]}' /proc/self/status)
printf 'CPU logic duoc chon: %s\n' "$CPU"

sudo systemd-run --unit=psi-compare.service --service-type=exec \
  --uid="$(id -un)" \
  -p "CPUAffinity=$CPU" \
  -p CPUAccounting=yes \
  -p TasksMax=16 \
  -p RuntimeDirectory=psi-compare \
  -p RuntimeDirectoryMode=0755 \
  -p RuntimeMaxSec=100s \
  -p TimeoutStopSec=3s \
  -p KillMode=control-group \
  /bin/bash -c '
    umask 022
    echo before > /run/psi-compare/phase
    sleep 30
    echo after > /run/psi-compare/phase
    /usr/bin/timeout --kill-after=2s 30s /bin/bash -c \
      "/usr/bin/sha256sum /dev/zero & /usr/bin/sha256sum /dev/zero & wait"
    echo recovery > /run/psi-compare/phase
    sleep 30
  '

CG_REL=$(systemctl show psi-compare.service -p ControlGroup --value)
CG="/sys/fs/cgroup$CG_REL"
PID=$(systemctl show psi-compare.service -p MainPID --value)
printf 'Cgroup: %s; MainPID: %s\n' "$CG" "$PID"
grep '^Cpus_allowed_list:' "/proc/$PID/status"

for r in cpu memory io; do
    test -r "$CG/$r.pressure" && cat "$CG/$r.pressure"
done
test ! -e "$CG/cgroup.pressure" || cat "$CG/cgroup.pressure"
```

Nếu `systemd-run` báo lỗi, `CG_REL` rỗng, PID không hợp lệ hoặc tệp pressure thiếu, không chạy tiếp bộ lấy mẫu. Kiểm tra `systemctl status psi-compare.service` và `journalctl -u psi-compare.service`. Affinity thực tế phải chỉ có CPU đã chọn; nếu môi trường có cpuset hoặc chính sách hạn chế khác, xử lý sự không tương thích trước khi đo.

`systemd-run` tạo transient service, còn `--property` truyền thuộc tính cho unit. `Type=exec` giúp phát hiện lỗi khởi chạy chương trình. Tham khảo [tài liệu systemd-run](https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html).

`RuntimeMaxSec` là chốt dừng bổ sung nếu kịch bản không kết thúc như dự kiến; nó không thay thế bước xác minh trạng thái unit. Xem [giới hạn thời gian chạy của service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html#RuntimeMaxSec=).

Không thêm `set -e` vào shell của service này: `timeout` kết thúc tải theo thời hạn thường trả mã `124` và ta vẫn cần chạy pha phục hồi. Các tín hiệu và mã thoát được mô tả trong [GNU Coreutils, mã nguồn timeout](https://github.com/coreutils/coreutils/blob/master/src/timeout.c).

### 4.3. Lấy mẫu đồng thời, không chạy bộ đo bên trong unit thử nghiệm

Chạy ngay sau khối lệnh trên. Bộ đo ở terminal hiện tại, ngoài cgroup tải, nên không trở thành một phần của đối tượng đang quan sát.

```bash
python3 - "$CG" <<'PY'
import csv
import sys
import time
from pathlib import Path

cg = Path(sys.argv[1])
phase_file = Path("/run/psi-compare/phase")
if cg == Path("/sys/fs/cgroup") or not cg.is_dir():
    raise SystemExit("Cgroup dich khong hop le; dung do.")
inode = cg.stat().st_ino

# Tránh race nhỏ giữa lúc exec shell và lúc tạo dấu pha đầu tiên.
for _ in range(30):
    if phase_file.is_file():
        break
    time.sleep(0.1)
else:
    raise SystemExit("Khong thay dau pha; kiem tra unit.")

def snapshot():
    if cg.stat().st_ino != inode:
        raise RuntimeError("Cgroup da duoc tao lai; khong noi bo dem.")
    start = time.monotonic()
    p0 = phase_file.read_text().strip()
    data = {}
    for scope, base in (("host", Path("/proc/pressure")), ("cgroup", cg)):
        for resource in ("cpu", "memory", "io"):
            path = base / (resource if scope == "host" else resource + ".pressure")
            rows = {}
            for line in path.read_text().splitlines():
                fields = line.split()
                kind = fields[0]
                if kind not in ("some", "full"):
                    continue
                if resource == "cpu" and kind == "full":
                    continue
                values = dict(item.split("=", 1) for item in fields[1:])
                rows[kind] = (int(values["total"]), values["avg10"])
            required = {"some"} if resource == "cpu" else {"some", "full"}
            if not required.issubset(rows):
                raise RuntimeError("Thieu dong PSI: " + str(path))
            for kind in required:
                data[(scope, resource, kind)] = rows[kind]
    p1 = phase_file.read_text().strip()
    end = time.monotonic()
    phase = p0 if p0 == p1 and p0 in ("before", "after", "recovery") else "transition"
    return ((start + end) / 2, phase, data)

writer = csv.writer(sys.stdout)
writer.writerow(("phase", "scope", "resource", "kind",
                 "seconds", "stall_us", "stall_pct", "avg10_end"))
try:
    prev = snapshot()
    for _ in range(20):  # Tối đa khoảng 100 giây; không chạy vô hạn.
        time.sleep(5)
        cur = snapshot()
        dt = cur[0] - prev[0]
        label = cur[1] if cur[1] == prev[1] else "transition"
        for key in sorted(cur[2]):
            delta = cur[2][key][0] - prev[2][key][0]
            if delta < 0 or dt <= 0:
                raise RuntimeError("Bo dem hoac thoi gian khong hop le.")
            writer.writerow((label, *key, f"{dt:.6f}", delta,
                             f"{100 * delta / (dt * 1_000_000):.3f}",
                             cur[2][key][1]))
        sys.stdout.flush()
        prev = cur
except FileNotFoundError:
    print("Cgroup, dau pha hoac tep PSI da mat; dung chuoi, khong dien 0.",
          file=sys.stderr)
except (PermissionError, RuntimeError) as exc:
    raise SystemExit(str(exc))
PY
```

Mỗi dòng dữ liệu là một tài nguyên/loại stall/phạm vi trong một khoảng khoảng 5 giây. `avg10_end` được giữ để nhìn xu hướng; phép đối chiếu chính dùng `stall_us` và `seconds`.

Các tệp được đọc tuần tự rất gần nhau, không phải ảnh chụp nguyên tử của cả hệ thống. Đồng hồ lấy mẫu là trung điểm thời gian đọc. Với bài thực hành này, bỏ khoảng `transition` và chọn các khoảng nằm sâu trong mỗi pha để giảm sai lệch ở biên. Không dùng bộ đo đơn giản này để kết luận về sự kiện chỉ kéo dài vài millisecond.

Khi service kết thúc bình thường, thư mục runtime và cgroup có thể biến mất trước vòng đọc kế tiếp. Thông báo mất tệp lúc đó là điểm kết thúc chuỗi, không phải mẫu “0%”. Nếu mất tệp trong pha tải, phải kiểm tra xem unit đã lỗi hoặc bị dừng sớm hay chưa.

Để lưu CSV, có thể thêm `> psi-samples.csv` vào dòng `python3 - "$CG"` trước `<<'PY'`. Thông báo chẩn đoán đi vào stderr, không trộn với dữ liệu CSV.

### 4.4. Một phép tính hoàn chỉnh

Giả sử đã chọn các khoảng hợp lệ, không giao pha, tổng cộng đúng 20 giây cho mỗi pha. Bảng sau là **dữ liệu minh họa để tự tính**, không phải kết quả đo thực tế hay cam kết máy bạn sẽ cho ra các giá trị này.

| Pha | Phạm vi | Chuỗi | total đầu (µs) | total cuối (µs) | Δstall (µs) | Tỷ lệ |
|---|---|---|---:|---:|---:|---:|
| before | cgroup | cpu some | 10.000 | 30.000 | 20.000 | 0,10% |
| before | host | cpu some | 1.000.000 | 1.400.000 | 400.000 | 2,00% |
| after | cgroup | cpu some | 100.000 | 18.100.000 | 18.000.000 | 90,00% |
| after | host | cpu some | 2.000.000 | 10.000.000 | 8.000.000 | 40,00% |
| recovery | cgroup | cpu some | 20.100.000 | 20.110.000 | 10.000 | 0,05% |
| recovery | host | cpu some | 12.000.000 | 12.600.000 | 600.000 | 3,00% |

Ví dụ ở pha `after` của cgroup:

```text
Δstall = 18.100.000 - 100.000 = 18.000.000 µs
Δt    = 20 × 1.000.000       = 20.000.000 µs
PSI   = 100 × 18.000.000 / 20.000.000 = 90%
```

Áp lực cgroup tăng từ 0,10% lên 90%, tức tăng **89,90 điểm phần trăm**. Toàn máy tăng từ 2% lên 40%, tức 38 điểm phần trăm. Đừng viết “tăng 89,90%” nếu đang nói chênh lệch hai tỷ lệ.

Các khoảng được chọn không nhất thiết liền nhau: những đoạn khởi động, chuyển pha và kết thúc đã bị loại. Vì vậy không cần `total cuối` của một dòng bằng `total đầu` của dòng pha kế tiếp.

**Kết luận phù hợp với dữ liệu minh họa:** trong đợt tăng tải, cgroup thử nghiệm chịu cạnh tranh CPU rõ rệt; áp lực toàn máy cũng tăng và cả hai giảm khi dừng tải. Kết quả phù hợp với hai tác vụ cùng bị giới hạn vào một CPU logic.

**Kết luận chưa đủ căn cứ:** “mọi CPU đều hết công suất”, “phải mua máy mạnh hơn”, hoặc “cgroup gây đúng 90% áp lực của host”. Cần kiểm tra sử dụng từng CPU và tác động tới công việc thực tế trước khi chọn biện pháp.

Với dữ liệu thật, đối chiếu thêm `memory some/full` và `io some/full` ở cùng khoảng. Nếu chúng cũng tăng đáng kể, đừng tiếp tục xem thí nghiệm là cạnh tranh CPU thuần túy mà không điều tra tác vụ nền hoặc môi trường VM.

### 4.5. Kết thúc và xác minh không còn tải

```bash
sudo systemctl stop psi-compare.service
systemctl show psi-compare.service -p ActiveState -p SubState -p Result
journalctl -u psi-compare.service --no-pager -n 30
test -d "$CG" && cat "$CG/cgroup.procs"
```

Unit tạm thời đã được thu hồi có thể không còn để truy vấn; kiểm tra journal khi cần. Nếu cgroup vẫn tồn tại thì `cgroup.procs` phải rỗng sau khi dừng hoàn tất. Không dùng `pkill sha256sum` vì có thể giết công việc khác ngoài bài thực hành. Không xóa thủ công thư mục trong `/sys/fs/cgroup` do systemd quản lý.

## 5. Chuyển số đo thành chẩn đoán

Bảng này đưa ra hướng kiểm tra, không phải ngưỡng báo động chung cho mọi hệ thống:

| Quan sát trước/sau | Giả thuyết cần kiểm tra tiếp |
|---|---|
| CPU PSI của cgroup tăng, toàn máy ít đổi | Affinity, cpuset, quota của cgroup hoặc cấp cha; cạnh tranh cục bộ |
| CPU PSI của nhiều dịch vụ và toàn máy cùng tăng | Cạnh tranh rộng hơn; xem từng CPU và tải nền |
| Memory PSI của cgroup tăng, host vẫn thấp | Giới hạn bộ nhớ của nhóm, reclaim cục bộ |
| I/O PSI tăng và ứng dụng chậm | Đường lưu trữ, hàng đợi hoặc giới hạn I/O; cần số liệu thiết bị |
| Đã giảm tải nhưng áp lực vẫn cao | Tải khác, backlog, hoặc giới hạn chưa được gỡ; xác minh công việc thực sự đã dừng |
| avg10 vẫn cao nhưng Δtotal gần 0 | Xu hướng làm trơn còn nhớ đợt tải trước; theo dõi thêm các khoảng mới |

PSI chỉ cho biết nơi công việc chịu chờ, không tự chỉ ra tiến trình nào gây chờ. Một dịch vụ có thể là nạn nhân của dịch vụ khác; không quy trách nhiệm chỉ vì pressure của nó cao.

Khi nghi quota, đọc `cpu.max` và lấy chênh lệch `cpu.stat`, đặc biệt `nr_throttled`, `throttled_usec` nếu có. Kiểm tra cả cgroup cha, không chỉ unit. Các bộ đếm throttle không được thay cho PSI, và không mặc định một thống kê ở cấp con bao quát mọi giới hạn tổ tiên. Xem [CPU interface của cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html#cpu-interface-files).

Trong môi trường ứng dụng thật, so sánh thêm thông lượng, độ trễ và lỗi với cùng tải đầu vào. “PSI giảm” có thể chỉ vì bạn đã giảm số việc phải xử lý, không phải vì hệ thống làm cùng lượng việc hiệu quả hơn.

## 6. Những lỗi làm hỏng phép so sánh

- **So hai ảnh chụp total tuyệt đối:** host tích lũy lâu hơn unit mới tạo; dùng chênh lệch theo thời gian.
- **So avg10 trước với avg300 sau:** hai thang phản ứng khác nhau; không cùng cơ sở.
- **Không ghi thời điểm thay tải:** khoảng đo có thể trộn pha, làm mức tăng bị pha loãng.
- **Khởi động lại unit giữa chừng:** bộ đếm không còn cùng vòng đời; bắt đầu chuỗi mới.
- **Đọc cgroup cha ở một pha, con ở pha khác:** đối tượng đo đã thay đổi.
- **Đo trong cgroup của chính shell:** có thể không phải cgroup dịch vụ; dùng `ControlGroup` của đúng unit.
- **Đặt bộ đo vào cgroup tải:** tiến trình lấy mẫu có thể bị chờ cùng đối tượng cần đo.
- **Coi tệp thiếu hay accounting tắt là số 0:** phải báo thiếu dữ liệu.
- **Coi cpu full toàn máy bằng 0 là máy khỏe:** đó không phải chỉ báo toàn máy hợp lệ cho CPU.
- **Áp một ngưỡng PSI cố định cho mọi dịch vụ:** cần baseline và mục tiêu độ trễ/thông lượng của từng dịch vụ.

## 7. Tự kiểm tra

1. Trong 10 giây, `total` của `memory some` tăng 300.000 µs. Áp lực trong khoảng là bao nhiêu?
2. Vì sao không thể lấy `host cpu some - cgroup cpu some` để tính áp lực phần còn lại?
3. Nếu unit bị restart ở giữa pha `after`, có nên tiếp tục trừ hai giá trị `total` qua lần restart đó không?
4. Nếu pha phục hồi có `avg10` còn cao nhưng `Δtotal` rất thấp, có nhất thiết còn tải gây chờ không?

### Đối chiếu

1. `100 × 300.000 / 10.000.000 = 3%`.
2. Hai phạm vi được tổng hợp riêng, không phải hai phần cộng được của một tổng.
3. Không. Đánh dấu đứt chuỗi, xác định lại cgroup và thiết lập mốc mới.
4. Không nhất thiết. Hãy phân biệt xu hướng làm trơn với chênh lệch bộ đếm của khoảng hiện tại.

## Tóm tắt

Phép so sánh đáng tin cậy gồm **đúng cgroup, cùng tài nguyên, cùng thời gian, cùng vòng đời bộ đếm**. Lấy delta PSI ở cả cgroup và toàn máy trước/sau một thay đổi tải có kiểm soát, loại khoảng giao pha, kiểm tra phục hồi và đối chiếu với hiệu năng ứng dụng. Không biến sự tương quan giữa hai đường biểu diễn thành kết luận nguyên nhân khi chưa có bằng chứng bổ sung.
