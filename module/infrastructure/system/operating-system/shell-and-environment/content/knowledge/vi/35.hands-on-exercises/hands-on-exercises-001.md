# Vẽ quan hệ terminal, shell và các tiến trình con

Khi bạn mở một tab terminal, gõ `sleep 5` rồi nhấn Enter, **ai** đọc phím? **Ai** hiểu dòng lệnh? **Process nào** chạy `sleep`? Nếu nhấn Ctrl+C, tín hiệu đi đến đâu? Khi gõ `printf 'a\n' | tr a b`, hai chương trình được nối với nhau như thế nào? Và tại sao một lệnh chạy trong cửa sổ PowerShell, Bash qua WSL hoặc SSH remote lại tạo ra **những cây tiến trình khác nhau**?

Đó là những câu hỏi cần trả lời được bằng **sơ đồ có kiểm chứng**, thay vì xem tất cả là một thứ gọi chung là “terminal”.

Trong chương **Thực hành** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này hướng dẫn bạn **tự vẽ và đọc sơ đồ quan hệ terminal – shell – process con**. Kiến thức được nối với các kỹ năng shell, đường dẫn, quoting, environment, `PATH`, stdin/stdout/stderr, pipeline, exit status, script, background job và Bash/PowerShell để phục vụ tự động hóa đáng tin cậy.

**Sau bài học, bạn sẽ có thể:**

- Phân biệt terminal emulator, pseudo-terminal, shell, process và executable.
- Vẽ **hai kiểu sơ đồ độc lập**: cây cha–con theo PID/PPID và đồ thị luồng dữ liệu stdin/stdout/stderr.
- Quan sát PID, PPID, TTY, process group và session trên hệ có công cụ hỗ trợ, rồi đối chiếu với sơ đồ.
- Giải thích những tình huống command là **shell builtin**, external executable, subshell, pipeline, script, `exec` hoặc background job.
- Mô tả foreground/background, terminal-generated signals, job control, `wait` và exit status.
- So sánh sơ đồ Bash trên Unix với PowerShell, Windows Terminal/CMD, WSL, SSH và IDE integrated terminal.
- Tạo bộ sơ đồ và ghi chú kỹ thuật phản ánh **thực tế đã quan sát**, không tự điền những PID hoặc quan hệ không có bằng chứng.

> **Giới hạn an toàn:** Chỉ dùng lệnh quan sát hoặc child ngắn hạn do bạn tự tạo. Không `kill` các PID không thuộc phiên thực hành, không dừng service dùng chung, không sửa profile/`PATH` hệ thống và không ghi secrets vào output/log.

## 1. Đầu ra cần nộp của một bài thực hành vẽ sơ đồ

Mỗi bài vẽ nên có **bốn thành phần**:

1. **Process tree:** process nào là cha/con, PID và PPID nào được xác nhận.
2. **Terminal/data flow:** phím/hiển thị đi qua terminal interface nào; stdin/stdout/stderr nối đến đâu.
3. **Lifecycle:** process được tạo, chuyển foreground/background, chờ/thoát hoặc bị signal như thế nào.
4. **Bằng chứng và giả định:** câu lệnh quan sát, thời điểm chụp, hệ điều hành/shell, điều chưa chắc chắn.

Ví dụ một kết quả đơn giản:

```text
Môi trường: Bash tương tác trên Unix, có PTY
Quan sát: shell PID 4100, child PID 4120 (số minh họa)

  [terminal interface]
          |
  [Bash PID 4100]
          |
          +--- [sleep PID 4120]

stdin/stdout/stderr: sleep kế thừa fd 0/1/2 từ shell, trỏ tới PTY
trạng thái: Bash chờ foreground job; sleep thoát rồi Bash nhận quyền nhập lệnh
```

**Đừng chép PID minh họa thành PID thật.** Trong thực tế, terminal frontend và shell có thể không phải parent trực tiếp theo hệ điều hành; dấu nối ở hình cần được gắn nhãn là **quan hệ giao tiếp** hoặc **quan hệ cha–con** để không đánh đồng hai loại.

## 2. Ba vai trò cơ bản: terminal, shell và command

| Thành phần | Vai trò | Điều nó **không** nhất thiết làm |
| --- | --- | --- |
| **Terminal emulator** | Giao diện hiển thị/nhận bàn phím, phối hợp với terminal backend | Không nhất thiết tự phân tích `grep ... \| sort ...` |
| **Terminal/PTY backend** | Chuyển luồng ký tự, terminal control và tín hiệu theo OS | Không nhất thiết là parent trực tiếp của shell |
| **Shell** | Parse command line, expansion, redirection, pipeline, chọn executable, quản lý jobs | Không bắt buộc tạo process con cho mọi builtin |
| **External command** | Chương trình được spawn/exec hoặc gọi qua runtime | Không nhất thiết có giao diện terminal riêng |
| **Shell builtin/function** | Logic thực hiện trong shell hoặc môi trường shell tùy ngữ cảnh | Không luôn tạo executable/process riêng |

Ví dụ: khi gõ `pwd` trong Bash, lệnh có thể là **builtin của chính Bash**, không cần một process `pwd` ngoài. Khi gõ `/bin/pwd`, có thể là external executable. Đối với `cd`, thay working directory của **shell hiện tại** là lý do người dùng thường chạy builtin `cd`.

## 3. Đừng dùng một mũi tên cho mọi quan hệ

Một sơ đồ chuẩn nên dùng nhiều loại cạnh:

```mermaid
flowchart LR
    K["Bàn phím"] -->|input| T["Terminal frontend"]
    T <-->|PTY / terminal I/O| S["Shell"]
    S -->|spawn/exec child| P["External process"]
    S -->|set up pipe| Q["Second process"]
    P -->|stdout qua pipe| Q
```

Trong hình này, `T ↔ S` biểu diễn **giao tiếp terminal**, còn `S → P` biểu diễn **quan hệ tạo process**. Đừng hiểu rằng terminal frontend luôn là PPID của shell. Nhiều terminal dùng launcher, broker, console host, SSH server hoặc service trung gian.

## 4. Quy ước ký hiệu nhất quán khi vẽ bằng tay

Sử dụng chú giải:

```text
[PID 123 | bash]          : process
[PTY /dev/pts/N]          : terminal interface (không phải process userland)
A --spawn--> B            : A tạo B hoặc là parent được quan sát
A ~~~data~~~> B           : chuyển byte/record dữ liệu
A --signal--> B           : signal/control event
A ==wait==> B             : chờ B kết thúc
[?]                       : chưa đủ bằng chứng
```

**Ghi rõ namespace của PID** khi so sánh Windows/WSL/container. Hai process cùng số PID trên hai namespace khác nhau **không có nghĩa cùng process**.

Không vẽ stdin/stdout/stderr như “process con”; chúng là **luồng/file descriptors hoặc handles**, không phải process.

## 5. PID, PPID, process group, session và TTY

Các khái niệm POSIX thường dùng để quan sát:

| Trường | Ý nghĩa thực tế |
| --- | --- |
| PID | ID của process trong phạm vi namespace được quan sát |
| PPID | PID của process cha hiện tại (có thể thay khi reparent) |
| PGID | ID process group; rất quan trọng cho job control |
| SID | ID session; nhiều process groups có thể thuộc cùng một session |
| TTY | Controlling terminal nếu process có; không phải process |
| FD 0 | stdin |
| FD 1 | stdout |
| FD 2 | stderr |
| Exit status | Kết quả lệnh/process theo hợp đồng shell/OS |

Một **process group** không phải cây PPID. Hai process là siblings trong cây cha–con vẫn có thể nằm **cùng process group** để tạo thành một foreground pipeline job.

Đối với một process đã thoát, PID có thể được OS tái sử dụng. Vì thế sơ đồ phải ghi **thời điểm** và không coi PID là định danh toàn cục vĩnh viễn.

## 6. Mô hình terminal trên Unix: phía giao diện và phía shell

Trong một phiên terminal GUI trên Unix hiện đại, thường có mô hình:

```mermaid
flowchart TB
    U["Người dùng"] <-->|gõ phím / xem màn hình| T["Terminal emulator"]
    T <-->|PTY master| P["PTY kernel subsystem"]
    P <-->|PTY slave /dev/pts/N| B["Bash hoặc Zsh"]
    B --> C["Child executable"]
    P -. "terminal control" .-> C
```

Terminal emulator thường giao tiếp với **đầu master** của PTY, còn shell và child được nối với **đầu slave** qua file descriptors/controlling terminal. Khi một process gửi bytes ra PTY, frontend có thể hiển thị chúng. Khi người dùng gõ, terminal line discipline và cài đặt terminal ảnh hưởng cách bytes đến stdin.

**Kernel PTY subsystem không phải một process cha** có PID trong cây `ps`. Một frontend có thể dùng helper/broker; vì vậy mối nối PTY không chứng minh `PPID(shell) = PID(terminal emulator)`.

## 7. Bắt đầu quan sát: định danh shell thật

Trong **Bash tương tác**:

```bash
printf 'shell PID=%s\n' "$$"
printf 'parent PID=%s\n' "$PPID"
printf 'shell flags=%s\n' "$-"
tty
```

`$$` thường là PID gắn với shell đang thực thi ngữ cảnh hiện tại; `$PPID` là biến Bash biểu diễn parent PID theo shell. `tty` trả tên terminal được nối với standard input, hoặc báo không có TTY khi chạy qua pipe/CI.

Ghi bảng:

| Field | Ví dụ giả | Bạn phải điền |
| --- | --- | --- |
| Shell PID | `4100` | Giá trị thật |
| Parent PID | `4000` | Giá trị thật |
| Terminal path | `/dev/pts/2` | Giá trị thật hoặc “not a tty” |
| Shell flags | `himBHs` | Giá trị của phiên chạy |

Các giá trị trong bảng chỉ là **giả lập**. `$$` trong một số Bash subshell có điểm đặc biệt sẽ được giải thích sau; để quan sát process đang chạy có thể cần `BASHPID` hoặc `ps`.

## 8. Dùng `ps` để đối chiếu PID và PPID

Trên Linux/macOS/Unix có phiên `ps` phù hợp, thử:

```bash
ps -o pid,ppid,pgid,sid,tty,stat,comm -p "$$"
```

Một bản `ps` có thể không hỗ trợ mọi trường/viết tắt, nhất là BusyBox hoặc BSD variant; hãy điều chỉnh theo tài liệu của **tool trên máy đích**, không dùng lỗi flag làm bằng chứng process không tồn tại.

Nếu bạn biết PID cha:

```bash
ps -o pid,ppid,tty,comm -p "$PPID"
```

Mỗi dòng `ps` là **một quan sát tại thời điểm lệnh chạy**; cây có thể thay đổi sau khi child thoát. Không thêm một cạnh cha–con chỉ vì hai process có tên giống nhau.

## 9. Quan sát process ngắn hạn mà không phải đoán PID

Một chương trình như `sleep` giúp tạo child có vòng đời dễ đo:

```bash
sleep 10 &
child_pid=$!
printf 'observed child=%s shell=%s\n' "$child_pid" "$$"
ps -o pid,ppid,pgid,sid,tty,comm -p "$child_pid"
wait "$child_pid"
printf 'child exit=%s\n' "$?"
```

`&` đưa job vào background để shell tiếp tục nhận lệnh; `$!` lấy PID của **job gần nhất được đưa vào background** theo quy tắc Bash. `wait` chờ child do shell quản lý và trả status. Một số hệ có hỗ trợ khác nhau cho `ps -o`; nếu command quan sát lỗi, kiểm đúng `ps` variant.

**Không chạy thêm một command background trước khi lưu `$!`**, vì lúc đó có thể lấy ID của job khác. Không chạy `kill -9` chỉ để kết thúc demo: `sleep 10` tự kết thúc sau thời gian ngắn và được `wait` thu hồi.

Sơ đồ dự kiến trên Bash thông thường:

```text
[Bash PID=S] --spawn--> [sleep PID=C]
       |                    |
       +====wait===========>+

PTY: Bash có thể là shell tương tác, còn sleep chạy trong background job
PGID: tùy job control/mode shell; không tự giả định PGID bằng PPID
```

## 10. Shell builtin: không nhất thiết xuất hiện child process

So sánh hai lệnh:

```bash
pwd
/bin/pwd
```

Trên các hệ có `/bin/pwd`, lệnh thứ nhất có thể chạy builtin Bash; lệnh thứ hai chỉ định executable ngoài. Để nhận diện:

```bash
type -a pwd
type -a cd
```

Không phải mọi Unix đặt `pwd` tại `/bin/pwd`; một số có `/usr/bin/pwd`. Nếu cần quan sát executable ngoài, tìm đường dẫn bằng cơ chế tin cậy và ghi rõ đường dẫn được thực thi.

Sơ đồ:

```text
Lệnh builtin cd:
[Bash PID S] -- executes builtin in shell state

Lệnh external pwd:
[Bash PID S] --spawn--> [pwd PID C] --exit--> [Bash tiếp tục]
```

Một builtin **trong pipeline hoặc subshell** có thể chạy trong một subshell process, không còn là thao tác lên state của shell cha. Vì thế quy tắc “builtin không tạo process” chỉ là **trường hợp đơn giản**, không đúng cho mọi context.

## 11. Cây PPID không cho biết luồng dữ liệu

Xét:

```bash
printf 'a\n' | tr a b
```

Trong nhiều Bash phiên, cả hai stage được shell tạo ra và có thể là **hai child của cùng shell**. Nhưng bytes in từ `printf` chảy qua một pipe tới stdin của `tr`. Nếu vẽ chỉ bằng nhánh PPID, bạn sẽ bỏ lỡ phần pipeline.

Hai hình cần tách:

```text
Process tree (minh họa):
     [bash PID=S]
        /      \
 [stage 1]   [stage 2]

Data-flow graph:
 [printf stdout] --pipe bytes--> [tr stdin]
      [tr stdout] ---------> [PTY / terminal output]
```

Mọi stage có thể không là một process riêng trong từng tối ưu hóa của shell hoặc khi có builtin; đặc biệt `lastpipe` trong Bash non-interactive có thể khiến stage cuối chạy trong shell hiện tại. **Đo bằng công cụ trên hệ đích**, không khẳng định cấu trúc duy nhất cho mọi phiên bản Bash.

## 12. Đường đi stdin, stdout, stderr

Một process Unix thường có ba file descriptors chuẩn:

| FD | Tên | Vai trò điển hình |
| --- | --- | --- |
| `0` | stdin | Nhận input bytes |
| `1` | stdout | Phát kết quả chuẩn |
| `2` | stderr | Phát chẩn đoán/lỗi |

Khi một command chạy trực tiếp từ interactive shell, FD 0/1/2 **thường** trỏ tới terminal. Nhưng redirection thay đổi các kết nối đó **cho command được thực thi**, không biến terminal thành child process.

Ví dụ:

```bash
printf 'hello\n' > ./demo-output.txt
```

Nếu bạn chạy lệnh trên **thư mục thử do mình sở hữu**, shell mở file đích cho stdout thay vì PTY. Không chạy với tên file đang được ứng dụng sử dụng: dấu `>` có thể **truncate nội dung trước khi command hoàn tất**.

## 13. Redirection là cạnh I/O, không phải cạnh tạo process

Với:

```bash
grep -F 'needle' ./demo-input.txt > ./demo-output.txt 2> ./demo-error.txt
```

Sơ đồ I/O:

```mermaid
flowchart LR
    F["demo-input.txt"] -->|"read by grep"| G["grep process"]
    G -->|"fd 1 stdout"| O["demo-output.txt"]
    G -->|"fd 2 stderr"| E["demo-error.txt"]
    B["Bash shell"] -->|"spawn + set up redirections"| G
```

**Không tự vẽ ba process khác nhau cho ba file**. File là đối tượng filesystem; FD là điểm nối từ process tới file/pipe/PTY. Trong thực tế, shell có thể mở descriptors trước khi exec, và một open/truncate lỗi có thể làm command chưa được chạy.

Nếu input là file thật và bạn chỉ đang học sơ đồ, hãy thay bằng fixture giả. Khi kiểm program behavior, ghi rõ **đường dẫn absolute của mỗi file**, không dùng CWD không xác định.

## 14. Thứ tự redirection cũng thay đổi sơ đồ

Trên những shell hỗ trợ các phép redirect tương ứng:

```bash
# Chỉ minh họa parser, không gọi tool sửa file:
# command >output.log 2>&1
# command 2>&1 >output.log
```

Hai câu khác nhau:

| Thứ tự | Kết quả thường thấy |
| --- | --- |
| `>output.log 2>&1` | FD 1 trỏ file, FD 2 được nối theo FD 1, thường cả hai vào file |
| `2>&1 >output.log` | FD 2 sao chép **stdout cũ**, rồi FD 1 chuyển sang file; stderr vẫn ở nơi stdout cũ trỏ tới |

Vẽ thứ tự bằng **hai bước cập nhật FD** chứ không chỉ vẽ mũi tên cuối cùng theo mắt nhìn. Đây là ví dụ rõ rằng **shell parse và thiết lập I/O topology trước khi command chạy**.

Với CI logs có dữ liệu nhạy cảm, không hợp nhất stderr/stdout vô điều kiện rồi parse như JSON. Tách kênh dữ liệu và chẩn đoán theo hợp đồng.

## 15. Pipeline có ít nhất hai tầng sơ đồ

Một pipeline:

```bash
printf '%s\n' apple banana cherry | grep -F a | sort
```

Sơ đồ **dữ liệu**:

```mermaid
flowchart LR
    P["printf"] -->|"stdout → stdin"| G["grep -F a"]
    G -->|"stdout → stdin"| S["sort"]
    S -->|"stdout"| T["Terminal"]
    G -. "stderr" .-> T
    S -. "stderr" .-> T
```

Sơ đồ **quan hệ process** thường gồm shell và các pipeline stages; tuy nhiên một số stage là builtin/chạy trong ngữ cảnh shell tùy mode. Sơ đồ job còn có thể bao gồm **cùng PGID** nhưng các process là siblings.

**Điểm không được nhầm:** đầu ra của `printf` **không tự chuyển thành command line arguments của `grep`**; chúng là bytes truyền qua stdin. Pipe không có chức năng parse shell syntax một lần nữa.

## 16. Các process trong pipeline có thể chạy đồng thời

Pipe không phải quy trình “chạy A xong rồi chạy B”. Shell thường thiết lập pipe và khởi chạy các stages để chúng **đọc/ghi đồng thời**, với backpressure do buffer pipe.

```text
time ---> 
stage A: [write------block?----finish]
stage B:    [read/process---------finish]

pipe buffer:  bytes đang đợi đọc
```

Nếu stage đọc chậm, stage ghi có thể block khi buffer đầy. Nếu stage đọc kết thúc sớm và đóng đầu đọc, stage ghi có thể nhận `SIGPIPE` hoặc báo lỗi ghi tùy runtime.

Vẽ pipeline như một dãy **kết nối byte streams**, không phải lời gọi function truyền một chuỗi hoàn chỉnh từ A sang B.

## 17. Exit status của pipeline cần ghi theo quy tắc shell

Bash mặc định thường trả status của **stage cuối** trong pipeline; khi bật `pipefail`, status của pipeline phản ánh một stage lỗi theo quy tắc Bash.

```bash
set +o pipefail
false | true
printf 'pipeline status=%s\n' "$?"

set -o pipefail
false | true
printf 'pipeline with pipefail status=%s\n' "$?"
```

Lệnh trên chỉ chạy `false`/`true` vô hại trong **shell thử**, nhưng `set -o pipefail` thay option của shell hiện tại; có thể chạy trong một subshell/group test để không để lại thay đổi.

Trên Bash, `PIPESTATUS` cung cấp statuses từng pipeline stage, nhưng **bị cập nhật bởi lệnh tiếp theo**. Phải lưu ngay:

```bash
false | true
stages=( "${PIPESTATUS[@]}" )
printf 'stage statuses: %s\n' "${stages[*]}"
```

`PIPESTATUS` và `pipefail` không phải POSIX `sh` portable mọi nơi. Vẽ sơ đồ **process stages và điểm thu hồi status** theo đúng shell/runtime đang được thử.

## 18. Subshell: shell con có trạng thái riêng

Trong Bash, dấu ngoặc tròn tạo một **subshell environment**:

```bash
DEMO_LEVEL=parent
(
    DEMO_LEVEL=child
    printf 'inside=%s\n' "$DEMO_LEVEL"
)
printf 'outside=%s\n' "$DEMO_LEVEL"
```

Đầu ra:

```text
inside=child
outside=parent
```

Một sơ đồ thông thường:

```text
[Bash parent] ----subshell execution----> [Bash child context]
     |                                         |
     +--- state DEMO_LEVEL=parent              +--- DEMO_LEVEL=child
```

Shell có thể thực thi/ tối ưu các ngữ cảnh subshell theo implementation; về **ngữ nghĩa**, thay đổi biến/CWD trong subshell không đi ngược về shell parent. Đừng dùng chỉ một hình PID để thay cho sự thật về **scope**.

## 19. `$$` và `BASHPID` không phải lúc nào giống nhau

Trong Bash:

```bash
printf 'outer: $$=%s BASHPID=%s\n' "$$" "${BASHPID-unavailable}"
(
    printf 'inner: $$=%s BASHPID=%s\n' "$$" "${BASHPID-unavailable}"
)
```

Trong nhiều phiên Bash, `$$` **vẫn biểu diễn PID của shell gốc trong ngữ cảnh subshell**, còn `BASHPID` phản ánh PID của Bash process đang chạy ở thời điểm expansion. Do đó:

```text
outer: $$=5000 BASHPID=5000
inner: $$=5000 BASHPID=5001  (PID ví dụ)
```

Nếu bạn muốn vẽ parent–child thực tế của subshell, không dùng riêng `$$` như bằng chứng PID mới. `BASHPID` là **Bash-specific**, không có sẵn trong mọi `sh`. Có thể kết hợp `ps` nếu cần quan sát trên OS đích.

**Tính tương thích:** `BASHPID` có thể không tồn tại trên các phiên Bash cũ, chẳng hạn Bash 3.2 đi kèm một số hệ macOS. Các ví dụ dùng `${BASHPID-unavailable}` để hiển thị rõ tình trạng không hỗ trợ; khi thiếu biến này, dùng các quan sát `ps` hoặc tạo child external độc lập để xác định PID thay vì điền số giả.

## 20. Command substitution không phải “trả kết quả qua environment”

Ví dụ:

```bash
value=$(printf '%s' 'hello')
printf 'value=<%s>\n' "$value"
```

Command substitution `$(...)` thường chạy command trong subshell environment và **capture stdout**, sau đó shell dùng nội dung để tạo giá trị biến. Đây là **data flow từ stdout về shell**, không phải child sửa biến của parent.

Điểm quan trọng:

- Trailing newline trong output command substitution bị loại bỏ theo quy tắc shell.
- Nếu không quote `"$value"`, word splitting và globbing có thể tiếp tục làm thay đổi argv.
- Một command substitution có thể tạo process hoặc được shell tối ưu trong trường hợp builtin; không suy PPID từ cú pháp mà không quan sát.
- Stderr không tự trở thành nội dung biến nếu không được redirection.

Vẽ một cạnh **stdout capture** từ command vào phần expansion của shell; không vẽ cạnh child → parent **environment assignment**.

## 21. `exec` thay process image, không phải spawn thông thường

Một shell có thể dùng `exec` để **thay chính process image của nó** bằng chương trình khác, không tạo thêm process Unix theo kiểu fork+exec thông thường.

**Không thử `exec` trong interactive shell đang làm việc**, vì bạn có thể mất phiên shell đó. Dùng **một child Bash ngắn hạn**:

```bash
bash -c 'printf "child shell PID=%s\n" "$$"; exec sleep 2'
```

Trường hợp điển hình:

```text
Trước exec: [interactive Bash S] --spawn--> [Bash child C]
Sau exec : [interactive Bash S] --parent-> [sleep PID C]
                                              ^ PID thường được giữ
```

`exec` không nhất thiết giữ tất cả file descriptors nếu chúng được đánh dấu close-on-exec hoặc bị redirection, nhưng ở mức process identity nó **thay chương trình trong cùng process**. Trên shell/OS khác, cần đối chiếu với API thực tế.

Đây là lý do khi shell wrapper làm `exec actual-service`, process `actual-service` có thể **mang PID của wrapper**, không xuất hiện thêm một lớp child như người mới học thường vẽ.

## 22. Script chạy như child khác với script được `source`

Giả sử file `demo-script.sh` (chỉ là ví dụ) chứa:

```bash
DEMO_COLOR=blue
printf 'current PID=%s\n' "$$"
```

Hai cách:

```bash
# bash ./demo-script.sh
# . ./demo-script.sh
```

| Cách gọi | Process/scope thường thấy | Ảnh hưởng biến của caller |
| --- | --- | --- |
| `bash ./demo-script.sh` | Một Bash process mới chạy script | Không tự sửa biến caller |
| `. ./demo-script.sh` hoặc `source` | Chạy nội dung trong context shell hiện tại | Có thể sửa biến/CWD của caller |

**Chỉ source code mà bạn tin cậy**: source thực thi shell code, không phải chỉ parse các dòng KEY=VALUE. Khi vẽ cây, hành vi `source` đơn giản không cần vẽ một script process riêng; nhưng script có thể tự gọi external commands tạo children.

## 23. Foreground job: ai nhận quyền tương tác terminal?

Trong Unix shell có job control, foreground process group thường là nhóm process được terminal hướng tới khi xử lý tương tác. Khi bạn chạy `sleep 4` ở foreground:

```text
T0: [Bash] đọc command line từ terminal
T1: [Bash] chuẩn bị child, đưa job group vào foreground
T2: [sleep] chạy; [Bash] chờ job
T3: [sleep] thoát; Bash nhận lại foreground và in prompt
```

```mermaid
flowchart TB
    T["PTY terminal"] -->|"foreground group tại T1"| J["Job: sleep"]
    B["Bash"] -->|"spawn + wait"| J
    J -->|"exit status"| B
    B -->|"prompt sau khi job kết thúc"| T
```

Sơ đồ này biểu diễn **quyền điều khiển terminal theo thời gian**, không chỉ PPID. Shell có thể disable job control ở non-interactive mode, nên PGID/foreground behavior cần được kiểm thay vì sao chép một mô hình cho mọi shell.

## 24. Background job không đồng nghĩa process không có terminal

Trong Bash tương tác:

```bash
sleep 5 &
job_pid=$!
jobs -l
wait "$job_pid"
```

Shell thường không chờ `sleep` trước khi nhận lệnh tiếp. Nhưng background child vẫn có thể **kế thừa stdout/stderr trỏ tới terminal**; nếu nó ghi dữ liệu, output có thể xuất hiện xen prompt. Background không đồng nghĩa:

- Đã đóng cả ba file descriptors.
- Tách khỏi session/terminal (daemonized).
- Sống mãi sau khi terminal đóng.
- Được OS/service manager theo dõi lâu dài.

Để vẽ đúng, ghi riêng **job foreground/background** và **FD 0/1/2 đang trỏ đâu**. Với background đọc terminal, tùy terminal/job control có thể bị signal hoặc block.

## 25. Ctrl+C là luồng tín hiệu, không phải lời gọi `kill` theo PID shell

Trong Unix PTY với terminal settings mặc định, nhấn **Ctrl+C** thường khiến terminal line discipline tạo **SIGINT cho foreground process group**, không phải một command `kill` do shell parse.

```mermaid
flowchart LR
    K["Ctrl+C"] --> T["Terminal line discipline"]
    T -->|"SIGINT"| G["Foreground PGID"]
    G --> P1["Process A"]
    G --> P2["Process B"]
    B["Interactive shell"] -. "thường chờ/thu status" .-> G
```

Đừng vẽ Ctrl+C gửi luôn tới **mọi process con của shell**. Background jobs có group khác có thể không nhận terminal-generated SIGINT. Chương trình còn có thể bắt/ignore signal hoặc chạy với terminal ở chế độ khác.

Một pipeline gồm nhiều processes trong cùng foreground group thường cùng chịu ảnh hưởng signal, nhưng đây là **quy tắc process group**, không phải quan hệ parent–child.

## 26. Ctrl+Z, `jobs`, `fg` và `bg` thuộc job control

Trong shell tương tác có job control, Ctrl+Z thường khiến terminal gửi **SIGTSTP** cho foreground group; job có thể chuyển sang stopped. Sau đó `jobs` hiển thị job state, `fg` đưa job về foreground, `bg` tiếp tục job ở background nếu shell hỗ trợ.

```text
Foreground running --Ctrl+Z/SIGTSTP--> Stopped
Stopped --bg/SIGCONT--> Background running
Stopped --fg/SIGCONT--> Foreground running
Running --exit--> Terminated
```

Không thử những thao tác này trên process quan trọng hoặc trong CI. Một shell không có job control (ví dụ nhiều non-interactive scripts) có thể không có cùng mô hình foreground/stopped jobs.

**Job ID** như `%1` là identifier quản lý bởi shell, **không đồng nhất với PID**; một pipeline job có thể chứa nhiều PIDs.

## 27. `wait`, zombie và vòng đời của child

Trên Unix, một child sau khi thoát có thể lưu lại thông tin exit status trong một thời gian để parent thu hồi bằng API `wait`. Trong khoảng đó, một số hệ hiển thị process ở trạng thái **zombie**, không còn đang chạy code.

Sơ đồ lifecycle:

```text
parent creates child
         |
         v
      Running  --> Exited
                    |
                    v
            Exit status chờ parent collect
                    |
                wait / reap
                    |
                 Reclaimed
```

Không khẳng định mọi process đã thoát nhất thiết quan sát được zombie: nó có thể được reaped rất nhanh. Khi parent thoát mà child còn sống, child có thể được **reparented** theo cơ chế OS/container và được process/subreaper khác thu hồi.

`wait "$pid"` trong Bash chỉ hợp lệ theo phạm vi những child/jobs shell đó có thể chờ; không dùng `wait` để chờ **một PID bất kỳ do process khác tạo**. Khi điều tra zombie hoặc orphan, ghi rõ namespace, current PPID và thời điểm.

## 28. Một process con có thể tiếp tục sau khi shell gốc kết thúc

Một shell có thể thoát khi child chưa xong; chuyện child tiếp tục, nhận HUP, được thu hồi hay bị dừng tùy OS, terminal/session, job-control settings, shell behavior, service manager và cách process được tạo.

Không đưa ra một quy tắc đơn giản kiểu “dấu `&` chắc chắn chạy mãi sau khi đóng terminal” hoặc “đóng terminal luôn giết mọi child”. Cả hai đều sai trong nhiều môi trường.

Một cây có thể đổi:

```text
T0: [shell S] --> [child C]
T1: [shell S exits]
T2: [supervisor/subreaper R] --> [child C]   (nếu C còn sống)
```

Vì vậy **PPID là thông tin tại thời điểm quan sát**, không phải bản ghi lịch sử bất biến của ai tạo child lúc đầu.

Muốn chạy công việc lâu dài, dùng **job runner hoặc service manager đúng hệ** (systemd, Windows Task Scheduler, CI orchestration, v.v.) thay vì trông cậy vào terminal session cá nhân.

## 29. Environment và working directory truyền theo chiều nào?

Trong Bash:

```bash
export DEMO_MODE=parent
(
    export DEMO_MODE=child
    cd /tmp || exit 1
    printf 'child sees mode=%s\n' "$DEMO_MODE"
)
printf 'parent still sees mode=%s\n' "$DEMO_MODE"
```

Đây là ví dụ **chạy trong subshell**; `cd /tmp` chỉ hoạt động trên hệ có directory đó. Parent không tự nhận thay đổi environment hoặc CWD từ subshell.

Sơ đồ:

```mermaid
flowchart LR
    P["Parent shell env: DEMO_MODE=parent"] -->|"copy/inherit environment"| C["Subshell env: DEMO_MODE=parent"]
    C -->|"local overwrite"| D["Subshell env: DEMO_MODE=child"]
    D -. "không cập nhật ngược" .-> P
```

Một child được tạo **sau khi parent đổi biến** có thể nhận snapshot mới; child đã chạy thì không tự đồng bộ khi parent gán lại. Biến chưa `export` trong Bash không tự xuất hiện trong environment của external program.

## 30. Đường dẫn và `PATH` quyết định executable nào được vẽ

Nếu gõ:

```bash
python3 -V
```

shell có thể tìm `python3` dựa trên `PATH`, builtin/function/alias resolution và cache. Mỗi shell, virtualenv hoặc container có thể chọn chương trình khác. Xác định bằng:

```bash
type -a python3
command -v python3
```

Trong sơ đồ, nên ghi **đường dẫn executable đã được xác minh**, không chỉ một nhãn `python3`. Ví dụ:

```text
[bash PID S]
    |
    +--> [Python interpreter PID C, executable=...]
```

Không tự chạy executable lạ nằm đầu PATH trên workspace chưa tin cậy. `command -v` là công cụ chẩn đoán, **không chứng minh binary an toàn**, và có thể trả về shell function/builtin tùy tên lệnh.

## 31. Script không nhất thiết tạo “mỗi dòng một process”

Xét script Bash:

```bash
#!/usr/bin/env bash
label='demo'
printf '%s\n' "$label"
pwd
sleep 1
```

`label=...` là assignment trong shell; `printf` và `pwd` có thể là builtin; `sleep` thường là external executable. Một cách vẽ thận trọng:

```text
[Bash script process]
   |-- variable assignment, builtin printf/pwd (trong shell process)
   +-- spawn external sleep --> [sleep process] --> exit
```

Không vẽ ba processes chỉ vì script có ba câu lệnh. Nếu một builtin được đặt trong pipeline/command substitution, hành vi tạo subshell có thể khác.

Tương tự, một script được `source` trong interactive shell có thể thực thi trong **chính shell đang tương tác**, không tạo riêng script process.

## 32. Phân biệt call graph của function và process tree

Một function:

```bash
show_label() {
    printf 'label=%s\n' "$1"
}
show_label demo
```

thường chỉ tạo một cạnh **lời gọi function trong cùng shell process**, không tạo một OS process mới.

```text
Call graph:
main Bash code -> show_label() -> printf builtin

Process tree:
[Bash PID S]  (không có child bắt buộc)
```

Function có thể gọi `sleep`/`grep` bên trong và tạo child thật. Khi vẽ, ghi rõ **nút function là nút logic trong code**, khác nút process có PID.

Trong PowerShell cũng vậy: gọi một function không tự bằng `Start-Process` hay `Start-Job`.

## 33. Windows Terminal: giao diện không đồng nhất với PowerShell

Trên Windows, một tab **Windows Terminal** có thể chứa PowerShell, CMD, WSL hoặc executable khác. Windows Terminal là frontend terminal, không phải ngôn ngữ shell.

Windows có kiến trúc console/ConPTY với các thành phần như Windows Terminal frontend, console host/backend và process CLI. **Chi tiết process tree phụ thuộc launcher, Windows version, chế độ kết nối và broker**, nên không khẳng định mọi tab có:

```text
WindowsTerminal.exe -> conhost.exe -> powershell.exe
```

như một cây PPID bắt buộc. Đó chỉ có thể là một mô hình giao tiếp sơ lược, **không phải bằng chứng PPID**.

Sơ đồ logic phù hợp hơn:

```mermaid
flowchart LR
    T["Windows Terminal UI"] <-->|terminal / ConPTY communication| C["Windows console/PTY backend"]
    C <-->|console I/O| P["PowerShell hoặc CMD process"]
    P -->|"spawn"| X["Native Windows executable"]
```

**Bước thực hành:** ghi rõ tab profile khởi chạy chương trình nào, rồi dùng công cụ OS quan sát PID/ParentProcessId nếu cần. Phân biệt đường **I/O** và đường **process parent** ngay trên hình.

## 34. PowerShell: xác định shell process hiện tại

Trong PowerShell:

```powershell
Write-Output ("PowerShell PID={0}" -f $PID)
Write-Output ("Host name={0}" -f $Host.Name)
Write-Output ("Edition={0}" -f $PSVersionTable.PSEdition)
Get-Process -Id $PID | Select-Object Id, ProcessName, StartTime
```

`$PID` là PID của process hosting runspace theo môi trường hiện tại; `$Host` là đối tượng PowerShell host, **không nhất thiết là process terminal frontend**.

`Get-Process` đọc thông tin process theo công cụ PowerShell, không phải cây trực tiếp. Trên Windows, nếu WMI/CIM có sẵn và quyền đọc phù hợp, có thể quan sát parent:

```powershell
Get-CimInstance Win32_Process -Filter "ProcessId=$PID" |
    Select-Object ProcessId, ParentProcessId, Name
```

`Get-CimInstance Win32_Process` là **Windows-specific**. Đừng chạy nó trong PowerShell trên Linux rồi kết luận `$PID` không có parent. Để tránh lộ secrets, không xuất `CommandLine` của mọi process vào logs.

## 35. PowerShell pipeline: các stage không nhất thiết là process

Trong PowerShell:

```powershell
1, 2, 3 | Where-Object { $_ -gt 1 } | ForEach-Object { $_ * 10 }
```

Nhiều pipeline stages là **cmdlets/scriptblocks xử lý objects trong cùng PowerShell process/runspace**, không phải mỗi stage tạo một native process như pipeline Unix commands.

Sơ đồ:

```text
[PowerShell process PID P]
    object pipeline:
        source -> Where-Object -> ForEach-Object

Không cần vẽ ba OS child processes.
```

Khi PowerShell gọi native commands, child processes có thể xuất hiện và dòng bytes/text qua ranh giới native↔PowerShell được xử lý theo runtime/version. Vẽ **object flow** hoặc **byte/text stream** đúng ngữ cảnh, đừng sao chép hình pipeline Bash sang tất cả PowerShell pipelines.

## 36. PowerShell `Start-Job` và `Start-ThreadJob` khác nhau

Ví dụ một background job ngắn hạn, dùng giá trị giả:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    'finished'
}
Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
```

Local background jobs kiểu `Start-Job` thường chạy trong **process PowerShell riêng** theo implementation. `Job.Id` là ID của hệ quản lý jobs PowerShell, **không phải OS PID**; với process detail cần dùng API/job properties phù hợp và quan sát OS.

`Start-ThreadJob`, khi module/tính năng có sẵn, thực thi dưới **thread trong process PowerShell**, không phải mô hình child process giống `Start-Job`. Một PowerShell **runspace** không tự đồng nghĩa một process riêng.

Vẽ:

```text
Start-Job:
[PowerShell parent] -> [background PowerShell process / job]

Start-ThreadJob (nếu có):
[PowerShell process] -> [worker thread/runspace trong cùng process]
```

Không tạo background job không có deadline/cleanup trên hệ dùng chung. Khi chạy thử, chờ, nhận kết quả và remove **chính job do bạn tạo**.

## 37. PowerShell `Start-Process` tạo một process khác, không giống function call

`Start-Process` thường dùng để khởi chạy một chương trình native hoặc chương trình được Windows shell điều phối. Trên hệ khác nhau, cách attach console, tạo window và process relationships có thể khác.

Một mẫu **chỉ mô tả quy trình**, chưa chạy executable bất kỳ:

```powershell
# Sau khi xác minh executable đáng tin và arguments:
# $p = Start-Process -FilePath $approvedExe -PassThru -Wait
# $p.Id
# $p.ExitCode
```

`-PassThru` cho đối tượng process; `-Wait` chờ nó kết thúc theo semantics của PowerShell. Với từng runtime, kiểm `-Wait` có thể chờ descendants hay không và cách exit code được báo. Đừng suy ra rằng dòng `Start-Process` chắc chắn mở **tab terminal mới**; đó là chuyện khác.

Để vẽ cây trên Windows, so sánh `$PID`, process `Id` và `ParentProcessId` được quan sát **trong lúc child còn sống**. Process quá ngắn có thể đã thoát trước khi công cụ quan sát đọc được.

## 38. CMD: `start`, `call` và process mới không đồng nghĩa

Trong CMD, các cú pháp sau mang ý nghĩa khác:

```bat
rem Chỉ minh họa, không thực thi trong bài tự động:
rem echo hello
rem call other-script.cmd
rem start "" notepad.exe
```

- `echo` là nội tại CMD trong ngữ cảnh thông thường, không cần spawn một `echo.exe`.
- `call` có thể gọi batch khác và sau khi trở về tiếp tục batch hiện tại; không tự chứng minh một child OS process mới cho từng dòng.
- `start` là CMD builtin có khả năng bắt đầu một chương trình/window khác; kết quả process tree và console attachment tùy cách gọi.

Lưu ý: trong CMD, argument đầu tiên có dấu quote của `start` có thể được hiểu là **window title**, nên người dùng thường đặt `start "" executable`. Đừng dùng `start` để suy đoán một process sẽ là child mãi mãi hoặc để “daemonize” job có yêu cầu giám sát nghiêm ngặt.

## 39. WSL: vẽ hai không gian process, đừng nối PID tùy tiện

PowerShell gọi:

```powershell
# Đọc-only, chỉ chạy khi WSL/distro đã được cài:
# wsl.exe --exec uname -s
```

`wsl.exe` là **Windows executable**, còn `uname` chạy trong **Linux context** của WSL. Windows process IDs và Linux PIDs ở trong namespace/OS model khác; không sử dụng một mũi tên PPID giữa `wsl.exe` và `uname` chỉ dựa trên một lời gọi command.

Sơ đồ logic:

```mermaid
flowchart LR
    P["PowerShell / Windows PID"] -->|"launch request"| W["wsl.exe / Windows"]
    W -->|"WSL interop boundary"| L["WSL Linux runtime"]
    L -->|"Linux process execution"| U["uname / Linux PID"]
```

Nếu cần cây PPID chính xác, quan sát **Windows side** bằng công cụ Windows và **Linux side** bằng `ps` trong đúng distro; vẽ hai cây riêng cùng một cạnh **interop/launch**, không giả lập PID xuyên kernel.

Một tab WSL trong Windows Terminal cũng tương tự: giao diện terminal không phải bằng chứng rằng Linux shell có PPID là WindowsTerminal.exe theo Linux `ps`.

## 40. SSH: terminal local và PTY remote thuộc hai host

Ví dụ một phiên SSH tương tác:

```text
Host A                                   Host B
[local terminal]                         [remote PTY]
       |                                       |
[local shell] -> [ssh client] ~~network~~> [sshd/session handling]
                                             |
                                         [remote shell]
                                             |
                                         [remote child]
```

**Đường network SSH không phải cạnh parent–child giữa hai OS processes**. Host A và Host B có PID namespaces độc lập. Trong SSH interactive, remote server có thể cấp PTY; trong `ssh host command` không yêu cầu PTY, lệnh remote có thể không có controlling TTY.

Thực hành bằng cách vẽ **hai cây process riêng**, một bên client và một bên server, nối bằng đường network. Tránh dùng `ssh` tới server chưa được phép hoặc in environment/secret từ remote để chỉ phục vụ bài tập.

## 41. IDE integrated terminal và Run/Debug có thể khác cây

Trong IDE, hai thao tác có thể khác:

```text
Integrated terminal:
[IDE] --terminal backend--> [shell] --> [command]

Run/Debug:
[IDE] --debug adapter/launcher--> [application process]
```

Đây là **sơ đồ logic**, không cam kết PPID thực tế của shell hoặc application là process IDE. Một số IDE sử dụng helper/server/broker, remote development, container hoặc WSL; vì thế process tree có thể có lớp trung gian.

Khi so sánh “chạy bằng terminal” và “nhấn Run”, ghi:

- Executable/interpreter path.
- Working directory.
- Process ID và PPID khi còn sống.
- Environment/config source.
- Terminal/console/stdio attachment.
- Debug adapter hoặc wrapper process nếu có bằng chứng.

Không kết luận app không tìm thấy config chỉ vì “cùng IDE”; có thể hai launcher dùng **CWD hoặc environment khác nhau**.

## 42. CI và cron: process không có terminal tương tác vẫn chạy bình thường

Trong CI runner hoặc cron, một shell có thể có stdin là pipe, file, `/dev/null` hoặc một handle khác. Output có thể được thu bởi log collector. Vì vậy:

```bash
tty
```

có thể trả thông báo `not a tty` và exit nonzero. Đây không phải bằng chứng shell không chạy; nó chỉ nói stdin không gắn một controlling terminal theo cách `tty` kiểm tra.

Sơ đồ logic:

```mermaid
flowchart TB
    R["CI runner / scheduler"] -->|"spawn job"| B["Shell non-interactive"]
    B -->|"spawn"| C["Build/test command"]
    C -->|"stdout/stderr"| L["Log collector / file/pipe"]
    D["No interactive terminal"] -. "stdin có thể là null/pipe" .-> C
```

Không thêm một nút terminal emulator giả vào mọi cây CI. **Không có terminal frontend** vẫn có **process tree và I/O streams**.

## 43. Container: PID namespace và PID 1 dễ gây nhầm

Một process có thể thấy PID khác nhau **từ bên trong container** và trên host nếu dùng PID namespaces. Ví dụ `PID 1` trong container có thể là process ứng dụng hoặc init nhỏ, còn từ host process ấy có PID lớn hơn.

Khi vẽ:

```text
Host view:
[runtime/service] ... [container init/app, host PID H]

Container PID namespace:
[PID 1: app/init]
    +-- [PID 7: worker]
```

**Đừng ghép hai cây theo số PID trần**. Dùng namespace/host labels, container ID và mapping do runtime cung cấp khi được phép. PID 1 có đặc điểm xử lý signals/reaping đáng chú ý; trong container, một ứng dụng không reap children có thể để lại zombies.

Container runtime không tự là terminal emulator; `docker exec -it` cấp interactive/TTY behavior khác một background container process.

## 44. Snapshot khác với lịch sử process tạo–thoát

Một lệnh `ps` hay Windows process listing chỉ cho biết **những process còn hiện diện lúc quan sát**. Một command chạy trong vài mili giây có thể tạo child rồi thoát trước khi chụp.

Ba loại bằng chứng:

| Bằng chứng | Quan sát được | Giới hạn |
| --- | --- | --- |
| Snapshot `ps`/Task Manager | PID, PPID, trạng thái hiện tại | Bỏ lỡ child quá ngắn |
| Logs/instrumentation của chính ứng dụng | Thời điểm spawn/exit, argv đã lọc | Phải thiết kế trước; có thể làm lộ thông tin |
| OS tracing/process event tools | Chuỗi sự kiện tạo/thoát | Cần quyền, chi phí, policy và môi trường thích hợp |

Khi lệnh ngắn hơn thời gian quan sát, tạo một **child `sleep` ngắn hạn trong sandbox**, thay vì nâng quyền hoặc bật system-wide tracing chỉ để thấy một PID. Với tác vụ chuyên môn, dùng tracing đúng nền tảng và quy định, không coi sơ đồ là bằng chứng nếu chưa đo.

## 45. Không nhầm quan hệ “quản lý” với parentage

Một CI controller, terminal app, IDE, PowerShell Job object hoặc Kubernetes controller có thể **quản lý** một tác vụ nhưng không phải immediate OS parent của process đang chạy.

Quy ước phân biệt:

```text
A --PPID--> B           : OS parent observed for B
A ~~manages~~> B        : controller quản lý lifecycle của B
A ~~terminal-I/O~~> B   : kết nối terminal/console/PTY
A ~~network~~> B        : giao tiếp qua network, khác host/namespace
A ~~data-pipe~~> B      : bytes đi từ stdout đến stdin
```

Không biểu diễn mọi đường bằng một mũi tên “A gọi B”. Hãy làm sơ đồ có **legend và evidence**, bởi đây là mục tiêu chính của bài thực hành.

## 46. Lab A — Vẽ sơ đồ phiên Bash tương tác của bạn

**Mục tiêu:** xác định shell, terminal interface và parent thực tế trong một phiên Bash có PTY.

**Điều kiện:** Bash tương tác trên Linux/macOS/WSL; nếu không có, vẽ sơ đồ dự đoán rồi ghi chú “chưa đo”. Không thay startup files để tạo điều kiện phù hợp.

**Bước quan sát** (chỉ đọc):

```bash
printf 'PID=%s PPID=%s BASHPID=%s\n' "$$" "$PPID" "${BASHPID-unavailable}"
printf 'interactive flags=%s\n' "$-"
tty
ps -o pid,ppid,pgid,sid,tty,comm -p "$$"
```

**Bảng điền kết quả:**

| Đối tượng | PID | PPID | PGID | SID | TTY |
| --- | --- | --- | --- | --- | --- |
| Bash | Ghi thật | Ghi thật | Ghi thật nếu có | Ghi thật nếu có | Ghi thật |
| Parent được `ps` báo | Ghi thật | Ghi thật nếu có | — | — | — |
| Terminal frontend | Chỉ ghi nếu đã xác minh | Không giả định | Không suy ra | Không suy ra | Không suy ra |

**Bản vẽ phải có hai nhãn khác nhau**: cạnh PPID từ parent tới Bash, và cạnh PTY giữa frontend/backend với Bash. Nếu parent process có tên lạ (helper/broker), giữ nguyên quan sát, không tự đổi nhãn thành terminal emulator.

**Kết quả mong đợi:** một sơ đồ có đủ process identity và chú giải, không điền PID giả, kèm nhận xét vì sao `tty` không trả về terminal emulator PID.

## 47. Lab B — Vẽ builtin so với external executable

**Mục tiêu:** quan sát rằng không phải mỗi câu lệnh đều có child OS process.

**Bước 1:** trong Bash thử:

```bash
type -a printf
type -a pwd
type -a sleep
printf 'inside shell PID=%s\n' "${BASHPID-unavailable}"
```

**Bước 2:** tạo child ngoài:

```bash
sleep 4 &
pid=$!
ps -o pid,ppid,comm -p "$pid"
wait "$pid"
```

**Vẽ hai hình:**

```text
Builtin path:
 [Bash S] --builtin printf--> [same shell execution]

External child path:
 [Bash S] --spawn--> [sleep C] --> exit; Bash waits/reaps C
```

**Câu hỏi kiểm chứng:** `type -a printf` có thể hiển thị cả builtin lẫn executable ngoài. Tại sao chỉ nhìn tên command chưa đủ kết luận OS process nào được tạo? Quan sát `ps` trong khi `sleep` còn sống cung cấp bằng chứng nào?

## 48. Lab C — Hai sơ đồ riêng cho một pipeline

**Mục tiêu:** vẽ child process relationships **và** byte flow mà không lẫn lộn.

**Bước thử:**

```bash
printf '%s\n' 'a' 'ab' 'c' | grep -F 'a' | sort
```

Kết quả là dữ liệu từ `printf` đi vào `grep` và `sort` rồi ra stdout; quá trình này ngắn nên `ps` thường không đủ nhanh để quan sát cả stages.

**Sơ đồ cần nộp:**

```text
PROCESS TREE (chỉ minh họa, phụ thuộc Bash implementation):
          [Bash]
       /     |     \
 [printf]  [grep] [sort]

BYTE FLOW (cấu trúc logic pipeline):
 [printf] --stdout/pipe--> [grep] --stdout/pipe--> [sort] --stdout--> PTY
```

**Chú giải quan trọng:** nếu `printf` là Bash builtin, pipeline có thể chạy trong subshell hoặc context đặc thù; các nhãn trong cây là **pipeline stages**, không cam kết một PID cho từng stage ở mọi runtime. Chỉ ghi PIDs sau khi quan sát được.

**Bài mở rộng:** chuyển stdout của `sort` sang một file thử rồi vẽ lại **một cạnh FD**; cây process có nhất thiết đổi không?

## 49. Lab D — Vẽ background child và bước `wait`

**Mục tiêu:** phân biệt background status với parentage.

```bash
sleep 6 &
pid=$!
printf 'created child PID=%s\n' "$pid"
jobs -l
ps -o pid,ppid,pgid,sid,tty,comm -p "$pid"
wait "$pid"
rc=$?
printf 'wait returned status=%s\n' "$rc"
```

**Nhiệm vụ vẽ:** ghi shell S, child C, cạnh spawn, dấu “background”, mối quan hệ `wait` và trạng thái sau exit. Nếu shell có job control, ghi PGID theo `ps`; không tự viết `PGID=C` nếu chưa đo.

**Câu hỏi:** tại sao `sleep 6 &` không tương đương một daemon service chạy độc lập sau logout? Nếu `jobs -l` không hiện trong non-interactive environment, điều đó có nghĩa child không tồn tại không?

Để hoàn thành, **chờ child tự thoát**, không gửi signal tới PID khác.

## 50. Lab E — Subshell, scope và `exec`

**Mục tiêu:** nhận ra một context mới và một process image được thay thế.

**Bước A — subshell:**

```bash
DEMO_N=parent
printf 'outer $$=%s BASHPID=%s\n' "$$" "${BASHPID-unavailable}"
(
    DEMO_N=inner
    printf 'inner $$=%s BASHPID=%s value=%s\n' "$$" "${BASHPID-unavailable}" "$DEMO_N"
)
printf 'after DEMO_N=%s\n' "$DEMO_N"
```

Vẽ hai state scopes và giải thích vì sao inner assignment không đổi outer. Chỉ điền PID của child nếu xác minh theo `BASHPID`/`ps`; tránh dùng `$$` làm child PID.

**Bước B — `exec` chỉ trong child:**

```bash
bash -c 'printf "before exec PID=%s\n" "$$"; exec sleep 2'
```

Vẽ **trước/sau**: child Bash C tồn tại trước, sau đó process C chạy image `sleep`. Đừng thử `exec sleep 2` trực tiếp trong terminal shell chính, vì nó sẽ thay shell và kết thúc phiên khi `sleep` thoát.

**Câu hỏi:** `exec` khác `source` ở điểm nào? Một cái thay process image, một cái chạy code trong shell context hiện tại.

## 51. Lab F — Diễn giải tín hiệu Ctrl+C và job control trên giấy

**Mục tiêu:** nối terminal-generated signals với **foreground PGID**, không với “tất cả children”.

Giả sử ở thời điểm T một shell có:

```text
Shell PID 7000, PGID 7000
Pipeline foreground: PID 7010, 7011 cùng PGID 7010
Background job: PID 7020, PGID 7020
```

**Không cần tạo các process này thật**. Hãy vẽ:

1. Cây PPID giả định: Bash là parent của 7010, 7011, 7020.
2. Grouping theo PGID: foreground group 7010 chứa hai stages.
3. Cạnh tín hiệu Ctrl+C từ terminal tới foreground group.
4. Cạnh Bash chờ pipeline và thu status.

**Đáp án khái niệm:** Ctrl+C thường tác động lên **foreground group 7010** trong điều kiện terminal mặc định, không tự gửi SIGINT cho background group 7020. Process có thể handle signals theo cách riêng.

Nếu học trên môi trường non-interactive không có TTY, ghi rõ tại sao mô hình Ctrl+C/foreground group **không được áp dụng nguyên văn**.

## 52. Lab G — So sánh Bash, PowerShell, WSL và SSH

**Mục tiêu:** chọn đúng mô hình quan hệ cho bốn môi trường.

| Kịch bản | Việc cần quan sát/vẽ | Sai lầm hay gặp |
| --- | --- | --- |
| Bash + `sleep` | PID/PPID và PTY | Vẽ terminal emulator như PPID mặc định |
| PowerShell + cmdlet pipeline | OS process và object-flow logic | Vẽ một child OS cho mỗi cmdlet |
| Windows PowerShell → WSL command | Windows tree, Linux tree, interop boundary | Coi Windows PID là Linux PPID |
| SSH interactive | Local/remote trees, network, PTY | Ghép hai host thành một PPID tree |

Với PowerShell trên Windows:

```powershell
Write-Output ("PID={0}" -f $PID)
Get-CimInstance Win32_Process -Filter "ProcessId=$PID" |
    Select-Object ProcessId, ParentProcessId, Name
```

Với Bash bên trong WSL nếu đã có:

```bash
printf 'WSL shell PID=%s\n' "$$"
ps -o pid,ppid,comm -p "$$"
```

**Đầu ra bài lab:** bốn hình nhỏ và một đoạn giải thích loại cạnh nào là PPID, loại nào là PTY/network/interop/object-flow. Khi chỉ có một OS sẵn, dùng bảng lý thuyết cho các OS còn lại; **không cài WSL hoặc SSH server** chỉ để hoàn thành bài học.

## 53. Mẫu báo cáo và tiêu chí đánh giá sơ đồ

Sử dụng cùng một **mẫu báo cáo** để đối chiếu nhiều lần chạy:

```text
Tên bài thực hành:
Ngày/giờ quan sát:
OS và phiên bản:
Shell và phiên bản:
Terminal frontend (nếu xác định được):
Controlling TTY / console mode:
Các lệnh quan sát:

Process nodes (PID/PPID/PGID/SID/TTY nếu có):
    ...
Edges:
    PPID/parent-child:
    stdin/stdout/stderr:
    PTY/terminal:
    network/WSL interop (nếu có):
    signal/wait:
Lifecycle timeline:
    T0:
    T1:
    T2:
Điểm chưa chắc chắn:
Vì sao sơ đồ khớp với bằng chứng:
```

Chú ý **không ghi nguyên argv/environment** có thể chứa tokens, password, đường dẫn cá nhân nhạy cảm. Chỉ cần thông tin kỹ thuật tối thiểu; nếu PID được thu từ môi trường dùng chung, cần tuân thủ quyền quan sát.

**Rubric tự đánh giá (100 điểm):**

| Tiêu chí | Điểm |
| --- | ---: |
| Đúng số lượng **process nodes đã xác minh** và ranh giới namespace | 20 |
| Phân biệt **PPID** với PTY, I/O, network, logical call | 20 |
| Vẽ chính xác stdin/stdout/stderr và đường pipe | 15 |
| Giải thích builtins, subshell, `exec`, foreground/background | 15 |
| Có timeline spawn/wait/exit, exit status và signal khi liên quan | 10 |
| Có evidence: OS, shell, command quan sát, thời điểm | 10 |
| Tuân thủ an toàn: chỉ lệnh thử, không lộ secret/không tác động process khác | 10 |

Một bài **không được xem là đã kiểm chứng** nếu sơ đồ điền PID/PPID giả nhưng không đánh dấu minh họa. Ngược lại, việc ghi **“chưa xác minh được parent frontend”** kèm lý do là đúng phương pháp khoa học, không phải thiếu sót.

## 54. Bộ 35 bài tập vẽ sơ đồ và phân tích

Nhóm bài dưới đây có thể làm trên giấy trước; chỉ thực thi phần quan sát **đã được giới hạn trong shell/process thử của chính bạn**. Mỗi bài nên có process tree, luồng dữ liệu (nếu có), timeline và một câu kết luận.

**Bài 1 — Xác định thuật ngữ.** Vẽ năm nút: terminal frontend, PTY, Bash, external `sleep`, file output. Gắn mỗi nút nhãn **process**, **kernel interface** hay **file**; giải thích vì sao chúng không được dùng chung một loại cạnh.

**Bài 2 — Một tab terminal.** Trên Bash đang dùng, ghi `$$`, `$PPID`, kết quả `tty` và `ps -p "$$"`. Vẽ shell, parent quan sát được và quan hệ terminal I/O; không suy diễn frontend PID.

**Bài 3 — Thiết bị terminal.** Một Bash trả `/dev/pts/3`. `pts/3` có phải PID của terminal app không? Vẽ lại PTY master/slave và vị trí shell.

**Bài 4 — Builtin.** Dùng `type -a cd` và `type -a pwd`. Vẽ command `cd /tmp` trong Bash; tại sao nó phải ảnh hưởng working directory shell thay vì chỉ child riêng?

**Bài 5 — External executable.** Dùng `sleep 4 &`, lưu `$!` ngay, xem PID/PPID bằng `ps` rồi `wait`. Vẽ child trước và sau khi thoát; không ghi PID minh họa thay số thực.

**Bài 6 — Phân biệt function.** Viết function Bash chỉ gọi builtin `printf`; vẽ call graph và process tree tách biệt. Vì sao function không đương nhiên là process?

**Bài 7 — Pipeline đơn giản.** Vẽ hai hình cho `printf 'a\n' | tr a b`: cây process theo giả định và luồng bytes được đảm bảo theo pipeline; ghi caveat của builtin.

**Bài 8 — Ba stages.** Với `printf '%s\n' a ab | grep a | sort`, ghi stdout/stdin ở từng điểm nối. Trường hợp một stage lỗi, exit status pipeline phụ thuộc shell option nào?

**Bài 9 — Pipeline và stderr.** Một command viết stdout vào pipe, stderr vào terminal. Vẽ hai cạnh riêng; vì sao `|` trong Bash thông thường không tự đẩy stderr qua pipe?

**Bài 10 — Redirection.** Vẽ FD 1/FD 2 khi dùng `>file 2>&1` và `2>&1 >file`. Giải thích tại sao thứ tự thay đổi đích stderr.

**Bài 11 — Truncate risk.** `tool > /some/file` có thể ảnh hưởng file lúc nào, trước hay sau khi tool chạy thành công? Chỉ phân tích trên giấy, không đụng file thật.

**Bài 12 — Subshell scope.** Gán một biến giả bên ngoài `(...)`, thay bên trong. Vẽ hai scope và chỉ ra biến bên ngoài không đổi.

**Bài 13 — `$$` vs `BASHPID`.** Trong Bash hỗ trợ `BASHPID`, so PID hiển thị ở ngoài/trong subshell. Vì sao `$$` có thể không đổi trong khi current process khác?

**Bài 14 — Command substitution.** Với `x=$(printf 'hi\n')`, vẽ stdout capture vào biến `x` và giải thích xử lý newline cuối. Tại sao đây không phải child sửa environment parent?

**Bài 15 — `exec`.** Vẽ trước/sau của `bash -c 'exec sleep 2'`. Khi nào process PID được giữ nhưng chương trình trong process đổi?

**Bài 16 — Script invocation.** So `bash ./script.sh` và `. ./script.sh` trên một file thử chỉ thay biến giả. Vẽ sự khác nhau về process và scope.

**Bài 17 — Background job.** Vẽ `sleep 5 &`, `jobs -l` và `wait "$pid"`. Background có đồng nghĩa stdin/stdout/stderr không còn gắn terminal không?

**Bài 18 — Job ID.** Shell in `[1] 4321` khi tạo job. Phân biệt `1` với `4321`, và vì sao một pipeline job có thể chứa nhiều PIDs.


**Bài 19 — Ctrl+C.** Một foreground group có hai processes và một background group có một process. Vẽ đích SIGINT thông thường khi người dùng nhấn Ctrl+C; không gửi signal thật.

**Bài 20 — Ctrl+Z.** Vẽ state transition của job khi foreground → stopped → background running → foreground running. Khi không có job control, giả định nào không còn phù hợp?

**Bài 21 — `wait` và exit.** Một Bash tạo child PID C và chờ `wait C`. Vẽ lifecycle cho tới khi child được reap. Vì sao `wait` không dùng để chờ PID bất kỳ trên máy?

**Bài 22 — Reparent.** Một shell kết thúc trước child. Vẽ hai snapshot PPID trước và sau, gắn nhãn thời điểm và OS namespace. Vì sao PPID hiện tại chưa đủ để biết ai đã tạo process từ đầu?

**Bài 23 — Environment.** Parent export `DEMO_LEVEL=one` rồi tạo child; child gán `two`. Vẽ hướng truyền environment và giải thích vì sao parent không tự nhận `two`.

**Bài 24 — CWD.** Một external command được tạo khi shell đang ở `/home/demo`. Command đổi CWD của chính nó; shell CWD có đổi theo không? Vẽ process states riêng.

**Bài 25 — PATH.** `type -a python3` báo nhiều vị trí. Phân biệt executable lookup với terminal/PTY; ghi executable path chỉ sau khi xác minh.

**Bài 26 — Script ba dòng.** Một script gồm gán biến, builtin `printf` và external `sleep`. Vẽ process tree đúng, không tạo một node process cho mỗi dòng.

**Bài 27 — Windows Terminal.** Vẽ frontend, ConPTY/console backend, PowerShell và một Windows executable. Đánh dấu các cạnh logic/PTY và những PPID cần đo thêm bằng CIM.

**Bài 28 — PowerShell object pipeline.** Với `1,2,3 | Where-Object { $_ -gt 1 } | ForEach-Object { $_ * 10 }`, vẽ object flow và so với pipeline Unix dùng hai native executables.

**Bài 29 — PowerShell background jobs.** Vẽ khác nhau giữa `Start-Job` và `Start-ThreadJob` theo implementation thường gặp. Phân biệt PowerShell Job ID với OS PID.

**Bài 30 — CMD.** So `echo hello`, `call other.cmd` và `start "" tool.exe`. Đánh dấu những thông tin không thể xác định PPID nếu chỉ nhìn text.

**Bài 31 — WSL.** PowerShell gọi `wsl.exe --exec uname -s`. Vẽ một cây Windows, một cây Linux và interop edge. Vì sao không thể lấy Linux PID làm Windows child PID?

**Bài 32 — SSH.** Vẽ local shell → SSH client, đường network, remote sshd/session handling → remote shell. Phân biệt trường hợp có remote PTY với remote command không cấp PTY.

**Bài 33 — CI không có TTY.** Một pipeline chạy trong runner và `tty` báo not a tty. Vẽ shell, native child và log collector, giải thích vì sao job vẫn hoạt động bình thường.

**Bài 34 — Container PID namespace.** Một process thấy PID 1 trong container và một host PID khác. Vẽ hai góc nhìn có namespace labels, chỉ ra nơi cần init/reaper.

**Bài 35 — Bài tổng hợp.** Thiết kế một sơ đồ gồm: terminal frontend, PTY, Bash shell, command substitution tạo dữ liệu giả, pipeline hai stages và một background `sleep` được `wait`. Lập hai hình độc lập **process tree** và **data-flow**, thêm grouping theo PGID nếu có bằng chứng, timeline spawn/exit, lệnh quan sát chỉ đọc, và ít nhất ba điều bạn **không thể kết luận** từ một snapshot `ps`. Nếu chạy thực hành, chỉ tạo short-lived children của chính bạn, không phát signal tới process lạ.

## 55. Ghi nhớ

- **Terminal frontend, PTY/console backend, shell và child executable là các thành phần khác nhau.** Một tên tab không chứng minh executable/shell hoặc quan hệ PID.
- **Cây PPID và đồ thị luồng dữ liệu không phải cùng một sơ đồ.** Một pipeline có thể gồm siblings trong process tree nhưng các bytes chảy từ stdout stage trước tới stdin stage sau.
- **PTY/terminal, pipe, file descriptor và file không phải process.** Vẽ cạnh I/O riêng, không tạo các nút PID giả.
- **PID/PPID, PGID, SID và TTY giải thích những khía cạnh khác nhau.** Foreground process group quan trọng với Ctrl+C/Ctrl+Z, còn PPID biểu diễn quan hệ cha hiện tại.
- **Shell builtins và functions không nhất thiết tạo child.** External executables thường được spawn, nhưng pipeline, subshell và shell optimizations thay đổi cách thực thi.
- **Quoting, đối số và `PATH` ảnh hưởng executable được chạy**, nhưng không tự quyết định quan hệ PTY; khi vẽ chương trình đích nên kiểm executable thật và phiên bản.
- **Subshell không sửa ngược state của parent**; command substitution capture stdout. Trong Bash hỗ trợ `BASHPID`, `$$` có thể không phản ánh current process khi ở subshell.
- **`exec` thay process image**, có thể giữ PID. `source` chạy code trong shell context hiện tại; đó là hai cơ chế khác nhau.
- **Background `&` không có nghĩa đã tách hoàn toàn terminal**; `wait`, job group, signal handling và process lifetime cần vẽ theo điều kiện thật.
- **PowerShell object pipeline không tương đương mỗi stage là một OS process.** `Start-Job`, thread jobs và `Start-Process` có các mô hình thực thi khác nhau.
- **Windows Terminal, WSL, SSH, IDE, CI và container có thêm broker, namespace hoặc network boundaries.** Không nối PID xuyên Windows/Linux/host tùy ý và không mặc định frontend terminal là PPID của shell.
- **Một snapshot `ps`/process listing chỉ là thời điểm quan sát**; parent có thể thoát, process được reparent, PID được tái sử dụng và child ngắn hạn bị bỏ lỡ.
- **Bài thực hành đạt khi có bằng chứng và chú giải**: đánh dấu số đo thật, giả định, loại cạnh, timeline, stdin/stdout/stderr, tín hiệu và những chỗ chưa đủ dữ liệu.
- **Dùng lệnh quan sát vô hại và short-lived children**, tránh tác động process người khác hoặc in environment/command arguments chứa secrets.

Vẽ đúng **quan hệ terminal, shell và các tiến trình con** giúp bạn giải thích được vì sao terminal là giao diện, tại sao pipeline nối dữ liệu giữa những processes, khi nào shell chờ hoặc không chờ child, và nơi tín hiệu/exit status thực sự đi qua. Hãy bắt đầu bằng **sơ đồ logic**, thêm **PID/PPID/PGID/TTY được quan sát**, rồi chỉnh bản vẽ để phản ánh đúng OS và shell đang dùng. Một sơ đồ có căn cứ hữu ích hơn một cây đẹp nhưng nhầm lẫn giữa các loại quan hệ.