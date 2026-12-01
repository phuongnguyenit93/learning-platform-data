# Phân biệt chạy lại container cũ với tạo container từ image mới

Một hiểu lầm phổ biến khi bắt đầu sử dụng Docker là: “Tôi đã build hoặc pull image mới rồi, chỉ cần `docker restart` container đang chạy là ứng dụng sẽ tự cập nhật.” Thực tế, **container đã được tạo từ một image cụ thể tại thời điểm tạo**. Khởi động lại container đó chỉ chạy lại các tiến trình trong **chính container cũ**, còn muốn chạy mã và cấu hình từ **image mới** thì thông thường phải **tạo container mới**.

Bài học thuộc chương **Vòng đời container** của module Docker trong hệ thống triển khai và vận hành ứng dụng. Nó giúp bạn hiểu mối liên hệ giữa Docker Engine, image, container, lớp ghi, network, volume, lệnh CLI và Docker Compose; từ đó chọn đúng cách khởi động lại, cập nhật, rollback hoặc khắc phục sự cố mà vẫn kiểm soát dữ liệu, tài nguyên và rủi ro bảo mật.

## 1. Phân biệt ba đối tượng: image, container và tiến trình

**Image** là bản mẫu bất biến về nội dung đối với một image ID: gồm các lớp filesystem và metadata như cấu hình khởi động, biến môi trường mặc định, user, working directory, v.v. **Tag** như `demo:latest` chỉ là tên tham chiếu có thể được gán lại cho một image khác sau khi build, pull hoặc retag.

**Container** là đối tượng Docker được tạo từ một image ID, cùng với cấu hình lúc tạo: lệnh khởi động, biến môi trường, ánh xạ cổng, mount, network, giới hạn tài nguyên ban đầu và **lớp filesystem có thể ghi**. Docker Engine lưu metadata của đối tượng ấy; container có thể chạy, dừng và chạy lại mà vẫn giữ danh tính.

**Tiến trình** là ứng dụng thực sự chạy bên trong container. Mỗi lần container được khởi động, tiến trình chính có thể nhận PID mới và thực thi lại lệnh khởi động; điều đó **không làm thay đổi image ID đã dùng để tạo container**.

| Đối tượng | Định danh quan trọng | Thay đổi khi nào? |
|---|---|---|
| Image | **Image ID** dạng `sha256:...` | Khi nội dung image mới được build/tải về có ID khác |
| Tên image | **Repository:tag**, ví dụ `web:dev` | Có thể trỏ sang image ID khác sau mỗi lần build/pull |
| Container | **Container ID**, tên tùy chọn như `web-old` | Container ID giữ nguyên khi start/restart; thay khi xóa và tạo container mới |
| Tiến trình trong container | PID và trạng thái chạy | Tiến trình có thể được khởi tạo lại khi start/restart |
| Named volume | Tên/ID volume và dữ liệu được quản lý riêng | Thường tồn tại qua xóa/tạo lại container, trừ khi bị xóa rõ ràng |

Có thể hình dung hai nhánh từ một container đang tồn tại:

~~~mermaid
flowchart TD
  I1["Image ID A<br/>tag app:dev → A"] -->|"docker run/create"| C1["Container C1<br/>Image=A; writable layer C1"]
  C1 -->|"docker stop"| STOP["C1: stopped"]
  STOP -->|"docker start"| C1
  C1 -->|"docker restart"| C1
  B["Build/pull image mới"] --> I2["Image ID B<br/>tag app:dev → B"]
  I2 -->|"docker run/create"| C2["Container C2<br/>Image=B; writable layer C2"]
  I1 -.->|"C1 vẫn gắn Image=A"| C1
  V["Named volume lưu dữ liệu"] --- C1
  V --- C2
~~~

Trong sơ đồ, tag `app:dev` đổi đích từ image A sang image B, nhưng **container C1 vẫn gắn image A**. C2 là container mới lấy image B. Có thể gắn lại cùng named volume cho C2 khi chủ động thực hiện migration/cập nhật; không nên để hai phiên bản ghi đồng thời vào dữ liệu nếu ứng dụng không hỗ trợ.

## 2. Cùng chữ “chạy”, nhưng các lệnh khác nhau hoàn toàn

| Lệnh | Dùng container nào? | Có lấy lại image mới không? | Lớp ghi và cấu hình container |
|---|---|---|---|
| `docker start <name>` | Container **đã tồn tại**, đang dừng | **Không** | Giữ nguyên |
| `docker restart <name>` | Container **đã tồn tại**; Docker dừng rồi khởi động lại | **Không** | Giữ nguyên |
| `docker stop <name>` | Container đã tồn tại | Không | Giữ container để có thể start lại |
| `docker create --name <name> image:tag` | **Tạo container mới** nhưng chưa khởi động | Chọn image ID mà tham chiếu trỏ tới lúc tạo; tự pull nếu cần | Tạo lớp ghi và cấu hình mới |
| `docker run --name <name> image:tag` | **Tạo container mới rồi khởi động** | Chọn image ID tại thời điểm tạo, có thể pull theo chính sách | Tạo lớp ghi và cấu hình mới |
| `docker rm <name>` | Xóa container đã dừng | Không | Lớp ghi của container bị xóa; named volume thường được giữ lại |
| `docker build -t image:tag .` | Không tạo/chạy container ứng dụng | **Build image mới**, có thể gán lại tag | Không cập nhật container đã có |
| `docker pull image:tag` | Không tạo/chạy container | Cập nhật image cục bộ cho tag từ registry nếu có bản khác | Không cập nhật container đã có |

Các lệnh viết `<name>` là ký hiệu chỗ cần thay bằng tên hoặc ID container thật.

### 2.1. `start` không giống `run`

`docker start web` tìm một container có tên `web` **đã được tạo trước đó** rồi chạy nó. Nếu container đã bị xóa, lệnh báo không tìm thấy đối tượng.

`docker run --name web nginx:alpine` luôn **tạo một container mới**. Nếu vẫn còn container cũ cũng mang tên `web`, Docker báo **name conflict**, kể cả container đó đang dừng. Bạn phải dùng tên mới hoặc chủ động xóa/đổi tên container cũ sau khi đã xét nhu cầu giữ dữ liệu.

`docker run` không phải “lệnh khởi động lại” và không tự động thay thế container cùng tên.

### 2.2. `restart` không giống “deploy lại”

`docker restart web` dừng tiến trình cũ và thực thi lại lệnh khởi động đã lưu trong container. Container ID, image ID, các mount và cấu hình tạo ban đầu **giữ nguyên**. Lớp ghi của container cũng còn nguyên qua một lần stop/start/restart bình thường.

Một số thiết lập tài nguyên hoặc restart policy có thể điều chỉnh riêng bằng `docker update`, nhưng thay đổi image, Dockerfile, các biến môi trường hay ánh xạ cổng đã dùng để tạo container **không được áp dụng chỉ bằng restart**. Với cập nhật ứng dụng, cách thông dụng là tạo container thay thế theo cấu hình mới.

### 2.3. Build và pull khác chạy ứng dụng

- `docker build` chuyển mã nguồn + Dockerfile + build context thành image; BuildKit có thể dùng cache để tăng tốc. Hoàn tất build **không có nghĩa ứng dụng đang chạy đã đổi phiên bản**.
- `docker pull` tải image từ registry. Nếu tag `app:stable` được nhà phát hành cập nhật, pull có thể khiến tham chiếu cục bộ trỏ tới image ID khác; container cũ vẫn giữ image ID ban đầu.
- `docker run` chọn image ID theo tham chiếu tại **thời điểm tạo container mới**. Với image từ registry, nếu muốn yêu cầu kiểm tra/tải bản mới ngay khi tạo, có thể dùng `docker run --pull=always ...`. Khi cần tái lập bản triển khai, ưu tiên tag phiên bản rõ ràng hoặc tham chiếu bằng digest đã xác minh.

## 3. Thí nghiệm tái lập: build v1, rebuild v2, rồi so sánh

Mục tiêu là tự quan sát năm điều: **container ID không đổi qua restart; image ID của container cũ không đổi; tag có thể trỏ sang image khác; tạo container mới nhận image mới; dữ liệu ghi trực tiếp trong lớp ghi container không tự đi sang container mới**.

Điều kiện: Docker Engine đang chạy ở chế độ **Linux containers**, có Docker CLI và quyền build image. Có thể thực hiện trong terminal Linux/macOS hoặc PowerShell, vì các lệnh Docker bên dưới không phụ thuộc shell; riêng thao tác tạo/sửa Dockerfile hãy dùng editor của bạn.

### 3.1. Tạo image v1

Tạo một thư mục thực hành trống, ví dụ `container-lifecycle-lab`, rồi tạo file `Dockerfile` có nội dung:

~~~dockerfile
FROM alpine:3.21
LABEL org.example.lesson-version="v1"
CMD ["sh", "-c", "echo app-version=v1; exec sleep 3600"]
~~~

`echo` ghi phiên bản ra stdout để xem bằng Docker logs; `exec sleep 3600` giữ container đang chạy đủ lâu để quan sát. Đây chỉ là ứng dụng giả lập, dùng để làm rõ vòng đời, không phải cấu hình cho ứng dụng sản xuất.

Đứng trong thư mục chứa Dockerfile:

~~~bash
docker build -t lifecycle-demo:lab .
docker image inspect lifecycle-demo:lab --format '{{.Id}}'
docker run -d --name lifecycle-old lifecycle-demo:lab
docker logs lifecycle-old
docker ps --filter name=lifecycle-old
~~~

Kết quả log ban đầu:

~~~text
app-version=v1
~~~

Ghi nhận hai định danh sau (không cần biết giá trị cụ thể):

~~~bash
docker inspect lifecycle-old --format 'container={{.Id}} image={{.Image}}'
docker image inspect lifecycle-demo:lab --format 'image={{.Id}}'
~~~

**Điểm kiểm chứng:** trường `.Image` từ `docker inspect` của container và `.Id` từ image hiện tại cùng chỉ đến **image v1**. Trường `.Id` của container là một ID khác, định danh chính container.

### 3.2. Ghi dữ liệu vào lớp ghi của container cũ

Tạo một file ngay trong container:

~~~bash
docker exec lifecycle-old sh -c 'echo "ghi-trong-container-cu" > /tmp/lesson-state.txt'
docker exec lifecycle-old cat /tmp/lesson-state.txt
~~~

Đây là dữ liệu ghi vào filesystem container, **không gắn volume**. Quan sát nó qua stop/start:

~~~bash
docker stop lifecycle-old
docker ps -a --filter name=lifecycle-old
docker start lifecycle-old
docker exec lifecycle-old cat /tmp/lesson-state.txt
docker inspect lifecycle-old --format 'container={{.Id}} image={{.Image}}'
~~~

File vẫn có nội dung, container ID và image ID vẫn giữ nguyên. PID tiến trình được chạy lại, nhưng Docker không tạo một container mới.

Có thể thực hiện thêm:

~~~bash
docker restart lifecycle-old
docker logs --tail 10 lifecycle-old
~~~

Bạn có thể thấy nhiều dòng `app-version=v1` vì Docker giữ các log trước đó và ghi thêm log khi tiến trình khởi động lại. Hãy xem thời điểm log và trạng thái container khi đọc log, không suy luận rằng nhìn thấy nhiều dòng nghĩa là có nhiều container mới.

### 3.3. Rebuild từ cùng tag nhưng với nội dung v2

Sửa **duy nhất file Dockerfile** thành:

~~~dockerfile
FROM alpine:3.21
LABEL org.example.lesson-version="v2"
CMD ["sh", "-c", "echo app-version=v2; exec sleep 3600"]
~~~

Build lại **cùng tên tag**:

~~~bash
docker build -t lifecycle-demo:lab .
docker image inspect lifecycle-demo:lab --format 'current-image={{.Id}}'
docker inspect lifecycle-old --format 'old-container-image={{.Image}}'
docker image ls
~~~

Hai giá trị `current-image` và `old-container-image` bây giờ **khác nhau**:

- Tag `lifecycle-demo:lab` đã được cập nhật để trỏ tới image **v2**.
- Container `lifecycle-old` vẫn tham chiếu image **v1** mà nó được tạo từ trước.
- Image cũ có thể xuất hiện dưới dạng **untagged/dangling** (ví dụ `<none>`) sau khi tag được chuyển, nhưng vẫn còn được container cũ tham chiếu. Không dựa vào tên tag hiện tại để suy luận phiên bản của container đang chạy.

Thử khởi động lại container cũ:

~~~bash
docker restart lifecycle-old
docker logs --tail 3 lifecycle-old
docker inspect lifecycle-old --format 'old-container-image={{.Image}}'
~~~

**Kết quả đúng:** log khởi động vẫn ghi `app-version=v1`, image ID của `lifecycle-old` không đổi và file `/tmp/lesson-state.txt` vẫn còn. Tất cả xảy ra dù image `lifecycle-demo:lab` hiện đã là v2.

Đây là minh chứng cốt lõi: **rebuild image không cập nhật container đã tạo; restart không làm container “chuyển” sang image khác**.

### 3.4. Tạo container mới từ image v2

Bây giờ chạy:

~~~bash
docker run -d --name lifecycle-new lifecycle-demo:lab
docker logs lifecycle-new
docker inspect lifecycle-new --format 'container={{.Id}} image={{.Image}}'
docker image inspect lifecycle-demo:lab --format 'image={{.Id}}'
~~~

Kết quả:

~~~text
app-version=v2
~~~

Image ID của `lifecycle-new` trùng ID mà tag `lifecycle-demo:lab` đang chỉ tới. Container ID của `lifecycle-new` khác `lifecycle-old`, vì đây là đối tượng mới.

Kiểm chứng dữ liệu lớp ghi **không tự chuyển**:

~~~bash
docker exec lifecycle-new sh -c 'if [ -f /tmp/lesson-state.txt ]; then cat /tmp/lesson-state.txt; else echo "khong-co-file-cu"; fi'
docker exec lifecycle-old cat /tmp/lesson-state.txt
~~~

`lifecycle-new` in `khong-co-file-cu`, còn `lifecycle-old` vẫn đọc được file cũ.

### 3.5. Đặt cạnh nhau để phân biệt rõ

| Thuộc tính | `lifecycle-old` sau `restart` | `lifecycle-new` sau `run` |
|---|---|---|
| Container ID | Giữ ID ban đầu | ID mới |
| Image ID thực tế | v1 | v2 |
| Dòng log khi khởi động | `app-version=v1` | `app-version=v2` |
| File `/tmp/lesson-state.txt` | Còn từ trước khi restart | Không có |
| Cấu hình tạo container | Giữ như khi tạo `lifecycle-old` | Nhận cấu hình của `docker run` mới |
| Tác động từ thay đổi tag `lifecycle-demo:lab` | Không đổi image của container cũ | Container mới được tạo theo tag hiện tại |

Dọn đúng các container thực hành:

~~~bash
docker rm -f lifecycle-old lifecycle-new
docker image rm lifecycle-demo:lab
~~~

Lệnh xóa tag/image cuối có thể còn image v1 không gắn tag trong cache vì image từng được sử dụng; việc dọn image cũ nên xác minh bằng image ID trước khi xóa. **Không chạy `docker system prune --volumes` chỉ để dọn thử nghiệm**, vì có thể xóa dữ liệu của những dự án khác.

## 4. Khi nào nên start lại, khi nào phải tạo container mới?

Chọn lệnh theo **điều gì đã thay đổi** và **cần giữ đối tượng nào**.

| Tình huống | Hành động phù hợp | Lý do |
|---|---|---|
| Container đã stop; muốn chạy tiếp **cùng phiên bản và cấu hình** | `docker start <name>` | Sử dụng lại container hiện có |
| Tiến trình bị treo; muốn dừng rồi khởi động lại **cùng phiên bản** | `docker restart <name>`, kết hợp kiểm tra log/nguyên nhân | Tạo lại tiến trình bên trong container cũ |
| Dockerfile hoặc mã ứng dụng đã sửa và **image đã build mới** | Tạo container **mới** từ image mới | Container cũ vẫn dùng image ID ban đầu |
| Image từ registry đã có bản mới | `docker pull` rồi tạo/tái tạo container theo bản được chọn | Pull không thay image cho container đang chạy |
| Thay `-p`, `-e`, lệnh khởi động, mount cơ bản của container | Tạo container mới theo cấu hình cập nhật | Restart sử dụng cấu hình tạo trước đó |
| Chỉ muốn xem log hoặc chạy lệnh kiểm tra | `docker logs`, `docker exec` | Không cần tái tạo hoặc khởi động lại |
| Cần sửa dữ liệu bền vững | Xem mount/volume, backup và migration | Khởi động lại hay tạo mới không thay thế quản lý dữ liệu |

**Ngoại lệ cần hiểu:** nếu bạn dùng bind mount để gắn trực tiếp mã nguồn từ host, hoặc tiến trình tự tải lại cấu hình/mã từ bên ngoài, có thể quan sát thay đổi mà không build image. Đây là thay đổi qua **dữ liệu/tiến trình ở thời điểm chạy**, không làm cho Docker tự thay image ID của container. Với triển khai tái lập và kiểm soát chuỗi cung ứng, nên quản lý phiên bản artifact/image và tái tạo container khi phát hành.

## 5. Tác động đến dữ liệu: lớp ghi, bind mount và named volume

Lớp filesystem có thể ghi của container tồn tại gắn với **container ID**. Dừng và khởi động lại không xóa lớp đó; **xóa container sẽ xóa lớp ghi**, trừ dữ liệu nằm ở mount được quản lý riêng.

| Nơi đặt dữ liệu | Stop/start/restart cùng container | Xóa container rồi tạo mới | Nên dùng cho |
|---|---|---|---|
| Lớp ghi của container (ví dụ `/tmp/state.txt` không mount) | **Còn** | **Mất** | Dữ liệu tạm thời, cache có thể tái tạo |
| Named volume (ví dụ `app-data:/data`) | Còn | **Thường còn** và có thể gắn vào container mới | Dữ liệu ứng dụng cần tồn tại qua triển khai |
| Bind mount (ví dụ thư mục host vào `/app/uploads`) | Còn | Dữ liệu trên host vẫn còn nếu không bị xóa riêng | Tệp cần trao đổi với host, mã nguồn lúc phát triển |
| tmpfs mount | Chỉ tồn tại khi mount hoạt động; không dùng để lưu lâu dài | Không còn khi container bị dừng/xóa | Dữ liệu tạm nhạy cảm, không cần ghi ra đĩa |

Cẩn trọng: **named volume không đồng nghĩa backup**. Xóa volume, lỗi ổ đĩa, thay đổi định dạng dữ liệu không tương thích hoặc reset môi trường Docker có thể làm mất hoặc hỏng dữ liệu. Cần có backup độc lập và kiểm tra khả năng khôi phục.

### 5.1. Ví dụ chuyển container nhưng giữ volume

Giả sử dùng image có công cụ `sh`, tạo volume rồi gắn vào hai container **theo thứ tự**, không ghi song song:

~~~bash
docker volume create lifecycle-persist
docker run --rm -v lifecycle-persist:/data alpine:3.21 sh -c 'echo 42 > /data/counter.txt'
docker run --rm -v lifecycle-persist:/data alpine:3.21 cat /data/counter.txt
~~~

Kết quả dự kiến:

~~~text
42
~~~

Trong ví dụ này, mỗi lệnh `docker run --rm` tạo một container mới và xóa container sau khi lệnh kết thúc. Dữ liệu vẫn còn vì hai container gắn **cùng named volume**, không phải vì Docker giữ lớp ghi cũ.

Khi đã chắc chắn chỉ dùng volume thực hành:

~~~bash
docker volume rm lifecycle-persist
~~~

Khi cập nhật một dịch vụ cơ sở dữ liệu thật, cần thêm phương án backup, dừng ghi, migration schema và khôi phục phù hợp. Không nên gắn một volume chứa database vào hai container cùng ghi dữ liệu trừ khi công nghệ lưu trữ/ứng dụng hỗ trợ điều đó.

## 6. Thay đổi cấu hình khởi chạy: restart có áp dụng không?

Giả sử container đầu tiên được tạo như sau:

~~~bash
docker run -d --name api-old -p 127.0.0.1:8080:80 -e APP_MODE=dev nginx:alpine
~~~

Sau đó bạn muốn chuyển cổng host sang 9090, thay biến môi trường thành `APP_MODE=prod` hoặc nâng cấp bản Nginx. Các tham số `-p` và `-e` là cấu hình truyền vào khi **tạo container**. Chạy:

~~~bash
docker restart api-old
~~~

sẽ **không tự đổi cổng 8080 thành 9090**, không tự sửa `APP_MODE` và không tự tải image Nginx mới.

Muốn tạo lại theo cấu hình mới:

~~~bash
docker pull nginx:alpine
docker rm -f api-old
docker run -d --name api-new -p 127.0.0.1:9090:80 -e APP_MODE=prod nginx:alpine
docker inspect api-new --format '{{.Config.Image}} {{.Image}}'
~~~

Trong lab có thể xóa container tạm. Với ứng dụng thật, **chưa nên xóa container cũ trước khi kiểm tra backup và kế hoạch rollback**: có thể chuẩn bị container thay thế ở một cổng khác, healthcheck/kiểm thử, rồi chuyển traffic theo phương án triển khai được phép.

Sau khi thử, dọn container:

~~~bash
docker rm -f api-new
~~~

Biến môi trường `APP_MODE` ở đây chỉ là minh họa cấu hình tạo container; bản image `nginx:alpine` mặc định không dùng biến này để đổi chế độ Nginx.

## 7. Docker Compose: `restart` khác `up` như thế nào?

Docker Compose quản lý một dự án gồm service, image, container, network và volume. Sự phân biệt ở Docker CLI vẫn đúng khi sử dụng Compose.

Giả sử thư mục dự án có `Dockerfile` và `compose.yaml`:

~~~yaml
services:
  app:
    build:
      context: .
    image: lifecycle-demo:lab
    restart: unless-stopped
~~~

Với Dockerfile v1 hoặc v2 từ mục 3:

~~~bash
docker compose up -d --build
docker compose ps
docker compose images
~~~

Sau khi chỉnh Dockerfile từ v1 sang v2, hãy phân biệt:

| Lệnh Compose | Tác động | Có dùng image mới không? |
|---|---|---|
| `docker compose restart app` | Dừng và khởi động lại **container hiện có** của service | **Không**; không áp dụng image/cấu hình mới |
| `docker compose build app` | Build image của service từ Dockerfile | **Chỉ build**; chưa thay container đang chạy |
| `docker compose up -d --build app` | Build image rồi đồng bộ service với cấu hình và image hiện hành; có thể **tái tạo container** khi image/cấu hình đổi | **Có**, khi Compose phát hiện thay đổi và tái tạo |
| `docker compose up -d --force-recreate app` | Buộc **tạo lại** container kể cả khi cấu hình/image không đổi | Dùng image đang được cấu hình tại thời điểm tạo; **không tự tải/build bản mới** nếu không yêu cầu |
| `docker compose pull app` | Tải image cho service dùng image từ registry | **Chỉ tải**; chưa thay container đang chạy |
| `docker compose down` | Dừng và xóa các container/network của dự án | Lần `up` tiếp theo tạo container mới; named volume mặc định vẫn được giữ |
| `docker compose down --volumes` | Giống `down` và xóa các volume thuộc phạm vi lệnh | **Có nguy cơ mất dữ liệu** nếu volume đang chứa dữ liệu quan trọng |

Trong file Compose mẫu trên, service có `build:` nên `docker compose up --build` sẽ build trước khi chạy. Nếu dự án chỉ khai báo `image: registry/app:version` và không khai báo `build:`, quy trình thường là **chọn/pull image cần triển khai** rồi chạy `docker compose up -d` để cập nhật các container theo phiên bản được chọn.

### 7.1. Khác biệt giữa restart policy và triển khai phiên bản

`restart: unless-stopped` trong Compose là **chính sách để Docker Engine khởi động lại container trong một số tình huống dừng**, không phải lệnh tải image mới. Ví dụ, container gặp lỗi và được khởi động lại theo chính sách thì **vẫn dùng image ID lúc tạo**.

Khi cần cập nhật bản vá bảo mật của thư viện, nền image hoặc mã ứng dụng, phải đưa image đã vá vào quy trình build/pull và **tạo/tái tạo container** theo image mới. Một restart policy sẽ không tự vá lỗ hổng trong image cũ.

### 7.2. Ví dụ quy trình cập nhật Compose có kiểm chứng

~~~bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail 30 app
~~~

Nếu Dockerfile có dòng `echo app-version=v2` từ lab, log của container mới sẽ hiển thị `app-version=v2`. Kiểm tra container và image thực tế:

~~~bash
docker compose ps -q app
docker compose images
~~~

Có thể lấy ID của container bằng `docker compose ps -q app` rồi dùng `docker inspect <id> --format '{{.Image}}'` để đối chiếu với image ID mới.

Dọn tài nguyên lab:

~~~bash
docker compose down
~~~

Nếu đã dùng volume cho dữ liệu, **không tùy tiện thêm `--volumes`**. Với hệ thống production, quy trình còn cần artifact version rõ ràng, healthcheck, rollout/rollback và backup tùy mức yêu cầu tính sẵn sàng.

## 8. Cách biết container đang chạy image cũ hay mới

Chỉ nhìn `docker ps` và tên tag có thể gây nhầm lẫn. Trường `IMAGE` thường hiển thị **tên image đã được chỉ định khi tạo**, trong khi tag cùng tên có thể đã trỏ sang image khác.

Các phép kiểm tra hữu ích:

~~~bash
docker ps -a
docker inspect <container> --format 'container={{.Id}} image-id={{.Image}}'
docker inspect <container> --format 'image-ref-at-create={{.Config.Image}}'
docker image inspect <image:tag> --format 'current-image-id={{.Id}}'
docker logs --tail 50 <container>
~~~

Trong đó:

- `.Id` ở `docker inspect <container>` là **container ID**.
- `.Image` ở `docker inspect <container>` là **image ID được container sử dụng thực tế**.
- `.Config.Image` có thể là **tên tham chiếu** được dùng khi tạo container, ví dụ `lifecycle-demo:lab`; tên này không bảo đảm tag hiện tại vẫn trỏ cùng image.
- `.Id` ở `docker image inspect <image:tag>` là **image ID hiện được gán cho tag đó**.

**Cách xác định:** so sánh **image ID của container** với **image ID của tag dự kiến**. Nếu khác nhau, container được tạo từ một image khác với image đang được tag tham chiếu. Điều này có thể hợp lệ khi chủ động giữ bản cũ, nhưng là tín hiệu quan trọng nếu bạn tưởng rằng đã triển khai bản mới.

Khi cần sự chắc chắn về nội dung từ registry, tag như `stable` hoặc `latest` không phải định danh bất biến. Có thể triển khai bằng digest:

~~~text
registry.example.org/team/app@sha256:<digest-da-xac-minh>
~~~

Chuỗi trên chỉ minh họa cấu trúc, **không phải digest có thể chạy ngay**. Dùng digest thật lấy từ registry và được kiểm tra phù hợp kiến trúc CPU/môi trường; image ID của Docker và manifest digest của registry là các khái niệm có liên quan nhưng **không mặc nhiên là cùng một chuỗi**.

## 9. Vận hành an toàn khi thay container

### 9.1. Cập nhật không đồng nghĩa dừng rồi xóa ngay

Trong môi trường phát triển, `docker rm -f` đơn giản để thử nghiệm. Trên hệ thống đang phục vụ người dùng, thay container phải quan tâm:

1. **Phiên bản đầu ra:** build/pull image mới từ nguồn tin cậy, kiểm tra dependency và lỗ hổng, lưu tag/digest phiên bản phục vụ rollback.
2. **Dữ liệu:** xác định dữ liệu nào trong container, volume hoặc dịch vụ bên ngoài; backup trước thay đổi có nguy cơ không tương thích.
3. **Khả năng phục vụ:** chuẩn bị container mới, healthcheck readiness, kiểm thử truy cập mạng và chuyển lưu lượng theo phương án phù hợp.
4. **Tài nguyên:** xác định giới hạn CPU/RAM, dung lượng volume, số kết nối và thời gian khởi động; container mới cần được cấu hình hợp lý.
5. **Cấu hình và secrets:** đưa biến môi trường, mount, network và secrets qua cơ chế triển khai được kiểm soát; tránh đưa secrets vào Dockerfile/image.
6. **Quan sát và rollback:** theo dõi log, health, lỗi và độ trễ sau cập nhật; nếu hỏng, quay về image/config phiên bản trước **nếu dữ liệu còn tương thích**.

Với một Docker host đơn lẻ và cổng host cố định, không thể mặc nhiên chạy đồng thời hai container cùng bind một cổng host. Có thể dùng reverse proxy/load balancer, cổng khác hoặc giải pháp điều phối để giảm thời gian gián đoạn. `docker compose up` trên một host giúp quản lý service nhưng **không tự bảo đảm zero downtime**.

### 9.2. Những thay đổi nào vẫn tồn tại qua restart?

- **Container ID, image ID, tên, mount, network/config tạo:** thông thường giữ nguyên qua restart.
- **File trong lớp ghi container:** giữ nguyên qua restart; mất khi xóa container.
- **Biến môi trường của tiến trình:** được cung cấp lại từ cấu hình container tại lúc start; sửa `.env` trên host không tự thay cấu hình của container cũ.
- **Tiến trình và kết nối đang mở:** bị chấm dứt/khởi tạo lại; kết nối mạng hoặc trạng thái chỉ có trong bộ nhớ tiến trình có thể mất.
- **Volume:** dữ liệu còn theo vòng đời của volume; việc mount lại vào container mới phải được khai báo đúng.
- **Log:** có thể vẫn giữ qua restart của cùng container, phụ thuộc logging driver và chính sách log; khi xóa container, không nên giả định log vẫn có sẵn để điều tra.

Trong thực tế, ứng dụng cần xử lý graceful shutdown, retry/reconnect, readiness và idempotency để restart hoặc recreate không gây lỗi dây chuyền.

## 10. Lỗi thường gặp và cách kiểm chứng

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra và cách xử lý |
|---|---|---|
| Đã build lại nhưng container vẫn chạy mã cũ | Chỉ `docker restart` container cũ | So sánh image ID; tạo container mới hoặc `docker compose up --build` |
| `docker run --name web ...` báo name conflict | Container tên `web` vẫn tồn tại, kể cả đã stop | `docker ps -a`; quyết định dùng `start`, đổi tên mới hay xóa sau khi sao lưu |
| `docker start web` báo không thấy container | Container đã bị xóa hoặc đang trỏ sai Engine/context | `docker ps -a`, `docker context ls`; nếu cần tạo lại từ image |
| `docker run` vẫn dùng bản image cũ | Tag local chưa được pull/build, hoặc đang dùng tag không rõ phiên bản | `docker image inspect`, `docker pull`/`docker build`; cân nhắc `--pull=always` và digest |
| `docker compose restart` không áp dụng `.env`/`compose.yaml` vừa sửa | Restart không tái tạo container | `docker compose config` rồi `docker compose up -d` để đồng bộ cấu hình |
| Tạo container mới nhưng mất dữ liệu | Dữ liệu được ghi trong lớp ghi container cũ | Xác định mount/volume và backup; không thể khôi phục file đã mất chỉ bằng start |
| Tạo container mới nhưng không truy cập được cổng cũ | Container mới có cấu hình `ports` khác, cổng host trùng hoặc app chưa sẵn sàng | `docker ps`, `docker port`, log, readiness; kiểm tra địa chỉ host và cổng container |
| Container ID đổi sau cập nhật Compose | Compose đã tái tạo service container | Đây là hành vi dự kiến khi recreate; kiểm tra image và volume đúng |
| Container cứ thoát rồi tự chạy lại | Restart policy đang hoạt động; tiến trình chính lỗi | `docker ps -a`, `docker logs`, exit code từ `docker inspect`; sửa nguyên nhân ứng dụng |
| Sau cập nhật bản mới, rollback vẫn lỗi | Dữ liệu/schema đã bị thay đổi hoặc thiếu artifact cũ | Cần image cũ đúng digest và chiến lược backup/migration tương thích |

Khi chẩn đoán, hỏi theo thứ tự: **đang nối Docker Engine nào → container ID nào đang chạy → image ID nào được container dùng → tag hiện trỏ đến image nào → dữ liệu nằm ở đâu → thao tác nào thật sự đã xảy ra**. Chuỗi câu hỏi này phân biệt rõ lỗi ở image, container, cấu hình và dữ liệu.

## 11. Bài tập tổng hợp và tiêu chí hoàn thành

**Đề bài:** một dịch vụ được build từ Dockerfile đang ở phiên bản v1. Người triển khai đổi mã thành v2 và chạy `docker restart`, nhưng API vẫn trả v1. Hãy mô tả nguyên nhân, sửa quy trình triển khai và chứng minh dữ liệu cần giữ không mất.

Gợi ý thực hành theo thứ tự:

1. Dùng lab ở mục 3 tạo image `lifecycle-demo:lab` v1, chạy `lifecycle-old` và ghi file vào `/tmp`.
2. Ghi container ID, image ID và nội dung log của v1 trước khi restart.
3. Sửa Dockerfile thành v2, build lại **cùng tag**, so sánh image ID của tag và container cũ.
4. Restart container cũ; xác nhận log vẫn là v1, container ID không đổi và file ghi trong lớp ghi vẫn còn.
5. Tạo `lifecycle-new` từ tag v2; xác nhận log v2, container ID khác và file trong lớp ghi cũ không tự xuất hiện.
6. Lặp lại bài toán dữ liệu với **named volume**; thử hai container tạo tuần tự, cùng gắn volume để đọc được dữ liệu.
7. Nếu dùng Compose, thử `docker compose restart` và `docker compose up --build`; so sánh container/image ID trước và sau.
8. Trình bày một quy trình cập nhật có healthcheck, backup, chọn image cố định và rollback phù hợp.

Các câu hỏi tự đánh giá:

- **Một tag `app:latest` đã cập nhật thì container đang chạy có tự chuyển sang image mới không?** Không. Container vẫn giữ image ID tại thời điểm tạo.
- **Vì sao `docker start` và `docker restart` không được xem là phát hành bản mới?** Chúng vận hành container hiện có; không tạo một container từ image mới.
- **Vì sao sau khi `docker rm`, `docker run` cùng tên đôi khi ứng dụng mất dữ liệu?** Vì container mới có lớp ghi mới; dữ liệu không được lưu ngoài container đã mất cùng container cũ.
- **Tại sao `docker compose up --force-recreate` không luôn đồng nghĩa cập nhật phiên bản?** Vì lệnh chỉ buộc tạo container mới; image được dùng vẫn có thể là image cũ nếu bạn chưa build/pull/chỉ định bản mới.
- **Dùng gì để kiểm tra bản thực sự đang chạy?** Kiểm tra container ID, image ID trong `docker inspect`, image ID của tag và dấu hiệu ứng dụng/health/log; đừng chỉ đọc tên tag hiển thị.
- **Vì sao thay container là phần của bảo mật chuỗi cung ứng?** Bản vá nằm trong image mới sẽ không được áp dụng cho container cũ chỉ bằng restart; triển khai phải chọn artifact mới đã kiểm tra và tái tạo workload.

Nắm chắc ranh giới giữa **khởi động lại đối tượng container**, **tạo container mới** và **thay tham chiếu image** sẽ giúp bạn ra quyết định chính xác trong phát triển lẫn vận hành. Từ đó, các thao tác BuildKit, Compose, volume, quản lý tài nguyên và cập nhật bảo mật có nền tảng rõ ràng: **đổi image muốn đổi ứng dụng đang chạy thì phải triển khai container theo image mới, còn dữ liệu bền vững cần được quản lý độc lập với container**.
