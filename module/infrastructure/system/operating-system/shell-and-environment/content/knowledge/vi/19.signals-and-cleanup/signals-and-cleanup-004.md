# trap và các điểm dọn dẹp trong shell phù hợp

## 1. Vì sao script phải nghĩ đến dọn dẹp ngay từ đầu?

Một script tự động hóa có thể tạo tệp trung gian, mở kết nối, giữ khóa, khởi chạy tiến trình con hoặc thay đổi thư mục làm việc. Nếu mọi bước đều thành công, lập trình viên thường nhớ dọn dẹp cuối script. Nhưng thực tế có thể xuất hiện lỗi nửa chừng, người dùng nhấn **Ctrl+C**, bộ chạy CI gửi **SIGTERM**, một lệnh trong pipeline thất bại hoặc script phải trả mã lỗi khác 0 cho chương trình gọi.

**Dọn dẹp** (*cleanup*) là các thao tác đưa những tài nguyên do tác vụ tạo ra về trạng thái thích hợp: đóng/giải phóng tài nguyên, xóa tệp tạm đúng phạm vi, chờ tiến trình con cần thiết, ghi trạng thái hoặc hoàn tác một thay đổi có thể hoàn tác an toàn. Cơ chế **`trap`** trong shell cho phép đăng ký mã được thực thi khi shell nhận những tín hiệu nhất định hoặc khi shell kết thúc theo các điều kiện của triển khai.

Bài thuộc chương **Tín hiệu và dọn dẹp** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Nội dung nối các kỹ năng shell, quoting, biến môi trường, đường dẫn, luồng vào/ra, pipeline, mã thoát, script và kiểm soát tiến trình, đồng thời phân biệt POSIX `sh`, Bash và PowerShell để xây dựng tự động hóa có thể kiểm tra.

### 1.1. Bốn câu hỏi trước khi viết `trap`

1. **Tài nguyên nào thuộc sở hữu script?** Tệp tạm do script tạo khác với tệp đầu vào hoặc log dùng chung.
2. **Dọn dẹp vào thời điểm nào?** Khi kết thúc bình thường, khi gặp lỗi, khi nhận yêu cầu dừng, hay sau từng bước?
3. **Ai có quyền dọn dẹp?** Chỉ tiến trình cha, hay một hàm/tiến trình con có quyền sở hữu rõ ràng?
4. **Mã thoát phải là gì?** Thành công hay thất bại của tác vụ chính; thất bại cleanup có được phép đổi mã này không?

Một script có thể in thông báo lỗi ra stderr nhưng vẫn trả **mã 0**, hoặc đã tạo dữ liệu đầu ra một phần rồi trả lỗi. Vì thế, **log, dữ liệu và trạng thái kết thúc** là ba tín hiệu cần được quản lý riêng.

### 1.2. Sơ đồ vòng đời đơn giản

```mermaid
flowchart TD
    A["Bắt đầu script"] --> B["Thiết lập quyền và tạo tài nguyên tạm"]
    B --> C["Đăng ký cleanup"]
    C --> D["Chạy các bước bắt buộc"]
    D --> E{"Kết quả / yêu cầu dừng"}
    E -->|"Thành công"| F["Thoát mã 0"]
    E -->|"Lỗi / tín hiệu được xử lý"| G["Thoát mã khác 0"]
    F --> H["Chạy cleanup khi shell kết thúc"]
    G --> H
    H --> I["Caller quan sát mã thoát"]
```

Đây là mô hình **có điều kiện**: không phải mọi cách tiến trình kết thúc đều cho phép trap chạy. Ví dụ, **SIGKILL**, crash ở mức không thể phục hồi hoặc mất điện có thể ngăn toàn bộ cleanup.

## 2. Tín hiệu Unix: yêu cầu bất đồng bộ, không phải lệnh shell thông thường

Tín hiệu (*signal*) là một cơ chế Unix để báo sự kiện cho tiến trình hoặc nhóm tiến trình. Hành vi tùy tín hiệu, bộ xử lý tín hiệu, quy tắc của kernel và trạng thái thực thi. Những tín hiệu thường gặp với shell:

| Tín hiệu | Bối cảnh thường gặp | Ý nghĩa đối với cleanup |
| --- | --- | --- |
| `SIGINT` / `INT` | Người dùng nhấn Ctrl+C ở foreground terminal | Có thể dùng trap để nhận yêu cầu ngắt có kiểm soát |
| `SIGTERM` / `TERM` | Công cụ/manager yêu cầu tiến trình kết thúc | Nên ngừng nhận công việc mới và hoàn tất dọn dẹp phù hợp |
| `SIGHUP` / `HUP` | Hangup terminal hoặc một tín hiệu do chương trình gửi | Không giả định luôn đồng nghĩa logout trong mọi ngữ cảnh |
| `SIGQUIT` / `QUIT` | Thường gắn Ctrl+\\ theo cấu hình terminal | Có thể có hành vi mặc định khác INT, kể cả tạo core dump |
| `SIGPIPE` / `PIPE` | Ghi vào pipe khi không còn đầu đọc | Có thể làm producer kết thúc sớm, không phải lúc nào là lỗi nghiệp vụ |
| `SIGCHLD` / `CHLD` | Trạng thái tiến trình con thay đổi | Cần hiểu `wait` và thu trạng thái, không chỉ trap |
| `SIGKILL` / `KILL` | Buộc kết thúc tiến trình | **Không thể bắt, bỏ qua hay trap** |
| `SIGSTOP` / `STOP` | Buộc dừng tiến trình | **Không thể bắt, bỏ qua hay trap** |
| `SIGCONT` / `CONT` | Tiếp tục một tiến trình đang dừng | Không đồng nghĩa tác vụ hoàn tất hoặc tiến trình vừa nhận yêu cầu thoát |

**Không thử gửi tín hiệu tới PID/PGID bất kỳ của hệ thống chỉ để học trap.** Các ví dụ sau chủ yếu dùng `kill -s TERM "$pid"` tới một tiến trình `sleep` hoặc shell con do chính bài tập khởi chạy; không cần quyền quản trị.

### 2.1. Ai nhận Ctrl+C?

Trong terminal Unix có job control, terminal thường gửi **SIGINT tới foreground process group**, không phải tự động chỉ cho shell hoặc PID cuối pipeline. Một script được shell đưa ra foreground có thể nhận SIGINT đồng thời với những chương trình con trong cùng group. Vì vậy, nếu script tự gửi thêm tín hiệu cho con khi nhận INT, cần cân nhắc tránh dừng lặp hoặc dừng nhầm nhóm.

Một tín hiệu gửi thành công **không bảo đảm** đối tượng đã kết thúc: tiến trình có thể xử lý, bỏ qua hoặc dừng ở một bước chờ phù hợp. Khi con thuộc quyền quản lý của script, nên theo dõi và `wait` với chính PID đó.

### 2.2. Tín hiệu có thể đến ở những điểm bất kỳ

Tín hiệu không đến theo đúng thứ tự lập trình viên kỳ vọng. Nó có thể xuất hiện:

- Trước khi tài nguyên được tạo xong.
- Giữa lúc tạo tài nguyên và lúc đăng ký cleanup.
- Khi đang gọi một công cụ bên ngoài.
- Trong lúc cleanup đang thực hiện.
- Khi script đã xử lý lỗi của tác vụ nhưng chưa kịp trả mã lỗi cho caller.

Vì vậy, cleanup cần **chịu được trạng thái chưa có tài nguyên**, tốt nhất có tính *idempotent* — gọi lại không gây tác động sai. Nó cũng cần có **phạm vi sở hữu rõ ràng**: một biến rỗng hoặc đường dẫn bị tính sai không được biến thành thao tác xóa dữ liệu ngoài phạm vi.

## 3. `trap` hoạt động thế nào trong POSIX sh?

Cú pháp thường dùng:

```sh
trap 'commands_to_run' INT TERM
trap 'commands_to_run' 0
```

Trong đó:

- `INT` và `TERM` là tên các điều kiện tín hiệu.
- `0` là điều kiện đặc biệt khi shell **kết thúc** (tương tự tên `EXIT` trên nhiều shell).
- Chuỗi hành động được shell phân tích như mã **khi trap chạy**, sau khi đã được đăng ký.
- `trap - SIGNAL` thường phục hồi **cách xử lý mặc định** của tín hiệu tương ứng trong phạm vi mà shell cho phép.
- `trap '' SIGNAL` yêu cầu **bỏ qua tín hiệu**; không phải xóa handler.

Ví dụ chỉ in lời nhắc khi script kết thúc:

```sh
#!/bin/sh

trap 'printf "Script sap ket thuc\n" >&2' 0

printf 'Da xu ly cong viec minh hoa\n'
```

Chạy từ một tiến trình script riêng:

```sh
sh ./demo-trap.sh
```

Kết quả sẽ có dòng dữ liệu rồi tới thông báo kết thúc trên stderr. Ví dụ không cần tạo tệp hay gửi tín hiệu. Không nhập `exit` trực tiếp vào terminal tương tác nếu bạn không muốn kết thúc phiên hiện tại.

### 3.1. `trap` là đăng ký handler trong shell hiện tại

Đăng ký trap là thay đổi **trạng thái shell**. Nếu dùng `. ./library.sh` để nạp tệp thư viện và tệp đó cài `trap ... 0`, handler có thể thay handler trước của **caller**. Một thư viện không nên tự ý cài hoặc xóa trap ở cấp cao nhất trừ khi giao diện của nó đã công bố rõ quyền sở hữu việc cleanup.

Một script chạy bằng `sh ./script.sh` có môi trường shell riêng; trap của nó không tự trở thành trap của terminal cha.

### 3.2. Đăng ký nhiều lần cho cùng tín hiệu

```sh
trap 'printf "FIRST\n"' 0
trap 'printf "SECOND\n"' 0
```

Trên shell thông thường, lệnh đăng ký **sau** thay thế hành động của trap trước cho cùng điều kiện. Không mặc định các trap được nối thành danh sách tự động.

Nếu cần nhiều thao tác khi kết thúc, tạo **một hàm cleanup trung tâm**, rồi gọi các bước theo thứ tự và chính sách lỗi rõ ràng, thay vì nhiều thư viện giành quyền đăng ký `EXIT`.

### 3.3. In danh sách trap khi chẩn đoán

Trong POSIX sh, `trap` không có đối số có thể in các thiết lập trap theo định dạng shell hỗ trợ. Đây là công cụ quan sát hữu ích khi nghi có thư viện ghi đè handler. Không giả định định dạng in ra của Bash, dash và các shell Unix đều giống nhau.

## 4. Quy tắc quan trọng nhất: giữ nguyên mã thoát gốc

Một script có thể chạy thất bại rồi cleanup thành công. Nếu kết thúc bằng trạng thái của thao tác dọn dẹp, caller sẽ tưởng công việc chính thành công. Ngược lại, script có thể xử lý chính thành công nhưng việc dọn dẹp bắt buộc lại thất bại. **Cách ưu tiên mã lỗi** phải là quyết định được định nghĩa trước.

### 4.1. Bẫy `$?` khi ghi log

Giả sử đoạn sau nằm ở cuối một script Bash:

```bash
bash -c 'exit 7'
printf 'Buoc con da ket thuc\n' >&2
exit
```

Lệnh `printf` thường thành công, nên `exit` không số có thể truyền **0** thay vì **7** cho caller. Mẫu đúng khi cần giữ nguyên trạng thái lệnh con:

```bash
bash -c 'exit 7'
child_status=$?
printf 'Buoc con tra ma %s\n' "$child_status" >&2
exit "$child_status"
```

Khi đặt hai mẫu trên trong **script riêng**, shell tương tác gọi `bash ./script.sh` có thể quan sát `$?` của script con. Không dán trực tiếp các lệnh `exit` vào terminal đang dùng cho công việc khác.

### 4.2. Truyền mã vào hàm dọn dẹp

Một thiết kế dễ kiểm soát là để hàm dọn dẹp nhận **trạng thái cần giữ** làm đối số:

```sh
cleanup() {
    original_status=$1
    printf 'Dang don dep, original_status=%s\n' "$original_status" >&2
    # Buoc thu hoi tai nguyen duoc them vao day.
    return 0
}

if false; then
    main_status=0
else
    main_status=$?
fi

cleanup "$main_status"
exit "$main_status"
```

Trong ví dụ này, `false` chỉ là thao tác giả lập thất bại, không làm hại tài nguyên. Trạng thái 1 được giữ qua lời gọi cleanup. Tuy nhiên, đoạn này chỉ dọn dẹp trên **đường đi đã lập trình**: nếu có một câu `exit` sớm trong nhánh khác hoặc nhận tín hiệu rồi kết thúc, cleanup có thể bị bỏ qua.

### 4.3. Cleanup với `trap` dành cho lúc kết thúc

Mẫu shell POSIX với **handler exit trung tâm**:

```sh
#!/bin/sh

on_exit() {
    original_status=$1
    trap - 0
    printf 'Dang ket thuc, ma goc=%s\n' "$original_status" >&2
    exit "$original_status"
}

trap 'on_exit "$?"' 0

false
exit "$?"
```

Diễn giải:

1. `trap 'on_exit "$?"' 0` đăng ký mã chạy khi shell kết thúc.
2. Dấu nháy **đơn** giữ `$?` chưa bị mở rộng ở thời điểm đăng ký; nó được đánh giá khi trap thực sự được gọi.
3. `on_exit` nhận trạng thái tại thời điểm kết thúc như đối số `$1`.
4. `trap - 0` xóa handler exit trước khi chính handler gọi `exit`, tránh phụ thuộc vào cách triển khai xử lý việc gọi trap lặp.
5. `exit "$original_status"` khôi phục mã mà caller cần quan sát.

Trong POSIX shell, trạng thái kết thúc sau khi chạy một action trap exit thường vẫn là trạng thái đã tồn tại trước action; dù vậy, **lưu mã và truyền rõ ràng** giúp người đọc dễ thấy hợp đồng và tránh các hàm phụ cố ý `exit` bằng mã khác.

### 4.4. Lỗi cleanup có được phép thay mã lỗi chính?

Giả sử tác vụ chính đã thành công nhưng không thể xóa một tệp tạm chứa dữ liệu nhạy cảm. Nếu nhiệm vụ yêu cầu phải xóa sạch, **trả 0 là không phù hợp**. Một chính sách đơn giản:

- Nếu tác vụ chính **khác 0**, ưu tiên mã của tác vụ chính, đồng thời ghi lỗi cleanup.
- Nếu tác vụ chính **0** mà cleanup bắt buộc lỗi, trả mã riêng của cleanup, ví dụ **4**.
- Nếu cleanup chỉ mang tính best effort và không ảnh hưởng yêu cầu nghiệp vụ, giữ mã gốc và ghi chẩn đoán phù hợp.

Đừng âm thầm dùng `rm ... || true` cho một cleanup bắt buộc chỉ để báo thành công. Cũng đừng để một thông báo log phụ tự biến mã lỗi chính thành mã khác.

## 5. Trường hợp thông dụng: trap `EXIT`, `INT` và `TERM`

Trên các shell POSIX, điều kiện `0` dùng để chỉ thời điểm shell kết thúc; Bash cũng có tên `EXIT`. Đối với script cần chạy trên các `/bin/sh` khác nhau, cách viết `trap ... 0` là dễ nhận biết.

Một mẫu khái niệm:

```sh
#!/bin/sh

cleanup() {
    original_status=$1
    trap - 0
    printf 'Cleanup; status=%s\n' "$original_status" >&2
    exit "$original_status"
}

trap 'cleanup "$?"' 0
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'Script dang chay\n'
```

- Khi kết thúc bình thường sau `printf` thành công, mã thường là 0.

- Khi shell **thực thi trap INT**, action `exit 130` làm shell kết thúc và kích hoạt cleanup exit. `130` là **mã quy ước minh họa** thường dùng cho SIGINT (128 + 2), không phải mọi nền tảng đều bảo đảm quy tắc số đó.

- Tương tự, `143` thường dùng cho SIGTERM (128 + 15) trong môi trường Linux thông dụng. Đừng phụ thuộc con số tín hiệu cụ thể nếu yêu cầu khả năng di động cao; có thể dùng mã trạng thái ứng dụng được công bố thay thế.

- Nếu tín hiệu đang được **bỏ qua từ trước**, POSIX có những giới hạn khiến trap không thể biến nó thành tín hiệu được bắt lại trong một shell không tương tác. Không suy rằng đăng ký `trap` luôn có hiệu lực cho mọi tín hiệu và mọi cách khởi chạy.

### 5.1. Vì sao chỉ có `trap cleanup TERM` có thể chưa đủ?

```sh
# MẪU THIẾU HỢP ĐỒNG TRẠNG THÁI:
# trap 'printf "Cleanup on TERM\n" >&2' TERM
```

Nếu action của `TERM` chỉ in thông báo rồi trả về, shell có thể **tiếp tục thực thi** phần còn lại, thay vì kết thúc theo ý người quản lý. Khi mục đích của TERM là graceful shutdown, handler cần quyết định **ngừng nhận việc mới**, yêu cầu con dừng và **thoát bằng mã thích hợp**.

Một cách hay dùng là trap tín hiệu để `exit` theo chính sách, còn trap exit là nơi **duy nhất** thu hồi tài nguyên. Cách này tránh phải viết lặp lại các bước cleanup trong nhiều handler cho `INT`, `TERM` và `HUP`.

### 5.2. Nếu cần giữ ngữ nghĩa “bị giết bởi tín hiệu”

Một số supervisor phân biệt **mã thoát bình thường** với trường hợp tiến trình **thực sự bị tín hiệu kết thúc**. Gọi `exit 143` từ handler TERM không hoàn toàn tương đương với việc kernel kết thúc tiến trình bằng SIGTERM: caller nhìn thấy exit status có thể khác ở lớp API chi tiết.

Trong trường hợp yêu cầu giữ nguyên ngữ nghĩa tín hiệu, có thể cần cơ chế **khôi phục handler mặc định và gửi lại tín hiệu tới chính tiến trình** sau cleanup. Mẫu đó phụ thuộc môi trường, có nguy cơ lặp hoặc tác động bất ngờ nếu viết sai. Bài này ưu tiên cách **quy đổi thành mã lỗi ứng dụng** trong entrypoint, và yêu cầu kiểm thử hợp đồng với đúng supervisor thực tế.

### 5.3. Khi tín hiệu tới lúc đang chờ lệnh bên ngoài

Shell không bắt buộc chạy đoạn trap ngay đúng thời điểm tín hiệu vật lý xuất hiện. Nếu script đang đợi một lệnh đồng bộ ở foreground, việc xử lý trap có thể **bị trì hoãn cho tới khi lệnh trả về** theo quy tắc shell. Nếu tín hiệu được gửi tới cả process group của terminal, lệnh con có thể đồng thời nhận tín hiệu.

Do đó, không xây dựng hợp đồng “cleanup sẽ hoàn tất tức thì trong mọi trường hợp”. Hãy đặt **timeout** và chiến lược dừng ở lớp quản lý tiến trình khi yêu cầu thời hạn dừng cứng.

## 6. Quoting khi đăng ký trap: tránh giá trị bị mở rộng quá sớm

Một trap nhận một chuỗi mã shell. Nếu dùng nháy kép lúc đăng ký, shell có thể mở rộng biến **ngay lập tức**:

```sh
name='old'
trap "printf 'Current name: %s\n' '$name'" 0
name='new'
```

Trong mẫu trên, action được tạo từ giá trị `old` lúc đăng ký, nên khi exit nó không tự lấy `new`.

Với nháy đơn ở bên ngoài:

```sh
name='old'
trap 'printf "Current name: %s\n" "$name"' 0
name='new'
```

Đến khi trap được chạy, biến `name` được đọc tại **thời điểm đó**, nên kết quả thường là `new`.

### 6.1. Vì sao ghép dữ liệu không đáng tin vào chuỗi trap là nguy hiểm?

Mẫu kiểu:

```sh
# KHÔNG NÊN GHÉP ĐƯỜNG DẪN TỪ INPUT CHƯA TIN CẬY VÀO MÃ:
# trap "rm -f $user_path" 0
```

Khi shell phân tích action, dấu cách, quote hoặc ký tự điều khiển trong giá trị có thể thay đổi ngữ nghĩa; với đầu vào đặc biệt, còn có rủi ro diễn giải dữ liệu thành **mã shell**. Đây vừa là lỗi quoting vừa là lỗi thiết kế giao diện.

Mẫu an toàn hơn là **đăng ký một tên hàm cố định**, và để hàm đọc biến đã được thiết lập đúng:

```sh
tmp_file=''

cleanup() {
    if [ -n "$tmp_file" ] && [ -f "$tmp_file" ]; then
        rm -f "$tmp_file"
    fi
}

trap 'cleanup' 0
```

Tuy nhiên, ví dụ ngắn này **chưa đủ** cho môi trường sản xuất: cần bảo đảm `tmp_file` là đường dẫn **do script tạo và sở hữu**, nằm trong vùng đáng tin và không bị thay thế bằng giá trị nguy hiểm. Kiểm tra chỉ bằng `-f` không giải quyết các cuộc đua TOCTOU hoặc symlink trên đường dẫn có thể bị kẻ khác kiểm soát.

**Quy tắc:** đừng dùng `eval` hoặc nối nguyên chuỗi chưa được kiểm chứng thành mã của trap. Quoting đúng là cần thiết, còn quyền sở hữu tài nguyên mới quyết định xóa cái gì.

## 7. Tạo vùng tạm có quyền phù hợp và dọn dẹp đúng phạm vi

Một use case phổ biến của `trap` là dọn các tệp trung gian. Nhưng một câu lệnh xóa sai đường dẫn có thể nghiêm trọng hơn chính lỗi mà nó đang xử lý. Vì thế, trước khi thêm `rm`, cần xác định **vùng tạm do script tự tạo**, quyền truy cập và danh sách tài nguyên được phép thu hồi.

### 7.1. Tránh tên tệp tạm có thể đoán trước

Mẫu như `/tmp/report.tmp` hoặc `/tmp/task.$$` không đủ an toàn trên các hệ thống dùng chung: tên có thể trùng hoặc đã được một tiến trình khác tạo ra, kể cả dưới dạng symlink. `$$` là PID shell theo ngữ nghĩa tương ứng và **không phải nguồn ngẫu nhiên bí mật**.

Trên Linux, macOS và nhiều bản BSD có tiện ích `mktemp`, nên thường tạo thư mục tạm riêng với mẫu có phần ngẫu nhiên; tuy nhiên **`mktemp` là tiện ích phổ biến chứ không phải giao diện bắt buộc đồng nhất của mọi POSIX sh**. Cần xác minh cú pháp trên hệ đích.

```sh
umask 077
work_dir=$(mktemp -d "${TMPDIR:-/tmp}/lesson-cleanup.XXXXXXXX") || exit 3
printf 'Temporary dir created: %s\n' "$work_dir"
```

- `umask 077` yêu cầu các tệp/thư mục mới tạo **không mở quyền cho group/other** theo cơ chế mode bit phổ biến.

- `mktemp -d` tạo một thư mục tạm với tên riêng; không phải chỉ in tên giả định.

- `${TMPDIR:-/tmp}` chọn thư mục chứa vùng tạm nếu `TMPDIR` được thiết lập không rỗng, còn không dùng `/tmp`. Trong tác vụ đặc quyền, **không tin mù quáng** vào biến môi trường do người khác kiểm soát.

- Đường dẫn có thể chứa dấu cách; phải luôn quote `"$work_dir"` khi sử dụng.

**Ví dụ trên có tạo một thư mục thật.** Chỉ chạy trong môi trường thử nghiệm được phép ghi và có quy trình dọn dẹp; phần sau sẽ đưa ra một script hoàn chỉnh có trap.

### 7.2. Tránh `rm -rf` theo biến chưa được xác thực

Một mẫu nguy hiểm:

```sh
# KHONG CHAY:
# rm -rf "$work_dir"
```

Chỉ đặt quote quanh biến **không đủ** để chứng minh nó là thư mục tạm thuộc sở hữu script. Nếu biến bị gán sai thành đường dẫn quan trọng, shell vẫn có thể thực hiện xóa theo đúng giá trị đó.

Nếu bài tập chỉ tạo một file và một thư mục tạm, cách dọn dẹp an toàn hơn là **xóa chính file đã biết**, sau đó dùng `rmdir` cho **thư mục phải rỗng**:

```sh
if [ -n "$work_dir" ] && [ -d "$work_dir" ]; then
    rm -f "$work_dir"/output.tmp
    rmdir "$work_dir"
fi
```

Trong ví dụ, `rm -f` vẫn phải được thực hiện **chỉ với đường dẫn đã tạo và kiểm soát**. `rmdir` thất bại nếu thư mục còn file khác, giúp tránh việc xóa đệ quy các tài nguyên ngoài dự kiến. Nếu có nhiều tệp trung gian, hãy quản lý **danh sách tệp cụ thể** thay vì xóa toàn bộ cây theo biến khó kiểm chứng.

### 7.3. Script POSIX hoàn chỉnh: cleanup một vùng tạm

Lưu nội dung sau vào một tệp **`safe-cleanup.sh`** trong thư mục thử nghiệm. Script tạo một thư mục tạm, ghi một file thuộc sở hữu của nó và dọn tệp trước khi kết thúc. Ví dụ giả định hệ thống có `mktemp -d` và cú pháp mẫu như trên.

```sh
#!/bin/sh

umask 077
work_dir=''

cleanup() {
    original_status=$1
    trap - 0

    if [ -n "$work_dir" ] && [ -d "$work_dir" ]; then
        if [ -e "$work_dir/output.tmp" ]; then
            if ! rm -f "$work_dir/output.tmp"; then
                printf 'ERROR: cannot delete temp file\n' >&2
                if [ "$original_status" -eq 0 ]; then
                    original_status=4
                fi
            fi
        fi

        if ! rmdir "$work_dir"; then
            printf 'ERROR: temp directory not empty/accessible\n' >&2
            if [ "$original_status" -eq 0 ]; then
                original_status=4
            fi
        fi
    fi

    exit "$original_status"
}

trap 'cleanup "$?"' 0
trap 'exit 130' INT
trap 'exit 143' TERM

if work_dir=$(mktemp -d "${TMPDIR:-/tmp}/lesson-cleanup.XXXXXXXX"); then
    :
else
    printf 'ERROR: cannot create temporary directory\n' >&2
    exit 3
fi

if printf 'demo content\n' > "$work_dir/output.tmp"; then
    printf 'Wrote temporary data\n'
else
    printf 'ERROR: cannot write temporary file\n' >&2
    exit 3
fi

printf 'Main task completed\n'
exit 0
```

**Điều cần quan sát:**

1. `work_dir=''` được đặt trước khi đăng ký trap; nếu script kết thúc sớm, hàm cleanup biết chưa có thư mục để xóa.
2. `trap 'cleanup "$?"' 0` đăng ký **một điểm cleanup khi shell kết thúc**.
3. `trap 'exit 130' INT` và `trap 'exit 143' TERM` biểu thị hai con đường dừng có kiểm soát (các số là quy ước môi trường Linux phổ biến).
4. Thư mục được tạo với `mktemp -d` và `umask 077`, không dùng đường dẫn cố định có thể va chạm.
5. Cleanup chỉ xóa `output.tmp` đã được script tạo và dùng `rmdir` để từ chối xóa thư mục còn nội dung ngoài dự kiến.
6. Nếu tác vụ chính trả 0 nhưng cleanup bắt buộc thất bại, ví dụ chọn mã **4**. Nếu tác vụ chính đã lỗi, ví dụ ưu tiên mã lỗi chính và vẫn log lỗi cleanup.

Mẫu này giúp học rõ cấu trúc nhưng **không phải bảo đảm an toàn tuyệt đối trước mọi đối thủ**. Tín hiệu có thể tới ngay giữa lúc `mktemp` tạo thư mục và lúc command substitution gán kết quả cho `work_dir`; nếu shell kết thúc trong cửa sổ rất hẹp đó, tên vừa tạo chưa có trong biến để cleanup. Đối với tác vụ đặc quyền hoặc yêu cầu tuyệt đối không rò rỉ tài nguyên, cần cơ chế hệ thống/manager và giao thức tạo tài nguyên chặt hơn.

Ngoài ra, nếu `TMPDIR` hoặc thư mục cha bị một bên không đáng tin kiểm soát, kiểm tra quyền và vị trí trước khi sử dụng. **Không chạy script này bằng root chỉ để thực hành.**

### 7.4. Một trap không thay thế kiểm tra kết quả thao tác

Ngay cả khi đã có handler dọn dẹp, phần thân script vẫn phải:

- Kiểm tra `mktemp` thành công rồi mới dùng đường dẫn.
- Kiểm tra ghi file và các lệnh xử lý dữ liệu.
- Tránh công bố tệp đầu ra trước khi xác minh nội dung và trạng thái.
- Giữ quyền đọc/ghi phù hợp với dữ liệu trung gian.
- Xác định lỗi cleanup có làm thất bại toàn bộ tác vụ hay không.

Trap chỉ giúp **chạy một phần công việc ở thời điểm thích hợp**; nó không xác minh tính đúng đắn của bước chính.

## 8. Chọn điểm cleanup theo vòng đời tài nguyên

Không phải mọi tài nguyên nên chờ đến `EXIT` mới dọn. Một số tài nguyên chỉ phục vụ một bước và nên được giải phóng **ngay sau bước đó**; một số khác phải tồn tại tới khi toàn bộ tác vụ đã xác nhận thành công.

| Tài nguyên | Thời điểm dọn dẹp phù hợp | Lý do |
| --- | --- | --- |
| Tệp trung gian dùng trong một bộ lọc | Ngay sau khi bước dùng nó đã kết thúc | Giảm không gian đĩa và rò rỉ dữ liệu |
| Thư mục tạm thuộc toàn job | Khi job kết thúc, ở `EXIT` hoặc `finally` | Nhiều bước dùng chung, cần một chủ sở hữu |
| Tiến trình con phải chạy đến hết job | Khi xử lý xong hoặc nhận yêu cầu dừng; chờ trạng thái | Tránh bỏ lại tiến trình |
| Khóa tài nguyên | Sau khi xong vùng găng, kể cả nếu vùng đó lỗi | Giảm nguy cơ khóa bị giữ kéo dài |
| Tệp kết quả staging | Khi công bố thành công hoặc hủy bỏ có kiểm soát | Tránh người dùng đọc dữ liệu chưa hoàn chỉnh |
| File log hoạt động | Thường không xóa khi lỗi | Giữ thông tin chẩn đoán, nhưng phải bảo vệ bí mật |
| Tệp đầu vào của người dùng | **Không tự xóa** nếu không thuộc hợp đồng | Không phải tài nguyên tạm của script |

### 8.1. Phân biệt *commit* và *rollback*

Trong tự động hóa, đôi khi cleanup bao gồm cả **hoàn tác**. Nhưng không phải mọi tác động đều hoàn tác được. Đã gửi email, gọi API thanh toán hoặc đẩy một bản ghi ra hệ thống khác thì xóa tệp tạm không làm các tác động đó biến mất.

Vì vậy nên tách:

1. **Cleanup cục bộ:** thu hồi file descriptor, file tạm, lock và tiến trình do script quản lý.
2. **Commit:** chỉ công bố đầu ra sau khi các bước bắt buộc và kiểm tra dữ liệu đều đạt.
3. **Compensation/rollback:** thao tác nghiệp vụ riêng, có thể thất bại và cần hợp đồng idempotency, không chỉ một lệnh `rm`.

Không đặt tất cả vào một handler nhận TERM rồi giả định hệ thống chắc chắn quay lại trạng thái ban đầu.

### 8.2. Staging trước khi công bố kết quả

Một pipeline có thể xuất ra **dữ liệu một phần** rồi lỗi. Nếu ghi thẳng vào tệp công khai, người tiêu thụ có thể nhìn thấy kết quả chưa hoàn chỉnh.

Mẫu khái niệm:

```sh
# Vi du cau truc, can thay input/tool va kiem tra quyen:
# work_file="$work_dir/output.tmp"
# if producer > "$work_file" && validate "$work_file"; then
#     mv "$work_file" "$final_path"
# else
#     printf 'Output chua duoc cong bo\n' >&2
#     exit 7
# fi
```

`producer` và `validate` là tên tượng trưng, không phải lệnh thật. Với ứng dụng thật, việc `mv` có bảo đảm rename nguyên tử hay không phụ thuộc **cùng hệ tệp**, nền tảng và cách ghi dữ liệu; còn phải xử lý xung đột, quyền file và trường hợp đích đã tồn tại. Dọn dẹp staging nên thuộc **một chủ sở hữu rõ ràng**, và tuyệt đối không xóa tệp đích chỉ vì cleanup không biết kết quả `mv` đã thành công hay chưa.

## 9. Cleanup tiến trình con: gửi yêu cầu dừng rồi chờ kết thúc

Một script có thể tạo tác vụ nền bằng `&`. Khi nhận TERM hoặc INT, nó cần quyết định xem con có được phép tiếp tục hay phải dừng. Nhưng không thể quản lý an toàn một tiến trình chỉ bằng cách gửi tín hiệu rồi lập tức kết thúc.

### 9.1. PID của con trực tiếp và `wait`

Trong Bash, một ví dụ đơn giản:

```bash
sleep 30 &
child_pid=$!

printf 'Started child PID=%s\n' "$child_pid"
if wait "$child_pid"; then
    child_status=0
else
    child_status=$?
fi

printf 'Child exit status=%s\n' "$child_status"
```

Với một `sleep` đơn lẻ, `$!` thường là PID của tiến trình được khởi chạy nền; `wait "$child_pid"` thu trạng thái kết thúc của nó. `wait` không tự chứng minh mọi tiến trình mà `sleep` hoặc chương trình khác **có thể** tạo thêm đã kết thúc.

### 9.2. Mẫu quản lý con nhẹ để học `TERM` và `EXIT`

Ví dụ sau nên đặt trong **script Bash riêng**, không chạy bằng cách source trong shell đang quản lý công việc quan trọng:

```bash
#!/usr/bin/env bash

child_pid=''

cleanup() {
    local original_status=$1
    trap - EXIT

    if [[ -n $child_pid ]]; then
        # Chi noi den child do chinh script da khoi tao.
        # Dung TERM neu child van ton tai; khong gui signal theo group.
        if kill -0 "$child_pid" 2>/dev/null; then
            kill -TERM "$child_pid" 2>/dev/null || :
        fi

        # Co the child da ket thuc; van can thu nhan trang thai.
        wait "$child_pid" 2>/dev/null || :
    fi

    printf 'Cleanup finished, status=%s\n' "$original_status" >&2
    exit "$original_status"
}

trap 'cleanup "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

sleep 30 &
child_pid=$!

if wait "$child_pid"; then
    child_status=0
else
    child_status=$?
fi
child_pid=''
exit "$child_status"
```

Mẫu này minh họa: giữ PID con, `wait` và một handler cleanup ở shell cha. Để thử đường đi thành công nhanh hơn, có thể thay `sleep 30` bằng `sleep 2` trong **tệp bài tập**.

**Các giới hạn cần hiểu:**

- `kill -0` chỉ kiểm tra sự tồn tại/quyền gửi tín hiệu theo ngữ nghĩa của kernel, không phải bằng chứng chắc chắn tiến trình vẫn chính là đối tượng cũ. PID có thể bị tái sử dụng trong những điều kiện nhất định; quản lý tiến trình con trực tiếp bằng `wait` giúp giảm nhưng không loại bỏ mọi cuộc đua.
- Khi signal tới lúc shell đang `wait`, Bash có thể trả về sớm và chạy trap; handler vẫn phải xử lý trạng thái con và tương tác với tín hiệu phù hợp.
- Nếu **terminal** gửi INT tới cả foreground process group, con có thể đã nhận INT **trực tiếp**; việc handler gửi thêm TERM là một chính sách ứng dụng, không phải điều bắt buộc của job control.
- Nếu child bỏ qua TERM hoặc bị treo, `wait` trong cleanup có thể kéo dài. Hệ thống yêu cầu timeout cần có **supervisor hoặc chiến lược giới hạn thời gian riêng**, không chỉ một trap.
- Nếu child tự tạo process group/session hoặc cháu, dừng PID con không nhất thiết dừng toàn cây tiến trình; quản lý cả cây cần cơ chế phù hợp, không suy đoán PGID từ PID.

### 9.3. Tránh gửi tín hiệu cho cả group khi chưa xác minh phạm vi

Trên Unix, một số giao diện `kill` hỗ trợ tín hiệu nhắm tới **process group** bằng số âm. Đây là thao tác mạnh, có thể ảnh hưởng nhiều tiến trình không thuộc job mà bạn nghĩ.

```sh
# CHI MINH HOA, KHONG CHAY:
# kill -TERM -- -"$pgid"
```

Trong shell có job control và khi script được chạy trong cùng process group với các chương trình khác, việc gửi tín hiệu tới cả group có thể **tự gửi tín hiệu đến shell của chính bạn**. Vì vậy một ví dụ bài học về cleanup **không tự động dùng lệnh âm PGID**. Khi thực sự cần quản lý group, hãy tạo nhóm theo cơ chế được kiểm soát và kiểm tra quyền sở hữu/thành viên trước khi gửi.

### 9.4. SIGCHLD không thay thế `wait`

Một trap cho `CHLD` có thể báo rằng trạng thái tiến trình con đã thay đổi, nhưng không tự cung cấp cho shell **mã của từng con đã hoàn thành** dưới dạng một kết quả duy nhất. Nếu script cần biết con nào thất bại, phải lưu PID, theo dõi trạng thái và `wait` đúng tiến trình, đồng thời xử lý việc nhiều con có thể kết thúc gần nhau.

Đừng tạo một `trap CHLD` phức tạp chỉ để thay thế một vòng `wait` đơn giản của các PID được script trực tiếp quản lý.

## 10. Trap và nhóm tiến trình: đừng nhầm handler với cơ chế phát tín hiệu

**Process group** là đơn vị mà terminal có thể gửi tín hiệu như INT/TSTP; **trap** là hành động trong một shell cụ thể khi chính shell đó nhận tín hiệu. Hai cơ chế liên quan nhưng không đồng nhất:

```mermaid
flowchart LR
    T["Terminal foreground PGID"] -->|"SIGINT"| P1["Shell / script"]
    T -->|"SIGINT"| P2["Child process"]
    T -->|"SIGINT"| P3["Pipeline stage"]
    P1 -->|"Bash/POSIX trap nếu có"| C["Cleanup của shell"]
    P2 --> A["Handler / default action riêng"]
    P3 --> B["Handler / default action riêng"]
```

Tín hiệu gửi tới group không có nghĩa **một trap của shell** có thể làm thay phần việc cleanup của mọi chương trình con. Mỗi tiến trình có vòng đời riêng. Nếu các con có tài nguyên riêng, chúng cũng cần handler hoặc cơ chế shutdown phù hợp.

### 10.1. Job control hoạt động khác trong script không tương tác

Trong Bash tương tác, `fg`, `bg` và `jobs` thường quản lý process groups của job. Trong Bash chạy script không tương tác, job control thường **tắt theo mặc định**, mặc dù `&` và `wait` vẫn làm việc.

Vì vậy, script tự động hóa không nên đòi chạy `fg %1` khi nhận TERM để “dọn dẹp” một con: một job specifier như `%1` chỉ có ý nghĩa trong **job table của shell cụ thể**, không phải PID/PGID ổn định toàn hệ thống.

### 10.2. Trap nhận tín hiệu không có nghĩa mã cleanup chạy ngay

Khi shell đang chờ một lệnh foreground, quá trình xử lý trap có thể **bị hoãn** cho đến khi lệnh đó kết thúc hoặc trả quyền điều khiển theo ngữ nghĩa shell. Trong khi đó, lệnh con có thể cũng nhận cùng tín hiệu từ terminal.

Điều này giải thích tình huống “người dùng bấm Ctrl+C nhưng dòng cleanup chỉ xuất hiện sau khi chương trình bên dưới dừng”. Nếu cần đáp ứng thời hạn dừng cứng, phải kết hợp timeout và chính sách supervisor; không dựa vào trap như cơ chế thời gian thực.

## 11. Subshell, pipeline và command substitution: trap thuộc ngữ cảnh nào?

Một script có thể chạy mã bên trong `( ... )`, một pipeline hoặc `$(...)`. Các ngữ cảnh đó có thể được thực hiện trong **subshell** hoặc tiến trình khác, và cách thiết lập trap/biến được kế thừa có những quy tắc riêng.

### 11.1. Trap của shell cha không tự là cleanup của mọi shell con

```sh
#!/bin/sh

trap 'printf "PARENT EXIT\n" >&2' 0

(
    printf 'Inside subshell\n'
)

printf 'Parent continues\n'
```

Đừng suy rằng **bất kỳ** `( ... )` nào kết thúc cũng sẽ chạy nguyên action `PARENT EXIT` như thể shell cha đã thoát. POSIX quy định các trap được bắt thường được đặt lại ở các môi trường subshell với những ngoại lệ nhất định, và Bash có những quy tắc kế thừa riêng. Muốn một tiến trình con có cleanup của **chính nó**, hãy cài handler trong ngữ cảnh thích hợp.

### 11.2. Một ví dụ cài cleanup trong subshell

```sh
(
    trap 'printf "Subshell cleanup\n" >&2' 0
    printf 'Subshell work\n'
)

printf 'Caller continues\n'
```

Ở đây trap được **đăng ký ngay trong subshell**. Khi subshell kết thúc bình thường, nó thực hiện cleanup của riêng mình; caller tiếp tục chạy.

Nếu trong subshell tạo tệp hoặc sửa tài nguyên chia sẻ trên đĩa, tác động đó vẫn tồn tại dù biến của subshell không quay lại caller. Subshell là cơ chế cô lập **trạng thái shell**, không phải môi trường sandbox bảo mật.

### 11.3. Bẫy command substitution

```sh
make_value() {
    printf 'VALUE\n'
}

value=$(make_value)
printf 'Value=<%s>\n' "$value"
```

Command substitution có thể chạy trong môi trường subshell và **cắt các newline cuối** của stdout. Vì vậy không nên dựa vào việc một phép gán biến trong hàm chạy bên trong `$(...)` sẽ cập nhật biến ở caller. Việc handler cleanup của shell cha có được kế thừa hay không cũng không thể suy đơn giản từ việc script chứa một trap.

Khi cần tài nguyên tạm ở một bước command substitution, hãy để **chính bước đó** sở hữu tài nguyên và giải phóng đúng vòng đời, thay vì đợi một biến chỉ tồn tại trong subshell được cập nhật ra cha.

### 11.4. Pipeline và thứ tự cleanup

Các công đoạn pipeline có thể chạy đồng thời. Nếu consumer kết thúc sớm, producer có thể nhận `SIGPIPE`, trong khi một số công đoạn khác đã kịp ghi dữ liệu một phần. Trạng thái pipeline trong shell POSIX thường phản ánh công đoạn cuối; Bash có `pipefail` và `PIPESTATUS` nhưng không thể mặc nhiên dựa vào chúng khi script chạy dưới mọi `/bin/sh`.

Khi một bước trong pipeline có tài nguyên bắt buộc phải cleanup, hãy xác định:

1. Công đoạn nào **sở hữu** tài nguyên?
2. Trap có chạy trong **đúng tiến trình** sở hữu không?
3. Caller có **chờ và kiểm tra** mã tất cả công đoạn bắt buộc không?
4. Đầu ra một phần có cần được giữ lại làm chẩn đoán hay bị loại bỏ?

Một trap duy nhất đặt ở shell cha **không đủ** để chứng minh mọi công đoạn pipeline đã hoàn thành đúng hoặc thu hồi hết tài nguyên.

## 12. Bash có các trap bổ sung: `ERR`, `DEBUG`, `RETURN` và `EXIT`

Bash mở rộng tập khả năng của shell POSIX bằng các điều kiện trap đặc biệt:

| Trap Bash | Ý nghĩa khái quát | Lưu ý |
| --- | --- | --- |
| `EXIT` | Shell sắp kết thúc | Phù hợp với cleanup tài nguyên thuộc shell |
| `ERR` | Một lệnh/pipeline đáp ứng điều kiện lỗi được Bash quy định | Có ngoại lệ theo vị trí cú pháp, không phải “mọi lỗi luôn bị bắt” |
| `DEBUG` | Trước các lệnh theo quy tắc Bash | Có thể chạy rất nhiều lần, dễ tạo side effect |
| `RETURN` | Khi hàm hoặc tệp được source hoàn tất theo quy tắc Bash | Không thay thế `finally` phổ quát trong mọi hàm |

Các trap `ERR`/`DEBUG`/`RETURN` **không nên được xem là tính năng POSIX sh bắt buộc**. Nếu cần script di động, ưu tiên logic kiểm tra mã lỗi rõ ràng và trap `0`, `INT`/`TERM` thích hợp.

### 12.1. `ERR` không thay thế `if` và kiểm tra trạng thái

```bash
#!/usr/bin/env bash

trap 'printf "ERR trap: status=%s\n" "$?" >&2' ERR

if false; then
    printf 'Never runs\n'
else
    printf 'Handled failure in if\n'
fi
```

Trong Bash, các lệnh được dùng làm điều kiện của `if` nằm trong những **ngoại lệ** mà `ERR`/`errexit` thường không được thực hiện như khi một lệnh thất bại ở vị trí bình thường. Vì vậy đừng viết logic “trap ERR sẽ luôn chạy khi bất cứ command nào trả khác 0”.

Các ngữ cảnh như `while`, `until`, các nhánh `&&`/`||`, `!` và pipeline có những ngoại lệ hoặc quy tắc riêng. Bash còn có tùy chọn **`errtrace`** để ảnh hưởng việc kế thừa trap ERR trong hàm, command substitution và subshell. Chúng làm script khó dự đoán hơn nếu chưa kiểm thử cụ thể.

### 12.2. `set -e` và `ERR` không phải một cấu trúc `try/finally`

- `set -e` có thể yêu cầu shell kết thúc trong một số tình huống lỗi, nhưng có **ngoại lệ theo ngữ cảnh**.

- `trap ... ERR` có thể giúp log, nhưng **không bảo đảm** shell sẽ kết thúc sau action hoặc mọi lỗi đều được quan sát.

- `trap ... EXIT` có thể giúp cleanup lúc shell kết thúc, nhưng không chạy nếu tiến trình bị SIGKILL, crash không cho phép handler hoặc bị hệ điều hành chấm dứt ngay.

Khi bước bắt buộc cần lỗi rõ, thường dễ đọc hơn với:

```bash
if required_command; then
    printf 'OK\n'
else
    status=$?
    printf 'Required command failed: %s\n' "$status" >&2
    exit "$status"
fi
```

`required_command` là tên tượng trưng cần thay bằng lệnh thật. Mã cần được lưu trước khi in log; trap EXIT độc lập có thể đảm nhiệm cleanup.

### 12.3. `DEBUG` và `RETURN` là công cụ nâng cao

Với `DEBUG`, action có thể chạy trước nhiều lệnh, làm tăng chi phí và gây vấn đề bảo mật nếu log chứa tham số hoặc giá trị nhạy cảm. Với `RETURN`, cần hiểu quy tắc kế thừa/điều kiện kích hoạt, nhất là khi dùng hàm lồng nhau hoặc source tệp.

Không bật trap DEBUG/RETURN trên toàn bộ shell chỉ để “in cho dễ debug”, rồi quên khôi phục chúng. Một thư viện Bash công khai mà tự bật trap như vậy có thể thay đổi hành vi của **mọi lệnh caller thực thi sau đó**.

## 13. Hàm thư viện nên dọn tài nguyên của chính nó

Một hàm có thể có nhiều điểm thoát sớm (ví dụ đối số sai, không đọc được input, không ghi được output). Khi tài nguyên chỉ phục vụ **một lần gọi hàm**, có hai hướng:

1. **Dọn trực tiếp** trước từng `return`, hoặc tổ chức một điểm kết thúc chung.
2. **Tách phần thân vào subshell** để có handler exit riêng, nếu chấp nhận được giới hạn ngữ cảnh và tác động bên ngoài.

### 13.1. Một điểm kết thúc chung, không chiếm trap của caller

Ví dụ Bash chỉ quản lý trạng thái giả:

```bash
validate_and_format() {
    local input=$1
    local status=0
    local output=''

    if [[ -z $input ]]; then
        printf 'ERROR: input empty\n' >&2
        status=2
    else
        output="VALID:$input"
    fi

    # Diem don dep cua rieng ham, neu co tai nguyen.
    # Khong can chiem trap EXIT cua toan shell.
    if (( status == 0 )); then
        printf '%s\n' "$output"
    fi
    return "$status"
}
```

Ở đây không cần trap vì không có tài nguyên phải thu hồi khi shell bị tín hiệu dừng. Nếu hàm tạo một tệp tạm, caller hoặc hàm phải xác định ai sở hữu tệp đó và cách cleanup khi hàm bị ngắt.

### 13.2. Dùng subshell cho hàm có môi trường riêng

```sh
isolated_step() (
    local_state='inside'
    trap 'printf "Isolated step ended\n" >&2' 0
    printf 'Step result: %s\n' "$local_state"
)

isolated_step
```

Hàm chạy phần thân trong subshell; action `trap 0` được gắn với ngữ cảnh này. Nó không tự sửa biến của caller. Nhưng **tệp, network và tiến trình con** do hàm tạo vẫn là tác động bên ngoài thật.

Chú ý không tạo hệ thống trap lồng nhau quá phức tạp: khi script có nhiều thư viện tự đăng ký handler, cần làm rõ chủ sở hữu để tránh hai nơi cùng xóa một tệp hoặc cùng gửi tín hiệu tới một PID.

### 13.3. Tránh để cleanup trong thư viện thay thế handler cấp ứng dụng

```sh
# KHONG NEN trong thu vien duoc dot-source:
# trap 'rm -f "$library_tmp"' 0
```

Action mới có thể ghi đè trap trước của entrypoint. Cách thiết kế tốt hơn là:

- Thư viện cung cấp hàm `library_cleanup` để caller **gọi tường minh**.
- Entry point giữ **một handler EXIT** và quản lý danh sách tài nguyên/hàm cleanup của các thành phần đã được xác minh.
- Nếu cần cleanup cục bộ, cô lập nó trong subshell hoặc tiến trình riêng với vòng đời được mô tả rõ.

Không chuyển nguyên một hàm cleanup POSIX vào PowerShell rồi mong nó có ngữ nghĩa tương đương; PowerShell có cơ chế scope, exception và output khác.

## 14. PowerShell: ưu tiên `try / finally` và quản lý tài nguyên có cấu trúc

PowerShell có cơ chế xử lý lỗi và dọn dẹp theo phạm vi thực thi thông qua `try`, `catch` và `finally`. Đây thường là lựa chọn trực tiếp hơn khi bạn muốn giải phóng tài nguyên ở cuối một thao tác.

### 14.1. Ví dụ không cần tín hiệu: `finally` chạy sau thành công hoặc lỗi

```powershell
function Invoke-Demo {
    param([switch]$Fail)

    try {
        Write-Output 'Start work'
        if ($Fail) {
            throw 'Simulated error'
        }
        Write-Output 'Finished work'
    }
    finally {
        [Console]::Error.WriteLine('Cleanup in finally')
    }
}

try {
    Invoke-Demo -Fail
} catch {
    [Console]::Error.WriteLine("Caller caught: $($_.Exception.Message)")
}
```

Nếu `throw` xảy ra, `finally` vẫn được thực thi **trong luồng unwinding bình thường do PowerShell quản lý** trước khi lỗi được truyền ra caller. Nhưng `finally` không phải bảo đảm khi process bị kill cưỡng bức, crash ở mức runtime không thể phục hồi, hệ điều hành shutdown đột ngột hoặc nguồn điện mất.

### 14.2. `Write-Error` không mặc nhiên là exception kết thúc

Một số cmdlet tạo **non-terminating error**: action lỗi được ghi nhưng script có thể tiếp tục; `catch` không nhất thiết chạy. Khi muốn một lỗi bắt buộc kích hoạt `catch`:

```powershell
try {
    $text = Get-Content -LiteralPath './input.txt' -ErrorAction Stop
    $text | Write-Output
}
catch {
    [Console]::Error.WriteLine(
        "Read failed: $($_.Exception.Message)"
    )
    throw
}
finally {
    [Console]::Error.WriteLine('Read phase ended')
}
```

Đoạn này yêu cầu tệp `input.txt` tồn tại nếu muốn thấy nhánh thành công. Trong nhánh lỗi, `throw` truyền lại lỗi kết thúc để caller quyết định. Với script chạy qua `pwsh -File` cần mã thoát cụ thể cho CI, **entrypoint** phải áp dụng chính sách `exit N` phù hợp.

### 14.3. Dọn tài nguyên .NET bằng `Dispose()` khi thích hợp

Đối tượng .NET có thể hỗ trợ giao diện `IDisposable` để giải phóng tài nguyên. Khi một hàm PowerShell mở một stream hoặc tài nguyên IDisposable, nên bảo đảm gọi `Dispose()` trong `finally` sau khi đã xác định quyền sở hữu.

Ví dụ minh họa:

```powershell
$stream = $null
try {
    # Chi chay trong thu muc thu nghiem duoc phep ghi.
    $stream = [System.IO.File]::Open(
        './demo-stream.tmp',
        [System.IO.FileMode]::CreateNew,
        [System.IO.FileAccess]::Write
    )
    $bytes = [System.Text.Encoding]::UTF8.GetBytes('demo')
    $stream.Write($bytes, 0, $bytes.Length)
}
finally {
    if ($null -ne $stream) {
        $stream.Dispose()
    }
}
```

Ví dụ này **tạo tệp thật** bằng `CreateNew` và sẽ lỗi nếu tệp đã tồn tại. `Dispose()` giải phóng stream, **không xóa tệp**. Muốn xóa tệp tạm, phải thêm bước riêng, xác định đúng đường dẫn do chính script tạo và kiểm tra lỗi khi xóa; đừng xóa một đường dẫn người dùng cung cấp mà không được cho phép.

### 14.4. Job và tiến trình ngoài cần quản lý riêng

PowerShell `Start-Job` tạo **PowerShell job**, `Start-Process` khởi tạo **tiến trình ngoài**. Cả hai đều cần vòng đời riêng: chờ kết thúc, thu kết quả/mã lỗi, xử lý hủy bỏ và dọn tài nguyên.

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 2
    'Done'
}

try {
    Wait-Job -Job $job | Out-Null
    Receive-Job -Job $job
}
finally {
    Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
}
```

`Remove-Job` xóa đối tượng job theo cơ chế PowerShell, **không tự là giải pháp tổng quát để dừng mọi tiến trình cháu native** mà một job có thể tạo ra. Nếu job vẫn chạy, cần chính sách dừng/chờ phù hợp; không dùng một lệnh cleanup job làm bằng chứng cả cây tiến trình đã kết thúc.

### 14.5. Engine events không thay thế `finally` phổ quát

PowerShell có event infrastructure và những sự kiện liên quan vòng đời engine trong các phiên bản/host khác nhau. Tuy nhiên, không được xem mọi callback **PowerShell.Exiting** hay sự kiện tương tự là tương đương trực tiếp với Unix `trap TERM`/`trap EXIT`: khả năng chạy khi host bị kill hoặc shutdown gấp còn phụ thuộc nền tảng, host và cơ chế kết thúc.

Đối với một bước xử lý cụ thể, **`try/finally` và kiểm soát vòng đời qua caller** thường dễ kiểm thử hơn. Đối với service dài hạn, dùng cơ chế quản lý dịch vụ và yêu cầu graceful shutdown ở cấp ứng dụng.

## 15. Những trường hợp trap không thể cứu được

Cleanup bằng shell là cơ chế **best effort trong phạm vi các sự kiện shell có thể xử lý**, không phải cam kết tuyệt đối. Có những tình huống handler không chạy hoặc không hoàn tất:

| Tình huống | Có thể xảy ra điều gì? | Hướng thiết kế bổ sung |
| --- | --- | --- |
| `SIGKILL` | Tiến trình bị kết thúc mà không được chạy trap | Dùng supervisor, cleanup ở lần khởi động sau hoặc TTL tài nguyên |
| `SIGSTOP` | Tiến trình bị dừng, không thể trap STOP | Không xem stopped là completed; quản lý timeout ở bên ngoài |
| Mất điện hoặc kernel panic | Không còn tiến trình để chạy cleanup | Giao dịch bền vững, journal, cơ chế khôi phục |
| Script crash do lỗi runtime nghiêm trọng | Trap có thể không được chạy tới cùng | Tránh phụ thuộc duy nhất vào exit handler |
| Tín hiệu đến giữa hai thao tác tạo tài nguyên | Handler chưa biết tài nguyên mới có tên gì | Giảm cửa sổ race, quản lý tạo/tạo tên atomically, cơ chế phục hồi |
| TERM gửi tới shell nhưng không tới con | Con có thể tiếp tục chạy khi shell đã thoát | Supervisor quản lý cây tiến trình, kiểm soát PID/PGID |
| Con bỏ qua tín hiệu hoặc bị kẹt | Cleanup `wait` có thể chờ vô hạn | Timeout và chính sách escalation ở manager |
| Cleanup thất bại do quyền hoặc I/O | Tệp tạm/lock vẫn còn | Log có chọn lọc, trả lỗi cleanup nếu hợp đồng yêu cầu |
| Trap bị thư viện khác ghi đè | Handler ban đầu không còn được gọi | Đặt một chủ sở hữu entrypoint; kiểm tra `trap` khi debug |
| Cleanup được gọi nhiều lần | Có thể xóa nhầm hoặc báo lỗi lặp | Thiết kế idempotent, kiểm tra trạng thái và quyền sở hữu |

### 15.1. Cleanup phải chịu được việc chạy lại

Trong một số hệ thống, đường đi lỗi có thể gọi cleanup tường minh, rồi handler exit lại gọi thêm lần nữa. Cách thiết kế tốt là:

1. Biến trạng thái mô tả tài nguyên đã được tạo chưa.
2. Đường dẫn được tạo bởi chính script và được kiểm soát, không lấy trực tiếp từ người dùng.
3. Sau khi giải phóng thành công, đặt trạng thái “đã giải phóng” nếu cần.
4. Lần gọi tiếp theo không được xóa bất kỳ đối tượng **mới** nào chỉ vì nó có cùng tên cũ.

**Không chỉ dựa vào `[ -f "$path" ]`** nếu thư mục cha có thể bị một bên khác ghi: việc kiểm tra và xóa không nguyên tử, và đối tượng ở cùng đường dẫn có thể thay đổi.

### 15.2. Cleanup có thể nhận thêm tín hiệu

Nếu cleanup bị ngắt bởi INT/TERM mới, nó có thể chỉ dọn được một phần tài nguyên. Có thể tạm thay đổi handler trong pha cleanup để giảm nguy cơ tái nhập, nhưng phải cân nhắc các tín hiệu cần thiết, giới hạn thời gian và tình huống tiến trình bị treo.

Ví dụ minh họa cách **bỏ đăng ký EXIT** trước khi gọi `exit` trong handler:

```sh
on_exit() {
    original_status=$1
    trap - 0
    printf 'One cleanup pass\n' >&2
    exit "$original_status"
}
trap 'on_exit "$?"' 0
```

Mẫu này giải quyết **đăng ký exit handler** ở mức cơ bản, không phải cơ chế chống mọi tín hiệu hay mọi dạng reentrancy. Cần xem chính sách về INT/TERM riêng khi viết dịch vụ quan trọng.

## 16. Chẩn đoán lỗi cleanup và mã thoát

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra / sửa |
| --- | --- | --- |
| Script con lỗi 7 nhưng script cha trả 0 | Ghi log/cleanup thành công làm thay `$?` | Lưu mã lỗi sớm, `exit "$original_status"` |
| Đã cài trap TERM nhưng script vẫn tiếp tục | Handler TERM chỉ in log rồi trả về | Quy định đường thoát có chủ đích, dùng handler exit thống nhất |
| Trap in giá trị biến cũ | Biến bị mở rộng khi đăng ký với nháy kép | Đăng ký action cố định bằng nháy đơn, đọc biến lúc handler chạy |
| Trap được gọi hai lần hoặc xóa cùng file hai lần | Cleanup tường minh và trap chồng nhau | Đặt một chủ sở hữu; giữ trạng thái đã cleanup; idempotent |
| Cleanup xóa nhầm tệp | Dùng đường dẫn từ input hoặc tên tạm có thể đoán | Vùng tạm private, danh sách file do script tạo, tránh `rm -rf` mù |
| File tạm còn lại sau SIGKILL | KILL không thể trap | Cơ chế khôi phục/TTL và quản lý tài nguyên ngoài process |
| Job child vẫn chạy sau khi shell thoát | Con không nhận hoặc bỏ qua TERM; đã tách session | Theo dõi PID/PGID có chủ đích, dùng supervisor thích hợp |
| `wait` trong cleanup không kết thúc | Child bị treo hoặc bỏ qua tín hiệu | Timeout bên ngoài, escalation được kiểm soát |
| `trap ERR` không chạy trong `if` | Ngoại lệ ngữ cảnh của Bash | Dùng `if command; then ... else ... fi` cho logic bắt buộc |
| Cleanup trong subshell không cập nhật biến ngoài | Trạng thái shell được cô lập | Truyền kết quả bằng stdout/mã thoát/file có cấu trúc |
| PowerShell `catch` không chạy | Cmdlet tạo non-terminating error | Dùng `-ErrorAction Stop` với cmdlet phù hợp |
| PowerShell `finally` không chạy khi process bị kill | Không có cơ hội unwinding bình thường | Không hứa bảo đảm khi cưỡng bức kết thúc; dùng manager |
| `nohup` xong mà job vẫn bị dừng khi logout | Nohup không phải service manager; phụ thuộc file descriptor khác | Kiểm tra resource và cấu hình quản lý tiến trình |
| Output còn nhưng job đã lỗi | Producer ghi dữ liệu một phần trước khi thất bại | Staging, xác minh trạng thái mọi bước và chỉ công bố sau khi đạt |

### 16.1. Câu hỏi khi một tệp tạm không được dọn

1. **Tài nguyên được tạo khi nào?** Có thể trước khi gán biến theo dõi hoặc trước khi cài handler không?
2. **Shell nào đang chạy?** POSIX sh, Bash, zsh hay PowerShell; cú pháp trap/cách xử lý tín hiệu có đúng không?
3. **Tiến trình có thực sự nhận tín hiệu?** Tín hiệu nhắm PID hay group, shell có ở foreground của terminal không?
4. **Action cleanup thuộc đúng tiến trình chưa?** Hàm chạy trong shell cha, subshell, pipeline hay PowerShell job?
5. **Trap có bị ghi đè?** Một thư viện có source rồi đăng ký trap mới không?
6. **Cleanup có lỗi không?** Tệp đã thay quyền, thư mục không rỗng, đường dẫn không hợp lệ hay hệ tệp gặp lỗi?
7. **Mã thoát gốc là gì?** Có bị câu lệnh in log hoặc gọi hàm khác thay đổi không?
8. **Phạm vi cleanup có an toàn không?** Có chứng minh được mọi đường dẫn là tài nguyên do script tạo và sở hữu không?

Trên hệ thống thật, không nên bật chế độ log toàn bộ môi trường hoặc in secret ra stderr chỉ để debug. Ghi thông tin đủ xác định pha lỗi, PID và mã trạng thái trong phạm vi quyền phù hợp, đồng thời bảo vệ thông tin nhạy cảm.

## 17. Một runbook thiết kế cleanup cho tự động hóa

Có thể dùng quy trình sau khi chuẩn bị một script xử lý batch hoặc pipeline:

1. **Liệt kê tài nguyên:** tệp tạm, thư mục tạm, PID con, kết nối, lock và tệp kết quả staging.
2. **Gán chủ sở hữu:** entrypoint, hàm, subshell hoặc một service manager — không cho hai thành phần cùng xóa tùy tiện.
3. **Định nghĩa tín hiệu hỗ trợ:** TERM/INT thường dùng; quyết định chính sách khi HUP, SIGPIPE hoặc child error.
4. **Thiết lập trạng thái ban đầu:** để tên file/PID chưa có được biểu diễn rõ (ví dụ biến rỗng), tránh xóa khi chưa tạo.
5. **Đăng ký cleanup ở thời điểm sớm nhất hợp lý**, trước các pha dài hoặc pha bắt đầu cấp phát nhiều tài nguyên.
6. **Tạo tài nguyên theo cơ chế an toàn:** vùng tạm riêng, quyền phù hợp, tên không dự đoán được, tránh dữ liệu chưa tin cậy trong đường dẫn điều khiển.
7. **Kiểm tra mã của bước chính:** lưu `$?` hoặc trạng thái từng công đoạn nếu pipeline có thể che lỗi; trong PowerShell, dùng error handling phù hợp.
8. **Thực hiện cleanup có kiểm soát:** chỉ giải phóng tài nguyên do script sở hữu, ghi nhận lỗi cleanup và ngăn xóa lặp.
9. **Quyết định mã cuối:** lỗi chính được ưu tiên hay lỗi cleanup được ưu tiên trong từng trường hợp.
10. **Kiểm thử cả đường đi bất thường:** thiếu input, không ghi được tệp, TERM trong lúc chờ con, cleanup lỗi, supervisor timeout và kết thúc cưỡng bức.

Đừng cố chứng minh “trap luôn chạy” bằng một lần thử `Ctrl+C` duy nhất. Một test tốt cần **quan sát file còn hay mất, trạng thái con, stdout/stderr, mã thoát của caller**, và phải cho phép tình huống tín hiệu tới trước hoặc sau một bước cấp phát.

## 18. Bài tập thực hành và đáp án

### Bài tập A — Vì sao cần `trap 0` nếu đã dọn cuối script?

Một script tạo tệp tạm, xử lý ba bước và chỉ xóa tệp sau bước thứ ba. Bước thứ hai có thể gọi `exit 7`.

**Đáp án:** đường đi `exit 7` sẽ bỏ qua câu lệnh dọn được viết sau bước thứ ba. Đăng ký **một cleanup khi shell kết thúc** bằng `trap ... 0` giúp các đường thoát bình thường và nhiều đường lỗi cùng đi qua handler. Tuy nhiên, vẫn không bảo đảm cleanup khi SIGKILL, mất điện hoặc crash nghiêm trọng.

### Bài tập B — `trap` được đăng ký hai lần

```sh
trap 'printf "A\n"' 0
trap 'printf "B\n"' 0
```

**Đáp án:** handler thứ hai thường **thay thế** handler thứ nhất cho cùng điều kiện 0; không tự có danh sách gồm cả A và B. Nếu muốn cả hai bước, viết một hàm cleanup và gọi hai thao tác trong một action có chính sách trạng thái rõ ràng.

### Bài tập C — Mất mã lỗi khi ghi log

```sh
false
printf 'Main task failed\n' >&2
exit
```

**Đáp án:** `exit` cuối có thể truyền **0** vì `printf` thành công. Sửa bằng cách lưu mã **ngay sau lệnh chính**:

```sh
false
status=$?
printf 'Main task status=%s\n' "$status" >&2
exit "$status"
```

Hãy thực hành trong **script con**, không trực tiếp trong terminal tương tác do lệnh `exit` có thể đóng phiên làm việc.

### Bài tập D — Nháy đơn hay kép khi đăng ký handler?

```sh
value='before'
trap 'printf "Value=%s\n" "$value"' 0
value='after'
```

**Đáp án:** kết quả thường là `Value=after`, vì `$value` trong action nằm trong chuỗi nháy đơn khi **đăng ký**, chỉ được shell mở rộng khi trap chạy. Nếu ghép nội dung `$value` vào action bằng nháy kép lúc đăng ký, nó có thể giữ giá trị cũ hoặc tạo rủi ro quoting.

### Bài tập E — `SIGKILL` có thể được trap không?

Một người thêm `trap 'cleanup' KILL` và muốn script luôn xóa được tệp tạm khi bị kill mạnh.

**Đáp án:** **không thể**. POSIX không cho bắt, bỏ qua hoặc đăng ký handler có hiệu lực cho `SIGKILL` và `SIGSTOP`. Cần cơ chế phục hồi ngoài tiến trình, ví dụ quản lý TTL của thư mục tạm và dọn tài nguyên tồn dư trong lần chạy sau theo quyền sở hữu đã xác minh.

### Bài tập F — Vì sao không dùng tên tạm dựa trên `$$`?

```sh
# Mẫu cần tránh:
# temp_file="/tmp/result.$$"
```

**Đáp án:** PID không phải nguồn tên ngẫu nhiên bí mật, tên có thể đoán trước, đụng độ hoặc đã tồn tại. Trong thư mục dùng chung, việc mở tên đó có thể bị tấn công qua symlink. Dùng cơ chế tạo tệp/thư mục tạm **có thao tác tạo thật và chống va chạm** như `mktemp` được hỗ trợ trên môi trường đích, với quyền phù hợp và handler chỉ xóa tài nguyên đã tạo.

### Bài tập G — Chính sách mã thoát sau cleanup lỗi

Tác vụ chính trả mã **0**, nhưng không thể xóa một tệp tạm bắt buộc phải được thu hồi. Nếu hợp đồng quy định cleanup thất bại là lỗi, mã cuối có nên là 0 không?

**Đáp án:** **không**. Script cần một mã lỗi cleanup riêng, ví dụ **4**, và ghi thông báo chẩn đoán. Nếu tác vụ chính đã trả mã 7, dự án có thể chọn ưu tiên mã 7 và vẫn log lỗi cleanup. Chính sách ưu tiên cần được mô tả trước.

### Bài tập H — Khi shell nhận TERM, child có tự dừng theo không?

Một script tạo tiến trình con bằng `&` rồi nhận SIGTERM **chỉ nhắm PID của script cha**.

**Đáp án:** **không thể khẳng định con cũng nhận TERM**. Tín hiệu nhắm PID không mặc nhiên gửi tới mọi con/cháu. Handler cha cần quản lý child bằng PID/thời hạn/manager thích hợp, và có thể phải chờ bằng `wait`. Gửi tín hiệu theo PGID có phạm vi rộng, không được dùng nếu chưa xác minh thành viên/nhóm do tác vụ sở hữu.

### Bài tập I — `ERR` có chạy trong mọi câu `if` không?

Trong Bash:

```bash
trap 'printf "ERR\n" >&2' ERR

if false; then
    printf 'Never\n'
else
    printf 'Handled in if\n'
fi
```

**Đáp án:** không nên kỳ vọng trap ERR cho lỗi `false` ở vị trí điều kiện `if`. Bash có ngoại lệ theo ngữ cảnh cú pháp cho `ERR`/`set -e`. Với lỗi cần xử lý, cấu trúc `if command; then ... else status=$?; ... fi` tường minh hơn.

### Bài tập J — Cleanup của subshell

```sh
trap 'printf "Parent exit\n"' 0
(
    trap 'printf "Subshell exit\n"' 0
    printf 'Inner work\n'
)
printf 'Outer work\n'
```

**Đáp án:** subshell có handler `0` của chính nó nên in `Subshell exit` khi kết thúc; shell cha còn chạy và in `Outer work`, rồi tới `Parent exit` khi shell cha kết thúc. Không đồng nhất vòng đời hai shell. Tác động lên file của subshell vẫn có thể tồn tại sau khi nó kết thúc.

### Bài tập K — PowerShell `finally` và non-terminating error

Một cmdlet PowerShell phát non-terminating error, không có `-ErrorAction Stop` và không có `throw`. Câu `catch` có chắc chạy không?

**Đáp án:** không. `catch` thường cần **terminating error**. Dùng `-ErrorAction Stop` cho cmdlet phù hợp khi cần chuyển lỗi thành terminating error, rồi đặt cleanup trong `finally`. Dù vậy, không hứa `finally` chạy khi host bị buộc kết thúc ngay.

### Bài tập L — Xác định đúng chủ sở hữu tài nguyên

Thư viện A tạo `temp-A`, thư viện B tạo `temp-B`, entrypoint nạp cả hai bằng dot/source. Mỗi thư viện tự cài `trap cleanup 0`. Có bảo đảm cả hai tệp được dọn không?

**Đáp án:** không. Đăng ký trap sau có thể **ghi đè** trap trước trong cùng shell. Tốt hơn là mỗi thư viện cung cấp hàm cleanup rõ ràng, còn **entrypoint** đăng ký một exit handler và gọi các cleanup đã được cấp quyền, hoặc tách các tác vụ vào subshell riêng có vòng đời và trách nhiệm rõ ràng.

### Bài tập M — Producer lỗi nhưng tệp staging có dữ liệu

Một producer ghi một phần dữ liệu rồi trả mã 7. Consumer chạy sau chỉ kiểm tra tệp không rỗng và trả mã 0. Cleanup có nên công bố tệp staging thành output chính thức không?

**Đáp án:** không. Cần kiểm tra **mã lỗi producer và mọi công đoạn bắt buộc**, xác minh định dạng và tính đầy đủ trước khi công bố. Có dữ liệu một phần không chứng minh thành công. Cleanup nên xóa hoặc giữ staging theo chính sách chẩn đoán, không công bố âm thầm.

### Bài tập N — SIGTERM và mã `143`

Một script nhận TERM, handler chạy `exit 143`. Có thể khẳng định kernel đã kết thúc script bằng tín hiệu SIGTERM không?

**Đáp án:** không. Handler đã gọi `exit` bình thường với **mã 143**. Đó là quy ước hay dùng trong môi trường Linux để diễn đạt TERM, nhưng ở mức API khác với trường hợp process thật sự bị kernel chấm dứt bởi tín hiệu. Khi supervisor yêu cầu phân biệt hai kiểu kết thúc, cần hợp đồng và kiểm thử tương ứng.

## 19. Checklist cuối bài: cleanup đúng điểm, đúng trạng thái, đúng phạm vi

- **Sở hữu:** script/hàm có thật sự tạo và sở hữu tài nguyên định dọn không?
- **Mốc đăng ký:** handler có được cài đủ sớm, nhưng sau khi các biến trạng thái ban đầu được đặt rõ chưa?
- **Loại sự kiện:** cần cleanup khi kết thúc bình thường, lỗi, INT, TERM hay cả HUP? Tín hiệu nào không thể bắt?
- **Một điểm exit:** có một handler trung tâm thay vì nhiều thư viện ghi đè `trap 0` không?
- **Quoting:** action trap là chuỗi mã cố định, không chèn dữ liệu không đáng tin để shell phân tích lại?
- **Mã thoát:** đã chụp trạng thái trước khi ghi log, dọn dẹp hoặc gọi chương trình khác chưa?
- **Ưu tiên lỗi:** đã định nghĩa rõ khi nào lỗi cleanup thay mã 0 và khi nào ưu tiên mã lỗi chính?
- **Tài nguyên tạm:** có tạo tên an toàn bằng tiện ích/OS phù hợp, kiểm soát quyền, tránh đường dẫn dự đoán được?
- **Xóa có giới hạn:** có tránh `rm -rf` theo biến không xác thực, chỉ dọn file/tài nguyên đã biết?
- **Idempotence:** cleanup có chịu được việc chạy lại hoặc thiếu một số tài nguyên chưa tạo không?
- **Tiến trình con:** đã lưu PID, dùng `wait`, hiểu khác biệt PID/PGID và không gửi tín hiệu hàng loạt mù quáng?
- **Subshell/pipeline:** handler có nằm trong đúng tiến trình sở hữu tài nguyên và trạng thái của producer có được quan sát?
- **POSIX/Bash:** có phân biệt trap 0/EXIT với các tính năng riêng Bash như ERR/DEBUG/RETURN và ngoại lệ `set -e`?
- **PowerShell:** có dùng `try/finally` theo vòng đời, xử lý terminating/non-terminating errors và mã thoát cho caller?
- **Giới hạn thực tế:** có kế hoạch cho SIGKILL, mất điện, child treo, supervisor timeout và tệp tạm tồn dư?
- **Kiểm thử:** đã quan sát cả stdout/stderr, mã cuối, file tạm, PID con và trạng thái khi lỗi/signal trong môi trường đích?

**Kết luận:** `trap` là công cụ giúp shell thực hiện mã khi có sự kiện nhất định, nhưng **không phải bộ bảo đảm dọn dẹp tuyệt đối**. Một thiết kế đáng tin cần có một chủ sở hữu tài nguyên rõ ràng, handler sớm nhưng không xóa nhầm, đường đi lỗi giữ nguyên mã thoát, cleanup có khả năng chạy lại và cơ chế quản lý tiến trình con phù hợp. Trong POSIX sh/Bash, thường đặt một điểm `trap 0` để thu hồi tài nguyên, kết hợp chính sách `INT`/`TERM` rõ ràng; trong PowerShell, `try/finally` đảm nhiệm cleanup theo phạm vi thực thi. Khi tách biệt **tài nguyên, tín hiệu, dữ liệu và trạng thái**, script sẽ an toàn hơn, dễ chẩn đoán hơn và dễ đưa vào tự động hóa có kiểm soát.
