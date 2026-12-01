# Dữ liệu biến mất do ghi vào writable layer hoặc gắn nhầm volume

## 1. Mục tiêu và phạm vi

Một ứng dụng container có thể ghi file thành công và đọc lại được, nhưng dữ liệu lại biến mất sau khi container được tạo lại. Một nguyên nhân phổ biến là ứng dụng ghi dữ liệu vào **writable layer** của container thay vì volume hoặc bind mount có vòng đời độc lập. Một nguyên nhân khác là volume được gắn nhầm vào đường dẫn, khiến ứng dụng đọc một thư mục rỗng hoặc ghi dữ liệu sang nơi người vận hành không kiểm tra.

Container image gồm các layer chỉ đọc; mỗi container có thêm writable layer riêng. Writable layer tồn tại cùng container. Khi container bị xóa, dữ liệu chỉ nằm trong layer này cũng bị xóa theo. Việc stop rồi start lại cùng container thường vẫn giữ layer, nhưng tạo container mới từ image không mang theo các thay đổi của container cũ.

Volume và bind mount cung cấp vùng lưu trữ tách khỏi writable layer. Tuy nhiên, mount được gắn vào một đường dẫn trong container sẽ che nội dung image hoặc writable layer tại đường dẫn đó. Nếu mount nhầm target, mount rỗng hoặc source không đúng, dữ liệu có thể vẫn còn nhưng ứng dụng đang nhìn vào một nơi khác.

Bài học thuộc chương **Chẩn đoán các lỗi container thường gặp** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào vòng đời dữ liệu và cách xác định chính xác dữ liệu đang được ghi ở đâu.

Sau bài học, người học có thể:

- Phân biệt writable layer, named volume, anonymous volume và bind mount.
- Giải thích dữ liệu nào còn sau stop, restart, remove và recreate container.
- Nhận biết mount target che khuất nội dung có sẵn trong image.
- Kiểm tra source, destination và loại mount bằng docker inspect.
- Kiểm tra cấu hình volume đã phân giải trong Docker Compose.
- Chẩn đoán trường hợp volume rỗng, gắn sai đường dẫn hoặc ứng dụng ghi nhầm vị trí.
- Sao lưu và phục hồi dữ liệu trước khi thay đổi mount hoặc xóa container.
- Thiết kế cấu hình lưu trữ bền vững và kiểm thử vòng đời dữ liệu.

## 2. Dữ liệu nằm ở đâu trong container?

### 2.1. Image layer và writable layer

Image được tạo từ nhiều layer chỉ đọc. Khi tạo container, Docker bổ sung một writable layer ở phía trên các image layer. Tiến trình trong container nhìn thấy một filesystem hợp nhất, nhưng thao tác ghi vào các file thuộc image thường tạo bản sao hoặc thay đổi trong writable layer theo cơ chế storage driver.

Mô hình khái quát:

~~~mermaid
flowchart TB
    A["Container filesystem nhìn thấy"] --> B["Writable layer của container"]
    B --> C["Image layer 3: chỉ đọc"]
    C --> D["Image layer 2: chỉ đọc"]
    D --> E["Image layer 1: chỉ đọc"]
    F["Volume hoặc bind mount"] -. "Được gắn vào một đường dẫn cụ thể" .-> A
~~~

Writable layer thuộc riêng một container. Một container khác được tạo từ cùng image có writable layer khác và không nhìn thấy các thay đổi trong writable layer của container trước.

### 2.2. Dữ liệu nào mất khi xóa container?

| Thao tác | Writable layer của container | Named volume | Bind mount |
|---|---|---|---|
| docker stop rồi docker start cùng container | Còn | Còn | Còn |
| Restart cùng container | Còn | Còn | Còn |
| docker rm container | Bị xóa | Thường còn | Dữ liệu ở source host còn |
| Tạo container mới từ cùng image | Layer mới, không có thay đổi cũ | Có thể gắn lại volume cũ | Có thể gắn lại source cũ |
| Xóa volume | Không liên quan đến layer | Dữ liệu volume bị xóa | Không áp dụng |
| Xóa thư mục source bind mount trên host | Không liên quan | Không liên quan | Dữ liệu source bị xóa hoặc thay đổi theo thao tác host |

Stop/start không tạo container mới. Nếu dữ liệu chỉ nằm trong writable layer, nó thường còn sau khi stop/start cùng container nhưng mất khi container bị remove và recreate.

### 2.3. Ví dụ ghi dữ liệu vào writable layer

~~~bash
docker run -d --name app-lab alpine:3.21 sleep 3600
docker exec app-lab sh -c 'mkdir -p /var/lib/app && echo sample > /var/lib/app/data.txt'
docker exec app-lab cat /var/lib/app/data.txt
~~~

File đọc được vì nó được ghi vào filesystem của container. Nếu xóa và tạo lại container:

~~~bash
docker rm -f app-lab
docker run -d --name app-lab alpine:3.21 sleep 3600
docker exec app-lab ls -la /var/lib/app
~~~

Container mới không có file data.txt. File trước đó thuộc writable layer của container cũ và đã bị xóa cùng container.

Không nên dùng writable layer làm nơi lưu database, upload, tài liệu người dùng hoặc dữ liệu cần giữ qua lần triển khai. Writable layer phù hợp với dữ liệu tạm, cache có thể tạo lại hoặc thay đổi không cần tồn tại độc lập với container.

## 3. Volume và bind mount khác nhau thế nào?

### 3.1. Docker volume

Volume do Docker quản lý và có vòng đời độc lập với container. Named volume có tên do người vận hành hoặc cấu hình Compose đặt. Docker lưu dữ liệu trong vùng lưu trữ volume của Engine; người dùng thường thao tác qua Docker CLI thay vì truy cập trực tiếp đường dẫn nội bộ.

Tạo và gắn named volume:

~~~bash
docker volume create app-data
docker run -d \
  --name app-lab \
  --mount type=volume,source=app-data,target=/var/lib/app \
  alpine:3.21 sleep 3600
~~~

Dữ liệu ghi vào /var/lib/app được lưu trong volume app-data. Xóa container không xóa named volume:

~~~bash
docker rm -f app-lab
docker run -d \
  --name app-lab-2 \
  --mount type=volume,source=app-data,target=/var/lib/app \
  alpine:3.21 sleep 3600
~~~

Container mới gắn cùng volume có thể đọc lại dữ liệu đã lưu.

### 3.2. Bind mount

Bind mount ánh xạ một file hoặc thư mục cụ thể trên host vào đường dẫn trong container. Source là đường dẫn host do người vận hành chỉ định.

~~~bash
docker run -d \
  --name app-lab \
  --mount type=bind,source=/srv/app-data,target=/var/lib/app \
  alpine:3.21 sleep 3600
~~~

Dữ liệu trong /var/lib/app của container được lưu tại /srv/app-data trên host. Bind mount hữu ích khi cần dùng thư mục đã tồn tại, chia sẻ file với host hoặc phát triển ứng dụng trực tiếp từ source.

Đường dẫn bind mount phụ thuộc host. Trên Docker Desktop, source được ánh xạ qua môi trường Linux mà Docker Engine sử dụng; cần kiểm tra cách chia sẻ filesystem của nền tảng.

### 3.3. Anonymous volume

Nếu khai báo volume mà không đặt tên, Docker có thể tạo anonymous volume với định danh tự sinh:

~~~bash
docker run -d \
  --name app-lab \
  -v /var/lib/app \
  alpine:3.21 sleep 3600
~~~

Anonymous volume vẫn tách khỏi writable layer và có thể tồn tại sau khi container bị xóa. Tuy nhiên, việc gắn lại volume sau khi recreate khó rõ ràng hơn vì tên volume được sinh tự động. Nếu dữ liệu cần được giữ và quản lý qua nhiều lần triển khai, nên dùng named volume.

### 3.4. So sánh các loại lưu trữ

| Loại lưu trữ | Ai quản lý source? | Vòng đời | Trường hợp phù hợp |
|---|---|---|---|
| Writable layer | Docker, gắn với container | Cùng vòng đời container | Dữ liệu tạm, cache có thể tạo lại |
| Named volume | Docker volume driver | Độc lập container | Database, upload và dữ liệu cần giữ |
| Anonymous volume | Docker tạo tên tự động | Độc lập container nhưng khó nhận diện | Dữ liệu cần tách khỏi layer nhưng không cần tên ổn định |
| Bind mount | Người vận hành quản lý đường dẫn host | Theo source trên host | Chia sẻ thư mục, file cấu hình, môi trường phát triển |

Volume không tự động là backup. Xóa nhầm volume, hỏng filesystem, lỗi ứng dụng hoặc thao tác ghi sai vẫn có thể làm mất dữ liệu. Cần có chính sách sao lưu và phục hồi riêng.

## 4. Mount target che khuất dữ liệu có sẵn

### 4.1. Mount che nội dung trong image

Khi volume hoặc bind mount được gắn vào một đường dẫn, nội dung source mount xuất hiện tại target và che nội dung vốn có trong image ở đường dẫn đó.

Ví dụ image có sẵn file:

~~~text
/var/lib/app/
└── default-config.json
~~~

Nếu gắn một bind mount rỗng vào /var/lib/app:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/empty-app,target=/var/lib/app \
  my-app:1.0
~~~

Ứng dụng nhìn thấy nội dung của /srv/empty-app tại /var/lib/app. File default-config.json trong image bị che khuất trong thời gian mount tồn tại. File không bị xóa khỏi image; nó chỉ không còn hiển thị tại target trong container đang chạy.

Điều này thường gây hiểu nhầm: người vận hành kiểm tra Dockerfile hoặc image thấy file đã được copy vào, nhưng ứng dụng báo không tìm thấy file vì mount rỗng che nó.

### 4.2. Volume rỗng có thể được khởi tạo từ nội dung image

Docker có hành vi đặc biệt với volume: khi gắn một volume rỗng vào thư mục đã có dữ liệu trong image, Docker thường sao chép nội dung hiện có của thư mục đó vào volume theo mặc định. Có thể tắt hành vi copy này bằng tùy chọn volume-nocopy khi dùng cú pháp --mount.

Ví dụ:

~~~bash
docker run -d \
  --name app-lab \
  --mount type=volume,source=app-data,target=/var/lib/app \
  my-app:1.0
~~~

Nếu app-data là volume mới và rỗng, nội dung có sẵn trong /var/lib/app của image có thể được sao chép vào volume lúc khởi tạo. Sau đó volume giữ bản dữ liệu riêng. Việc copy này không diễn ra với bind mount theo cùng cách.

Nếu cần mount volume rỗng mà không copy dữ liệu từ image:

~~~bash
docker run -d \
  --name app-lab \
  --mount type=volume,source=app-data,target=/var/lib/app,volume-nocopy \
  my-app:1.0
~~~

Cần hiểu rõ tùy chọn này trước khi sử dụng. Nếu ứng dụng trông đợi file khởi tạo trong image, volume-nocopy có thể khiến thư mục mount không có các file đó.

### 4.3. Bind mount rỗng không tự copy nội dung image

Với bind mount, Docker không tự sao chép dữ liệu từ image vào source host. Nếu /srv/empty-app rỗng và được mount vào /var/lib/app, ứng dụng sẽ nhìn thấy thư mục host rỗng tại target.

Trên một số cấu hình, đường dẫn source không tồn tại có thể gây lỗi hoặc được tạo tự động theo cú pháp và phiên bản CLI; nên kiểm tra rõ source trước khi chạy. Cú pháp --mount type=bind thường báo lỗi nếu source không tồn tại, giúp phát hiện sai đường dẫn sớm hơn cú pháp -v trong nhiều trường hợp.

## 5. Những tình huống gắn nhầm volume thường gặp

### 5.1. Gắn sai target

Ứng dụng ghi vào /var/lib/app, nhưng volume lại được gắn vào /data:

~~~bash
docker run -d \
  --name api \
  --mount type=volume,source=api-data,target=/data \
  my-api:1.0
~~~

Volume không bảo vệ dữ liệu trong /var/lib/app. Nếu ứng dụng ghi vào đường dẫn đó, dữ liệu vẫn nằm trong writable layer và có thể mất khi container bị xóa.

Cần đối chiếu đường dẫn mà ứng dụng thực sự sử dụng với Destination trong cấu hình mount.

### 5.2. Gắn volume vào thư mục cha quá rộng

Ví dụ ứng dụng ghi cả file cấu hình và dữ liệu runtime dưới /app, nhưng volume được mount vào toàn bộ /app. Nội dung trong image tại /app bị che, bao gồm binary, package hoặc cấu hình ứng dụng.

Nên mount vào thư mục dữ liệu chuyên biệt như /var/lib/app hoặc /app/data, thay vì mount vào thư mục chứa toàn bộ chương trình nếu không có chủ đích.

### 5.3. Gắn nhầm volume cũ hoặc volume của môi trường khác

Tên volume có thể trùng giữa các môi trường hoặc bị Compose thêm project prefix. Một service có thể gắn volume staging trong khi người vận hành đang kiểm tra volume production, hoặc ngược lại.

Dùng docker volume ls, docker volume inspect và docker inspect container để xác định volume thực tế. Không suy ra tên volume chỉ từ tên service.

### 5.4. Bind mount trỏ đến thư mục rỗng khác

Trên host có thể tồn tại nhiều thư mục gần giống nhau:

~~~text
/srv/app/data
/srv/apps/data
/home/deploy/app/data
~~~

Một ký tự sai trong source path có thể khiến container dùng thư mục khác. Ứng dụng vẫn ghi thành công nhưng người vận hành kiểm tra nhầm thư mục nên tưởng dữ liệu biến mất.

Luôn kiểm tra đường dẫn tuyệt đối, quyền sở hữu, nội dung source và mount destination trước khi triển khai.

### 5.5. Đường dẫn tương đối trong Compose

Bind mount dạng ngắn có thể dùng đường dẫn tương đối:

~~~yaml
services:
  api:
    volumes:
      - ./data:/var/lib/app
~~~

Đường dẫn ./data được phân giải theo quy tắc của Compose và vị trí file cấu hình/project. Khi chạy Compose từ thư mục khác, dùng nhiều file override hoặc đặt project directory khác, người vận hành có thể hiểu sai source thực tế.

Dùng docker compose config để xem cấu hình đã phân giải và kiểm tra source path trên host.

## 6. Kiểm tra mount thực tế bằng docker inspect

### 6.1. Đọc danh sách Mounts

~~~bash
docker inspect api
~~~

Trong phần Mounts, chú ý:

| Trường | Ý nghĩa |
|---|---|
| Type | volume, bind, tmpfs hoặc loại mount tương ứng |
| Name | Tên volume nếu là Docker volume |
| Source | Đường dẫn hoặc nguồn lưu trữ phía host/volume |
| Destination | Đường dẫn được mount bên trong container |
| Driver | Driver của volume nếu có |
| Mode | Các tùy chọn mount được báo cáo |
| RW | Mount có cho phép ghi hay không |
| Propagation | Chính sách propagation với bind mount khi áp dụng |

Có thể chỉ in danh sách mount:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Khi cần kiểm tra một mount cụ thể, đối chiếu đồng thời Source, Destination, Type và RW. Một volume đúng tên nhưng gắn sai destination vẫn không bảo vệ được đường dẫn dữ liệu của ứng dụng.

### 6.2. Kiểm tra volume

~~~bash
docker volume ls
docker volume inspect api-data
~~~

docker volume inspect cung cấp tên, driver, mountpoint và metadata của volume. Không nên sửa trực tiếp file bên trong thư mục mountpoint nội bộ của Docker khi container đang chạy; hãy dùng container hoặc công cụ backup được hỗ trợ để đọc và ghi dữ liệu.

Có thể kiểm tra dữ liệu bằng một container tạm gắn volume ở chế độ chỉ đọc:

~~~bash
docker run --rm \
  --mount type=volume,source=api-data,target=/inspect,readonly \
  alpine:3.21 \
  find /inspect -maxdepth 2 -type f -print
~~~

Nếu image kiểm tra không có find, chọn công cụ phù hợp. Mount read-only giúp tránh vô tình sửa dữ liệu trong lúc điều tra.

### 6.3. Kiểm tra bind mount source

Trên Linux host:

~~~bash
ls -la /srv/app-data
findmnt /srv/app-data
df -h /srv/app-data
~~~

Xác nhận source tồn tại, đúng filesystem và còn dung lượng. Trên Windows/macOS với Docker Desktop, kiểm tra thư mục host được chia sẻ và đường dẫn mà Docker Engine nhìn thấy theo nền tảng.

### 6.4. Kiểm tra thay đổi writable layer bằng docker diff

~~~bash
docker diff api
~~~

docker diff hiển thị các thay đổi trong writable layer của container:

- A: file hoặc thư mục được thêm.
- C: file hoặc thư mục bị thay đổi.
- D: file hoặc thư mục bị xóa.

Nếu thấy đường dẫn dữ liệu như /var/lib/app/uploads xuất hiện trong kết quả, có thể ứng dụng đã ghi vào writable layer thay vì mount. Các thay đổi bên trong volume hoặc bind mount không được xem như thay đổi của writable layer theo cách này.

docker diff là tín hiệu chẩn đoán hữu ích, nhưng không thay thế việc kiểm tra Mounts và đường dẫn ứng dụng sử dụng.

## 7. Chẩn đoán theo triệu chứng

### 7.1. Dữ liệu mất sau khi recreate container

Dấu hiệu:

- Dữ liệu còn khi stop/start container cũ.
- Dữ liệu mất sau khi remove và tạo container mới.
- docker diff cho thấy file dữ liệu được tạo trong writable layer.
- Mounts không có mount tại đường dẫn dữ liệu.

Hướng xử lý:

1. Xác định chính xác đường dẫn ứng dụng ghi dữ liệu.
2. Kiểm tra docker inspect để xác nhận không có mount tại đường dẫn đó.
3. Nếu container cũ còn tồn tại, sao lưu dữ liệu trước khi xóa.
4. Tạo named volume hoặc bind mount đúng target.
5. Khôi phục dữ liệu vào vùng lưu trữ bền vững.
6. Kiểm thử stop/start và recreate container.

### 7.2. Dữ liệu có trong host nhưng ứng dụng thấy thư mục rỗng

Nguyên nhân có thể là bind mount source sai, volume khác được gắn vào target hoặc mount che nội dung image.

Kiểm tra:

- Source trong docker inspect.
- Destination có đúng đường dẫn ứng dụng dùng không.
- Source có đúng thư mục chứa dữ liệu không.
- Volume có phải volume mong đợi không.
- Mount có ở chế độ read-write không.

Đừng tạo file mới để thử trước khi xác định source; thao tác ghi thử có thể làm dữ liệu lẫn vào một thư mục không đúng.

### 7.3. Ứng dụng không thấy file mặc định sau khi mount

Nếu file có trong image nhưng biến mất khi container chạy, kiểm tra mount tại thư mục cha hoặc chính đường dẫn chứa file. Mount có thể che khuất nội dung image.

Cách xử lý có thể là:

- Chuyển mount sang thư mục con chỉ dành cho dữ liệu.
- Khởi tạo volume với nội dung cần thiết.
- Dùng entrypoint để tạo cấu trúc thư mục hoặc file mặc định nếu phù hợp.
- Kiểm tra quyền UID/GID của tiến trình.
- Dùng volume-nocopy chỉ khi thực sự muốn volume bắt đầu rỗng.

### 7.4. Ứng dụng ghi được nhưng người vận hành không tìm thấy file

Với named volume, dữ liệu không nhất thiết nằm trong thư mục dự án trên host. Docker quản lý vị trí volume. Với bind mount, dữ liệu nằm trong source host được chỉ định. Với writable layer, dữ liệu thuộc container.

Hãy xác định loại mount và source thực tế trước khi tìm file trên host. Không mặc định rằng dữ liệu container nằm cạnh Dockerfile hoặc trong thư mục Compose.

### 7.5. Container mới gắn volume nhưng dữ liệu cũ không xuất hiện

Các khả năng:

- Tên volume mới khác volume cũ.
- Compose project name thay đổi làm volume có prefix khác.
- Volume được tạo lại rỗng.
- Service đang mount sai target.
- Volume cũ là anonymous volume và không được gắn lại.
- Ứng dụng ghi dữ liệu vào một đường dẫn khác.
- Quyền file khiến ứng dụng không đọc được dữ liệu.

Liệt kê volume và đối chiếu Name trong docker inspect; không xóa volume cũ trong lúc điều tra.

## 8. Docker Compose và vòng đời volume

### 8.1. Khai báo named volume

~~~yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
~~~

Compose tạo hoặc sử dụng volume có tên gắn với project. Tên thực tế thường có project prefix, ví dụ myproject_db-data, trừ khi cấu hình name hoặc external thay đổi quy tắc.

Dùng docker compose config để xem cấu hình đã phân giải và docker volume ls để xác nhận tên volume thực tế.

### 8.2. Khai báo bind mount

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    volumes:
      - type: bind
        source: ./data
        target: /var/lib/app
~~~

Bind mount dùng thư mục data theo project context làm source. Hãy kiểm tra đường dẫn sau khi Compose phân giải và bảo đảm thư mục source chứa đúng dữ liệu cần thiết.

### 8.3. Anonymous volume trong Compose

~~~yaml
services:
  api:
    image: my-api:1.0
    volumes:
      - /var/lib/app
~~~

Compose yêu cầu một volume tại target nhưng không chỉ định tên. Docker có thể tạo anonymous volume. Sau khi container bị recreate, anonymous volume không nhất thiết được gắn lại như một named volume có tên ổn định. Với dữ liệu quan trọng, nên khai báo named volume tường minh.

### 8.4. docker compose down và down -v

Các thao tác dọn dẹp có ảnh hưởng khác nhau:

| Lệnh | Container | Named volume khai báo trong Compose | Anonymous volume |
|---|---|---|---|
| docker compose stop | Dừng | Giữ | Giữ |
| docker compose down | Xóa container/network do Compose quản lý | Giữ | Thường không xóa, nhưng không bảo đảm được gắn lại trong lần up tiếp theo |
| docker compose down -v | Xóa container/network | Xóa named volume khai báo trong project, trừ volume external | Xóa anonymous volume gắn với container theo phạm vi lệnh |
| docker volume rm NAME | Không xóa container | Xóa volume được chỉ định nếu không còn được sử dụng | Áp dụng theo tên volume |

docker compose down -v có thể xóa dữ liệu database hoặc upload nếu chúng nằm trong volume được quản lý bởi project. Đọc cấu hình và xác định volume trước khi chạy. Volume external không bị Compose xóa theo lệnh down.

### 8.5. Project name ảnh hưởng tên volume

Compose thường tạo tên volume có prefix từ project name. Nếu project name thay đổi giữa các lần triển khai, cùng khai báo db-data có thể tạo ra volume thực tế khác nhau.

Ví dụ:

- Project orders-dev dùng volume orders-dev_db-data.
- Project orders-prod dùng volume orders-prod_db-data.

Hai volume có dữ liệu độc lập. Nếu chạy Compose với project name khác, ứng dụng có thể khởi động trên một volume rỗng và khiến người vận hành nghĩ dữ liệu cũ đã biến mất.

Có thể cố định project name hoặc khai báo volume name/external theo quy trình vận hành. Khi dùng volume external, phải tạo và quản lý volume trước theo chính sách của môi trường.

## 9. Quy trình cứu dữ liệu trước khi thay đổi

### 9.1. Không xóa container hoặc volume vội vàng

Khi nghi ngờ dữ liệu biến mất:

1. Dừng các thao tác deploy, prune hoặc xóa volume có thể làm mất dấu nguồn dữ liệu.
2. Ghi nhận container ID, tên, image và thời điểm tạo.
3. Đọc docker inspect để lưu lại Mounts, State và cấu hình.
4. Kiểm tra docker diff để tìm dữ liệu có thể nằm trong writable layer.
5. Liệt kê volume và kiểm tra volume liên quan.
6. Kiểm tra bind mount source trên host.
7. Sao lưu dữ liệu tìm được trước khi thay đổi cấu hình.

Nếu container cũ đã bị xóa, dữ liệu chỉ nằm trong writable layer thường không còn qua giao diện Docker thông thường. Không nên tự ý thao tác vào thư mục nội bộ storage driver; cần quy trình phục hồi phù hợp với nền tảng và backup có sẵn.

### 9.2. Sao lưu named volume bằng tar

Có thể tạo archive từ named volume bằng một container tạm:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data,target=/data,readonly \
  --mount type=bind,source=/srv/backup,target=/backup \
  alpine:3.21 \
  tar -czf /backup/app-data-$(date +%Y%m%d-%H%M%S).tar.gz -C /data .
~~~

Ví dụ giả định /srv/backup tồn tại trên host và được Docker cho phép mount. Archive được ghi vào bind mount /backup, còn volume nguồn được mount read-only.

Với database đang chạy, sao chép file vật lý trực tiếp có thể không tạo ra bản backup nhất quán. Hãy dùng công cụ backup native của database hoặc dừng/đóng băng ghi theo quy trình phù hợp trước khi tạo snapshot.

### 9.3. Sao lưu bind mount

Với bind mount, source nằm trên host. Có thể dùng công cụ backup của hệ điều hành để sao lưu thư mục source, đồng thời giữ metadata quyền sở hữu, permission, ACL và extended attributes khi cần.

Ví dụ Linux:

~~~bash
tar --acls --xattrs -czf /srv/backup/app-data.tar.gz -C /srv/app-data .
~~~

Kiểm tra dung lượng, quyền truy cập và khả năng đọc archive trước khi thay đổi source. Với dữ liệu đang được ghi liên tục, cần có snapshot hoặc cơ chế backup nhất quán.

### 9.4. Khôi phục vào named volume

Tạo volume đích nếu chưa có:

~~~bash
docker volume create app-data-restored
~~~

Giải nén archive vào volume:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data-restored,target=/data \
  --mount type=bind,source=/srv/backup,target=/backup,readonly \
  alpine:3.21 \
  sh -c 'tar -xzf /backup/app-data.tar.gz -C /data'
~~~

Sau khi khôi phục, kiểm tra file, owner, permission và khả năng ứng dụng đọc/ghi trước khi chuyển traffic. Không ghi đè volume production khi chưa có backup và kế hoạch rollback đã được xác nhận.

## 10. Quyền truy cập và mount read-only

### 10.1. Mount có thể không cho phép ghi

Một volume hoặc bind mount có thể được gắn read-only. Khi đó ứng dụng đọc được dữ liệu nhưng không thể ghi. Trong docker inspect, trường RW cho biết mount có cho phép ghi hay không.

Ví dụ:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data,target=/data,readonly \
  alpine:3.21 \
  sh -c 'touch /data/test.txt'
~~~

Lệnh tạo file sẽ thất bại do mount read-only. Đây không phải lỗi writable layer; mount đã thay thế đường dẫn và được gắn ở chế độ chỉ đọc.

### 10.2. UID/GID và quyền filesystem

Volume có thể chứa file do user khác tạo. Nếu ứng dụng chạy bằng UID 10001 nhưng file thuộc root và không có quyền đọc/ghi phù hợp, ứng dụng có thể báo permission denied hoặc bỏ qua dữ liệu.

Kiểm tra:

~~~bash
docker exec api id
docker exec api ls -lan /var/lib/app
~~~

Với image tối giản, dùng container chẩn đoán gắn volume read-only hoặc công cụ host được hỗ trợ. Thay đổi owner bằng chown chỉ sau khi xác định đúng volume, đúng dữ liệu và yêu cầu ứng dụng.

### 10.3. SELinux và nhãn mount

Trên host dùng SELinux, bind mount có thể cần nhãn phù hợp. Docker hỗ trợ tùy chọn gắn nhãn như z hoặc Z trong cú pháp volume tương ứng. Cấu hình sai có thể làm ứng dụng bị từ chối truy cập dù UNIX permission trông có vẻ đúng.

Không tắt SELinux để xử lý tạm thời. Kiểm tra audit log và áp dụng nhãn đúng theo yêu cầu chia sẻ giữa container.

## 11. Thiết kế lưu trữ bền vững

### 11.1. Xác định dữ liệu nào cần tồn tại

Phân loại dữ liệu theo vòng đời:

| Loại dữ liệu | Ví dụ | Nơi lưu phù hợp |
|---|---|---|
| Mã ứng dụng và dependency | Binary, package, thư viện | Image |
| Cấu hình không nhạy cảm | File cấu hình mặc định | Image hoặc config mount |
| Secret runtime | Password, token, private key | Secret manager/secret mount |
| Dữ liệu nghiệp vụ | Database, upload, tài liệu | Named volume, storage service hoặc database ngoài |
| Cache có thể tạo lại | Cache response, file tạm | Writable layer hoặc volume tạm tùy tải |
| Log | Application logs | stdout/stderr và hệ thống log tập trung |
| Dữ liệu backup | Archive, snapshot | Backup storage độc lập |

Không nên lưu dữ liệu nghiệp vụ duy nhất trong writable layer hoặc trong image. Image cần có thể thay thế; dữ liệu phải có vòng đời và chính sách backup riêng.

### 11.2. Mount đúng thư mục dữ liệu

Tài liệu của ứng dụng phải xác định rõ thư mục dữ liệu. Ví dụ:

~~~dockerfile
ENV APP_DATA_DIR=/var/lib/orders
VOLUME ["/var/lib/orders"]
~~~

Khai báo VOLUME trong Dockerfile tạo metadata về volume mount mặc định cho container. Nó không tự tạo backup hoặc bảo đảm dữ liệu được quản lý bằng một named volume có tên ổn định trong mọi cách chạy. Khi triển khai, nên khai báo named volume tường minh trong Compose hoặc CLI.

### 11.3. Dùng named volume cho dữ liệu cần giữ

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    environment:
      APP_DATA_DIR: /var/lib/app
    volumes:
      - app-data:/var/lib/app

volumes:
  app-data:
~~~

Tên logic app-data giúp cấu hình thể hiện rõ ý định. Tên volume vật lý có thể có project prefix. Cần quản lý project name và volume lifecycle để đảm bảo lần deploy tiếp theo gắn lại đúng volume.

### 11.4. Tách mount dữ liệu khỏi thư mục ứng dụng

Không mount volume lên /, /app hoặc thư mục chứa binary và dependency nếu không có yêu cầu rõ ràng. Ưu tiên một target chuyên biệt cho dữ liệu như /var/lib/app, /var/log/app hoặc /app/data.

Tách đường dẫn giúp tránh che khuất file chương trình và giảm nguy cơ ứng dụng ghi nhầm dữ liệu vào writable layer.

## 12. Quan sát và kiểm thử vòng đời dữ liệu

### 12.1. Kiểm tra trước khi deploy

~~~bash
docker compose config
docker compose ps
docker inspect api --format '{{json .Mounts}}'
docker volume ls
~~~

Xác nhận:

- Source volume hoặc bind mount đúng.
- Destination khớp đường dẫn ứng dụng sử dụng.
- Mount có quyền ghi khi cần.
- Project name và volume name đúng môi trường.
- Không có mount cha che các file ứng dụng cần dùng.

### 12.2. Kiểm thử stop/start và recreate

Dùng dữ liệu giả trong môi trường lab:

~~~bash
docker compose up -d
docker compose exec api sh -c 'mkdir -p /var/lib/app && echo sample > /var/lib/app/check.txt'
docker compose stop api
docker compose start api
docker compose exec api cat /var/lib/app/check.txt
~~~

Nếu dữ liệu cần tồn tại sau recreate, thử tạo lại container trong lab:

~~~bash
docker compose up -d --force-recreate api
docker compose exec api cat /var/lib/app/check.txt
~~~

Kết quả mong đợi là file vẫn còn khi dữ liệu được lưu trên named volume hoặc bind mount đúng. Nếu chỉ nằm trong writable layer, file có thể mất khi container được recreate.

### 12.3. Kiểm thử mount target

Để phát hiện mount che khuất dữ liệu:

1. Kiểm tra image có file mặc định tại target hay không.
2. Chạy container không mount và xác nhận file.
3. Chạy container với mount rỗng tại target.
4. So sánh nội dung nhìn thấy trong container.
5. Kiểm tra docker inspect để xác định source và destination.
6. Xác nhận hành vi volume copy hoặc bind mount theo loại mount.

Thực hiện trong môi trường lab, không thay mount của ứng dụng production khi chưa có kế hoạch sao lưu.

### 12.4. Theo dõi dung lượng

~~~bash
docker system df -v
docker volume ls
docker volume inspect app-data
df -h
~~~

docker system df -v giúp quan sát mức sử dụng dung lượng Docker theo image, container và volume theo khả năng phiên bản. df -h trên host giúp kiểm tra filesystem chứa dữ liệu. Một volume còn tồn tại nhưng filesystem đầy vẫn có thể khiến ứng dụng không ghi được.

## 13. Quy trình xử lý sự cố dữ liệu biến mất

Có thể áp dụng trình tự sau:

1. **Khoanh vùng thời điểm:** dữ liệu mất sau stop, restart, remove, recreate hay sau thay đổi Compose project.
2. **Xác định đường dẫn ghi:** đọc cấu hình ứng dụng để biết thư mục dữ liệu thực tế.
3. **Kiểm tra vòng đời container:** xác định container cũ còn tồn tại hay đã bị xóa.
4. **Đọc Mounts:** kiểm tra Type, Source, Destination, RW và Name.
5. **Kiểm tra writable layer:** dùng docker diff khi container cũ còn tồn tại.
6. **Kiểm tra volume:** liệt kê volume, inspect volume và xác nhận project prefix.
7. **Kiểm tra bind source:** xác minh đường dẫn host, filesystem và nội dung.
8. **Kiểm tra mount che khuất:** so sánh nội dung image với nội dung mount target.
9. **Sao lưu trước khi sửa:** tạo backup dữ liệu còn tìm thấy, giữ nguyên bản gốc.
10. **Sửa cấu hình:** gắn đúng volume vào đúng target và điều chỉnh quyền nếu cần.
11. **Khôi phục dữ liệu:** copy dữ liệu vào volume đích hoặc dùng volume cũ đã xác minh.
12. **Kiểm thử recreate:** xác nhận dữ liệu tồn tại qua vòng đời container.
13. **Ghi nhận thay đổi:** cập nhật cấu hình, backup policy và quy trình vận hành.

Các lệnh điều tra thường dùng:

~~~bash
docker ps -a
docker inspect api --format '{{json .Mounts}}'
docker diff api
docker volume ls
docker volume inspect app-data
docker compose config
docker system df -v
~~~

Nếu container cũ đã bị xóa và không có volume/bind mount, dữ liệu writable layer có thể không còn khả dụng qua Docker CLI. Tập trung vào backup, snapshot hoặc cơ chế phục hồi storage được hỗ trợ; tránh chỉnh sửa trực tiếp metadata nội bộ của storage driver.

## 14. Những lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Dữ liệu mất sau recreate | Dữ liệu chỉ ở writable layer | Gắn named volume/bind mount đúng target |
| Stop/start vẫn còn nhưng remove thì mất | Nhầm vòng đời container với vòng đời volume | Tách dữ liệu khỏi writable layer |
| File mặc định biến mất khi mount | Mount target che nội dung image | Chọn target hẹp hơn hoặc khởi tạo volume |
| Ứng dụng ghi được nhưng không thấy file trên host | Ghi vào writable layer hoặc named volume | Kiểm tra Mounts và loại lưu trữ |
| Volume mới rỗng | Tên volume khác hoặc project prefix thay đổi | Xác định đúng volume cũ bằng inspect |
| Dữ liệu nằm trong thư mục khác | Bind source hoặc Compose relative path sai | Kiểm tra docker compose config và Source |
| Ứng dụng báo permission denied | UID/GID hoặc mount label không phù hợp | Kiểm tra owner, mode và SELinux label |
| Volume không ghi được | Mount read-only hoặc filesystem đầy | Kiểm tra RW và dung lượng |
| docker compose down -v làm mất dữ liệu | Lệnh đã xóa named volume của project | Khôi phục từ backup và thay quy trình dọn dẹp |
| Anonymous volume không được gắn lại | Không có tên ổn định để tham chiếu | Dùng named volume cho dữ liệu cần giữ |
| Volume đúng tên nhưng dữ liệu cũ không hiện | Gắn sai destination hoặc mount cha che dữ liệu | Đối chiếu Source/Destination và đường dẫn ứng dụng |
| Image có file nhưng container không thấy | Volume hoặc bind mount che thư mục | Kiểm tra mount và nội dung source |

## 15. Checklist bảo vệ dữ liệu container

Trước khi triển khai, hãy xác nhận:

- Đã phân loại dữ liệu tạm và dữ liệu cần giữ.
- Database, upload và dữ liệu nghiệp vụ không chỉ nằm trong writable layer.
- Named volume được dùng cho dữ liệu cần gắn lại qua recreate.
- Bind mount source là đường dẫn host đã xác minh.
- Destination khớp chính xác đường dẫn ứng dụng ghi/đọc.
- Không mount volume lên thư mục ứng dụng quá rộng nếu không có chủ đích.
- Đã hiểu mount target che nội dung image.
- Đã xem xét hành vi copy dữ liệu ban đầu của empty volume và tùy chọn volume-nocopy.
- Compose project name và volume name ổn định giữa các lần deploy.
- Không dùng docker compose down -v nếu chưa xác định rõ dữ liệu sẽ bị xóa.
- Quyền UID/GID, read-only và SELinux label phù hợp.
- Có backup và đã kiểm tra khả năng restore.
- Đã kiểm thử dữ liệu sau stop/start, recreate và nâng cấp image.
- Có quy trình xác định writable layer, volume và bind source khi sự cố xảy ra.

## 16. Kết luận

Dữ liệu ghi vào writable layer thuộc vòng đời của container. Nó thường còn khi stop/start cùng container nhưng mất khi container bị xóa và tạo lại. Named volume và bind mount tách dữ liệu khỏi writable layer, giúp dữ liệu tồn tại qua recreate nếu đúng nguồn và đúng target được gắn lại.

Mount vào một đường dẫn sẽ che nội dung image tại đường dẫn đó. Volume rỗng có thể được khởi tạo bằng cách copy nội dung sẵn có từ image theo hành vi mặc định của Docker, trong khi bind mount rỗng không tự copy dữ liệu image. Gắn sai target, sai source, sai project name hoặc dùng anonymous volume thiếu kiểm soát đều có thể khiến ứng dụng nhìn thấy một tập dữ liệu khác với điều người vận hành mong đợi.

Khi dữ liệu có vẻ biến mất, hãy giữ nguyên container và volume liên quan, đọc docker inspect để xác định Mounts, dùng docker diff để tìm thay đổi writable layer, kiểm tra volume và bind source, rồi sao lưu trước khi sửa. Thiết kế named volume rõ ràng, mount đúng thư mục dữ liệu, kiểm thử recreate và duy trì backup/restore sẽ giúp dữ liệu ứng dụng tồn tại ổn định qua vòng đời container.
