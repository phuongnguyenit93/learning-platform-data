# Quan sát thay đổi filesystem bằng docker diff

Khi một container chạy, ứng dụng có thể tạo file mới, sửa cấu hình, ghi log hoặc xóa file có sẵn trong image. Lệnh `docker diff` giúp người vận hành xem những đường dẫn đã thay đổi trong filesystem của container so với image ban đầu. Đây là công cụ hữu ích để tìm hiểu container đang ghi dữ liệu ở đâu, kiểm tra các thay đổi phát sinh ngoài dự kiến và chuẩn bị quy trình đóng gói image.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu image, layers, runtime và cách filesystem của container được tạo từ các lớp image cùng lớp ghi riêng. Hiểu `docker diff` giúp nối kiến thức về copy-on-write với thao tác quan sát thực tế, đồng thời nhận biết dữ liệu nào nằm trong writable layer và dữ liệu nào được lưu qua volume hoặc bind mount.

## 1. `docker diff` dùng để làm gì?

Lệnh `docker diff` hiển thị các thay đổi filesystem mà Docker ghi nhận trong writable layer của một container so với filesystem ban đầu được cung cấp bởi image. Cú pháp cơ bản:

```bash
docker diff CONTAINER
```

`CONTAINER` có thể là tên hoặc ID container. Ví dụ:

```bash
docker diff web
```

Kết quả là danh sách các đường dẫn cùng ký hiệu mô tả loại thay đổi. `docker diff` chỉ báo đường dẫn được thêm, thay đổi hoặc xóa; nó không tạo bản vá nội dung như `git diff`, không hiển thị dòng nào trong file đã sửa và không giải thích tiến trình nào gây ra thay đổi.

Lệnh này hữu ích khi:

- Xác định ứng dụng đã ghi thêm cấu hình hoặc file runtime nào vào container.
- Tìm các thay đổi thủ công được thực hiện bằng `docker exec`.
- Điều tra vì sao container có writable layer lớn dần.
- Kiểm tra một container trước khi quyết định tạo image mới bằng `docker commit` hoặc sửa Dockerfile.
- Phân biệt thay đổi trong filesystem của container với dữ liệu được lưu ở volume hoặc bind mount.

## 2. Ý nghĩa các ký hiệu A, C và D

Mỗi dòng trong đầu ra bắt đầu bằng một ký hiệu:

| Ký hiệu | Tên | Ý nghĩa |
|---|---|---|
| `A` | Added | Đường dẫn được thêm vào writable layer so với image ban đầu |
| `C` | Changed | Đường dẫn đã thay đổi so với trạng thái ban đầu |
| `D` | Deleted | Đường dẫn có trong filesystem ban đầu nhưng đã bị xóa trong writable layer |

Ví dụ đầu ra:

```text
A /opt/app
A /opt/app/runtime.conf
C /etc
C /etc/os-release
D /etc/alpine-release
```

Có thể đọc như sau:

- `/opt/app` và `/opt/app/runtime.conf` là các đường dẫn mới được tạo.
- `/etc/os-release` đã bị chỉnh sửa.
- `/etc/alpine-release` vốn có trong image nhưng đã bị xóa trong container.
- `/etc` cũng có thể được báo là `C` vì metadata thư mục thay đổi khi thêm, sửa hoặc xóa mục con.

Ký hiệu mô tả trạng thái filesystem, không phải mức độ quan trọng của thay đổi. Một file cấu hình quan trọng và một file tạm đều có thể được hiển thị bằng `A` hoặc `C`.

## 3. Vì sao container có writable layer?

Image được tạo từ các layer filesystem. Các layer của image được xem là nền chỉ đọc khi tạo container. Mỗi container thông thường có một writable layer riêng nằm trên các layer image. Khi tiến trình trong container tạo, sửa hoặc xóa file thuộc root filesystem, thay đổi được ghi vào lớp ghi này.

```mermaid
flowchart TB
    subgraph Container
        W[Writable layer riêng của container<br/>file thêm, file sửa, whiteout]
        I1[Image layer 2<br/>ứng dụng và thư viện]
        I2[Image layer 1<br/>base filesystem]
        W --> I1
        I1 --> I2
    end
    W --> V[ docker diff quan sát thay đổi trong writable layer ]
```

Lớp ghi tách biệt giúp nhiều container được tạo từ cùng một image có thể thay đổi filesystem độc lập. Một container thêm file không làm thay đổi layer gốc của image hoặc writable layer của container khác.

### 3.1. Copy-on-write khi sửa file

Với storage driver dựa trên OverlayFS như `overlay2`, các layer image được dùng làm lower layers và writable layer là upper layer. Khi một tiến trình sửa file chỉ tồn tại ở lower layer, storage driver thường thực hiện copy-up: nội dung file được đưa lên upper layer trước khi thay đổi được ghi nhận. File gốc ở lower layer vẫn giữ nguyên.

Đối với thao tác xóa file có sẵn trong lower layer, OverlayFS sử dụng cơ chế whiteout để che file đó khỏi góc nhìn hợp nhất của container. `docker diff` biểu diễn kết quả xóa bằng ký hiệu `D` và đường dẫn tương ứng.

Đây là mô hình giải thích phổ biến cho copy-on-write. Cách lưu trữ nội bộ cụ thể phụ thuộc storage driver hoặc snapshotter của Engine; người vận hành nên dựa vào giao diện Docker thay vì giả định mọi hệ thống đều dùng cùng cấu trúc thư mục trên host.

### 3.2. Mỗi container có lớp ghi riêng

Giả sử hai container `web-a` và `web-b` cùng được tạo từ image `nginx:alpine`:

```bash
docker run -d --name web-a nginx:alpine
docker run -d --name web-b nginx:alpine
```

Nếu chỉ sửa file trong `web-a`, thay đổi đó thuộc writable layer của `web-a`. `docker diff web-a` có thể hiển thị đường dẫn đã sửa; `docker diff web-b` không hiển thị thay đổi đó vì `web-b` có lớp ghi riêng.

Khi xóa container, writable layer của nó cũng bị xóa theo vòng đời container. Nếu cần giữ dữ liệu lâu dài, hãy lưu dữ liệu ở volume hoặc bind mount phù hợp thay vì dựa vào lớp ghi tạm của container.

## 4. Thực hành quan sát thay đổi với `docker diff`

Ví dụ dưới đây dùng image Alpine nhỏ để tạo container thử nghiệm:

```bash
docker run -d --name fs-demo alpine sh -c 'sleep 1d'
```

Kiểm tra ban đầu:

```bash
docker diff fs-demo
```

Nếu container chưa ghi thay đổi vào writable layer, đầu ra có thể rỗng. Các file đặc biệt do Engine gắn vào hoặc mount từ bên ngoài không nhất thiết xuất hiện như thay đổi trong lớp ghi.

### 4.1. Thêm file mới

Tạo thư mục và file trong container:

```bash
docker exec fs-demo sh -c 'mkdir -p /opt/lab && printf "hello container\\n" > /opt/lab/message.txt'
```

Xem thay đổi:

```bash
docker diff fs-demo
```

Kết quả minh họa:

```text
A /opt
A /opt/lab
A /opt/lab/message.txt
```

Docker có thể liệt kê cả thư mục cha được tạo để chứa file mới. Đầu ra cụ thể phụ thuộc các thư mục đã tồn tại trước đó.

### 4.2. Sửa file có sẵn trong image

Image Alpine có file `/etc/os-release`. Thêm một dòng vào file:

```bash
docker exec fs-demo sh -c 'printf "\\n# changed in container\\n" >> /etc/os-release'
```

Chạy lại:

```bash
docker diff fs-demo
```

Kết quả có thể chứa:

```text
C /etc
C /etc/os-release
```

`C` cho biết đường dẫn đã thay đổi so với image. Lệnh không cho biết dòng nào đã được thêm. Để đọc nội dung hiện tại, dùng:

```bash
docker exec fs-demo cat /etc/os-release
```

Nếu cần so sánh nội dung với image gốc, có thể tạo một container tạm khác từ cùng image hoặc trích xuất file gốc để so sánh. Không nên coi `docker diff` là công cụ so sánh nội dung file.

### 4.3. Xóa file có sẵn trong image

Xóa file `/etc/alpine-release`:

```bash
docker exec fs-demo rm /etc/alpine-release
```

Kiểm tra:

```bash
docker diff fs-demo
```

Đầu ra có thể chứa:

```text
D /etc/alpine-release
```

Đây là dấu hiệu file có trong filesystem gốc của image đã bị xóa ở góc nhìn của container. Với OverlayFS, kernel có thể dùng whiteout để che file ở lower layer mà không sửa layer gốc.

### 4.4. Đọc kết quả và dọn container thử nghiệm

Có thể gom các thao tác quan sát thành một quy trình ngắn:

```bash
docker diff fs-demo
docker inspect fs-demo
docker logs fs-demo
docker rm -f fs-demo
```

`docker diff` xem thay đổi filesystem; `docker inspect` cung cấp metadata và cấu hình container; `docker logs` đọc output mà logging driver thu thập. Ba lệnh trả lời những câu hỏi khác nhau. Sau khi thực hành, xóa container để giải phóng writable layer.

## 5. `docker diff` quan sát được gì và không quan sát được gì?

Điểm quan trọng nhất khi đọc kết quả là hiểu phạm vi của lệnh. `docker diff` phản ánh các thay đổi trong filesystem của container thuộc writable layer. Nó không phải công cụ kiểm kê toàn bộ dữ liệu mà ứng dụng sử dụng.

| Vị trí dữ liệu | `docker diff` có hiển thị thay đổi? | Cách kiểm tra phù hợp |
|---|---|---|
| File được tạo trong root filesystem của container | Có | `docker diff`, `docker exec`, `docker cp` |
| File trong root filesystem được sửa | Có | `docker diff`, sau đó đọc file để xem nội dung |
| File có sẵn trong image bị xóa | Có | `docker diff` |
| Dữ liệu trong named volume | Không phản ánh nội dung thay đổi của volume | Kiểm tra volume bằng container phù hợp hoặc công cụ quản lý volume |
| Dữ liệu trong bind mount | Không phản ánh thay đổi trong thư mục host được mount | Kiểm tra đường dẫn trên host |
| Dữ liệu trong tmpfs mount | Không thuộc writable layer thông thường | Kiểm tra mount trong lúc container còn hoạt động |
| Biến môi trường, command hoặc cấu hình runtime | Không | `docker inspect` |
| Nội dung log do logging driver lưu ngoài root filesystem | Không nhất thiết | `docker logs` và kiểm tra logging driver |

### 5.1. Vì sao volume và bind mount không xuất hiện?

Volume và bind mount được gắn vào một đường dẫn trong container. Khi tiến trình ghi file tại mount point, dữ liệu được chuyển đến volume hoặc đường dẫn host tương ứng. Nó không được ghi vào writable layer của container, vì vậy `docker diff` không báo các nội dung đó như thay đổi của lớp ghi.

Ví dụ tạo container với named volume:

```bash
docker volume create app-data
docker run -d --name volume-demo \
  -v app-data:/var/lib/app \
  alpine sh -c 'mkdir -p /var/lib/app && echo data > /var/lib/app/state.txt && sleep 1d'
```

Chạy:

```bash
docker diff volume-demo
```

Các file bên trong `/var/lib/app` không được liệt kê như thay đổi của writable layer vì đường dẫn này là mount point. Để xem mount được cấu hình ra sao:

```bash
docker inspect --format '{{json .Mounts}}' volume-demo
```

Để đọc dữ liệu trong volume, có thể dùng một container tạm gắn cùng volume:

```bash
docker run --rm -v app-data:/data alpine cat /data/state.txt
```

Sau thực hành, dọn container và volume nếu dữ liệu không cần giữ:

```bash
docker rm -f volume-demo
docker volume rm app-data
```

Với bind mount, kiểm tra trực tiếp thư mục nguồn trên host. Không suy luận rằng dữ liệu không tồn tại chỉ vì `docker diff` không liệt kê đường dẫn mount.

### 5.2. Các file do Docker quản lý

Một số đường dẫn như `/etc/hosts`, `/etc/hostname` hoặc `/etc/resolv.conf` có thể được Engine cung cấp qua cơ chế mount hoặc quản lý riêng. Cách chúng xuất hiện trong quan sát filesystem phụ thuộc nền tảng và cấu hình. Khi thấy một đường dẫn không xuất hiện trong `docker diff`, hãy kiểm tra mount và cấu hình container trước khi kết luận ứng dụng chưa ghi dữ liệu.

## 6. Kết hợp `docker diff` với các lệnh kiểm tra khác

Mỗi lệnh Docker có phạm vi riêng. Kết hợp chúng giúp xác định thay đổi đến từ đâu và cần xử lý như thế nào.

| Lệnh | Câu hỏi được trả lời |
|---|---|
| `docker diff CONTAINER` | Những đường dẫn nào trong writable layer đã thêm, sửa hoặc xóa? |
| `docker inspect CONTAINER` | Container dùng image nào, mount nào, cấu hình runtime và trạng thái ra sao? |
| `docker exec CONTAINER ...` | Nội dung hiện tại bên trong container là gì? |
| `docker cp CONTAINER:/path ./local-path` | Có thể sao chép file từ container ra host để kiểm tra không? |
| `docker top CONTAINER` | Những tiến trình nào đang chạy trong container? |
| `docker logs CONTAINER` | Ứng dụng đã ghi gì ra stdout/stderr được logging driver thu thập? |
| `docker stats CONTAINER` | Container đang sử dụng tài nguyên như thế nào? |

Ví dụ quy trình điều tra khi nghi ngờ ứng dụng sửa file cấu hình:

```bash
# Xem thay đổi filesystem
docker diff web

# Xem image, trạng thái và mount
docker inspect web

# Đọc file hiện tại
docker exec web cat /etc/nginx/nginx.conf

# Sao chép file ra host để lưu lại hoặc so sánh
docker cp web:/etc/nginx/nginx.conf ./nginx.conf.container
```

Nếu file nằm trong volume, `docker cp` có thể đọc nội dung tại mount point khi container còn tồn tại, nhưng việc kiểm tra nguồn dữ liệu vẫn nên dựa trên thông tin mount từ `docker inspect`.

## 7. `docker diff` và vòng đời container

`docker diff` đọc trạng thái thay đổi filesystem của container đã tồn tại. Container có thể đang chạy hoặc đã dừng nhưng chưa bị xóa. Nếu container đang chạy, ứng dụng có thể tiếp tục ghi file trong lúc lệnh quan sát được thực hiện; kết quả vì vậy chỉ phản ánh một thời điểm và có thể thay đổi ngay sau đó.

Khi cần một trạng thái ổn định để kiểm tra:

1. Dừng hoặc tạm dừng workload theo quy trình phù hợp.
2. Chạy `docker diff` để lấy danh sách thay đổi.
3. Dùng `docker inspect` xác định mount và image gốc.
4. Đọc hoặc sao chép các file cần kiểm tra.
5. Quyết định thay đổi nên được đưa vào Dockerfile, lưu trong volume hay loại bỏ.

Nếu xóa container bằng `docker rm`, writable layer bị loại bỏ. Do đó, hãy sao chép hoặc lưu dữ liệu cần thiết trước khi xóa container.

### 7.1. `docker diff` không tạo image mới

`docker diff` chỉ quan sát thay đổi. Nó không sửa image gốc và không lưu thay đổi thành image mới.

`docker commit` có thể tạo image mới từ thay đổi trong writable layer:

```bash
docker commit web my-web:snapshot
```

Tuy nhiên, commit không đưa nội dung của volume hoặc bind mount vào image mới. Image được commit cũng không thay thế cho quy trình build có thể tái lập. Trong quy trình triển khai ổn định, nên chuyển những thay đổi cần thiết vào Dockerfile, script build hoặc cấu hình được quản lý bằng version control.

`docker diff` giúp phát hiện những gì đã thay đổi; `docker commit` lưu trạng thái writable layer thành image; Dockerfile mô tả cách xây dựng image có thể tái lập. Ba thao tác có mục đích khác nhau.

## 8. Dùng kết quả `docker diff` để cải thiện image

Khi phát triển hoặc vận hành ứng dụng, có thể dùng `docker diff` để phát hiện những thay đổi không nên tồn tại trong container production.

Ví dụ, nếu đầu ra thường xuyên chứa:

```text
A /tmp/session-cache
A /var/log/app
C /etc/app/config.yaml
```

cần xác định mục đích của từng đường dẫn:

- Cache tạm có thể đặt ở vị trí tạm phù hợp hoặc mount riêng nếu cần chia sẻ.
- Log có thể ghi ra stdout/stderr để logging driver thu thập, hoặc lưu ở volume nếu yêu cầu vận hành cần file log.
- Cấu hình ứng dụng nên được quản lý qua image, biến môi trường, secret/config hoặc mount cấu hình tùy nhu cầu.

Không phải mọi thay đổi đều là lỗi. Một số ứng dụng cần ghi cache hoặc dữ liệu runtime. Mục tiêu là hiểu nơi dữ liệu được ghi và chọn nơi lưu phù hợp với vòng đời của nó.

### 8.1. Dữ liệu nào nên nằm ở đâu?

| Loại dữ liệu | Nơi lưu thường phù hợp | Lý do |
|---|---|---|
| Binary, thư viện, file ứng dụng bất biến | Image layers | Có thể version hóa và triển khai đồng nhất |
| Cấu hình theo môi trường | Environment, config hoặc secret mount | Thay đổi theo môi trường mà không cần sửa image |
| Dữ liệu cần tồn tại qua lần tạo lại container | Named volume hoặc dịch vụ lưu trữ bên ngoài | Không phụ thuộc writable layer của container |
| Dữ liệu do host quản lý hoặc cần truy cập trực tiếp từ host | Bind mount có kiểm soát | Dùng chung đường dẫn giữa host và container |
| Cache hoặc file tạm | Writable layer, tmpfs hoặc cache volume tùy yêu cầu | Chọn theo khả năng mất dữ liệu, dung lượng và hiệu năng |
| Log ứng dụng | stdout/stderr hoặc hệ thống logging chuyên dụng | Thu thập và quản lý tập trung |

`docker diff` là một công cụ hỗ trợ quan sát, không tự quyết định vị trí lưu trữ tốt nhất. Hãy xem xét yêu cầu về tính bền vững, sao lưu, chia sẻ và quyền truy cập trước khi chọn nơi lưu dữ liệu.

## 9. Giới hạn và lưu ý khi diễn giải kết quả

- Đầu ra chỉ cho biết đường dẫn và loại thay đổi, không chứa nội dung khác biệt hoặc lịch sử thay đổi.
- Lệnh không xác định tiến trình, người dùng hoặc thời điểm chính xác đã tạo ra thay đổi.
- Dữ liệu trong volume, bind mount và các mount khác không được phản ánh như thay đổi của writable layer.
- Một đường dẫn thư mục có thể xuất hiện vì metadata của thư mục thay đổi khi mục con được thêm hoặc xóa.
- Kết quả trong lúc container đang chạy có thể thay đổi do ứng dụng tiếp tục ghi filesystem.
- Thay đổi cấu hình container như environment, network, CPU/memory limit hoặc restart policy không phải là thay đổi filesystem và cần xem bằng `docker inspect`.
- Chi tiết triển khai lớp ghi phụ thuộc storage driver hoặc snapshotter; không nên thao tác trực tiếp vào thư mục dữ liệu nội bộ của Docker để thay thế API quản trị.
- Khi container bị xóa, lớp ghi của nó không còn để truy vấn; hãy sao lưu dữ liệu cần thiết trước khi xóa.

## 10. Ghi nhớ

- `docker diff CONTAINER` liệt kê thay đổi filesystem trong writable layer so với image ban đầu.
- `A` là thêm, `C` là thay đổi và `D` là xóa.
- Image layers cung cấp nền chỉ đọc; mỗi container thông thường có writable layer riêng.
- Copy-on-write giúp thay đổi trong container không sửa layer gốc của image.
- Nội dung volume, bind mount và tmpfs không được phản ánh như thay đổi của writable layer.
- `docker diff` không hiển thị nội dung file, không tạo patch và không xác định tiến trình gây thay đổi.
- Kết hợp `docker diff`, `docker inspect`, `docker exec`, `docker cp` và `docker logs` để điều tra đầy đủ hơn.
- Writable layer bị xóa cùng container; dữ liệu cần giữ lâu dài nên được lưu trong volume hoặc hệ thống lưu trữ phù hợp.
- Dùng kết quả quan sát để chuyển thay đổi cần thiết vào Dockerfile hoặc cấu hình có thể tái lập.

Khi hiểu rõ phạm vi của `docker diff`, người vận hành có thể tìm ra file nào đã thay đổi trong container, xác định dữ liệu đang nằm ở writable layer hay mount riêng, rồi chọn cách lưu trữ và đóng gói phù hợp với vòng đời ứng dụng.
