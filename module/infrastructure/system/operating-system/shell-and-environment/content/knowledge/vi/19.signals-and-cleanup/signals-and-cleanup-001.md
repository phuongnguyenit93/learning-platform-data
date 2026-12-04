# Vai trò tín hiệu trong điều khiển tiến trình Unix

## 1. Vì sao Unix cần tín hiệu?

Giả sử một script Bash đang chạy một tác vụ dài. Người vận hành nhấn **Ctrl+C**, hệ thống yêu cầu dịch vụ **dừng để triển khai phiên bản mới**, hoặc tiến trình đọc một pipe đóng sớm. Dù nguyên nhân khác nhau, nhiều hệ Unix dùng **tín hiệu** (*signal*) để thông báo cho tiến trình rằng một sự kiện cần được xử lý.

Ví dụ trong Bash:

~~~bash
sleep 30 &
child_pid=$!

printf 'Da tao sleep, PID=%s\n' "$child_pid"
kill -TERM "$child_pid"

if wait "$child_pid"; then
    printf 'Child hoan thanh binh thuong\n'
else
    rc=$?
    printf 'Child ket thuc voi status=%s\n' "$rc"
fi
~~~

Trong ví dụ, <code>sleep</code> là **tiến trình con do chính shell tạo**; <code>kill -TERM</code> gửi **SIGTERM**, một yêu cầu kết thúc. Khi không có handler đặc biệt, <code>sleep</code> thường kết thúc do tín hiệu này. Bash <code>wait</code> thu trạng thái kết thúc của child và cho phép caller phân biệt trạng thái 0 với kết thúc khác thường.

Điểm quan trọng: **tín hiệu không phải là dữ liệu ghi vào stderr** và cũng không phải một lệnh “xóa process” trực tiếp. Tín hiệu là cơ chế điều khiển bất đồng bộ do hệ điều hành cung cấp; **hành động sau khi tín hiệu đến** phụ thuộc loại tín hiệu, chính sách mặc định, trạng thái và handler của tiến trình.

Bài học thuộc chương **Tín hiệu và dọn dẹp** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; thực hành viết script, kiểm soát tiến trình, PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

**Sau bài học, bạn có thể:**

1. Giải thích signal, signal disposition, handler và signal mask trong Unix.
2. Phân biệt các tín hiệu điều khiển thường gặp như SIGINT, SIGTERM, SIGKILL, SIGHUP, SIGCHLD, SIGPIPE, SIGTSTP, SIGSTOP, SIGCONT.
3. Hiểu **ai gửi**, **ai nhận** và **khi nào** tín hiệu có hiệu lực.
4. Phân biệt gửi tới **PID**, **process group** và điều khiển qua terminal.
5. Dùng <code>trap</code> để cleanup tài nguyên, tránh làm mất exit status trong Bash.
6. Quản lý child với <code>$!</code>, <code>wait</code> và cơ chế thu hồi zombie.
7. Chẩn đoán pipeline bị SIGPIPE, Ctrl+C không dừng đúng process, hoặc cleanup bị bỏ qua.
8. Thiết kế shutdown có trình tự và vận dụng kiến thức vào script/CI an toàn.

## 2. Tín hiệu là gì, và không phải là gì?

Một **Unix signal** là thông báo sự kiện mà kernel gửi hoặc chuyển tới một process hay thread theo quy tắc hệ điều hành. Tín hiệu có thể xuất phát từ:

- **Terminal:** người dùng nhấn Ctrl+C hoặc Ctrl+Z trong một phiên có job control.
- **Một process khác:** dùng API như <code>kill(2)</code>, <code>sigqueue</code> hoặc công cụ dòng lệnh <code>kill</code>.
- **Kernel:** phát hiện tình huống như ghi vào pipe đã mất reader, lỗi truy cập bộ nhớ hoặc kết thúc child.
- **Cơ chế timer/runtime:** ví dụ alarm timer hay chính sách timeout do ứng dụng hoặc bộ điều phối thiết lập.

Tín hiệu khác với:

| Khái niệm | Chức năng | Có tương đương signal? |
| --- | --- | --- |
| stdin | Kênh dữ liệu đầu vào | Không |
| stdout | Kênh dữ liệu đầu ra thông thường | Không |
| stderr | Kênh log/chẩn đoán | Không |
| Exit status | Kết quả được caller thu sau khi process kết thúc | Không; có thể phản ánh process bị signal kết thúc |
| Signal | Thông báo điều khiển/sự kiện cho process/thread | Chính cơ chế đang học |
| IPC qua socket/pipe | Truyền dữ liệu có giao thức riêng | Khác; có thể kết hợp với signals |

Tín hiệu không bảo đảm đi kèm **một chuỗi thông báo diễn giải được** như JSON, CSV hay dòng log. Phần lớn signal POSIX truyền một định danh loại tín hiệu và các thông tin giới hạn; nếu cần truyền dữ liệu có cấu trúc, dùng **pipe/socket/queue** hoặc cơ chế IPC phù hợp.

### 2.1. “kill” là tên API/lệnh, không phải mọi tín hiệu đều giết tiến trình

~~~bash
kill -TERM "$child_pid"
kill -CONT "$child_pid"
kill -0 "$child_pid"
~~~

Ba cách gọi có ý nghĩa khác nhau:

- <code>TERM</code> thông thường đề nghị tiến trình kết thúc.
- <code>CONT</code> tiếp tục tiến trình đang bị dừng.
- Số tín hiệu <code>0</code> **không gửi một signal làm thay đổi hành vi**, mà dùng để kiểm tra một phần về sự tồn tại/quyền gửi tín hiệu tới PID theo quy tắc OS.

Tên lệnh <code>kill</code> không phải lý do để kết luận mọi lời gọi đều kết thúc tiến trình. Đặc biệt, đừng đưa một PID không xác minh vào lệnh này.

### 2.2. Signal thường được xử lý bất đồng bộ

Một process có thể đang tính toán, chờ I/O, thực thi handler hoặc tạm chặn một số signal khi tín hiệu xuất hiện. Không thể suy rằng câu lệnh gửi signal trả về thì mọi cleanup của process đích đã hoàn tất.

**Gửi thành công ≠ tiến trình đã kết thúc.** Nếu caller cần biết tiến trình xong, hãy dùng <code>wait</code> khi đó là child của shell, hoặc API/công cụ quản lý tiến trình phù hợp.

## 3. Từ khi phát sinh đến khi được xử lý: vòng đời signal

~~~mermaid
flowchart TD
    A["Sự kiện: terminal, kill, kernel, timer"] --> B["Signal được phát sinh cho process/thread"]
    B --> C{"Signal có đang bị block?"}
    C -->|Có| D["Đợi ở trạng thái pending theo quy tắc OS"]
    D --> E["Được bỏ block hoặc có điều kiện xử lý"]
    C -->|Không| E
    E --> F{"Signal disposition / handler?"}
    F -->|Bỏ qua| G["Không chạy hành động mặc định"]
    F -->|Mặc định| H["Kết thúc, dừng, tiếp tục hoặc bỏ qua"]
    F -->|Có handler| I["Chạy xử lý theo luật runtime/OS"]
    I --> J["Tiếp tục hoặc kết thúc theo logic ứng dụng"]
~~~

Ba thuật ngữ cần nắm:

- **Signal disposition:** cách process thiết lập xử lý một loại signal — mặc định, bỏ qua hoặc gọi handler nếu cho phép.
- **Signal mask:** tập tín hiệu tạm bị chặn ở thread, với quy tắc hệ điều hành tương ứng.
- **Pending signal:** tín hiệu đã phát sinh nhưng chưa được phân phối/tiếp nhận xử lý theo điều kiện hiện tại.

**Không phải mọi tín hiệu đều chặn hoặc bắt được.** <code>SIGKILL</code> và <code>SIGSTOP</code> không thể bị process bắt, bỏ qua hay chặn như tín hiệu thông thường.

### 3.1. Signal tiêu chuẩn không phải hàng đợi sự kiện đáng tin cậy

Trên POSIX, nhiều **standard signals** cùng loại có thể được **gộp** khi đang pending: gửi cùng một signal nhiều lần không bảo đảm handler chạy đúng bấy nhiêu lần.

Vì vậy không dùng “mỗi SIGUSR1 là một bản ghi cần xử lý” để đếm một triệu sự kiện. Với dữ liệu hoặc event cần bảo toàn từng phần tử, chọn IPC có hợp đồng hàng đợi thích hợp. **Realtime signals** có cơ chế xếp hàng/phân phối khác trong các nền tảng hỗ trợ, nhưng chúng không phải thay thế chung cho mọi bài toán dữ liệu.

### 3.2. Handler không tùy ý làm mọi thứ ở mọi ngữ cảnh

Trong chương trình C/POSIX, signal handler chạy trong ngữ cảnh bất đồng bộ với nhiều quy tắc an toàn; chỉ một số hàm **async-signal-safe** được phép dùng trực tiếp. Một chương trình thường chọn handler đặt cờ rồi để vòng lặp chính cleanup theo trình tự.

Trong Bash, <code>trap</code> cung cấp cú pháp dễ dùng cho shell script, nhưng cơ chế thực thi trap của Bash **không tương đương handler C chạy ngay lập tức tại từng instruction**. Bash có thể trì hoãn xử lý trap khi đang đợi foreground command; hãy tránh thiết kế quá phụ thuộc vào thời điểm chính xác.

## 4. Những tín hiệu Unix thường gặp

Tên signal có tính quen thuộc giữa các hệ POSIX, nhưng **số hiệu và một số chi tiết mặc định có thể khác theo OS/kiến trúc**. Nên dùng **tên**, không hardcode số khi không cần.

| Signal | Vai trò thường gặp | Hành vi mặc định/điểm lưu ý |
| --- | --- | --- |
| <code>SIGINT</code> | Ngắt từ terminal, thường Ctrl+C | Mặc định kết thúc; process có thể bắt/ignore |
| <code>SIGTERM</code> | Yêu cầu process dừng có trật tự | Mặc định kết thúc; có thể bắt để cleanup |
| <code>SIGKILL</code> | Buộc kernel kết thúc process | **Không thể bắt, ignore hoặc block** |
| <code>SIGHUP</code> | Hangup terminal/session; nhiều daemon dùng để reload | Mặc định thường kết thúc; ứng dụng có thể định nghĩa reload |
| <code>SIGCHLD</code> | Thông báo child đổi trạng thái | Parent cần thu hồi status khi thích hợp |
| <code>SIGPIPE</code> | Ghi vào pipe/socket không còn reader theo quy tắc | Mặc định thường kết thúc process |
| <code>SIGTSTP</code> | Yêu cầu dừng từ terminal, thường Ctrl+Z | Có thể bắt/ignore, khác SIGSTOP |
| <code>SIGSTOP</code> | Buộc tạm dừng | Không thể bắt, ignore hoặc block |
| <code>SIGCONT</code> | Cho phép tiến trình bị dừng tiếp tục | Có thể kết hợp xử lý tùy OS |
| <code>SIGQUIT</code> | Yêu cầu thoát, thường Ctrl+\ | Mặc định thường kết thúc và có thể tạo core dump |
| <code>SIGUSR1</code>/<code>SIGUSR2</code> | Tín hiệu dành cho ứng dụng tự quy ước | Không có ngữ nghĩa reload/chụp log thống nhất |
| <code>SIGALRM</code> | Thông báo alarm timer | Mặc định thường kết thúc nếu không có handler |
| <code>SIGWINCH</code> | Kích thước terminal thay đổi | Ứng dụng giao diện terminal có thể xử lý |

**Không có quy tắc** rằng SIGUSR1 luôn yêu cầu reload hoặc SIGTERM luôn có thời gian dọn dẹp vô hạn. Ứng dụng, service manager và runtime phải xác định rõ hợp đồng.

### 4.1. Xem các tín hiệu máy thực tế hỗ trợ

Trong Bash:

~~~bash
kill -l
~~~

Hoặc trên hệ có manual:

~~~bash
man 7 signal
~~~

<code>man 7 signal</code> thường tồn tại trên Linux nhưng không mặc nhiên có cùng nội dung hay số mục ở macOS/BSD. Kết quả <code>kill -l</code> cũng khác nhau theo shell và nền tảng. Khi cần dùng số hiệu, kiểm tra **hệ đích** trước.

### 4.2. Số tín hiệu không phải mã lỗi của ứng dụng

Một ứng dụng có thể chủ động <code>exit 15</code>, dù trên một hệ SIGTERM có số 15. **Mã exit 15** không đồng nghĩa process bị SIGTERM.

Bash thường biểu diễn tiến trình bị signal kết thúc thành mã lớn hơn 128, hay được diễn giải dưới dạng <code>128 + số signal</code>; tuy nhiên đây là **quy ước status của shell**, không phải hệ thống mã lỗi của mọi chương trình. Xem mục 15 về <code>wait</code> và exit status.

## 5. Ai có quyền gửi tín hiệu cho ai?

Một process không có quyền gửi signal tới mọi PID trên máy. Kernel áp quyền dựa vào danh tính người dùng, các quy tắc về credentials/capabilities và các chính sách đặc biệt tùy OS, container, namespace hoặc cơ chế security.

Ví dụ một người dùng thông thường thường được phép gửi signal tới process **mà họ sở hữu** theo quy tắc OS, nhưng không mặc nhiên điều khiển process của người dùng khác hoặc process hệ thống.

### 5.1. Cách quản lý đúng: lưu PID khi tạo child

~~~bash
sleep 10 &
child_pid=$!

printf 'Child PID=%s\n' "$child_pid"
kill -TERM "$child_pid"
wait "$child_pid"
~~~

Lệnh gửi tín hiệu ở đây sử dụng PID do **chính shell vừa tạo**. Phạm vi hẹp hơn nhiều so với tìm mọi process có tên <code>sleep</code> rồi gửi signal cho tất cả.

**Không thử** lệnh <code>killall</code>, <code>pkill</code> theo tên process phổ biến hoặc tín hiệu tới một PID không rõ nguồn gốc trong môi trường đang chạy việc thật. Tên process không phải bằng chứng bạn sở hữu nó.

### 5.2. PID có thể tái sử dụng

Một PID được lưu trong file từ hôm trước có thể hiện thuộc về process hoàn toàn khác. Việc tra <code>ps</code> và gửi signal có khoảng thời gian giữa hai thao tác (*time-of-check vs time-of-use race*). Dù <code>kill -0</code> thành công, PID vẫn có thể bị tái sử dụng trước thao tác tiếp theo.

Trong hệ thống quản lý tiến trình lâu dài, nên dùng process handle/pidfd khi nền tảng hỗ trợ hoặc supervisor/service manager có cơ chế nhận diện đáng tin cậy. Trong script Bash nhỏ, giới hạn thao tác vào **child đang được shell trực tiếp theo dõi** và tránh lưu PID rồi dùng lại quá lâu.

### 5.3. kill -0 kiểm tra được gì?

~~~bash
if kill -0 "$child_pid" 2>/dev/null; then
    printf 'PID ton tai va/hoac co quyen gui signal theo kiem tra\n'
else
    printf 'Khong the xac nhan PID qua kill -0\n'
fi
~~~

Đây là phép thử về **sự tồn tại/quyền** theo OS; nó không chứng minh process đang làm việc, không chứng minh đúng ứng dụng đích, không phân biệt zombie hoàn chỉnh và không bảo đảm thao tác tiếp theo không gặp race.

## 6. Ctrl+C và Ctrl+Z: terminal gửi tín hiệu tới ai?

Trong terminal Unix với job control, Ctrl+C không đơn giản là “gửi SIGINT cho shell” mà thường được **terminal driver gửi SIGINT tới toàn bộ foreground process group**. Ctrl+Z thường tương ứng **SIGTSTP** với nhóm foreground.

Ví dụ khi chạy:

~~~bash
grep -F 'ERROR' './app.log' | sort | less
~~~

và nhấn Ctrl+C, nhiều chặng foreground pipeline có thể cùng nhận SIGINT. Bash có thể chờ từng chặng và cập nhật trạng thái job, nhưng các chặng không phải **con trực tiếp của nhau** chỉ vì nối bằng dấu pipe.

### 6.1. Phân biệt PID, PPID, PGID và SID

| Ký hiệu | Nghĩa | Dùng khi |
| --- | --- | --- |
| PID | ID của một process | Đợi hoặc gửi signal cho một process |
| PPID | ID parent hiện tại | Dựng cây cha–con |
| PGID | ID process group | Job control, signal tới một nhóm |
| SID | ID session | Quản lý phiên và terminal |
| Job ID <code>%1</code> | ID do shell hiện tại quản lý | <code>jobs</code>, <code>fg</code>, <code>bg</code> khi hỗ trợ |

Sơ đồ:

~~~mermaid
flowchart TD
    T["Controlling terminal"] --> S["Session SID=S"]
    S --> F["Foreground process group PGID=F"]
    S --> B["Background process group PGID=B"]
    F --> P1["Process: grep"]
    F --> P2["Process: sort"]
    F --> P3["Process: less"]
    B --> P4["Background task"]
~~~

**Process group không đồng nghĩa process tree.** Các chặng pipeline thường có cùng parent shell và cùng PGID, nhưng một child khác có thể tự tạo session mới. Cơ chế gửi signal tới nhóm phải dựa trên **group được xác định rõ**, không đoán group từ PID bất kỳ.

### 6.2. Không dùng group signal khi chưa xác minh phạm vi

Trên Unix có cú pháp signal tới process group qua PID âm hoặc API tương ứng. Đây là thao tác **có thể ảnh hưởng nhiều process cùng lúc**, đặc biệt nguy hiểm nếu PGID nhầm hoặc lẫn session hiện tại. Bài học không yêu cầu thực hành gửi tín hiệu tới group của người dùng; mọi ví dụ điều khiển sẽ dùng **PID child vừa được tạo**.

### 6.3. Tín hiệu cho job không phải thao tác “xóa cây”

Nếu script tạo process cháu rồi thoát, một thao tác dừng PID cha không tự bảo đảm cháu cũng dừng. Ngược lại, một foreground process group có thể chứa nhiều process mà ta muốn điều khiển cùng nhau. Khi cần hủy cả công việc, chọn **process group/supervisor hoặc cơ chế OS** được tạo và sở hữu rõ ràng, thay vì lặp <code>kill</code> dựa vào <code>ppid</code> mà không xét race.

## 7. Bash trap: định nghĩa hành động khi nhận tín hiệu

Bash có builtin <code>trap</code> để chạy một đoạn shell code khi Bash nhận một số signal hoặc khi những sự kiện shell đặc biệt xảy ra.

Cú pháp thông dụng:

~~~bash
trap 'commands' TERM INT
~~~

Ví dụ một file **script Bash thử nghiệm**:

~~~bash
#!/usr/bin/env bash

on_term() {
    printf 'Da nhan SIGTERM, bat dau dong tai nguyen\n' >&2
    exit 0
}

trap on_term TERM

printf 'PID cua script la %s\n' "$BASHPID"
kill -TERM "$BASHPID"
printf 'Dong nay khong chay neu handler exit thanh cong\n'
~~~

Ở đây script **chỉ gửi SIGTERM cho chính nó** bằng PID Bash hiện tại; không ảnh hưởng process khác. Vì đã đăng ký handler, Bash gọi <code>on_term</code> theo cơ chế trap rồi thoát khi function chủ động <code>exit 0</code>.

**Lưu ý nghiệp vụ:** ví dụ chủ ý kết thúc với mã 0 để cho thấy handler có thể **quyết định trạng thái kết thúc**. Trong chương trình thực tế, nếu việc bị SIGTERM là một lần hủy không hoàn thành, nên trả trạng thái khác 0 hoặc truyền lại signal theo hợp đồng, thay vì luôn báo thành công.

### 7.1. Liệt kê, bỏ qua và trả về hành vi mặc định

~~~bash
trap -p TERM INT
~~~

<code>trap -p</code> in định nghĩa trap mà Bash đang lưu cho các tín hiệu chỉ định.

Để khôi phục xử lý mặc định:

~~~bash
trap - TERM
~~~

Để **bỏ qua** tín hiệu tại shell theo quy tắc cho phép:

~~~bash
trap '' HUP
~~~

**Không nên sử dụng mẫu ignore signal một cách tùy tiện.** Khi process cố tình ignore SIGTERM, service manager có thể phải tăng mức dừng lên SIGKILL, làm mất cơ hội cleanup. Những tín hiệu như SIGKILL/SIGSTOP vốn không thể bị trap/ignore.

### 7.2. Không coi mọi trap là lời gọi tức thì

Trong Bash, nếu shell đang chờ foreground command, việc thực thi trap có thể bị **trì hoãn** cho tới khi lệnh đang chờ kết thúc hoặc cơ chế chờ bị gián đoạn theo quy tắc shell.

Do đó, một script như:

~~~bash
trap 'printf "Nhan TERM\n" >&2' TERM
sleep 30
~~~

không bảo đảm trap in ra **ngay lập tức** khi bạn gửi SIGTERM riêng cho Bash đang đợi <code>sleep</code>. Chưa kể <code>sleep</code> có thể là process khác và vẫn đang chạy nếu chỉ shell nhận tín hiệu.

Với ứng dụng cần phản hồi nhanh và hủy cả worker, thiết kế phải xét process con, phương thức đợi và đường chuyển signal, không chỉ đặt một dòng trap.

## 8. EXIT trap không phải Unix signal

Bash hỗ trợ pseudo-condition <code>EXIT</code> (hoặc 0) để chạy handler khi shell **kết thúc theo các trường hợp được shell hỗ trợ**:

~~~bash
cleanup() {
    printf 'Cleanup khi ket thuc script\n' >&2
}
trap cleanup EXIT
~~~

<code>EXIT</code> **không phải tên một POSIX signal do kernel gửi**. Nó là cơ chế của shell. Tương tự, các bẫy <code>ERR</code>, <code>DEBUG</code> hoặc <code>RETURN</code> có ngữ nghĩa shell-specific; không được đồng nhất với SIGTERM hay SIGINT.

### 8.1. EXIT trap không phải lời hứa chạy trong mọi tình huống

Một EXIT trap có thể không được thực hiện nếu:

- Process bị **SIGKILL** hoặc bị hệ điều hành hủy theo cơ chế không cho chạy code.
- Máy mất điện, kernel crash hoặc process bị kết thúc quá đột ngột.
- Phạm vi script/host không đi qua đường thực thi EXIT trap mà bạn giả định.
- Một signal không được bắt khiến shell kết thúc theo hành vi cụ thể của phiên bản/ngữ cảnh, không theo trình tự cleanup bạn thiết kế.

**Thiết kế bền vững:** kết hợp signal trap cho những tín hiệu cần shutdown, EXIT trap cho cleanup khi shell thoát qua đường bình thường, và cơ chế phục hồi tài nguyên ở lần chạy sau cho trường hợp crash/SIGKILL.

### 8.2. Giữ exit status gốc trong EXIT trap

Mẫu nhỏ:

~~~bash
cleanup() {
    local previous_rc=$?
    printf 'Script dang ket thuc voi status=%s\n' "$previous_rc" >&2

    # Neu chi logging/cleanup khong muon thay doi exit status,
    # return lai gia tri ban dau.
    return "$previous_rc"
}

trap cleanup EXIT

bash -c 'exit 7'
~~~

Trong Bash, lúc EXIT trap bắt đầu, <code>$?</code> phản ánh trạng thái trước khi trap chạy. Nên lưu **ngay ở câu đầu** của handler trước khi bất kỳ lệnh khác thay đổi nó.

Đừng biến mọi lỗi thành <code>exit 0</code> chỉ vì cleanup thành công. Trường hợp có nhiều lỗi (lệnh chính lỗi, cleanup cũng lỗi), chính sách cần xác định ưu tiên báo mã gốc hay mã cleanup, và ghi đủ ngữ cảnh.

### 8.3. Trap có thể bị ghi đè bởi thư viện khác

Nếu script nguồn một file khác có cùng lệnh:

~~~bash
trap 'another_cleanup' EXIT
~~~

trap cũ có thể bị thay thế. Khi xây dựng thư viện shell dùng chung, cần thỏa thuận **ai sở hữu signal handler/cleanup registry**, tránh từng module âm thầm ghi đè trap của nhau.

Đây là một lý do nên giữ logic quản lý vòng đời ở entrypoint hoặc một supervisor rõ ràng, thay vì nhiều phần code cùng tự cài các trap xung đột.

## 9. Bài thực hành tự gửi SIGUSR1 một cách có kiểm soát

<code>SIGUSR1</code> và <code>SIGUSR2</code> là những signal ứng dụng có thể dùng theo thỏa thuận. **Không có nghĩa ứng dụng cố định** như “reload” trên mọi chương trình.

Một script Bash chạy an toàn, gửi signal **cho chính process của script**:

~~~bash
#!/usr/bin/env bash

notice() {
    printf 'Nhan duoc USR1; tiep tuc xu ly\n'
}

trap notice USR1

printf 'My BASHPID=%s\n' "$BASHPID"
kill -s USR1 "$BASHPID"
printf 'Sau handler\n'
~~~

Kết quả dự kiến:

~~~text
My BASHPID=<PID-thuc-te>
Nhan duoc USR1; tiep tuc xu ly
Sau handler
~~~

Trình tự có thể chịu ảnh hưởng thời điểm trap thực thi, nhưng trong một Bash script đơn giản không có block signal, handler thường chạy ngay sau câu lệnh gửi signal theo cơ chế Bash.

**Nếu bỏ dòng <code>trap notice USR1</code>**, signal này có thể khiến process kết thúc theo mặc định. Không thử gửi USR1 tới PID ứng dụng thật khi chưa đọc hợp đồng ứng dụng, vì nó có thể tự làm điều khác hoặc bị kết thúc.

### 9.1. Tại sao không dùng signal để truyền danh sách tác vụ?

Nếu script gửi USR1 liên tiếp nhiều lần khi process đang chặn hoặc bận, các standard signals cùng loại có thể được gộp. Do vậy “gửi 100 lần, handler chạy đúng 100 lần” **không phải cam kết**. Dùng queue, socket, pipe hoặc cơ chế thông điệp đáng tin cậy khi cần bảo toàn mọi event.

## 10. SIGTERM và shutdown có trật tự

Một ứng dụng server thường cần làm những bước như:

1. Không nhận thêm công việc mới.
2. Báo các worker dừng theo quy tắc.
3. Đợi các request đang xử lý hoàn tất trong thời hạn cho phép.
4. Flush log/kết quả đã xác minh.
5. Đóng file, socket, lock và tài nguyên được sở hữu.
6. Trả trạng thái kết thúc phù hợp cho service manager.

~~~mermaid
flowchart TD
    A["Nhận SIGTERM"] --> B["Đánh dấu đang shutdown"]
    B --> C["Dừng nhận job mới"]
    C --> D["Báo worker hiện có hoàn tất hoặc hủy"]
    D --> E{"Hết thời hạn shutdown?"}
    E -->|Chưa| F["Đợi/thu trạng thái worker"]
    E -->|Rồi| G["Ghi nhận timeout và áp chính sách escalations"]
    F --> H["Flush dữ liệu, đóng tài nguyên"]
    G --> H
    H --> I["Trả exit status tới caller"]
~~~

Không phải mọi ứng dụng đều có thể cleanup trong mọi signal context. Một chương trình C có thể cần handler chỉ **đặt cờ** rồi chuyển việc dọn dẹp sang vòng lặp chính; một Bash script có thể xử lý trong trap nhưng cũng bị giới hạn bởi việc chờ external command.

### 10.1. SIGTERM không phải “đợi 30 giây”

Một số hệ điều phối như container runtime, scheduler hoặc service manager có thể áp **grace period** trước khi dùng biện pháp mạnh hơn. Thời hạn là **chính sách của hệ điều phối**, không phải đặc tính cố định của SIGTERM.

Vì vậy người viết ứng dụng không được mặc định có 30 giây hay một khoảng cụ thể sau khi nhận TERM. Cần biết đúng cấu hình của môi trường và đảm bảo bước cleanup chính yếu có thể hoàn tất hoặc khôi phục khi bị dừng giữa chừng.

### 10.2. Khi nào buộc dùng SIGKILL?

Nếu process không phản hồi yêu cầu dừng trong một giới hạn được xác định, process manager có thể dùng SIGKILL làm biện pháp cuối. SIGKILL **không thể chạy handler cleanup** của process đích.

Các hệ quả có thể gồm: output dở dang, file tạm, lock ở tầng ứng dụng, transaction đang dang dở hoặc công việc cần retry. Những lock/kernel resources nhất định được OS thu hồi khi process chết, nhưng **không có nghĩa dữ liệu nghiệp vụ đã an toàn**.

Đừng dùng <code>kill -9</code> như lựa chọn đầu tiên chỉ vì SIGTERM chưa cho thấy kết quả tức thì. Trước hết xác định tiến trình đích, quyền sở hữu, trạng thái và cơ chế shutdown được thiết kế.

## 11. SIGINT và tương tác với Ctrl+C trong Bash

SIGINT thường đến từ terminal khi người dùng nhấn Ctrl+C, nhưng một process cũng có thể gửi SIGINT qua API cho process được phép.

### 11.1. SIGINT có thể tới cả shell và child

Trong terminal có job control, foreground job thường nằm trong process group riêng. Khi chạy:

~~~bash
sleep 30
~~~

rồi nhấn Ctrl+C, terminal thường gửi SIGINT tới foreground group của <code>sleep</code>. Shell tương tác chờ và lấy lại quyền điều khiển terminal; shell **không nhất thiết bị kết thúc** như một child trong group đó.

Với shell script không tương tác chạy ở foreground, cách phân nhóm và việc Bash đang đợi child ảnh hưởng handler/trạng thái nhận được. Không nên dùng ví dụ Ctrl+C của shell tương tác để kết luận trap INT luôn chạy ngay trong mọi script.

### 11.2. Một handler INT chỉ in log không nhất thiết kết thúc script

~~~bash
on_int() {
    printf 'Da nhan SIGINT\n' >&2
}
trap on_int INT
~~~

Handler trên **chưa gọi <code>exit</code>**. Khi tín hiệu được xử lý, shell có thể tiếp tục các lệnh sau thay vì dừng. Đó có thể là ý định đúng trong ứng dụng tương tác, nhưng đối với job CI bị hủy có thể gây nhầm rằng job vẫn tiếp tục hoàn tất.

Nếu cần dừng khi nhận INT:

~~~bash
on_int() {
    printf 'Dang huy cong viec\n' >&2
    exit 130
}
trap on_int INT
~~~

Giá trị 130 ở đây là **chính sách exit status của script** phù hợp quy ước Bash thường gặp với SIGINT số 2, không phải bắt buộc mọi ứng dụng phải chọn đúng mã này.

## 12. SIGCHLD: vì sao cha phải quản lý tiến trình con?

Trên Unix, khi child thay đổi trạng thái (đặc biệt kết thúc), kernel có thể thông báo cho parent bằng **SIGCHLD**. Nhưng tín hiệu này **không mang đủ một hàng đợi trạng thái từng child** cho mọi trường hợp.

Nếu parent có nhiều child, một lần handler được gọi không bảo đảm chỉ có đúng **một child** đã hoàn thành. Trong ứng dụng C/POSIX, parent thường lặp <code>waitpid(..., WNOHANG)</code> khi thích hợp để thu hồi tất cả child đã sẵn sàng, tránh zombie.

### 12.1. Zombie: process đã chết nhưng status chưa được thu hồi

Một zombie là child **đã kết thúc thực thi** nhưng kernel còn giữ thông tin tối thiểu để parent thu exit status. Nó không còn làm công việc nghiệp vụ; gửi SIGKILL vào zombie không giải quyết được việc parent chưa reap.

~~~mermaid
flowchart TD
    A["Child đang chạy"] -->|"exit hoặc bị kết thúc"| B["Thông tin exit status tồn tại"]
    B -->|"Parent chưa reap"| C["Có thể thành zombie"]
    C -->|"Parent wait/reap"| D["Entry zombie được dọn"]
    B -->|"Parent reap kịp"| D
~~~

Nếu parent chết, OS có cơ chế **reparenting/reaping** thông qua reaper/init/subreaper phù hợp. Trên Linux container, không phải mọi child đều chuyển thẳng về PID 1 của host; cần xét PID namespace và supervisor.

### 12.2. Trong Bash, thường dùng wait thay vì tự xử lý SIGCHLD

~~~bash
bash -c 'sleep 1; exit 7' &
child_pid=$!

if wait "$child_pid"; then
    printf 'Child thanh cong\n'
else
    rc=$?
    printf 'Child returned %s\n' "$rc" >&2
fi
~~~

Bash đã có cơ chế theo dõi child/job. Với script đơn giản, **lưu PID và đợi bằng <code>wait</code>** đáng tin hơn tự tạo trap SIGCHLD rồi suy rằng mỗi signal ứng với một child.

Trap <code>SIGCHLD</code> trong Bash có thể phức tạp vì shell cũng xử lý chờ process và phát sinh sự kiện child từ nhiều lời gọi bên trong. Không khuyến nghị cài SIGCHLD trap chung chỉ để đếm số worker nếu chưa hiểu cơ chế reaping/job table của shell.

### 12.3. wait không đợi mọi process cháu tùy ý

Shell chỉ <code>wait</code> được những child/job mà **chính shell đó có quyền/theo dõi** theo ngữ nghĩa của shell; không thể lấy PID cháu bất kỳ ở hệ thống rồi mặc định Bash <code>wait</code> nó như một child trực tiếp.

Khi child tự khởi chạy worker khác, child đó phải quản lý descendants của chính nó hoặc bạn cần supervisor với cơ chế theo dõi nhóm công việc. PID/PPID chỉ là quan hệ quan sát, **không tự biến mọi descendant thành child được Bash cha quản lý**.

## 13. SIGPIPE: khi bên đọc đã đóng đường ống

Khi một process ghi vào pipe nhưng không còn process nào giữ đầu đọc phù hợp, kernel có thể phát **SIGPIPE** tới process ghi. Hành vi mặc định thường kết thúc process; nếu signal được ignore/handle, thao tác ghi có thể thất bại với lỗi như <code>EPIPE</code>.

Ví dụ trên Unix có <code>yes</code> và <code>head</code>:

~~~bash
(
    set -o pipefail
    yes | head -n 3
    rc=$?
    printf 'Pipeline status=%s\n' "$rc"
)
~~~

<code>head</code> lấy đủ ba dòng rồi đóng đầu đọc. Producer <code>yes</code> có thể tiếp tục ghi, gặp SIGPIPE và kết thúc. Bash trên Linux thường biểu diễn SIGPIPE số 13 thành status **141** (128 + 13). Nhưng thời điểm/chẩn đoán/mã cụ thể có thể khác theo hệ thống và chương trình.

**Không chạy <code>yes</code> đơn lẻ**, vì nó tạo output không giới hạn. Pipeline trên chỉ dùng để hiểu consumer dừng sớm, không phải một cách benchmark.

### 13.1. SIGPIPE là lỗi hay hành vi mong muốn?

- Nếu mục tiêu của bạn là **chỉ lấy ba dòng đầu**, consumer dừng sớm có thể hoàn toàn đúng nghiệp vụ.
- Nếu producer cần ghi **toàn bộ file báo cáo** thì broken pipe cho thấy đầu ra có nguy cơ bị cắt.
- Nếu consumer dừng vì **lỗi parse hoặc lỗi I/O**, SIGPIPE của producer có thể là **hậu quả**, không phải nguyên nhân đầu tiên.

Không thêm quy tắc “bỏ qua mọi mã 141” cho tất cả pipeline. Hãy xác định giao thức producer/consumer, kiểm tra trạng thái từng chặng nếu cần, và phân biệt dừng sớm có chủ đích với hỏng dữ liệu.

### 13.2. stderr và SIGPIPE là hai kênh khác nhau

SIGPIPE không phải một thông báo được tự động viết vào stderr. Có process bị SIGPIPE rồi thoát **không in thông báo nào**; có runtime lại log “Broken pipe” khi thao tác ghi trả lỗi.

Nếu stdout là dữ liệu CSV/JSON/binary, đừng gộp stderr vào pipe chỉ để quan sát lỗi; có thể làm hỏng dữ liệu. Để chẩn đoán, lưu **mã thoát** và stderr riêng.

## 14. SIGSTOP, SIGTSTP và SIGCONT: tạm dừng khác với kết thúc

| Signal | Hành vi | Có thể thay handler? |
| --- | --- | --- |
| <code>SIGTSTP</code> | Yêu cầu dừng, thường do Ctrl+Z | Có thể bắt/ignore theo quy tắc OS |
| <code>SIGSTOP</code> | Bắt buộc dừng | **Không** thể bắt, ignore hoặc block |
| <code>SIGCONT</code> | Cho phép process bị dừng tiếp tục | Có thể đặt xử lý trong những trường hợp phù hợp |

Một bài tập giới hạn vào child do chính bạn tạo:

~~~bash
sleep 5 &
child_pid=$!

kill -STOP "$child_pid"
printf 'Da yeu cau stop PID=%s\n' "$child_pid"

ps -o pid,ppid,stat,comm -p "$child_pid"

kill -CONT "$child_pid"
wait "$child_pid"
printf 'Child status=%s\n' "$?"
~~~

Trên Linux, cột <code>STAT</code> có thể hiển thị <code>T</code> khi process đang bị stop. Vì trạng thái thay đổi theo lịch OS, <code>ps</code> chỉ là **ảnh chụp**, không bảo đảm bắt được mọi chuyển tiếp.

**STOP không phải shutdown**: process bị dừng chưa giải phóng file và chưa chạy cleanup; khi được CONT, nó có thể tiếp tục công việc cũ. Gửi TERM trong lúc process còn bị stop cũng không bảo đảm handler chạy ngay trong user space.

### 14.1. SIGQUIT và core dump

Trên nhiều terminal Unix, Ctrl+\ có thể gửi **SIGQUIT** tới foreground process group. Hành vi mặc định thường là kết thúc và có thể tạo **core dump** nếu hệ thống cho phép.

Core dump có thể chứa dữ liệu nhạy cảm trong bộ nhớ. Không thử tạo core dump của dịch vụ thật chỉ để học signal; nếu cần debug, dùng môi trường kiểm thử có quy định lưu/xóa dữ liệu rõ ràng.

## 15. Mã thoát của kill khác mã thoát của process đích

Bạn cần phân biệt ba trạng thái:

1. **<code>kill</code> thành công hay không:** yêu cầu signal được gửi/được chấp nhận theo quyền và danh tính.
2. **Process đích đã kết thúc ra sao:** status do parent thu với <code>wait</code>, hoặc do supervisor báo.
3. **Job/script điều phối kết thúc ra sao:** caller có thể tự trả mã khác status của child nếu không truyền lại đúng.

~~~bash
sleep 30 &
child_pid=$!

kill -TERM "$child_pid"
send_rc=$?

if wait "$child_pid"; then
    child_rc=0
else
    child_rc=$?
fi

printf 'kill status=%s\n' "$send_rc"
printf 'child status=%s\n' "$child_rc"
~~~

<code>send_rc=0</code> không chứng minh child đã cleanup xong. Với <code>sleep</code> nhận SIGTERM mặc định, <code>child_rc</code> thường khác 0, vì process bị tín hiệu kết thúc.

### 15.1. $? có thể bị ghi đè ngay bởi lệnh log

~~~bash
bash -c 'exit 7'
printf 'Da chay xong\n'
printf 'Status doc muon=%s\n' "$?"
~~~

Lúc này dòng cuối thường đọc status của <code>printf</code> đứng trước nó, không phải status Bash con. Phải **sao chép mã ngay khi process/lệnh vừa kết thúc**:

~~~bash
bash -c 'exit 7'
rc=$?
printf 'Status=%s\n' "$rc"
~~~

Nếu dùng <code>set -e</code>, hãy đặt lời gọi có thể lỗi trong cấu trúc điều kiện thích hợp để script không dừng trước khi thu mã.

### 15.2. Pipeline có thể che lỗi chặng đầu

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'First=%s Last=%s\n' "${codes[0]}" "${codes[1]}"
~~~

Bash mặc định thường lấy status **chặng cuối** làm status chung của pipeline. <code>PIPESTATUS</code> giữ trạng thái từng chặng của foreground pipeline vừa hoàn thành; **sao chép nó ngay** trước khi gọi thêm lệnh khác.

~~~bash
(
    set -o pipefail
    false | true
    rc=$?
    printf 'With pipefail=%s\n' "$rc"
)
~~~

Trong Bash, <code>pipefail</code> khiến pipeline phản ánh mã khác 0 của chặng thất bại ngoài cùng bên phải, hoặc 0 nếu tất cả thành công. Khi producer bị SIGPIPE, kết quả tổng có thể thay đổi tùy lựa chọn bật/tắt <code>pipefail</code>.

### 15.3. Đừng suy ra nguyên nhân chỉ từ mã 128+n

Bash trên Unix thường trả status lớn hơn 128 khi child bị signal kết thúc, hay được mô tả là 128 + số signal. Nhưng:

- Số hiệu signal phụ thuộc nền tảng.
- Một chương trình có thể chủ động <code>exit</code> đúng con số đó.
- Process bắt signal có thể tự chọn mã thoát khác.
- Service manager có thể có báo cáo trạng thái chi tiết hơn.

Khi vận hành, dựa trên **mã + log + loại signal + hợp đồng ứng dụng**; không tự gán mọi mã 143 thành “bị TERM” trong mọi trường hợp.

## 16. Ví dụ cleanup Bash: một child, mã thoát rõ và không kill theo tên

Đoạn script dưới đây minh họa **quản lý một background child** do chính script tạo, xử lý INT/TERM và cố thu hồi child trước khi thoát:

~~~bash
#!/usr/bin/env bash

set -u
child_pid=''

cleanup() {
    local original_rc=$?
    trap - EXIT

    if [[ -n $child_pid ]]; then
        # Chi yeu cau dung child do script tao.
        kill -TERM "$child_pid" 2>/dev/null || true
        wait "$child_pid" 2>/dev/null || true
    fi

    exit "$original_rc"
}

on_term() {
    printf 'Nhan TERM; bat dau shutdown\n' >&2
    exit 143
}

on_int() {
    printf 'Nhan INT; huy cong viec\n' >&2
    exit 130
}

trap cleanup EXIT
trap on_term TERM
trap on_int INT

sleep 5 &
child_pid=$!

if wait "$child_pid"; then
    child_pid=''
    printf 'Worker da hoan thanh\n'
    exit 0
else
    rc=$?
    child_pid=''
    printf 'Worker ket thuc voi status=%s\n' "$rc" >&2
    exit "$rc"
fi
~~~

**Điểm đáng học:**

1. <code>child_pid</code> chỉ được lấy từ <code>$!</code> của một child do script **vừa khởi chạy**, không tìm PID theo tên toàn hệ thống.
2. <code>trap cleanup EXIT</code> gom công việc cleanup cho những đường kết thúc mà Bash cho phép trap chạy.
3. Handler TERM/INT chủ động chọn **mã thoát 143/130** theo quy ước Bash đang áp dụng; đây là quyết định của script.
4. <code>original_rc=$?</code> lưu trạng thái trước khi những lệnh cleanup khác có thể làm thay đổi nó.
5. <code>trap - EXIT</code> trong handler tránh handler tự gọi lại khi có <code>exit</code> bên trong.
6. Sau một lần <code>wait</code> đã xử lý child, script đặt <code>child_pid=''</code> để không gửi tín hiệu tới PID đã được thu hồi.
7. Việc <code>kill</code>/<code>wait</code> trong cleanup có thể trả lỗi khi child đã kết thúc; chúng được bỏ qua có chủ đích vì cleanup cố gắng tối đa, không phải vì job chính thành công.

**Giới hạn quan trọng:** khi shell đang đợi process, tín hiệu và trap có thể có độ trễ theo ngữ nghĩa Bash. Nếu child ignore TERM hoặc mắc kẹt trong thao tác không đáp ứng signal, <code>wait</code> có thể không hoàn tất như kỳ vọng. Mẫu này **không có timeout/escalation**, cũng **không dừng mọi process cháu** mà child có thể tạo.

Không sử dụng nó như một supervisor production đầy đủ. Muốn quản lý trọn cây process, hãy thiết kế process group/cgroup/service manager hoặc launcher có contract cụ thể và kiểm thử trên hệ đích.

### 16.1. Vì sao không đặt kill -9 ngay đầu cleanup?

SIGKILL không thể bị process đích bắt để flush output, đóng kết nối, hoàn tất transaction hay dọn state. Vì vậy, khi ứng dụng có handler TERM, **gửi TERM trước và chờ trong thời hạn hợp lý** thường cho kết quả an toàn hơn.

Nếu quá hạn, việc escalation phải do **cơ chế nắm ownership và trạng thái process** thực hiện. Một PID được lưu từ lâu có thể bị tái sử dụng; gửi KILL tới ID không kiểm chứng có thể ảnh hưởng process khác.

### 16.2. Vì sao EXIT trap vẫn chưa đủ?

Một signal có thể khiến shell kết thúc qua đường mà code cleanup bạn giả định **không chạy**, đặc biệt SIGKILL. Bắt TERM/INT riêng cho phép script xác định chính sách hủy, nhưng nó không giải quyết sự cố kernel crash, power loss hoặc child không đáp ứng.

Cần thêm thiết kế phục hồi dữ liệu, giới hạn thời gian và quản lý process bên ngoài script cho các workflow quan trọng.

## 17. Graceful shutdown, deadline và escalation

Một workflow đáng tin cậy nên có nhiều giai đoạn:

~~~mermaid
flowchart TD
    A["Nhận yêu cầu shutdown"] --> B["Đánh dấu dừng nhận việc mới"]
    B --> C["Báo worker/child kết thúc"]
    C --> D{"Các worker đã xong?"}
    D -->|Có| E["Thu status, flush, đóng tài nguyên"]
    D -->|Chưa| F{"Hết deadline?"}
    F -->|Chưa| D
    F -->|Rồi| G["Áp chính sách escalation có kiểm soát"]
    G --> E
    E --> H["Đặt trạng thái hoàn tất/hủy và exit"]
~~~

| Bước | Mục tiêu | Cần quan sát |
| --- | --- | --- |
| Ngừng nhận việc | Không tạo thêm nhiệm vụ đang dang dở | Hàng đợi/tác vụ mới bị từ chối |
| Báo dừng | Cho child có cơ hội hoàn tất | Handler TERM hoặc giao thức riêng |
| Đợi | Không bỏ qua child đang chạy | Wait/status từng child |
| Giới hạn chờ | Tránh job treo vô thời hạn | Deadline từ điều phối |
| Escalation | Dừng worker không đáp ứng | Ownership, phạm vi group, chính sách |
| Xác minh | Không công bố output dở dang | Kết quả/schema/transaction |
| Dọn/khôi phục | Không để lại tài nguyên vô chủ | File tạm, lock, socket và retry |

**Không có grace period cố định bên trong SIGTERM.** Thời hạn có thể đến từ container runtime, systemd, CI runner hoặc scheduler và khác nhau giữa môi trường.

### 17.1. Idempotency và recovery quan trọng hơn một trap dài

Ngay cả EXIT trap và TERM trap viết tốt đều không chạy được khi process bị SIGKILL, hệ điều hành crash hoặc mất điện. Workflow an toàn cần:

- Ghi file output vào **vùng tạm riêng**; chỉ công bố sau khi kiểm tra hoàn tất.
- Có thể **retry** mà không tạo bản ghi trùng hoặc phá dữ liệu (*idempotency*).
- Lock/lease có cách hết hạn hoặc thu hồi khi process biến mất.
- Transaction quan trọng do hệ thống lưu trữ quản lý, không chỉ do signal handler.
- Ghi trạng thái đủ để biết bước nào hoàn thành và bước nào cần chạy lại.

**Trap là cơ hội cleanup, không phải bảo đảm mọi thứ luôn được dọn.**

## 18. SIGHUP, terminal và dịch vụ chạy nền

**SIGHUP** bắt nguồn từ cơ chế *hangup* của terminal/session. Nhiều daemon Unix tự quy ước **HUP = reload configuration**; nhưng đó là hợp đồng **của từng ứng dụng**, không phải ngữ nghĩa chung của POSIX.

Ví dụ chỉ mang tính mô tả:

~~~bash
# Chi dung khi tai lieu cua ung dung da xac nhan HUP=reload:
# kill -HUP "$service_pid"
~~~

Một chương trình không có handler HUP có thể bị kết thúc theo disposition mặc định. Do đó **không thử HUP với dịch vụ thật** khi chưa hiểu nó sẽ làm gì.

### 18.1. nohup không phải service manager

~~~bash
nohup some_long_task > './task.log' 2>&1 &
task_pid=$!
~~~

<code>nohup</code> thường giúp chương trình được gọi **ignore SIGHUP**. Nhưng:

- Chạy nền không bảo đảm sống qua mọi chính sách đóng terminal/session.
- Không có tự động restart, health check hay retry từ <code>nohup</code>.
- SIGTERM/SIGKILL hoặc shutdown hệ thống vẫn có thể kết thúc job.
- Program có thể tự lỗi, hết disk hoặc gặp race mà không có ai theo dõi.
- Log redirect chỉ lưu đầu ra, không biến process thành dịch vụ có vòng đời chuẩn.

Đây là cú pháp minh họa. <code>some_long_task</code> không phải executable mặc định tồn tại. Với công việc dài hạn, dùng **service manager/scheduler/supervisor** thích hợp.

### 18.2. PID 1 trong container không xử lý tín hiệu giống mọi process thường

Trong container Linux, entrypoint rất quan trọng đối với việc **nhận tín hiệu**, **chuyển tín hiệu đến service** và **thu hồi child đã kết thúc**. PID 1 trong PID namespace có một số hành vi xử lý signal mặc định đặc biệt; một shell wrapper chạy ở PID 1 nhưng không forward signal/reap child có thể làm shutdown không sạch.

Một mẫu entrypoint một service:

~~~bash
#!/usr/bin/env bash

# Chuan bi tham so va environment, sau do:
exec my_server --config './server.conf'
~~~

Khi <code>exec</code> thành công, process chạy server thay thế shell entrypoint và **giữ cùng PID**. Điều này có thể làm tín hiệu từ runtime đến thẳng server mà không qua shell trung gian.

**Không phải giải pháp cho mọi container.** Nếu server có nhiều worker hoặc child, vẫn cần reaping và signal handling. Với workflow đa process, một init nhỏ hoặc supervisor rõ ràng có thể cần thiết. Cần kiểm thử TERM, timeout và cleanup trong đúng container/runtime.

## 19. Điều khiển signal trên hệ khác Unix: PowerShell/Windows

**Unix signals** thuộc mô hình POSIX và cơ chế OS tương ứng. Windows có process/console control events, termination API và Job Objects khác, **không nên coi Windows là Unix chỉ vì shell có lệnh tên giống nhau**.

| Mục tiêu | Bash trên Unix | PowerShell trên Windows |
| --- | --- | --- |
| Yêu cầu dừng một process | Gửi tín hiệu như SIGTERM nếu được phép | API/process control phù hợp; <code>Stop-Process</code> không đồng nghĩa SIGTERM POSIX |
| Ngắt từ terminal | Ctrl+C thường gửi SIGINT tới foreground group | Console control events và hành vi host riêng |
| Dừng/tạm tiếp tục | SIGSTOP/SIGTSTP/SIGCONT | API và cơ chế điều khiển Windows khác |
| Nhận kết quả child | Bash <code>wait</code>, <code>$?</code> | Process handle/ExitCode, <code>$LASTEXITCODE</code> cho native |
| Dọn nhóm process | Process group/session/cgroup/supervisor | Windows Job Objects/service/process manager khi được cấu hình |
| Script cleanup | Bash <code>trap</code> | <code>try/finally</code>, sự kiện host và quản lý child phù hợp |

### 19.1. PowerShell trên Unix vẫn phải phân biệt tầng OS

Khi <code>pwsh</code> chạy trên Linux/macOS, nó là một process trên hệ Unix, có thể nhận signal theo cơ chế OS. Nhưng code PowerShell script không dùng <code>trap</code> của Bash; PowerShell có **cơ chế xử lý ngắt/termination riêng**, và việc chuyển SIGTERM thành một <code>finally</code> được thực thi không được bảo đảm trong mọi kiểu shutdown.

Không tự chuyển một script Bash cleanup bằng cách thay chữ <code>trap</code> thành <code>finally</code> mà không kiểm thử termination, process child và chính sách host.

### 19.2. try/finally PowerShell không bắt được mọi cách kill process

Ví dụ:

~~~powershell
try {
    Write-Output 'Bat dau cong viec'
}
finally {
    Write-Output 'Cleanup trong duong dieu khien PowerShell'
}
~~~

<code>finally</code> hữu ích khi luồng điều khiển PowerShell đi qua các trường hợp cho phép khối này chạy, nhưng **không bảo đảm thực thi nếu process bị cưỡng chế kết thúc** (tương tự vấn đề SIGKILL bên Unix).

Với external process trong PowerShell, hãy giữ Process handle/ID từ nơi spawn, và dùng cơ chế dừng, chờ, timeout của hệ đích thay vì tìm process theo tên rồi hủy hàng loạt.

## 20. Bảng chẩn đoán lỗi liên quan tín hiệu

Khi một job không dừng, dừng quá sớm hoặc báo mã lạ, hãy xác định **tầng phát sinh sự kiện** thay vì thêm <code>kill -9</code> ngay.

| Triệu chứng | Giả thuyết thường gặp | Cách kiểm tra an toàn |
| --- | --- | --- |
| Ctrl+C dừng cả pipeline | SIGINT gửi tới foreground process group | Xem PGID/job control và cách shell tạo pipeline |
| Ctrl+C dừng child nhưng shell vẫn chạy | Shell tương tác không thuộc foreground group của child | Quan sát PID/PGID; đây có thể là hành vi đúng |
| SIGTERM gửi thành công nhưng process vẫn sống | Process có handler, ignore signal, đang stop hoặc cleanup chậm | Quan sát trạng thái, logs, hợp đồng shutdown và deadline |
| Process không in chẩn đoán nhưng status khác 0 | Bị signal kết thúc hoặc chương trình tự trả lỗi | Thu status bằng wait, đối chiếu log và hợp đồng |
| Bash trap TERM chạy trễ | Shell đang đợi foreground command hoặc xử lý trap ở điểm an toàn | Thử với child nền được wait; không chỉ trap rồi đợi một lệnh foreground |
| Đã dừng PID cha nhưng process cháu còn | Quan hệ cha–con không tự buộc descendant cùng kết thúc | Thiết kế supervisor/process group thuộc quyền quản lý |
| <code>kill -0</code> thành công nhưng job không tiến triển | Process có thể sleeping/stopped/zombie hoặc không phải job cũ | Xem state, start time, handle và health check |
| <code>kill -0</code> thất bại | PID đã biến mất hoặc không có quyền | Đọc stderr, quyền user/namespace; không suy đoán duy nhất |
| <code>yes &#124; head</code> trả 141 với pipefail | Producer bị SIGPIPE do consumer đóng sớm | Xét nghiệp vụ consumer cố ý dừng hay gặp lỗi |
| Job có nhiều zombie | Parent chưa thu hồi child đúng cách | Kiểm tra wait/reaping và PID 1/subreaper |
| EXIT trap không chạy | Process bị SIGKILL, crash hoặc đường kết thúc khác dự kiến | Thiết kế recovery ngoài process, không dựa một trap duy nhất |
| Shell tự trả 0 dù child bị TERM | Parent không truyền lại child status; lệnh log thay đổi <code>$?</code> | Lưu mã ngay sau wait và kiểm tra exit script |
| Service không reload khi HUP | Ứng dụng không quy ước HUP là reload, hoặc handler thất bại | Đọc tài liệu ứng dụng; không gửi HUP thử bừa |
| Job PowerShell bị Stop-Process nhưng child vẫn tồn tại | Windows không tự kill mọi descendant theo ParentProcessId | Dùng supervisor/Job Object được cấu hình đúng |

### 20.1. Quy trình điều tra từng lớp

1. **Xác định chính xác command và shell**: Bash, POSIX sh, PowerShell hay service manager?
2. **Lấy thông tin tiến trình**: PID, PPID, PGID, SID, start time và trạng thái ở thời điểm quan sát.
3. **Xác định ai phát tín hiệu**: terminal, script, kernel, container runtime hay người vận hành?
4. **Xác định đích nhận**: một PID, một process group, child của script hay process khác?
5. **Đọc disposition/handler theo ứng dụng**: signal được ignore, bắt hay giữ mặc định?
6. **Kiểm tra trạng thái process**: running, sleeping, stopped, zombie, đã exit hay reparented?
7. **Thu đúng status**: <code>wait</code> cho child đang sở hữu; không dùng mã của lệnh <code>printf</code> sau đó.
8. **Kiểm tra stdout/stderr riêng**: log cảnh báo không thay exit status; signal không tự sinh log.
9. **Xác định deadline và phạm vi cleanup**: có child/grandchild nào cần dừng?
10. **Thử lại trong môi trường kiểm soát** với child ngắn do bạn tự tạo trước khi áp biện pháp lên dịch vụ thật.

Trên Linux với procps-ng, ví dụ xem một PID **đã được xác minh**:

~~~bash
ps -o pid,ppid,pgid,sid,stat,comm -p "$known_pid"
~~~

Trong các hệ có <code>pstree</code>:

~~~bash
pstree -ap "$known_pid"
~~~

Các tiện ích/cột này không portable tuyệt đối giữa Linux, macOS và BSD. **Không dùng ảnh chụp <code>ps</code> như bằng chứng PID sẽ tiếp tục chỉ đúng process đó ở thời điểm gửi signal sau này.**

## 21. Bài tập thực hành có đáp án định hướng

Các bài dưới đây dùng **child do người học tự tạo**, hoặc chỉ phân tích mã giả. Không gửi signal tới PID dịch vụ, tiến trình của người khác hoặc process group không xác minh.

### Bài 1. Phân biệt SIGTERM và SIGKILL

**Câu hỏi:** vì sao một ứng dụng cần flush dữ liệu nên nhận SIGTERM trước, thay vì luôn nhận SIGKILL? Có thể bắt SIGKILL để ghi log cuối cùng không?

**Đáp án:** TERM có thể được bắt để ứng dụng cleanup có trật tự. SIGKILL không thể bắt, ignore hoặc block; không thể dựa vào handler bên trong process để ghi log hoặc commit transaction sau khi bị SIGKILL. Muốn bảo toàn dữ liệu cần thêm recovery/idempotency.

### Bài 2. Tự gửi một signal cho script Bash

Tạo một script thử nghiệm với nội dung:

~~~bash
#!/usr/bin/env bash

on_usr1() {
    printf 'Received USR1\n'
}
trap on_usr1 USR1

kill -USR1 "$BASHPID"
printf 'Still running\n'
~~~

**Câu hỏi:** nếu có handler, script thường làm gì sau khi nhận USR1? Nếu bỏ handler thì sao?

**Đáp án:** với handler, Bash chạy function và thường tiếp tục đến dòng <code>Still running</code>. Nếu bỏ handler, hành vi mặc định của SIGUSR1 thường kết thúc process. Bởi vậy không gửi USR1 tới process không biết hợp đồng.

### Bài 3. kill thành công khác child thành công

~~~bash
sleep 20 &
pid=$!

kill -TERM "$pid"
send_rc=$?

wait "$pid"
child_rc=$?

printf 'send=%s child=%s\n' "$send_rc" "$child_rc"
~~~

**Câu hỏi:** tại sao <code>send</code> có thể là 0 trong khi <code>child</code> khác 0?

**Đáp án:** <code>send</code> chỉ báo kết quả của lời gọi gửi tín hiệu; <code>child</code> là trạng thái tiến trình đích, thường phản ánh việc <code>sleep</code> bị SIGTERM kết thúc. Mã cụ thể có thể khác theo hệ.

### Bài 4. Trap và mã thoát gốc

~~~bash
cleanup() {
    local rc=$?
    printf 'Cleanup with previous status=%s\n' "$rc" >&2
    return "$rc"
}
trap cleanup EXIT

bash -c 'exit 9'
~~~

**Câu hỏi:** vì sao phải lưu <code>$?</code> trước khi in log? Nếu thay lệnh cuối bằng <code>printf</code> trước khi thoát thì sao?

**Đáp án:** một lệnh in log có thể thay status mà handler đọc. Cần lưu trạng thái lỗi ngay để không kết luận sai rằng công việc đã thành công.

### Bài 5. SIGPIPE và consumer dừng sớm

~~~bash
(
    set -o pipefail
    yes | head -n 2
    printf 'Status=%s\n' "$?"
)
~~~

**Câu hỏi:** vì sao status có thể khác 0 trong khi hai dòng đã được in?

**Đáp án:** <code>head</code> dừng sau hai dòng; producer <code>yes</code> vẫn có thể ghi và nhận SIGPIPE. <code>pipefail</code> phản ánh mã chặng bị lỗi. Xét theo yêu cầu “hai dòng đầu”, đây có thể là kết thúc sớm hợp lệ nhưng vẫn cần hiểu status.

### Bài 6. Vì sao Ctrl+C có thể ảnh hưởng nhiều process?

Giả sử một shell tương tác chạy một pipeline foreground gồm ba executable. **Câu hỏi:** Ctrl+C thường gửi SIGINT đến **PID duy nhất** hay đến **foreground process group**?

**Đáp án:** thông thường terminal driver gửi SIGINT tới foreground process group, có thể gồm cả ba chặng. Một PID và một PGID có vai trò khác nhau; quan hệ pipe cũng khác quan hệ cha–con.

### Bài 7. STOP khác TERM

~~~bash
sleep 5 &
pid=$!

kill -STOP "$pid"
kill -CONT "$pid"
wait "$pid"
~~~

**Câu hỏi:** sau STOP có phải child đã kết thúc và thu hồi tài nguyên chưa?

**Đáp án:** không. STOP dừng việc thực thi; CONT cho tiếp tục. Script vẫn cần <code>wait</code> để thu trạng thái khi child kết thúc thật sự.

### Bài 8. Zombie và SIGCHLD

Một ứng dụng C tạo ba child, cả ba kết thúc gần như đồng thời, nhưng parent mới chỉ nhận một lần SIGCHLD.

**Câu hỏi:** có thể kết luận chỉ có một child đã chết không?

**Đáp án:** không. Standard signals có thể bị gộp; parent cần dùng cơ chế waitpid/reaping thích hợp để thu tất cả child đã hoàn tất. Trong Bash script đơn giản, nên dùng <code>wait</code> cho các job/child được theo dõi thay vì coi mỗi SIGCHLD là một record.

### Bài 9. Child cháu còn sống sau khi cha dừng

Script A tạo worker B; B tạo C rồi thoát. A còn giữ PID của B và gửi TERM vào PID đó.

**Câu hỏi:** có đảm bảo C cũng dừng không?

**Đáp án:** không. PPID/quan hệ cây không tự truyền TERM tới mọi descendant. C có thể bị reparent hoặc còn thuộc group/session khác; cần supervisor/cơ chế quản lý nhóm phù hợp được thiết kế từ đầu.

### Bài 10. TERM trong container

Một container chạy Bash wrapper làm PID 1. Wrapper khởi động server nhưng không dùng <code>exec</code>, không forward TERM và không reap child.

**Câu hỏi:** những vấn đề nào có thể xảy ra khi runtime yêu cầu dừng container?

**Đáp án:** server có thể không nhận TERM đúng lúc, không cleanup, hoặc các child chết bị bỏ lại chờ reaping; tới deadline runtime có thể buộc kết thúc. Cần kiểm tra PID 1, signal handling, entrypoint <code>exec</code>/forwarding và cơ chế init/supervisor.

### Bài 11. HUP có luôn reload?

**Câu hỏi:** một daemon A sử dụng SIGHUP để reload config. Có được dùng <code>kill -HUP</code> cho daemon B rồi khẳng định nó reload giống A không?

**Đáp án:** không. HUP có disposition mặc định và mỗi ứng dụng tự quyết định handler; một ứng dụng không xử lý HUP có thể kết thúc.

### Bài 12. Tại sao không dùng kill -0 để kiểm tra health?

**Câu hỏi:** <code>kill -0 PID</code> thành công có chứng minh server đang phản hồi request không?

**Đáp án:** không. Process có thể đang chờ, stopped, zombie hoặc không còn là process cũ do PID reuse. Health check nên kiểm tra giao diện nghiệp vụ/metrics thực tế; kill -0 chỉ cho một dấu hiệu tồn tại/quyền ở thời điểm kiểm tra.

## 22. Tình huống tổng hợp: hủy tác vụ tạo báo cáo trong CI

Giả sử hệ thống CI có ba thành phần:

~~~mermaid
flowchart TD
    C["CI runner / supervisor"] --> P["Bash script tạo báo cáo"]
    P --> W["Worker biến đổi dữ liệu"]
    W --> F["File tạm / output"]
    C -.->|"Yêu cầu shutdown"| P
    P -.->|"TERM / stop protocol"| W
    P --> R["Wait / xác minh status"]
    R --> V{"Output hoàn chỉnh?"}
    V -->|Có| O["Công bố báo cáo"]
    V -->|Không| X["Ghi trạng thái bị hủy và rollback/retry"]
~~~

**Yêu cầu vận hành:** khi CI hủy job, báo cáo cũ không được thay bằng file mới ghi dở. Worker phải có cơ hội đóng dữ liệu, nhưng hệ thống không được treo mãi nếu worker không phản hồi.

Phương án thiết kế:

1. Runner có hợp đồng yêu cầu dừng và **deadline** rõ ràng, không dựa vào giả định SIGTERM có khoảng chờ cố định.
2. Bash script lưu PID/handle của worker do chính nó tạo ngay khi spawn, không suy PID từ tên executable.
3. Worker ghi kết quả vào **file tạm riêng**, không ghi trực tiếp đè lên báo cáo đang dùng.
4. Khi nhận TERM, script ngừng nhận việc mới và báo worker dừng theo giao thức của worker; không gửi KILL tức thì.
5. Parent đợi/thu exit status và kiểm tra file tạm. Chỉ công bố kết quả **nếu trạng thái và nội dung đều hợp lệ**.
6. Nếu vượt deadline, runner/supervisor thực hiện escalation **đúng nhóm process được sở hữu**.
7. Khi bị SIGKILL/crash và cleanup không chạy, lần job sau phải phát hiện file tạm cũ, xử lý lock/lease và retry an toàn.
8. Log tách stdout/stderr; **không coi có dòng WARNING ở stderr là trạng thái lỗi** và không để chẩn đoán lọt vào định dạng output.

Ví dụ một **skeleton worker đơn giản**, chỉ làm rõ signal và status:

~~~bash
#!/usr/bin/env bash

worker_pid=''

cleanup() {
    local rc=$?
    trap - EXIT
    if [[ -n $worker_pid ]]; then
        kill -TERM "$worker_pid" 2>/dev/null || true
        wait "$worker_pid" 2>/dev/null || true
    fi
    exit "$rc"
}
trap cleanup EXIT
trap 'printf "Cancel requested\n" >&2; exit 143' TERM

bash -c 'sleep 2; printf "REPORT_READY\n"' &
worker_pid=$!

if wait "$worker_pid"; then
    worker_pid=''
    printf 'Worker completed; validate output before publish\n'
else
    rc=$?
    worker_pid=''
    printf 'Worker failed: %s\n' "$rc" >&2
    exit "$rc"
fi
~~~

**Lưu ý:** ví dụ này chưa ghi file báo cáo, chưa có validation, timeout hay quản lý toàn bộ descendants; nó chỉ là **điểm bắt đầu cho lifecycle của một child**. Không thể đưa nguyên mẫu vào production mà bỏ qua những yêu cầu còn thiếu.

## 23. Checklist thiết kế điều khiển tiến trình an toàn bằng signal

1. **Xác định OS/shell:** Linux, macOS, BSD hay Windows PowerShell? Không áp ngữ nghĩa POSIX cho mọi host.
2. **Chọn đúng loại signal:** TERM để yêu cầu dừng, INT cho ngắt, HUP chỉ khi ứng dụng có hợp đồng reload, KILL là biện pháp cuối.
3. **Biết ai phát signal:** terminal, kernel, runtime, supervisor hay script khác?
4. **Biết đích chính xác:** PID, PGID, session hay child được script theo dõi? Không suy đoán từ tên process.
5. **Không dùng PID quá hạn:** PID reuse có thể khiến kill nhắm sai process.
6. **Kiểm soát permission:** quyền user, namespace, policy và khả năng process đích thực sự nhận tín hiệu.
7. **Hiểu disposition/mask:** không phải signal nào cũng được xử lý ngay hoặc được bắt.
8. **Không dùng standard signal làm queue mất mát bằng 0:** nhiều lần phát có thể gộp khi pending.
9. **Thiết kế TERM handler có trật tự:** dừng nhận việc, yêu cầu worker dừng, đợi, flush và công bố kết quả đúng.
10. **Hiểu Ctrl+C và process group:** foreground group có thể chứa nhiều process chứ không phải một PID.
11. **Đừng coi STOP là exit:** process bị tạm dừng chưa cleanup.
12. **Đừng mặc định HUP=reload:** phải đọc hợp đồng cụ thể của dịch vụ.
13. **Xử lý SIGPIPE theo mục tiêu pipeline:** dừng sớm hợp lệ khác output bị cắt.
14. **Dùng wait để thu child status:** không dựa vào SIGCHLD như bản ghi 1:1.
15. **Phân biệt kill status với child status:** gửi thành công không chứng minh child đã dừng.
16. **Lưu <code>$?</code> ngay:** tránh <code>printf</code> hoặc command khác thay mã cần báo.
17. **Trap đúng tín hiệu:** TERM/INT là signal, <code>EXIT</code> là cơ chế shell và không chạy trong mọi trường hợp.
18. **Cleanup chỉ phạm vi được sở hữu:** không kill process theo tên phổ biến hoặc PGID chưa xác minh.
19. **Có deadline/escalation ngoài process:** không chờ mãi child ignore TERM.
20. **Thiết kế recovery khi trap không chạy:** file tạm, lock, retry, idempotency, transaction.
21. **Thử ca biên:** child đã thoát, TERM tới lúc đang wait, Ctrl+C, pipeline SIGPIPE, worker ignore TERM, PID 1 container.
22. **Quan sát bằng công cụ phù hợp:** <code>ps</code>, <code>pstree</code>, supervisor logs, trạng thái OS, chứ không chỉ một dòng stderr.

---

**Ghi nhớ:** **Signal là cơ chế Unix để thông báo sự kiện và điều khiển tiến trình theo cách bất đồng bộ**, không phải dữ liệu stderr và cũng không tự bảo đảm process đã dừng. **SIGTERM** thường cho phép shutdown có trật tự, **SIGINT** thường gắn với Ctrl+C, **SIGPIPE** xuất hiện khi pipe không còn reader, **SIGCHLD** giúp parent biết child thay đổi trạng thái; **SIGKILL/SIGSTOP** không thể bị process bắt hay bỏ qua. Tín hiệu có thể được gửi tới **PID hoặc process group** theo quyền và phạm vi, trong khi parent–child là một quan hệ khác. Muốn automation đáng tin cậy, hãy **giữ đúng danh tính child, xử lý trap và wait đúng, bảo toàn exit status, có deadline và recovery**, rồi kiểm tra trên chính Unix/shell/service manager mà bạn triển khai.
