# Ngắt từ bàn phím, yêu cầu dừng và kết thúc cưỡng bức

Bạn khởi chạy một lệnh sao lưu, một script Bash hoặc một tác vụ xử lý dữ liệu. Công việc chạy lâu hơn dự kiến; bạn bấm **Ctrl+C** nhưng chương trình chưa dừng. Có người gợi ý `kill -9`, người khác nói nên gửi `SIGTERM` trước. Nếu script đã tạo tệp tạm hoặc mở tiến trình con, cách dừng nào giữ được cơ hội dọn dẹp? Làm sao biết lệnh nào thực sự nhận tín hiệu và mã thoát còn ý nghĩa gì?

Các câu hỏi này thuộc chủ đề **Tín hiệu và dọn dẹp** (*signals and cleanup*), một mắt xích quan trọng trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, viết script, điều khiển tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Trên Unix/Linux, **Ctrl+C**, yêu cầu dừng lịch sự (`SIGTERM`) và kết thúc cưỡng bức (`SIGKILL`) là ba tình huống khác nhau. Chúng khác nhau về nguồn phát, đối tượng nhận, khả năng xử lý và cơ hội cleanup. Trên Windows/PowerShell/CMD, cơ chế điều khiển tiến trình **không phải bản sao chính xác của tín hiệu POSIX**; cần chọn công cụ theo hệ điều hành.

**Phạm vi an toàn:** ví dụ gửi tín hiệu trong bài chỉ minh họa trên **tiến trình thử nghiệm do chính bạn tạo**, không yêu cầu dừng dịch vụ thật, PID ngẫu nhiên, tiến trình hệ thống hoặc ứng dụng của người khác. Nếu đang thao tác môi trường sản xuất, phải theo quy trình vận hành và quyền được cấp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **ngắt từ terminal**, **yêu cầu tiến trình dừng** và **buộc tiến trình chấm dứt**.
- Giải thích `SIGINT`, `SIGTERM`, `SIGKILL`, các tín hiệu `SIGTSTP`/`SIGSTOP`, `SIGPIPE` theo tác động điển hình.
- Biết Ctrl+C thường liên quan **foreground process group**, không chỉ PID của một lệnh đơn lẻ.
- Dùng `jobs`, `ps`, `kill`, `wait` và mã thoát một cách có chủ đích, tránh gửi nhầm tín hiệu.
- Hiểu tín hiệu nào có thể bắt/xử lý, tín hiệu nào không thể chặn và vì sao cleanup không luôn bảo đảm thực hiện.
- Thiết kế `trap` trong Bash/POSIX shell để dọn tài nguyên tạm, giữ mã thoát và tránh chạy cleanup trùng.
- Phân biệt tín hiệu gửi đến parent với việc dừng **toàn bộ cây tiến trình** hay process group.
- Chẩn đoán trường hợp Ctrl+C chưa có hiệu lực, tiến trình bị dừng tạm, command trong pipeline thất bại hoặc chương trình giữ file lock.
- Đối chiếu với `Stop-Process`, `try/finally` trong PowerShell và `taskkill` trong CMD, không suy các hệ có cùng ngữ nghĩa.

## 2. Tư duy đúng: tín hiệu là thông báo, không phải “một loại kill”

Trên hệ Unix, **signal** là một cơ chế thông báo bất đồng bộ cho tiến trình hoặc một tập tiến trình. Một signal có **hành động mặc định**, nhưng với nhiều tín hiệu, ứng dụng có thể đăng ký handler, bỏ qua hoặc điều chỉnh cách phản ứng.

```text
                Nguồn yêu cầu
          ┌─────────┼─────────────┐
          │         │             │
       Terminal   Tiện ích     Hệ điều hành
       Ctrl+C     kill/other    hoặc tiến trình
          │         │             │
          └─────────┼─────────────┘
                    ▼
           Gửi signal tới đích
                    │
              Tiến trình nhận
                    │
          ┌─────────┼──────────────┐
          │         │              │
       Mặc định   Handler       Bị bỏ qua
          │         │              │
     Kết thúc,   Cleanup /      Tiếp tục
     dừng, ...   thoát, ...     nếu được phép
```

**`kill` là tên một tiện ích gửi tín hiệu**, không có nghĩa mọi lần gọi nó đều buộc chương trình chết ngay. Ví dụ `kill -s TERM PID` gửi yêu cầu `SIGTERM`, còn `kill -s KILL PID` gửi `SIGKILL`. Một số signal không kết thúc tiến trình mà khiến nó tạm dừng hoặc tiếp tục.

### 2.1. Ba tình huống thường gặp

| Tình huống | Yêu cầu chính | Cơ hội cleanup | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Ctrl+C** trong terminal Unix thông thường | Terminal gửi `SIGINT` tới foreground process group | Có, nếu tiến trình xử lý phù hợp; không bảo đảm | Có thể tác động nhiều stage của pipeline |
| **`SIGTERM`** đến một PID | Đề nghị tiến trình kết thúc theo cơ chế signal | Có, nếu chương trình cài handler/trap hoặc có cơ chế dọn phù hợp | Chương trình có thể trì hoãn, xử lý hoặc bỏ qua |
| **`SIGKILL`** đến một PID | Buộc hệ điều hành chấm dứt tiến trình | **Không** chạy handler/trap trong tiến trình bị kill | Không tự dọn tài nguyên cấp ứng dụng; có thể để lại công việc cần phục hồi |

Không có quy tắc “Ctrl+C là SIGTERM” hay “SIGTERM chắc chắn chạy cleanup”: hai phát biểu đó sai. Ctrl+C thường gây **SIGINT**, còn cleanup phụ thuộc code, thời điểm nhận tín hiệu và ngữ cảnh thực thi.

### 2.2. Tín hiệu và mã thoát là hai lớp thông tin

Mã thoát là trạng thái mà **bên gọi quan sát khi công việc kết thúc**. Signal có thể khiến chương trình dừng trước khi tự trả mã. Nhiều shell Unix, trong đó có Bash, thường biểu diễn tiến trình bị kết thúc bởi signal `N` bằng một trạng thái **lớn hơn 128**, thường được thấy là `128 + N`. Đây là **quy ước quan sát phổ biến**, không phải hợp đồng có cùng mã số trên mọi hệ, và mã do chính ứng dụng `exit` cũng có thể trùng.

Vì vậy, đừng suy “mã `143` chứng minh chắc chắn tiến trình bị `SIGTERM`” chỉ từ một số. Hãy kết hợp trạng thái, log, cơ chế gửi signal và tài liệu ứng dụng.

## 3. Ctrl+C trong terminal Unix thực sự làm gì?

Ở một terminal Unix vận hành trong chế độ chuẩn có xử lý tín hiệu, **Ctrl+C** thường tạo ký tự ngắt đặc biệt. **Terminal line discipline** của hệ điều hành chuyển sự kiện đó thành `SIGINT` gửi tới **foreground process group** của terminal.

```text
          Terminal có foreground process group
                             │
                          Ctrl+C
                             │
                         SIGINT
                             ▼
               ┌────────────────────────┐
               │ Foreground process group│
               ├───────────┬────────────┤
               │ grep      │ sed / awk  │
               └───────────┴────────────┘
```

Ví dụ khi đang chạy:

```bash
grep -F 'ERROR' large.log | sort | uniq -c
```

terminal có thể gửi `SIGINT` tới **các tiến trình trong foreground process group** của pipeline, chứ không chỉ gửi cho tiện ích cuối. Các tiến trình phản ứng thế nào còn tùy signal disposition và job control của shell.

### 3.1. Không đồng nhất Ctrl+C với `kill -INT PID`

```bash
kill -s INT "$pid"
```

gửi `SIGINT` tới **một PID cụ thể** khi đó là PID hợp lệ và bạn có quyền. Còn Ctrl+C do terminal phát thường nhắm **foreground process group**. Cùng là `SIGINT`, nhưng **phạm vi nhận tín hiệu** khác nhau.

Không phải mọi terminal emulator/IDE/PTY đều chuyển Ctrl+C theo cùng quy tắc. Chương trình dùng terminal ở **raw mode**, phần mềm điều khiển terminal hoặc công cụ chạy qua mạng có thể xử lý phím theo cách khác. Khi gặp Ctrl+C không dừng, cần xem **môi trường terminal, process group và handler**, không kết luận ngay hệ điều hành bị lỗi.

### 3.2. Ctrl+C không phải “ngắt một dòng văn bản”

Shell có thể đang đợi chương trình con, chương trình con có thể đang chờ I/O, và nhiều tiến trình có thể đang chạy cùng một pipeline. Ctrl+C không có nghĩa phải sửa file đang được chương trình ghi, xóa mọi tệp tạm hoặc rollback giao dịch ứng dụng. Đó là trách nhiệm của **thiết kế cleanup và tính nguyên tử**.

## 4. Các tín hiệu quan trọng nên phân biệt

| Signal Unix | Hành vi điển hình | Có thể bắt/xử lý trong tiến trình? | Khi nào gặp? |
| --- | --- | --- | --- |
| `SIGINT` | Mặc định kết thúc tiến trình | Thường **có** | Ctrl+C hoặc gửi yêu cầu interrupt |
| `SIGTERM` | Mặc định kết thúc tiến trình | Thường **có** | Yêu cầu dừng dịch vụ/tác vụ |
| `SIGKILL` | Buộc chấm dứt | **Không** | Bước cuối khi không thể dừng theo cách mềm hơn |
| `SIGTSTP` | Tạm dừng theo cơ chế job control | Thường **có** | Ctrl+Z trong terminal Unix thích hợp |
| `SIGSTOP` | Buộc tạm dừng | **Không** | Công cụ quản lý tiến trình tạm dừng |
| `SIGCONT` | Tiếp tục sau trạng thái dừng | Có thể bắt/xử lý | Tiếp tục tiến trình đã bị stop |
| `SIGHUP` | Theo truyền thống liên quan mất terminal; có ứng dụng dùng để reload | Thường **có** | Hangup hoặc lệnh quản trị |
| `SIGPIPE` | Mặc định kết thúc nếu ghi vào pipe không còn reader | Thường **có** | Consumer đóng pipe sớm |

Các số hiệu signal thường thấy trên Linux là `SIGINT=2`, `SIGTERM=15`, `SIGKILL=9`, `SIGSTOP=19`, `SIGPIPE=13`, nhưng **không hardcode số** cho mọi hệ Unix. Ưu tiên tên khi sử dụng công cụ:

```bash
kill -l
```

`kill -l` liệt kê các signal mà tiện ích/builtin trên máy biết; cách hiển thị và tên có thể khác giữa shell và hệ điều hành.

### 4.1. `SIGKILL` và `SIGSTOP` không thể bị bắt hoặc bỏ qua

Không có cách viết:

```bash
trap 'cleanup' KILL
```

để bảo đảm cleanup khi tiến trình nhận `SIGKILL`. Unix không cho tiến trình bắt, chặn hoặc bỏ qua `SIGKILL`/`SIGSTOP`. Nếu chương trình bị `SIGKILL`, handler, `trap EXIT`, `finally` ở cấp ứng dụng, flush dữ liệu, release lock do code thực hiện **không được chạy trong tiến trình đã bị kết thúc đó**.

Hệ điều hành vẫn có thể thu hồi tài nguyên kernel như vùng nhớ, file descriptor và socket theo quy tắc riêng. Nhưng những công việc cấp ứng dụng như xóa file tạm, kết thúc giao dịch hoặc ghi trạng thái hoàn thành **không tự xảy ra**.

### 4.2. `SIGTERM` là một yêu cầu, không phải giao thức rollback

Khi nhận `SIGTERM`, tiến trình có thể:

- Chấp nhận yêu cầu và thoát theo hành vi mặc định.
- Bắt tín hiệu, ngừng nhận công việc mới, hoàn tất bước đang làm rồi thoát.
- Bắt tín hiệu nhưng tiếp tục chạy hoặc bỏ qua vì lỗi lập trình.
- Chưa phản ứng ngay vì đang ở vùng xử lý, chờ I/O hoặc bị trạng thái kernel giới hạn.

Chỉ khi **ứng dụng có thiết kế shutdown/cleanup thực sự**, `SIGTERM` mới giúp nó dọn dẹp dữ liệu ứng dụng. Đừng coi `SIGTERM` là “bảo đảm không mất dữ liệu”.

## 5. Ctrl+Z, Ctrl+D và Ctrl+\ không giống Ctrl+C

Trên nhiều terminal Unix:

| Phím/tổ hợp | Ý nghĩa thường gặp | Có phải yêu cầu kill? |
| --- | --- | --- |
| **Ctrl+C** | Gửi `SIGINT` tới foreground process group | Yêu cầu interrupt, thường chấm dứt theo mặc định |
| **Ctrl+Z** | Gửi `SIGTSTP`, tạm dừng foreground job | **Không** chấm dứt; job còn tồn tại |
| **Ctrl+D** | Trong canonical mode, báo EOF khi không có dữ liệu đang chờ | **Không phải signal** |
| **Ctrl+\** | Thường tạo `SIGQUIT` (có thể sinh core dump) | Khác `SIGINT`, không dùng tùy tiện |

Ví dụ nếu bấm Ctrl+Z khiến chương trình “đứng yên”, không nên tưởng chương trình đã thoát: nó có thể đang **stopped** và giữ file descriptor, bộ nhớ hoặc resource được cấp.

Trong Bash tương tác có job control:

```bash
jobs
fg %1
bg %1
```

Đây là **cú pháp job control** của shell; `%1` chỉ dùng khi có job tương ứng và bạn đã kiểm tra nó thuộc về mình. `fg` đưa job về foreground; `bg` cho phép job stopped tiếp tục ở background khi phù hợp. Job IDs như `%1` không phải PID và không ổn định qua mọi phiên.

**Tránh bấm Ctrl+\ với tiến trình có dữ liệu quan trọng** chỉ để thử, vì nó có ý nghĩa khác và trên một số hệ có thể tạo tệp core dump chứa dữ liệu nhạy cảm.

## 6. Gửi tín hiệu bằng `kill`: kiểm tra đích trước khi hành động

Trên Bash/Unix, `kill` có thể là **shell builtin** hoặc tiện ích ngoài. Các dạng điển hình:

```bash
# Chỉ minh họa cú pháp, không thay PID bằng số bất kỳ để chạy.
kill -s TERM PID
kill -s INT PID
kill -s KILL PID
```

Khi dùng trong script thật, `PID` cần là **giá trị đã xác minh**, thuộc tiến trình bạn được phép điều khiển và phù hợp với kế hoạch dừng.

Để xem hướng dẫn của builtin Bash:

```bash
help kill
type -a kill
```

Tùy shell/OS, cú pháp khác có thể dùng `kill -TERM PID` hoặc `kill -15 PID`, nhưng viết bằng **tên tín hiệu** thường rõ ý hơn và tránh hardcode signal number.

### 6.1. PID, job ID và process group không giống nhau

```text
   Shell tương tác
       │
       ├─ job %1: pipeline
       │      ├─ process PID 4101
       │      └─ process PID 4102
       │
       └─ job %2: chương trình khác PID 4200
```

Các con số trên **chỉ là hình minh họa**, không phải PID đang tồn tại. Một job có thể chứa nhiều tiến trình. PID là định danh tiến trình trong hệ điều hành; job ID được shell gán trong phiên đang quản lý job; process group ID định danh một **nhóm tiến trình**.

Trong quy tắc `kill` của nhiều hệ Unix, **PID âm nhỏ hơn `-1`** có thể nhắm process group tương ứng, **PID `0`** có thể nhắm process group của bên gửi, còn **`-1`** có ý nghĩa đặc biệt rất rộng đối với những tiến trình mà bên gửi được phép tác động (với các ngoại lệ tùy hệ). Những cách gọi này dễ ảnh hưởng nhiều tiến trình ngoài ý muốn, thậm chí cả shell đang sử dụng.

**Nguyên tắc an toàn:** không dùng `kill 0`, `kill -1`, PID âm, `killall`, `pkill` hoặc mẫu tên rộng như một cách “thử xem có dừng không”. Bài này chỉ thao tác trên **PID dương của một tiến trình thử nghiệm do chính ví dụ khởi chạy**.

### 6.2. Xác minh tiến trình và quyền

Khi có công cụ phù hợp trên Unix:

```bash
ps -p "$pid" -o pid=,ppid=,stat=,comm=
```

Lệnh trên giúp quan sát một PID. Tuy nhiên, tên lệnh và dữ liệu hiển thị **không chứng minh tiến trình đó là đúng công việc**: PID có thể được tái sử dụng sau khi tiến trình cũ kết thúc. Trong tự động hóa, tốt nhất giữ **định danh tiến trình do chính bạn tạo và theo dõi**, thay vì lưu PID lâu dài rồi dừng nhiều phút hoặc nhiều giờ sau mà không kiểm chứng.

Một số lệnh có thể được viết:

```bash
kill -0 "$pid"
```

`-0` là **kiểm tra khả năng gửi tín hiệu/kiểm tra tồn tại theo quyền** mà không gửi tín hiệu kết thúc. Nó **không phải bằng chứng tuyệt đối** rằng tiến trình vẫn đang thực hiện đúng công việc, hay PID chắc chắn chưa được tái sử dụng. Kết quả khác `0` cũng có thể do **thiếu quyền** chứ không chỉ vì không tồn tại.

### 6.3. Kiểm tra PID trước khi dùng biến

Nếu buộc phải truyền PID từ dữ liệu ngoài vào một script quản trị, cần xác thực:

- Giá trị không rỗng và có đúng **cú pháp PID dương** theo môi trường.
- Không phải `0` và không phải số âm.
- Thuộc tiến trình/người dùng/phạm vi mà bạn **được phép** điều khiển.
- Không phải PID hệ thống, parent/terminal shell hoặc công việc khác.
- Có cơ chế kiểm tra danh tính tiến trình ngoài mỗi con số PID khi sự an toàn đòi hỏi.

**Không đủ an toàn** nếu chỉ dùng regex kiểm tra “PID toàn chữ số”. Với các thao tác quan trọng, PID tái sử dụng và process group vẫn là rủi ro cần được quản lý ở cấp kiến trúc.

## 7. Thực hành an toàn: gửi TERM cho chính tiến trình thử nghiệm

Ví dụ Bash sau tự tạo một tiến trình `sleep`, lấy PID ngay khi khởi chạy, gửi `SIGTERM` **chỉ đến tiến trình đó** rồi đợi bằng `wait`. Không gửi signal cho PID người khác và không sửa file nào.

```bash
(
  sleep 30 &
  child_pid=$!

  printf 'Đã tạo sleep với PID %s\n' "$child_pid"

  if kill -s TERM "$child_pid"; then
    printf 'Đã gửi SIGTERM cho tiến trình thử nghiệm\n'
  else
    send_status=$?
    printf 'Không gửi được SIGTERM: mã %s\n' "$send_status" >&2
    exit "$send_status"
  fi

  if wait "$child_pid"; then
    printf 'Tiến trình thử nghiệm kết thúc với mã 0\n'
  else
    child_status=$?
    printf 'Trạng thái quan sát được từ wait: %s\n' "$child_status"
  fi
)
```

**Giải thích:**

1. `sleep 30 &` là tiến trình nền **do ví dụ vừa tạo**.
2. `$!` được đọc **ngay sau** lời gọi nền, tránh ghi nhầm PID của job mới khác.
3. `kill -s TERM "$child_pid"` gửi yêu cầu đến đúng PID đó.
4. `wait "$child_pid"` chờ trạng thái hoàn thành của công việc; mã được chụp ngay trong nhánh `else`.
5. Subshell `(...)` giới hạn các biến thử nghiệm.

Trên Unix thông dụng, `sleep` có hành vi mặc định là kết thúc khi nhận `SIGTERM` và `wait` có thể trả mã lớn hơn 128. Nhưng race condition có thể khiến `sleep` kết thúc hoặc PID không còn hợp lệ trước lệnh `kill`; khi đó lệnh gửi signal có thể thất bại. **Không coi mã cụ thể là bất biến trên mọi phiên bản/mọi hệ.**

Nếu môi trường Windows đang chạy Git Bash/MSYS, cơ chế mô phỏng signal có thể khác Unix kernel thật; dùng thử nghiệm này trên Unix/WSL khi cần xác nhận ngữ nghĩa POSIX.

### 7.1. Vì sao vẫn phải `wait` sau khi gửi TERM?

**Gửi được tín hiệu không đồng nghĩa công việc đã kết thúc.** Có độ trễ giữa thời điểm gửi và thời điểm tiến trình xử lý signal hoặc kết thúc. Với tiến trình do shell khởi chạy, `wait` giúp theo dõi kết quả và tránh đọc trạng thái quá sớm.

Đối với một PID không phải con của shell hiện tại, lệnh `wait PID` **không có nghĩa** shell có thể đợi bất kỳ tiến trình nào trên máy; `wait` được định nghĩa cho các tiến trình/job mà shell có thể quản lý. Cần một API giám sát phù hợp khi điều khiển service hoặc tiến trình ngoài.

## 8. Mã thoát sau Ctrl+C, TERM và KILL

Trong Bash trên nhiều hệ Unix, những trạng thái thường gặp là:

| Quan sát | Mã thường thấy | Cách diễn giải thận trọng |
| --- | --- | --- |
| Lệnh tự `exit 0` | `0` | Thành công theo hợp đồng lệnh |
| Lệnh tự `exit 1` | `1` | Thất bại/trạng thái ứng dụng |
| Bị kết thúc bởi `SIGINT` số 2 | `130` | Quy ước Bash 128 + 2; không phải mọi app đều trả đúng mã này |
| Bị kết thúc bởi `SIGTERM` số 15 | `143` | Quy ước Bash 128 + 15 |
| Bị kết thúc bởi `SIGKILL` số 9 | `137` | Quy ước Bash 128 + 9 |
| Bị `SIGPIPE` số 13 | `141` | Có thể gặp khi consumer đóng pipe sớm |

Trong Bash:

```bash
some_command
status=$?
printf 'Mã của lệnh là %s\n' "$status"
```

Phải chụp `status=$?` **trước khi gọi** `printf` hoặc lệnh khác, vì `$?` luôn là trạng thái lệnh/pipeline gần nhất.

### 8.1. Trap có thể biến mã thành một giá trị do script chọn

Ví dụ một Bash script bắt `SIGTERM`, dọn dẹp rồi tự `exit 0` sẽ báo với caller là thành công, **dù yêu cầu kết thúc đến từ signal**. Điều đó có thể không phù hợp với CI hoặc hệ thống cần biết việc chạy đã bị hủy.

Một chính sách hợp lý có thể là:

- `SIGINT` dẫn tới `exit 130` sau cleanup.
- `SIGTERM` dẫn tới `exit 143` sau cleanup.
- Lỗi nghiệp vụ trả mã của công việc chính.
- Lỗi cleanup được log riêng, tránh vô tình che mất lỗi gốc.

**Đây là lựa chọn thiết kế**, không phải chuẩn bắt mọi script phải trả đúng hai mã đó. Công cụ có thể sử dụng mã khác theo hợp đồng, miễn có tài liệu và consumer hiểu đúng.

### 8.2. Pipeline khiến mã thoát khó đọc hơn

```bash
some_producer | some_consumer
```

Trong Bash, mặc định `$?` của pipeline phản ánh lệnh cuối. Khi cần xem từng stage, **sao chép ngay**:

```bash
codes=( "${PIPESTATUS[@]}" )
```

`PIPESTATUS` là đặc tính Bash, không phải POSIX `sh`. Bật `set -o pipefail` có thể khiến lỗi stage trước ảnh hưởng mã tổng, nhưng `SIGPIPE` khi consumer chủ động đóng sớm (ví dụ `head`) có thể là **hành vi dự kiến**, không nhất thiết là lỗi dữ liệu. Cần kết hợp hợp đồng pipeline và trạng thái từng stage.

## 9. `trap` trong Bash: đăng ký hành động khi có tín hiệu

Lệnh `trap` cho shell biết cần làm gì khi gặp một số signal hoặc sự kiện giả như `EXIT`.

```bash
on_interrupt() {
  printf 'Đã nhận SIGINT\n' >&2
  exit 130
}

on_terminate() {
  printf 'Đã nhận SIGTERM\n' >&2
  exit 143
}

trap on_interrupt INT
trap on_terminate TERM
```

Trong Bash, `trap` có thể sử dụng tên tín hiệu dạng `INT` hoặc `SIGINT` ở những ngữ cảnh hỗ trợ. Dạng `INT`/`TERM` trong ví dụ phù hợp nhiều shell Unix.

**Cần chú ý:** `trap` là hành vi của **shell đang chạy**, không phải một phép ép chương trình ngoài bất kỳ phải xử lý signal theo ý mình. Nếu Bash đang chờ một chương trình foreground, thời điểm trap được xử lý có thể **bị hoãn** đến khi chương trình đó kết thúc hoặc trả lại quyền điều khiển. Không mặc định rằng Ctrl+C lập tức chạy code trap ở đúng dòng đang chờ.

### 9.1. Ba việc khác nhau: bắt, bỏ qua, khôi phục mặc định

```bash
trap 'printf "received INT\n" >&2' INT   # Đăng ký handler
trap '' INT                                # Bỏ qua SIGINT ở shell này
trap - INT                                # Khôi phục xử lý mặc định
```

Các lệnh trên chỉ minh họa cú pháp; **không nên thử `trap '' INT` trong phiên terminal làm việc** rồi quên khôi phục, vì Ctrl+C có thể không còn hoạt động như bạn mong muốn.

Để xem những trap Bash đã cài:

```bash
trap -p
```

`SIGKILL` và `SIGSTOP` không thể đăng ký handler. Ngoài ra, một signal vốn bị **ignore** khi Bash khởi động trong môi trường noninteractive có thể không được reset/bắt theo cách bạn dự kiến; thiết kế shutdown cần kiểm thử trong môi trường launch thật.

### 9.2. `trap ... EXIT` là cleanup, không phải một OS signal

```bash
cleanup() {
  printf 'Đang dọn dẹp trước khi shell thoát\n' >&2
}

trap cleanup EXIT
```

`EXIT` là sự kiện đặc biệt được shell hỗ trợ, không phải một tín hiệu kernel giống `SIGTERM`. Nó chạy khi shell kết thúc theo các đường mà cơ chế trap hỗ trợ, **không chạy được sau SIGKILL** và không bảo đảm chạy trong mọi tình huống như mất điện, kernel crash hoặc lệnh `exec` thay thế tiến trình trước khi có cơ hội xử lý.

### 9.3. Tránh chỉ log mà quên kết thúc

Ví dụ:

```bash
trap 'printf "Đã thấy TERM\n" >&2' TERM
```

Nếu handler chỉ in log và không làm gì khác, script **có thể tiếp tục chạy** sau khi xử lý trap. Nếu mục tiêu là dừng, hãy thiết kế đường thoát rõ ràng, chẳng hạn `exit 143`, đồng thời bảo đảm cleanup phù hợp. Một signal `TERM` không nhất thiết buộc dừng khi handler đã thay đổi hành vi mặc định.

## 10. Mẫu Bash hoàn chỉnh: cleanup tệp tạm và giữ trạng thái

Mục tiêu của đoạn script sau:

1. Tạo một thư mục tạm **mới** bằng `mktemp -d`.
2. Chỉ ghi tệp mẫu vào đúng thư mục đó.
3. Đăng ký `trap EXIT` để dọn tệp mẫu khi script kết thúc qua đường được hỗ trợ.
4. Khi nhận `SIGINT`/`SIGTERM`, chọn mã kết thúc `130`/`143`, rồi để **EXIT trap** thực hiện cleanup.
5. Giữ lại mã lỗi của tác vụ chính thay vì vô tình trả `0` do `printf` hoặc `rm` thành công.
6. Nếu không xóa được tài nguyên tạm và tác vụ trước đó thành công, trả lỗi để bên gọi không nhận thành công giả.

### 10.1. Script demo tự chứa

```bash
#!/usr/bin/env bash

(
  set -u

  temp_dir="$(mktemp -d)" || {
    printf 'error: không tạo được thư mục tạm\n' >&2
    exit 1
  }

  cleanup() {
    local original_status=$?
    trap - EXIT

    # Chỉ xóa thư mục do mktemp tạo trong chính lần chạy này.
    if [[ -n ${temp_dir:-} && -d $temp_dir ]]; then
      if rm -r -- "$temp_dir"; then
        :
      else
        printf 'error: không dọn được thư mục tạm\n' >&2
        if (( original_status == 0 )); then
          original_status=1
        fi
      fi
    fi

    exit "$original_status"
  }

  trap cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  if ! printf '%s\n' 'data=demo' > "$temp_dir/sample.txt"; then
    printf 'error: không ghi được dữ liệu mẫu\n' >&2
    exit 1
  fi

  printf 'Đã tạo dữ liệu tạm và kết thúc công việc\n'
)
```

**Lưu ý về phạm vi:** đoạn ví dụ sử dụng Bash, `mktemp`, `rm` và `trap`; nó phù hợp với Unix có công cụ tương ứng. Subshell `(...)` cô lập biến và trap khỏi shell tương tác. Ví dụ chỉ được dùng trong **môi trường thử nghiệm**: ngay cả dọn dẹp tự động cũng là thao tác xóa file, nên bạn cần đọc và hiểu trước khi chạy.

### 10.2. Vì sao lưu `$?` ở đầu handler `EXIT`?

Ở dòng:

```bash
local original_status=$?
```

trạng thái được mở rộng **trước khi builtin `local` chạy**, nên `original_status` nhận giá trị `$?` khi handler bắt đầu. Từ đó code dùng **biến đã lưu**, không hỏi lại `$?` sau các lệnh `trap`, `[[ ... ]]`, `rm` hoặc `printf`.

Tuy nhiên, trong script có command substitution, bạn nên tránh mẫu `local result=$(command)` nếu muốn giữ mã của `command`, vì trạng thái builtin `local` có thể che mã của substitution. Trong handler ở trên, `$?` là **special parameter**, không gọi thêm một chương trình trong phép gán.

Khi cleanup kết thúc bằng:

```bash
exit "$original_status"
```

script trả lại mã đã chọn, không vô tình trả trạng thái của `rm` hay dòng log. `trap - EXIT` được gọi trước khi rời handler để bỏ đăng ký trap đã dùng, tránh hành vi lặp bất ngờ trong quá trình cleanup.

### 10.3. Vì sao dùng `trap EXIT` thay vì lặp cleanup ở mọi nhánh?

Nếu script có nhiều `if`, `return` hoặc `exit`, việc gọi `rm` riêng trong mỗi nhánh dễ bị quên hoặc gọi hai lần. Một đường cleanup thống nhất làm logic dễ kiểm tra. Tuy nhiên:

- **`SIGKILL`** không cho chạy trap trong tiến trình nhận tín hiệu.
- Mất điện, kernel crash hoặc kill cưỡng bức có thể làm **thư mục tạm còn sót**.
- Một tiến trình con đang giữ hoặc sử dụng file tạm có thể khiến cleanup thất bại hay gây lỗi nghiệp vụ.
- Khi ứng dụng ghi dữ liệu thật, cleanup phải xử lý thêm **giao dịch, khóa, file staging và thứ tự đóng tài nguyên**.

Do đó, `trap EXIT` là **biện pháp giảm rủi ro**, không phải bảo đảm tài nguyên sẽ sạch trong mọi tình huống.

### 10.4. Idempotency: cleanup nên chịu được việc chạy lại

Đoạn code kiểm tra thư mục tồn tại trước khi xóa. Với ứng dụng thật, cleanup nên có thiết kế **idempotent** trong phạm vi có thể: gọi lại không tạo hỏng dữ liệu, và tài nguyên đã được xóa không bị coi là một kết quả không thể phục hồi.

Đừng xây cleanup chỉ dựa vào biến tên thư mục chưa được xác thực. Nếu một script gắn quyền cao mà `temp_dir` rỗng hoặc trỏ nhầm vào thư mục quan trọng, lệnh xóa đệ quy rất nguy hiểm. **Nguồn gốc và phạm vi của đường dẫn phải được kiểm soát chặt**.

## 11. Đang chờ chương trình con: signal đến parent chưa chắc dừng child

Một script shell có thể tạo nhiều tiến trình:

```text
         Parent Bash script
          /       |       \
         v        v        v
     worker A  worker B  logger
         \        |        /
            pipeline
```

**Signal chỉ gửi đến parent** không tự bảo đảm tất cả con cháu cũng nhận signal. Ngược lại, Ctrl+C gửi tới **foreground process group** có thể ảnh hưởng nhiều tiến trình, bao gồm con cháu trong nhóm foreground.

Sự khác nhau này là lý do một script dừng rồi nhưng `worker` vẫn chạy, giữ file lock hoặc tiếp tục ghi vào tệp tạm: việc quản lý **toàn bộ lifecycle của các tiến trình con** chưa được thiết kế đầy đủ.

### 11.1. Lưu PID của những tiến trình do mình khởi chạy

```bash
worker_one &
pid_one=$!

worker_two &
pid_two=$!
```

Đây là **mẫu cú pháp**, trong đó `worker_one`/`worker_two` là lệnh giả định; không chạy nếu chưa xác định chính xác chương trình. `$!` được đọc ngay sau lệnh nền tương ứng để giữ đúng PID/job shell đang theo dõi.

Trong script thực, cần:

- Lưu định danh từng job/tiến trình do mình tạo.
- Quyết định **trình tự dừng** theo phụ thuộc giữa các worker.
- Gửi yêu cầu dừng thích hợp cho đúng tiến trình, không dựa vào tìm tên rộng.
- `wait` và ghi nhận trạng thái của từng child còn thuộc phạm vi shell quản lý.
- Bảo vệ khỏi race condition và PID reuse nếu phải giám sát lâu dài.

### 11.2. Signal trong lúc Bash `wait`

```bash
if wait "$child_pid"; then
  printf 'Child thành công\n'
else
  status=$?
  printf 'Child kết thúc với mã %s\n' "$status" >&2
fi
```

`wait` trả trạng thái công việc mà shell có thể quản lý. Nếu một signal có trap đến shell trong lúc chờ, Bash có thể cho `wait` quay về theo quy tắc interrupt và thực thi trap; khi đó trạng thái `wait` không nhất thiết đồng nghĩa child đã hoàn thành. **Đừng suy child đã chết chỉ vì `wait` bị ngắt**.

Khi cần xử lý trường hợp này, thiết kế một state machine rõ: **đã yêu cầu dừng? child còn sống? đã chờ/reap được child?** Tránh cứ gọi `kill` theo PID đã lưu sau thời gian dài mà không kiểm tra định danh/process ownership.

### 11.3. Không dựa vào `kill parent` để diệt toàn bộ cây tiến trình

Một parent có thể khởi chạy tiến trình con rồi thoát; các tiến trình con có thể sống tiếp theo chính sách hệ điều hành và supervisor. Một số worker tự tạo process group/session riêng.

Nếu cần dừng cả một **nhóm công việc**, hãy dùng cơ chế giám sát có quản lý **process tree/group/job/container** của runtime, thay vì tự ghép `pkill` theo tên hoặc `kill` theo PID âm. Những thao tác group-wide cần ranh giới quyền rất rõ, vì sai process group có thể dừng cả shell hay công việc khác.

## 12. Quy trình yêu cầu dừng an toàn: mềm trước, cưỡng bức sau

Một quy trình vận hành tổng quát:

1. **Xác định đúng công việc và người sở hữu:** tên dịch vụ, process ID, session, job hoặc container; đối chiếu công việc với quyền được cấp.
2. **Kiểm tra giao diện dừng chính thức:** API, lệnh stop của service manager, job scheduler hoặc chức năng trong ứng dụng. Thường nên ưu tiên nó hơn gửi signal thô.
3. **Ngừng nhận việc mới** nếu ứng dụng hỗ trợ, để tránh có job đang viết dở liên tục được tạo thêm.
4. **Gửi yêu cầu dừng có thể xử lý** (trên Unix thường là `SIGTERM`), chỉ vào phạm vi đã xác minh.
5. **Theo dõi và đợi** trong một khoảng thời gian do quy trình vận hành quy định; kiểm tra tác vụ còn đang phục vụ/ghi dữ liệu không.
6. **Escalate có kiểm soát** khi không thể dừng: xem log, file lock, tiến trình con và chính sách cho phép forced termination.
7. **Kết thúc cưỡng bức nếu thực sự được phép và cần thiết**; sau đó kiểm tra tài nguyên, file tạm, trạng thái dữ liệu, giao dịch dở và các child còn sót.

Không coi bước 7 là mặc định. Với database, storage hoặc tác vụ migration, kill cưỡng bức có thể khiến hệ thống cần phục hồi theo **transaction log, backup hoặc runbook riêng**, không phải chỉ xóa một file tạm.

### 12.1. Không đoán “SIGKILL chắc chắn có hiệu lực tức thì”

`SIGKILL` không thể bị tiến trình bắt hoặc bỏ qua, nhưng việc hệ điều hành hoàn tất chấm dứt còn phụ thuộc tình trạng tiến trình. Ví dụ một tiến trình đang ở trạng thái **uninterruptible kernel sleep** có thể chưa biến mất khỏi danh sách tiến trình ngay. Đừng gửi lặp tín hiệu một cách mất kiểm soát; cần chẩn đoán tình trạng tài nguyên và kernel nếu tiến trình vẫn còn.

### 12.2. Tự động retry không được quên cleanup và dữ liệu dở dang

Nếu job thất bại hoặc bị dừng khi đang viết:

```text
Nhận yêu cầu → Tạo dữ liệu tạm → Ghi kết quả → Commit/đổi tên → Hoàn thành
```

thì trước khi retry cần biết công việc đã tới **bước nào**. Gửi SIGTERM hoặc KILL không bảo đảm “rollback” từng byte đã ghi. Khi có side effects quan trọng, sử dụng thiết kế idempotent, tệp staging, giao dịch hoặc cơ chế resume được ứng dụng hỗ trợ.

## 13. Một tín hiệu không đồng nghĩa một chuỗi sự kiện theo thứ tự cố định

Đến đây có thể thấy các bước không phải luôn diễn ra như:

```text
SIGTERM → handler → dọn sạch → child dừng → exit 143
```

Thực tế có thể là:

```text
SIGTERM → parent đang đợi child → trap xử lý muộn
                               → child còn chạy
                               → cleanup không dọn được file
                               → supervisor yêu cầu dừng mạnh hơn
```

Hoặc:

```text
SIGINT từ Ctrl+C → tất cả foreground stage nhận signal
                 → consumer thoát trước
                 → producer ghi pipe bị đóng → SIGPIPE/EPIPE
                 → shell báo trạng thái pipeline khác dự đoán
```

Vì vậy, **không có một lệnh shell đơn lẻ bảo đảm cleanup toàn bộ ứng dụng**. Giải pháp đến từ việc thiết kế lifecycle, bảo toàn mã lỗi, giao thức IPC đúng, kiểm tra trạng thái và dùng supervisor khi cần.

## 14. PowerShell trên Windows: Ctrl+C, `Stop-Process` và `try/finally`

Trên Windows, Ctrl+C trong một **console** có thể được truyền dưới dạng **console control event** tới những tiến trình phù hợp, đồng thời PowerShell host có cơ chế hủy pipeline riêng. Đó **không phải cùng một lời gọi kernel POSIX `SIGINT`** như khi terminal Linux phát tín hiệu.

| Tình huống | Bash trên Unix | PowerShell trên Windows |
| --- | --- | --- |
| Ctrl+C trong terminal | Thường phát `SIGINT` tới foreground process group | Console/host xử lý sự kiện hủy; không giả định tương đương mọi POSIX handler |
| Yêu cầu dừng bằng công cụ CLI | `kill -s TERM PID` | `Stop-Process -Id PID` hoặc API/service manager phù hợp |
| Dừng cưỡng bức | `SIGKILL` | Cơ chế chấm dứt tiến trình của Windows; không đồng nhất 1–1 với `SIGKILL` |
| Dọn dẹp trong script | `trap`/logic shutdown | `try/finally`, `trap` PowerShell và API theo host, trong giới hạn lifecycle |
| Nhận mã sau native command | Bash `$?` số | PowerShell `$LASTEXITCODE` cho native executable, `$?` là Boolean |
| Dừng dịch vụ | Service manager phù hợp với Unix | Thường dùng API/Service Control Manager, `Stop-Service` khi có quyền |

**Điểm cần tránh:** đừng dạy rằng `Stop-Process` trên Windows “chính là SIGTERM”, hay `Stop-Process -Force` “chính là SIGKILL”. Chúng có cơ chế nền tảng và cách xử lý tham số khác nhau. Đặc biệt `-Force` của `Stop-Process` liên quan việc **bỏ qua yêu cầu xác nhận** trong những tình huống phù hợp; không nên coi nó là một tầng shutdown lịch sự trước rồi mạnh sau.

### 14.1. Quan sát đúng tiến trình trước khi thao tác

```powershell
# Ví dụ dùng biến đã được kiểm tra và chỉ nhằm quan sát:
$TargetPid = 12345
Get-Process -Id $TargetPid -ErrorAction SilentlyContinue |
    Select-Object Id, ProcessName, StartTime
```

`12345` chỉ là **số minh họa**, có thể trùng một PID thật trên máy; đừng dùng nó để gửi lệnh dừng. `StartTime` hay `ProcessName` là những thuộc tính giúp đối chiếu, nhưng không tự chứng minh quyền sở hữu/công việc.

Khi **đã được cấp quyền và đã xác minh chính xác đích**, công cụ có thể dùng:

```powershell
# MẪU CÚ PHÁP; KHÔNG chạy với PID minh họa ở trên.
Stop-Process -Id $TargetPid
```

`Stop-Process` trên Windows có thể kết thúc tiến trình mà **không cho nó một giao thức cleanup ứng dụng tùy ý**. Với dịch vụ hoặc tiến trình có API shutdown riêng, ưu tiên **đúng giao diện dừng đã được công bố** thay vì gọi Stop-Process trực tiếp.

### 14.2. `try/finally` dọn tài nguyên khi điều khiển còn chạy

Trong PowerShell, mẫu phổ biến:

```powershell
$state = [pscustomobject]@{
    ResourceName = 'demo'
    Closed       = $false
}

try {
    Write-Output "Đang sử dụng $($state.ResourceName)"
}
finally {
    $state.Closed = $true
    [Console]::Error.WriteLine("Cleanup: Closed=$($state.Closed)")
}
```

`finally` được thực hiện khi luồng điều khiển rời khỏi khối `try` theo những đường mà runtime còn có cơ hội chạy cleanup (bao gồm nhiều lỗi có thể bắt được). Nó phù hợp khi cần giải phóng đối tượng, đóng tệp hoặc hoàn tất bước quản lý tài nguyên.

**Không được hứa** rằng `finally` chắc chắn chạy nếu tiến trình PowerShell bị terminate ở cấp OS, máy mất điện hoặc host bị đóng đột ngột. Với Ctrl+C, thời điểm và khả năng cleanup còn phụ thuộc PowerShell host, lệnh đang chạy và cơ chế cancel — phải thử trên runtime/phiên bản đang triển khai.

### 14.3. Native command và mã thoát PowerShell

Ví dụ trên Windows có `cmd.exe`:

```powershell
& cmd.exe /d /c "exit /b 7"
$nativeStatus = $LASTEXITCODE
Write-Output "Native process đã trả mã $nativeStatus"
```

`$LASTEXITCODE` phản ánh mã native command mới chạy. `$?` trong PowerShell là trạng thái thành công Boolean của lệnh/pipeline PowerShell gần nhất và **có thể bị thay bởi lệnh tiếp theo**. Nếu muốn ghi nhận lý do job bị hủy, hãy thu cả **trạng thái, log/diagnostics và cơ chế hủy**, đừng suy duy nhất từ số mã.

### 14.4. Trên Unix, PowerShell vẫn chịu cơ chế Unix ở tầng hệ điều hành

PowerShell 7+ có thể chạy trên Linux/macOS qua `pwsh`. Khi là một tiến trình Unix, nó chịu cơ chế process ID và signal của Unix, nhưng **cách PowerShell engine và từng host chuyển tín hiệu thành hủy pipeline/trap không nhất thiết giống Bash**. Không dùng nguyên code `trap 'exit 130' INT` của Bash trong một script PowerShell.

Nếu hỗ trợ cả Windows và Unix, tài liệu script nên xác định hệ điều hành, phiên bản PowerShell, semantics của Ctrl+C và cách khôi phục tài nguyên tương ứng.

## 15. CMD/Windows: `taskkill`, batch và giới hạn cleanup

Trong CMD, người quản trị có thể quan sát hoặc yêu cầu dừng một tiến trình bằng công cụ Windows như:

```bat
REM MẪU CHỈ ĐỂ MINH HỌA, 12345 KHÔNG PHẢI PID ĐƯỢC PHÉP DỪNG:
tasklist /FI "PID eq 12345"
```

`tasklist` là công cụ quan sát. Nếu đã được cấp quyền và biết chính xác PID, có cú pháp:

```bat
REM KHÔNG chạy với PID minh họa hoặc tiến trình không thuộc quyền quản lý.
taskkill /PID 12345
```

Tùy loại tiến trình và môi trường, `taskkill` có thể có hành vi khác nhau; **không thể mặc định lệnh trên tương đương `SIGTERM` của Unix**.

### 15.1. `/F` và `/T` có thể mở rộng tác động đáng kể

| Tùy chọn | Ý nghĩa thường được công bố | Rủi ro |
| --- | --- | --- |
| `/PID N` | Nhắm tiến trình có PID `N` | PID có thể sai hoặc tái sử dụng |
| `/IM NAME` | Nhắm tiến trình có image name | Có thể trùng nhiều instance không thuộc công việc |
| `/F` | Yêu cầu forcefully terminate | Có thể không cho cleanup cấp ứng dụng hoàn tất |
| `/T` | Kết thúc cả những tiến trình con liên quan theo cơ chế công cụ | Dễ ảnh hưởng nhiều công việc nếu chọn sai parent |

Không dùng `/IM` với tên chung như `python.exe`, `node.exe` hoặc `cmd.exe` để “dọn cả hệ thống”. Không thêm `/F /T` theo thói quen nếu chưa xác định toàn bộ phạm vi chịu ảnh hưởng và được phép thực hiện.

### 15.2. Ctrl+C trong batch không phải POSIX `SIGINT`

Khi chạy file `.bat`/`.cmd` trong CMD, Ctrl+C hoặc Ctrl+Break có thể dẫn đến cơ chế console control và đôi khi có lời nhắc kiểu **“Terminate batch job (Y/N)?”**. Việc có hiện lời nhắc hay không tùy cách khởi chạy/host/phiên bản; đừng xem nó là API máy đọc ổn định.

Một batch dùng:

```bat
@echo off
echo Dang xu ly...
exit /b 0
```

chỉ chạy `exit /b 0` nếu điều khiển thực thi đi tới dòng đó. Nếu tiến trình bị hệ điều hành chấm dứt cưỡng bức, batch **không được đảm bảo** có cơ hội thực hiện mọi nhãn cleanup hoặc lệnh ở cuối file.

### 15.3. Windows Job Objects và service manager

Với tác vụ phức tạp có nhiều child, Windows có **Job Objects** và các cơ chế quản lý lifecycle ở cấp ứng dụng/supervisor. Với Windows service, nên dùng **giao diện quản lý dịch vụ** phù hợp thay vì `taskkill` thủ công.

Việc một lệnh Windows có chữ “kill” không cho phép suy rằng nó sẽ giống `kill -TERM`/`kill -KILL` ở Unix. Cần dùng tài liệu và kiểm thử của đúng runtime.

## 16. Các môi trường làm thay đổi cách signal đến tiến trình

### 16.1. SSH, container và CI runner

Một tiến trình có thể chạy:

- Trong terminal trực tiếp.
- Qua SSH với hoặc không có PTY.
- Trong container, được một supervisor quản lý.
- Trong CI với timeout/cancel do runner điều khiển.
- Dưới service manager hoặc scheduler không có terminal tương tác.

Không có PTY phù hợp, **không có chuyện Ctrl+C từ bàn phím người dùng luôn gửi đúng `SIGINT` tới tất cả các child của job**. Với container/service, cơ chế dừng còn phụ thuộc PID 1, forwarding signal, process group và trình khởi chạy.

Ví dụ, một lệnh quản lý container có thể gửi **yêu cầu dừng trước**, đợi một thời gian rồi cưỡng bức kết thúc theo chính sách của runtime. Các giá trị timeout, signal mặc định và behavior còn phụ thuộc cấu hình; phải đọc đúng tài liệu của công cụ đang dùng trước khi vận hành.

### 16.2. Script shell không tự thay thế trình quản lý tiến trình

Các trường hợp phức tạp nên có một supervisor chịu trách nhiệm:

- Đăng ký và theo dõi các child.
- Ngừng nhận công việc mới.
- Gửi tín hiệu phù hợp tới đúng nhóm công việc.
- Chờ, xác nhận và ghi nhận trạng thái hoàn thành.
- Dọn tiến trình còn sót và dữ liệu dở dang theo runbook.

`trap` trong một Bash script chỉ là một phần của thiết kế này; nó không thay thế hệ thống quản lý process tree/job hoặc giao dịch dữ liệu.

### 16.3. Git Bash/MSYS trên Windows không phải kernel Linux

Khi dùng Git Bash trên Windows, một số tiện ích và signal được runtime mô phỏng. Cùng một đoạn Bash có thể có hành vi khác với WSL/Linux khi gửi `SIGTERM`, nhận Ctrl+C hoặc quản lý tiến trình native Windows. Muốn kiểm thử kiến thức POSIX, hãy ưu tiên **môi trường Linux/Unix/WSL thật** cho những tình huống nhạy với process group và signal disposition.

## 17. Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra an toàn |
| --- | --- | --- |
| Bấm Ctrl+C nhưng chương trình vẫn chạy | Handler bắt/ignore SIGINT, terminal raw mode, host chuyển phím khác, hoặc công việc chạy ngoài foreground group | Xác định terminal/PTY, foreground job và signal disposition theo tài liệu chương trình |
| Ctrl+C dừng pipeline nhưng vẫn còn worker | Child tách process group/session, hoặc parent thoát mà child còn sống | Kiểm tra cây tiến trình và cơ chế supervisor, không `pkill` theo tên rộng |
| Ctrl+Z làm cửa sổ “đứng yên” | Job bị `SIGTSTP` và ở trạng thái stopped | `jobs`/`ps` để quan sát; `fg`/`bg` đúng job nếu được phép |
| `kill -s TERM PID` trả thành công nhưng PID còn tồn tại | Signal đã gửi, handler trì hoãn, tiến trình đang chờ, hoặc trạng thái khác | Kiểm tra lại danh tính/trạng thái sau khi đợi, đừng lập tức gửi KILL |
| `kill` báo “Operation not permitted” | Thiếu quyền với tiến trình đích | Kiểm tra quyền và tài khoản, không nâng quyền tùy tiện |
| `kill` báo “No such process” | PID không tồn tại tại thời điểm gửi hoặc đã thay đổi | Kiểm tra race, PID reuse và nguồn PID |
| `kill -0` trả `0` nhưng job không tiến triển | Process tồn tại không đồng nghĩa job đang hoạt động bình thường | Xem trạng thái/health check/log và wait |
| `wait PID` báo không đợi được | PID không phải child/job shell có thể quản lý hoặc đã được xử lý | Chỉ dùng `wait` cho công việc do shell theo dõi |
| Shell script có TERM trap nhưng không dừng | Handler chỉ log rồi quay về vòng lặp | Thiết kế đường thoát/hủy rõ, không chỉ in thông báo |
| `trap EXIT` không chạy sau dừng | Nhận SIGKILL, runtime bị hủy cưỡng bức hoặc crash | Xây cơ chế phục hồi ngoài tiến trình; không hứa trap luôn chạy |
| Code trap in sai mã thoát | `printf`, `rm`, test chạy trước khi chụp `$?` | Gán mã ở đầu handler và dùng biến đã lưu |
| Cleanup xóa nhầm thư mục | Đường dẫn temp không được kiểm soát, biến rỗng/ghi đè | Chỉ xóa đường dẫn do chính script tạo, xác thực phạm vi |
| Pipeline trả `141` hoặc “Broken pipe” | Consumer đóng đầu đọc, producer ghi tiếp | Xem `SIGPIPE`, `PIPESTATUS`, `pipefail` và ý định pipeline |
| Script thoát nhưng file lock vẫn còn | Child vẫn chạy, worker giữ descriptor hoặc ứng dụng chưa cleanup | Kiểm tra toàn bộ lifecycle và owner của resource |
| PowerShell `Stop-Process` không giống `kill -TERM` | Cơ chế termination khác Unix | Dùng shutdown API/service manager phù hợp với Windows |
| Batch vẫn trả `0` sau khi có lỗi | Dòng `exit /b 0` hoặc `echo` che mã trước đó | Lưu `%ERRORLEVEL%` đúng lúc; kiểm tra batch block expansion |
| Container đã báo stop nhưng vẫn có child | Signal forwarding/PID 1/process groups không đúng kỳ vọng | Kiểm tra runtime/supervisor và policy timeout |

### 17.1. Quy trình debug từng bước

Khi một công việc không dừng như dự kiến:

1. **Định danh:** xác định đúng process/job/container, quyền sở hữu và mục tiêu dừng.
2. **Nguồn yêu cầu:** Ctrl+C ở terminal nào, `SIGTERM` từ script nào hay API stop của service manager?
3. **Đích nhận:** một PID, foreground process group, child tree hay container?
4. **Signal/operation:** có thể bắt, bỏ qua hoặc cần xử lý đặc biệt không? Trên Windows có phải console event không?
5. **Phản hồi:** đọc mã thoát, trạng thái tiến trình, log và thông báo lỗi; không đoán chỉ từ một số.
6. **Cleanup:** kiểm tra tệp tạm, dữ liệu dở dang, child, socket, file lock và hành vi retry.
7. **Escalation:** chỉ cưỡng bức khi xác minh scope, quyền, hậu quả và quy trình vận hành.

### 17.2. Các lệnh quan sát, không gửi signal dừng

Trên Bash/Unix có công cụ tương ứng:

```bash
jobs -l
ps -p "$pid" -o pid=,ppid=,stat=,comm=
kill -l
trap -p
```

Các lệnh dùng biến `$pid` giả định **bạn đã có PID dương phù hợp**. `jobs` chỉ theo dõi các job thuộc shell hiện tại; `ps` nhìn tiến trình hệ điều hành theo phạm vi quyền; `trap -p` chỉ xem trap của shell hiện tại.

Trên PowerShell:

```powershell
Get-Process | Select-Object -First 5 Id, ProcessName
```

Lệnh này chỉ **quan sát** một phần danh sách tiến trình, không dừng tiến trình nào. Khi đánh giá một service cụ thể, dùng công cụ của service manager có quyền phù hợp.

## 18. Bài tập thực hành có lời giải

### Bài 1 — Ba cách yêu cầu dừng có giống nhau?

**Câu hỏi:** Người dùng bấm Ctrl+C trong terminal Linux, quản trị viên gửi `SIGTERM` tới một PID, và một tiến trình khác gửi `SIGKILL`. Chúng có giống nhau về phạm vi và cleanup không?

**Đáp án:** Không. Ctrl+C thông thường khiến terminal gửi `SIGINT` tới foreground process group. `SIGTERM` là tín hiệu có thể bắt/xử lý, được gửi tới đích được chọn. `SIGKILL` không thể bị bắt/bỏ qua và không cho tiến trình chạy cleanup handler. Phạm vi nhận tín hiệu và cơ hội dọn dẹp khác nhau.

### Bài 2 — Tín hiệu nào không thể trap?

**Câu hỏi:** Có thể dùng `trap 'cleanup' KILL` và bảo đảm `cleanup` chạy không?

**Đáp án:** Không. `SIGKILL` và `SIGSTOP` không thể được catch, block hoặc ignore bởi tiến trình Unix. Cleanup trước đó có thể đã chạy, nhưng **bản thân SIGKILL không kích hoạt trap**.

### Bài 3 — Ctrl+Z có giống “dừng hẳn” không?

**Đáp án:** Không. Trong terminal Unix có job control, Ctrl+Z thường gửi `SIGTSTP` và **tạm dừng** foreground job. Job vẫn tồn tại và có thể tiếp tục bằng `fg`/`bg` khi phù hợp. Điều đó khác kết thúc tiến trình và trả exit status.

### Bài 4 — Ctrl+D có gửi tín hiệu không?

**Đáp án:** Thông thường **không**. Trong canonical terminal mode, Ctrl+D là cơ chế biểu thị EOF khi điều kiện thích hợp, không phải `SIGINT`. Chương trình có thể tự quyết định thoát khi stdin tới EOF, nhưng đó là logic đọc dữ liệu.

### Bài 5 — Vì sao gửi TERM thành công chưa chứng minh job đã dừng?

```bash
kill -s TERM "$child_pid"
```

**Đáp án:** Lệnh gửi signal chỉ xác nhận yêu cầu được xử lý ở mức hệ điều hành hoặc báo lỗi tương ứng. Tiến trình có thể cài handler, trì hoãn shutdown hoặc đang chờ. Với job do shell tạo và còn theo dõi, cần `wait "$child_pid"` và xác minh trạng thái.

### Bài 6 — Nhận ra rủi ro của PID `0`

Một đồng nghiệp định dùng:

```bash
kill -s TERM 0
```

để “dừng đúng tiến trình hiện tại”.

**Đáp án:** Không an toàn. Trên Unix, giá trị PID `0` trong ngữ cảnh `kill` thường nhắm **process group hiện tại**, không phải chỉ tiến trình shell hiện tại. Có thể làm dừng nhiều công việc. Không chạy; hãy xác định đúng PID/job và phạm vi trước.

### Bài 7 — `kill -0` có chứng minh đúng ứng dụng đang sống?

**Đáp án:** Không. Nó thường kiểm tra tồn tại/quyền gửi signal **tại thời điểm gọi**, không chứng minh tiến trình đúng công việc và PID chưa được tái sử dụng; cũng không chứng minh health check của ứng dụng. Cần đối chiếu danh tính và theo dõi lifecycle.

### Bài 8 — Lưu mã sau `wait`

```bash
(
  ( exit 7 ) &
  child_pid=$!
  wait "$child_pid"
  status=$?
  printf 'status=%s\n' "$status"
)
```

**Đáp án:** Trong Bash/Unix thông thường, in `status=7`. `$!` lưu job vừa tạo và `status=$?` được gán ngay sau `wait`. Đừng in log trước khi lưu mã.

### Bài 9 — `trap` chỉ in log có khiến script dừng không?

```bash
trap 'printf "Đã nhận TERM\n" >&2' TERM
```

**Đáp án:** Không nhất thiết. Vì handler đã thay đổi hành vi mặc định của `SIGTERM`, sau khi in log shell có thể tiếp tục. Nếu muốn dừng, cần thiết kế đường `exit`/cờ hủy và cleanup rõ ràng, ví dụ handler gọi `exit 143` để EXIT trap xử lý.

### Bài 10 — Giữ mã lỗi gốc trong cleanup

```bash
cleanup() {
  printf 'cleanup\n'
  exit $?
}
```

**Câu hỏi:** Vì sao có thể báo `0` dù tác vụ chính vừa lỗi?

**Đáp án:** `$?` ở `exit` phản ánh `printf` vừa thành công. Phải chụp mã **trước** dòng log:

```bash
cleanup() {
  status=$?
  printf 'cleanup\n' >&2
  exit "$status"
}
```

Trong trap thực cần tránh đệ quy và xác định thứ tự dọn tài nguyên. Đây là ví dụ tối giản chỉ minh họa việc bảo toàn trạng thái.

### Bài 11 — Vì sao cleanup không bảo đảm sau SIGKILL?

Một script tạo file tạm rồi có `trap cleanup EXIT`. Sau đó hệ thống cưỡng bức kết thúc script bằng SIGKILL.

**Đáp án:** Tiến trình không có cơ hội chạy `EXIT` trap khi bị SIGKILL. File tạm có thể còn sót. Cần cơ chế phục hồi/thu gom bên ngoài, không coi trap là giao dịch nguyên tử hay bảo đảm cleanup dưới mọi tình huống.

### Bài 12 — Parent thoát, child vẫn chạy?

**Đáp án:** Có thể. Dừng một PID cha không tự bảo đảm mọi child ở process group/session khác cũng nhận tín hiệu. Cần một mô hình quản lý lifecycle của nhóm công việc: định danh từng child, signal forwarding, `wait`, supervisor/job/container được cấu hình phù hợp.

### Bài 13 — `SIGPIPE` có luôn là lỗi dữ liệu?

```bash
some_producer | head -n 1
```

**Đáp án:** Không. `head` có thể chủ động đọc một dòng rồi đóng đầu đọc; producer còn ghi có thể gặp `SIGPIPE`/`EPIPE`. Kết quả có thể **đúng mục tiêu** dù mã pipeline khác `0` khi bật `pipefail`. Nhưng nếu consumer đóng vì lỗi thật thì phải xem log/mã từng stage, không bỏ qua mọi broken pipe.

### Bài 14 — Windows `Stop-Process -Force` có tương đương SIGKILL?

**Đáp án:** Không nên xem là ánh xạ 1–1. `Stop-Process` dùng cơ chế Windows/PowerShell; `-Force` không biến nó thành một signal POSIX và có ý nghĩa xử lý xác nhận theo cmdlet. Muốn dừng dịch vụ có cleanup, ưu tiên giao diện stop chính thức thay vì Stop-Process trực tiếp.

### Bài 15 — Vì sao `try/finally` không đủ để bảo vệ dữ liệu?

**Đáp án:** `finally` là công cụ cleanup hữu ích khi runtime còn kiểm soát luồng thực thi. Nó không bảo đảm được gọi nếu tiến trình bị hệ điều hành cưỡng bức chấm dứt, máy mất điện hoặc ứng dụng crash bất ngờ. Dữ liệu cần giao dịch, ghi tệp an toàn, backup/recovery hoặc chiến lược idempotent phù hợp.

### Bài 16 — Quy trình xử lý tiến trình treo

**Yêu cầu:** Nêu quy trình hành động mà không gửi kill tới PID không xác định.

**Đáp án:** Xác minh job/process owner và quyền; ưu tiên stop API/service manager; gửi yêu cầu dừng có thể xử lý đến đúng phạm vi nếu cần; theo dõi và đợi theo runbook; kiểm tra child/file lock/trạng thái; chỉ dùng biện pháp cưỡng bức khi được phép và đã cân nhắc mất dữ liệu; cuối cùng xác nhận cleanup/recovery và ghi lại mã thoát/log.

## 19. Ghi nhớ

- **Ctrl+C, SIGTERM và SIGKILL không giống nhau**. Trên Unix, Ctrl+C thường gửi `SIGINT` tới foreground process group; `SIGTERM` có thể được xử lý; `SIGKILL` không thể bị trap hay bỏ qua.
- **Đúng đích quan trọng hơn cú pháp gửi tín hiệu.** PID, job ID, process group và child tree khác nhau; không dùng `kill 0`, PID âm, `pkill` theo tên rộng hay `taskkill /F /T` mà chưa xác minh phạm vi và quyền.
- **Signal được gửi không đồng nghĩa tiến trình đã dừng.** Dùng `wait` cho child/job shell có thể quản lý, theo dõi supervisor và kiểm tra health/exit status.
- **`trap EXIT` giúp cleanup trên nhiều đường thoát**, nhưng không chạy sau SIGKILL, crash hoặc mất điện. Cleanup cần giới hạn phạm vi, nên idempotent và phải có chiến lược phục hồi ngoài tiến trình.
- **Lưu `$?` trước khi log hoặc dọn dẹp**, nhất là trong trap; không để `printf`, `rm` hoặc một lệnh mới che mã lỗi ban đầu. Mã `130`/`143`/`137` thường thấy trong Bash là quy ước, không phải ý nghĩa bất biến trên mọi hệ.
- **Parent và child có vòng đời riêng.** Dừng parent không tự động dừng toàn cây; Ctrl+C ở terminal có thể ảnh hưởng cả foreground group. Pipeline và `SIGPIPE` cần được diễn giải theo mục tiêu xử lý dữ liệu.
- **PowerShell/CMD trên Windows có cơ chế điều khiển khác POSIX signals**. `Stop-Process`, `taskkill`, Ctrl+C và `try/finally` không thể thay thế máy móc cho Bash `kill`/`trap`.
- **Khi có dữ liệu quan trọng, ưu tiên graceful shutdown và runbook**, xác minh danh tính tiến trình, dừng nhận việc mới, chờ cleanup, chỉ cưỡng bức khi cần và kiểm tra khả năng phục hồi sau đó.
