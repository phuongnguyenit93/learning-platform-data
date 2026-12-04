# Giới hạn xử lý tín hiệu và trường hợp không thể bắt

Trong Unix-like, **tín hiệu** (*signal*) là một cơ chế để hệ điều hành hoặc tiến trình khác thông báo cho một tiến trình về sự kiện như yêu cầu dừng, ngắt từ terminal, lỗi truy cập bộ nhớ hay thay đổi trạng thái của tiến trình con. Shell có thể dùng `trap` để điều khiển phản ứng trước **một số** tín hiệu, chẳng hạn `SIGINT` hoặc `SIGTERM`. Tuy nhiên, không phải tín hiệu nào cũng bắt được, không phải handler nào cũng chạy ngay, và không có lời hứa rằng code dọn dẹp sẽ được thực thi trong mọi tình huống.

Bài học thuộc chương **Tín hiệu và dọn dẹp** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ môi trường dòng lệnh, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, script, tiến trình và sự khác nhau giữa Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

Câu hỏi trung tâm là: **“Khi một script bị ngắt, nó có thể làm gì để dọn dẹp; và khi nào không thể làm gì cả?”** Để trả lời, cần tách tín hiệu POSIX, quy tắc job/process group, cách shell chạy trap, quyền sở hữu tài nguyên, giới hạn của hệ điều hành và chính sách xử lý kết quả chưa hoàn chỉnh.

**Mục tiêu học tập**

- Nêu được tín hiệu là gì và phân biệt **phát tín hiệu**, **nhận tín hiệu**, **xử lý tín hiệu** và **kết thúc tiến trình**.
- Biết vì sao `SIGKILL` và `SIGSTOP` **không thể bắt, bỏ qua hoặc chặn** bằng một signal handler hay `trap` thông thường.
- Phân biệt `SIGINT`, `SIGTERM`, `SIGHUP`, `SIGPIPE`, `SIGCHLD` và điều kiện sinh tín hiệu.
- Hiểu giới hạn của Bash `trap` và POSIX `sh` khi shell chờ lệnh foreground, chờ child, chạy subshell hoặc nhận nhiều tín hiệu.
- Biết `EXIT` là sự kiện trap của shell, **không phải tín hiệu POSIX**; phân biệt dọn dẹp bình thường với dọn dẹp không thể bảo đảm.
- Thiết kế cleanup có quyền sở hữu rõ, idempotent và tránh ghi đè mã thoát của lỗi gốc.
- Xử lý hợp lý tiến trình con, signal forwarding, timeout và dữ liệu có thể bị ghi dở.
- Hiểu vì sao PowerShell trên Windows không thể ánh xạ nguyên xi mọi tín hiệu POSIX sang `trap` hoặc `Ctrl+C`.
- Áp dụng bài tập chỉ đọc, không gửi tín hiệu phá hủy tới tiến trình tùy ý.

## 1. Tín hiệu không phải lời gọi hàm thông thường

Khi gọi một function Bash, code chủ động truyền quyền thực thi đến function đó. Khi một process **nhận tín hiệu**, sự kiện có thể đến **bất đồng bộ** so với luồng code chính. Tiến trình không luôn chọn được thời điểm tiếp nhận hoặc phản ứng.

~~~text
Terminal / OS / process khác
              |
              | signal (SIGINT, SIGTERM, ...)
              v
      Tiến trình nhận signal
              |
       +------+------+
       |             |
  Disposition      Không được
  tùy chỉnh        tùy chỉnh
       |             |
  Handler/ignore/   SIGKILL,
  default action    SIGSTOP
       |
  Tác động theo ngữ
  nghĩa runtime/OS
~~~

Với một tín hiệu có thể xử lý, tiến trình có các kiểu phản ứng theo cơ chế hệ điều hành:

- **Default action:** hành vi mặc định như terminate, stop, continue hoặc ignore.
- **Catch/handler:** cài đặt hàm/cơ chế được thực thi khi tín hiệu được giao đến.
- **Ignore:** yêu cầu bỏ qua tín hiệu trong những trường hợp hỗ trợ.
- **Block/mask:** trì hoãn giao tín hiệu trong những trường hợp hỗ trợ, thường ở mức API hệ điều hành.

Không phải mọi tín hiệu đều hỗ trợ đủ bốn hình thức này. Đặc biệt, `SIGKILL` và `SIGSTOP` được thiết kế để tiến trình không thể tự vô hiệu hóa bằng cách bắt, bỏ qua hoặc chặn.

### 1.1. Tín hiệu không mang sẵn “kết quả nghiệp vụ”

Một tiến trình nhận `SIGTERM` chưa chắc đã kết thúc tức thì nếu nó có handler và quyết định dọn dẹp. Một tiến trình bị `SIGKILL` thì không có cơ hội thực hiện handler của chính nó. Ngược lại, một script gọi `exit 1` có thể thất bại mà **không hề nhận tín hiệu nào**.

Vì vậy, cần tách:

| Thông tin | Ý nghĩa |
| --- | --- |
| Tín hiệu được **gửi** | Bên gửi đã yêu cầu kernel chuyển tín hiệu tới đối tượng phù hợp |
| Tín hiệu được **giao/xử lý** | Tiến trình thực sự nhận và phản ứng theo disposition của nó |
| Tiến trình đã **kết thúc** | Không còn chạy và có trạng thái kết thúc theo cơ chế parent/supervisor |
| Cleanup đã **hoàn tất** | Tài nguyên cần dọn đã được xử lý theo hợp đồng |
| Công việc **thành công** | Output cuối cùng đạt tiêu chí nghiệp vụ |

Không được suy “đã gửi SIGTERM” thành “mọi file tạm đã được xóa”.

## 2. Các tín hiệu thường gặp trong script shell

| Tín hiệu | Hoàn cảnh thường gặp | Điều cần lưu ý |
| --- | --- | --- |
| `SIGINT` | Yêu cầu ngắt, thường do Ctrl+C trong terminal | Có thể catch/ignore; Ctrl+C liên quan foreground process group |
| `SIGTERM` | Yêu cầu kết thúc, thường do `kill` mặc định hoặc supervisor | Có thể catch, dùng để yêu cầu dừng có kiểm soát |
| `SIGHUP` | Hangup terminal/session hoặc tín hiệu do supervisor gửi theo quy ước | Cách ứng dụng diễn giải phụ thuộc chương trình |
| `SIGQUIT` | Yêu cầu quit, thường từ tổ hợp phím terminal như Ctrl+\ khi cấu hình phù hợp | Default action khác SIGINT trên nhiều Unix-like |
| `SIGPIPE` | Ghi vào pipe mà không còn phía đọc, tùy cấu hình | Không phải lúc nào cũng là “lỗi ứng dụng” |
| `SIGCHLD` | Trạng thái một child thay đổi | Dễ gây race nếu tự quản lý với trap |
| `SIGALRM` | Timer/alarm từ OS/API | Không nên giả định shell portable luôn cung cấp bộ đếm này |
| `SIGUSR1`, `SIGUSR2` | Tín hiệu dành cho quy ước ứng dụng trên Unix-like | Phải định nghĩa hợp đồng, không tự suy ý nghĩa |
| `SIGSTOP` | Buộc dừng/suspend tiến trình | **Không thể catch, ignore hoặc block** |
| `SIGCONT` | Cho phép tiếp tục tiến trình bị dừng | Có thể dùng trong job control, không chứng minh task đã hoàn tất |
| `SIGKILL` | Buộc chấm dứt tiến trình | **Không thể catch, ignore hoặc block** |

Số hiệu của tín hiệu thay đổi giữa nền tảng. Đừng dựa trên `SIGTERM = 15` hay `SIGINT = 2` như một quy luật cho **mọi** Unix-like; dùng tên tín hiệu khi CLI/API hỗ trợ.

Ví dụ quan sát các tên tín hiệu trên Bash:

~~~bash
# Chỉ liệt kê, không gửi tín hiệu.
kill -l
~~~

`kill` trong shell có thể là builtin; một hệ thống cũng có executable `/bin/kill`. Chi tiết format `kill -l` phụ thuộc shell/OS.

### 2.1. Dùng tên thay vì số khi có thể

~~~bash
# Chỉ là cú pháp minh họa; không chạy lên PID tùy ý.
# kill -TERM "$child_pid"
# kill -INT "$child_pid"
~~~

Tên tín hiệu làm ý định rõ ràng và giảm sự phụ thuộc vào số hiệu. Khi cần hủy tác vụ thật, chỉ gửi tín hiệu tới tiến trình **do chính script sở hữu và đã xác minh**, không lấy PID cũ từ log để hành động.

## 3. SIGKILL: trường hợp không thể bắt hoặc dọn dẹp

`SIGKILL` là tín hiệu yêu cầu kernel buộc kết thúc một tiến trình trong phạm vi quyền cho phép. Ứng dụng không có cơ hội chạy signal handler cho `SIGKILL`, do đó không thể:

- Chạy Bash `trap 'cleanup' KILL` để dọn file.
- Gọi handler trong Python/C/PowerShell của tiến trình vừa bị KILL.
- Yêu cầu “bắt tín hiệu rồi ghi log lần cuối”.
- Phục hồi một giao dịch đang ghi bằng code **bên trong tiến trình bị kết thúc**.

Thử đăng ký handler cho `SIGKILL` là không hợp lệ:

~~~bash
# KHÔNG CHẠY như cơ chế cleanup:
# trap 'printf "Cleaning up\n"' KILL
~~~

Bash không thể tạo trap cho tín hiệu mà hệ điều hành không cho phép bắt. Một ví dụ có thể báo lỗi như “invalid signal specification” hoặc lỗi tương tự tùy shell, chứ không tạo ra một handler có hiệu lực.

**Không dùng thử `kill -KILL` với shell, PID hệ thống, service đang dùng hay process có dữ liệu thật** để xác minh tính năng này. Bản chất không thể bắt là một ràng buộc của hệ điều hành, không cần phá hủy tiến trình để học.

### 3.1. Vì sao hệ điều hành cần SIGKILL?

Nếu mọi tiến trình đều có thể ngăn mọi yêu cầu dừng, một process bị treo hoặc lỗi nghiêm trọng có thể không bị quản trị viên/hệ thống kết thúc theo chính sách. `SIGKILL` cung cấp cơ chế cưỡng chế ở tầng kernel.

Tuy vậy, “SIGKILL luôn làm process biến mất ngay lập tức trong mọi hoàn cảnh” cũng là phát biểu quá mạnh: một số process có thể tạm thời chưa giải phóng tài nguyên do trạng thái kernel (ví dụ chờ I/O không thể ngắt ở một số hệ), và các tình huống namespace/quyền khác có thể ảnh hưởng kết quả quan sát. Điều cốt lõi là **tiến trình không được tự bắt hoặc bỏ qua SIGKILL để chạy cleanup**.

### 3.2. Những gì còn lại sau SIGKILL

Sau khi process bị kết thúc cưỡng bức, hệ điều hành thường giải phóng những tài nguyên gắn với process như vùng nhớ và file descriptor theo cơ chế kernel. Nhưng **không tự**:

- Xóa mọi file tạm do ứng dụng tạo.
- Phục hồi một file đã ghi dở thành phiên bản trước.
- Hoàn tác lệnh gửi request ra dịch vụ ngoài.
- Hoàn tất rollback của database nếu thao tác chưa được thiết kế giao dịch.
- Xác nhận một process con/cháu khác cũng đã kết thúc.
- Ghi bản báo cáo “đã cleanup” từ code của process đã bị kill.

Do đó, hệ thống đáng tin cậy phải có **kế hoạch khôi phục sau restart**, không chỉ một trap trong shell.

## 4. SIGSTOP: dừng thực thi, không phải kết thúc

`SIGSTOP` khiến tiến trình vào trạng thái **stopped/suspended** theo cơ chế hệ điều hành. Nó cũng **không thể catch, ignore hoặc block**.

Khác `SIGKILL`:

- `SIGSTOP` **không đồng nghĩa process đã exit**.
- Process bị dừng thường không chạy code người dùng, nên cleanup cũng không tiến triển.
- Process có thể được tiếp tục bằng `SIGCONT` nếu điều kiện cho phép.
- Một job ở trạng thái `Stopped` chưa có kết quả exit cuối cùng để kết luận thành công hay thất bại.

Các quy tắc theo dõi trạng thái dừng và tiếp tục có thể khác giữa Bash job control, `wait` với tùy chọn trạng thái và API hệ điều hành. Đừng hiểu một dòng `Stopped` trong `jobs` là “task đã hoàn tất”.

### 4.1. Ctrl+Z không giống SIGKILL

Trong terminal Unix-like có cấu hình mặc định, Ctrl+Z thường khiến terminal gửi `SIGTSTP` tới foreground process group. `SIGTSTP` là tín hiệu **có thể catch/ignore** (khác `SIGSTOP`), dù chương trình có thể để hành vi mặc định làm mình bị dừng.

Người dùng thường có thể dùng `fg` hoặc `bg` trong shell tương tác để tiếp tục job đã bị dừng. Nhưng **tiếp tục** chỉ là chuyển trạng thái chạy; mã thoát cuối chỉ có khi công việc thật sự kết thúc.

### 4.2. Không xử lý lệnh stop bằng cách in “đã dọn xong”

Nếu script đang giữ file tạm và bị `SIGSTOP`, trap không có cơ hội chạy trong lúc bị dừng. File tạm có thể vẫn tồn tại, các tiến trình khác vẫn quan sát được output đang dang dở. Đó là lý do cần ghi rõ trạng thái **Pending/Stopped** thay vì **Complete**.

## 5. Bash trap là gì và không phải là gì?

Cú pháp cơ bản:

~~~bash
trap 'printf "Received SIGTERM\n" >&2' TERM
trap 'printf "Received SIGINT\n" >&2' INT
~~~

Khi Bash nhận một tín hiệu có thể trap và điều kiện thực thi phù hợp, nó có thể chạy command string đã đăng ký. Lưu ý:

1. `trap` nhận **code shell**, không phải một callback OS độc lập có thể chạy bất cứ lúc nào.
2. Bash thường thực thi trap ở một **điểm an toàn theo runtime shell**, có thể bị trì hoãn trong khi chờ command foreground.
3. Trap của Bash không tự xử lý cả **process group** hoặc các tiến trình cháu.
4. Trap có thể bị thay thế bởi `trap` khác đăng ký cùng tín hiệu.
5. Trap không bảo đảm sẽ chạy nếu process bị `SIGKILL`, `SIGSTOP`, crash kernel, mất điện hoặc một số kiểu kết thúc cưỡng bức khác.
6. Handler không tự quyết định mã thoát cuối nếu code còn tiếp tục hoặc thay đổi status.

Ví dụ chỉ đăng ký và in thông tin, **không gửi tín hiệu**:

~~~bash
#!/usr/bin/env bash

on_int() {
    printf 'INT requested\n' >&2
    exit 130
}

on_term() {
    printf 'TERM requested\n' >&2
    exit 143
}

trap on_int INT
trap on_term TERM

printf 'Running a demonstration. Press Ctrl+C to request stop.\n'
sleep 5
printf 'Task completed normally\n'
~~~

Khi thực hành trong terminal riêng, Ctrl+C có thể gửi `SIGINT` tới **foreground process group**, có thể gồm cả shell và `sleep`. Trên một số hoàn cảnh, Bash chờ foreground command có cách xử lý trap khác; **không cam kết câu “INT requested” luôn xuất hiện trước khi `sleep` thay đổi trạng thái**. Việc thực hành chỉ nên diễn ra trong môi trường thử, không trên service quan trọng.

### 5.1. Vì sao handler thường gọi exit?

Nếu handler chỉ in một dòng rồi trả về, script có thể **tiếp tục công việc** sau signal nếu ngữ cảnh cho phép. Khi `SIGTERM` nghĩa là “hãy dừng”, handler thường cần chuyển state sang shutdown và dẫn tới exit có kiểm soát sau khi cleanup.

Tuy nhiên, mã `130` và `143` chỉ là **quy ước phổ biến** cho SIGINT/SIGTERM trên Linux/Bash thường gặp; không phải bằng chứng bất biến rằng process thật sự bị signal kết thúc. Với script quan trọng, ghi rõ “interrupted/terminated” trong metadata và dùng exit code theo hợp đồng supervisor.

## 6. EXIT trap không phải tín hiệu POSIX

Bash có pseudo-event `EXIT`, thường viết:

~~~bash
trap 'printf "Shell leaving\n" >&2' EXIT
~~~

`EXIT` là **một điều kiện thực thi trap của shell**, không phải tín hiệu như `SIGTERM`. Trong nhiều tình huống Bash rời khỏi script bình thường, do `exit N` hoặc vì lỗi dẫn tới shell exit, `EXIT` trap được gọi.

Nhưng `EXIT` **không thể được dùng để chạy code sau SIGKILL**, trong lúc SIGSTOP giữ tiến trình ở trạng thái dừng, hoặc sau khi hệ điều hành mất nguồn.

### 6.1. SIGTERM trap và EXIT trap phối hợp thế nào?

Một cách thiết kế:

~~~bash
#!/usr/bin/env bash

cleanup() {
    printf 'Cleanup phase\n' >&2
}

on_term() {
    printf 'Stop requested\n' >&2
    exit 143
}

trap cleanup EXIT
trap on_term TERM

# Công việc chỉ đọc ở ví dụ.
sleep 2
~~~

Khi `TERM` được Bash xử lý, `on_term` gọi `exit 143`; Bash có thể chạy `EXIT` trap trong quá trình exit. Nhưng đây là **một chuỗi hành vi có điều kiện**: nếu process đã bị `SIGKILL`, trap không có cơ hội được thực thi.

### 6.2. EXIT trap không đồng nghĩa cleanup thành công

Một handler đã bắt đầu chạy vẫn có thể bị lỗi I/O, hết quyền xóa file, bị tín hiệu mới, hoặc nhận SIGKILL trước khi xong. Vì vậy có ba trạng thái khác nhau:

~~~text
Cleanup not attempted
Cleanup attempted
Cleanup verified completed
~~~

Chỉ sau khi kiểm tra thao tác dọn dẹp thật sự thành công, workflow mới có thể xác nhận trạng thái thứ ba. Khi yêu cầu toàn vẹn dữ liệu cao, dùng cơ chế giao dịch hoặc recovery bền vững bên ngoài shell process.

## 7. Khi nào Bash có thể trì hoãn trap?

Bash không nhất thiết chạy handler ngay khi signal được kernel gửi. Một trường hợp dễ gặp là script đang đợi **external foreground command**:

~~~bash
trap 'printf "Got TERM\n" >&2' TERM

# Shell đang chờ lệnh foreground kết thúc.
sleep 5

printf 'Resumed shell control flow\n'
~~~

Nếu một tín hiệu có trap được gửi tới **Bash parent** trong lúc Bash chờ foreground command, việc thực thi trap có thể **bị hoãn tới khi command hoàn tất**. Trong thực tế, tín hiệu cũng có thể được terminal gửi đến cả foreground process group, gồm command con, nên kết quả phụ thuộc tình huống gửi, job control và signal disposition của từng process.

Một trường hợp khác là `wait` builtin: khi `wait` bị ngắt bởi một tín hiệu có trap, nó có thể trả sớm với status lớn hơn 128, rồi Bash thực thi trap. Khi code quản lý job, việc `wait` trả sớm **không bảo đảm child đã exit** — điều này sẽ được phân tích ở phần sau.

### 7.1. Tránh giả định “trap luôn chạy ngay để mở khóa”

Đừng dùng trap như một deadline chính xác đến millisecond để giải phóng lock. Nếu tiến trình đang chờ I/O hoặc công việc không thể ngắt, trap có thể không thực thi theo thời hạn bạn mong đợi. Khi cần timeout bảo đảm, dùng supervisor có trạng thái riêng và chính sách giới hạn thời gian, cùng recovery khi process không còn hoạt động.
## 8. Bash: tín hiệu có thể làm wait trở về sớm

Một shell điều phối nhiều child thường chạy `wait "$pid"` để lấy exit status. Nếu trong lúc chờ có tín hiệu đã được đăng ký trap, Bash có thể **ngắt lệnh wait**, trả trạng thái lớn hơn 128 rồi thực thi trap.

Đây là sự khác biệt giữa:

- **`wait` đã thu mã kết thúc của child**.
- **`wait` đã bị ngắt, child có thể vẫn chạy**.

Không được suy từ `wait` trả nonzero rằng child đã chắc chắn chết.

Ví dụ giới thiệu cấu trúc, không cố ý gửi tín hiệu:

~~~bash
#!/usr/bin/env bash

on_term() {
    printf 'TERM requested while coordinating child\n' >&2
    exit 143
}

trap on_term TERM

(sleep 3; exit 0) &
child_pid=$!

if wait "$child_pid"; then
    child_status=0
else
    child_status=$?
fi

printf 'wait result=%s\n' "$child_status"
~~~

Trong đường chạy bình thường, `wait` thu status `0` của child. Nếu `TERM` được gửi đến **shell parent** lúc đang `wait`, trap có thể khiến script rời chương trình; nếu handler chỉ ghi log rồi return, cần xác định có phải **chờ lại** hay **hủy child**. Không coi số status lớn hơn 128 của lần `wait` bị ngắt là exit code cuối của child.

### 8.1. Cách thiết kế khi chờ bị ngắt

Một coordinator có thể có flag:

~~~bash
shutdown_requested=false

request_shutdown() {
    shutdown_requested=true
    printf 'Shutdown was requested\n' >&2
}

trap request_shutdown TERM INT
~~~

Khi `wait` trở về, script kiểm tra `shutdown_requested` và đi vào nhánh shutdown có kiểm soát. Trong nhánh đó:

1. Không công bố công việc thành công.
2. Gửi yêu cầu kết thúc tới các **child đang thuộc quyền quản lý**, nếu policy cho phép.
3. Chờ một khoảng hợp lý để child dừng.
4. Thu trạng thái cuối của child nếu có thể.
5. Dọn tài nguyên do coordinator sở hữu.
6. Trả mã trạng thái shutdown/timeout theo hợp đồng.

Cần tránh biến `wait` bị ngắt thành một vòng lặp retry vô hạn; các signal mới liên tục đến hoặc child không thoát có thể khiến script bị treo. Dùng supervisor với timeout nếu đòi hỏi giới hạn thời gian nghiêm ngặt.

## 9. Ctrl+C, terminal và foreground process group

Trong terminal Unix-like với line discipline tiêu chuẩn, Ctrl+C thường làm terminal driver gửi `SIGINT` tới **foreground process group**, không nhất thiết chỉ tới Bash shell.

~~~text
Terminal: Ctrl+C
       |
       v
Foreground process group
       |
       +-- interactive shell (nếu thuộc group đó)
       +-- foreground command / pipeline processes
       +-- process khác trong cùng foreground group
~~~

Trong Bash tương tác có job control, shell thường đặt foreground job vào **process group riêng**. Bash shell chờ công việc đó và xử lý `SIGINT` theo quy tắc shell/job control; vì vậy có thể command con nhận Ctrl+C trực tiếp, còn Bash không chạy trap như một callback đơn giản.

Trong script không tương tác, process group và các signal disposition có thể khác. Một background command được tạo khi job control tắt thường **kế thừa cách xử lý `SIGINT`/`SIGQUIT` bị ignore** do shell thiết lập theo quy tắc của Bash; điều đó ảnh hưởng việc bạn mong một `SIGINT` gửi cho background child sẽ ngắt nó.

### 9.1. Phím không phải tín hiệu OS tự thân

- Ctrl+C là thao tác terminal, thường được ánh xạ thành `SIGINT` trên Unix-like.
- Ctrl+Z thường là `SIGTSTP` và yêu cầu suspend theo cấu hình terminal.
- Terminal có thể cấu hình lại phím hoặc tắt tạo tín hiệu.
- Trong môi trường không có terminal tương tác (cron, CI, service), **không có phím Ctrl+C**; supervisor có thể yêu cầu kết thúc bằng signal khác.

Vì thế, đừng viết cơ chế cleanup chỉ trông chờ người vận hành nhấn Ctrl+C. Một job nền và service có thể bị dừng theo nhiều con đường.

### 9.2. Đừng gửi signal cho toàn bộ group mà không kiểm tra

Trên Unix-like, một số lệnh `kill` hỗ trợ nhắm tới **process group** bằng PID âm. Nếu sử dụng nhầm, bạn có thể gửi tín hiệu tới **nhiều process không mong muốn**.

~~~bash
# Chỉ nêu rủi ro, KHÔNG CHẠY trên session thật:
# kill -TERM -1234
~~~

Phải xác định process group ID, quyền sở hữu và phạm vi thực tế trước khi áp dụng. Khi tổ chức job phức tạp, dùng supervisor/process-group management có cơ chế kiểm soát thay vì tự xây lệnh kill từ một chuỗi PID chưa xác minh.

## 10. Signal forwarding: shell parent không tự dừng mọi child

Một script có thể tạo child chạy nền:

~~~bash
(sleep 10; exit 0) &
child_pid=$!

printf 'Started child %s\n' "$child_pid"
~~~

Nếu parent nhận `SIGTERM` và handler của parent gọi `exit`, điều đó **không tự bảo đảm** child cũng bị kết thúc. Parent và child có thể có signal disposition, process group và vòng đời khác nhau.

Do đó cần xác định policy:

| Vấn đề | Câu hỏi |
| --- | --- |
| Ownership | PID đó có được chính script tạo và vẫn là child cần quản lý? |
| Delivery | Gửi signal tới **child**, process group hay supervisor? |
| Grace period | Cho child bao nhiêu thời gian để hoàn tất? |
| Escalation | Khi hết hạn, ai có quyền yêu cầu dừng cưỡng bức? |
| Reaping | Coordinator có chờ và thu trạng thái child cuối cùng không? |
| Output | File/DB/queue có còn trạng thái partial không? |
| Reporting | Có đánh dấu cancelled/timed out khác failed thông thường không? |

Một mẫu khái niệm:

~~~text
TERM tới coordinator
    |
    v
Dừng nhận công việc mới
    |
    v
Yêu cầu child thuộc quyền quản lý dừng mềm
    |
    v
Chờ trong thời hạn đã định
    |
    +-- Child thoát --> thu status, dọn tài nguyên
    |
    +-- Chưa thoát ---> supervisor quyết định escalation
    |
    v
Báo cancelled / timeout / completed theo dữ liệu thật
~~~

**Không** dùng `pkill -f` theo tên command chung hoặc một pipeline `ps | grep | kill` để dọn tùy tiện: nó có thể nhắm các tiến trình khác, PID bị tái sử dụng hoặc dữ liệu tên command gây khớp sai.

### 10.1. Child có thể còn cháu (grandchild)

Nếu child tự tạo tiến trình cháu, gửi `SIGTERM` chỉ tới PID của child không bảo đảm tất cả grandchildren bị dừng. Với công việc gồm cây tiến trình, cần thiết kế process group/session, cgroup/job object hoặc supervisor tùy OS. Quản lý **một PID** không đồng nghĩa quản lý **một cây tiến trình**.

### 10.2. SIGTERM không bắt buộc process phải tuân thủ ngay

Một chương trình có thể trap/ignore `SIGTERM` hoặc đang bị chặn. Vì thế lời gọi gửi TERM thành công thường chỉ xác nhận yêu cầu **được chấp nhận**, không phải callback cleanup đã chạy xong. Supervisor cần quan sát trạng thái và timeout, thay vì ghi “stopped” ngay sau khi gửi.

## 11. Bash: dọn dẹp mà không làm mất exit status gốc

Một script có thể thất bại vì bước chính trả status `4`, sau đó cleanup xóa file tạm và trả `0`. Nếu tổ chức sai, lệnh cleanup hoặc log có thể **che lỗi gốc**.

Một mẫu Bash có thể đọc rõ:

~~~bash
#!/usr/bin/env bash

temp_file=''

cleanup_on_exit() {
    local original_status=$1

    # Ngăn đăng ký EXIT này gọi lại khi exit bên trong handler.
    trap - EXIT

    if [[ -n "$temp_file" ]]; then
        if rm -f -- "$temp_file"; then
            :
        else
            printf 'Warning: temp cleanup failed\n' >&2
        fi
    fi

    exit "$original_status"
}

trap 'cleanup_on_exit "$?"' EXIT

if temp_file=$(mktemp); then
    :
else
    printf 'Cannot create temporary file\n' >&2
    exit 4
fi

printf 'Preview-only data\n' > "$temp_file" || exit 4

# Không chạm file của người dùng, chỉ tạo và dọn file tạm.
printf 'Temporary file created for this run\n' >&2
~~~

Ưu điểm:

- `temp_file` chỉ được gán sau khi `mktemp` thành công.
- `cleanup_on_exit` nhận **status ngay tại thời điểm Bash kích hoạt EXIT trap**.
- `trap - EXIT` loại bỏ trap EXIT trước khi gọi `exit` trong handler.
- Chỉ dọn pathname của file tạm **do chính script tạo**.
- Việc cleanup thất bại tạo warning, nhưng status ban đầu được giữ theo hợp đồng ví dụ.
- Không dùng `rm -rf` trên root dữ liệu hoặc glob không kiểm soát.

**Cảnh báo:** ngay cả file tạm được tạo an toàn vẫn có thể bị tác động bởi chính sách quyền/symlink và môi trường chia sẻ. `mktemp` có khác biệt giữa triển khai, và thời điểm file được tạo không tự xác nhận mọi bước I/O sau đó thành công.

### 11.1. Có nên dùng EXIT trap thay vì gọi cleanup thủ công?

Ưu điểm của `EXIT` là tập trung dọn dẹp cho nhiều đường thoát bình thường. Nhược điểm là handler có **side effect ngầm** và có thể khó suy nếu library thay trap, function được source hoặc shell chạy subshell.

Ở script nhỏ, cleanup tường minh cuối `main` có thể dễ đọc hơn; ở script dài có nhiều nhánh exit, `EXIT` trap thường hữu ích. Điều quan trọng là **không sử dụng trap như bảo đảm rollback tuyệt đối**.

### 11.2. Cleanup có thể tạo lỗi mới

Nếu dọn tệp tạm thất bại, bạn phải quyết định mức độ nghiêm trọng. Trong hệ thống bảo mật, không xóa được một file chứa secret có thể là sự cố cần **đánh dấu thất bại**, không chỉ warning. Khi đó nên ghi trạng thái cleanup thất bại vào kết quả tổng hợp theo contract, không âm thầm thay status gốc mà không có dấu vết.

## 12. Tránh dùng trap như một transaction

Ví dụ phản diện:

~~~bash
# KHÔNG DÙNG với file dữ liệu thật:
# cp -- important.db important.db.bak
# trap 'mv -- important.db.bak important.db' EXIT
# update_database
~~~

Vấn đề:

- Nếu process bị `SIGKILL`, trap không chạy.
- Nếu process bị dừng bằng `SIGSTOP`, trap chưa thể chạy.
- Nếu power loss hoặc filesystem hỏng, trap cũng không chạy.
- Lệnh backup/move có thể bị lỗi hoặc không còn giữ dữ liệu mong đợi.
- Một child hoặc hệ thống ngoài có thể đã ghi dữ liệu ngoài phạm vi của trap.
- Nhiều writer đồng thời có thể phá giả định rollback chỉ bằng một phép move.

Với dữ liệu có giá trị, cần giao dịch, backup/restore có kiểm chứng, atomic rename khi phù hợp, file lock đúng và cơ chế **recovery sau restart**. Shell trap chỉ là một phần của giải pháp quản lý vòng đời.

### 12.1. Mẫu staging/commit khái niệm

~~~text
Tạo vùng staging riêng, quyền hạn chế
             |
             v
Ghi output vào staging
             |
             v
Kiểm tra exit code, checksum/schema
             |
       +-----+------+
       |            |
     Lỗi          Đạt
       |            |
       v            v
   Báo failed   Commit/rename có kiểm soát
       |            |
       +-----+------+
             |
             v
    Cleanup staging dư thừa
~~~

Nếu bị SIGKILL trước cleanup, staging có thể còn tồn tại. Vì thế có thể thiết kế một **quy trình quét và dọn staging cũ khi startup** với nguyên tắc xác minh ownership, tên, version, TTL và lock để tránh xóa dữ liệu của phiên vẫn đang hoạt động.

## 13. SIGPIPE: kết thúc pipeline không luôn là lỗi nghiệp vụ

`SIGPIPE` thường liên quan đến việc một process ghi vào pipe mà **không còn phía đọc**.

Ví dụ phổ biến:

~~~bash
# Truy vấn giới hạn output; "head" có thể đóng pipe sớm.
# Producer trong thực tế có thể nhận SIGPIPE.
seq 1 100000 | head -n 1
~~~

Nếu `head` đọc một dòng rồi đóng pipe, `seq` có thể tiếp tục ghi và gặp pipe đã đóng. Tùy implementation/timing, producer có thể nhận SIGPIPE hoặc lỗi ghi. Với Bash:

~~~bash
set -o pipefail

seq 1 100000 | head -n 1
status=$?

printf 'Pipeline status=%s\n' "$status"
~~~

Có thể thấy nonzero pipeline status dù yêu cầu “chỉ cần dòng đầu tiên” đã được đáp ứng. Nếu đó là thiết kế chủ ý, hãy đánh giá trạng thái theo contract chứ không mặc định mọi `SIGPIPE` đều là lỗi phá hỏng dữ liệu.

**Không** giải quyết bằng cách bỏ `pipefail` khỏi mọi script. Nếu pipeline phải tạo đủ output để downstream xử lý, SIGPIPE thực sự có thể cho biết dữ liệu không hoàn chỉnh.

### 13.1. SIGPIPE và trap không bảo đảm xử lý được mọi ghi lỗi

Một số chương trình xử lý SIGPIPE theo default, số khác bỏ qua để nhận lỗi ghi như `EPIPE`. Bash builtin `printf`, external tool và thư viện C/Python có thể biểu hiện khác nhau. Đừng coi trap `PIPE` của shell là một cách bắt mọi lỗi ghi của **các process con riêng biệt**.

## 14. Subshell, pipeline và command substitution có trap riêng

Bash có các ngữ cảnh thực thi khác nhau:

~~~bash
# Nhóm trong subshell.
(
    printf 'Running inside subshell\n'
)

# Command substitution dùng subshell execution environment.
value=$(printf 'hello')

# Pipeline có thể chạy các thành phần trong process/subshell riêng.
printf 'data\n' | cat
~~~

Các trap đã được đăng ký trong shell cha **không phải lúc nào cũng được giữ nguyên và thực thi trong subshell**. Theo ngữ nghĩa Bash/POSIX, nhiều trap đã bắt nhưng không bị bỏ qua được reset về disposition ban đầu trong môi trường subshell; Bash có ngoại lệ/biến thể theo ngữ cảnh và phiên bản.

Điều đó có nghĩa:

- Một trap `EXIT` ở parent không tự trở thành cleanup cho mọi child.
- Một process trong pipeline có thể nhận tín hiệu trực tiếp mà parent trap không thấy.
- Nếu từng worker cần tự dọn file của nó, worker phải có **cleanup riêng** hoặc giao thức sở hữu tài nguyên rõ.
- Các biến parent và child có thể tách biệt; child thay biến `done=true` không tự làm parent thấy.

### 14.1. Không tin vào việc thay đổi biến từ pipeline child

~~~bash
found=false

printf 'item\n' | while IFS= read -r line; do
    found=true
done

printf 'found=%s\n' "$found"
~~~

Trong Bash thông thường, vòng `while` bên phải pipeline có thể chạy trong subshell nên `found` của parent vẫn là `false`. Bash có `lastpipe` làm thay đổi một số trường hợp, nhưng không nên dựa vào trạng thái mặc định đó khi viết code cần portable.

Nếu parent cần biết kết quả worker, dùng exit code, output pipe/file hoặc cơ chế IPC; đừng coi biến trong subshell như shared memory.

## 15. EXIT, ERR, DEBUG và RETURN không phải đều là signal

Bash hỗ trợ nhiều tên trap đặc biệt:

| Tên | Loại | Ý nghĩa thực hành |
| --- | --- | --- |
| `EXIT` / `0` | Pseudo-event | Shell sắp rời phạm vi phù hợp; thường dùng cleanup |
| `ERR` | Bash trap condition | Liên quan command thất bại, có các ngoại lệ điều kiện giống `errexit` |
| `DEBUG` | Bash trap condition | Liên quan trước khi thực thi simple command theo quy tắc |
| `RETURN` | Bash trap condition | Liên quan khi function hoặc sourced file return |
| `INT`, `TERM`, `HUP` | Signal | Tín hiệu hệ điều hành tương ứng |

`ERR` không phải signal POSIX thật và không được `sh` tối thiểu bảo đảm. `DEBUG` và `RETURN` cũng là Bash-specific. Khi chuyển script giữa Bash và POSIX `sh`, phải giữ rõ ranh giới tính di động.

### 15.1. ERR trap không tự thay thế kiểm tra lỗi

~~~bash
trap 'printf "Command failed\n" >&2' ERR

# ERR trap không nhất thiết chạy ở mọi vị trí sử dụng nonzero status:
if grep -q 'missing' './optional.txt'; then
    printf 'Found\n'
else
    printf 'Not found or grep failed; inspect status\n'
fi
~~~

Những điều kiện `if`, các nhánh `&&`/`||`, phép phủ định `!`, pipeline và function gọi từ điều kiện có quy tắc riêng cho `ERR` và `set -e`. Vì thế không dùng một trap ERR toàn cục để kết luận mọi tác vụ đã được kiểm tra đầy đủ.

### 15.2. Không sử dụng DEBUG trap như công cụ bảo vệ an toàn

`DEBUG` trap có thể làm chậm script, gây side effect mới và đưa dữ liệu nhạy cảm vào log. Nó không phải cơ chế sandbox hoặc permission boundary; chức năng của nó là chẩn đoán/hook theo runtime Bash.
## 16. POSIX sh: trap với cú pháp di động

Một script chạy bằng `#!/bin/sh` nên dùng subset POSIX, không dựa vào mọi extension của Bash:

~~~sh
#!/bin/sh

cleanup() {
    printf 'Cleaning owned resources\n' >&2
}

on_stop() {
    printf 'Stop requested\n' >&2
    exit 1
}

trap 'cleanup' 0
trap 'on_stop' INT TERM

printf 'POSIX sh task\n'
~~~

`trap ... 0` là cách thể hiện xử lý khi shell exit trong POSIX `sh`. Các tên signal có thể dùng theo cú pháp được shell hỗ trợ, nhưng hành vi thực tế vẫn phụ thuộc OS và hoàn cảnh.

| Tính năng | Bash | POSIX `sh` truyền thống |
| --- | --- | --- |
| `trap '...' EXIT` | Có | `0` là cách ghi rõ tính di động |
| `trap -p` | Có | Không dùng để giả định cú pháp portable |
| `trap ... ERR/DEBUG/RETURN` | Bash có | Không được POSIX bảo đảm |
| `[[ ... ]]`, mảng `array=(...)` | Bash có | Không bảo đảm |
| `wait -n` | Bash extension | Không bảo đảm |
| `pipefail` | Bash có | Không giả định mọi `sh` có |

### 16.1. Action được mở rộng khi nào?

~~~sh
label='before'
trap 'printf "label=%s\n" "$label"' TERM
label='after'
~~~

Với action đặt trong **single quote**, phần tham chiếu `$label` không bị mở rộng khi đăng ký mà được đánh giá khi trap chạy, nên có thể thấy giá trị `after`. Nếu lồng double quote không cẩn thận, biến có thể bị nội suy ngay tại thời điểm đăng ký.

Action trong trap là **shell code**, không phải một file cấu hình hay callback an toàn để ghép input người dùng. Tránh `eval` và xây action từ dữ liệu không tin cậy.

### 16.2. Ignore khác reset

~~~sh
trap '' INT
trap - INT
~~~

Action rỗng thường yêu cầu **ignore**; `-` yêu cầu reset theo quy tắc shell. Trong non-interactive shell, một tín hiệu vốn đã bị ignore khi shell bắt đầu có thể không được thay đổi disposition như ý định, tùy quy tắc POSIX. Không coi reset là cách “bắt lại mọi tín hiệu”.

`SIGKILL` và `SIGSTOP` không thể catch, ignore hay block với bất kỳ `trap` shell nào.

## 17. SIGCHLD không phải hàng đợi kết quả job

`SIGCHLD` thường cho biết trạng thái child thay đổi. Ở mức lập trình OS, code có thể phối hợp với `waitpid` để biết child đã kết thúc hay chưa. Nhưng với Bash, tự viết trap `CHLD` rồi dùng nó làm bộ quản lý job hoàn chỉnh rất dễ gặp race.

~~~bash
# Chỉ minh họa cơ chế đăng ký:
trap 'printf "Child state changed\n" >&2' CHLD
~~~

Các giới hạn:

- Một tín hiệu có thể liên quan **nhiều** thay đổi child; không tương ứng một-một với task.
- Tín hiệu thường có thể bị **gộp** khi pending; nó không phải queue lưu mọi event.
- Child có thể stop/continue, không nhất thiết exit.
- Bash đã quản lý bảng job và `wait`; gọi `wait` từ handler có thể cạnh tranh với main.
- Handler in ra stdout có thể phá format JSON/CSV.
- ID/PID cần được gắn với task và lưu theo hợp đồng, không suy từ số tín hiệu nhận được.

Khi chỉ có vài child, lưu `$!` và `wait "$pid"` **một lần cho mỗi child** là phương pháp dễ kiểm tra. Với số lượng lớn, dùng event loop/supervisor có hợp đồng trạng thái và retry rõ.

### 17.1. Zombie không giải quyết bằng SIGKILL

Child đã kết thúc có thể còn một entry **zombie** cho đến khi parent thu status. Zombie **không còn thực thi user code**; gửi SIGKILL thêm lần nữa không giúp cleanup. Parent/supervisor phải `wait` hoặc reap child đúng cơ chế.

## 18. Bash trap khác asynchronous signal handler của C

Ở cấp hệ điều hành và chương trình C/POSIX, signal handler chạy trong ngữ cảnh bất đồng bộ chịu giới hạn về các hàm **async-signal-safe**; gọi allocator/lock/logging phức tạp có thể gây deadlock hoặc hành vi không xác định nếu không tuân thủ API.

Bash `trap` không phải trực tiếp một handler C chạy bất cứ lúc nào trong luồng máy. Bash thường ghi nhận tín hiệu rồi chạy trap action ở điểm thích hợp trong chính shell. Vì vậy handler Bash có thể gọi function/command, nhưng **không có nghĩa mọi cleanup dài hoặc chặn I/O đều phù hợp**.

Thiết kế handler thực dụng:

1. Giữ action ngắn và xác định rõ hành vi cần thiết.
2. Nếu có thể, ghi nhận yêu cầu shutdown rồi quay về luồng điều phối.
3. Không để handler chờ vô hạn hoặc gọi network không đáng tin.
4. Cleanup nên **idempotent**, không gây hại khi được yêu cầu lặp.
5. Giữ mã thoát gốc và báo cleanup failure riêng.
6. Tránh log secret, không phát diagnostic vào Success.
7. Không nhầm signal handler với transaction/rollback.

### 18.1. Giảm tác động của nhiều yêu cầu dừng

~~~bash
shutdown_started=false

on_term() {
    if [[ "$shutdown_started" == true ]]; then
        return
    fi

    shutdown_started=true
    printf 'Shutdown requested\n' >&2
    exit 143
}

trap on_term TERM
~~~

Flag này chỉ hạn chế xử lý lặp ở **một shell**, không phải lock liên tiến trình. Với worker pool và dữ liệu có side effect, cần supervisor và giao thức dữ liệu riêng.
## 19. PowerShell trap là xử lý lỗi, không phải signal trap POSIX

PowerShell có từ khóa `trap`, nhưng nó xử lý **terminating errors trong PowerShell**, không phải cơ chế cài POSIX signal handler như Bash:

~~~powershell
trap {
    Write-Warning "PowerShell error: $($_.Exception.Message)"
    break
}

throw 'Sample exception'
~~~

Đoạn code này **không bắt được SIGKILL** và không tương đương với `trap ... TERM` hay `trap ... EXIT` của Bash.

Trong PowerShell, cleanup tài nguyên thường dùng `try/catch/finally`:

~~~powershell
$stream = $null

try {
    # Thao tác chỉ đọc.
    $stream = [System.IO.File]::OpenRead('./sample.bin')
    Write-Output 'Opened a stream'
}
catch {
    Write-Error "Cannot open input: $($_.Exception.Message)" `
        -ErrorAction Continue
    throw
}
finally {
    if ($null -ne $stream) {
        $stream.Dispose()
    }
}
~~~

`finally` hỗ trợ dọn handle khi control flow rời `try/catch` theo quy tắc PowerShell/.NET. Nó **không bảo đảm chạy** nếu process bị terminate cưỡng bức, PowerShell host crash, OS tắt đột ngột hoặc interrupt không thực hiện unwind bình thường.

### 19.1. Windows và Linux/macOS khác nhau

- Trên Windows, Ctrl+C thường gắn với **console control event** và host PowerShell, không phải một ánh xạ POSIX SIGINT một-một.
- Trên Linux/macOS, `pwsh` chạy trên OS hỗ trợ signals, nhưng PowerShell/.NET xử lý chúng theo runtime/host, không phải Bash trap.
- `Stop-Process -Force` hoặc Windows termination API có thể dừng mà không cho code `finally` chạy.
- `Stop-Job` quản lý PowerShell job, khác trực tiếp gửi signal tới PID của native process.
- Một Windows service có giao thức Stop riêng, không tương đương mọi quy tắc của SIGTERM.

Đừng dịch máy móc `trap cleanup TERM` sang một PowerShell `trap` rồi nghĩ đã có graceful shutdown đa nền tảng.

### 19.2. Console.CancelKeyPress không phải bảo đảm tuyệt đối

.NET cung cấp sự kiện như `Console.CancelKeyPress` cho những ứng dụng console phù hợp; hiệu lực còn tùy host, OS và vòng đời process. Handler này không thể cứu process sau `SIGKILL`, không tự chạy khi mất điện và không thay thế transaction/recovery.

## 20. Kết thúc cưỡng bức trên Windows cũng có giới hạn cleanup

Windows sử dụng các cơ chế như console control events, close window, Service Control Manager, Job Objects và API terminate process. Chúng không ánh xạ một-một tới các POSIX signals.

Một service có thể nhận yêu cầu Stop theo giao thức và xử lý shutdown mềm. Nhưng process bị terminate cưỡng bức có thể không có cơ hội gọi code cleanup hoặc ghi status cuối cùng.

Quan sát process biến mất khỏi Task Manager **không chứng minh**:

- Child process đã dừng.
- File tạm hoặc lock đã được giải phóng hoàn chỉnh.
- Transaction đã rollback.
- File output đã ghi đủ và đúng schema.
- PowerShell job đã được `Receive-Job` thu dữ liệu.
- Nguồn lỗi hay mã thoát đã được ghi lại.

Nếu cần độ tin cậy cao, supervisor phải lưu trạng thái và có cơ chế xác minh dữ liệu sau restart.

## 21. Những hoàn cảnh cleanup không được bảo đảm

| Hoàn cảnh | Khả năng chạy handler/trap | Cách thiết kế phù hợp |
| --- | --- | --- |
| Bash `exit 0` bình thường | `EXIT` thường chạy | Kiểm tra cleanup và output |
| Bash `exit N` do lỗi | `EXIT` thường chạy | Giữ mã lỗi gốc |
| Nhận SIGTERM với trap hợp lệ | Có thể chạy khi shell xử lý | Forward tới child và thu trạng thái |
| Ctrl+C từ terminal | Tùy foreground group/job control | Không cam kết trap chạy tức thì |
| SIGKILL | **Không** | Recovery bên ngoài process |
| SIGSTOP | **Không khi bị stop** | Process chưa có exit code cuối |
| Host mất nguồn, OS shutdown bất ngờ | **Không được bảo đảm** | Recovery sau restart |
| Process crash nghiêm trọng | Không được bảo đảm | Supervisor và output validation |
| Bash đang chờ external command | Trap có thể trì hoãn | Có deadline/supervisor |
| Parent chết nhưng child còn chạy | Parent không thể cleanup tiếp | Quản lý process tree |
| Permission/I/O error | Cleanup có thể chạy nhưng vẫn lỗi | Báo CleanupFailed/RecoveryNeeded |

Bảng này mô tả **khả năng**, không phải bảo đảm cho mọi shell/OS. Để cleanup thật sự hoàn tất, process còn phải thực thi, hành động được chạy, tài nguyên còn có thể truy cập và lệnh dọn phải thành công.

### 21.1. Graceful shutdown là một giao thức nhiều bước

~~~text
Request shutdown
       |
       v
Stop accepting new work
       |
       v
Tell owned workers to stop safely
       |
       v
Wait with bounded deadline
       |
       +-- Workers exited -> inspect statuses/results
       |
       +-- Deadline exceeded -> supervisor may escalate
       |
       v
Release owned resources
       |
       v
Record final state
       |
       v
Recover incomplete staging on restart if needed
~~~

Một Bash trap có thể tham gia ở bước nhận shutdown, nhưng không thay thế **supervisor, transaction và recovery**.

## 22. Trạng thái “không biết” cũng là một kết quả hợp lệ

Một workflow có thể có các trạng thái khác nhau:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `Running` | Công việc chưa hoàn tất |
| `ShutdownRequested` | Đã nhận yêu cầu dừng mềm |
| `Stopping` | Đang chờ worker và cleanup |
| `Cancelled` | Đã xác nhận dừng theo hợp đồng |
| `Completed` | Đã hoàn tất xử lý |
| `Failed` | Có lỗi đã được xác định |
| `Unknown` | Mất khả năng theo dõi trạng thái cuối |
| `RecoveryNeeded` | Cần kiểm tra output/staging sau sự cố |

Nếu process bị SIGKILL giữa lúc ghi file, **không thể tự ghi trạng thái “cleanup thành công” từ process đó**. Sau restart, hệ thống có thể chỉ biết trạng thái `Unknown` cho đến khi có quy trình kiểm tra xác định.

Một exit code kiểu 128 + số signal trong Bash cũng **không kể hết câu chuyện**: process có thể tự exit cùng con số, timeout wrapper có thể thay status, parent có thể không còn chờ được child, và exit 0 vẫn có thể đi cùng output không hợp lệ.

**Nguyên tắc:** lưu riêng trạng thái tiến trình, nguồn tạo status, kết quả cleanup và kết quả nghiệp vụ.
## 23. Quy trình shutdown cho script có child process

Một script sở hữu nhiều child cần hợp đồng shutdown:

1. **Lưu PID** ngay sau khi tự khởi chạy child; không đoán PID bằng tên process.
2. Khi có yêu cầu stop, **ngừng nhận việc mới**.
3. Yêu cầu các child đang thuộc quyền quản lý dừng mềm.
4. **Chờ có hạn định** và thu exit status của từng child nếu có thể.
5. Kiểm tra file/transaction được ghi dở; không coi dữ liệu từng phần là hoàn chỉnh.
6. Dọn đúng tài nguyên của run và ghi nhận lỗi cleanup riêng.
7. Trả trạng thái Cancelled/Failed/TimedOut/Unknown theo hợp đồng.
8. Có **recovery bên ngoài process** khi trap không thể chạy.

### 23.1. PID của một child không đại diện cả process tree

~~~bash
(sleep 3; exit 0) &
child_pid=$!
printf 'Started child %s\n' "$child_pid"
~~~

`$!` lưu định danh child/job nền của Bash, nhưng child có thể tạo thêm process cháu. Gửi tín hiệu cho `"$child_pid"` không tự buộc tất cả grandchildren dừng.

Tránh dựng lệnh `kill` từ PID đọc trong file log cũ hoặc pattern tên command; PID có thể bị tái sử dụng. Tránh PID âm để gửi tín hiệu tới process group khi chưa xác minh **toàn bộ thành viên group và quyền sở hữu**.

### 23.2. Supervisor kiểm soát grace period

Một service manager, scheduler hoặc CI runner có thể yêu cầu dừng mềm, chờ một thời hạn rồi **escalate** sang kết thúc cưỡng bức. Sau thời hạn đó, handler của process bị kill không còn cơ hội sửa output.

Vì vậy script cần xử lý shutdown trong khoảng thời gian hữu hạn và có kế hoạch recovery khi grace period không đủ. “Đã đăng ký trap TERM” không đồng nghĩa đảm bảo transaction hoàn tất.

## 24. Ví dụ Bash: cleanup chỉ dọn tài nguyên do script tạo

Mẫu sau tạo file tạm và một child mô phỏng. Child chỉ ghi vào file tạm, không sửa nguồn dữ liệu người dùng.

~~~bash
#!/usr/bin/env bash
set -u

temp_file=''
child_pid=''

cleanup_on_exit() {
    local original_status=$1

    # Ngăn handler chạy lại khi cleanup đang diễn ra.
    trap - EXIT INT TERM

    if [[ -n "$child_pid" ]]; then
        if kill -0 "$child_pid" 2>/dev/null; then
            kill -TERM "$child_pid" 2>/dev/null || :
        fi

        # Thu trạng thái nếu shell còn chờ được child.
        wait "$child_pid" 2>/dev/null || :
    fi

    if [[ -n "$temp_file" ]]; then
        if rm -f -- "$temp_file"; then
            :
        else
            printf 'Warning: cleanup failed\n' >&2
        fi
    fi

    exit "$original_status"
}

trap 'cleanup_on_exit "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if temp_file=$(mktemp); then
    :
else
    printf 'Cannot create temp file\n' >&2
    exit 4
fi

(
    sleep 2
    printf 'sample record\n'
    exit 0
) > "$temp_file" &
child_pid=$!

if wait "$child_pid"; then
    child_status=0
else
    child_status=$?
fi

# Child đã được chờ, không gửi tín hiệu lần nữa.
child_pid=''

if (( child_status != 0 )); then
    printf 'Worker status=%s\n' "$child_status" >&2
    exit 4
fi

if cat -- "$temp_file"; then
    :
else
    printf 'Cannot read completed output\n' >&2
    exit 4
fi

exit 0
~~~

Trong đường chạy bình thường, worker exit 0, parent mới đọc output, rồi EXIT trap dọn file tạm và giữ nguyên status.

Nếu có signal được xử lý, handler chuyển sang `exit 130`/`exit 143`, sau đó EXIT trap cố dừng/chờ child còn sống và xóa file tạm.

**Những giới hạn không thể bỏ qua:**

- SIGKILL, SIGSTOP hoặc power loss không cho phép trap bảo đảm chạy.
- `kill -0` chỉ quan sát sự tồn tại/quyền, không xóa hết race PID hoặc process group.
- Child có thể không phản hồi SIGTERM; `wait` trong cleanup có thể **chờ vô hạn**. Production cần timeout/supervisor rõ ràng.
- Process cháu có thể còn chạy dù parent đã dừng.
- Cleanup có thể bị lỗi quyền/I/O; warning không đồng nghĩa đã xóa file.
- Mã `130/143` chỉ là quy ước thường gặp, không chứng minh tín hiệu OS thật sự đã kết thúc process.

### 24.1. Không dùng rm -rf trên root dữ liệu

~~~bash
# KHÔNG dùng làm cleanup nếu chưa có ownership rõ:
# rm -rf -- "$ROOT"/*
~~~

`ROOT` có thể là dữ liệu thật, trỏ nhầm nơi hoặc bị thay đổi. Chỉ dọn file tạm/lock/handle do **chính run tạo và sở hữu**. Nếu sử dụng temp directory, kiểm tra ownership và phạm vi trước khi dọn, không tùy tiện xóa theo glob.
## 25. Recovery khi trap không thể chạy

Một hệ thống chỉ dựa vào `EXIT`/`TERM` trap sẽ không xử lý đầy đủ SIGKILL, power loss hoặc host crash. Cơ chế phục hồi ngoài process có thể gồm:

1. Cấp một **staging directory riêng** cho từng run, với ID không trùng và quyền hạn chế.
2. Lưu manifest mô tả run ID, owner, version, trạng thái `in_progress`/`committed`.
3. Ghi output vào staging rồi **kiểm tra schema/checksum** trước khi công bố.
4. Khi khởi động lại, xác minh run đã ngừng theo **supervisor**, không chỉ theo timestamp file.
5. Chỉ dọn staging có owner, phạm vi, symlink và lock được xác minh.
6. Ghi riêng status của recovery, kể cả `RecoveryNeeded` khi không thể kết luận.

### 25.1. Tệp cũ chưa chắc được phép xóa

Một file tạm đã lâu không sửa có thể vẫn thuộc task dài, child bị stop hoặc process đang chờ I/O. Không dùng duy nhất `find -mtime +N -delete` ở vùng chia sẻ. Cần kết hợp run identity, trạng thái supervisor, quyền sở hữu và TTL theo policy.

### 25.2. Retry cần idempotency

Nếu một yêu cầu đã gửi tới hệ thống ngoài trước lúc process bị kill, chạy lại có thể tạo giao dịch trùng. Dùng run ID/idempotency key, transactional commit hoặc quy tắc đối soát phù hợp, không kỳ vọng trap sẽ hoàn tác request đã gửi.

## 26. Không thể bắt khác với không xử lý kịp

| Tình huống | Ví dụ | Phân tích |
| --- | --- | --- |
| OS không cho catch | SIGKILL, SIGSTOP | Không có handler cho tín hiệu đó |
| Trap bị trì hoãn | TERM tới Bash đang chờ foreground command | Handler có thể chạy muộn |
| Signal đã ignore | INT bị shell đặt ignore | Không có callback như kỳ vọng |
| Trap chạy, cleanup thất bại | `rm` bị từ chối quyền | Attempted ≠ Completed |
| Parent exit, child còn chạy | Không forward TERM hoặc có grandchildren | Process tree cần supervisor |
| Dữ liệu bị ghi dở | Worker ngừng giữa lúc ghi file | Recovery/transaction |
| Không thể chạy user code | Mất nguồn, host crash | Cleanup ngoài process |

Khi điều tra, phải xác định hiện tượng nào thật sự xảy ra, không gộp tất cả dưới tên “trap không hoạt động”.

### 26.1. Bốn lớp bảo vệ

~~~text
Handler/trap -> graceful shutdown -> supervisor -> recovery
       |                 |               |            |
    phản ứng          xử lý worker     deadline     xác minh sau
    nếu còn chạy      và tài nguyên    và status    sự cố
~~~

Mỗi lớp giải quyết một nhóm rủi ro khác nhau.

## 27. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `trap ... KILL` không chạy | SIGKILL không catch được | Recovery ngoài process |
| `trap ... STOP` không chạy | SIGSTOP không catch được | Không cam kết cleanup khi stop |
| Ctrl+C không gọi handler | Foreground group/job control | Xác định process nhận SIGINT |
| TERM trap chạy muộn | Bash chờ command foreground | Grace period và supervisor |
| `wait` trả lớn hơn 128 nhưng child còn sống | Wait có thể bị ngắt bởi signal | Chờ/giám sát child đúng cách |
| Cleanup báo xong nhưng file vẫn còn | Lỗi quyền, I/O hoặc handler bị gián đoạn | Kiểm tra status dọn thật |
| Child còn sống sau parent exit | Không forward, có grandchildren | Quản lý cả process tree |
| `ERR` trap không chạy trong `if` | Ngữ cảnh loại trừ của ERR/errexit | Kiểm tra status tường minh |
| Trạng thái pipeline sai khi dùng `head` | Producer có thể gặp SIGPIPE | Hiểu hợp đồng nonzero |
| Có zombie sau child exit | Parent chưa reap | `wait`/supervisor |
| Trap ở parent không có trong subshell | Scope và signal disposition khác | Cleanup riêng cho worker |
| File temp còn sau power loss | Không chạy được handler | Recovery theo run metadata |
| PowerShell `trap` không bắt TERM | Đây là exception handler | Host/runtime shutdown API |
| PowerShell `finally` không chạy sau kill | Process không unwind bình thường | Supervisor/recovery |

### 27.1. Lệnh quan sát an toàn

Trong Bash:

~~~bash
printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Shell PID: %s\n' "$$"
printf 'Working directory: %s\n' "$PWD"

# Hiển thị trap và tên tín hiệu, không gửi tín hiệu.
trap -p
kill -l
~~~

Trong POSIX `sh`, `trap -p` không phải cú pháp cần được bảo đảm như Bash; dùng chức năng quan sát được shell đích hỗ trợ.

Trong PowerShell:

~~~powershell
$PSVersionTable.PSVersion
Get-Location
Get-Process -Id $PID | Select-Object Id, ProcessName
~~~

Các ví dụ chỉ đọc metadata. Không bật tracing dài hoặc log toàn bộ environment trong môi trường có secret/token.
## 28. Bài tập tự luyện

### Bài tập A — Tín hiệu không thể bắt

**Câu hỏi:** Tín hiệu POSIX nào không thể catch, ignore hoặc block?

**Đáp án:** `SIGKILL` và `SIGSTOP`. Đây là giới hạn của hệ điều hành, không phải thiếu cú pháp Bash. Handler của process không được thực thi cho hai tín hiệu này.

### Bài tập B — STOP có phải exit?

Một process bị `SIGSTOP` khi đang tạo file. Có thể coi nó đã hoàn tất không?

**Đáp án:** Không. Nó bị dừng thực thi, chưa có exit code cuối. Khi tiếp tục bằng SIGCONT, nó có thể chạy tiếp theo những điều kiện phù hợp.

### Bài tập C — Ctrl+C được gửi tới đâu?

Tại sao Ctrl+C trong Bash tương tác có thể làm foreground command dừng mà Bash trap INT không chạy như bạn tưởng?

**Định hướng:** Terminal thường gửi SIGINT tới foreground process group. Job control có thể đặt foreground job vào process group riêng; Bash còn có quy tắc xử lý khi đang chờ command.

### Bài tập D — EXIT không phải tín hiệu

~~~bash
trap 'printf "Exiting\n"' EXIT
~~~

**Câu hỏi:** Đoạn code trên có thể chạy khi process bị SIGKILL không?

**Đáp án:** Không. EXIT là pseudo-event của shell, không phải signal POSIX; SIGKILL không cho process chạy handler.

### Bài tập E — Không làm mất status

Script trả status `7` trước cleanup; lệnh xóa temp trả `0`. Nếu dùng `$?` sau cleanup làm trạng thái cuối, chuyện gì xảy ra?

**Định hướng:** Lỗi gốc bị che. Chụp status ngay đầu EXIT handler và quyết định cách báo cleanup failure riêng.

### Bài tập F — wait bị ngắt

`wait "$pid"` trả status lớn hơn 128 khi parent nhận TERM. Điều đó có chứng minh child đã thoát không?

**Đáp án:** Không. Wait có thể bị signal có trap làm trở về sớm; parent cần kiểm tra child và tiếp tục shutdown theo policy.

### Bài tập G — Recovery sau mất điện

Tại sao chỉ dùng `trap cleanup EXIT` để xóa staging không đủ, và cần lưu gì cho lần khởi động lại?

**Định hướng:** Power loss không bảo đảm handler chạy. Cần run ID, owner, manifest, trạng thái supervisor, schema/checksum và quy tắc dọn an toàn.

### Bài tập H — SIGPIPE trong pipeline

~~~bash
set -o pipefail
seq 1 100000 | head -n 1
~~~

Vì sao đôi khi pipeline nonzero dù người dùng đã thấy dòng đầu tiên?

**Định hướng:** Consumer có thể đóng pipe sớm, producer có thể nhận SIGPIPE/EPIPE. Xác định contract “chỉ cần một dòng” và trạng thái thích hợp.

### Bài tập I — Subshell cleanup

Worker Bash trong `(...) &` tạo file tạm. Parent có EXIT trap. File tạm của worker chắc chắn được xóa không?

**Đáp án:** Không. Traps và shell scope của parent/child khác nhau; mỗi worker cần ownership và cleanup hoặc protocol chuyển tài nguyên rõ.

### Bài tập J — PID cũ

Một script đọc PID từ log hôm qua rồi gửi TERM. Có rủi ro gì?

**Định hướng:** PID có thể bị tái sử dụng, không còn thuộc run. Phải xác minh ownership, process identity và supervisor state; không gửi tín hiệu dựa trên tên/PID cũ.

### Bài tập K — PowerShell

Vì sao `trap { ... }` trong PowerShell không thay thế được `trap ... TERM` của Bash? `finally` có luôn chạy sau forced termination không?

**Đáp án:** PowerShell trap xử lý lỗi ngôn ngữ, không phải signal handler POSIX. Finally không được bảo đảm khi process bị terminate cưỡng bức.

### Bài tập L — Child và grandchildren

Coordinator gửi TERM tới child PID. Có thể kết luận tất cả process cháu đã dừng không?

**Đáp án:** Không. Một PID không tự đại diện toàn process tree; cần supervisor, process group hoặc protocol quản lý nhiều process.

### Bài tập M — Nhiều mức kết quả

Một service gửi TERM, chờ rồi SIGKILL vì worker không phản hồi. Có nên ghi `Completed` không?

**Định hướng:** Không nếu chưa xác minh dữ liệu. Có thể cần `Unknown`/`RecoveryNeeded` cho đến khi kiểm tra output/transaction.

### Bài tập N — Cleanup nhạy cảm

Một temp file chứa secret không xóa được, nhưng nghiệp vụ chính đã thành công. Có nên chỉ warning và exit 0?

**Định hướng:** Theo policy bảo mật, đây có thể là sự cố nghiêm trọng cần báo trạng thái không đạt và xử lý recovery. Không ghi nội dung secret vào log.

## 29. Kiểm tra kiến thức nhanh

| Nhận định | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “Có EXIT trap thì file tạm luôn được dọn” | Sai | KILL, mất điện, cleanup error |
| “SIGSTOP kết thúc tiến trình” | Sai | Nó suspend, không tạo exit code cuối |
| “SIGTERM có thể được bắt” | Đúng | Nhưng trap có thể bị trì hoãn |
| “Ctrl+C chỉ gửi INT cho Bash” | Sai | Terminal foreground process group |
| “wait bị ngắt nghĩa là child đã exit” | Sai | Cần thu status child thực |
| “SIGCHLD là queue một event cho mỗi child” | Sai | Có thể gộp, không có mapping một-một |
| “ERR là tín hiệu POSIX” | Sai | Điều kiện trap Bash |
| “PowerShell trap bắt SIGKILL” | Sai | PowerShell trap xử lý terminating errors |
| “Cleanup bắt đầu tức cleanup hoàn tất” | Sai | Có thể lỗi hoặc bị ngắt |
| “Graceful shutdown cần recovery” | Đúng | Để xử lý khi handler không chạy hoặc không xong |
## 30. Checklist trước khi đưa cleanup vào script thật

- [ ] Tôi đã xác định signal/điều kiện dừng nào **có thể bắt** và trường hợp nào không?
- [ ] Tôi nhớ rằng **SIGKILL và SIGSTOP không thể catch, ignore hoặc block**?
- [ ] Tôi phân biệt `SIGINT`/`SIGTERM` với `EXIT`/`ERR` của Bash?
- [ ] Tôi biết Ctrl+C thường ảnh hưởng **foreground process group**, không nhất thiết riêng shell?
- [ ] Tôi không cho rằng trap luôn chạy ngay khi Bash đang chờ external command?
- [ ] Khi `wait` bị signal ngắt, tôi không suy child đã exit?
- [ ] Mã thoát gốc được lưu ngay trước cleanup và không bị log/`rm` ghi đè?
- [ ] Cleanup chỉ tác động tới **file/lock/child** do run sở hữu?
- [ ] Tôi có chính sách cho child không phản hồi TERM và thời hạn shutdown?
- [ ] Tôi không gửi tín hiệu tới PID lấy từ log cũ hoặc process group chưa xác minh?
- [ ] Tôi đã xét child có grandchildren và việc hủy process tree?
- [ ] Tôi biết `SIGSTOP` chưa có nghĩa công việc đã hoàn tất?
- [ ] Tôi không dùng `kill -0` như lời khẳng định chắc chắn process còn đúng danh tính?
- [ ] Tôi không coi một `SIGCHLD` là đúng một result record?
- [ ] Tôi không dùng `ERR`/`set -e` như thay thế mọi bước kiểm tra status?
- [ ] Tôi đã xét trap disposition của subshell/pipeline/child?
- [ ] Với PowerShell, tôi không nhầm `trap` lỗi ngôn ngữ với POSIX signal handler?
- [ ] Tôi không hứa rằng `finally` chạy sau mọi forced termination?
- [ ] Tôi phân biệt “cleanup attempted”, “cleanup completed” và “recovery needed”?
- [ ] Các thao tác ghi có staging/validation/commit thay vì chỉ trông chờ trap?
- [ ] Có cơ chế **recovery sau restart** cho SIGKILL, crash và mất nguồn?
- [ ] Tệp tạm có ownership, quyền và TTL theo policy, không bị xóa nhầm?
- [ ] Retry có chiến lược idempotency hoặc giao dịch phù hợp?
- [ ] Coordinator lưu trạng thái workers, nguyên nhân dừng và kết quả nghiệp vụ riêng?
- [ ] Log không vô tình ghi secret, token hoặc dữ liệu cá nhân?
- [ ] Đã thử success, lỗi I/O, TERM/INT trong môi trường riêng, cleanup failure và timeout?
- [ ] Tôi chưa thử KILL/STOP trên tiến trình hệ thống hoặc dữ liệu thật chỉ để chứng minh lý thuyết?

**Kết luận:** `trap` là công cụ hữu ích để Bash/POSIX shell phản ứng với một số tín hiệu và thực hiện cleanup khi chương trình còn có thể chạy. Tuy nhiên, **SIGKILL và SIGSTOP không thể bị bắt, bỏ qua hoặc chặn**; ngoài ra trap có thể bị trì hoãn, child có thể không dừng, cleanup có thể thất bại, và host crash hoặc mất điện không cho user-space code cơ hội hoàn thành. PowerShell cũng không có phép chuyển đổi một-một từ Bash signal trap sang `trap` lỗi ngôn ngữ hay `finally`. Để tự động hóa đáng tin cậy, hãy kết hợp **handler ngắn và rõ nghĩa**, **quản lý process/worker theo ownership**, **deadline và supervisor**, cùng **staging, transaction và recovery sau sự cố**. Thành công chỉ được công bố khi **dữ liệu và trạng thái cuối đã thực sự được xác minh**, không phải chỉ vì script có một dòng cleanup.
