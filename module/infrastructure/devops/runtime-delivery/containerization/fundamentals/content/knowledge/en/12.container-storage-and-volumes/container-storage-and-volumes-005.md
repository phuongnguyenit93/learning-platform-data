# Bind mount thư mục host và lựa chọn đường dẫn an toàn

Bind mount cho phép gắn một file hoặc thư mục có sẵn trên máy host vào một đường dẫn bên trong container. Ứng dụng trong container đọc và ghi trực tiếp trên dữ liệu ở đường dẫn nguồn của host, vì vậy thay đổi có thể xuất hiện ngay ở cả hai phía. Cơ chế này hữu ích khi phát triển ứng dụng, chia sẻ cấu hình, truy cập dữ liệu đầu vào hoặc ghi kết quả ra thư mục host. Tuy nhiên, bind mount cũng trao cho container quyền truy cập vào một phần filesystem của host; chọn sai đường dẫn hoặc cấp quyền ghi quá rộng có thể làm hỏng dữ liệu hoặc lộ thông tin nhạy cảm.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này giải thích cách bind mount hoạt động, cách chọn source path an toàn, cách phân biệt cú pháp --mount và -v, quản lý quyền truy cập, cấu hình Docker Compose và xử lý khác biệt giữa Docker Engine, Docker Desktop cùng remote daemon.

## 1. Bind mount là gì?

Bind mount gắn một đường dẫn cụ thể trên host vào một đường dẫn trong container. Đường dẫn host được gọi là **source**, còn đường dẫn bên trong container là **target** hoặc **destination**.

~~~text
Máy host
+-------------------------------------+
| /srv/app-data                       |
|   uploads/                           |
|   reports/                           |
|   config.yml                         |
+------------------|------------------+
                   |
                   | bind mount
                   v
Container
+-------------------------------------+
| /app/data                            |
|   uploads/                           |
|   reports/                           |
|   config.yml                         |
|                                      |
| Ứng dụng đọc/ghi tại /app/data       |
+-------------------------------------+
~~~

Ví dụ, thư mục /srv/app-data trên host được gắn vào /app/data trong container. Khi ứng dụng tạo file /app/data/result.json, file thực tế xuất hiện tại /srv/app-data/result.json trên host.

Đặc điểm của bind mount:

- Source là đường dẫn cụ thể trên filesystem của host.
- Dữ liệu không được sao chép vào writable layer của container.
- Thay đổi từ host và container được phản ánh trên cùng dữ liệu.
- Dữ liệu ở source vẫn tồn tại khi container bị xóa.
- Container có thể sửa hoặc xóa dữ liệu host nếu mount có quyền ghi và user trong container được host filesystem cho phép.
- Mount có thể là read-write hoặc read-only.

Bind mount khác với Docker volume. Volume được Docker quản lý trong vùng lưu trữ của Docker và có vòng đời độc lập với một đường dẫn dự án cụ thể. Bind mount phù hợp khi cần truy cập trực tiếp một thư mục hoặc file đã tồn tại trên host, chẳng hạn source code, cấu hình hoặc dữ liệu trao đổi với công cụ bên ngoài.

## 2. Phân biệt source path và target path

Trong lệnh Docker, thứ tự của hai đường dẫn rất quan trọng:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app-data,target=/app/data \
  alpine:3.20 \
  ls -la /app/data
~~~

- **source=/srv/app-data** là đường dẫn trên host mà Docker daemon có thể truy cập.
- **target=/app/data** là đường dẫn bên trong container.
- **type=bind** yêu cầu Docker gắn trực tiếp source path vào target path.

Target thường là đường dẫn tuyệt đối trong container. Chọn target theo cấu trúc ứng dụng, ví dụ /app/data cho dữ liệu, /app/config cho cấu hình hoặc /workspace cho source code.

Không nên dùng cùng một thư mục host cho nhiều loại dữ liệu không liên quan. Tách riêng thư mục cấu hình, dữ liệu đầu vào, kết quả và log giúp giới hạn quyền truy cập và giảm nguy cơ một tiến trình ghi nhầm vào dữ liệu khác.

## 3. Dùng --mount để khai báo bind mount rõ ràng

Docker hỗ trợ cú pháp mount tường minh:

~~~text
--mount type=bind,source=HOST_PATH,target=CONTAINER_PATH
~~~

Ví dụ gắn thư mục dữ liệu:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app-data,target=/app/data \
  my-app:1.0
~~~

Gắn thư mục cấu hình chỉ đọc:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app-config,target=/app/config,readonly \
  my-app:1.0
~~~

Gắn một file cấu hình:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app-config/app.yml,target=/etc/my-app/app.yml,readonly \
  my-app:1.0
~~~

Ưu điểm của --mount:

- Chỉ rõ loại mount, source và target.
- Dễ đọc khi lệnh có nhiều tùy chọn.
- Báo lỗi nếu source path không tồn tại, giúp phát hiện lỗi đường dẫn sớm.
- Có thể khai báo thuộc tính như readonly và bind propagation.

Với bind mount, Docker không tự tạo source path bị thiếu khi dùng --mount. Hãy tạo thư mục hoặc file trên host trước khi chạy container. Hành vi này giúp tránh vô tình gắn nhầm một thư mục rỗng do sai tên đường dẫn.

## 4. Dùng cú pháp -v và hiểu khác biệt khi source chưa tồn tại

Cú pháp ngắn:

~~~text
-v HOST_PATH:CONTAINER_PATH[:OPTIONS]
~~~

Ví dụ:

~~~bash
docker run --rm \
  -v /srv/app-data:/app/data \
  my-app:1.0
~~~

Gắn read-only:

~~~bash
docker run --rm \
  -v /srv/app-config:/app/config:ro \
  my-app:1.0
~~~

Điểm khác biệt quan trọng là cách xử lý source path không tồn tại:

| Trường hợp | --mount type=bind | -v |
|---|---|---|
| Source path đã tồn tại | Gắn source vào target | Gắn source vào target |
| Source path không tồn tại | Báo lỗi | Thường tạo một thư mục trên host tại source path |
| Thuộc tính read-only | Dùng readonly | Dùng hậu tố :ro |
| Khả năng đọc cú pháp | Tường minh, dễ mở rộng | Ngắn gọn, nhưng dễ nhầm thứ tự và dấu phân cách |

Ví dụ sau có thể tạo ra thư mục ngoài ý muốn:

~~~bash
docker run --rm \
  -v /srv/app-confgi:/app/config \
  my-app:1.0
~~~

Nếu đường dẫn /srv/app-confgi bị gõ sai, Docker có thể tạo thư mục mới thay vì báo lỗi. Ứng dụng có thể khởi động với cấu hình rỗng hoặc ghi dữ liệu vào sai vị trí. Với đường dẫn quan trọng, nên kiểm tra source trước và ưu tiên --mount để lỗi được phát hiện ngay.

## 5. Chọn đường dẫn host an toàn

Source path cần được chọn có chủ đích. Nên tạo một thư mục riêng cho ứng dụng hoặc dự án, ví dụ:

~~~text
/srv/my-app/
  config/
  data/
  exports/
  logs/
~~~

Các nguyên tắc lựa chọn:

1. Dùng đường dẫn tuyệt đối để tránh phụ thuộc working directory của shell hoặc công cụ chạy Docker.
2. Dùng thư mục chuyên biệt cho đúng ứng dụng và đúng mục đích.
3. Chỉ mount thư mục con cần thiết, không mount toàn bộ filesystem hoặc thư mục home nếu không có lý do rõ ràng.
4. Xác nhận source path tồn tại và đúng kiểu file/thư mục trước khi chạy.
5. Kiểm tra symlink và canonical path để chắc chắn đường dẫn thực tế vẫn nằm trong vùng dữ liệu được phép.
6. Chọn read-only nếu container chỉ cần đọc.
7. Không mount file chứa credential, SSH private key, Docker config hoặc dữ liệu cá nhân vào container nếu ứng dụng không thực sự cần.
8. Không dùng thư mục dùng chung có quyền ghi rộng cho nhiều ứng dụng không liên quan.

Trên Linux, có thể chuẩn hóa đường dẫn và kiểm tra:

~~~bash
mkdir -p /srv/my-app/data
realpath /srv/my-app/data
test -d /srv/my-app/data
~~~

Nếu source path được tạo từ biến hoặc dữ liệu đầu vào, không nối chuỗi tùy tiện rồi mount. Hãy kiểm tra đường dẫn sau khi chuẩn hóa và xác nhận nó nằm trong thư mục gốc được cho phép. Việc kiểm tra chuỗi bắt đầu bằng một prefix đơn giản không đủ để chống path traversal hoặc symlink trỏ ra ngoài vùng dữ liệu.

Tránh dùng các source path rộng như /, /etc, /var/run, /root hoặc toàn bộ thư mục người dùng. Mount các vùng này có thể làm lộ cấu hình hệ thống, credential, socket quản trị hoặc cho phép container sửa đổi host.

## 6. Đường dẫn tương đối và đường dẫn tuyệt đối

Đường dẫn tương đối phụ thuộc thư mục làm việc tại thời điểm gọi Docker CLI. Ví dụ:

~~~bash
docker run --rm \
  --mount type=bind,source=./data,target=/app/data \
  my-app:1.0
~~~

Để lệnh dễ tái lập, nên chuyển source thành đường dẫn tuyệt đối:

~~~bash
SOURCE_PATH="$(cd ./data && pwd)"
docker run --rm \
  --mount "type=bind,source=$SOURCE_PATH,target=/app/data" \
  my-app:1.0
~~~

Ví dụ trên dành cho shell kiểu POSIX và giả định thư mục data đã tồn tại. Trong script, hãy xác thực biến SOURCE_PATH trước khi dùng, đặc biệt khi đường dẫn được truyền từ tham số hoặc pipeline.

Đường dẫn có dấu cách cần được quote để shell truyền thành một đối số:

~~~bash
SOURCE_PATH="/srv/my app/data"
docker run --rm \
  --mount "type=bind,source=$SOURCE_PATH,target=/app/data" \
  my-app:1.0
~~~

Không bỏ dấu quote khi source path chứa khoảng trắng. Cũng cần chú ý cú pháp mount dùng dấu phẩy để phân tách thuộc tính; tránh dùng tên đường dẫn chứa dấu phẩy trong chuỗi mount nếu không có cơ chế escape được hỗ trợ.

## 7. Chọn đúng kiểu source: file hay thư mục

Bind mount có thể gắn một file hoặc một thư mục. Kiểu source phải khớp với cách ứng dụng sử dụng target.

Gắn thư mục:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app-data,target=/app/data \
  my-app:1.0
~~~

Gắn file:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app-config/app.yml,target=/app/config.yml,readonly \
  my-app:1.0
~~~

Nếu ứng dụng cần một file cấu hình nhưng source path vô tình là thư mục, hoặc ngược lại, container có thể không khởi động hoặc không đọc được dữ liệu như mong muốn. Hãy kiểm tra bằng test -f hoặc test -d trên host trước khi chạy.

Với file mount, file nguồn phải tồn tại. Dùng --mount giúp Docker báo lỗi nếu file thiếu thay vì âm thầm tạo một thư mục cùng tên như cách -v có thể làm với source chưa tồn tại.

## 8. Mount che khuất nội dung có sẵn trong image

Khi bind mount vào một target đã có nội dung trong image, nội dung ở target bị che khuất trong thời gian mount hoạt động. Docker không hợp nhất hai thư mục.

Ví dụ image chứa:

~~~text
/app/
  config/
    defaults.yml
  public/
    index.html
~~~

Nếu gắn thư mục host rỗng vào /app/config, file defaults.yml trong image sẽ không còn nhìn thấy tại đường dẫn đó khi container chạy:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/empty-config,target=/app/config \
  my-app:1.0
~~~

Điều này có thể khiến ứng dụng báo thiếu cấu hình dù file đã được đóng gói trong image. Hãy kiểm tra nội dung source trước khi mount và chọn target dành riêng cho dữ liệu ngoài image, chẳng hạn /app/runtime-config hoặc /data.

Khi container bị xóa hoặc chạy lại mà không có bind mount đó, nội dung gốc của image lại xuất hiện. Bind mount không xóa nội dung image; nó chỉ che khuất nội dung tại target trong namespace của container.

## 9. Quyền đọc/ghi của bind mount

Bind mount mặc định là read-write. Nếu tiến trình trong container có quyền ghi trên source path, nó có thể tạo, sửa hoặc xóa file host.

Với cấu hình chỉ cần đọc, dùng read-only:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app-config,target=/app/config,readonly \
  my-app:1.0
~~~

Read-only mount ngăn tiến trình trong container ghi qua mount đó. Nó không làm toàn bộ filesystem của container thành read-only và không ngăn tiến trình trên host thay đổi source path.

Nếu cần khóa filesystem gốc của container, Docker có tùy chọn riêng như --read-only; đó là chính sách khác với thuộc tính readonly của bind mount. Ứng dụng có thể cần tmpfs hoặc volume riêng cho các thư mục tạm và dữ liệu runtime.

Không cấp quyền ghi chỉ vì ứng dụng có thể cần ghi log. Hãy xác định chính xác thư mục nào cần ghi, tách nó khỏi cấu hình và source code, rồi mount writable riêng.

## 10. UID/GID và quyền sở hữu file trên host

Trên Linux, quyền truy cập file được kiểm tra dựa trên UID, GID và permission của filesystem. UID trong container có thể khác UID của người dùng sở hữu thư mục trên host. Kết quả thường gặp là ứng dụng đọc được nhưng không ghi được, hoặc file được tạo ra thuộc UID không mong muốn.

Kiểm tra quyền trên host:

~~~bash
id
ls -ld /srv/my-app/data
stat -c '%u:%g %a %n' /srv/my-app/data
~~~

Chạy container bằng UID/GID phù hợp với thư mục host:

~~~bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --mount type=bind,source=/srv/my-app/data,target=/app/data \
  my-app:1.0
~~~

Đây là ví dụ cho Linux khi user hiện tại có quyền phù hợp với thư mục. Trong thực tế, ứng dụng có thể cần một UID chuyên biệt; nên tạo ownership và permission theo chính sách của host thay vì luôn chạy container bằng root.

Một số môi trường dùng rootless Docker hoặc user namespace remapping. Khi đó UID/GID bên trong container được ánh xạ sang UID/GID khác trên host. Không giả định UID 0 trong container luôn tương ứng với root của host hoặc có toàn quyền trên mọi source path.

Trên macOS và Windows với Docker Desktop, filesystem của host được chia sẻ qua lớp ảo hóa; quy tắc ownership và hiệu năng có thể khác Linux Engine thuần. Hãy thử đọc/ghi trên đúng nền tảng triển khai và tránh khắc phục lỗi permission bằng cách mở quyền 777 trên thư mục nhạy cảm.

## 11. Bind mount chỉ đọc và cấu hình bảo vệ

Với file cấu hình, chứng chỉ công khai hoặc dữ liệu đầu vào không được phép thay đổi, dùng read-only:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/my-app/config,target=/etc/my-app,readonly \
  my-app:1.0
~~~

Với dữ liệu đầu ra, mount đúng thư mục cần ghi:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/my-app/exports,target=/app/exports \
  my-app:1.0
~~~

Nếu ứng dụng cần cả cấu hình và dữ liệu, tách thành hai mount:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/my-app/config,target=/etc/my-app,readonly \
  --mount type=bind,source=/srv/my-app/data,target=/var/lib/my-app \
  my-app:1.0
~~~

Cách này giúp giới hạn vùng có thể ghi và làm rõ dữ liệu nào cần backup. Tránh mount cả /srv/my-app vào một target nếu container chỉ cần đọc config và ghi data.

## 12. Bind mount trong Docker Compose

Compose hỗ trợ khai báo bind mount ở dạng ngắn hoặc dài. Dạng dài dễ đọc và có thể cấu hình thêm thuộc tính.

Ví dụ:

~~~yaml
services:
  app:
    image: my-app:1.0
    volumes:
      - type: bind
        source: ./config
        target: /etc/my-app
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: ./data
        target: /var/lib/my-app
        bind:
          create_host_path: false
~~~

Ý nghĩa:

- **source:** đường dẫn trên host.
- **target:** vị trí trong container.
- **read_only:** chỉ cho phép đọc mount.
- **create_host_path: false:** yêu cầu source path tồn tại, tránh tạo nhầm thư mục khi đường dẫn bị sai.

Đường dẫn tương đối trong Compose được phân giải theo thư mục gốc của Compose project, thường dựa trên vị trí file Compose đầu tiên được dùng để cấu hình project. Khi có nhiều file Compose hoặc chạy từ thư mục khác, hãy kiểm tra đường dẫn đã được Compose phân giải như mong muốn.

Kiểm tra cấu hình đã render:

~~~bash
docker compose config
~~~

Sau đó tạo hoặc cập nhật container:

~~~bash
docker compose up -d
~~~

Không dùng đường dẫn host tùy tiện trong file Compose chia sẻ giữa nhiều máy nếu mỗi môi trường có filesystem khác nhau. Có thể dùng biến môi trường cho root path, nhưng cần kiểm tra giá trị và tránh cho phép người dùng không tin cậy điều khiển source path.

## 13. Bind mount trên Docker Desktop và remote Docker daemon

Docker CLI gửi yêu cầu đến Docker daemon. Với Docker Engine chạy trực tiếp trên Linux, source path được hiểu trên host chạy daemon. Với Docker Desktop, daemon thường chạy trong môi trường Linux ảo hóa và Desktop cung cấp cơ chế chia sẻ đường dẫn từ máy người dùng.

Vì vậy:

- Trên Docker Desktop, source path phải thuộc vùng filesystem được Desktop chia sẻ theo cấu hình hiện tại.
- Trên Docker Engine từ xa, source path phải tồn tại trên máy chạy daemon, không phải chỉ trên máy đang mở terminal.
- Khi dùng Docker context trỏ đến remote host, bind mount không tự upload thư mục local lên server.
- Nếu remote daemon không có đường dẫn đó, lệnh mount sẽ thất bại hoặc tham chiếu sai dữ liệu trên remote host.

Ví dụ khi Docker CLI đang dùng remote context:

~~~bash
docker context show
docker context ls
~~~

Kiểm tra context trước khi mount để xác định host thực sự nhận yêu cầu. Nếu cần đưa file từ máy local đến remote host, hãy dùng quy trình đồng bộ hoặc triển khai artifact riêng; bind mount không thay thế việc truyền file.

## 14. Đường dẫn trên Windows và PowerShell

Trên Windows, đường dẫn host thường có dạng ổ đĩa, ví dụ C:\work\project\data. Docker Desktop hỗ trợ chia sẻ đường dẫn Windows vào container Linux theo cấu hình Desktop.

Trong PowerShell, nên resolve đường dẫn trước:

~~~powershell
$sourcePath = (Resolve-Path .\data).Path
docker run --rm --mount "type=bind,source=$sourcePath,target=/app/data" alpine:3.20 ls -la /app/data
~~~

Resolve-Path yêu cầu đường dẫn tồn tại. Nếu thư mục chưa có, tạo trước:

~~~powershell
New-Item -ItemType Directory -Force -Path .\data | Out-Null
$sourcePath = (Resolve-Path .\data).Path
~~~

Đường dẫn có dấu cách cần được đặt trong chuỗi có quote để PowerShell truyền đúng thành một đối số. Với Docker Desktop, kiểm tra ổ đĩa/thư mục có được chia sẻ và tài khoản có quyền truy cập hay không.

Trên Windows, cú pháp -v có thể gây nhầm lẫn vì dấu hai chấm trong ký tự ổ đĩa cũng là dấu phân cách của volume syntax. Dùng --mount với source và target tường minh thường dễ đọc hơn.

## 15. Bind mount và SELinux

Trên host Linux bật SELinux ở chế độ enforcing, permission Unix thông thường có thể chưa đủ để container truy cập source path. Nhãn SELinux của thư mục host cũng phải cho phép container truy cập.

Docker hỗ trợ tùy chọn relabel trong cú pháp -v trên các môi trường phù hợp:

~~~bash
docker run --rm \
  -v /srv/my-app/data:/app/data:Z \
  my-app:1.0
~~~

Hai hậu tố thường gặp:

- **z:** gắn nhãn cho phép nhiều container chia sẻ nội dung theo chính sách phù hợp.
- **Z:** gắn nhãn riêng tư cho container, không dành cho chia sẻ giữa nhiều container.

Relabel có thể thay đổi nhãn SELinux trên source path của host. Chỉ dùng khi hiểu tác động và thư mục được phép relabel; không áp dụng tùy tiện cho thư mục hệ thống hoặc dữ liệu được quản lý bởi dịch vụ khác.

Nếu gặp lỗi permission trên host bật SELinux, kiểm tra audit log và label trước khi tắt SELinux hoặc mở quyền filesystem quá rộng. Cách xử lý cụ thể phụ thuộc policy của hệ điều hành và phiên bản Docker.

## 16. Bind propagation khi cần mount lồng nhau

Thông thường bind mount dùng propagation riêng tư. Nếu một workload cần nhìn thấy các mount mới được tạo bên trong một mount point hoặc cần chia sẻ sự kiện mount giữa host và container, có thể cần cấu hình bind propagation.

Các chế độ thường gặp gồm:

- **private:** không truyền sự kiện mount sang phía còn lại.
- **rprivate:** private đệ quy cho các mount con.
- **shared:** cho phép truyền sự kiện mount giữa các mount peer.
- **rshared:** shared đệ quy.
- **slave/rslave:** nhận sự kiện từ phía master nhưng không truyền ngược theo cùng cách.

Ví dụ cú pháp với -v:

~~~bash
docker run --rm \
  -v /mnt/host-mounts:/mnt/host-mounts:rshared \
  mount-aware-app:1.0
~~~

Bind propagation là chủ đề nâng cao, thường liên quan hệ thống quản lý mount, storage plugin hoặc workload cần mount filesystem bên trong container. Không bật shared/rshared chỉ để sửa lỗi đọc/ghi thông thường. Hãy dùng propagation hẹp nhất đáp ứng yêu cầu và xác minh trên Linux host vì hỗ trợ khác nhau theo nền tảng.

## 17. Rủi ro khi mount đường dẫn nhạy cảm

Bind mount có thể mở rộng quyền của container sang host. Một số ví dụ cần đặc biệt thận trọng:

| Source path | Rủi ro |
|---|---|
| Toàn bộ filesystem / | Container có thể đọc hoặc sửa nhiều vùng của host nếu quyền cho phép |
| Thư mục home người dùng | Có thể lộ SSH key, cloud credential, browser data hoặc file cá nhân |
| /etc | Có thể lộ hoặc sửa cấu hình hệ thống |
| /var/run/docker.sock | Có thể cho phép điều khiển Docker daemon và tạo container có quyền rất cao |
| Thư mục chứa secret | Credential có thể bị đọc hoặc sao chép vào log/image |
| Thư mục dữ liệu dùng chung | Một container lỗi có thể sửa hoặc xóa dữ liệu của ứng dụng khác |

Không mount Docker socket vào container trừ khi ứng dụng thực sự cần quyền điều khiển daemon và rủi ro đã được chấp nhận. Quyền truy cập Docker daemon thường tương đương quyền quản trị rất cao trên host.

Áp dụng nguyên tắc quyền tối thiểu:

1. Chỉ mount đúng thư mục hoặc file cần thiết.
2. Ưu tiên read-only.
3. Chạy ứng dụng bằng UID/GID không đặc quyền khi có thể.
4. Không mount thư mục chứa nhiều bí mật hơn nhu cầu.
5. Tách source path theo ứng dụng và môi trường.
6. Hạn chế quyền truy cập host filesystem của tài khoản chạy Docker.
7. Kiểm tra cấu hình mount trước khi chạy container production.

## 18. Backup và vòng đời dữ liệu

Bind mount không do Docker quản lý như volume. Host filesystem là nơi lưu trữ dữ liệu gốc; việc xóa container không tự xóa source path. Tuy nhiên, ứng dụng trong container có thể xóa hoặc ghi đè dữ liệu trên source nếu mount writable.

Trước khi dùng bind mount cho dữ liệu quan trọng:

- Xác định ai sở hữu thư mục và ai được phép ghi.
- Thiết lập backup và retention ở cấp host hoặc hệ thống lưu trữ.
- Kiểm tra khả năng khôi phục, không chỉ việc backup đã chạy.
- Không dùng cùng một thư mục làm source cho nhiều môi trường nếu dữ liệu cần tách biệt.
- Cân nhắc volume hoặc storage chuyên dụng nếu cần quản lý lifecycle và backup qua Docker tooling.

Container có thể bị recreate mà dữ liệu bind mount vẫn còn trên host. Đây là ưu điểm khi triển khai lại ứng dụng, nhưng cũng có nghĩa việc xóa container không phải thao tác xóa dữ liệu. Nếu cần dọn dữ liệu, thực hiện riêng theo chính sách lưu trữ và xác minh đúng source path trước khi xóa.

## 19. Chẩn đoán lỗi bind mount

Khi mount không hoạt động như mong đợi, kiểm tra theo thứ tự:

1. Docker CLI đang kết nối đúng daemon/context chưa?
2. Source path có tồn tại trên máy chạy daemon không?
3. Source là file hay thư mục, có khớp yêu cầu của ứng dụng không?
4. Target path trong container có đúng không?
5. Source có bị che khuất bởi symlink hoặc đường dẫn khác không?
6. Mount có đang read-only ngoài dự kiến không?
7. UID/GID của tiến trình có quyền đọc/ghi không?
8. SELinux hoặc cơ chế bảo mật host có chặn truy cập không?
9. Docker Desktop có chia sẻ source path không?
10. Ứng dụng có đang ghi vào đúng target path không?

Lệnh kiểm tra:

~~~bash
docker inspect --format '{{json .Mounts}}' my-container
docker exec my-container id
docker exec my-container ls -ld /app/data
~~~

Trên host Linux:

~~~bash
realpath /srv/my-app/data
stat -c '%u:%g %a %n' /srv/my-app/data
findmnt /srv/my-app/data
~~~

Một số lỗi phổ biến:

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| bind source path does not exist | Source path chưa tạo hoặc sai đường dẫn | Tạo đúng path, resolve lại rồi dùng --mount |
| Ứng dụng thấy thư mục rỗng | Mount che khuất nội dung image hoặc source rỗng | Kiểm tra nội dung source và target |
| Permission denied | UID/GID, mode, ACL hoặc SELinux không cho phép | Kiểm tra user trong container và quyền host |
| File tạo ra thuộc UID lạ | Container chạy bằng UID khác host | Cấu hình UID/GID phù hợp hoặc ownership |
| Mount nhầm thư mục | Working directory hoặc biến path sai | Dùng absolute path và kiểm tra realpath |
| Không thấy file local trên remote daemon | Source được tìm trên remote host | Đồng bộ file đến host daemon hoặc dùng artifact |
| Docker Desktop báo path sharing | Thư mục/ổ đĩa chưa được chia sẻ | Kiểm tra cài đặt file sharing và quyền host |
| Read-only filesystem | Mount được khai báo readonly | Xác định mount cần ghi hay không; chỉ bỏ readonly khi có lý do |
| SELinux chặn truy cập | Label không phù hợp | Kiểm tra audit log và relabel đúng phạm vi |

## 20. Thực hành bind mount an toàn

### Bước 1: Tạo thư mục dữ liệu riêng trên host

Linux/macOS:

~~~bash
mkdir -p "$PWD/lab-data"
printf '%s\n' 'created on host' > "$PWD/lab-data/input.txt"
SOURCE_PATH="$(cd "$PWD/lab-data" && pwd)"
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force -Path .\lab-data | Out-Null
Set-Content -Path .\lab-data\input.txt -Value "created on host"
$sourcePath = (Resolve-Path .\lab-data).Path
~~~

### Bước 2: Gắn thư mục vào container

Linux/macOS:

~~~bash
docker run --rm \
  --mount "type=bind,source=$SOURCE_PATH,target=/data" \
  alpine:3.20 \
  ls -la /data
~~~

PowerShell:

~~~powershell
docker run --rm --mount "type=bind,source=$sourcePath,target=/data" alpine:3.20 ls -la /data
~~~

### Bước 3: Kiểm tra thay đổi từ container

~~~bash
docker run --rm \
  --mount "type=bind,source=$SOURCE_PATH,target=/data" \
  alpine:3.20 \
  sh -c 'echo written-from-container > /data/output.txt'
~~~

Kiểm tra trên host:

~~~bash
cat "$SOURCE_PATH/output.txt"
~~~

File output.txt xuất hiện trên host vì container ghi trực tiếp vào source path đã mount.

### Bước 4: Thử read-only

~~~bash
docker run --rm \
  --mount "type=bind,source=$SOURCE_PATH,target=/data,readonly" \
  alpine:3.20 \
  sh -c 'cat /data/input.txt; touch /data/should-fail.txt'
~~~

Lệnh touch cần thất bại vì mount chỉ đọc. Nếu ứng dụng không cần ghi vào source, read-only giúp giới hạn tác động của container.

### Bước 5: Xác minh dữ liệu và dọn dẹp

Kiểm tra file trên host rồi xóa thư mục lab khi không còn cần:

~~~bash
rm -rf "$SOURCE_PATH"
~~~

Chỉ chạy lệnh xóa sau khi đã xác nhận SOURCE_PATH trỏ đúng thư mục lab vừa tạo. Không thay biến đường dẫn bằng một giá trị chưa kiểm tra.

## 21. Checklist trước khi đưa bind mount vào production

Trước khi triển khai, xác nhận:

- Source path là đường dẫn tuyệt đối, tồn tại trên host chạy Docker daemon.
- Đường dẫn đã được chuẩn hóa và nằm trong vùng dữ liệu được phép.
- Source đúng kiểu file hoặc thư mục.
- Chỉ mount vùng dữ liệu nhỏ nhất cần thiết.
- Target path không vô tình che khuất file bắt buộc có trong image.
- Mount read-only nếu ứng dụng chỉ cần đọc.
- UID/GID và permission phù hợp với user chạy trong container.
- SELinux label và Docker Desktop file sharing được cấu hình đúng nếu nền tảng yêu cầu.
- Không mount toàn bộ host filesystem, home, thư mục secret hoặc Docker socket tùy tiện.
- Compose dùng source path rõ ràng và create_host_path phù hợp.
- Docker context/remote daemon đã được xác nhận.
- Dữ liệu có backup và quy trình restore.
- Quyền ghi và quyền xóa trên source được giới hạn theo nhu cầu ứng dụng.
- Cấu hình mount được inspect và lưu trong quy trình triển khai có thể tái lập.

## Kết luận

Bind mount kết nối trực tiếp file hoặc thư mục trên host với một target trong container. Nó phù hợp để chia sẻ source code, cấu hình và dữ liệu đầu vào/đầu ra, nhưng cũng cho phép container tác động đến filesystem host theo quyền được cấp. Dùng đường dẫn tuyệt đối đã xác minh, ưu tiên --mount để phát hiện source path thiếu, chọn read-only khi có thể, quản lý UID/GID và chỉ mount đúng thư mục cần thiết. Khi dùng Compose, Docker Desktop hoặc remote daemon, luôn xác định source path thuộc máy nào và cách nền tảng chia sẻ filesystem. Chọn đường dẫn hẹp, quyền tối thiểu và backup rõ ràng giúp bind mount an toàn, dễ kiểm tra và có thể vận hành lâu dài.
