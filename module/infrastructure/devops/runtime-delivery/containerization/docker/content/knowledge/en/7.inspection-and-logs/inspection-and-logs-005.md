# Phân biệt `docker exec` với `docker attach`

## 1. Hai lệnh cùng truy cập container nhưng làm hai việc khác nhau

Trong quá trình vận hành Docker, một container có thể đang chạy web server, worker xử lý hàng đợi hoặc một chương trình tương tác. Người vận hành muốn xem chương trình đang làm gì, chạy thêm lệnh kiểm tra hoặc thao tác trực tiếp với terminal của nó. Hai lệnh `docker exec` và `docker attach` giải quyết những nhu cầu khác nhau:

- **`docker exec` khởi chạy một tiến trình mới trong một container đang chạy.** Tiến trình này dùng môi trường chạy liên quan của container (namespace, filesystem, network...), nhưng **không thay thế tiến trình chính** đã khởi động khi tạo container.
- **`docker attach` kết nối phiên terminal hiện tại với các luồng chuẩn của tiến trình chính trong container**: stdout/stderr và, nếu cấu hình cho phép, stdin. Nó **không khởi chạy một shell hoặc chương trình mới**.

Đây là khác biệt cốt lõi: `exec` tạo một hoạt động mới; `attach` tương tác với hoạt động chính đang tồn tại. Chọn sai lệnh có thể khiến người vận hành tưởng mình đã mở một shell nhưng thực tế đang gửi tín hiệu hoặc input tới tiến trình phục vụ.

```mermaid
flowchart LR
    T["Terminal của người vận hành"]
    D["Docker Engine"]
    M["Container: tiến trình chính"]
    X["Tiến trình bổ sung"]
    T -->|"docker attach"| D
    D -->|"Kết nối các luồng I/O"| M
    T -->|"docker exec COMMAND"| D
    D -->|"Khởi chạy mới"| X
    X -.->|"Cùng môi trường container"| M
```

Ví dụ: trong container đang chạy `nginx`, `docker attach web` nối tới đầu ra/đầu vào của tiến trình chính (nếu có), **không** mở một cửa sổ Bash. `docker exec -it web sh` tạo một shell mới để kiểm tra filesystem hoặc tiến trình; Nginx tiếp tục chạy độc lập.

## 2. Cú pháp và cách đọc lệnh

### 2.1. `docker exec`

```text
docker exec [OPTIONS] CONTAINER COMMAND [ARG...]
```

Ví dụ:

```bash
docker exec web ps
docker exec -it web sh
docker exec web sh -c 'echo "hello"; date'
```

Trong đó `web` là **tên hoặc ID của một container đang chạy**; `ps` và `sh` là chương trình mới chạy trong môi trường của container. Docker tìm executable theo cách phù hợp với môi trường container. `docker exec` không tự diễn giải `COMMAND` bằng shell, vì thế `docker exec web 'echo a && echo b'` không tương đương `docker exec web sh -c 'echo a && echo b'`.

### 2.2. `docker attach`

```text
docker attach [OPTIONS] CONTAINER
```

Ví dụ:

```bash
docker attach web
```

`attach` chỉ cần container đích vì nó nối vào tiến trình chính sẵn có. Không có phần `COMMAND [ARG...]` để yêu cầu mở shell hoặc chạy `ps`. Nếu tiến trình chính là web server chỉ ghi log và không đọc stdin, gõ lệnh vào phiên attach **không biến web server thành terminal shell**.

### 2.3. Bảng so sánh nhanh

| Tiêu chí | `docker exec` | `docker attach` |
|---|---|---|
| Hành động | Tạo một tiến trình bổ sung trong container đang chạy | Nối vào các luồng chuẩn của tiến trình chính |
| Có chỉ định chương trình mới? | Có: `COMMAND [ARG...]` | Không |
| Có thay CMD/ENTRYPOINT của container? | Không | Không |
| Dùng để mở shell kiểm tra? | Có, nếu image chứa shell | Chỉ khi **tiến trình chính vốn là shell tương tác** |
| Ảnh hưởng đến tiến trình chính | Thường không trực tiếp; tác động gián tiếp vẫn có thể xảy ra qua tài nguyên chung | Có thể gửi input/tín hiệu tới tiến trình chính tùy cấu hình |
| Thoát shell | `exit` hoặc EOF thường kết thúc tiến trình `exec` | `exit` có thể thoát **shell chính**, khiến container dừng |
| Rời phiên mà giữ container chạy | Kết thúc tiến trình `exec`, nếu main còn chạy thì container tiếp tục | Dùng tổ hợp phím **detach** thích hợp, thường `Ctrl+P` rồi `Ctrl+Q` |
| Xem log quá khứ | Không phải mục đích chính | Không thay thế lịch sử log; dùng `docker logs` |
| Phù hợp nhất | Chẩn đoán, chạy lệnh kiểm tra hoặc thao tác ngắn có kiểm soát | Quan sát/tương tác trực tiếp với tiến trình chính |

Một container có thể chứa nhiều tiến trình. Lệnh `exec` chỉ làm tiến trình mới xuất hiện thêm, không tạo container thứ hai. Tuy nhiên, tiến trình mới dùng chung tài nguyên container và có thể thay đổi tệp, kết nối mạng hoặc dữ liệu mà ứng dụng chính đang sử dụng.

## 3. Hiểu stdin, stdout, stderr và TTY

Khi phân biệt `exec` với `attach`, cần nhận diện các luồng I/O chuẩn:

| Luồng | Vai trò | Ví dụ |
|---|---|---|
| **stdin** (file descriptor 0) | Dữ liệu đầu vào của tiến trình | Ký tự người dùng gõ hoặc dữ liệu truyền qua pipe |
| **stdout** (file descriptor 1) | Đầu ra thông thường | Log ứng dụng, kết quả lệnh `ls` |
| **stderr** (file descriptor 2) | Đầu ra lỗi/chẩn đoán | Thông báo exception, lỗi cấu hình |
| **TTY / pseudo-TTY** | Giao diện terminal với hành vi xử lý ký tự, hiển thị và tín hiệu tương tác | Shell `sh`, `bash`, terminal màu, một số chương trình cần TTY |

`docker attach` nối terminal với luồng I/O **đã được cấu hình cho tiến trình chính**. `docker exec` có thể yêu cầu Docker chuẩn bị luồng I/O **riêng cho tiến trình mới**.

Các flag thường gặp của `docker run` và `docker exec`:

- `-i` (interactive): giữ stdin mở/kết nối để có thể truyền dữ liệu vào tiến trình.
- `-t` (tty): cấp một pseudo-TTY; có thể thay đổi cách chương trình hiển thị/đệm đầu ra và cách tổ hợp phím được xử lý.
- `-it`: thường dùng cùng nhau khi muốn một shell tương tác thực sự.
- `-d`: chạy tách khỏi terminal; với `docker exec -d`, lệnh bổ sung được khởi chạy nền, không phải tiến trình chính mới của container.

Flag `-t` **không tự làm chương trình trở thành shell**, và `-i` **không bảo đảm chương trình sẽ đọc stdin**. Nếu chương trình chính không hỗ trợ nhập lệnh, dùng `attach` cũng không thể gọi những lệnh như `ls` hoặc `ps`.

Khi `docker run -it IMAGE sh`, shell `sh` được chạy **làm tiến trình chính**. Vì thế `docker attach` vào container này có thể thao tác cùng shell đó. Khi `docker run IMAGE nginx`, tiến trình chính là Nginx và attach không cung cấp một shell mới.

## 4. Vòng đời tiến trình: cách mỗi lệnh ảnh hưởng container

Container Linux thường hoạt động cùng vòng đời của **tiến trình chính** được runtime khởi tạo. Nếu tiến trình chính kết thúc, container chuyển sang trạng thái đã dừng. Với container không bật init trung gian, tiến trình chính thường là PID 1 trong PID namespace của container.

```mermaid
flowchart TB
    A["docker run IMAGE"] --> M["Tiến trình chính (PID 1 trong trường hợp thông thường)"]
    M -->|"Đang chạy"| R["Container running"]
    R -->|"docker exec CONTAINER sh"| E["Tiến trình sh bổ sung"]
    E -->|"exit"| R
    R -->|"docker attach CONTAINER"| I["Terminal kết nối với tiến trình chính"]
    I -->|"Detach"| R
    M -->|"Tiến trình chính kết thúc"| S["Container exited"]
```

Lưu ý các tình huống quan trọng:

1. **`docker exec` không giữ container sống sau khi tiến trình chính kết thúc.** Nếu tiến trình chính thoát, container dừng và các tiến trình bổ sung không duy trì một container hoạt động độc lập.
2. **`exit` bên trong shell do `docker exec -it ... sh` mở ra** chỉ kết thúc shell mới, nếu tiến trình chính vẫn hoạt động thì container vẫn chạy.
3. **`exit` trong shell đang là tiến trình chính**, mà bạn truy cập qua `docker attach`, làm chính shell đó thoát và có thể dừng container.
4. **Rời phiên attach bằng tổ hợp detach** chỉ tách terminal khỏi tiến trình chính, không yêu cầu dừng container.
5. `docker exec` mặc định cần container đang ở trạng thái có thể chạy tiến trình mới. Không thể dùng nó để khởi chạy lệnh trong container đã `exited`. Nếu container bị pause, Docker cũng có thể từ chối cho `exec` hoạt động tới khi unpause.

Ngoài vòng đời, một lệnh `exec` còn có thể **tác động gián tiếp** đến ứng dụng: sửa file cấu hình, xóa dữ liệu, chiếm tài nguyên RAM/CPU hoặc thay quyền filesystem. Bởi vậy “không thay tiến trình chính” không có nghĩa việc dùng `exec` luôn vô hại.

## 5. Thực hành: quan sát cùng một container bằng ba cách

Thực hành dùng image `alpine:3.20`, Docker CLI và Docker Engine đang hoạt động. Image cần được tải nếu chưa có trong local cache. Các lệnh khởi chạy viết theo shell POSIX (Linux/macOS); trong PowerShell có thể đặt các lệnh Docker trên **một dòng** và lưu ý khác biệt quoting.

### 5.1. Tạo container có tiến trình chính ghi log liên tục

```bash
docker run -dit --name io-demo alpine:3.20 \
  sh -c 'n=0; while :; do echo "main tick=$n"; n=$((n+1)); sleep 2; done'
```

Lệnh trên:

- Dùng `-d` để Docker CLI trả về terminal ngay sau khi tạo container.
- Dùng `-i` để giữ stdin mở và `-t` để cấp pseudo-TTY, giúp thử `docker attach`.
- Khởi động `sh -c ...` làm lệnh chính, liên tục ghi dòng `main tick=...` ra stdout.
- Không dùng `--rm` để vẫn kiểm tra container sau khi nó đã dừng nếu thực hành xảy ra lỗi.

Kiểm tra trạng thái:

```bash
docker ps --filter name=io-demo
docker logs --tail 5 io-demo
docker inspect --format 'Running={{.State.Running}} Tty={{.Config.Tty}} OpenStdin={{.Config.OpenStdin}}' io-demo
```

Kết quả dự kiến: container có trạng thái `running`, có `Tty=true`, `OpenStdin=true` và các dòng `main tick=...`. Số thứ tự tick tùy thời điểm gọi lệnh.

### 5.2. Thử `docker exec`: tạo shell bổ sung

```bash
docker exec -it io-demo sh
```

Trong shell vừa mở, chạy:

```sh
echo "Tôi đang ở trong tiến trình exec"
ps
pwd
exit
```

Khi chạy `ps`, thường thấy tiến trình chính `sh -c ...`, tiến trình `sleep` của vòng lặp và shell `sh` bổ sung của `docker exec`. PID cụ thể thay đổi theo thời điểm và môi trường. `exit` kết thúc shell **bổ sung** rồi trả terminal về host.

Kiểm tra sau khi thoát:

```bash
docker ps --filter name=io-demo
docker logs --tail 3 io-demo
```

Container vẫn chạy vì vòng lặp chính chưa thoát. Dòng `echo` của shell `exec` thường xuất hiện trên terminal **phiên exec**, không mặc nhiên trở thành log chính đọc được qua `docker logs`. Luồng I/O của tiến trình exec là phiên riêng; nếu ứng dụng cố ý ghi vào hệ thống log hoặc chuyển đầu ra tới luồng của tiến trình chính thì hành vi sẽ khác.

### 5.3. Thử `docker attach`: xem luồng của chương trình chính

```bash
docker attach io-demo
```

Terminal sẽ thấy các dòng `main tick=...` từ tiến trình chính. Không có shell `sh` mới được khởi chạy vì `attach` chỉ kết nối vào luồng của chương trình đang hoạt động. Ở ví dụ này tiến trình chính đang chạy shell script liên tục, nhưng **không có một shell tương tác đang chờ nhập lệnh**, nên gõ `ls` không phải cách đúng để gọi `ls`.

Để trở về terminal host **mà vẫn giữ container chạy**, nhấn tuần tự:

```text
Ctrl+P, sau đó Ctrl+Q
```

Đây là tổ hợp **detach** mặc định thường dùng cho phiên Docker attach. Có thể cấu hình lại qua `--detach-keys` hoặc cấu hình Docker CLI. Một số môi trường terminal có thể chặn tổ hợp phím; cần thử với terminal thực sự có tương tác. Không bấm `Ctrl+C` chỉ để thoát attach nếu chưa biết ứng dụng xử lý tín hiệu thế nào.

Xác nhận:

```bash
docker ps --filter name=io-demo
docker logs --tail 3 io-demo
```

Bạn sẽ tiếp tục thấy tiến trình chính ghi log nếu detach thành công. Nếu dùng `Ctrl+C`, tổ hợp này có thể khiến tiến trình chính nhận `SIGINT` hoặc kích hoạt xử lý tín hiệu liên quan, tùy cấu hình TTY, terminal, `--sig-proxy` và chương trình. Hậu quả có thể là container dừng; không nên coi `Ctrl+C` tương đương thao tác detach.

### 5.4. Thử `docker logs`: đọc log mà không thao tác trên stdin

```bash
docker logs --tail 10 --timestamps io-demo
docker logs -f --tail 5 io-demo
```

`docker logs` đọc bản ghi do logging driver của Docker cung cấp, thường từ stdout/stderr của tiến trình chính. `--tail` giới hạn số dòng gần đây, `--timestamps` thêm thời gian, `-f` theo dõi các dòng mới. Khi đang chạy `docker logs -f`, bấm `Ctrl+C` sẽ kết thúc việc theo dõi **ở CLI**, không có ý định gửi tín hiệu dừng tới tiến trình chính như một phiên attach.

Lưu ý: khả năng đọc lại và giữ lịch sử qua `docker logs` phụ thuộc logging driver cùng cấu hình của daemon. Một số logging driver không hỗ trợ đọc log theo cách giống `json-file` hoặc `local`. Nếu ứng dụng ghi log vào file riêng trong container thay vì stdout/stderr, `docker logs` không tự thu thập file đó.

### 5.5. Kiểm tra tiến trình và dọn ví dụ

```bash
docker top io-demo
docker inspect --format 'Path={{.Path}} Args={{json .Args}}' io-demo
docker stop io-demo
docker ps -a --filter name=io-demo
docker rm io-demo
```

`docker top` cho biết các tiến trình liên quan; `docker inspect` cho biết lệnh chính được Docker cấu hình lúc tạo container. `docker stop` dừng tiến trình chính theo cơ chế tín hiệu và timeout, làm container chuyển sang trạng thái `exited`; `docker rm` xóa container thử nghiệm. Image `alpine:3.20` vẫn còn trừ khi được chủ động xóa riêng.

Nếu container đã dừng trước khi tới bước cuối, `docker stop io-demo` có thể báo container không chạy; hãy đọc `docker ps -a` và `docker logs` rồi chỉ dùng `docker rm io-demo` để dọn, tránh đoán nguyên nhân.

## 6. Cách dùng `docker exec` cho công việc chẩn đoán

Các lệnh thường dùng:

```bash
# Chạy một lệnh rồi nhận kết quả.
docker exec io-demo ps

# Mở shell tương tác (nếu image có /bin/sh).
docker exec -it io-demo sh

# Chạy nhiều thao tác nhờ một shell được gọi tường minh.
docker exec io-demo sh -c 'pwd; ls -la /tmp'

# Chọn thư mục làm việc cho tiến trình mới.
docker exec -w /tmp io-demo pwd

# Chọn biến môi trường chỉ cho tiến trình exec.
docker exec -e CHECK_MODE=debug io-demo printenv CHECK_MODE
```

Đây là ví dụ khi container `io-demo` **đang chạy**; phải thực hiện trước khi dọn ở mục 5.5 hoặc tạo lại container.

`docker exec -e CHECK_MODE=debug` chỉ truyền biến vào **tiến trình vừa tạo**. Nó không sửa mặc định `ENV` của image, không sửa biến môi trường của tiến trình chính đang chạy, cũng không tự làm ứng dụng chính đọc lại cấu hình. Tương tự, `-w` thay working directory của lệnh exec, không thay `WORKDIR` đã được dùng cho tiến trình chính.

Nếu image không có `sh` hoặc `bash` (ví dụ một số image distroless), `docker exec -it CONTAINER sh` sẽ thất bại. Có thể dùng chương trình chẩn đoán có sẵn trong image, `docker inspect`, `docker logs`, metrics hoặc công cụ debug từ môi trường hỗ trợ. Tránh thay đổi image production chỉ để cài shell khi có phương án quan sát an toàn hơn.

### 6.1. Tiến trình exec có thể ở trạng thái detached

```bash
docker exec -d io-demo sh -c 'date > /tmp/last-check.txt'
```

`-d` khiến Docker CLI không chờ nhận đầu ra của tiến trình bổ sung. Lệnh này vẫn khởi chạy **trong container đang sống**, không biến nó thành tiến trình chính và không làm thay đổi lệnh khởi động của container. Đối với thao tác phải biết kết quả, ưu tiên chạy foreground hoặc dùng cơ chế ghi nhận exit status/log riêng; không giả định một lệnh detached đã thành công chỉ vì Docker CLI chấp nhận yêu cầu.

### 6.2. Khi nào `docker exec -it` chưa phù hợp?

Với tác vụ tự động trong CI, terminal thường không có TTY thực. Dùng `-t` có thể gây lỗi như `the input device is not a TTY`. Khi chỉ cần chạy lệnh trả kết quả, nên dùng:

```bash
docker exec io-demo ls /tmp
```

Khi muốn truyền stdin qua pipe, có thể dùng `-i` mà không yêu cầu TTY. Cấu hình TTY chỉ cần khi chương trình thực sự cần chức năng terminal tương tác. Lựa chọn đúng giúp tránh lỗi encoding, ký tự điều khiển hoặc output bị thay đổi bởi chế độ TTY.

## 7. Khi nào nên dùng `docker attach`?

`attach` phù hợp khi **bạn chủ động cần kết nối tới phiên I/O của chương trình chính**, ví dụ:

- Một container được tạo với `-it` và có shell tương tác làm tiến trình chính; bạn muốn nối lại đúng shell đó.
- Một chương trình CLI phục vụ vận hành thực sự nhận input trực tiếp từ stdin và bạn hiểu hành vi khi gửi dữ liệu/tín hiệu tới nó.
- Một buổi gỡ lỗi cần xem trực tiếp đầu ra của tiến trình chính, trong khi bạn đã biết rõ tác động của việc gắn terminal vào ứng dụng.

Đối với web server, worker hoặc dịch vụ chạy nền, quan sát log qua `docker logs -f` và kiểm tra bằng `docker exec` thường dễ kiểm soát hơn.

### 7.1. Attach vào shell chính khác hẳn exec shell mới

Tạo container có shell chính:

```bash
docker run -dit --name primary-shell alpine:3.20 sh
docker attach primary-shell
```

Ở lần attach này, bạn thực sự đang điều khiển **shell chính**. Nếu gõ:

```sh
pwd
exit
```

`exit` có thể khiến tiến trình shell PID 1 kết thúc, làm container dừng. Muốn giữ phiên shell và container để nối lại sau, dùng `Ctrl+P` rồi `Ctrl+Q` thay cho `exit`.

Nếu chưa thoát shell chính và đã detach, có thể dùng `docker attach primary-shell` lần nữa. Khi hoàn tất thực hành, dừng/xóa container từ terminal host:

```bash
docker stop primary-shell
docker rm primary-shell
```

Nếu đã gõ `exit` và container dừng, có thể đọc `docker ps -a`, sau đó xóa container. Đối với ứng dụng production, việc điều khiển một shell chính bằng attach cần được cân nhắc vì một lệnh `exit` hoặc tín hiệu có thể dừng toàn bộ dịch vụ.

### 7.2. Các tùy chọn liên quan đến attach

```bash
docker attach --no-stdin io-demo
docker attach --detach-keys="ctrl-]" io-demo
```

- `--no-stdin` hạn chế chuyển stdin tới tiến trình chính khi attach, hữu ích khi chỉ cần quan sát đầu ra.
- `--detach-keys` thay tổ hợp phím để rời phiên attach, trong trường hợp tổ hợp mặc định xung đột với terminal.
- `--sig-proxy` điều khiển việc chuyển tiếp tín hiệu nhận ở phía Docker CLI tới tiến trình chính; khi sử dụng TTY, hành vi tín hiệu còn phụ thuộc điều khiển terminal.

Hai ví dụ trên giả định `io-demo` vẫn còn chạy và được thực hiện **lần lượt**, mỗi lần detach xong mới thử lệnh tiếp theo. Khi cần chỉ theo dõi log, `docker logs -f` thường đủ và ít can thiệp hơn.

## 8. Phân biệt `docker attach`, `docker logs -f` và `docker exec -it`

Ba lệnh thường gây nhầm vì đều có thể hiển thị chữ trên terminal:

| Mục đích | Lệnh nên cân nhắc | Vì sao |
|---|---|---|
| Đọc các dòng log gần đây | `docker logs --tail 50 web` | Có lịch sử theo khả năng lưu trữ của logging driver. |
| Theo dõi log mới mà không gửi input | `docker logs -f --tail 20 web` | Stream log qua logging subsystem; `Ctrl+C` dừng theo dõi. |
| Chạy `ps` hoặc `ls` bên trong container | `docker exec web ps` hoặc `docker exec web ls /` | Tạo tiến trình riêng thực hiện lệnh cần thiết. |
| Mở shell kiểm tra tạm thời | `docker exec -it web sh` | Tạo shell mới, không chiếm phiên chính. |
| Nối lại shell chính đã có | `docker attach primary-shell` | Kết nối vào stdin/stdout/stderr của shell chính. |
| Gửi input cho chương trình chính đang đọc stdin | `docker attach` (sau khi kiểm tra cấu hình) | Tương tác với chính tiến trình đã chạy. |
| Lấy exit code của một lệnh chẩn đoán | `docker exec web COMMAND` không dùng `-d` | Exit status của phiên exec thường phản ánh lệnh vừa chạy. |

`docker attach` có thể nhận một phần dữ liệu đang đệm khi vừa kết nối, nhưng **không phải công cụ đọc lịch sử log đầy đủ**. `docker logs` đọc theo logging driver; `docker exec` có phiên stdout/stderr riêng cho lệnh mới. Ba lệnh có nguồn dữ liệu và rủi ro vận hành khác nhau.

## 9. Rủi ro và nguyên tắc sử dụng trong production

Trước khi thao tác trên container đang phục vụ lưu lượng, hãy xác định mục tiêu: xem log, kiểm tra trạng thái, hay điều khiển tiến trình chính.

### 9.1. `exec` dùng chung tài nguyên và quyền

Một shell `docker exec` có thể đọc các file cấu hình, biến môi trường khả dụng, dữ liệu volume, mở kết nối hoặc sửa file trong lớp ghi của container theo quyền được cấp. Vì vậy người có quyền truy cập Docker Engine/socket có thể có khả năng tác động đáng kể tới workload. Với daemon Docker rootful, quyền truy cập socket thường rất nhạy cảm đối với an toàn host.

Nên áp dụng quyền tối thiểu, ghi nhận thao tác và hạn chế lệnh làm thay đổi dữ liệu. Nếu cần kiểm tra nhanh, bắt đầu với các lệnh chỉ đọc như `ps`, `cat /proc/1/status` hoặc kiểm tra thư mục; tránh cài package hoặc sửa trực tiếp container production để “vá tạm” mà bỏ qua bản dựng/triển khai chính thức.

Một số tùy chọn của `docker exec` như `--user` có thể chọn user cho tiến trình bổ sung, nhưng việc Docker cho phép user nào và filesystem có quyền gì phụ thuộc cấu hình container/daemon. Không nên dùng đặc quyền cao hơn chỉ để chạy một lệnh chẩn đoán đơn giản.

### 9.2. Attach có thể tác động tới tiến trình chính

Nếu chương trình chính đọc stdin, người thao tác attach có thể trực tiếp tác động luồng điều khiển của ứng dụng. Nếu terminal chuyển `Ctrl+C` hoặc tín hiệu tới chương trình chính, ứng dụng có thể dừng. Một số chương trình in ra prompt hoặc log nhạy cảm khi attach, cần xem xét quyền xem dữ liệu.

Đối với container chạy production, thông thường nên ưu tiên các điểm quan sát đã thiết kế: log có cấu trúc, metric, healthcheck, tracing và công cụ chẩn đoán có quyền được quản lý. `attach` phù hợp hơn cho những chương trình vốn chủ động được thiết kế để tương tác qua stdin.

### 9.3. Không biến exec thành thay đổi cấu hình “bền vững”

Lệnh `docker exec web sed -i ...` có thể sửa tệp ở writable layer của một container nhưng không cập nhật source code hoặc image. Khi tạo container mới từ image cũ, sửa đổi thủ công này không tự xuất hiện. Nếu muốn sửa cấu hình hoặc ứng dụng, cập nhật Dockerfile, dữ liệu cấu hình/volume và quy trình phát hành rồi tạo container mới. Điều này giữ triển khai có thể tái lập và rollback được.

## 10. Các lỗi thường gặp và cách kiểm tra

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `docker exec ... sh` báo executable not found | Image không có `sh`/`bash` hoặc đường dẫn sai | Kiểm tra image và executable sẵn có; dùng `docker logs`/`inspect` hoặc công cụ debug phù hợp. |
| `docker exec` báo container is not running | Container đã dừng, đang restart hoặc trạng thái không cho exec | `docker ps -a`, `docker logs`, `docker inspect`; xử lý nguyên nhân tiến trình chính thoát. |
| `docker exec -it` báo input device is not a TTY | Chạy trong CI/terminal không hỗ trợ TTY | Bỏ `-t` cho lệnh tự động; chỉ dùng `-i` khi thực sự cần stdin. |
| `docker attach` chỉ hiện log, không nhận lệnh `ls` | Tiến trình chính là server/worker hoặc không đọc shell command từ stdin | Dùng `docker exec -it CONTAINER sh` nếu cần shell mới. |
| Vừa thoát attach thì container dừng | Đã gõ `exit` trong shell chính hoặc gửi tín hiệu làm main process thoát | Xem `docker ps -a`, exit code và log; dùng detach keys khi muốn rời phiên mà giữ container chạy. |
| `Ctrl+C` gây dừng dịch vụ | Tín hiệu đến tiến trình chính hoặc terminal xử lý ký tự điều khiển | Dùng `Ctrl+P` rồi `Ctrl+Q` để detach; khi chỉ xem log dùng `docker logs -f`. |
| Không thấy kết quả `echo` trong `docker logs` sau `exec` | Output của exec thuộc phiên I/O riêng, không đi vào logger của main process | Quan sát output ngay ở terminal exec; nếu cần log lâu dài, dùng logging theo thiết kế. |
| `docker attach` không xem lại log cũ | Attach nối I/O hiện tại, không truy xuất log history đầy đủ | Dùng `docker logs --since ... --tail ...` hoặc hệ thống log tập trung. |
| `docker logs` không có dữ liệu | Ứng dụng ghi file riêng, logging driver cấu hình khác hoặc log đã bị rotate/xóa | Kiểm tra log driver, cấu hình output ứng dụng và chính sách lưu trữ. |
| Lệnh `exec` chạy xong nhưng ứng dụng vẫn không thay đổi | Tiến trình exec độc lập với PID 1; thay env của exec không thay env của main | Dùng cấu hình runtime chính thức và recreate container nếu cần. |
| Attach không tương tác như kỳ vọng | Container không mở stdin/TTY hoặc ứng dụng không nhận input | Xem `Config.Tty` và `Config.OpenStdin` từ `docker inspect`; thiết kế phiên tương tác phù hợp. |

Các lệnh chẩn đoán đọc được từ host, không cần thay đổi trạng thái container:

```bash
docker ps -a --filter name=io-demo
docker inspect --format 'Status={{.State.Status}} PID={{.State.Pid}} Tty={{.Config.Tty}} OpenStdin={{.Config.OpenStdin}}' io-demo
docker inspect --format 'Path={{.Path}} Args={{json .Args}}' io-demo
docker logs --tail 50 --timestamps io-demo
docker top io-demo
```

`docker top` chỉ dùng được khi container còn chạy; `docker logs` và `docker inspect` thường vẫn có thể dùng với container đã dừng **nếu nó chưa bị xóa**. Vì vậy khi cần chẩn đoán lỗi khởi động, cân nhắc tạm bỏ `--rm` để giữ lại trạng thái và log của container thử nghiệm.

## 11. Bài tập tự kiểm tra

1. Một container đang chạy web server làm PID 1. Muốn kiểm tra các file trong `/etc` nhưng không dừng server, nên dùng `docker exec` hay `docker attach`? Vì sao?
2. `docker exec -it web sh` tạo thêm container, thêm tiến trình hay chỉ nối vào tiến trình có sẵn?
3. Vì sao chạy `exit` sau `docker exec -it web sh` thường không dừng container, nhưng `exit` trong shell chính truy cập qua attach có thể dừng container?
4. Khi đang attach, tổ hợp phím nào giúp trở về terminal mà giữ nguyên container theo cấu hình mặc định?
5. Sự khác biệt giữa `docker attach web` và `docker logs -f web` về việc gửi input/tín hiệu và truy xuất log là gì?
6. Vì sao nội dung in ra bởi `echo` trong shell do `docker exec` tạo không nhất thiết xuất hiện trong `docker logs`?
7. Khi chạy automation, vì sao nên ưu tiên `docker exec CONTAINER COMMAND` thay cho `docker exec -it` nếu không cần terminal tương tác?
8. Nếu `docker exec` báo container không chạy, lệnh nào giúp xác định exit code và nguyên nhân tiến trình chính kết thúc?
9. Một kỹ sư sửa file trong container bằng `exec`, sau đó container được thay bằng bản sao mới từ image cũ. Điều gì xảy ra với thay đổi đó?
10. Trường hợp nào attach phù hợp hơn exec? Hãy nêu điều kiện về chương trình chính và stdin.

### Gợi ý đối chiếu

- **Câu 1–2:** Dùng `exec` để chạy lệnh mới trong container hiện có; không tạo container thứ hai và không thay PID 1.
- **Câu 3–4:** `exit` của shell exec đóng tiến trình phụ; `exit` của shell chính có thể làm container dừng. Detach thường dùng `Ctrl+P` rồi `Ctrl+Q`.
- **Câu 5–6:** `attach` nối I/O chính; `logs -f` theo dõi logger; output của exec là phiên riêng, không tự trở thành log của main process.
- **Câu 7–8:** Không yêu cầu TTY khi chạy noninteractive; khi main process đã thoát cần xem `docker ps -a`, `docker inspect` và `docker logs`.
- **Câu 9–10:** Sửa trực tiếp qua exec không được bake vào image. `attach` phù hợp khi cần tương tác với stdin/stdout của chính chương trình đang chạy.

Nắm rõ ba cơ chế `exec`, `attach` và `logs` giúp chọn đúng cách quan sát, kiểm tra và tương tác với container. Đây là một kỹ năng nền tảng để chẩn đoán sự cố Docker mà vẫn kiểm soát tác động lên tiến trình phục vụ và dữ liệu runtime.
