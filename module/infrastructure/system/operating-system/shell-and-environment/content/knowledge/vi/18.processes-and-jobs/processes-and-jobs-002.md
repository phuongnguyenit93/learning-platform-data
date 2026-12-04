# Chạy phía trước và chạy nền

Một lệnh kiểm thử thường mất vài phút. Khi chạy trực tiếp, terminal có vẻ như “bị chiếm” cho đến khi lệnh kết thúc. Nếu thêm dấu `&` ở cuối, shell có thể trả lại dấu nhắc ngay để người dùng tiếp tục công việc. Tuy nhiên, **chạy nền không đồng nghĩa chạy bền vững, chạy độc lập với phiên đăng nhập hoặc đã thành công**. Chương trình vẫn là một tiến trình có stdin/stdout/stderr, mã thoát, vòng đời và quan hệ với shell gọi.

Bài thuộc chương **Tiến trình và tác vụ** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Người học sẽ nắm cách chuyển công việc giữa *foreground* (phía trước) và *background* (nền), phân biệt **process**, **job**, **PID** và **job ID**, sử dụng Bash `&`, `jobs`, `fg`, `bg`, `$!`, `wait`, quản lý luồng và mã thoát, xử lý tín hiệu và vòng đời tiến trình. Bài cũng đối chiếu PowerShell với Windows CMD để xây dựng script và quy trình tự động hóa an toàn, dễ kiểm tra.

## 1. Foreground và background là gì?

Trong một terminal Unix-like có shell tương tác:

- **Foreground (chạy phía trước):** công việc được đặt ở vị trí tương tác chính của terminal. Khi chạy một chương trình foreground đồng bộ, shell thường **chờ chương trình hoàn tất** rồi mới hiển thị dấu nhắc tiếp theo. Nhóm tiến trình foreground thường nhận các tín hiệu do terminal tạo ra như `Ctrl+C`.
- **Background (chạy nền):** shell **không chờ ngay tại thời điểm khởi chạy**. Người dùng có thể gõ lệnh khác, còn tác vụ nền vẫn có thể thực hiện công việc. Trong shell có job control, công việc nền thường không có quyền đọc trực tiếp từ terminal điều khiển như một công việc foreground.
- **Job:** một đơn vị công việc được **shell quản lý**; có thể là một lệnh đơn hoặc cả một pipeline. Job có thể chứa **nhiều tiến trình**.
- **Process:** một tiến trình hệ điều hành thực thi chương trình hoặc môi trường shell; được nhận diện tại một thời điểm bằng **PID (process ID)**.

**Không đồng nhất foreground với “chạy trong chính process shell”.** Một lệnh ngoài như `sleep` ở foreground thường chạy trong **tiến trình con** mà shell đợi. Ngược lại, một builtin như `cd` chạy ở shell hiện tại trong trường hợp thông thường, dù được nhập ở vị trí foreground.

```mermaid
flowchart TD
    T["Terminal tương tác"] --> S["Shell Bash"]
    S -->|"foreground: đợi kết quả"| F["Job phía trước"]
    S -->|"background &: tiếp tục nhận lệnh"| B["Job chạy nền"]
    F --> F1["Một hoặc nhiều process"]
    B --> B1["Một hoặc nhiều process"]
    F -->|"exit status"| S
    B -->|"wait PID / nhận thông báo"| S
```

### 1.1. Sự khác nhau giữa “không đợi” và “hoàn tất”

Khi bạn viết:

```bash
sleep 2 &
printf 'Shell da co the tiep tuc\n'
```

`sleep` là một tác vụ có thời gian hữu hạn. Dòng `printf` có thể chạy **trước khi** `sleep` kết thúc. Việc shell trả lại prompt hoặc chạy dòng kế tiếp **chỉ cho biết lời gọi bất đồng bộ đã được khởi động theo cơ chế shell**, không chứng minh công việc nền đã thành công.

Để xác nhận công việc hoàn thành và lấy trạng thái cuối, cần **chờ** bằng cơ chế thích hợp như `wait` trong Bash/POSIX shell.

### 1.2. Foreground/background không phải quyền bảo mật

Một chương trình nền **không có ít quyền hơn** chỉ vì có dấu `&`. Nó vẫn dùng quyền người chạy để đọc/ghi file, kết nối mạng và tạo process. Tương tự, chạy một lệnh foreground không đảm bảo lệnh không tạo process con hoặc không tiếp tục có tác động sau khi trả về.

## 2. Cách chạy foreground trong Bash

Ví dụ chạy một lệnh foreground:

```bash
printf 'Bat dau\n'
sleep 2
printf 'Da hoan tat lenh sleep\n'
```

Bash thực hiện theo thứ tự: in lời mở đầu, **đợi `sleep`**, rồi in dòng cuối. Đây là dạng phù hợp khi **bước sau phụ thuộc bước trước**.

Một lệnh foreground có thể:

- Đọc stdin (thường là bàn phím nếu chưa chuyển hướng).
- Ghi stdout và stderr ra terminal nếu chưa chuyển hướng.
- Nhận tín hiệu điều khiển terminal khi có job control.
- Trả exit status cho shell khi kết thúc.

**Điểm cần ghi nhớ:** foreground chỉ là trạng thái **điều khiển tương tác và chờ đợi**, không phải định nghĩa về việc lệnh có cần thiết, quan trọng hay được bảo đảm thành công.

### 2.1. Chạy foreground rồi kiểm tra lỗi

Trong Bash:

```bash
if bash -c 'exit 7'; then
  printf 'Thanh cong\n'
else
  status=$?
  printf 'That bai, status=%s\n' "$status" >&2
fi
```

`bash -c 'exit 7'` là chương trình con mô phỏng thất bại, không sửa hệ thống. Khi nó kết thúc, `if` nhìn vào **mã thoát** chứ không xem chương trình đã in thông báo gì.

Nếu script có `set -e`, dùng cấu trúc `if ...; then ... else ... fi` để **xử lý lỗi có chủ đích** thay vì trông chờ shell tự dừng ở mọi ngữ cảnh.

## 3. Dấu `&`: chạy công việc nền trong Bash/POSIX shell

Cú pháp đơn giản:

```bash
command &
```

Dấu `&` là **toán tử điều khiển shell**, không phải đối số của `command`. Nó làm một danh sách lệnh/pipeline tương ứng được thực thi theo chế độ bất đồng bộ.

Ví dụ an toàn:

```bash
sleep 2 &
pid=$!

printf 'Da khoi chay process voi PID=%s\n' "$pid"

if wait "$pid"; then
  printf 'Background job completed successfully\n'
else
  status=$?
  printf 'Background job failed: %s\n' "$status" >&2
fi
```

Trình tự:

1. `sleep 2 &` yêu cầu Bash khởi chạy nền.
2. `$!` lưu **PID liên quan đến công việc bất đồng bộ gần nhất** theo quy tắc shell. Với lệnh đơn `sleep 2 &`, đây thường là PID của `sleep`.
3. `pid=$!` lưu ngay giá trị để không mất khi chạy thêm một công việc nền khác.
4. Lệnh `wait "$pid"` đợi **tiến trình con mà shell biết cách chờ**, rồi trả trạng thái kết thúc.
5. Nhánh `else` phân loại kết quả nếu process thất bại.

Ví dụ này **đợi ngay sau khi khởi chạy**, nên minh họa chính xác cơ chế `&` và `wait` nhưng không tận dụng thời gian đồng thời nhiều. Trong công việc thật, bạn có thể làm bước **độc lập** khác trước lúc `wait`.

### 3.1. So sánh ba cách viết

| Bash | Shell làm gì? | Thời điểm biết status cuối |
| --- | --- | --- |
| `command` | Chạy theo chế độ đồng bộ foreground thông thường. | Ngay khi lệnh hoàn tất, từ `$?`. |
| `command &` | Khởi chạy bất đồng bộ, tiếp tục thực hiện lệnh sau. | Khi `wait` hoặc cơ chế theo dõi hoàn thành phù hợp. |
| `command & pid=$!; wait "$pid"` | Khởi chạy nền rồi đợi chính nó. | Tại `wait`. |

`command` là tên giữ chỗ; cần thay bằng lệnh thật. Trong mọi trường hợp, **không suy ra thành công chỉ từ việc lệnh đã được khởi chạy**.

### 3.2. Mã thoát ngay sau `&` không phải mã hoàn thành công việc

```bash
bash -c 'exit 7' &
launch_status=$?
pid=$!
printf 'Status sau khi launch=%s\n' "$launch_status"

if wait "$pid"; then
  final_status=0
else
  final_status=$?
fi

printf 'Status sau wait=%s\n' "$final_status"
```

Status ngay sau việc tạo công việc bất đồng bộ thường biểu thị việc shell đã xử lý lời gọi bất đồng bộ, **không phải kết quả thực của `bash -c 'exit 7'`**. Chỉ kiểm tra `$?` sau dấu `&` rồi thông báo “job thành công” là lỗi logic nghiêm trọng.

Ở ví dụ này, `launch_status=$?` được đặt **ngay sau danh sách lệnh có `&`**, nên nó ghi nhận status xử lý danh sách bất đồng bộ của shell (thường `0`), **không phải exit status của child**. `$!` vẫn trỏ tới job bất đồng bộ gần nhất vì phép gán `launch_status` không khởi chạy job nền khác; sau đó `pid=$!` lưu PID để `wait`. Trong script thật, nên lấy cả status cần theo dõi và PID sát thời điểm khởi chạy, tránh lệnh chen ngang làm mất ngữ cảnh.

## 4. Job control trong Bash tương tác

**Job control** cho phép shell tương tác theo dõi và điều khiển các job đang chạy hoặc bị tạm dừng. Trong Bash tương tác có job control bật, các công cụ thường gặp:

| Cách dùng | Ý nghĩa |
| --- | --- |
| `jobs` | Liệt kê job shell hiện tại đang theo dõi. |
| `jobs -l` | Thường hiển thị thêm PID liên quan. |
| `fg` | Đưa job hiện hành phù hợp về foreground. |
| `fg %1` | Đưa job số `1` của shell hiện tại về foreground. |
| `bg %1` | Tiếp tục job số `1` ở background nếu nó đang bị dừng. |
| `Ctrl+C` | Terminal thường gửi **SIGINT** cho nhóm process foreground. |
| `Ctrl+Z` | Terminal thường gửi **SIGTSTP** cho nhóm process foreground để yêu cầu tạm dừng. |
| `kill -TERM PID` | Gửi tín hiệu kết thúc mềm đến PID phù hợp; cần quyền và xác nhận mục tiêu. |

**Các ký hiệu `%1`, `%2` là job specification của shell**, không phải PID hệ điều hành. Job số `1` ở một terminal khác có thể là một công việc hoàn toàn khác.

### 4.1. Quy trình tương tác: tạm dừng rồi tiếp tục

Trong một **terminal Bash tương tác có job control bật**, thử với lệnh không thay đổi file:

```bash
sleep 30
```

Trong lúc lệnh chạy foreground:

1. Nhấn **`Ctrl+Z`** để yêu cầu tạm dừng.
2. Gõ `jobs` để thấy trạng thái **Stopped** nếu terminal và tiến trình xử lý tín hiệu như dự kiến.
3. Gõ `bg %1` nếu đó thực sự là job số `1` để tiếp tục ở nền.
4. Gõ `jobs` để xem trạng thái **Running**.
5. Gõ `fg %1` để đưa job đó về foreground.
6. Có thể dùng `Ctrl+C` để gửi yêu cầu ngắt công việc foreground, hoặc đợi hết thời gian `sleep`.

Số job có thể **không phải `1`** nếu terminal của bạn đã có những công việc khác. Luôn xem `jobs` trước khi dùng `fg %n` hoặc `bg %n`. Trên một số terminal, phím tắt, signal handlers hoặc cấu hình job control có thể khiến hành vi khác.

**Không thử chuỗi phím này trong một phiên đang chạy tác vụ quan trọng** hoặc khi nhiều process foreground đang giữ dữ liệu chưa lưu.

### 4.2. `fg` không giống `wait`

- `fg %job` đưa job vào **foreground của terminal**, có thể cho phép tương tác qua stdin và khiến shell chờ đến khi job hoàn thành hoặc dừng.
- `wait "$pid"` **chờ trạng thái kết thúc** của tiến trình con mà không chuyển quyền điều khiển terminal sang job đó.
- `bg %job` tiếp tục một job đã bị dừng và để nó chạy ở nền; **không xác nhận nó đã xong**.

Trong script tự động, thường ưu tiên `&` + lưu PID + `wait`, thay vì dùng `fg`/`bg` vốn phụ thuộc job-control/terminal tương tác.

### 4.3. Tại sao `jobs` có thể không hiện process đang tồn tại?

`jobs` hiển thị **job table của shell hiện tại**, không phải danh sách tất cả tiến trình trên máy.

- Process được khởi tạo bởi shell khác có thể không xuất hiện.
- Job đã được chờ/thu dọn có thể không còn trong bảng.
- Shell con `bash -c 'jobs'` **không kế thừa nguyên job table tương tác của shell cha** như một bảng toàn hệ thống.
- Một process được tách phiên, chuyển giao cho service manager hoặc không còn được shell theo dõi có thể vẫn tồn tại dù `jobs` rỗng.

Nếu cần quan sát tiến trình hệ điều hành, các công cụ như `ps` trên Unix-like hoặc `Get-Process` trên PowerShell có phạm vi khác; việc xuất hiện trong bảng tiến trình **không có nghĩa** shell hiện tại có quyền gọi `wait` để lấy status của nó.

## 5. PID, job ID, process group và session

Để hiểu chính xác foreground/background, cần phân biệt nhiều mức định danh.

| Khái niệm | Dùng để làm gì? | Điều không nên suy diễn |
| --- | --- | --- |
| **PID** | Xác định một process ở một thời điểm trong hệ điều hành. | Không phải ID vĩnh viễn; số PID có thể tái sử dụng. |
| **PPID** | PID của process cha ở một thời điểm. | PPID không luôn phản ánh ai đang sở hữu trách nhiệm nghiệp vụ. |
| **Job ID** | Đánh số job theo bảng của shell, ví dụ `%1`. | Không có ý nghĩa toàn hệ thống hay giữa các shell. |
| **Process group ID (PGID)** | Nhóm các process, thường liên quan pipeline và tín hiệu terminal. | Không nhất thiết trùng một PID đã lưu từ `$!`. |
| **Session ID (SID)** | Nhóm process/session và quan hệ với controlling terminal theo cơ chế Unix. | Không phải bằng chứng job sẽ sống mãi sau logout. |

Trong shell tương tác Unix-like với job control, **foreground process group** của terminal thường nhận tín hiệu từ các phím điều khiển. Một pipeline như `producer | consumer` có thể chứa hai process nhưng được shell xem là **một job**.

### 5.1. `$$`, `$BASHPID` và `$!` khác nhau

Trong Bash:

- `$$`: PID liên quan đến Bash gọi, có quy tắc đặc biệt trong một số subshell.
- `$BASHPID`: PID của tiến trình Bash hiện tại; hữu ích khi kiểm tra subshell.
- `$!`: PID của tác vụ/bất đồng bộ gần nhất theo quy tắc Bash. Với một pipeline chạy nền, nó thường liên quan **thành phần cuối của pipeline**, không phải danh sách đầy đủ mọi PID.

Ví dụ chỉ quan sát PID, không thao tác process khác:

```bash
printf 'Caller: $$=%s BASHPID=%s\n' "$$" "$BASHPID"

(
  printf 'Subshell: $$=%s BASHPID=%s\n' "$$" "$BASHPID"
)

sleep 2 &
pid=$!
printf 'Last background PID=%s\n' "$pid"
wait "$pid"
```

Đừng dùng `$$` trong mọi vị trí rồi kết luận không có subshell chỉ vì nó không đổi. Nếu cần quan sát process group/terminal, dùng công cụ hệ điều hành phù hợp trong môi trường thử nghiệm; không đoán cấu trúc process chỉ từ một số PID.

### 5.2. PID không phải token sở hữu vĩnh viễn

Khi một process kết thúc, hệ điều hành có thể **tái sử dụng PID** cho process khác. Một script lưu PID vào file rồi sau nhiều giờ dùng `kill` mà **không xác minh danh tính** có nguy cơ ảnh hưởng sai process.

Với tác vụ dài hạn, ưu tiên cơ chế giám sát có lifecycle rõ như service manager, container runtime hoặc API process handle của ngôn ngữ/hệ điều hành; không quản lý bằng các PID cũ thiếu ngữ cảnh.

## 6. I/O của công việc nền: stdin, stdout, stderr

Nền **không phải chế độ im lặng**. Nếu một job nền vẫn kế thừa stdout/stderr gắn với terminal, nó có thể **in xen vào prompt và những lệnh khác**.

```bash
(
  bash -c 'sleep 1; printf "Background message\n"' &
  pid=$!

  printf 'Caller is still working\n'
  wait "$pid"
)
```

Dòng thông báo nền có thể xuất hiện sau dòng của caller và không nhất thiết được trình bày gọn trong giao diện terminal. Nếu nhiều process đồng thời ghi ra cùng stdout, cần nghĩ đến **thứ tự xen kẽ** và **tính nguyên vẹn của từng bản ghi**.

### 6.1. Chuyển hướng output để không gây nhiễu prompt

Trong Bash/Unix-like:

```bash
command > job.log 2>&1 < /dev/null &
pid=$!
```

Đây là mẫu kiến trúc, `command` cần thay bằng chương trình thật.

- `> job.log`: chuyển stdout vào file và thường **tạo/ghi đè** file.
- `2>&1`: chuyển stderr về đích **đang có của stdout**, nên cùng vào file.
- `< /dev/null`: cung cấp nguồn stdin rỗng trả EOF, tránh job vô tình đọc bàn phím.
- `&`: khởi chạy bất đồng bộ.
- `pid=$!`: lưu định danh ngay trước lời gọi nền khác.

**Thứ tự redirect quan trọng.** `command 2>&1 > job.log &` không tương đương: stderr có thể vẫn trỏ đến stdout ban đầu (thường terminal).

Không ghi vào `job.log` có sẵn chứa dữ liệu quan trọng. Nếu cần giữ log cũ, có thể dùng `>> job.log 2>&1`, hoặc tốt hơn dùng **đường dẫn riêng cho từng lần chạy**, quyền tệp phù hợp và chính sách rotate/retention.

### 6.2. Vì sao job nền không nên đợi bàn phím?

Khi job control đang bật, process nền cố đọc từ controlling terminal có thể bị gửi tín hiệu **SIGTTIN** và dừng. Trong Bash không tương tác với job control tắt, các lệnh bất đồng bộ có thể được cấp stdin từ `/dev/null` theo quy tắc của shell nếu không có chuyển hướng stdin rõ ràng.

Hành vi cụ thể phụ thuộc loại shell, phiên chạy và controlling terminal, nên **không xây dựng script nền dựa vào việc sẽ đọc được nhập liệu từ người dùng**. Hãy truyền dữ liệu qua đối số, file, pipe hoặc nguồn stdin được thiết kế rõ ràng.

### 6.3. Bỏ output không có nghĩa xử lý được lỗi

```bash
command > /dev/null 2>&1 &
pid=$!
```

Cách này cố ý bỏ mọi stdout/stderr, nhưng job vẫn có thể thất bại. Phải kiểm tra status bằng `wait` hoặc cơ chế quản lý phù hợp. Đóng descriptor (`1>&-`) còn khác với chuyển sang `/dev/null`: ứng dụng có thể nhận lỗi ghi nếu descriptor bị đóng.

Với CI hoặc job quan trọng, ưu tiên **giữ log chẩn đoán** phù hợp và bảo vệ dữ liệu nhạy cảm thay vì tắt mọi đầu ra.

## 7. `wait`: chờ và thu mã thoát công việc nền

`wait` là cầu nối từ **“đã chạy nền”** tới **“đã kết thúc với kết quả xác định”**.

Mẫu Bash:

```bash
bash -c 'exit 7' &
pid=$!

if wait "$pid"; then
  printf 'Completed successfully\n'
else
  status=$?
  printf 'Job exited with status %s\n' "$status" >&2
fi
```

Ở đây status cuối là `7` trong tình huống bình thường. Dùng `if wait` giúp không bị `set -e` làm thoát trước khi lưu và phân loại status của job.

### 7.1. Hai job: lưu PID riêng và chờ riêng

```bash
bash -c 'sleep 1; exit 0' &
pid_a=$!

bash -c 'sleep 1; exit 7' &
pid_b=$!

if wait "$pid_a"; then
  status_a=0
else
  status_a=$?
fi

if wait "$pid_b"; then
  status_b=0
else
  status_b=$?
fi

printf 'Job A=%s, Job B=%s\n' "$status_a" "$status_b"

if (( status_a != 0 || status_b != 0 )); then
  printf 'At least one job failed\n' >&2
fi
```

Hai job có thể **chạy đồng thời**. Thứ tự **chờ** ở trên là A rồi B, nhưng không buộc B phải bắt đầu sau A. Nếu B kết thúc trước A, shell có thể giữ trạng thái của B cho đến khi `wait "$pid_b"` được gọi theo điều kiện thích hợp.

**Quan trọng:** `wait` chỉ thu status của các process/job mà shell có quyền và thông tin để chờ theo quy tắc shell. Nó không phải lệnh “chờ PID tùy ý của toàn hệ thống”; nếu PID không thuộc các process con mà shell biết hoặc thông tin đã không còn hợp lệ, nó có thể trả lỗi như `127`.

### 7.2. Vì sao `wait` không có đối số không đủ để biết job nào lỗi?

Trong Bash, `wait` không đối số có thể đợi **tất cả** công việc nền đang hoạt động, nhưng kết quả tổng hợp của nó **không thay thế** việc thu status riêng từng job. Trên Bash, `wait` không có ID thường trả `0` sau khi đợi các job, ngay cả khi một child đã thất bại trước đó.

Vì vậy, **đừng dùng**:

```bash
command_a &
command_b &
wait
printf 'Everything succeeded\n'
```

để kết luận cả hai đã thành công. Tên `command_a`/`command_b` là placeholder. Muốn bảo đảm tiêu chí thành công, lưu từng PID và `wait` từng PID, hoặc dùng cơ chế điều phối có giao thức thu kết quả rõ ràng.

### 7.3. `wait -n` khi cần xử lý job hoàn tất sớm nhất

Bash hỗ trợ `wait -n` trên các phiên bản phù hợp (Bash 4.3 trở lên) để chờ **một công việc con hoàn tất tiếp theo**, thay vì chờ một PID cụ thể theo thứ tự. Bash mới hơn còn có các tùy chọn thu thông tin định danh job đã hoàn tất như `wait -p` (Bash 5.1 trở lên).

Các tùy chọn này **không phải POSIX `sh` cơ bản**; nhiều macOS cũ có Bash 3.2. Nếu cần pipeline portable giữa nhiều máy, kiểm tra phiên bản Bash rồi chọn phương án tương thích. Với hai job nhỏ, cách `wait "$pid_a"`/`wait "$pid_b"` thường đơn giản và rõ ràng hơn.

### 7.4. Job nền, `set -e` và `pipefail`

`set -e` không làm shell chủ động chờ và báo thất bại cho mọi job nền. Ví dụ:

```bash
bash -c '
  set -e
  bash -c "exit 7" &
  pid=$!
  printf "Launch did not prove success\n"
  wait "$pid"
  printf "Unreachable after failed wait in this context\n"
'
```

Trong tình huống thông thường, chỉ tại `wait "$pid"` thì nonzero của child mới trở thành status của lệnh foreground đang được Bash chạy. **Đừng phụ thuộc vào `set -e` để phân loại lỗi**: dùng `if wait "$pid"; then ... else ... fi`.

`pipefail` điều chỉnh status của **pipeline**, không phải thay cho `wait` thu kết quả job. Một pipeline được đưa vào nền còn có thể có nhiều process và chi tiết status; nếu cần mỗi thành phần, nên thiết kế giải pháp phù hợp thay vì dựa duy nhất vào `$!`.

## 8. Chạy pipeline hoặc nhóm lệnh ở background

Dấu `&` có thể áp dụng cho cả một **pipeline**:

```bash
printf 'alpha\nbeta\n' | cat > /dev/null &
pid=$!
wait "$pid"
```

Ví dụ này hữu hạn và không tạo file. Bash tổ chức pipeline thành một công việc; `$!` trong trường hợp pipeline có ngữ nghĩa gắn với thành phần tiến trình nền theo quy tắc Bash, chứ **không cung cấp tất cả PID** của mọi thành phần. Kết quả tổng hợp khi chờ pipeline cần được hiểu theo ngữ nghĩa của shell và tùy chọn như `pipefail` tại thời điểm thích hợp.

### 8.1. Nhóm nhiều bước thành một job nền

Để rõ phạm vi, dùng subshell `(...)`:

```bash
(
  printf 'Step one\n'
  sleep 1
  printf 'Step two\n'
) &
pid=$!

printf 'Caller can perform other work\n'

if wait "$pid"; then
  printf 'Grouped job finished\n'
else
  status=$?
  printf 'Grouped job failed: %s\n' "$status" >&2
fi
```

Dấu `&` áp dụng cho **cả nhóm**. Các lệnh trong `( ... )` chạy theo thứ tự bên trong subshell, còn caller tiếp tục chạy bất đồng bộ.

`(...)` cô lập thay đổi biến shell và CWD so với caller, nhưng **không** cô lập quyền filesystem/network: lệnh trong nhóm vẫn có thể sửa file thật.

### 8.2. Phân nhóm giúp tránh hiểu sai `&&`, `||` và `&`

Cấu trúc phức tạp:

```bash
prepare && run_task &
```

có quy tắc phân tích của shell mà người mới có thể hiểu sai về **phần nào đang được chạy nền**. Khi muốn nhóm một chuỗi công việc rồi chạy nền, hãy viết rõ:

```bash
(
  if prepare; then
    run_task
  else
    exit 2
  fi
) &
pid=$!
```

Hai tên `prepare`/`run_task` chỉ là placeholder. Mẫu trên xác định ranh giới **toàn bộ workflow nằm trong subshell chạy nền**, và caller chờ bằng `wait "$pid"` khi cần. Bước có thể lỗi phải được kiểm tra tường minh; đừng nghĩ việc gom vào subshell tự xử lý mọi lỗi.

### 8.3. Biến và CWD thay đổi ở nền không tự quay về caller

```bash
value='caller'

(
  value='background'
  cd /tmp || exit 1
  printf 'Background value=%s\n' "$value"
) &
pid=$!

wait "$pid"
printf 'Caller value=%s\n' "$value"
```

Caller vẫn có `value='caller'`. Vì tác vụ chạy trong môi trường tiến trình/subshell riêng, phép gán và `cd` bên trong không thay trực tiếp trạng thái shell cha. Nếu cần chuyển dữ liệu **về caller**, dùng stdout/file/pipe hoặc cơ chế IPC có hợp đồng rõ, không kỳ vọng biến global được đồng bộ tự động.

## 9. `Ctrl+C`, `Ctrl+Z`, `SIGINT`, `SIGTSTP` và `SIGTERM`

Tín hiệu là cơ chế Unix-like để thông báo sự kiện tới process hoặc process group. Một số tín hiệu quan trọng:

| Tín hiệu | Ý nghĩa thông thường | Nguồn thường gặp |
| --- | --- | --- |
| `SIGINT` | Yêu cầu ngắt công việc. | `Ctrl+C` với nhóm foreground trong terminal. |
| `SIGTSTP` | Yêu cầu tạm dừng tương tác. | `Ctrl+Z` với nhóm foreground. |
| `SIGCONT` | Tiếp tục process đã dừng. | Shell khi dùng `bg` hoặc `fg`. |
| `SIGTERM` | Yêu cầu kết thúc có thể được chương trình xử lý. | Lệnh quản lý tiến trình hoặc service manager. |
| `SIGHUP` | Tín hiệu hangup/trạng thái phiên; ứng dụng có thể xử lý tùy ý. | Terminal/phiên đăng nhập và một số chính sách shell. |
| `SIGKILL` | Buộc kernel kết thúc process; không thể bắt/chặn trong process đích. | Công cụ quản trị trong tình huống đặc biệt. |

**`Ctrl+C` không tương đương “kill mọi tiến trình của phiên”**. Trong terminal có job control, nó thường ảnh hưởng **foreground process group**; các job đang chạy nền không tự động nhận cùng tín hiệu từ phím tắt.

### 9.1. Gửi tín hiệu khác với xác nhận process đã thoát

Khi một chương trình nhận `SIGTERM`, nó có thể:

- Dừng và dọn tài nguyên.
- Bắt tín hiệu để thực hiện cleanup rồi thoát muộn hơn.
- Bỏ qua hoặc xử lý theo chính sách riêng.
- Không phản hồi nếu đang ở trạng thái hệ điều hành đặc biệt.

Việc gửi tín hiệu thành công không chứng minh process **đã kết thúc**. Nếu cần dừng một job được script tạo ra, phải thiết kế cơ chế xác nhận, deadline, `wait` cho child của mình và dọn tài nguyên đúng phạm vi.

### 9.2. Dùng `kill` an toàn

`kill` là lệnh **gửi tín hiệu**, không nhất thiết là “tiêu diệt process”. Ví dụ cú pháp:

```bash
kill -TERM "$pid"
```

**Không chạy nếu `pid` chưa được xác minh**. Trong script thật, `pid` nên lấy từ chính tiến trình con bạn vừa tạo và còn theo dõi, và thao tác phải phù hợp với chính sách quyền. Tuyệt đối tránh lấy PID tùy ý từ đầu vào chưa tin cậy, dùng PID đã lưu quá lâu hoặc gửi tín hiệu tới một process group rộng khi chưa hiểu thành phần của nó.

`kill -9` (tương ứng `SIGKILL`) bỏ qua cơ hội cleanup ở process đích và chỉ nên cân nhắc khi có lý do quản trị rõ ràng. Ngay cả khi process đích kết thúc, dữ liệu đã ghi một phần hoặc resource của các tiến trình con khác có thể vẫn tồn tại.

### 9.3. Exit code khi bị tín hiệu

Bash thường quy ước status lớn hơn `128` khi command kết thúc do tín hiệu (thường liên hệ `128 + signal number`), nhưng **không coi mọi giá trị trên 128 là bằng chứng chắc chắn process đã nhận tín hiệu**: chương trình có thể tự `exit` bằng một mã như vậy. Khi cần chẩn đoán chính xác, kết hợp status với log, sự kiện process và API hệ điều hành.

## 10. Terminal đóng: `&`, `nohup`, `disown` có ý nghĩa gì?

Một hiểu lầm phổ biến: “Chỉ cần thêm `&` thì chương trình sẽ chạy mãi sau khi đóng terminal”. Thực tế **không có bảo đảm đó**.

Một process nền có thể vẫn liên quan tới **terminal điều khiển, session, process group, file descriptor stdout/stderr hoặc cơ chế quản lý phiên người dùng**. Khi terminal mất kết nối, các tín hiệu như `SIGHUP`, lỗi ghi terminal hoặc chính sách của service manager có thể ảnh hưởng job.

### 10.1. `nohup` giảm ảnh hưởng của SIGHUP, không phải daemon manager

Trên Unix-like có tiện ích `nohup`, mẫu thường gặp:

```bash
nohup command < /dev/null > job.log 2>&1 &
pid=$!
```

`nohup` thiết lập hành vi bỏ qua tín hiệu `SIGHUP` cho chương trình được khởi chạy theo quy tắc của nó; redirection được viết rõ để process không phụ thuộc vào terminal cho stdin/stdout/stderr. Tuy vậy:

- `command` phải là executable thật và `job.log` là đường dẫn được kiểm soát; `>` có thể truncate file hiện có.
- `nohup` **không** tự restart chương trình khi lỗi, không quản lý health check, không rotate log.
- `nohup` không bảo đảm process sống sót trước `SIGTERM`, `SIGKILL`, hết tài nguyên hoặc chính sách kết thúc phiên/container.
- Process con còn có thể cần biến môi trường, working directory, secrets hoặc kết nối mà phiên tương tác ban đầu đã cung cấp.

Vì vậy, đây là kỹ thuật chạy một công việc **có thể tiếp tục sau hangup**, không phải bằng chứng đã “triển khai một dịch vụ bền vững”.

### 10.2. `disown` là builtin của Bash có job control

Trong Bash tương tác, `disown` có thể xóa một job khỏi **bảng job của shell**, hoặc dùng dạng như `disown -h %1` để đánh dấu job không nhận `SIGHUP` do Bash gửi theo những tình huống thích hợp. Chi tiết phụ thuộc job spec và cấu hình Bash.

`disown` **không biến process thành service quản lý bởi hệ điều hành**. Khi đã xóa khỏi job table, việc dùng `fg`/`jobs`/`wait` theo cùng job spec cũng có thể không còn như trước. Không áp dụng nó máy móc trong CI khi mục tiêu là **theo dõi status và cleanup**.

### 10.3. Khi nào nên dùng service manager hoặc scheduler?

Với chương trình cần chạy lâu, tự khởi động lại và có log/health check, nên cân nhắc công cụ quản lý phù hợp môi trường, ví dụ:

- Service manager của máy (như `systemd` trên hệ Linux sử dụng nó).
- Bộ điều phối container/job hoặc CI runner có lifecycle và status.
- Task Scheduler/Windows Service cho tác vụ Windows khi thích hợp.
- Hệ thống hàng đợi công việc nếu cần retry, idempotency và phân phối có kiểm soát.

Điểm chọn lựa là **ai sở hữu lifecycle**: terminal tương tác, shell script cha, scheduler hay service manager. Chạy nền bằng `&` không tự chuyển giao trách nhiệm đó.

## 11. Tổ chức job nền trong script CI

Trong CI, shell thường chạy **không tương tác** và không có controlling terminal như người dùng. Vì vậy:

- `Ctrl+Z`, `fg` và `bg` thường không phải giao diện điều phối đáng tin trong job CI.
- Dùng `&` khi có bước **thật sự độc lập** và có thể chạy đồng thời.
- Lưu PID ngay sau từng lần khởi chạy, **thu status bằng `wait`**.
- Giữ stdout/stderr trong file hoặc logger phù hợp; tránh log bị trộn sai nguồn.
- Quy định số job đồng thời theo CPU, RAM, I/O và giới hạn tài nguyên.
- Không để job nền sống ngoài lifecycle pipeline mà không có trách nhiệm quản lý rõ ràng.

### 11.1. Ví dụ Bash hoàn chỉnh: hai tác vụ hữu hạn, hai log riêng

Ví dụ dưới đây chạy trong Bash Unix-like có `mktemp`, `sleep`, `cat`. Nó **chỉ tạo file log trong một thư mục tạm** rồi đọc lại để quan sát. Một job thành công, job khác cố ý trả status `7`, nhằm chứng minh cần kiểm tra từng công việc.

```bash
#!/usr/bin/env bash

set -u

demo_dir=$(mktemp -d) || exit 1

cleanup() {
  rm -f -- "$demo_dir/one.log" "$demo_dir/two.log"
  rmdir -- "$demo_dir"
}

trap cleanup EXIT

bash -c '
  printf "Job one started\n"
  sleep 1
  printf "Job one finished\n"
  exit 0
' > "$demo_dir/one.log" 2>&1 < /dev/null &
pid_one=$!

bash -c '
  printf "Job two started\n"
  sleep 1
  printf "Job two exits 7\n" >&2
  exit 7
' > "$demo_dir/two.log" 2>&1 < /dev/null &
pid_two=$!

printf 'Started: one=%s two=%s\n' "$pid_one" "$pid_two"

if wait "$pid_one"; then
  rc_one=0
else
  rc_one=$?
fi

if wait "$pid_two"; then
  rc_two=0
else
  rc_two=$?
fi

printf '%s\n' '--- Job one log ---'
cat -- "$demo_dir/one.log"
printf '%s\n' '--- Job two log ---'
cat -- "$demo_dir/two.log"

printf 'Results: one=%s two=%s\n' "$rc_one" "$rc_two"

if (( rc_one != 0 || rc_two != 0 )); then
  printf 'At least one job failed\n' >&2
  exit 1
fi
```

Điểm cần quan sát:

1. Hai lệnh `bash -c ... &` được khởi chạy **trước khi script chờ cả hai**; chúng có thể thực hiện đồng thời.
2. `pid_one=$!` và `pid_two=$!` lưu riêng các ID ngay sau từng lần launch.
3. Mỗi job có stdout và stderr vào **file riêng**, stdin từ `/dev/null`.
4. `wait "$pid_one"` và `wait "$pid_two"` cho hai status riêng; không dựa vào `wait` không đối số.
5. Job hai trả `7`, nên dù đã tạo log hợp lệ, `rc_two` khác `0` và script báo thất bại.
6. `trap cleanup EXIT` dọn đúng **hai file log do ví dụ tạo** và thư mục tạm khi Bash kết thúc thông thường. Nó không dùng đường dẫn nhận từ người dùng.
7. Vì log tạm được dọn ở cuối, **không sử dụng mẫu này để lưu log kiểm toán lâu dài**. Trong CI thật, cần quyết định có giữ log làm artifact khi tác vụ thất bại hay không, bảo vệ quyền truy cập và chính sách retention.

**Hạn chế:** `trap EXIT` không chạy trong mọi trường hợp như `SIGKILL` hoặc sự cố hệ thống. Nếu script có thể bị ngắt trong lúc job vẫn chạy, cleanup và chính sách dừng/chờ các child cần được thiết kế thêm; đoạn mẫu này dạy cách **thu status**, chưa phải một process supervisor đầy đủ. Tên file và thư mục tạm cần được kiểm soát, và thao tác `rm`/`rmdir` có thể thất bại; trong ứng dụng thật hãy quy định cách báo lỗi cleanup.

### 11.2. Vì sao không nên chạy nền mọi bước?

Nếu công đoạn B **cần file mà A tạo ra**, chạy:

```bash
make_data &
consume_data &
```

có thể khiến B chạy trước khi A tạo đủ dữ liệu. Tên `make_data`/`consume_data` chỉ là placeholder. Dấu `&` **không** tạo quan hệ phụ thuộc; thậm chí có thể khiến B đọc file cũ hoặc file đang ghi dở.

Cấu trúc rõ hơn:

```bash
make_data &
producer_pid=$!

if wait "$producer_pid"; then
  consume_data
else
  status=$?
  printf 'Producer failed: %s\n' "$status" >&2
  exit "$status"
fi
```

Nếu không có công việc độc lập để làm trong lúc chờ, **chạy foreground có thể đơn giản và chính xác hơn**.

## 12. PowerShell: background job, process và scope

PowerShell có những cơ chế khác nhau để chạy công việc không chặn luồng lệnh. **`Start-Job`** là cơ chế **PowerShell background job**, còn **`Start-Process`** quản lý việc khởi chạy process native.

### 12.1. `Start-Job`, `Wait-Job`, `Receive-Job`, `Remove-Job`

Ví dụ PowerShell hữu hạn, không ghi file:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    'Job completed'
}

$job | Wait-Job | Out-Null

$result = Receive-Job -Job $job
"Output: $result"

"Job state: $($job.State)"

Remove-Job -Job $job
```

Cách hiểu:

- `Start-Job` tạo một **job object** để theo dõi công việc nền. Trong các phiên bản PowerShell thông dụng, công việc được thực hiện trong một **tiến trình PowerShell khác** với ngữ cảnh riêng.
- `Wait-Job` đợi job đạt trạng thái kết thúc phù hợp; **việc chờ xong không chứng minh thao tác bên trong thành công về nghiệp vụ**.
- `Receive-Job` đọc dữ liệu và thông báo lỗi được lưu từ job; thông thường kết quả đã nhận sẽ bị tiêu thụ trừ khi dùng cơ chế giữ kết quả như `-Keep`.
- `Remove-Job` dọn bản ghi job sau khi không còn cần theo dõi.

**Job.State = `Completed` không tự tương đương với “mọi chương trình native bên trong trả 0”**. Nếu job gọi executable native có status riêng, cần thu và phát trạng thái ấy theo hợp đồng rõ. Nếu job bị `Failed`, xem lỗi qua `Receive-Job` và các thuộc tính job phù hợp.

### 12.2. Biến caller không tự đồng bộ với job PowerShell

```powershell
$label = 'caller'

$job = Start-Job -ArgumentList $label -ScriptBlock {
    param($name)
    "Received: $name"
}

$job | Wait-Job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
```

`-ArgumentList` truyền dữ liệu vào script block của job. Biến trong job không phải là một biến được tự động cập nhật ngược về scope caller. Với các đối tượng phức tạp, PowerShell background job có thể **serialize/deserialize** dữ liệu khi trao đổi giữa tiến trình, nên không giả định mọi đối tượng được truyền nguyên tham chiếu.

Có các cơ chế khác như `Start-ThreadJob` (khi module tương ứng có sẵn), nhưng chúng có mô hình thread/runspace và chia sẻ tài nguyên khác; cần kiểm tra môi trường trước khi thay thế `Start-Job`.

### 12.3. `Start-Process` khác `Start-Job`

Trên Windows, có thể dùng một process hữu hạn để kiểm tra mã thoát:

```powershell
$process = Start-Process `
    -FilePath 'cmd.exe' `
    -ArgumentList '/d', '/c', 'exit /b 7' `
    -PassThru `
    -Wait

"Native exit code: $($process.ExitCode)"
```

`-PassThru` trả về **process object**, và `-Wait` yêu cầu đợi quá trình thực thi hoàn tất theo cơ chế của `Start-Process`. `ExitCode` biểu thị mã thoát của process đích. `Start-Process` có thể được dùng mà không có `-Wait` để khởi chạy bất đồng bộ, nhưng khi đó cần cơ chế theo dõi/đợi và đọc status sau khi process kết thúc.

**Không nhầm `$LASTEXITCODE` với `.ExitCode` của process object**: `$LASTEXITCODE` là trạng thái ứng dụng native được gọi trực tiếp theo ngữ cảnh PowerShell, còn khi quản lý qua `Start-Process -PassThru`, kết quả cuối được quan sát qua object phù hợp. Với cmdlet PowerShell và PowerShell job, cơ chế lỗi có thể bao gồm exception và error stream, không chỉ một mã integer.

### 12.4. PowerShell có foreground và background operator riêng

Trong những phiên bản PowerShell hiện đại, còn có cú pháp đưa pipeline chạy nền bằng `&` ở vị trí phù hợp, nhưng **không được dịch cơ học toàn bộ quy tắc Bash** (job spec, `fg`, `$!`, `wait`) sang PowerShell. Khi viết script cần chạy nhiều bản PowerShell hoặc có yêu cầu quản lý trạng thái, ưu tiên các cmdlet `Start-Job`, `Wait-Job`, `Receive-Job` hay `Start-Process` với API được tài liệu hóa cho môi trường đích.

## 13. Windows CMD: `start`, `/b` và `/wait`

`cmd.exe` không có cơ chế `&`, `$!`, `jobs`, `fg`, `bg`, `wait` giống Bash. Đặc biệt, trong CMD ký hiệu **`&` thường dùng để ghép lệnh**, **không phải** toán tử chạy nền Bash:

```bat
echo One & echo Two
```

Dòng trên chạy hai lệnh theo cấu trúc CMD, không tạo một background job giống `sleep 2 &` của Bash.

### 13.1. Khởi chạy tiến trình bằng `start`

Ví dụ trong CMD:

```bat
start "" cmd /d /c "echo Child process"
```

`start` tạo lời gọi chương trình/process với cách xử lý cửa sổ và terminal riêng theo tham số. **Cặp nháy kép rỗng `""` được dùng làm tiêu đề cửa sổ**, tránh CMD hiểu nhầm chuỗi đầu tiên được quote thành tên cửa sổ thay vì executable.

Một số biến thể:

| Cú pháp CMD | Ý nghĩa thông thường |
| --- | --- |
| `start "" program.exe` | Khởi chạy chương trình; có thể mở cửa sổ riêng tùy chương trình và cờ. |
| `start "" /b program.exe` | Khởi chạy không mở cửa sổ CMD mới, dùng console hiện có theo quy tắc CMD. |
| `start "" /wait program.exe` | Yêu cầu CMD **chờ** chương trình hoàn tất. |
| `cmd /d /c "command"` | Gọi một CMD con, thực thi command rồi kết thúc; không mặc định chạy nền. |

`/b` **không có nghĩa tách hoàn toàn khỏi console**. Output có thể xuất hiện ở cùng console, input/signal có các quy tắc riêng; không coi nó như `nohup` hoặc service manager Unix.

### 13.2. Mã thoát khi dùng `/wait`

Ví dụ trong một file `.cmd` đơn giản, chỉ chạy khi `cmd.exe` có sẵn:

```bat
@echo off
start "" /wait cmd /d /c "exit /b 7"
set "RC=%ERRORLEVEL%"

echo Child result: %RC%
if not "%RC%"=="0" exit /b %RC%
```

`/wait` làm lời gọi đợi chương trình con; có thể kiểm tra `ERRORLEVEL` sau khi lệnh `start` hoàn tất. Mã thoát cụ thể và cách truyền lại mã phụ thuộc chương trình, phiên bản CMD và cách start. Đặc biệt, **không mặc định status của một lời gọi `start` bất đồng bộ phản ánh mã thoát cuối của child**.

Trong các khối ngoặc CMD, `%VARIABLE%` có thể **được mở rộng sớm** tại thời điểm parser đọc khối, nên phải lưu/đọc status ở vị trí thích hợp. `setlocal EnableDelayedExpansion` có thể giải một số trường hợp nhưng lại ảnh hưởng dữ liệu có dấu `!`; không dùng mù quáng với pathname/dữ liệu không tin cậy.

### 13.3. `call` không phải `start`

Trong batch script, `call other.cmd` thường có nghĩa **gọi batch khác và quay về batch gọi**, trong khi `start` yêu cầu khởi chạy theo cơ chế tạo lệnh/process của CMD. Nếu chỉ cần chạy tuần tự rồi dùng kết quả, `call` hoặc gọi chương trình foreground thường phù hợp hơn việc tạo process nền không được theo dõi.

## 14. Quản lý giới hạn tài nguyên và tính đúng đắn

Chạy nền thuận tiện nhưng có thể gây lỗi khi **quá nhiều job cùng chạy**:

- **CPU**: các job cùng tranh CPU; tăng số job không luôn giảm tổng thời gian.
- **Bộ nhớ**: nhiều process đồng thời có thể làm hết RAM hoặc bị hệ thống chấm dứt.
- **File descriptor/handle**: job không đóng file/pipe có thể khiến reader chờ EOF hoặc hệ thống chạm giới hạn.
- **Ổ đĩa**: log ghi song song có thể đầy đĩa; nếu cùng ghi một file, các dòng có thể xen kẽ.
- **Network/service**: nhiều job cùng gọi API có thể chạm rate limit.
- **File kết quả**: hai job cùng ghi một pathname có thể tranh chấp, ghi đè hoặc đọc dữ liệu chưa hoàn chỉnh.
- **Lifecycle**: khi caller bị dừng, job con có thể vẫn chạy hoặc bị chấm dứt tùy process group và manager; phải có chính sách rõ.

### 14.1. Điều phối phụ thuộc

Nếu B cần output của A, chỉ khởi chạy B sau khi A **thành công và dữ liệu đã ở trạng thái hợp lệ**, không chỉ sau khi A xuất hiện trong danh sách `jobs`.

```bash
run_step_a &
pid_a=$!

if wait "$pid_a"; then
  run_step_b
else
  status=$?
  printf 'Step A failed: %s\n' "$status" >&2
  exit "$status"
fi
```

Các tên hàm ở ví dụ là placeholder. Nếu A ghi file đầu ra, mã `0` chưa chắc đảm bảo file có nội dung đúng hoặc dữ liệu đã được đồng bộ bền vững; cần xác thực hợp đồng sản phẩm đầu ra riêng.

### 14.2. Giới hạn số công việc chạy đồng thời

Đối với nhiều đầu việc, thay vì chạy hàng nghìn lệnh với `&` rồi `wait`, cân nhắc:

1. Hàng đợi công việc có giới hạn concurrency.
2. Worker pool với bộ đếm job đang hoạt động, `wait -n` khi Bash hỗ trợ.
3. `xargs -P` trên những triển khai có tùy chọn phù hợp, với ranh giới argv an toàn.
4. Bộ điều phối được thiết kế sẵn trong CI/container/platform.

Không dùng `jobs | wc -l` như một giới hạn concurrency chính xác cho mọi trường hợp: kết quả có thể bao gồm trạng thái job khác, có race hoặc khác tùy shell/thiết lập job control.

## 15. Bảo mật: đừng biến process nền thành công việc “vô chủ”

Một script nền chạy với quyền cao hoặc nhận dữ liệu từ nguồn không tin cậy có thể gây hại dù người dùng không nhìn thấy terminal.

1. **Xác định rõ command và argv:** quote đường dẫn, dùng `"$@"`/mảng Bash khi chuyển tiếp; không ghép dữ liệu người dùng rồi `eval` hoặc `sh -c`.
2. **Không tin PATH mặc định:** executable được tìm theo môi trường shell; dùng đường dẫn hoặc chính sách phân giải đáng tin.
3. **Không lưu secret vào log nền:** stdout/stderr có thể mang token, credential, biến môi trường hoặc dữ liệu cá nhân.
4. **Kiểm soát log file:** đặt quyền truy cập, tránh file quan trọng bị truncate và cân nhắc symlink/path traversal.
5. **Không gửi `kill` theo PID tùy ý:** PID có thể tái sử dụng và job ID chỉ có nghĩa trong shell hiện tại.
6. **Tránh dùng `SIGKILL` làm cleanup thường xuyên:** process không có cơ hội hoàn tất giao dịch hoặc đóng tài nguyên theo logic ứng dụng.
7. **Thiết kế ứng xử khi caller thoát:** cần theo dõi/wait, dừng job chưa hoàn tất hoặc bàn giao cho manager phù hợp.
8. **Đừng coi `nohup`/`disown` là đảm bảo an toàn hay độ bền:** không có auto-restart, health check, audit hoặc policy quyền tự động.
9. **Giới hạn concurrency:** quá nhiều job có thể làm quá tải hệ thống dùng chung.
10. **Xác nhận completion:** việc process được tạo hoặc log có dòng “started” không chứng minh nhiệm vụ đã thành công.

## 16. Checklist chẩn đoán khi job nền không như mong đợi

1. **Bạn đang ở Bash tương tác hay script không tương tác?** Job control (`fg`, `bg`, `Ctrl+Z`) không có cùng khả năng trong CI.
2. **Lệnh thực sự chạy nền chưa?** Dấu `&` đặt ở đâu; cả nhóm lệnh hay chỉ một pipeline?
3. **Có lưu `$!` ngay sau lần khởi chạy không?** Công việc nền tiếp theo có thể thay giá trị.
4. **Có nhầm job ID với PID không?** `%1` không phải số PID `1`.
5. **Job có cần stdin không?** Một process nền đọc terminal có thể bị dừng hoặc gặp EOF.
6. **Stdout/stderr đi đâu?** Có đang trộn vào terminal, bị bỏ ở `/dev/null` hay ghi sai file?
7. **Có kiểm tra thứ tự redirect không?** `>file 2>&1` khác `2>&1 >file`.
8. **Có `wait` đúng PID và phân loại mã?** Launch status và completion status khác nhau.
9. **Có job nào chạy một lệnh lỗi nhưng caller vẫn báo success không?** `set -e` không thay `wait`.
10. **Có còn quan hệ với terminal/session không?** Dấu `&` không bảo đảm sống sau logout.
11. **Có SIGINT/SIGTERM/SIGTSTP/SIGHUP không?** Các tín hiệu có ý nghĩa khác nhau và có thể xử lý theo ứng dụng.
12. **Có process con bị “rơi khỏi” job table không?** `jobs` không phải trình giám sát toàn hệ thống.
13. **Có tranh chấp file hoặc tài nguyên không?** Nhiều job ghi cùng file, không đóng pipe, đầy ổ đĩa.
14. **Windows/PowerShell đang dùng cơ chế nào?** `Start-Job` khác `Start-Process`; CMD `&` khác Bash `&`.
15. **Có công cụ quản lý lifecycle phù hợp chưa?** Với service dài hạn, cần supervisor/scheduler chứ không chỉ background operator.

## 17. Bài thực hành tự kiểm chứng

### Bài A — Foreground và background

So sánh trong Bash:

```bash
sleep 2
printf 'Foreground finished\n'
```

và:

```bash
sleep 2 &
pid=$!
printf 'Caller can continue\n'
wait "$pid"
printf 'Background finished\n'
```

Dự đoán thứ tự câu lệnh được thực thi và thời điểm shell đợi. Vì sao lệnh sau `&` **không chứng minh** job đã thành công?

### Bài B — Thu status đúng

```bash
bash -c 'exit 7' &
pid=$!

if wait "$pid"; then
  status=0
else
  status=$?
fi

printf 'Final status=%s\n' "$status"
```

Giải thích vì sao status cuối là `7` trong trường hợp bình thường và vì sao không thể thay `if wait "$pid"` bằng kiểm tra status của lệnh `&` lúc vừa khởi chạy.

### Bài C — Hai job độc lập

Chạy ví dụ hai job `pid_a`/`pid_b` ở phần 7.1. Dự đoán `status_a`, `status_b` và cách thiết kế policy “một job lỗi thì toàn bộ job thất bại”. Nếu B kết thúc trước A nhưng ta `wait` A trước, vì sao không có nghĩa B được chạy sau A?

### Bài D — Job control tương tác

Trong terminal Bash **không chạy công việc quan trọng**, dùng một `sleep` hữu hạn như phần 4.1. Thực hành `Ctrl+Z`, `jobs`, `bg %n`, `fg %n`, `Ctrl+C`, nhưng **xác nhận job number thật trước khi dùng `%n`**.

Trả lời: trạng thái **Stopped** khác **Running** thế nào? `fg` có tác động gì tới quyền tương tác terminal? Tại sao các thao tác này không nên là giao diện quản lý job trong CI?

### Bài E — Luồng vào ra của job nền

Giải thích các redirect trong:

```bash
some_command > result.log 2>&1 < /dev/null &
pid=$!
```

Nội dung nào vào log, stdin được lấy từ đâu, và vì sao phải kiểm tra status bằng `wait`? Nếu đổi thứ tự thành `2>&1 > result.log`, stderr có thể đi đâu? Không chạy nguyên nếu `some_command` chưa được xác minh, vì `>` tạo/ghi đè file.

### Bài F — Một nhóm lệnh nền

```bash
(
  printf 'A\n'
  sleep 1
  printf 'B\n'
) &
pid=$!

printf 'Caller\n'
wait "$pid"
```

Phân biệt thứ tự bắt buộc **A trước B** trong nhóm với thứ tự có thể xen kẽ giữa **Caller** và output của nhóm. Nếu trong nhóm có `cd` hoặc sửa biến, shell caller có bị đổi không?

### Bài G — `wait` không có đối số

Một script chạy ba job nền; job thứ hai trả lỗi, hai job còn lại trả `0`. Vì sao **`wait` không tham số rồi in “all succeeded”** là cách kiểm tra không đủ? Viết pseudocode lưu ba PID riêng và thu ba status riêng.

### Bài H — `nohup` và `disown`

Một người cần chạy một phép tính dài sau khi ngắt kết nối terminal. Giải thích vì sao `command &` chưa đủ để bảo đảm sống sau logout. `nohup`, redirect stdin/stdout/stderr và `disown` giải quyết **những phần nào** của vấn đề? Vì sao một service lâu dài vẫn cần manager/scheduler nếu phải restart, health-check và giữ log có chính sách?

### Bài I — PowerShell `Start-Job` và `Start-Process`

Viết một job PowerShell dùng `Start-Job -ScriptBlock`, sau đó `Wait-Job`, `Receive-Job`, `Remove-Job`. So sánh với `Start-Process -PassThru -Wait` và `ExitCode`. Vì sao `Job.State='Completed'` không nhất thiết chứng minh một native process bên trong không có lỗi nghiệp vụ?

### Bài J — CMD `start`

Trong CMD:

```bat
echo One & echo Two
start "" /wait cmd /d /c "exit /b 7"
echo RC=%ERRORLEVEL%
```

Vì sao dấu `&` dòng đầu **không** có nghĩa chạy nền? `start ""` dùng `""` để làm gì? `/b` và `/wait` có tác dụng khác nhau ra sao, và tại sao kiểm tra status của một `start` bất đồng bộ không tương đương kiểm tra mã thoát child?

### Bài K — Thiết kế pipeline CI có hai công việc

Một job CI cần chạy **hai bộ kiểm thử độc lập** song song, lưu output vào **hai file log riêng**, sau đó chỉ báo thành công khi **cả hai status đều `0`**. Hãy mô tả:

- Từng lệnh thử được khởi chạy với `&`, redirect log và stdin phù hợp.
- PID được lưu ở thời điểm nào.
- Nơi gọi `wait`, thu status, in tóm tắt có chủ đích.
- Nếu một job lỗi, có cần chờ job còn lại hay dừng chủ động; ai sở hữu cleanup?
- Cách giới hạn CPU/memory và bảo vệ log trước việc chứa secret.

**Kết quả cần đạt:** người học phân biệt **foreground/background**, **job/PID/process group**, dùng `&` và `wait` để chạy và xác nhận công việc bất đồng bộ, biết dùng `jobs`/`fg`/`bg` ở đúng ngữ cảnh tương tác, quản lý stdin/stdout/stderr và tín hiệu, hiểu giới hạn của `nohup`/`disown`, và không nhầm cơ chế quản lý job của Bash với PowerShell hay CMD.
