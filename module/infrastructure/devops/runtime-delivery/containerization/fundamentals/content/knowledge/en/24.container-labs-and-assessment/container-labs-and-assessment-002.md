# Lab quan sát writable layer khi tạo lại container từ cùng digest

Mỗi container được tạo từ image có một lớp filesystem ghi riêng trong suốt vòng đời của container đó. Các layer của image được chia sẻ dưới dạng chỉ đọc; thay đổi phát sinh khi container chạy được lưu vào writable layer của container. Khi xóa container và tạo một container mới từ cùng image digest, Docker tạo writable layer mới. Vì vậy, file được tạo hoặc sửa trong writable layer cũ không tự xuất hiện trong container mới, dù image digest không thay đổi.

Lab này giúp quan sát trực tiếp sự khác nhau giữa image layer, writable layer và volume. Người học sẽ cố định image bằng digest, tạo container, ghi và sửa file, quan sát thay đổi bằng docker diff, kiểm tra image ID và container ID, sau đó xóa container rồi tạo lại từ cùng digest. Kết quả cần chứng minh image được giữ nguyên, container ID thay đổi và dữ liệu chỉ nằm trong writable layer cũ biến mất. Một phần mở rộng sẽ đặt dữ liệu vào volume để so sánh vòng đời lưu trữ.

Nội dung thuộc chương **Bài thực hành tổng hợp và đánh giá năng lực nền tảng** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý network, storage, tài nguyên, bảo mật và vòng đời triển khai.

## 1. Mục tiêu và kết quả cần đạt

Sau lab, người học có thể:

- Giải thích vai trò của các image layer chỉ đọc và writable layer của container.
- Cố định image bằng registry digest thay vì phụ thuộc vào tag có thể thay đổi.
- Tạo container và ghi file vào writable layer.
- Dùng docker diff để quan sát file được thêm, sửa hoặc xóa.
- Dùng docker inspect để phân biệt image reference, image ID và container ID.
- Xóa container rồi tạo lại từ cùng digest.
- Chứng minh writable layer của container mới là một lớp ghi mới.
- Phân biệt dữ liệu trong writable layer với dữ liệu được lưu trên volume hoặc bind mount.
- Đưa ra lựa chọn lưu trữ phù hợp với vòng đời dữ liệu của ứng dụng.

Kết quả mong đợi:

| Thành phần | Trước khi xóa container | Sau khi tạo lại từ cùng digest |
|---|---|---|
| Image digest | Giữ nguyên | Giữ nguyên |
| Image ID/config digest | Giữ nguyên trên cùng platform | Giữ nguyên |
| Container ID | Có giá trị A | Có giá trị B khác A |
| File tạo trong writable layer | Tồn tại | Không tồn tại |
| Thay đổi quan sát bằng docker diff | Có thay đổi | Không còn thay đổi cũ |
| Dữ liệu trên volume riêng | Tồn tại nếu volume còn được giữ | Vẫn tồn tại khi gắn lại đúng volume |

## 2. Kiến thức nền: image layer và writable layer

Image container thường được biểu diễn bằng nhiều filesystem layer. Các layer được tạo trong quá trình build và phân phối cùng image manifest. Khi tạo container, runtime kết hợp các layer image theo thứ tự để tạo filesystem nhìn thấy từ bên trong container, rồi bổ sung một lớp ghi dành riêng cho container đó.

Mô hình khái niệm:

~~~text
Filesystem mà process trong container nhìn thấy
                  |
                  v
       +-----------------------+
       | Writable layer        |  <- thay đổi của container
       +-----------------------+
       | Image layer 3         |  <- chỉ đọc
       +-----------------------+
       | Image layer 2         |  <- chỉ đọc
       +-----------------------+
       | Image layer 1         |  <- chỉ đọc
       +-----------------------+
       | Base image            |  <- chỉ đọc
       +-----------------------+
~~~

Với storage driver dựa trên OverlayFS, các image layer có thể được dùng làm lower layers và writable layer của container là upper layer. Overlay mount trình bày chúng như một filesystem hợp nhất. Cách triển khai cụ thể phụ thuộc storage driver hoặc snapshotter; không phải mọi runtime đều dùng OverlayFS, nhưng nguyên tắc vòng đời writable layer vẫn cần được hiểu.

### 2.1. Image layer chỉ đọc

Image layer chứa filesystem được tạo khi build image, ví dụ:

- Executable và thư viện ứng dụng.
- File cấu hình mặc định.
- Runtime và package đã cài.
- Thư mục và nội dung được COPY vào image.

Nhiều container có thể dùng chung các image layer của cùng image. Khi container chạy, việc ghi file không sửa trực tiếp layer dùng chung này. Cơ chế copy-on-write hoặc cơ chế tương đương giúp giữ layer gốc không đổi.

### 2.2. Writable layer của container

Writable layer chứa thay đổi phát sinh trong vòng đời của một container, chẳng hạn:

- File mới được tạo trong filesystem của container.
- Nội dung file image bị sửa.
- File hoặc thư mục bị xóa thông qua whiteout hoặc metadata tương đương.
- Một số metadata filesystem thay đổi.

Writable layer thuộc về một container cụ thể. Khi container bị xóa, lớp ghi này thường bị loại bỏ cùng container. Tạo container mới từ cùng image sẽ tạo lớp ghi mới, ban đầu không chứa những thay đổi chỉ có trong lớp ghi cũ.

### 2.3. Copy-on-write

Nếu process sửa một file vốn nằm trong image layer, runtime không sửa layer chỉ đọc. Với cơ chế copy-on-write, file được đưa vào writable layer rồi thay đổi được ghi ở đó. Khi đọc filesystem hợp nhất, process nhìn thấy phiên bản mới. Các container khác dùng cùng image vẫn nhìn thấy nội dung gốc.

Ví dụ: image chứa /etc/app.conf với giá trị mặc định. Container A sửa file thành cấu hình thử nghiệm. Container B được tạo từ cùng image vẫn nhìn thấy cấu hình mặc định vì nó có writable layer riêng.

### 2.4. Xóa file trong filesystem hợp nhất

Khi xóa file đến từ image layer, runtime không xóa nội dung layer chỉ đọc. Nó ghi metadata che khuất file đó trong filesystem hợp nhất, thường được biểu diễn bằng whiteout trong mô hình OverlayFS. Vì vậy, khi container mới được tạo từ image gốc, file lại xuất hiện nếu image vẫn chứa file đó.

### 2.5. Writable layer không phải nơi lưu dữ liệu bền vững

Writable layer phù hợp với thay đổi tạm thời trong vòng đời container, nhưng không phù hợp làm nơi duy nhất lưu dữ liệu cần giữ sau khi recreate, rollback hoặc reschedule. Dữ liệu quan trọng nên được lưu trong volume, bind mount được quản lý hoặc dịch vụ lưu trữ ngoài theo yêu cầu ứng dụng.

## 3. Phân biệt image digest, image ID và container ID

Lab phải cố định đúng artifact trước khi quan sát writable layer. Có ba định danh cần phân biệt:

| Định danh | Mô tả | Vòng đời |
|---|---|---|
| Image tag | Tên dễ đọc như busybox:1.36 | Có thể được registry chuyển sang nội dung khác |
| Registry digest | Digest của manifest hoặc image index, ví dụ repository@sha256:... | Định danh nội dung registry cụ thể |
| Image ID | ID của image config mà Docker Engine dùng cục bộ | Không đổi khi cùng image config được sử dụng |
| Container ID | Định danh một container được tạo từ image | Thay đổi mỗi lần tạo container mới |

Không được dùng tag làm bằng chứng rằng hai container dùng cùng artifact nếu tag có thể thay đổi. Lab cần lấy digest đầy đủ rồi dùng digest đó trong tất cả lệnh tạo container.

### 3.1. Digest của image đa nền tảng

Nếu digest trỏ tới OCI image index đa nền tảng, host sẽ chọn manifest con tương ứng với OS và architecture. Trên cùng một host và cùng platform, hai lần tạo container từ cùng index digest sẽ chọn cùng biến thể, nếu registry và runtime truy cập đúng nội dung đó.

Để lab dễ so sánh, dùng cùng Docker daemon, cùng OS/architecture và cùng platform. Ghi platform của daemon cùng image ID. Không so sánh image ID giữa hai kiến trúc rồi kết luận image đã thay đổi, vì manifest con và image config có thể khác nhau theo platform.

## 4. Chuẩn bị môi trường lab

Yêu cầu:

- Docker Engine và Docker CLI hoạt động.
- Quyền pull image từ registry.
- Quyền tạo, inspect, stop và xóa container.
- Một terminal Bash hoặc shell tương đương.
- Có thể dùng BusyBox image có shell để tạo file thử nghiệm.

Ví dụ dùng BusyBox 1.36. Tag chỉ được dùng để tải lần đầu và tìm digest. Sau khi đã lấy digest, các bước còn lại phải dùng image reference có digest đầy đủ.

### 4.1. Kiểm tra Docker

~~~bash
docker version
docker info --format 'os={{.OSType}} arch={{.Architecture}} name={{.Name}}'
docker buildx version
~~~

Ghi lại Docker Engine version, OS type, architecture và Docker context. Nếu Docker CLI kết nối tới remote daemon, container được tạo trên daemon đó; đừng nhầm host terminal với host thực sự chạy container.

### 4.2. Pull image thử nghiệm

~~~bash
docker pull busybox:1.36
~~~

Lệnh này lấy image để xác định digest và chuẩn bị lab. Không dùng tag này cho các lần tạo container tiếp theo.

### 4.3. Lấy registry digest đầy đủ

~~~bash
docker image inspect --format '{{json .RepoDigests}}' busybox:1.36
~~~

Output thường là một danh sách repository digest. Chọn reference đầy đủ thuộc repository BusyBox, có dạng:

~~~text
busybox@sha256:FULL_DIGEST
~~~

Giá trị FULL_DIGEST chỉ là chỗ giữ chỗ trong tài liệu. Thay bằng digest thực tế mà registry và Docker trả về. Nếu RepoDigests rỗng, truy vấn registry bằng công cụ OCI phù hợp hoặc dùng image reference đã được pipeline cung cấp dưới dạng digest; không tự tạo digest.

Gán digest thực tế vào biến:

~~~bash
IMAGE_REF='busybox@sha256:FULL_DIGEST'
~~~

Kiểm tra biến đã là reference theo digest:

~~~bash
printf '%s\n' "$IMAGE_REF"
~~~

Không đưa tag vào IMAGE_REF. Nếu digest thuộc repository khác hoặc registry private, giữ nguyên hostname/repository chính xác trong reference.

### 4.4. Pull lại bằng digest

~~~bash
docker pull "$IMAGE_REF"
docker image inspect "$IMAGE_REF"
~~~

Bước này xác nhận digest có thể được pull và image đã có trong local store. Ghi lại Image ID, OS và architecture:

~~~bash
docker image inspect --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}} variant={{.Variant}} repo_digests={{json .RepoDigests}}' "$IMAGE_REF"
~~~

Nếu digest không pull được, dừng lab và kiểm tra repository, quyền truy cập hoặc giá trị digest. Không chuyển sang tag khác mà không ghi nhận đó là một artifact khác.

## 5. Tạo container đầu tiên

Chọn tên dễ nhận diện và bảo đảm tên đó chưa được dùng:

~~~bash
docker ps -a --filter name=layer-lab
~~~

Nếu container cũ tên layer-lab còn tồn tại, kiểm tra nó trước. Chỉ xóa container thử nghiệm đã được xác định thuộc lab; không xóa container của workload khác.

Tạo container chạy nền:

~~~bash
docker run -d \
  --name layer-lab \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

BusyBox cung cấp shell và sleep trong image thử nghiệm. Tiến trình vòng lặp giữ container ở trạng thái running để có thể exec lệnh vào bên trong. Nếu dùng image khác, phải xác nhận image có shell và lệnh tương ứng.

Kiểm tra trạng thái:

~~~bash
docker ps --filter name=layer-lab
docker inspect --format 'container={{.Id}} image_ref={{.Config.Image}} image_id={{.Image}} status={{.State.Status}}' layer-lab
~~~

Ghi lại:

- Container ID lần 1.
- Config.Image: reference đã dùng để tạo container.
- Image: image ID thực tế.
- State.Status.
- Thời điểm Created và StartedAt nếu cần hồ sơ chi tiết.

Kiểm tra container không có volume mount cho đường dẫn thử nghiệm:

~~~bash
docker inspect --format '{{json .Mounts}}' layer-lab
~~~

Trong lab cơ bản, không mount volume vào /lab-data. Nếu đường dẫn thử nghiệm nằm trên volume hoặc bind mount, file sẽ không đại diện cho writable layer và kết quả docker diff có thể khác mong đợi.

## 6. Tạo file trong writable layer

Tạo thư mục và file mới bên trong container:

~~~bash
docker exec layer-lab sh -c 'mkdir -p /lab-data && printf "created by container A\n" > /lab-data/note.txt'
~~~

Đọc nội dung:

~~~bash
docker exec layer-lab sh -c 'cat /lab-data/note.txt'
~~~

File /lab-data/note.txt được tạo trong filesystem của container. Vì đường dẫn này không phải volume hoặc bind mount, thay đổi được ghi vào writable layer.

### 6.1. Sửa một file có sẵn trong image

Để quan sát hành vi copy-on-write, có thể sửa một file trong BusyBox nếu image có file phù hợp. Tuy nhiên, nội dung và đường dẫn của file có thể khác theo image. Một cách chắc chắn hơn là tạo file rồi sửa nó:

~~~bash
docker exec layer-lab sh -c 'printf "updated in container A\n" >> /lab-data/note.txt'
docker exec layer-lab sh -c 'cat /lab-data/note.txt'
~~~

Đây là file mới được tạo trong writable layer rồi cập nhật tại đó. Nếu muốn quan sát copy-on-write trên file image gốc, chọn một file chắc chắn tồn tại trong image, đọc nội dung gốc, sửa file đó trong container và so sánh với một container khác được tạo từ cùng digest.

### 6.2. Tạo thêm file và xóa file

~~~bash
docker exec layer-lab sh -c 'printf "temporary\n" > /tmp/lab-temporary.txt'
docker exec layer-lab sh -c 'rm /tmp/lab-temporary.txt'
~~~

File tạm được tạo rồi xóa trong cùng writable layer. Docker diff có thể chỉ ra các thay đổi theo trạng thái filesystem cuối cùng và metadata của storage driver. Không nên kỳ vọng mỗi thao tác trung gian luôn được hiển thị như một lịch sử sự kiện đầy đủ.

## 7. Quan sát thay đổi bằng docker diff

Chạy:

~~~bash
docker diff layer-lab
~~~

Docker diff liệt kê thay đổi của filesystem container so với image, với các ký hiệu phổ biến:

| Ký hiệu | Ý nghĩa |
|---|---|
| A | Added: đường dẫn được thêm |
| C | Changed: đường dẫn có thay đổi |
| D | Deleted: đường dẫn bị xóa |

Ví dụ output minh họa:

~~~text
A /lab-data
A /lab-data/note.txt
~~~

Output thực tế phụ thuộc image, runtime và các file được ứng dụng tạo khi chạy. Có thể xuất hiện thay đổi khác do process hoặc entrypoint. Tập trung vào đường dẫn do lab tạo và xác nhận nó nằm ngoài các mount.

### 7.1. Lưu bằng chứng trước khi xóa

Lưu output vào file trên host:

~~~bash
docker diff layer-lab > layer-diff-before.txt
docker inspect layer-lab > layer-container-before.json
~~~

Các file bằng chứng này nằm trên host, không phải trong writable layer của container. File inspect có thể chứa environment, mount path hoặc metadata nhạy cảm; chỉ lưu trong thư mục lab riêng và không chia sẻ công khai nếu chưa kiểm tra.

Có thể chỉ xuất các trường cần thiết:

~~~bash
docker inspect --format 'container={{.Id}} image_ref={{.Config.Image}} image_id={{.Image}} created={{.Created}} status={{.State.Status}}' layer-lab > layer-identity-before.txt
~~~

### 7.2. Đọc docker diff đúng cách

docker diff là ảnh chụp các thay đổi filesystem mà Docker ghi nhận cho container so với image. Nó không phải log thao tác đầy đủ, không hiển thị nội dung file và không đo chính xác dung lượng layer. Nó cũng không phải công cụ liệt kê dữ liệu trong volume.

Nếu cần biết nội dung file, dùng docker exec khi container còn chạy hoặc docker cp để sao chép file ra host. Nếu cần đo dung lượng, dùng docker ps -s hoặc công cụ storage/runtime phù hợp; kết quả size không thay thế phân tích file.

### 7.3. Kiểm tra file vẫn tồn tại trước khi xóa

~~~bash
docker exec layer-lab sh -c 'test -f /lab-data/note.txt && cat /lab-data/note.txt'
~~~

Lưu nội dung mong đợi và xác nhận file thực sự nằm trong writable layer. Đây là điểm đối chiếu với container mới sau recreate.

## 8. Ghi nhận image ID và container ID

Lấy thông tin:

~~~bash
docker inspect --format 'container_id={{.Id}} requested_ref={{.Config.Image}} image_id={{.Image}}' layer-lab
~~~

Ghi riêng Image ID:

~~~bash
docker inspect --format '{{.Image}}' layer-lab
~~~

Ghi riêng Container ID:

~~~bash
docker inspect --format '{{.Id}}' layer-lab
~~~

Hai giá trị này có vai trò khác nhau. Image ID đại diện image config được container dùng; Container ID định danh một instance. Khi tạo container mới từ cùng image digest trên cùng platform, image ID thường giữ nguyên còn Container ID sẽ khác.

Nếu cùng digest là OCI image index đa nền tảng, host phải dùng cùng platform để so sánh. Index digest có thể giữ nguyên trong khi child manifest và image config khác giữa amd64 và arm64.

## 9. Xóa container đầu tiên

Trước khi xóa, kiểm tra tên và ID để tránh nhầm workload:

~~~bash
docker inspect --format 'name={{.Name}} id={{.Id}} image={{.Image}}' layer-lab
~~~

Dừng container:

~~~bash
docker stop --time 10 layer-lab
~~~

Sau đó xóa:

~~~bash
docker rm layer-lab
~~~

Khi container bị xóa, writable layer riêng của nó được loại bỏ theo vòng đời storage của runtime. Image vẫn còn trong local image store nếu không bị xóa riêng. File /lab-data/note.txt chỉ nằm trong writable layer cũ nên không còn thuộc filesystem của một container đang tồn tại.

### 9.1. Không nhầm stop với remove

docker stop chỉ dừng tiến trình container; nó không xóa container và không xóa writable layer. Nếu start lại cùng container đã stop, các thay đổi trong writable layer vẫn còn.

docker rm xóa container và lớp ghi gắn với nó. Tạo container mới từ cùng image là một thao tác khác, tạo một writable layer mới.

## 10. Tạo container thứ hai từ cùng digest

Dùng lại chính biến IMAGE_REF đã cố định:

~~~bash
docker pull "$IMAGE_REF"
docker run -d \
  --name layer-lab \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

Không dùng lại tag busybox:1.36 ở bước này. Việc pull theo digest giúp xác nhận artifact không đổi giữa hai lần tạo container.

Kiểm tra danh tính:

~~~bash
docker inspect --format 'container_id={{.Id}} requested_ref={{.Config.Image}} image_id={{.Image}} status={{.State.Status}}' layer-lab
~~~

Kết quả mong đợi:

- Config.Image vẫn là IMAGE_REF có digest.
- Image ID giống image ID đã ghi trước khi xóa.
- Container ID khác container ID lần 1.
- Container ở trạng thái running.

### 10.1. Kiểm tra file cũ không còn

~~~bash
docker exec layer-lab sh -c 'if test -f /lab-data/note.txt; then echo "UNEXPECTED: file exists"; exit 1; else echo "PASS: file absent"; fi'
~~~

Kết quả mong đợi là PASS: file absent. File đã được tạo trong writable layer của container A và lớp ghi đó đã bị loại bỏ khi container A bị xóa.

### 10.2. Quan sát docker diff của container mới

~~~bash
docker diff layer-lab
~~~

Nếu container mới chưa tạo hoặc sửa file, đường dẫn /lab-data/note.txt không xuất hiện như một thay đổi của lab. Có thể có thay đổi khác do image entrypoint hoặc process; kiểm tra riêng các đường dẫn lab tạo để kết luận.

Lưu bằng chứng:

~~~bash
docker diff layer-lab > layer-diff-after.txt
docker inspect --format 'container_id={{.Id}} requested_ref={{.Config.Image}} image_id={{.Image}} created={{.Created}}' layer-lab > layer-identity-after.txt
~~~

## 11. So sánh hai lần tạo container

Tổng hợp bằng chứng:

| Bằng chứng | Container A | Container B | Kết luận |
|---|---|---|---|
| Image reference | Cùng digest | Cùng digest | Artifact được yêu cầu giữ nguyên |
| Image ID | IMAGE_ID | IMAGE_ID | Cùng image config trên cùng platform |
| Container ID | CONTAINER_ID_A | CONTAINER_ID_B | Hai instance khác nhau |
| File /lab-data/note.txt | Có | Không | Writable layer cũ không được tái sử dụng |
| docker diff | Có thay đổi lab | Không còn thay đổi lab cũ | Lớp ghi mới bắt đầu từ trạng thái image |

Điền giá trị thật vào bảng từ output đã lưu. Không dùng các placeholder như IMAGE_ID hoặc CONTAINER_ID_A làm bằng chứng.

### 11.1. Kết luận từ phép thử

Nếu digest và image ID giữ nguyên nhưng container ID thay đổi, còn file thử nghiệm biến mất, lab đã xác nhận:

1. Image artifact không đổi.
2. Container mới là một instance mới.
3. Writable layer gắn với container cũ không được dùng lại.
4. Thay đổi chỉ có trong writable layer không được bảo đảm tồn tại sau khi recreate.

Nếu file vẫn còn, kiểm tra đường dẫn có được mount từ volume/bind mount hay không, container cũ có thực sự bị xóa không, lệnh run có vô tình dùng cùng container không, và file có nằm trong image gốc hay không.

## 12. Phần mở rộng: so sánh writable layer với volume

Volume có vòng đời độc lập với container. Dữ liệu trên volume có thể tiếp tục tồn tại sau khi container bị xóa, nếu volume không bị xóa và container mới được gắn lại đúng volume đó.

### 12.1. Tạo named volume

~~~bash
docker volume create layer-lab-data
docker volume inspect layer-lab-data
~~~

Tạo container A gắn volume vào /persistent:

~~~bash
docker run -d \
  --name volume-lab-a \
  --mount type=volume,source=layer-lab-data,target=/persistent \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

Ghi một file vào volume và một file vào writable layer:

~~~bash
docker exec volume-lab-a sh -c 'printf "kept in volume\n" > /persistent/kept.txt'
docker exec volume-lab-a sh -c 'printf "temporary in container\n" > /tmp/temporary.txt'
~~~

Xác nhận mount:

~~~bash
docker inspect --format '{{json .Mounts}}' volume-lab-a
~~~

### 12.2. Xóa container nhưng giữ volume

~~~bash
docker rm -f volume-lab-a
~~~

Lệnh trên xóa container; named volume không bị xóa vì không dùng tùy chọn xóa volume. Tạo container mới và gắn lại đúng volume:

~~~bash
docker run -d \
  --name volume-lab-b \
  --mount type=volume,source=layer-lab-data,target=/persistent \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

Kiểm tra:

~~~bash
docker exec volume-lab-b sh -c 'cat /persistent/kept.txt'
docker exec volume-lab-b sh -c 'if test -f /tmp/temporary.txt; then echo "UNEXPECTED"; exit 1; else echo "PASS"; fi'
~~~

Kết quả mong đợi:

- File /persistent/kept.txt vẫn tồn tại vì nó nằm trên named volume được gắn lại.
- File /tmp/temporary.txt không tồn tại vì nó nằm trong writable layer của container A.

### 12.3. Cleanup volume

Sau khi đã lưu bằng chứng và không còn cần dữ liệu:

~~~bash
docker rm -f volume-lab-b
docker volume rm layer-lab-data
~~~

Chỉ xóa volume do lab tạo. Không chạy lệnh volume prune trên môi trường dùng chung vì có thể xóa volume không thuộc lab.

## 13. Phần mở rộng: bind mount

Bind mount gắn một đường dẫn trên host vào filesystem container. Dữ liệu nằm ở host nên tồn tại độc lập với writable layer. Ví dụ:

~~~bash
mkdir -p ./layer-lab-host-data
printf "stored on host\n" > ./layer-lab-host-data/host-note.txt

docker run -d \
  --name bind-lab \
  --mount type=bind,source="$(pwd)/layer-lab-host-data",target=/host-data,readonly \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

Mount readonly giúp container đọc dữ liệu nhưng không ghi được qua mount. Nếu cần kiểm tra dữ liệu bền vững qua recreate, có thể dùng mount read-write trong một lab riêng, sau đó xác minh file trên host.

Bind mount phụ thuộc filesystem và path của host. Với Docker Desktop hoặc remote daemon, source path có thể được xử lý qua VM hoặc host khác; cần hiểu nơi dữ liệu thực sự nằm.

## 14. docker diff không phải lịch sử thay đổi đầy đủ

docker diff hữu ích để quan sát khác biệt filesystem của container so với image, nhưng có giới hạn:

- Không hiển thị nội dung file đã thay đổi.
- Không ghi lại mọi thao tác theo trình tự thời gian.
- Không đo chính xác dung lượng writable layer.
- Không thay thế việc inspect mount.
- Không liệt kê dữ liệu nằm trên volume như một phần của writable layer.
- Output có thể khác theo storage driver/snapshotter.

Nếu cần phân tích sâu hơn:

- Dùng docker cp để lấy file ra host.
- Dùng docker inspect để xem Mounts và image identity.
- Dùng docker ps -s để xem size thông tin container theo Docker.
- Dùng công cụ storage driver hoặc snapshotter của runtime khi cần phân tích dung lượng.
- Dùng log ứng dụng hoặc audit filesystem nếu cần lịch sử thao tác.

Không sửa trực tiếp thư mục storage nội bộ của Docker để tìm file. Cách đó có thể làm hỏng metadata hoặc dữ liệu runtime.

## 15. Những yếu tố có thể làm kết quả lab sai lệch

### 15.1. Dùng tag thay vì digest

Nếu dùng tag ở lần chạy thứ hai, registry có thể đã chuyển tag sang image khác. Khi đó file biến mất có thể do image mới chứ không phải writable layer mới. Cố định digest ngay từ đầu và dùng lại chính reference đó.

### 15.2. File nằm trong volume hoặc bind mount

Nếu đường dẫn thử nghiệm được mount, dữ liệu có thể tồn tại sau khi container bị xóa. Kiểm tra docker inspect Mounts và chọn đường dẫn không bị mount cho phần writable layer.

### 15.3. Container chỉ được restart

docker restart dừng rồi khởi động lại cùng container, nên writable layer vẫn còn. Lab yêu cầu xóa container và tạo container mới. So sánh Container ID để xác nhận.

### 15.4. File đã có sẵn trong image

Nếu image gốc đã chứa file ở đường dẫn thử nghiệm, file sẽ xuất hiện trong container mới. Chọn tên file ngẫu nhiên hoặc thư mục riêng do lab tạo, và xác minh nó chưa tồn tại trước khi ghi.

### 15.5. Ứng dụng tự tạo file khi khởi động

Một số image tạo cache, pid file, log hoặc cấu hình runtime trong writable layer. docker diff có thể có output ngay cả khi người học chưa thao tác. Ghi baseline ngay sau khi container start, sau đó so sánh phần thay đổi do lab.

### 15.6. So sánh khác platform

Cùng OCI index digest có thể chọn manifest con khác trên AMD64 và ARM64. Trong lab này, dùng cùng Docker daemon và platform để so sánh image ID. Nếu chạy trên nhiều platform, ghi rõ child manifest và image ID riêng cho mỗi nền tảng.

## 16. Câu hỏi kiểm tra và bài tập mở rộng

1. Vì sao hai container từ cùng image digest có thể có Container ID khác nhau?
2. Vì sao Image ID có thể giữ nguyên trong khi Container ID thay đổi?
3. File được tạo trong writable layer sẽ ra sao khi container chỉ stop rồi start lại?
4. Điều gì xảy ra với file đó khi container bị remove?
5. Vì sao docker diff không hiển thị nội dung file?
6. Tại sao file trong named volume vẫn tồn tại sau khi recreate container?
7. Vì sao không nên lưu database data trong writable layer?
8. Nếu digest là OCI image index, tại sao image ID có thể khác giữa ARM64 và AMD64?
9. Nếu docker diff hiển thị thay đổi ngoài thư mục lab, cần làm gì trước khi kết luận?
10. Làm thế nào chứng minh hai lần tạo container dùng cùng artifact chứ không chỉ cùng tag?

### 16.1. Bài tập: sửa file image gốc

Chọn một file văn bản có sẵn trong image thử nghiệm. Tạo hai container từ cùng digest:

- Container A sửa file và ghi lại nội dung mới.
- Container B chỉ đọc file ban đầu.
- So sánh nội dung, image ID và docker diff.

Kết quả mong đợi là thay đổi của A không làm thay đổi filesystem nhìn thấy trong B. Hai container chia sẻ image layer chỉ đọc nhưng có writable layer riêng.

### 16.2. Bài tập: đo writable layer

Tạo một file lớn trong writable layer và quan sát docker ps -s trước/sau. Sau đó xóa container và tạo lại. So sánh kích thước hiển thị với docker diff.

Lưu ý: kích thước writable layer có thể phản ánh cách storage driver tính toán và có thể chịu ảnh hưởng copy-on-write, sparse file hoặc metadata. Không suy ra dung lượng vật lý chính xác chỉ từ số liệu hiển thị.

### 16.3. Bài tập: chứng minh volume độc lập

Lặp lại phép thử với named volume, nhưng dùng hai container khác nhau. Ghi cùng volume vào container A, xóa A, gắn volume vào B và xác minh dữ liệu. Sau đó tạo B mà không gắn volume để thấy file không nằm trong writable layer mới.

## 17. Tiêu chí đánh giá lab

| Tiêu chí | Bằng chứng cần nộp | Đạt khi |
|---|---|---|
| Cố định artifact | Image reference có digest đầy đủ | Không dùng tag mutable ở lần tạo container |
| Nhận diện image | Output image ID, OS và architecture | Ghi được image identity và platform |
| Tạo writable change | File do lab tạo trong container A | File nằm ngoài mọi mount |
| Quan sát thay đổi | Output docker diff trước khi xóa | Nhìn thấy đường dẫn thử nghiệm |
| Xóa đúng container | Container ID và lệnh remove | Container A không còn tồn tại |
| Tạo container mới | Container ID lần 2 và image ID | Container ID khác, image ID giữ nguyên trên cùng platform |
| Xác minh mất dữ liệu | Kết quả test file absent | File writable layer cũ không có trong B |
| Phân biệt volume | Output inspect Mounts và kiểm tra file | File volume còn khi gắn lại volume |
| Báo cáo | Bảng đối chiếu và giải thích | Kết luận dựa trên digest, ID, diff và file thực tế |

## 18. Mẫu báo cáo kết quả

~~~text
LAB: Writable layer lifecycle
IMAGE_REF:
PLATFORM:
IMAGE_ID:

CONTAINER_A_ID:
CONTAINER_A_CREATED:
DIFF_BEFORE_REMOVE:
TEST_FILE_CONTENT_BEFORE_REMOVE:

CONTAINER_B_ID:
CONTAINER_B_CREATED:
IMAGE_ID_AFTER_RECREATE:
DIFF_AFTER_RECREATE:
TEST_FILE_PRESENT_AFTER_RECREATE:

VOLUME_NAME (nếu làm phần mở rộng):
VOLUME_FILE_PRESENT_AFTER_RECREATE:

CONCLUSION:
~~~

Không điền giá trị suy đoán. Lấy thông tin từ output Docker và ghi thời điểm thu thập. Nếu có lỗi, lưu nguyên văn thông báo và giải thích bước nào chưa đạt.

## 19. Cleanup môi trường

Sau khi hoàn thành, dừng và xóa container do lab tạo:

~~~bash
docker rm -f layer-lab
docker rm -f bind-lab
docker rm -f volume-lab-a
docker rm -f volume-lab-b
~~~

Một số lệnh có thể báo container không tồn tại nếu phần mở rộng tương ứng chưa được thực hiện. Chỉ xóa đúng tên container do lab tạo. Nếu có named volume, xóa riêng sau khi xác nhận không còn cần dữ liệu:

~~~bash
docker volume rm layer-lab-data
~~~

Image có thể được giữ lại để dùng cho lab khác. Không chạy docker system prune hoặc docker volume prune trên host dùng chung để dọn lab.

## 20. Kết luận

Image layer là các lớp filesystem dùng chung và chỉ đọc; writable layer thuộc về một container cụ thể. Khi tạo container, runtime tạo filesystem hợp nhất từ image layer và lớp ghi mới. Thay đổi trong writable layer không làm thay đổi image gốc hoặc container khác. Khi chỉ restart, container và writable layer vẫn được giữ. Khi remove container rồi tạo mới từ cùng digest, lớp ghi cũ bị loại bỏ và lớp ghi mới bắt đầu từ image.

Lab chứng minh điều này bằng cách giữ nguyên image digest, ghi file trong container A, quan sát docker diff, xóa A rồi tạo B từ cùng digest. Image ID giữ nguyên trên cùng platform, Container ID thay đổi và file chỉ nằm trong writable layer cũ biến mất. Dữ liệu cần tồn tại qua recreate phải được đặt trong volume, bind mount hoặc hệ thống lưu trữ ngoài với vòng đời được quản lý riêng.
