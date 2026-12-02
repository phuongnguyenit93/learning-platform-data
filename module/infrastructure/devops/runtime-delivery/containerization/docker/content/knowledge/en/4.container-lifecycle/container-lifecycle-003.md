# Chạy tương tác, cấp TTY và chạy nền bằng -i, -t, -d

Khi chạy container với Docker, chúng ta cần quyết định **tiến trình trong container nhận đầu vào như thế nào, xuất kết quả ra đâu và Docker CLI có tiếp tục chiếm terminal hay không**. Ba tùy chọn của lệnh `docker run` giải quyết ba nhu cầu riêng biệt: `--interactive` (`-i`), `--tty` (`-t`) và `--detach` (`-d`).

Đây là kiến thức nền tảng của **vòng đời container**. Chọn đúng chế độ chạy giúp bạn mở shell để chẩn đoán lỗi, truyền dữ liệu vào chương trình từ pipeline, khởi động dịch vụ HTTP ở chế độ nền, đọc log và dừng ứng dụng an toàn. Khi kết hợp Dockerfile, BuildKit, image, network, volume và Docker Compose, các lựa chọn này cũng ảnh hưởng đến khả năng tự động hóa kiểm thử, triển khai và quan sát ứng dụng trong quá trình vận hành.

Sau bài này, bạn có thể:

- Phân biệt **STDIN**, **STDOUT**, **STDERR** và **pseudo-TTY** khi chạy tiến trình trong container.
- Giải thích chính xác tác dụng độc lập của `-i`, `-t`, `-d` và cách chúng kết hợp thành `-it` hoặc `-dit`.
- Chạy shell tương tác, truyền dữ liệu từ pipeline và khởi động một dịch vụ web ở chế độ nền.
- Phân biệt `docker attach`, `docker exec -it` và `docker logs`, tránh dừng nhầm tiến trình chính.
- Theo dõi trạng thái, exit code và cách kết thúc container; xử lý các lỗi thường gặp ở CI và trên Docker Desktop.

## 1. Ba khái niệm trước khi dùng các cờ

Mỗi container có một **tiến trình chính** được chỉ định bởi `ENTRYPOINT`/`CMD` của image hoặc đối số lệnh khi chạy. Khi tiến trình chính kết thúc, container chuyển sang trạng thái `Exited`; Docker không giữ một container ở trạng thái `Running` chỉ vì đã tạo container bằng `docker run`.

Tiến trình có ba luồng chuẩn:

| Luồng | File descriptor | Dùng để làm gì? |
| --- | --- | --- |
| **STDIN** | `0` | Nhận dữ liệu đầu vào, ví dụ dòng người dùng nhập hoặc dữ liệu từ pipe |
| **STDOUT** | `1` | In kết quả thông thường, phản hồi, log ứng dụng |
| **STDERR** | `2` | In lỗi, cảnh báo hoặc thông tin chẩn đoán |

Trong môi trường terminal, một **TTY** cung cấp hành vi giống thiết bị đầu cuối: ứng dụng có thể phát hiện đang tương tác với người dùng, hiển thị prompt, hỗ trợ điều khiển dòng, màu hoặc một số tính năng chỉnh sửa dòng. Docker cấp một **pseudo-terminal (PTY)** cho tiến trình trong container khi dùng `-t`. Một PTY khác với chỉ mở STDIN: chương trình có thể đọc dữ liệu qua pipe mà không có màn hình terminal.

~~~mermaid
flowchart LR
    A["Terminal, script hoặc CI trên host"] --> B["Docker CLI"]
    B --> C["Docker Engine"]
    C --> D["Container: tiến trình chính (PID 1)"]
    E["STDIN (fd 0)"] --> D
    D --> F["STDOUT (fd 1)"]
    D --> G["STDERR (fd 2)"]
    H["-i: giữ STDIN mở"] -.-> E
    I["-t: cấp pseudo-TTY"] -.-> D
    J["-d: CLI trả về ngay"] -.-> B
~~~

**Cần phân biệt:** `-i` quyết định kết nối đầu vào, `-t` quyết định có thiết bị terminal cho tiến trình, còn `-d` quyết định Docker CLI **tách khỏi** container sau khi khởi động. Chúng giải quyết các khía cạnh khác nhau và có thể kết hợp.

## 2. So sánh nhanh các chế độ `docker run`

| Cách chạy | STDIN | Pseudo-TTY | Docker CLI | Trường hợp phù hợp |
| --- | --- | --- | --- | --- |
| `docker run IMAGE COMMAND` | Không giữ mở để tương tác | Không | Chờ tiến trình và hiển thị đầu ra | Lệnh một lần, job ngắn |
| `docker run -i IMAGE COMMAND` | Giữ mở | Không | Thường chờ và chuyển tiếp dữ liệu | Pipe, batch input, đọc từ STDIN |
| `docker run -t IMAGE COMMAND` | Không tự giữ mở | Có | Thường chờ | Chương trình cần cách hiển thị của TTY nhưng không cần nhập |
| `docker run -it IMAGE sh` | Giữ mở | Có | Gắn vào phiên tương tác | Shell, REPL, chẩn đoán thủ công |
| `docker run -d IMAGE COMMAND` | Mặc định không mở để tương tác | Không | Trả container ID ngay | Web server, worker, daemon chạy liên tục |
| `docker run -dit IMAGE sh` | Giữ mở | Có | Trả container ID ngay | Duy trì một shell nền để có thể `attach` sau |

Các cờ có dạng dài tương đương:

~~~bash
docker run --interactive --tty alpine:3.21 sh
docker run -it alpine:3.21 sh

docker run --detach nginx:alpine
docker run -d nginx:alpine
~~~

Hai lệnh trong mỗi cặp tương đương về ý nghĩa của các tùy chọn đã nêu. Tên image, lệnh và đối số bên trong container đặt **sau** các tùy chọn của `docker run`.

Không nên đồng nhất `-it` với “chạy container” hay `-d` với “container đang hoạt động”. Trong cả hai trường hợp, container chỉ tiếp tục chạy khi tiến trình chính còn hoạt động. Ví dụ `docker run -d alpine:3.21 echo done` sẽ thoát rất nhanh vì lệnh `echo` hoàn thành ngay.

## 3. Chuẩn bị môi trường thực hành

Cần có Docker Engine đang hoạt động, Docker CLI và kết nối registry để tải image lần đầu. Bạn có thể thực hành bằng terminal Linux/macOS hoặc PowerShell/Windows Terminal có Docker Desktop.

~~~bash
docker version
docker info
docker pull alpine:3.21
docker pull nginx:alpine
~~~

`docker version` phải hiển thị thông tin **Client** và **Server**. Nếu chỉ có Client, hãy khởi động Docker Engine hoặc Docker Desktop và kiểm tra Docker context trước khi tiếp tục.

Trong các ví dụ, `alpine:3.21` là image Linux nhỏ có shell và các công cụ cơ bản; `nginx:alpine` dùng để minh họa dịch vụ chạy dài hạn. Tag chỉ phục vụ thực hành; ở quy trình phát hành, phiên bản image cần được quản lý và có thể khóa bằng digest sau khi kiểm thử.

Mọi lệnh ví dụ chỉ tác động tới các container thực hành được đặt tên `demo-shell`, `demo-web` và `demo-job`. Nếu tên đã tồn tại, kiểm tra bằng `docker ps -a` trước khi quyết định xóa hoặc đổi tên. Không xóa container đang giữ dữ liệu quan trọng.

## 4. `-i`: giữ STDIN mở để truyền đầu vào

Cờ `-i` viết tắt của `--interactive`. Nó yêu cầu Docker **giữ STDIN của container mở**, kể cả khi terminal không được attach trực tiếp. Cờ này không tự tạo TTY và không có nghĩa là container nhất thiết có prompt để nhập lệnh.

### 4.1. Dùng pipeline từ host

Ví dụ trên PowerShell, Bash hoặc zsh:

~~~bash
echo hello | docker run --rm -i alpine:3.21 cat
~~~

Kết quả kỳ vọng:

~~~text
hello
~~~

Diễn biến: host tạo dòng `hello` rồi chuyển qua pipe đến Docker CLI; nhờ `-i`, Docker chuyển dữ liệu đó vào STDIN của lệnh `cat` trong container; `cat` sao chép đầu vào ra STDOUT. Khi pipe kết thúc, `cat` gặp EOF và thoát, sau đó `--rm` tự xóa container.

Thử cùng lệnh **không có `-i`**:

~~~bash
echo hello | docker run --rm alpine:3.21 cat
~~~

Thông thường container không nhận được nội dung pipe qua STDIN và `cat` kết thúc mà không in `hello`. Đây là khác biệt về truyền dữ liệu, không phải sự khác biệt về image.

Các trường hợp có ích của `-i`: kiểm thử chương trình đọc JSON hoặc CSV từ STDIN, truyền dữ liệu cho một công cụ xử lý văn bản, cấp lệnh qua pipe và chạy tác vụ trong CI. Nếu dùng chuyển hướng input hoặc pipeline, thông thường **chỉ `-i`** là đủ; không cần TTY.

### 4.2. Phân biệt với `--rm`

`--rm` không liên quan đến chế độ tương tác: nó chỉ yêu cầu Docker tự xóa container khi tiến trình chính kết thúc. Flag này thích hợp cho tác vụ ngắn và thử nghiệm một lần. Nếu muốn giữ container đã thoát để xem trạng thái hoặc exit code bằng `docker inspect`, bỏ `--rm` rồi tự `docker rm` khi hoàn tất.

## 5. `-t`: cấp pseudo-TTY cho tiến trình

Cờ `-t` (`--tty`) làm cho chương trình trong container nhìn thấy một terminal. Điều này ảnh hưởng đến các lệnh gọi như `isatty()` và đến cách chương trình định dạng đầu ra.

So sánh:

~~~bash
docker run --rm alpine:3.21 tty
docker run --rm -t alpine:3.21 tty
~~~

Lệnh đầu thường in `not a tty` và trả mã lỗi vì STDIN không gắn với thiết bị terminal; lệnh thứ hai thường in đường dẫn PTY như `/dev/pts/0`. Đường dẫn cụ thể thay đổi tùy container. Đây là bài kiểm tra có chủ đích: kết quả thất bại của lệnh đầu là điều dự kiến.

Vì `-t` tạo PTY, ứng dụng có thể:

- Hiện dấu nhắc hoặc màu sắc như đang chạy trong terminal.
- Sử dụng một số hành vi nhập liệu, quản lý cửa sổ và chỉnh sửa dòng.
- Thay đổi buffering hoặc cách trình bày log so với khi ghi vào pipe.

**TTY không đồng nghĩa STDIN mở.** Dùng `-t` một mình có thể cấp terminal nhưng vẫn không nhận đầu vào tương tác như mong muốn. Với shell, REPL hoặc công cụ yêu cầu nhập liên tục, thường phải ghép với `-i`.

Ngoài ra, khi dùng PTY, stdout và stderr thường được hợp nhất trong luồng terminal. Ký tự xuống dòng, mã màu và điều khiển terminal có thể xuất hiện trong output. Vì vậy không nên tự thêm `-t` vào các tác vụ CI dùng để parse JSON, CSV hoặc so sánh kết quả chính xác từng byte.

## 6. `-it`: mở shell tương tác trong container

Đây là tổ hợp thông dụng nhất khi học Docker hoặc cần khám phá một image:

~~~bash
docker run --rm -it alpine:3.21 sh
~~~

Sau khi lệnh chạy, prompt có thể giống `/ #`. Lúc này bạn đang nhập lệnh trong shell của **container**:

~~~sh
pwd
hostname
ps
echo "Hello from container"
exit
~~~

Lệnh `exit` chỉ nhập **bên trong shell container**. Khi shell là tiến trình chính của container, thoát shell làm container chuyển sang `Exited`; vì dùng `--rm`, container sau đó được xóa tự động.

### 6.1. Điều gì xảy ra khi nhấn phím điều khiển?

| Thao tác trong shell tương tác | Hành vi thường gặp |
| --- | --- |
| Nhập lệnh rồi Enter | Shell thực thi lệnh và in đầu ra |
| `exit` | Kết thúc shell; nếu đó là tiến trình chính, container dừng |
| `Ctrl+D` | Gửi EOF trong terminal; tại prompt shell thường dẫn đến thoát |
| `Ctrl+C` | Gửi tín hiệu ngắt đến tiến trình foreground; kết quả phụ thuộc tiến trình/shell |
| `Ctrl+P` rồi `Ctrl+Q` | Chuỗi detach mặc định của Docker: rời phiên attach mà không chủ động kết thúc tiến trình chính |

Không nên xem `Ctrl+C` là cách “thoát Docker mà vẫn giữ container chạy”. Nếu muốn rời phiên trong khi container vẫn hoạt động, sử dụng chuỗi detach. Tác động thực tế của các phím còn tùy ứng dụng, hệ điều hành và terminal đang dùng.

### 6.2. Thực hành detach rồi attach lại

Để quan sát một container không bị xóa ngay khi rời terminal, chạy **không có `-rm`**:

~~~bash
docker run -it --name demo-shell alpine:3.21 sh
~~~

Tại prompt trong container, nhập:

~~~sh
echo "Shell is running"
~~~

Sau đó nhấn tuần tự **Ctrl+P**, rồi **Ctrl+Q** (chuỗi phím, không phải lệnh gõ thành chữ). Docker CLI trở về terminal host trong khi shell của container vẫn chạy.

Từ terminal host:

~~~bash
docker ps --filter name=demo-shell
docker attach demo-shell
~~~

Bạn được đưa trở lại chính phiên shell cũ. Dùng `exit` trong shell để kết thúc tiến trình chính; quay lại host và xem trạng thái rồi dọn:

~~~bash
docker ps -a --filter name=demo-shell
docker rm demo-shell
~~~

Nếu đang gắn vào terminal không hỗ trợ chuỗi detach như dự kiến, có thể mở **terminal thứ hai** rồi sử dụng `docker ps` và `docker exec` để kiểm tra. Không cần liên tục tạo thêm container khi phiên cũ vẫn đang chạy.

## 7. `-d`: chạy nền nhưng không tạo một tiến trình nền giả

`-d` viết tắt của `--detach`. Docker tạo và khởi động container, rồi trả về **container ID** thay vì tiếp tục gắn đầu ra của tiến trình vào terminal hiện tại. Container có chạy lâu hay không vẫn phụ thuộc tiến trình chính.

### 7.1. Chạy web server ở chế độ nền

~~~bash
docker run -d --name demo-web -p 127.0.0.1:8088:80 nginx:alpine
docker ps --filter name=demo-web
docker logs --tail 30 demo-web
~~~

Mở `http://127.0.0.1:8088` trong trình duyệt trên host. Nếu thấy trang chào Nginx, web server trong container đang nhận kết nối qua cổng được publish. `127.0.0.1:8088:80` có nghĩa là cổng `8088` trên loopback host chuyển tới cổng `80` của container. Chỉ sử dụng dạng bind công khai khi thực sự cần client bên ngoài máy host truy cập.

Theo dõi log theo thời gian thực:

~~~bash
docker logs -f --tail 20 demo-web
~~~

Nhấn **Ctrl+C** ở lệnh `docker logs -f` chỉ kết thúc phiên theo dõi log; tiến trình web server trong container vẫn chạy. Kiểm tra lại bằng `docker ps`.

Mở một shell phụ để kiểm tra container đang chạy:

~~~bash
docker exec -it demo-web sh
~~~

Trong shell đó có thể chạy:

~~~sh
pwd
ls /usr/share/nginx/html
exit
~~~

`exit` ở đây đóng **shell phụ do `docker exec` tạo**, không dừng tiến trình Nginx chính. Cuối cùng dừng và xóa container thực hành:

~~~bash
docker stop demo-web
docker rm demo-web
~~~

### 7.2. Vì sao `docker run -d` có thể thoát ngay?

Thử lệnh thực hiện một công việc ngắn:

~~~bash
docker run -d --name demo-job alpine:3.21 echo done
docker ps
docker ps -a --filter name=demo-job
docker logs demo-job
docker inspect --format '{{.State.ExitCode}}' demo-job
docker rm demo-job
~~~

Container `demo-job` thường có trạng thái `Exited (0)` vì lệnh `echo done` đã thành công rồi kết thúc. Đây **không phải lỗi** của `-d`. Docker CLI trả về ngay không có nghĩa Docker Engine sẽ giữ container chạy mãi.

Muốn một dịch vụ chạy liên tục, ứng dụng cần duy trì **tiến trình foreground làm PID 1**. Ví dụ image Nginx chính thức cấu hình tiến trình server phù hợp cho container. Không dùng vòng lặp vô hạn hoặc lệnh `tail -f /dev/null` để che giấu việc ứng dụng chính đã thoát; cần sửa nguyên nhân khiến ứng dụng kết thúc.

### 7.3. Có thể ghép `-i`, `-t` và `-d` không?

Có. Ví dụ:

~~~bash
docker run -dit --name demo-shell alpine:3.21 sh
docker ps --filter name=demo-shell
docker attach demo-shell
~~~

`-dit` tạo một shell có STDIN mở và TTY nhưng Docker CLI tách ra ngay sau khi khởi động. Khi `attach`, bạn có thể tương tác với shell ấy; dùng `Ctrl+P` rồi `Ctrl+Q` để rời phiên. Dọn container từ terminal host sau khi thực hành:

~~~bash
docker stop demo-shell
docker rm demo-shell
~~~

Đây là ví dụ minh họa tổ hợp cờ. Với một dịch vụ chạy nền thông thường, `docker run -d` là đủ; việc cấp TTY cho ứng dụng server thường không cần thiết và có thể làm thay đổi định dạng log.

## 8. Phân biệt `attach`, `exec`, `logs` và `start`

Nhiều sự cố phát sinh vì nhầm “vào container” với “gắn vào tiến trình chính”.

| Lệnh | Thực hiện điều gì? | Khi nào dùng? | Lưu ý |
| --- | --- | --- | --- |
| `docker attach NAME` | Gắn STDIN/STDOUT/STDERR của terminal vào **tiến trình chính đang chạy** của container | Quay lại phiên shell chính hoặc theo dõi tương tác của main process | Không tạo shell mới; phím điều khiển có thể tác động main process |
| `docker exec -it NAME sh` | Khởi động **tiến trình shell mới** trong container đang chạy | Debug filesystem, network, config, process | Thoát shell phụ không dừng main process |
| `docker logs NAME` | Đọc log do cơ chế logging thu thập, chủ yếu từ stdout/stderr của tiến trình chính | Kiểm tra lỗi của service, không cần gắn terminal | Không phải công cụ mở shell; log có thể không chứa output của một phiên `exec` tương tác |
| `docker start NAME` | Khởi động lại một container đã tạo và đang dừng | Chạy lại container giữ nguyên cấu hình lúc tạo | Không tạo image/container mới |
| `docker start -ai NAME` | Start và attach, đồng thời mở STDIN cho phiên đã tạo phù hợp | Quay lại container tương tác từng dừng | Không biến container không có TTY thành container có TTY |

Ví dụ `docker attach demo-web` với Nginx không biến container thành một terminal shell. Nó chỉ gắn vào luồng của tiến trình web server, và một số phím/tín hiệu được chuyển tiếp tới tiến trình đó. Để kiểm tra service đang chạy, ưu tiên `docker logs` hoặc `docker exec -it`.

Nếu container đã ở trạng thái `Exited`, `docker exec` sẽ báo lỗi vì không có tiến trình chính đang chạy. Bạn có thể xem nguyên nhân bằng `docker logs NAME`, `docker inspect NAME` rồi cân nhắc `docker start NAME` hoặc tạo lại container với cấu hình đúng.

## 9. Chế độ chạy và vòng đời container

Nhìn từ Docker Engine, trạng thái container không phụ thuộc Docker CLI có đang mở một terminal hay không:

~~~mermaid
flowchart TD
    A["Image"] -->|"docker create / docker run"| B["Created"]
    B -->|"docker start (docker run tự start)"| C["Running"]
    C -->|"PID 1 kết thúc hoặc docker stop"| D["Exited"]
    D -->|"docker start"| C
    D -->|"docker rm"| E["Removed"]
    C -->|"docker rm -f (buộc dừng/xóa)"| E
~~~

Các lệnh theo dõi:

~~~bash
docker ps
docker ps -a
docker inspect --format '{{.State.Status}}' demo-job
docker inspect --format '{{.State.ExitCode}}' demo-job
~~~

Hai lệnh `inspect` chỉ chạy khi container `demo-job` còn tồn tại; nếu đã dùng `--rm` hoặc `docker rm` thì không còn đối tượng để kiểm tra. Các trạng thái phổ biến là `created`, `running`, `exited`; các trạng thái lỗi/khác như `restarting`, `paused` hoặc `dead` có thể xuất hiện tùy tình huống.

**Mã thoát (exit code)** phản ánh kết quả của tiến trình chính: thường `0` là hoàn thành thành công; mã khác `0` là lỗi theo quy ước của ứng dụng. Khi tiến trình bị tín hiệu kết thúc, exit code phụ thuộc cách xử lý tín hiệu và runtime; cần đọc log/inspect để phân biệt nguyên nhân. Chế độ `-d` không làm kết quả thất bại của tiến trình biến thành thành công.

**Dừng an toàn:** `docker stop` gửi tín hiệu dừng được cấu hình trong image (mặc định thường là `SIGTERM` trên Linux), chờ một khoảng thời gian và có thể buộc dừng nếu tiến trình không thoát. Ứng dụng server cần bắt tín hiệu và đóng kết nối/tài nguyên hợp lý. `docker kill` thường dùng khi cần kết thúc ngay. Các lệnh này khác với `Ctrl+C` trong một phiên terminal, nhất là khi có TTY hoặc các tiến trình con.

**Restart policy:** `-d` không có chức năng tự khởi động lại. Tùy môi trường, có thể cấu hình `--restart unless-stopped` hoặc một hệ thống điều phối; restart policy không khắc phục lỗi cấu hình lặp đi lặp lại. Không dùng `--rm` cùng restart policy vì hai cơ chế có mục tiêu vòng đời khác nhau và Docker không cho phép kết hợp đó.

## 10. Áp dụng với Docker Compose và môi trường tự động hóa

Trong Compose, một số thuộc tính có ý nghĩa tương ứng:

| Docker CLI | Docker Compose | Ý nghĩa |
| --- | --- | --- |
| `docker run -i` | `stdin_open: true` | Giữ STDIN mở |
| `docker run -t` | `tty: true` | Cấp TTY |
| `docker run -it` | `stdin_open: true` và `tty: true` | Phù hợp ứng dụng cần terminal tương tác |
| `docker run -d` | `docker compose up -d` hoặc `docker compose run -d` | Chạy tách khỏi terminal gọi lệnh |
| `docker exec -it NAME sh` | `docker compose exec SERVICE sh` | Mở lệnh/shell phụ trong container service đang chạy |

Tạo thư mục thực hành riêng và lưu `compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8088:80"

  console:
    image: alpine:3.21
    command: sh
    stdin_open: true
    tty: true
    profiles:
      - tools
~~~

Chạy:

~~~bash
docker compose up -d web
docker compose ps
docker compose run --rm console
~~~

Sau khi Compose mở shell của `console`, nhập `echo hello` rồi `exit`. Dịch vụ `web` vẫn chạy. `profiles` cho phép giữ `console` là dịch vụ tiện ích, không tự chạy trong lệnh `docker compose up` thông thường. Khi chỉ đích danh `console` ở `docker compose run`, Compose cho phép khởi tạo phiên tiện ích đó.

Tiếp tục từ terminal host:

~~~bash
docker compose exec web ls /usr/share/nginx/html
docker compose logs --tail 20 web
docker compose down
~~~

**Trong CI/CD:** shell chạy lệnh qua pipeline thường không có terminal tương tác. Sử dụng `docker run --rm IMAGE COMMAND` cho job không cần input, hoặc `-i` nếu cần chuyển dữ liệu qua STDIN. Tránh `-it` khi CI không có TTY vì có thể gặp lỗi `the input device is not a TTY`. Với Compose, `docker compose exec -T` tắt cấp pseudo-TTY khi muốn gọi một lệnh tự động từ script.

Một container chạy trong CI chỉ để thực hiện test thường cần **thoát với mã lỗi đúng** để pipeline biết thành công hay thất bại; thường không cần `-d`. Ngược lại, test tích hợp có thể khởi động database/web server bằng chế độ nền rồi mới chạy bộ test, sau đó dọn các container liên quan.

## 11. Sự cố phổ biến và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Dùng `-d` nhưng `docker ps` không thấy container | Tiến trình chính hoàn thành hoặc crash ngay | Dùng `docker ps -a`, `docker logs NAME`, `docker inspect`; sửa command/entrypoint |
| Container shell kết thúc ngay khi chạy không có `-i` | STDIN không được giữ mở; shell gặp EOF | Với shell cần nhập tay, chạy `-it`; với pipeline đọc STDIN, dùng `-i` |
| `the input device is not a TTY` | Cố chạy `-it` từ CI hoặc terminal không cung cấp TTY | Bỏ `-t` và giữ `-i` nếu có dữ liệu input; dùng `docker compose exec -T` |
| Chạy `-t` mà không thể nhập lệnh | Có TTY nhưng STDIN không mở như phiên tương tác | Thêm `-i`; dùng `-it` với terminal thực |
| Chạy `attach` nhưng không có prompt | Main process là web server hoặc chương trình khác, không phải shell | Dùng `docker exec -it NAME sh` để mở shell phụ |
| Thoát phiên shell làm container dừng | Shell chính là PID 1 | Dùng `Ctrl+P` rồi `Ctrl+Q` để detach hoặc chạy dịch vụ chính đúng cách |
| Nhấn `Ctrl+C` khi theo dõi log/đang attach | `logs -f` chỉ dừng theo dõi, còn `attach` có thể chuyển tín hiệu cho main process | Phân biệt hai lệnh; dùng `logs` khi chỉ muốn quan sát |
| `docker exec` báo container không chạy | Container ở `Exited` | Xem `ps -a`, `logs` và exit code; khởi động lại hoặc sửa cấu hình |
| `exec ... sh` báo không tìm thấy shell | Image tối giản không có `sh`/`bash` ở đường dẫn kỳ vọng | Xem tài liệu image; dùng công cụ debug được phép thay vì giả định image nào cũng có shell |
| `port is already allocated` | Cổng host đã được dịch vụ/container khác dùng | Đổi `8088` sang cổng trống; kiểm tra `docker ps` và tiến trình host |
| `docker logs` có màu/ký tự điều khiển lạ | Ứng dụng chạy cùng PTY nên output có định dạng terminal | Không cấp `-t` cho job/service không cần TTY; cấu hình ứng dụng xuất log dạng máy đọc được |
| Chạy được ở laptop nhưng thất bại trong CI | CI không có TTY, khác kiến trúc, quyền hoặc cấu hình Docker Engine | Tách bước input khỏi terminal; kiểm tra platform, daemon, biến môi trường và mã thoát |

### Các câu hỏi thường gây nhầm lẫn

**Chỉ dùng `-d` có làm ứng dụng tự restart không?** Không. `-d` chỉ thay đổi cách Docker CLI gắn với container; restart policy và điều phối là vấn đề khác.

**Có bắt buộc `-it` để truy cập network hoặc volume của container không?** Không. Networking, mount và cổng publish được cấu hình độc lập với TTY/STDIN. `docker run -d -p ...` vẫn có thể phục vụ HTTP bình thường.

**Vì sao không dùng `docker attach` để debug service?** `attach` kết nối với tiến trình chính; nó không khởi tạo shell. `docker exec -it` tạo một tiến trình chẩn đoán riêng và thường an toàn hơn khi cần đọc file hoặc chạy lệnh.

**Nên dùng `-it` khi triển khai production không?** Với các web server, worker và tác vụ tự động, thông thường không cần TTY. Nên để tiến trình chính ghi log ra STDOUT/STDERR, quản lý tín hiệu dừng và cung cấp health check. Chỉ mở shell tương tác để xử lý sự cố theo chính sách vận hành và quyền truy cập.

**Cần lưu ý gì về bảo mật?** Terminal tương tác không phải ranh giới bảo mật. `docker exec` và việc truy cập daemon là quyền mạnh; chỉ cấp quyền cần thiết, hạn chế chạy container `--privileged` hoặc mount Docker socket, tránh nhập secret vào lịch sử lệnh và dùng cơ chế quản lý secret phù hợp.

## 12. Bài thực hành tổng hợp

### Bài A: Dữ liệu qua STDIN

1. Chạy `echo hello | docker run --rm -i alpine:3.21 cat` và xác nhận đầu ra là `hello`.
2. Bỏ `-i`, chạy lại. Giải thích vì sao tiến trình không còn nhận dòng từ pipe.
3. Chạy hai lệnh `tty` có và không có `-t`. So sánh kết quả để chỉ ra tác dụng của PTY.

### Bài B: Tương tác và detach

1. Chạy `docker run -it --name demo-shell alpine:3.21 sh`.
2. Bên trong container, chạy `hostname`, `ps` và `echo "hello"`.
3. Bấm `Ctrl+P` rồi `Ctrl+Q` để detach; trên host chạy `docker ps` và xác nhận shell vẫn chạy.
4. Dùng `docker attach demo-shell`, sau đó nhập `exit` để kết thúc tiến trình chính.
5. Chạy `docker ps -a`, quan sát trạng thái `Exited` và xóa container bằng `docker rm demo-shell`.

### Bài C: Service chạy nền và shell phụ

1. Chạy `docker run -d --name demo-web -p 127.0.0.1:8088:80 nginx:alpine`.
2. Mở `http://127.0.0.1:8088` để kiểm tra truy cập host → container.
3. Xem `docker logs demo-web`, sau đó dùng `docker exec -it demo-web sh` để kiểm tra file trong container. Nhập `exit` và xác nhận `docker ps` vẫn thấy Nginx.
4. Dừng bằng `docker stop demo-web` rồi xóa bằng `docker rm demo-web`.
5. Chạy ví dụ `demo-job` một lần, kiểm tra `Exited (0)` và giải thích vì sao `-d` không giữ container chạy.

### Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi bạn giải thích được vì sao `-i` khác `-t`, khi nào cần `-it`, vì sao `-d` vẫn có thể dẫn đến `Exited` và tác động khác nhau giữa `attach`, `exec`, `logs`. Bạn cũng cần biết cách thoát phiên shell mà giữ container chạy, đọc exit code và dừng dịch vụ có kiểm soát. Đây là những kỹ năng cốt lõi trước khi tự động hóa kiểm thử, tối ưu image, cấu hình Docker Compose hay vận hành container ở môi trường triển khai.

### Tài liệu tham khảo

- [Docker: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker: docker container attach](https://docs.docker.com/reference/cli/docker/container/attach/)
- [Docker: docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/)
- [Docker: docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/)
- [Docker Compose: Define services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Compose: docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
