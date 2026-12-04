# Tệp tạm, dọn dẹp và phục hồi khi bị ngắt

## 1. Vì sao một tác vụ tự động hóa cần kế hoạch dọn dẹp?

Hãy tưởng tượng một script định kỳ tải dữ liệu, giải nén, kiểm tra rồi xuất báo cáo. Nó tạo ra vài tệp trung gian. Nếu mọi bước thành công, script xóa chúng và hoàn tất. Nhưng điều gì xảy ra khi mạng đứt ở bước tải, người vận hành nhấn Ctrl+C, ổ đĩa đầy, tiến trình bị kill hoặc máy mất điện?

Một script thiếu thiết kế có thể để lại **tệp nhạy cảm trong thư mục tạm**, báo cáo chỉ ghi được một nửa, lock giả khiến lần chạy sau không thể bắt đầu, hoặc ghi đè dữ liệu tốt bằng nội dung hỏng. Tệ hơn, một lệnh dọn dẹp dùng đường dẫn chưa kiểm chứng có thể xóa **nhầm dữ liệu thật**.

Bài học thuộc chương **Tự động hóa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Chúng ta vận dụng kiến thức về shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline, mã thoát và tiến trình; đồng thời phân biệt Bash với PowerShell để viết các job an toàn, dễ kiểm tra. Trọng tâm không phải “mẹo xóa một file”, mà là **vòng đời tài nguyên tạm và khả năng phục hồi khi tiến trình không kết thúc bình thường**.

### 1.1. Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt dữ liệu tạm, artifact đầu ra, checkpoint, lock và dữ liệu phải giữ lại để phục hồi.
- Tạo tệp/thư mục tạm **không đoán được và khó đụng tên**, hiểu quyền truy cập và nguy cơ symlink.
- Dùng `mktemp`, `umask` và `trap` trong Bash để dọn tài nguyên khi thoát bình thường hoặc khi xử lý được tín hiệu.
- Giữ nguyên mã thoát của tác vụ khi cleanup cũng có thể thất bại.
- Dùng `try/finally` và `-LiteralPath` trong PowerShell, hiểu giới hạn khi host bị kill.
- Nhận biết giới hạn của batch/CMD và dùng trình quản lý tác vụ/tiến trình ngoài khi cần.
- Phân biệt **atomic visibility** của thao tác đổi tên với **durability** sau crash/mất điện.
- Thiết kế publish qua file tạm, validate trước khi công bố, retry idempotent và phục hồi job dang dở.
- Kiểm thử các tình huống Ctrl+C, `SIGTERM`, timeout, disk-full, race, process crash và chạy đồng thời.

### 1.2. Chu trình một job an toàn

```mermaid
flowchart TD
    A["Nhận yêu cầu / job ID"] --> B["Kiểm tra input và đường dẫn đích"]
    B --> C["Tạo workspace tạm độc lập, quyền hạn phù hợp"]
    C --> D["Ghi dữ liệu trung gian"]
    D --> E{"Bước xử lý hợp lệ?"}
    E -->|"Không"| F["Đánh dấu thất bại và cleanup an toàn"]
    E -->|"Có"| G["Kiểm tra artifact + chuẩn bị commit"]
    G --> H{"Có thể publish nguyên vẹn?"}
    H -->|"Không"| F
    H -->|"Có"| I["Publish theo giao thức đã định"]
    I --> J["Dọn tệp tạm + ghi nhận kết quả"]
    F --> K["Trả mã lỗi, giữ thông tin để phục hồi khi cần"]
    J --> L["Trả mã thành công"]
```

Điểm quan trọng: **cleanup là một giai đoạn có thiết kế**, không phải hành động hy vọng dòng cuối cùng của script sẽ luôn được chạy.

## 2. Phân loại tài nguyên trước khi xóa

Không phải mọi file xuất hiện giữa quá trình đều là “tệp tạm có thể xóa”.

| Loại | Ví dụ | Chính sách phổ biến |
| --- | --- | --- |
| **Scratch/intermediate** | Tệp giải nén, dữ liệu chuyển đổi giữa hai bước | Xóa khi job hoàn tất hoặc thất bại nếu không cần điều tra |
| **Staged output** | `.report.tmp.XYZ` đang chuẩn bị publish | Chỉ chuyển thành artifact chính thức sau validate |
| **Published artifact** | `report.json` đã cam kết | Không xóa trong cleanup thông thường |
| **Checkpoint** | Đã xử lý tới record 5.000 | Giữ theo retention để resume nếu có thiết kế |
| **Journal/manifest** | Job đang `PREPARED`/`COMMITTED` | Dùng cho recovery, không xóa tùy tiện |
| **Lock/lease** | Tín hiệu một job đang giữ tài nguyên | Phải có quy tắc sở hữu và xử lý stale lock |
| **Diagnostic** | Log lỗi đã được lọc secrets | Giữ/xóa theo chính sách điều tra và bảo mật |

### 2.1. Tệp tạm khác artifact công bố

Một file `report.tmp` có thể chứa bản dữ liệu **chưa kiểm tra**. Khi publish, hệ thống cần thay đổi trạng thái của nó thành một artifact đáng tin. Không nên cho consumer đọc file tạm như thể đó là kết quả hoàn chỉnh.

Với hệ thống có checkpoint, một số “tệp trung gian” thực tế là **dữ liệu phục hồi**. Xóa sạch mọi thứ trong `finally` có thể phá khả năng resume. Phải xác định **những gì xóa ngay**, **những gì chỉ xóa sau commit** và **những gì cần retention**.

### 2.2. Chủ sở hữu quyết định cleanup

Một script chỉ nên xóa tài nguyên **nó tự tạo hoặc được chỉ định rõ để quản lý**. Không dùng `rm -rf /tmp/*` hay `Remove-Item -Recurse $env:TEMP\*` để “dọn sạch”: những thư mục ấy còn thuộc các tiến trình/người dùng khác.

Quy tắc an toàn:

1. Có **workspace riêng cho mỗi lần chạy**, tên khác nhau.
2. Lưu đường dẫn workspace thật ngay sau khi tạo.
3. Chỉ cleanup **đúng workspace đó**.
4. Không dùng input người dùng trực tiếp làm mục tiêu xóa đệ quy.
5. Không giả định tên có tiền tố giống nhau thì có cùng chủ sở hữu.

### 2.3. Nhãn trạng thái có ý nghĩa hơn sự tồn tại của file

Sự tồn tại của `report.json` không chứng minh file đã ghi đủ. Một cách tổ chức có thể là:

```text
job-84/
  state.json             # trạng thái checkpoint/manifest
  staging/               # chỉ job 84 sở hữu
  logs/                  # có retention
published/
  report-84.json         # chỉ coi là hoàn chỉnh sau publish
```

Đây là sơ đồ khái niệm, không yêu cầu tạo các file này trong bài thực hành. Một hệ thống lớn có thể dùng database/object storage thay cho filesystem; **nguyên tắc sở hữu và commit vẫn tương tự**, nhưng cách đảm bảo atomic/durable khác.

## 3. Tạo tệp tạm an toàn: đừng ghép tên cố định

Mẫu nguy hiểm:

```sh
# KHÔNG dùng trong nơi chia sẻ hoặc có dữ liệu thật:
temporary=/tmp/export.tmp
echo "data" > "$temporary"
```

Một process khác có thể đang dùng cùng đường dẫn; trong môi trường bị kiểm soát bởi bên khác, kẻ tấn công có thể chuẩn bị trước một file/symlink dẫn sang vị trí nhạy cảm. Redirection kiểu `>` **ghi đè** dữ liệu nếu path đã tồn tại và quyền cho phép.

### 3.1. Tên ngẫu nhiên chưa đủ: tạo phải có tính loại trừ

Chiến lược tốt là dùng API **tạo file mới theo cách atomically fail nếu đã tồn tại**, thường tương đương `O_CREAT | O_EXCL` trên POSIX hoặc `FileMode.CreateNew` trong .NET. Điều này quan trọng hơn việc chỉ nối PID/thời gian vào tên file.

Ví dụ `report-$$.tmp` dễ va chạm theo thời gian và có thể bị đoán. GUID/UUID có xác suất va chạm rất nhỏ nhưng vẫn nên dùng **primitive tạo độc quyền** khi cần tránh TOCTOU (*time-of-check to time-of-use*).

### 3.2. Chọn đúng thư mục tạm

Các môi trường có thể dùng `TMPDIR` trên Unix hoặc `TEMP`/`TMP` trên Windows. Đây là **nguồn gợi ý vị trí**, không phải giấy phép tin tuyệt đối. Một đường dẫn tạm do environment cung cấp vẫn có thể không tồn tại, hết dung lượng, không có quyền, hoặc trỏ tới filesystem khác đích xuất.

Một số job nên tạo temp ngay trong **thư mục đích** để có thể dùng thao tác đổi tên cùng filesystem. Một số job xử lý secrets nên dùng **workspace tách biệt với quyền chặt**. Cần chọn theo mục tiêu bảo mật/commit, không theo một đường dẫn mặc định bất biến.

### 3.3. Quyền truy cập và `umask`

Trong shell POSIX, `umask` hạn chế quyền tạo file/directory. Đối với tệp trung gian chứa dữ liệu nhạy cảm, thường dùng:

```sh
umask 077
```

Khi chương trình tạo file mới theo mode thông thường, `umask 077` giúp bỏ quyền group/others. **Nó không tự sửa quyền file đã có**, không thay ACL mặc định trên mọi filesystem và không bảo vệ trước kẻ có quyền tương đương/superuser.

Đặt `umask` ở **script/subshell có phạm vi rõ**, tránh thay session người vận hành rồi quên khôi phục.

### 3.4. Sticky bit không giải quyết mọi rủi ro

Trên Unix, thư mục tạm dùng chung thường có sticky bit để giới hạn ai được xóa entry của ai. Nhưng chỉ dựa vào sticky bit **không bảo vệ** khỏi việc sử dụng tên dễ đoán, symlink race, chmod rộng hoặc đọc dữ liệu chưa được bảo vệ.

Không tự thay permissions của `/tmp`; tạo **workspace riêng với quyền hợp lý**.

### 3.5. Symlink, hard link và đường dẫn đích

Nếu cleanup chạy với đặc quyền cao hoặc đi theo đường dẫn không tin cậy, một symlink/hard link có thể làm thao tác ghi/chmod/xóa tác động tới tài nguyên ngoài dự kiến. Các hệ thống có cơ chế chống race/symlink khác nhau, nhưng một quy tắc thực tế là:

- Không dùng tên tạm đoán trước trong thư mục bị người khác ghi được.
- Không mở lại file bằng một path không đáng tin sau bước kiểm tra `exists` rồi cho rằng vẫn cùng một đối tượng.
- Giữ file descriptor/handle đã mở khi API hỗ trợ.
- Không chạy cleanup đệ quy trên path vừa đọc từ dữ liệu không tin cậy.

## 4. Bash: `mktemp` cho workspace riêng

`mktemp` phổ biến trên GNU/Linux, BSD và macOS, nhưng **không phải lệnh bắt buộc của mọi POSIX sh**. Một số option/template khác nhau theo implementation. Khi chọn mẫu dưới đây, hãy ghi rõ môi trường có `mktemp -d`.

### 4.1. Tạo thư mục tạm có tên riêng

```bash
#!/usr/bin/env bash
set -u
umask 077

work_dir="$(mktemp -d)" || {
    printf 'Cannot create temp directory\n' >&2
    exit 2
}

printf 'Workspace: %s\n' "$work_dir"
```

`mktemp -d` tạo một thư mục có tên duy nhất theo cơ chế của implementation; script chỉ dùng kết quả **nếu tạo thành công**. Dấu quote bảo đảm path vẫn là một argument nếu chứa khoảng trắng.

Đoạn này **chưa có cleanup**, chỉ minh họa cách tạo. Trong phần tiếp theo, ta sẽ kết hợp trap và kiểm tra đường dẫn để dọn tài nguyên đúng lúc.

### 4.2. Không dùng lại nguyên workspace cũ một cách mù quáng

Một lần chạy mới nên tạo thư mục khác. Nếu cần **resume**, hãy làm việc với checkpoint/manifest có job ID và cơ chế ownership riêng thay vì quét tên tạm rồi coi tất cả là job của mình.

Một thư mục cũ có thể đang được process khác dùng, chứa artifacts từ phiên bị ngắt hoặc bị thay đổi. Cleanup phải có **phạm vi sở hữu**, không đơn giản chọn “thư mục nào có tên `job-*`”.

### 4.3. File tạm và directory tạm phục vụ mục tiêu khác

- File tạm đơn lẻ thích hợp cho một output, ví dụ `mktemp "$target_dir/.report.XXXXXX"` ở thư mục đích trên một hệ hỗ trợ cú pháp ấy.

- Workspace directory thích hợp cho nhiều file, giải nén, staging và log.

- File staging phải cùng filesystem với đích nếu muốn dựa vào **atomic rename trong phạm vi filesystem**.

Đừng trộn **temp dùng để xử lý** trong `/tmp` với **temp dùng để commit** ở volume khác rồi cho rằng `mv` luôn atomic: chuyển khác filesystem có thể cần copy+delete.

## 5. Bash: dọn tệp tạm bằng `trap` mà vẫn giữ mã thoát

Trong Bash, `trap` cho phép đăng ký hành động khi shell nhận một số tín hiệu hoặc khi thoát qua sự kiện `EXIT`. Đây là công cụ quan trọng để gắn **cleanup với vòng đời của script**.

### 5.1. Mẫu tương đối đầy đủ cho một workspace riêng

Ví dụ sau chạy trên Bash có `mktemp -d` và `rm --` thông dụng. Nó chỉ tạo/xóa thư mục tạm do lần chạy **tự tạo**, không chạm đến nội dung thật ở ngoài workspace.

```bash
#!/usr/bin/env bash
set -u
umask 077

work_dir=''

cleanup() {
    local original_status=$?
    local final_status="$original_status"

    # Ngăn EXIT trap chạy lặp lại khi hàm gọi exit.
    trap - EXIT HUP INT TERM

    if [[ -n "$work_dir" && -d "$work_dir" ]]; then
        if ! rm -rf -- "$work_dir"; then
            printf 'Cannot remove private workspace\n' >&2
            if (( final_status == 0 )); then
                final_status=70
            fi
        fi
    fi
    exit "$final_status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

work_dir="$(mktemp -d)" || {
    printf 'Could not create workspace\n' >&2
    exit 2
}

printf 'staged value\n' > "$work_dir/result.txt" || exit 3
[[ -s "$work_dir/result.txt" ]] || exit 4
printf 'Demo completed\n'
```

Các điểm cần hiểu:

1. `work_dir=''` được khởi tạo trước trap: nếu bước tạo temp lỗi, cleanup không có đường dẫn rỗng nào để xóa.
2. `mktemp -d` trả đường dẫn **chỉ sau khi tạo thành công**.
3. `trap cleanup EXIT` đăng ký hành động dọn khi shell **thực sự thực hiện lối thoát**.
4. `trap 'exit 130' INT` và `trap 'exit 143' TERM` chuyển một số tín hiệu có thể xử lý thành `exit`, từ đó kích hoạt EXIT trap.
5. `local original_status=$?` phải là thao tác đầu trong cleanup để giữ mã của đường thoát trước đó.
6. `trap - EXIT ...` loại bỏ trap trước `exit` cuối nhằm tránh gọi dọn lặp vô hạn.
7. `rm -rf -- "$work_dir"` chỉ dùng với đường dẫn đã được script tạo và giữ kín; không bao giờ thay `work_dir` bằng input không tin cậy.
8. Nếu tác vụ trước đó thành công nhưng cleanup thất bại, ví dụ chọn mã `70` để **không âm thầm báo thành công**. Đây là **mã ví dụ do ứng dụng chọn**, không phải mã cleanup tiêu chuẩn cho mọi hệ.

**Phạm vi bảo đảm:** mẫu không bảo vệ nếu script bị `SIGKILL`, máy mất điện, ổ đĩa hỏng hoặc process bị OS kết thúc trước khi chạy trap. Nó cũng không tự dọn những file tạm mà **tiến trình con tạo ở vị trí khác**.

### 5.2. Vì sao lưu `$?` phải xảy ra trước cleanup?

Với đoạn sai:

```bash
cleanup_wrong() {
    rm -f -- "$temp_file"
    printf 'cleanup done\n'
    exit $?
}
```

`$?` ở `exit` là trạng thái của **printf**, thường là 0, không còn là trạng thái tác vụ trước đó. Script có thể báo thành công dù bước chính vừa thất bại.

Mẫu đúng về ý tưởng:

```bash
cleanup_correct() {
    local status=$?
    # Chỉ xóa một file đã được tạo bởi script.
    if [[ -n "$temp_file" ]]; then
        rm -f -- "$temp_file" || true
    fi
    return "$status"
}
```

Trong một `EXIT` trap, `return` có thể cho phép shell tiếp tục quá trình thoát với status phù hợp, nhưng khi cần **chính sách cleanup failure** hoặc signal rõ, mẫu phần 5.1 điều khiển `exit` minh bạch hơn. Đừng tự lấy mã của lệnh dọn làm mã của tác vụ mà không có chính sách.

### 5.3. `set -e` không thay thế kiểm tra lỗi có chủ đích

`set -e` (*errexit*) trong Bash có nhiều ngoại lệ theo ngữ cảnh: điều kiện `if`, toán tử AND/OR, command substitution, function được gọi từ điều kiện và pipeline. Vì vậy:

```bash
set -e
step_a
step_b
```

không phải lời cam kết “mọi lỗi ở bất kỳ nơi nào đều dẫn tới cleanup theo cách tôi kỳ vọng”. Hãy:

- Kiểm tra từng bước quan trọng với `if command; then ... else ... fi` hoặc `command || exit code` khi phù hợp.
- Kiểm tra mã của **producer** trong pipeline, không chỉ công cụ hiển thị log.
- Tránh viết một hàm cleanup có lỗi xảy ra trước khi mã gốc được lưu.
- Dành một đường lỗi rõ cho validation, timeout và lỗi ghi file.

Nếu có `set -u`, đừng đọc một biến chưa khởi tạo trong trap. Cách dùng `${work_dir-}` cũng hữu ích khi biến có thể chưa được set.

### 5.4. Cleanup idempotent

Một hàm cleanup tốt có thể được gọi nhiều lần mà không gây hại:

- File đã mất: không xóa nhầm file khác.
- Workspace chưa tạo được: không gọi lệnh xóa trên path rỗng.
- Artifact đã publish: không dọn artifact chính thức.
- Reader hoặc tiến trình con đã dừng: không coi đó là lý do gửi kill tới PID vừa được tái sử dụng.

`rm -f` bỏ qua trường hợp file không tồn tại, nhưng **không tự biến mọi thao tác thành idempotent** nếu đường dẫn có thể trỏ sang đối tượng khác hoặc lệnh cleanup có tác dụng phụ.

## 6. Tín hiệu, Ctrl+C và giới hạn của `trap`

Trên POSIX, một process có thể nhận các tín hiệu như `SIGINT`, `SIGTERM`, `SIGHUP`. Bash hỗ trợ `trap` để xử lý nhiều tín hiệu, nhưng có **những trường hợp không thể bắt và không thể dọn tại chỗ**.

### 6.1. Tín hiệu phổ biến trong một job

| Tín hiệu | Tình huống hay gặp | Có thể đăng ký trap? |
| --- | --- | --- |
| `INT` | Người dùng Ctrl+C ở terminal trong nhiều trường hợp | Thông thường có, tùy cách process chạy |
| `TERM` | Scheduler/CI/service yêu cầu kết thúc | Thông thường có |
| `HUP` | Terminal/session liên quan bị ngắt trong một số cấu hình | Thông thường có |
| `KILL` | Buộc kết thúc process | **Không** |
| `STOP` | Dừng process | **Không** |

Không hứa rằng mọi thao tác Ctrl+C sẽ kích hoạt đúng một trap trong mọi trường hợp. Terminal gửi tín hiệu tới **foreground process group**; shell, child, wrapper và chế độ interactive/noninteractive có thể có hành vi khác nhau.

### 6.2. `EXIT` không phải `finally` của toàn hệ thống

`trap 'cleanup' EXIT` chạy khi shell thực hiện đường thoát được hỗ trợ. Nó **không chạy được** nếu:

- Process bị `SIGKILL`.
- Máy mất điện hoặc kernel crash.
- Process bị kết thúc trước khi shell đủ khả năng thực hiện handler.
- Runtime hoặc tình trạng lỗi làm shell không tiếp tục được.

Vì thế, một job quan trọng cần **cơ chế phục hồi ở lần chạy tiếp theo** bên cạnh cleanup khi thoát bình thường.

### 6.3. Trap có thể bị trì hoãn khi shell đang chờ child

Trong Bash, nếu shell đang chờ một foreground command, cách xử lý trapped signal có thể bị trì hoãn tới khi lệnh con kết thúc/việc chờ thay đổi. Một chương trình con bỏ qua tín hiệu hoặc chặn I/O có thể làm bạn tưởng trap “không hoạt động ngay”.

Không sử dụng trap làm deadline chính xác tới mili-giây hoặc giả định nó dừng mọi process con/cháu. Khi cần cancel đáng tin, dùng timeout/process supervisor kết hợp cơ chế process group/job object phù hợp.

### 6.4. Vì sao chỉ `trap cleanup INT TERM` có thể chưa đủ?

Nếu tín hiệu được handler “xử lý” xong mà handler **không yêu cầu script thoát**, script có thể tiếp tục thực hiện các lệnh tiếp theo. Vì thế, ví dụ phần 5 dùng:

```bash
trap 'exit 130' INT
trap 'exit 143' TERM
```

để đi theo đường `EXIT`. Các mã 130/143 là **quy ước thực hành của Bash**, thường tương ứng `128 + số tín hiệu`, không phải một chuẩn mã lỗi nghiệp vụ toàn hệ điều hành.

### 6.5. Shell bị hủy không có nghĩa child bị hủy

Một script có thể khởi động công cụ chạy nền. Nếu script bị dừng, công cụ ấy **có thể tiếp tục sống** tùy process group, hệ điều hành và cách khởi chạy. Trong cleanup, gửi `kill` tới PID chưa được xác minh có thể trúng một process khác sau khi PID được tái sử dụng.

Muốn quản lý child, hãy ghi nhận **đúng handle/process object**, chờ kết thúc khi có thể, và sử dụng process group/job được tạo cho riêng job. Không lấy một PID đọc từ file cũ rồi gửi tín hiệu một cách mù quáng.

### 6.6. Không giữ lock để “bảo vệ cleanup” sau khi đã chết

Một lock file thông thường có thể còn tồn tại sau crash. Nếu chỉ kiểm tra file có tồn tại để kết luận “job đang chạy”, lần chạy sau có thể bị chặn mãi. Ngược lại, xóa lock tùy tiện vì file “đã cũ” có thể cho hai job chạy đồng thời.

Phần sau sẽ phân biệt **lock gắn với tài nguyên kernel** và **file marker**, cùng chiến lược recovery.

## 7. PowerShell: `try/finally` và tệp tạm do script sở hữu

Trong PowerShell, `try { ... } finally { ... }` giúp chạy cleanup khi luồng điều khiển rời khối `try` qua đường mà runtime vẫn có thể xử lý. Để tạo tệp tạm, .NET có `[IO.Path]::GetTempFileName()`: hàm này **thực sự tạo file mới**, không chỉ sinh ra một tên để chương trình tự mở về sau.

### 7.1. Ví dụ tạo, ghi và xóa một tệp tạm

```powershell
$ErrorActionPreference = 'Stop'
$tempFile = [System.IO.Path]::GetTempFileName()

try {
    Set-Content -LiteralPath $tempFile -Value 'demo data' -Encoding UTF8

    if (-not (Test-Path -LiteralPath $tempFile -PathType Leaf)) {
        throw 'Staging file is missing.'
    }

    Write-Output 'Demo file has been staged'
}
finally {
    if (Test-Path -LiteralPath $tempFile -PathType Leaf) {
        Remove-Item -LiteralPath $tempFile -Force -ErrorAction Stop
    }
}
```

Tệp chỉ chứa dữ liệu demo, được tạo trong thư mục temp của tiến trình, và chỉ chính **đường dẫn mà API vừa tạo** được dọn. Không thay `$tempFile` bằng `$env:TEMP` hay thư mục cha rồi áp `-Recurse`.

`GetTempFileName()` có thể báo lỗi nếu thư mục tạm không truy cập được, hết dung lượng hoặc trong một số runtime cũ đạt giới hạn nội bộ. Nó tạo **một file**; với job có nhiều intermediates, cần một workspace directory riêng được tạo theo cơ chế đủ an toàn cho threat model.

### 7.2. Vì sao `-LiteralPath` quan trọng?

Trong PowerShell, `-Path` có thể diễn giải các ký tự wildcard như `*`, `?` hoặc `[ ]`. Khi thao tác đúng tệp đã được tạo hay tệp được xem như dữ liệu, `-LiteralPath` giúp không mở rộng các wildcard ngoài ý định.

Nhưng `-LiteralPath` **không xác minh file an toàn** và không bảo vệ một path không tin cậy khỏi symlink/race. Độ tin cậy của nguồn path và quyền trên filesystem phải được kiểm tra riêng.

### 7.3. Cleanup khi có exception

```powershell
$tempFile = [IO.Path]::GetTempFileName()
$primaryError = $null

try {
    throw 'Processing failed'
}
catch {
    $primaryError = $_
    throw
}
finally {
    try {
        if ([IO.File]::Exists($tempFile)) {
            [IO.File]::Delete($tempFile)
        }
    }
    catch {
        if ($null -ne $primaryError) {
            Write-Warning 'Cleanup also failed; primary error is retained.'
        } else {
            throw
        }
    }
}
```

Ví dụ **cố ý ném lỗi** để cho thấy `finally` được thực hiện; đây là bài thử, không phải script thành công. Trong ứng dụng thực, cần ghi chẩn đoán cleanup có cấu trúc/không lộ dữ liệu và quyết định mã thoát rõ nếu cleanup thất bại. Một exception trong `finally` không được quản lý có thể che mất exception trước.

### 7.4. PowerShell `finally` không chống được mọi kiểu ngắt

Thông thường `finally` được thực hiện khi khối `try` hoàn tất hoặc exception được runtime xử lý. Tuy nhiên, **process bị kill, host crash, máy mất điện** có thể làm nó không chạy. Ctrl+C cũng chịu ảnh hưởng của host, phiên bản PowerShell và trạng thái pipeline; không được hứa mọi lần bấm Ctrl+C đều chạy cleanup.

Nếu job cần phục hồi chắc chắn sau mất điện, phải thiết kế **staged output, manifest/checkpoint và recovery ở lần khởi động tiếp theo** bên cạnh `try/finally`.

### 7.5. Lưu mã native process trước khi dọn

```powershell
& some-native-tool --check
$taskCode = $LASTEXITCODE

# Cleanup được quản lý trong try/finally ở phạm vi phù hợp.
if ($taskCode -ne 0) {
    exit $taskCode
}
```

Đây là mẫu cú pháp, chỉ chạy khi `some-native-tool` được cài và tin cậy. Phải lưu `$LASTEXITCODE` ngay sau native call, không chờ một native tool khác cập nhật biến. Lỗi không spawn được phải xử lý riêng; `$LASTEXITCODE` cũ không thay được kết quả spawn.

### 7.6. Đóng handle trước khi xóa file

Trên Windows, việc xóa một file có thể thất bại nếu process hoặc thư viện còn giữ một handle với chế độ chia sẻ không cho xóa. `Remove-Item -Force` không có nghĩa “bỏ qua mọi handle lock”.

Thứ tự thường phù hợp: dừng/chờ child dùng file → flush/đóng stream → dispose handles → xóa **đúng file tạm** → ghi nhận lỗi nếu cleanup không thành công.

Với các `FileStream` hay `Process` của .NET, dùng `Dispose()` hoặc cấu trúc scope quản lý resource; đừng chỉ xóa tên file trong khi object còn sống.

## 8. CMD/batch: dọn theo đường đi dự kiến và giới hạn khi ngắt

CMD không có cơ chế tương đương đầy đủ với `trap EXIT` của Bash hay `try/finally` của PowerShell. `setlocal/endlocal` quản lý scope environment trong batch, **không phải hook dọn file khi process bị kill**.

### 8.1. Mẫu kiểm soát một thư mục demo

```bat
@echo off
setlocal

rem Example only: %RANDOM% is NOT cryptographically secure.
set "WORK=%TEMP%\batch-demo-%RANDOM%-%RANDOM%"
if exist "%WORK%\" (
    echo Demo folder already exists 1>&2
    exit /b 2
)

mkdir "%WORK%"
if errorlevel 1 exit /b 3

> "%WORK%\stage.txt" echo Demo data
if errorlevel 1 (
    set "TASK_RC=4"
) else (
    set "TASK_RC=0"
)

rem Remove only the directory created in this demo.
if exist "%WORK%\" rd /s /q "%WORK%"
endlocal & exit /b %TASK_RC%
```

**Giới hạn bắt buộc hiểu:** đây là **ví dụ minh họa batch**, không phải phương pháp tạo temp an toàn trước đối thủ có thể tạo file/symlink/reparse point trong thư mục chung. `%RANDOM%` không có tính chất mật mã và kiểm tra `if exist` trước `mkdir` có **race condition**.

Với job xử lý dữ liệu nhạy cảm hoặc chạy quyền cao, ưu tiên API tạo temp độc quyền của .NET/chương trình chuyên dụng và một thư mục có quyền truy cập phù hợp. Lệnh `rd /s /q` rất nguy hiểm khi đường dẫn sai; chỉ chạy mẫu ở môi trường bài tập, không chuyển thành `rd /s /q "%TEMP%"`.

### 8.2. `ERRORLEVEL` phải được chụp trước cleanup

```bat
@echo off
some-tool.exe
set "TASK_RC=%ERRORLEVEL%"
rem Cleanup happens here, targeting only this job's files.
exit /b %TASK_RC%
```

Đây là cú pháp minh họa, chỉ chạy khi `some-tool.exe` có thật. Đừng đọc `%ERRORLEVEL%` sau các lệnh `del`/`rd` khác rồi nghĩ đó vẫn là status của tool trước. Trong block ngoặc, `%VAR%` có thể được mở rộng sớm khi parse; nếu đang viết cả thao tác trong một block, cần thiết kế chiến lược mở rộng biến cho đúng CMD.

### 8.3. Ctrl+C, đóng console và Task Scheduler

Batch có những hành vi Ctrl+C/console control khác theo môi trường; không có một `finally` kiểu ngôn ngữ lập trình để bảo đảm dọn mọi đường ngắt. Task Scheduler có thể dừng tác vụ quá thời hạn, nhưng **tệp mà batch đã tạo vẫn có thể còn**.

Vì vậy, với batch lâu dài:

- Hạn chế tài nguyên tạm trong workspace do job sở hữu.
- Dùng status/manifest để biết job đang ở bước nào.
- Có bước recovery/garbage collection khi chạy lại.
- Không xóa mọi file trong `%TEMP%` chỉ vì scheduler báo task lỗi.
- Nếu cần transaction/cancellation phức tạp, cân nhắc PowerShell hoặc một chương trình có API process/filesystem phù hợp.

### 8.4. Không dùng `%DATE%` và `%TIME%` làm tên tạm độc quyền

Định dạng ngày/giờ phụ thuộc vùng và có thể chứa các ký tự như `/`, `:`, không hợp lệ trong nhiều tên file Windows. Hai process có thể khởi chạy trong cùng thời điểm và trùng tên. **Tên dễ đọc phục vụ log** khác với **primitive tạo tên/tệp độc quyền**.

## 9. Atomic publish: ghi tệp tạm rồi mới công bố kết quả

Một tác vụ tạo báo cáo thường cần bảo đảm người đọc không nhìn thấy file **viết dở**. Mẫu phổ biến là:

1. Tạo một file staging **cùng filesystem với đích**.
2. Ghi toàn bộ dữ liệu vào file staging.
3. Flush/đóng handle và **validate dữ liệu**.
4. Dùng thao tác đổi tên/thay thế phù hợp hệ điều hành để **công bố**.
5. Dọn file staging nếu công bố thất bại.

### 9.1. Luồng từ staging tới published

```mermaid
flowchart LR
    A["Tạo file staging cùng filesystem"] --> B["Ghi nội dung"]
    B --> C["Flush/close + validate"]
    C --> D{"Đạt schema và quyền?"}
    D -->|"Không"| E["Không publish; cleanup hoặc quarantine"]
    D -->|"Có"| F["Rename/replace theo cơ chế FS"]
    F --> G{"Publish thành công?"}
    G -->|"Có"| H["Consumer nhận artifact đã công bố"]
    G -->|"Không"| E
```

**Điểm phân biệt quan trọng:** *atomic visibility* nghĩa là người đọc thấy **tên cũ hoặc tên mới**, không thấy một phần trạng thái của thao tác rename trong phạm vi bảo đảm của filesystem. *Durability* sau mất điện là vấn đề khác, có thể cần `fsync`/flush file và directory cùng cam kết của filesystem/hardware.

### 9.2. Ví dụ Bash: publish một file nhỏ tại thư mục bài tập

**Chỉ chạy trong thư mục thử nghiệm** mà bạn có quyền tạo file, và bảo đảm `report.json` không chứa dữ liệu cần giữ; ví dụ có thể **thay thế file đích**.

```bash
#!/usr/bin/env bash
set -u
umask 077

target_dir="$(pwd -P)" || exit 2
target="$target_dir/report.json"
stage=''

cleanup() {
    local result=$?
    trap - EXIT
    if [[ -n "$stage" && -e "$stage" ]]; then
        rm -f -- "$stage" || true
    fi
    exit "$result"
}
trap cleanup EXIT

# GNU/BSD mktemp supports template endings with six X chars.
stage="$(mktemp "$target_dir/.report.XXXXXX")" || exit 3

printf '{"result":"ok","rows":12}\n' > "$stage" || exit 4
[[ -s "$stage" ]] || exit 5

# Thay check này bằng parser/schema validation thực tế.
mv -f -- "$stage" "$target" || exit 6
stage=''
printf 'Published: %s\n' "$target"
```

Ở ví dụ này, `stage` được tạo trong **cùng thư mục** với file đích; điều đó giúp tránh di chuyển giữa hai filesystem. Trên nhiều filesystem POSIX thông dụng, rename trong cùng filesystem có đặc tính atomic về **tên được công bố**, nhưng không phải mọi môi trường, mount, network filesystem hoặc loại thao tác đều có cam kết giống nhau.

**Không coi `[[ -s "$stage" ]]` là kiểm tra JSON đầy đủ.** Nó chỉ kiểm tra file không rỗng. Trong sản xuất, cần parse JSON/schema, kiểm tra số record, checksum và các điều kiện nghiệp vụ trước publish.

**Không coi `mv -f` bảo đảm bền vững sau crash:** dữ liệu có thể vẫn ở cache. Nếu yêu cầu durability nghiêm ngặt, dùng API ghi/flush, sync file và directory thích hợp, đồng thời kiểm tra bảo đảm filesystem.

### 9.3. Atomic rename có giới hạn

| Tình huống | Có thể kết luận an toàn ngay? |
| --- | --- |
| Rename file cùng filesystem POSIX hỗ trợ | Thường có atomic visibility của rename |
| Copy file từ ổ A sang ổ B | **Không** có atomic rename xuyên filesystem |
| Replace file đang mở trên Windows | Phụ thuộc API, sharing modes và filesystem |
| Network/object storage | Cần hợp đồng của dịch vụ, không suy từ local POSIX |
| Process chết trong lúc đang ghi staging | Staging có thể dở; artifact cũ nên vẫn riêng |
| Máy mất điện ngay sau `rename` | Atomic visibility không tự bảo đảm durability |

Đối với nhiều file cần publish **đồng thời**, một thao tác rename từng file không tự tạo transaction nhiều file. Có thể dùng **manifest/pointer version** hoặc cơ chế transaction của database/object storage tùy ứng dụng.

### 9.4. PowerShell/Windows: không tự coi `Move-Item` là atomic replace

PowerShell có `Move-Item`, nhưng behavior khi đích tồn tại, file đang mở hoặc filesystem khác nhau có thể khác giữa phiên bản/nền tảng. Với yêu cầu atomic replace Windows, .NET có các API như `File.Replace` trong điều kiện hỗ trợ, hoặc API hệ thống thích hợp; cần thiết kế backup/recovery và kiểm thử trên filesystem đích.

Không có một biểu thức `Move-Item -Force` duy nhất bảo đảm **atomicity + durability + rollback** cho mọi đường dẫn và mọi phiên bản Windows.

### 9.5. Public artifact nên có định danh/version rõ

Một chiến lược khác là tạo artifact bất biến:

```text
published/
  report-20261204-001.json
  report-20261204-002.json
  current-manifest.json
```

Consumer đọc manifest để biết **version đã commit**. Chỉ thay manifest ở bước publish giúp tránh người đọc thấy nhiều file ở các version khác nhau. Nhưng việc công bố manifest cũng phải dùng cơ chế atomic/durable phù hợp, kiểm tra checksum và xử lý tình huống manifest trỏ đến file đã mất.

## 10. Sau crash, ai dọn được phần còn sót?

Một tiến trình bị `SIGKILL` hoặc một máy mất điện **không thể tự chạy cleanup sau khi đã chết**. Nếu yêu cầu hệ thống không tích tụ temp và có khả năng phục hồi, cần một cơ chế **thực hiện ở lần chạy tiếp theo hoặc bởi một thành phần khác**.

### 10.1. Recovery không đồng nghĩa xóa mọi file cũ

Một thư mục tạm từ hôm qua có thể là:

- Phần thừa của job đã crash và có thể xóa.
- Workspace của một job vẫn đang chạy rất lâu.
- Checkpoint cần dùng để resume.
- Artifact đã staging nhưng chưa được commit.
- Bằng chứng cần giữ để điều tra sự cố.
- Thư mục do người khác tạo với tên gần giống.

Vì thế, “xóa mọi tệp cũ hơn 24 giờ” **không an toàn mặc định**. Tuổi file không chứng minh ownership hoặc trạng thái job.

### 10.2. Metadata tối thiểu cho một job có thể phục hồi

Ví dụ một manifest logic:

```json
{
  "job_id": "export-84",
  "attempt_id": "a1",
  "state": "STAGING",
  "created_at": "2026-12-04T07:30:00Z",
  "workspace": "work/export-84/a1",
  "output": "published/report-84.json",
  "expected_format": "json",
  "owner": "report-service"
}
```

Đây là **mô hình minh họa**, không phải file cần tạo bằng tay trên máy dùng chung. Trong thực tế, không được tin dữ liệu `workspace` từ một manifest chưa xác minh để gọi `rm -rf`. Cần xác nhận **nguồn gốc, đường dẫn canonical, phạm vi root cho phép, ACL và ownership**.

### 10.3. State machine cho phép recovery

Một mô hình trạng thái:

```text
NEW -> RUNNING -> STAGED -> VERIFIED -> COMMITTED
                \            \
                 \-> FAILED     \-> FAILED
                       |
                       v
                    CLEANED
```

Mỗi chuyển trạng thái phải có ý nghĩa:

- `RUNNING`: job có thể đang ghi intermediates.
- `STAGED`: có artifact tạm nhưng chưa xác nhận đúng.
- `VERIFIED`: artifact vượt qua validation nhưng chưa chắc đã publish.
- `COMMITTED`: consumer được phép xem artifact chính thức.
- `FAILED`: có lỗi; có thể còn output một phần.
- `CLEANED`: tài nguyên tạm thuộc job đã được thu hồi hoặc chuyển sang retention.

Một crash có thể xảy ra **giữa ghi dữ liệu và ghi manifest**. Do đó cần quy tắc xử lý *mọi trạng thái không xác định*, không giả định manifest và filesystem luôn cập nhật cùng lúc.

### 10.4. Recovery dựa trên bất biến

Thay vì chỉ xem timestamp, hãy đặt các **invariants**:

1. Chỉ job sở hữu workspace được phép thay đổi nó.
2. File có thể được consumer sử dụng khi **commit marker/manifest hợp lệ**.
3. Retry không gây hai lần publish cùng một kết quả nghiệp vụ.
4. Workspace không còn active chỉ được thu hồi khi đã **xác minh lease/ownership**.
5. Cleanup thất bại được ghi nhận và có thể chạy lại an toàn.

Đây là điều kiện thiết kế; không phải công cụ tự động bảo đảm chỉ vì bạn đặt các tên trạng thái ấy.

### 10.5. Khi khởi động lại, kiểm tra theo thứ tự

Một job controller có thể:

1. Kiểm tra **manifest và quyền truy cập** của job cần phục hồi.
2. Xác định phiên/job owner cũ còn active hay không bằng lock/lease đáng tin.
3. Đối chiếu trạng thái manifest với file staging và artifact đã publish.
4. Nếu đã commit hợp lệ, **không publish lại**; chỉ cleanup phần thừa.
5. Nếu staging hợp lệ nhưng chưa commit, cân nhắc resume commit khi protocol cho phép.
6. Nếu staging không đủ/không hợp lệ, đánh dấu thất bại và cleanup/quarantine theo retention.
7. Ghi lại kết quả recovery và không xóa ngoài workspace được chứng minh thuộc job.

Nếu chỉ lưu một PID trong file, **PID có thể đã được tái sử dụng** sau khi process cũ chết. Vì vậy `kill -0 PID` hay xem một process cùng số PID tồn tại **không đủ** để xác nhận đó là job cũ.

### 10.6. Recovery worker riêng

Một số hệ thống dùng **janitor/reaper** chạy định kỳ, thay vì để từng job tự dọn mọi orphan. Janitor cần:

- Danh sách workspace/job đã được đăng ký với ownership rõ.
- Chính sách retention, TTL và quota.
- Cơ chế xác minh không đụng tài nguyên đang dùng.
- Quyền tối thiểu, logging và dry-run khi cần.
- Cách cách ly dữ liệu nghi ngờ thay vì xóa tức thì.

Không dùng cron quét nguyên `/tmp` hoặc Windows temp rồi xóa những file “không quen”.

## 11. Retry và tính idempotent

Một job bị ngắt có thể đã **gửi request lên server, tạo file, ghi database hoặc gửi email** trước khi báo lỗi. Nếu chạy lại không có kiểm soát, tác dụng phụ có thể lặp.

### 11.1. “Chạy lại không gây hại” khác “chạy lại trả cùng stdout”

Một thao tác idempotent thỏa ý tưởng: thực hiện thêm lần nữa **không tạo thêm tác dụng phụ ngoài trạng thái đích mong muốn**. Nó không nhất thiết in stdout giống nhau, nhất là khi có timestamp, ID tạm hoặc thông báo “already exists”.

Ví dụ:

| Hành động | Có thể idempotent? | Điều kiện |
| --- | --- | --- |
| Tạo cùng file theo content hash | Có | Không thay file ngoài phạm vi; xác nhận hash |
| Gửi một email thông thường | Thường không | Retry có thể gửi trùng |
| `mkdir` một thư mục đã tồn tại | Có thể | Cần xác nhận chính xác chủ sở hữu/path |
| Ghi đè report sau validation | Có thể | Giá trị xác định và không xen concurrent writers |
| Thêm một dòng log | Thường không | Mỗi retry thêm dòng mới |
| Tạo đơn hàng qua API | Phụ thuộc | Cần idempotency key và server hỗ trợ |

### 11.2. Job ID và attempt ID giải quyết hai nhu cầu

Một **job ID** đại diện một yêu cầu nghiệp vụ; một **attempt ID** đại diện một lần thử thực hiện. Khi retry:

```text
job-84
  attempt-a1   -> crashed at STAGED
  attempt-a2   -> resumed / recomputed
  final output -> report-84.json
```

Giữ hai định danh riêng giúp cleanup chỉ chạm **workspace của attempt**, trong khi logic idempotency ngăn job publish/tác động nghiệp vụ lặp.

### 11.3. Không thể suy toàn bộ transaction từ `exit code`

Một process có thể trả code 1 sau khi đã thay file hoặc gửi một request. Một process bị timeout có thể vẫn đang tiếp tục thực hiện. Vì vậy trước khi retry:

- Xác nhận lần trước đã dừng/quyền sở hữu được chuyển giao.
- Kiểm tra trạng thái artifact/server.
- Có khóa/idempotency key hoặc transaction hợp lệ.
- Xác định bước nào có thể chạy lại và bước nào cần compensation.

**Không** coi `exit code != 0` là chứng minh chưa có bất kỳ tác dụng phụ nào.

### 11.4. Checkpoint phải có khả năng xác minh

Checkpoint kiểu `last_line=5000` chỉ hữu ích nếu:

- Input không đổi giữa các lần chạy hoặc có version/hash.
- Có định nghĩa rõ “đã commit tới line 5000” hay mới xử lý tạm.
- Output được ghi theo cách có thể resume mà không trùng record.
- Trạng thái checkpoint được lưu bền vững phù hợp yêu cầu.

Nếu input đã đổi nhưng vẫn resume theo số dòng, dữ liệu có thể thiếu hoặc trùng. Có thể cần **input digest, source snapshot ID hoặc offset bền vững** thay vì chỉ một chỉ số.

### 11.5. Lỗi ngắt cần được thể hiện trong contract

Một API điều phối job nên phân biệt ít nhất:

```text
SUCCEEDED
FAILED_VALIDATION
FAILED_EXECUTION
CANCELLED
TIMED_OUT
RECOVERY_REQUIRED
```

Một lần timeout có thể chưa biết child đã dừng hay chưa; trạng thái `RECOVERY_REQUIRED` giúp caller **không công bố thành công và không retry mù quáng**.

## 12. Lock, lease và vấn đề chạy đồng thời

Hai job cùng ghi một file đích có thể làm hỏng dữ liệu ngay cả khi từng job đều cleanup tốt. Cần chiến lược **sở hữu tài nguyên đích**.

### 12.1. Lock file tồn tại không đồng nghĩa lock kernel

Ví dụ:

```text
/var/run/report.lock
```

Nếu chương trình chỉ kiểm tra file có tồn tại rồi tạo, cả hai bước **check-then-create** có race. Nếu process crash, file có thể còn mãi.

Một cách mạnh hơn là dùng primitive lock/creation atomic của OS hoặc API phù hợp, giữ **handle lock** trong lúc job làm việc. Nhưng mỗi primitive có bảo đảm riêng theo local/network filesystem.

### 12.2. `flock` là một cơ chế, không phải chuẩn chung cho mọi OS

Trên nhiều Linux có tiện ích `flock`:

```bash
flock -n /path/to/trusted/report.lock command args...
```

Đây là **mẫu cú pháp**; không chạy với path không đáng tin hoặc khi command chưa được xác minh. `flock` không phải lệnh POSIX bắt buộc và hành vi với network filesystem, NFS và các process không hợp tác cần được kiểm thử.

Lock kiểu advisory chỉ ngăn các process **cùng tuân thủ** cơ chế lock; một writer bỏ qua lock vẫn có thể ghi file.

### 12.3. `mkdir` như primitive giành quyền

Trong một số filesystem, tạo **một directory mới bằng operation atomic nếu chưa có** có thể làm lock đơn giản cho một job. Nhưng nếu process chết, directory lock tồn tại và cần recovery.

Không xóa một lock directory chỉ vì “quá 5 phút”: có job chạy hợp lệ hơn 5 phút. Cần lease/heartbeat và cơ chế fencing phù hợp với mức độ đồng thời/bảo đảm của hệ.

### 12.4. Lease có thời hạn và fencing token

Trong hệ phân tán, lease có thể hết hạn dù process cũ **chưa thật sự dừng** (ví dụ do mạng chậm). Nếu process cũ vẫn được phép ghi sau khi job mới lấy lease, hai writer có thể chồng chéo.

**Fencing token** tăng đơn điệu do coordinator đáng tin cấp có thể cho storage/server từ chối write từ owner đã lỗi thời. Đây là nguyên tắc nâng cao: chỉ đặt timestamp file lock không tạo được fencing.

### 12.5. Lock cũng cần dọn nhưng không được xóa lock người khác

Khi job giữ lock theo handle, hãy release/close trong cleanup. Nếu dùng lock file marker, cần xác minh token/ownership trước khi xóa. Không có một lệnh chung “xóa file lock cũ” an toàn trong mọi môi trường.

### 12.6. Nhiều process cùng xuất một tên file

Nếu job A và B cùng publish `report.json`, dù từng `mv` atomic, **last writer wins** có thể là lỗi nghiệp vụ. Có các chiến lược:

- Mỗi job publish một file **có version/ID riêng**.
- Dùng lock khi publish shared path.
- So sánh version/generation rồi commit có điều kiện.
- Chuyển quyền ghi qua một single-writer service.

“Atomic replace” không đồng nghĩa “không có race logic giữa hai writer”.

## 13. Giới hạn tài nguyên, dữ liệu nhạy cảm và vòng đời temp

Tệp tạm không miễn phí. Một quy trình tạo 10 GiB dữ liệu trung gian mỗi lần chạy, rồi bị ngắt 20 lần, có thể nhanh chóng làm đầy ổ đĩa dù mọi file đều nằm trong thư mục có tên “tmp”.

### 13.1. Không có đủ chỗ trống là lỗi bình thường cần xử lý

Một lệnh ghi file có thể thất bại khi:

- Ổ đĩa hoặc quota cạn.
- Hết inode hoặc giới hạn số file.
- Người dùng mất quyền ghi.
- Filesystem chuyển sang read-only.
- Một process khác xóa/thay path giữa chừng.
- File handle/descriptor của process đã đạt giới hạn.

**Đừng coi lệnh ghi thành công chỉ vì file tồn tại.** Sau khi ghi, kiểm tra kết quả I/O, đóng file/flush và validate kích thước/checksum/schema phù hợp.

### 13.2. Dự trữ và quota

Trước một bước xử lý lớn, có thể ước lượng kích thước staging và kiểm tra dung lượng. Nhưng **kiểm tra dung lượng ban đầu không giữ chỗ dung lượng cho bạn**: job khác có thể ghi vào cùng filesystem ngay sau đó.

Do đó cần:

- Giới hạn tổng byte/tệp của một job nếu framework hỗ trợ.
- Giới hạn số job đồng thời và số lần retry.
- Theo dõi dung lượng và số file trong workspace.
- Phát hiện lỗi ghi thực tế, không chỉ dựa vào dự báo ban đầu.
- Quy trình garbage collection có ownership và retention.

### 13.3. Dữ liệu tạm vẫn là dữ liệu cần bảo vệ

File tạm có thể chứa access token, thông tin cá nhân, kết quả giải mã hoặc bản sao database. Đặt nó trong một thư mục có tên random **không làm nó an toàn** nếu quyền truy cập rộng.

Các nguyên tắc:

1. Chọn thư mục cha có ACL/permissions phù hợp.
2. Tạo file/directory độc quyền, không dùng tên dễ đoán.
3. Hạn chế quyền ngay khi tạo; không “tạo world-readable trước, chmod sau” nếu đối thủ có thể đọc ở giữa.
4. Tránh in đường dẫn nhạy cảm và nội dung thô vào log công khai.
5. Có chính sách retention và cleanup rõ.
6. Nếu môi trường yêu cầu bảo vệ dữ liệu trên đĩa, dùng encryption/storage policy phù hợp.

### 13.4. Xóa file không chắc đã “xóa sạch” dữ liệu vật lý

`rm` hoặc `Remove-Item` thường xóa directory entry/metadata liên quan, **không bảo đảm mọi byte đã bị ghi đè** trong SSD, snapshot, backup, journal, cache hoặc filesystem copy-on-write.

Nếu dữ liệu thực sự nhạy cảm, dùng chính sách encryption at rest, key lifecycle, retention và cơ chế hủy dữ liệu được hệ thống hỗ trợ. Không hứa “cleanup đã xóa an toàn mọi dấu vết” chỉ vì lệnh xóa trả code 0.

### 13.5. Temporary storage trên container và CI

Trong container/job runner, storage tạm có thể:

- Bị xóa khi container/job kết thúc.
- Được giữ trong volume mount.
- Chia sẻ với job khác trên máy host.
- Có quota rất thấp.
- Có lifecycle khác khi dùng reusable runner.

Không dựa vào giả định “container mất thì tất cả file tạm cũng mất” nếu staging nằm trên **persistent volume**. Ngược lại, checkpoint cần resume sẽ vô dụng nếu bạn để nó trong ephemeral filesystem bị xóa khi job restart.

### 13.6. Dọn lỗi không làm mất bằng chứng

Nếu một job gặp lỗi không tái hiện được, có thể cần giữ một số file để điều tra. Nhưng giữ toàn bộ workspace vô hạn cũng làm lộ dữ liệu và lấp dung lượng.

Một chính sách hợp lý là:

- Mặc định cleanup scratch ngay.
- Chỉ giữ **artifact đã chọn** với thời hạn, giới hạn dung lượng và ACL.
- Lọc/che secrets trong log.
- Gắn job ID, loại lỗi và thời gian tạo.
- Cho phép quy trình quản trị dọn sau khi hết retention.

## 14. Dọn tiến trình con, socket và tài nguyên không phải file

Một script tự động hóa có thể khởi chạy process nền, mở pipe, dùng network socket hoặc giữ file lock. Xóa temp directory **trước khi dừng mọi process đang sử dụng nó** có thể khiến child tiếp tục ghi vào path cũ, báo lỗi bất ngờ hoặc tạo lại file.

### 14.1. Thứ tự cleanup thường phù hợp

Một quy trình:

1. Ngăn không tiếp nhận thêm việc.
2. Đánh dấu trạng thái cancelling/failed nếu có metadata bền vững.
3. Yêu cầu process con dừng theo cách công cụ hỗ trợ.
4. Chờ một thời hạn, sau đó escalate nếu cần và hợp lệ.
5. Đóng pipe, socket, stream, lock handle.
6. Thu mã thoát/trạng thái và output còn lại.
7. Xóa workspace scratch do job sở hữu.
8. Giữ checkpoint/artifact/log theo retention.

Không bắt buộc mọi công cụ có đúng tám bước, nhưng dọn **process → handle → file** thường tránh nhiều lỗi file locked.

### 14.2. Bash background jobs và `wait`

Một script Bash có thể làm:

```bash
long_running_tool &
child_pid=$!
wait "$child_pid"
child_status=$?
```

Đây là **mẫu cú pháp**, không chạy khi `long_running_tool` không tồn tại. `$!` là PID/identifier của background job gần nhất theo shell; việc dùng nó phải trong đúng tiến trình shell và đúng lúc.

Một lệnh như `kill "$child_pid"` không tự chứng minh toàn bộ process tree đã dừng; child có thể tạo grandchildren. Không cất một PID cũ vào file rồi dùng lại mà không có cơ chế xác minh process ownership.

### 14.3. Graceful shutdown trước forced termination

Trong Bash, tín hiệu `TERM` thường được dùng để yêu cầu process dừng có kiểm soát. `KILL` không cho process chạy handler. Nhưng process con có thể **bỏ qua TERM** hoặc OS có cơ chế khác; một script dừng đúng cần deadline/grace period.

Một trình giám sát (supervisor) có thể quản lý cả process group/cgroup hoặc Windows Job Object để tránh orphan. Đừng cố mô phỏng quản lý cây process đầy đủ chỉ bằng vài lệnh `kill` nếu job tạo nhiều tiến trình.

### 14.4. Reader của stdout/stderr cũng cần cleanup

Nếu parent gọi tool ngoài và redirect hai pipe, các reader tasks/threads cũng là tài nguyên. Khi timeout:

- Đừng đóng file/output sink trong khi reader còn ghi mà không đồng bộ.
- Đừng chờ pipe EOF vô hạn nếu process cháu còn giữ đầu ghi.
- Giới hạn output và thời gian drain.
- Thu lỗi riêng của các reader.
- Phân biệt output **truncated** với output hoàn chỉnh.

Tệp staging được coi là hợp lệ chỉ sau khi **producer đã kết thúc đúng hợp đồng và output được kiểm tra**, không chỉ vì file đã có bytes.

### 14.5. Cancellation là một trạng thái nghiệp vụ

Người dùng chủ động bấm Cancel không nhất thiết đồng nghĩa một lỗi kỹ thuật bất ngờ. Một API điều phối job nên ghi:

```text
result.kind = cancelled
result.reason = user_requested
result.cleanup = complete | incomplete | deferred
```

Tương tự, một timeout có thể xảy ra khi đã ghi nửa file; kết quả phải báo **partial artifact** hoặc recovery required nếu cần. Không kết luận `cancelled` là “không có side effects”.

## 15. Một giao thức publish + recovery có thể kiểm chứng

Với job tạo một file báo cáo, có thể dùng **state machine đơn giản** để giải thích quyết định dọn/giữ:

| Trạng thái | Artifact tạm | Artifact chính thức | Quy tắc khi restart |
| --- | --- | --- | --- |
| `NEW` | Chưa có | Có thể có version cũ | Tạo workspace mới |
| `WRITING` | Có thể dở | Chưa được thay | Không publish; xác minh ownership rồi dọn/resume |
| `READY` | Đã validate | Chưa commit | Có thể commit lại nếu an toàn/idempotent |
| `COMMITTED` | Có thể còn thừa | Phiên mới đã được publish | Không publish lặp; cleanup staging |
| `FAILED` | Có thể giữ để điều tra | Không nên công bố phiên lỗi | Dọn hoặc quarantine theo chính sách |
| `UNKNOWN` | Không chắc | Cần đối chiếu | Không xóa/ghi đè cho tới khi xác minh |

### 15.1. Phải tính đến crash giữa hai thao tác

Giả sử:

```text
write staged file
write state READY
rename staged -> report.json
write state COMMITTED
```

Nếu process chết **sau rename nhưng trước khi ghi COMMITTED**, manifest có thể vẫn nói READY dù report mới đã tồn tại. Khi restart, không thể chỉ đọc trạng thái rồi rename lại một file staging đã mất.

Phải đối chiếu **artifact version/ID/hash** và trạng thái manifest. Tùy mức bảo đảm, có thể cần transaction database, write-ahead log hoặc protocol commit có recovery rõ ràng.

### 15.2. Commit marker cũng cần bền vững

Một file `done` được tạo sau khi ghi artifact có thể báo trạng thái đã hoàn tất, nhưng nếu cả artifact và marker không được đồng bộ bền vững, crash/mất điện có thể để chúng không nhất quán.

**Atomic rename không thay thế việc sync dữ liệu và metadata** khi yêu cầu durability. Cần đọc bảo đảm của filesystem, OS API và storage stack thực tế; một số workload có thể chấp nhận rủi ro mất dữ liệu mới nhất, số khác thì không.

### 15.3. Hash và kích thước: hữu ích nhưng chưa đủ một mình

Nếu manifest ghi checksum của artifact, recovery có thể xác minh bytes không đổi. Tuy nhiên:

- Hash phải được tính trên dữ liệu đúng lúc và đúng phạm vi.
- Kích thước đúng không chứng minh JSON/schema đúng.
- File có checksum hợp lệ chưa chắc được **phép commit** theo nghiệp vụ.
- Dữ liệu có thể đã gửi sang hệ thống ngoài trước khi crash.

Vì vậy, kiểm tra **integrity**, **schema**, **ownership** và **commit status** là các bước khác nhau.

### 15.4. Sự kiện `finally` là best effort; recovery là thiết kế bền

Một mô hình trách nhiệm:

```mermaid
flowchart TD
    A["Job chạy"] --> B{"Kết thúc theo đường có handler?"}
    B -->|"Có"| C["Cleanup trực tiếp bằng trap/finally"]
    B -->|"Không"| D["Còn workspace/manifest trên storage"]
    C --> E{"Dọn hoàn tất?"}
    E -->|"Không"| D
    E -->|"Có"| F["Không còn scratch của attempt"]
    D --> G["Recovery/janitor lần sau"]
    G --> H{"Đúng ownership và không còn active?"}
    H -->|"Không"| I["Quarantine / hoãn / điều tra"]
    H -->|"Có"| J["Kiểm tra commit/checkpoint"]
    J --> K["Resume, commit, rollback hoặc cleanup"]
```

Đừng biến janitor thành tác vụ xóa trực tiếp mọi tên file có tiền tố giống nhau. Nó phải biết ai sở hữu, bản nào đã commit và có process nào còn hoạt động.

## 16. Kiểm thử lỗi và ngắt: đừng chỉ thử đường thành công

Một job có cleanup tốt khi chạy bình thường vẫn có thể lỗi trong sản xuất. Hãy xây **ma trận lỗi** theo thời điểm thất bại, thay vì chỉ kiểm tra “script trả code 0”.

### 16.1. Ma trận các điểm bị ngắt

| Điểm thất bại | Cần kiểm tra | Kỳ vọng hợp lý |
| --- | --- | --- |
| Trước khi tạo temp | Không tạo được directory/file | Báo lỗi rõ; **không xóa path rỗng** |
| Sau tạo temp, trước ghi | Workspace còn trống | Handler dọn đúng workspace nếu có thể |
| Giữa chừng ghi | File staging bị cắt | Không publish; cleanup/recovery nhận diện incomplete |
| Sau ghi, trước validate | Data có thể chưa đúng | Không cho consumer đọc artifact như final |
| Sau validate, trước publish | Artifact staging hợp lệ | Cho phép commit/resume nếu an toàn |
| Sau publish, trước COMMITTED marker | Artifact đã thay nhưng marker cũ | Recovery đối chiếu version/hash, không publish mù |
| Sau commit, trước cleanup | Scratch còn sót | Recovery dọn, **không xóa artifact đã commit** |
| Trong cleanup | Xóa file bị từ chối hoặc file locked | Log lỗi; không báo hoàn thành dọn |
| Khi child vẫn đang chạy | Child giữ file/pipe | Quản lý child, handle và deadline |
| Khi máy mất điện | Không trap/finally | Dựa vào manifest/recovery ở lần khởi động sau |

### 16.2. Dùng fault injection có kiểm soát

Thay vì giết một job production, bạn có thể làm trên **workspace bài tập**:

- Đặt một cờ giả định để script cố tình `exit 5` sau khi tạo temp.
- Cho bước validation cố ý thất bại.
- Dùng một lệnh viết ít byte hơn expected.
- Giới hạn kích thước output trên một dữ liệu demo.
- Chạy hai job demo để thấy tên tạm khác nhau.
- Mô phỏng trạng thái `READY` mà chưa có `COMMITTED` rồi thực hiện recovery giả lập.

Không thực hiện `kill -9` với PID từ môi trường làm việc thật chỉ để kiểm tra cleanup. Nếu cần thử signal, chỉ gửi tới **process demo mà bạn đã tạo, nắm handle và quyền sở hữu**, trong môi trường cách ly.

### 16.3. Test không được vô tình xóa dữ liệu người dùng

Một bài kiểm thử cleanup nên:

1. Tạo một thư mục thử riêng bằng primitive an toàn.
2. Tạo **sentinel file ở ngoài** thư mục thử với nội dung đã biết.
3. Cho script dọn workspace của mình.
4. Xác nhận sentinel **không bị thay đổi hoặc xóa**.

Khi viết test thật, sentinel cũng phải nằm trong vùng thử nghiệm được phép thao tác; không dùng `/home/user/Documents` hay `C:\Users\...\Desktop` làm đối tượng “kiểm tra an toàn”.

### 16.4. Mã thoát và cleanup failure

Một job có thể:

- Task thành công, cleanup thành công.
- Task thất bại, cleanup thành công.
- Task thành công, cleanup thất bại.
- Task thất bại, cleanup cũng thất bại.

Với case cuối, nên **giữ lỗi gốc** và ghi cleanup failure như một lỗi kèm theo. Với case thứ ba, có thể trả mã lỗi cleanup nếu việc không xóa temp là vi phạm tiêu chí thành công. Không có một chính sách status đúng cho mọi hệ; hãy **công bố trong hợp đồng job**.

### 16.5. Kiểm tra hậu quả của restart

Một hệ thống đạt yêu cầu recovery nếu sau restart:

- Nó biết job nào bị ngắt.
- Nó không nhầm workspace cũ với job đang chạy.
- Nó không publish artifact chưa validate.
- Nó không ghi đè bản tốt bằng bản dở.
- Nó có thể retry/resume hoặc đánh dấu cần can thiệp, không treo vô hạn.
- Nó có thể dọn phần thừa mà không xóa dữ liệu của job khác.

Chỉ “không còn file temp sau một lần chạy thành công” là phép kiểm thử **chưa đủ**.

## 17. Các anti-pattern và triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Mỗi lần chạy để lại `.tmp` | Chỉ xóa ở dòng cuối, không có trap/finally | Cleanup theo vòng đời + recovery sau crash |
| Xóa nhầm tệp khác | Dùng path được ghép từ input hoặc `$TMPDIR` mà không kiểm tra | Workspace riêng, path do script tạo, giới hạn root và ownership |
| Hai job ghi đè temp nhau | Tên tạm cố định/PID/timestamp | API tạo tệp độc quyền, attempt ID và lock/version |
| Lệnh `rm -rf` báo thành công nhưng file nhạy cảm còn trong snapshot | Xóa logical entry không phải secure erasure | Encryption/retention/storage policy |
| `trap EXIT` không chạy khi kill | `SIGKILL` hoặc crash không xử lý được | Recovery/janitor, không dựa duy nhất vào trap |
| Ctrl+C có lúc chưa dừng ngay | Shell đang chờ foreground command/child | Process supervisor, cancellation đúng API |
| Script báo code 0 dù step lỗi | Cleanup/echo cập nhật `$?` hoặc `$LASTEXITCODE` | Chụp status sớm và trả lại rõ |
| PowerShell `Remove-Item` thất bại | File/handle vẫn mở, quyền hoặc ACL | Dispose/stop child, kiểm tra ownership |
| CMD temp name trùng | `%RANDOM%`/check-then-create không đủ | Primitive tạo độc quyền bằng API phù hợp |
| Đầu ra JSON chỉ có nửa | Consumer đọc khi file đang ghi | Stage-validate-commit |
| `mv` khác ổ đĩa không atomic | Thực hiện copy+delete | Staging trong cùng filesystem hoặc protocol publish khác |
| File hiện sau rename nhưng mất sau reboot | Chưa có durability guarantee | Sync data + metadata theo filesystem/OS |
| Stale lock chặn tất cả job | File marker còn sau crash | Kernel lock/lease + recovery ownership |
| Janitor xóa temp job vẫn chạy | TTL không hiểu trạng thái active | Lease/heartbeat đáng tin + fencing/owner |
| Dùng lại checkpoint tạo bản ghi trùng | Checkpoint không đồng bộ với commit | Idempotency key, transaction, input version |
| CI hủy job nhưng child vẫn ghi | Chỉ hủy parent, không quản lý process tree | Runner/process group/job control phù hợp |
| Disk full dù có cleanup | Nhiều job fail/không có quota | Quota, giới hạn concurrency và reaper |
| Logger lộ token trong file temp | Temp/log có quyền quá rộng | ACL/umask, redaction và retention |
| Backup report bị thay bởi bản lỗi | Publish trước khi validate | Validate staging, atomic version pointer/commit |
| Lỗi cleanup che lỗi tác vụ chính | Exception trong finally/trap | Lưu lỗi đầu tiên, ghi lỗi dọn riêng |

### 17.1. Quy trình điều tra không gây thêm hư hỏng

Khi thấy “temp không được dọn”, hãy:

1. Xác nhận process nào đã tạo path đó và thuộc job/attempt nào.
2. Xác định trạng thái process: còn chạy, vừa exit, bị kill hay máy restart.
3. Đọc log mã thoát, tín hiệu, timeout và cleanup failure **đã loại bí mật**.
4. Xem path là scratch, checkpoint, artifact staging hay file đã publish.
5. Kiểm tra quyền/file handle/lock và filesystem.
6. Thử trên workspace demo **trước** khi sửa cleanup logic thật.
7. Chỉ xóa dữ liệu có ownership/retention rõ, có rollback hoặc backup khi phù hợp.

Không khắc phục bằng cách chạy `sudo rm -rf` hoặc PowerShell elevated trên thư mục cha chưa xác minh.

### 17.2. Khi nào cần công cụ ngoài shell?

Shell rất phù hợp để điều phối tác vụ đơn giản, nhưng khi cần:

- Transaction nhiều file/database.
- Dừng process tree có bảo đảm mạnh.
- Durable queue/checkpoint và retry phân tán.
- Lock/lease với fencing.
- Cơ chế bảo vệ chống path traversal/symlink có đối thủ.
- Theo dõi hàng nghìn job và artifact có retention.

hãy cân nhắc **ứng dụng/runtime có API thích hợp, database, workflow engine hoặc job supervisor**. Đừng cố xây distributed transaction chỉ bằng `trap` và một file `.lock`.

## 18. Phòng thực hành an toàn

Các bài thực hành sau dùng tệp **demo do chính script tạo**. Không chỉnh file hệ thống, không yêu cầu quyền quản trị và không gửi tín hiệu tới PID không thuộc quyền sở hữu.

### 18.1. Thực hành A — Bash dọn workspace dù bước chính thất bại

Lưu thành script demo riêng trong thư mục bài tập rồi chạy trên Bash có `mktemp -d`:

```bash
#!/usr/bin/env bash
set -u
umask 077
workspace=''

cleanup() {
    code=$?
    trap - EXIT
    if [[ -n "$workspace" && -d "$workspace" ]]; then
        rm -rf -- "$workspace" || {
            printf 'Cleanup failed\n' >&2
            if (( code == 0 )); then code=70; fi
        }
    fi
    exit "$code"
}
trap cleanup EXIT

workspace="$(mktemp -d)" || exit 2
printf 'Workspace: %s\n' "$workspace"
printf 'hello\n' > "$workspace/intermediate.txt" || exit 3

# Deliberate failure: no real data is harmed.
exit 7
```

Quan sát dự kiến: script in đường dẫn workspace, trả mã **7** và workspace do script tạo được xóa nếu cleanup thành công. Đừng coi một lần chạy demo chứng minh script dọn được khi `SIGKILL` hoặc mất điện.

### 18.2. Thực hành B — Bash mô phỏng publish file JSON

**Chỉ trong thư mục bài tập không chứa file cần giữ**, chạy đoạn:

```bash
#!/usr/bin/env bash
set -u
umask 077

dir="$(pwd -P)"
stage="$(mktemp "$dir/.demo.XXXXXX")" || exit 2

cleanup() {
    code=$?
    trap - EXIT
    if [[ -n "$stage" && -f "$stage" ]]; then
        rm -f -- "$stage" || true
    fi
    exit "$code"
}
trap cleanup EXIT

printf '{"ok":true,"count":2}\n' > "$stage" || exit 3
[[ -s "$stage" ]] || exit 4

# Replace validation with a real schema parser in production.
mv -f -- "$stage" "$dir/demo-result.json" || exit 5
stage=''
printf 'Published demo-result.json\n'
```

Đoạn này **ghi đè** `demo-result.json` nếu đã có: cần sử dụng thư mục thử nghiệm sạch. Bản thật cần parse/validate JSON và tính đến durability. Cleanup không xóa file đã publish.

### 18.3. Thực hành C — PowerShell finally trên lỗi giả lập

```powershell
$temp = [IO.Path]::GetTempFileName()

try {
    Set-Content -LiteralPath $temp -Value 'demo' -ErrorAction Stop
    throw 'Simulated processing failure'
}
finally {
    if (Test-Path -LiteralPath $temp -PathType Leaf) {
        Remove-Item -LiteralPath $temp -Force -ErrorAction Stop
    }
}
```

Kết quả kỳ vọng: PowerShell hiển thị lỗi giả lập, nhưng tệp demo được dọn nếu `finally` chạy thành công. Khi kiểm tra, dùng đúng đường dẫn `$temp` do API tạo, không xóa bất kỳ thư mục temp cha nào.

### 18.4. Thực hành D — trạng thái phục hồi giả lập

Không cần ghi file, hãy tưởng tượng:

```text
Job ID: 90
Manifest state: READY
Staging file: exists, checksum OK
Published file: version 89
Previous worker: not active, lease verified expired
```

**Câu hỏi:** Recovery có thể làm gì? Nó có nên dọn ngay staging?

**Gợi ý đáp án:** tùy protocol, có thể **commit lại version 90** nếu quyền sở hữu đã được xác minh, staging vượt qua validation và commit là idempotent/được phép. Nếu chưa chắc quyền sở hữu hoặc đã có writer mới, phải hoãn/quarantine. Xóa staging ngay có thể đánh mất artifact sẵn sàng publish.

### 18.5. Thực hành E — mô phỏng stale lock

```text
lock marker: report.lock
stored pid: 1234
mtime: 2 days ago
process with pid 1234: currently exists
```

Có được kết luận job cũ vẫn đang chạy? **Không.** PID có thể đã tái sử dụng; mtime cũng không chứng minh lease còn hiệu lực. Cần lock ownership/handle/lease và các bằng chứng được thiết kế từ trước.

### 18.6. Thực hành F — thiết kế một test chống xóa nhầm

Trên giấy, đặt:

```text
test-root/
  sentinel.txt          <- phải còn nguyên
  run-a/
    scratch.tmp         <- job a được phép xóa
  run-b/
    scratch.tmp         <- job b đang chạy, không được xóa
```

**Đáp án:** cleanup của job A chỉ được chạm `run-a`. Nó không xóa `sentinel.txt` hoặc `run-b`. Nếu recovery muốn dọn run-b, phải có bằng chứng job B không còn active và có quyền sở hữu tương ứng.

### 18.7. Thực hành G — so sánh hai lỗi khi dọn

Trường hợp 1: bước xử lý trả 5, cleanup thành công. Trường hợp 2: bước xử lý trả 0, cleanup thất bại do permission.

**Đáp án:** trường hợp 1 cần giữ mã lỗi **5** theo hợp đồng script; trường hợp 2 nên **không âm thầm coi là job sạch thành công**, có thể dùng mã cleanup riêng hoặc metadata `cleanup=incomplete`. Trong cả hai, ghi log không chứa secrets.

## 19. Bài tập tự kiểm tra có đáp án

### Bài tập A — Dòng cuối script có bảo đảm chạy không?

Một script tạo `/tmp/job.tmp`, thực hiện lệnh xử lý rồi đặt `rm /tmp/job.tmp` ở dòng cuối. Nếu người dùng nhấn Ctrl+C giữa chừng, file có chắc được dọn?

**Đáp án:** không. Dòng cuối có thể không được thực thi khi script bị ngắt. Dùng `trap EXIT` và handlers cho signal có thể xử lý trong Bash, hoặc `try/finally` trong PowerShell, nhưng vẫn cần recovery cho crash/kill không thể xử lý.

### Bài tập B — Tệp có tên theo PID đã an toàn?

Người viết dùng `/tmp/report-$$.tmp` và cho rằng mỗi PID độc nhất mãi mãi.

**Đáp án:** sai. PID có thể được tái sử dụng; tên dễ đoán và check-then-create có race. Nên dùng primitive tạo độc quyền như `mktemp` phù hợp hoặc file API với `CreateNew`, trong thư mục có quyền phù hợp.

### Bài tập C — Vì sao không dùng `rm -rf "$TMPDIR"`?

**Đáp án:** `TMPDIR` có thể là thư mục tạm chung hoặc được môi trường chỉ định. Nếu xóa nó, script có thể xóa file của ứng dụng/người dùng khác. Chỉ dọn **workspace con do chính lần chạy tạo**, sau khi xác minh đường dẫn và ownership.

### Bài tập D — `umask 077` làm gì?

Một script Bash chứa dữ liệu nhạy cảm chạy `umask 077` trước khi tạo file mới. Điều đó bảo đảm file không thể bị ai khác đọc trong mọi tình huống?

**Đáp án:** không tuyệt đối. Nó hạn chế quyền mode tạo mới theo quy tắc POSIX, không sửa file cũ, không vượt quyền root/ACL, không bảo vệ snapshot/backup và không thay encryption policy. Tuy vậy, đây là bước phòng ngừa hữu ích cho file mới.

### Bài tập E — `mktemp -d` và `mktemp` khác gì?

**Đáp án:** với các implementation phổ biến, `mktemp -d` **tạo directory** riêng, còn `mktemp` thường **tạo file** theo template/ngữ nghĩa implementation. Cần kiểm tra option trên nền tảng; `mktemp` không phải tiện ích POSIX bắt buộc ở mọi hệ.

### Bài tập F — Vì sao cleanup cần lưu `$?` ngay?

```bash
cleanup() {
    rm -f -- "$temp_file"
    exit $?
}
```

**Đáp án:** `$?` ở dòng cuối phản ánh status của `rm`, không phải lỗi tác vụ trước đó. Cần lưu status **ngay khi bước vào cleanup**, sau đó áp chính sách giữ lỗi gốc hoặc báo lỗi cleanup riêng.

### Bài tập G — `trap EXIT` có chạy sau `SIGKILL`?

**Đáp án:** không. `SIGKILL` không thể bị bắt hoặc bỏ qua theo POSIX; shell không có cơ hội chạy handler cleanup. Máy mất điện cũng không gọi được handler. Phải có cơ chế xử lý workspace dang dở khi job được phục hồi.

### Bài tập H — Vì sao `trap cleanup TERM` chưa chắc dừng script?

**Đáp án:** nếu handler chỉ dọn rồi **return**, shell có thể tiếp tục chạy các lệnh tiếp theo. Cần xác định chính sách kết thúc, ví dụ `trap 'exit 143' TERM` kết hợp `trap cleanup EXIT` trong Bash, và hiểu giới hạn khi child đang chặn/delay signal.

### Bài tập I — PowerShell `finally` có chống mất điện?

**Đáp án:** không. `finally` xử lý những đường kết thúc mà runtime có thể unwind; power loss, host crash và forced termination có thể bỏ qua. Với dữ liệu quan trọng, cần staging, commit protocol và recovery.

### Bài tập J — `-LiteralPath` có đủ bảo vệ `Remove-Item -Recurse`?

**Đáp án:** không. `-LiteralPath` tránh wildcard expansion của PowerShell, nhưng **không tự chứng minh đường dẫn là của job** hoặc không trỏ qua junction/symlink. Không đưa đường dẫn user input vào recursive cleanup mà thiếu quyền, root và ownership validation.

### Bài tập K — File đã tồn tại thì có an toàn để đọc chưa?

Một consumer thấy `report.json` được tạo, lập tức đọc khi process producer vẫn đang ghi.

**Đáp án:** không. File có thể chứa output chưa hoàn chỉnh. Nên tạo staging riêng, validate và **publish theo cơ chế commit** trước khi consumer dùng. Sự tồn tại của file chưa phải cam kết hoàn tất.

### Bài tập L — Rename khác filesystem có atomic không?

Bạn tạo `/tmp/report.tmp` rồi `mv` sang một mount khác. Có chắc consumer thấy tất cả hoặc không thấy gì, không bao giờ thấy partial?

**Đáp án:** không. Rename atomic theo nghĩa thông thường thường chỉ có bảo đảm phù hợp khi **cùng filesystem**, còn chuyển khác filesystem có thể dùng copy+delete hoặc thất bại. Đặt staging cùng filesystem đích hoặc thiết kế publish protocol riêng.

### Bài tập M — Atomic visibility bằng durability sau crash?

**Đáp án:** không. Rename có thể khiến consumer thấy file hoàn chỉnh trong lúc OS đang hoạt động, nhưng mất điện ngay sau đó vẫn có thể làm mất dữ liệu/metadata chưa được sync theo bảo đảm filesystem. Muốn durability mạnh cần flush/sync đúng API và storage semantics.

### Bài tập N — Sau COMMITTED còn file staging, có nên xóa final?

Job đã publish version 90 thành công và manifest hợp lệ; còn sót một file staging cũ của attempt.

**Đáp án:** không được xóa artifact đã commit. Có thể cleanup **chỉ staging do attempt sở hữu** sau khi xác minh trạng thái và quyền. Nếu workspace chứa checkpoint/log cần retention thì xử lý riêng.

### Bài tập O — Stale lock dựa vào PID

Một file lock ghi PID 1234. Hiện có process mang PID 1234. Điều này có chắc process cũ đang chạy?

**Đáp án:** không. PID có thể tái sử dụng. Cần handle lock/lease và thông tin ownership tin cậy; trong hệ phân tán còn có thể cần fencing token.

### Bài tập P — Xóa lock “quá một giờ” có an toàn?

**Đáp án:** không mặc định. Job hợp lệ có thể chạy lâu hơn một giờ; nếu xóa lock của nó, job khác có thể bắt đầu đồng thời. TTL chỉ có ý nghĩa khi gắn với **lease protocol** và cách xác minh ownership/liveness.

### Bài tập Q — Retry một email sau timeout

Ứng dụng gửi email, sau đó timeout trước khi nhận response. Có nên gửi lại ngay vô điều kiện?

**Đáp án:** không. Email có thể đã được gửi rồi. Cần kiểm tra trạng thái từ server, idempotency key hoặc cơ chế chống trùng theo ứng dụng. Exit code/timeout không chứng minh chưa có side effect.

### Bài tập R — Xóa tệp tạm có đồng nghĩa xóa dữ liệu nhạy cảm khỏi ổ?

**Đáp án:** không. Dữ liệu có thể còn trong snapshot, backup, cache, journal hoặc block cũ. Cần encryption, key lifecycle và retention policy phù hợp, ngoài cleanup logical file.

### Bài tập S — Process con tiếp tục ghi khi parent kết thúc

Một Bash script tạo background worker và xóa workspace khi script exit; background worker tiếp tục chạy. Điều gì sai?

**Đáp án:** cleanup đã xảy ra trước khi quản lý đúng **vòng đời process con**. Cần theo dõi handle/PID hợp lệ, yêu cầu dừng/chờ child, đóng stream/handle rồi mới xóa workspace. Nếu có descendants, cần supervisor/process group/job object theo OS.

### Bài tập T — Lập kế hoạch recovery khi crash giữa rename và manifest

Tác vụ đổi `stage.json` thành `report.json` thành công rồi crash trước khi ghi `COMMITTED` vào manifest. Lần chạy sau thấy manifest vẫn `READY` nhưng file stage đã mất.

**Đáp án:** không tự coi đây là thất bại và **ghi đè report** bằng output mới ngay. Recovery cần kiểm tra version/ID/checksum của `report.json`, quy tắc ownership và trạng thái có thể đã commit; nếu khớp, có thể hoàn tất/đối chiếu manifest theo protocol. Nếu không chắc, chuyển sang `UNKNOWN` hoặc quarantine và điều tra trước khi xóa/ghi tiếp.

### 19.1. Ba câu hỏi cuối sau bộ bài tập

1. **Nếu process bị kill ngay bây giờ, lần chạy kế tiếp phân biệt scratch và artifact đã commit bằng gì?**
2. **Nếu hai job chạy cùng lúc, điều gì ngăn chúng ghi đè hoặc xóa workspace của nhau?**
3. **Nếu cleanup cũng thất bại, caller có biết cả nguyên nhân gốc và tài nguyên còn sót không?**

Nếu chưa trả lời được ba câu trên, một script dù hoạt động tốt khi chạy thử một lần vẫn **chưa đủ tin cậy cho môi trường tự động hóa lâu dài**.

## 20. Checklist vận hành an toàn

### 20.1. Trước khi tạo tệp tạm

- **Đúng phạm vi:** file là scratch, checkpoint, staging, published artifact hay diagnostic?
- **Đúng owner:** script có tự tạo và chịu trách nhiệm dọn tài nguyên này không?
- **Đúng thư mục:** temp root được chọn theo OS/môi trường, có quyền và dung lượng phù hợp không?
- **Độc quyền:** sử dụng primitive tạo mới an toàn, không dựa vào PID/timestamp hoặc check-then-create?
- **Quyền truy cập:** `umask`/ACL có bảo vệ nội dung ngay từ lúc tạo không?
- **Đường dẫn:** có quote path, không giải thích wildcard ngoài ý định, không tin user-provided cleanup path?
- **Symlink/race:** có xử lý threat model của directory chia sẻ hoặc quyền cao không?
- **Tính di động:** `mktemp`, `rm --`, PowerShell/.NET và các filesystem APIs đã được kiểm tra trên nền tảng đích?

### 20.2. Trong khi job chạy

- **Kiểm tra lỗi ghi:** mỗi bước ghi file có kiểm tra status, disk-full và close/flush không?
- **Không ghi trực tiếp vào final:** có staging riêng trước validate không?
- **Đúng resource limit:** có quota temp size, số lần retry và concurrency không?
- **Chạy đồng thời:** có lock/lease/version hoặc định danh artifact riêng để tránh write collision?
- **Process tree:** có giữ handle child, quản lý pipe, stdout/stderr và shutdown theo deadline?
- **Checkpoint:** có gắn input version/hash và trạng thái commit chính xác không?
- **Secret:** có tránh ghi credential vào temp/log không cần thiết không?
- **Bộ nhớ:** file tạm/stream có tránh đẩy output vô hạn vào RAM không?

### 20.3. Khi thoát bình thường hoặc có lỗi

- **Hook cleanup:** Bash `trap`, PowerShell `try/finally` hoặc cơ chế tương ứng có được đăng ký đúng phạm vi?
- **Mã thoát:** status tác vụ có được lưu trước khi cleanup cập nhật trạng thái shell không?
- **Signal:** có xử lý `INT`/`TERM` theo yêu cầu mà không hứa bắt được `KILL`?
- **Idempotent:** nếu cleanup chạy lại, có tránh xóa artifact hoặc tài nguyên khác không?
- **Thứ tự:** child/stream/lock được giải phóng trước khi xóa workspace nếu cần?
- **Phạm vi xóa:** lệnh recursive delete chỉ chạy trên path do job xác minh và sở hữu?
- **Cleanup failure:** có được log/công bố riêng, không che mất nguyên nhân gốc?
- **Published data:** file đã commit được giữ nguyên và không nằm trong wildcard cleanup?

### 20.4. Khi process bị ngắt hoặc máy restart

- **Recovery độc lập:** có cách xử lý orphan mà không dựa vào handler của process đã chết?
- **Ownership:** janitor có xác minh attempt/job owner trước khi xóa?
- **Active jobs:** có cơ chế xác định job còn chạy/giữ lease chứ không chỉ dựa vào tuổi file?
- **Stale lock:** có quy tắc liveness/lease/fencing thay vì xóa theo mtime?
- **Atomicity:** staging và đích cùng filesystem hoặc có publish protocol rõ?
- **Durability:** nếu mất điện là failure mode quan trọng, có cơ chế sync/transaction được kiểm tra?
- **Manifest:** có xử lý crash trước/sau publish khi state marker không khớp filesystem?
- **Idempotency:** retry có tránh gửi request, ghi database hoặc công bố artifact trùng?
- **Retention:** checkpoint/log cần giữ có thời hạn và quyền bảo vệ phù hợp?
- **Audit:** có biết lần nào được dọn, dọn thất bại và vì sao không?

### 20.5. Chọn kỹ thuật theo môi trường

| Môi trường | Cơ chế thực hành | Điều không nên hứa |
| --- | --- | --- |
| Bash trên Unix | `mktemp`, `umask`, `trap EXIT/INT/TERM` | Dọn được sau SIGKILL/power loss |
| POSIX sh tối giản | `trap 0` và tiện ích có sẵn theo nền tảng | Mọi implementation có `mktemp` hoặc Bash-specific syntax |
| PowerShell 5.1/7 | `try/finally`, `-LiteralPath`, .NET temp APIs | Host bị kill vẫn chạy finally |
| CMD/batch | `setlocal`, mã thoát, cleanup trên đường đã lập trình | Có finally/trap mạnh như Bash/.NET |
| Linux/macOS filesystem | Rename/lock theo API và filesystem cụ thể | Cross-filesystem move luôn atomic |
| Windows filesystem | Tạo file độc quyền, File.Replace/Move API phù hợp | `Move-Item -Force` bảo đảm transaction mọi trường hợp |
| Container/CI | Job IDs, temp workspace, quotas, cleanup/recovery | Tất cả volume đều biến mất khi job stop |
| Job phân tán | Lease, fencing, checkpoint, idempotency | Một file lock + PID đủ bảo đảm single writer |

## 21. Tổng kết: dọn dẹp là một phần của thiết kế phục hồi

Không có một câu lệnh cleanup duy nhất bảo đảm đúng trên mọi hệ điều hành, filesystem và mọi kiểu ngắt. Với script Bash, `mktemp` cùng `trap` giúp dọn phần lớn các đường thoát thông thường; với PowerShell, `try/finally` và tệp được tạo bởi API giúp quản lý vòng đời file; còn batch/CMD phù hợp với những trường hợp đơn giản nhưng có giới hạn khi bị ngắt. Các cơ chế đó **không chạy được sau khi process đã bị kill cưỡng bức hoặc máy mất điện**.

Một quy trình tự động hóa đáng tin cậy cần thiết kế **hai lớp**: cleanup chủ động trong phiên đang chạy và recovery độc lập khi phiên trước chết bất thường. Tệp tạm phải có **chủ sở hữu, phạm vi, quyền và tên được tạo an toàn**. Output nên được ghi vào staging, validate, rồi publish theo bảo đảm atomicity/durability phù hợp. Retry cần idempotency; chạy đồng thời cần lock/lease/version; dữ liệu nhạy cảm cần retention và bảo vệ riêng.

**Quy tắc thực hành:** *Chỉ xóa thứ mình sở hữu, chỉ công bố thứ đã kiểm tra, giữ lại đủ thông tin để nhận diện lần chạy bị ngắt, và không nhầm “đã thoát” với “đã dọn sạch”*. Nhờ vậy các script và hệ thống tự động hóa Bash, PowerShell, CMD và CI vận hành **an toàn, dễ kiểm tra và có thể phục hồi khi gặp sự cố**.
