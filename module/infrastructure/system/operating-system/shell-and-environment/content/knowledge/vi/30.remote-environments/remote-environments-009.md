# Dạng lệnh qua shell và dạng thực thi trực tiếp trong container

## 1. Vì sao cùng một câu lệnh chạy được trong terminal nhưng thất bại trong container?

Một kỹ sư gõ lệnh trong terminal:

```sh
echo "$HOME" && ls /app | head -n 3
```

Lệnh hoạt động vì **shell** của terminal hiểu các ký hiệu `$HOME`, `&&` và `|`. Nhưng khi đưa chuỗi tương tự vào một **danh sách đối số** của container runtime, những ký hiệu đó không tự biến thành biến môi trường, phép nối lệnh hay pipeline. Chương trình có thể nhận nguyên chuỗi `$HOME`, hoặc runtime thử tìm một executable có tên không tồn tại.

Trong container có hai cách tổ chức lệnh rất khác nhau:

1. **Dạng qua shell (*shell form*)**: một shell như `/bin/sh`, Bash, CMD hoặc PowerShell được khởi chạy để diễn giải **chuỗi lệnh**.
2. **Dạng thực thi trực tiếp (*exec form*)**: container runtime nhận **executable cùng các đối số riêng biệt** và khởi chạy chúng **không qua một shell được thêm mặc định**.

Hai cách không chỉ khác cú pháp. Chúng quyết định **ai thực hiện mở rộng biến, ai hiểu toán tử chuyển hướng, ứng dụng nào nhận signal, process nào mang PID 1, cách ghép arguments và mã thoát cuối cùng phản ánh điều gì**.

Bài học thuộc chương **Môi trường từ xa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng tới làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline, mã thoát, script, tiến trình và PATH, đồng thời phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra. Trong bài này, các kiến thức đó được áp dụng vào **Dockerfile, lệnh Docker/Compose, Kubernetes và các phiên container chạy trên máy chủ từ xa**. Đây là nguyên lý shell và tiến trình nói chung, **không gắn độc quyền với một ngôn ngữ lập trình**.

### 1.1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Phân biệt **shell form** và **exec form** trong `RUN`, `CMD`, `ENTRYPOINT` của Dockerfile.
- Giải thích shell là process nào, tại sao exec form không tự có `|`, `&&`, `>` hay `$VAR` expansion.
- Hiểu quan hệ giữa image ENTRYPOINT, CMD, arguments của `docker run` và container process chính.
- Gọi lệnh trong container đang chạy bằng `docker exec` đúng ranh giới shell/argv.
- Phân biệt **Compose command/entrypoint**, **Kubernetes command/args** với Dockerfile và tránh giả định chúng tự chạy qua shell.
- Theo dõi chuỗi mở rộng biến qua **shell máy gọi → công cụ triển khai → môi trường container → shell bên trong container**.
- Biết ảnh hưởng của PID 1, `exec` trong entrypoint script, signal khi dừng và cleanup tiến trình con.
- Nhận diện image không có shell, image Windows cần CMD/PowerShell, và khác biệt khi chạy Docker trên máy từ xa.
- Tránh shell injection, lộ secrets, sai quoting, nhầm stream stdout/stderr và mã thoát.
- Tự kiểm tra bằng thí nghiệm nhỏ, ma trận lỗi và bài tập có đáp án.

### 1.2. Nguyên tắc cốt lõi

**Một chuỗi ký tự trông giống lệnh shell không tự động được phân tích như lệnh shell.** Cần có **một shell thực sự được khởi chạy** — do Dockerfile shell form, runtime được chỉ định hoặc chính bạn gọi `sh -c`/`bash -c`/`powershell -Command`.

Ngược lại, một lệnh exec form vẫn có thể khởi động shell **một cách tường minh**, ví dụ:

```dockerfile
ENTRYPOINT ["/bin/sh", "-c", "exec my-service"]
```

Đây vẫn là **exec form về mặt cú pháp Dockerfile**, nhưng executable được gọi là **shell**. Điều phải phân biệt là **Docker/runtime có tự thêm shell hay không**, chứ không phải “trong container tuyệt đối không bao giờ có shell”.

## 2. Ba tầng cần tách: terminal, công cụ container và process bên trong

Khi gõ một lệnh Docker từ máy phát triển, có thể tồn tại nhiều tầng diễn giải:

```mermaid
flowchart TD
    A["Người dùng gõ lệnh"] --> B["Shell trên máy gọi: Bash/PowerShell/CMD"]
    B --> C["Docker/Compose/kubectl client"]
    C --> D["Container runtime / máy chủ"]
    D --> E{"Khai báo có yêu cầu shell bên trong?"}
    E -->|"Không"| F["Gọi executable + argv trực tiếp"]
    E -->|"Có"| G["Khởi chạy sh/cmd/powershell để phân tích chuỗi"]
    G --> H["Lệnh/script được shell thực thi"]
    F --> I["stdout, stderr, exit status"]
    H --> I
```

**Tầng 1 — Shell trên máy gọi:** trước khi Docker nhìn thấy arguments, shell của terminal có thể đã xử lý quote, biến, wildcard, redirect hoặc pipeline. Ví dụ Bash sẽ mở rộng `"$HOME"` nếu bạn dùng double quotes trong command line.

**Tầng 2 — Client/đặc tả triển khai:** Docker CLI, Compose hoặc Kubernetes xử lý cú pháp **riêng** của chúng. Ví dụ Compose có nội suy biến từ môi trường project; Kubernetes có quy tắc thay thế một số tham chiếu biến trong `command`/`args`.

**Tầng 3 — Process trong container:** nếu process là `/bin/sh -c`, shell bên trong tiếp tục phân tích lệnh. Nếu process là `/usr/local/bin/server`, các ký tự shell không được xử lý bởi runtime trừ khi **chính server** tự diễn giải chúng.

Một lỗi thường gặp là **mở rộng biến ở nhầm tầng**: biến cần đọc trong container lại bị mở rộng trên laptop; hoặc người viết mong Compose thay `$VAR` trong một danh sách arguments nhưng giá trị còn lại được truyền nguyên văn.

### 2.1. So sánh nhanh

| Câu hỏi | Qua shell | Thực thi trực tiếp |
| --- | --- | --- |
| Input thường gặp | Một **chuỗi lệnh** cho shell phân tích | Executable + mảng các argument |
| Toán tử nối lệnh, pipeline và chuyển hướng | Có tác dụng nếu shell hỗ trợ và cú pháp đúng | Không tự có tác dụng |
| `$HOME` | Có thể được shell mở rộng trong ngữ cảnh phù hợp | Thường là text nguyên vẹn nếu chỉ là argument |
| Globbing `*.log` | Có thể được shell mở rộng | Không tự mở rộng |
| Shell process phát sinh | Có | Không, trừ khi executable được chỉ định chính là shell |
| PID 1 | Có thể là shell wrapper | Thường là executable chính nếu là process khởi động container |
| Signal/cleanup | Phụ thuộc wrapper và `exec`/forwarding | Process chính trực tiếp nhận signal của runtime |
| Rủi ro shell injection | Cao hơn khi ghép chuỗi chưa tin cậy | Giảm nếu dùng argument list; vẫn cần validate input |

**Không coi exec form là cơ chế sandbox tự bảo mật.** Chương trình được gọi vẫn chạy với quyền, filesystem, network và capability được cấp cho container. Nó chỉ tránh **một lớp diễn giải shell ngầm**.

## 3. Dockerfile: shell form và exec form của `RUN`

`RUN` định nghĩa một bước được thực thi **khi build image**, không phải lệnh ứng dụng tự chạy mỗi khi container bắt đầu. `RUN` có hai dạng chính.

### 3.1. Shell form của `RUN`

```dockerfile
# Linux image with /bin/sh; only an illustrative base tag.
FROM alpine:3
RUN echo "Build starting" && mkdir -p /opt/demo
```

Với **Linux Dockerfile** dùng shell mặc định, shell form như trên về mặt khái niệm được chạy qua:

```text
/bin/sh -c 'echo "Build starting" && mkdir -p /opt/demo'
```

Shell diễn giải `&&`, quote và các expansion của shell. Nếu lệnh đầu trả status không thành công, toán tử `&&` không chạy lệnh thứ hai.

**Lưu ý khả năng tái lập:** `alpine:3` là tag minh họa không pin một bản vá/digest cụ thể; image sản xuất nên pin phiên bản/digest và sử dụng bản được duy trì theo chính sách. Những ví dụ ở đây không yêu cầu chạy build thật để hiểu nguyên tắc.

### 3.2. Exec form của `RUN`

```dockerfile
FROM alpine:3
RUN ["mkdir", "-p", "/opt/demo"]
```

Đây là **mảng JSON**: phần tử đầu là executable, các phần tử sau là arguments. Dockerfile không tự thêm `/bin/sh -c` để phân tích các operator shell.

Ví dụ **không tương đương**:

```dockerfile
# SAI neu mong && duoc thuc thi nhu shell operator.
RUN ["echo", "hello", "&&", "mkdir", "/opt/demo"]
```

Ở đây, executable `echo` có thể chỉ in ra các argument, bao gồm `&&`. Không có lệnh `mkdir` riêng nào được gọi bởi shell.

### 3.3. Muốn shell syntax trong exec form? Gọi shell rõ ràng

```dockerfile
FROM alpine:3
RUN ["/bin/sh", "-c", "echo build && mkdir -p /opt/demo"]
```

Đây là **exec form của Dockerfile** nhưng thực thi **shell** làm executable. Shell bên trong nhận chuỗi sau `-c` rồi phân tích `&&`.

Vì vậy:

- *Shell form* = Dockerfile tự áp shell đã cấu hình.
- *Exec form chạy shell* = bạn chủ động yêu cầu `sh`/`bash`/`cmd`/`powershell` làm executable.
- *Exec form chạy công cụ trực tiếp* = không có shell tự thêm.

### 3.4. `RUN` không quyết định ứng dụng mặc định khi container chạy

`RUN` thực hiện trong **giai đoạn build** và kết quả filesystem của bước đó có thể trở thành một phần image layer/build output. Lệnh chạy mặc định ở **runtime** được xác định qua `CMD`/`ENTRYPOINT` cùng tham số từ runtime/orchestrator.

Không kỳ vọng dòng `RUN echo "Hello"` sẽ in lại khi `docker run` image; nó là output của **build**.

### 3.5. Shell form và cache/bí mật build

Vì shell form có thể dùng interpolation, không dùng nó như nơi nhúng token hoặc password vào command line. Secrets có thể bị lộ qua build logs, history, environment, image layers hoặc cache nếu dùng `ARG`/`ENV`/file sai cách.

Khi build cần truy cập secret, dùng cơ chế build secret mount/credential được bộ build hỗ trợ, có phạm vi và cleanup rõ. **Exec form không tự làm một lệnh chứa secret trở nên an toàn**.

## 4. Dockerfile: `CMD` là lệnh mặc định, còn `ENTRYPOINT` xác định chương trình chính

Hai instruction này thuộc **cấu hình lúc container được chạy**, khác `RUN` ở giai đoạn build. Chúng có quan hệ quan trọng với nhau và với arguments từ `docker run`.

### 4.1. `CMD` ở dạng shell

```dockerfile
FROM alpine:3
CMD echo "Container started"; date
```

Trên Linux, với shell mặc định của Dockerfile, dạng này yêu cầu shell thực hiện chuỗi lệnh. Vì có `;`, cả `echo` và `date` có thể được shell thực hiện theo thứ tự dù lệnh trước báo lỗi. Exit status cuối cùng của shell không nhất thiết giữ lỗi của lệnh đầu.

**Không suy rằng có hai process chính ngang hàng**: shell được yêu cầu diễn giải các lệnh trong một process tree có vòng đời và quy tắc signal riêng.

### 4.2. `CMD` ở dạng exec

```dockerfile
FROM alpine:3
CMD ["/bin/sleep", "60"]
```

Mục tiêu là khởi chạy executable `/bin/sleep` với một argument `60`, không cần shell phân tích cú pháp. Trong image Alpine, `sleep` có thể được cung cấp qua BusyBox và đường dẫn thực tế cần được xác minh khi chạy; với ví dụ này, cấu trúc JSON và ý nghĩa là trọng tâm.

Nếu executable không có trong image hoặc không chạy được trên architecture của container, container sẽ **không thể khởi động đúng**, dù dạng JSON hoàn toàn hợp lệ.

### 4.3. `ENTRYPOINT` exec form: ứng dụng cố định, CMD làm tham số mặc định

```dockerfile
FROM alpine:3
ENTRYPOINT ["/bin/echo"]
CMD ["default", "message"]
```

Khi không truyền tham số ghi đè, process chính tương đương:

```text
/bin/echo default message
```

Nếu người dùng chạy:

```bash
docker run --rm demo-image hello world
```

và image thực sự đã được build với cấu hình trên, các từ `hello` và `world` thay thế **CMD arguments**, rồi được thêm vào sau exec-form ENTRYPOINT:

```text
/bin/echo hello world
```

`demo-image` là tên image **giả định đã được build**, không phải image công khai để chạy ngay.

### 4.4. `CMD` và `ENTRYPOINT` không phải hai lệnh chạy lần lượt

Người mới đôi khi nghĩ Docker khởi chạy ENTRYPOINT, đợi xong rồi chạy CMD. Với **exec-form ENTRYPOINT**, CMD thường được dùng như **arguments mặc định** cho ENTRYPOINT, không phải một bước thứ hai độc lập.

Quy tắc cần nhớ:

| Cấu hình image | Khi chạy không override | Khi thêm arguments ở `docker run` |
| --- | --- | --- |
| Chỉ exec-form `CMD` | Chạy executable/args của CMD | Thường thay CMD bằng arguments/lệnh runtime đưa vào |
| Chỉ exec-form `ENTRYPOINT` | Chạy ENTRYPOINT | Thường nối arguments runtime vào sau ENTRYPOINT |
| Exec-form `ENTRYPOINT` + exec-form `CMD` | ENTRYPOINT + CMD như arguments mặc định | Arguments runtime thay phần CMD mặc định |
| Shell-form `ENTRYPOINT` | Shell diễn giải chuỗi ENTRYPOINT | Đừng kỳ vọng CMD/arguments được nối như một mảng argv bình thường |

Với shell-form ENTRYPOINT, Docker documentation cảnh báo các **CMD arguments** và arguments khi `docker run` không được sử dụng như ở exec form; cần hiểu chính xác cơ chế shell invocation và không xây giao diện command-line trên giả định rằng chúng được append tự nhiên.

### 4.5. Cẩn thận với `ENTRYPOINT` là shell form

```dockerfile
FROM alpine:3
ENTRYPOINT echo "Starting" && sleep 120
```

Shell thường là process được Docker khởi chạy để thực hiện chuỗi này. Nếu shell không dùng `exec` để thay chính nó bằng tiến trình cuối, `sleep` có thể là process con và **không trực tiếp nhận tín hiệu dừng** do runtime gửi tới process chính.

Với ứng dụng chạy lâu, exec form thường là lựa chọn dễ quản lý vòng đời hơn:

```dockerfile
FROM alpine:3
ENTRYPOINT ["/bin/sleep", "120"]
```

Không phải mọi ứng dụng đều xử lý signal đúng chỉ nhờ exec form; chính executable cũng phải có hành vi shutdown phù hợp.

### 4.6. Dùng `CMD` làm default flags

Một pattern phổ biến:

```dockerfile
ENTRYPOINT ["/usr/local/bin/report-service"]
CMD ["--config", "/etc/report/service.yaml"]
```

Đây là cấu trúc minh họa, chỉ hoạt động nếu executable/file thực sự nằm trong image. Nó cho phép `docker run image --config /etc/report/other.yaml` thay arguments mặc định trong CMD mà vẫn giữ executable.

**Lưu ý:** khi override CMD, bạn có thể cần cung cấp **đủ toàn bộ arguments bắt buộc**; Docker không tự merge hai mảng flags theo key.

## 5. JSON exec form: một phần tử là một argument

Dockerfile exec form dùng **JSON array**, không phải một chuỗi shell được phân tách tùy tiện. Phần tử thứ nhất là chương trình; các phần tử còn lại được chuyển thành đối số theo giao diện runtime.

### 5.1. Khoảng trắng bên trong argument

```dockerfile
ENTRYPOINT ["/usr/local/bin/converter"]
CMD ["--input", "/data/My Reports/file.csv", "--output", "/output/result.json"]
```

Argument `/data/My Reports/file.csv` là **một phần tử mảng**, dù chứa khoảng trắng. Không cần thêm dấu quote shell **bên trong** chuỗi JSON:

```dockerfile
# KHÔNG NÊN: dấu quote là một phần dữ liệu nếu được đặt như sau.
CMD ["--input", "\"/data/My Reports/file.csv\""]
```

Trừ khi executable muốn nhận cả dấu quote như dữ liệu, cách viết này có thể khiến nó tìm một đường dẫn **có ký tự quote** thật.

### 5.2. `$VAR` không tự được shell mở rộng

Giả sử image có:

```dockerfile
ENV DATA_DIR=/data
CMD ["echo", "$DATA_DIR"]
```

Exec form truyền `$DATA_DIR` như **chuỗi literal** tới executable `echo`. Không có `sh` nào tự thay thành `/data`.

Nếu muốn dùng expansion của shell:

```dockerfile
ENV DATA_DIR=/data
CMD ["/bin/sh", "-c", "printf '%s\\n' \"$DATA_DIR\""]
```

Hoặc tốt hơn khi viết chương trình của chính bạn: để ứng dụng **đọc biến môi trường bằng API của ngôn ngữ**, thay vì bọc nó bằng shell chỉ để thay một tham số.

### 5.3. `|`, `&&`, `>` và `*` không là operator trong argv

```dockerfile
# KHÔNG phải pipeline:
CMD ["cat", "/data/input.txt", "|", "head", "-n", "3"]
```

Executable `cat` có thể cố mở các file mang tên `|`, `head`, `-n` và `3`; output phụ thuộc parser của nó. Không có lý do gì Docker tự chạy `head` như process thứ hai.

Muốn dùng pipeline, cần shell:

```dockerfile
CMD ["/bin/sh", "-c", "cat /data/input.txt | head -n 3"]
```

Nhưng pipeline cũng có hợp đồng mã thoát riêng: với `/bin/sh` không phải Bash, không được giả định có `pipefail`; status pipeline thông thường có thể phản ánh command cuối, không báo lỗi của `cat`.

### 5.4. JSON yêu cầu double quotes và escaping đúng

```dockerfile
# Hợp lệ trong Dockerfile JSON exec form:
CMD ["echo", "hello"]

# Không phải JSON hợp lệ:
# CMD ['echo', 'hello']
```

JSON dùng **double quotes** cho string. Bên trong JSON, backslash phải được escape theo JSON; đặc biệt quan trọng với đường dẫn Windows hoặc đoạn shell có `\`.

Ví dụ phần tử JSON chứa Windows path về ý tưởng:

```dockerfile
# Windows container illustration:
CMD ["C:\\Program Files\\Example\\app.exe", "--mode", "batch"]
```

Image phải thực sự là Windows container và executable phải tồn tại ở đường dẫn phù hợp. Không chuyển ví dụ Windows sang Linux container rồi hy vọng đường dẫn có ý nghĩa tương tự.

### 5.5. Exec form không xóa đi parser của ứng dụng

Một CLI có thể tự hiểu `--input=x`, `--`, response file, regex hoặc wildcard do **chính nó** triển khai. Exec form chỉ không thêm **shell parsing ngầm**; điều đó không có nghĩa các ký tự đặc biệt không bao giờ có ý nghĩa ở tầng ứng dụng.

Khi input không đáng tin, vẫn cần kiểm tra option injection (ví dụ tên file bắt đầu bằng `-`), path traversal, quyền truy cập và hành vi của executable.

## 6. PID 1 trong container: shell wrapper ảnh hưởng signal và shutdown thế nào?

Trong một Linux container có PID namespace riêng, tiến trình chính của container thường là **PID 1** trong namespace của nó. Process này có trách nhiệm quan trọng về **vòng đời**, nhận các tín hiệu dừng từ container runtime và có thể phải thu gom tiến trình con. Dùng shell form có thể khiến **shell**, chứ không phải server của bạn, giữ vị trí PID 1.

### 6.1. Shell form với chương trình chạy lâu

```dockerfile
FROM alpine:3
ENTRYPOINT /usr/local/bin/my-server --port 8080
```

Đây là **cấu trúc giả định** vì `my-server` chưa được copy vào image. Trong Linux shell form, về bản chất runtime yêu cầu shell thực hiện chuỗi:

```text
/bin/sh -c '/usr/local/bin/my-server --port 8080'
```

Nếu shell chạy `my-server` dưới dạng child và tiếp tục giữ vai trò process chính, `docker stop` gửi tín hiệu tới **shell PID 1**, không trực tiếp gửi tới `my-server`. Một số shell có thể tối ưu bằng cách thay mình bằng lệnh cuối, nhưng **không dựa vào tối ưu ấy để thiết kế shutdown**.

### 6.2. Exec form giúp đặt ứng dụng vào vị trí process chính

```dockerfile
FROM alpine:3
ENTRYPOINT ["/usr/local/bin/my-server", "--port", "8080"]
```

Với image/runtime thông thường, executable `my-server` là process chính và có cơ hội nhận signal từ runtime trực tiếp.

**Nhưng “exec form = luôn graceful shutdown” là sai.** Chương trình phải chủ động xử lý tín hiệu được gửi, ngừng nhận request, đóng socket, flush state và thoát trong deadline. Một ứng dụng không xử lý `SIGTERM` vẫn có thể bị buộc kill.

### 6.3. Dùng shell script chuẩn bị môi trường rồi `exec "$@"`

Đôi khi ứng dụng cần setup trước khi chạy server: tạo thư mục, kiểm tra quyền, render một file config hoặc chờ dependency. Khi ấy có thể dùng entrypoint script:

```sh
#!/bin/sh
set -eu

printf 'Starting application\n' >&2
# Setup an toàn, có kiểm tra lỗi; không chạy source chưa tin cậy.

exec "$@"
```

Dockerfile tương ứng:

```dockerfile
FROM alpine:3
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["/usr/local/bin/my-server", "--port", "8080"]
```

Trong cấu trúc này:

1. Runtime bắt đầu script (qua interpreter trong shebang).
2. Script thực hiện chuẩn bị.
3. `"$@"` giữ từng tham số thành **một argument riêng**, kể cả có dấu cách.
4. `exec` của shell **thay process shell bằng command đích**, không khởi chạy một child rồi tiếp tục chờ.
5. Nếu command đích chạy lâu, nó trở thành process chính và có vòng đời phù hợp hơn với tín hiệu runtime.

**Đây chỉ là mẫu thiết kế:** image phải thực sự có `my-server`, script phải dùng newline/permission/shebang hợp lệ, và chuẩn bị môi trường không được có side effects không kiểm soát.

### 6.4. `exec "$@"` khác `"$@"`

Trong shell:

```sh
"$@"
```

là **gọi command như một child process** trong nhiều tình huống, shell có thể vẫn tồn tại để nhận trạng thái. Còn:

```sh
exec "$@"
```

yêu cầu shell thay chính nó bằng process đích. Cả hai đều giữ đúng boundaries giữa arguments nếu đã quote đúng, nhưng **vòng đời process** khác.

Không thay `"$@"` bằng `$*` hoặc `eval "$*"`. Phép ghép lại argument thành chuỗi rồi parse lần hai có thể làm vỡ paths chứa khoảng trắng hoặc tạo **shell injection**.

### 6.5. PID 1 còn liên quan orphan và zombie

Trong Linux PID namespace, PID 1 có những hành vi đặc biệt đối với tín hiệu và việc thu gom child processes. Một server hoặc shell wrapper không chờ children có thể để lại **zombie processes** nếu liên tục spawn subprocess.

Tùy hệ, có thể:

- Thiết kế ứng dụng **wait/reap** mọi child mà nó tạo.
- Dùng một init wrapper tối giản như `tini` khi runtime/image hỗ trợ.
- Dùng `docker run --init` trong môi trường hỗ trợ để có init process quản lý signal/reaping theo hợp đồng của runtime.

Nếu dùng init wrapper, **PID 1 là init**, không còn là ứng dụng trực tiếp; init sẽ nhận signal và forward theo hành vi của nó. Vì vậy mục tiêu không phải “mọi container phải để app là PID 1”, mà là **process supervisor đúng**.

### 6.6. `docker stop` và thời hạn dừng

Thông thường `docker stop` yêu cầu tiến trình chính dừng qua tín hiệu được cấu hình (trên Linux thường là `SIGTERM` hoặc `STOPSIGNAL` của image), chờ một khoảng grace period rồi có thể buộc dừng nếu process chưa thoát.

Không tự khẳng định mọi OS, phiên bản Docker và runtime dùng đúng **một khoảng giây cố định**, hoặc Windows container xử lý đúng như Unix signal. Khi vận hành cần đọc cấu hình stop signal/timeout của môi trường đích.

### 6.7. Shell script tạo child nền phải quản lý chính child

Ví dụ entrypoint chạy:

```sh
worker &
main-server
```

nếu không có signal forwarding, `wait` và cleanup, `worker` có thể không được dừng đúng khi container kết thúc. Dùng một supervisor/entrypoint phù hợp khi cần nhiều process, thay vì ghép hai chương trình chạy nền rồi giả định Docker tự quản lý toàn bộ cây.

Một container thường dễ quản lý hơn khi **một service chính** có vòng đời rõ, nhưng đây là mô hình triển khai, không phải quy định rằng container không bao giờ được chứa nhiều process.

## 7. Quy tắc mở rộng biến: Dockerfile shell form, exec form và `ENV`

Xét Dockerfile:

```dockerfile
FROM alpine:3
ENV APP_MODE=production
ENV APP_ROOT=/srv/app
```

Các dòng `ENV` tạo environment cho các bước build/lần chạy liên quan theo ngữ nghĩa Dockerfile. Nhưng cách **đọc biến** khác nhau giữa shell form và exec form.

### 7.1. Shell form: shell xử lý `$APP_MODE`

```dockerfile
CMD echo "mode=$APP_MODE"
```

Khi image dùng Linux shell mặc định, `sh -c` có thể mở rộng `$APP_MODE` trong context của **process shell được chạy trong container**.

Nếu môi trường runtime override `APP_MODE`, shell khi khởi chạy sẽ thấy giá trị runtime đó. Không phải Dockerfile **thay chuỗi CMD thành một literal cố định khi build** theo cách người mới đôi khi tưởng tượng.

### 7.2. Exec form: không có shell expansion tự động

```dockerfile
CMD ["/bin/echo", "mode=$APP_MODE"]
```

Executable `echo` nhận một argument literal `mode=$APP_MODE`. Nếu ứng dụng của bạn tự dùng API environment (ví dụ `getenv("APP_MODE")`), nó có thể đọc giá trị mới, nhưng runtime không tự thay chuỗi `$APP_MODE` bên trong argv.

### 7.3. Muốn expansion và vẫn giữ PID 1 đúng: `exec` trong shell command

```dockerfile
CMD ["/bin/sh", "-c", "exec /usr/local/bin/my-server --mode \"$APP_MODE\""]
```

Shell đọc `APP_MODE` rồi **exec** sang server. Tuy nhiên, nếu cần thêm arguments ở runtime, cách viết shell string cố định có thể khó chuyển chúng đi đúng cách. Một entrypoint script nhận `"$@"` hoặc để server tự đọc env thường dễ kiểm thử hơn.

**Không xây chuỗi shell từ dữ liệu chưa tin cậy** chỉ để mở rộng biến. Nếu biến chứa các ký tự đặc biệt và bạn quote sai, shell có thể thay đổi cách chia arguments; nếu bạn dùng `eval`, rủi ro tăng cao hơn.

### 7.4. Dockerfile instruction khác cũng có xử lý biến riêng

Một số instruction Dockerfile như `WORKDIR`, `COPY`, `ENV` và `ARG` có cơ chế thay biến do **Dockerfile builder** định nghĩa. Điều đó **không chứng minh** JSON exec form tự có shell expansion. Phải biết **instruction nào, giai đoạn nào và ai xử lý chuỗi**.

### 7.5. `ARG` cho build và `ENV` cho runtime không giống nhau

`ARG` liên quan build arguments theo scope/build stage; `ENV` thiết lập environment được mang vào image/runtime theo quy tắc Docker. Không tự coi `ARG SECRET=...` là secret an toàn hoặc tồn tại trong runtime giống `ENV`.

Không đặt credential vào build arg/env vì nghĩ chỉ shell form mới có thể làm lộ nó. Build metadata/history/cache/log có thể ghi lại các giá trị này tùy cơ chế và phiên bản.

## 8. `docker run`: command và arguments khi tạo container

`docker run` tạo container mới từ image. Các từ sau tên image có thể thay default command hoặc trở thành arguments của exec-form ENTRYPOINT. Chúng **không tự tạo shell bên trong container**.

### 8.1. Chạy trực tiếp một executable

```bash
docker run --rm alpine:3 printf '%s\n' hello
```

Với Docker runtime và image đã có, client yêu cầu chạy `printf` với các arguments riêng. Dấu single quote trong ví dụ thuộc **Bash host**, giữ `%s\n` thành một argument.

Image tag `alpine:3` chỉ để minh họa; thực hành có thể cần tải image qua mạng. Với production, dùng image tin cậy, phiên bản/digest phù hợp và quyền runtime rõ.

### 8.2. Pipeline ngoài container và bên trong container

```bash
docker run --rm alpine:3 printf '%s\n' hello | wc -c
```

Trong Bash host, `| wc -c` được **shell trên host** xử lý. `wc` chạy tại máy gọi Docker client, không phải trong container.

Nếu muốn cả hai bước chạy **bên trong** container:

```bash
docker run --rm alpine:3 sh -c 'printf "a\nb\n" | wc -l'
```

Shell host giữ chuỗi `printf ... | wc -l` nguyên vẹn nhờ single quotes; shell `sh` trong container mới diễn giải pipeline. Điều kiện là image có `sh` và `wc`. Image tối giản có thể không có shell.

### 8.3. Phần sau tên image phụ thuộc ENTRYPOINT

Giả sử image A có:

```dockerfile
ENTRYPOINT ["/usr/local/bin/my-server"]
CMD ["--port", "8080"]
```

Khi gọi `docker run --rm image-a --port 9090`, arguments mới thường thay phần CMD mặc định, rồi nối vào sau exec-form ENTRYPOINT.

Ngược lại image B chỉ có:

```dockerfile
CMD ["/usr/local/bin/my-server", "--port", "8080"]
```

Khi gọi `docker run --rm image-b /bin/sh`, runtime thay command mặc định bằng `/bin/sh` nếu image có shell đó. Đây là **cấu trúc giả định**, không yêu cầu có image thực tên `image-a` hay `image-b`.

### 8.4. Override ENTRYPOINT có thể bỏ qua khởi tạo

```bash
docker run --rm --entrypoint /bin/sh image-a -c 'echo diagnostic'
```

Option `--entrypoint` thay executable entrypoint. Nhưng điều đó có thể **bỏ qua setup**, kiểm tra quyền, tạo file config hoặc logic signal của entrypoint gốc; nếu image không có `/bin/sh` lệnh thất bại. Chỉ dùng để chẩn đoán có quyền, không xem là cách né policy của image.

### 8.5. Option Docker thường nằm trước tên image

```bash
# Docker option:
docker run --rm --workdir /tmp alpine:3 pwd

# --workdir sau image là argument cho echo:
docker run --rm alpine:3 echo --workdir /tmp
```

Phân biệt arguments của **Docker client** với arguments của **process trong container**. Một token trông giống option có thể thuộc hai bộ phân tích khác nhau.

## 9. `docker exec`: tạo process bổ sung trong container đang chạy

`docker exec` khác `docker run`: lệnh thứ nhất chạy **một process mới trong container đang hoạt động**, không tạo container mới và không chạy lại image ENTRYPOINT. Process do `docker exec` tạo không trở thành PID 1 của container đang chạy.

### 9.1. Dạng trực tiếp

```bash
docker exec my-container ls -l /app
```

Docker runtime yêu cầu chạy executable `ls` và arguments tương ứng. `my-container` là tên minh họa; phải thay bằng container **đang chạy**, có `ls` và quyền thích hợp.

### 9.2. Chuỗi nhiều từ không phải mảng arguments

```bash
# Sai khi mong Docker tự tách chuỗi này thành echo và hello:
docker exec my-container "echo hello"
```

Bash host sẽ đưa `echo hello` thành **một argument duy nhất**. Docker có thể tìm executable có tên gồm cả khoảng trắng, rồi báo lỗi không tìm thấy.

Đúng khi muốn gọi trực tiếp:

```bash
docker exec my-container echo hello
```

Đúng khi muốn shell syntax:

```bash
docker exec my-container sh -c 'echo hello && pwd'
```

Lệnh sau yêu cầu image có `sh`, và shell trong container xử lý `&&`.

### 9.3. `docker exec` và pipeline host

```bash
docker exec my-container cat /app/log.txt | head -n 5
```

Dấu `|` nằm **bên ngoài** chuỗi argument dành cho Docker, vì vậy `head` chạy trên host trong terminal Bash đó. Việc này có thể hoàn toàn hợp lý khi caller muốn xử lý output cục bộ.

Pipeline bên trong container là:

```bash
docker exec my-container sh -c 'cat /app/log.txt | head -n 5'
```

Hai cách khác nhau về nơi chạy `head`, công cụ cần cài đặt, locale/encoding, byte truyền qua Docker client, mã thoát và cách xử lý tín hiệu.

### 9.4. `-i` và `-t` không chỉ là giao diện đẹp hơn

```bash
docker exec -it my-container sh
```

- `-i` giữ stdin mở.
- `-t` yêu cầu cấp pseudo-TTY khi được hỗ trợ.
- Container phải đang chạy và image phải có shell `sh`.

PTY có thể thay buffering, xử lý newline, hiển thị màu và cách stdout/stderr được kết hợp. **Nếu caller cần dữ liệu máy đọc hoặc phân biệt stdout và stderr, không mặc định dùng `-t`.** Một số pipeline CI không có TTY để cấp.

### 9.5. `docker exec` không tự khởi động login shell

```bash
docker exec my-container printenv DEMO_MODE
```

Nếu image có `printenv`, đây là cách đọc **một biến demo** của process được exec. Nó không có nghĩa Docker đã chạy Bash login, đọc `.bashrc` hoặc mọi file khởi động.

Lệnh `docker exec -e DEMO_MODE=test my-container printenv DEMO_MODE` có thể đặt biến cho **process được exec**, nhưng không ghi lại image config và không sửa environment của PID 1 đã chạy trước đó.

**Không chia sẻ nguyên output của `env`/`printenv` không tham số từ container sản xuất**: chúng có thể chứa tokens và thông tin nhạy cảm.

### 9.6. Lỗi `docker exec` không chứng minh ENTRYPOINT hỏng

Các nguyên nhân thường gặp:

- Executable không tồn tại trong image hoặc thiếu quyền execute.
- Image có script shebang trỏ tới interpreter không tồn tại.
- Container đã dừng, bị pause hoặc runtime không cho exec.
- User, working directory hoặc policy quyền không cho phép.
- Docker daemon/context từ xa mất kết nối.

Cần phân biệt **lỗi tạo process bổ sung** với lỗi container process chính. Một container có thể hoạt động bình thường nhưng không có `sh`, `bash`, `ls` hoặc `ps` để debug.

## 10. Biến và quoting: ai mở rộng giá trị trước?

Sai lầm phổ biến là định dùng `$HOME` **trong container** nhưng lại cho shell host thay nó thành home của laptop.

### 10.1. Double quote trong Bash host có thể mở rộng quá sớm

```bash
docker exec my-container sh -c "printf '%s\n' \"$HOME\""
```

Nếu chạy từ **Bash host**, `$HOME` được mở rộng trước khi Docker nhận arguments. Shell trong container có thể chỉ nhìn thấy chuỗi đã chứa đường dẫn home của **host**.

### 10.2. Single quote trên host giữ biến cho shell trong container

```bash
docker exec my-container sh -c 'printf "%s\n" "$HOME"'
```

Bash/POSIX shell host không mở rộng biến trong single quotes. Shell `sh` **trong container** mới xử lý `"$HOME"`, dựa trên environment của process đó.

Quy tắc quote trên **PowerShell và CMD khác Bash**; không sao chép vô điều kiện một lệnh Bash sang CMD. PowerShell có single-quoted strings nhưng cách native-argument passing còn phụ thuộc phiên bản; CMD không dùng single quote để bảo vệ chuỗi như Bash.

### 10.3. Dữ liệu chưa tin cậy vào `sh -c` qua positional arguments

Đừng nối dữ liệu user thành script:

```bash
# KHÔNG AN TOÀN:
# docker exec my-container sh -c "cat $user_path"
```

Có thể truyền dữ liệu như argument, không tạo cú pháp shell mới:

```bash
docker exec my-container sh -c 'printf "Arg: <%s>\n" "$1"' sh "$user_path"
```

Trong lời gọi `sh -c script sh "$user_path"`:

- Từ `sh` sau script trở thành giá trị `$0` của shell script.
- `$user_path` được quote bởi Bash host và chuyển thành một argument.
- Trong shell container, `"$1"` giữ dữ liệu làm một argument, không tự thực thi phần text như shell code.

Ví dụ chỉ in text, không truy cập file. Nếu ứng dụng đích hỗ trợ argument list trực tiếp, **bỏ lớp shell hoàn toàn** thường là lựa chọn đơn giản hơn.

### 10.4. Ba lớp escaping trong cùng một workflow

1. Shell host phân tích quote và variables.
2. Docker CLI, Compose hoặc Kubernetes phân tích format của chúng.
3. Shell container (nếu có) phân tích script `-c`.

Dấu `\`, `"` hay `$` có ý nghĩa khác nhau ở từng lớp. Khi chẩn đoán, hãy xác định **argv mà client nhận** và **argv/script mà runtime gửi**, không thêm escape ngẫu nhiên cho đến khi lệnh “có vẻ chạy”.

## 11. Docker Compose: `command` string không có nghĩa tự chạy dưới shell

Một tệp Compose thường mô tả service bằng YAML. Trường `command` có thể được viết như **chuỗi** hoặc **danh sách**; trường `entrypoint` cũng có thể được chỉ định. Tuy nhiên, **đừng suy từ chữ “string” rằng Compose sẽ tự bọc mọi câu lệnh qua `/bin/sh -c`**.

### 11.1. Dạng danh sách giúp nhìn rõ arguments

```yaml
services:
  demo:
    image: alpine:3
    command: ["echo", "Hello from Compose"]
```

Với image minh họa có `echo`, command được mô tả bằng hai phần tử: executable và argument chứa khoảng trắng. Không cần shell để in một chuỗi.

**Giới hạn:** nếu image có exec-form ENTRYPOINT, các giá trị command có thể trở thành **arguments của ENTRYPOINT**, chứ không nhất thiết thay executable. Vì thế khi áp vào một image thật, phải biết ENTRYPOINT/CMD mà image đã khai báo.

### 11.2. Đừng giả định string form tự kích hoạt shell operator

```yaml
services:
  demo:
    image: alpine:3
    command: echo alpha && echo beta
```

Trong Compose, `command` dạng scalar không được bảo đảm chạy trong context của Dockerfile `SHELL` theo cách Dockerfile shell-form CMD làm. Không mong `&&` được thực thi như shell operator chỉ vì cả giá trị nằm trên một dòng YAML.

Khi thực sự cần shell, dùng explicit executable:

```yaml
services:
  demo:
    image: alpine:3
    command: ["/bin/sh", "-c", "echo alpha && echo beta"]
```

Đây là danh sách arguments mà **chính bạn** yêu cầu khởi chạy shell `/bin/sh`. Việc thực thi vẫn cần image có shell tương ứng.

### 11.3. Compose interpolation là một bước khác với shell expansion trong container

Ví dụ:

```yaml
services:
  demo:
    image: alpine:3
    command:
      - /bin/sh
      - -c
      - 'printf "inside=%s\n" "$$HOME"'
```

Trong những phiên bản Compose hỗ trợ quy ước `$$`, hai dấu dollar yêu cầu Compose **để lại một dấu dollar literal** cho command sau khi nội suy cấu hình. Shell trong container sau đó mới mở rộng `$HOME`.

Nếu viết `$HOME` một lần trong Compose file, **Compose có thể nội suy bằng môi trường/config project của phía Compose** trước khi container được tạo. Đây là nguyên nhân thường gặp khi người viết muốn dùng biến container nhưng lại nhận giá trị host hoặc chuỗi rỗng.

Quy tắc `$$` thuộc **Compose**, không phải syntax chung của mọi YAML hoặc Dockerfile. Khi chạy qua một shell host khác, việc quote command line vẫn tuân theo shell host.

### 11.4. `entrypoint` và `command` của Compose tương tác với image

Ví dụ:

```yaml
services:
  demo:
    image: alpine:3
    entrypoint: ["/bin/sh", "-c"]
    command: ['printf "Hello from container\n"']
```

Khi kết hợp, chuỗi `printf ...` đóng vai trò script argument cho shell. Nếu bạn thay `entrypoint` bằng executable không phải shell, chuỗi ấy không còn tự được phân tích như shell code.

**Cẩn thận khi override:** Compose có ngữ nghĩa riêng cho `null`, chuỗi rỗng/danh sách rỗng và giá trị được khai báo ở image; một cấu hình có thể dùng mặc định của image, một cấu hình khác có thể vô hiệu hóa mặc định. Đừng tự suy rằng “bỏ command” và “command: []” luôn giống nhau. Kiểm tra schema/tài liệu phiên bản Compose bạn dùng.

### 11.5. `env_file`, `environment` và shell form là ba vấn đề

Trong Compose:

- `env_file`/`environment` có thể xác định environment truyền cho **process trong container** theo quy tắc của Compose.
- File `.env` dùng cho **Compose interpolation** không tự đồng nghĩa toàn bộ biến của file được truyền vào container.
- Shell form hay exec form quyết định **có process shell phân tích command** hay không.

Nếu container nhận `APP_MODE=ci` qua Compose, một exec-form ứng dụng vẫn có thể đọc biến ấy từ API environment; nó không cần shell mở rộng `$APP_MODE` trừ khi bạn muốn tạo một argument bằng text.

### 11.6. Cách quan sát trước khi chạy

Khi dùng Compose, công cụ như `docker compose config` có thể giúp xem **cấu hình đã được nội suy và hợp nhất** theo phiên bản hỗ trợ, trước khi tạo container.

Tuy nhiên, output có thể chứa URLs, environment hoặc thông tin nhạy cảm. **Không dán nguyên bản cấu hình đã render vào kênh công khai**; che giá trị quan trọng. Cấu hình đã render cũng **không chứng minh process chạy đúng** nếu image không có executable hoặc CMD/ENTRYPOINT còn tương tác theo cách khác.

## 12. Kubernetes: `command`/`args` không phải shell-form Dockerfile

Trong Pod spec, trường `containers[].command` và `containers[].args` dùng **danh sách chuỗi**:

- `command` nhìn chung tương ứng việc **override ENTRYPOINT** của image.
- `args` nhìn chung tương ứng việc **override CMD** của image.

Container runtime không mặc định thêm một shell để hiểu `|`, `&&` hoặc `>` trong chuỗi argument.

### 12.1. Gọi executable trực tiếp trong Pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-direct
spec:
  restartPolicy: Never
  containers:
    - name: demo
      image: alpine:3
      command: ["/bin/echo"]
      args: ["hello", "from Kubernetes"]
```

Trong một cluster có quyền tạo Pod, cấu hình trên nhằm chạy `/bin/echo` với hai arguments. `restartPolicy: Never` chỉ nói về policy của Pod; **không biến lệnh thành một shell command**.

Đây là ví dụ định dạng, không phải yêu cầu tạo Pod thật trong một cluster production. Hãy dùng namespace test/giới hạn quyền nếu thực hành.

### 12.2. Khi cần shell trong Pod, khai báo rõ

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-shell
spec:
  restartPolicy: Never
  containers:
    - name: demo
      image: alpine:3
      command: ["/bin/sh", "-c"]
      args:
        - 'echo begin; printf "host=%s\n" "$HOSTNAME"'
```

Ở đây process được yêu cầu chạy là `/bin/sh`. Shell diễn giải dấu `;` và `$HOSTNAME` **bên trong container**, nếu shell và biến tồn tại.

Nếu dùng image không có `/bin/sh`, Pod sẽ không chạy được command này. Không nên thêm shell vào image production chỉ để khắc phục một câu lệnh debug không phù hợp.

### 12.3. Kubernetes có cơ chế thay biến riêng cho command/args

Kubernetes hỗ trợ một dạng tham chiếu biến trong container `command`/`args`, thường là cú pháp `$(VAR_NAME)` theo environment được xác định cho container.

Ví dụ minh họa:

```yaml
containers:
  - name: demo
    image: alpine:3
    env:
      - name: DEMO_VALUE
        value: "hello"
    command: ["/bin/echo"]
    args: ["value=$(DEMO_VALUE)"]
```

Cơ chế thay thế này thuộc **Kubernetes khi chuẩn bị arguments**, không phải shell expansion của `$VAR`. Nếu biến không được định nghĩa hoặc cách escaping không khớp, kết quả có thể giữ literal hoặc thay theo quy tắc Kubernetes; **không suy từ POSIX shell**.

Đối với ứng dụng có thể tự đọc environment, thường rõ hơn khi để executable nhận `DEMO_VALUE` trực tiếp từ process environment thay vì lắp dựng command string.

### 12.4. Thay command mà giữ args có thể không tương thích

Nếu image có CMD arguments phù hợp với entrypoint cũ, việc override chỉ `command` có thể khiến arguments mặc định không còn phù hợp với executable mới. Ngược lại, override chỉ `args` có thể thay đổi hành vi của image entrypoint.

**Kiểm tra cả cặp `command`/`args` cùng cấu hình image**, không chỉ xem riêng một trường YAML.

### 12.5. `kubectl exec` cũng không tự thêm shell

```bash
kubectl exec demo-pod -- ls -l /app
```

Lệnh này yêu cầu chạy `ls` với các arguments bên trong container được chọn; dấu `--` phân cách tùy chọn của `kubectl` với command/arguments cho process được exec.

Nếu muốn shell operator:

```bash
kubectl exec demo-pod -- sh -c 'echo ready && pwd'
```

Image cần có `sh`. Ở Pod nhiều container, cần chọn đúng container bằng option phù hợp; không đoán lệnh luôn chạy trong container mình nghĩ.

### 12.6. `kubectl exec -it` có cùng nhóm caveat TTY

Một phiên `kubectl exec -it ... -- sh` yêu cầu stdin/TTY để tương tác. Khi tự động hóa và cần stdout/stderr tách biệt, thường tránh `-t` nếu không thực sự cần. TTY và shell tương tác có thể làm output thêm màu, prompt hoặc newline không mong muốn.

### 12.7. Kubernetes Pod termination khác với lệnh `kubectl exec`

Khi Pod/container bị dừng theo lifecycle của Kubernetes, runtime quản lý container process chính và grace period theo cấu hình. Một process được tạo qua `kubectl exec` là **bổ sung**, không thay container ENTRYPOINT. Đừng dùng việc `kubectl exec` kết thúc với mã 0 để kết luận application process chính khỏe mạnh; cần dùng readiness/liveness/status/logs phù hợp.

## 13. Linux container và Windows container có shell mặc định khác nhau

Không phải container nào cũng dùng `/bin/sh`. Shell mặc định của Dockerfile shell form phụ thuộc **nền tảng của image** và có thể được thay đổi bằng instruction `SHELL`.

### 13.1. Linux shell mặc định và Bash

Trong Dockerfile cho Linux, mặc định shell form thường sử dụng `/bin/sh -c`. **Không tự coi `/bin/sh` là Bash**:

- `sh` trên Alpine thường là một shell do BusyBox cung cấp.
- `/bin/sh` trên Ubuntu/Debian có thể là `dash`.
- Một số image tùy chỉnh dùng shell khác hoặc không có shell.

Ví dụ Bash-specific:

```bash
[[ -n "$NAME" ]] && echo set
```

không bảo đảm chạy trên `/bin/sh` của mọi Linux image. Với scripts cần di động, dùng cú pháp POSIX `[ -n "$NAME" ]` nếu phù hợp; khi thực sự cần Bash, image phải có Bash và bạn phải **khởi chạy Bash tường minh**.

### 13.2. `SHELL` đổi cách diễn giải các shell-form instructions

```dockerfile
FROM alpine:3
SHELL ["/bin/sh", "-c"]
RUN echo "Executed by configured shell"
```

Trong một image Linux đã cài Bash, có thể chọn:

```dockerfile
# Only if /bin/bash exists in the chosen image:
SHELL ["/bin/bash", "-c"]
RUN echo "This uses Bash"
```

Instruction `SHELL` ảnh hưởng **shell form của các instruction liên quan như RUN, CMD và ENTRYPOINT** theo Dockerfile frontend được hỗ trợ. Nó **không biến exec form thành shell form**:

```dockerfile
SHELL ["/bin/bash", "-c"]
RUN ["/bin/echo", "$HOME"]
```

Trong `RUN` exec form, `$HOME` vẫn là một argument literal của `echo` nếu không có cơ chế khác của executable xử lý nó.

### 13.3. Windows Dockerfile thường sử dụng CMD

Với Windows container, shell mặc định của Dockerfile shell form thường là `cmd /S /C` theo ngữ nghĩa Docker, không phải `/bin/sh -c`. Các biến kiểu `%PATH%` và toán tử/quote theo CMD **khác cú pháp Bash**.

Ví dụ **chỉ cho Windows container**:

```dockerfile
# Windows base image required; generic syntax illustration.
RUN echo Hello from CMD
```

Lệnh trên không có nghĩa nó chạy được trong Linux image; môi trường base image và daemon phải hỗ trợ Windows container tương ứng.

### 13.4. Windows `SHELL` có thể chọn PowerShell

```dockerfile
# Windows container, with PowerShell available:
SHELL ["powershell", "-NoProfile", "-Command"]
RUN Write-Output 'Hello from PowerShell'
```

Sau khi cấu hình, shell-form RUN dùng PowerShell theo danh sách này trong môi trường hỗ trợ. Nếu image không cài PowerShell hoặc tên executable không tìm được, lệnh build sẽ thất bại.

**PowerShell syntax** như `$env:PATH`, `;`, `|` và quoting khác CMD, Bash. Không đưa `bash -c '...'` vào Windows image rồi giả định có Bash.

### 13.5. Windows paths trong JSON exec form

Trong Dockerfile JSON array, backslash của Windows path cần escape theo JSON:

```dockerfile
# Example for Windows image with corresponding executable:
ENTRYPOINT ["C:\\Program Files\\Example\\service.exe", "--config", "C:\\app\\config.json"]
```

Đường dẫn trong command/arguments phải tồn tại **bên trong Windows container**, không phải ở máy Linux host hoặc ổ C: của máy điều khiển từ xa.

Đừng nhầm `C:\app` ở host Windows với `C:\app` của container; filesystem isolation khiến chúng là hai ngữ cảnh khác nhau, trừ khi bạn mount volume phù hợp.

### 13.6. Windows signal không phải POSIX signal

Windows container không có cùng mô hình `SIGTERM`/`SIGKILL`, shell trap và signal handling như Linux container. CMD/PowerShell và Windows service có cách kiểm soát tiến trình/dừng riêng.

Không mang nguyên script `trap 'exit 143' TERM` của Bash vào một Windows container rồi coi là cơ chế shutdown. Cần xem runtime/OS, application host và API được hỗ trợ.

## 14. Image không có shell: không thể `sh -c` nếu thiếu executable

Một số image tối giản hoặc image **distroless** chỉ chứa ứng dụng cùng những thư viện runtime cần thiết, không cài `/bin/sh`, `bash` hoặc các tiện ích `ls`/`cat`/`ps`.

### 14.1. Lỗi phổ biến

```bash
docker exec production-container sh
```

có thể thất bại **không phải vì container bị hỏng** mà vì `sh` không tồn tại. Tương tự, một image xây từ `scratch` không mặc nhiên có `/bin/sh` để thực thi Dockerfile shell-form commands.

### 14.2. Exec form là lựa chọn tự nhiên cho image tối giản

Ví dụ cấu trúc:

```dockerfile
FROM scratch
COPY my-static-app /my-static-app
ENTRYPOINT ["/my-static-app"]
```

Đây là minh họa: `my-static-app` phải là binary **phù hợp architecture/OS**, đủ thư viện hoặc được liên kết tĩnh theo yêu cầu, có quyền execute và không phụ thuộc một interpreter không có trong image.

Không thể chạy thành công nếu `my-static-app` chỉ là shell script có shebang `#!/bin/sh` trong khi `/bin/sh` không tồn tại.

### 14.3. “Shell không có” là tính chất thiết kế, không nhất thiết lỗi

Giảm số executable trong image có thể giảm bề mặt tấn công và kích thước. Nhưng không có shell cũng khiến các thói quen debug bằng `docker exec -it ... sh` không áp dụng được.

Thay vào đó, có thể:

- Xem **stdout/stderr** của process chính bằng cơ chế logs phù hợp.
- Dùng endpoint diagnostics/health được ứng dụng hỗ trợ.
- Quan sát thông tin container/pod từ runtime/orchestrator.
- Trong môi trường có quyền, dùng công cụ debug tách biệt hoặc ephemeral debug container được chính sách cho phép.
- Tái hiện vấn đề trong image debug riêng, thay vì sửa image production đang chạy.

**Không cài shell hoặc tool network vào production image chỉ để cứu một lần `docker exec`** khi có cách chẩn đoán ít thay đổi hơn.

### 14.4. Executable trực tiếp cần đúng interpreter và loader

Một file tồn tại nhưng báo `not found` có thể do:

- Shebang trỏ tới `/usr/bin/env bash` nhưng `env`/`bash` không có.
- Dynamic linker/libc được binary yêu cầu không tồn tại.
- ELF/PE không phù hợp OS hoặc CPU architecture.
- File có CRLF ở shebang làm interpreter path chứa ký tự carriage return.
- File thiếu execute permission.

Đừng chỉ kiểm tra `ls file` rồi suy rằng runtime chắc chắn có thể exec nó.

## 15. Máy chủ container từ xa: lệnh chạy ở đâu?

Docker CLI có thể kết nối tới **daemon trên máy khác** qua Docker context/transport. Kubernetes `kubectl` cũng có thể điều khiển **cluster từ xa**. Khi đó:

- Shell nơi bạn gõ `docker` có thể nằm trên laptop.
- Docker client có thể liên hệ daemon trên server khác.
- Container process chạy trong OS/namespace của host container.
- Shell được gọi qua `sh -c` chạy **trong container**, nếu tồn tại.
- Pipe nằm ngoài lệnh Docker có thể được xử lý **trên laptop**.

### 15.1. Một ví dụ ba địa điểm

```mermaid
flowchart LR
    A["Laptop: Bash/PowerShell"] -->|"docker CLI/API"| B["Docker daemon trên server"]
    B -->|"container runtime"| C["Container: /usr/local/bin/app"]
    C -->|"stdout/stderr"| B
    B -->|"API stream"| A
    A -->|"pipe host"| D["Tool xử lý output trên laptop"]
```

Khi người dùng gõ:

```bash
docker exec my-container cat /data/report.txt | grep ERROR
```

trên laptop Bash, `grep` thường chạy trên **laptop**, còn `cat` trong container chạy ở server. Đường dẫn `/data/report.txt` là **đường dẫn trong container**, không phải file của laptop.

### 15.2. Docker context có thể làm đổi đích của cùng một lệnh

Docker CLI có khả năng chọn context:

```bash
docker context show
```

Lệnh đọc context đang chọn có thể hữu ích để tránh chạy một thao tác lên daemon không mong muốn. **Đừng tự chạy `docker run`, `docker rm` hoặc `docker exec` trên context chưa xác minh**, nhất là khi nó trỏ đến production.

Đường dẫn mount, volumes, secrets và quyền trên daemon từ xa phải được hiểu theo **host/container đích**, không tự coi là đường dẫn máy chạy CLI. Các cơ chế Docker CLI có thể chuyển nội dung từ client trong một số lệnh cụ thể, nhưng **không suy từ đó rằng mọi path luôn được tự upload**.

### 15.3. Docker socket/API là quyền mạnh

Quyền điều khiển Docker daemon thường có thể cho phép tác động đáng kể tới host/container. Dù một câu lệnh chỉ mang tên `exec`, nó có thể thực thi chương trình trong container với quyền được cấp, đọc secrets hoặc thay dữ liệu.

Không tự động hóa một command `docker exec ... sh -c "$untrusted_input"` từ request người dùng chưa xác thực. Phải có quyền truy cập, allowlist hành động, cô lập và audit phù hợp.

### 15.4. Kết nối bị ngắt khác process trong container kết thúc

Nếu kết nối SSH/API giữa laptop và daemon bị đứt, **không mặc định process trong container đã chết**. Tùy loại session/TTY/attach/exec và policy runtime, process có thể tiếp tục chạy hoặc bị ảnh hưởng.

Với tác vụ cần kết quả đáng tin:

- Gắn một job/operation ID bên trong hệ thống điều phối.
- Có cách quan sát status độc lập sau khi client reconnect.
- Phân biệt lỗi mạng khỏi exit code của executable.
- Không retry tác vụ có side effects mù quáng vì client mất kết nối.

### 15.5. Log từ xa và exit code là hai nguồn thông tin

Một container có thể đã ghi stdout vào log driver nhưng application trả nonzero. Ngược lại, một `docker exec` process có thể trả 0 nhưng container process chính đang unhealthy.

Kiểm tra **process nào**, **container nào**, **lần gọi nào**, **stream nào** và **trạng thái kết thúc của chính đối tượng cần đánh giá**. Không dùng text log thay thế hoàn toàn cho exit status hoặc health signal.

## 16. Bảo mật: chuỗi shell là mã, argv trực tiếp là dữ liệu có cấu trúc

Một shell command string là **mã được một trình thông dịch thực thi**. Một argument string là **dữ liệu gửi tới executable**. Khi bạn tạo một script `-c` bằng cách nối input chưa tin cậy, bạn đã chuyển dữ liệu sang **vị trí có quyền tạo cú pháp**.

### 16.1. Ví dụ shell injection từ đường dẫn

Mẫu nên tránh:

```python
# KHÔNG CHẠY: user_path có thể chứa ký tự điều khiển shell.
# command = "cat " + user_path
# subprocess.run(["docker", "exec", "demo", "sh", "-c", command])
```

Đầu vào có dấu `;`, `&&`, `$()` hay quote có thể làm câu lệnh shell khác với ý định ban đầu. Để an toàn, nếu chỉ cần một executable:

```python
import subprocess

# Programmatic example; requires a trusted running container.
subprocess.run(
    ["docker", "exec", "demo", "cat", "--", user_path],
    shell=False,
    check=True,
)
```

Chương trình `cat` trong container nhận một **argument path riêng**, thay vì path được nối vào shell code. Mẫu dùng `--` theo quy tắc option parsing của executable nếu nó hỗ trợ; cần kiểm tra từng chương trình, không phải mọi CLI đều hiểu `--`.

**Ranh giới còn lại:** Docker client phải tin cậy, container phải là đúng đích, path có thể không được phép đọc, và người dùng không nên được quyền tự chọn bất kỳ executable nào khi API được triển khai như một dịch vụ.

### 16.2. `sh -c` hợp lệ khi code cố định, data truyền riêng

Nếu tác vụ cần điều kiện/pipeline, có thể dùng script **định nghĩa sẵn** và truyền dữ liệu qua positional parameters:

```bash
docker exec demo sh -c '
    if [ -f "$1" ]; then
        printf "exists: %s\n" "$1"
    else
        printf "missing: %s\n" "$1" >&2
        exit 2
    fi
' sh "$container_path"
```

Giả định host chạy Bash và `container_path` là path **bên trong container**. Shell code không nhận input chưa tin cậy như cú pháp; dữ liệu nằm ở `"$1"`. Dù vậy, chính **quyền đọc file** và chính sách path của ứng dụng vẫn phải được kiểm soát.

### 16.3. Không dùng `eval` như cách “giải quyết mọi escaping”

Trong shell, `eval` yêu cầu shell **phân tích thêm một lần** nội dung như mã. Nếu chuỗi chứa input người dùng, các ký tự tưởng đã quote có thể được diễn giải lần nữa.

Không thay `exec "$@"` bằng:

```sh
# KHÔNG DÙNG với dữ liệu chưa tin cậy:
# eval "$*"
```

Nếu cần chạy nhiều bước, viết **script cố định đã review** rồi truyền arguments và environment rõ, không tái tạo shell code từ string.

### 16.4. Exec form không tự vô hiệu hóa option injection

Giả sử application cho phép người dùng chọn tên file và gọi:

```text
["my-tool", "--input", "-delete-all"]
```

Không có shell injection, nhưng executable có thể **diễn giải string bắt đầu bằng dấu - như option** tùy parser của nó. Cần biết cách tool phân biệt option và data, dùng `--` hoặc cú pháp `--input=<value>` nếu được hỗ trợ, và validate miền giá trị.

### 16.5. Secrets trong command line hoặc environment

Việc viết:

```bash
docker run --rm -e API_TOKEN=secret-value my-image
```

trong ví dụ thật có thể làm lộ credential qua **shell history, process listing, Docker/container metadata, log hoặc quyền truy cập quản trị** tùy môi trường. Không có đảm bảo rằng “dùng `-e` là an toàn vì không thấy token trong CMD”.

Trong production, dùng secret manager, secret mount, credential helper hoặc cơ chế runtime/orchestrator được chính sách hỗ trợ. Cũng không ghi secrets vào Dockerfile `ENV`/`ARG` hoặc lệnh `RUN` trừ khi cơ chế bảo vệ phù hợp.

### 16.6. Đường dẫn mount host và path container

Một command trong container dùng `/data/input.txt` chưa có nghĩa nó có thể đọc `/home/user/data/input.txt` trên laptop. Đường dẫn phải nằm trong filesystem container hoặc được mount hợp lệ qua runtime; mount host phải được cấp quyền và kiểm soát.

Không tự cho container mount toàn bộ filesystem host để giải quyết một lỗi `file not found`. Mỗi mount là một quyết định về **phạm vi truy cập dữ liệu**.

### 16.7. Docker daemon và cluster credentials

Cho người dùng không tin cậy tự chỉ định container, command hoặc shell string trong một API có quyền Docker/Kubernetes là một **bề mặt thực thi mã** nghiêm trọng. Cần:

- Xác thực/ủy quyền theo action, namespace và resource.
- Allowlist executable hoặc operations được phép.
- Giới hạn quyền và tài nguyên của process/container.
- Audit thông tin không chứa secrets.
- Timeout, output quota và cleanup cho process được exec.
- Tách hạ tầng production khỏi môi trường test.

Không coi việc đưa lệnh vào exec form là **đủ** để mở một endpoint chạy command tùy ý một cách an toàn.

## 17. Kết quả chạy: stdin/stdout/stderr, mã thoát và signals

Một command chạy qua shell có thể tạo **nhiều process** và có mã thoát tổng hợp khác command chạy trực tiếp. Khi tự động hóa, caller cần hiểu process nào thực sự được quan sát.

### 17.1. Shell operator làm thay ý nghĩa status

Ví dụ:

```sh
false; true
```

Với shell POSIX thông dụng, status cuối cùng của chuỗi lệnh này phản ánh **true**, dù lệnh `false` trước đó thất bại.

Với:

```sh
false && true
```

lệnh thứ hai không chạy; status thường phản ánh thất bại của `false`. Điều này không phải Docker-specific mà là **ngữ nghĩa shell**. Nếu bạn dùng Dockerfile shell form hoặc `sh -c`, caller nhìn status của **shell invocation** theo các quy tắc ấy.

### 17.2. Pipeline có thể che lỗi producer

```sh
producer | consumer
```

Trong nhiều POSIX shell, exit status pipeline mặc định chủ yếu phản ánh **command cuối**; nếu consumer trả 0 còn producer lỗi, caller có thể thấy 0. Một số shell (như Bash) hỗ trợ `pipefail` để thay quy tắc, nhưng **POSIX sh không bảo đảm có `pipefail`**.

Exec form tránh **shell pipeline ngầm**; nếu cần pipeline, có thể dùng một shell với error contract rõ hoặc tạo hai process và nối pipe bằng API, thu mã thoát từng process.

### 17.3. `docker exec` status khác status của PID 1

Nếu `docker exec demo ls /app` trả 0, điều đó chỉ cho biết **process `ls` mà bạn vừa exec** kết thúc theo hợp đồng của nó. Nó không chứng minh server PID 1 khỏe mạnh.

Ngược lại, nếu `docker exec demo sh` báo không tìm thấy shell, container application vẫn có thể chạy bình thường. Cần dùng health/readiness/status/logs của **đối tượng thật sự cần đánh giá**.

### 17.4. Exit status của Docker client có thể chứa lỗi hạ tầng

Lệnh Docker có thể thất bại vì **Docker daemon không kết nối được, image không tìm thấy, không có quyền hoặc container chưa chạy** trước khi executable đích kịp khởi động.

Không gán mọi nonzero từ Docker CLI cho **exit code của ứng dụng trong container**. Cần phân loại ít nhất:

```text
client_or_runtime_error
container_process_started_and_exited_nonzero
container_process_exited_zero
client_disconnected_or_timed_out
```

Với một số API, trạng thái tiến trình và lỗi transport có thể được trả riêng; nếu chỉ dùng Docker CLI, cần đọc hợp đồng cụ thể và nội dung chẩn đoán chứ không tự đoán từ con số chung.

### 17.5. TTY có thể làm stdout/stderr khó phân biệt

Một command có thể ghi dữ liệu JSON ra stdout và cảnh báo ra stderr. Với pipe thông thường, công cụ điều phối có thể thu riêng hai luồng. Khi cấp pseudo-TTY, output có thể được trình bày thành **một luồng kiểu terminal**, kèm màu/prompt/newline.

Trong CI, log parser và JSON consumer, nên **tránh `-t` khi không cần tương tác**, rồi xử lý output và mã thoát theo hợp đồng. Không suy rằng chỉ vì text xuất hiện trên cùng một terminal thì hai file descriptor của process là một.

### 17.6. Stop signal khác cancel session `exec`

`docker stop` thường tác động tới **container process chính** và vòng đời container. `docker exec` tạo một process bổ sung; việc ngắt terminal đang attach tới lệnh exec có thể chỉ tác động tới session/lời gọi đó theo cơ chế runtime/TTY.

Không trộn “dừng container”, “hủy lệnh exec”, “đóng kết nối mạng” và “kill process chính” thành một hành động duy nhất. Nếu job có side effects, phải thiết kế cách xác minh trạng thái sau khi kết nối bị ngắt.

## 18. Chọn đúng hình thức: bảng quyết định theo nhu cầu

| Nhu cầu | Hình thức nên cân nhắc | Vì sao |
| --- | --- | --- |
| Chạy server chính, nhận signal rõ | Exec-form `ENTRYPOINT` | Không thêm shell wrapper ngầm |
| Chạy một CLI với argument có khoảng trắng | Exec form/argument list | Rõ ranh giới arguments |
| Build chạy nhiều lệnh với `&&` | Shell-form `RUN` hoặc explicit shell | Cần shell operators |
| Build chỉ chạy một executable | Exec-form `RUN` | Không cần shell parsing |
| Chuẩn bị rồi chạy ứng dụng | Entry-point script + `exec "$@"` | Setup trước, thay shell bằng process chính |
| Mở rộng `$VAR` bằng shell | `sh -c` có quote đúng | Shell chủ động xử lý |
| Ứng dụng tự biết đọc env | Exec form trực tiếp | Không cần thêm shell |
| Pipeline xử lý trong container | Explicit `sh -c` | Cần cú pháp pipeline |
| Pipeline xử lý trên host | Pipe bên ngoài `docker exec/run` | Tool consumer chạy tại host |
| Compose dùng command + operators | `command: ["/bin/sh","-c", "..."]` | Compose không tự bảo đảm shell parsing |
| Kubernetes dùng operators | `command: ["/bin/sh","-c"]`, `args: ["..."]` | API khai báo rõ shell |
| Container distroless không có shell | Gọi executable trực tiếp | `/bin/sh` có thể không tồn tại |
| Windows container PowerShell syntax | Chọn PowerShell rõ hoặc `SHELL` | Không áp cú pháp POSIX vào CMD |
| Debug production | Logs/health/diagnostics; exec chỉ khi được phép | Tránh đổi entrypoint và rò rỉ secrets |
| Dữ liệu từ người dùng | Argument list + validation | Giảm shell injection, vẫn kiểm tra options/paths |

**Câu hỏi quyết định quan trọng:** *Tôi cần shell để diễn giải cú pháp, hay chỉ cần khởi chạy một executable cùng arguments?* Nếu chỉ cần cách thứ hai, **đừng thêm shell để “cho chắc”**.

## 19. Chẩn đoán khi command trong container “không chạy”

Không nên sửa ngay Dockerfile hoặc đổi sang `/bin/sh -c` mỗi khi thấy exit code khác 0. Trước hết phân biệt **giai đoạn**, **đích**, **cách truyền argument** và **nguồn lỗi**.

### 19.1. Bảng triệu chứng và cách kiểm tra

| Triệu chứng | Nguyên nhân khả dĩ | Cách phân tích |
| --- | --- | --- |
| `exec: "sh": executable file not found` | Image không chứa shell hoặc PATH không tìm thấy | Xem image, đường dẫn executable, không tự cài shell trên production |
| `exec: "echo hello": not found` | Truyền một string nhiều từ như executable | Tách executable và arguments, hoặc gọi shell rõ |
| `&&` xuất hiện nguyên văn | Exec form không có shell parsing | Dùng explicit shell nếu thật sự cần operators |
| `$HOME` được in nguyên văn | Exec form truyền literal argument | Để app đọc env hoặc dùng shell expansion có chủ đích |
| `$HOME` ra đường dẫn laptop | Shell host đã mở rộng quá sớm | Kiểm tra quoting host, Compose interpolation |
| Container đọc sai config path | Working directory/volume/path trong container khác host | Kiểm tra `WORKDIR`, mount và quyền |
| `/bin/sh` chạy nhưng `[[ ... ]]` lỗi | Script dùng Bash-specific syntax trên sh | Viết POSIX sh hoặc cài/chọn Bash đúng |
| `/bin/bash: not found` | Image chỉ có `/bin/sh` | Xác minh binary, không giả định Bash có sẵn |
| Lệnh `RUN` thành công, container không chạy app | RUN là build-time | Kiểm tra CMD/ENTRYPOINT/runtime override |
| `CMD` bị “bỏ qua” | Runtime/Compose/Kubernetes override | Xem image config và cấu hình triển khai |
| `docker run image --flag` thành unknown command | Image không có ENTRYPOINT hoặc CMD bị thay | Xác minh cặp ENTRYPOINT/CMD |
| Signal dừng không tới server | Shell PID 1 chưa exec/forward | Exec form ENTRYPOINT, wrapper `exec` hoặc supervisor |
| Container bị kill sau thời gian dừng | Process không thoát trong grace period | Kiểm tra signal handling, timeout, child cleanup |
| Shell form pipeline trả code 0 dù producer lỗi | Status của command cuối | Dùng error contract hoặc kiểm tra từng thành phần |
| `docker exec` báo container not running | Container đã dừng | Xem lifecycle/status trước khi exec |
| Pod `command` list chứa ký hiệu pipeline nhưng không tạo pipeline | K8s gọi executable trực tiếp | Explicit `sh -c` khi cần |
| Compose `command` string chứa `&&` nhưng không chạy chuỗi | Compose không tự áp Dockerfile SHELL như tưởng | Dùng array và shell rõ |
| Compose nhận `$VAR` sai | Interpolation xảy ra ở phía Compose | Dùng escaping `$$` theo Compose khi muốn container expansion |
| Script báo `bad interpreter` | Shebang sai, CRLF, interpreter thiếu | Kiểm tra encoding/line endings/path và quyền |
| `exec format error` | Sai kiến trúc/OS/format binary | Kiểm tra image platform và executable |
| Windows command dùng `$VAR` nhưng không thay | Đang chạy CMD chứ không phải POSIX shell | Xác định SHELL/command interpreter thực |
| Stdout xuất hiện mã escape hoặc CRLF bất thường | TTY/console mode tác động output | Tránh `-t` cho dữ liệu máy đọc |
| Docker CLI timeout nhưng app vẫn ghi | Lỗi mạng/session không đồng nghĩa child dừng | Query job/status độc lập, idempotency khi retry |

### 19.2. Quy trình điều tra theo thứ tự

1. **Xác định môi trường đích:** container/image/Pod nào, runtime trên host nào, context/namespace nào?
2. **Xác định giai đoạn:** lỗi lúc build `RUN`, startup `ENTRYPOINT/CMD` hay lệnh bổ sung `exec`?
3. **Xem executable cụ thể:** có tồn tại, đúng architecture, quyền execute, interpreter/loader hợp lệ không?
4. **Xác định có shell không:** là shell form, explicit `sh -c` hay direct argv?
5. **Ghi lại argument boundaries:** phần tử executable và mỗi argument riêng, không chỉ chép lại một chuỗi hiển thị.
6. **Xem nguồn expansion:** host shell, Compose, Kubernetes hay shell trong container?
7. **Kiểm tra cwd/env/user/mount:** file config và quyền có đúng context container?
8. **Phân biệt stderr/exit/transport error:** lỗi của command nào và ở đâu?
9. **Thử tối thiểu an toàn:** một executable không có side effects, trong environment test.
10. **Sửa đúng một tầng**, xác minh lại và ghi nhận kết quả.

Không nhảy thẳng đến `--privileged`, root user, mount toàn host hoặc tắt bảo mật chỉ vì lệnh báo không tìm thấy file.

### 19.3. Quan sát cấu hình image có chọn lọc

Nếu image đã có sẵn cục bộ và bạn có quyền đọc metadata:

```bash
docker image inspect --format '{{json .Config.Entrypoint}}' my-image
docker image inspect --format '{{json .Config.Cmd}}' my-image
```

Đây là ví dụ cho Docker CLI hỗ trợ Go template và image `my-image` đã được tải/build. Nó giúp xem **cấu hình entrypoint/CMD của image**, nhưng không chứng minh runtime cuối cùng không override chúng.

Không dump toàn bộ `docker image inspect` hoặc `docker inspect` ra kênh công khai; metadata có thể chứa environment, mount paths và dữ liệu nhạy cảm.

### 19.4. Xem command thực tế của container không đồng nghĩa thấy mọi wrapper

Một runtime có thể lưu cấu hình entrypoint/CMD của container; một entrypoint script sau đó lại gọi `exec` sang process khác. Thông tin cấu hình và **process thực tế đang chạy** có thể khác.

Khi cần chẩn đoán signal, hãy quan sát PID 1/process tree bằng phương pháp được image/host cho phép. Một image không có `ps` không có nghĩa bạn được phép cài tool tùy ý; có thể dùng công cụ runtime/host đã được quản trị cấp quyền.

### 19.5. Một lỗi “permission denied” có nhiều nguyên nhân

Cùng một thông báo có thể do:

- File chưa được đánh dấu executable.
- Container user không có quyền đọc file/script/working directory.
- Volume mount có chính sách hoặc nhãn bảo mật cần xử lý.
- Runtime security profile/capability hạn chế thao tác.
- Interpreter được gọi không có quyền hoặc không tồn tại.

Không tự chạy container với user root để “thử cho nhanh” trên production; trước tiên xác minh nguyên nhân và quyền tối thiểu cần cấp.

### 19.6. Thu thập bằng chứng mà không lộ bí mật

Một báo cáo hữu ích có thể ghi:

```yaml
# Mẫu giả lập, không phải kết quả hệ thống thật
container_platform: linux
launcher: docker-cli
context_checked: true
image_entrypoint: ["/usr/local/bin/app"]
image_cmd: ["--port", "8080"]
runtime_override: false
invocation_mode: exec-form
shell_inside_container: not-required
observed_error: "argument rejected"
secrets_redacted: true
```

Chỉ ghi giá trị **đã kiểm chứng**. Nếu không thể xác minh có shell hay argument string đã qua các tầng như thế nào, ghi rõ `unknown` thay vì điền một suy đoán như sự thật.

## 20. Phòng thực hành an toàn trên image demo

Những ví dụ sau **không phải lệnh để tự động chạy trên server thật**. Nếu Docker CLI/daemon đã được cài, đã được phép sử dụng và có image tin cậy, có thể thử trong môi trường phát triển. Một số lệnh có thể kéo image từ mạng khi chưa cache; không chạy chúng qua Docker context production. Với Compose/Kubernetes, chủ yếu dùng để **đọc và phân tích YAML**; không cần triển khai cluster.

### 20.1. Thí nghiệm A — Docker trực tiếp và có shell

```bash
docker run --rm alpine:3 echo hello
docker run --rm alpine:3 sh -c 'echo hello'
```

Cả hai có thể in `hello`, nhưng cách thực hiện khác:

- Dòng 1 chạy `echo` trực tiếp với một argument.
- Dòng 2 khởi chạy `sh`, đưa `echo hello` cho shell phân tích.

Không thể kết luận hai cách luôn giống nhau chỉ vì một ví dụ có output trùng. Thêm `&&`, `$VAR`, pipeline hoặc đường dẫn có ký tự đặc biệt sẽ làm khác biệt lộ rõ.

### 20.2. Thí nghiệm B — shell operator là text trong direct argv

```bash
docker run --rm alpine:3 echo hello '&&' echo again
```

Với image có `echo`, output dự kiến chứa văn bản `hello && echo again`; không có lệnh `echo again` thứ hai được shell trong container tự chạy.

So sánh:

```bash
docker run --rm alpine:3 sh -c 'echo hello && echo again'
```

Lần này shell xử lý `&&`; output dự kiến có hai dòng `hello` và `again`.

### 20.3. Thí nghiệm C — biến môi trường literal so với expansion

```bash
docker run --rm -e DEMO_VALUE=inside alpine:3 echo '$DEMO_VALUE'
docker run --rm -e DEMO_VALUE=inside alpine:3 sh -c 'echo "$DEMO_VALUE"'
```

Trong Bash host, cả hai single-quoted strings không bị host thay biến. Nhưng:

- Dòng đầu truyền literal `$DEMO_VALUE` tới `echo`.
- Dòng sau đưa chuỗi chứa `$DEMO_VALUE` vào shell trong container, nơi `DEMO_VALUE=inside` được mở rộng.

Kết quả dự kiến khác nhau dù cùng biến runtime.

### 20.4. Thí nghiệm D — pipeline ở đâu?

```bash
docker run --rm alpine:3 printf 'abc\n' | wc -c
docker run --rm alpine:3 sh -c 'printf "abc\n" | wc -c'
```

Trong ví dụ Bash host, dòng đầu chạy `wc` bên ngoài container; dòng hai chạy `wc` bên trong container. Cả hai có thể cho cùng byte count nhưng khác vị trí thực thi và dependency.

Nếu host không có `wc`, ví dụ đầu không chạy được dù container có `wc`. Nếu image không có `wc`, ví dụ hai không chạy được dù host có `wc`.

### 20.5. Thí nghiệm E — dùng một Dockerfile để hiểu ENTRYPOINT + CMD

Xét Dockerfile tối giản:

```dockerfile
FROM alpine:3
ENTRYPOINT ["/bin/echo"]
CMD ["default", "parameters"]
```

Nếu build một image demo tên `demo-entrypoint` trong thư mục bài tập và chạy:

```bash
docker run --rm demo-entrypoint
docker run --rm demo-entrypoint custom parameters
```

Kết quả mong đợi:

```text
default parameters
custom parameters
```

Đây là ví dụ lý thuyết; không cần tạo Dockerfile/build thật để trả lời. Lời gọi thứ hai **thay CMD arguments**, không thay executable `/bin/echo` của exec-form ENTRYPOINT.

### 20.6. Thí nghiệm F — shell form không có cùng contract argument

So sánh với Dockerfile:

```dockerfile
FROM alpine:3
ENTRYPOINT echo "fixed output"
CMD ["default", "parameters"]
```

Không kỳ vọng arguments của `docker run image custom parameters` được append vào `echo` như cách exec-form ENTRYPOINT ở phần 20.5. Shell-form ENTRYPOINT yêu cầu shell thực hiện **chuỗi cố định**, và cách CMD/arguments được sử dụng không tương đương mảng argv của exec form.

Đây cũng là lý do không chọn shell-form ENTRYPOINT cho CLI image khi muốn người dùng truyền subcommands và flags một cách dễ dự đoán.

### 20.7. Thí nghiệm G — Compose interpolation trên giấy

Cho Compose file:

```yaml
services:
  demo:
    image: alpine:3
    environment:
      DEMO_VALUE: "container"
    command:
      - /bin/sh
      - -c
      - 'printf "%s\n" "$$DEMO_VALUE"'
```

Hãy ghi ra trình tự:

1. Compose đọc YAML và xử lý `$$` theo quy tắc của Compose.
2. Process trong container nhận một script string có `$DEMO_VALUE`.
3. Shell trong container mở rộng `$DEMO_VALUE` từ environment process.
4. `printf` in ra `container`.

Nếu thay `$$DEMO_VALUE` thành `$DEMO_VALUE` trong YAML, Compose có thể mở rộng theo **môi trường phía Compose** trước khi container chạy. Thí nghiệm này đặc biệt hữu ích khi host và container có **cùng tên biến nhưng giá trị khác**.

### 20.8. Thí nghiệm H — Kubernetes trực tiếp và shell wrapper

Hai đoạn command/args sau không giống nhau:

```yaml
# A: direct argv
command: ["/bin/echo"]
args: ["hello", "&&", "echo", "again"]
```

```yaml
# B: explicit shell
command: ["/bin/sh", "-c"]
args: ["echo hello && echo again"]
```

Trong A, `&&` là một argument của `echo`. Trong B, `&&` được `sh` diễn giải để chạy command thứ hai nếu command thứ nhất thành công.

Đừng đặt toàn bộ chuỗi `"echo hello && echo again"` thành phần tử đầu của `command` rồi hy vọng Kubernetes tự tách executable và options.

### 20.9. Thí nghiệm I — `sh -c` và các positional parameters

Nếu image có shell, có thể phân tích:

```bash
docker run --rm alpine:3 sh -c 'printf "zero=%s first=%s\n" "$0" "$1"' label 'two words'
```

Kết quả mong đợi:

```text
zero=label first=two words
```

Shell `sh -c` dùng argument đầu **sau chuỗi script** làm `$0`; argument tiếp theo trở thành `$1`. Việc đặt `label` là một nhãn chủ ý tránh tình trạng data argument đầu tiên vô tình trở thành `$0`.

Nếu chạy từ PowerShell, cần kiểm tra quoting native arguments trên phiên bản thực tế; đoạn trên được viết cho Bash host.

### 20.10. Thí nghiệm J — kiểm tra output/exit status của pipeline

Xét:

```dockerfile
FROM alpine:3
CMD ["/bin/sh", "-c", "false | true"]
```

Một POSIX shell thông dụng có thể trả status 0 vì command cuối pipeline `true` thành công, dù `false` lỗi. Đây là ví dụ về **hợp đồng exit code của shell pipeline**, không phải lỗi Docker che giấu status.

Đừng dùng mẫu này để thiết kế health check: chỉ dùng làm bài phân tích. Trong job thực, cần chính sách bắt lỗi producer và bảo vệ dữ liệu output, có thể dùng Bash `pipefail` nếu Bash sẵn có hoặc quản lý từng process bằng API.

### 20.11. Tự đặt giả thuyết trước khi thực hành

Với mỗi ví dụ, ghi:

- Shell nào phân tích chuỗi, nếu có?
- Executable cuối và từng argument là gì?
- Biến được thay ở host, Compose/Kubernetes hay container shell?
- Process nào có thể là PID 1, process nào chỉ là bổ sung?
- Stdout/stderr được tiêu thụ tại host hay trong container?
- Exit status phản ánh executable hay một shell pipeline?
- Nếu command bị ngắt, process nào cần dừng và tài nguyên nào có thể còn?

Nếu không trả lời được mà chỉ thấy text “đúng” trên terminal, bạn có thể vẫn đang chạy ở **sai tầng hoặc sai container**.

## 21. Bài tập tự kiểm tra có đáp án

### Bài tập A — Shell form và exec form khác gì?

**Câu hỏi:** `CMD echo "$HOME"` và `CMD ["echo","$HOME"]` có tương đương không?

**Đáp án:** không. Trong Linux Dockerfile có shell phù hợp, cách đầu thường chạy qua shell và có thể mở rộng `$HOME` trong environment của container. Cách thứ hai truyền `$HOME` literal tới executable `echo`, trừ khi chính executable tự xử lý.

### Bài tập B — Một danh sách có `&&` sẽ chạy hai lệnh?

```dockerfile
RUN ["echo", "first", "&&", "echo", "second"]
```

**Đáp án:** không. Exec form không tự diễn giải `&&`; `echo` có thể in cả token đó. Muốn hai lệnh với điều kiện thì dùng shell form hoặc exec-form khởi chạy shell `["/bin/sh","-c","echo first && echo second"]`.

### Bài tập C — `RUN` và `CMD` có chạy cùng lúc không?

**Đáp án:** không. `RUN` thực thi ở **build time**. `CMD` mô tả **lệnh/arguments mặc định lúc container bắt đầu**, có thể bị override. Không dùng RUN để khởi chạy daemon được mong đợi tồn tại ở runtime.

### Bài tập D — ENTRYPOINT exec form và arguments từ `docker run`

Image có:

```dockerfile
ENTRYPOINT ["/bin/echo"]
CMD ["old"]
```

Nếu chạy `docker run image new`, `echo` nhận gì?

**Đáp án:** thông thường nhận argument `new`, thay `old` của CMD. ENTRYPOINT vẫn là `/bin/echo`. Không có bước “chạy CMD sau khi ENTRYPOINT hoàn tất”.

### Bài tập E — Shell-form ENTRYPOINT và signal

Một image có `ENTRYPOINT my-service`, service cần nhận tín hiệu dừng. Có thể giả định `my-service` luôn là PID 1?

**Đáp án:** không. Shell form thường thêm shell process; không dựa vào tối ưu tự `exec` của shell. Dùng exec-form ENTRYPOINT hoặc script wrapper `exec "$@"`, và ứng dụng vẫn phải tự xử lý signal/shutdown đúng.

### Bài tập F — `exec "$@"` có tác dụng gì?

**Đáp án:** `"$@"` giữ từng positional argument riêng khi truyền command; `exec` thay process shell bằng executable đó thay vì giữ một shell wrapper chờ child. Điều này có thể giúp process chính nhận signal trực tiếp hơn. Không dùng `eval "$*"` để “giải nén” arguments.

### Bài tập G — PATH và executable trong container

Lệnh `docker exec demo bash` báo không tìm thấy Bash. Có chứng minh container đang lỗi không?

**Đáp án:** không. Image có thể chỉ chứa `/bin/sh` hoặc không có shell. Cần xem executable trong **image/container**, không lấy binary có sẵn trên host làm bằng chứng nó có trong container.

### Bài tập H — Pipe ở đâu?

```bash
docker exec demo cat /app/data.txt | grep invalid
```

**Đáp án:** trong Bash host, `grep` chạy trên **host** và nhận stdout của `docker exec`. Để cả hai lệnh chạy trong container, dùng explicit shell, ví dụ `docker exec demo sh -c 'cat /app/data.txt | grep invalid'` khi shell và grep có sẵn.

### Bài tập I — Một chuỗi `echo hello` sau `docker exec`

**Đáp án:** `docker exec demo "echo hello"` đưa một token tên executable chứa dấu cách, không tự phân thành `echo` + `hello`. Dùng `docker exec demo echo hello` cho direct invocation.

### Bài tập J — Vì sao `docker exec -it` không lý tưởng cho JSON parser?

**Đáp án:** `-t` thêm pseudo-TTY, có thể thay newline, buffering, màu và cách streams được trình bày. Nếu cần stdout JSON sạch và stderr riêng, dùng process I/O không cần TTY và kiểm tra exit code.

### Bài tập K — Biến host bị mở rộng nhầm

Bạn gõ lệnh trên Bash host:

```bash
docker exec demo sh -c "echo $HOME"
```

Kết quả hiện `/home/developer` trong khi HOME của container là `/root`. Vì sao?

**Đáp án:** Bash **host** đã thay `$HOME` trước khi Docker nhận command. Muốn shell trong container mở rộng, dùng cách quote cho host giữ nguyên text, ví dụ `docker exec demo sh -c 'echo "$HOME"'` trên Bash host.

### Bài tập L — Compose command string có tự chạy `&&`?

```yaml
command: echo A && echo B
```

**Đáp án:** không được giả định. Compose `command` scalar không tự hoạt động như Dockerfile shell-form CMD theo `SHELL` của image. Nếu cần shell operator, dùng rõ `command: ["/bin/sh", "-c", "echo A && echo B"]` khi image có shell.

### Bài tập M — `$$VAR` trong Compose để làm gì?

Một Compose service dùng `command: ["/bin/sh","-c",'echo "$$APP_MODE"']`.

**Đáp án:** theo ngữ nghĩa Compose hỗ trợ, `$$` ngăn Compose nội suy một biến ngay ở phía Compose, để ký tự `$` được chuyển tiếp tới shell trong container. Shell container sau đó đọc biến `APP_MODE` từ môi trường nó nhận.

Đừng áp nguyên `$$` sang Kubernetes hay Dockerfile rồi coi đó là quy tắc chung.

### Bài tập N — Kubernetes `command` và `args`

Một Pod đặt:

```yaml
command: ["/bin/echo"]
args: ["first", "&&", "second"]
```

**Đáp án:** không có shell được khai báo. `&&` là argument. Muốn shell syntax, dùng `command: ["/bin/sh","-c"]` và một script string ở `args`.

### Bài tập O — Kubernetes `$(VAR)` có phải cú pháp shell `$VAR`?

**Đáp án:** không. Kubernetes có cơ chế thay thế tham chiếu biến `$(VAR)` trong command/args được hỗ trợ, dựa trên container environment. Nó khác shell expansion `$VAR` và xảy ra ở giai đoạn chuẩn bị process, ngay cả khi executable được chạy trực tiếp.

### Bài tập P — Windows Dockerfile `RUN echo` dùng shell nào?

**Đáp án:** phụ thuộc **nền tảng của image** và instruction `SHELL`. Trên Windows container, Dockerfile shell form thông thường dùng CMD mặc định trừ khi thay bằng PowerShell hoặc shell khác; trên Linux thường dùng `/bin/sh -c`. Không đem quote, variable syntax của Bash áp cho CMD.

### Bài tập Q — Image không có `/bin/sh`

Ứng dụng chạy tốt trong image distroless nhưng `docker exec demo sh -c 'echo ok'` thất bại.

**Đáp án:** shell có thể **không được đóng gói** trong image, đây không nhất thiết lỗi ứng dụng. Sử dụng executable thật, logs, health endpoints hoặc cách debug được orchestrator cho phép. Không sửa image production chỉ để thêm shell khi chưa cân nhắc bảo mật/vòng đời.

### Bài tập R — Docker context từ xa và pipe host

Bạn dùng Docker daemon trên server qua context, rồi chạy:

```bash
docker exec demo cat /data/log | wc -l
```

**Đáp án:** shell **trên máy đang chạy Docker client** phân tích `| wc -l`. Lệnh `cat` chạy trong container của daemon từ xa; `wc` chạy tại máy gọi, không phải daemon hay container, trừ khi bạn đang gõ lệnh trong một phiên shell đã SSH tới server.

### Bài tập S — Docker CLI báo lỗi kết nối; application có trả nonzero không?

Docker CLI không kết nối được với daemon và trả mã lỗi. Có thể kết luận app trong container vừa thực thi rồi trả cùng mã đó?

**Đáp án:** không. Đây có thể là **client/transport/runtime error** trước khi app được gọi. Cần phân biệt lỗi hạ tầng khỏi exit code của container process, và không retry tác vụ có side effects mù quáng nếu trạng thái từ xa chưa được xác minh.

### Bài tập T — Chọn hình thức khởi chạy service sản xuất

Bạn có một server tự đọc `PORT` từ environment, cần nhận signal để shutdown, không cần shell operators. Nên chọn:

```dockerfile
# A
ENTRYPOINT /usr/local/bin/server

# B
ENTRYPOINT ["/usr/local/bin/server"]
```

**Đáp án:** thường ưu tiên **B (exec form)** để không thêm shell wrapper không cần thiết. Server tự đọc environment nên không cần `sh -c` để thay `$PORT`. Tuy nhiên vẫn phải bảo đảm server biết xử lý signal, reaping/child lifecycle, timeout và log đúng; exec form không tự thực hiện mọi cleanup.

### 21.1. Các câu hỏi liên hệ thực tế

Với một container bạn quản lý, tự trả lời:

1. Process chính là executable nào? Nó có được khởi động qua shell không?
2. ENTRYPOINT và CMD của image có bị Compose/Kubernetes/runtime override không?
3. Biến nào được mở rộng tại host, Compose/Kubernetes và tại shell container?
4. Nếu gọi `docker exec`, process mới có phải PID 1 không?
5. Nếu dừng container, signal đi đến process nào và bên nào phụ trách cleanup?
6. Nếu Docker client mất mạng, bạn xác định command từ xa đã hoàn tất bằng cách nào?

Nếu câu trả lời chỉ dựa vào việc một dòng text in đúng mà không hiểu process/argv, workflow vẫn có thể sai khi chạy qua CI, Windows hoặc image không chứa shell.

## 22. Checklist vận hành: shell form hay exec form?

### 22.1. Trước khi chọn hình thức câu lệnh

- **Giai đoạn:** lệnh thuộc build `RUN`, runtime `CMD/ENTRYPOINT` hay exec vào container đang chạy?
- **Mục tiêu:** chỉ gọi một executable hay cần `&&`, `|`, `>`, expansion, glob và shell built-ins?
- **Image:** base image là Linux hay Windows, có shell nào thực sự được cài?
- **Shell mặc định:** Dockerfile `SHELL` có thay mặc định không, và instruction đang dùng có phải shell form?
- **argv:** có thể biểu diễn executable và arguments bằng một mảng rõ ràng không?
- **Đường dẫn:** file/executable tồn tại trong **filesystem container**, không chỉ ở host?
- **Working directory:** đường dẫn tương đối và config được tìm theo cwd đúng không?
- **Architecture:** executable/interpreter/loader phù hợp OS và CPU architecture không?
- **Mục đích vòng đời:** command là server chạy lâu, batch job hay một thao tác chẩn đoán ngắn?

### 22.2. Khi dùng Dockerfile

- **RUN:** có phân biệt build-time với lệnh chạy khi container start không?
- **CMD:** có hiểu người dùng có thể override default command/args không?
- **ENTRYPOINT:** có hiểu exec form + CMD ghép thành executable và default args không?
- **Shell ENTRYPOINT:** có tránh shell wrapper không cần thiết hoặc dùng `exec` để chuyển signal đúng?
- **JSON:** double quotes/backslash escaping có đúng không, nhất là Windows paths?
- **Biến:** `$ENV_VAR` trong exec form có bị hiểu nhầm là shell expansion không?
- **PID 1:** process chính/supervisor có xử lý signal, child reaping và graceful shutdown không?
- **Secret build:** có tránh nhúng credential vào `ARG/ENV/RUN` và image layers/log không?
- **SHELL:** có nhớ nó không tự thay đổi exec-form command không?

### 22.3. Khi chạy qua Docker CLI hoặc máy chủ từ xa

- **Host shell:** dấu quote/pipe/variable có được xử lý ở host trước khi Docker nhận command không?
- **Context:** có xác minh Docker context đang trỏ đúng daemon/cluster không?
- **docker run:** option của Docker có nằm trước image, còn command/args nằm đúng chỗ không?
- **docker exec:** container có đang chạy, executable có thật, user/workdir phù hợp không?
- **Không TTY:** có tránh `-t` cho dữ liệu JSON/log cần tách stdout/stderr không?
- **Env:** có phân biệt biến trong terminal host và environment process được exec không?
- **Mount:** path host và path container có được xác định chính xác không?
- **Transport:** lỗi client/ngắt kết nối có bị nhầm thành exit code của app không?
- **Policy:** hành động trên production có được phép và có audit không?

### 22.4. Khi triển khai bằng Compose/Kubernetes

- **Compose command:** đã dùng explicit shell khi cần operators, không suy string form tự chạy qua SHELL?
- **Compose interpolation:** đã phân biệt `$VAR` phía Compose và `$$VAR` để giữ cho runtime shell?
- **Compose env:** `env_file`/`environment` có thực sự truyền biến vào container theo cấu hình không?
- **Image defaults:** command/entrypoint overrides có thay đổi mảng CMD/ENTRYPOINT theo ý muốn không?
- **Kubernetes:** `command`/`args` có được hiểu là executable và arguments, không phải script tự phân tích?
- **K8s variable:** `$(VAR)` substitution khác shell `$VAR` đã được nhận diện chưa?
- **Container selection:** `kubectl exec` nhắm đúng container trong Pod nhiều container không?
- **Graceful stop:** application có đáp ứng lifecycle, grace period và cleanup không?

### 22.5. Bảo mật và khả năng kiểm tra

- **Không shell injection:** dữ liệu từ user có được đưa thành argument/env thay vì chèn vào shell string không?
- **Option injection:** app có thể nhận path bắt đầu `-`; parser và validation có xử lý không?
- **Executable tin cậy:** có kiểm tra nguồn image/path/version và quyền thực thi?
- **Quyền tối thiểu:** container user, mounts, capabilities và Docker API access có được giới hạn?
- **Không lộ secret:** command line, build logs, environment và diagnostics có được bảo vệ?
- **Stdout/stderr:** kết quả máy đọc được giữ sạch, phân biệt status/hạ tầng error và không trộn bởi TTY không?
- **Timeout/retry:** có phân biệt mất kết nối với child kết thúc, và có idempotency khi cần?
- **Validation:** log text, exit code và health của đúng process có được kiểm tra độc lập không?
- **Kiểm thử hai dạng:** đã thử trường hợp direct argv, explicit shell, biến chứa khoảng trắng và image không có shell chưa?

## 23. Tổng kết: điều quan trọng là ai diễn giải chuỗi lệnh

**Shell form** yêu cầu một shell diễn giải câu lệnh, vì vậy có thể sử dụng `&&`, `|`, `>`, globbing và biến shell theo cú pháp của chính shell đó. **Exec form** yêu cầu chạy executable với arguments riêng biệt, không tự thêm shell; cách này thường dễ dự đoán và phù hợp với ứng dụng server cần quản lý PID 1, signal và argv.

Dockerfile `RUN` hoạt động ở build time; `CMD` và `ENTRYPOINT` quyết định runtime command/default args. Trong `docker run` hoặc `docker exec`, phần text được shell trên máy gọi xử lý trước khi Docker nhận nó; shell **trong container** chỉ xuất hiện khi cấu hình hoặc arguments thực sự yêu cầu. Compose và Kubernetes có cơ chế command/variable riêng, **không mặc nhiên dùng shell** chỉ vì command viết như một chuỗi. Linux và Windows container có shell, quoting và signal model khác nhau; image tối giản thậm chí có thể không chứa shell.

**Quy tắc thực hành:** trước mỗi lệnh, hãy xác định **shell ở đâu, executable nào chạy, argv gồm những phần tử nào, biến được thay ở tầng nào và process nào nhận signal/exit status**. Dùng exec form khi chỉ cần chạy chương trình trực tiếp; dùng shell một cách **tường minh và có kiểm soát** khi cần cú pháp shell; không trộn dữ liệu chưa tin cậy vào script `-c`. Nhờ vậy các workflow Docker, Compose, Kubernetes và môi trường từ xa sẽ **an toàn hơn, dễ debug, dễ tự động hóa và có hành vi nhất quán**.
