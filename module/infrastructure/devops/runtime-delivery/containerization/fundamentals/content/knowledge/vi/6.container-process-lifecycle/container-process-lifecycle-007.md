# Phân biệt docker attach với docker exec khi tương tác ứng dụng

Trong chương **Chạy container và quản lý vòng đời tiến trình**, bài học này giải thích hai cách tương tác với container đang chạy: `docker attach` và `docker exec`. Cả hai đều cho phép làm việc với container từ terminal, nhưng chúng kết nối đến những đối tượng khác nhau. `attach` nối terminal với luồng vào/ra của tiến trình chính đã chạy trong container; `exec` khởi chạy một tiến trình mới bên trong container.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Khi vận hành container, cần hiểu rõ tiến trình chính, luồng stdin/stdout/stderr và vòng đời của tiến trình được tạo thêm để có thể xem log, gửi dữ liệu đầu vào, mở shell debug và xử lý sự cố an toàn.

## 1. Khác biệt cốt lõi

| Tiêu chí | `docker attach` | `docker exec` |
|---|---|---|
| Kết nối hoặc tạo gì? | Kết nối vào luồng stdin/stdout/stderr của tiến trình chính đang chạy | Tạo và chạy một tiến trình mới trong container đang chạy |
| Tiến trình mới | Không tạo tiến trình ứng dụng mới | Có, lệnh được chỉ định trở thành tiến trình con trong container |
| Đối tượng tương tác | Tiến trình chính (PID 1 trong container) và luồng I/O của nó | Tiến trình mới, ví dụ shell, công cụ kiểm tra hoặc lệnh quản trị |
| Dùng để làm gì? | Tương tác trực tiếp với ứng dụng chính nếu ứng dụng đọc stdin hoặc phát output ra stdout/stderr | Mở shell, chạy lệnh chẩn đoán, kiểm tra file/process hoặc thực hiện tác vụ bên trong container |
| Yêu cầu container | Container phải đang chạy | Container phải đang chạy |
| TTY và stdin | Gắn vào luồng được cấu hình khi container được tạo; không tự tạo TTY mới | Có thể cấp stdin và pseudo-TTY cho tiến trình mới bằng `-i` và `-t` |
| Vòng đời | Không thay đổi vòng đời tiến trình chính; thao tác gửi input hoặc signal có thể ảnh hưởng ứng dụng | Tiến trình mới kết thúc độc lập; container vẫn chạy nếu tiến trình chính còn chạy |

Hãy nhớ hai tình huống: muốn nối lại phiên tương tác của tiến trình chính thì dùng `attach`; muốn chạy thêm một lệnh hoặc mở shell trong container đang chạy thì dùng `exec`.

## 2. Container có tiến trình chính và luồng I/O

Khi container được khởi chạy, runtime tạo môi trường cô lập và bắt đầu tiến trình chính theo `ENTRYPOINT` và `CMD` của image, hoặc theo lệnh được truyền vào `docker run`. Tiến trình này thường có PID 1 bên trong PID namespace của container. Vòng đời container gắn với tiến trình chính: khi tiến trình chính kết thúc, container chuyển sang trạng thái stopped.

Một tiến trình có ba luồng tiêu chuẩn:

- **stdin (standard input):** dữ liệu đầu vào mà tiến trình có thể đọc.
- **stdout (standard output):** luồng xuất dữ liệu thông thường.
- **stderr (standard error):** luồng xuất thông báo lỗi hoặc chẩn đoán.

Docker có thể kết nối các luồng này với terminal của người dùng, chuyển chúng đến logging driver hoặc giữ chúng theo cấu hình container. Khi chạy container với `-i`, Docker giữ stdin mở. Khi dùng `-t`, Docker cấp pseudo-terminal (PTY) để ứng dụng nhận diện môi trường terminal và có thể bật chế độ tương tác phù hợp.

Sơ đồ mô tả hai lệnh:

```mermaid
flowchart TB
    subgraph C[Container đang chạy]
        P[Tiến trình chính PID 1]
        E[Tiến trình mới do exec tạo]
        PIO[stdin / stdout / stderr của PID 1]
        EIO[stdin / stdout / stderr của tiến trình mới]
        P --- PIO
        E --- EIO
    end

    A[docker attach] -->|Kết nối luồng I/O| PIO
    X[docker exec] -->|Tạo tiến trình mới| E
    EIO -->|I/O của lệnh mới| X
```

`attach` làm việc với luồng I/O đã tồn tại của tiến trình chính. `exec` yêu cầu Docker Engine tạo tiến trình mới, kết nối luồng I/O riêng cho lệnh đó và đưa tiến trình vào môi trường container.

## 3. Dùng `docker attach`

### 3.1. Kết nối với tiến trình chính

Giả sử một container chạy ứng dụng đọc lệnh từ stdin:

```bash
docker run -d -i --name console-app alpine:3.20 sh -c 'while read line; do echo "received: $line"; done'
```

Container được chạy ở chế độ nền. Tùy chọn `-i` giữ stdin mở để ứng dụng có thể đọc dữ liệu. Kết nối vào tiến trình chính:

```bash
docker attach console-app
```

Gõ một dòng rồi nhấn Enter, ứng dụng có thể đọc dòng đó và in phản hồi ra stdout. `attach` không mở shell mới; nó nối terminal vào luồng I/O của tiến trình `sh -c ...` đang chạy.

Khi ứng dụng chính là web server, worker hoặc database không đọc stdin, `attach` thường chỉ hiển thị output của tiến trình (nếu có). Gõ lệnh shell vào terminal không có nghĩa lệnh đó sẽ được thực thi; dữ liệu chỉ được gửi vào stdin của ứng dụng.

### 3.2. Tách terminal khỏi phiên attach

Mặc định, Docker hỗ trợ chuỗi phím detach `Ctrl-p` rồi `Ctrl-q`. Chuỗi này ngắt kết nối terminal khỏi container mà không dừng tiến trình chính. Có thể cấu hình chuỗi detach khác bằng tùy chọn `--detach-keys`.

Ví dụ:

```bash
docker attach --detach-keys="ctrl-x,x" console-app
```

Sau khi tách, container và tiến trình chính tiếp tục chạy. Có thể attach lại bằng `docker attach console-app`.

Không nhấn `Ctrl-c` theo thói quen khi chưa hiểu ứng dụng đang chạy thế nào. Khi attach có signal proxy, Docker mặc định chuyển tiếp một số signal từ client đến tiến trình chính; `Ctrl-c` trong terminal có thể gửi SIGINT và làm ứng dụng kết thúc. Nếu cần ngăn chuyển tiếp signal:

```bash
docker attach --sig-proxy=false console-app
```

Tùy chọn này tắt việc proxy signal từ client qua attach. Nó không thay đổi cách ứng dụng xử lý signal được gửi từ nguồn khác.

### 3.3. Khi nào nên dùng attach?

`attach` phù hợp khi:

- Ứng dụng chính được thiết kế để nhận lệnh hoặc dữ liệu qua stdin.
- Cần nối lại một phiên console do tiến trình chính cung cấp.
- Muốn quan sát trực tiếp stdout/stderr của tiến trình chính trong khi tương tác.
- Cần tiếp tục làm việc với một tiến trình foreground đã được khởi chạy trước đó.

Không nên dùng `attach` để mở shell khi tiến trình chính là một web server hoặc ứng dụng nền không có giao diện dòng lệnh. Trong tình huống đó, dùng `exec` để mở shell hoặc chạy công cụ kiểm tra.

## 4. Dùng `docker exec`

### 4.1. Khởi chạy lệnh mới trong container

`docker exec` tạo một tiến trình mới trong container đang chạy. Ví dụ, mở shell tương tác:

```bash
docker exec -it web-api sh
```

Nếu image có Bash, có thể dùng:

```bash
docker exec -it web-api bash
```

`-i` giữ stdin mở; `-t` cấp pseudo-TTY. Kết hợp `-it` thường phù hợp cho shell tương tác. Shell này là tiến trình mới, có PID riêng trong PID namespace của container. Khi thoát shell bằng `exit`, tiến trình shell kết thúc nhưng tiến trình chính của container vẫn tiếp tục chạy.

Nếu image tối giản không có `sh` hoặc `bash`, lệnh sẽ thất bại vì executable không tồn tại. Một số image distroless được cố ý thiết kế không chứa shell hay công cụ quản trị. Khi đó, dùng executable có sẵn, log/metrics của ứng dụng, hoặc quy trình debug phù hợp với nền tảng; không giả định mọi image đều có Bash.

### 4.2. Chạy một lệnh rồi kết thúc

Không cần mở shell cho một tác vụ ngắn. Có thể chạy trực tiếp:

```bash
docker exec web-api ps aux
docker exec web-api cat /etc/os-release
docker exec web-api printenv
```

Lệnh được thực thi trong môi trường filesystem, namespace và cấu hình của container. Khi lệnh kết thúc, tiến trình do `exec` tạo cũng kết thúc; trạng thái của tiến trình chính không bị thay đổi chỉ vì lệnh exec hoàn tất.

### 4.3. Chạy lệnh ở user hoặc thư mục khác

Có thể chỉ định user và working directory cho tiến trình mới:

```bash
docker exec --user 10001 --workdir /app web-api id
docker exec --user app --workdir /app web-api ./healthcheck.sh
```

`--user` chọn user hoặc UID/GID để chạy lệnh. `--workdir` chọn thư mục làm việc cho tiến trình mới. Các giá trị này chỉ áp dụng cho lần exec đó, không thay đổi `USER` hoặc `WORKDIR` mặc định của image/container.

Có thể thêm biến môi trường riêng cho lệnh:

```bash
docker exec --env DIAGNOSTIC=1 web-api printenv DIAGNOSTIC
```

Biến được truyền cho tiến trình mới; lệnh này không cập nhật cấu hình môi trường của tiến trình chính hoặc các tiến trình đã chạy trước đó.

### 4.4. Chạy lệnh ở chế độ nền

Tùy chọn `-d` chạy lệnh exec ở chế độ detached:

```bash
docker exec -d web-api sh -c 'touch /tmp/exec-marker'
```

Docker trả quyền điều khiển về terminal trong khi tiến trình mới chạy trong container. Có thể dùng `docker exec` để chạy tác vụ bảo trì ngắn, nhưng cần cân nhắc việc quản lý output, trạng thái và vòng đời của tác vụ đó.

## 5. So sánh luồng I/O, TTY và signal

### 5.1. `-i` và `-t` có ý nghĩa gì?

Các cờ `-i` và `-t` thường xuất hiện cùng nhau nhưng đảm nhiệm hai việc khác nhau:

| Cờ | Ý nghĩa | Khi nào cần |
|---|---|---|
| `-i` / `--interactive` | Giữ stdin mở để có thể gửi dữ liệu vào tiến trình | Khi ứng dụng cần đọc input hoặc shell cần nhận lệnh |
| `-t` / `--tty` | Cấp pseudo-terminal cho tiến trình | Khi ứng dụng cần terminal, hiển thị prompt, xử lý phím điều khiển hoặc định dạng terminal |
| `-it` | Kết hợp stdin mở và pseudo-terminal | Khi mở shell tương tác bằng `docker exec -it` |

Với `docker attach`, các luồng stdin/stdout/stderr được nối từ cấu hình lúc tạo container. `attach` không thể tạo thêm một PTY mới cho tiến trình chính nếu container ban đầu không được tạo với TTY. Với `docker exec -t`, Docker cấp PTY riêng cho tiến trình mới được tạo.

### 5.2. Signal và Ctrl-C

Trong phiên attach, Docker mặc định proxy signal từ client đến tiến trình chính. Khi dùng terminal có TTY, `Ctrl-c` thường tạo SIGINT cho foreground process group và có thể làm ứng dụng chính dừng. `Ctrl-p`, `Ctrl-q` là chuỗi detach mặc định của Docker; nó ngắt phiên attach mà không gửi tín hiệu dừng tiến trình.

Trong phiên `docker exec -it`, `Ctrl-c` thường tác động đến tiến trình foreground trong PTY của lệnh exec, ví dụ shell hoặc lệnh đang chạy trong shell đó. Nó không đồng nghĩa với việc gửi SIGINT trực tiếp đến tiến trình chính của container. Tuy vậy, các tiến trình vẫn có thể gửi signal cho nhau nếu quyền và cấu hình cho phép.

Signal mà PID 1 nhận và cách PID 1 xử lý còn phụ thuộc ứng dụng, init process và cách container được khởi chạy. Không nên dùng `attach` rồi nhấn `Ctrl-c` như một cách chung để thoát terminal; hãy dùng chuỗi detach khi muốn rời phiên mà vẫn giữ container chạy.

## 6. Ví dụ thực tế: tương tác với web server

Chạy Nginx ở chế độ nền:

```bash
docker run -d --name web-demo -p 8080:80 nginx:alpine
```

### Xem output của tiến trình chính

```bash
docker attach web-demo
```

Nếu Nginx không xuất output liên tục ra stdout/stderr và không đọc stdin, phiên attach có thể gần như không hiển thị gì hữu ích. Để rời phiên mà vẫn giữ container chạy, dùng `Ctrl-p`, `Ctrl-q`. Nếu chỉ cần theo dõi log, lệnh phù hợp hơn là:

```bash
docker logs -f web-demo
```

`docker logs` đọc log mà container ghi ra stdout/stderr thông qua logging configuration; nó không kết nối stdin và không tạo shell.

### Mở shell để kiểm tra bên trong container

```bash
docker exec -it web-demo sh
```

Trong shell, có thể kiểm tra cấu hình hoặc tiến trình:

```sh
ps
ls -la /etc/nginx
nginx -t
```

Thoát shell:

```sh
exit
```

Sau khi thoát, kiểm tra container vẫn chạy:

```bash
docker ps --filter name=web-demo
```

Cuối cùng, dọn dẹp container thử nghiệm:

```bash
docker rm -f web-demo
```

Ví dụ cho thấy `exec` tạo tiến trình shell tạm thời để kiểm tra môi trường, trong khi Nginx vẫn là tiến trình chính quản lý vòng đời container.

## 7. Điều kiện và giới hạn của docker exec

`docker exec` chỉ chạy khi container đang ở trạng thái running. Nếu tiến trình chính kết thúc và container đã dừng, Docker không thể tạo thêm tiến trình exec trong container đó. Cần khởi động container lại trước, hoặc tạo container mới từ image theo quy trình phù hợp.

Tiến trình exec phụ thuộc vòng đời của container. Nếu container dừng, tiến trình exec đang chạy cũng bị kết thúc. Tiến trình exec không được lưu thành cấu hình lâu dài và không tự khởi động lại khi container được restart.

Một số giới hạn khác:

- Lệnh phải là executable có trong container hoặc đường dẫn hợp lệ; `docker exec` không tự mở shell để phân tích chuỗi lệnh.
- Nếu cần shell syntax như pipe, redirect hoặc biến môi trường, phải gọi shell rõ ràng, ví dụ `sh -c 'command1 | command2'`.
- `--env` chỉ thêm biến cho tiến trình exec mới, không sửa môi trường của PID 1.
- `--user` và `--workdir` chỉ áp dụng cho lệnh mới.
- Image tối giản có thể không có shell, `ps`, `curl`, `cat` hoặc package manager.
- Không nên dùng exec như quy trình triển khai cấu hình lâu dài; thay đổi trực tiếp bên trong container có thể mất khi container được thay thế bằng instance mới.

Ví dụ shell syntax:

```bash
docker exec web-api sh -c 'printenv | sort | head'
```

Nếu image không có `sh`, cần chọn một công cụ sẵn có hoặc thiết kế quy trình debug khác. Không nên mặc định cài thêm công cụ vào container production đang chạy vì điều đó làm môi trường khó tái lập.

## 8. Chẩn đoán sự cố bằng attach, exec và logs

| Nhu cầu | Lệnh nên dùng | Lý do |
|---|---|---|
| Theo dõi stdout/stderr của ứng dụng | `docker logs -f <container>` | Đọc log theo cấu hình logging mà không chiếm stdin |
| Nối lại console của tiến trình chính | `docker attach <container>` | Kết nối trực tiếp các luồng I/O của tiến trình chính |
| Mở shell để kiểm tra | `docker exec -it <container> sh` | Tạo shell mới với PTY và stdin tương tác |
| Chạy một lệnh chẩn đoán | `docker exec <container> <command>` | Chạy lệnh riêng mà không cần mở shell |
| Kiểm tra tiến trình | `docker exec <container> ps` | Tạo tiến trình công cụ để xem process list nếu image có `ps` |
| Xem trạng thái và cấu hình container | `docker inspect <container>` | Đọc metadata và trạng thái từ Docker Engine |

Một trình tự chẩn đoán thường dùng:

1. Dùng `docker ps -a` để kiểm tra container đang chạy hay đã dừng.
2. Dùng `docker logs --tail 100 <container>` để đọc log gần nhất.
3. Dùng `docker inspect <container>` để kiểm tra command, trạng thái, exit code và cấu hình.
4. Nếu container còn chạy và cần kiểm tra filesystem hoặc tiến trình, dùng `docker exec`.
5. Chỉ dùng `docker attach` khi cần tương tác với console của tiến trình chính.

Nếu container đã dừng, `docker logs` và `docker inspect` vẫn có thể hữu ích để điều tra. `docker exec` và `docker attach` yêu cầu container đang chạy. Nếu cần một môi trường debug riêng, có thể tạo container tạm từ cùng image hoặc dùng công cụ debug được tổ chức phê duyệt.

## 9. An toàn khi tương tác với container

Tương tác trực tiếp có thể làm thay đổi trạng thái ứng dụng. Trước khi attach hoặc exec vào môi trường quan trọng, hãy xác định đúng container, user, lệnh và tác động của input hoặc signal.

- Ưu tiên `docker logs` khi chỉ cần đọc output.
- Dùng `docker exec` với user ít quyền cần thiết; tránh chạy root nếu không cần.
- Không nhập lệnh phá hủy hoặc thay đổi dữ liệu trong phiên shell production nếu chưa hiểu tác động.
- Không dùng `docker attach` với `Ctrl-c` khi mục tiêu chỉ là đóng terminal; dùng chuỗi detach.
- Tránh mount hoặc đọc secret không liên quan trong quá trình debug.
- Ghi lại các thay đổi cần thiết vào Dockerfile, cấu hình hoặc pipeline để lần triển khai sau có thể tái lập.
- Hạn chế quyền truy cập Docker daemon vì người có quyền điều khiển daemon thường có thể tạo container với quyền truy cập rộng đến host.

`exec` là công cụ hỗ trợ vận hành và chẩn đoán, nhưng thay đổi thủ công bên trong một container đang chạy thường không phải thay đổi bền vững. Khi cần sửa ứng dụng, hãy cập nhật source, build image mới và triển khai phiên bản được quản lý.

## 10. Kết luận

`docker attach` kết nối terminal với stdin/stdout/stderr của tiến trình chính đã chạy trong container. Nó không tạo shell hoặc tiến trình ứng dụng mới; dữ liệu nhập vào được gửi đến stdin của tiến trình chính và signal có thể được proxy đến tiến trình đó. Chuỗi `Ctrl-p`, `Ctrl-q` mặc định giúp tách terminal mà không dừng container.

`docker exec` tạo một tiến trình mới trong container đang chạy. Đây là cách phù hợp để mở shell, chạy lệnh kiểm tra hoặc thực hiện tác vụ chẩn đoán độc lập. Các tùy chọn `-i`, `-t`, `-d`, `--user`, `--workdir` và `--env` điều chỉnh cách tiến trình mới được khởi chạy.

Chọn đúng lệnh giúp tương tác với ứng dụng mà không vô tình làm dừng tiến trình chính, đồng thời hỗ trợ quản lý vòng đời container, điều tra log và thực hiện thao tác vận hành có kiểm soát.
