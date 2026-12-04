# PID, định danh job và theo dõi tác vụ

## 1. Bài toán và mục tiêu học tập

Bạn chạy một lệnh lâu trong terminal, tiếp tục làm việc khác, rồi muốn biết **lệnh còn chạy không**, **nó đã thành công hay thất bại**, và **cách đưa nó trở lại foreground hoặc dừng đúng tiến trình**. Ba câu hỏi tưởng giống nhau nhưng thực ra dùng ba nhóm khái niệm khác nhau: **PID**, **job của shell** và **trạng thái hoàn tất**.

Ví dụ trong Bash:

```bash
sleep 5 &
pid=$!
printf 'Tiến trình nền có PID: %s\n' "$pid"
jobs -l
wait "$pid"
printf 'Mã kết thúc: %s\n' "$?"
```

`sleep 5` chỉ là bài thử an toàn: chờ vài giây rồi kết thúc. `$!` lấy PID của công việc bất đồng bộ vừa khởi động; `jobs -l` hiển thị thông tin mà **shell hiện tại** đang theo dõi; `wait` chờ và nhận **mã kết thúc**. Không thể lấy mã thành công của một tiến trình chỉ bằng cách thấy PID của nó tồn tại.

Bài thuộc chương **Tiến trình và tác vụ** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`, nhằm giúp làm chủ shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát và kiểm soát tiến trình trên Bash/PowerShell khi tự động hóa công việc an toàn, dễ kiểm tra.

Sau bài học, bạn có thể:

1. Phân biệt **PID**, **PPID**, **process group (PGID)**, **session (SID)** và **job ID**.
2. Khởi chạy, liệt kê, tạm dừng, đưa job về foreground/background trên shell tương thích.
3. Dùng `$!`, `jobs`, `ps`, `wait` và các mã thoát đúng mục đích.
4. Theo dõi tiến trình có trách nhiệm, không nhầm “đang tồn tại” với “đang có tiến độ” hoặc “đã hoàn thành thành công”.
5. Hiểu nguy cơ **PID được tái sử dụng**, tiến trình zombie, mất quan hệ cha–con và các giới hạn của PID file.
6. Phân biệt **PowerShell background job ID** với **Windows process ID**, và sử dụng `Get-Job`, `Get-Process`, `Start-Process`, `Wait-Job` theo đúng ngữ cảnh.

## 2. Các định danh: PID, PPID, PGID, SID và job ID

Trên hệ POSIX/Unix, kernel quản lý **tiến trình**; shell quản lý thêm **job** ở mức phiên tương tác.

| Ký hiệu | Chủ thể cấp/quản lý | Ý nghĩa | Phạm vi dùng |
|---|---|---|---|
| **PID** | Hệ điều hành | Process ID: định danh một tiến trình trong không gian PID tương ứng | Liệt kê tiến trình, đợi tiến trình con, gửi tín hiệu |
| **PPID** | Hệ điều hành | Parent Process ID: định danh tiến trình cha | Đọc quan hệ cha–con |
| **PGID** | Hệ điều hành | Process Group ID: nhóm các tiến trình, thường dùng cho job control và tín hiệu | Điều khiển nhóm khi được phép |
| **SID** | Hệ điều hành | Session ID: nhóm một hoặc nhiều process group trong cùng session | Terminal điều khiển, session |
| **Job ID** (`%1`, `%2`...) | Shell hiện tại | Nhãn một job mà shell đang quản lý | `jobs`, `fg`, `bg`, `kill %1` trên shell phù hợp |
| **Exit status** | Tiến trình/shell | Kết quả hoàn tất, thường 0 hoặc khác 0 | `wait`, `$?`, điều kiện trong script |

**PID không phải job ID.** Ví dụ `%1` mang nghĩa “job số 1” của shell hiện tại, **không phải PID 1** của hệ điều hành. Job ID thường được cấp lại khi job kết thúc và có thể mang ý nghĩa khác ở terminal khác. PID cũng có thể được hệ điều hành tái sử dụng sau khi tiến trình kết thúc.

```mermaid
flowchart TD
    T["Terminal / shell đang tương tác"] --> J["Job %1: pipeline"]
    J --> P1["Process A — PID 4201"]
    J --> P2["Process B — PID 4202"]
    P1 --- G["Cùng một process group / PGID"]
    P2 --- G
    T --> J2["Job %2: một lệnh nền"]
    J2 --> P3["Process C — PID 4210"]
```

Các số PID trong sơ đồ chỉ là **ví dụ**, không phải số máy hiện tại. Một job có thể gồm **nhiều tiến trình**, đặc biệt là pipeline. Các tiến trình chung process group có thể được điều khiển theo nhóm bằng tín hiệu, nhưng chi tiết PGID, terminal và job control phụ thuộc shell/OS.

### 2.1. PID chỉ duy nhất trong một không gian định danh và tại một thời điểm

Trên Linux có **PID namespaces** (ví dụ container): cùng một tiến trình có thể có PID khác nhau khi nhìn từ bên trong container và từ host. Trên hệ thống thông thường, một PID được dùng để nhận diện tiến trình **tại thời điểm đang tồn tại**, không phải mã định danh vĩnh viễn của tác vụ. Để theo dõi lâu dài, cần thêm thông tin về thời điểm khởi động, owner, command hoặc định danh của bộ quản lý tác vụ.

### 2.2. Tiến trình không đồng nghĩa “chương trình đang làm việc hữu ích”

Một tiến trình có thể đang chạy trên CPU, ngủ đợi I/O, bị dừng bởi tín hiệu, đợi khóa, hoặc thành zombie sau khi kết thúc. `ps` báo còn một dòng tiến trình **không chứng minh** ứng dụng có tiến độ. Ngược lại, công việc đã hoàn tất có thể bị loại khỏi bảng job của shell nên không thể hỏi `jobs` lại để lấy đầy đủ kết quả.

## 3. Chu trình sống của một tiến trình và các trạng thái quan sát

Một quy trình khởi chạy–theo dõi có thể diễn giải:

```mermaid
flowchart LR
    A["Shell gọi chương trình"] --> B["Tiến trình được tạo"]
    B --> C["Running / Sleeping / Stopped"]
    C -->|"hoàn thành, exit"| D["Đã kết thúc"]
    D --> E["Cha thu trạng thái bằng wait"]
    D --> F["Có thể tạm ở trạng thái zombie"]
    F --> E
    C -->|"tín hiệu kết thúc"| D
```

Những điểm cần phân biệt:

- **Running:** đang chạy hoặc sẵn sàng được CPU chạy; không nhất thiết dùng 100% CPU.
- **Sleeping/Waiting:** chờ timer, mạng, I/O, khóa...; thường là trạng thái bình thường.
- **Stopped:** bị tạm dừng bởi job control/tín hiệu; chưa phải hoàn tất.
- **Zombie:** tiến trình con đã kết thúc nhưng cha chưa thu thông tin kết thúc; không còn thực thi code ứng dụng, dù PID có thể vẫn xuất hiện trong bảng tiến trình.
- **Orphan:** tiến trình mất cha ban đầu và được nhận bởi tiến trình quản lý phù hợp; không có nghĩa tự động bị dừng.

**Trạng thái runtime** và **exit status** là hai khái niệm khác nhau. Exit status chỉ có nghĩa khi tiến trình đã hoàn tất và được lấy qua cơ chế phù hợp; từ một bản chụp `ps` thông thường không thể suy ra chương trình cuối cùng có trả mã 0 hay không.

## 4. Xem PID của shell và tiến trình con trong POSIX sh/Bash

Trong shell POSIX:

```sh
printf 'PID shell hiện tại: %s\n' "$$"
printf 'PID cha theo thông tin shell (nếu có): %s\n' "${PPID:-khong-co}"
```

`$$` là một tham số đặc biệt cho PID của shell theo quy tắc shell. `PPID` là biến thường gặp trong Bash và một số shell nhưng **không phải biến phổ quát trong mọi môi trường POSIX sh**; cách trích xuất PPID cần được giới hạn theo shell cụ thể.

Trên Bash, có thêm `BASHPID`:

```bash
printf 'Bên ngoài: $$=%s; BASHPID=%s\n' "$$" "$BASHPID"
(
    printf 'Trong subshell: $$=%s; BASHPID=%s\n' "$$" "$BASHPID"
)
```

Trong Bash, `$$` có thể vẫn bằng PID shell ban đầu bên trong subshell, còn `BASHPID` phản ánh PID của tiến trình Bash đang thực thi **tại vị trí đó**. Không dùng `$$` như “PID của mọi đoạn Bash hiện tại” khi có subshell/pipeline.

### 4.1. `$!` là PID công việc nền được khởi chạy gần nhất

```sh
sleep 2 &
child_pid=$!

printf 'PID sleep: %s\n' "$child_pid"
wait "$child_pid"
child_status=$?
printf 'Mã kết thúc: %s\n' "$child_status"
```

Với một lệnh đơn bất đồng bộ, `$!` thường là PID của tiến trình vừa khởi chạy. Trên một pipeline chạy nền, quy tắc PID của `$!` và những tiến trình thuộc job phức tạp hơn; **đừng suy rằng `$!` liệt kê đủ mọi PID của một pipeline**.

Lưu PID **ngay sau dấu `&`** trước khi khởi chạy một công việc nền khác; tương tự, lưu mã `$?` **ngay sau `wait` nếu cần chẩn đoán**. `$!` không giúp bạn nhận một PID có thể tra cứu mãi sau khi shell đã quên job.

## 5. Job control trên terminal: `jobs`, `fg`, `bg`

Các thao tác job control thường được thực hiện trong **shell tương tác có bật job control** (ví dụ Bash tương tác thông thường). Chúng không phải API điều phối đa máy hay cơ chế quản lý dịch vụ lâu dài.

Một phiên thử nghiệm an toàn trong terminal Bash:

```bash
sleep 60 &
jobs
jobs -l
```

Kết quả minh họa (các số sẽ khác trên máy thực):

```text
[1]+  Running                 sleep 60 &
[1]+  4201 Running            sleep 60 &
```

Trong Bash:

| Cú pháp | Mục đích | Điều kiện |
|---|---|---|
| `jobs` | Liệt kê job mà **shell hiện tại** quản lý | Phải chạy trong chính shell đó |
| `jobs -l` | Hiển thị thêm thông tin PID | Phù hợp Bash/job control |
| `jobs -p` | In PID/process-group leader liên quan các job | Không phải danh sách đầy đủ PID của mọi pipeline |
| `fg %1` | Đưa job 1 về foreground | Job còn tồn tại trong shell và job control khả dụng |
| `bg %1` | Tiếp tục job 1 ở background nếu bị dừng | Job đang ở trạng thái stopped |
| `%+` / `%-` | Job hiện hành / job trước đó | Ký pháp job spec của shell tương thích |

**Thử foreground:** gõ `fg %1` với job `sleep 60`, sau đó nhấn **Ctrl+C** nếu muốn ngắt bài thử. **Thử stop:** chạy `sleep 60` ở foreground rồi nhấn **Ctrl+Z**; dùng `jobs` để xem trạng thái `Stopped`, sau đó `bg %1` để tiếp tục ở nền hoặc `fg %1` để quay lại foreground.

Các tín hiệu Ctrl+C và Ctrl+Z được terminal/job control chuyển cho **foreground process group** khi môi trường hỗ trợ; chúng không giống việc một script chủ động gửi tín hiệu cho một PID cụ thể.

### 5.1. Job ID gắn với shell hiện tại, không phải ID toàn hệ thống

Nếu mở hai terminal Bash, cả hai có thể đồng thời có `%1`, nhưng đó là **hai job khác nhau**. Job number có thể được tái cấp sau khi job kết thúc. Lệnh `jobs` của một shell mới không liệt kê những công việc được khởi chạy bằng shell cũ, kể cả khi chúng còn tồn tại ở mức hệ điều hành.

Trong script phi tương tác, job control thường **không bật mặc định**. Bash vẫn có thể ghi nhận các công việc chạy nền và `wait` đối với chúng, nhưng **không giả định `fg`/`bg` hoạt động** như trong terminal tương tác.

### 5.2. Đừng coi ký hiệu `%1` là PID

```bash
# Trong terminal Bash có job số 1:
jobs -l
fg %1
```

`%1` là *jobspec*, do Bash phân giải trong shell hiện tại. Trong một số lệnh builtin shell như `kill`, jobspec có thể được chấp nhận; nhưng một chương trình native nhận đối số PID thường **không hiểu** `%1`. Hãy tra cứu PID thực qua `jobs -l` / `ps` khi cần giao tiếp với OS hoặc chương trình khác.

## 6. Đợi đúng tiến trình con và nhận exit status bằng `wait`

Khởi chạy với `&` và đọc `$!` chỉ xác nhận việc **shell đã bắt đầu công việc bất đồng bộ**, không có nghĩa lệnh con chạy xong thành công. Mã thoát của danh sách bất đồng bộ tại thời điểm khởi chạy thường là 0; muốn biết kết quả sau cùng, phải `wait`:

```sh
( sleep 1; exit 7 ) &
started=$?
pid=$!

printf 'PID=%s; mã thao tác khởi chạy=%s\n' "$pid" "$started"

wait "$pid"
finished=$?
printf 'Mã hoàn tất=%s\n' "$finished"
```

Đầu ra `finished` trong ví dụ là **7**. `started` thường là 0 và không phải mã cuối. Đừng chỉ đọc `$?` ngay sau khi khởi chạy `sleep 1 &` để kết luận rằng tác vụ nền đã thành công; phải đợi kết quả cuối bằng `wait`.

**Phạm vi `wait`:** shell có thể thu trạng thái những công việc con bất đồng bộ mà **chính nó** quản lý. Nó không phải tiện ích theo dõi kết quả tùy ý của một PID do terminal, daemon hoặc tiến trình khác tạo ra. Với PID không phải child/job đã biết, `wait PID` thường không thể cung cấp exit status và có thể trả 127 theo quy tắc shell.

### 6.1. Đợi nhiều child và giữ trạng thái riêng

Ví dụ chạy trong Bash (không cần công cụ tạo tải nặng):

```bash
#!/usr/bin/env bash

( sleep 1; exit 0 ) &
p1=$!

( sleep 2; exit 3 ) &
p2=$!

failed=0
for pid in "$p1" "$p2"; do
    if wait "$pid"; then
        printf 'Child %s: thành công\n' "$pid"
    else
        rc=$?
        printf 'Child %s: mã lỗi %s\n' "$pid" "$rc" >&2
        failed=1
    fi
done

exit "$failed"
```

Script đợi **cả hai PID**, báo cụ thể tiến trình nào trả mã 3 rồi thoát với mã tổng **1**. Nếu cần bảo toàn mã lỗi thật của từng child thay vì chỉ trạng thái tổng, lưu vào mảng hay log riêng kèm PID.

Khi bật `set -e`, lệnh `wait` thất bại mà không nằm trong ngữ cảnh điều kiện có thể khiến script dừng **trước khi** đợi child khác. Mẫu `if wait "$pid"; then ... else ... fi` tránh tình huống đó và cho phép thu mã lỗi.

### 6.2. Bash `wait -n` và `wait -p` (không phải POSIX sh)

Trong Bash hiện đại, `wait -n` đợi **một** công việc con hoàn tất tiếp theo thay vì một PID cụ thể; `wait -p VAR` ở các phiên bản hỗ trợ có thể ghi định danh công việc đã hoàn tất. Đây là tính năng hữu ích cho “worker pool”, nhưng không thuộc POSIX sh phổ quát.

```bash
#!/usr/bin/env bash

sleep 1 &
p1=$!
sleep 2 &
p2=$!

if wait -n "$p1" "$p2"; then
    printf 'Có ít nhất một child đã hoàn tất thành công\n'
else
    rc=$?
    printf 'Một child trả mã %s hoặc không thể wait\n' "$rc" >&2
fi

# Trong ứng dụng thật, tiếp tục thu trạng thái child còn lại
# bằng chiến lược theo dõi PID phù hợp phiên bản Bash.
```

Ví dụ minh họa **ý nghĩa** `wait -n`, chưa phải chương trình thu đầy đủ mã của mọi child: PID nào đã được `wait -n` thu cần được theo dõi để không đợi nhầm hoặc mất trạng thái. Với code cần di động, dùng `wait "$p1"`, `wait "$p2"` hoặc framework điều phối tác vụ có hợp đồng rõ.

### 6.3. Vì sao `wait` sau khi shell đã mất job không cứu được?

Job ID và bảng trạng thái kết thúc do shell giữ có tuổi thọ giới hạn. Nếu công việc được khởi chạy từ một shell đã thoát, hoặc chuyển sang một shell khác để hỏi `wait`, shell mới **không phải cha quản lý công việc** nên không thể truy xuất exit status lịch sử chỉ từ con số PID. Với tác vụ cần theo dõi sau khi đăng xuất, phải dùng **bộ quản lý tác vụ** hoặc thiết kế output/trạng thái bền vững riêng.

## 7. Một pipeline có thể là một job nhưng có nhiều PID

Xét trong Bash:

```bash
printf 'a\nb\n' | sort | wc -l
```

Đây là một pipeline gồm nhiều thành phần, có thể được tổ chức thành **một job** khi shell bật job control. Kernel có thể chạy mỗi external command trong một tiến trình, nhưng không nên mặc định mỗi thành phần luôn có một PID quan sát được như nhau: builtin, hàm, tối ưu hóa shell và cấu hình `lastpipe` có thể ảnh hưởng.

Một ví dụ cho pipeline nền có thời gian đủ để quan sát:

```bash
sleep 20 | cat &
last_pid=$!
jobs -l
printf 'PID được lưu từ $!: %s\n' "$last_pid"
```

Trong shell tương tác, `jobs -l` có thể cho thấy **nhiều PID cùng thuộc một job**. Giá trị `$!` là thông tin để shell theo dõi công việc bất đồng bộ, nhưng **không phải danh sách đủ PID** và không tự cho bạn PGID chính xác của mọi kiểu pipeline.

Để thu kết quả pipeline sau khi hoàn tất:

```bash
(
    set -o pipefail
    false | true
    rc=$?
    printf 'Pipeline có pipefail trả: %s\n' "$rc"
)
```

Trên Bash mặc định, pipeline lấy exit status của phần tử **cuối cùng**; khi bật `pipefail`, trạng thái là mã khác 0 của phần tử thất bại ngoài cùng bên phải, hoặc 0 nếu tất cả thành công. Trạng thái **của toàn job/pipeline** không đồng nghĩa tự động có mã của từng tiến trình.

Bash còn có `PIPESTATUS` lưu các mã của phần tử pipeline cuối vừa thực thi:

```bash
false | true | false
codes=( "${PIPESTATUS[@]}" )
printf 'Trạng thái các phần tử: %s\n' "${codes[*]}"
```

Kết quả thường là `1 0 1`. Phải sao chép `PIPESTATUS` **ngay sau pipeline**: lệnh log tiếp theo có thể ghi đè thông tin. `PIPESTATUS` là Bash-specific, không có trong POSIX sh thuần.

**Đừng nhầm:** `jobs` cho biết trạng thái job ở mức shell (Running/Stopped/Done), còn `PIPESTATUS` cho biết mã của các phần tử pipeline hoàn tất gần nhất. Hai nguồn thông tin trả lời **hai câu hỏi khác nhau**.

## 8. Quan sát tiến trình của hệ điều hành bằng `ps` và công cụ bổ trợ

`jobs` trả danh sách thuộc **shell hiện tại**. Để quan sát tiến trình ngoài shell hoặc xem cha–con, dùng công cụ của hệ điều hành. Trên Linux với `procps`:

```bash
sleep 30 &
pid=$!

ps -o pid,ppid,pgid,sid,stat,etime,args -p "$pid"
wait "$pid"
```

Giải thích các cột thường có:

| Trường | Ý nghĩa |
|---|---|
| `PID` | Process ID |
| `PPID` | PID của tiến trình cha |
| `PGID` | Process group ID |
| `SID` | Session ID |
| `STAT` | Trạng thái tiến trình, có thể có các ký tự bổ sung |
| `ETIME` | Thời gian đã trôi qua kể từ khi tạo tiến trình |
| `ARGS` | Dòng lệnh/argv theo cách công cụ và kernel cho phép nhìn thấy |

Ví dụ cột `STAT` thường có `R` (running/runnable), `S` (sleeping), `D` (uninterruptible sleep, thường liên quan I/O), `T` (stopped), `Z` (zombie). **Định nghĩa và ký hiệu chi tiết là tùy hệ điều hành và bản `ps`.**

Thêm các công cụ có thể hữu ích trên Linux:

```bash
# Quan sát tất cả tiến trình theo định dạng của hệ thống.
ps -ef

# Tìm tiến trình theo tên và xem dòng lệnh (cần gói procps phù hợp).
pgrep -af 'sleep'

# Theo dõi CPU/bộ nhớ của một PID (nếu có top phù hợp).
top -p 12345

# Quan sát cây tiến trình (nếu cài pstree).
pstree -p
```

PID `12345` chỉ là placeholder, **không** phải tiến trình được khuyến nghị can thiệp. Các công cụ `pgrep`, `top`, `pstree` không bảo đảm có trên mọi Unix, và tùy chọn có thể khác trên macOS/BSD.

### 8.1. PID và thời gian chạy không thể hiện chính xác tiến độ nghiệp vụ

Nếu `ps` thấy `sleep` ở trạng thái `S`, điều đó là bình thường: tiến trình đang chờ timer. Nếu một chương trình xử lý dữ liệu có PID còn tồn tại và `ETIME` tăng, bạn chỉ biết nó **chưa biến mất khỏi bảng tiến trình**, không biết đã xử lý bao nhiêu bản ghi.

Với tác vụ cần đo tiến độ, ứng dụng nên phát **progress có cấu trúc** ra stderr/log hoặc cung cấp endpoint/metric, thay vì cố suy khối lượng công việc còn lại từ PID, CPU% hoặc trạng thái `Running`.

### 8.2. PID của pipeline và tiến trình con có thể thay đổi

Một chương trình có thể `fork`/`exec` tạo nhiều child, rồi child tiếp tục tạo grandchild. PID được lưu từ `$!` thường chỉ định danh **công việc trực tiếp** theo cách shell khởi chạy, không tự bao trùm mọi descendant. Việc tiến trình cha thoát sớm cũng không chứng minh tất cả grandchild đều đã thoát; đó là lý do quản lý dịch vụ/tác vụ phức tạp thường cần **process group, cgroup, container hoặc job object** thay vì chỉ một PID.

## 9. Kiểm tra còn sống: `kill -0` có nghĩa gì?

Trên POSIX, gửi tín hiệu số **0** không thực sự gửi tín hiệu tiêu diệt; nó được dùng để kiểm tra xem PID tồn tại và người gọi **có quyền gửi tín hiệu** theo ngữ cảnh hay không:

```sh
sleep 3 &
pid=$!

if kill -0 "$pid" 2>/dev/null; then
    printf 'PID %s hiện có thể được kiểm tra/gửi tín hiệu\n' "$pid"
else
    printf 'Không quan sát được PID %s hoặc thiếu quyền\n' "$pid" >&2
fi

wait "$pid"
```

**Giới hạn quan trọng:**

1. `kill -0` thành công **không nói tiến trình đang làm việc**: có thể đang ngủ, stopped, hoặc còn tồn tại dưới dạng zombie.
2. `kill -0` thất bại không luôn có nghĩa “không có tiến trình”: có thể do **thiếu quyền**, PID namespace hoặc tình trạng đã thay đổi giữa các thao tác.
3. PID có thể được **tái sử dụng**: phép kiểm tra thành công ở thời điểm sau có thể đang trỏ đến **một tiến trình khác**.
4. Kiểm tra `kill -0` rồi mới thực hiện thao tác khác là một dạng **TOCTOU**; đối với tiến trình nhạy cảm cần dùng cơ chế kernel/process handle hoặc bộ quản lý task có liên kết định danh mạnh hơn.

**Không sử dụng `kill -0` làm phương thức thay thế `wait`** để xác định tác vụ hoàn thành thành công hay thất bại. Nếu là child của script và cần exit status, `wait` có mục đích phù hợp hơn.

## 10. Gửi tín hiệu có kiểm soát: stop, resume và terminate

Trên hệ Unix, một chương trình có thể nhận tín hiệu do terminal hoặc tiến trình khác gửi:

| Tín hiệu | Cách hiểu cơ bản | Đặc điểm |
|---|---|---|
| `SIGINT` | Yêu cầu ngắt, thường do Ctrl+C ở foreground | Nhiều chương trình có thể bắt/xử lý |
| `SIGTERM` | Yêu cầu kết thúc có trật tự | Có thể bắt để dọn dẹp |
| `SIGKILL` | Bắt buộc kernel kết thúc tiến trình | Không thể bắt hoặc bỏ qua |
| `SIGSTOP` | Bắt buộc tạm dừng | Không thể bắt hoặc bỏ qua |
| `SIGCONT` | Tiếp tục tiến trình bị dừng | Khôi phục thực thi |
| `SIGHUP` | Liên quan ngắt session/terminal; có ứng dụng dùng để reload | Hành vi tùy ứng dụng |

Chỉ thử trên tiến trình do **chính shell hiện tại vừa khởi chạy**:

```sh
sleep 30 &
pid=$!

kill -STOP "$pid"
kill -CONT "$pid"
kill -TERM "$pid"

wait "$pid"
code=$?
printf 'Mã sau khi sleep kết thúc: %s\n' "$code"
```

Sau SIGTERM, mã thường khác 0; giá trị cụ thể tùy shell/OS và cách ứng dụng xử lý tín hiệu. Không dùng 143 (thường gặp khi bị SIGTERM trên Linux/Bash) như giá trị phổ quát. Với tác vụ thật, **ưu tiên cơ chế dừng chuẩn/SIGTERM trước SIGKILL**: SIGKILL không cho process chạy cleanup/trap, nên tài nguyên và dữ liệu có thể dang dở.

### 10.1. Tín hiệu cho process group khác tín hiệu cho một PID

Khi nhấn **Ctrl+C**, terminal thông thường gửi SIGINT tới **foreground process group**. Ngược lại, `kill -TERM "$pid"` gửi tín hiệu tới một tiến trình được chỉ định, không tự gửi đến mọi descendant. Các công cụ có thể cho phép nhắm **cả process group** thông qua PGID và cú pháp đặc biệt, nhưng chọn nhầm PGID có thể ảnh hưởng nhiều tiến trình.

**Không thử lệnh gửi tín hiệu cho cả nhóm trên máy dùng chung hoặc production.** Với container, service, job phức tạp, dùng service manager/cgroup/job object thay vì tự ghép PID. Một job bị **Stopped** do Ctrl+Z vẫn còn sống, có thể giữ lock, và không tiếp tục tiến độ cho đến khi nhận SIGCONT hoặc được đưa về foreground/background.

## 11. PID file và nguy cơ PID được tái sử dụng

Một số chương trình ghi PID để tiến trình khác tìm lại:

```sh
# Chỉ chạy trong thư mục thử nghiệm được kiểm soát.
sleep 10 &
pid=$!
printf '%s\n' "$pid" > './demo.pid'
wait "$pid"
```

Tệp `demo.pid` chỉ lưu **một con số**; nó **không** tạo lock, không bảo đảm chỉ một instance, không có exit status và không tự dọn stale PID file.

Những tình huống sai:

1. Process đã kết thúc nhưng PID file chưa xóa.
2. Kernel cấp lại PID cho một process **khác**, nên lệnh `kill` nhắm nhầm.
3. Hai instance cùng ghi một PID file, làm mất thông tin instance đầu.
4. File bị sửa bởi người dùng không tin cậy hoặc đọc trong PID namespace khác.
5. Chương trình fork thành daemon, khiến PID wrapper từ `$!` khác PID process chính.

**Đừng đọc PID file không tin cậy rồi gọi `kill -KILL`.** Với quản lý tiến trình đáng tin cậy, cần kết hợp định danh tác vụ, quyền sở hữu, thời điểm bắt đầu, lock/lease hoặc một process handle ổn định (ví dụ cơ chế pidfd trên Linux khi chương trình hỗ trợ).

### 11.1. Kiểm tra xong rồi hành động có thể đã quá muộn

Quy trình “đọc PID → `kill -0` → `kill -TERM`” có **khoảng đua (TOCTOU)**. Process có thể tự thoát, PID được dùng lại, hoặc quyền thay đổi trước lời gọi thứ ba. Kiểm tra `ps` nhiều lần không biến một PID số thành handle chống tái sử dụng.

Muốn kiểm tra kết quả sau khi terminal cũ đã thoát, cần log trạng thái/timestamp hoặc bộ điều phối có **bản ghi hoàn thành**; PID file không thay thế được cơ chế lưu kết quả.

## 12. Sau khi đóng terminal: `nohup`, `disown` và service manager

Chạy với `&` **không** bảo đảm tác vụ còn sống sau khi đăng xuất. Session kết thúc có thể gây SIGHUP, đóng descriptor, hoặc shell/session manager chủ động dừng job.

Trên hệ có `nohup`, ví dụ trong thư mục demo:

```sh
nohup sleep 10 > './sleep-demo.log' 2>&1 < /dev/null &
pid=$!
printf 'PID demo: %s\n' "$pid"
```

`nohup` thường giúp bỏ qua SIGHUP. Ví dụ chủ động chuyển stdin/stdout/stderr khỏi terminal. **Nó không tự cung cấp restart, health check, job history hay bảo đảm sống qua reboot.**

Trong Bash tương tác, `disown` có thể gỡ job khỏi bảng jobs; `disown -h` đánh dấu job không nhận HUP do shell phát theo trường hợp shell hỗ trợ. Đây là Bash-specific, không phải POSIX sh phổ quát. Sau khi `disown`, không nên giả định shell vẫn `jobs`/`wait` được như trước.

| Nhu cầu | Cơ chế phù hợp hơn |
|---|---|
| Chạy vài tác vụ nền và đợi trong script | `&`, `$!`, `wait` |
| Đưa job từ terminal ra nền/quay về trước | `jobs`, `bg`, `fg` |
| Lệnh demo cần sống sau khi terminal đóng | `nohup` hoặc session phù hợp |
| Dịch vụ cần tự restart và theo dõi health | `systemd` hoặc service manager |
| Tác vụ theo lịch | `cron`, systemd timer, Windows Task Scheduler |
| CI hay tác vụ trên nhiều node | CI scheduler, container/job queue |

Các cơ chế không tương đương: quyền chạy, biến môi trường, logging, PID namespace và mô hình báo lỗi khác nhau. Không dùng shell job control như giải pháp quản lý daemon production.

## 13. Mẫu Bash theo dõi tác vụ với nhãn logic và mã thoát

Một chương trình có thể tự đặt **nhãn nghiệp vụ** cho từng công việc, riêng biệt với PID và job ID:

```bash
#!/usr/bin/env bash

# Không dùng set -e để chủ động thu kết quả của cả hai child.
labels=( 'extract' 'transform' )
pids=()

( sleep 1; exit 0 ) &
pids+=( "$!" )

( sleep 2; exit 4 ) &
pids+=( "$!" )

failed=0
for i in "${!pids[@]}"; do
    pid="${pids[i]}"
    label="${labels[i]}"

    if wait "$pid"; then
        printf 'OK job=%s pid=%s\n' "$label" "$pid"
    else
        rc=$?
        printf 'FAIL job=%s pid=%s code=%s\n' "$label" "$pid" "$rc" >&2
        failed=1
    fi
done

if (( failed != 0 )); then
    printf 'Có ít nhất một công việc thất bại\n' >&2
    exit 1
fi
printf 'Tất cả công việc hoàn thành\n'
```

Script sẽ đợi cả hai child, in `FAIL` cho label `transform` cùng mã 4 rồi trả mã tổng 1. Nhãn `extract` và `transform` là **ID logic**, không phải `%1`/`%2` của Bash hay PID kernel. Việc ánh xạ label → PID → exit status giúp log dễ đọc và không phụ thuộc PID tái cấp khi chạy lại.

Mẫu này dùng `wait` theo thứ tự khai báo, nên nếu child đầu chạy lâu, log có thể xuất hiện muộn dù child sau đã lỗi; với hệ lớn nên có chính sách timeout, hủy, tiến độ và ghi log theo thời điểm hoàn tất.

### 13.1. Timeout không phải một tính chất của PID

Trên Linux có GNU `timeout`:

```bash
timeout 5s sleep 20
rc=$?
printf 'Mã timeout/sleep: %s\n' "$rc"
```

GNU `timeout` thường trả **124** khi hết thời gian theo cấu hình mặc định; các tùy chọn như `--preserve-status` có thể thay đổi ý nghĩa mã. Một chương trình con cũng có thể tự trả 124. `timeout` không phải tiện ích POSIX sh phổ quát và có thể vắng trên một số Unix/Windows.

Với workload thật, timeout còn liên quan việc hủy toàn bộ process tree, thời gian graceful shutdown, dữ liệu ghi dở và cơ chế rollback. Không dùng vòng lặp `kill -0` vô hạn để thay bộ quản lý tiến trình đúng.

## 14. PowerShell trên Windows: Process ID khác Job ID

PowerShell có **process** của hệ điều hành và **background job** do PowerShell quản lý. Hai loại đối tượng có thể đều mang thuộc tính `Id`, nhưng **định danh không thể dùng thay nhau**.

| Đối tượng/lệnh PowerShell | Loại định danh | Ý nghĩa |
|---|---|---|
| `$PID` | OS PID | PID của tiến trình đang chạy phiên PowerShell |
| `Get-Process` | `Process.Id` | Process ID của Windows |
| `Start-Process -PassThru` | `Process.Id` | PID native process vừa được khởi chạy |
| `Start-Job` | `Job.Id` | ID của **PowerShell job** trong phiên |
| `Get-Job` | `Id`, `InstanceId` | ID job trong phiên và GUID instance |
| `Get-CimInstance Win32_Process` | `ProcessId`, `ParentProcessId` | PID/PPID hệ thống |

Trong PowerShell:

```powershell
"PID phiên PowerShell: $PID"
Get-Process -Id $PID | Select-Object Id, ProcessName, StartTime
```

`$PID` là biến tự động của PowerShell, không phải `$$` của Bash. Thuộc tính `StartTime` có thể yêu cầu quyền và không khả dụng với mọi process.

### 14.1. Theo dõi native process qua `Start-Process -PassThru`

Ví dụ chỉ để tạo một tiến trình Windows `cmd.exe` trả mã 7:

```powershell
$proc = Start-Process -FilePath 'cmd.exe' -ArgumentList '/d', '/c', 'exit /b 7' -PassThru -Wait
"PID native: $($proc.Id)"
"Mã hoàn tất: $($proc.ExitCode)"
```

`-PassThru` trả một `System.Diagnostics.Process` object; `-Wait` chờ hoàn thành; `ExitCode` là **mã thoát native**, ở đây là 7. Một process đã thoát có thể không còn hiển thị qua `Get-Process -Id`, nên không thể lấy mã lịch sử chỉ bằng việc tra PID sau khi process biến mất.

Nếu muốn chạy trước rồi chờ sau:

```powershell
$proc = Start-Process -FilePath 'cmd.exe' -ArgumentList '/d', '/c', 'ping -n 3 127.0.0.1 >nul' -PassThru
"Đã chạy PID $($proc.Id)"
$proc.WaitForExit()
"ExitCode: $($proc.ExitCode)"
```

Ở đây `WaitForExit()` đợi process object được trả về. `Wait-Process -Id` cũng có thể đợi một PID, nhưng nó **không tự trả về mã thoát native**; nếu đã có process object còn hợp lệ, đọc `ExitCode` sau khi hoàn thành.

**Khác biệt quan trọng:** `$LASTEXITCODE` là mã của native command gọi **trực tiếp** trong phiên PowerShell theo quy tắc biến tự động; không tự coi nó là mã của process khởi chạy bằng cmdlet `Start-Process`. Với `Start-Process -PassThru`, dùng `$proc.ExitCode` sau khi chờ.

### 14.2. Kiểm tra một PID đang tồn tại

```powershell
$targetPid = 12345  # PID minh họa, không phải yêu cầu dừng.
$proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue

if ($null -eq $proc) {
    'Không nhìn thấy PID, có thể đã thoát hoặc thiếu quyền.'
} else {
    $proc | Select-Object Id, ProcessName, CPU, StartTime
}
```

Thuộc tính `CPU` là **tổng CPU time** trên `Get-Process`, không phải phần trăm CPU tức thời. `StartTime` và một số thông tin có thể bị giới hạn quyền. Tương tự Linux, PID Windows cũng có thể được **tái sử dụng**; tra một số PID ở thời điểm khác không bảo đảm vẫn là cùng task.

### 14.3. Đọc quan hệ cha–con trên Windows

```powershell
Get-CimInstance -ClassName Win32_Process |
    Select-Object ProcessId, ParentProcessId, Name, CommandLine
```

Quyền truy cập có thể hạn chế kết quả; `CommandLine` có thể chứa đối số nhạy cảm như token hoặc mật khẩu, nên không tự ghi hoặc công bố toàn bộ. PPID là thông tin quan hệ tạo tiến trình ở một thời điểm, không chứng minh process cha hiện vẫn còn tồn tại.

### 14.4. `Wait-Process` và timeout

```powershell
$proc = Start-Process -FilePath 'cmd.exe' -ArgumentList '/d', '/c', 'ping -n 3 127.0.0.1 >nul' -PassThru
try {
    Wait-Process -Id $proc.Id -Timeout 10 -ErrorAction Stop
    "Đã kết thúc: ExitCode=$($proc.ExitCode)"
}
catch {
    Write-Warning "Không đợi được: $($_.Exception.Message)"
}
```

Nếu hết thời gian, lỗi `Wait-Process` **không có nghĩa process đã bị dừng**; nó có thể còn chạy. Muốn hủy cần thiết kế nhánh dừng rõ ràng, xác minh đúng process/handle và quyền. `Stop-Process` có thể dừng một process nhưng không tự bảo đảm graceful cleanup hay dừng toàn bộ cây con.

## 15. PowerShell `Start-Job`: ID job không phải PID Windows

PowerShell có background job cho script block và các tác vụ bất đồng bộ. Các cmdlet phổ biến gồm `Start-Job`, `Get-Job`, `Wait-Job`, `Receive-Job`, `Stop-Job` và `Remove-Job`.

```powershell
$job = Start-Job -Name 'demo-sleep' -ScriptBlock {
    Start-Sleep -Seconds 2
    'RESULT: completed'
}

"Job ID: $($job.Id)"
"Job InstanceId: $($job.InstanceId)"
Get-Job -Id $job.Id | Select-Object Id, Name, State, HasMoreData

$null = Wait-Job -Job $job
Get-Job -Id $job.Id | Select-Object Id, State, HasMoreData
Receive-Job -Job $job
Remove-Job -Job $job
```

`Job.Id` là **ID của PowerShell job** theo phạm vi session/job repository; `InstanceId` là GUID của job instance. Chúng **không phải** PID hệ điều hành. Không đưa `$job.Id` vào `Stop-Process -Id` hoặc `taskkill /PID`: có thể dừng nhầm một process Windows hoàn toàn không liên quan.

### 15.1. Theo dõi trạng thái PowerShell Job

| `State` thường gặp | Ý nghĩa |
|---|---|
| `NotStarted` | Chưa bắt đầu |
| `Running` | Đang chạy |
| `Completed` | Đã hoàn tất theo runtime job |
| `Failed` | Job báo thất bại |
| `Stopped` | Bị dừng/hủy |
| `Blocked`, `Disconnected`, `Suspended` | Có thể xuất hiện với loại job/remote job hỗ trợ |

`Completed` **không đủ** để khẳng định mọi công việc nghiệp vụ đúng: script block có thể phát non-terminating error rồi đi tiếp hoặc tạo output không hợp lệ. Cần kiểm tra `State`, error stream, dữ liệu nhận được và hậu điều kiện.

### 15.2. `Wait-Job`, `Receive-Job` và dọn job

`Wait-Job` đợi job hoàn thành, nhưng **không tự chuyển dữ liệu nghiệp vụ** về pipeline của caller. `Receive-Job` lấy dữ liệu/errors mà job đã lưu. Thông thường, đọc kết quả có thể **tiêu thụ** dữ liệu đó; `Receive-Job -Keep` giữ lại để nhận tiếp, nhưng nhiều lần đọc có thể khiến caller xử lý **trùng** output.

```powershell
$job = Start-Job -Name 'config-check' -ScriptBlock {
    if (Test-Path -LiteralPath '.\config.txt') {
        'CONFIG_OK'
    } else {
        throw 'Thiếu config.txt'
    }
}

$null = Wait-Job -Job $job
if ($job.State -ne 'Completed') {
    Receive-Job -Job $job -ErrorAction Continue
    Write-Warning "Job ở trạng thái $($job.State)"
} else {
    Receive-Job -Job $job
}
Remove-Job -Job $job
```

Đường dẫn tương đối `.\config.txt` trong job được hiểu theo **môi trường chạy job**, không mặc định giống caller hay remote session. Khi phụ thuộc tệp cụ thể, truyền **đường dẫn tuyệt đối** và cấu hình/đối số qua API job phù hợp thay vì dựa vào thư mục làm việc hay biến không được truyền.

### 15.3. `Stop-Job` khác `Stop-Process`

```powershell
$job = Start-Job -ScriptBlock { Start-Sleep -Seconds 30 }
Stop-Job -Job $job
Get-Job -Id $job.Id | Select-Object Id, State
Remove-Job -Job $job
```

`Stop-Job` dừng đối tượng **PowerShell job** theo loại job/provider. `Stop-Process` dừng một **native process**. Job có thể tạo tiến trình con; hủy job không tự bảo đảm mọi descendant được kết thúc đúng theo yêu cầu nghiệp vụ.

Windows PowerShell 5.1 và PowerShell 7 đều có nhóm cmdlet job cơ bản, nhưng khả năng khác nhau theo môi trường/loại job. Trong PowerShell, dấu `&` đứng **trước** đường dẫn là *call operator*; PowerShell 6+ còn có cú pháp `&` **cuối** pipeline/statement để chạy background job trong ngữ cảnh thích hợp. Đừng nhầm cả hai với `&` của POSIX sh hoặc CMD.

Một PowerShell job ID **không mặc định bền vững qua phiên, máy hay reboot**. Với nhu cầu theo dõi lâu dài, dùng task scheduler/queue hoặc loại job có lưu trạng thái thực sự; GUID `InstanceId` không tự biến job thường thành lịch sử công việc lưu bền vững.

## 16. CMD và Windows Job Objects: thuật ngữ giống nhau nhưng khác cơ chế

Command Prompt không có bộ builtin `jobs`, `fg`, `bg` tương đương Bash. Trên Windows, dùng `tasklist` để liệt kê PID và `taskkill` để yêu cầu dừng process:

```bat
tasklist
tasklist /FI "PID eq 12345"
```

PID `12345` chỉ là **placeholder**. Kết quả `tasklist` thay đổi theo ngôn ngữ hệ thống, bản Windows và quyền, nên tránh xây parser quan trọng dựa vào đúng một định dạng hiển thị.

Để dừng một PID **đã xác minh thuộc đúng tác vụ do mình quản lý**, CMD có cú pháp:

```bat
rem Minh họa cú pháp, KHÔNG chạy trên PID chưa xác minh.
taskkill /PID 12345
```

Tùy chọn `/F` yêu cầu cưỡng bức dừng; `/T` nhắm các tiến trình con theo cách công cụ triển khai. Cả hai có nguy cơ làm mất dữ liệu đang xử lý. Không dùng `taskkill /F /T` để “dọn hết” khi chưa xác định rõ PID gốc và phạm vi tác động.

### 16.1. `start` và `start /wait` không tạo Bash job ID

Trong CMD:

```bat
start "" notepad.exe
start "" /wait notepad.exe
```

`start` dùng chuỗi được quote đầu tiên làm **window title**; `""` là title rỗng để tránh nhầm đường dẫn có dấu cách thành tiêu đề. `start /wait` yêu cầu CMD đợi chương trình theo cơ chế tương ứng, nhưng không cấp jobspec `%1` như Bash. Ví dụ có thể mở cửa sổ Notepad; **chỉ thử khi bạn muốn thao tác với GUI**.

Trên CMD, `&` là dấu **ghép lệnh tuần tự**. Trên POSIX sh, `&` khởi chạy danh sách bất đồng bộ; trên PowerShell, `&` ở đầu là call operator. Không sao chép nguyên câu lệnh và giả định ba môi trường chạy giống nhau.

### 16.2. Windows Job Object khác PowerShell Job

Windows kernel còn có **Job Objects** để đặt giới hạn, tổ chức và quản lý nhiều process theo API của OS. Chúng **không** đồng nghĩa với PowerShell `Job.Id`, Bash `%1` hay batch CMD. Ứng dụng giám sát/container có thể dùng Job Objects để quản lý tài nguyên và vòng đời con; việc gọi `Start-Job` không có nghĩa bạn đang sử dụng mọi khả năng quản lý Job Object của kernel.

## 17. Những nhầm lẫn thường gặp và bảng quyết định

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Nhập `fg %1` trong terminal mới nhưng không thấy job | Job ID chỉ thuộc shell đã tạo | Quay lại shell cũ hoặc tìm PID/manager tương ứng |
| PID còn nhưng chương trình không tiến triển | Process có thể sleeping/stopped/kẹt I/O | Xem `ps`, log tiến độ, health metric |
| `jobs` không hiện process vẫn chạy | Process được tạo ở shell khác, hoặc job đã bị disown | Dùng OS process tools; không coi jobs là toàn hệ thống |
| `$!` không có mọi PID trong pipeline | Một job có thể có nhiều process | Dùng `jobs -l`/`ps` và process group khi thích hợp |
| `wait 12345` báo không có child | PID không thuộc các job/child mà shell đang quản lý | Dùng manager gốc; không ép wait với PID ngẫu nhiên |
| `kill -0` trả 0 nhưng job đã kết thúc | Có thể còn zombie hoặc PID được tái dùng | Dựa vào `wait`, process handle và metadata |
| Script chỉ thấy mã 0 sau `&` | Đó là trạng thái khởi chạy bất đồng bộ | Lưu `$!` rồi `wait` để nhận mã cuối |
| Job dừng sau Ctrl+Z | Đang Stopped, chưa hoàn thành | `bg`/`fg`/SIGCONT khi phù hợp |
| Một child lỗi nhưng script vẫn báo “xong” | Đọc mã lệnh log cuối hoặc chỉ đợi một child | Thu exit status từng PID và kiểm tra hậu điều kiện |
| `nohup` mà tác vụ không sống qua reboot | nohup chỉ xử lý vấn đề SIGHUP, không phải service | Dùng service manager/scheduler |
| PID file có số nhưng không còn đúng task | Stale PID, reuse, concurrent writes | Lock/lease, start time hoặc manager giữ handle |
| Dùng PowerShell `Job.Id` để `taskkill` | Nhầm ID job với PID OS | Dùng `Stop-Job` cho job hoặc Process.Id cho native |
| PowerShell job báo Completed nhưng kết quả rỗng | Chưa `Receive-Job`, hoặc script block không phát output | Kiểm tra `HasMoreData`, streams và dữ liệu |
| `Wait-Process` kết thúc mà không có exit code | Cmdlet đợi không trả mã ứng dụng | Giữ Process object và đọc `ExitCode` |
| `tasklist` thấy process tên giống nhau | Tên executable không định danh instance | Đối chiếu PID, command, thời điểm bắt đầu và owner |

### Chọn công cụ dựa trên câu hỏi

| Bạn muốn biết... | POSIX/Bash | PowerShell/Windows |
|---|---|---|
| Shell/phiên hiện tại có PID nào? | `$$`, Bash `BASHPID` | `$PID` |
| PID công việc mới chạy nền? | `$!` ngay sau `&` | `(Start-Process -PassThru).Id` |
| Job nào trong shell đang chạy? | `jobs -l` | `Get-Job` |
| Đưa job về foreground/background? | `fg`/`bg` khi có job control | Không có đối ứng tổng quát cho mọi PowerShell job |
| Child hoàn tất với mã nào? | `wait "$pid"` rồi `$?` | `Process.WaitForExit()` và `Process.ExitCode` |
| Xem process hệ điều hành? | `ps`, Linux `pgrep`/`top` | `Get-Process`, `tasklist` |
| Nhận output từ background job? | Thiết kế stdout/file/pipe và trạng thái `wait` | `Receive-Job` |
| Dừng công việc có kiểm soát? | `kill -TERM` hoặc service manager | `Stop-Job` hoặc `Stop-Process` đúng loại |

**Không dùng PID như khóa định danh bất biến.** Với mọi công cụ, câu hỏi “đây có đúng tiến trình tôi tạo không?” cần được trả lời trước khi gửi tín hiệu/dừng process, đặc biệt trên máy dùng chung hoặc khi PID đã lưu từ lâu.

## 18. Thực hành có hướng dẫn và đáp án

### Bài A — Phân loại PID, job ID và exit status

Một phiên Bash tương tác in:

```text
[1]+  4210 Running    sleep 30 &
```

**Câu hỏi:** `1`, `4210` và `0` (nếu `wait` sau đó trả 0) biểu thị điều gì?

**Đáp án:** `1` là job number trong shell, có thể tham chiếu bằng `%1` ở lệnh job control; `4210` là PID OS của tiến trình trong ví dụ; `0` là exit status của quá trình hoàn tất thành công. Không dùng `fg 4210` để thay `fg %1` hoặc `kill -TERM 1` để “dừng job 1”.

### Bài B — Lấy PID và mã hoàn tất của lệnh nền

Chạy trong POSIX sh/Bash:

```sh
( sleep 1; exit 5 ) &
pid=$!
wait "$pid"
rc=$?
printf 'pid=%s rc=%s\n' "$pid" "$rc"
```

**Đáp án:** PID là một số do hệ điều hành cấp, sẽ thay đổi mỗi lần chạy; mã `rc` là **5**. Nếu bạn chỉ in `$?` ngay sau dấu `&`, trạng thái ban đầu có thể là 0, **không phản ánh** lỗi của child sau khi kết thúc.

### Bài C — Mã của hai tiến trình nền độc lập

```sh
( exit 0 ) &
p1=$!
( exit 9 ) &
p2=$!

wait "$p1"
rc1=$?
wait "$p2"
rc2=$?
printf 'A=%s B=%s\n' "$rc1" "$rc2"
```

**Đáp án:** `A=0 B=9`. Một script chỉ kiểm tra mã của `wait "$p1"` sẽ bỏ sót thất bại của child thứ hai. Muốn báo trạng thái tổng, phải định nghĩa quy tắc “tất cả thành công” hoặc “cho phép một số lỗi”.

### Bài D — Job bị dừng có còn làm việc không?

Trong terminal Bash, chạy `sleep 60`, nhấn **Ctrl+Z**, sau đó nhập:

```bash
jobs
bg %1
jobs
fg %1
```

**Đáp án:** Sau Ctrl+Z, job thường là `Stopped`; `bg %1` tiếp tục chạy trong nền, `fg %1` đưa nó lại foreground. Nhấn **Ctrl+C** sau khi `fg` để ngắt bài thử nếu không muốn đợi hết 60 giây. Job number `%1` chỉ đúng nếu đó thực sự là job số 1 của **terminal đang dùng**; hãy xem `jobs` trước.

### Bài E — Một pipeline, nhiều tiến trình và một mã tổng

Chạy:

```sh
false | true
printf 'Mã pipeline: %s\n' "$?"
```

**Đáp án:** Trên POSIX sh/Bash mặc định, mã thường là **0** vì phần tử **cuối** `true` thành công. Trên Bash có `set -o pipefail`, mã thành **1**. Điều này minh họa tại sao job/pipeline có nhiều process không thể được tóm tắt bằng “PID của process đầu tiên” hoặc giả định mã tổng luôn phản ánh mọi lỗi.

### Bài F — `kill -0` có kiểm tra tiến độ không?

```sh
sleep 5 &
pid=$!

if kill -0 "$pid" 2>/dev/null; then
    printf 'PID có thể quan sát/gửi tín hiệu\n'
fi
wait "$pid"
```

**Đáp án:** Không. `kill -0` kiểm tra khả năng gửi tín hiệu/quyền và sự tồn tại theo ngữ cảnh, không đo tiến độ và không trả exit status cuối. Lệnh `sleep` hoàn toàn có thể đang **Sleeping** nhưng vẫn là một tiến trình hợp lệ. `wait "$pid"` mới lấy được trạng thái hoàn tất của child thuộc shell.

### Bài G — Vì sao PID file có thể không an toàn?

Giả sử ứng dụng ghi `4711` vào `app.pid`; hai ngày sau admin chạy `kill -TERM 4711` mà không kiểm tra gì thêm.

**Đáp án:** PID 4711 có thể đã được kernel tái sử dụng cho tiến trình **khác**. PID file cũng có thể stale hoặc bị sửa. Cần xác minh identity/owner/start time và ưu tiên manager giữ handle/lock; không gửi tín hiệu dừng dựa đơn thuần vào một con số đã lưu lâu.

### Bài H — Phân biệt PowerShell Process.Id và Job.Id

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    'DONE'
}
"PowerShell job number: $($job.Id)"
$null = Wait-Job -Job $job
Receive-Job -Job $job
Remove-Job -Job $job
```

**Đáp án:** `$job.Id` là ID của **PowerShell background job**. Không truyền số này sang `Stop-Process -Id`. Output `DONE` được thu qua `Receive-Job` sau khi đợi; PID của process thực thi job (nếu loại job tạo process riêng) là một định danh khác.

### Bài I — Lấy mã thoát native trên Windows PowerShell

```powershell
$proc = Start-Process -FilePath 'cmd.exe' -ArgumentList '/d', '/c', 'exit /b 6' -PassThru -Wait
"PID=$($proc.Id); code=$($proc.ExitCode)"
```

**Đáp án:** mã native là **6**. Vì sử dụng `Start-Process`, nên đọc `$proc.ExitCode` sau `-Wait`, **không** mặc định đọc `$LASTEXITCODE` như lời gọi native trực tiếp. PID của `cmd.exe` không phải là số PowerShell Job.Id.

### Bài J — CMD và giới hạn của `start`

Trong Command Prompt:

```bat
start "" notepad.exe
tasklist /FI "IMAGENAME eq notepad.exe"
```

**Câu hỏi:** Có đủ thông tin để biết PID của chính cửa sổ Notepad vừa mở không?

**Đáp án:** Chưa chắc. `tasklist` có thể thấy **nhiều process notepad.exe**, và một tên executable không chứng minh instance nào vừa được tạo. Khi cần lấy PID chính xác, dùng API khởi chạy trả process handle, ví dụ `Start-Process -PassThru` trong PowerShell, rồi giữ object đó. Ví dụ có thể mở một cửa sổ thật; đóng cửa sổ demo sau khi thử.

## 19. Tổng kết và nguồn tra cứu

Điều quan trọng nhất là trả lời **đúng loại câu hỏi** bằng **đúng loại định danh**:

- **PID:** xác định một tiến trình OS tại một thời điểm và trong một PID namespace; có thể tái sử dụng.
- **PPID/PGID/SID:** quan hệ cha–con, process group và session; hữu ích để hiểu cây tiến trình và job control, không tự thay thế exit status.
- **Shell job ID:** `%1`, `%2` chỉ mang nghĩa trong shell quản lý chúng; dùng `jobs`, `fg`, `bg` khi có job control.
- **Công việc nền:** `$!` lưu PID sau `&`, nhưng chỉ `wait` hoặc cơ chế điều phối phù hợp mới cho biết **kết quả hoàn tất**.
- **Theo dõi:** `ps`/`Get-Process` cho trạng thái tại một thời điểm; `kill -0` không chứng minh liveness có ích, tiến độ hay thành công.
- **PowerShell:** `Start-Process -PassThru` trả **native Process.Id**, còn `Start-Job` trả **PowerShell Job.Id**; không sử dụng các ID thay nhau.
- **Tác vụ lâu dài:** dùng service manager/job scheduler, log và health metric; không giao toàn bộ trách nhiệm cho terminal, PID file hoặc `nohup`.

**Quy tắc an toàn:** trước khi gửi tín hiệu hoặc dừng tác vụ, xác nhận đối tượng thực sự thuộc về công việc bạn đang quản lý. Trước khi báo thành công, thu exit status và kiểm tra hậu điều kiện; một PID còn tồn tại hoặc một job có nhãn “Done/Completed” chưa đủ để kết luận dữ liệu đúng.

### Tài liệu kỹ thuật tham khảo

- [GNU Bash Manual — Job Control Basics](https://www.gnu.org/software/bash/manual/html_node/Job-Control-Basics.html).
- [GNU Bash Manual — Job Control Builtins](https://www.gnu.org/software/bash/manual/html_node/Job-Control-Builtins.html).
- [GNU Bash Manual — Special Parameters](https://www.gnu.org/software/bash/manual/html_node/Special-Parameters.html).
- [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).
- [POSIX Shell Command Language — Asynchronous Lists, Job Control, Exit Status](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [GNU Coreutils — nohup invocation](https://www.gnu.org/software/coreutils/manual/html_node/nohup-invocation.html).
- [Microsoft Learn — Get-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-process).
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process).
- [Microsoft Learn — Start-Job](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/start-job).
- [Microsoft Learn — Get-Job](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/get-job).
- [Microsoft Learn — Wait-Job](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/wait-job).
- [Microsoft Learn — Receive-Job](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/receive-job).
- [Microsoft Learn — Windows tasklist](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/tasklist).
- [Microsoft Learn — Windows taskkill](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/taskkill).
