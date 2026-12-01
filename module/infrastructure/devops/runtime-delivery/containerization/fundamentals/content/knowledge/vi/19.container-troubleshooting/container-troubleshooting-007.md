# Lệnh không tồn tại khi dùng base image tối giản hoặc distroless

Container dùng base image tối giản thường không có đầy đủ shell, package manager và các tiện ích quản trị như một máy Linux thông thường. Image distroless còn chủ động loại bỏ shell và hầu hết công cụ tương tác khỏi filesystem runtime, chỉ giữ thư viện cùng thành phần cần để chạy ứng dụng. Vì vậy, các lệnh quen thuộc như sh, bash, ls, ps, curl, cat hoặc apt có thể không tồn tại bên trong container.

Thông báo command not found trong môi trường này không nhất thiết cho thấy container bị hỏng. Có thể image đã được thiết kế đúng theo mục tiêu nhỏ gọn và giảm bề mặt tấn công. Cần phân biệt lệnh không có trong image, lệnh có nhưng không nằm trong PATH, file không có quyền thực thi, thiếu interpreter hoặc dynamic loader, sai kiến trúc CPU, và lỗi do cách gọi shell. Mỗi trường hợp cần cách chẩn đoán khác nhau.

Trong chương **Chẩn đoán các lỗi container thường gặp**, người học tìm hiểu cách phân tích lỗi từ cấu hình image, runtime và tiến trình đang chạy. Nội dung thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học thực hành đóng gói và chạy image, quản lý network, storage, tài nguyên, bảo mật và vòng đời triển khai.

## 1. Vì sao base image tối giản không có lệnh quen thuộc?

Image container không phải một bản cài Linux desktop hoặc server đầy đủ. Nó chỉ cần cung cấp filesystem, thư viện, runtime và executable cần thiết cho workload. Nhà phát triển image có thể chủ động loại bỏ những thành phần không phục vụ ứng dụng.

Các nhóm image thường gặp:

| Nhóm image | Đặc điểm | Công cụ có thể có |
|---|---|---|
| Full distribution | Gần với môi trường Linux đầy đủ | Shell, package manager, core utilities, công cụ quản trị |
| Slim/minimal | Loại bỏ tài liệu, cache và package không cần | Có thể còn shell hoặc một số tiện ích, nhưng không đầy đủ |
| Alpine | Dùng musl libc và BusyBox trong cấu hình phổ biến | BusyBox applets, sh, apk; không mặc định có mọi GNU utility |
| Distroless | Chỉ giữ runtime và thư viện cần thiết | Thường không có shell hoặc package manager |
| Scratch | Image rỗng làm nền | Chỉ có file được copy vào image |

Không nên suy luận chính xác công cụ có sẵn chỉ từ tên tag. Một image slim có thể không chứa curl; image Alpine có thể có sh nhưng không có bash; image distroless có thể chỉ chứa ứng dụng và thư viện runtime.

### 1.1. Vì sao distroless loại bỏ shell?

Shell và tiện ích quản trị rất hữu ích khi vận hành, nhưng cũng làm tăng số executable, thư viện và parser có thể bị khai thác. Image runtime nhỏ hơn có thể:

- Giảm số package và thành phần cần cập nhật bảo mật.
- Giảm bề mặt tấn công khi ứng dụng bị xâm nhập.
- Giảm kích thước image và thời gian truyền tải.
- Làm rõ executable thực sự cần để chạy workload.
- Hạn chế khả năng kẻ tấn công sử dụng công cụ có sẵn để thăm dò hoặc di chuyển trong môi trường.

Đổi lại, người vận hành không thể mặc định dùng lệnh docker exec -it app sh để mở shell. Việc quan sát cần dựa vào Docker host, telemetry của ứng dụng hoặc một môi trường debug riêng.

### 1.2. Distroless vẫn có thể chạy ứng dụng bình thường

Container không cần shell để chạy một executable. Runtime khởi chạy tiến trình được khai báo trong image hoặc trong lệnh tạo container. Ví dụ, một image Java distroless có thể chạy JVM trực tiếp:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/orders.jar"]
~~~

Docker gọi executable java cùng các đối số. Không cần /bin/sh -c nếu dùng exec form. Tiến trình Java vẫn có thể nhận signal, ghi log ra stdout/stderr và chạy ứng dụng như bình thường.

## 2. Phân biệt các dạng lỗi command not found

Thông báo lỗi phụ thuộc lệnh được gọi từ đâu và thành phần nào không tìm thấy executable.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| /bin/sh: curl: not found | Shell có, nhưng curl không được cài | Kiểm tra package và image contents |
| exec: sh: executable file not found in PATH | Docker không tìm thấy executable sh | Kiểm tra image có shell không và PATH |
| exec: /bin/bash: no such file or directory | Đường dẫn bash không tồn tại | Kiểm tra đúng đường dẫn và loại image |
| No such file or directory dù file được nhìn thấy | Có thể thiếu interpreter hoặc dynamic loader | Kiểm tra shebang, ELF interpreter và thư viện |
| Permission denied | File không có quyền thực thi, mount noexec hoặc chính sách chặn | Kiểm tra mode, mount options và security policy |
| Exec format error | Binary sai kiến trúc hoặc định dạng executable không được hỗ trợ | Kiểm tra kiến trúc image và binary |
| command not found chỉ trong script | PATH, shebang hoặc môi trường script khác với terminal | Kiểm tra script và môi trường thực thi |

Trước khi cài thêm công cụ, xác định chính xác lỗi phát sinh từ Docker CLI, shell trong container, entrypoint, script hay ứng dụng.

### 2.1. Shell báo command not found

Nếu container có shell và chạy:

~~~bash
docker exec app sh -c 'curl http://localhost:8080/health'
~~~

shell có thể trả về thông báo curl: not found nếu image không chứa curl hoặc thư mục chứa curl không nằm trong PATH. Đây là lỗi thiếu công cụ bên trong container; bản thân Docker daemon và container có thể vẫn hoạt động.

Nếu chỉ cần kiểm tra ứng dụng từ host, có thể dùng curl trên host hoặc một công cụ kiểm tra bên ngoài. Không nhất thiết phải thêm curl vào production image.

### 2.2. Docker không tìm thấy executable để chạy

Lệnh:

~~~bash
docker exec -it app sh
~~~

yêu cầu Docker tạo tiến trình sh bên trong container. Nếu image không có shell, Docker trả lỗi không tìm thấy executable. Lệnh docker exec không tự thêm shell và cũng không tải package vào container.

Có thể gọi executable đã tồn tại trực tiếp:

~~~bash
docker exec app java -version
docker exec app /app/bin/healthcheck
~~~

Lệnh này chỉ hoạt động nếu executable có trong container, quyền truy cập phù hợp và tiến trình/container còn ở trạng thái cho phép exec.

### 2.3. Shell builtin không phải executable độc lập

Một số lệnh như cd, export, alias hoặc ulimit là shell builtin. Docker không thể chạy chúng như executable độc lập:

~~~bash
docker exec app cd /app
~~~

Ngay cả khi image có shell, lệnh trên có thể thất bại vì không có executable tên cd. Nếu shell tồn tại, có thể gọi:

~~~bash
docker exec app sh -c 'cd /app && pwd'
~~~

Với distroless không có shell, cần thay thao tác bằng một executable có sẵn hoặc thực hiện từ công cụ bên ngoài phù hợp. Không giả định mọi chuỗi lệnh đều có thể được truyền trực tiếp cho docker exec.

## 3. Kiểm tra cấu hình image trước khi debug

Hãy xác định image, command và user mà container thực sự dùng. Các lệnh Docker CLI sau chạy từ host; chúng không yêu cầu shell bên trong image.

### 3.1. Xác định container và image

~~~bash
docker ps -a
docker inspect app
~~~

Lọc các trường quan trọng:

~~~bash
docker inspect -f 'image={{.Config.Image}} path={{.Path}} args={{json .Args}} user={{.Config.User}}' app
~~~

Kiểm tra thêm entrypoint, command và PATH trong cấu hình:

~~~bash
docker inspect -f 'entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}} env={{json .Config.Env}}' app
~~~

Output environment có thể chứa dữ liệu nhạy cảm nếu cấu hình image hoặc container không được quản lý đúng. Không gửi toàn bộ output vào log công khai.

### 3.2. Kiểm tra image metadata

~~~bash
docker image inspect example/orders-api:1.0
docker image history --no-trunc example/orders-api:1.0
~~~

Image inspect cho biết OS, architecture, Config.User, Entrypoint, Cmd và Env. History giúp xem các bước tạo image, nhưng không phải danh sách filesystem hoàn chỉnh và không chứng minh một executable có tồn tại ở layer cuối.

Nếu container được tạo từ tag có thể thay đổi, kiểm tra image ID và digest để chắc chắn đang điều tra đúng artifact:

~~~bash
docker inspect -f 'imageID={{.Image}}' app
docker image inspect -f 'id={{.Id}} digests={{json .RepoDigests}}' example/orders-api:1.0
~~~

### 3.3. Kiểm tra trạng thái và log

~~~bash
docker inspect -f 'status={{.State.Status}} exit={{.State.ExitCode}} error={{.State.Error}}' app
docker logs --timestamps app
~~~

docker logs đọc log do tiến trình container ghi ra stdout/stderr theo logging driver. Nếu ứng dụng ghi log riêng vào file, cần dùng cơ chế log của ứng dụng hoặc lấy file qua docker cp khi phù hợp.

## 4. Kiểm tra PATH và executable

Lỗi command not found có thể do executable không có trong image hoặc có nhưng không nằm trong PATH.

Nếu container có shell:

~~~bash
docker exec app sh -c 'printf "%s\n" "$PATH"'
docker exec app sh -c 'command -v java'
~~~

command -v là tiện ích shell để tra cứu lệnh. Nếu shell không tồn tại, dùng Docker inspect để xem biến môi trường đã cấu hình hoặc kiểm tra filesystem từ host.

### 4.1. Gọi bằng đường dẫn tuyệt đối

Nếu biết executable nằm ở đâu, gọi trực tiếp:

~~~bash
docker exec app /usr/bin/java -version
~~~

Nếu đường dẫn tuyệt đối chạy được nhưng tên lệnh không chạy được, kiểm tra PATH. PATH có thể khác giữa image, entrypoint script, docker exec và môi trường được ứng dụng tạo.

### 4.2. Không dựa vào which hoặc whereis

which, whereis và find cũng là công cụ có thể không tồn tại trong image tối giản. Khi thiếu chúng:

- Dùng docker inspect để kiểm tra cấu hình.
- Dùng docker cp để lấy file cần kiểm tra.
- Dùng công cụ debug bên ngoài có cùng filesystem hoặc dữ liệu cần quan sát.
- Dùng image debug phù hợp nếu cần shell và tiện ích.

Không nên cài một bộ công cụ đầy đủ vào production image chỉ để tra cứu một executable.

## 5. Lỗi do shebang hoặc interpreter bị thiếu

Script có thể tồn tại và có quyền thực thi nhưng vẫn báo not found khi interpreter ở dòng shebang không có trong image.

Ví dụ script:

~~~sh
#!/bin/bash
echo "starting"
~~~

Nếu image không có /bin/bash, chạy script có thể báo không tìm thấy file hoặc interpreter. Một số trường hợp lỗi được hiển thị là No such file or directory dù chính file script vẫn tồn tại.

Kiểm tra dòng đầu trên môi trường có công cụ:

~~~bash
head -n 1 start.sh
~~~

Nếu image không có head, lấy file bằng docker cp hoặc kiểm tra source trên host.

### 5.1. Shebang dùng đường dẫn tuyệt đối

Shebang thường chỉ rõ interpreter:

~~~sh
#!/bin/sh
~~~

hoặc:

~~~python
#!/usr/bin/env python3
~~~

Trong trường hợp thứ hai, cả /usr/bin/env và python3 phải tồn tại, đồng thời PATH phải chứa thư mục có Python. Image distroless thường không có các thành phần này nếu không được thêm có chủ đích.

### 5.2. CRLF trong script

Script được lưu với line ending CRLF có thể làm ký tự carriage return dính vào đường dẫn interpreter. Ví dụ kernel có thể cố tìm interpreter với ký tự CR ở cuối tên và báo không tìm thấy.

Kiểm tra trên host:

~~~bash
file start.sh
sed -n '1,3l' start.sh
~~~

Chuyển script sang LF trước khi build:

~~~bash
sed -i 's/\r$//' start.sh
~~~

Trong repository, có thể cấu hình .gitattributes để giữ line ending phù hợp cho shell script. Không dùng lệnh chuyển đổi một cách mù quáng với file nhị phân.

## 6. Lỗi thiếu dynamic loader hoặc thư viện native

Một executable ELF có thể tồn tại nhưng không chạy được vì dynamic loader mà binary yêu cầu không có trong image. Kernel có thể trả về No such file or directory, khiến người vận hành tưởng file executable bị thiếu.

Ví dụ binary được build trên hệ thống glibc nhưng đưa vào image chỉ có musl, hoặc binary yêu cầu một loader path không tồn tại. Tương tự, một thư viện shared object mà ứng dụng cần có thể không được copy vào runtime image.

Trên môi trường debug có công cụ phù hợp, kiểm tra:

~~~bash
file /app/server
readelf -l /app/server
ldd /app/server
~~~

readelf -l có thể cho biết ELF interpreter. ldd cần được sử dụng thận trọng và chỉ với binary tin cậy; không chạy công cụ này trên executable không rõ nguồn gốc trong môi trường nhạy cảm.

### 6.1. Khác biệt glibc và musl

Alpine thường dùng musl libc, trong khi nhiều binary Linux được build cho glibc. Một binary glibc có thể cần loader hoặc symbol không có trong Alpine. Không phải mọi binary build trên glibc đều chạy được trong image Alpine chỉ vì cùng kiến trúc CPU.

Giải pháp:

- Build ứng dụng trên base image tương thích với runtime.
- Dùng static linking khi phù hợp và đã đánh giá trade-off.
- Chọn runtime image có libc và thư viện đúng yêu cầu.
- Copy đầy đủ thư viện runtime cần thiết từ build stage theo cách có kiểm soát.
- Kiểm thử image cuối, không chỉ kiểm thử build stage.

### 6.2. Không copy executable đơn lẻ mà bỏ quên dependency

Một binary được copy từ builder sang scratch/distroless có thể cần shared libraries, CA certificates, timezone data hoặc file runtime khác. Build thành công không chứng minh runtime image đủ dependency.

Kiểm tra dependency ở build stage, tạo danh sách thư viện cần thiết và xác minh trong image cuối. Với ngôn ngữ có runtime riêng như Java, Node.js hoặc .NET, cần copy đúng runtime hoặc chọn base image đã cung cấp runtime tương ứng.

## 7. Lỗi kiến trúc và quyền thực thi

### 7.1. Sai kiến trúc CPU

Image hoặc executable có thể được build cho amd64 nhưng chạy trên host arm64, hoặc ngược lại. Một số trường hợp Docker hỗ trợ emulation qua QEMU/binfmt, nhưng không phải host nào cũng được cấu hình và hiệu năng có thể khác.

Kiểm tra:

~~~bash
docker image inspect -f '{{.Os}}/{{.Architecture}}' example/orders-api:1.0
docker version
docker info
~~~

Nếu có quyền truy cập binary trong môi trường debug:

~~~bash
file /app/server
~~~

Dùng manifest multi-platform và build/pull đúng platform. Khi cần chỉ định rõ:

~~~bash
docker buildx build --platform linux/amd64,linux/arm64 -t example/orders-api:1.0 .
~~~

Đảm bảo buildx builder và dependency hỗ trợ các target đã chọn.

### 7.2. Thiếu quyền thực thi

File có thể tồn tại nhưng thiếu bit execute:

~~~bash
chmod 755 /app/healthcheck
~~~

Thao tác chmod cần thực hiện ở build stage hoặc trên file nguồn phù hợp. Nếu file được mount từ host, quyền và filesystem options của host cũng ảnh hưởng.

### 7.3. Mount với tùy chọn noexec

Một thư mục được mount với tùy chọn noexec có thể không cho phép thực thi binary từ mount đó. Nếu executable nằm trong bind mount hoặc volume, cần kiểm tra mount options và chính sách host. Không gỡ noexec trên một mount nhạy cảm chỉ để làm cho lệnh chạy; chuyển executable vào image hoặc dùng một vị trí được phép thực thi theo thiết kế.

## 8. Dockerfile và shell form trong image tối giản

Dockerfile hỗ trợ shell form và exec form cho CMD, ENTRYPOINT và RUN. Hai dạng có hành vi khác nhau.

### 8.1. Shell form

Ví dụ:

~~~dockerfile
CMD java -jar /app/orders.jar
~~~

Shell form thường được thực thi qua shell mặc định của image, chẳng hạn /bin/sh -c trên Linux. Nếu image không có shell, lệnh có thể thất bại khi container khởi động.

ENTRYPOINT shell form cũng có cùng vấn đề:

~~~dockerfile
ENTRYPOINT java -jar /app/orders.jar
~~~

Với base image distroless hoặc scratch, tránh giả định /bin/sh tồn tại.

### 8.2. Exec form

Ví dụ:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/orders.jar"]
~~~

Exec form yêu cầu runtime gọi trực tiếp executable và truyền arguments. Nó không cần shell để phân tích chuỗi lệnh, đồng thời giúp tiến trình ứng dụng nhận signal trực tiếp hơn khi trở thành PID 1 trong container.

Đây thường là lựa chọn phù hợp cho image runtime tối giản.

### 8.3. RUN cũng cần shell nếu dùng shell form

Trong Dockerfile:

~~~dockerfile
RUN apt-get update && apt-get install -y curl
~~~

Docker thường thực thi shell form qua shell của build stage. Nếu base image của stage không có /bin/sh hoặc package manager, lệnh sẽ thất bại ngay lúc build.

Tách build stage dùng công cụ cần thiết khỏi runtime stage tối giản:

~~~dockerfile
FROM debian:bookworm-slim AS build
WORKDIR /src
RUN apt-get update && apt-get install -y --no-install-recommends build-essential
COPY . .
RUN make

FROM gcr.io/distroless/base-debian12
COPY --from=build /src/out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
~~~

Ví dụ minh họa: stage build có shell và toolchain; stage runtime chỉ nhận binary cùng dependency cần thiết. Chọn đúng distroless variant cho binary và thư viện mà ứng dụng cần.

### 8.4. Khi cần shell để ghép lệnh

Không thể viết cú pháp shell như pipe, redirect, variable expansion hoặc && trong exec form mà mong Docker tự phân tích:

~~~dockerfile
CMD ["echo", "hello", "&&", "echo", "world"]
~~~

Ví dụ này truyền && như một đối số cho chương trình echo; nó không chạy hai lệnh. Nếu thật sự cần shell, image phải có shell và có thể dùng:

~~~dockerfile
CMD ["/bin/sh", "-c", "echo hello && exec java -jar /app/orders.jar"]
~~~

Với distroless, thiết kế entrypoint thành một executable riêng hoặc để ứng dụng tự xử lý chức năng khởi động. Không thêm shell chỉ để tiện viết một chuỗi command nếu có thể dùng exec form.

## 9. Chẩn đoán từ Docker host khi container không có shell

Nhiều thao tác quan sát không cần sh, bash, ps hoặc curl trong image.

| Nhu cầu | Lệnh từ host |
|---|---|
| Xem container | docker ps -a |
| Xem cấu hình và state | docker inspect app |
| Xem log stdout/stderr | docker logs app |
| Xem tiến trình | docker top app |
| Xem mức dùng tài nguyên | docker stats app |
| Xem event vòng đời | docker events --filter container=app |
| Xem image metadata | docker image inspect IMAGE |
| Xem lịch sử layer | docker image history --no-trunc IMAGE |
| Sao chép file ra host | docker cp app:/app/config.yaml ./config.yaml |

### 9.1. Xem process bằng docker top

~~~bash
docker top app
~~~

Docker CLI yêu cầu daemon cung cấp danh sách tiến trình của container. Lệnh này hữu ích khi image không có ps. Output phụ thuộc hệ điều hành host và runtime; nó không thay thế công cụ quan sát thread hoặc profiling chi tiết.

### 9.2. Xem log mà không cần cat

~~~bash
docker logs --timestamps --tail 200 app
~~~

Nếu ứng dụng ghi log ra stdout/stderr, Docker logs có thể đọc trực tiếp từ host. Nếu ứng dụng chỉ ghi file bên trong container, cần xác định đường dẫn qua cấu hình ứng dụng hoặc lấy file bằng docker cp khi phù hợp.

### 9.3. Sao chép file ra host

~~~bash
docker cp app:/app/config.yaml ./config.yaml
~~~

docker cp hoạt động qua Docker daemon và không yêu cầu lệnh cp trong container. Có thể sao chép từ container đang chạy hoặc đã dừng, nếu file còn tồn tại trong filesystem của container. Hãy bảo vệ file được lấy ra vì nó có thể chứa secret.

## 10. Dùng debug container riêng

Khi cần shell, ps, curl, strace hoặc công cụ chẩn đoán khác, có thể chạy một container debug riêng chứa các tiện ích cần thiết. Cách này giữ image production nhỏ gọn và tránh cài package vào container đang chạy.

Debug container cần được chọn theo OS, kiến trúc, libc và dữ liệu cần quan sát. Một image BusyBox hoặc Alpine có thể phù hợp cho kiểm tra cơ bản; công cụ chuyên sâu có thể cần image debug được tổ chức xây dựng và quét bảo mật.

### 10.1. Chia sẻ network namespace

Nếu cần kiểm tra network namespace của container đang chạy:

~~~bash
docker run --rm -it \
  --network container:app \
  nicolaka/netshoot
~~~

Debug container chia sẻ network namespace của container app, nên có thể quan sát interface, route và kết nối trong cùng namespace bằng công cụ có sẵn trong image debug. Image debug cần được tin cậy và có quyền phù hợp.

Lệnh này không chia sẻ filesystem hoặc PID namespace của target. Nó chỉ chia sẻ network namespace theo tùy chọn đã khai báo.

### 10.2. Chia sẻ PID namespace

Nếu cần quan sát process trong PID namespace của container:

~~~bash
docker run --rm -it \
  --pid=container:app \
  busybox:1.36 \
  sh
~~~

Debug container dùng PID namespace của app. Công cụ ps trong BusyBox có thể nhìn thấy các process thuộc namespace được chia sẻ, tùy cấu hình /proc và quyền. Lệnh này không tự chia sẻ mount namespace hoặc root filesystem của target.

### 10.3. Chia sẻ volume ở chế độ chỉ đọc

Nếu dữ liệu cần kiểm tra nằm trong named volume hoặc mount mà Docker có thể chia sẻ qua --volumes-from, có thể gắn các volume của target vào debug container:

~~~bash
docker run --rm -it \
  --volumes-from app:ro \
  busybox:1.36 \
  sh
~~~

--volumes-from app:ro gắn các volume được khai báo cho container app vào debug container ở chế độ chỉ đọc. Điều này không có nghĩa debug container nhìn thấy toàn bộ root filesystem của app. Bind mount và volume cần được kiểm tra theo đúng cấu hình, quyền truy cập và hành vi runtime.

### 10.4. Chia sẻ nhiều namespace có chủ đích

Có thể kết hợp network và PID namespace:

~~~bash
docker run --rm -it \
  --network container:app \
  --pid=container:app \
  busybox:1.36 \
  sh
~~~

Chỉ chia sẻ namespace cần cho nhiệm vụ. Debug container có thể quan sát nhiều thông tin hơn về workload; không dùng cách này với container không tin cậy hoặc môi trường production nếu chưa đánh giá quyền và dữ liệu bị lộ.

### 10.5. Debug container không tự có root filesystem của target

Một debug container chạy BusyBox không nhìn thấy toàn bộ filesystem hợp nhất của container distroless chỉ vì nó chia sẻ PID hoặc network namespace. Nếu cần kiểm tra file trong root filesystem target:

- Dùng docker cp để lấy đúng file cần kiểm tra.
- Dùng docker export để xuất filesystem hợp nhất của container và phân tích trên host.
- Dùng công cụ debug được nền tảng hỗ trợ nếu có khả năng gắn vào mount namespace.
- Tạo một debug build có cùng artifact ứng dụng và công cụ bổ sung trong môi trường kiểm thử.

Không gắn mount namespace hoặc host root tùy tiện chỉ để có shell. Các thao tác như nsenter cần quyền host rất cao và phải được thực hiện theo quy trình quản trị.

## 11. Các cách kiểm tra filesystem từ host

### 11.1. Dùng docker cp

Lấy một file:

~~~bash
docker cp app:/app/server ./server
docker cp app:/etc/ssl/certs/ca-certificates.crt ./ca-certificates.crt
~~~

Lấy một thư mục:

~~~bash
docker cp app:/app/config ./config-copy
~~~

docker cp không yêu cầu executable trong image. Khi lấy dữ liệu ra, kiểm tra quyền truy cập và xóa bản sao sau khi điều tra theo chính sách.

### 11.2. Dùng docker export

Có thể xuất filesystem hợp nhất của container:

~~~bash
docker export app -o app-rootfs.tar
mkdir -p app-rootfs
tar -xf app-rootfs.tar -C app-rootfs
~~~

docker export tạo archive filesystem của container. Nội dung của volume mount không được xuất như một phần filesystem container; đường dẫn mount có thể xuất rỗng hoặc không phản ánh dữ liệu volume thực tế. Không dùng export để sao lưu volume.

Archive có thể chứa cấu hình, credential hoặc dữ liệu runtime nhạy cảm. Lưu và phân tích ở nơi giới hạn quyền truy cập.

### 11.3. Dùng docker save để xem image layers

~~~bash
docker save -o app-image.tar example/orders-api:1.0
mkdir -p app-image
tar -xf app-image.tar -C app-image
~~~

docker save xuất image cùng metadata và layer. Có thể phân tích các layer để xác định file nào được thêm vào image. Khác với docker export, đây là thao tác trên image và giữ cấu trúc layer. Nếu chỉ cần kiểm tra filesystem cuối của container, chọn công cụ phù hợp với câu hỏi.

## 12. Dùng debug variant của distroless

Một số repository distroless cung cấp tag debug có BusyBox và công cụ cơ bản, chẳng hạn biến thể debug của base image tương ứng. Tag debug hữu ích để tái hiện lỗi cần shell hoặc tiện ích, nhưng cần chọn đúng family và phiên bản gần nhất với runtime image.

Ví dụ minh họa Dockerfile:

~~~dockerfile
FROM gcr.io/distroless/base-debian12:debug AS debug
WORKDIR /app
COPY --from=build /out/server /app/server
ENTRYPOINT ["/busybox/sh"]

FROM gcr.io/distroless/base-debian12
COPY --from=build /out/server /app/server
USER 65532:65532
ENTRYPOINT ["/app/server"]
~~~

Tag, đường dẫn BusyBox và nội dung debug variant phụ thuộc repository và phiên bản image. Kiểm tra tài liệu của image đang dùng trước khi dựa vào một đường dẫn cố định.

Debug variant không phải image production. Nó có thêm công cụ, có thể có bề mặt tấn công và package khác. Không deploy tag debug chỉ để giải quyết một lỗi lệnh không tồn tại.

### 12.1. Giữ artifact ứng dụng giống nhau

Để debug có ý nghĩa, debug image nên dùng cùng binary, cấu hình không nhạy cảm và dependency runtime với production image. Nếu debug variant khác libc, base OS hoặc thư viện, lỗi có thể không tái hiện hoặc tạo ra hành vi khác.

Tốt hơn là tạo các target runtime và debug từ cùng build stage, gắn commit và version rõ ràng, rồi quét cả hai artifact. Không đưa secret production vào debug image.

## 13. Khi nào nên thêm công cụ vào image?

Không phải mọi công cụ đều phải bị loại khỏi image. Quyết định phụ thuộc chức năng runtime và yêu cầu vận hành.

| Nhu cầu | Cách xử lý thường phù hợp |
|---|---|
| Ứng dụng cần shell script khởi động | Dùng base image có shell hoặc viết entrypoint executable riêng |
| Health check cần kiểm tra endpoint | Dùng healthcheck executable có sẵn hoặc probe bên ngoài |
| Chỉ cần xem log | Ghi log ra stdout/stderr và dùng docker logs |
| Cần quan sát process | Dùng docker top từ host |
| Cần kiểm tra network sâu | Dùng debug container chia sẻ network namespace |
| Cần kiểm tra file | Dùng docker cp hoặc export filesystem |
| Cần chẩn đoán thường xuyên trong runtime | Cân nhắc công cụ tối thiểu, được kiểm soát và quét trong image |
| Cần debug tạm thời | Dùng debug image hoặc môi trường debug riêng |

Nếu một công cụ là dependency thực sự của ứng dụng khi chạy, đưa nó vào runtime image có thể hợp lý. Nếu chỉ dùng trong phát triển hoặc điều tra, giữ nó ở build/debug stage thường giảm bề mặt runtime.

## 14. Health check không nên phụ thuộc công cụ không có trong image

Một lỗi thường gặp là khai báo health check dùng curl trong image không có curl:

~~~dockerfile
HEALTHCHECK CMD curl -f http://localhost:8080/health || exit 1
~~~

Nếu curl không tồn tại, health check luôn thất bại dù ứng dụng vẫn phục vụ request. Cần chọn một trong các cách:

- Dùng executable health check được build vào image.
- Dùng công cụ sẵn có và đã xác minh trong đúng image.
- Để nền tảng bên ngoài thực hiện HTTP/TCP probe.
- Cho ứng dụng cung cấp endpoint hoặc cơ chế readiness phù hợp.

Ví dụ dùng executable riêng:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD ["/app/healthcheck"]
~~~

File /app/healthcheck phải tồn tại, có quyền thực thi, đúng kiến trúc và đủ dependency. Docker health check không tự cung cấp shell hoặc curl.

### 14.1. Readiness và liveness là hai câu hỏi khác nhau

Một liveness check xác định tiến trình còn hoạt động đủ để tiếp tục chạy hay không. Readiness xác định ứng dụng đã sẵn sàng nhận traffic hay chưa. Một executable health check có thể trả hai kết quả khác nhau tùy endpoint và logic.

Không dùng một lệnh ps hoặc kiểm tra sự tồn tại của PID để kết luận ứng dụng sẵn sàng. Process có thể còn sống nhưng đang khởi tạo, mất kết nối database hoặc không phục vụ được request.

## 15. Các tình huống thực tế

### 15.1. docker exec app sh thất bại trên distroless

Triệu chứng:

~~~text
exec: "sh": executable file not found in $PATH
~~~

Phân tích:

- Image không chứa shell.
- Container có thể vẫn đang chạy ứng dụng bình thường.
- docker exec cần executable thực sự trong image.

Cách xử lý:

~~~bash
docker inspect app
docker logs --tail 100 app
docker top app
~~~

Nếu cần network inspection, dùng debug container chia sẻ network namespace. Nếu cần file, dùng docker cp. Không rebuild production image với bash chỉ để mở một phiên shell tạm thời.

### 15.2. Health check báo unhealthy vì thiếu curl

Triệu chứng: container chạy nhưng health status chuyển sang unhealthy; log health check báo curl không tồn tại.

Phân tích:

- Docker thực thi health check trong môi trường container.
- Lệnh health check tham chiếu executable không có trong image.
- Kết quả không phản ánh chính xác tình trạng ứng dụng.

Cách xử lý:

- Thay health check bằng executable đã có hoặc được build cùng ứng dụng.
- Hoặc dùng probe bên ngoài nếu nền tảng hỗ trợ.
- Kiểm tra lại bằng docker inspect và log health check.

### 15.3. Script khởi động tồn tại nhưng không chạy

Triệu chứng: Docker báo no such file or directory cho /app/start.sh.

Kiểm tra:

- File có thật trong image không?
- Shebang trỏ tới /bin/sh hoặc /bin/bash có tồn tại không?
- File có line ending CRLF không?
- File có bit execute không?
- Filesystem có mount noexec không?

Với image distroless, có thể thay shell script bằng một chương trình launcher được biên dịch hoặc gọi ứng dụng trực tiếp bằng exec form.

### 15.4. Binary có trong image nhưng không khởi chạy

Triệu chứng: đường dẫn executable tồn tại nhưng kernel trả No such file or directory hoặc Exec format error.

Kiểm tra từ build/debug environment:

- ELF interpreter và dynamic loader.
- Shared library dependency.
- CPU architecture.
- File format và quyền thực thi.

Build lại trên nền tảng tương thích hoặc chọn runtime image chứa đúng loader/library.

## 16. Quy trình chẩn đoán có hệ thống

1. Ghi lại nguyên văn lỗi, lệnh đã chạy và nơi phát sinh lỗi.
2. Xác nhận Docker context, container ID, image ID và trạng thái container.
3. Kiểm tra Entrypoint, Cmd, User, Env và Path bằng docker inspect.
4. Xác định image family: full, slim, Alpine, distroless hay scratch.
5. Xác định executable cần gọi có thực sự nằm trong image không.
6. Kiểm tra PATH và thử đường dẫn tuyệt đối nếu có thể.
7. Nếu file tồn tại, kiểm tra quyền execute, shebang, line ending và interpreter.
8. Nếu binary vẫn không chạy, kiểm tra kiến trúc, dynamic loader và shared libraries.
9. Dùng docker logs, docker top, docker stats và docker events để quan sát từ host.
10. Khi cần shell/công cụ, chạy debug container riêng và chỉ chia sẻ namespace hoặc volume cần thiết.
11. Nếu cần kiểm tra root filesystem, dùng docker cp hoặc export phù hợp.
12. Sửa Dockerfile, entrypoint hoặc health check; build lại và kiểm tra image cuối.

## 17. Lỗi thường gặp và cách xử lý

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| sh hoặc bash không tồn tại | Image tối giản/distroless | Dùng exec form, executable có sẵn hoặc debug container |
| curl/wget không tồn tại | Công cụ mạng không được cài | Dùng host hoặc debug image; không thêm nếu runtime không cần |
| apt/apk không tồn tại | Image không có package manager hoặc dùng distro khác | Cài dependency trong build stage phù hợp |
| Lệnh có trong image nhưng không tìm thấy | PATH không chứa thư mục executable | Dùng đường dẫn tuyệt đối hoặc sửa PATH |
| Script không chạy dù file tồn tại | Thiếu interpreter, CRLF hoặc thiếu quyền execute | Kiểm tra shebang, line ending và mode |
| Binary báo No such file or directory | Thiếu ELF loader hoặc dependency | Kiểm tra ELF interpreter và shared library |
| Binary báo Exec format error | Sai kiến trúc hoặc định dạng | Build đúng platform hoặc dùng multi-platform image |
| Health check luôn unhealthy | Health check gọi công cụ không có | Dùng executable phù hợp hoặc probe ngoài |
| docker exec không chạy shell builtin | Builtin không phải executable độc lập | Dùng shell nếu có hoặc thay bằng executable |
| Debug container không thấy file của target | Chỉ chia sẻ PID/network namespace, không chia sẻ root filesystem | Dùng docker cp, volume mount hoặc cơ chế debug phù hợp |

## 18. Nguyên tắc thiết kế image để dễ vận hành

- Dùng exec form cho ENTRYPOINT và CMD trong runtime image tối giản.
- Không viết health check phụ thuộc curl, wget, shell hoặc ps nếu image không có chúng.
- Ghi log ứng dụng ra stdout/stderr hoặc tích hợp logging driver.
- Cung cấp endpoint health/readiness có ngữ nghĩa rõ ràng.
- Giữ image production chỉ chứa runtime dependency cần thiết.
- Dùng build stage đầy đủ công cụ và runtime stage tối giản.
- Tạo debug variant riêng khi cần công cụ tương tác.
- Giữ binary, libc, loader và architecture tương thích.
- Không mount Docker socket hoặc host root chỉ để debug.
- Ghi lại image digest, command, user và cấu hình runtime để điều tra tái lập.

## 19. Checklist trước khi phát hành

- Đã xác định chính xác executable và interpreter mà container cần.
- Entrypoint/CMD dùng dạng phù hợp với image; không yêu cầu shell nếu image không có.
- Health check chỉ gọi executable có thật và đã kiểm tra trong image cuối.
- Binary đúng kiến trúc, loader và shared libraries.
- Script có shebang hợp lệ, LF line ending và quyền thực thi.
- PATH được kiểm tra hoặc command dùng đường dẫn tuyệt đối.
- Runtime image không cần package manager để vận hành.
- Có cách xem log, trạng thái và process từ Docker host.
- Có debug image/toolbox riêng được quản lý và quét bảo mật.
- Debug container chỉ chia sẻ namespace/volume cần thiết.
- Không dùng debug tag làm production image.
- Không cấp privileged, host root hoặc Docker socket chỉ để khắc phục thiếu công cụ.

## 20. Nguyên tắc kết luận

Image tối giản và distroless có thể không chứa shell, package manager hoặc các lệnh quản trị quen thuộc. Command not found vì vậy thường phản ánh thiết kế image, PATH hoặc executable được gọi; nó không tự chứng minh ứng dụng bị lỗi. Hãy phân biệt lỗi shell, lỗi docker exec, thiếu interpreter, dynamic loader, thư viện, quyền thực thi và kiến trúc binary.

Khi container không có shell, vẫn có thể chẩn đoán từ Docker host bằng inspect, logs, top, stats, events và cp. Nếu cần công cụ tương tác, dùng debug container riêng, chia sẻ đúng namespace hoặc volume cần thiết và hiểu rằng debug container không tự nhìn thấy root filesystem của target. Giữ runtime image nhỏ gọn, dùng exec form, thiết kế health check không phụ thuộc công cụ vắng mặt và kiểm thử image cuối trên đúng nền tảng triển khai.
