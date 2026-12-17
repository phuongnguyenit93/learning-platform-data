# Foreground, background, jobs, bg, fg và nohup

Khi chạy một lệnh lâu trong terminal, bạn có thể muốn lấy lại dấu nhắc để làm việc khác, tạm dừng tác vụ, đưa nó trở lại tương tác hoặc giảm phụ thuộc vào việc terminal còn mở. Những nhu cầu này liên quan nhưng không giống nhau.

Bài học thuộc phần **Tiến trình**, sử dụng Bash tương tác trên Ubuntu. Trọng tâm là điều khiển các job do chính shell hiện tại quản lý, hiểu luồng vào/ra và sử dụng nohup đúng phạm vi. Các bài thực hành chỉ tạo tác vụ chờ hoặc ghi dữ liệu giả trong thư mục riêng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt foreground, background và trạng thái stopped.
- Sử dụng jobs, bg và fg với đúng job của shell hiện tại.
- Phân biệt jobspec như %1 với PID hệ thống.
- Giải thích Ctrl+C, Ctrl+Z và tình huống job nền đọc terminal bị dừng.
- Chuyển hướng stdin, stdout, stderr cho tác vụ không cần tương tác.
- Sử dụng nohup cùng & mà không nhầm chúng là một cơ chế.
- Theo dõi mã kết thúc của tác vụ con và nhận biết giới hạn khi phiên đăng nhập chấm dứt.

## 1. Ba câu hỏi cần tách riêng

Với một tác vụ, hãy hỏi:

1. Nó đang được terminal cho tương tác ở foreground hay đang ở background?
2. Nó đang tiếp tục thực thi, đang chờ bình thường hay đã bị stopped?
3. Nó phụ thuộc thế nào vào terminal, shell, phiên đăng nhập và cách quản lý tiến trình?

Một tác vụ ở background có thể vẫn chạy, ngủ chờ hoặc bị stopped. Một tác vụ không in gì ra màn hình cũng chưa chắc là background.

Foreground/background không nói lên mức ưu tiên CPU. Đưa một chương trình về background không tự giảm tài nguyên hoặc làm nó chạy chậm hơn theo một chính sách ưu tiên mới.

### 1.1. Foreground

Khi gõ một lệnh thông thường:

~~~bash
sleep 120
~~~

Bash chờ tác vụ ở foreground; bạn chưa có dấu nhắc để nhập lệnh tiếp theo vào shell đó. sleep đang chờ thời gian, không chiếm CPU liên tục, nhưng vẫn là tác vụ foreground trong cách chạy này.

Một job có thể gồm nhiều tiến trình, chẳng hạn một pipeline. Vì vậy, “lệnh đang ở foreground” không luôn có nghĩa chỉ một PID.

### 1.2. Background

Dấu & ở cuối yêu cầu Bash bắt đầu tác vụ bất đồng bộ:

~~~bash
sleep 120 &
~~~

Shell trả lại dấu nhắc mà không chờ tác vụ kết thúc. Ví dụ giả định:

~~~text
[1] 24810
~~~

Số trong ngoặc là số job của shell; số còn lại là PID được Bash báo cho tác vụ nền, trong trường hợp pipeline là tiến trình cuối tương ứng.

Không sử dụng những số minh họa này để điều khiển một máy thật. Luôn lấy số thực từ đầu ra trên máy của bạn.

### 1.3. Stopped khác với tác vụ đang ngủ

Một job stopped đã bị tạm dừng thực thi do cơ chế job control hoặc tín hiệu liên quan. Nó chưa hoàn tất và thường vẫn giữ bộ nhớ, các tệp đang mở cùng tài nguyên đã có.

Ngược lại, trạng thái ngủ chờ trong ps có thể chỉ là tiến trình đang đợi sự kiện bình thường. Ví dụ sleep đang chờ thời gian không phải tự động là job bị stopped.

## 2. Job control gắn với shell và terminal

### 2.1. Kiểm tra môi trường thực hành

~~~bash
printf 'Bash: %s\n' "$BASH_VERSION"
tty
set -o
type jobs bg fg nohup
~~~

Bài cần một Bash tương tác có terminal điều khiển và job control đang bật. Trong kết quả set -o, mục monitor thường là on ở Bash tương tác phù hợp.

Bash chạy script hoặc môi trường không có terminal có thể không bật job control. Khi đó, không nên kỳ vọng Ctrl+Z, bg và fg hoạt động như terminal tương tác. Bài không yêu cầu bật job control trong một tác vụ tự động đang có.

jobs, bg và fg là builtin gắn với trạng thái shell. nohup thường là chương trình ngoài; type giúp nhận biết lệnh thực sự sẽ được gọi trong môi trường hiện tại.

### 2.2. Job number, PID và nhóm tiến trình

| Định danh | Phạm vi | Ví dụ |
|---|---|---|
| Job number | Bảng job của một shell | 1 trong [1] |
| Jobspec | Cách chỉ job khi dùng builtin | %1 |
| PID | Định danh tiến trình tại thời điểm đó | 24810 |
| Process group | Nhóm tiến trình phục vụ điều khiển terminal/tín hiệu | Có PGID riêng |
| Foreground process group | Nhóm đang ở foreground của terminal | Được terminal dùng khi phát tín hiệu bàn phím |

Một shell ở terminal khác có bảng job khác. Job %1 ở hai shell có thể là hai tác vụ hoàn toàn khác nhau.

Cơ chế job, pipeline và foreground process group được mô tả trong [Bash, Job Control Basics](https://www.gnu.org/software/bash/manual/html_node/Job-Control-Basics.html).

### 2.3. Một pipeline có thể là một job

Ví dụ cú pháp:

~~~bash
producer | consumer &
~~~

producer và consumer là tên minh họa, không phải chương trình cần chạy trong lab. Toàn pipeline được Bash quản lý như một job, dù gồm nhiều tiến trình.

Vì vậy, khi cần điều khiển job trong shell, jobspec diễn đạt đúng đối tượng hơn việc tự chọn một PID rồi cho rằng đã xử lý toàn bộ pipeline.

PID lưu trong một biến cũng không tự đại diện mọi tiến trình con mà chương trình đó tạo ra.

## 3. jobs: xem các job của shell hiện tại

~~~bash
jobs
jobs -l
~~~

jobs -l bổ sung thông tin PID vào kết quả thông thường.

Ví dụ giả định:

~~~text
[1]- 24810 Running                 sleep 120 &
[2]+ 24828 Stopped                 cat
~~~

Cách đọc:

| Thành phần | Ý nghĩa |
|---|---|
| [1], [2] | Số job trong shell đang xem |
| + | Job hiện tại theo cách Bash lựa chọn |
| - | Job trước đó |
| Running | Shell ghi nhận job đang tiếp tục, chưa kết thúc |
| Stopped | Job bị tạm dừng |
| Done hoặc thông báo Exit | Shell thông báo tác vụ đã kết thúc |

Running trong jobs không đồng nghĩa đang dùng CPU ngay tại thời điểm đó. Job có thể đang chờ I/O hoặc thời gian.

Thông báo kết thúc có thể xuất hiện trước dấu nhắc tiếp theo. Sau khi shell đã thông báo và loại job khỏi bảng, nó có thể không còn xuất hiện trong jobs nữa.

jobs rỗng không có nghĩa cả máy không có tiến trình. Dùng ps khi cần quan sát tiến trình hệ thống, còn dùng jobs để biết shell này đang quản lý những job nào.

## 4. Ctrl+C và Ctrl+Z làm hai việc khác nhau

### 4.1. Ctrl+C thường yêu cầu ngắt

Trong terminal tương tác thông thường, Ctrl+C phát SIGINT tới nhóm tiến trình foreground. Tác vụ có thể kết thúc theo xử lý mặc định hoặc có cách xử lý tín hiệu riêng.

Nó không mặc nhiên gửi tín hiệu tới mọi job background của shell. Vì vậy, khi tác vụ gây ồn đang ở nền, nhấn Ctrl+C ở dấu nhắc không phải cách chắc chắn dừng đúng tác vụ đó.

### 4.2. Ctrl+Z thường yêu cầu tạm dừng

Ctrl+Z thường phát SIGTSTP tới nhóm foreground và trả quyền điều khiển về shell nếu tác vụ được dừng.

Đây không phải lệnh kết thúc. Một chương trình stopped có thể tiếp tục bằng bg hoặc fg.

Tên và hành vi tín hiệu cần được phân biệt; xem [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html). Phím điều khiển có thể được cấu hình khác trong một số môi trường, nên khi kết quả khác dự kiến, kiểm tra terminal và chương trình thay vì đoán.

### 4.3. Bảng chuyển trạng thái

| Từ trạng thái | Thao tác | Kết quả thường gặp |
|---|---|---|
| Foreground đang tiếp tục | Ctrl+Z | Stopped, dấu nhắc trở lại |
| Stopped | bg với đúng job | Tiếp tục ở background |
| Background hoặc stopped | fg với đúng job | Đưa về foreground; tiếp tục nếu cần |
| Foreground | Ctrl+C | Gửi yêu cầu ngắt tới nhóm foreground |
| Background | Tác vụ tự hoàn tất | Shell báo kết thúc vào thời điểm thông báo phù hợp |

Mỗi hàng cần được kiểm chứng với tác vụ cụ thể. Không áp dụng Ctrl+Z lên một công việc quan trọng rồi rời đi mà chưa biết nó còn giữ khóa hoặc tài nguyên gì.

## 5. bg và fg: tiếp tục job ở đâu?

### 5.1. Chọn đúng jobspec

Các dạng thường gặp:

| Dạng | Đối tượng |
|---|---|
| %n | Job có số n |
| %+ hoặc %% | Job hiện tại |
| %- | Job trước đó |

Trong các mẫu dưới đây, N là chỗ điền số thực từ jobs -l. Không gõ nguyên chữ N:

~~~text
bg %N
fg %N
~~~

Ví dụ, nếu jobs -l xác nhận tác vụ thử của bạn là [3], lệnh tương ứng là bg %3 hoặc fg %3.

bg hoặc fg không có đối số dùng job hiện tại. Khi đang có công việc khác trong shell, nên kiểm tra bảng job và chỉ rõ job để tránh tác động nhầm.

### 5.2. bg không tạo một bản sao mới

Với job đã stopped, bg yêu cầu tiếp tục job đó ở nền. Nó không chạy lại từ đầu và không biến kết quả cũ thành một tác vụ mới.

Ví dụ quy trình:

1. Chạy sleep 120 ở foreground.
2. Nhấn Ctrl+Z.
3. Xem jobs -l và xác nhận job sleep vừa tạo.
4. Dùng bg với đúng jobspec.
5. Xem jobs -l lần nữa.

Nếu sleep đã kết thúc trước khi bạn thao tác, job có thể không còn. Không thay một số job khác vào chỉ để làm lệnh hết lỗi.

### 5.3. fg đưa tương tác trở lại terminal

fg đưa job được chọn về foreground, tiếp tục nó nếu đang stopped và shell chờ theo ngữ cảnh đó.

Điều này hữu ích với chương trình cần nhập bàn phím. fg không mở một cửa sổ mới, không chuyển job sang terminal khác và không nhận một PID bất kỳ để gắn chương trình vào shell này.

Các builtin bg, fg và jobs được mô tả trong [Bash, Job Control Builtins](https://www.gnu.org/software/bash/manual/html_node/Job-Control-Builtins.html).

Nếu fg báo no such job, hãy kiểm tra bảng job hiện tại, tác vụ đã kết thúc chưa và bạn có đang ở đúng shell đã khởi tạo nó không.

## 6. Background không có nghĩa đã tách luồng vào/ra

### 6.1. Job nền có thể vẫn in vào terminal

~~~bash
some_command &
~~~

Dấu & không tự chuyển stdout hoặc stderr vào tệp. Một chương trình liên tục in thông tin có thể làm màn hình xen lẫn với dấu nhắc và lệnh bạn đang nhập.

some_command chỉ là tên minh họa. Với một chương trình thật, cần chủ động chọn nơi ghi:

~~~bash
some_command > "run.log" 2>&1 &
~~~

Nếu run.log đã có, > có thể cắt nội dung cũ trước khi chạy. Dùng tên log mới hoặc >> khi mục tiêu là nối tiếp dữ liệu.

### 6.2. Đọc terminal ở nền có thể gây stopped

Trong Bash tương tác có job control, thử đặt chương trình cần đọc bàn phím vào nền có thể làm nó nhận SIGTTIN và stopped. Việc bg tiếp tục nó không giải quyết nhu cầu nhập từ terminal.

Ví dụ học tập điển hình là cat không có tên tệp. Muốn nhập tương tác, dùng fg với đúng job. Muốn chạy không tương tác, phải cung cấp nguồn stdin phù hợp.

Việc ghi ra terminal còn có thể bị hạn chế khi terminal được cấu hình tostop. Bài không yêu cầu thay đổi thiết lập đó. Đừng kết luận rằng mọi job nền luôn được đọc hoặc ghi terminal như job foreground.

### 6.3. Chọn stdin rõ ràng

Nếu tác vụ không cần nhập:

~~~bash
some_command < /dev/null > "run.log" 2>&1 &
~~~

/dev/null cho đầu vào kết thúc ngay khi được đọc. Đây không phải cách tự trả lời các câu hỏi tương tác. Chương trình cần xác nhận, mật khẩu hoặc dữ liệu nhập có thể thất bại hoặc kết thúc sớm khi nhận EOF.

Nếu tác vụ cần dữ liệu từ tệp, chọn đúng tệp đầu vào thay vì bỏ stdin:

~~~bash
some_command < "input.txt" > "run.log" 2>&1 &
~~~

### 6.4. Thứ tự chuyển hướng có ý nghĩa

Mẫu thông thường để gom hai luồng:

~~~bash
some_command > "run.log" 2>&1
~~~

stdout được trỏ tới log trước, sau đó stderr sao chép đích hiện tại của stdout.

Nếu đảo thành:

~~~bash
some_command 2>&1 > "run.log"
~~~

stderr sao chép đích stdout cũ trước khi stdout đổi sang log. Hai cách không tương đương. Xem [Bash, Redirections](https://www.gnu.org/software/bash/manual/html_node/Redirections.html).

Không mặc định vứt cả hai luồng vào /dev/null trong lúc học hoặc chẩn đoán. Một log nhỏ, có phạm vi và đường dẫn rõ ràng giúp xác định tác vụ đã chạy hay chỉ thất bại ngay sau khi khởi tạo.

## 7. Lưu PID và lấy mã kết thúc

### 7.1. $! dùng cho tác vụ nền vừa khởi tạo

~~~bash
sleep 5 &
task_pid=$!
printf 'PID vua luu: %s\n' "$task_pid"
~~~

Lưu ngay trước khi khởi tạo một tác vụ nền khác. $! không phải số job trong ngoặc vuông và không được dùng trực tiếp như %n.

Với pipeline hoặc chương trình tạo tiến trình con, một PID không đại diện chắc chắn toàn bộ cây tác vụ. Trong các ví dụ dọn tác vụ dưới đây, chỉ dùng chương trình thử đơn giản hoặc job đã được xác nhận.

### 7.2. Dấu nhắc trở lại chưa có nghĩa tác vụ thành công

Một chương trình nền có thể thất bại sau khi shell đã trả dấu nhắc. Mã trạng thái của việc khởi tạo bất đồng bộ không phải kết quả cuối cùng của chương trình.

Ví dụ tác vụ con kết thúc có chủ đích bằng mã 7:

~~~bash
bash -c 'sleep 2; exit 7' &
check_pid=$!

if wait "$check_pid"; then
    check_rc=0
else
    check_rc=$?
fi

printf 'Ma ket thuc cua tac vu thu: %s\n' "$check_rc"
~~~

Dự kiến in 7. if giữ được mã lỗi để ghi nhận mà không giả định mọi tác vụ phải trả 0.

wait áp dụng cho những tiến trình con hoặc job mà shell này biết. Mở terminal khác rồi dùng lại PID cũ không biến tác vụ đó thành con của shell mới.

Trong Bash bật job control, wait có thể trả khi job thay đổi trạng thái, chẳng hạn bị stopped; tùy chọn -f dùng khi cần đợi đến lúc chấm dứt thật. Đọc help wait của bản Bash đang dùng. Các ví dụ wait trong bài không cố tình dừng tác vụ trong lúc chờ.

## 8. nohup làm gì và không làm gì?

### 8.1. nohup xử lý SIGHUP, không tự thêm &

So sánh:

~~~bash
nohup sleep 60
~~~

và:

~~~bash
nohup sleep 60 &
~~~

Câu lệnh đầu vẫn chạy ở foreground nếu không có cơ chế khác. Câu lệnh thứ hai kết hợp hai ý: nohup thiết lập bỏ qua hangup theo cơ chế của nó; & yêu cầu shell chạy bất đồng bộ.

Theo [nohup(1)](https://man7.org/linux/man-pages/man1/nohup.1.html), GNU nohup xử lý stdin/stdout/stderr khi chúng còn là terminal. Nếu không chỉ định log, stdout có thể được nối vào nohup.out ở thư mục hiện tại hoặc vị trí dự phòng theo quy tắc công cụ.

Để có phạm vi rõ ràng, nên viết đầy đủ các đích I/O cho tác vụ không tương tác:

~~~bash
nohup command arg1 arg2 < /dev/null > "run.log" 2>&1 &
~~~

command và các đối số là chỗ thay bằng chương trình thật. nohup không tự phân tích một chuỗi pipeline hay vòng lặp như shell; nếu cần cú pháp shell, phải gọi shell hoặc một script phù hợp.

### 8.2. Dùng đường dẫn và môi trường đã xác định

Trước khi rời tác vụ, cần biết:

- Chương trình nào thực sự được gọi.
- Thư mục làm việc hiện tại.
- Đầu vào lấy từ đâu.
- Log ở đường dẫn nào và có ghi được không.
- Tác vụ dùng tài khoản, biến môi trường và quyền nào.
- Cách xác nhận hoàn tất hoặc thất bại.

nohup không tự tăng quyền, đổi người dùng, cài môi trường còn thiếu hoặc tạo chính sách khởi động lại.

Nếu dùng đường dẫn log tương đối, vị trí phụ thuộc thư mục làm việc lúc khởi tạo. Với tác vụ cần theo dõi lâu, chọn vị trí lưu phù hợp thay vì dựa vào một tệp tạm của bài học.

### 8.3. Bỏ qua SIGHUP không phải miễn nhiễm với mọi cách dừng

Một tác vụ dùng nohup vẫn có thể:

- Tự kết thúc hoặc gặp lỗi.
- Bị chấm dứt bằng tín hiệu khác theo quyền và chính sách.
- Bị quản lý phiên hoặc cgroup dọn khi đăng xuất.
- Dừng khi máy khởi động lại.
- Bị chính chương trình thay đổi cách xử lý tín hiệu.

Chính sách quản lý tiến trình khi logout có thể phụ thuộc systemd-logind; xem phần KillUserProcesses trong [logind.conf(5)](https://man7.org/linux/man-pages/man5/logind.conf.5.html). Không giả định cùng một hành vi trên mọi máy Ubuntu.

Bài thực hành không sửa chính sách đăng nhập hoặc bật linger. Một thử nghiệm nhận SIGHUP vẫn sống chỉ chứng minh hành vi trong thử nghiệm đó, không bảo đảm tác vụ sống qua mọi cách kết thúc phiên.

### 8.4. Khi nào cần công cụ quản lý tác vụ khác?

| Nhu cầu | Hướng phù hợp để xem xét |
|---|---|
| Lấy lại dấu nhắc cho một lệnh đang chạy | Background/job control |
| Tiếp tục một chương trình tương tác | fg với đúng job |
| Tác vụ không tương tác, cần log rõ và xử lý hangup | nohup kết hợp I/O và & trong phạm vi phù hợp |
| Công việc cần tự chạy lại, trạng thái quản lý, quyền và vòng đời rõ ràng | Dịch vụ hoặc bộ lập lịch được cấu hình cho môi trường |
| Phiên làm việc tương tác cần tiếp tục sau khi tách terminal | Công cụ quản lý phiên phù hợp, cùng chính sách máy |

Đừng dùng nohup như một thay thế đầy đủ cho quản lý dịch vụ. Khi nhiệm vụ có yêu cầu vận hành cụ thể, cần chọn cơ chế theo những yêu cầu đó và kiểm tra chính sách của máy.

## 9. disown có liên quan nhưng khác nohup

Bash có builtin disown:

- disown với một job có thể bỏ nó khỏi bảng job.
- disown -h đánh dấu để Bash không gửi SIGHUP cho job trong cơ chế liên quan.
- Nó không tự chuyển stdin, stdout, stderr.
- Nó không bảo vệ trước mọi tín hiệu hoặc chính sách dọn phiên.

Cơ chế Bash gửi lại SIGHUP và tùy chọn huponexit được trình bày trong [Bash, Signals](https://www.gnu.org/software/bash/manual/html_node/Signals.html).

Nếu cần dùng với một job đang có, trước hết đọc jobs -l và xác nhận đúng tác vụ. Không chạy một lệnh disown không đối số chỉ vì muốn “giữ mọi thứ lại” mà chưa kiểm kê công việc.

Bài không cần disown để hoàn thành lab. Giữ job trong bảng giúp dễ đưa về foreground, theo dõi và dọn các tác vụ thử.

## 10. Đọc lỗi theo ngữ cảnh

| Hiện tượng | Điều nên kiểm tra |
|---|---|
| bg/fg báo không có job control | Shell có tương tác và có terminal phù hợp không? |
| fg báo no such job | Đúng shell, đúng jobspec, tác vụ còn trong bảng không? |
| Job bg lại stopped ngay | Có đang cần đọc terminal hoặc gặp điều kiện stop khác không? |
| Đầu ra nền làm rối dấu nhắc | stdout/stderr đã được chuyển hướng chưa? |
| nohup vẫn giữ terminal chờ | Có & hay không; chương trình có đang ở foreground không? |
| Có PID nhưng tác vụ không làm việc | Xem log, trạng thái và mã kết thúc |
| jobs rỗng trong terminal mới | Bảng job là của shell đó, không phải toàn bộ hệ thống |
| Sau logout tác vụ không còn | Xem lỗi tác vụ, chính sách phiên và cách quản lý; không chỉ xét SIGHUP |
| Ctrl+C không dừng tác vụ nền | Tín hiệu bàn phím đang nhắm nhóm foreground nào? |

Không dùng lệnh theo tên rộng để dọn các bài thử, chẳng hạn tác động mọi tiến trình cùng tên sleep hoặc bash. Xác định đúng job/PID do bạn vừa tạo và tránh ảnh hưởng công việc khác.

## 11. Thực hành trong Bash tương tác

### 11.1. Điều kiện và phạm vi

Dùng một terminal Bash của chính bạn, không có công việc quan trọng đang chờ tương tác. Xác nhận tty hoạt động, monitor bật và các lệnh sleep, cat, ps, nohup, mktemp có sẵn.

~~~bash
jobs -l
command -v sleep cat ps nohup mktemp
~~~

Không cần sudo. Không tác động tiến trình của người khác, không dùng lệnh theo tên rộng để dọn lab và không cần đóng phiên đăng nhập.

Trong các mẫu có %N, thay N bằng số job vừa được jobs -l xác nhận thuộc tác vụ thử. Nếu job kết thúc trước khi thao tác, quan sát trạng thái đó; không tự chọn job khác.

### 11.2. Đưa foreground sang stopped, background rồi trở lại

Chạy:

~~~bash
sleep 120
~~~

Trong lúc shell đang chờ, nhấn **Ctrl+Z**. Khi dấu nhắc trở lại:

~~~bash
jobs -l
~~~

Ghi số job, PID và trạng thái của sleep vừa tạo. Dự kiến có thông báo Stopped.

Tiếp tục đúng job ở nền:

~~~text
bg %N
~~~

Gõ jobs -l để xác nhận nó không còn ở trạng thái stopped do Ctrl+Z. Sau đó đưa chính job đó về foreground:

~~~text
fg %N
~~~

Nhấn **Ctrl+C** để kết thúc tác vụ sleep thử. Kiểm tra lại jobs -l và ghi nhận thông báo kết thúc hoặc việc job không còn trong bảng.

Không gõ Ctrl+C như một chuỗi chữ vào shell; đó là thao tác phím. Nếu sleep đã tự hoàn tất trong lúc bạn đọc hướng dẫn, ghi nhận kết quả và có thể tạo một sleep thử mới để làm lại.

### 11.3. Quan sát chương trình nền muốn đọc terminal

~~~bash
cat &
jobs -l
~~~

Với điều kiện Bash tương tác và job control của bài, cat có thể bị stopped khi cố đọc terminal; thông báo thường liên quan tty input.

Thử bg với đúng job cat rồi xem lại jobs -l:

~~~text
bg %N
~~~

Nếu nó dừng lại ngay, hãy giải thích bằng nhu cầu stdin, không coi bg là bị lỗi vì “chưa làm nền đủ mạnh”.

Đưa cat về foreground:

~~~text
fg %N
~~~

Gõ một dòng dữ liệu giả rồi Enter. Sau đó, ở một dòng nhập trống, nhấn **Ctrl+D** để kết thúc stdin; cat có thể thoát bình thường. Bạn cũng có thể dùng Ctrl+C để ngắt tác vụ thử.

Ctrl+D là cách terminal báo EOF theo ngữ cảnh, không phải một tín hiệu kết thúc giống Ctrl+C.

Kiểm tra job cat đã kết thúc trước khi tiếp tục. Không để lại một cat stopped rồi rời terminal.

### 11.4. Nhận mã lỗi từ một tác vụ nền

~~~bash
bash -c 'sleep 2; exit 7' &
check_pid=$!

if wait "$check_pid"; then
    check_rc=0
else
    check_rc=$?
fi

printf 'Ket qua tac vu con: %s\n' "$check_rc"
~~~

Dự kiến mã 7. Ghi khác biệt giữa thời điểm dấu nhắc trở lại sau &, thời điểm tác vụ hoàn tất và mã mà wait cung cấp.

Tác vụ này không bị stopped trong bài; không dùng kết quả để suy ra mọi biến thể wait trong mọi trạng thái đều giống nhau.

### 11.5. Tạo script ghi log có thời hạn

Tạo thư mục mới:

~~~bash
if lab_dir=$(mktemp -d /tmp/job-control-lab.XXXXXX); then
    printf 'Thu muc lab: %s\n' "$lab_dir"
else
    printf 'Khong tao duoc thu muc; dung tai day.\n' >&2
fi
~~~

Chỉ tiếp tục khi thành công và đường dẫn đúng dưới /tmp/job-control-lab. Không thay biến bằng một thư mục đang có dữ liệu khác.

Tạo script tự kết thúc sau khoảng 20 nhịp chờ:

~~~bash
cat > "$lab_dir/worker.sh" <<'EOF'
#!/usr/bin/env bash
printf 'START pid=%s\n' "$$"
for step in {1..20}; do
    printf 'tick=%s\n' "$step"
    sleep 1 || exit 1
done
printf 'DONE\n'
EOF
~~~

Đây là dữ liệu công việc giả. Chạy bằng bash nên không cần cấp x cho tệp script. Khoảng chạy có thể dài hơn do lịch thực thi của hệ thống; không dùng nó làm phép đo thời gian chính xác.

### 11.6. Chạy bằng nohup với I/O rõ ràng

~~~bash
log_path="$lab_dir/nohup.log"

nohup -- bash "$lab_dir/worker.sh" \
  < /dev/null > "$log_path" 2>&1 &
nohup_pid=$!

printf 'PID vua luu: %s\n' "$nohup_pid"
jobs -l
ps -p "$nohup_pid" -o pid,ppid,pgid,tpgid,stat,tty,args
tail -n 5 -- "$log_path"
~~~

Ghi nhận:

- Dấu & trả dấu nhắc.
- Log ở đường dẫn cụ thể trong lab.
- Tác vụ không yêu cầu nhập terminal.
- ps và jobs trả các góc nhìn khác nhau.
- Dòng START trong log giúp đối chiếu tác vụ đã thực sự bắt đầu.

Nếu script hoàn tất trước lúc bạn xem ps, không có dòng tiến trình là một khả năng bình thường. Xem log và dùng wait để xác định mã kết thúc, không kết luận chỉ từ một ảnh chụp PID.

Nếu log trống hoặc có lỗi, kiểm tra việc khởi tạo thay vì giả định PID được in ra đồng nghĩa chạy thành công.

### 11.7. Tùy chọn: thử SIGHUP trên đúng job của bài

Chỉ làm bước này khi:

1. Log đã có START.
2. jobs -l còn hiển thị đúng tác vụ worker.sh của lab.
3. Bạn đã xác nhận số job và đường dẫn lệnh.
4. Tác vụ chưa kết thúc.

Gửi SIGHUP bằng builtin kill tới đúng jobspec:

~~~text
kill -HUP %N
~~~

Không dùng PID cũ nếu tác vụ đã hết và không áp dụng lệnh cho công việc khác.

Sau một vài nhịp, xem log. Với chương trình thử và nohup trong điều kiện bài, tác vụ có thể tiếp tục ghi tick rồi DONE. Nếu nó đã hoàn tất trước khi gửi, bỏ qua phép thử và ghi đúng điều đã xảy ra.

Không dùng kết quả này để khẳng định mọi tác vụ sẽ sống qua logout: phép thử không tái tạo chính sách dọn session hoặc mọi thay đổi môi trường khi mất kết nối.

### 11.8. Theo dõi log và kết thúc việc quan sát

Có thể theo dõi:

~~~bash
tail -f -- "$log_path"
~~~

Nhấn **Ctrl+C** khi muốn dừng việc xem. Job foreground lúc đó là tail; việc thoát trình theo dõi không tự dừng worker nền.

Sau khi trở lại dấu nhắc, lấy mã của tác vụ con trong cùng shell:

~~~bash
if wait "$nohup_pid"; then
    nohup_rc=0
else
    nohup_rc=$?
fi

printf 'Ma ket thuc worker: %s\n' "$nohup_rc"
tail -n 5 -- "$log_path"
jobs -l
~~~

Nếu không có lỗi hoặc thao tác dừng khác, dự kiến worker kết thúc với 0 và log có DONE. DONE trong bài chỉ là dấu kết thúc của script thử, không phải bằng chứng hoàn thành một công việc nghiệp vụ thật.

Không thoát shell trước bước wait nếu bạn muốn dùng chính shell đó thu mã kết thúc. Nếu shell đã đóng, ghi giới hạn; terminal mới không có cùng quan hệ tiến trình con.

### 11.9. Ghi kết quả và dọn phạm vi thử

Lập bảng:

| Tác vụ thử | Thao tác | Trạng thái quan sát | Cách kết thúc/kiểm chứng |
|---|---|---|---|
| sleep | Foreground, Ctrl+Z, bg, fg | Điền theo jobs | Ctrl+C hoặc tự hoàn tất |
| cat | Chạy nền, cần stdin | Điền theo jobs | fg rồi EOF hoặc Ctrl+C |
| Tác vụ exit 7 | Bắt đầu bằng & | Điền theo thời điểm | wait trả 7 |
| worker nohup | I/O riêng, chạy nền | jobs/ps/log | wait và dấu DONE |

Chỉ dọn khi các tác vụ của bài đã kết thúc và tail không còn chạy theo dõi. Không cần mọi job khác trong shell phải biến mất; chỉ cần không để lại job thử của bài.

Kiểm tra đường dẫn, rồi xóa đúng hai tệp đã tạo:

~~~bash
printf 'Thu muc sap don: %s\n' "$lab_dir"
ls -la -- "$lab_dir"

rm -- "$lab_dir/worker.sh" "$lab_dir/nohup.log"
rmdir -- "$lab_dir"
~~~

Không xóa log khi worker còn ghi rồi coi như đã dừng worker. Xóa một tên tệp không phải thao tác kết thúc tiến trình đang giữ tệp mở.

Nếu còn nội dung ngoài dự kiến, kiểm tra thay vì dùng xóa đệ quy.

## 12. Bài tập tình huống

### Tình huống A — Đọc bảng job

Một Bash tương tác có job control. Tại thời điểm chụp, bảng giả định là:

~~~text
[2]- 31010 Running                 sleep 120 &
[3]+ 31012 Stopped (tty input)     cat
~~~

Không có tác vụ nào khác thuộc tình huống. Các số là dữ liệu đề bài, không dùng để tác động máy thật.

1. Muốn nhập dữ liệu vào cat, chọn lệnh nào và vì sao bg không giải quyết nhu cầu đó?
2. Muốn đưa sleep về foreground, jobspec đúng là gì?
3. %3 có phải PID 3 không? PID được hiển thị cho cat là gì?
4. Nếu mở terminal khác và jobs rỗng, có đủ để khẳng định hai tiến trình đã kết thúc không?
5. Nhấn Ctrl+C ở dấu nhắc hiện tại có mặc nhiên kết thúc cả hai job không?

### Tình huống B — Có nohup nhưng terminal vẫn chờ

Một người chạy:

~~~bash
nohup bash "task.sh" > "run.log" 2>&1
~~~

Người đó nhận xét: “Đã dùng nohup nên shell phải trả dấu nhắc ngay.”

1. Nhận xét có đúng không?
2. Nếu tác vụ không cần stdin và muốn chạy bất đồng bộ, hãy viết lại câu lệnh.
3. Đường dẫn run.log tương đối phụ thuộc điều gì?
4. Có thể kết luận tác vụ sẽ tự khởi động lại sau khi máy reboot không?

### Tình huống C — Bắt đầu bất đồng bộ nhưng thất bại

Một tác vụ thử được chạy bằng &. Shell trả dấu nhắc, sau đó wait trong cùng shell báo mã 7.

1. Dấu nhắc trở lại có chứng minh tác vụ hoàn tất thành công không?
2. Mã 7 là dữ kiện ở bước nào?
3. Nếu chỉ lưu PID mà không có log hoặc mã kết thúc, còn thiếu điều gì để đánh giá kết quả?

### Tình huống D — Tín hiệu và luồng đầu ra

Một worker chạy nền bằng nohup, ghi log rõ ràng. Người dùng chạy tail -f để xem log rồi nhấn Ctrl+C. Sau đó worker vẫn ghi thêm.

1. Hiện tượng này có mâu thuẫn không?
2. Tác vụ foreground khi nhấn Ctrl+C là tác vụ nào?
3. Nếu cần dừng worker, phải xác nhận đối tượng gì trước?
4. Việc đã sống qua một SIGHUP có bảo vệ worker khỏi SIGTERM, chính sách dọn session hoặc reboot không?

## 13. Hướng dẫn tự đối chiếu

Hãy trả lời trước khi đọc phần này.

### 13.1. Tình huống A

**Câu 1:** fg %3. cat cần đọc terminal; đưa về foreground đáp ứng đúng ngữ cảnh tương tác. bg có thể khiến nó thử đọc lại rồi tiếp tục bị stopped bởi SIGTTIN.

**Câu 2:** fg %2 theo bảng của đề. Số 2 là job number, không phải PID.

**Câu 3:** Không. %3 là jobspec trong shell đó; PID được hiển thị cho cat là 31012.

**Câu 4:** Không. Shell mới có bảng job khác. Cần quan sát tiến trình hoặc dữ liệu liên quan để biết chúng còn hay đã kết thúc.

**Câu 5:** Không. Tín hiệu bàn phím nhắm nhóm foreground của terminal theo ngữ cảnh. Hai job trong bảng không tự cùng trở thành đích chỉ vì nằm trong một shell.

### 13.2. Tình huống B

**Câu 1:** Không. nohup không tự thêm dấu &.

**Câu 2:** Một cách viết phù hợp với yêu cầu là:

~~~bash
nohup bash "task.sh" < /dev/null > "run.log" 2>&1 &
task_pid=$!
~~~

Cần xác nhận task.sh là chương trình không yêu cầu tương tác, có quyền đọc và các phụ thuộc cần thiết.

**Câu 3:** Phụ thuộc thư mục làm việc lúc khởi tạo. Chọn đường dẫn tuyệt đối nếu cần vị trí theo dõi rõ ràng.

**Câu 4:** Không. Lệnh này không tạo chính sách tự khởi động lại hoặc tự chạy sau reboot.

### 13.3. Tình huống C

**Câu 1:** Không. & chỉ làm shell không chờ ngay tại đó.

**Câu 2:** Mã 7 là trạng thái kết thúc được wait thu từ tác vụ con trong giả định của đề, không phải kết luận rút ra từ thời điểm khởi tạo nền.

**Câu 3:** Cần trạng thái/mã kết thúc, log hoặc bằng chứng công việc cụ thể. PID chỉ giúp định danh một tiến trình tại một thời điểm, không mô tả toàn bộ kết quả.

### 13.4. Tình huống D

**Câu 1:** Không mâu thuẫn.

**Câu 2:** tail đang ở foreground, nên Ctrl+C dừng việc theo dõi log theo ngữ cảnh đã cho. Worker vẫn là tác vụ nền riêng.

**Câu 3:** Phải xác nhận đúng job hoặc tiến trình worker còn hiện hữu, thuộc công việc được phép dừng và không dùng định danh cũ đã hết hiệu lực. Với pipeline/cây con, còn cần hiểu phạm vi job hoặc nhóm tiến trình.

**Câu 4:** Không. Bỏ qua SIGHUP không phải bảo vệ trước mọi tín hiệu hoặc chính sách vòng đời.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Ctrl+Z là dừng hẳn chương trình | Nó thường tạm dừng; job còn tài nguyên |
| Background là không còn chạy | Job nền có thể tiếp tục, chờ hoặc stopped |
| Chạy nền tự giảm ưu tiên CPU | Foreground/background không tự đặt chính sách ưu tiên |
| bg chạy lại từ đầu | bg tiếp tục job hiện có |
| fg nhận bất kỳ PID nào | fg làm việc với job của shell hiện tại |
| jobs là danh sách mọi tiến trình | Nó chỉ phản ánh bảng job của shell đó |
| Một số job dùng lại ở terminal khác vẫn cùng nghĩa | Job number có phạm vi shell |
| & tự chuyển log và giữ tác vụ sau logout | Phải xử lý I/O và vòng đời riêng |
| nohup tự đưa lệnh về nền | Muốn bất đồng bộ cần cơ chế như & |
| Dừng tail là dừng tác vụ ghi log | Hai tác vụ có vòng đời riêng |
| Có PID nghĩa là thành công | Cần kết quả hoặc mã kết thúc |
| Tác vụ sống qua HUP sẽ sống qua reboot | Hai điều kiện hoàn toàn khác nhau |

Khi sử dụng job control, ghi rõ shell, job/PID, trạng thái và nguồn I/O. Với tác vụ cần tiếp tục ngoài tương tác, bổ sung log, kết quả hoàn tất và cơ chế quản lý vòng đời phù hợp với yêu cầu thực tế.
