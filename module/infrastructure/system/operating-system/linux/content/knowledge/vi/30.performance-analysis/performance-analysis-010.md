# Kiểm thử tải có kiểm soát và so sánh trước, sau tối ưu

## Mục tiêu

Trong quản trị Linux, một thay đổi chỉ được xem là có ích khi có phép đo đáng tin cậy. CPU thấp hơn chưa chắc tốt hơn nếu hệ thống xử lý ít yêu cầu hơn; thông lượng tăng cũng chưa chắc tốt nếu lỗi và độ trễ đuôi cùng tăng.

Sau bài này, bạn có thể:

- Thiết kế phép thử có phạm vi, giới hạn tải và điều kiện dừng rõ ràng.
- Thu thập đồng thời kết quả phía người dùng và tài nguyên phía Ubuntu.
- So sánh trước, sau bằng nhiều lượt đo, không chọn riêng lượt đẹp nhất.
- Phân biệt cải thiện do dùng tài nguyên hiệu quả hơn với cải thiện do được cấp thêm tài nguyên.

Bài dùng một tình huống xuyên suốt: dịch vụ HTTP nội bộ bị giới hạn CPU bởi systemd. Ta kiểm tra tác động của việc đổi hạn mức từ **50% lên 100% của một CPU logic**. Đây là điều chỉnh phân bổ tài nguyên để gỡ nút thắt, không phải tối ưu thuật toán.

## 1. Viết giả thuyết trước khi tạo tải

Một thử nghiệm tốt bắt đầu bằng câu hỏi có thể bác bỏ:

> Dịch vụ bị chặn bởi hạn mức CPU. Nếu chỉ tăng CPUQuota từ 50% lên 100%, giữ nguyên mã, đầu vào và mức đồng thời, thông lượng sẽ tăng và p95 sẽ giảm; CPU tiêu tốn trên mỗi yêu cầu gần như không đổi.

Phân tách bốn thành phần:

| Thành phần | Trong tình huống này |
| --- | --- |
| Biến thay đổi | CPUQuota của đúng dịch vụ thử nghiệm |
| Những gì giữ nguyên | VM, kernel, Python, mã nguồn, số vòng tính toán, công cụ tải, URL, số yêu cầu, mức đồng thời, chế độ kết nối |
| Kết quả quan tâm | Yêu cầu/giây, p95, số lỗi, tính đúng của phản hồi |
| Bằng chứng cơ chế | CPU thực dùng, bộ đếm throttling của cgroup, tải trên CPU chạy công cụ phát tải |

Tiêu chí học tập được đặt **trước** khi đo:

- Mỗi lượt phải hoàn thành 400 yêu cầu, không có lỗi truyền nhận hay phản hồi ngoài 2xx.
- Trung vị thông lượng của B cao hơn A ít nhất 50%.
- Trung vị p95 của B thấp hơn A ít nhất 20%.
- Không có OOM hoặc áp lực tài nguyên bất thường làm hỏng phép so sánh.

Đây là tiêu chí của bài thực hành, không phải chuẩn hiệu năng chung. Với hệ thống thật, hãy dùng mục tiêu chất lượng dịch vụ và ngân sách của ứng dụng.

### Các câu hỏi phải chốt trước

1. Đo ở tải thường gặp, tải đỉnh đã được duyệt hay tìm giới hạn chịu tải?
2. Tải gồm loại thao tác nào, dữ liệu lớn bao nhiêu, tỷ lệ đọc/ghi ra sao?
3. Phần nào được phép thay đổi, ai có quyền dừng, khôi phục bằng cách nào?
4. Lượt đo dài và lặp bao nhiêu lần? Có đủ thời gian ổn định trước mỗi lượt không?
5. Có chấp nhận tăng chi phí CPU, RAM hoặc hạ mức bảo đảm khác để nhanh hơn không?

Không trộn kiểm tra tải bình thường, kiểm tra quá tải và chạy kéo dài trong cùng một kết luận. Chúng trả lời những câu hỏi khác nhau.

## 2. Giữ phép so sánh công bằng

### 2.1. Cố định tải, không chỉ cố định câu lệnh

Hãy lưu một “hợp đồng tải”: thao tác, đầu vào, mức đồng thời, số lượng hoặc thời lượng, timeout, kết nối, xác thực và điều kiện dữ liệu.

Trong bài, `ab` chạy với mức đồng thời cố định. Đây là mô hình vòng kín: khi một yêu cầu kết thúc, công cụ mới có chỗ gửi yêu cầu kế tiếp. Vì vậy, **4 yêu cầu đồng thời không có nghĩa là 4 yêu cầu/giây**. Khi B nhanh hơn, chính công cụ sẽ gửi được nhiều yêu cầu hơn trong một giây.

Suy ra giới hạn của thử nghiệm: ta so sánh năng lực xử lý ở cùng mức đồng thời, **không** chứng minh độ trễ tại cùng một tốc độ đến cố định. Muốn kết luận theo một lưu lượng đến định trước, cần một thử nghiệm riêng với bộ phát tải điều khiển tốc độ đến và ghi cả yêu cầu không gửi kịp.

### 2.2. Kiểm soát các nguồn nhiễu

- Dùng VM thử nghiệm riêng; tránh cập nhật APT, biên dịch, sao lưu và tác vụ nền trong lúc đo.
- Ghi phiên bản bản phân phối, kernel và công cụ. Không nâng cấp Ubuntu LTS hoặc thay kernel giữa A và B.
- Dùng cùng dữ liệu và cùng trạng thái cache. Không xóa page cache toàn hệ thống để làm số liệu trông “công bằng”.
- Warm-up giống nhau cho cả hai cấu hình; kết quả warm-up không nằm trong kết quả chính.
- Lặp nhiều cặp và đảo thứ tự A/B để giảm ảnh hưởng của nhiệt độ, tần số CPU và tải nền biến đổi theo thời gian.
- Không loại bỏ một lượt chỉ vì nó xấu. Nếu lượt bị lỗi môi trường, ghi nguyên nhân và chạy lại cả cặp theo quy tắc đã chốt.
- Theo dõi máy phát tải. Nếu máy phát tải hết CPU, thông lượng quan sát được có thể là giới hạn của công cụ, không phải dịch vụ.

Ghim client và server vào hai CPU logic khác nhau giúp giảm một phần cạnh tranh trong lab. Điều đó không cô lập hoàn toàn: hai CPU có thể cùng nhân vật lý, dùng chung cache hoặc chịu tranh chấp từ máy chủ ảo hóa.

## 3. Đọc đúng các chỉ số

| Chỉ số | Cách sử dụng |
| --- | --- |
| Thông lượng hợp lệ | Số yêu cầu đáp ứng tiêu chí đúng và thành công chia cho thời gian đo |
| p50, p95, p99 | Các mốc của phân bố độ trễ; p95 không phải độ trễ trung bình |
| Lỗi, timeout, phản hồi sai | Báo riêng từng loại, không cộng các bộ đếm có thể chồng lặp một cách máy móc |
| CPU của dịch vụ | Giúp giải thích giới hạn xử lý, không thay cho kết quả người dùng |
| CPU trên một yêu cầu | Phân biệt tăng năng lực với tăng hiệu quả tính toán |
| RAM, swap, OOM | Phát hiện cải thiện phải trả bằng bộ nhớ hoặc phép thử mất ổn định |
| Mức phân tán giữa các lượt | Cho biết mức cải thiện có lớn hơn dao động thông thường hay không |

Với `ab`, kiểm tra cả `Failed requests` và `Non-2xx responses`. Một phản hồi HTTP lỗi không nhất thiết xuất hiện trong bộ đếm lỗi truyền nhận. Hai dòng `Time per request` dùng hai công thức khác nhau; dòng “across all concurrent requests” không phải p95. Lấy p95 ở bảng phân vị. Xem định nghĩa chính thức trong [tài liệu ApacheBench](https://httpd.apache.org/docs/2.4/programs/ab.html).

Trong lab không lỗi:

```text
RPS = số yêu cầu hoàn tất / thời gian đo (giây)

CPU trung bình, đơn vị CPU logic
    ≈ Δusage_usec / 1 000 000 / thời gian đo (giây)

CPU ms/yêu cầu
    = Δusage_usec / 1 000 / số yêu cầu hoàn tất
```

Dấu xấp xỉ nhắc rằng cửa sổ chụp bộ đếm CPU có thể rộng hơn một chút so với cửa sổ đo của client. Nếu có lỗi, đừng dùng tổng số yêu cầu như thể tất cả đều tạo ra công việc hữu ích.

## 4. Thực hành: gỡ hạn mức CPU của một dịch vụ HTTP

### 4.1. Phạm vi và giới hạn an toàn

Chỉ thực hành trên Ubuntu VM mà bạn được phép tạo tải và đổi cấu hình. Ví dụ phù hợp với Ubuntu 22.04/24.04 LTS dùng systemd và cgroup v2.

Yêu cầu:

- Có ít nhất hai CPU logic được phép dùng và khoảng 1 GiB RAM còn khả dụng.
- Có quyền `sudo` để tạo **dịch vụ tạm riêng**; chương trình dịch vụ vẫn chạy bằng tài khoản thường.
- Cổng `127.0.0.1:18080` đang trống.
- Không thay URL loopback bằng tên miền, máy chủ của người khác hoặc dịch vụ sản xuất.
- Không chạy đồng thời nhiều bản của bài lab.

Giới hạn chủ động:

- Một lượt chính: 400 yêu cầu, tối đa 4 yêu cầu đồng thời, timeout socket 5 giây.
- Lệnh phát tải bị chặn ở 90 giây; nếu quá hạn thì lượt đó không hợp lệ.
- Dịch vụ có trần 128 MiB RAM, CPU tối đa một CPU logic và thời gian sống 30 phút.
- Dừng nếu có lỗi, OOM, swap tăng liên tục, máy mất phản hồi hoặc tài nguyên khả dụng xuống dưới mức an toàn đã đặt. Không tự nâng tải để “cứu” một kết quả không đạt.

Mở một terminal Bash dành riêng cho lab và dùng cùng phiên shell cho các khối lệnh. Lưu công việc khác trước khi bắt đầu. Lệnh dừng khẩn cấp sẽ là:

```bash
sudo systemctl stop "$UNIT.service"
```

Nếu terminal phát tải đang bận, nhấn Ctrl+C trước. Không dùng `killall python3`, vì có thể giết chương trình không liên quan.

### 4.2. Chuẩn bị công cụ và ghi môi trường

Cài trước khi đo, không cài giữa hai cấu hình:

```bash
sudo apt update
sudo apt install --no-install-recommends \
  apache2-utils python3 curl sysstat procps util-linux coreutils
```

Kiểm tra các CPU khả dụng:

```bash
lscpu -e=CPU,CORE,SOCKET,ONLINE
taskset -pc $$
stat -fc %T /sys/fs/cgroup
```

Kết quả cuối phải là `cgroup2fs`. Nếu không, dừng bài này thay vì đổi chế độ cgroup của máy. Chọn hai CPU online nằm trong tập được phép của shell; ví dụ dưới giả định đó là CPU 0 và 1.

```bash
export LC_ALL=C
CLIENT_CPU=0
SERVER_CPU=1

taskset -c "$CLIENT_CPU" true
taskset -c "$SERVER_CPU" true
# Chỉ tiếp tục nếu cả hai lệnh thành công và hai CPU khác nhau.

LAB=$(mktemp -d "$HOME/linux-load-lab.XXXXXX")
UNIT="linux-load-lab-$(date +%s)-$$"
URL='http://127.0.0.1:18080/work'

{
  date -u --iso-8601=seconds
  cat /etc/os-release
  uname -r
  lscpu
  taskset -pc $$
  systemd --version
  python3 --version
  ab -V
  dpkg-query -W apache2-utils python3 sysstat
} > "$LAB/environment.txt" 2>&1

ss -ltnH 'sport = :18080'
printf 'LAB=%s\nUNIT=%s\n' "$LAB" "$UNIT"
```

Nếu `ss` liệt kê tiến trình đang nghe cổng 18080, dừng tại đây. Không tắt tiến trình đó để lấy cổng.

### 4.3. Tạo dịch vụ CPU-bound tối giản

Dịch vụ chỉ nhận `GET /work`, thực hiện lượng tính toán cố định rồi trả `ok`. Không đọc dữ liệu riêng tư, không gọi dịch vụ bên ngoài và không ghi cơ sở dữ liệu.

```bash
cat > "$LAB/server.py" <<'PY'
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/work":
            self.send_error(404)
            return
        hashlib.pbkdf2_hmac("sha256", b"lab-input", b"lab-salt", 100_000)
        body = b"ok\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass

class LabServer(HTTPServer):
    request_queue_size = 16

LabServer(("127.0.0.1", 18080), Handler).serve_forever()
PY

sha256sum "$LAB/server.py" > "$LAB/source.sha256"
```

Ở đây server xử lý tuần tự; client có thể có yêu cầu đang chờ. Mục đích là làm rõ tác động của hạn mức CPU, không mô phỏng đầy đủ web server nhiều worker. Đây không phải hướng dẫn lưu mật khẩu. Python cũng cảnh báo `http.server` không dành cho sản xuất trong [tài liệu chính thức](https://docs.python.org/3.12/library/http.server.html).

Khởi động cấu hình A:

```bash
sudo systemd-run --unit="$UNIT" --collect \
  --uid="$(id -un)" \
  --property=Type=exec \
  --property="WorkingDirectory=$LAB" \
  --property="CPUAffinity=$SERVER_CPU" \
  --property=CPUQuota=50% \
  --property=MemoryMax=128M \
  --property=RuntimeMaxSec=30min \
  /usr/bin/python3 "$LAB/server.py"

# Type=exec xác nhận chương trình đã được thực thi,
# không bảo đảm socket đã sẵn sàng; kiểm tra riêng:
ready=0
for attempt in {1..20}; do
  if curl --fail --silent --max-time 2 "$URL" > "$LAB/health.txt"; then
    ready=1
    break
  fi
  sleep 0.2
done
printf 'ready=%s\n' "$ready"
cat "$LAB/health.txt"
```

Chỉ tiếp tục nếu `ready=1` và nội dung là `ok`. Nếu không, xem `journalctl -u "$UNIT.service" --no-pager -n 30`, sửa điều kiện lab rồi khởi động lại một thí nghiệm mới.

`systemd-run` tạo unit tạm thay vì sửa dịch vụ sẵn có. `Type=exec` có ý nghĩa khởi động nêu trên theo [tài liệu systemd-run](https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html). Việc ghim CPU bằng `CPUAffinity` được mô tả trong [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#CPUAffinity=).

### 4.4. Xác định đúng cgroup

```bash
PID=$(systemctl show "$UNIT.service" -p MainPID --value)
CG_REL=$(systemctl show "$UNIT.service" -p ControlGroup --value)
CG="/sys/fs/cgroup$CG_REL"

printf 'PID=%s\nCG=%s\n' "$PID" "$CG"
taskset -pc "$PID"
cat "$CG/cpu.max"
cat "$CG/cpu.stat"
cat "$CG/memory.events"
```

PID phải khác 0, cgroup phải thuộc đúng unit vừa tạo và các tệp trên phải đọc được. Với kỳ mặc định 100 ms, hạn mức 50% thường hiện thành `50000 100000` trong `cpu.max`.

`CPUQuota=100%` là trần thời gian CPU tương đương **một CPU**, không phải 100% tổng mọi CPU của máy, cũng không bảo đảm được cấp từng ấy CPU khi máy bận. Xem [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html#CPUQuota=).

### 4.5. Chạy một lượt có ghi bằng chứng

Hàm sau giữ nguyên hợp đồng tải và chỉ đổi hạn mức CPU. Mỗi lượt lưu cấu hình, warm-up, kết quả client, bộ đếm cgroup và mẫu hệ thống.

```bash
run_one() {
  local label="$1" quota="$2" rc mon_cpu mon_vm

  sudo systemctl set-property --runtime "$UNIT.service" "CPUQuota=$quota" \
    || return 1
  cat "$CG/cpu.max" > "$LAB/$label.cpu.max" || return 1

  timeout --kill-after=3s 20s \
    taskset -c "$CLIENT_CPU" ab -q -n 40 -c 4 -s 5 "$URL" \
    > "$LAB/$label.warmup.txt" 2>&1
  rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "Warm-up lỗi: $label; dừng, không tăng tải."
    return 1
  fi
  sleep 3

  timeout --kill-after=3s 100s \
    mpstat -P "$CLIENT_CPU,$SERVER_CPU" 1 \
    > "$LAB/$label.mpstat.txt" 2>&1 &
  mon_cpu=$!

  timeout --kill-after=3s 100s vmstat 1 \
    > "$LAB/$label.vmstat.txt" 2>&1 &
  mon_vm=$!

  date -u --iso-8601=seconds > "$LAB/$label.started.txt"
  cat "$CG/memory.events" > "$LAB/$label.memory.before"
  cat "$CG/cpu.stat" > "$LAB/$label.cpu.before"

  timeout --kill-after=3s 90s \
    taskset -c "$CLIENT_CPU" ab -q -n 400 -c 4 -s 5 \
      -e "$LAB/$label.percentiles.csv" "$URL" \
    > "$LAB/$label.ab.txt" 2>&1
  rc=$?

  cat "$CG/cpu.stat" > "$LAB/$label.cpu.after"
  cat "$CG/memory.events" > "$LAB/$label.memory.after"
  date -u --iso-8601=seconds > "$LAB/$label.finished.txt"
  printf '%s\n' "$rc" > "$LAB/$label.exit-code.txt"

  kill "$mon_cpu" "$mon_vm" 2>/dev/null || true
  wait "$mon_cpu" "$mon_vm" 2>/dev/null || true

  if [ "$rc" -ne 0 ]; then
    echo "Lượt không hợp lệ: $label, mã thoát $rc; xem log."
    return 1
  fi

  if ! awk '
    /^Complete requests:/ {n=$3; seen_n=1}
    /^Failed requests:/ {f=$3; seen_f=1}
    /^Non-2xx responses:/ {bad=$3}
    /^Write errors:/ {w=$3}
    END {exit !(seen_n && seen_f && n==400 && f==0 && bad==0 && w==0)}
  ' "$LAB/$label.ab.txt"; then
    echo "Có lỗi hoặc thiếu kết quả: $label; dừng thử nghiệm."
    return 1
  fi

  sleep 5
}
```

Định nghĩa `-n`, `-c`, `-s` và tệp phân vị `-e` có trong [ApacheBench](https://httpd.apache.org/docs/2.4/programs/ab.html). Không bật keep-alive ở một phía rồi quên bật ở phía còn lại. Không dùng tùy chọn bỏ qua lỗi để làm sạch báo cáo.

Trước chuỗi chính, thử nhỏ ở A:

```bash
timeout --kill-after=3s 15s \
  taskset -c "$CLIENT_CPU" ab -q -n 10 -c 1 -s 5 "$URL"
```

Nếu thử nhỏ thành công và VM vẫn bình thường, chạy năm cặp, xen kẽ thứ tự:

```bash
for round in 1 2 3 4 5; do
  if (( round % 2 )); then
    run_one "A-$round" 50% && run_one "B-$round" 100% || break
  else
    run_one "B-$round" 100% && run_one "A-$round" 50% || break
  fi
done
```

Không coi vòng lặp kết thúc là bằng chứng mọi lượt đều thành công. Phải có đủ 10 báo cáo hợp lệ. Nếu một lượt bị timeout, Ctrl+C, dịch vụ tự hết hạn hoặc mất tệp bộ đếm, giữ log, dừng chuỗi và ghi rõ lượt thiếu; không đưa lượt dở vào tập số liệu đạt chuẩn.

Các bộ thu mẫu tự hết hạn để không chạy mãi nếu shell bị ngắt. Trong lúc thử, dùng terminal khác quan sát VM và dừng khi vi phạm điều kiện an toàn. Cơ chế timeout không thay thế giám sát tài nguyên.

### 4.6. Đọc kết quả client và hệ thống cùng nhau

Liệt kê các trường cần ghi vào bảng tổng hợp:

```bash
for report in "$LAB"/*.ab.txt; do
  printf '\n=== %s ===\n' "$report"
  grep -E 'Complete requests:|Failed requests:|Non-2xx responses:|Write errors:|Time taken for tests:|Requests per second:|Time per request:|^[[:space:]]*95%' \
    "$report"
done
```

Với từng lượt:

1. Đối chiếu mã thoát, đủ 400 yêu cầu, lỗi bằng 0 và phản hồi đúng.
2. Ghi thời gian, RPS và p95; giữ cả log gốc chứ không chỉ bảng đã chép.
3. Lấy hiệu `usage_usec`, `nr_periods`, `nr_throttled` giữa hai ảnh chụp của **cùng lượt**.
4. Đối chiếu `mpstat`: client có chạm giới hạn CPU không, CPU server có tăng sử dụng như giả thuyết không, VM có nhiều thời gian `%steal` không?
5. Đối chiếu `vmstat`: bỏ mẫu đầu tiên vì đó là tổng hợp từ lúc khởi động; xem các mẫu sau để phát hiện hàng đợi và swap `si/so`.
6. So sánh `memory.events` trước, sau; OOM hoặc OOM-kill tăng làm phép thử không đạt.

Bộ đếm `cpu.stat` là tích lũy, nên đọc một giá trị tuyệt đối sau thử không đủ. `nr_throttled` tăng cho biết cgroup đã có kỳ bị giới hạn CPU. Có thể tính `Δnr_throttled / Δnr_periods` khi mẫu số lớn hơn 0, nhưng đó là tỷ lệ **số kỳ có throttling**, không phải phần trăm thời gian chờ hay phần trăm yêu cầu chậm. Giới hạn từ cgroup cha cũng có thể ảnh hưởng; không suy ra toàn bộ nguyên nhân chỉ từ một bộ đếm. Xem [giao diện CPU của cgroup v2 trong tài liệu Linux kernel](https://docs.kernel.org/admin-guide/cgroup-v2.html#cpu-interface-files).

Nếu B không cải thiện, điều đó không tự động có nghĩa hệ thống đo sai. Có thể nút thắt thực là client, chi phí kết nối, môi trường ảo hóa hoặc một giới hạn khác. Kết quả bác bỏ giả thuyết vẫn có giá trị nếu phương pháp hợp lệ.

## 5. Tự đối chiếu: diễn giải một bộ số liệu

**Tất cả số liệu dưới đây được dựng để luyện cách tính, không phải kết quả đã chạy trên máy của bạn và không phải cam kết về tốc độ Python.** Hãy hoàn tất bảng đo của mình trước khi xem phần này.

Giả sử cả 10 lượt đều đúng 400 yêu cầu, không lỗi, không OOM và không thấy client bão hòa:

| Cặp | A: RPS | B: RPS | A: p95 (ms) | B: p95 (ms) |
| --- | ---: | ---: | ---: | ---: |
| 1 | 20,2 | 37,8 | 265 | 143 |
| 2 | 19,8 | 38,2 | 258 | 139 |
| 3 | 20,0 | 38,0 | 260 | 140 |
| 4 | 20,1 | 37,9 | 262 | 142 |
| 5 | 19,9 | 38,1 | 259 | 138 |

Từ bảng:

- Trung vị RPS: A = 20,0; B = 38,0.
- Trung vị p95: A = 260 ms; B = 140 ms.
- Khoảng RPS quan sát: A từ 19,8 đến 20,2; B từ 37,8 đến 38,2.
- Đây là trung vị của các p95 theo lượt, **không phải p95 chung** của toàn bộ 2.000 yêu cầu mỗi cấu hình.

Công thức so sánh:

```text
Tăng thông lượng = (B - A) / A × 100%
                 = (38 - 20) / 20 × 100% = 90%

Giảm p95         = (A - B) / A × 100%
                 = (260 - 140) / 260 × 100% ≈ 46,2%
```

Không tính trung bình các phân vị rồi gọi đó là phân vị của dữ liệu gộp. Muốn tính p95 gộp cần phân bố đo thích hợp hoặc dữ liệu độ trễ từng yêu cầu.

### Tài nguyên có thực sự hiệu quả hơn không?

Ở cặp số 3, giả sử:

| Chỉ số | A | B |
| --- | ---: | ---: |
| Thời gian đo | 20,000 s | 10,526 s |
| CPU dùng trong cửa sổ đo | 9,8 CPU-giây | 9,9 CPU-giây |
| Yêu cầu hoàn tất hợp lệ | 400 | 400 |
| CPU trung bình | 0,490 CPU | khoảng 0,941 CPU |
| CPU trên mỗi yêu cầu | 24,50 ms | 24,75 ms |

B nhanh hơn rõ rệt nhưng CPU/yêu cầu gần như không giảm. Kết luận phù hợp là:

> Trong workload CPU-bound này, tăng hạn mức từ 0,5 lên 1 CPU giúp tăng năng lực xử lý ở cùng mức đồng thời. Số liệu phù hợp với giả thuyết nút thắt hạn mức CPU, nhưng chưa cho thấy chương trình dùng ít CPU hơn cho mỗi yêu cầu.

Không viết “tối ưu tiết kiệm 90% CPU”. Bạn đã tăng gấp đôi ngân sách CPU; thông lượng chỉ tăng 90%. Trước khi áp dụng cho máy dùng chung, cần tính ảnh hưởng tới dịch vụ khác và kiểm tra lại ở lưu lượng đến thực tế.

Với chỉ năm lượt, chênh lệch nhỏ tương đương dao động nền chưa đủ thuyết phục. Hãy báo cả các lượt và độ phân tán, tăng số lượt theo kế hoạch nếu cần; không tuyên bố ý nghĩa thống kê chỉ vì hai trung vị khác nhau.

## 6. Khôi phục và viết kết luận có giới hạn

Sau khi thu đủ bằng chứng:

```bash
# Khôi phục hạn mức A nếu cần kiểm tra lại, rồi dừng unit thử nghiệm.
sudo systemctl set-property --runtime "$UNIT.service" CPUQuota=50%
sudo systemctl stop "$UNIT.service"

# Giữ thư mục LAB để đối chiếu. Không xóa vội các lượt lỗi.
printf 'Bằng chứng được lưu tại: %s\n' "$LAB"
ss -ltnH 'sport = :18080'
```

Unit tạm có `--collect` sẽ được thu hồi sau khi dừng. Không có thay đổi nào ở unit của dịch vụ sản xuất. Nếu unit đã tự hết hạn, lệnh đổi hạn mức có thể báo không tìm thấy; xác minh không còn dịch vụ lab nghe cổng thay vì tạo unit khác chỉ để chạy lệnh khôi phục.

Một báo cáo tối thiểu gồm:

1. **Môi trường:** Ubuntu, kernel, VM, CPU khả dụng, phiên bản công cụ và mã nguồn đã băm.
2. **Giả thuyết và hợp đồng tải:** chỉ thay đổi gì, giữ nguyên gì, giới hạn an toàn và tiêu chí đạt.
3. **Phương pháp:** warm-up, số lượt, thứ tự A/B, công cụ thu mẫu.
4. **Kết quả:** từng lượt, trung vị, khoảng dao động, lỗi và kết quả kiểm tra đúng.
5. **Giải thích:** bằng chứng CPU/cgroup có phù hợp với cơ chế dự kiến không?
6. **Đánh đổi:** CPU/yêu cầu, dung lượng cấp thêm và ảnh hưởng lên công việc khác.
7. **Giới hạn:** lab loopback, server tuần tự, mô hình vòng kín, chưa đo mạng thật, TLS, dữ liệu thật hoặc tải kéo dài.
8. **Quyết định:** giữ thay đổi, bác bỏ giả thuyết hay cần phép thử tiếp theo; kèm đường dẫn bằng chứng và cách hoàn tác.

Ví dụ kết luận cho bộ số liệu dựng:

> B đạt tiêu chí lab với thông lượng trung vị tăng 90% và p95 trung vị giảm khoảng 46,2%, không lỗi. Chi phí CPU trên mỗi yêu cầu gần như giữ nguyên, nên lợi ích đến từ việc cấp thêm CPU chứ chưa phải tăng hiệu quả thuật toán. Chỉ nên cân nhắc áp dụng sau khi kiểm tra ngân sách CPU và chất lượng dịch vụ ở tải đến thực tế.

## 7. Các lỗi dễ làm kết luận sai

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Đo A một lần, B một lần | Dễ nhầm nhiễu với tác động | Lặp theo cặp và đảo thứ tự |
| Thay quota, mã và kernel cùng lúc | Không biết yếu tố nào tạo khác biệt | Mỗi giả thuyết chỉ đổi một yếu tố |
| So lúc cache lạnh với lúc cache ấm | Khác trạng thái ban đầu | Quy định warm-up và trạng thái dữ liệu |
| Chỉ nhìn RPS | Lỗi hoặc phản hồi sai có thể vẫn rất nhanh | Đặt tính đúng và tỷ lệ lỗi làm điều kiện |
| Đọc CPU tổng máy | Che mất CPU riêng của cgroup và client | Theo dõi đúng phạm vi |
| So tổng CPU của hai lượt dài khác nhau | Không chuẩn hóa theo công việc hoàn tất | Tính CPU/yêu cầu |
| Gọi median của p95 là p95 gộp | Sai phép tổng hợp phân vị | Ghi rõ thống kê theo lượt |
| Tăng tải đến khi máy treo | Không còn phép đo có kiểm soát | Có trần tải, timeout và quyền dừng |
| Chuyển thẳng kết luận loopback sang production | Bỏ qua mạng, dữ liệu và dịch vụ phụ thuộc | Nêu giới hạn rồi xác minh riêng |

## 8. Câu hỏi tự kiểm tra

1. Nếu RPS tăng 30% nhưng lỗi từ 0 lên 5%, có thể kết luận tối ưu thành công không?
2. Vì sao `CPUQuota=100%` trên VM 8 vCPU không có nghĩa dịch vụ được dùng cả 8 vCPU?
3. Nếu CPU/yêu cầu không giảm, bạn nên gọi cải thiện của ví dụ này là gì?
4. Khi client bão hòa CPU, có nên tiếp tục tăng mức đồng thời để tìm giới hạn server không?
5. Vì sao kết quả ở cùng mức đồng thời chưa trả lời trực tiếp độ trễ ở cùng tốc độ đến?

**Gợi ý đối chiếu:** (1) Không đạt tiêu chí không lỗi. (2) Hạn mức được tính tương đối với một CPU. (3) Tăng năng lực nhờ cấp thêm tài nguyên. (4) Không; cần xử lý giới hạn phía phát tải trong một phép thử đã kiểm soát. (5) Client vòng kín tự giảm tốc độ gửi khi dịch vụ chậm.

## Tài liệu tham khảo chính thức

- [Apache HTTP Server: ApacheBench](https://httpd.apache.org/docs/2.4/programs/ab.html): tùy chọn và cách hiểu đầu ra.
- [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html): hạn mức CPU, bộ nhớ và liên hệ với cgroup.
- [systemd-run](https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html): dịch vụ tạm và kiểu khởi động.
- [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): môi trường thực thi và CPU affinity.
- [Linux kernel: Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): bộ đếm và giao diện CPU.
- [Python 3.12: http.server](https://docs.python.org/3.12/library/http.server.html): máy chủ HTTP dùng cho lab, không dùng cho sản xuất.

Tài liệu trực tuyến có thể mô tả phiên bản mới hơn Ubuntu đang dùng. Với máy thực hành, đối chiếu thêm `man systemd.resource-control`, `man systemd-run`, `man vmstat` và `ab -h` tại chỗ.

