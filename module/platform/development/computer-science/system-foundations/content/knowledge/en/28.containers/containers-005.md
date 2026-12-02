# Bind mount, volume và vòng đời dữ liệu ngoài container

Container thường được tạo, dừng, xóa và tạo lại trong quá trình phát triển hoặc triển khai. Nếu dữ liệu quan trọng chỉ nằm trong lớp ghi của container, dữ liệu đó có thể mất khi container bị xóa hoặc được thay bằng container mới. Vì vậy, ứng dụng cần một nơi lưu trữ có vòng đời độc lập với vòng đời của container.

Docker và các nền tảng container cung cấp những cách gắn dữ liệu từ bên ngoài vào hệ thống tệp của container. Hai cơ chế phổ biến là **bind mount** và **volume**:

- **Bind mount** gắn một đường dẫn cụ thể trên máy host vào một đường dẫn trong container.
- **Volume** là vùng lưu trữ do Docker quản lý, có tên hoặc được tạo tự động, và có thể được gắn vào một hay nhiều container.

Hai cơ chế đều giúp dữ liệu tồn tại ngoài lớp ghi của container, nhưng khác nhau về nơi quản lý, cách tạo, khả năng di chuyển, quyền truy cập và quy trình vận hành. Chọn đúng loại lưu trữ giúp dữ liệu tồn tại qua lần triển khai mới, hỗ trợ sao lưu và giảm nguy cơ xóa nhầm.

## 1. Vì sao dữ liệu cần vòng đời độc lập?

Một container được tạo từ image. Image gồm các lớp chỉ đọc; khi chạy, container có thêm một lớp ghi riêng. Các thay đổi trong filesystem của container thường được ghi vào lớp này.

Ví dụ, ứng dụng ghi tệp log vào /var/log/app.log hoặc cơ sở dữ liệu ghi các trang dữ liệu vào /var/lib/app. Nếu những đường dẫn này chỉ nằm trong lớp ghi của container, chúng gắn với container cụ thể.

Khi container bị xóa và tạo container mới từ cùng image:

- Image vẫn còn.
- Container mới có lớp ghi mới.
- Các thay đổi chỉ tồn tại trong lớp ghi của container cũ không tự xuất hiện trong container mới.

Đây là hành vi có chủ đích. Container được thiết kế để có thể thay thế và tái tạo. Dữ liệu cần tồn tại lâu hơn container phải được đặt ở vùng lưu trữ có vòng đời riêng.

### 1.1. Image, writable layer và mount

    Image (các lớp chỉ đọc)
              |
              v
    Container writable layer
              |
              v
    Filesystem nhìn thấy trong container

Khi một mount được gắn vào đường dẫn trong container, mount đó cung cấp nội dung tại đường dẫn đích. Dữ liệu được ghi qua đường dẫn đã mount đi vào nguồn lưu trữ bên ngoài writable layer của container.

Ví dụ, nếu mount volume vào /var/lib/app, dữ liệu ứng dụng ghi tại /var/lib/app nằm trong volume. Các tệp khác như /tmp/session.txt vẫn có thể nằm trong writable layer nếu không có mount tương ứng.

### 1.2. Mount che khuất nội dung có sẵn

Khi mount một thư mục host hoặc volume vào một thư mục đã có nội dung trong image, nội dung cũ tại đường dẫn đích bị **che khuất** (*obscured*) trong thời gian mount tồn tại. Nội dung trong image không bị xóa, nhưng container không nhìn thấy nó qua đường dẫn đã mount.

Ví dụ, image có sẵn /app/config/default.yml nhưng bind mount thư mục host rỗng vào /app/config. Bên trong container, thư mục này sẽ hiển thị nội dung từ host; default.yml trong image bị che khuất.

Với một volume Docker mới, rỗng, Docker thường sao chép nội dung có sẵn tại vị trí đích trong image vào volume lần đầu mount, trừ khi dùng tùy chọn tắt cơ chế copy. Quy tắc này giúp volume mới bắt đầu với dữ liệu mặc định của image. Bind mount không tự sao chép nội dung thư mục host vào thư mục image; nó che khuất nội dung ở vị trí đích.

## 2. Bind mount là gì?

**Bind mount** gắn một tệp hoặc thư mục có sẵn trên host vào một vị trí bên trong container. Nguồn mount là một đường dẫn host cụ thể; đích là đường dẫn trong filesystem của container.

Ví dụ:

    Host:      /home/dev/project
                    |
                    | bind mount
                    v
    Container: /workspace

Ứng dụng trong container đọc và ghi /workspace nhưng thực tế đang làm việc với nội dung tại /home/dev/project trên host.

Bind mount thường được dùng khi:

- Phát triển ứng dụng và muốn sửa mã trên host, thấy thay đổi ngay trong container.
- Cần chia sẻ một thư mục cấu hình hoặc chứng thư từ host.
- Cần truy cập một thư mục dữ liệu do hệ thống host quản lý.
- Muốn đưa một đường dẫn host cụ thể vào container để xử lý.

### 2.1. Tạo bind mount bằng Docker CLI

Ví dụ với cú pháp --mount:

~~~sh
docker run --rm \
  --mount type=bind,source=/home/dev/project,target=/workspace \
  -w /workspace \
  alpine ls -la
~~~

Các trường:

- type=bind: loại mount là bind mount.
- source: đường dẫn trên host.
- target: đường dẫn đích trong container.
- -w: đặt thư mục làm việc mặc định của tiến trình trong container.

Trên Linux, đường dẫn source thường là đường dẫn tuyệt đối trên host. Trên Docker Desktop, daemon chạy trong môi trường máy ảo hoặc lớp tích hợp; Docker Desktop xử lý việc chia sẻ đường dẫn host theo cấu hình nền tảng.

### 2.2. Cú pháp -v

Có thể viết bind mount bằng tùy chọn -v:

~~~sh
docker run --rm \
  -v /home/dev/project:/workspace \
  -w /workspace \
  alpine ls -la
~~~

Trong cú pháp -v, dấu phân cách giữa source và target là dấu hai chấm. Cú pháp này ngắn nhưng dễ nhầm với volume có tên hoặc đường dẫn tương đối trên một số shell.

### 2.3. --mount và -v khác nhau ở xử lý đường dẫn không tồn tại

Với cú pháp --mount type=bind, nếu source trên host không tồn tại, Docker thường báo lỗi thay vì tự tạo thư mục nguồn.

Với cú pháp -v cho bind mount, Docker có thể tự tạo thư mục nguồn bị thiếu dưới dạng thư mục trên host. Hành vi tự tạo này có thể che giấu lỗi gõ sai đường dẫn và khiến container chạy với một thư mục rỗng ngoài ý muốn.

Trong cấu hình triển khai cần rõ ràng, --mount thường dễ đọc và giúp phát hiện đường dẫn nguồn sai sớm hơn.

## 3. Quyền truy cập và tính chất của bind mount

Bind mount chia sẻ trực tiếp một phần filesystem host. Vì vậy, quyền truy cập trong container có liên quan đến quyền và cơ chế bảo vệ của host.

### 3.1. Quyền đọc/ghi

Mặc định, bind mount thường cho phép đọc và ghi. Nếu ứng dụng chỉ cần đọc cấu hình, nên gắn mount ở chế độ chỉ đọc:

~~~sh
docker run --rm \
  --mount type=bind,source=/etc/myapp,target=/run/config,readonly \
  myapp:latest
~~~

Tùy chọn readonly hoặc ro ngăn tiến trình trong container ghi qua mount đó. Nó không ngăn tiến trình host thay đổi tệp nguồn, và cũng không biến toàn bộ container thành môi trường chỉ đọc.

### 3.2. UID, GID và quyền tệp

Trên Linux, tiến trình container thường có UID/GID được ánh xạ tới danh tính mà kernel dùng để kiểm tra quyền trên filesystem host. Nếu UID/GID không có quyền phù hợp, ứng dụng có thể gặp Permission denied.

Các tình huống thường gặp:

- Thư mục host thuộc UID 1000 nhưng ứng dụng container chạy bằng UID 1001.
- Thư mục được tạo bởi tiến trình chạy root trong container, sau đó ứng dụng không đặc quyền không ghi được.
- Docker chạy rootless hoặc bật user namespace remapping nên ánh xạ UID/GID khác với giả định ban đầu.
- Thư mục cha trên host không có quyền search/execute cần thiết.

Không nên giải quyết mọi lỗi quyền bằng cách chạy container với root hoặc chmod 777. Hãy xác định UID/GID thực tế, quyền của thư mục và chính sách user namespace rồi cấp quyền tối thiểu.

### 3.3. SELinux và nhãn bảo mật

Trên host có SELinux, quyền Unix thông thường có thể đúng nhưng chính sách nhãn vẫn chặn container truy cập bind mount. Docker hỗ trợ các tùy chọn nhãn như :z hoặc :Z trong cú pháp -v trên những môi trường phù hợp:

- z: đánh dấu nội dung để nhiều container có thể chia sẻ theo nhãn phù hợp.
- Z: dùng nhãn riêng cho một container.

Các tùy chọn này có thể thay đổi nhãn bảo mật của nội dung host. Chỉ sử dụng khi hiểu chính sách SELinux và phạm vi chia sẻ; không áp dụng tùy tiện lên thư mục hệ thống hoặc dữ liệu nhạy cảm.

### 3.4. Rủi ro bảo mật

Bind mount thư mục nhạy cảm như /, /etc, thư mục chứa socket quản trị hoặc thư mục dữ liệu của host có thể trao cho container quyền ảnh hưởng lớn đến host.

Một container bị xâm nhập có thể sửa hoặc xóa tệp host nếu mount cho phép ghi và danh tính của tiến trình có quyền. Vì vậy:

- Chỉ mount đúng thư mục ứng dụng cần.
- Dùng read-only nếu container không cần ghi.
- Tránh mount toàn bộ filesystem host.
- Không đưa Docker socket vào container trừ khi có lý do rõ ràng; quyền truy cập socket Docker thường tương đương quyền điều khiển daemon.
- Kiểm soát UID/GID và chính sách MAC như SELinux/AppArmor.

## 4. Volume là gì?

**Volume** là vùng lưu trữ được Docker quản lý và gắn vào container. Volume có vòng đời riêng, không phụ thuộc trực tiếp vào một container cụ thể.

Với local volume driver mặc định trên Linux, dữ liệu thường được lưu trong vùng quản lý của Docker, thường nằm dưới thư mục dữ liệu Docker. Tuy nhiên, ứng dụng không nên dựa vào đường dẫn vật lý nội bộ đó; hãy dùng tên volume và lệnh Docker để quản lý.

Volume phù hợp với:

- Dữ liệu cơ sở dữ liệu.
- Tệp tải lên do người dùng tạo.
- Dữ liệu ứng dụng cần tồn tại qua lần thay container.
- Dữ liệu cần chia sẻ giữa nhiều container trên cùng host.
- Dữ liệu được quản lý bởi plugin hoặc volume driver bên ngoài.

### 4.1. Tạo named volume

Tạo volume có tên:

~~~sh
docker volume create app-data
~~~

Gắn vào container:

~~~sh
docker run -d \
  --name app \
  --mount type=volume,source=app-data,target=/var/lib/app \
  myapp:latest
~~~

Tên app-data giúp nhận diện và quản lý volume rõ ràng. Khi container app bị xóa, volume vẫn còn trừ khi có thao tác riêng xóa volume.

### 4.2. Xem và kiểm tra volume

~~~sh
docker volume ls
docker volume inspect app-data
~~~

inspect hiển thị thông tin như tên, driver, nhãn và mountpoint mà Docker quản lý. Mountpoint là chi tiết triển khai của daemon; ứng dụng nên quản lý dữ liệu thông qua volume thay vì tự thao tác trực tiếp vào thư mục nội bộ này.

### 4.3. Gắn named volume bằng -v

~~~sh
docker run --rm \
  -v app-data:/var/lib/app \
  myapp:latest
~~~

Khi phần source không phải đường dẫn host mà là tên volume, Docker hiểu đây là volume. Dùng tên rõ ràng giúp tránh nhầm lẫn giữa bind mount và volume.

## 5. Named volume và anonymous volume

Docker có hai dạng volume thường gặp:

### Named volume

Named volume có tên do người dùng đặt, ví dụ app-data hoặc postgres-data. Tên này giúp:

- Gắn lại volume vào container mới.
- Chia sẻ volume giữa các container khi cần.
- Sao lưu và phục hồi theo tên.
- Thể hiện vai trò của dữ liệu trong cấu hình triển khai.

Ví dụ:

~~~sh
docker run -d \
  --name database \
  --mount type=volume,source=postgres-data,target=/var/lib/postgresql/data \
  postgres:latest
~~~

### Anonymous volume

Anonymous volume được Docker tạo khi cấu hình volume không chỉ định tên, chẳng hạn:

~~~sh
docker run -d \
  --name worker \
  -v /var/cache/app \
  myapp:latest
~~~

Docker tạo volume với định danh tự sinh. Nó vẫn có thể tồn tại sau khi container dừng hoặc bị xóa, tùy cách xóa container và tùy chọn sử dụng.

Anonymous volume có ích khi dữ liệu chỉ cần gắn với một lần chạy hoặc khi image khai báo VOLUME. Tuy nhiên, vì tên khó nhớ và khó quản lý, chúng dễ bị bỏ quên. Với dữ liệu cần lưu lâu dài, named volume thường dễ vận hành hơn.

### So sánh

| Tiêu chí | Named volume | Anonymous volume |
|---|---|---|
| Tên | Do người dùng đặt | Docker sinh |
| Gắn lại vào container mới | Dễ bằng tên | Cần tra cứu định danh |
| Khả năng quản lý | Rõ vai trò, dễ tự động hóa | Dễ tích tụ volume không còn dùng |
| Phù hợp | Dữ liệu cần vòng đời rõ ràng | Dữ liệu tạm hoặc volume do image khai báo |

## 6. Bind mount và volume khác nhau thế nào?

| Tiêu chí | Bind mount | Volume |
|---|---|---|
| Nguồn dữ liệu | Đường dẫn cụ thể trên host | Vùng lưu trữ do Docker quản lý |
| Tạo nguồn | Người dùng chuẩn bị đường dẫn host | Docker tạo hoặc quản lý volume |
| Cách nhận diện | Source path | Tên volume hoặc định danh tự sinh |
| Dùng trong phát triển | Rất phù hợp để chia sẻ source code | Phù hợp lưu dữ liệu phát sinh |
| Dùng cho database | Có thể, nhưng cần quản lý đường dẫn host | Thường là lựa chọn tiện lợi hơn |
| Di chuyển | Phụ thuộc đường dẫn và filesystem host | Có thể dùng driver hoặc quy trình backup/restore |
| Quyền truy cập | Gắn chặt với quyền và chính sách host path | Vẫn chịu quyền filesystem, nhưng Docker quản lý vùng dữ liệu |
| Phụ thuộc host | Cao, vì chỉ định trực tiếp một đường dẫn | Thấp hơn ở mức cấu hình ứng dụng; driver vẫn phụ thuộc hạ tầng |

Không có loại nào luôn tốt hơn. Bind mount phù hợp khi cần truy cập đúng đường dẫn host. Volume phù hợp khi muốn Docker quản lý vùng dữ liệu có vòng đời riêng.

## 7. Vòng đời container và vòng đời volume

Điểm quan trọng nhất là thao tác với container không đồng nghĩa thao tác với volume.

| Thao tác | Container | Named volume được gắn vào |
|---|---|---|
| stop | Dừng tiến trình | Dữ liệu vẫn còn |
| start | Chạy lại cùng container | Dữ liệu vẫn được gắn |
| restart | Khởi động lại container | Dữ liệu vẫn còn |
| rm container | Xóa container | Named volume vẫn còn |
| tạo container mới và gắn cùng volume | Container mới, writable layer mới | Dữ liệu cũ xuất hiện qua mount |
| rm volume | Không tác động container nếu volume không được gắn | Xóa dữ liệu trong volume |

### 7.1. Thử nghiệm vòng đời với named volume

~~~sh
docker volume create demo-data

docker run --name writer \
  --mount type=volume,source=demo-data,target=/data \
  alpine sh -c "echo persistent-data > /data/message.txt"

docker rm writer

docker run --rm \
  --mount type=volume,source=demo-data,target=/data,readonly \
  alpine cat /data/message.txt
~~~

Container writer bị xóa nhưng tệp message.txt vẫn được đọc từ demo-data. Container thứ hai là một container mới, có writable layer riêng nhưng được gắn cùng volume.

Khi hoàn tất thí nghiệm và không cần dữ liệu nữa:

~~~sh
docker volume rm demo-data
~~~

Lệnh cuối xóa volume và dữ liệu trong đó. Hãy chắc chắn volume không còn chứa dữ liệu cần giữ trước khi thực hiện.

### 7.2. Xóa container không tự động xóa mọi volume

Named volume thường không bị xóa khi xóa container. Đây là cơ chế bảo vệ dữ liệu có chủ đích.

Anonymous volume có thể được giữ lại hoặc bị xóa tùy cách xóa container:

- docker rm -v xóa anonymous volume được gắn với container theo quy tắc Docker; named volume không bị xóa bởi tùy chọn này.
- docker run --rm tự xóa container khi tiến trình kết thúc và cũng dọn anonymous volume gắn với container đó; named volume vẫn được giữ.
- docker compose down mặc định xóa container và network do Compose quản lý, còn volume được giữ.
- docker compose down -v yêu cầu xóa các volume được khai báo trong cấu hình Compose và anonymous volume gắn với container; external volume không bị Compose xóa.

Trước khi dùng lệnh dọn dẹp, cần kiểm tra chính xác volume nào là dữ liệu cần giữ.

## 8. Volume trong Docker Compose

Docker Compose cho phép khai báo volume ở cấp dự án rồi gắn vào dịch vụ. Cách này giúp cấu hình dữ liệu nằm cùng định nghĩa triển khai.

Ví dụ:

~~~yaml
services:
  database:
    image: postgres:latest
    volumes:
      - database-data:/var/lib/postgresql/data

  api:
    image: example-api:latest
    volumes:
      - ./config:/app/config:ro

volumes:
  database-data:
~~~

Trong ví dụ:

- database-data là named volume do Compose quản lý trong phạm vi dự án.
- ./config:/app/config:ro là bind mount từ thư mục config tương đối với project directory vào container ở chế độ chỉ đọc.
- Database ghi dữ liệu vào volume, còn API chỉ đọc cấu hình từ host.

Compose thường thêm tiền tố tên dự án vào tài nguyên do nó quản lý. Tên thực tế có thể giống project_database-data. Có thể dùng thuộc tính name để đặt tên volume rõ ràng, hoặc external nếu volume đã được tạo bên ngoài dự án.

### 8.1. Khai báo bind mount dạng dài

Ví dụ:

~~~yaml
services:
  api:
    image: example-api:latest
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
        bind:
          create_host_path: false
~~~

create_host_path: false giúp Compose báo lỗi nếu thư mục host không tồn tại, thay vì âm thầm tạo một thư mục rỗng. Điều này hữu ích để phát hiện lỗi cấu hình đường dẫn.

### 8.2. Dùng volume có sẵn bên ngoài Compose

~~~yaml
volumes:
  shared-data:
    external: true
    name: shared-data
~~~

Khi khai báo external: true, Compose sử dụng volume đã tồn tại và không quản lý việc tạo/xóa volume đó như tài nguyên nội bộ dự án. Nếu volume chưa tồn tại, quá trình triển khai sẽ báo lỗi.

## 9. Volume driver và lưu trữ từ xa

Volume không nhất thiết phải nằm trên filesystem local của Docker host. Docker volume driver có thể kết nối với các hệ thống lưu trữ khác, tùy driver và môi trường:

- Ổ đĩa hoặc filesystem local.
- NFS hoặc filesystem mạng.
- Hệ thống lưu trữ block hoặc file từ xa qua plugin.
- Dịch vụ lưu trữ do nhà cung cấp hạ tầng hỗ trợ.

Ví dụ khái niệm:

~~~sh
docker volume create \
  --driver local \
  app-data
~~~

Driver local là driver mặc định phổ biến. Driver khác có thể yêu cầu tham số, plugin, thông tin xác thực hoặc cấu hình mạng.

Khi dùng storage từ xa, cần đánh giá:

- Độ trễ và thông lượng.
- Khả năng chịu lỗi của mạng và storage backend.
- Ngữ nghĩa khóa, cache và consistency.
- Khả năng mount đồng thời từ nhiều host.
- Chính sách snapshot, backup và phục hồi.
- Mã hóa dữ liệu khi truyền và khi lưu.

Không phải volume driver nào cũng cho phép nhiều container trên nhiều host ghi đồng thời an toàn. Điều này phụ thuộc loại storage và giao thức chia sẻ.

## 10. Bind mount, volume và tmpfs

Ngoài bind mount và volume, Docker còn hỗ trợ **tmpfs mount** trên Linux. Dữ liệu tmpfs được lưu trong bộ nhớ của host, không được giữ như volume bền vững.

| Loại mount | Nguồn | Dữ liệu tồn tại đến khi nào? | Ví dụ |
|---|---|---|---|
| Bind mount | Đường dẫn host | Theo vòng đời dữ liệu host | Source code, cấu hình |
| Named volume | Vùng Docker quản lý | Đến khi volume bị xóa | Database, uploads |
| Anonymous volume | Volume có định danh tự sinh | Đến khi bị dọn theo vòng đời/quy tắc xóa | Dữ liệu phụ do image khai báo |
| tmpfs | Bộ nhớ host | Khi mount/container kết thúc theo cơ chế nền tảng | Tệp tạm, dữ liệu nhạy cảm tạm thời |

Ví dụ tmpfs:

~~~sh
docker run --rm \
  --mount type=tmpfs,target=/run/cache,tmpfs-size=64m \
  alpine sh -c "df -h /run/cache"
~~~

tmpfs không phải giải pháp backup hoặc lưu dữ liệu lâu dài. Nội dung có thể biến mất khi container dừng hoặc mount bị tháo.

## 11. Sao lưu và phục hồi volume

Volume tồn tại độc lập với container nhưng không tự động có bản sao dự phòng. Nếu host hỏng, volume local có thể mất cùng ổ đĩa. Nếu người vận hành xóa nhầm volume, dữ liệu cũng có thể mất.

Một quy trình bảo vệ dữ liệu cần xác định:

- Dữ liệu nào cần backup.
- Tần suất backup và thời gian lưu giữ.
- Mục tiêu mất dữ liệu tối đa chấp nhận được (RPO).
- Thời gian phục hồi tối đa chấp nhận được (RTO).
- Cách kiểm tra bản backup có thể phục hồi.
- Ai được quyền đọc, sao chép hoặc xóa bản backup.

### 11.1. Backup volume khi dữ liệu tĩnh

Với volume chứa tệp thông thường và không có tiến trình đang ghi, có thể mount volume chỉ đọc vào container công cụ rồi đóng gói dữ liệu ra một thư mục backup trên host.

Ví dụ trên shell kiểu Unix:

~~~sh
docker run --rm \
  --mount type=volume,source=app-data,target=/data,readonly \
  --mount type=bind,source="$PWD",target=/backup \
  alpine \
  tar czf /backup/app-data.tgz -C /data .
~~~

Lệnh này tạo app-data.tgz trong thư mục hiện tại của host. Cần bảo đảm thư mục hiện tại được Docker Desktop chia sẻ nếu đang dùng Docker Desktop.

### 11.2. Backup cơ sở dữ liệu đang chạy

Không nên giả định chỉ cần tar thư mục dữ liệu của database đang hoạt động là có bản backup nhất quán. Database có thể đang ghi nhiều tệp liên quan, cập nhật journal hoặc thay đổi checkpoint. Bản sao ở giữa các thao tác có thể không khôi phục được.

Các lựa chọn phù hợp hơn:

- Dùng công cụ backup logic hoặc physical backup do database cung cấp.
- Dùng chế độ backup nhất quán, snapshot có phối hợp với database hoặc cơ chế freeze/quiesce phù hợp.
- Tạm dừng ghi hoặc dừng dịch vụ nếu quy trình cho phép và thời gian dừng chấp nhận được.
- Kiểm tra tính nhất quán bằng cách phục hồi thử vào môi trường riêng.

Snapshot của filesystem hoặc storage không tự động tương đương backup nhất quán ở tầng ứng dụng. Cần tuân thủ hướng dẫn của hệ quản trị dữ liệu.

### 11.3. Phục hồi

Phục hồi thường gồm:

1. Tạo volume đích hoặc chuẩn bị storage backend.
2. Dừng hoặc cô lập dịch vụ đang ghi vào dữ liệu đích.
3. Khôi phục bản backup vào volume.
4. Đặt quyền sở hữu và quyền truy cập đúng.
5. Khởi chạy dịch vụ và kiểm tra trạng thái.
6. Xác minh dữ liệu ở mức ứng dụng, không chỉ xác nhận tệp đã được giải nén.

Ví dụ khái niệm phục hồi tệp từ archive vào volume:

~~~sh
docker volume create app-data-restored

docker run --rm \
  --mount type=volume,source=app-data-restored,target=/data \
  --mount type=bind,source="$PWD",target=/backup,readonly \
  alpine \
  tar xzf /backup/app-data.tgz -C /data
~~~

Đây là ví dụ cho dữ liệu tệp tĩnh. Với database, cần dùng quy trình phục hồi do database hỗ trợ và kiểm tra phiên bản, quyền, cấu hình cùng tính toàn vẹn.

## 12. Di chuyển dữ liệu giữa host hoặc môi trường

Named volume không tự động được sao chép sang host khác. Tên volume chỉ là định danh trong phạm vi Docker daemon hoặc driver tương ứng.

Để di chuyển:

1. Chọn công cụ backup phù hợp với loại dữ liệu.
2. Tạo bản backup có thể mang đi, có checksum và metadata cần thiết.
3. Chuyển backup đến host đích bằng kênh an toàn.
4. Tạo volume mới hoặc cấu hình driver ở host đích.
5. Phục hồi dữ liệu và đặt quyền đúng.
6. Kiểm tra ứng dụng trước khi chuyển traffic.

Bind mount phụ thuộc đường dẫn host. Nếu chuyển container sang máy khác, cần tạo lại đường dẫn và đưa dữ liệu đến đúng vị trí. Một cấu hình dùng /home/alice/project trên máy phát triển có thể không tồn tại trên máy triển khai.

Để giảm phụ thuộc môi trường, cấu hình mount nên dùng biến hoặc cấu hình triển khai phù hợp, nhưng cần tránh cho phép giá trị đường dẫn không tin cậy quyết định mount nhạy cảm.

## 13. Quyền sở hữu, người dùng container và khởi tạo volume

Một volume mới có thể nhận nội dung ban đầu từ thư mục image tại mount target. Quyền owner/group của các tệp được sao chép có thể ảnh hưởng đến khả năng chạy ứng dụng dưới user không đặc quyền.

Ví dụ, image chuẩn bị /var/lib/app với owner UID 10001. Khi volume rỗng được mount lần đầu, Docker có thể khởi tạo volume từ nội dung tại vị trí đó. Nhưng nếu volume đã có dữ liệu từ lần chạy trước, dữ liệu cũ và quyền cũ vẫn có thể được giữ.

Các điểm cần kiểm tra:

- Container chạy với USER nào trong image hoặc user override.
- UID/GID của tiến trình thực tế.
- Owner/group của dữ liệu trong volume hoặc bind mount.
- Quyền search trên các thư mục cha.
- User namespace remapping hoặc rootless mode.
- SELinux/AppArmor và chính sách bảo mật bổ sung.

Không nên dùng lệnh chown đệ quy trên một thư mục host lớn nếu chưa xác định rõ phạm vi. Một thao tác sai có thể đổi quyền của dữ liệu ngoài container hoặc gây ảnh hưởng đến dịch vụ khác.

## 14. Thiết kế đường dẫn lưu trữ trong ứng dụng

Ứng dụng nên phân biệt dữ liệu theo mục đích và vòng đời:

| Loại dữ liệu | Vị trí gợi ý | Cách lưu trữ |
|---|---|---|
| Mã nguồn khi phát triển | /workspace | Bind mount |
| Cấu hình môi trường | /app/config | Bind mount chỉ đọc hoặc secret/config facility |
| Dữ liệu database | /var/lib/app | Named volume hoặc storage chuyên dụng |
| Tệp người dùng tải lên | /var/lib/app/uploads | Named volume hoặc object storage |
| Cache có thể tái tạo | /var/cache/app | Volume hoặc tmpfs tùy nhu cầu |
| Tệp tạm | /tmp hoặc /run | tmpfs hoặc filesystem tạm |
| Log | stdout/stderr hoặc vùng log được quản lý | Logging driver hoặc hệ thống log |

Không phải dữ liệu nào cũng nên đặt trong volume. Log thường được đưa ra stdout/stderr để nền tảng thu thập qua logging driver. Tệp tạm có thể nằm trong tmpfs. Tệp người dùng và dữ liệu database cần chính sách lưu giữ, backup và phục hồi rõ ràng.

Với dữ liệu lớn hoặc cần chia sẻ giữa nhiều dịch vụ, object storage hoặc dịch vụ dữ liệu chuyên dụng có thể phù hợp hơn việc gắn chung một volume.

## 15. Quan sát và chẩn đoán mount

Một số lệnh Docker hữu ích:

~~~sh
# Liệt kê container
docker ps -a

# Xem các mount của container
docker inspect app

# Liệt kê volume
docker volume ls

# Xem thông tin volume
docker volume inspect app-data

# Xem các volume không còn được container sử dụng
docker volume ls
~~~

Khi container không đọc/ghi được dữ liệu, kiểm tra theo thứ tự:

1. Mount có được gắn vào đúng target không?
2. Source có tồn tại và có đúng dữ liệu không?
3. Đang dùng bind mount hay volume? Tên volume có đúng không?
4. Mount có đang ở chế độ read-only không?
5. UID/GID và quyền thư mục có cho phép thao tác không?
6. Có user namespace, SELinux hoặc AppArmor chặn không?
7. Có phải nội dung trong image đã bị mount che khuất không?
8. Ứng dụng có đang ghi vào đường dẫn khác với đường dẫn đã mount không?
9. Volume có đầy dung lượng hoặc backend từ xa mất kết nối không?

Một ứng dụng báo file not found có thể do mount một thư mục rỗng lên vị trí chứa dữ liệu mặc định trong image. Lỗi permission denied có thể đến từ UID/GID hoặc nhãn bảo mật. Lỗi dữ liệu biến mất có thể do ứng dụng ghi vào writable layer thay vì mount.

## 16. Những lỗi vận hành thường gặp

### 16.1. Ghi dữ liệu vào writable layer

Ứng dụng ghi vào /app/data nhưng volume lại gắn ở /var/lib/app. Khi container bị thay, dữ liệu ở /app/data mất cùng container. Cần xác nhận đường dẫn ứng dụng thực sự sử dụng.

### 16.2. Dùng bind mount đường dẫn sai

Đường dẫn host bị gõ sai có thể khiến -v tạo thư mục rỗng. Container vẫn khởi động nhưng không có cấu hình hoặc dữ liệu mong muốn. Dùng --mount và kiểm tra source giúp phát hiện lỗi sớm.

### 16.3. Xóa volume khi dọn môi trường

Lệnh docker compose down -v hoặc docker volume prune có thể xóa dữ liệu không còn được container tham chiếu. Cần kiểm tra volume và backup trước khi dọn dẹp.

### 16.4. Chia sẻ volume cho nhiều writer mà không có giao thức

Hai container cùng ghi một volume không tự động có nghĩa ứng dụng an toàn. Nếu cùng sửa một tệp hoặc database mà không có khóa và giao thức đồng bộ phù hợp, có thể phát sinh race, hỏng dữ liệu hoặc trạng thái không nhất quán.

### 16.5. Xem volume là backup

Volume chỉ giúp tách dữ liệu khỏi vòng đời container. Nó không bảo vệ khỏi hỏng ổ đĩa, lỗi host, ransomware, xóa nhầm hoặc lỗi ứng dụng. Cần backup độc lập và kiểm tra khả năng phục hồi.

### 16.6. Dùng read-only không đúng mục tiêu

Read-only mount bảo vệ nguồn dữ liệu qua mount đó khỏi ghi từ container, nhưng ứng dụng có thể cần một thư mục riêng để ghi cache hoặc log. Hãy tách cấu hình chỉ đọc khỏi vùng dữ liệu cần ghi.

## 17. Docker Compose: ví dụ hoàn chỉnh cho ứng dụng và database

Ví dụ sau dùng bind mount chỉ đọc cho cấu hình, named volume cho dữ liệu database và một thư mục riêng cho dữ liệu người dùng:

~~~yaml
services:
  database:
    image: postgres:latest
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD: change-this-example-secret
    volumes:
      - database-data:/var/lib/postgresql/data

  api:
    image: example-api:latest
    depends_on:
      - database
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
        bind:
          create_host_path: false
      - uploads-data:/app/uploads

volumes:
  database-data:
  uploads-data:
~~~

Đây là cấu hình minh họa, không phải cấu hình production hoàn chỉnh. Mật khẩu không nên đặt trực tiếp trong tệp Compose được quản lý phiên bản; hãy dùng secret facility hoặc cơ chế cấp phát bí mật phù hợp môi trường. depends_on cơ bản không bảo đảm database đã sẵn sàng nhận kết nối; ứng dụng vẫn cần retry hoặc health check.

Vòng đời:

- docker compose up tạo container và volume nếu chưa có.
- docker compose stop dừng container, dữ liệu volume vẫn còn.
- docker compose down xóa container và network do Compose quản lý, volume thông thường vẫn còn.
- docker compose down -v xóa volume thuộc phạm vi cấu hình Compose và anonymous volume liên quan; cần kiểm tra trước vì dữ liệu có thể mất.

## 18. Container và lưu trữ trong hệ điều phối

Trong môi trường điều phối như Kubernetes, khái niệm lưu trữ được biểu diễn qua các đối tượng như PersistentVolume (PV), PersistentVolumeClaim (PVC) và StorageClass. Pod có thể được gắn volume thông qua cấu hình khai báo.

Mô hình này có mục tiêu tương tự: tách vòng đời dữ liệu khỏi vòng đời container hoặc Pod. Tuy nhiên, PV/PVC là abstraction của Kubernetes, không đồng nhất với named volume Docker. Cách cấp phát, gắn volume, access mode và chính sách reclaim phụ thuộc storage class và driver CSI.

Khi Pod được tạo lại, dữ liệu có thể tiếp tục tồn tại nếu volume phía dưới có chính sách lưu giữ phù hợp. Xóa PVC hoặc PV có thể kích hoạt hành vi reclaim tùy cấu hình, nên cần hiểu rõ chính sách trước khi xóa tài nguyên.

## 19. Checklist chọn và vận hành storage

Trước khi đưa ứng dụng vào sử dụng, hãy trả lời:

1. Dữ liệu nào phải tồn tại sau khi container bị xóa?
2. Dữ liệu nào chỉ là cache hoặc tệp tạm có thể tái tạo?
3. Nguồn dữ liệu cần là đường dẫn host cụ thể hay vùng Docker quản lý?
4. Container cần đọc, ghi hay chỉ đọc?
5. UID/GID nào sở hữu dữ liệu và tiến trình chạy dưới danh tính nào?
6. Có cần chia sẻ dữ liệu giữa nhiều container hoặc nhiều host không?
7. Có yêu cầu nhất quán khi nhiều tiến trình ghi đồng thời không?
8. Backup được thực hiện ở tầng filesystem hay bằng công cụ ứng dụng?
9. Đã thử phục hồi và xác minh dữ liệu chưa?
10. Lệnh dọn dẹp nào có thể xóa volume và ai được phép chạy?

Một lựa chọn đơn giản thường là bind mount chỉ đọc cho cấu hình, named volume cho dữ liệu cần lưu giữ và tmpfs cho dữ liệu tạm nhạy cảm. Tuy nhiên, quyết định cuối cùng phải dựa trên cách ứng dụng truy cập dữ liệu, yêu cầu backup và nền tảng triển khai.

## 20. Những nhầm lẫn thường gặp

- **Xóa container không đồng nghĩa xóa named volume.** Hai tài nguyên có vòng đời riêng.
- **Volume không phải backup.** Volume vẫn có thể mất khi host hoặc storage backend gặp sự cố.
- **Bind mount không sao chép dữ liệu image ra host.** Nó gắn đường dẫn host và che khuất nội dung tại target trong container.
- **Volume mới rỗng có thể được khởi tạo bằng nội dung tại target trong image.** Hành vi này khác bind mount.
- **Dữ liệu chỉ bền vững nếu ứng dụng ghi đúng đường dẫn đã mount.** Ghi nhầm writable layer vẫn mất khi container bị xóa.
- **Read-only mount không làm toàn bộ container read-only.** Nó chỉ giới hạn ghi qua mount cụ thể.
- **Hai container cùng mount một volume không tự động an toàn khi cùng ghi.** Ứng dụng vẫn cần quy tắc đồng bộ và nhất quán.
- **Named volume không tự di chuyển theo container sang host khác.** Cần driver dùng chung hoặc backup/restore.
- **docker compose down và docker compose down -v có tác động khác nhau.** Tùy chọn -v có thể xóa dữ liệu volume.
- **Anonymous volume không phải lúc nào cũng tự mất khi container dừng.** Cần hiểu quy tắc xóa và dọn dẹp của lệnh đang dùng.

## 21. Tự kiểm tra

1. Vì sao dữ liệu trong writable layer có thể mất khi container bị xóa?
2. Bind mount khác volume ở nguồn lưu trữ và cách quản lý như thế nào?
3. Vì sao mount một thư mục host rỗng vào thư mục đã có nội dung trong image có thể làm ứng dụng thiếu tệp?
4. Named volume và anonymous volume khác nhau ở khả năng nhận diện và quản lý ra sao?
5. Điều gì xảy ra với named volume khi chạy docker rm container?
6. docker compose down khác docker compose down -v như thế nào?
7. Vì sao database đang chạy cần quy trình backup nhất quán ở tầng ứng dụng?
8. I/O qua bind mount có thể bị từ chối dù quyền trong container trông có vẻ đúng vì những nguyên nhân nào?
9. Khi nào nên dùng read-only bind mount, named volume hoặc tmpfs?
10. Vì sao chia sẻ một volume giữa nhiều container không tự bảo đảm tính nhất quán?
11. Volume driver từ xa cần được đánh giá những yếu tố vận hành nào?
12. Vì sao phải thử phục hồi backup thay vì chỉ kiểm tra archive đã được tạo?

Khi trả lời được các câu hỏi này, người học có thể phân biệt bind mount, named volume, anonymous volume và tmpfs; giải thích cách dữ liệu đi qua mount; quản lý vòng đời dữ liệu độc lập với container; cấu hình Compose; và xây dựng quy trình backup, phục hồi, phân quyền cùng dọn dẹp an toàn.
