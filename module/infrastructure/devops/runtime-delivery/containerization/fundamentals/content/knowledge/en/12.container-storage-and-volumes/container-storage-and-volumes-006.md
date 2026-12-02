# Mount tệp hoặc thư mục ở chế độ chỉ đọc

Container thường cần đọc cấu hình, chứng chỉ, file tài nguyên hoặc dữ liệu đầu vào được quản lý bên ngoài image. Bind mount cho phép đưa một tệp hoặc thư mục từ máy host vào filesystem của container. Khi mount ở chế độ chỉ đọc, ứng dụng có thể sử dụng dữ liệu nhưng không thể ghi thay đổi qua mount đó. Đây là cách hữu ích để bảo vệ cấu hình, dữ liệu đầu vào và các thư mục dùng chung khỏi thao tác ghi ngoài dự kiến.

Chế độ chỉ đọc có phạm vi cụ thể: nó áp dụng cho mount được khai báo. Nó không tự làm toàn bộ root filesystem của container chỉ đọc, không ngăn host hoặc một container khác ghi vào cùng dữ liệu nguồn, và không thay thế quyền sở hữu, quyền truy cập file hay các cơ chế bảo mật khác. Cần phân biệt rõ read-only mount với read-only root filesystem, đồng thời kiểm tra các mount lồng bên dưới.

Trong chương **Lưu trữ dữ liệu với volume, bind mount và tmpfs**, người học tìm hiểu cách cung cấp dữ liệu cho container và quản lý vòng đời lưu trữ. Nội dung thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học thực hành đóng gói, chạy và bảo mật container, quản lý mạng, lưu trữ, tài nguyên và vòng đời triển khai.

## 1. Bind mount là gì?

Bind mount ánh xạ một đường dẫn có sẵn trên host vào một đường dẫn bên trong container. Đường dẫn nguồn nằm trên filesystem của máy chạy Docker Engine; đường dẫn đích là vị trí container nhìn thấy dữ liệu.

Ví dụ:

~~~bash
docker run --rm \
  --mount type=bind,src=/srv/orders/config,dst=/etc/orders,readonly \
  example/orders-service:1.0
~~~

Trong ví dụ:

- /srv/orders/config là thư mục nguồn trên host.
- /etc/orders là đường dẫn đích bên trong container.
- readonly yêu cầu mount chỉ đọc từ góc nhìn container.
- Ứng dụng có thể đọc file cấu hình trong /etc/orders nhưng không thể ghi thay đổi qua mount đó.

Bind mount hữu ích khi dữ liệu cần được quản lý độc lập với image, chẳng hạn cấu hình theo môi trường, chứng chỉ CA công khai, file mẫu, dữ liệu đầu vào hoặc thư mục nội dung tĩnh.

### 1.1. Bind mount che nội dung có sẵn tại đường dẫn đích

Khi mount một thư mục vào đường dẫn đã có nội dung trong image, nội dung ở đường dẫn đích bị che trong thời gian mount hoạt động. File vẫn nằm trong image layer nhưng không nhìn thấy qua mount point.

Ví dụ image có file /etc/orders/default.yaml, nhưng container mount thư mục host vào /etc/orders. Khi đó, ứng dụng nhìn thấy nội dung từ host; file default.yaml trong image bị che nếu thư mục host không chứa file tương ứng.

Điều này thường gây nhầm lẫn khi ứng dụng báo thiếu file sau khi mount. Hãy kiểm tra nội dung của thư mục nguồn và chọn mount target phù hợp. Nếu chỉ cần thay một file cấu hình, mount đúng file vào đúng file đích có thể giảm phạm vi che khuất.

## 2. Mount một thư mục ở chế độ chỉ đọc

Để mount thư mục chỉ đọc, dùng tùy chọn readonly hoặc ro trong cú pháp mount. Ví dụ:

~~~bash
docker run --rm \
  --mount type=bind,src=/srv/orders/config,dst=/etc/orders,readonly \
  example/orders-service:1.0
~~~

Ứng dụng có thể đọc các file trong /etc/orders, duyệt thư mục và mở file theo quyền được cấp. Các thao tác tạo file, xóa file, đổi tên hoặc ghi nội dung qua mount sẽ bị từ chối bởi kernel với lỗi read-only filesystem hoặc lỗi tương ứng.

Có thể dùng cú pháp volume ngắn:

~~~bash
docker run --rm \
  -v /srv/orders/config:/etc/orders:ro \
  example/orders-service:1.0
~~~

Phần :ro đặt bind mount ở chế độ chỉ đọc. Cả hai ví dụ đều không làm thư mục nguồn trên host trở thành read-only. Người dùng hoặc tiến trình khác trên host vẫn có thể sửa dữ liệu nếu quyền host cho phép.

### 2.1. Dùng --mount hay -v?

Docker hỗ trợ cả cú pháp --mount và --volume (viết tắt -v). Hai cú pháp có thể tạo bind mount chỉ đọc, nhưng cách xử lý đường dẫn nguồn không tồn tại khác nhau:

| Đặc điểm | --mount | -v hoặc --volume |
|---|---|---|
| Khai báo loại mount | Ghi rõ type=bind | Suy ra bind mount từ đường dẫn host |
| Chỉ đọc | Dùng readonly hoặc ro | Dùng hậu tố :ro |
| Nguồn không tồn tại | Mặc định báo lỗi | Có thể tự tạo thư mục nguồn |
| Khả năng mở rộng tùy chọn | Cú pháp key-value rõ ràng | Cú pháp ngắn gọn, dễ đọc |
| Phù hợp | Script triển khai cần kiểm soát lỗi đường dẫn | Lệnh ngắn hoặc cấu hình quen thuộc |

Với cấu hình production, --mount thường dễ nhận biết và tránh vô tình tạo thư mục host khi gõ sai đường dẫn. Khi dùng -v, nếu đường dẫn nguồn bị sai, Docker có thể tạo một thư mục rỗng rồi mount vào container; ứng dụng sau đó báo thiếu cấu hình trong khi nguyên nhân thực sự là đường dẫn nguồn không đúng.

### 2.2. Kiểm tra đường dẫn nguồn

Với --mount type=bind, source phải tồn tại trên máy chạy Docker Engine. Nếu thư mục hoặc file không tồn tại, lệnh thường thất bại thay vì tự tạo nguồn.

Kiểm tra trước khi chạy:

~~~bash
test -d /srv/orders/config
test -f /srv/orders/config/app.yaml
~~~

Trong môi trường CI hoặc script triển khai, nên kiểm tra loại đường dẫn, nội dung và quyền đọc trước khi tạo container. Điều này giúp phát hiện nhầm file với thư mục hoặc sai đường dẫn sớm hơn.

## 3. Mount một tệp ở chế độ chỉ đọc

Có thể mount riêng một file cấu hình vào một đường dẫn file trong container:

~~~bash
docker run --rm \
  --mount type=bind,src=/srv/orders/config/app.yaml,dst=/etc/orders/app.yaml,readonly \
  example/orders-service:1.0
~~~

Ứng dụng đọc /etc/orders/app.yaml từ file nguồn trên host. Các thao tác ghi, truncate hoặc thay nội dung qua mount này không được phép.

Ví dụ với cú pháp -v:

~~~bash
docker run --rm \
  -v /srv/orders/config/app.yaml:/etc/orders/app.yaml:ro \
  example/orders-service:1.0
~~~

### 3.1. Nguồn và đích phải đúng loại

Khi mount file, đường dẫn nguồn cần là file và đường dẫn đích cần phù hợp với vị trí file trong container. Nếu đường dẫn đích là thư mục hoặc Docker tạo một thư mục do nguồn bị khai báo sai theo cú pháp -v, ứng dụng có thể nhận cấu trúc khác với mong đợi.

Với file mount, nên dùng --mount và xác minh file nguồn tồn tại trước khi chạy. Kiểm tra image để biết thư mục cha ở đường dẫn đích đã có hay chưa. Không mount file vào một thư mục mà ứng dụng mong đợi là file cấu hình.

### 3.2. Cập nhật file trên host có thể ảnh hưởng ứng dụng

Bind mount phản ánh dữ liệu của đường dẫn nguồn trên host. Nếu một người vận hành cập nhật file nguồn, container có thể nhìn thấy nội dung mới tùy cách ứng dụng mở và đọc file. Một số ứng dụng chỉ đọc cấu hình lúc khởi động, vì vậy cần reload hoặc restart để áp dụng thay đổi.

Nếu host thay file bằng thao tác ghi file mới rồi rename nguyên tử, mount file cụ thể có thể tiếp tục tham chiếu inode cũ thay vì tự chuyển sang file mới theo đường dẫn. Hành vi phụ thuộc cách cập nhật file và filesystem. Với cấu hình cần cập nhật có kiểm soát, hãy thử nghiệm phương thức thay file và cơ chế reload của ứng dụng; mount cả thư mục cấu hình thường dễ quản lý phiên bản file hơn trong nhiều trường hợp.

## 4. Read-only mount khác read-only root filesystem

Docker có tùy chọn --read-only để làm root filesystem của container chỉ đọc. Đây là phạm vi rộng hơn một mount chỉ đọc riêng lẻ.

Ví dụ kết hợp:

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --mount type=bind,src=/srv/orders/config,dst=/etc/orders,readonly \
  example/orders-service:1.0
~~~

Trong ví dụ:

- --read-only làm root filesystem của container chỉ đọc.
- /tmp là tmpfs được cấp riêng để ứng dụng ghi dữ liệu tạm.
- /etc/orders là bind mount chỉ đọc chứa cấu hình.
- Các đường dẫn ghi khác cần được thiết kế và mount rõ ràng.

Nếu ứng dụng cần ghi log, cache, PID file hoặc dữ liệu làm việc, hãy xác định chính xác vị trí và cấp volume hoặc tmpfs riêng. Không chuyển toàn bộ root filesystem sang chế độ ghi chỉ để giải quyết một thư mục tạm nếu có thể cấp mount ghi hẹp hơn.

### 4.1. Ma trận phạm vi

| Cấu hình | Root filesystem | Mount cấu hình | Mount dữ liệu khác |
|---|---|---|---|
| Bind mount readonly | Mặc định vẫn có thể ghi | Chỉ đọc | Theo cấu hình riêng |
| --read-only | Chỉ đọc | Theo cấu hình mount | Theo cấu hình mount |
| --read-only cùng bind readonly | Chỉ đọc | Chỉ đọc | Cần khai báo rõ mount ghi nếu ứng dụng cần |

Read-only root filesystem không tự làm mọi bind mount chỉ đọc. Một mount riêng có thể vẫn được cấu hình ghi nếu runtime cho phép. Ngược lại, một bind mount readonly không ngăn ứng dụng ghi vào những vị trí khác trong root filesystem nếu root filesystem vẫn writable.

### 4.2. Cấp vùng ghi tạm bằng tmpfs

Nếu ứng dụng cần ghi dữ liệu tạm nhưng không cần lưu sau khi container dừng, tmpfs có thể phù hợp:

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --mount type=bind,src=/srv/orders/config,dst=/etc/orders,readonly \
  example/orders-service:1.0
~~~

Tmpfs nằm trong bộ nhớ của host theo cơ chế kernel và có thể dùng swap tùy cấu hình hệ thống. Dữ liệu tmpfs biến mất khi mount hoặc container kết thúc; không dùng nó cho dữ liệu cần tồn tại lâu dài.

## 5. Quyền truy cập file vẫn được áp dụng

Read-only mount điều khiển khả năng ghi qua mount, nhưng không tự cấp quyền đọc. Tiến trình trong container vẫn phải vượt qua kiểm tra quyền Unix, ACL và chính sách bảo mật của host.

Ví dụ, file có mode 0600 và thuộc sở hữu UID 1000 trên host. Nếu ứng dụng trong container chạy bằng UID khác, nó có thể không đọc được file dù mount là readonly. Tương tự, thư mục cần quyền execute để tiến trình duyệt qua đường dẫn.

Kiểm tra quyền trên host:

~~~bash
ls -ld /srv/orders/config
ls -l /srv/orders/config
stat /srv/orders/config/app.yaml
~~~

Chạy ứng dụng bằng UID/GID phù hợp:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --mount type=bind,src=/srv/orders/config,dst=/etc/orders,readonly \
  example/orders-service:1.0
~~~

Không nên thay đổi quyền thành 0777 chỉ để xử lý lỗi permission denied. Hãy cấp quyền đọc và quyền duyệt thư mục tối thiểu cho UID/GID thực tế của ứng dụng.

### 5.1. User namespace và ánh xạ UID/GID

Nếu Docker dùng user namespace remapping hoặc rootless mode, UID/GID nhìn thấy bên trong container có thể được ánh xạ sang UID/GID khác trên host. Một file thuộc UID 10001 bên trong container không nhất thiết tương ứng UID 10001 trên host.

Khi mount chỉ đọc, quyền ghi đã bị chặn ở mount, nhưng quyền đọc vẫn phụ thuộc ánh xạ UID/GID, mode bit, ACL và chính sách host. Nếu gặp permission denied, kiểm tra user thực tế của process, cấu hình user namespace và quyền trên đường dẫn nguồn.

### 5.2. SELinux và nhãn bảo mật

Trên host bật SELinux, quyền Unix thông thường có thể chưa đủ. Nhãn SELinux của file hoặc thư mục nguồn cần cho phép container đọc dữ liệu. Docker hỗ trợ các tùy chọn relabel như z hoặc Z trong cú pháp bind volume trên một số môi trường.

Các tùy chọn relabel có thể thay đổi nhãn trên host; không thêm chúng tùy tiện vào thư mục dùng chung hoặc thư mục hệ thống. Hãy làm theo chính sách SELinux của nền tảng và chỉ relabel đúng dữ liệu được dành cho container. Chế độ readonly không tự vượt qua SELinux denial.

## 6. Submount và mount lồng bên trong thư mục nguồn

Một thư mục nguồn trên host có thể chứa mount point khác. Ví dụ /srv/data có một filesystem con được mount tại /srv/data/archive. Khi bind mount /srv/data vào container, hành vi đối với submount phụ thuộc cấu hình recursive bind và kernel.

Mặc định, bind mount có thể bao gồm các submount theo chế độ recursive. Việc đặt mount cha là readonly không phải lúc nào cũng bảo đảm mọi submount lồng bên dưới cũng chỉ đọc trên mọi phiên bản kernel.

Với Docker hỗ trợ tùy chọn bind-recursive, có thể yêu cầu submount cũng readonly:

~~~bash
docker run --rm \
  --mount type=bind,src=/srv/data,dst=/data,readonly,bind-recursive=readonly \
  example/data-reader:1.0
~~~

Chế độ recursive readonly yêu cầu Linux kernel 5.12 trở lên. Trên kernel cũ hơn, không thể bảo đảm các submount được remount readonly theo yêu cầu; tùy phiên bản Docker và cách mount, thao tác có thể thất bại hoặc submount giữ trạng thái riêng. Hãy kiểm tra phiên bản kernel và tài liệu Docker đang sử dụng.

Các giá trị bind-recursive thường gặp trong Docker gồm:

| Giá trị | Ý nghĩa |
|---|---|
| enabled | Bao gồm các submount theo hành vi recursive mặc định |
| disabled | Không đưa submount vào bind mount |
| writable | Bao gồm submount và giữ trạng thái ghi của chúng |
| readonly | Bao gồm submount và yêu cầu chúng chỉ đọc |

Không chọn writable khi mục tiêu là bảo vệ toàn bộ cây dữ liệu khỏi ghi. Nếu nguồn chứa submount, hãy quyết định rõ có cần đưa chúng vào container không và kiểm tra từng mount point sau khi khởi chạy.

### 6.1. Kiểm tra mount lồng

Trên Linux host, có thể xem các mount liên quan bằng:

~~~bash
findmnt -R /srv/data
~~~

Trong container, xem mount table:

~~~bash
cat /proc/self/mountinfo
~~~

Các công cụ hiển thị trạng thái có thể khác nhau giữa host và container. Cần xác nhận cả mount cha lẫn submount, đặc biệt khi container đọc dữ liệu có nhiều filesystem hoặc volume được gắn lồng.

## 7. Cấu hình read-only mount bằng Docker Compose

Compose hỗ trợ khai báo bind mount ở dạng ngắn hoặc dài. Dạng ngắn có thể dùng hậu tố :ro:

~~~yaml
services:
  orders:
    image: example/orders-service:1.0
    volumes:
      - ./config:/etc/orders:ro
~~~

Dạng dài biểu đạt rõ source, target và thuộc tính read_only:

~~~yaml
services:
  orders:
    image: example/orders-service:1.0
    volumes:
      - type: bind
        source: ./config
        target: /etc/orders
        read_only: true
        bind:
          create_host_path: false
~~~

create_host_path: false yêu cầu Compose không tự tạo thư mục nguồn nếu nó chưa tồn tại. Tùy chọn này giúp phát hiện cấu hình sai sớm hơn. Hãy xác nhận phiên bản Compose hỗ trợ thuộc tính này.

### 7.1. Mount riêng file cấu hình

~~~yaml
services:
  orders:
    image: example/orders-service:1.0
    volumes:
      - type: bind
        source: ./config/app.yaml
        target: /etc/orders/app.yaml
        read_only: true
        bind:
          create_host_path: false
~~~

Khi mount file, source phải là file có sẵn và target phải là đường dẫn file mà ứng dụng mong đợi. Nếu target bị che bởi mount hoặc parent directory không phù hợp, ứng dụng có thể không khởi động.

### 7.2. Kết hợp read-only root filesystem

~~~yaml
services:
  orders:
    image: example/orders-service:1.0
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    volumes:
      - type: bind
        source: ./config
        target: /etc/orders
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: orders-data
        target: /var/lib/orders

volumes:
  orders-data:
~~~

Trong ví dụ, root filesystem và thư mục cấu hình chỉ đọc. Volume dữ liệu vẫn được mount theo quyền ghi mặc định để ứng dụng lưu dữ liệu bền vững; tmpfs cung cấp vùng ghi tạm. Nếu dữ liệu volume chỉ cần đọc, có thể khai báo volume mount với read_only: true.

## 8. Read-only với named volume

Chế độ readonly không chỉ dành cho bind mount. Named volume cũng có thể được gắn chỉ đọc:

~~~bash
docker run --rm \
  --mount type=volume,src=shared-config,dst=/etc/shared,readonly \
  example/config-reader:1.0
~~~

Named volume do Docker quản lý và thường được dùng cho dữ liệu tồn tại qua vòng đời container. Khi chỉ cần đọc dữ liệu từ volume, mount readonly giúp ngăn ứng dụng ghi qua mount đó.

Tuy nhiên, một container khác có thể mount cùng volume ở chế độ writable, và tiến trình quản trị host cũng có thể thay đổi dữ liệu trong vùng lưu trữ. Read-only chỉ giới hạn mount của container hiện tại; nó không biến volume thành kho dữ liệu bất biến.

## 9. Read-only mount bảo vệ điều gì và không bảo vệ điều gì?

Read-only mount giúp bảo vệ tính toàn vẹn của dữ liệu nguồn khỏi thao tác ghi phát sinh qua mount trong container. Ví dụ, ứng dụng có lỗi ghi nhầm vào file cấu hình sẽ nhận lỗi thay vì sửa nội dung host.

Nó không cung cấp tính bí mật. Tiến trình vẫn đọc được nội dung mà quyền file cho phép. Nếu dữ liệu nhạy cảm cần bảo vệ khỏi việc đọc, cần kiểm soát ai được mount và đọc dữ liệu, dùng secret manager, giới hạn user và quyền filesystem.

Nó cũng không bảo vệ nguồn khỏi:

- Người dùng hoặc tiến trình có quyền ghi trên host.
- Container khác mount cùng nguồn ở chế độ writable.
- Một mount writable khác trỏ đến cùng dữ liệu.
- Quản trị viên hoặc tiến trình đặc quyền có thể thay đổi mount hay filesystem.
- Các kênh ghi khác không đi qua mount readonly.

Vì vậy, read-only mount là một lớp kiểm soát quyền ghi trong container, không phải cơ chế bất biến toàn hệ thống.

### 9.1. Container đặc quyền và quyền quản trị mount

Container chạy không đặc quyền thông thường không thể tự ý remount bind mount thành writable. Tuy nhiên, container có quyền đặc biệt như privileged hoặc capability quản trị mount trong phạm vi phù hợp có thể làm thay đổi giả định cô lập. Không cấp --privileged hoặc CAP_SYS_ADMIN chỉ để ứng dụng truy cập file.

Nếu workload cần bảo vệ dữ liệu quan trọng, kết hợp mount readonly với cấu hình user không đặc quyền, loại bỏ capability không cần thiết, seccomp và chính sách host. Đồng thời, bảo vệ nguồn dữ liệu trên host bằng quyền filesystem và quy trình quản trị.

### 9.2. Một mount readonly không làm mount khác readonly

Giả sử cùng một thư mục nguồn /srv/config được mount vào /etc/config với readonly, nhưng cũng được mount vào /mnt/config với quyền ghi. Tiến trình có thể sửa dữ liệu qua đường dẫn writable nếu quyền filesystem cho phép. Vì thế, phải kiểm kê tất cả mount trỏ đến cùng nguồn và các đường dẫn chồng lấn.

Tương tự, một thư mục con được mount riêng ở chế độ ghi có thể tạo đường ghi vào cây dữ liệu dù thư mục cha là readonly. Kiểm tra toàn bộ mount table thay vì chỉ kiểm tra một mount point.

## 10. Xác minh mount thực sự chỉ đọc

Sau khi container chạy, cần kiểm tra cấu hình runtime thay vì chỉ tin vào lệnh triển khai.

### 10.1. Xem thông tin mount bằng docker inspect

~~~bash
docker inspect -f '{{range .Mounts}}{{println .Source .Destination .RW}}{{end}}' orders
~~~

Trường RW của mount thường là false khi mount chỉ đọc và true khi mount cho phép ghi. Kiểm tra đúng container và đúng destination; một container có thể có nhiều mount với chế độ khác nhau.

### 10.2. Kiểm tra mount options bên trong Linux container

~~~bash
docker exec orders cat /proc/self/mountinfo
~~~

Mount table cung cấp thông tin mount point và các tùy chọn liên quan. Có thể dùng findmnt nếu image có công cụ đó:

~~~bash
docker exec orders findmnt /etc/orders
~~~

Trong kết quả, kiểm tra trạng thái ro và các mount con liên quan. Cấu trúc output mountinfo khá chi tiết; không nên chỉ tìm một chuỗi ro ở bất kỳ vị trí nào mà không xác định đúng dòng mount.

### 10.3. Thử thao tác ghi trong môi trường kiểm thử

Có thể xác minh ứng dụng không ghi được vào mount bằng cách chạy một thử nghiệm trong môi trường kiểm thử:

~~~bash
docker exec orders sh -c 'touch /etc/orders/.readonly-check'
~~~

Lệnh này dự kiến thất bại khi mount thực sự chỉ đọc và tiến trình không có một đường ghi khác tới cùng dữ liệu. Nếu lệnh thành công, dừng kiểm tra và xem lại cấu hình mount, mount lồng và quyền đặc biệt của container. Chỉ thực hiện phép thử trên đường dẫn thử nghiệm được phép; nếu lệnh thành công ngoài dự kiến, xóa file thử nghiệm và điều tra trước khi triển khai.

Không dùng phép thử ghi trên file cấu hình thật. Kiểm tra bằng docker inspect và mountinfo thường đủ để xác minh cấu hình mà không làm thay đổi dữ liệu.

## 11. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Ứng dụng báo không tìm thấy file sau khi mount thư mục | Bind mount che nội dung có sẵn trong image | Kiểm tra thư mục nguồn và target; mount đúng file hoặc thư mục cần thiết |
| Container thấy thư mục rỗng | Dùng -v với source sai hoặc source chưa tồn tại nên Docker tạo thư mục | Dùng --mount, kiểm tra source trước khi chạy |
| Ứng dụng không đọc được file | UID/GID, mode bit, ACL hoặc SELinux không cho phép đọc | Kiểm tra user process và quyền host |
| Ứng dụng ghi file thất bại | Mount đang readonly hoặc root filesystem readonly | Xác định vị trí cần ghi; cấp volume/tmpfs riêng nếu hợp lý |
| Thư mục con vẫn ghi được | Submount không được chuyển readonly hoặc có mount writable khác | Kiểm tra findmnt và bind-recursive |
| Thay file trên host nhưng ứng dụng vẫn đọc nội dung cũ | Ứng dụng giữ file descriptor hoặc mount file tham chiếu inode cũ | Reload/restart hoặc mount thư mục và cập nhật theo quy trình |
| Compose tự tạo thư mục nguồn | Dùng short syntax hoặc create_host_path mặc định | Dùng long syntax với create_host_path: false khi được hỗ trợ |
| Container đọc được dữ liệu nhưng không nên thấy dữ liệu đó | Read-only không hạn chế quyền đọc | Thu hẹp source, quyền file và người được phép mount |

## 12. Ví dụ triển khai cấu hình chỉ đọc

Giả sử ứng dụng orders-service cần đọc hai file cấu hình từ host và ghi dữ liệu vận hành vào named volume. Root filesystem không cần ghi, nhưng ứng dụng cần /tmp để tạo file tạm.

Docker Compose:

~~~yaml
services:
  orders:
    image: example/orders-service:1.0
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    volumes:
      - type: bind
        source: ./config
        target: /etc/orders
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: orders-data
        target: /var/lib/orders
    restart: unless-stopped

volumes:
  orders-data:
~~~

Thiết kế này có ba vùng với mục đích khác nhau:

- Image root filesystem chỉ đọc, giúp tránh thay đổi ngoài dự kiến.
- Thư mục /etc/orders chỉ đọc, chứa cấu hình được quản lý ngoài image.
- /var/lib/orders là named volume có thể ghi để lưu dữ liệu ứng dụng.
- /tmp là tmpfs cho dữ liệu tạm và bị loại bỏ khi container dừng.

Trước khi triển khai, cần bảo đảm thư mục config tồn tại và UID/GID 10001 có quyền đọc file. Named volume cần được khởi tạo quyền ghi phù hợp. Nếu ứng dụng ghi log ra stdout/stderr, không cần cấp thư mục log riêng trong container.

## 13. Quy trình thiết kế read-only mount

1. Xác định file hoặc thư mục nào ứng dụng chỉ cần đọc.
2. Xác định chính xác đường dẫn nguồn trên host hoặc named volume.
3. Chọn đường dẫn đích không che mất nội dung cần thiết trong image.
4. Dùng --mount với readonly để khai báo rõ loại mount và chế độ truy cập.
5. Xác minh source tồn tại và đúng loại file/thư mục trước khi chạy.
6. Kiểm tra UID/GID, mode bit, ACL và SELinux để ứng dụng có thể đọc.
7. Kiểm tra submount, mount chồng lấn và các đường dẫn writable khác.
8. Nếu ứng dụng cần ghi, cấp riêng volume hoặc tmpfs ở đúng vị trí.
9. Dùng docker inspect và mountinfo để xác minh mount thực tế.
10. Thử nghiệm trong môi trường tương đương production và ghi lại cấu hình.

## 14. Checklist trước khi phát hành

- Source mount đúng đường dẫn và tồn tại trên máy Docker Engine.
- File được mount vào file target; thư mục được mount vào thư mục target phù hợp.
- Mount được khai báo readonly hoặc :ro.
- Không vô tình che file mặc định cần thiết trong image.
- Ứng dụng chạy bằng UID/GID có quyền đọc dữ liệu.
- SELinux hoặc ACL không chặn truy cập hợp lệ.
- Submount được xử lý theo yêu cầu và kernel hỗ trợ.
- Không có mount writable khác mở đường ghi vào cùng dữ liệu.
- Read-only root filesystem được đánh giá riêng với read-only mount.
- Vùng ghi cần thiết được cấp bằng volume hoặc tmpfs có phạm vi hẹp.
- Không mount thêm dữ liệu nhạy cảm ngoài nhu cầu ứng dụng.
- docker inspect và mountinfo xác nhận trạng thái mong muốn.

## 15. Nguyên tắc kết luận

Mount file hoặc thư mục ở chế độ chỉ đọc là cách giới hạn quyền ghi của một workload vào dữ liệu được cung cấp từ bên ngoài image. Dùng --mount với readonly hoặc cú pháp -v có hậu tố :ro; xác minh source, target và quyền đọc; đồng thời kiểm tra submount và các đường dẫn writable khác. Khi cần giới hạn toàn bộ filesystem của container, kết hợp --read-only rồi cấp riêng volume hoặc tmpfs cho những vị trí thực sự cần ghi.

Read-only mount bảo vệ dữ liệu khỏi thao tác ghi qua mount đó trong container thông thường. Nó không làm dữ liệu bí mật, không ngăn host hoặc container khác thay đổi nguồn và không thay thế quyền filesystem hay các cơ chế cô lập khác. Thiết kế tốt cần kết hợp mount hẹp, user không đặc quyền, quyền đọc tối thiểu và kiểm tra cấu hình runtime trước khi phát hành.
