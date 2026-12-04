# Job control với `jobs`, `fg` và `bg`

> **Chương:** Tương tác terminal
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Bạn đang chạy một lệnh kiểm tra lâu trong terminal, rồi nhận ra cần gõ lệnh khác mà không muốn chờ. Nhấn **Ctrl+Z**, gõ `bg`, tiếp tục làm việc, sau đó dùng `fg` để đưa công việc trở lại màn hình. Những thao tác tưởng đơn giản này thuộc về **job control**: cơ chế phối hợp giữa shell tương tác, hệ điều hành, nhóm tiến trình (*process group*) và terminal điều khiển (*controlling terminal*).

Cần hiểu đúng giới hạn: `bg` không biến tiến trình thành dịch vụ chạy vĩnh viễn, `jobs` không liệt kê mọi tiến trình của máy, Ctrl+Z không giống Ctrl+C, và `fg %1` không có nghĩa “đưa PID 1 ra foreground”. Job control trong phiên **Bash tương tác có TTY** cũng khác hẳn cơ chế khởi chạy tiến trình nền bằng `&` trong **script chạy tự động**. PowerShell và CMD còn có những loại “job” riêng không đồng nhất với Unix terminal job control.

Bài học này giải thích mô hình, lệnh, tín hiệu, bài thực hành, cách đọc trạng thái và các tình huống thường gây sự cố trong SSH, CI/CD và script. Mục tiêu là thao tác tự tin mà **không dừng nhầm tiến trình hoặc đánh mất dữ liệu**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt process/PID, process group/PGID, session, shell job và controlling terminal.
2. Biết shell quyết định tiến trình nào đang ở **foreground** và tiến trình nào đang ở **background**.
3. Sử dụng `&`, `jobs`, `jobs -l`, `jobs -p`, `fg` và `bg` trong shell tương tác hỗ trợ job control.
4. Dùng jobspec `%1`, `%+`, `%%`, `%-` và hiểu vì sao chúng không phải PID.
5. Phân biệt Ctrl+Z (**dừng tạm**) với Ctrl+C (**ngắt**) và Ctrl+\\ (**quit**, trong môi trường hỗ trợ).
6. Nhận biết `SIGTSTP`, `SIGCONT`, `SIGINT`, `SIGTTIN`, `SIGTTOU`, `SIGHUP` và các giới hạn của chúng.
7. Dự đoán kết quả khi đưa một pipeline gồm nhiều tiến trình vào foreground/background.
8. Hiểu khi nào background process cố đọc terminal có thể bị dừng.
9. Thu exit status của tiến trình chạy nền bằng `wait` khi viết script tự động.
10. Phân biệt `nohup`, `disown`, `tmux`/`screen` và quản lý service dài hạn.
11. Nhận diện các giới hạn của job control trong shell không tương tác, pipeline, CI và môi trường không có TTY.
12. So sánh Unix shell job control với `Start-Job`/`Get-Job` trong PowerShell và `start` của CMD.
13. Kiểm thử job control trong một terminal lab mà không tác động tiến trình ngoài phạm vi.

## 2. Một ví dụ thực tế để định hướng

Trong một terminal Bash tương tác, nhập:

```bash
sleep 90
```

Terminal không trả prompt trong lúc lệnh đang chờ. Nếu cần tạm dừng:

```text
Nhấn Ctrl+Z
```

Bash có thể thông báo:

```text
[1]+  Stopped                 sleep 90
```

Kiểm tra:

```bash
jobs
```

Sau đó tiếp tục công việc ở nền:

```bash
bg %1
```

Đưa nó trở lại foreground:

```bash
fg %1
```

Nếu muốn **ngắt** công việc đang foreground, dùng Ctrl+C thay vì Ctrl+Z.

**Điều kiện của ví dụ:** Phải chạy trong **shell tương tác có controlling terminal và hỗ trợ job control** (ví dụ Bash trong cửa sổ terminal thông thường). Các câu lệnh và phím tắt không có nghĩa tương đương khi được copy vào file `.sh` chạy trong CI.

**Không dùng ví dụ này với database migration, lệnh ghi đè dữ liệu hoặc một thao tác chưa biết liệu dừng giữa chừng có an toàn hay không.** `sleep` là công việc mô phỏng không sửa file nên thích hợp cho lab.

## 3. Tiến trình (*process*) khác shell job

Một tiến trình là một đối tượng thực thi do hệ điều hành quản lý và thường được tham chiếu bằng **PID**. Một shell job là một **đơn vị công việc trong bảng quản lý của shell hiện tại**. Một job có thể chứa một hoặc nhiều process.

| Thuật ngữ | Ví dụ | Điểm cần nhớ |
| --- | --- | --- |
| Process | Một tiến trình `sleep` có PID 5421. | PID thuộc cơ chế quản lý tiến trình của hệ điều hành. |
| Process group | Nhiều process cùng PGID, ví dụ pipeline. | Terminal thường gửi một tín hiệu tới **foreground process group**. |
| Shell job | `[1] sleep 90`. | `1` là **số job của shell**, không phải PID 1. |
| Foreground job | Lệnh đang trực tiếp nhận tương tác từ terminal. | Shell chuyển quyền foreground terminal cho process group của job. |
| Background job | Job không sở hữu foreground của terminal. | Vẫn có thể chạy, in output, hoặc bị dừng khi đọc terminal. |
| Session/controlling TTY | Phiên gắn với một terminal cụ thể. | Ảnh hưởng tín hiệu terminal, foreground group và hangup. |

**Ví dụ pipeline:** Khi chạy `producer | consumer`, shell có thể quản lý **cả pipeline là một job** dù nó tạo ít nhất hai process. Vì thế `jobs -l` không phải lúc nào cũng hiển thị một quan hệ một job = một PID.

## 4. Mô hình foreground process group

Trong shell tương tác hỗ trợ job control, shell thường dùng các nhóm tiến trình để điều phối công việc. Terminal có một **foreground process group** tại mỗi thời điểm, thay vì “một foreground PID” bất biến.

```mermaid
flowchart TD
    T["Terminal / controlling TTY"]
    SH["Bash tương tác"]
    F["Foreground job / PGID A"]
    BG["Background job / PGID B"]
    K["Phím Ctrl+C hoặc Ctrl+Z"]
    T --> SH
    SH --> F
    SH --> BG
    T --> K
    K -->|"Tín hiệu tới foreground process group"| F
    BG -.->|"Không sở hữu foreground terminal"| T
```

Khi bắt đầu một foreground job, shell thường chuyển foreground của terminal sang process group của job; khi job kết thúc hoặc dừng, shell lấy lại quyền điều khiển để in prompt và nhận lệnh kế tiếp.

### Hệ quả quan trọng

- Ctrl+C thường nhắm **foreground process group**, không phải mọi process do user sở hữu.
- Một background job không tự bị Ctrl+C của terminal mới gõ khi nó không thuộc foreground group.
- Một pipeline có nhiều tiến trình có thể cùng nhận tín hiệu từ terminal.
- Shell quản lý jobspec trên **job table của chính nó**; hai cửa sổ terminal có hai job table khác nhau.

Chi tiết phụ thuộc shell, hệ điều hành và job-control mode, nhưng mô hình process group giải thích phần lớn hiện tượng quan sát được.

## 5. Terminal tương tác và chế độ job control

Job control đầy đủ cần sự hợp tác của shell với một controlling terminal. Trong Bash tương tác, **monitor mode** thường được bật:

```bash
set -o | grep monitor
```

Bạn có thể thấy `monitor on`. Trong Bash:

```bash
set -m
```

bật monitor mode khi môi trường hỗ trợ, còn:

```bash
set +m
```

tắt chế độ đó. **Không nên tự bật/tắt monitor mode trong shell làm việc quan trọng chỉ để thử một ví dụ.**

### Vì sao script không tương tác khác?

Khi chạy:

```sh
sh ./task.sh
```

shell bên trong script thường là **không tương tác**. Nó có thể tạo background jobs bằng `&` và đợi bằng `wait`, nhưng không nên giả định `fg`, `bg`, Ctrl+Z hoặc jobspec hoạt động như trong terminal tương tác. Các script CI, cron, container không cấp TTY cũng thường không có mô hình điều khiển terminal giống phiên người dùng.

**Phân biệt hai bài toán:**

1. **Interactive job control:** Người dùng quản lý foreground/background của job trong terminal.
2. **Programmatic process coordination:** Script lưu PID, chạy đồng thời, đợi kết quả, xử lý tín hiệu và cleanup.

Cả hai dùng một số từ giống nhau nhưng **không thể thay thế lẫn nhau**.

## 6. Foreground: lệnh chiếm tương tác của terminal

Khi bạn gõ:

```bash
sleep 60
```

shell thường đợi foreground job hoàn tất trước khi in prompt mới. Trong lúc chờ, terminal đang liên kết foreground với process group của `sleep`, không với shell để xử lý các lệnh mới.

Một chương trình thực tế có thể đọc từ bàn phím, hiển thị giao diện văn bản, nhận Ctrl+C hoặc Ctrl+Z.

### Ctrl+C không phải “thoát shell”

Trong một terminal vận hành bình thường, Ctrl+C tạo tín hiệu `SIGINT` cho foreground process group. Nếu chương trình sử dụng hành vi mặc định, nó thường bị ngắt; shell vẫn còn để nhận lệnh tiếp.

Nhưng chương trình có thể xử lý hoặc bỏ qua tín hiệu; không phải lúc nào Ctrl+C cũng chấm dứt ngay lập tức. Đặc biệt, các chương trình tương tác phức tạp có thể tự biến phím Ctrl+C thành một hành động khác.

## 7. Background: khởi chạy với `&`

Để không phải đợi ngay, thêm `&`:

```bash
sleep 60 &
```

Bash tương tác thường in:

```text
[1] 5421
```

Trong đó:

- `[1]` là **job number**.
- `5421` là **PID** được thông báo trong trường hợp đơn giản này, chỉ là ví dụ, không phải số sẽ lặp lại trên máy bạn.
- Shell thường trả prompt ngay để bạn chạy lệnh khác.

Lệnh nền vẫn tiêu thụ CPU/RAM hoặc chờ I/O. Dấu `&` **không** giới hạn tài nguyên, không tự lưu trạng thái lỗi và không biến job thành daemon.

### `$!` trong Bash và POSIX shell

Ngay sau khi khởi chạy:

```sh
sleep 60 &
pid=$!

printf 'Background PID: %s\n' "$pid"
```

`$!` chứa PID liên quan đến asynchronous list vừa tạo theo quy tắc shell. Lưu **ngay sau `&`**, vì một lệnh nền khác có thể thay đổi `$!`.

**Không nhầm:** `pid=$!` là dữ liệu PID; nó không phải mã thoát của `sleep`.

## 8. `jobs`: xem bảng job của shell hiện tại

Trong Bash tương tác:

```bash
jobs
```

Ví dụ:

```text
[1]-  Running                 sleep 60 &
[2]+  Stopped                 sleep 90
```

Ý nghĩa:

- `[1]`, `[2]` là các số job riêng trong shell này.
- `Running`, `Stopped` là trạng thái mà shell theo dõi.
- Dấu `+` xác định **current job** theo cách shell chọn, thường là job mặc định nếu gõ `fg`/`bg` không đối số.
- Dấu `-` xác định **previous job**.
- Dòng lệnh cuối là phần job shell hiển thị để người dùng nhận diện.

### `jobs` không phải `ps`

`jobs` chỉ hiển thị những job mà shell hiện tại **quản lý và còn giữ trong job table**. Nó không liệt kê tất cả process trên máy, không xem job của một terminal khác và không thay công cụ quan sát hệ điều hành như `ps` hoặc Task Manager.

Một job đã hoàn tất có thể tạm hiện `Done` rồi bị shell loại khỏi bảng khi người dùng được thông báo. Vì vậy, **số job có thể được tái sử dụng** và không được xem là định danh ổn định lâu dài.

## 9. `jobs -l`, `jobs -p` và ý nghĩa của PID

Bash và các shell hỗ trợ thường có:

```bash
jobs -l
```

để hiển thị thông tin job cùng PID, và:

```bash
jobs -p
```

để in các PID/định danh theo quy tắc của shell. Tùy shell, những dòng `jobs -l` của một pipeline có thể hiển thị nhiều thành phần hoặc trình bày khác nhau.

| Lệnh | Dùng khi | Giới hạn |
| --- | --- | --- |
| `jobs` | Muốn xem Running/Stopped/Done của shell hiện tại. | Không phải toàn bộ process hệ thống. |
| `jobs -l` | Muốn có thêm PID để đối chiếu. | Cách trình bày khác nhau giữa các shell. |
| `jobs -p` | Muốn lấy PID theo job table. | Không phải API thống nhất để lấy toàn bộ PID trong mọi process tree. |
| `ps` | Quan sát process ở cấp hệ điều hành. | Không thay bảng jobspec và trạng thái wait của shell. |

**Cẩn trọng:** `jobs -p` thường hữu ích khi quan sát, nhưng không nên biến nó thành một semaphore/worker pool chỉ bằng cách đếm dòng. Job table và trạng thái process có thể thay đổi giữa lúc kiểm tra và lúc hành động.

## 10. Jobspec `%1`, `%+`, `%%`, `%-`

Các lệnh `fg`/`bg` thường nhận **jobspec**: một cú pháp riêng để nói tới job trong shell hiện tại.

| Jobspec | Ý nghĩa thông thường trong Bash |
| --- | --- |
| `%1` | Job số `1`. |
| `%2` | Job số `2`. |
| `%+` hoặc `%%` | Current job, thường có dấu `+` khi `jobs` hiển thị. |
| `%-` | Previous job, thường có dấu `-`. |
| `%prefix` | Job có command text bắt đầu bằng `prefix`, nếu không mơ hồ. |
| `%?substring` | Job có command text chứa `substring`, nếu xác định duy nhất. |

Ví dụ:

```bash
fg %2
bg %1
```

Đây không phải lệnh tác động tới PID số 2 hoặc PID số 1. Nó tác động tới **job 2** và **job 1** mà Bash tương tác đang quản lý.

### Không sử dụng jobspec mơ hồ trong môi trường quan trọng

Nếu nhiều job đều bắt đầu bằng `sleep`, `fg %sleep` có thể mơ hồ. Hãy kiểm tra:

```bash
jobs -l
```

rồi chọn `%1`, `%2` cụ thể. Đối với script tự động, ưu tiên **PID đã lưu trực tiếp** thay vì jobspec được chọn theo câu lệnh hiển thị.

## 11. `fg`: đưa một job vào foreground

Lệnh:

```bash
fg %1
```

yêu cầu shell đưa job 1 vào **foreground**; nếu job đang bị dừng, shell thường gửi tín hiệu để **tiếp tục** job trước khi chờ nó.

Ví dụ một chuỗi thao tác:

```text
$ sleep 60
[Nhấn Ctrl+Z]
[1]+  Stopped                 sleep 60
$ jobs
[1]+  Stopped                 sleep 60
$ fg %1
sleep 60
```

Sau `fg %1`, prompt có thể chưa xuất hiện vì shell **đợi foreground job**. Nếu job hoàn tất, shell trả prompt. Nếu bạn nhấn Ctrl+Z lần nữa, job có thể chuyển lại trạng thái Stopped.

### `fg` không sao chép hoặc tạo lại công việc

`fg` không chạy lại command từ đầu. Nó điều khiển **job hiện có**, đưa process group vào foreground và tiếp tục nếu đang dừng.

Nếu một lệnh đã kết thúc rồi, không thể dùng `fg` để “phục hồi” công việc đã hoàn tất. Muốn chạy lại phải chủ động khởi chạy một job mới, cân nhắc dữ liệu và tính idempotent của tác vụ.

## 12. `bg`: tiếp tục một job ở background

Khi một job bị dừng, dùng:

```bash
bg %1
```

để yêu cầu nó chạy tiếp **ở nền**. Bash thường thông báo job đã tiếp tục:

```text
[1]+ sleep 60 &
```

Những điểm cần hiểu:

- `bg` **không đưa job trở về foreground**.
- `bg` thường gửi `SIGCONT` cho job đang dừng.
- Nếu job cần đọc bàn phím, nó có thể **lại bị dừng** khi cố đọc từ terminal ở background.
- Một job đã hoàn tất hoặc không thuộc shell hiện tại không thể được tiếp tục qua `%1`.
- `bg` không tự chặn stdout/stderr của job; các dòng output vẫn có thể xuất hiện giữa prompt.

### `bg` không phải “detach”

Job được tiếp tục ở nền vẫn thường thuộc shell/session đang hoạt động, vẫn có thể dùng file descriptor trỏ tới terminal và có thể chịu ảnh hưởng khi terminal đóng. Nếu cần giữ công việc qua mất kết nối SSH, cần cơ chế khác như `tmux`, `screen` hoặc service manager.

## 13. Ctrl+Z: dừng tạm, không chấm dứt

Trong nhiều terminal Unix, Ctrl+Z tương ứng ký tự suspend, thường tạo tín hiệu **SIGTSTP** cho foreground process group. Phản ứng mặc định là **dừng tiến trình** (*stopped*).

Một job stopped:

- Vẫn tồn tại dưới dạng process.
- Có thể còn giữ RAM, file descriptor, lock và các tài nguyên khác.
- Không thực hiện công việc bình thường cho tới khi được tiếp tục.
- Có thể được `fg` hoặc `bg` đưa vào trạng thái chạy.
- Không đồng nghĩa một lệnh đã hoàn tất thành công.

### Một lỗi suy luận phổ biến

Thấy:

```text
[1]+ Stopped editor file.txt
```

không có nghĩa editor đã lưu file hoặc kết thúc. Nó chỉ có thể là **tạm dừng**; file vẫn có thể đang mở, chưa được ghi hoặc lock chưa được giải phóng.

**Không Ctrl+Z những tác vụ có trạng thái nhạy cảm** nếu bạn không biết hệ quả của việc tạm dừng giữa chừng, đặc biệt là chương trình giữ giao dịch, kết nối hoặc tài nguyên khóa.

## 14. Ctrl+C: ngắt job đang foreground

Ctrl+C thường tạo **SIGINT** tới foreground process group. Chương trình có thể:

1. Kết thúc theo hành vi mặc định.
2. Bắt tín hiệu và cleanup rồi kết thúc.
3. Bỏ qua tín hiệu.
4. Diễn giải tín hiệu như yêu cầu hủy có kiểm soát.

Vì vậy, **Ctrl+C và Ctrl+Z không thể hoán đổi**:

| Phím | Tín hiệu thường gặp | Mục đích thực tế |
| --- | --- | --- |
| Ctrl+Z | `SIGTSTP` | Tạm dừng foreground job để có thể `fg`/`bg` sau. |
| Ctrl+C | `SIGINT` | Yêu cầu ngắt foreground job. |
| Ctrl+\\ | `SIGQUIT` | Yêu cầu quit; một số hệ/chương trình có thể tạo core dump. |

Các tổ hợp phụ thuộc cấu hình terminal (`stty`), shell, ứng dụng và hệ điều hành. Một số chương trình raw-mode tự xử lý phím, nên không nhất thiết sinh tín hiệu terminal như mong đợi.

### Không dùng Ctrl+\\ trong lab nếu không cần

`SIGQUIT` có thể chấm dứt chương trình và tạo core dump, gây ra file không cần thiết. Bài thực hành chỉ dùng **sleep**, Ctrl+Z và Ctrl+C để giảm tác dụng phụ.

## 15. SIGSTOP, SIGTSTP và SIGCONT khác nhau

Tín hiệu POSIX quan trọng:

| Signal | Ý nghĩa thường dùng | Có bắt/bỏ qua được không? |
| --- | --- | --- |
| `SIGTSTP` | Terminal yêu cầu tạm dừng (thường Ctrl+Z). | Chương trình có thể xử lý/bỏ qua theo quy tắc hệ thống. |
| `SIGSTOP` | Hệ thống yêu cầu dừng cưỡng bức. | **Không thể bị bắt hoặc bỏ qua.** |
| `SIGCONT` | Tiếp tục tiến trình đã dừng. | Có hiệu ứng tiếp tục; có thể được chương trình xử lý theo quy tắc tín hiệu. |
| `SIGINT` | Ngắt foreground job. | Có thể bắt/bỏ qua. |
| `SIGTERM` | Yêu cầu kết thúc có thể xử lý. | Có thể bắt/bỏ qua. |
| `SIGKILL` | Chấm dứt cưỡng bức. | **Không thể bị bắt hoặc bỏ qua.** |

`bg`/`fg` thường dùng cơ chế tiếp tục theo **process group** của job, không nhất thiết chỉ gửi tín hiệu tới một PID đơn lẻ.

### Vì sao `kill -CONT "$pid"` không giống `bg %1`?

Lệnh gửi `SIGCONT` tới PID có thể làm một tiến trình chạy lại, nhưng nó **không tự chuyển foreground terminal** cho job đó. `bg` là thao tác thông qua shell job table; `fg` còn chuyển quyền foreground của terminal. Với pipeline nhiều process, chỉ tác động một PID có thể không đủ để tiếp tục toàn bộ job.

## 16. Lab A — Dừng rồi tiếp tục một job mô phỏng

Chỉ thực hiện trong **terminal Bash tương tác đang dùng để thử nghiệm**. Đừng chép toàn bộ kịch bản này vào file `.sh`: các thao tác phím là hành động tương tác.

**Bước 1 — chạy một job foreground:**

```bash
sleep 90
```

**Bước 2 — nhấn Ctrl+Z một lần.** Bạn có thể thấy:

```text
[1]+  Stopped                 sleep 90
```

**Bước 3 — xem trạng thái:**

```bash
jobs -l
```

Xem số job thực tế. Nếu shell hiển thị job số 2 thay vì 1 thì sử dụng **số được hiển thị**, không máy móc dùng `%1`.

**Bước 4 — tiếp tục ở background:**

```bash
bg %1
```

**Bước 5 — xác minh:**

```bash
jobs
```

Thông thường trạng thái chuyển thành Running.

**Bước 6 — đưa lại foreground:**

```bash
fg %1
```

**Bước 7 — nhấn Ctrl+C** để ngắt job `sleep` trong foreground.

Cuối cùng:

```bash
jobs
```

để xác minh shell không còn job thử nghiệm đang chạy. `sleep` có thể kết thúc do hết thời gian trước khi bạn thao tác; nếu vậy, hãy bắt đầu một job lab mới thay vì cố `fg` một job không còn tồn tại.

## 17. Lab B — Khởi chạy nền ngay từ đầu

Một cách khác:

```bash
sleep 60 &
jobs
```

Shell có thể báo:

```text
[1]+  Running                 sleep 60 &
```

Đưa job nền trở thành foreground:

```bash
fg %1
```

Nó có thể vẫn đang chạy. Nhấn Ctrl+Z để dừng, rồi:

```bash
bg %1
```

để tiếp tục ở nền.

**Điểm khác với Lab A:** `&` khiến job được khởi chạy ở nền **ngay từ đầu**, còn Ctrl+Z dừng một job foreground đang chạy; `bg` chỉ tiếp tục job đã dừng.

Không cần dùng `kill -9` để kết thúc lab. Khi job đang foreground, Ctrl+C thường đủ cho `sleep`; nếu job đã kết thúc do timeout, `jobs` sẽ phản ánh trạng thái mới hoặc không còn hiển thị job đó.

## 18. Một job có thể là pipeline

Giả sử Bash chạy:

```bash
sleep 90 | cat
```

Đây là một pipeline: `sleep` không tạo output nhưng giữ đầu pipe mở, còn `cat` đợi dữ liệu/EOF. Shell tương tác có job control thường quản lý **cả pipeline là một job**, dù có hai tiến trình.

Nhấn Ctrl+Z trong foreground có thể dừng cả foreground process group, khiến Bash báo một job Stopped. Sau đó:

```bash
jobs -l
bg %1
fg %1
```

cho phép điều khiển job ấy như một đơn vị.

### Tại sao `jobs -p` không thay thế `ps`?

Pipeline có thể chứa PID của `sleep` và PID của `cat`. Tùy shell, `jobs -p` có thể cho PID đại diện/process group leader hoặc thông tin không phải toàn bộ cây con. Nếu cần nhìn từng process, dùng công cụ quan sát hệ điều hành và hiểu **PID/PGID**.

### Status của pipeline

Trong Bash, status pipeline bình thường phản ánh lệnh cuối, trừ khi cấu hình `pipefail`. Do đó, `fg` đưa job về foreground **không tự bảo đảm mọi thành phần pipeline thành công**. Nếu cần phân loại lỗi từng công cụ, cần thiết kế pipeline và thu status phù hợp.

## 19. Khi background job ghi ra stdout/stderr

Job nền có thể in log trực tiếp lên cùng terminal:

```bash
(
    sleep 1
    printf 'Background says hello\n'
) &
```

Bạn có thể thấy dòng output xuất hiện **giữa các lệnh đang gõ**. Điều đó bình thường vì file descriptor stdout/stderr của job có thể vẫn trỏ tới terminal.

### Tách output theo file

Trong một thư mục lab riêng, có thể dùng:

```bash
sleep 60 > './lab-sleep.out' 2> './lab-sleep.err' &
```

Nhưng lệnh này sẽ tạo/cắt ngắn tệp nếu đường dẫn đã tồn tại. Khi thao tác thật, hãy chọn tên tệp an toàn, kiểm tra thư mục và chính sách ghi đè.

Đối với chương trình chạy lâu, nên cân nhắc:

- Ghi stdout/stderr ra nơi do người dùng kiểm soát.
- Tránh nhiều job cùng ghi chung một tệp mà không có cơ chế đồng bộ.
- Đặt tên log theo task ID nếu xử lý đồng thời.
- Không in secret hoặc token vào log.

**Background không tự đồng nghĩa đầu ra im lặng.**

## 20. Background job đọc stdin từ terminal

Một điểm khó: khi một job chạy **ở background** nhưng cố đọc từ controlling terminal, hệ thống Unix thường gửi tín hiệu **SIGTTIN** tới background process group, khiến nó bị dừng theo hành vi mặc định.

Ví dụ không nên dùng làm bài lab bắt buộc:

```bash
cat &
```

Trong một terminal phù hợp, `cat` có thể bị dừng khi cố đọc từ bàn phím. `jobs` có thể báo trạng thái kiểu:

```text
Stopped (tty input)
```

**Vì sao?** Terminal chỉ cho foreground process group tương tác đọc từ terminal theo quy tắc job control. Một background job không thể “giành” bàn phím chỉ bằng cách dùng `bg`.

Nếu cần nhập tương tác, đưa job vào foreground:

```bash
fg %1
```

Nếu chương trình cần hoạt động thực sự không tương tác, hãy cấp stdin từ **file, pipe hoặc `/dev/null`** theo hợp đồng, thay vì mặc định terminal sẽ luôn sẵn sàng.

## 21. Background job ghi terminal và SIGTTOU

Việc background job **ghi** lên terminal có thể được phép trong cấu hình thông thường; đó là lý do log nền thường xen vào prompt. Tuy nhiên, terminal có chế độ `TOSTOP`, khi bật có thể làm background process group bị dừng khi ghi output.

Trong môi trường hỗ trợ, xem cấu hình:

```sh
stty -a
```

Một số terminal hiển thị `-tostop` khi chế độ dừng tác vụ nền ghi ra terminal đang tắt, hoặc `tostop` khi bật.

Tín hiệu liên quan là **SIGTTOU**. Ngoài hành vi ghi thông thường khi `TOSTOP` bật, các thao tác điều khiển terminal nhất định từ background còn có quy tắc SIGTTOU riêng.

### Không cần bật `stty tostop` trong bài lab

Việc thay cài đặt terminal có thể khiến job đang chạy bị dừng bất ngờ. Nếu bạn không hiểu cách khôi phục cấu hình, tốt hơn chỉ **quan sát** `stty -a` và học khái niệm. Khi cần script tự động ổn định, chuyển stdout/stderr tới file hoặc kênh log phù hợp là lựa chọn dễ đoán hơn.

## 22. Trạng thái Running, Stopped, Done, Terminated

Một số thông báo shell thường gặp:

| Thông báo | Ý nghĩa gần đúng | Hành động thường hợp lý |
| --- | --- | --- |
| `Running` | Job đang chạy/được tiếp tục. | Theo dõi, `fg` nếu cần tương tác. |
| `Stopped` | Job bị dừng do tín hiệu. | `fg` hoặc `bg` nếu an toàn để tiếp tục. |
| `Stopped (tty input)` | Background job cố đọc terminal và bị dừng. | `fg` để tương tác hoặc cấp stdin khác. |
| `Done` | Job đã hoàn tất theo báo cáo của shell. | Đọc status nếu cần; không `fg` lại job đã xong. |
| `Exit N` | Job kết thúc với mã khác `0` theo cách trình bày của shell. | Xem nguyên nhân, mã và log. |
| `Terminated`/thông báo tín hiệu | Job bị kết thúc do tín hiệu. | Phân biệt hủy chủ động và sự cố. |

**Một job Stopped vẫn có thể giữ tài nguyên.** Một job Done có thể đã được shell thông báo và loại khỏi job table. Các chuỗi chính xác phụ thuộc Bash/Zsh/shell và cấu hình job notification.

Đừng diễn giải `Done` là dữ liệu đầu ra đúng: nó phản ánh **kết thúc tiến trình/job**, không xác nhận điều kiện nghiệp vụ.

## 23. `jobs` có thể thay đổi sau mỗi lần bạn nhìn

Một job chạy nền có thể hoàn tất ngay sau khi bạn gọi:

```bash
jobs
```

Đến lúc dùng:

```bash
fg %1
```

nó đã kết thúc và jobspec không còn hợp lệ. Đây là chuyện bình thường của tiến trình bất đồng bộ.

### Hệ quả thực tế

- Không giữ `%1` trong tài liệu rồi trông chờ nó luôn chỉ cùng job.
- Không coi job number là ID bền vững qua phiên shell.
- Khi có nhiều job, quan sát `jobs -l` trước khi thao tác.
- Nếu job đã xong, đọc kết quả/log hoặc khởi chạy mới theo chính sách, không cố phục hồi bằng `fg`.
- Trong script, lưu PID/job handle và xử lý trạng thái hoàn tất theo cơ chế phù hợp thay vì dựa vào danh sách `jobs` được in trước đó.

## 24. `fg`/`bg` không quản lý job của shell khác

Mở hai cửa sổ terminal A và B:

- Terminal A chạy `sleep 90 &` và in `[1] PID_A`.
- Terminal B cũng có thể có job `[1]` hoàn toàn khác.
- Ở terminal B, `fg %1` không thể điều khiển job số 1 **của terminal A** chỉ vì chúng cùng có số 1.

Jobspec được shell diễn giải dựa trên **job table của chính shell đó**. Nếu cần quản lý một process ở cấp hệ điều hành từ shell khác, phải dùng cơ chế process management có quyền và PID/process group chính xác, nhưng thao tác đó không đồng nghĩa chuyển controlling TTY/foreground của terminal A.

### Không suy từ PID rồi `kill` bừa

PID có thể được tái sử dụng. Chỉ gửi tín hiệu tới process do bạn quản lý hoặc có quyền điều hành rõ ràng, và kiểm tra đúng danh tính trước khi tác động. Đặc biệt không sử dụng tín hiệu nhóm với các số được đoán từ output cũ.

## 25. `fg` và `bg` có thể có đối số mặc định

Trong Bash, nếu không chỉ rõ jobspec:

```bash
fg
bg
```

shell thường nhắm tới **current job** (dấu `+` trong kết quả `jobs`). Điều này thuận tiện khi chỉ có một job tạm dừng, nhưng dễ sai khi có nhiều công việc.

Thói quen tốt:

```bash
jobs
fg %2
```

hoặc:

```bash
jobs
bg %1
```

để diễn đạt **job cụ thể**. Nếu job numbers đổi vì một job kết thúc, cần xem lại danh sách.

### `%-` có ích khi chuyển giữa hai job

Trong một phiên có hai job dừng, `%+` và `%-` thường cho phép chọn current/previous job. Nhưng nếu bạn vừa tạo/thay đổi job, thứ tự current/previous có thể đổi; không dùng cú pháp này như định danh bền vững.

## 26. Tạm dừng, tiếp tục và kết thúc không giống nhau

Có ba hành động riêng:

1. **Stop**: process chưa hoàn tất, chỉ tạm ngừng chạy theo tín hiệu.
2. **Continue**: đưa process đã dừng trở lại trạng thái có thể chạy.
3. **Terminate**: yêu cầu tiến trình kết thúc.

Đối với terminal job control:

| Mục đích | Cách thường dùng |
| --- | --- |
| Tạm dừng foreground job | Ctrl+Z trong terminal hỗ trợ. |
| Tiếp tục ở background | `bg %job`. |
| Tiếp tục ở foreground | `fg %job`. |
| Ngắt foreground job | Ctrl+C; phụ thuộc xử lý SIGINT của chương trình. |
| Chờ background job trong script | `wait "$pid"` với PID đã lưu. |

**Không dùng `bg` như lệnh “đóng job”.** Nó làm job chạy tiếp. **Không dùng `fg` như lệnh “restart job từ đầu”.** Nó chỉ điều khiển job hiện tại.

## 27. Exit status sau foreground job

Khi foreground command kết thúc, shell cập nhật `$?` theo kết quả của command/job theo quy tắc shell:

```bash
sh -c 'exit 7'
printf 'Status: %s\n' "$?"
```

Kết quả `Status: 7` cho thấy command đã thất bại theo hợp đồng mã.

Nếu bạn dùng:

```bash
fg %1
```

và job sau đó kết thúc, shell cũng có thể trả status của job qua lệnh `fg` theo quy tắc tương ứng. Nhưng status này phải được đọc **ngay sau khi `fg` trả quyền điều khiển** và phải phân biệt trường hợp job **bị dừng lại** với việc job hoàn tất.

### Tránh đọc `$?` quá muộn

```bash
fg %1
rc=$?
printf 'Foreground job status=%s\n' "$rc"
```

`rc=$?` nên đứng ngay sau `fg`. Nếu bạn chạy thêm `jobs`, `echo` hoặc lệnh khác trước khi chụp, `$?` có thể đã phản ánh lệnh đó.

**Tuy nhiên:** Với logic tự động hóa cần chính xác, tốt hơn dùng `wait` và lưu PID trong script, thay vì điều khiển foreground bằng tay rồi dựa trên biến `$?`.

## 28. Background job và `wait`

Trong một script Bash/POSIX:

```sh
sh -c 'exit 7' &
pid=$!

if wait "$pid"; then
    rc=0
else
    rc=$?
fi

printf 'Background status=%s\n' "$rc"
```

`wait "$pid"` yêu cầu shell đợi child/background job phù hợp và thu status. Nếu child trả `7`, biến `rc` thường là `7` như kỳ vọng.

### Vì sao dùng `if wait ...`?

Với `set -e`, một câu `wait "$pid"` trả nonzero đứng độc lập có thể khiến script rời sớm trước khi chụp mã lỗi. Đặt `wait` trong điều kiện `if` giúp kiểm tra thất bại có chủ đích.

### Không dùng `wait` không tham số để thu mọi mã lỗi

Một lệnh `wait` không đối số chờ những job bất đồng bộ mà shell biết tới nhưng trong POSIX shell thường trả `0` khi hoàn tất bình thường; nó **không phải bảng tổng hợp tất cả child exit status**. Khi muốn phát hiện một job cụ thể thất bại, lưu từng PID và `wait "$pid"` riêng.

## 29. Shell job control không phải bộ giới hạn đồng thời

Ví dụ:

```sh
for number in 1 2 3 4 5 6 7 8; do
    sleep 1 &
done
wait
```

đưa tám job ra nền gần như cùng lúc. Job control của shell có thể theo dõi chúng, nhưng **không tự giới hạn số lượng tối đa**. Với hàng nghìn tác vụ nặng, điều này có thể gây hết RAM, PID, descriptor hoặc quá tải API.

Nếu mục tiêu là giới hạn tối đa N job đồng thời, cần scheduler/worker pool dùng PID + `wait` hoặc công cụ như GNU `xargs -P`, GNU Parallel, PowerShell `-ThrottleLimit` trong môi trường thích hợp.

**`jobs` không phải rate limiter và `bg` không phải scheduler.**

## 30. Lệnh `jobs` trong script: điều cần tránh

Có thể gặp script như:

```sh
#!/bin/sh

sleep 5 &
jobs
fg %1
```

Đừng xem đó là một script portable. Vấn đề:

- Shell chạy script thường **không tương tác** và job control có thể tắt.
- Shell `/bin/sh` có thể không hỗ trợ `fg`/`bg` như Bash tương tác.
- Jobspec `%1` có thể không tồn tại hoặc không có foreground TTY.
- Chạy qua cron/CI thường không có controlling terminal để `fg`.
- Dù `jobs` liệt kê background tasks, điều đó **không** chứng minh monitor mode đã bật.

Thiết kế đúng hơn cho tự động hóa:

```sh
#!/bin/sh

sleep 1 &
pid=$!

if wait "$pid"; then
    printf 'Child completed\n'
else
    rc=$?
    printf 'Child failed with code=%s\n' "$rc" >&2
    exit "$rc"
fi
```

Script tự động **quản lý vòng đời child bằng PID**, không yêu cầu người dùng đang tương tác với terminal.

## 31. POSIX sh, Bash, Zsh và Fish không có hành vi giống hệt

Tài liệu hệ shell có thể mô tả `jobs`, `fg`, `bg`, nhưng mức hỗ trợ cụ thể khác nhau:

| Môi trường | Điều thường đúng | Điều không nên giả định |
| --- | --- | --- |
| **Bash tương tác có TTY** | Có monitor mode và `jobs`/`fg`/`bg`. | Mọi ứng dụng đều chịu Ctrl+Z/INT giống nhau. |
| **POSIX sh tương tác có job control** | Có cơ chế job control tương ứng khi được hỗ trợ. | `/bin/sh` trên mọi OS đều tương đương Bash. |
| **Dash/noninteractive sh** | `&`, `$!`, `wait` phù hợp cho job nền. | `fg`/`bg` dùng được trong mọi script. |
| **Zsh tương tác** | Có job control phong phú. | Cú pháp option và thông báo giống chính xác Bash. |
| **Fish tương tác** | Có job control, nhưng cú pháp shell khác. | Script Bash chạy nguyên vẹn trong Fish. |
| **BusyBox ash** | Có tính năng tùy cấu hình/bản build. | Bản embedded tối giản luôn có job control đầy đủ. |

Bài thực hành chủ yếu hướng tới **Bash tương tác trên hệ Unix-like**. Khi viết script portable, dùng POSIX constructs đơn giản và tránh những tùy chọn chỉ có ở một shell/version.

## 32. Kiểm tra có TTY và có tương tác hay không

Trong POSIX shell:

```sh
if [ -t 0 ]; then
    printf 'stdin is a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi
```

Tùy số descriptor:

```sh
[ -t 1 ] && printf 'stdout is a terminal\n'
[ -t 2 ] && printf 'stderr is a terminal\n' >&2
```

`[ -t 0 ]` chỉ kiểm tra descriptor 0 có trỏ tới terminal hay không. Điều đó **không chứng minh shell đang ở interactive job-control mode** hoặc terminal đó là controlling terminal.

Trong Bash:

```bash
case $- in
    *i*) printf 'Interactive Bash shell\n' ;;
    *) printf 'Non-interactive Bash shell\n' ;;
esac
```

Ký tự `i` trong `$-` phản ánh interactive flag. Kết hợp nó với khả năng có controlling TTY và monitor mode mới tạo bức tranh đầy đủ.

**Không gọi `fg` trong script chỉ vì `[ -t 0 ]` thành công**. Một script có stdin là terminal vẫn có thể chạy trong shell không tương tác và không bật job control.

## 33. `stty -a`: cấu hình phím điều khiển của terminal

Trong một terminal Unix-like:

```sh
stty -a
```

có thể hiển thị các control characters, ví dụ:

```text
intr = ^C; quit = ^\; susp = ^Z;
```

Đây là ví dụ minh họa, không nhất thiết là output của hệ thống bạn.

| Thuộc tính | Vai trò |
| --- | --- |
| `intr` | Ký tự yêu cầu interrupt, thường Ctrl+C. |
| `susp` | Ký tự yêu cầu suspend, thường Ctrl+Z. |
| `quit` | Ký tự yêu cầu quit, thường Ctrl+\\. |
| `tostop` | Cấu hình liên quan việc background job ghi terminal. |

Trong các môi trường giả lập terminal, IDE, notebook hoặc container, các thiết lập có thể khác. `stty` có thể thất bại nếu stdin không phải terminal; đây là lý do script chạy trong pipeline thường không thể dùng cùng cơ chế tương tác.

### Tránh thay đổi cấu hình khi chưa hiểu cách khôi phục

Một số lệnh `stty` thay đổi echo, canonical input hoặc control characters. Nếu thao tác sai, terminal có thể “không hiện chữ gõ”. Để học job control, **chỉ cần đọc `stty -a`**, không phải chỉnh cấu hình.

## 34. `SIGHUP`: chuyện gì xảy ra khi đóng terminal?

Khi phiên terminal hoặc kết nối điều khiển bị ngắt, hệ điều hành và shell có thể gửi **SIGHUP** hoặc những tín hiệu liên quan theo quy tắc session/job control. Bash tương tác cũng có chính sách riêng khi thoát và đối với job đang chạy hoặc dừng.

Những giả định không an toàn:

- “Đã dùng `&` thì job chắc chắn sống sau logout.”
- “Đã dùng `bg` thì job không còn liên kết terminal.”
- “Đóng cửa sổ chỉ làm mất prompt, không ảnh hưởng child.”
- “Mọi môi trường SSH/container đều gửi SIGHUP giống nhau.”

**Thực tế:** Tùy shell, terminal, process group, session, cấu hình và supervisor, một job có thể nhận SIGHUP, bị chấm dứt do service manager hoặc tiếp tục nhưng mất kênh I/O.

Nếu phải bảo đảm công việc dài hạn tiếp tục qua mất kết nối, hãy chọn cơ chế phù hợp và **kiểm thử chính môi trường triển khai**, thay vì dựa vào `bg`.

## 35. `nohup`: bỏ qua SIGHUP, không phải daemon hóa hoàn chỉnh

Trên nhiều Unix-like:

```sh
nohup some-command > './job.log' 2>&1 < /dev/null &
```

`nohup` thường cấu hình command bỏ qua **SIGHUP**, hữu ích khi cần chống hangup ở một số môi trường. Tuy nhiên:

- Nó **không phải** cơ chế service manager.
- Nó **không** tự restart job bị crash.
- Nó **không** bảo đảm job sống sót nếu cgroup/container/session bị hệ thống cưỡng bức dừng.
- Nó **không** bảo đảm command ngừng dùng những tài nguyên khác gắn với phiên.
- Nó **không** biến một công việc tương tác thành ứng dụng không tương tác.
- Nó **không** quản lý status, log rotation, health check hoặc deadline.

Ví dụ trên dùng `some-command` như placeholder, **không nên chạy khi chưa thay bằng lệnh đáng tin**. Redirection `>` có thể cắt ngắn log cũ; chọn đường dẫn log trong workspace do bạn kiểm soát và kiểm tra chính sách ghi đè.

### Khi nào phù hợp?

Một lệnh đơn giản, không cần người dùng nhập, không có yêu cầu restart và môi trường cho phép để process tiếp tục sau khi parent rời có thể dùng `nohup`. Với job production dài hạn, ưu tiên service manager hoặc hệ thống điều phối có vòng đời rõ.

## 36. `disown`: gỡ job khỏi bảng của Bash

Bash có builtin riêng:

```bash
disown %1
```

thường loại job khỏi job table của shell, nên shell không còn quản lý nó như jobspec đó. Bash cũng hỗ trợ dạng:

```bash
disown -h %1
```

để đánh dấu job không nhận SIGHUP **từ Bash khi Bash gửi hangup cho jobs theo quy tắc của nó**, mà không nhất thiết loại job khỏi bảng ngay.

**Không có nghĩa `disown` là bảo vệ tuyệt đối trước mọi tín hiệu hoặc supervisor.**

| Thao tác | Điều chính nó làm | Điều không bảo đảm |
| --- | --- | --- |
| `bg %1` | Tiếp tục job trong background. | Không detach khỏi terminal/session. |
| `disown %1` (Bash) | Gỡ job khỏi job table của Bash. | Không tự tạo daemon/service. |
| `disown -h %1` (Bash) | Đổi cách Bash xử lý SIGHUP cho job đó. | Không chống mọi SIGHUP từ nguồn khác. |
| `nohup command ... &` | Khởi động command với SIGHUP bị ignore theo tiện ích. | Không tự quản lý restart hoặc lifetime container. |
| `tmux`/`screen` | Cung cấp một phiên terminal có thể detach/reattach. | Không bảo đảm sống qua máy crash hoặc session bị kill cưỡng bức. |

**Lưu ý:** `disown` không phải POSIX shell builtin bắt buộc. Đừng đặt `disown` vào script `/bin/sh` portable.

## 37. `tmux` và `screen`: giữ phiên terminal tương tác

Nếu bạn đang thao tác SSH và cần một phiên shell có thể quay lại sau mất kết nối, **terminal multiplexer** như `tmux` hoặc GNU `screen` thường phù hợp hơn cố giữ một lệnh interactive bằng `bg`.

Ví dụ ý tưởng với `tmux` đã cài:

```sh
tmux new -s lesson-session
```

Trong phiên đó bạn chạy lệnh và có thể detach theo phím tắt của tmux; sau khi kết nối lại, dùng:

```sh
tmux attach -t lesson-session
```

Đây là **tiện ích ngoài shell**, không bảo đảm được cài sẵn và phím tắt/dữ liệu phiên phụ thuộc cấu hình.

### Phân biệt detach của tmux với `bg`

- `bg` đưa **job** ra background trong cùng phiên shell.
- `tmux` detach **giao diện terminal client** khỏi một phiên terminal do tmux server quản lý.
- `tmux` có thể giữ **foreground interactive job bên trong pane**, dù người dùng tạm ngắt kết nối.
- Nếu máy chủ khởi động lại hoặc tmux server bị dừng, không có bảo đảm job vẫn sống.

Khi cần chạy service tự động qua reboot, các công cụ như systemd hoặc hệ điều phối chuyên dụng thường phù hợp hơn tmux.

## 38. `exit`, `logout` và shell có stopped jobs

Một số shell tương tác, bao gồm Bash trong các tình huống phù hợp, có thể cảnh báo khi bạn cố `exit` trong lúc còn job **Stopped**:

```text
There are stopped jobs.
```

Thông điệp này là cảnh báo bạn có thể đang bỏ quên editor hoặc tiến trình đang giữ tài nguyên. Đừng nhấn `exit` lặp lại theo phản xạ nếu không biết hậu quả.

### Quy trình thoát phiên có trách nhiệm

1. Chạy `jobs -l` để xem các job của shell hiện tại.
2. Xác định job nào đang Stopped, Running hoặc đã Done.
3. Với job cần hoàn tất, tiếp tục bằng `fg`/`bg` rồi theo dõi.
4. Với job không cần tiếp tục, dùng cơ chế hủy đúng ứng dụng và quyền sở hữu.
5. Với job cần sống qua logout, chọn `tmux`, `nohup`, service manager hoặc cơ chế được môi trường hỗ trợ.
6. Kiểm tra file/log/status trước khi đóng phiên.

Việc shell cảnh báo hoặc gửi HUP lúc thoát có thể khác giữa **login shell**, **interactive shell**, chế độ **huponexit** của Bash và cấu hình hệ thống. Không coi cảnh báo là một “cơ chế backup” cho dữ liệu chưa lưu.

## 39. Khi job bị stopped nhưng vẫn giữ file/lock

Một process bị dừng không được hệ điều hành tự giải phóng toàn bộ tài nguyên như khi nó đã kết thúc. Nó có thể vẫn:

- Giữ file descriptor tới một file mở.
- Giữ advisory lock hoặc một trạng thái khóa do ứng dụng quản lý.
- Chiếm bộ nhớ.
- Giữ transaction hoặc kết nối tới hệ thống ngoài theo cách backend diễn giải.
- Giữ terminal ở một trạng thái hiển thị cần khôi phục.
- Khiến các process khác chờ tài nguyên.

Vì thế, `Ctrl+Z` không phải giải pháp an toàn để “đóng băng” mọi tác vụ. Với hoạt động database, thao tác chỉnh sửa hoặc chương trình đang giữ khóa, hãy tìm cơ chế pause/cancel do ứng dụng hỗ trợ hoặc để hoàn tất có kiểm soát.

**Một số tài nguyên có timeout riêng** khi process dừng; điều đó càng khiến việc tạm dừng có thể tạo lỗi khó đoán thay vì bảo toàn trạng thái.

## 40. Quan sát process group và TTY bằng `ps`

Trên nhiều hệ Unix-like, `ps` có thể hiển thị PID, PPID, PGID, SID, trạng thái và terminal:

```sh
ps -o pid,ppid,pgid,sid,stat,tty,command -p "$pid"
```

Trong đó `pid` phải là biến đã được bạn lấy từ một job **do chính mình tạo**. Cú pháp cột và tên trường có thể khác giữa GNU/Linux, BSD và macOS; hãy kiểm tra `ps` của hệ đang dùng.

| Trường | Ý nghĩa thường gặp |
| --- | --- |
| `PID` | ID của tiến trình. |
| `PPID` | ID của tiến trình cha. |
| `PGID` | ID nhóm tiến trình. |
| `SID` | Session ID. |
| `STAT` | Trạng thái process theo ký hiệu của tiện ích. |
| `TTY` | Terminal liên quan, nếu có. |

### Quan sát không đồng nghĩa quyền điều khiển

`ps` là ảnh chụp trạng thái tại một thời điểm. Process có thể kết thúc hoặc đổi trạng thái ngay sau đó. PID cũng có thể tái sử dụng. Không dựa vào một dòng `ps` cũ để gửi signal cưỡng bức tới tiến trình đang phục vụ người khác.

## 41. Kiểm tra job hiện tại mà không đoán PID

Ví dụ thực hành trong Bash tương tác:

```bash
sleep 60 &
lab_pid=$!

printf 'Launched PID=%s\n' "$lab_pid"
jobs -l
```

Nếu job vẫn còn chạy, `jobs -l` cho thấy jobspec và thông tin PID. Sau đó bạn có thể kiểm tra:

```bash
ps -o pid,ppid,pgid,sid,stat,tty,command -p "$lab_pid"
```

**Lưu ý:** Nếu `sleep 60` đã xong lúc bạn kiểm tra, `ps` có thể không tìm thấy process. Đó không phải bằng chứng shell đã “mất job” bất thường.

Nếu muốn tương tác bằng `fg`/`bg`, dựa vào **job number từ `jobs`**; nếu muốn `wait` trong cùng shell, dựa vào **PID đã lưu** và các quy tắc `wait`.

## 42. Khi nào dùng `kill`, khi nào dùng `fg`/`bg`?

Tên tiện ích `kill` có thể gây hiểu nhầm: trên Unix nó thường dùng để **gửi tín hiệu**, không nhất thiết chỉ để kết thúc.

Ví dụ khái niệm:

```sh
kill -CONT "$lab_pid"
```

có thể gửi yêu cầu tiếp tục tới process có PID `lab_pid` **do bạn sở hữu**. Nhưng:

- Nó không tự đưa job lên foreground.
- Nếu pipeline gồm nhiều process, gửi tới một PID không nhất thiết tác động toàn bộ process group.
- PID có thể đã hết hạn hoặc bị tái sử dụng.
- SIGCONT có thể làm một process đang có trạng thái ứng dụng nhạy cảm chạy lại.

Với **job đang nằm trong shell tương tác của bạn**, `fg %job` và `bg %job` thường là cách rõ và phù hợp hơn để điều khiển foreground/background. Dùng `kill` khi cần gửi tín hiệu xác định và đã hiểu phạm vi của process/process group đó.

**Không dùng `kill -9` hoặc tín hiệu nhóm theo số âm trong bài lab**: những thao tác đó có thể ảnh hưởng rộng hơn job mô phỏng nếu dùng nhầm ID.

## 43. Tương tác SSH: shell và terminal ở đâu?

Khi bạn SSH vào máy khác rồi chạy Bash, job control đang diễn ra trong **shell trên máy từ xa** và terminal tương ứng (thường là pseudo-terminal do SSH cấp).

Ví dụ:

```text
Laptop terminal
    |
    | ssh connection
    v
Remote Bash + pseudo-terminal
    |
    +-- foreground/background jobs trên remote host
```

Nếu SSH connection đứt, process/session liên quan có thể nhận hangup hoặc bị điều phối theo policy của host. **Việc đã `bg` trên remote không đảm bảo job tiếp tục.**

### Khi tác vụ cần tồn tại qua mất kết nối

- Dùng `tmux`/`screen` trên remote host nếu muốn tiếp tục phiên tương tác.
- Dùng service manager hoặc job scheduler nếu cần chạy ổn định/khởi động lại.
- Với công việc đơn giản không tương tác, cân nhắc `nohup` với I/O redirection và hiểu các giới hạn.
- Ghi log/task ID ở nơi có thể truy xuất sau khi kết nối lại.
- Không dùng terminal job control làm phương thức audit duy nhất.

## 44. Job control trong container và CI/CD

Trong container không có TTY hoặc pipeline CI, bạn có thể chạy:

```sh
some-command &
pid=$!
wait "$pid"
```

để điều phối child, nhưng **không có cơ sở để dùng Ctrl+Z/fg/bg như trong terminal tương tác**.

Những đặc điểm khác:

- Container có thể có PID namespace riêng; PID bên trong không giống PID trên host.
- Khi process PID 1 của container kết thúc, runtime thường dừng vòng đời container và các process liên quan.
- CI runner có thể đặt timeout, hủy process group hoặc xóa workspace sau step.
- Shell noninteractive có thể không bật monitor mode.
- Service manager có thể giới hạn toàn bộ cgroup, bất kể `nohup`/`disown`.

**Đối với CI:** Dùng PID, exit status, timeout và cleanup rõ ràng. Đối với session tương tác: dùng `jobs`, `fg`, `bg` theo đúng job table và TTY.

## 45. Chuyển job sang nền không phải cơ chế retry

Giả sử một lệnh đang chạy thất bại và thoát mã `7`. Việc bạn trước đó đã dùng:

```bash
bg %1
```

không tự khiến shell:

- Khởi chạy lại lệnh khi lỗi.
- Kiểm tra dữ liệu đầu ra.
- Gửi cảnh báo.
- Thu mọi exit code của các process con.
- Giới hạn tối đa số lần chạy hoặc thời gian chờ.

Nếu mục tiêu là tự động retry, cần script/vòng lặp có **điều kiện kết thúc, giới hạn lần thử, backoff, timeout và mã lỗi** phù hợp. Job control chỉ điều chỉnh nơi job chạy và cách người dùng điều khiển nó trong terminal.

## 46. PowerShell: `Start-Job` khác Unix `bg`

PowerShell có khái niệm **background jobs**, nhưng không đồng nhất với job control của Bash/terminal process groups.

Ví dụ trong PowerShell hỗ trợ `Start-Job`:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 2
    'Job result'
}

Get-Job -Id $job.Id
Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
```

Ý nghĩa:

- `Start-Job` tạo background job theo mô hình PowerShell.
- `Get-Job` liệt kê những **PowerShell jobs** được session quản lý, không phải toàn bộ process hệ điều hành.
- `Wait-Job` đợi kết thúc.
- `Receive-Job` lấy output/error streams theo quy tắc job.
- `Remove-Job` gỡ job khỏi job repository trong session, không tự xóa mọi file đã được job tạo.

Trên Windows PowerShell 5.1 và PowerShell 7, `Start-Job` thường dùng một PowerShell process con; các dạng thread job và remote job có mô hình khác.

### Không dùng `fg %1` để điều khiển PowerShell job

PowerShell không cung cấp trực tiếp một bản tương đương POSIX `fg %1`/`bg %1` cho controlling terminal process groups theo cú pháp Bash. Với PowerShell, dùng command/job API của PowerShell và hiểu lifecycle theo loại job.

## 47. PowerShell: phân biệt jobs, native processes và runspaces

| Cơ chế | Ví dụ | Đơn vị được quản lý |
| --- | --- | --- |
| `Start-Job` | `Start-Job { ... }` | PowerShell background job, thường process-based. |
| `Start-ThreadJob` | `Start-ThreadJob { ... }` nếu module có sẵn | Thread-based PowerShell job/runspace. |
| `ForEach-Object -Parallel` (PowerShell 7+) | `1..5 | ForEach-Object -Parallel { ... }` | Các scriptblock chạy trong runspace. |
| `Start-Process` | `Start-Process -FilePath ... -PassThru` | Native process với PID/ExitCode. |
| `Get-Process` | `Get-Process` | Các process hệ điều hành mà PowerShell có thể quan sát. |
| `Get-Job` | `Get-Job` | PowerShell jobs mà session quản lý. |

`Get-Job` **không** liệt kê mọi kết quả của `Get-Process`. Một job ở trạng thái `Completed` cũng không tự đảm bảo chương trình native bên trong đã trả `0`; phải kiểm tra `$LASTEXITCODE` trong scriptblock hoặc trả một kết quả có status rõ ràng.

PowerShell dùng `$?` như giá trị Boolean cho thành công của lệnh/câu lệnh gần nhất, còn `$LASTEXITCODE` thường giữ mã kết thúc của native command. Đó là mô hình lỗi khác với Bash `$?`.

## 48. CMD trên Windows: `start` không phải `bg`

Trong CMD, cú pháp:

```cmd
start "" /b cmd /c "echo demo"
```

có thể khởi chạy command mà không mở thêm cửa sổ theo mục đích `/b`, trong khi:

```cmd
start "" /wait cmd /c "echo demo"
```

yêu cầu chờ command kết thúc. Hai cú pháp này **không mang đầy đủ job control kiểu Unix**:

- Không có job table với jobspec `%1` theo nghĩa Bash.
- Không có thao tác `fg %1` và `bg %1` trực tiếp.
- `start` không tự thu mọi mã kết thúc của các process con khi chạy không chờ.
- Ctrl+C/Ctrl+Break của Windows có cơ chế console control events khác POSIX signals.

**Đừng đưa ví dụ Bash `jobs`/`fg`/`bg` vào file `.cmd` rồi mong chạy được.** Nếu cần quản lý background jobs chính xác trên Windows, PowerShell và API process thường thích hợp hơn.

## 49. An toàn khi có nhiều job in ra terminal

Nếu nhiều job chạy nền:

```bash
(
    printf 'Job A: start\n'
    sleep 1
    printf 'Job A: end\n'
) &

(
    printf 'Job B: start\n'
    sleep 1
    printf 'Job B: end\n'
) &
```

stdout của chúng có thể xen kẽ. Bạn không nên dựa vào **thứ tự log** để khẳng định thứ tự kết thúc hoặc kết quả đúng. `jobs` có thể giúp quan sát status, còn chương trình gọi nên gắn log với **task ID** và kiểm tra exit status.

Với script xuất JSON/CSV, trộn thông báo background vào stdout có thể làm hỏng dữ liệu. Nên phân biệt:

- stdout cho kết quả máy đọc.
- stderr cho log/chẩn đoán.
- file log riêng cho mỗi job nếu có yêu cầu audit.
- status rõ ràng cho từng worker.

**Job control là cách điều khiển tiến trình, không phải cơ chế đồng bộ output hay bảo vệ file khỏi ghi đè.**

## 50. Debug: job đã kết thúc hay chỉ bị dừng?

Một cách chẩn đoán thực tế:

1. Dùng `jobs -l` trong **shell đã khởi chạy job**.
2. Kiểm tra trạng thái `Stopped`, `Running`, `Done` hoặc thông báo lỗi.
3. Nếu Stopped, xét nguyên nhân: Ctrl+Z, đọc terminal ở background, cấu hình TOSTOP hoặc tín hiệu bên ngoài.
4. Nếu Running mà không có output, xét chương trình đang chờ I/O, sleep, lock hoặc backend.
5. Nếu Done, kiểm tra output và status thay vì cố `fg`.
6. Nếu không có trong `jobs`, xác định job thuộc shell nào, đã kết thúc chưa hoặc đã bị `disown` chưa.
7. Nếu cần quan sát process hệ thống, dùng `ps`/công cụ phù hợp với **PID đã xác định**, không đoán từ job number.

### Tình huống “bg rồi Stopped lại”

Khi chạy `bg %1` thấy job tiếp tục nhưng ngay sau đó lại Stopped, một nguyên nhân phổ biến là job cố đọc terminal trong background, gây SIGTTIN.

Hướng giải quyết đúng thường là **đưa vào foreground** để nhập, hoặc thiết kế lại stdin thành file/pipe. Gọi `bg` nhiều lần không giải quyết việc chương trình vẫn cần đọc terminal.

## 51. Các lỗi thường gặp và cách sửa

| Hiện tượng hoặc sai lầm | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `fg %1` báo no such job. | Job đã xong, số job đổi hoặc thuộc shell khác. | `jobs -l` trong đúng shell; không dùng ID cũ. |
| Nhầm `%1` là PID 1. | Jobspec khác PID. | Nhìn `[1]` trong `jobs`, phân biệt `$!`. |
| Gõ `bg` nhưng chương trình lại Stopped. | Background job có thể đọc TTY, nhận SIGTTIN. | `fg` để tương tác hoặc cấp stdin rõ ràng. |
| Ctrl+Z được hiểu là “đã thoát”. | Tạm dừng không kết thúc tiến trình. | Xem `jobs`, tiếp tục hoặc hủy theo chính sách. |
| Ctrl+C không dừng ứng dụng. | Chương trình bắt/bỏ qua SIGINT hoặc terminal mode khác. | Xem cơ chế hủy của ứng dụng, tránh kill mù. |
| `jobs` không hiển thị process trên hệ thống. | Job table chỉ thuộc shell hiện tại. | Dùng `ps`/công cụ OS nếu cần xem process. |
| Job in log xen vào prompt. | stdout/stderr vẫn kết nối terminal. | Redirect log hoặc chạy dưới multiplexer. |
| Đóng SSH khiến job mất. | Background job vẫn gắn với session/policy HUP. | `tmux`, service manager hoặc `nohup` phù hợp. |
| `nohup` vẫn không giữ job trong container. | Container/cgroup bị dừng cưỡng bức. | Dùng cơ chế lifecycle của platform. |
| `disown` không có trong `/bin/sh`. | Bash extension, không phải POSIX bắt buộc. | Không dùng trong script sh portable. |
| `fg` lỗi trong CI. | Noninteractive shell không có job control/TTY. | Quản lý PID và `wait`, không dùng `fg`. |
| `wait` không tham số che lỗi child. | Không có bảng trạng thái riêng. | Lưu PID bằng `$!`, `wait "$pid"`. |
| Job stopped vẫn giữ lock. | Stop không giải phóng resource. | Tiếp tục/hủy an toàn theo ứng dụng. |
| Pipeline nhiều process nhưng `jobs -p` một PID. | Job có thể là process group. | Quan sát PGID và các thành viên bằng OS tools. |
| Gọi `kill -CONT PID` mà không thấy foreground. | SIGCONT chỉ tiếp tục, không đổi TTY foreground. | `fg %job` trong shell sở hữu job. |
| Nhiều job ghi chung output, mất dữ liệu. | Không có đồng bộ ghi. | Output riêng, bước tổng hợp hoặc lock. |
| Coi `bg` là giới hạn song song. | `bg` không giới hạn số job. | Dùng scheduler/semaphore có N rõ. |
| Copy cú pháp Bash vào PowerShell/CMD. | Khác job model và cú pháp. | Dùng `Get-Job`, `Wait-Job`, `Start-Process` thích hợp. |

## 52. Bài tập tự kiểm tra

### Bài 1 — Job number và PID

Một shell in:

```text
[2] 6381
```

sau khi chạy `sleep 60 &`. Số `2` và `6381` khác nhau thế nào?

**Đáp án:** `2` là **job number** trong bảng jobs của shell; `6381` là PID được thông báo. `fg %2` dùng jobspec của shell, không nhắm PID 2.

### Bài 2 — Ctrl+Z và Ctrl+C

Phím nào thường dừng tạm một foreground job, phím nào thường gửi interrupt?

**Đáp án:** Ctrl+Z thường gửi SIGTSTP để **stop**; Ctrl+C thường gửi SIGINT để **ngắt**. Chương trình có thể xử lý tín hiệu, nên tác động thực tế có thể khác.

### Bài 3 — `fg`

`fg %1` có chạy lại command từ đầu không?

**Đáp án:** Không. Nó chuyển **job hiện có** về foreground; nếu job stopped, shell thường gửi SIGCONT để tiếp tục.

### Bài 4 — `bg`

`bg %1` có đồng nghĩa chương trình sẽ sống mãi qua logout không?

**Đáp án:** Không. Nó chỉ đưa job stopped trở lại chạy ở background; job vẫn có thể liên quan đến terminal/session và chịu HUP hoặc chính sách dừng của môi trường.

### Bài 5 — Xem jobs hiện tại

Lệnh nào nên dùng để xem job number, status và PID trong Bash?

**Đáp án:**

```bash
jobs -l
```

Nó chỉ liệt kê jobs thuộc shell hiện tại.

### Bài 6 — Current job

Trong output `jobs`, dấu `+` thường biểu thị điều gì?

**Đáp án:** Current job, thường là job mặc định nếu chạy `fg`/`bg` không đối số; dấu `-` thường là previous job.

### Bài 7 — Pipeline

`cmd_a | cmd_b` có thể là mấy shell job và mấy process?

**Đáp án:** Thường là **một shell job** chứa ít nhất **hai process** (và có thể nhiều hơn tùy công cụ), dùng process group để điều phối terminal.

### Bài 8 — Background read

Vì sao `cat &` có thể bị dừng ngay khi cố đọc bàn phím?

**Đáp án:** Background process group cố đọc controlling terminal có thể nhận **SIGTTIN** và dừng theo hành vi mặc định; đưa job vào foreground hoặc thay stdin phù hợp.

### Bài 9 — SIGSTOP

`SIGSTOP` và `SIGTSTP` giống nhau hoàn toàn không?

**Đáp án:** Không. Cả hai có thể khiến process dừng, nhưng SIGSTOP **không thể bắt hoặc bỏ qua**; SIGTSTP có thể được chương trình xử lý theo quy tắc tín hiệu.

### Bài 10 — SIGCONT và `fg`

Gửi `SIGCONT` tới một PID có tương đương `fg %job`?

**Đáp án:** Không. SIGCONT tiếp tục tiến trình, còn `fg` còn chuyển foreground terminal về process group của job và đợi tương tác/kết quả.

### Bài 11 — Script tự động

Vì sao trong CI nên dùng `&`, `$!`, `wait "$pid"` thay vì `fg %1`?

**Đáp án:** CI thường không có job control tương tác và controlling terminal. PID + wait là cơ chế quản lý background child thích hợp hơn cho script.

### Bài 12 — `wait` và status

Viết đoạn lấy mã thoát của background child trả `7`.

**Đáp án:**

```sh
sh -c 'exit 7' &
pid=$!

if wait "$pid"; then
    rc=0
else
    rc=$?
fi

printf '%s\n' "$rc"
```

Kết quả mã là `7` trong điều kiện thực thi thông thường.

### Bài 13 — `nohup`

Có phải `nohup` tự restart một chương trình bị crash và ghi log rotation không?

**Đáp án:** Không. Nó chủ yếu điều chỉnh xử lý SIGHUP và một số I/O mặc định của tiện ích. Restart, health check và log rotation thuộc service manager hoặc công cụ quản lý khác.

### Bài 14 — `disown`

Vì sao `disown` không nên được dùng như builtin POSIX `sh`?

**Đáp án:** Vì `disown` là tính năng riêng của Bash/một số shell, không được bảo đảm trên mọi `/bin/sh`.

### Bài 15 — Shell khác

Terminal A có job `[1]`, terminal B cũng có job `[1]`. `fg %1` ở B có điều khiển job của A không?

**Đáp án:** Không. Jobspec thuộc bảng job của **shell B**, không phải một định danh toàn hệ thống.

### Bài 16 — `stty`

`stty -a` hữu ích để quan sát thông tin gì khi Ctrl+Z không hoạt động như dự tính?

**Đáp án:** Các control characters như `susp`, `intr`, `quit` và chế độ terminal như `tostop`, khi stdin thật sự là terminal phù hợp.

### Bài 17 — PowerShell

`Get-Job` và `Get-Process` trong PowerShell có cho cùng danh sách không?

**Đáp án:** Không. `Get-Job` quản lý PowerShell job của session, còn `Get-Process` quan sát tiến trình hệ điều hành mà PowerShell có quyền xem.

### Bài 18 — CMD

`start "" /b ...` trong CMD có tương đương `bg %1` của Bash?

**Đáp án:** Không. `start /b` là cơ chế khởi chạy command theo mô hình Windows; CMD không có Bash jobspec, `fg`/`bg` và Unix controlling TTY job control tương ứng.

### Bài 19 — Resource lock

Một editor đang Stopped do Ctrl+Z. Có thể giả định nó đã giải phóng lock và lưu file không?

**Đáp án:** Không. Stopped process vẫn có thể giữ file descriptor, lock và dữ liệu chưa ghi. Cần tiếp tục hoặc hủy theo cơ chế của ứng dụng.

### Bài 20 — CI và logout

Một job cần chạy hai giờ trên remote host và phải tiếp tục nếu máy người dùng mất mạng. Bạn nên cân nhắc gì?

**Đáp án:** `tmux`/`screen` nếu cần phiên tương tác có thể reattach; service manager hoặc scheduler nếu cần lifecycle đáng tin; `nohup` có thể đủ cho tác vụ đơn giản nhưng không chống mọi chính sách container/session.

## 53. Checklist thao tác job control an toàn

- [ ] Đang ở **shell tương tác có controlling terminal** và job control thực sự hoạt động?
- [ ] Đã phân biệt job number `%1` với PID `$!`?
- [ ] Đã dùng `jobs -l` để xác định job đúng trước khi `fg`/`bg`?
- [ ] Biết Ctrl+Z là **stop**, Ctrl+C là **interrupt**?
- [ ] Hiểu chương trình có thể bắt/bỏ qua các tín hiệu đó?
- [ ] Có job nào đang Stopped và giữ tài nguyên quan trọng không?
- [ ] Có background job nào cố đọc terminal, khiến nó bị SIGTTIN không?
- [ ] Có nền job đang in lên stdout/stderr xen prompt hoặc ghi đè file?
- [ ] Với pipeline, đã hiểu một job có thể chứa nhiều process?
- [ ] Với tác vụ dài, đã quyết định cách sống qua logout/SSH disconnect?
- [ ] Không mặc định `nohup` hoặc `disown` là daemon/service manager?
- [ ] Không dùng jobspec của shell khác hoặc PID từ log cũ?
- [ ] Không gửi tín hiệu tới PID/process group không thuộc phạm vi sở hữu?
- [ ] Không dùng `fg`/`bg` trong script CI không có TTY?
- [ ] Nếu là script tự động, đã lưu `$!` và `wait "$pid"` để lấy status?
- [ ] Không xem `jobs` như danh sách toàn bộ process hoặc bộ giới hạn N?
- [ ] Đã phân biệt Bash/Posix `jobs` với PowerShell `Get-Job` và CMD `start`?
- [ ] Sau lab đã xác nhận không còn `sleep` thử nghiệm đang chạy hoặc Stopped?

## 54. Tổng kết

**Job control là cơ chế của shell tương tác để điều phối những job chạy ở foreground hoặc background thông qua process group và controlling terminal.** Trong Bash có TTY, `jobs` cho biết job của **shell hiện tại**, `fg %n` đưa job về foreground và `bg %n` tiếp tục job ở background. **Ctrl+Z thường dừng tạm (SIGTSTP), Ctrl+C thường ngắt (SIGINT)**; không được xem hai thao tác là tương đương.

Một **job không phải một PID**, `%1` không phải PID 1, và một pipeline có thể gồm nhiều process nhưng được shell quản lý như một job. `bg` không tách job khỏi session, `nohup` không phải service manager, còn `disown` là tính năng riêng của Bash/một số shell. Khi cần sống qua mất kết nối SSH, dùng terminal multiplexer hoặc cơ chế điều phối có vòng đời phù hợp.

Đối với script chạy không tương tác trong cron/CI, **đừng mô phỏng thao tác `fg`/`bg` của người dùng**; hãy quản lý các child bằng `&`, `$!`, `wait`, mã thoát, timeout và cleanup rõ ràng. PowerShell background jobs và CMD `start` có mô hình khác, nên cần lựa chọn công cụ đúng hệ sinh thái.

Khi hiểu đúng job table, jobspec, process group, terminal và tín hiệu, bạn sẽ **chuyển đổi giữa foreground và background an toàn, không dừng nhầm tiến trình và kiểm soát tốt hơn các tác vụ kéo dài trong terminal**.
