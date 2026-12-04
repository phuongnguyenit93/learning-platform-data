# Nhóm tiến trình và phiên trên Unix

## 1. Vì sao cần hiểu nhóm tiến trình và phiên?

Trong terminal Unix, bạn có thể khởi chạy một lệnh dài, nối nhiều lệnh thành pipeline, đưa công việc xuống nền bằng `&`, dùng `Ctrl+C` để ngắt hoặc `Ctrl+Z` để tạm dừng. Những thao tác này **không chỉ làm việc với một PID**. Chúng dựa vào cơ chế **nhóm tiến trình** (*process group*), **phiên** (*session*) và **terminal điều khiển** (*controlling terminal*).

Ví dụ, với một pipeline có ba công đoạn:

```sh
producer | transform | consumer
```

Ba tên trong ví dụ là **chỗ giữ chỗ** chứ không phải lệnh có sẵn. Khi dùng shell tương tác có job control, shell thường đặt những tiến trình thuộc cùng một job pipeline vào **cùng một nhóm tiến trình**. Nhờ đó, tín hiệu từ tổ hợp phím ở terminal có thể tác động đến cả job, thay vì chỉ tác động đến một tiến trình cuối cùng.

Bài này thuộc chương **Tiến trình và tác vụ** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là kết nối kiến thức về shell, luồng vào/ra, pipeline, mã thoát, script, kiểm soát tiến trình và môi trường Bash/PowerShell để tự động hóa **an toàn, dễ quan sát, dễ kiểm tra**.

### 1.1. Những khái niệm phải tách biệt

| Khái niệm | Viết tắt | Dùng để làm gì? |
| --- | --- | --- |
| Process ID | `PID` | Nhận diện một tiến trình trong ngữ cảnh hệ thống |
| Parent Process ID | `PPID` | Chỉ tiến trình cha trong quan hệ tạo tiến trình |
| Process Group ID | `PGID` | Nhận diện nhóm tiến trình phục vụ job control và gửi tín hiệu theo nhóm |
| Session ID | `SID` | Nhận diện một phiên gồm một hoặc nhiều nhóm tiến trình |
| Controlling terminal | Thường hiển thị ở `TTY` | Terminal gắn với một phiên theo cơ chế terminal của Unix |
| Foreground process group | Thường xem qua `TPGID` | Nhóm đang được terminal cho phép tương tác phía trước |

Một **process group** chứa một hoặc nhiều tiến trình. Một **session** chứa một hoặc nhiều process group. Chúng không phải cùng thứ với quan hệ **cha–con** giữa tiến trình.

> **Nguyên tắc cần nhớ:** “Cùng cha” không nhất thiết đồng nghĩa “cùng nhóm”, và “cùng nhóm” không có nghĩa các tiến trình có cùng PID. Một session có thể chứa nhóm foreground và nhiều nhóm background, nhưng ở một thời điểm, một terminal điều khiển có **một nhóm foreground**.

### 1.2. Mô hình trực quan

```mermaid
flowchart TD
    S["Session SID = 4100"] --> G0["Process group PGID = 4100: interactive shell"]
    S --> G1["Process group PGID = 4200: job pipeline foreground"]
    S --> G2["Process group PGID = 4300: background job"]
    G1 --> P1["PID 4200: stage 1"]
    G1 --> P2["PID 4201: stage 2"]
    G2 --> P3["PID 4300: worker"]
    T["Controlling terminal"] -.->|"Foreground PGID = 4200"| G1
```

Các con số trong sơ đồ là **số minh họa**, không phải PID thực tế. Nhánh từ session tới nhóm thể hiện **quan hệ thành viên**, không phải cây fork/cha–con. Một nhóm có thể có tiến trình cha ở ngoài nhóm theo diễn tiến tạo tiến trình và thay đổi nhóm.

## 2. PID và PPID: quan hệ cha–con chỉ là một chiều quan sát

Khi một tiến trình Unix tạo tiến trình khác bằng cơ chế như `fork()`, tiến trình mới có PID riêng. Tiến trình cha của nó được phản ánh qua PPID, nhưng quan hệ đó **không xác định duy nhất** process group và session của đứa con.

Tình huống thường gặp:

1. Bạn chạy shell tương tác.
2. Shell khởi tạo một hoặc nhiều tiến trình cho một job.
3. Tiến trình con ban đầu thường kế thừa PGID/SID của cha theo ngữ nghĩa khởi tạo.
4. Khi thực hiện job control, shell có thể chủ động đặt các tiến trình của job vào một **PGID riêng**.
5. Nếu chương trình tạo thêm tiến trình con, các quan hệ PPID có thể thay đổi mà nhóm/session vẫn có đặc điểm độc lập.

Khi tiến trình cha kết thúc, tiến trình con còn sống có thể được **reparent** (gán cha mới). Điều này không có nghĩa kernel tự động đổi PGID và SID của tiến trình theo PPID mới.

### 2.1. Quan sát tiến trình shell hiện hành

Trên Linux có `ps` kiểu procps, có thể thử:

```sh
ps -o pid,ppid,pgid,sid,tty,stat,comm -p "$$"
```

Giá trị `$$` là tham số shell truyền PID theo quy tắc của shell; ở Bash, trong một số cấu trúc subshell, `$$` vẫn cho PID của shell gốc thay vì PID tiến trình subshell. Cột `PID` và `PPID` giúp quan sát tiến trình và cha; `PGID` và `SID` giúp kiểm tra nhóm và phiên.

Không phải mọi bản `ps` trên mọi Unix đều hỗ trợ chính xác cùng **tập tên cột** hoặc cách hiển thị. Nếu tùy chọn bị từ chối, kiểm tra tài liệu `ps` của hệ đích; không sao chép output Linux và kỳ vọng macOS/BSD hiện giống hệt.

### 2.2. PID không thể thay thế PGID

Giả sử một job có các PID 4200, 4201 và 4202, cùng PGID 4200. Gửi tín hiệu tới **PID 4201** chỉ nhắm tiến trình đó; gửi tín hiệu đến **process group PGID 4200** là một thao tác có phạm vi khác, có thể tác động mọi thành viên đang thuộc nhóm.

Đừng nhầm “PID của lệnh đầu pipeline” với “PID của job” trong mọi trường hợp. Shell có thể trình bày job bằng một ID riêng, ví dụ `%1`; đây **không phải** PID 1, cũng không mặc nhiên là PGID 1.

## 3. Process group và process group leader

Một **process group** là tập các tiến trình cùng có một **PGID**. Kernel có thể phân phối tín hiệu theo nhóm; shell sử dụng cơ chế này để quản lý những tiến trình được coi là một job.

**Process group leader** là tiến trình có **PID bằng PGID** của nhóm khi nhóm được thiết lập. Một nhóm còn có thể tồn tại trong một thời gian sau khi leader kết thúc, miễn vẫn có thành viên thuộc nhóm theo quy tắc hệ điều hành. Vì vậy **không được giả định PID của leader còn sống chỉ vì PGID đang được hiển thị**.

### 3.1. Các thành viên nhóm không nhất thiết làm cùng một việc

```mermaid
flowchart LR
    A["shell tương tác"] -->|"khởi chạy job"| J["Pipeline / job"]
    J --> P1["grep"]
    J --> P2["sort"]
    J --> P3["head"]
    P1 -.->|"cùng PGID"| G["Một process group"]
    P2 -.->|"cùng PGID"| G
    P3 -.->|"cùng PGID"| G
```

Ví dụ tên lệnh `grep`/`sort`/`head` chỉ để minh họa nhiều công đoạn. Cả ba có thể làm việc đồng thời qua pipe, trong khi job control cần một đơn vị để đưa **toàn job** ra foreground, dừng hoặc tiếp tục.

Các tiến trình trong group **không chia sẻ chung một địa chỉ bộ nhớ chỉ vì cùng PGID**. Chúng vẫn có PID, bộ nhớ, file descriptor và vòng đời riêng theo cơ chế process Unix.

### 3.2. `setpgid()` là thao tác quản lý nhóm ở cấp hệ thống

Trong API POSIX, `setpgid()` cho phép đặt một tiến trình vào một nhóm tiến trình phù hợp theo các ràng buộc. Những ràng buộc quan trọng:

- Không thể tùy tiện chuyển tiến trình sang **một session khác** bằng `setpgid()`.
- Có những hạn chế khi tiến trình là session leader hoặc khi quan hệ cha–con/điều kiện thực thi đã thay đổi.
- Shell có job control thường phối hợp việc tạo tiến trình và đặt PGID để tránh race condition khi dựng pipeline.

Người học không cần gọi hệ thống `setpgid()` bằng mã C để sử dụng `fg` hay `bg`. Nhưng hiểu khái niệm giúp lý giải tại sao lệnh shell điều khiển **job**, còn `ps` có thể quan sát **PGID**.

## 4. Session và session leader

Một **session** là cấu trúc gồm một hay nhiều process group. Các nhóm trong cùng session có thể chia sẻ cơ chế **controlling terminal**. Session được nhận diện bằng **SID**; tiến trình tạo session mới bằng `setsid()` sẽ trở thành **session leader**, đồng thời trở thành process group leader của nhóm mới, với PID = PGID = SID tại thời điểm tạo session.

Một session leader không mặc nhiên sở hữu controlling terminal. Cụ thể, ngay sau khi `setsid()` thành công, session mới **ban đầu không có controlling terminal**; cơ chế gắn terminal sau đó phụ thuộc hệ điều hành và cách tiến trình mở terminal.

### 4.1. Cây cha–con và phân chia session là hai sơ đồ khác nhau

Một tiến trình có thể có PPID trỏ về một tiến trình thuộc session khác. Ví dụ, sau khi tạo session mới, nó không tự biến PPID thành 1. Tương tự, một tiến trình nền còn sống sau khi cha kết thúc có thể có PPID mới mà SID không đổi.

Không suy rằng “thoát khỏi terminal” đồng nghĩa “đã thành daemon” hoặc “không còn cha”. Một dịch vụ thực tế có thể cần quản lý vòng đời, working directory, stdio, quyền, tài nguyên, tín hiệu và logging, không chỉ tạo session mới.

### 4.2. Vì sao process group không vượt qua session?

Một nhóm tiến trình thuộc **một session**. Nếu hai tiến trình thuộc hai SID khác nhau, không thể đặt chúng vào cùng PGID hợp lệ chỉ bằng gọi `setpgid()` từ shell của một tiến trình. Đây là ranh giới quan trọng để tránh việc job control của một terminal tự gom những tiến trình ở session khác vào cùng nhóm.

### 4.3. Khác biệt giữa session Unix và “phiên đăng nhập” theo sản phẩm

Từ “session” có thể xuất hiện trong SSH, systemd-logind, desktop login, web application và Unix kernel. **SID của kernel** trong bài này là session theo quản lý tiến trình POSIX; nó không tương đương tuyệt đối với một đăng nhập SSH, một tab terminal, một phiên người dùng trong `loginctl` hay một session HTTP.

Trong một terminal, việc chạy thêm shell tương tác ở bên trong không bảo đảm shell đó tạo SID mới. Phải quan sát **SID thực tế**, không dựa vào số lượng cửa sổ hoặc số prompt nhìn thấy.

## 5. Controlling terminal và nhóm foreground

Trong mô hình Unix cổ điển, một session có thể có **controlling terminal**. Terminal này cho phép người dùng nhập lệnh, hiển thị output và tạo một số tín hiệu từ bàn phím. Kernel/terminal driver theo dõi **foreground process group** của terminal đó.

Khi shell tương tác có job control đang chờ lệnh, nhóm của shell thường là **foreground group**. Khi bạn chạy một job ở foreground, shell có thể nhường foreground cho **nhóm tiến trình của job**. Khi job hoàn thành hoặc bị dừng, shell lấy lại foreground để tiếp tục nhận lệnh.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant T as Terminal
    participant S as Shell
    participant J as Job process group
    U->>S: Nhập lệnh foreground
    S->>J: Khởi tạo tiến trình và nhóm
    S->>T: Đặt foreground PGID = nhóm job
    U->>T: Ctrl+C
    T-->>J: SIGINT tới foreground group
    J-->>S: Trạng thái / kết thúc
    S->>T: Lấy lại foreground PGID
    S-->>U: Hiển thị prompt
```

Sơ đồ là quy trình **khái niệm**, không phải thời gian thực chính xác của mọi shell. Quá trình khởi chạy job có đồng bộ, race và thao tác terminal khác nhau giữa các triển khai.

### 5.1. Foreground khác với “đang chiếm nhiều CPU”

Foreground/background là **trạng thái tương tác với terminal**, không phải mức độ sử dụng CPU:

- Một job **foreground** có thể ngủ, chờ I/O hoặc chờ mạng.
- Một job **background** vẫn có thể tính toán mạnh và tiêu thụ CPU.
- Chuyển job từ foreground xuống background **không tự giảm ưu tiên CPU**; ưu tiên scheduling là một khái niệm khác như nice value.
- Một job được chạy qua service manager không có controlling terminal vẫn có thể sử dụng CPU bình thường nhưng không có tương tác foreground kiểu terminal.

### 5.2. Phân biệt terminal hiện tại và controlling terminal

Một tiến trình có thể mở nhiều thiết bị terminal/file descriptor khác nhau, nhưng cơ chế **controlling terminal** là quan hệ đặc biệt ở cấp session. Trên Linux, cột `TTY` của `ps` thường cho biết terminal điều khiển, và dấu `?` thường chỉ rằng tiến trình không có controlling terminal được biết đến.

Đừng cho rằng “stdout đang hướng tới một terminal” là bằng chứng tiến trình thuộc foreground process group của terminal đó. stdout có thể được chuyển hướng, còn nhóm foreground được terminal driver quản lý độc lập.

## 6. Job control: `jobs`, `fg`, `bg` và job specifier

**Job control** là cơ chế của shell tương tác dùng process groups để theo dõi các lệnh/pipeline đang chạy. Một *job* của shell thường là một pipeline được shell quản lý như một đơn vị.

Các lệnh dưới đây thường là **shell builtins**, không phải chương trình ngoài có chức năng như nhau trên mọi shell:

| Cú pháp Bash/job-control shell | Mục đích |
| --- | --- |
| `command &` | Khởi chạy một job ở background |
| `jobs` | Liệt kê các job đang được shell hiện tại quản lý |
| `jobs -l` | Hiển thị job và PID được shell hỗ trợ |
| `fg %1` | Đưa job có job number 1 về foreground |
| `bg %1` | Tiếp tục job 1 đang dừng ở background |
| `%1` | Job specifier, **không phải** PID 1 |
| `Ctrl+Z` | Thường yêu cầu dừng foreground group bằng SIGTSTP |
| `Ctrl+C` | Thường yêu cầu ngắt foreground group bằng SIGINT |

Không phải mọi shell, nhất là script không tương tác, đều bật job control. `fg`, `bg` và `jobs` phụ thuộc môi trường shell có quản lý job và khả năng dùng terminal. Trên Bash, job control thường được bật trong shell tương tác có terminal, nhưng có thể bị tắt trong script.

### 6.1. Một phiên thực hành tương tác không phá hủy

Trong **một terminal thử nghiệm**, dùng lệnh nhẹ `sleep`:

```bash
sleep 40 &
jobs
jobs -l
```

Shell có thể hiển thị dạng tương tự:

```text
[1]+  Running                 sleep 40 &
```

Số `1` là **job number của shell này**, không phải PGID hay PID của `sleep`. Dòng hiển thị thực tế, số job và định dạng có thể khác.

Nếu `sleep` vẫn đang chạy, có thể đưa job về foreground:

```bash
fg %1
```

Trong trường hợp đó, bạn có thể dùng **Ctrl+C** để gửi SIGINT tới foreground group và kết thúc công việc thử nghiệm; hoặc dùng **Ctrl+Z** để tạm dừng, rồi `bg %1` để chạy tiếp. Chỉ thao tác với job `sleep` do chính bạn tạo ra; không áp dụng theo một số job được đoán trước nếu shell có công việc quan trọng đang chạy.

**Lưu ý về thời gian:** `sleep 40` tự kết thúc sau thời gian ngủ; nếu job đã hoàn tất, `fg %1` hoặc `bg %1` sẽ báo không tìm thấy job tương ứng. Đây không phải lỗi của cơ chế process groups.

### 6.2. Job specifier chỉ có ý nghĩa trong ngữ cảnh shell quản lý job

Một shell có thể có job `%1` là pipeline A, trong khi một terminal khác cũng có `%1` nhưng là pipeline B. Job number không phải định danh toàn hệ thống, không thể dùng làm thông tin lưu trữ lâu dài.

Khi cần theo dõi công việc trong script tự động, nên lưu PID của tiến trình con thuộc phạm vi mình quản lý và dùng `wait`; khi cần điều khiển một nhóm thật sự, phải xác nhận **PGID** bằng cơ chế hệ thống, chứ không suy ra từ số job.

### 6.3. Pipeline job thường có một process group

Trong shell có job control, các công đoạn của `command1 | command2 | command3` thường ở **cùng process group**, dù mỗi công đoạn có PID riêng. Khi bạn bấm Ctrl+C ở foreground, terminal gửi tín hiệu đến **nhóm foreground**, giúp ngắt các công đoạn đang thuộc nhóm.

Tuy nhiên, không nên khẳng định mọi tiến trình con được chương trình trong pipeline tạo ra sẽ **vĩnh viễn** ở cùng PGID: chương trình có thể chủ động tạo session/group mới hoặc được quản lý bởi cơ chế khác. Trên Unix, cần quan sát PGID/SID thực tế khi phạm vi điều khiển quan trọng.

## 7. Tín hiệu từ terminal tác động đến nhóm nào?

Các phím điều khiển trong terminal thông thường không trực tiếp “gọi hàm của shell”; terminal driver có thể tạo tín hiệu gửi tới **foreground process group** của controlling terminal.

| Thao tác / điều kiện | Tín hiệu thường liên quan | Tác động khái quát |
| --- | --- | --- |
| `Ctrl+C` với cấu hình terminal phổ biến | `SIGINT` | Yêu cầu ngắt foreground group |
| `Ctrl+\\` với cấu hình terminal phổ biến | `SIGQUIT` | Yêu cầu quit foreground group |
| `Ctrl+Z` với cấu hình terminal phổ biến | `SIGTSTP` | Yêu cầu dừng foreground group |
| Background group cố đọc controlling terminal | `SIGTTIN` | Thường làm nhóm bị dừng |
| Background group cố ghi terminal khi `TOSTOP` bật | `SIGTTOU` | Thường làm nhóm bị dừng |

Đây là **hành vi thông thường** của terminal kiểu Unix. Ký tự điều khiển có thể được đổi hoặc vô hiệu hóa bằng cấu hình terminal, chương trình có thể xử lý/chặn/bỏ qua một số tín hiệu, và hành vi cuối còn phụ thuộc trạng thái tiến trình.

### 7.1. Vì sao Ctrl+C thường tác động cả pipeline?

Giả sử pipeline có ba tiến trình và cả ba thuộc PGID 4200, trong khi controlling terminal đang đặt foreground PGID 4200. Khi người dùng nhập ký tự interrupt được terminal cấu hình, kernel gửi SIGINT đến các thành viên đủ điều kiện của **group 4200**. Điều này khác với việc shell phải biết và lần lượt gửi SIGINT tới từng PID.

Sự khác biệt này đặc biệt hữu ích khi một pipeline có nhiều bộ lọc chạy đồng thời. Nhưng SIGINT không nhất thiết khiến mọi tiến trình kết thúc lập tức: chương trình có thể cài handler hoặc bỏ qua tín hiệu, và những thành viên đã rời nhóm không còn nhận tín hiệu của nhóm cũ.

### 7.2. Ctrl+Z thường là tạm dừng chứ không phải kết thúc

Tín hiệu SIGTSTP thường đưa các tiến trình trong foreground group vào trạng thái **stopped**. Shell nhận thông tin trạng thái, lấy lại foreground và cho bạn dùng `jobs`, `bg` hoặc `fg`.

Nếu muốn chương trình chạy tiếp, cần **SIGCONT** hoặc thao tác job control tương ứng. Điều đó không đồng nghĩa chương trình đã hoàn thành công việc hay trả mã thoát.

### 7.3. Background job không được tự do đọc terminal

Theo cơ chế job control của terminal, một process group background cố đọc controlling terminal thường nhận **SIGTTIN** và bị dừng. Việc ghi ra terminal từ background thường vẫn có thể xảy ra theo cấu hình mặc định, nhưng khi **TOSTOP** được bật, thao tác ghi có thể dẫn tới SIGTTOU.

Vì vậy, một script background cần tương tác hỏi mật khẩu, chờ `read` từ terminal hoặc mở trình chỉnh sửa tương tác có thể bị dừng bất ngờ. Với tự động hóa, hãy cung cấp đầu vào thông qua **tệp, pipe, tham số hoặc cơ chế có quản lý**, không buộc background job tranh quyền đọc controlling terminal.

### 7.4. TTY có thể không tồn tại

Trong CI, cron, service manager hoặc container không có pseudo-terminal, tiến trình có thể **không có controlling terminal**. Khi đó không có khái niệm “người bấm Ctrl+C trên terminal này” theo cùng cách với một shell tương tác. Việc dừng job thường đến từ tín hiệu do bộ quản lý tiến trình gửi hoặc cơ chế quản lý riêng của hệ thống.

Đừng viết script tự động bắt buộc phải có `fg`/`bg` hoặc `jobs` để hoạt động; đây là các công cụ hữu ích khi **con người** điều khiển một shell có job control.

## 8. Lệnh `ps`: quan sát PID, PGID, SID, TTY và TPGID

Trên Linux có `ps` hỗ trợ các tên cột tương ứng, thử:

```bash
ps -o pid,ppid,pgid,sid,tty,tpgid,stat,args -p "$$"
```

Ý nghĩa từng cột:

| Cột | Diễn giải |
| --- | --- |
| `PID` | PID tiến trình đang được hiển thị |
| `PPID` | PID của tiến trình cha hiện tại |
| `PGID` | Nhóm tiến trình đang thuộc về |
| `SID` | Session đang thuộc về |
| `TTY` | Controlling terminal nếu có |
| `TPGID` | Foreground PGID của terminal điều khiển, nếu có |
| `STAT` | Mã trạng thái tiến trình và các cờ hiển thị của triển khai |
| `ARGS` | Câu lệnh/đối số theo cách `ps` thu thập được |

- Cột `TPGID` khác `PGID`: TPGID là **nhóm đang foreground trên terminal**, còn PGID là nhóm của **chính tiến trình**.

- Nếu `PGID = TPGID` trên một terminal điều khiển, tiến trình thuộc nhóm foreground ở thời điểm quan sát. Nếu khác, tiến trình có thể thuộc một nhóm background.

- Nếu tiến trình không có controlling terminal, các cột `TTY`/`TPGID` có thể hiển thị ký hiệu đặc biệt hoặc giá trị như `-1` tùy triển khai.

- `STAT` không phải bảng cờ giống nhau hoàn toàn giữa Linux/BSD. Ví dụ `T` thường liên quan trạng thái stopped trong nhiều triển khai, nhưng luôn kiểm tra `ps` của hệ đích.

### 8.1. Quan sát nhiều tiến trình mà không gửi tín hiệu

Với Linux procps, có thể thử:

```bash
ps -e -o pid,ppid,pgid,sid,tty,tpgid,stat,comm
```

Lệnh này **chỉ quan sát**, không dừng hoặc thay đổi tiến trình. Tuy nhiên, hệ thống có thể có rất nhiều tiến trình và một số thông tin hiển thị phụ thuộc quyền quan sát. Khi sử dụng thực tế nên lọc theo user hoặc PID cụ thể, tránh đổ toàn bộ bảng vào log không cần thiết.

Không sử dụng output của `ps` như cơ sở duy nhất cho một thao tác điều khiển nguy hiểm: PID/PGID có thể thay đổi hoặc được tái sử dụng theo thời gian, và trạng thái tiến trình có thể thay đổi **ngay sau lúc quan sát**.

### 8.2. `ps -j` là một lối tắt hay gặp

Một số `ps` hỗ trợ dạng **job format**:

```bash
ps -j -p "$$"
```

Định dạng này có thể bao gồm PPID/PGID/SID hoặc các trường liên quan, nhưng các tên cột và dữ liệu **không giống nhau trên mọi Unix**. Với bài tập cần so sánh PGID/SID cụ thể, hãy ưu tiên chỉ định cột rõ ràng trên hệ thống có hỗ trợ.

## 9. Gửi tín hiệu cho một PID khác gì gửi cho cả PGID?

Trên Unix, tín hiệu có thể được nhắm tới **một tiến trình** hoặc **một nhóm tiến trình**, tùy cách gọi hệ thống và đối số. Đây là khả năng rất mạnh: gửi SIGTERM tới một PID chỉ nhắm tiến trình đó; gửi SIGTERM đến một process group có thể nhắm **mọi thành viên của group** mà caller đủ quyền tác động.

### 9.1. Một lệnh quan sát và dừng an toàn theo PID của chính mình

Trong **terminal Bash riêng cho bài tập**, bạn có thể tạo một tiến trình nhẹ và chỉ gửi tín hiệu đến PID nhận được:

```bash
sleep 120 &
child_pid=$!
printf 'PID da tao: %s\n' "$child_pid"

# Chi gui tin hieu cho PID cua sleep do chinh lenh nay tao:
kill -TERM "$child_pid"
wait "$child_pid"
child_status=$?
printf 'Wait status: %s\n' "$child_status"
```

- `$!` trong Bash là PID của tiến trình/job bất đồng bộ gần nhất theo quy tắc shell; với một lệnh `sleep` đơn, nó thường là PID của tiến trình `sleep` vừa tạo.

- `kill -TERM "$child_pid"` yêu cầu gửi SIGTERM đến **PID cụ thể**, không phải toàn session hay mọi job. Kết quả phụ thuộc việc tiến trình còn tồn tại và quyền gửi tín hiệu.

- `wait "$child_pid"` chờ trạng thái mà Bash quan sát. Một tiến trình kết thúc do SIGTERM thường cho mã khác 0; nhiều shell báo dạng `128 + số tín hiệu`, nhưng không xem một số cụ thể là hợp đồng chung cho mọi shell/hệ thống.

Lệnh `sleep` có thể kết thúc tự nhiên nếu đủ thời gian trôi qua. Vì vậy khi thử thực tế, việc `kill` báo “không có tiến trình” có thể chỉ là tiến trình đã kết thúc; không suy ra rằng ID không hợp lệ từ đầu.

### 9.2. PGID không phải danh sách PID để lặp thủ công

Trên Unix, cơ chế tín hiệu hệ thống có thể nhận **giá trị âm** để chỉ một nhóm tiến trình. Ví dụ, trong Bash/GNU kill, mẫu cú pháp dành cho group được viết như sau:

```bash
# CHI MINH HOA CU PHAP; KHONG TU DONG CHAY:
# kill -TERM -- -4200
```

Trong ví dụ, **`4200` là PGID minh họa**. Dấu `--` giúp phân cách phần tùy chọn với một toán hạng bắt đầu bằng dấu `-`. Một số shell và công cụ `kill` có khác biệt cú pháp, nên phải kiểm tra giao diện thực tế.

**Không thay số 4200 bằng PGID lấy từ một bảng `ps` rồi chạy vô điều kiện.** Một PGID có thể bao gồm những tiến trình quan trọng hoặc được tái sử dụng trong lúc script hoạt động; tín hiệu theo nhóm có phạm vi rộng hơn nhiều so với việc dừng PID `sleep` của mình.

### 9.3. Quyền và xử lý tín hiệu vẫn áp dụng

Ngay cả khi biết PID/PGID, việc gửi tín hiệu còn phụ thuộc:

- Quyền sở hữu tiến trình và chính sách bảo mật của hệ điều hành.
- Tiến trình có tồn tại tại thời điểm gửi không.
- Loại tín hiệu và cơ chế xử lý/block/ignore tín hiệu trong tiến trình.
- Thay đổi thành viên nhóm và việc tiến trình đã tạo group/session mới.

Không xem tín hiệu là lời gọi **đồng bộ** đảm bảo đối tượng đã dừng. Gửi thành công không có nghĩa mọi tiến trình trong phạm vi đã hoàn tất việc giải phóng tài nguyên. Khi quản lý **tiến trình con của chính script**, nên dùng `wait` và kiểm tra trạng thái.

### 9.4. Tại sao `kill 0` và các giá trị âm cần đặc biệt cẩn trọng?

Trong API Unix, PID `0` có ý nghĩa liên quan đến **nhóm của tiến trình gọi** khi gửi tín hiệu; PID `-1` và các giá trị âm khác cũng có ý nghĩa đặc biệt tùy trường hợp. Đây không phải cú pháp tương đương “không có mục nào” hoặc “chỉ tiến trình hiện tại”.

Đừng thử các biến thể `kill 0`, `kill -1` hoặc truyền một biến PGID chưa được kiểm tra trong terminal đang chạy công việc thật. Có thể vô tình tác động đến **shell, pipeline và tiến trình khác cùng nhóm**.

## 10. `setsid()`: tạo session mới, nhưng không tự biến thành daemon

Hàm hệ thống **`setsid()`** theo POSIX tạo một session mới khi caller thỏa điều kiện:

1. Caller trở thành **session leader** của session mới.
2. Caller trở thành **process group leader** của group mới.
3. SID và PGID mới được đặt bằng PID của tiến trình caller.
4. Session mới **ban đầu không có controlling terminal**.

Một **process group leader** hiện tại không thể gọi `setsid()` thành công theo quy tắc POSIX; phần mềm thường khởi tạo một tiến trình con thích hợp để thực hiện bước này. Điều đó giải thích tại sao một số tiện ích quản lý session có thể chủ động fork.

### 10.1. Tiện ích `setsid` trên Linux

Một số môi trường, đặc biệt Linux có bộ util-linux, cung cấp chương trình ngoài `setsid` để khởi chạy lệnh trong session mới. Ví dụ **chỉ quan sát**, khi tiện ích có sẵn:

```bash
# Linux co tien ich setsid va ps ho tro PID/PGID/SID:
# setsid sh -c 'ps -o pid,ppid,pgid,sid,tty,comm -p "$$"'
```

Đoạn này được để ở dạng chú thích vì `setsid` không phải câu lệnh bắt buộc có trên mọi máy Unix/POSIX và định dạng của `ps` cũng có khác biệt. Khi chạy trong môi trường phù hợp, có thể quan sát **SID mới** và `TTY` khác phiên đã có controlling terminal.

**Phân biệt:** hàm hệ thống `setsid()` là một cơ chế POSIX, còn **chương trình shell `setsid`** là tiện ích tùy hệ điều hành. Có API chuẩn không có nghĩa mọi shell phải cung cấp lệnh cùng tên.

### 10.2. Tạo session mới không tự tách mọi tài nguyên

Một tiến trình sau khi tạo session mới vẫn có thể:

- Kế thừa **stdout/stderr** đang trỏ tới pipe, tệp hoặc terminal đã mở.
- Giữ **working directory**, biến môi trường, quyền truy cập và các file descriptor khác.
- Cần xử lý tín hiệu, logging, vòng đời và điều kiện dừng.
- Tiếp tục tồn tại với **PPID** của tiến trình tạo ra nó; session mới không xóa quan hệ cha–con.

Do đó `setsid` **không đồng nghĩa** “chạy nền hoàn toàn”, “miễn nhiễm khi logout” hay “dịch vụ đã được quản lý đúng”. Một daemon/service thực tế nên do service manager phù hợp quản lý khi có thể.

## 11. `nohup`, `disown` và đóng terminal

Một job chạy nền trong shell có thể chịu ảnh hưởng khi phiên làm việc hoặc controlling terminal kết thúc. Tuy nhiên, không có quy tắc đơn giản rằng “mọi process trong session sẽ luôn nhận cùng một SIGHUP” trên mọi hệ thống: việc terminal hangup phát tín hiệu, shell chuyển tiếp tín hiệu và hành vi của ứng dụng còn phụ thuộc hệ điều hành, cấu hình, phiên tương tác và cách tiến trình xử lý tín hiệu.

### 11.1. `nohup` làm gì?

Tiện ích `nohup` theo POSIX được thiết kế để khởi chạy một tiện ích với **SIGHUP bị bỏ qua**. Một số triển khai còn chuyển hướng stdin/stdout/stderr theo điều kiện liên quan terminal để giảm phụ thuộc terminal.

```sh
# Mẫu cấu trúc, chỉ chạy khi muốn thực sự khởi tạo job:
# nohup long_running_command > 'job-output.log' 2> 'job-error.log' &
```

Trong mẫu, `long_running_command` là chỗ giữ chỗ. Dấu `&` yêu cầu shell gọi chạy job ở nền; **`nohup` tự nó không bắt buộc tạo background job**, và **không tự tạo session mới**. Nó chỉ thay đổi cách chương trình nhận một số tín hiệu/luồng theo hợp đồng của tiện ích.

Không dùng `nohup` làm giải pháp mặc định cho mọi tiến trình dài hạn: nếu lệnh vẫn phụ thuộc stdin hoặc file descriptor gắn với một terminal đang bị đóng, nó có thể gặp lỗi. Và dù bỏ qua SIGHUP, chương trình vẫn có thể nhận các tín hiệu khác hoặc bị dừng bởi service manager.

### 11.2. `disown` là chức năng của một số shell

Bash cung cấp builtin `disown` để bỏ một job khỏi bảng job hoặc điều chỉnh cách shell gửi SIGHUP tới job đó theo lựa chọn. Đây **không phải builtin POSIX bắt buộc** và **không chuyển PGID/SID** của tiến trình sang giá trị mới chỉ vì tên nó được xóa khỏi job table.

```bash
# Bash interactive, minh hoa co chu dich:
# sleep 120 &
# jobs
# disown %1
```

Khi job đã bị disown, `fg %1` có thể không còn làm việc với nó trong shell đó. Đừng nhầm “không còn xuất hiện trong `jobs`” với “tiến trình đã kết thúc”.

### 11.3. Orphaned process group và stopped job

POSIX có khái niệm **orphaned process group**: mô tả quan hệ giữa tiến trình trong nhóm, các cha của chúng và session, **không đơn giản là nhóm có PPID 1**.

Khi một process group **trở thành orphaned** và có thành viên ở trạng thái stopped, POSIX có quy tắc gửi **SIGHUP** rồi **SIGCONT** đến các thành viên nhóm theo điều kiện được quy định. Điều này giúp tránh những nhóm bị dừng mãi mà không còn shell thuộc session có thể điều khiển chúng.

Vì vậy, một job đang `Ctrl+Z` rồi bị bỏ lại khi shell cha rời đi có thể nhận tín hiệu tiếp tục/treo theo điều kiện hệ thống. Không dự đoán vòng đời của một job chỉ từ việc nhìn thấy nó là background hoặc stopped.

### 11.4. SSH, terminal multiplexer và service manager

- **SSH với pseudo-terminal:** thường cung cấp trải nghiệm terminal có job control; SSH chạy lệnh không cấp TTY có thể không có controlling terminal tương tự.
- **tmux/screen:** tạo các pseudo-terminal và quản lý phiên riêng; detach một cửa sổ multiplexer không nhất thiết là hangup terminal điều khiển của mọi tiến trình ở bên trong.
- **systemd và service managers:** có cơ chế theo dõi dịch vụ, tập hợp tiến trình và dọn dẹp theo cgroup hoặc quản lý tương đương. **Cgroup không phải process group (PGID)**, và một “user session” của logind không tự bằng SID Unix.

Khi mục tiêu là chạy dịch vụ ổn định nhiều ngày, cần xem cơ chế quản lý dịch vụ thay vì chỉ dùng `&`, `nohup` hoặc `setsid` và hy vọng mọi việc hoạt động mãi.

## 12. Shell tương tác và script không tương tác quản lý job khác nhau

Trong một **terminal tương tác**, Bash thường bật job control, đặt các công đoạn của một pipeline vào nhóm riêng và điều khiển foreground group của controlling terminal.

Trong một **script Bash không tương tác**, job control thường **tắt theo mặc định**. Dấu `&` vẫn chạy công việc bất đồng bộ, nhưng điều đó **không bảo đảm** tiến trình con nhận PGID riêng như job tương tác. Đây là bẫy phổ biến khi viết script rồi suy cách quản lý tiến trình từ một lần thử trong terminal.

### 12.1. Không nhầm dấu `&` với một session mới

```sh
sleep 2 &
child_pid=$!
printf 'Launched child PID=%s\n' "$child_pid"
wait "$child_pid"
child_status=$?
printf 'Child status=%s\n' "$child_status"
```

Các bước trên minh họa **quản lý một tiến trình con** trong script:

1. `sleep 2 &` tạo một job bất đồng bộ.
2. `$!` cho định danh mà shell dùng để theo dõi job vừa tạo; với một tiến trình `sleep` đơn lẻ, nó thường là PID của tiến trình đó.
3. `wait "$child_pid"` chờ con kết thúc và cho trạng thái quan sát được.
4. `$?` được lưu **ngay sau `wait`**, trước khi chạy lệnh in kết quả.

Không có dòng nào tự gọi `setsid()`. Nếu cần xác định con đang thuộc PGID/SID nào, **quan sát bằng `ps`** trên đúng hệ đích thay vì suy luận từ sự có mặt của dấu `&`.

### 12.2. Bật monitor mode không phải giải pháp di động mặc định

Bash có tùy chọn **monitor mode** liên quan job control, thường được bật trong phiên tương tác và có thể xem bằng tùy chọn shell tương ứng. Nhưng cố bật job control bên trong script không tương tác có thể phụ thuộc terminal và tạo tương tác bất ngờ.

Đối với tự động hóa, hãy chọn rõ mô hình:

- Nếu cần **theo dõi các tiến trình con**, lưu PID, chờ bằng `wait` và kiểm tra trạng thái.
- Nếu cần **điều khiển một process group**, hãy quản lý việc tạo nhóm và lifecycle một cách có chủ đích bằng API/công cụ phù hợp.
- Nếu cần **dịch vụ lâu dài**, ưu tiên service manager.
- Nếu cần **công việc người dùng tương tác**, dùng `jobs`/`fg`/`bg` trong shell hỗ trợ.

Không nên cố thay một service manager bằng một vòng `jobs` trong script, vì bảng job thường chỉ phản ánh **job được shell cụ thể đó quản lý**.

### 12.3. Mã thoát của `wait` là kết quả con, không phải kết quả toàn session

```bash
sleep 1 &
pid_a=$!
bash -c 'exit 7' &
pid_b=$!

if wait "$pid_a"; then
    a_status=0
else
    a_status=$?
fi

if wait "$pid_b"; then
    b_status=0
else
    b_status=$?
fi

printf 'A=%s B=%s\n' "$a_status" "$b_status"
```

Kết quả dự kiến: `A=0`, `B=7`. Một lời gọi `wait` cho **PID cụ thể** không tự kiểm tra tất cả tiến trình khác cùng PGID hoặc SID. Nếu một tiến trình con sinh thêm các tiến trình riêng và kết thúc trước chúng, script cần cơ chế quản lý riêng để biết khi nào **cả workflow** hoàn tất.

## 13. Trạng thái tiến trình, dừng job và gửi SIGCONT

Nhìn vào output `ps` hoặc `jobs`, người học có thể gặp các trạng thái khái quát:

| Trạng thái thường thấy | Diễn giải | Điều không nên suy ra |
| --- | --- | --- |
| Running/runnable | Có thể đang chạy hoặc sẵn sàng chạy | Không chắc tiến trình đang sử dụng CPU liên tục |
| Sleeping/waiting | Chờ timer, I/O hoặc sự kiện | Không chắc tiến trình bị lỗi hay “treo” |
| Stopped | Bị dừng bởi job control hoặc cơ chế khác | Không phải đã kết thúc và giải phóng tài nguyên |
| Zombie | Đã kết thúc nhưng trạng thái chưa được parent thu nhận | Không thể khôi phục tiến trình zombie bằng `SIGCONT` |
| Finished/Done trong `jobs` | Shell đã biết job hoàn thành | Không có nghĩa mã thoát chắc chắn là 0 |

Các chuỗi hiển thị và ký hiệu `STAT` trong `ps` là **phụ thuộc triển khai**; bảng này mô tả nguyên lý.

### 13.1. Dừng và tiếp tục khác với kết thúc

- **SIGSTOP** không thể được bắt, chặn hoặc bỏ qua theo quy tắc POSIX; nó buộc tiến trình dừng khi được thực thi.

- **SIGTSTP** thường phát sinh từ thao tác dừng ở terminal và có thể có handler hoặc bị bỏ qua trong những điều kiện phù hợp.

- **SIGCONT** yêu cầu tiếp tục tiến trình đang dừng; nó không làm chương trình tự “bắt đầu lại từ đầu” và không bảo đảm tác vụ đã hoàn tất.

- **SIGTERM** là yêu cầu kết thúc thông thường có thể được xử lý; **SIGKILL** bắt buộc kết thúc khi có hiệu lực nhưng không cho ứng dụng cơ hội dọn dẹp bình thường.

Không dùng SIGKILL làm thao tác đầu tiên chỉ vì job không phản hồi tức thời. Khi khống chế tác vụ của chính mình, nên xem log/trạng thái, dùng tín hiệu phù hợp và có chiến lược dọn dẹp dữ liệu trung gian.

### 13.2. Tiến trình dừng vẫn có thể giữ tài nguyên

Job stopped có thể còn giữ file descriptor, socket, lock hoặc bộ nhớ. Vì vậy chuyển một job sang trạng thái stopped **không giải phóng** các tài nguyên đó như khi job kết thúc. Nếu script đang giữ lock và bạn bấm Ctrl+Z, job khác có thể tiếp tục phải chờ.

Tương tự, một tiến trình zombie không còn chạy công việc nhưng cần được cha **reap** bằng cơ chế đợi trạng thái thích hợp. Dùng `kill` nhắm zombie thường không giải quyết nguyên nhân; cần quan sát tiến trình cha hoặc bộ quản lý tiến trình.

## 14. PowerShell trên Unix: có PID nhưng “job” là một khái niệm khác

PowerShell 7 chạy trên Linux/macOS cũng là một chương trình trên hệ Unix, nên **tiến trình native của nó vẫn có PID/PPID/PGID/SID ở cấp kernel**. Tuy nhiên, giao diện PowerShell như **`Start-Job`, `Get-Job`, `Wait-Job`** quản lý *PowerShell background jobs*, không phải cách diễn đạt trực tiếp của mọi POSIX process group.

### 14.1. Một PowerShell background job

Khi có PowerShell và module/cmdlet job phù hợp:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 2
    'Finished from PowerShell job'
}

Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
```

Đây là một **PowerShell job** được PowerShell theo dõi bằng một job object. Điều đó không bảo đảm job có PGID/SID bằng `$job.Id`; thuộc tính `Id` của PowerShell job **không phải Unix PID** theo quy ước chung.

Khi PowerShell job thất bại, trạng thái **Completed** hoặc việc `Wait-Job` kết thúc chưa đủ để khẳng định mọi thao tác bên trong thành công. Cần xem trạng thái job, error records, kết quả `Receive-Job` và mã thoát native khi chương trình con liên quan.

### 14.2. `Get-Process` làm việc với đối tượng tiến trình

```powershell
Get-Process -Id $PID |
    Select-Object Id, ProcessName
```

- `$PID` trong PowerShell là PID của **tiến trình PowerShell hiện tại**, không phải biến `$$` của Bash.

- `Get-Process` trả đối tượng có thông tin tiến trình; không tự xuất PGID/SID trong một thuộc tính dùng được giống nhau trên mọi nền tảng.

- Nếu cần quan sát PGID/SID trên Unix từ một phiên PowerShell, có thể dùng công cụ hệ thống như `ps` với các cột được hỗ trợ trên hệ đó, nhưng phải phân biệt **PowerShell argument parsing** với cú pháp Bash.

### 14.3. `Start-Process` và `Start-Job` không tương đương nhau

`Start-Process` chủ yếu khởi chạy tiến trình ngoài; `Start-Job` quản lý công việc PowerShell qua cơ chế job. Không dùng hai lệnh như những từ đồng nghĩa với `command &` và `bg %1` trong Bash, vì scope, cơ chế nhận output, trạng thái và lifecycle khác nhau.

**Tóm lại:** trên hệ Unix, tiến trình PowerShell vẫn tuân theo cơ chế PID/PGID/SID của kernel, nhưng **PowerShell job ID và Bash job specifier không phải PGID**. Khi tự động hóa đa shell, phải quyết định đang quản lý *tiến trình hệ điều hành*, *process group* hay *job object của shell*.

## 15. Bài thực hành có hướng dẫn: quan sát session và group an toàn

Mục tiêu là **quan sát**, không can thiệp tiến trình người khác. Chọn một terminal Bash thử nghiệm trên Linux có `ps` hỗ trợ `pid,ppid,pgid,sid,tty,tpgid`. Không cần quyền root.

### Bước 1 — Xem chính shell đang thuộc nhóm nào

```bash
printf 'Shell PID via $$: %s\n' "$$"
ps -o pid,ppid,pgid,sid,tty,tpgid,stat,comm -p "$$"
```

Ghi lại:

- PID và PPID của shell.
- PGID của shell.
- SID của session đang chạy shell.
- TTY và TPGID của controlling terminal nếu có.

**Không mong** tất cả bốn con số PID/PPID/PGID/SID phải bằng nhau. Trong một phiên tương tác bình thường, shell có thể là group leader nhưng không phải session leader, tùy cách terminal/SSH tạo session.

### Bước 2 — Tạo một job nền của chính bạn

```bash
sleep 90 &
child_pid=$!
printf 'Child PID=%s\n' "$child_pid"
jobs -l
ps -o pid,ppid,pgid,sid,tty,tpgid,stat,comm -p "$child_pid"
```

Trong shell **có job control**, bạn thường thấy:

1. PID của `sleep` khác PID của shell.
2. PGID của `sleep` có thể khác PGID của shell vì đây là background job riêng.
3. SID của `sleep` thường **giống SID của shell** trong ví dụ này.
4. TPGID của terminal thường trỏ đến nhóm shell đang foreground, không phải nhóm `sleep`.

Nếu phiên chạy không bật job control, **PGID của con có thể không tách như mô tả**. Đó là dấu hiệu để kiểm tra chế độ shell, chứ không phải lý do tự bật một tùy chọn lạ trong CI.

### Bước 3 — Quan sát theo PID, dừng đúng tiến trình thử nghiệm

```bash
kill -TERM "$child_pid"
if wait "$child_pid"; then
    child_status=0
else
    child_status=$?
fi
printf 'Child finished, status=%s\n' "$child_status"
jobs
```

Lệnh trên gửi tín hiệu tới **PID của `sleep` vừa tạo**, không gửi tới cả PGID. `wait` chờ trạng thái kết thúc mà Bash nhận được, sau đó `jobs` có thể cho thấy job đã kết thúc hoặc không còn trong bảng.

**Không chạy bước 3 với một PID copy từ ví dụ tĩnh hoặc từ tiến trình khác.** Chỉ dùng `$child_pid` vừa thu được trong chính terminal thử nghiệm và xác nhận nó còn là tiến trình `sleep` đó; nếu đã kết thúc, việc tái sử dụng PID là một rủi ro khác khi script chạy thực tế.

### Bước 4 — So sánh với một phiên không tương tác

Trong Bash:

```bash
bash -c '
    printf "Non-interactive Bash PID=%s\n" "$$"
    ps -o pid,ppid,pgid,sid,tty,tpgid,stat,comm -p "$$"
'
```

So sánh PGID/SID của Bash con với shell tương tác cha. Thông thường, **Bash con không tạo session mới chỉ vì được gọi qua `bash -c`**. Nếu không có yêu cầu job control tương tác, nó có thể tiếp tục ở nhóm của job mà shell cha tạo ra.

Quan sát này cũng giúp tránh một suy luận sai: `bash -c` luôn tạo tiến trình shell mới, nhưng việc tạo tiến trình không đồng nghĩa phải tạo **session** mới.

### Bước 5 — Khác biệt giữa `$$` và PID thực của subshell Bash

Chỉ dùng khi chắc chắn đang chạy Bash có biến `BASHPID`:

```bash
printf 'Parent: $$=%s BASHPID=%s\n' "$$" "$BASHPID"
(
    printf 'Subshell: $$=%s BASHPID=%s\n' "$$" "$BASHPID"
)
```

Trong Bash, `$$` có thể vẫn hiển thị PID của shell ban đầu bên trong subshell, còn `BASHPID` phản ánh PID của **tiến trình Bash thực hiện mở rộng**. Vì vậy, không dùng `$$` một cách máy móc để kết luận `PID = PGID` của tiến trình subshell đang chạy.

`BASHPID` là biến đặc biệt của Bash, **không phải** một tham số POSIX sh dùng được ở mọi shell.

### 15.1. Tổng kết điều cần nhìn từ phòng thực hành

| Thông tin quan sát | Kết luận hợp lệ |
| --- | --- |
| Hai dòng có cùng `SID` | Cả hai tiến trình thuộc cùng session ở thời điểm đo |
| Hai dòng có cùng `PGID` | Hai tiến trình thuộc cùng process group ở thời điểm đo |
| `PGID` của tiến trình bằng `TPGID` của TTY | Nhóm của nó đang là foreground group ở thời điểm đo |
| PID và PPID khác nhau | Cho biết quan hệ tiến trình đang quan sát, không tự cho biết PGID |
| `jobs` không thấy tiến trình | Shell hiện tại không còn quản lý nó trong job table; chưa kết luận tiến trình ngoài hệ thống đã chết |

Các phép đo đều là **ảnh chụp tức thời**. Tiến trình có thể kết thúc, đổi trạng thái, được gán cha khác hoặc mất controlling terminal trước khi bạn chạy câu lệnh tiếp theo.

## 16. Tình huống lỗi thực tế và cách chẩn đoán

| Triệu chứng | Khả năng xảy ra | Bước kiểm tra an toàn |
| --- | --- | --- |
| Bấm Ctrl+C nhưng một số tiến trình con vẫn chạy | Tiến trình đã rời group, xử lý/bỏ qua SIGINT hoặc được tạo sau đó | Xem PID/PGID/SID; kiểm tra thiết kế lifecycle của ứng dụng |
| `jobs` trống nhưng `ps` vẫn thấy tiến trình | Đó không còn là job của shell hiện tại, hoặc được tạo từ nơi khác | Xem PPID/PGID/SID, không suy `jobs` là danh sách mọi process |
| `bg %1` báo không có job | Job đã hoàn tất, chưa dừng, thuộc shell khác hoặc job number đã đổi | Xem `jobs` của **chính shell hiện tại** |
| Tiến trình background đột nhiên stopped | Nó có thể cố đọc controlling terminal và nhận SIGTTIN | Xem `jobs`/`ps`; tách đầu vào tương tác khỏi job nền |
| Background ghi log ra terminal làm rối prompt | Stderr/stdout vẫn kế thừa terminal | Chuyển output tới log có quyền và định dạng rõ |
| `nohup` nhưng tiến trình vẫn kết thúc khi logout | Hết quyền truy cập tài nguyên, nhận tín hiệu khác hoặc bị manager dừng | Kiểm tra log, file descriptor và bộ quản lý tiến trình |
| Dùng `setsid` vẫn thấy process có parent | SID mới không đồng nghĩa PPID bị xóa | So sánh PID/PPID/PGID/SID bằng `ps` |
| `ps` báo tên cột không hợp lệ | Khác biệt `ps` Linux, BSD/macOS hoặc triển khai | Xem tài liệu tùy chọn trên máy đích |
| `wait` trả 0 nhưng tác vụ tổng thể vẫn lỗi | Script chỉ chờ một con, còn con khác đã lỗi hoặc dữ liệu chưa đầy đủ | Lưu PID và trạng thái từng công đoạn bắt buộc |
| Tín hiệu gửi theo group ảnh hưởng nhiều process | Group chứa nhiều thành viên hơn dự đoán | Không gửi tín hiệu group khi chưa xác minh phạm vi và quyền sở hữu |
| `kill` báo “no such process” | Process đã kết thúc hoặc PID bị thay đổi/tái sử dụng | Kiểm tra lại lifecycle; tránh thử lại mù quáng với PID khác |
| PowerShell `Start-Job` có ID khác PID trong `ps` | Job ID PowerShell không phải PID/PGID Unix | Dùng công cụ phù hợp với **đúng loại định danh** |
| CI không có foreground job | Không có controlling terminal/job control tương tác | Dùng PID/timeout/manager thay cho `fg`/`bg` |
| Tiến trình ở trạng thái zombie | Parent chưa thu trạng thái kết thúc | Kiểm tra parent và cơ chế `wait`, không chỉ gửi SIGKILL |

### 16.1. Quy trình điều tra khi một job “không chịu dừng”

1. Xác định **shell và môi trường**: Bash tương tác, script không tương tác, SSH có TTY, container hay service manager.
2. Xác định **đối tượng thực sự muốn điều khiển**: một PID, các tiến trình con mình tạo, một process group hay một service.
3. Thu thập **PID, PPID, PGID, SID, TTY, TPGID và trạng thái** qua công cụ quan sát hỗ trợ.
4. Kiểm tra chương trình có handler tín hiệu, có tạo session/group riêng hoặc khởi tạo tiến trình cháu không.
5. Xem log stdout/stderr và xác định có bước nào chờ stdin/terminal hay bị stopped không.
6. Chọn **phạm vi tác động nhỏ nhất** và cơ chế dừng phù hợp; ưu tiên dừng có kiểm soát và `wait` khi là tiến trình con.
7. Chỉ mở rộng phạm vi tín hiệu khi đã xác minh group thực sự là của tác vụ, không chứa tiến trình khác và quyền gửi tín hiệu phù hợp.

Tránh thiết kế “quét toàn bộ bảng `ps`, lọc theo chuỗi tên và gửi SIGKILL hàng loạt” như một cách dọn dẹp mặc định. Tên chương trình có thể trùng, dữ liệu có thể thay đổi và thao tác có thể dừng nhầm tiến trình quan trọng.

## 17. Bài tập thực hành và đáp án

### Bài tập A — PID, PPID, PGID và SID có phải cùng một số?

Một bảng quan sát cho biết:

| PID | PPID | PGID | SID |
| --- | --- | --- | --- |
| 5100 | 4900 | 5100 | 4900 |
| 5101 | 5100 | 5100 | 4900 |
| 5200 | 4900 | 5200 | 4900 |

**Câu hỏi:** cặp nào cùng process group, và cả ba có cùng session không?

**Đáp án:** PID **5100** và **5101** có cùng PGID **5100** nên thuộc cùng process group tại thời điểm quan sát. PID 5200 thuộc nhóm khác, nhưng **cả ba có cùng SID 4900**, nên thuộc cùng session. PPID không quyết định thành viên nhóm.

### Bài tập B — Process group leader là ai?

Nhóm có `PGID=5100` và các PID 5100, 5101, 5102. Ai là process group leader khi nhóm được tạo?

**Đáp án:** tiến trình có **PID bằng PGID**, tức PID **5100**, là leader theo định nghĩa. Nếu tiến trình ấy kết thúc nhưng những thành viên khác còn trong nhóm, PGID vẫn có thể tồn tại; đừng giả định leader hiện còn sống.

### Bài tập C — Vì sao Ctrl+C tác động nhiều lệnh pipeline?

Một pipeline có ba tiến trình khác PID nhưng cùng PGID 6200; controlling terminal đặt foreground PGID 6200.

**Đáp án:** khi terminal tạo SIGINT từ ký tự interrupt, tín hiệu được gửi đến **foreground process group 6200**. Do đó nhiều công đoạn của pipeline có thể cùng nhận SIGINT, không phải chỉ lệnh cuối. Từng chương trình vẫn có thể xử lý tín hiệu theo cách riêng.

### Bài tập D — Foreground có nghĩa CPU cao không?

Một lệnh foreground đang chờ dữ liệu mạng, còn một job background đang tính toán CPU.

**Đáp án:** foreground chỉ nói về **quyền tương tác với controlling terminal**, không phải mức sử dụng CPU. Job background hoàn toàn có thể tiêu thụ CPU nhiều hơn job foreground.

### Bài tập E — `jobs` và `ps` có liệt kê cùng tập đối tượng?

Bạn mở hai terminal. Terminal thứ nhất chạy `sleep 120 &`, terminal thứ hai chạy `jobs` và không thấy `sleep`.

**Đáp án:** không có mâu thuẫn. `jobs` thường chỉ liệt kê các job do **shell hiện tại** quản lý, còn `ps` quan sát tiến trình theo phạm vi lựa chọn. Job number như `%1` cũng là định danh theo shell, không phải định danh toàn hệ thống.

### Bài tập F — Khi nào background job nhận SIGTTIN?

Một job background cố đọc từ controlling terminal trong shell có job control.

**Đáp án:** theo cơ chế terminal job control thông thường, nhóm background có thể nhận **SIGTTIN** và bị dừng. Nếu muốn tự động hóa, cung cấp đầu vào qua tham số, file hoặc pipe; không yêu cầu job nền tự hỏi người dùng trên terminal đang phục vụ shell.

### Bài tập G — `sleep &` có tự tạo SID mới?

```bash
sleep 30 &
child_pid=$!
```

**Đáp án:** **không thể kết luận SID mới chỉ từ `&`**. Dấu `&` yêu cầu chạy bất đồng bộ; process group có thể được shell điều khiển tùy job-control mode, nhưng tạo session mới là một thao tác riêng như `setsid()`. Muốn biết SID thật, dùng `ps` trên hệ hỗ trợ.

### Bài tập H — `setsid()` bảo đảm điều gì?

Một tiến trình không phải process group leader gọi `setsid()` thành công. Điều gì xảy ra với PID/PGID/SID?

**Đáp án:** tiến trình trở thành **session leader** và **process group leader** của session/group mới, với **PGID=SID=PID** khi tạo session. Session mới ban đầu **không có controlling terminal**. Nó không tự xóa PPID và không tự trở thành daemon có quản lý đầy đủ.

### Bài tập I — `nohup` có phải `setsid` không?

Một người chạy `nohup some_command &` rồi kết luận rằng lệnh chắc chắn ở session mới, không thể bị dừng bởi bất kỳ tín hiệu nào.

**Đáp án:** kết luận sai. `nohup` chủ yếu cấu hình để chương trình **bỏ qua SIGHUP**; `&` yêu cầu chạy nền. Không có bước nào bắt buộc tạo session mới, và chương trình vẫn có thể gặp các tín hiệu khác hoặc mất tài nguyên phụ thuộc terminal.

### Bài tập J — `wait` theo PID có kiểm tra cả nhóm không?

Script tạo hai tiến trình con, con thứ nhất trả 0, con thứ hai trả 7. Script chỉ `wait` PID thứ nhất.

**Đáp án:** không đủ để biết cả workflow thành công. `wait` PID thứ nhất chỉ quan sát trạng thái con đó. Script cần lưu và chờ các tiến trình con **bắt buộc** theo hợp đồng tác vụ; mã 0 của một con không thể đại diện mặc định cho cả group/session.

### Bài tập K — PID của subshell Bash

```bash
printf 'Parent $$=%s BASHPID=%s\n' "$$" "$BASHPID"
(
    printf 'Child $$=%s BASHPID=%s\n' "$$" "$BASHPID"
)
```

**Đáp án:** `$$` bên trong subshell Bash có thể vẫn bằng PID của shell ban đầu, còn `BASHPID` phản ánh PID của Bash đang thực thi trong môi trường đó. Vì vậy, khi muốn quan sát **PID của chính subshell**, không dùng `$$` mà không hiểu ngữ nghĩa.

### Bài tập L — PowerShell job ID có phải PGID?

PowerShell `Start-Job` tạo job có `Id=3`. Người dùng muốn gửi tín hiệu tới process group `3` theo Unix.

**Đáp án:** **không được suy như vậy**. `Id=3` là ID trong hệ thống job PowerShell, không phải bằng chứng có Unix PGID 3. Cần phân biệt **job object của PowerShell**, **PID của tiến trình hệ điều hành** và **PGID của process group**; chỉ thao tác khi đã xác định đúng loại định danh.

## 18. Checklist quản lý tiến trình và phiên an toàn

- **Đúng đối tượng:** tôi đang xử lý một PID, process group PGID, session SID, shell job `%N` hay job ID PowerShell?
- **Đúng môi trường:** lệnh chạy trong Bash tương tác có job control, script không tương tác, PowerShell hay service manager?
- **Ranh giới nhóm:** các công đoạn pipeline có cùng PGID thật không, hay một chương trình đã tạo group/session mới?
- **Quan hệ cha–con:** PPID có liên quan đến tác vụ này thế nào? Có tiến trình con/cháu còn sống sau khi cha rời đi không?
- **Controlling terminal:** tiến trình có TTY hay không, PGID có bằng TPGID của terminal ở thời điểm quan sát không?
- **Tương tác:** job nền có cần stdin, hỏi người dùng hoặc ghi trực tiếp ra terminal không? Có thể chuyển sang tham số, pipe hoặc log không?
- **Tín hiệu:** đang gửi tới một PID hay cả group? Những tiến trình nào và quyền sở hữu nào có thể bị ảnh hưởng?
- **Lifecycle:** đã `wait` các tiến trình con bắt buộc và kiểm tra trạng thái, thay vì chỉ dựa vào một lần `kill` hoặc việc shell trả prompt chưa?
- **Session mới:** có thực sự cần `setsid`, hay đang cần một service manager có timeout, restart và logging?
- **Logout:** `nohup`/`disown` có giải quyết đúng SIGHUP và job table chưa, hay ứng dụng vẫn phụ thuộc TTY/file descriptor khác?
- **Bảo mật:** có tránh dùng PGID/PID chưa xác minh, tín hiệu hàng loạt và quét tên chương trình để dừng tiến trình không thuộc sở hữu?
- **Khả năng di động:** các cột `ps`, builtin `jobs`/`fg`/`bg` và tiện ích `setsid` có sẵn trên Unix đích chưa?
- **Quan sát kết quả:** stdout/stderr có được lưu đúng chỗ, mã thoát có được kiểm tra và dữ liệu có được xác nhận đầy đủ trước khi công bố không?

**Kết luận:** trong Unix, **PID/PPID** mô tả danh tính và quan hệ cha–con; **PGID** gom các tiến trình cần điều khiển như một job; **SID** xác định phiên chứa các nhóm; còn **controlling terminal** quản lý **foreground process group** để phân phối một số tín hiệu từ bàn phím. Hiểu những ranh giới này giúp giải thích hành vi của pipeline, `Ctrl+C`, `Ctrl+Z`, `jobs`, `fg`, `bg`, `wait`, `setsid` và `nohup` mà không nhầm các loại định danh. Trong tự động hóa, hãy quan sát trước, kiểm tra đúng phạm vi tiến trình do mình quản lý và dùng cơ chế quản lý vòng đời phù hợp thay vì dừng tiến trình theo phỏng đoán.
