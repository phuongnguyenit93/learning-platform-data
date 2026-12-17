# Khai báo tài nguyên qua resource agent với thao tác start, stop, monitor và thời gian chờ được kiểm chứng

## Mục tiêu và phạm vi

Trong chương **Dịch vụ máy chủ** của module Linux, bài này đi từ một khai báo tài nguyên đến bằng chứng rằng các thao tác quản lý của nó có hành vi đúng. Môi trường minh họa là Ubuntu Server 24.04 LTS, Bash và resource agent OCF của Pacemaker.

Sau bài học, bạn có thể:

- Phân biệt tài nguyên, resource agent và operation.
- Đọc hợp đồng `start`, `stop`, `monitor`, kể cả khi một mã khác `0` là kết quả đúng.
- Khai báo riêng chu kỳ kiểm tra và giới hạn thực thi cho từng thao tác.
- Lưu kết quả kiểm thử, đo thời gian và giải thích căn cứ chọn timeout.

**Giới hạn an toàn:** chỉ thực hành trên máy hoặc VM do bạn được phép quản trị. Ví dụ dùng `ocf:heartbeat:Dummy`, chỉ tạo/xóa tệp trạng thái riêng trong thư mục tạm. Không cần cụm đang chạy, không cấu hình mạng, không gắn đĩa và không quản lý dịch vụ thật. Các lệnh bên dưới là hướng dẫn để người học chạy; không phải kết quả đã được chạy trên máy của bạn.

## 1. Từ dịch vụ Linux đến tài nguyên được quản lý

Một **resource** là đối tượng Pacemaker quản lý. **Resource agent**, viết tắt RA, chuyển yêu cầu của cụm thành hành động cụ thể cho đối tượng đó. **Operation** là một lần gọi action của RA, có các thuộc tính như `interval` và `timeout`.

Ví dụ định danh agent:

```text
ocf:heartbeat:Dummy
│   │         └─ type: tên agent, phân biệt hoa/thường
│   └─────────── provider: nhà cung cấp agent
└─────────────── class/standard: giao diện OCF
```

`lesson-dummy` là tên một **instance**, không phải tên agent. Hai instance có thể dùng cùng RA nhưng phải có tham số và tài nguyên bên dưới không xung đột. Agent OCF thường nằm tại `/usr/lib/ocf/resource.d/<provider>/<type>`; tham số instance được truyền bằng biến `OCF_RESKEY_<tên_tham_số>`. [ClusterLabs: Cluster Resources](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/resources.html), [OCF Resource Agent Developer’s Guide](https://github.com/ClusterLabs/resource-agents/blob/main/doc/dev-guides/ra-dev-guide.asc).

Mô hình cần nhớ:

```text
Khai báo tài nguyên + chính sách
              ↓
          Pacemaker
              ↓ gọi một action với tham số và ngân sách thời gian
        Resource agent
              ↓
   Trạng thái thực tế trên node cục bộ
```

Khi chuyển một dịch vụ thật sang cụm, phải xác định rõ ai có quyền điều khiển vòng đời. Không để cơ chế tự khởi động độc lập tranh quyền với Pacemaker; tài liệu ClusterLabs lưu ý các systemd unit do cụm điều khiển không được tự enable lúc boot. Bài thực hành không thay đổi bất kỳ systemd unit nào. [ClusterLabs: Systemd resources](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/resources.html#systemd).

## 2. Hợp đồng của start, stop và monitor

| Action | Điều kiện để báo thành công | Điều phải tránh |
|---|---|---|
| `start` | Tài nguyên đã hoạt động và sẵn sàng cung cấp chức năng | Chỉ chạy tiến trình nền rồi trả thành công ngay |
| `stop` | Tài nguyên đã dừng hoàn toàn và giải phóng phần nó chiếm dụng | Chỉ gửi tín hiệu dừng nhưng chưa xác nhận kết quả |
| `monitor` | Phản ánh trạng thái thực trên node đang kiểm tra | Kiểm tra nhầm dịch vụ đang chạy ở node khác |

`start` và `stop` cần có tính **idempotent**: gọi lại khi đã ở trạng thái đích vẫn thành công, không tạo bản chạy trùng hoặc coi “đã dừng” là lỗi. `monitor` dùng để quan sát, không tự khởi động hoặc sửa chữa tài nguyên.

`meta-data` mô tả giao diện và tham số bằng XML. `validate-all`, nếu agent hỗ trợ, kiểm tra cấu hình; vượt qua bước này không có nghĩa dịch vụ đã sẵn sàng. [ClusterLabs: Resource Agents](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Administration/html/agents.html), [OCF Developer’s Guide](https://github.com/ClusterLabs/resource-agents/blob/main/doc/dev-guides/ra-dev-guide.asc).

### 2.1. Đọc mã trả về theo action và kỳ vọng

Không được hiểu đơn giản rằng mọi mã khác `0` đều là lỗi, hoặc mã `0` luôn đúng trong mọi hoàn cảnh.

| Mã OCF | Tên | Cách đọc trong phạm vi bài |
|---:|---|---|
| `0` | `OCF_SUCCESS` | `start`/`stop` thành công; `monitor` thấy đang hoạt động |
| `1` | `OCF_ERR_GENERIC` | Lỗi chung, cần đọc chẩn đoán cụ thể |
| `2` | `OCF_ERR_ARGS` | Tham số không hợp lệ trong điều kiện node hiện tại |
| `3` | `OCF_ERR_UNIMPLEMENTED` | Action chưa được agent hỗ trợ |
| `4` | `OCF_ERR_PERM` | Thiếu quyền thực hiện |
| `5` | `OCF_ERR_INSTALLED` | Thiếu công cụ cần thiết |
| `6` | `OCF_ERR_CONFIGURED` | Cấu hình vốn đã không hợp lệ |
| `7` | `OCF_NOT_RUNNING` | `monitor` xác nhận tài nguyên đã dừng an toàn |

`stop` thành công phải trả `0`, không phải `7`. Trong probe ban đầu, `monitor → 7` có thể đúng vì tài nguyên chưa chạy. Trong kiểm tra định kỳ của tài nguyên được kỳ vọng đang chạy, cùng mã `7` là dấu hiệu không khớp kỳ vọng. Không áp bảng này cho agent kiểu systemd hay LSB. [ClusterLabs: OCF Return Codes](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Administration/html/agents.html#ocf-return-codes).

Chuỗi kiểm thử tối thiểu:

```text
monitor khi dừng → 7
start            → 0
start lần nữa    → 0
monitor khi chạy → 0
stop             → 0
stop lần nữa     → 0
monitor khi dừng → 7
```

## 3. Timeout không phải interval

- **`interval`**: cấu hình thao tác có lặp hay không. `monitor interval=0` là kiểm tra không lặp, thường được gọi là probe; nó khác `monitor interval=10s`.
- **`timeout`**: giới hạn thực thi của một lần gọi. Hết giới hạn mà action chưa hoàn tất thì cụm coi lần gọi đó thất bại.
- Khai báo operation được phân biệt theo cặp **tên action và interval** trong cùng resource. Vì vậy có thể khai báo riêng timeout cho probe và monitor định kỳ.

Timeout không làm action chạy lâu thêm: action hoàn tất sớm thì trả kết quả sớm. Không có yêu cầu chung rằng timeout của monitor phải nhỏ hơn interval; cấu hình Dummy trong bài dùng `interval=10s`, `timeout=20s`. [ClusterLabs: Resource Operations](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/html/operations.html).

### 3.1. Ba lớp ngân sách cần phân biệt

| Lớp | Ví dụ | Câu hỏi khi chẩn đoán |
|---|---|---|
| Bên trong dịch vụ/agent | Một truy vấn sức khỏe có giới hạn riêng | Mỗi bước con có bị treo vô hạn không? |
| Operation của Pacemaker | `op start timeout=40s` | Có đủ cho toàn bộ action và xác nhận trạng thái không? |
| Bộ thử cục bộ | GNU `timeout 20s` bọc lệnh agent | Bộ thử có chặn được một lần gọi không kết thúc không? |

Đây là mô hình phân tích của bài học, không phải ba giá trị mặc định bắt buộc. Biến `OCF_RESKEY_CRM_meta_timeout` chuyển thông tin ngân sách cho agent theo mili giây; tự đặt biến đó khi gọi trực tiếp **không tự tạo bộ cưỡng chế timeout**. Bộ thử bên dưới còn dùng chương trình `timeout` ở ngoài. [OCF Developer’s Guide: environment variables](https://github.com/ClusterLabs/resource-agents/blob/main/doc/dev-guides/ra-dev-guide.asc).

### 3.2. Thế nào là “đã kiểm chứng”?

Một con số chỉ có ý nghĩa khi gắn với bằng chứng:

1. Agent, phiên bản gói, node và cấu hình đã dùng.
2. Action, trạng thái trước/sau và mã trả về mong đợi/thực nhận.
3. Nhiều mẫu thời gian, gồm điều kiện khởi động lạnh và tải đại diện nếu là dịch vụ thật.
4. Giới hạn được thử, độ dư còn lại và điều kiện khiến phải đo lại.

Không lấy thời gian trung bình của vài lần chạy nhẹ làm giới hạn cứng. Không tăng timeout chỉ để che lỗi. Với ứng dụng thật, hãy tìm nguyên nhân chậm trước: phụ thuộc chưa sẵn sàng, I/O, DNS, truy vấn sức khỏe, khóa hoặc cấu hình sai. Một thử nghiệm với Dummy không chứng minh thời gian khởi động cơ sở dữ liệu hay thời gian chuyển dịch vụ giữa hai node.

## 4. Bài thực hành cục bộ với Dummy

### 4.1. Chuẩn bị Ubuntu lab

Trên Ubuntu 24.04 LTS, `ocf:heartbeat:Dummy` thuộc gói `resource-agents-extra`; công cụ `ocf-tester` thuộc `resource-agents-common`. Ubuntu phân biệt nhóm agent được tuyển chọn trong `resource-agents-base` với các agent bổ sung. Dùng Dummy để học không phải khuyến nghị chọn một agent bất kỳ cho sản xuất. [Ubuntu: Pacemaker resource agents](https://ubuntu.com/os/docs/latest/reference/high-availability/pacemaker-resource-agents/), [Ubuntu: Dummy manual](https://manpages.ubuntu.com/manpages/noble/man7/ocf_heartbeat_Dummy.7.html), [Ubuntu: ocf-tester manual](https://manpages.ubuntu.com/manpages/noble/man8/ocf-tester.8.html).

Nếu được phép cài gói trên VM lab:

```bash
sudo apt update
sudo apt install --no-install-recommends \
  resource-agents-extra resource-agents-common time libxml2-utils

# Ghi nhận phiên bản thực tế, không đoán theo tài liệu trên mạng.
dpkg-query -W resource-agents-extra resource-agents-common time libxml2-utils

test -x /usr/lib/ocf/resource.d/heartbeat/Dummy
command -v timeout
command -v xmllint
test -x /usr/bin/time
```

Dừng lại nếu không có agent đúng đường dẫn. Không tự thay bằng một agent quản lý IP, filesystem hoặc dịch vụ thật để “chạy cho được”. Nếu dùng bản Ubuntu khác, đối chiếu gói và `man ocf_heartbeat_Dummy` trên bản đó trước.

Dummy lưu trạng thái trong tệp được chỉ định bằng tham số `state`: có tệp tương ứng trạng thái chạy, không có tệp tương ứng trạng thái dừng. Điều này chỉ phù hợp cho mô hình giả lập. Dịch vụ thật không thể được chứng minh khỏe chỉ bằng sự tồn tại của tệp PID hay tệp trạng thái. [Mã nguồn chính thức Dummy](https://github.com/ClusterLabs/resource-agents/blob/main/heartbeat/Dummy).

### 4.2. Bộ thử có lưu bằng chứng

Lưu đoạn dưới thành `lesson-ra-lab.sh`, rồi chạy bằng `bash lesson-ra-lab.sh` với tài khoản thường. Script không gọi Pacemaker, không dùng `sudo` và không ghi vào cấu hình hệ thống. Nó giữ lại thư mục kết quả để đối chiếu, không xóa đệ quy thư mục tạm.

```bash
#!/usr/bin/env bash
set -u
umask 077
export LC_ALL=C

AGENT=/usr/lib/ocf/resource.d/heartbeat/Dummy
for tool in timeout xmllint awk mktemp; do
  command -v "$tool" >/dev/null || exit 1
done
[[ -x "$AGENT" && -x /usr/bin/time ]] || exit 1

LAB=$(mktemp -d /tmp/linux-ra.XXXXXX) || exit 1
export OCF_ROOT=/usr/lib/ocf
export OCF_RESOURCE_INSTANCE="lesson-dummy-$$"
export OCF_RESOURCE_TYPE=Dummy
export OCF_RESOURCE_PROVIDER=heartbeat
export OCF_RESKEY_state="$LAB/state"
export OCF_RESKEY_CRM_meta_timeout=20000
export OCF_RESKEY_CRM_meta_interval=0

# Chỉ dừng Dummy với state riêng; giữ lại log và CSV.
cleanup() {
  timeout --kill-after=2s 20s "$AGENT" stop \
    >"$LAB/cleanup.out" 2>"$LAB/cleanup.err" || true
}
trap cleanup EXIT

printf 'Thu muc ket qua: %s\n' "$LAB"
dpkg-query -W resource-agents-extra resource-agents-common time \
  >"$LAB/versions.txt" || exit 1
uname -a >"$LAB/kernel.txt"

# meta-data không khởi động tài nguyên.
timeout --kill-after=2s 5s "$AGENT" meta-data \
  >"$LAB/metadata.xml" || exit 1
xmllint --nonet --noout "$LAB/metadata.xml" || exit 1

printf 'sample,action,expected_rc,actual_rc,elapsed_s\n' >"$LAB/samples.csv"

run_check() {
  local sample=$1 action=$2 expected=$3 interval_ms=${4:-0}
  local rc elapsed

  # -q: không chèn thông báo exit khác 0 vào tệp thời gian.
  # Giữ stdout/stderr riêng để monitor=7 không bị che mất.
  if /usr/bin/time -q -f '%e' -o "$LAB/elapsed.txt" \
      timeout --kill-after=2s 20s \
      env OCF_RESKEY_CRM_meta_interval="$interval_ms" \
      "$AGENT" "$action" \
      >"$LAB/$sample.out" 2>"$LAB/$sample.err"; then
    rc=0
  else
    rc=$?
  fi

  IFS= read -r elapsed <"$LAB/elapsed.txt" || elapsed=unknown
  printf '%s,%s,%s,%s,%s\n' \
    "$sample" "$action" "$expected" "$rc" "$elapsed" \
    >>"$LAB/samples.csv"

  if [[ "$rc" -ne "$expected" ]]; then
    printf 'FAIL %s: expected=%s actual=%s\n' \
      "$sample" "$expected" "$rc" >&2
    cat "$LAB/$sample.err" >&2
    return 1
  fi
}

run_check validate validate-all 0 || exit 1

# Mỗi chu kỳ xác nhận cả hành vi gọi lại và trạng thái trước/sau.
for ((i=1; i<=30; i++)); do
  run_check "$i-probe-before" monitor 7 0 || exit 1
  run_check "$i-start" start 0 || exit 1
  run_check "$i-start-again" start 0 || exit 1
  run_check "$i-monitor-running" monitor 0 10000 || exit 1
  run_check "$i-stop" stop 0 || exit 1
  run_check "$i-stop-again" stop 0 || exit 1
  run_check "$i-probe-after" monitor 7 0 || exit 1
done

awk -F, '
  NR > 1 {
    if ($3 != $4) bad++
    count[$2]++
    if ($5 + 0 > peak[$2]) peak[$2] = $5 + 0
  }
  END {
    for (a in count)
      printf "%s: samples=%d peak=%.2fs\n", a, count[a], peak[a]
    printf "mismatch=%d\n", bad + 0
  }
' "$LAB/samples.csv" | tee "$LAB/summary.txt"

# Đây là fragment khai báo để đọc/kiểm tra XML, không phải toàn bộ CIB.
# Nó không được nạp vào bất kỳ cụm nào.
cat >"$LAB/resource.xml" <<EOF
<primitive id="$OCF_RESOURCE_INSTANCE" class="ocf"
           provider="heartbeat" type="Dummy">
  <instance_attributes id="$OCF_RESOURCE_INSTANCE-params">
    <nvpair id="$OCF_RESOURCE_INSTANCE-state"
            name="state" value="$OCF_RESKEY_state"/>
  </instance_attributes>
  <meta_attributes id="$OCF_RESOURCE_INSTANCE-meta">
    <nvpair id="$OCF_RESOURCE_INSTANCE-target-role"
            name="target-role" value="Stopped"/>
  </meta_attributes>
  <operations>
    <op id="$OCF_RESOURCE_INSTANCE-start" name="start"
        interval="0" timeout="20s"/>
    <op id="$OCF_RESOURCE_INSTANCE-stop" name="stop"
        interval="0" timeout="20s"/>
    <op id="$OCF_RESOURCE_INSTANCE-probe" name="monitor"
        interval="0" timeout="20s"/>
    <op id="$OCF_RESOURCE_INSTANCE-monitor" name="monitor"
        interval="10s" timeout="20s"/>
  </operations>
</primitive>
EOF
xmllint --nonet --noout "$LAB/resource.xml" || exit 1
printf 'PASS: kiem tra cuc bo hoan tat; xem %s\n' "$LAB"
```

Giải thích phép đo: `/usr/bin/time` đo thời gian thực đã trôi qua bằng `%e`; dùng đường dẫn tuyệt đối để không nhầm với từ khóa `time` của shell. Giá trị `0.00` có thể chỉ do độ phân giải hiển thị, không có nghĩa action không tốn thời gian. [Linux man-pages: time](https://man7.org/linux/man-pages/man1/time.1.html).

Giải thích giới hạn: GNU `timeout` mặc định gửi TERM khi hết thời gian; `--kill-after=2s` bổ sung giới hạn trước khi dùng KILL. Mã `124` thường báo lệnh bị timeout; `137` có thể liên quan đến KILL. Đây là mã của lớp thực thi bên ngoài, **không phải** `OCF_NOT_RUNNING`. Thử cục bộ này không mô phỏng toàn bộ cách Pacemaker xử lý tiến trình hoặc phục hồi. [GNU Coreutils: timeout implementation and help](https://github.com/coreutils/coreutils/blob/master/src/timeout.c).

### 4.3. Tiêu chí chấp nhận kết quả lab

Chỉ ghi nhận PASS khi đồng thời có đủ:

- `metadata.xml` đọc được và chứa các action đang thử.
- `validate-all` trả đúng `0`.
- 30 chu kỳ hoàn tất; `summary.txt` có `mismatch=0`.
- CSV có 60 mẫu `start`, 60 mẫu `stop`, 90 mẫu `monitor`, ngoài một mẫu `validate-all`.
- Không có mã timeout hoặc lỗi công cụ trong các lần gọi.
- Sau cùng, tệp `state` không còn; kiểm tra thêm `cleanup.err` nếu cleanup gặp vấn đề.

Các mẫu `start-again` thường nhanh hơn khởi động từ trạng thái dừng. Khi phân tích dịch vụ thật, tách hai nhóm thay vì gộp chúng rồi dùng trung bình thấp. Trong ví dụ này, monitor chỉ xác nhận trạng thái tệp nên phép đo không đại diện cho một truy vấn sức khỏe ứng dụng.

## 5. Đọc khai báo tài nguyên đã tạo

Mở `resource.xml` trong thư mục script đã in ra. Ánh xạ các phần như sau:

| Thành phần | Ý nghĩa trong ví dụ |
|---|---|
| `primitive id` | Instance duy nhất cho lần chạy lab |
| `class/provider/type` | Chọn chính xác `ocf:heartbeat:Dummy` |
| `instance_attributes/state` | Tệp trạng thái riêng, không dùng mặc định chung |
| `target-role=Stopped` | Khai báo trạng thái đích dừng, không yêu cầu tự chạy |
| `start/stop interval=0` | Thuộc tính áp dụng cho các lần gọi khi cần |
| `monitor interval=0` | Timeout riêng cho kiểm tra không lặp |
| `monitor interval=10s` | Kiểm tra định kỳ với giới hạn 20 giây |

Fragment này chỉ là tài liệu lab. `xmllint --noout` kiểm tra XML có cấu trúc hợp lệ, **không xác thực schema Pacemaker, khả năng lập lịch hoặc chính sách phục hồi**. Thư mục tạm của một tài khoản trên một VM cũng không phải đường dẫn triển khai cho mọi node.

Nếu về sau làm trên cụm lab được chuẩn bị riêng, dạng lệnh PCS tương ứng có cấu trúc sau. Đây là **mẫu để đọc, không phải lệnh cần chạy** trong bài thực hành cục bộ:

```text
pcs resource create <instance-id> ocf:<provider>:<type> \
  <parameter>=<value> \
  op start interval=0 timeout=<start-timeout> \
  op stop interval=0 timeout=<stop-timeout> \
  op monitor interval=0 timeout=<probe-timeout> \
  op monitor interval=<monitor-interval> timeout=<monitor-timeout> \
  --disabled
```

`--disabled` ngăn tự khởi động sau khi tạo; nó không biến thao tác tạo thành read-only. Không nạp fragment hoặc chạy lệnh tạo lên cụm thật chỉ để kiểm tra cú pháp. [Ubuntu: pcs manual](https://manpages.ubuntu.com/manpages/noble/man8/pcs.8.html).

## 6. Kiểm tra tuân thủ bằng ocf-tester

Bộ thử tự viết ở trên kiểm tra một đường đi cụ thể. `ocf-tester` bổ sung kiểm tra giao diện OCF, metadata và hành vi lặp action. Công cụ này **thực sự gọi agent**, bao gồm start/stop; nó không phải một trình đọc cấu hình vô hại. [Ubuntu: ocf-tester](https://manpages.ubuntu.com/manpages/noble/man8/ocf-tester.8.html), [Mã nguồn ocf-tester](https://github.com/ClusterLabs/resource-agents/blob/main/tools/ocf-tester.in).

Chỉ trên cùng VM lab, thay đường dẫn minh họa bằng đúng thư mục kết quả của mình:

```bash
LAB=/tmp/linux-ra.REPLACE_ME
AGENT=/usr/lib/ocf/resource.d/heartbeat/Dummy

# Kiểm tra lại thư mục và agent trước khi cấp quyền cho bộ thử.
test -d "$LAB" && test -x "$AGENT" || exit 1

# Một số phép thử metadata đổi sang tài khoản nobody, cần quyền root.
# state của bộ thử khác state của lần đo trước.
sudo env OCF_ROOT=/usr/lib/ocf \
  ocf-tester -n lesson-dummy-compliance \
  -o "state=$LAB/compliance.state" "$AGENT" \
  >"$LAB/ocf-tester.log" 2>&1
rc=$?
printf 'ocf-tester rc=%s\n' "$rc"

# Dừng đúng instance giả lập, kể cả khi bộ thử bị lỗi giữa chừng.
sudo env OCF_ROOT=/usr/lib/ocf \
  OCF_RESOURCE_INSTANCE=lesson-dummy-compliance \
  OCF_RESKEY_state="$LAB/compliance.state" \
  timeout --kill-after=2s 20s "$AGENT" stop
```

Đọc log và mã kết thúc, không chỉ tìm một dòng có chữ “success”. Nếu lỗi do thiếu công cụ kiểm tra XML hoặc quyền đổi tài khoản, sửa điều kiện của bộ thử trước khi kết luận agent sai. Một lần `ocf-tester` thành công không chứng minh timeout phù hợp với tải thật hoặc khả năng failover của cụm.

## 7. Chọn timeout từ số liệu, không từ cảm giác

Metadata của Dummy trên Ubuntu 24.04 gợi ý tối thiểu `20s` cho `start`, `stop`, `monitor`. Vì vậy bài lab giữ cả ba ở `20s`, dù thao tác tệp thường nhanh hơn nhiều. Đây là điểm khởi đầu được đối chiếu với metadata, không phải chứng nhận dùng chung cho mọi dịch vụ. [Ubuntu: Dummy supported actions](https://manpages.ubuntu.com/manpages/noble/man7/ocf_heartbeat_Dummy.7.html#supported-actions).

Một cách lập luận thực hành do bài này đề xuất:

```text
T_ứng_viên = max(T_tối_thiểu_metadata, k × T_đỉnh_đã_đo + Δ)
```

Trong đó `k` và `Δ` là độ dư bạn chọn và phải giải thích, không phải công thức chuẩn của Pacemaker. Sau đó còn phải kiểm tra yêu cầu khôi phục, giới hạn các bước con và tải đại diện. Nếu thời gian dừng có thể tăng theo lượng dữ liệu cần xả, phép thử lúc hệ thống rảnh là chưa đủ.

### Bài tự luyện

Đây là **số liệu giả định để tính toán**, không phải kết quả thực thi của script. Giả sử metadata một agent lab yêu cầu tối thiểu 20 giây cho ba action:

| Action | Thời gian đỉnh đã đo dưới tải lab |
|---|---:|
| `start` | 18,1 giây |
| `stop` | 8,4 giây |
| `monitor` | 0,8 giây |

Yêu cầu:

1. Tính timeout ứng viên với `k=2`, `Δ=2 giây`, làm tròn lên bội số 10 giây.
2. Cho biết `monitor interval=10s` có bắt buộc timeout dưới 10 giây không.
3. Nêu hai bằng chứng còn thiếu trước khi mang cấu hình sang dịch vụ sản xuất.

### Tự đối chiếu

- `start`: `max(20; 2 × 18,1 + 2) = 38,2`, làm tròn thành **40s**.
- `stop`: `max(20; 18,8) = 20`, chọn **20s**.
- `monitor`: `max(20; 3,6) = 20`, chọn **20s**.
- Interval 10 giây không tạo yêu cầu timeout phải dưới 10 giây. Cần đánh giá chi phí kiểm tra và thời gian phát hiện trong thực tế, không hứa một thời điểm phát hiện tuyệt đối.
- Còn thiếu, chẳng hạn, phép đo trên dữ liệu/tải đại diện và kiểm thử phục hồi có kiểm soát trong cụm lab. Cần cả xác nhận dịch vụ đã thực sự sẵn sàng sau start và đã giải phóng tài nguyên sau stop.

## 8. Chẩn đoán và hàng rào trước triển khai

| Quan sát | Kiểm tra tiếp | Không nên làm |
|---|---|---|
| `start=0`, monitor ngay sau đó là `7` | Điều kiện sẵn sàng và việc dùng cùng tham số instance | Tăng timeout khi agent đã báo thành công quá sớm |
| `stop=7` nhưng tài nguyên đã dừng | Hợp đồng mã trả về của action stop | Coi `7` là thành công cho mọi action |
| Bộ thử trả `124` | Action nào quá giới hạn, stderr, tải và phụ thuộc | Gán mã này thành trạng thái OCF đã dừng |
| Kiểm tra thường xuyên báo mất trạng thái | Sai provider, đường dẫn `state`, quyền hoặc instance | Dùng chung state để giấu lỗi cấu hình |
| XML hợp lệ nhưng triển khai không được | Schema, metadata, gói trên các node và constraints | Cho rằng `xmllint` đã xác minh toàn bộ cụm |
| Chỉ lỗi lúc máy bận | Đo lại phân bố thời gian và tài nguyên bị nghẽn | Tăng mọi timeout lên nhiều phút không có căn cứ |

Trước khi quản lý dịch vụ thật, cần thêm các bước riêng, nằm ngoài lab một máy:

- Đồng nhất agent, phiên bản gói, quyền và tham số trên mọi node có thể chạy tài nguyên.
- Kiểm tra monitor có đo đúng chức năng cần cung cấp, không chỉ sự tồn tại của tiến trình.
- Có bản cấu hình trước thay đổi, cửa sổ bảo trì, tiêu chí dừng thử và đường quay lui.
- Xác minh constraints, quorum, fencing và chính sách phục hồi phù hợp; không tắt các cơ chế bảo vệ chỉ để hết cảnh báo.
- Không gọi agent bằng tay hoặc dùng `systemctl` tranh quyền khi Pacemaker đang quản lý cùng tài nguyên.
- Sau thay đổi phiên bản agent, dữ liệu hoặc môi trường tải, xem lại bằng chứng thời gian thay vì giữ nguyên một con số vô thời hạn.

**Kết luận:** khai báo tài nguyên đúng không chỉ là chọn đúng tên RA. Cần hợp đồng trạng thái đúng, mã trả về đúng ngữ cảnh, timeout có căn cứ và kết quả kiểm thử có thể đọc lại. Lab Dummy cung cấp cách luyện các kỹ năng đó mà không chạm vào mạng, đĩa dùng chung hoặc dịch vụ đang phục vụ người dùng.

