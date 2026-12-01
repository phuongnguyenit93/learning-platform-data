# Đọc báo cáo dung lượng bằng docker system df

## 1. Mục tiêu và phạm vi

Docker lưu trữ nhiều loại dữ liệu trong quá trình build và vận hành container: image, layer dùng chung, writable layer của container, volume và build cache. Khi dung lượng ổ đĩa giảm, người vận hành cần biết thành phần nào đang chiếm chỗ, phần nào còn được sử dụng và phần nào có thể thu hồi. Lệnh **docker system df** cung cấp báo cáo tổng quan về dung lượng mà Docker daemon đang quản lý.

Đọc báo cáo đúng cách giúp tránh hai sai lầm phổ biến: cộng kích thước image như thể mọi layer đều độc lập, hoặc xóa volume/cache chỉ vì báo cáo cho thấy chúng chiếm nhiều dung lượng. Một image có thể chia sẻ nhiều layer với image khác; volume có thể chứa database hoặc file người dùng; build cache có thể giúp rút ngắn thời gian build. Con số reclaimable là ước lượng phần có thể thu hồi theo quan hệ tham chiếu hiện tại, không phải lời khuyên tự động xóa.

Bài học thuộc chương **Bảo trì tài nguyên và giữ môi trường thực hành ổn định** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Báo cáo dung lượng là một công cụ quan sát quan trọng để duy trì môi trường container ổn định và lập kế hoạch dọn dẹp có kiểm soát.

Sau bài học, người học có thể:

- Chạy docker system df và diễn giải các cột TOTAL, ACTIVE, SIZE, RECLAIMABLE.
- Đọc báo cáo chi tiết bằng docker system df -v.
- Phân biệt image size, shared size, unique size và writable layer của container.
- Hiểu cách Docker tính dung lượng volume và build cache.
- Nhận diện vì sao tổng kích thước các image không bằng dung lượng thực tế trên ổ đĩa.
- Phân biệt dung lượng Docker daemon quản lý với dung lượng toàn host.
- Đối chiếu báo cáo với docker ps, docker image ls, docker volume ls, docker builder du và df.
- Đánh giá rủi ro trước khi prune image, container, volume hoặc build cache.
- Lập quy trình theo dõi và thu hồi dung lượng an toàn.

## 2. docker system df dùng để làm gì?

### 2.1. Báo cáo dung lượng do Docker quản lý

Chạy:

~~~bash
docker system df
~~~

Lệnh hiển thị lượng dung lượng mà Docker daemon ghi nhận cho các nhóm đối tượng chính:

- **Images:** các image và dữ liệu layer liên quan.
- **Containers:** dữ liệu container, đặc biệt là writable layer.
- **Local Volumes:** volume do Docker quản lý bằng volume driver local.
- **Build Cache:** cache được tạo trong quá trình build image.

Đây là báo cáo của Docker Engine mà CLI đang kết nối. Nếu Docker CLI dùng remote context, kết quả mô tả daemon từ xa chứ không phải máy đang chạy CLI. Trước khi phân tích, xác định đúng Docker context và daemon đích.

### 2.2. Lệnh không phải công cụ đo toàn bộ ổ đĩa

docker system df không thay thế df -h hoặc công cụ giám sát filesystem của host. Nó tập trung vào dữ liệu Docker quản lý và cách Docker phân loại các đối tượng.

Một số dữ liệu có thể nằm ngoài phạm vi báo cáo hoặc được quản lý theo cơ chế riêng:

- Thư mục bind mount do người dùng chọn trên host.
- Dữ liệu của storage backend bên ngoài Docker.
- Dung lượng filesystem tổng thể, metadata và phần dự trữ của hệ điều hành.
- File log hoặc dữ liệu phụ trợ tùy logging driver, cấu hình và phiên bản.
- Dữ liệu nằm trong VM của Docker Desktop hoặc môi trường runtime riêng, tùy nền tảng.

Do đó, hãy dùng docker system df để hiểu tài nguyên Docker, rồi đối chiếu với tình trạng filesystem và storage của host.

### 2.3. Báo cáo phản ánh daemon hiện tại

Nếu máy có nhiều Docker context, mỗi context có thể trỏ đến một daemon và vùng lưu trữ khác nhau. Kiểm tra:

~~~bash
docker context show
docker context ls
docker info --format '{{.DockerRootDir}}'
docker version
~~~

DockerRootDir cho biết thư mục dữ liệu của daemon trên host theo cấu hình. Với Docker Desktop, đường dẫn này có thể nằm trong môi trường Linux/VM do Desktop quản lý, không phải thư mục trực tiếp trên Windows hoặc macOS.

Không chuyển context sang daemon khác rồi so sánh số liệu như thể cùng một kho dữ liệu.

## 3. Đọc báo cáo tổng quan

### 3.1. Ví dụ đầu ra

Một báo cáo minh họa có thể có dạng:

~~~text
TYPE            TOTAL     ACTIVE    SIZE        RECLAIMABLE
Images          12        5         4.8GB       2.1GB (43%)
Containers      7         3         420MB       85MB (20%)
Local Volumes   6         4         1.7GB       300MB (17%)
Build Cache     18        0         2.4GB       2.4GB
~~~

Số liệu trên chỉ để minh họa cách đọc, không phải kết quả từ một daemon thực tế. Tên cột và cách hiển thị có thể thay đổi theo phiên bản Docker CLI.

### 3.2. Ý nghĩa các cột

| Cột | Ý nghĩa |
|---|---|
| TYPE | Nhóm đối tượng Docker đang thống kê |
| TOTAL | Tổng số đối tượng được daemon ghi nhận trong nhóm |
| ACTIVE | Số đối tượng đang được sử dụng hoặc tham chiếu theo quy tắc của nhóm |
| SIZE | Dung lượng Docker tính cho nhóm đối tượng |
| RECLAIMABLE | Phần dung lượng Docker ước tính có thể thu hồi nếu xóa đối tượng không còn cần thiết |

ACTIVE không có cùng ý nghĩa vận hành cho mọi nhóm. Với image, một image được container tham chiếu có thể được xem là active kể cả container đó đang dừng. Với volume, cần xem volume có container liên kết hay không. Với build cache, trạng thái sử dụng phụ thuộc cache record và builder.

### 3.3. Cách đọc nhanh

Đọc theo thứ tự:

1. Xác định nhóm có SIZE lớn nhất.
2. So sánh ACTIVE với TOTAL để hiểu có bao nhiêu đối tượng đang được tham chiếu.
3. Xem RECLAIMABLE để ước lượng phần có thể thu hồi.
4. Mở báo cáo chi tiết bằng -v để biết đối tượng cụ thể.
5. Đối chiếu với workload và chính sách lưu trữ trước khi xóa.

Không nên chọn nhóm để xóa chỉ dựa trên SIZE. Một volume lớn có thể là database production; một image lớn có thể là image duy nhất đang chạy; một build cache lớn có thể giúp CI tiết kiệm nhiều thời gian.

## 4. Xem báo cáo chi tiết bằng -v

### 4.1. Cú pháp

~~~bash
docker system df -v
~~~

Tùy chọn -v hoặc --verbose hiển thị chi tiết hơn theo từng nhóm, thường bao gồm image, container, volume và build cache.

Báo cáo chi tiết trả lời các câu hỏi:

- Image repository/tag nào chiếm nhiều dung lượng?
- Bao nhiêu dung lượng image được chia sẻ với image khác?
- Container nào có writable layer lớn?
- Volume nào đang được liên kết với container và có kích thước bao nhiêu?
- Build cache nào lớn, được dùng gần đây hay đã lâu không dùng?

### 4.2. Dùng báo cáo chi tiết để tìm nguyên nhân

Nếu phần Images chiếm nhiều, kiểm tra shared/unique size và container đang tham chiếu. Nếu Containers chiếm nhiều, tìm writable layer tăng bất thường. Nếu Volumes chiếm nhiều, xác định chủ sở hữu dữ liệu và backup. Nếu Build Cache chiếm nhiều, xem cache thuộc builder nào và có cần giữ cho CI hay không.

Một nhóm có SIZE lớn chưa chắc là nhóm có thể dọn an toàn. Báo cáo chi tiết là bước khoanh vùng; quyết định thu hồi cần dựa trên vai trò và vòng đời của dữ liệu.

## 5. Hiểu dung lượng image: SIZE, SHARED SIZE và UNIQUE SIZE

### 5.1. Image gồm các layer

Image được tạo từ nhiều layer. Một image mới có thể dùng lại các layer đã tồn tại từ image base hoặc image khác. Docker lưu trữ layer theo nội dung và có thể chia sẻ cùng một layer giữa nhiều image.

~~~mermaid
flowchart TD
    A["Image api:v2"] --> B["Layer ứng dụng api:v2"]
    B --> C["Layer runtime dùng chung"]
    D["Image worker:v1"] --> E["Layer ứng dụng worker:v1"]
    E --> C
    F["Image nginx"] --> G["Layer nginx"]
    G --> H["Layer Alpine dùng chung"]
~~~

Sơ đồ minh họa quan hệ chia sẻ layer. Trong thực tế, layer được chia sẻ khi nội dung và digest tương ứng trùng nhau; hai layer chỉ giống tên hoặc cùng base tag chưa chắc là cùng một layer.

### 5.2. SIZE

Trong phần chi tiết Images, SIZE thường biểu thị kích thước image theo cách Docker báo cáo, có thể là kích thước ảo tổng hợp các layer của image. Nó không nhất thiết là số byte độc lập mà image đó đang chiếm thêm trên filesystem.

Nếu hai image cùng sử dụng một layer 500 MB, cộng SIZE của cả hai có thể tính layer đó hai lần. Vì vậy không dùng phép cộng cột SIZE của mọi image để suy ra dung lượng vật lý duy nhất.

### 5.3. SHARED SIZE

SHARED SIZE là phần dung lượng của image được chia sẻ với image khác trong kho Docker. Layer dùng chung vẫn cần được giữ nếu còn image khác tham chiếu.

Một layer xuất hiện trong nhiều image không được nhân lên thành nhiều bản sao độc lập chỉ vì có nhiều tag. Việc xóa một tag hoặc image không nhất thiết thu hồi layer nếu image khác vẫn cần nó.

### 5.4. UNIQUE SIZE

UNIQUE SIZE là phần dung lượng riêng của image, không được chia sẻ với image khác theo cách Docker tính tại thời điểm báo cáo. Đây thường là phần giúp hiểu image đó bổ sung bao nhiêu dữ liệu riêng.

Tuy nhiên, unique size không đồng nghĩa toàn bộ số đó chắc chắn sẽ được thu hồi ngay khi xóa tag. Image có thể đang được container tham chiếu; layer cũng có thể còn được object khác sử dụng hoặc chịu ảnh hưởng bởi cơ chế storage và metadata.

### 5.5. Ví dụ tính phần dùng chung

Giả sử:

| Image | SIZE | SHARED SIZE | UNIQUE SIZE |
|---|---:|---:|---:|
| api:v1 | 1.2 GB | 800 MB | 400 MB |
| api:v2 | 1.3 GB | 800 MB | 500 MB |
| worker:v1 | 950 MB | 600 MB | 350 MB |

Không thể cộng 1.2 + 1.3 + 0.95 GB rồi kết luận daemon đang dùng 3.45 GB cho ba image này. Phần shared size được tham chiếu nhiều lần. Docker tính tổng dung lượng theo layer/object được lưu, không phải phép cộng SIZE độc lập của từng dòng.

### 5.6. Tag và image ID

Nhiều tag có thể trỏ đến cùng image ID. Một image có thể có nhiều tên repository:tag, nhưng việc thêm tag không tạo một bộ layer mới. Dùng:

~~~bash
docker image ls --digests
docker image inspect api:v2
~~~

để xem tag, digest và metadata. Khi phân tích, phân biệt tag, image ID, manifest digest và layer digest; chúng đại diện cho các cấp tham chiếu khác nhau.

## 6. Hiểu dung lượng container

### 6.1. Container có writable layer riêng

Khi tạo container từ image, Docker tạo writable layer cho container. File được tạo hoặc thay đổi trong filesystem container có thể làm lớp này tăng dung lượng.

Phần Containers trong docker system df -v thường liệt kê:

| Trường | Ý nghĩa |
|---|---|
| CONTAINER ID | ID container |
| IMAGE | Image mà container được tạo từ |
| COMMAND | Lệnh chính |
| LOCAL VOLUMES | Số volume local liên quan theo báo cáo |
| SIZE | Dung lượng writable layer của container |
| CREATED | Thời điểm tạo |
| STATUS | Trạng thái container |
| NAMES | Tên container |

### 6.2. SIZE của container không phải tổng dữ liệu ứng dụng nhìn thấy

Container nhìn thấy filesystem hợp nhất từ image layers, writable layer và mount. Cột SIZE trong báo cáo container tập trung vào writable layer, không phải tổng dung lượng của image cộng volume.

Nếu ứng dụng ghi vào named volume hoặc bind mount, dữ liệu đó không được tính như writable layer của container. Nếu ứng dụng ghi nhầm vào /var/lib/app không có mount, writable layer có thể tăng mạnh.

### 6.3. Đối chiếu với docker ps -s

~~~bash
docker ps -s
~~~

Tùy phiên bản và trạng thái container, lệnh hiển thị kích thước writable layer và virtual size. Virtual size bao gồm dữ liệu image nền cộng writable layer theo cách Docker trình bày; nó không phải dung lượng vật lý độc lập phải cộng thêm lần nữa.

Có thể kiểm tra chi tiết một container:

~~~bash
docker inspect api
docker diff api
~~~

docker diff hiển thị file được thêm, thay đổi hoặc xóa trong writable layer. Đây là cách tìm ứng dụng ghi log, cache hoặc dữ liệu lớn vào filesystem container ngoài dự kiến.

### 6.4. Writable layer lớn là tín hiệu cần điều tra

Các nguyên nhân thường gặp:

- Ứng dụng ghi log vào file bên trong container thay vì stdout/stderr.
- File upload hoặc dữ liệu nghiệp vụ không được gắn volume.
- Cache không có giới hạn hoặc không được dọn theo TTL.
- File tạm và artifact build còn sót lại.
- Tiến trình ghi dump hoặc core file.
- Ứng dụng tạo file mới ở mỗi lần chạy mà không xóa file cũ.

Không xóa container chỉ để giảm SIZE nếu chưa xác định dữ liệu trong writable layer có cần giữ hay không. Nếu dữ liệu cần tồn tại, hãy sao lưu và chuyển sang volume hoặc storage phù hợp trước khi recreate.

## 7. Hiểu dung lượng volume

### 7.1. Volume có vòng đời độc lập với container

Named volume do Docker quản lý và có thể tồn tại qua việc xóa rồi tạo lại container. Volume thường chứa database, file upload hoặc dữ liệu ứng dụng cần giữ.

Trong báo cáo verbose, phần Local Volumes có thể hiển thị:

| Trường | Ý nghĩa |
|---|---|
| VOLUME NAME | Tên volume |
| LINKS | Số container đang liên kết volume theo báo cáo |
| SIZE | Dung lượng volume Docker có thể xác định |

### 7.2. LINKS không phải số tiến trình đang ghi

LINKS mô tả quan hệ volume với container, không cho biết có bao nhiêu process đang mở file hoặc ghi dữ liệu. Container có thể đã dừng nhưng vẫn được cấu hình gắn volume. Vì vậy hãy đối chiếu danh sách container và mount thực tế.

### 7.3. Volume size phụ thuộc driver và môi trường

Báo cáo volume thường hữu ích nhất với local volume mà Docker có thể đo. Với plugin volume driver, network filesystem hoặc backend ngoài, dung lượng có thể không được báo cáo đầy đủ hoặc có cách tính riêng.

Đối với bind mount, source là đường dẫn do người vận hành quản lý trên host. Nội dung bind mount không được xem như một local Docker volume để docker system df thống kê dung lượng theo cách tương tự. Dùng du, df hoặc công cụ của storage backend để kiểm tra source.

### 7.4. Volume lớn không có nghĩa là rác

Volume có thể chứa database, backup, file upload, queue data hoặc dữ liệu cần lưu giữ. Trước khi xóa:

1. Xác định volume thuộc service/project nào.
2. Xác nhận có container nào đang dùng hoặc sẽ dùng lại.
3. Kiểm tra dữ liệu và chính sách retention.
4. Xác nhận backup có thể restore.
5. Chỉ xóa theo quy trình quản lý dữ liệu đã được phê duyệt.

Không dùng docker volume prune như thao tác dọn dẹp định kỳ không kiểm tra. Volume không được container sử dụng tại thời điểm prune vẫn có thể chứa dữ liệu cần phục hồi sau này.

## 8. Hiểu build cache

### 8.1. Cache giúp build nhanh hơn

Docker BuildKit lưu kết quả các bước build để tái sử dụng khi input và cấu hình tương ứng không thay đổi. Cache có thể chứa:

- Kết quả của lệnh RUN.
- Layer được tạo từ COPY hoặc ADD.
- Cache mount của package manager hoặc compiler.
- Kết quả build trung gian.
- Cache record do builder quản lý.

Build cache có thể tăng theo thời gian, nhất là khi CI build nhiều branch, commit, platform hoặc target khác nhau.

### 8.2. Build cache không phải image đang chạy

Cache phục vụ quá trình build, không nhất thiết là nội dung của image cuối. Xóa cache có thể làm build tiếp theo phải tải dependency hoặc thực hiện lại các bước tốn thời gian. Nó thường không xóa image đã push lên registry hoặc container đang chạy.

### 8.3. Đọc build cache trong báo cáo

Phần Build Cache tổng quan hiển thị tổng số record, số record đang được sử dụng theo cách builder tính, SIZE và RECLAIMABLE. Với báo cáo verbose, có thể thấy:

- ID của cache record.
- CACHE TYPE.
- SIZE.
- CREATED.
- LAST USED.
- USAGE.
- SHARED.

Tên trường và chi tiết phụ thuộc BuildKit/builder version. Cache có thể được chia sẻ hoặc tham chiếu bởi nhiều build record; không cộng các dòng một cách máy móc nếu có quan hệ chia sẻ.

### 8.4. Xem dung lượng cache của builder

~~~bash
docker builder du
~~~

Với Buildx builder cụ thể:

~~~bash
docker buildx du
docker buildx ls
docker buildx inspect --bootstrap
~~~

Các lệnh này giúp xem cache theo builder đang được chọn. Nếu tổ chức có nhiều builder hoặc remote builder, dung lượng và cache lifecycle có thể khác nhau. Xác định đúng builder trước khi prune.

## 9. Hiểu RECLAIMABLE

### 9.1. Reclaimable là ước lượng theo quan hệ tham chiếu

RECLAIMABLE biểu thị dung lượng Docker ước tính có thể thu hồi nếu xóa các đối tượng không còn cần thiết theo quy tắc tham chiếu. Con số này không phải cam kết rằng xóa một đối tượng cụ thể sẽ giải phóng đúng từng ấy byte ngay lập tức.

Layer dùng chung, container tham chiếu image, volume liên kết container và cache record được sử dụng đều ảnh hưởng đến khả năng thu hồi.

### 9.2. Ví dụ với image dùng chung layer

Giả sử hai image cùng tham chiếu một layer base. Xóa image thứ nhất không thể thu hồi layer base nếu image thứ hai vẫn cần nó. Chỉ phần dữ liệu không còn tham chiếu mới có thể được giải phóng.

Điều này lý giải vì sao:

- docker image rm có thể xóa tag nhưng giải phóng rất ít dung lượng.
- Xóa một image không làm SIZE của các image còn lại thay đổi theo cách đơn giản.
- RECLAIMABLE trong báo cáo không nhất thiết bằng tổng UNIQUE SIZE của những dòng người dùng nhìn thấy.
- Container đang tham chiếu image có thể ngăn image bị xóa.

### 9.3. Reclaimable volume cần được xem thận trọng

Volume không còn container liên kết có thể được xem là có thể thu hồi, nhưng vẫn có thể chứa dữ liệu cần thiết. Docker không biết ý nghĩa nghiệp vụ của dữ liệu. Việc volume không có link chỉ mô tả quan hệ hiện tại, không chứng minh volume vô giá trị.

### 9.4. Reclaimable cache phụ thuộc builder

Cache cũ có thể không còn được sử dụng trong build gần đây nhưng vẫn hữu ích khi quay lại branch, release hoặc target trước. Xóa cache có thể giảm dung lượng ngay nhưng tăng thời gian build và tải mạng ở lần chạy sau.

Thiết lập retention cho cache dựa trên chu kỳ phát hành, dung lượng storage, chi phí build và khả năng tải dependency từ registry.

## 10. Phân biệt dung lượng Docker và dung lượng host

### 10.1. Đối chiếu với df

Trên Linux host:

~~~bash
df -h
df -h "$(docker info --format '{{.DockerRootDir}}')"
~~~

Lệnh đầu cho biết dung lượng filesystem; lệnh sau kiểm tra filesystem chứa Docker root directory nếu đường dẫn có thể truy cập từ host. Với Docker Desktop hoặc remote daemon, đường dẫn daemon có thể không tồn tại trực tiếp trên máy client.

### 10.2. Kiểm tra thư mục Docker root

Có thể xem:

~~~bash
docker info --format '{{.DockerRootDir}}'
~~~

Trên Linux, Docker root thường nằm dưới /var/lib/docker, nhưng có thể được cấu hình khác hoặc dùng storage layout mới. Không giả định đường dẫn cố định.

### 10.3. Bind mount nằm ngoài phép đo volume

Ví dụ container gắn thư mục:

~~~bash
docker run -d \
  --name web \
  --mount type=bind,source=/srv/web-data,target=/var/lib/web \
  nginx:alpine
~~~

Dữ liệu trong /srv/web-data nằm trên host. Để đo:

~~~bash
du -sh /srv/web-data
df -h /srv/web-data
~~~

Dung lượng source bind mount có thể chiếm phần lớn ổ đĩa dù phần Local Volumes của docker system df không thể hiện nó như volume Docker local.

### 10.4. Log container và storage backend

Log container phụ thuộc logging driver và cấu hình rotation. Một số driver lưu log local trên host; driver khác chuyển log đến hệ thống bên ngoài. Nếu host hết dung lượng nhưng docker system df không giải thích được toàn bộ mức sử dụng, kiểm tra log, journal, Docker Desktop disk image, containerd snapshotter và các storage backend liên quan.

Không tự xóa file trong Docker root hoặc thư mục overlay storage khi daemon đang chạy. Dùng Docker CLI, logging driver và công cụ quản lý storage phù hợp để tránh làm hỏng metadata hoặc filesystem container.

## 11. Quy trình đọc báo cáo dung lượng

Có thể thực hiện theo thứ tự sau:

### Bước 1: xác nhận đúng daemon

~~~bash
docker context show
docker info --format '{{.Name}} {{.DockerRootDir}}'
docker version
~~~

Ghi nhận daemon đang kiểm tra, host và Docker root directory.

### Bước 2: lấy báo cáo tổng quan

~~~bash
docker system df
~~~

Ghi lại TOTAL, ACTIVE, SIZE và RECLAIMABLE của từng nhóm Images, Containers, Local Volumes và Build Cache. Nếu so sánh theo thời gian, lưu kết quả cùng thời điểm và context.

### Bước 3: lấy báo cáo chi tiết

~~~bash
docker system df -v
~~~

Tìm image có unique size lớn, container writable layer lớn, volume lớn và cache cũ. Không xóa gì trong bước này.

### Bước 4: đối chiếu image

~~~bash
docker image ls
docker image ls --digests
docker ps -a --size
~~~

Xác định tag trùng, image không còn được dùng, container tham chiếu và writable layer bất thường.

### Bước 5: đối chiếu volume

~~~bash
docker volume ls
docker volume inspect app-data
docker inspect api --format '{{json .Mounts}}'
~~~

Xác định volume thuộc workload nào, source/destination, dữ liệu có cần giữ và backup hiện trạng.

### Bước 6: đối chiếu build cache

~~~bash
docker builder du
docker buildx ls
docker buildx du
~~~

Xác định builder đang sử dụng, cache record, thời điểm dùng gần nhất và ảnh hưởng nếu xóa.

### Bước 7: đối chiếu filesystem host

~~~bash
df -h
docker info --format '{{.DockerRootDir}}'
~~~

Nếu Docker root có thể truy cập trực tiếp, kiểm tra filesystem tương ứng. Đo bind mount, log và storage bên ngoài bằng công cụ riêng.

### Bước 8: lập kế hoạch thu hồi

Phân loại từng đối tượng thành:

- Giữ vì đang được workload sử dụng.
- Giữ theo retention hoặc rollback policy.
- Có thể xóa sau khi xác nhận chủ sở hữu.
- Cần backup/di chuyển trước khi xóa.
- Cần điều tra thêm vì báo cáo không giải thích được dung lượng.

## 12. Các lệnh prune và ảnh hưởng

### 12.1. Image prune

~~~bash
docker image prune
~~~

Mặc định lệnh này xóa dangling images theo định nghĩa của Docker. Để xóa mọi image không được container tham chiếu:

~~~bash
docker image prune -a
~~~

Tùy chọn -a có phạm vi rộng hơn và có thể xóa image cần cho rollback hoặc triển khai tiếp theo nếu không có container nào đang tham chiếu. Hãy kiểm tra tag/digest và registry trước.

### 12.2. Container prune

~~~bash
docker container prune
~~~

Lệnh này xóa container đã dừng. Writable layer của container bị xóa cùng container. Nếu có dữ liệu cần giữ trong layer đó, hãy sao lưu hoặc chuyển dữ liệu trước.

### 12.3. Volume prune

~~~bash
docker volume prune
~~~

Lệnh xóa volume không được container sử dụng theo quy tắc prune của Docker. Một volume không được gắn tại thời điểm hiện tại vẫn có thể chứa backup hoặc dữ liệu của workload đã tạm dừng. Cần xác minh ownership và retention trước khi chạy.

### 12.4. Build cache prune

~~~bash
docker builder prune
~~~

Có thể dùng bộ lọc tuổi hoặc tùy chọn phù hợp để giới hạn cache cần xóa. Với Buildx, chọn đúng builder trước khi dọn cache. Cache bị xóa có thể được tạo lại nhưng lần build tiếp theo có thể chậm hơn.

### 12.5. System prune

~~~bash
docker system prune
~~~

Lệnh tổng hợp này xóa các đối tượng không được sử dụng theo phạm vi mặc định của Docker, thường gồm stopped containers, unused networks, dangling images và build cache không còn cần. Tùy chọn -a mở rộng phạm vi image; --volumes có thể đưa volume không được sử dụng vào phạm vi xóa.

Không chạy docker system prune -a --volumes như một thao tác định kỳ không kiểm tra. Lệnh có thể xóa image cần rollback, container dừng đang giữ dữ liệu trong writable layer, cache build và volume không được gắn hiện thời.

## 13. Phân tích các tình huống thực tế

### 13.1. Images SIZE lớn nhưng RECLAIMABLE nhỏ

Nguyên nhân có thể:

- Nhiều image đang được container tham chiếu.
- Layer được chia sẻ giữa nhiều image.
- Phần lớn dung lượng là layer còn cần thiết.
- Chỉ có một lượng nhỏ object không còn tham chiếu.

Hướng xử lý: xem báo cáo verbose, xác định image cũ, container sử dụng và layer unique. Xóa tag không còn cần theo release policy; không cố xóa layer dùng chung.

### 13.2. Containers SIZE tăng liên tục

Nguyên nhân có thể:

- Ứng dụng ghi log vào file trong writable layer.
- File upload không được gắn volume.
- Cache hoặc file tạm không có retention.
- Process tạo dump hoặc artifact lớn.

Hướng xử lý: dùng docker ps -s, docker diff và log ứng dụng để xác định đường dẫn. Chuyển dữ liệu bền vững sang volume hoặc storage ngoài; cấu hình log rotation và chính sách dọn cache phù hợp.

### 13.3. Volumes chiếm nhiều dung lượng

Nguyên nhân có thể:

- Database tăng theo dữ liệu nghiệp vụ.
- Backup cũ được lưu trong volume.
- Upload không có retention.
- Volume cũ không còn container liên kết.
- Volume của môi trường test bị bỏ quên.

Hướng xử lý: inspect volume, xác định owner, kiểm tra backup và retention. Có thể chuyển backup ra storage độc lập hoặc xóa dữ liệu hết hạn theo chính sách. Không xóa volume chỉ dựa trên LINKS bằng 0.

### 13.4. Build Cache tăng nhanh

Nguyên nhân có thể:

- CI build mỗi commit hoặc mỗi branch.
- Build nhiều architecture và target.
- Cache không có retention.
- Dockerfile làm cache invalidation thường xuyên.
- Builder từ xa giữ cache lâu.

Hướng xử lý: xem docker builder du hoặc docker buildx du, đặt retention, tối ưu Dockerfile và cache mount, chỉ prune cache cũ theo builder cụ thể.

### 13.5. df báo gần đầy nhưng docker system df không lớn

Nguyên nhân có thể:

- Bind mount data lớn.
- Log container hoặc system journal.
- Dữ liệu của Docker Desktop VM.
- Storage driver/containerd metadata.
- File đã xóa nhưng vẫn được process mở.
- Ứng dụng ngoài Docker ghi vào cùng filesystem.

Hướng xử lý: xác định filesystem đầy bằng df -h, tìm thư mục lớn bằng công cụ hệ điều hành phù hợp, kiểm tra logging driver và backend. Không suy luận rằng mọi dung lượng host đều được Docker system df thống kê.

## 14. Ví dụ đọc một báo cáo verbose

Giả sử báo cáo giả định:

~~~text
Images space usage:

REPOSITORY       TAG      IMAGE ID      CREATED        SIZE      SHARED SIZE   UNIQUE SIZE   CONTAINERS
orders-api       2.0      abc123        2 days ago     1.1GB     650MB         450MB         2
orders-api       1.9      def456        30 days ago    1.0GB     650MB         350MB         0
orders-worker    2.0      ghi789        2 days ago     900MB     600MB         300MB         1

Containers space usage:

CONTAINER ID   IMAGE          SIZE
111aaa         orders-api:2.0  120MB
222bbb         orders-api:2.0  8MB

Local Volumes space usage:

VOLUME NAME        LINKS   SIZE
orders_db-data     1       12GB
orders_uploads     2       4GB
old_test_data      0       700MB

Build cache usage:

ID          CACHE TYPE   SIZE     LAST USED
cache-a     regular      1.2GB    10 days ago
cache-b     source.local 400MB    2 hours ago
~~~

Có thể rút ra các nhận định:

- orders-api:1.9 không có container tham chiếu tại thời điểm báo cáo; cần xác nhận có cần cho rollback trước khi xóa.
- orders-api:2.0 và orders-worker:2.0 chia sẻ một phần layer, nên không cộng SIZE để ước lượng dung lượng độc lập.
- Container 111aaa có writable layer 120 MB; cần kiểm tra file nào được ghi trong layer.
- orders_db-data và orders_uploads là volume lớn, đang được liên kết; không phải đối tượng dọn tự động.
- old_test_data không có link nhưng vẫn cần xác nhận owner và retention trước khi xóa.
- cache-a đã lâu không dùng; có thể đánh giá prune theo policy, còn cache-b đang được dùng gần đây.

Số liệu và tên trong ví dụ hoàn toàn giả định. Cấu trúc cột chi tiết có thể khác theo phiên bản Docker.

## 15. Lập kế hoạch quản lý dung lượng

### 15.1. Theo dõi theo xu hướng

Một lần chạy docker system df chỉ là snapshot. Để hiểu tốc độ tăng trưởng, thu thập định kỳ:

- Tổng dung lượng theo nhóm.
- Dung lượng Docker root filesystem.
- Số image/tag mới mỗi ngày.
- Writable layer lớn nhất.
- Volume tăng trưởng nhanh.
- Build cache theo builder.
- Dung lượng log và bind mount.

So sánh theo cùng Docker context và cùng đơn vị. Ghi lại thời điểm lấy mẫu để nhận diện đợt tăng bất thường.

### 15.2. Thiết lập ngưỡng cảnh báo

Có thể đặt ngưỡng theo filesystem host và theo nhóm dữ liệu:

- Cảnh báo khi Docker root filesystem vượt ngưỡng sử dụng.
- Cảnh báo khi volume database tăng nhanh hơn dự kiến.
- Cảnh báo container writable layer vượt mức bình thường.
- Cảnh báo build cache vượt quota hoặc retention.
- Cảnh báo log storage tăng liên tục.

Ngưỡng cần dựa trên dung lượng thực tế, tốc độ tăng và thời gian cần để xử lý. Không dùng một ngưỡng SIZE chung cho mọi workload.

### 15.3. Phân loại dữ liệu theo retention

| Đối tượng | Chính sách gợi ý |
|---|---|
| Image production hiện tại | Giữ theo release và rollback policy |
| Image release cũ | Giữ số phiên bản cần thiết |
| Container dừng | Xác định lý do dừng và dữ liệu writable layer trước khi xóa |
| Named volume | Quản lý theo owner, backup và retention dữ liệu |
| Anonymous volume | Xác minh chủ sở hữu, gắn lại hoặc xóa theo quy trình |
| Build cache | Giới hạn theo builder và tuổi cache |
| Bind mount | Quản lý bằng chính sách filesystem/backup của host |
| Log | Rotation, retention và chuyển đến hệ thống tập trung |

### 15.4. Tách trách nhiệm image, dữ liệu và cache

Image nên chứa ứng dụng và dependency cần thiết. Dữ liệu nghiệp vụ nằm ở volume hoặc storage service. Build cache phục vụ build pipeline. Log được chuyển qua logging driver hoặc stdout/stderr theo thiết kế.

Tách các nhóm này giúp đọc báo cáo rõ hơn và tránh xóa nhầm dữ liệu chỉ vì muốn giảm dung lượng image.

## 16. Bài thực hành: đọc báo cáo dung lượng

Bài thực hành sử dụng Docker Engine trong môi trường lab. Không chạy prune trên máy production hoặc daemon dùng chung.

### Bước 1: ghi nhận trạng thái ban đầu

~~~bash
docker context show
docker system df
docker system df -v
df -h
~~~

Ghi lại SIZE và RECLAIMABLE của từng nhóm, cùng dung lượng filesystem host.

### Bước 2: tạo image và container thử nghiệm

~~~bash
docker pull alpine:3.21
docker run -d --name df-lab alpine:3.21 sleep 3600
docker exec df-lab sh -c 'dd if=/dev/zero of=/tmp/sample.bin bs=1M count=20'
~~~

Lệnh tạo file giả 20 MB trong writable layer của container. Không dùng dữ liệu thật.

### Bước 3: tạo named volume

~~~bash
docker volume create df-lab-data
docker run --rm \
  --mount type=volume,source=df-lab-data,target=/data \
  alpine:3.21 \
  sh -c 'dd if=/dev/zero of=/data/sample.bin bs=1M count=30'
~~~

Dữ liệu volume được tách khỏi writable layer của container tạm.

### Bước 4: xem báo cáo sau khi tạo dữ liệu

~~~bash
docker system df
docker system df -v
docker ps -s
docker volume inspect df-lab-data
~~~

Quan sát writable layer của df-lab, volume df-lab-data và các image/layer liên quan. Kết quả có thể khác do image, storage driver và cách Docker đo dung lượng.

### Bước 5: xem thay đổi writable layer

~~~bash
docker diff df-lab
~~~

Tìm đường dẫn /tmp/sample.bin trong kết quả. File này thuộc writable layer của container lab.

### Bước 6: dọn tài nguyên lab có kiểm soát

~~~bash
docker rm -f df-lab
docker volume rm df-lab-data
~~~

Chỉ xóa tài nguyên do bài thực hành tạo. Sau đó chạy lại:

~~~bash
docker system df
~~~

So sánh số liệu trước và sau. Có thể một số layer hoặc cache vẫn còn do được dùng chung hoặc được giữ bởi builder.

## 17. Checklist trước khi thu hồi dung lượng

Trước khi chạy bất kỳ lệnh prune hoặc remove nào, hãy xác nhận:

- Đang kết nối đúng Docker context và daemon.
- Đã lưu báo cáo docker system df và docker system df -v.
- Đã đối chiếu dung lượng Docker với filesystem host.
- Đã phân biệt SIZE, SHARED SIZE và UNIQUE SIZE của image.
- Đã kiểm tra container writable layer và dữ liệu cần giữ.
- Đã xác định owner và mục đích của từng volume.
- Volume quan trọng có backup và đã kiểm tra khả năng restore.
- Bind mount và storage backend ngoài Docker đã được đo riêng.
- Đã xác định builder và cache record trước khi prune.
- Đã kiểm tra image cũ có cần cho rollback hay không.
- Phạm vi lệnh prune đã được hiểu rõ.
- Không xóa volume chỉ vì LINKS bằng 0.
- Không xóa writable layer trước khi xác minh dữ liệu.
- Đã ghi nhận dung lượng sau khi thu hồi để xác nhận kết quả.

## 18. Kết luận

docker system df cung cấp snapshot về dung lượng Docker daemon quản lý cho images, containers, local volumes và build cache. docker system df -v giúp đi sâu đến từng image, writable layer, volume và cache record. Khi đọc image, cần phân biệt SIZE, SHARED SIZE và UNIQUE SIZE vì nhiều image có thể dùng chung layer. Với container, SIZE chủ yếu phản ánh writable layer; dữ liệu trong volume hoặc bind mount có vòng đời và cách thống kê riêng.

RECLAIMABLE là ước lượng dựa trên khả năng xóa đối tượng và quan hệ tham chiếu. Nó không chứng minh dữ liệu vô giá trị hoặc có thể xóa an toàn. Volume không còn container liên kết vẫn có thể chứa dữ liệu cần giữ; image không được container tham chiếu có thể vẫn cần cho rollback; build cache cũ có thể giúp tiết kiệm thời gian ở lần build tiếp theo.

Hãy kết hợp báo cáo Docker với docker ps -s, docker diff, docker volume inspect, công cụ xem cache và df/du của host. Xác định đúng daemon, owner, retention và backup trước khi prune. Theo dõi xu hướng dung lượng, tách image khỏi dữ liệu nghiệp vụ và đặt chính sách cache/log rõ ràng sẽ giúp môi trường container ổn định mà không làm mất dữ liệu cần thiết.
