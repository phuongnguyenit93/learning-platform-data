# Tín hiệu khi pipeline hoặc terminal kết thúc

## 1. Vì sao pipeline bị ngắt và đóng terminal không giống kết thúc bình thường?

Hãy hình dung bạn chạy một công cụ tạo dữ liệu liên tục rồi chỉ lấy một dòng đầu tiên:

```sh
yes | head -n 1
```

Trên môi trường Unix phổ biến có `yes` và `head`, người đọc `head` lấy đủ một dòng rồi **đóng đầu đọc của pipe**. Người ghi `yes` tiếp tục ghi có thể bị **SIGPIPE**. Điều này không tương đương với người dùng nhấn Ctrl+C hoặc đóng cửa sổ terminal: các sự kiện đó có thể liên quan **SIGINT**, **SIGHUP** và việc đóng file descriptor của terminal.

Một script tự động hóa nếu không phân biệt các trường hợp có thể:

- Báo thất bại dù người đọc chủ động dừng sau khi lấy đủ dữ liệu.
- Báo thành công vì pipeline lấy trạng thái lệnh cuối và che lỗi ở lệnh đầu.
- Không dọn tệp tạm, không thu trạng thái child hoặc để lại tiến trình nền.
- Cho rằng `nohup` giúp ứng dụng sống qua mọi cách terminal bị đóng.
- Gửi tín hiệu nhầm PID/process group khi cố xử lý một job đã kết thúc.

Bài thuộc chương **Tín hiệu và dọn dẹp** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nội dung kết nối kiến thức shell, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát, kiểm soát tiến trình và phân biệt Bash với PowerShell để tự động hóa công việc **an toàn, dễ kiểm tra**.

**Sau bài học, bạn sẽ:**

1. Hiểu vòng đời pipe, `SIGPIPE` và lỗi `EPIPE` khi phía đọc đóng.
2. Phân biệt `Ctrl+C`, `Ctrl+Z`, đóng terminal, `exit` và lỗi I/O.
3. Xác định tiến trình/process group nào có thể nhận `SIGINT`, `SIGTSTP`, `SIGHUP` hoặc `SIGTERM`.
4. Đọc exit status pipeline, `pipefail` và `PIPESTATUS` mà không nhầm lỗi dừng sớm với lỗi dữ liệu.
5. Viết `trap` để dọn tệp tạm và child theo giới hạn thực tế, tránh giả định cleanup luôn được gọi.
6. Thiết kế thử nghiệm có kiểm soát trên POSIX sh/Bash và nhận biết khác biệt cơ chế trên PowerShell/Windows CMD.

## 2. Ba đường truyền và ba loại kết thúc phải phân biệt

Một chương trình dòng lệnh trên POSIX thường nhận stdin (fd 0), xuất stdout (fd 1) và ghi chẩn đoán ra stderr (fd 2). Pipeline chỉ nối **stdout của một phần tử vào stdin của phần tử kế tiếp**, trừ khi chuyển hướng bổ sung.

```mermaid
flowchart LR
    A["Producer: phát byte lên fd 1"] -->|"Pipe kernel"| B["Consumer: đọc từ fd 0"]
    A -->|"fd 2"| LA["Log lỗi của producer"]
    B -->|"fd 2"| LB["Log lỗi của consumer"]
    B -->|"fd 1"| C["Kết quả cuối / bước tiếp"]
    B -. "đọc đủ, thoát hoặc đóng fd 0" .-> X["Không còn reader"]
    X -. "producer ghi tiếp" .-> P["SIGPIPE hoặc EPIPE"]
```

**Ba trường hợp thường bị nhầm:**

| Tình huống | Điều gì xảy ra? | Điều cần kiểm tra |
|---|---|---|
| **Consumer đóng pipe sớm** | Producer ghi vào pipe không còn reader: mặc định nhận SIGPIPE hoặc gặp lỗi EPIPE khi SIGPIPE bị bỏ qua/chặn theo cấu hình | Hợp đồng dữ liệu: consumer chủ động lấy đủ hay dữ liệu bị mất ngoài ý muốn? |
| **Người dùng ngắt tác vụ foreground** | Terminal thường gửi SIGINT đến foreground process group khi nhấn Ctrl+C | Script có xử lý ngắt, dọn dẹp và trả mã đúng không? |
| **Terminal bị ngắt kết nối/đóng** | Terminal/session và shell có thể gửi SIGHUP; stdin/stdout/stderr gắn terminal có thể không còn hoạt động | Ứng dụng có cần sống sau đăng xuất? Đã chuyển luồng ra khỏi terminal và dùng manager chưa? |

Trường hợp thứ tư là **chương trình tự thoát** (mã 0/khác 0), không cần tín hiệu. Shell có thể hoàn thành một pipeline mà không ai nhấn phím hoặc đóng terminal. Khi phân tích một sự cố, hãy hỏi **sự kiện nào xảy ra trước** thay vì kết luận mọi lệnh bị ngắt là “bị kill”.

## 3. `SIGPIPE`: khi phía đọc của pipe biến mất

Một pipe là kênh byte được kernel quản lý, có phía **đọc** và phía **ghi**. Nếu không còn file descriptor đọc nào tham chiếu tới pipe, lần ghi tiếp theo vào phía ghi gặp tình huống **broken pipe**:

- Theo hành vi POSIX thông thường, kernel tạo **SIGPIPE** cho tiến trình đang ghi.
- **Mặc định**, SIGPIPE kết thúc tiến trình.
- Nếu SIGPIPE bị **bỏ qua (ignored)** hoặc **bị chặn (blocked)** theo cách xử lý của process, thao tác ghi có thể thất bại với lỗi `EPIPE` để ứng dụng tự xử lý.
- Nếu vẫn còn một descriptor đọc được giữ mở ở đâu đó, producer có thể **chưa** nhận SIGPIPE mà tiếp tục ghi hoặc **bị chặn** chờ buffer có chỗ.

Điều kiện “không còn reader” liên quan **tất cả descriptor đọc còn mở**, không phải chỉ việc một chương trình tên `head` đã kết thúc. Các process con và redirection kế thừa descriptor sai có thể vô tình giữ pipe sống lâu hơn dự kiến.

### 3.1. Ví dụ điển hình: `yes | head`

```sh
yes | head -n 1
```

`yes` liên tục phát chuỗi `y`, còn `head` chỉ lấy một dòng. `head` thoát bình thường sau khi đạt mục tiêu, đóng đầu đọc; producer nếu tiếp tục ghi sẽ không còn consumer. Trên Linux/Unix, `yes` thường bị SIGPIPE và tự kết thúc, **không có nghĩa `head` xử lý dữ liệu sai**.

Không phải mọi pipeline với `head -n 1` đều chắc chắn khiến upstream bị SIGPIPE. Nếu producer phát ít byte rồi **kết thúc trước khi reader đóng**, producer có thể trả 0. Tốc độ thực thi, kích thước pipe và lịch chạy quyết định việc có xảy ra ghi thêm hay không.

### 3.2. Khi consumer dừng vì có đủ kết quả

Các công cụ có thể chủ động kết thúc đọc sớm:

```sh
# Chỉ cần phần tử đầu của stream.
some_generator | head -n 1

# grep -q tìm một kết quả rồi có thể ngừng đọc.
some_generator | grep -q 'READY'
```

`some_generator` là placeholder minh họa. Ở trường hợp thứ hai, `grep -q` có thể trả 0 khi đã tìm thấy mẫu nhưng producer có thể gặp SIGPIPE. Nếu đầu ra của producer phải được **đọc hết và xác minh**, dừng sớm không phù hợp. Nếu bài toán chỉ cần **một kết quả khớp**, điều đó có thể là kết thúc hoàn toàn hợp lệ.

**Kết luận:** SIGPIPE phản ánh kênh truyền không còn đầu đọc, không tự kết luận dữ liệu đúng/sai về nghiệp vụ. Chính chương trình/caller phải định nghĩa xem “người đọc dừng sau khi lấy đủ” có được chấp nhận hay không.

## 4. `EPIPE` không phải là tên tín hiệu

Đây là hai thứ liên quan nhưng **khác loại**:

| Khái niệm | Bản chất | Cách ứng dụng quan sát |
|---|---|---|
| `SIGPIPE` | Tín hiệu của hệ điều hành khi ghi vào pipe/socket đã mất reader theo điều kiện thích hợp | Process có thể bị kết thúc hoặc xử lý tín hiệu |
| `EPIPE` | Mã lỗi của thao tác ghi | Hàm ghi trả lỗi khi tín hiệu SIGPIPE không khiến tiến trình kết thúc theo mặc định |

Trên một số runtime, ứng dụng có thể chặn/bỏ qua SIGPIPE và hiển thị lỗi **Broken pipe** thay vì bị kết thúc âm thầm. Ví dụ chương trình Python thường có thể gặp `BrokenPipeError`, còn shell builtin `printf` có thể báo lỗi ghi theo cách của shell. Hành vi và exit code phụ thuộc runtime, môi trường và cấu hình tín hiệu.

**Không được mặc định rằng mọi lỗi “Broken pipe” đều do consumer cố ý dừng sớm.** Nó cũng có thể xuất hiện khi một consumer gặp lỗi và thoát bất thường. Cần đọc stderr, trạng thái consumer và mục đích pipeline.

### 4.1. Pipeline không đảm bảo producer hoàn tất trước consumer

Các phần tử pipeline thường được chạy **đồng thời**, không phải tuần tự. Do đó:

```sh
producer | consumer
```

không có nghĩa “producer xuất hết dữ liệu xong rồi consumer mới nhận”. Nếu consumer trả lỗi, thoát sớm hoặc chủ động ngừng đọc, producer có thể còn đang ghi và gặp SIGPIPE. Những công cụ có buffer stdout còn có thể chỉ phát lỗi khi **flush/đóng stream**, không nhất thiết tại lệnh logic đầu tiên.

## 5. Exit status pipeline: lỗi upstream có thể bị che

Trong POSIX sh và Bash theo cấu hình mặc định, **mã thoát của pipeline** thường là mã của **phần tử cuối**. Ví dụ độc lập với thời điểm xử lý SIGPIPE:

```sh
false | true
printf 'Mã pipeline mặc định: %s\n' "$?"

true | false
printf 'Mã khi lệnh cuối lỗi: %s\n' "$?"
```

Kết quả thường lần lượt là `0` và `1`. Mã 0 đầu tiên **không** chứng minh `false` đã thành công; nó chỉ nói `true` (consumer cuối) trả 0.

### 5.1. Bash `pipefail`

Trong Bash, `set -o pipefail` làm mã toàn pipeline là **mã khác 0 của phần tử thất bại nằm ngoài cùng bên phải**, hoặc 0 nếu tất cả thành công:

```bash
(
    set -o pipefail
    false | true
    printf 'Mã pipeline có pipefail: %s\n' "$?"
)
```

Kết quả thường là 1. Dấu ngoặc tròn tạo subshell để không thay đổi thiết lập của Bash bên ngoài. `pipefail` không phải tính năng được bảo đảm bởi POSIX sh thuần; script dùng `#!/bin/sh` cần kiểm tra môi trường hoặc thiết kế cách kiểm tra trạng thái từng bước.

### 5.2. SIGPIPE và pipefail có thể khiến “thành công” trở thành mã khác 0

Ví dụ minh họa trên hệ có GNU `yes` và `head`:

```bash
(
    set -o pipefail
    yes | head -n 1
    rc=$?
    printf 'Mã pipeline: %s\n' "$rc"
)
```

`head` có thể trả 0 vì đã lấy đủ một dòng, nhưng `yes` có thể bị SIGPIPE và mã toàn pipeline với `pipefail` trở thành **khác 0**. Trên Bash/Linux, mã `141` thường được thấy cho chương trình bị `SIGPIPE` (quy tắc 128 + tín hiệu 13), nhưng **không coi mã 141 là hằng số di động** trên mọi shell/OS; producer tự trả 141 cũng có thể gây trùng.

Nếu kiểm tra thuần Boolean `if yes | head -n 1; then ...`, khi pipefail bật có thể nhảy vào nhánh lỗi dù yêu cầu “lấy một dòng” đã đạt. Cần phân loại đúng ngữ cảnh thay vì đơn giản bỏ qua mọi mã 141.

### 5.3. Xem mã từng phần tử bằng Bash `PIPESTATUS`

```bash
yes | head -n 1
codes=( "${PIPESTATUS[@]}" )
printf 'Producer=%s; consumer=%s\n' "${codes[0]}" "${codes[1]}"
```

Với môi trường Linux thường gặp, producer có thể trả 141 còn consumer 0. Thông tin này giúp bạn thấy lỗi do phía ghi hay phía đọc, nhưng **phải sao chép mảng ngay sau pipeline**. Một `printf`, `echo` hoặc phép thử chen vào có thể khiến `PIPESTATUS` thay đổi.

| Trạng thái các phần tử | Mặc định | Bash bật pipefail | Cách hiểu |
|---|---:|---:|---|
| Producer 0; consumer 0 | 0 | 0 | Hai phần tử báo thành công |
| Producer 1; consumer 0 | 0 | 1 | Consumer cuối che thất bại producer ở chế độ mặc định |
| Producer bị SIGPIPE, consumer 0 | 0 | Khác 0 theo producer | Có thể hợp lệ nếu consumer chủ động dừng sớm |
| Producer 0; consumer 2 | 2 | 2 | Consumer có lỗi |
| Producer 1; consumer 2 | 2 | 2 | Cả hai thất bại; mã tổng chỉ một mã |

**Mã tổng không thay thế nhật ký trạng thái từng bước.** Nếu cần phân loại “đã lấy đủ” với “lỗi ở giữa chuỗi xử lý”, hãy kiểm tra cả mã từng phần tử, stderr, số bản ghi đầu ra và hậu điều kiện.

### 5.4. Tại sao không dùng `|| true` để che mọi lỗi?

```bash
# Mẫu nguy hiểm nếu pipeline phải xử lý dữ liệu đầy đủ:
some_producer | some_consumer || true
```

Nó làm pipeline có vẻ thành công ngay cả khi consumer lỗi I/O, parser bị hỏng hoặc producer không thể đọc đầu vào. Nếu một mã khác 0 **thực sự có thể chấp nhận**, hãy kiểm tra mã đó theo định nghĩa của đúng chương trình, đồng thời xác nhận dữ liệu/tiến độ mong muốn, thay vì chuyển mọi thất bại thành 0.

## 6. Những trường hợp pipeline đóng sớm khác SIGPIPE

SIGPIPE gắn với **phía ghi pipe không còn reader**. Ngoài nó, pipeline có thể kết thúc vì:

1. **EOF bình thường:** producer đóng phía ghi, consumer đọc hết rồi nhận EOF. Không có SIGPIPE chỉ vì bên ghi kết thúc.
2. **Consumer thoát sớm:** consumer đóng fd đọc trong khi producer còn ghi, dẫn đến khả năng SIGPIPE/EPIPE ở producer.
3. **Consumer thất bại:** parser, quyền đọc, đĩa đầy khi ghi file, lỗi mạng... khiến consumer thoát; producer sau đó có thể gặp SIGPIPE nhưng **nguyên nhân gốc** là consumer.
4. **Producer thất bại:** consumer có thể nhận EOF sớm, hoàn thành theo logic riêng và vẫn trả 0, khiến mã lỗi producer bị che.
5. **Tín hiệu ngắt cả foreground process group:** cả producer lẫn consumer có thể nhận SIGINT, không chỉ một phía đóng pipe.
6. **Chuyển hướng làm tệp bị cắt trước lệnh:** `producer > same_file` có thể thay nội dung file trước khi producer bắt đầu, không liên quan SIGPIPE.

### 6.1. Reader giữ mở descriptor có thể khiến writer chờ mãi

Nếu một tiến trình phụ hoặc shell giữ thêm bản sao fd đọc, producer có thể chưa nhận EOF/broken pipe theo thời điểm bạn kỳ vọng. Pipe kernel không xét “tiến trình chính đã đóng xong” theo tên lệnh; nó xét **descriptor nào vẫn còn mở**. Lỗi quên đóng descriptor có thể làm pipeline treo, thay vì xuất SIGPIPE ngay.

Do đó, khi thiết kế nhiều process và các fd phụ, cần xác định rõ **ai sở hữu đầu đọc/đầu ghi và đóng khi nào**. Dùng pipe đơn giản trước; chỉ tạo descriptor bổ sung khi có hợp đồng rõ.

### 6.2. Lệnh `head` chưa chắc là lỗi của upstream

Nếu producer chỉ phát mười dòng và consumer `head -n 100`, consumer thường đợi tới EOF và producer có thể kết thúc bình thường. Nếu consumer chỉ cần dòng đầu của stream rất lớn, producer có thể bị SIGPIPE do reader thoát sớm. Số dòng thực tế, tốc độ và buffering đều ảnh hưởng.

**Đừng kiểm thử bằng cách nhìn một mã exit cố định rồi suy kết luận về mọi hệ.** Cần thử trong môi trường mục tiêu và kiểm tra đúng hậu điều kiện nghiệp vụ.

## 7. Terminal foreground, process group và các phím điều khiển

Một terminal có **foreground process group**. Khi job control đang hoạt động, shell tương tác tổ chức foreground/background jobs thành các process group để terminal gửi tín hiệu theo **nhóm**, không đơn giản gửi cho “PID của cửa sổ”.

```mermaid
flowchart TD
    T["Terminal điều khiển"] -->|"Ctrl+C: SIGINT"| G["Foreground process group"]
    T -->|"Ctrl+Z: SIGTSTP"| G
    G --> A["Lệnh A trong pipeline"]
    G --> B["Lệnh B trong pipeline"]
    S["Shell tương tác"] -->|"fg / bg / jobs"| G
    S --> H["Background job / process group khác"]
```

Với một Bash tương tác có job control:

| Thao tác | Sự kiện phổ biến | Kết quả |
|---|---|---|
| Nhấn **Ctrl+C** | Terminal gửi `SIGINT` tới foreground process group | Thường ngắt lệnh foreground, nếu tiến trình không bắt/bỏ qua tín hiệu |
| Nhấn **Ctrl+Z** | Terminal gửi `SIGTSTP` tới foreground process group | Thường dừng job, **không** kết thúc |
| Chạy `fg %1` | Shell đưa job về foreground và tiếp tục nếu đang dừng | Job có thể nhận input từ terminal |
| Chạy `bg %1` | Shell tiếp tục job đang dừng ở background | Job không được mặc định đọc terminal |
| Đóng terminal | Hangup/session/shell có thể tạo `SIGHUP`, I/O descriptor bị ảnh hưởng | Phụ thuộc session, shell, terminal và redirection |

**Quan trọng:** Ctrl+C không chỉ tương đương `kill -INT "$pid"` cho một tiến trình đơn. Terminal thường gửi tới **cả foreground process group**, có thể bao gồm nhiều phần tử pipeline. Gửi tín hiệu cho một PID tùy ý là hành động khác.

### 7.1. `Ctrl+Z` dừng job, không gọi cleanup kết thúc

Trong terminal Bash, thử:

```bash
sleep 60
```

Trong khi `sleep` chạy foreground, nhấn **Ctrl+Z**, sau đó:

```bash
jobs -l
bg %1
jobs
fg %1
```

Lệnh `jobs` có thể hiển thị `Stopped` khi job bị dừng, rồi `Running` sau `bg`. Nhấn **Ctrl+C** sau `fg` nếu muốn ngắt bài thử. Ký hiệu `%1` chỉ đúng nếu đây thật sự là job số 1 trong shell đó — kiểm tra `jobs` trước.

Một job bị **SIGTSTP** thường chưa chạy `trap EXIT` vì nó **chưa thoát**. Tệp tạm, lock, descriptor và tiến trình có thể vẫn được giữ trong lúc stopped. Nếu script cần cleanup khi bị dừng, phải hiểu riêng tín hiệu job control và nguy cơ dọn tài nguyên quá sớm khi tác vụ chỉ tạm ngưng.

### 7.2. Job chạy nền đọc terminal có thể bị dừng

Trên hệ có job control, một process group background cố đọc từ terminal điều khiển có thể nhận **SIGTTIN** và bị dừng; với thao tác ghi, **SIGTTOU** có thể xảy ra khi terminal bật cờ thích hợp như `TOSTOP` hoặc một số thao tác điều khiển terminal được thực hiện. Điều này khác `SIGPIPE` và không mặc định xảy ra với mọi lệnh ghi lên terminal từ background.

**Thiết kế tốt:** background job không nên phụ thuộc vào prompt/nhập phím. Chuyển stdin từ nguồn được kiểm soát hoặc `/dev/null`, stdout và stderr tới log/pipe mong muốn, đồng thời bảo đảm job không chờ tương tác không được đáp ứng.

## 8. Đóng terminal và `SIGHUP`: điều gì thật sự được đảm bảo?

`SIGHUP` có nguồn gốc gắn với **terminal hangup**. Khi terminal điều khiển bị ngắt, xử lý tín hiệu liên quan session/foreground process group và shell còn phụ thuộc hệ điều hành, terminal emulator, SSH, login shell và cấu hình job control.

Một trình tự có thể xảy ra:

1. Terminal hoặc kết nối SSH đóng, khiến hệ thống báo hangup.
2. Session leader/foreground group hoặc shell liên quan nhận **SIGHUP** theo quy tắc OS.
3. Shell tương tác nếu nhận SIGHUP và chuẩn bị thoát có thể gửi **SIGHUP đến các job mà nó quản lý**, đôi khi gửi **SIGCONT** cho job đang stopped để job có thể tiếp nhận SIGHUP.
4. Những tiến trình còn giữ stdin/stdout/stderr gắn terminal có thể gặp EOF, `EIO` hay lỗi ghi/đọc khác sau khi terminal mất, ngay cả khi bản thân chúng bỏ qua SIGHUP.

Đây là **mô hình thường gặp**, không phải một chuỗi sự kiện tuyệt đối giống nhau ở mọi hệ. Ví dụ, một Bash login shell có tùy chọn `huponexit` ảnh hưởng việc gửi SIGHUP khi login shell tương tác tự thoát; thoát bằng `exit` trong một terminal không nhất thiết hành xử giống **rút kết nối**.

### 8.1. `exit` của shell không luôn giống đóng cửa sổ terminal

```bash
sleep 120 &
jobs
exit
```

Đây chỉ là mô tả tình huống, **không phải bài thực hành nên chạy trong phiên chứa công việc thật**, vì `exit` đóng shell hiện tại. Kết quả tiến trình nền còn sống hay bị dừng phụ thuộc shell, cấu hình `huponexit`, tín hiệu từ terminal/session và cách tiến trình dùng descriptor.

Không đưa ra quy tắc “mọi lệnh chạy với `&` đều sống sau khi đóng terminal” hoặc “mọi job đều chắc chắn nhận SIGHUP khi shell exit”. Cả hai đều sai nếu nói như một bảo đảm chung.

### 8.2. SIGHUP không tự động làm “reconnect”

Một số daemon chủ động sử dụng `SIGHUP` để **reload cấu hình**. Đây là quy ước ứng dụng, không làm SIGHUP biến thành tín hiệu “reload” của POSIX nói chung. Ứng dụng có thể chọn bắt/bỏ qua SIGHUP hoặc để hành vi mặc định kết thúc.

Với tác vụ production cần tồn tại qua đăng xuất, ưu tiên **service manager**, **scheduler**, **terminal multiplexer** (như `tmux`/`screen` khi phù hợp) hoặc hệ thống điều phối job có cơ chế lưu trạng thái. Chỉ `nohup` và một PID file không cung cấp restart, health check và quản lý log đầy đủ.

## 9. `nohup`, `disown`, `setsid`: mục đích khác nhau

Các cơ chế này thường được nhắc cùng nhau nhưng **không tương đương**:

| Cơ chế | Thay đổi chính | Điều **không** tự đảm bảo |
|---|---|---|
| `nohup command` | Cấu hình chương trình bỏ qua SIGHUP; có thể điều chỉnh một số luồng nếu vẫn gắn terminal | Không tự động hóa restart, không giải quyết mọi lỗi đọc/ghi terminal, không lưu exit status lịch sử |
| Bash `disown` | Bỏ hoặc đánh dấu job trong bảng job của shell | Không chuyển stdin/stdout/stderr khỏi terminal; không tạo daemon |
| `setsid` | Tạo session mới qua tiện ích/API hỗ trợ | Không tự chuyển mọi descriptor, không quản lý vòng đời hay reboot |
| `tmux` / `screen` | Giữ một môi trường terminal có thể attach lại | Không thay thế health check hoặc bộ quản lý dịch vụ |
| `systemd` / task manager | Quản lý service/task theo chính sách platform | Cần cấu hình quyền, môi trường và điều kiện dọn dẹp đúng |

Ví dụ thử trên Unix có `nohup`:

```sh
nohup sleep 10 > './demo-sleep.log' 2>&1 < /dev/null &
pid=$!
printf 'Demo PID: %s\n' "$pid"
```

Lệnh được khởi chạy trong background; stdin từ `/dev/null`, stdout/stderr vào log do mình kiểm soát. **Chỉ chạy trong thư mục thử nghiệm**, không dùng một đường dẫn log có thể ghi đè dữ liệu thật. `nohup` bỏ qua SIGHUP nhưng không chống được SIGTERM/SIGKILL, mất điện hoặc ứng dụng tự lỗi.

### 9.1. Đừng `disown` nếu vẫn cần `wait` lấy mã

Trong Bash tương tác, `disown %1` có thể khiến job không còn nằm trong bảng quản lý job bình thường của shell; đừng kỳ vọng `jobs`/`wait` về sau luôn hoạt động như trước. Nếu cần kết quả cuối, giữ job thuộc shell và gọi `wait` đúng thời điểm, hoặc sử dụng job manager có lịch sử trạng thái.

Trường hợp dùng `disown -h` có ý nghĩa khác (đánh dấu để shell không gửi HUP theo cơ chế shell), nhưng vẫn không xử lý mọi lỗi terminal I/O hay vấn đề PID reuse.

## 10. Các tín hiệu liên quan và hành vi mặc định

Trong POSIX, mỗi tín hiệu có tên và số tương ứng theo nền tảng. Nên dùng **tên tín hiệu** trong script thay vì hardcode số nếu muốn tính di động.

| Tín hiệu | Tình huống thường gặp | Hành vi mặc định phổ biến |
|---|---|---|
| `SIGPIPE` | Ghi vào pipe không còn reader | Kết thúc tiến trình |
| `SIGINT` | Ctrl+C ở terminal foreground | Kết thúc tiến trình |
| `SIGTSTP` | Ctrl+Z ở terminal foreground | Dừng tạm thời |
| `SIGCONT` | Tiếp tục tiến trình stopped | Tiếp tục thực thi |
| `SIGTTIN` | Background process group đọc controlling terminal | Dừng tạm thời theo điều kiện |
| `SIGTTOU` | Background process group ghi/điều khiển controlling terminal trong một số điều kiện | Dừng tạm thời |
| `SIGHUP` | Hangup terminal hoặc được ứng dụng/manager gửi | Kết thúc tiến trình |
| `SIGTERM` | Yêu cầu kết thúc có trật tự | Kết thúc tiến trình |
| `SIGKILL` | Yêu cầu kết thúc cưỡng bức | Kết thúc, không thể bắt/chặn |
| `SIGSTOP` | Yêu cầu dừng cưỡng bức | Dừng, không thể bắt/chặn |
| `SIGCHLD` | Child có chuyển trạng thái quan trọng (kết thúc/dừng/tiếp tục theo hệ thống) | Thông báo cho process cha; xử lý đặc thù |

Không cần nhớ mọi số tín hiệu. `kill -l` hiển thị danh sách trên shell/công cụ có hỗ trợ, nhưng format và ký hiệu số khác nhau giữa môi trường. Trên Linux, thường gặp SIGPIPE số 13, SIGINT số 2, SIGTERM số 15, SIGHUP số 1; **đừng gán các số này là tiêu chuẩn bất biến trên mọi Unix**.

### 10.1. Phân biệt gửi một tín hiệu với “kill tất cả”

```sh
# Chỉ gửi TERM tới PID được xác minh thuộc công việc của chính bạn.
kill -TERM "$owned_pid"
```

`owned_pid` ở đây là tên biến minh họa, không phải PID cần lấy từ bất kỳ tệp lạ nào. Builtin `kill` của shell thường gửi SIGTERM theo mặc định; tên “kill” không đồng nghĩa chỉ có hành vi cưỡng bức. `SIGTERM` có thể được ứng dụng xử lý để đóng tài nguyên, còn `SIGKILL` không cho process cơ hội chạy handler.

Khi có một **pipeline** hoặc **cây process**, chỉ gửi TERM cho PID của wrapper **không bảo đảm** mọi child/grandchild cùng thoát. Để quản lý nhóm, sử dụng process group/session/cgroup hay service manager với phạm vi được kiểm soát, không lấy một PID ngẫu nhiên rồi dùng cú pháp gửi tới cả nhóm.

## 11. POSIX/Bash `trap`: điểm tựa dọn dẹp, không phải phép màu

Trong shell, `trap` đăng ký hành động khi shell nhận tín hiệu được hỗ trợ hoặc khi xảy ra sự kiện pseudo-signal như `EXIT` trên shell tương ứng.

```sh
cleanup() {
    printf 'Dọn dẹp trước khi thoát\n' >&2
}

trap 'cleanup' EXIT
```

Mẫu này thường gọi `cleanup` khi **shell chạy script thoát** bình thường hoặc do `exit`, và nhiều đường đi có xử lý khác. Nhưng chỉ đặt `trap EXIT` **không đảm bảo** cleanup chạy nếu process bị SIGKILL, mất điện hoặc kernel/OS kết thúc đột ngột. Một số cách shell phản ứng với SIGTERM/SIGINT còn khác khi chưa có signal handler riêng.

### 11.1. Bẫy: trap chỉ trên EXIT có thể không đủ cho SIGTERM

Một mẫu Bash rõ ý định xử lý interruption:

```bash
#!/usr/bin/env bash

cleanup() {
    printf 'INFO: cleanup\n' >&2
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Phần công việc chính đặt ở đây.
```

Với SIGINT hoặc SIGTERM được Bash thực sự xử lý bằng trap, câu lệnh `exit` dẫn tới thực thi `EXIT` trap. Mã 130 và 143 là quy ước thường dùng trên Bash/Linux theo dạng 128 + số tín hiệu, **không phải cam kết di động giữa mọi shell**. `INT` nhận từ terminal còn phụ thuộc foreground/background, job control và việc shell đang chờ external command.

**Không gắn trap `SIGKILL`/`SIGSTOP`:** hai tín hiệu này không thể bị process bắt hay bỏ qua. Một trap signal cũng có thể **bị trì hoãn** cho tới khi Bash hoàn thành/chờ xong command đang chạy hoặc ở vị trí shell an toàn để xử lý.

### 11.2. Giữ exit status gốc khi dọn dẹp

Nếu cleanup chạy các lệnh như `printf`, `rm`, `wait`, `$?` sau đó có thể đã thuộc về lệnh cleanup chứ không phải lỗi ban đầu. Đặt biến cục bộ `rc=$?` **đầu tiên** trong hàm handler:

```bash
cleanup() {
    local rc=$?
    printf 'Dọn dẹp (mã ban đầu: %s)\n' "$rc" >&2
    return "$rc"
}
trap cleanup EXIT
```

Với Bash, `local rc=$?` là phép khai báo có trạng thái riêng nhưng **mở rộng `$?` trước khi builtin `local` chạy** trong ví dụ; để giảm nhầm lẫn khi thiết kế handler phức tạp, có thể viết:

```bash
cleanup() {
    local rc
    rc=$?
    # Lưu ý: local rc ngay trước đã thay $?, nên mẫu này KHÔNG đúng
    # để giữ mã ban đầu! Xem mẫu đúng ở phần tiếp theo.
}
```

Ví dụ thứ hai cố ý nêu **bẫy**, không phải mẫu nên dùng. Nếu muốn giữ mã trước mọi builtin, gán vào biến tạm trước rồi mới gọi `local`, hoặc dùng `local rc=$?` đúng ngay ở lệnh đầu. Luôn kiểm tra mã được thu bằng bài kiểm thử có nhánh lỗi.

### 11.3. Handler có thể chạy ở ngữ cảnh khác dự kiến

Một trap gắn trong shell cha **không tự động là handler của mọi process được khởi chạy bởi shell**. Bash/POSIX có các quy tắc riêng về trap được kế thừa hoặc reset trong subshell, command substitution và những phần tử pipeline. Nếu một producer external bị SIGPIPE, trap `EXIT` của shell gọi **không nhất thiết chạy cho producer**, nhất là khi shell gọi vẫn đang tiếp tục.

Khi dùng `trap` trong **thư viện được source**, hành động thay trap của caller có thể phá cleanup mà caller đã đăng ký. Nên để **entrypoint script** sở hữu handler vòng đời, hoặc có API đăng ký cleanup rõ ràng giữa các thành phần. Tránh một thư viện tự `trap EXIT` rồi vô tình ghi đè handler hiện tại.

## 12. Mẫu Bash: dọn tệp tạm và child khi hoàn tất hoặc bị ngắt

Ví dụ tiếp theo chạy trong **Bash trên Unix có tiện ích `mktemp` và `rm` tương thích**. Mục đích là quản lý tài nguyên do **chính script tạo ra**, không thử thao tác trên PID lạ. Script tạo một thư mục tạm bằng tên ngẫu nhiên, khởi chạy child `sleep`, đợi child và công bố kết quả. Khi bị `SIGINT` hoặc `SIGTERM`, nó yêu cầu child kết thúc rồi dọn vùng tạm:

```bash
#!/usr/bin/env bash
set -uo pipefail

work_dir=$(mktemp -d) || {
    printf 'Không tạo được thư mục tạm\n' >&2
    exit 1
}
child_pid=

cleanup() {
    local rc=$?

    # Ngăn EXIT trap gọi lại chính nó khi exit ở cuối cleanup.
    trap - EXIT
    trap - INT TERM

    if [[ -n "$child_pid" ]]; then
        # Chỉ PID của child do script này vừa khởi chạy.
        kill -TERM "$child_pid" 2>/dev/null || :
        wait "$child_pid" 2>/dev/null || :
    fi

    # Chỉ xóa thư mục do mktemp -d đã tạo.
    if [[ -n "$work_dir" && -d "$work_dir" ]]; then
        rm -rf -- "$work_dir" ||
            printf 'WARNING: chưa dọn được thư mục tạm\n' >&2
    fi
    exit "$rc"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

(
    sleep 2
    printf '%s\n' 'COMPLETED' > "$work_dir/result.txt"
) &
child_pid=$!

if wait "$child_pid"; then
    child_pid=
else
    rc=$?
    child_pid=
    printf 'Child thất bại với mã %s\n' "$rc" >&2
    exit "$rc"
fi

if [[ ! -s "$work_dir/result.txt" ]]; then
    printf 'Không có kết quả hợp lệ\n' >&2
    exit 5
fi

cat -- "$work_dir/result.txt"
# EXIT trap tự chạy khi script kết thúc.
```

**Ý nghĩa các điểm thiết kế:**

- `work_dir` chỉ được đặt bằng kết quả `mktemp -d`, không lấy đường dẫn xóa từ input tùy ý. Không thay thành `rm -rf "$user_input"`.
- `child_pid=$!` lưu PID **ngay sau** khởi chạy child, tránh nhầm một background job khác.
- `if wait "$child_pid"` cho biết child hoàn tất ra sao và giúp giữ quyền xử lý mã khác 0; không cần `kill` sau khi `wait` đã thành công/thất bại và `child_pid` đã được xóa.
- `cleanup` được thiết kế chạy từ EXIT trap. `local rc=$?` là **lệnh đầu**, để giữ mã script đã quyết định trước khi các lệnh dọn làm thay đổi `$?`.
- `trap - EXIT` tránh tái đăng ký EXIT trap khi handler kết thúc bằng `exit "$rc"`.
- `kill`, `wait` trong cleanup có `|| :` vì ở đây việc child đã thoát là điều có thể chấp nhận; handler vẫn cố dọn thư mục và giữ mã ban đầu.
- `set -uo pipefail` cố ý **không** bật `errexit`: các nhánh lỗi được kiểm tra minh bạch. Nếu dùng `set -e`, vẫn phải hiểu ngoại lệ của nó trong `if`/`&&`/`||` và function.

### 12.1. Giới hạn của mẫu

Đây là mô hình giáo dục, không phải bộ giám sát daemon hoàn chỉnh:

1. Có một cửa sổ nhỏ giữa khi `mktemp -d` hoàn thành và khi đăng ký trap, nơi signal bất ngờ có thể khiến thư mục tạm chưa được dọn.
2. Nếu script bị **SIGKILL**, mất điện hoặc shell bị chấm dứt không chạy handler, tài nguyên có thể còn sót.
3. Child có thể tạo grandchild; gửi TERM cho một PID **không bảo đảm** toàn bộ process tree dừng.
4. Việc xóa đường dẫn trong môi trường thư mục cho người khác sửa có thể gặp race/symlink; cần vùng tạm, quyền và cơ chế file phù hợp.
5. Khi producer/consumer nằm ở các process khác nhau trong một pipeline, EXIT trap của entrypoint **không thay thế** các handler và xử lý lỗi bên trong mỗi chương trình.
6. Ví dụ chỉ công bố một dòng kết quả sau khi child thành công, nhưng không thiết kế stream lớn/transaction/backup.

Khi công việc cần dừng sạch nhiều process, lưu trạng thái sau đăng xuất hoặc restart khi chết, ưu tiên **service manager** hoặc bộ điều phối có chính sách shutdown và process scope được kiểm thử.

## 13. Thiết kế xử lý lỗi SIGPIPE theo hợp đồng pipeline

Điều quan trọng không phải làm cho mọi SIGPIPE biến mất, mà là quyết định **đâu là kết thúc hợp lệ** của luồng.

### 13.1. Khi chỉ cần một vài bản ghi

Nếu chỉ cần **dòng đầu tiên của một tệp**, cách đơn giản thường là tránh tạo pipeline không cần thiết:

```sh
head -n 1 './input.txt'
```

Điều này giúp không có producer ngoài cần tiếp tục phát vô hạn. Nhưng `head` vẫn phải mở tệp và có thể trả lỗi. Nếu đầu vào đến từ một **stream bắt buộc**, không thể luôn chuyển thành đọc trực tiếp từ tệp.

Khi API cho phép consumer chỉ lấy tiền tố, chấp nhận upstream dừng sớm là quyết định có chủ ý. Hãy thể hiện điều đó trong tài liệu và tests, không dùng `|| true` để nuốt mọi mã từ mọi nguồn.

### 13.2. Khi bắt buộc phải đọc hết và xác minh nguồn

Giả sử một producer tính toán kết quả rồi đưa qua một bộ lọc:

```bash
# Ví dụ minh họa: nếu nguồn sai, không được chỉ nhìn status bộ lọc.
producer | filter
codes=( "${PIPESTATUS[@]}" )

if (( codes[0] != 0 || codes[1] != 0 )); then
    printf 'Pipeline thất bại: producer=%s filter=%s\n' \
        "${codes[0]}" "${codes[1]}" >&2
    exit 1
fi
```

`producer` và `filter` là placeholder cho các công cụ thực. Đây là Bash-specific và **cố ý kiểm tra từng mã**; cần bổ sung hậu kiểm số bản ghi, checksum hoặc định dạng nếu pipeline phải giữ toàn bộ dữ liệu.

Nếu filter là bộ lọc cố ý dừng sớm, chính sách này có thể quá nghiêm. Ngược lại, nếu filter báo lỗi và đóng stdin, upstream bị SIGPIPE có thể là **hệ quả** của lỗi filter; khi chẩn đoán, chú ý trạng thái lỗi của filter trước khi chỉ nhìn producer.

### 13.3. Đừng tự bắt SIGPIPE chỉ để “làm sạch” thông báo

Thường nên để producer dòng lệnh có hành vi chuẩn khi reader đóng, thay vì cài signal handler phức tạp. Một ứng dụng có thể chọn bỏ qua SIGPIPE và xử lý EPIPE để hoàn tất dọn tài nguyên, nhưng việc này phải được thực hiện **tại process ghi**, không phải chỉ gắn `trap PIPE` ở shell cha và hy vọng mọi external command sẽ dùng trap đó.

Trong Bash, builtin viết vào pipe hỏng có thể báo lỗi `write error: Broken pipe` theo cách riêng; với external command, default SIGPIPE thường kết thúc không in traceback. Không có một quy tắc “tắt mọi thông báo Broken pipe” phù hợp cho tất cả runtime. Khi sửa chương trình, ưu tiên thiết kế stdout/stderr, close/flush hợp lệ và mã lỗi phản ánh đúng ngữ nghĩa.

## 14. `SIGCHLD` và việc thu trạng thái child

Khi một child kết thúc (và trong những trường hợp chuyển trạng thái khác), kernel cung cấp thông tin qua cơ chế **SIGCHLD** và bảng trạng thái tiến trình. Shell thường quản lý việc này để hỗ trợ `jobs` và `wait`.

```sh
( sleep 1; exit 3 ) &
pid=$!
wait "$pid"
rc=$?
printf 'Child %s đã xong, mã %s\n' "$pid" "$rc"
```

Mã `3` từ `wait` có nghĩa rõ hơn một phép kiểm tra `kill -0`. Một child đã kết thúc nhưng cha chưa thu trạng thái có thể xuất hiện tạm thời là **zombie**; zombie không còn chạy code ứng dụng. Nó không trở lại “đang làm việc” chỉ vì PID còn có thể quan sát trong một khoảng thời gian.

**Không cần tự gắn `trap CHLD` cho mọi Bash script**. Bash đã có cơ chế đợi child; trap CHLD tự chế có thể xảy ra nhiều lần, bị trì hoãn hoặc tương tác với `wait`, tạo thêm race và tình trạng mất trạng thái. Với vài child, lưu `$!` và `wait` theo ID là đủ dễ hiểu. Với hệ lớn, dùng điều phối bất đồng bộ có API nhận kết quả đáng tin cậy.

## 15. PowerShell: ngắt pipeline không đồng nghĩa POSIX SIGPIPE

PowerShell có pipeline truyền **đối tượng** giữa cmdlet/function, khác với pipeline byte stdout của POSIX shell. Native executable được gọi trong PowerShell vẫn có stdin/stdout/stderr theo cơ chế OS, nhưng pipeline giữa cmdlet không thể diễn giải đơn giản thành “tiến trình Unix ghi vào pipe”.

```powershell
1..100 | ForEach-Object { $_ } | Select-Object -First 1
```

`Select-Object -First 1` có thể yêu cầu pipeline phía trước ngừng tạo thêm object theo cơ chế PowerShell, **không** đồng nghĩa một process Unix nhận SIGPIPE. Trên Windows, native process ghi vào pipe mà reader đã đóng có thể gặp **broken pipe** theo API Win32/.NET, không phải tín hiệu POSIX SIGPIPE.

### 15.1. `Ctrl+C` trong PowerShell

PowerShell chạy trong console/terminal Windows thường xử lý Ctrl+C như yêu cầu **ngắt pipeline/command hiện tại**, có thể thông qua console control event như `CTRL_C_EVENT` và cơ chế cancellation của host. Không giả định hành vi luôn giống SIGINT gửi tới foreground process group trên Unix.

```powershell
Start-Sleep -Seconds 30
```

Trong terminal PowerShell tương tác, có thể nhấn Ctrl+C để ngắt bài thử. Đừng coi ngắt tương tác là **exception luôn được catch bởi try/catch**, hoặc coi `finally` chắc chắn chạy khi process host bị đóng cưỡng bức. Hành vi phụ thuộc command, phiên PowerShell, host và cách process kết thúc.

### 15.2. `try/finally` dọn tài nguyên do script tạo

Ví dụ trên Windows PowerShell 5.1 hoặc PowerShell 7 (Windows):

```powershell
$tempDir = Join-Path ([System.IO.Path]::GetTempPath()) ("ps-cleanup-demo-" + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $tempDir -ErrorAction Stop

try {
    $resultFile = Join-Path $tempDir 'result.txt'
    Set-Content -LiteralPath $resultFile -Value 'OK' -ErrorAction Stop

    $value = Get-Content -LiteralPath $resultFile -ErrorAction Stop
    if ($value -ne 'OK') {
        throw 'Hậu điều kiện chưa đạt'
    }
    'Hoàn tất tác vụ minh họa'
}
finally {
    if (Test-Path -LiteralPath $tempDir -PathType Container) {
        Remove-Item -LiteralPath $tempDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
```

Tệp và thư mục chỉ được tạo bên trong đường dẫn riêng do script cấp phát. Với luồng điều khiển PowerShell thông thường, `finally` là nơi phù hợp đóng tài nguyên/dọn file kể cả khi `try` phát exception. Nhưng `finally` **không đảm bảo chạy** khi process bị dừng cưỡng bức, mất điện hay hệ thống kết thúc đột ngột. Nếu chính sách bắt buộc log lỗi cleanup, đừng bỏ qua lỗi xóa tệp bằng `SilentlyContinue` như ví dụ minh họa.

### 15.3. Native process khác PowerShell background job

```powershell
$proc = Start-Process -FilePath 'cmd.exe' -ArgumentList '/d', '/c', 'exit /b 7' -PassThru -Wait
"Native PID=$($proc.Id); ExitCode=$($proc.ExitCode)"

$job = Start-Job -ScriptBlock { Start-Sleep -Seconds 1; 'DONE' }
$null = Wait-Job -Job $job
Receive-Job -Job $job
Remove-Job -Job $job
```

`Job.Id` và `Process.Id` không tương đương. Dùng `Stop-Job` cho background job và `Stop-Process` cho process OS đúng loại, nhưng không giả định dừng một process sẽ dừng mọi descendant. Với `Start-Process -PassThru`, đọc `Process.ExitCode` sau khi chờ; với native command gọi trực tiếp, đọc `$LASTEXITCODE`. `$?` trong PowerShell là Boolean thành công/thất bại, không phải mã nguyên dạng như POSIX shell.

### 15.4. Đóng Windows Terminal không phải `SIGHUP`

Windows không áp dụng nguyên hệ POSIX terminal/session/SIGHUP. Khi cửa sổ console/terminal đóng, process có thể nhận console control events, gặp I/O bị ngắt hoặc bị host/OS chấm dứt theo chính sách. Không dùng Bash `trap HUP` trong PowerShell/CMD như một cách xử lý Windows terminal close.

Tác vụ phải chạy sau đăng xuất/reboot trên Windows nên dùng **Task Scheduler**, Windows service hoặc hệ thống job manager có lưu trạng thái/log và chính sách restart. Một `Start-Job` trong phiên tương tác **không** là scheduler bền vững qua mọi phiên.

## 16. CMD và chương trình native trên Windows

Trong Command Prompt:

```bat
rem Hai lệnh này chạy tuần tự, KHÔNG phải Unix background &.
echo first & echo second

rem Chuyển hướng stdout và stderr vào hai tệp thử nghiệm.
dir "C:\path-does-not-exist" > output-demo.txt 2> error-demo.txt
```

Trong CMD, `&` nối **tuần tự** các câu lệnh. `|` nối luồng giữa commands trên Windows, nhưng CMD không cung cấp `PIPESTATUS` hay `set -o pipefail` như Bash. Ctrl+C, Ctrl+Break hoặc đóng console có thể tạo **Windows console control events**, không phải tín hiệu POSIX SIGPIPE/SIGHUP do kernel Unix phát.

Native process sử dụng Windows anonymous pipes vẫn có thể báo lỗi **broken pipe** nếu downstream đóng reader. Các chương trình xử lý mã lỗi/exception theo API của mình; không suy rằng exit code là 141 hay process nhận SIGPIPE 13 trên Windows.

**An toàn:** `> output-demo.txt` có thể tạo/cắt tệp trước khi lệnh chạy; chỉ sử dụng đường dẫn demo. Không dùng `taskkill /F` với PID không xác minh để giả lập “đóng terminal”; đây là dừng cưỡng bức process, có thể làm mất dữ liệu.

### 16.1. Bảng đối chiếu ba họ shell

| Câu hỏi | POSIX sh/Bash | PowerShell | CMD |
|---|---|---|---|
| Consumer dừng đọc sớm | Producer có thể nhận SIGPIPE/EPIPE | Cmdlet pipeline có cơ chế ngừng upstream; native có thể gặp broken pipe | Native có thể gặp Windows broken pipe |
| Ctrl+C | Thường SIGINT cho foreground process group | Host/console cancellation | Console control event; batch tùy tình huống |
| Ctrl+Z | Thường SIGTSTP trong terminal có job control | Không có hành vi job-control POSIX tương đương | Không có Bash jobspec |
| Terminal đóng | Có thể SIGHUP và lỗi terminal I/O | Close event/host policy, không phải POSIX SIGHUP | Console close, không phải POSIX SIGHUP |
| Dọn tệp tạm | `trap` và cleanup function | `try/finally` hoặc lifecycle API | Batch control flow, không có POSIX trap |
| Xem mã native | `$?`, `wait` | `$LASTEXITCODE`, `Process.ExitCode` | `ERRORLEVEL` |
| Chạy tác vụ bền vững | service manager/scheduler | Windows Task Scheduler, service | Windows Task Scheduler, service |

Không có một cú pháp cleanup chung dùng nguyên xi cho ba họ shell. Hãy lựa chọn cơ chế theo **hệ điều hành, shell/interpreter, quyền chạy và hợp đồng lifecycle**.

## 17. Kiểm thử pipeline và cleanup mà không làm hỏng tác vụ thật

Kiểm thử tín hiệu nên dùng **process riêng do chính mình tạo**, tệp tạm trong thư mục demo và thời hạn kết thúc hữu hạn. Không “thử signal” bằng cách dừng một PID bất kỳ mà `ps` hoặc `tasklist` tìm thấy.

### 17.1. Ma trận tình huống

| Thử nghiệm | Cách tạo điều kiện kiểm thử | Điều cần quan sát |
|---|---|---|
| Pipeline đọc hết | `printf 'a\nb\n'` nối vào `cat` | Hai dòng, cả producer/consumer hoàn tất |
| Consumer đóng sớm | `yes` nối `head -n 1` trên Unix phù hợp | Consumer đủ một dòng; producer có thể SIGPIPE |
| Lỗi producer | `false` nối `true` | Mã mặc định khác mã khi Bash pipefail bật |
| Lỗi consumer | `true` nối `false` | Mã pipeline khác 0 |
| Foreground Ctrl+C | Chạy `sleep 30` rồi ngắt trong terminal demo | Lệnh foreground bị ngắt, shell tương tác vẫn hoạt động |
| Foreground Ctrl+Z | Chạy `sleep 30`, nhấn Ctrl+Z | `jobs` có thể báo Stopped; chưa phải kết thúc |
| Child hoàn tất có lỗi | `( sleep 1; exit 7 ) &` rồi `wait` | Mã cuối của child là 7 |
| Hủy script có cleanup | Script demo với trap EXIT/TERM | Quan sát log cleanup và thư mục tạm được dọn khi handler có cơ hội chạy |
| Kết thúc cưỡng bức | **Chỉ mô phỏng trong môi trường test cô lập** | Không được mặc định trap chạy sau SIGKILL |
| Đóng terminal | Terminal/session demo riêng, không chứa công việc thật | Quan sát chính sách shell, tín hiệu và redirection |

### 17.2. So sánh trạng thái pipeline Bash trong môi trường cô lập

Chạy trong Bash:

```bash
(
    set +o pipefail
    false | true
    printf 'Mặc định: %s\n' "$?"

    set -o pipefail
    false | true
    printf 'Bật pipefail: %s\n' "$?"
)
```

Kết quả dự kiến là `0` và `1`. Không có tín hiệu thật nào cần gửi trong bài thử này. Nó cô lập **quy tắc trạng thái pipeline** trước khi bạn xét tình huống phức tạp hơn là SIGPIPE.

### 17.3. Xác định SIGPIPE theo từng phần tử

Trên Bash/Unix có `yes`:

```bash
yes | head -n 1
codes=( "${PIPESTATUS[@]}" )

printf 'Mã producer=%s; consumer=%s\n' \
    "${codes[0]}" "${codes[1]}"
```

Mã producer thường khác 0 (nhiều Bash/Linux cho 141) và consumer thường 0, nhưng tiêu chí kiểm thử chính là **consumer đã nhận đúng một dòng** và kết quả theo hợp đồng. Không gán cố định mã 141 để xác nhận test thành công trên mọi Unix.

### 17.4. Kiểm tra dọn tệp tạm bằng hậu điều kiện

Nếu script demo ghi một thư mục tạm được tạo bằng `mktemp -d`, hãy lưu đúng tên thư mục ở log kiểm thử, chạy script theo đường đi thành công và đường đi lỗi, rồi kiểm tra **thư mục đó đã được dọn chưa**. Không kiểm tra bằng cách quét/xóa toàn bộ `/tmp`.

Với signal test, cần thử ít nhất:

1. Script hoàn tất bình thường: exit code 0, output đúng, thư mục tạm được dọn.
2. Một lệnh con trả mã lỗi: exit code của script khác 0, cleanup vẫn được gọi.
3. SIGTERM gửi cho **PID của script demo được tạo trong cùng test**: nếu handler có cơ hội chạy, log cleanup và trạng thái phù hợp.
4. Bất ngờ không chạy cleanup (SIGKILL/process crash): hệ thống có chính sách **phát hiện và dọn tệp tạm tồn đọng** sau khi khởi động lại hay không.

**Đừng biến kiểm thử thành thao tác phá hủy:** không dùng `kill -9 -1`, không gửi tín hiệu cho process group lạ và không viết cleanup `rm -rf` nhận đường dẫn từ biến có thể rỗng hoặc không tin cậy.

## 18. Bài tập có đáp án

### Bài A — Đâu là nguyên nhân của broken pipe?

Giả sử:

```sh
yes | head -n 1
```

**Câu hỏi:** Vì sao upstream `yes` có thể bị SIGPIPE dù `head` lấy đúng một dòng?

**Đáp án:** `head` kết thúc và đóng đầu đọc sau khi nhận đủ kết quả. `yes` tiếp tục ghi, không còn descriptor đọc nên kernel có thể phát SIGPIPE cho writer. Đây không phải do người dùng nhấn Ctrl+C hay SIGHUP khi terminal đóng.

### Bài B — Có luôn nhận SIGPIPE khi consumer dùng `head` không?

```sh
printf '%s\n' 'alpha' 'beta' | head -n 1
```

**Đáp án:** Không chắc. Producer rất ngắn có thể ghi toàn bộ dữ liệu và thoát trước khi consumer đóng đầu đọc. Kết quả có phụ thuộc lịch chạy và buffering. Đừng dùng một pipeline ngắn để chứng minh mọi upstream chắc chắn trả 141.

### Bài C — Mã pipeline phản ánh lệnh nào?

```sh
false | true
printf 'Mã: %s\n' "$?"
```

**Đáp án:** POSIX sh/Bash mặc định thường in `0`: trạng thái phần tử cuối `true`. Với Bash bật `pipefail`, mã toàn pipeline trở thành `1`. Không cần SIGPIPE để minh họa việc trạng thái producer bị che.

### Bài D — Kiểm tra đúng từng phần tử

```bash
false | true | false
codes=( "${PIPESTATUS[@]}" )
printf '%s\n' "${codes[@]}"
```

**Đáp án:** Thường in ba mã `1`, `0`, `1` theo thứ tự trái sang phải. `PIPESTATUS` là Bash-specific và cần sao chép ngay sau pipeline. Nếu `echo` trước khi lưu, ta có thể làm mất mảng mã của pipeline.

### Bài E — Ctrl+C có gửi SIGPIPE không?

Người dùng đang chạy một pipeline foreground trong terminal Unix và nhấn Ctrl+C.

**Đáp án:** Terminal có job control thường gửi **SIGINT** tới foreground process group. Nếu consumer bị ngắt và đóng pipe trước producer, producer còn có thể bị SIGPIPE **sau đó**; đó là hậu quả thứ cấp của reader đóng, không phải tín hiệu tương ứng trực tiếp với tổ hợp Ctrl+C.

### Bài F — Ctrl+Z đã dọn file tạm chưa?

Một Bash script đang chạy foreground và có `trap cleanup EXIT`. Người dùng nhấn Ctrl+Z.

**Đáp án:** Thông thường job chỉ bị **SIGTSTP** và chuyển sang Stopped, **chưa thoát**, nên EXIT trap không chạy chỉ vì bị dừng. Để tiếp tục, dùng `fg`/`bg` với jobspec đúng; dọn dẹp chỉ khi script đạt đường thoát có chạy handler, hoặc có cơ chế dọn riêng.

### Bài G — Đóng terminal có nghĩa mọi process chắc chắn nhận SIGHUP?

**Đáp án:** Không. SIGHUP có thể được gửi tới session leader/foreground group hoặc bởi shell tới jobs theo quy tắc và cấu hình. Cách kết nối terminal, SSH, shell tương tác, session và redirection khác nhau; process còn có thể bỏ qua SIGHUP nhưng vẫn gặp lỗi I/O vì terminal biến mất.

### Bài H — Vì sao `nohup` không đủ cho service?

**Đáp án:** `nohup` chủ yếu giải quyết hành vi SIGHUP. Nó không tự bảo đảm process sống qua reboot, restart sau khi chết, thu metric, rotation log, quản lý cây con hoặc lưu exit status lâu dài. Dùng service manager hoặc scheduler cho những yêu cầu đó.

### Bài I — Mã exit trap có thể bị thay không?

Một handler thực hiện `printf`, `rm` rồi mới đọc `$?`.

**Đáp án:** Có. Mã đang đọc có thể là trạng thái của `rm`, không phải lỗi script ban đầu. Trong Bash, lưu mã ngay ở lệnh đầu handler (ví dụ `local rc=$?`), dọn dẹp và trả lại/giữ mã đó theo contract.

### Bài J — Nếu process bị SIGKILL thì sao?

**Đáp án:** SIGKILL không thể được process bắt/chặn; không bảo đảm `trap EXIT`, cleanup Bash hoặc `finally` bên trong process bị dừng sẽ được chạy. Hệ thống phải có cơ chế dọn phần dư: tệp tạm có tên quản lý được, chính sách TTL, khởi động lại an toàn hoặc supervisor/transaction.

### Bài K — PowerShell nhận SIGPIPE của Linux khi pipeline bị dừng sớm?

```powershell
1..100 | Select-Object -First 1
```

**Đáp án:** Không thể nói vậy. Đây là pipeline đối tượng của PowerShell, có cơ chế điều phối upstream riêng. Khi chạy native executable với OS pipe, lỗi broken pipe có thể xảy ra, nhưng trên Windows không có POSIX SIGPIPE theo cách Linux.

### Bài L — SIGTERM cho một PID có dừng toàn bộ pipeline?

**Đáp án:** Không mặc định. Gửi TERM tới một PID có thể chỉ dừng tiến trình đó; các child khác, phần tử pipeline khác hoặc grandchild có thể tiếp tục. Nếu cần dừng cả scope, sử dụng process group/job manager được xác định và kiểm thử đúng, không suy PID đầu tiên đại diện toàn bộ công việc.

## 19. Checklist chẩn đoán sự cố và những quy tắc cần nhớ

### 19.1. Khi pipeline đột ngột dừng

1. **Xác định ai thoát trước:** consumer cố ý dừng vì đủ dữ liệu, hay consumer gặp lỗi?
2. **Đọc stderr đúng phần tử:** có thông báo lỗi I/O, parser hoặc quyền truy cập không?
3. **Xem trạng thái từng bước:** dùng Bash `PIPESTATUS` khi có; với script POSIX cần thiết kế cách thu trạng thái riêng.
4. **Hiểu SIGPIPE/EPIPE:** lỗi của producer có thể là hệ quả của reader đóng, chứ không nhất thiết nguyên nhân gốc.
5. **Kiểm tra hậu điều kiện:** đã có đủ bản ghi, tệp đầu ra hợp lệ, checksum/số dòng/định dạng đúng chưa?
6. **Không che tất cả lỗi:** tránh `2>/dev/null` hoặc `|| true` chỉ để báo thành công.

### 19.2. Khi người dùng ngắt hoặc đóng terminal

1. Xác định có **foreground process group** và job control hay không.
2. Phân biệt Ctrl+C (thường SIGINT), Ctrl+Z (thường SIGTSTP) và terminal hangup (có thể SIGHUP).
3. Xác định script có gắn stdin/stdout/stderr vào terminal không; process bỏ qua HUP vẫn có thể lỗi I/O.
4. Nếu cần cleanup, đăng ký handler **từ sớm** và dọn **chỉ tài nguyên do script sở hữu**.
5. Không trông đợi trap/finally chạy sau SIGKILL, mất điện hoặc forced termination.
6. Không dựa vào PID file cũ để dừng process mới; xác minh ownership/PID reuse.
7. Với tác vụ phải sống qua đăng xuất hay reboot, dùng **service manager/scheduler/queue** thích hợp.

### 19.3. Bảng chọn cách giải quyết

| Mục tiêu | Phương án khuyến nghị |
|---|---|
| Chỉ đọc phần đầu một file | Dùng `head -n N file` khi có thể, tránh pipe không cần thiết |
| Kiểm tra liệu một stream có khớp điều kiện | Định nghĩa việc reader được phép dừng sớm, phân loại status |
| Bắt lỗi của producer trong Bash pipeline | `pipefail` hoặc đọc `PIPESTATUS` ngay |
| Giữ đầy đủ dữ liệu nguồn và tệp đích | Xử lý hết stream, hậu kiểm, tệp tạm và thay thế có kiểm soát |
| Dọn tài nguyên trên đường thoát Bash | `trap` EXIT và handler INT/TERM rõ ràng |
| Hạn chế tác hại khi cleanup không chạy | Tệp tạm scoped/unique, recovery/TTL, locking hoặc transaction |
| Giữ lệnh demo sau logout Unix | `nohup`, chuyển các stream phù hợp; hiểu giới hạn |
| Dịch vụ Unix cần tồn tại lâu dài | Service manager được nền tảng hỗ trợ |
| Script PowerShell cần cleanup có cấu trúc | `try/finally`, xử lý lỗi cmdlet/native đúng loại |
| Task Windows chạy sau đóng phiên | Task Scheduler/Windows service |

**Kết luận:** đóng reader, ngắt foreground job và đóng terminal là **ba sự kiện khác nhau**. SIGPIPE/EPIPE mô tả đường truyền dữ liệu; SIGINT/SIGTSTP là điều khiển công việc qua terminal; SIGHUP liên quan hangup/session và chính sách shell. Viết script tin cậy cần theo dõi **nguyên nhân, trạng thái từng bước, phạm vi tín hiệu và cleanup**, không chỉ một mã thoát hoặc một PID.

### Tài liệu tham khảo kỹ thuật

- [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).
- [GNU Bash Manual — Job Control Basics](https://www.gnu.org/software/bash/manual/html_node/Job-Control-Basics.html).
- [GNU Bash Manual — Signals](https://www.gnu.org/software/bash/manual/html_node/Signals.html).
- [GNU Bash Manual — Bourne Shell Builtins (trap)](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html).
- [GNU Bash Manual — The Set Builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html).
- [POSIX Shell Command Language — Pipelines, Redirection, trap](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [POSIX kill utility](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/kill.html).
- [POSIX trap utility](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/trap.html).
- [GNU Coreutils — nohup invocation](https://www.gnu.org/software/coreutils/manual/html_node/nohup-invocation.html).
- [Microsoft Learn — about_Pipelines](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipelines).
- [Microsoft Learn — about_Redirection](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection).
- [Microsoft Learn — about_Try_Catch_Finally](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_try_catch_finally).
- [Microsoft Learn — Stop-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/stop-process).
- [Microsoft Learn — Windows Console Control Handlers](https://learn.microsoft.com/en-us/windows/console/console-control-handlers).
