# Container hóa là gì và vấn đề Docker giải quyết

Khi phát triển một ứng dụng, việc chương trình chạy được trên máy lập trình viên mới chỉ là bước đầu. Ứng dụng còn phải chạy ổn định trên máy kiểm thử, máy chủ triển khai và môi trường sản xuất, nơi phiên bản thư viện, cấu hình hệ điều hành, cổng mạng và quyền truy cập có thể khác nhau. **Container hóa (containerization)** là cách đóng gói ứng dụng cùng các thành phần cần thiết để thực thi trong một môi trường có thể tạo lại tương đối nhất quán. **Docker** cung cấp công cụ để xây dựng, phân phối, chạy và quản lý những môi trường đó.

Bài học này đặt nền tảng cho module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`: từ lý do cần container hóa đến mối quan hệ giữa Docker Engine, image, container, mạng, volume, Dockerfile, BuildKit và Compose. Các phần chuyên sâu về tối ưu bản dựng, giới hạn tài nguyên, bảo mật chuỗi cung ứng và xử lý sự cố sẽ dựa trên những khái niệm này.

## 1. Bài toán trước khi có container hóa

Giả sử một nhóm phát triển dịch vụ API xử lý đơn hàng. Trên máy lập trình viên, API cần một phiên bản runtime cụ thể, một số thư viện hệ thống và biến môi trường. Khi đưa lên máy kiểm thử, ứng dụng lỗi vì máy đó dùng phiên bản thư viện khác; khi đưa lên máy chủ sản xuất, ứng dụng lại xung đột cổng hoặc thiếu gói phụ thuộc.

Các vấn đề thường gặp gồm:

| Vấn đề | Hệ quả khi triển khai theo cách thủ công | Container hóa hỗ trợ ra sao |
| --- | --- | --- |
| Khác biệt môi trường | Chạy được ở máy này nhưng lỗi ở máy khác | Đóng gói runtime và phụ thuộc vào image có thể phân phối |
| Cài đặt phụ thuộc trực tiếp lên máy chủ | Các ứng dụng dễ xung đột phiên bản thư viện hoặc cấu hình | Mỗi container có không gian tệp và môi trường tiến trình riêng |
| Triển khai khó lặp lại | Quy trình phụ thuộc thao tác và ghi chú của từng người | Mô tả bản dựng bằng Dockerfile, cấu hình chạy bằng lệnh hoặc Compose |
| Phân phối ứng dụng phức tạp | Phải sao chép mã nguồn, cài runtime và cấu hình lại | Chuyển giao image qua registry rồi tạo container từ image đó |
| Khó kiểm soát tài nguyên | Một tiến trình có thể dùng quá nhiều CPU hoặc bộ nhớ | Đặt giới hạn CPU, bộ nhớ cho container thông qua cơ chế của hệ điều hành |
| Thu hồi và thay phiên bản rắc rối | Dễ để lại phụ thuộc hoặc cấu hình cũ trên máy | Tạo container mới từ image phiên bản khác, quản lý vòng đời rõ ràng |

Docker giúp **giảm sự khác biệt giữa các môi trường**, nhưng không tự bảo đảm mọi môi trường giống hệt nhau. Kernel, kiến trúc CPU, biến môi trường, quyền, kết nối mạng, dữ liệu và dịch vụ bên ngoài vẫn có thể khiến cùng một image hoạt động khác nhau.

## 2. Container thực chất là gì?

Một **container** là tập hợp một hoặc nhiều tiến trình đang chạy với môi trường được cô lập và giới hạn tài nguyên theo cấu hình. Trong trường hợp container Linux, các tiến trình **dùng chung kernel Linux** của môi trường chủ thay vì khởi động một kernel riêng cho mỗi container.

Các cơ chế nền tảng thường được sử dụng là:

- **Namespaces:** tạo góc nhìn riêng đối với tài nguyên như tiến trình (PID), mạng, điểm gắn hệ thống tệp (mount) và tên máy (UTS). Nhờ đó, tiến trình trong container chỉ nhìn thấy những tài nguyên được cung cấp trong không gian tương ứng.
- **Control groups (cgroups):** theo dõi và giới hạn việc sử dụng tài nguyên như CPU và bộ nhớ. Đây là cơ sở để đặt hạn mức cho container khi chạy.
- **Hệ thống tệp phân lớp:** nhiều image sử dụng các lớp chỉ đọc được ghép lại; mỗi container có thể nhận thêm một lớp ghi riêng. Cách triển khai cụ thể phụ thuộc storage driver/snapshotter.
- **Cơ chế quyền và bảo vệ của kernel:** capabilities, seccomp, AppArmor/SELinux (tùy hệ thống) giúp giảm đặc quyền và thu hẹp hành vi được phép.

Vì container là tiến trình được cô lập, nó thường khởi động nhanh và dùng ít tài nguyên hơn một máy ảo phải khởi chạy cả hệ điều hành khách. Tuy nhiên, **cô lập không đồng nghĩa với an toàn tuyệt đối**: lỗ hổng kernel, cấu hình quá nhiều đặc quyền hoặc việc gắn Docker socket vào container có thể làm suy yếu ranh giới bảo vệ.

Trên Windows và macOS, khi chạy **Linux container** bằng Docker Desktop, một máy ảo Linux thường cung cấp kernel cần thiết. Nói “container dùng chung kernel” là nói về kernel của môi trường chạy container; không nhất thiết là kernel của hệ điều hành máy tính đang sử dụng.

### Image và container khác nhau thế nào?

**Image** là gói mẫu, thường bất biến theo digest, gồm các lớp hệ thống tệp và metadata như lệnh khởi động mặc định. **Container** là một thực thể được tạo từ image, có trạng thái chạy/dừng, cấu hình mạng, điểm gắn dữ liệu và lớp ghi riêng.

Một image có thể tạo nhiều container độc lập. Thay đổi tệp trong lớp ghi của container thứ nhất không làm sửa image và không tự xuất hiện trong container thứ hai. Nếu dữ liệu cần tồn tại qua việc xóa container, cần lưu ra **volume** hoặc cơ chế lưu trữ ngoài phù hợp.

```mermaid
flowchart LR
    A["Mã nguồn + Dockerfile"] -->|docker build| B["Docker image"]
    B -->|docker push| R["Registry"]
    R -->|docker pull| B
    B -->|docker run| C1["Container A"]
    B -->|docker run| C2["Container B"]
    C1 --> V["Volume dữ liệu (nếu gắn)"]
```

Sơ đồ mô tả vòng đời phổ biến: tạo image, tùy chọn đẩy image lên registry để phân phối, sau đó tạo một hoặc nhiều container từ image. Dữ liệu lưu trong volume có vòng đời riêng với container.

## 3. Docker cung cấp những thành phần nào?

Docker là một hệ công cụ thực hiện quy trình container hóa, không phải tên gọi chung của mọi công nghệ container. Docker sử dụng các chuẩn và thành phần của hệ sinh thái container, trong đó có các đặc tả **OCI (Open Container Initiative)** cho image và runtime.

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Docker CLI** | Giao diện dòng lệnh gửi yêu cầu quản lý image và container | `docker build`, `docker run`, `docker ps` |
| **Docker Engine** | Nền tảng chạy và quản lý container; Docker daemon (`dockerd`) nhận yêu cầu qua API và phối hợp các thành phần runtime | Engine tạo, khởi động, dừng container |
| **Dockerfile** | Tập chỉ dẫn để xây dựng image | `FROM`, `COPY`, `RUN`, `CMD` |
| **BuildKit** | Backend bản dựng hỗ trợ cache, build nhiều giai đoạn, build song song và mount bí mật khi build | `docker build` với BuildKit/buildx |
| **Image** | Gói ứng dụng và môi trường thực thi | `nginx:alpine`, `mini-web:1.0` |
| **Container** | Thực thể chạy hoặc đã dừng, được tạo từ image | Container `mini-web` |
| **Registry** | Dịch vụ lưu trữ và phân phối image | Docker Hub hoặc registry nội bộ |
| **Network** | Kết nối container với nhau, với host và mạng bên ngoài theo cấu hình | Bridge network do Docker quản lý |
| **Volume** | Lưu dữ liệu tách khỏi lớp ghi tạm của container | Volume chứa dữ liệu database |
| **Docker Compose** | Khai báo và vận hành ứng dụng gồm nhiều service/container trong một file cấu hình | `docker compose up` |

Khi nhập `docker run`, Docker CLI chuyển yêu cầu đến Engine. Engine đảm nhiệm việc lấy image nếu cần, chuẩn bị hệ thống tệp, thiết lập mạng và tài nguyên rồi khởi chạy tiến trình của container. Trong các cài đặt Docker Engine hiện đại, daemon phối hợp với `containerd` và runtime cấp thấp để thực hiện những công việc này.

**Phân biệt ba thao tác:** `docker build` tạo image; `docker run` tạo **và khởi động** container mới; `docker start` khởi động lại container đã tồn tại. Image không phải một tiến trình và không tự chạy khi chỉ được tải về.

## 4. Container và máy ảo (VM)

Máy ảo và container đều giúp tách biệt môi trường chạy ứng dụng nhưng nằm ở các tầng khác nhau.

| Tiêu chí | Container Linux | Máy ảo truyền thống |
| --- | --- | --- |
| Đơn vị thực thi | Các tiến trình dùng chung kernel của môi trường chủ | Máy có kernel và hệ điều hành khách riêng |
| Thành phần được đóng gói | Ứng dụng, thư viện, runtime và cấu hình cần thiết | Hệ điều hành khách cùng ứng dụng |
| Tài nguyên và khởi động | Thường nhẹ, khởi động nhanh | Thường tốn tài nguyên và thời gian khởi động hơn |
| Cô lập | Dựa vào kernel và cấu hình bảo mật container | Có ranh giới ảo hóa qua hypervisor |
| Khả năng chạy khác hệ điều hành | Phụ thuộc kernel tương thích; Linux container cần kernel Linux | VM có thể chạy hệ điều hành khách khác hệ điều hành chủ nếu nền tảng hỗ trợ |
| Ứng dụng thường gặp | Đóng gói dịch vụ, CI/CD, môi trường phát triển và triển khai | Cô lập hệ điều hành, hạ tầng nhiều tenant, yêu cầu kernel riêng |

Không cần chọn một trong hai: doanh nghiệp thường chạy nhiều container **bên trong VM** trên máy chủ hoặc nền tảng đám mây. VM cung cấp tầng hạ tầng; Docker hỗ trợ quản lý các tiến trình ứng dụng bên trong.

## 5. Thực hành: chạy ứng dụng có sẵn bằng Docker

Điều kiện: đã cài Docker Engine hoặc Docker Desktop, Docker daemon đang chạy và tài khoản có quyền sử dụng Docker. Các lệnh dưới đây chạy trong terminal; trình duyệt mở trên máy host. Kiểm tra trước:

```bash
docker version
docker info
```

Lệnh `docker version` hiển thị thông tin client và server khi CLI kết nối được Engine; `docker info` cho biết môi trường Docker hiện tại.

### Bước 1: tải image và tạo container web

```bash
docker pull nginx:alpine
docker image ls
docker run -d --name demo-web -p 127.0.0.1:8080:80 nginx:alpine
docker ps
docker logs demo-web
```

Truy cập `http://localhost:8080` để xem trang mặc định của Nginx. Ý nghĩa các tham số:

- `nginx:alpine` là tên image và tag được yêu cầu tải/chạy; tag có thể thay đổi theo thời gian.
- `-d` chạy container ở chế độ nền, `--name` đặt tên dễ nhận diện.
- `-p 127.0.0.1:8080:80` ánh xạ cổng `8080` trên **loopback của host** đến cổng `80` trong container; cách này giới hạn truy cập từ chính host ở cấu hình thông thường.
- `docker ps` liệt kê container đang chạy, còn `docker logs` đọc log mà tiến trình xuất ra stdout/stderr.

Kiểm tra thêm tiến trình và lớp thông tin khi cần:

```bash
docker exec demo-web ps
docker inspect demo-web
docker stats --no-stream demo-web
```

`docker exec` chạy một tiến trình bổ sung bên trong container đang chạy; `inspect` trả metadata cấu hình và trạng thái; `stats` xem mức sử dụng tài nguyên. Dừng và xóa container thử nghiệm:

```bash
docker stop demo-web
docker rm demo-web
```

**Quan sát quan trọng:** xóa container không tự xóa image `nginx:alpine` đã tải. Image còn đó để bạn tạo container khác.

## 6. Thực hành: tự đóng gói một trang web

Tạo một thư mục dự án và đặt hai file sau trong cùng thư mục.

`index.html`:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Docker đầu tiên</title>
  </head>
  <body>
    <h1>Xin chào từ container!</h1>
    <p>Nội dung này được đóng gói trong Docker image.</p>
  </body>
</html>
```

`Dockerfile` (không có đuôi file):

```dockerfile
FROM nginx:alpine
COPY index.html /usr/share/nginx/html/index.html
EXPOSE 80
```

Ở đây, `FROM` chọn image nền, `COPY` đưa trang HTML vào hệ thống tệp của image, và `EXPOSE 80` **ghi nhận** cổng mà ứng dụng dự kiến lắng nghe. `EXPOSE` không tự công bố cổng ra host; phải khai báo `-p` khi chạy hoặc cấu hình tương đương.

Trong terminal, chuyển đến thư mục chứa hai file rồi thực hiện:

```bash
docker build -t mini-web:1.0 .
docker run -d --name mini-web -p 127.0.0.1:8080:80 mini-web:1.0
docker ps
```

Mở `http://localhost:8080`: trình duyệt nhận trang HTML từ Nginx trong container. Nếu bạn thay nội dung `index.html`, container đang chạy **không tự cập nhật** theo mã nguồn đã sửa; hãy build image mới và tạo lại container:

```bash
docker rm -f mini-web
docker build -t mini-web:1.1 .
docker run -d --name mini-web -p 127.0.0.1:8080:80 mini-web:1.1
```

Cuối cùng dọn dẹp container:

```bash
docker rm -f mini-web
```

Đây là chu trình nhỏ nhất của một bản phát hành bằng Docker: **mã nguồn → Dockerfile → image → container**. Trong quy trình thực tế, CI có thể xây image một lần, kiểm thử và đẩy lên registry; môi trường triển khai kéo đúng phiên bản hoặc digest đã được duyệt để chạy.

Với dự án lớn, nên thêm `.dockerignore` để loại bỏ các tệp không cần thiết khỏi build context, ví dụ `.git`, log và thư mục phụ thuộc cục bộ. Điều này giúp giảm dữ liệu chuyển vào build, giảm rủi ro đưa nhầm tệp nhạy cảm vào quá trình build. Tránh sao chép cả thư mục dự án vào image khi chỉ cần một số file cụ thể.

## 7. Vì sao dữ liệu, mạng và cấu hình phải tách khỏi image?

Container thuận tiện vì có thể xóa và tạo lại. Chính đặc tính này đòi hỏi tách **dữ liệu cần lưu lâu dài** khỏi lớp ghi của container.

Ví dụ thử nghiệm với Docker volume, chạy lần lượt:

```bash
docker volume create demo-data
docker run --rm --mount type=volume,src=demo-data,dst=/data alpine sh -c "echo hello > /data/message.txt"
docker run --rm --mount type=volume,src=demo-data,dst=/data alpine cat /data/message.txt
docker volume rm demo-data
```

Hai container `alpine` được tạo rồi xóa tự động bởi `--rm`. Container thứ hai vẫn đọc được dòng `hello` vì volume `demo-data` tồn tại độc lập. Chỉ xóa volume khi không còn cần dữ liệu trong đó.

Ngoài dữ liệu, ứng dụng thường cần kết nối database, cache hoặc các API khác:

- **Network:** trong một Docker network do người dùng tạo hoặc do Compose quản lý, các container có thể trao đổi qua tên service/container phù hợp. Việc mở cổng ra host chỉ cần thiết khi muốn host hoặc hệ thống ngoài truy cập.
- **Cấu hình:** truyền cấu hình qua biến môi trường, file cấu hình hoặc cơ chế quản lý cấu hình phù hợp. Không nên đưa mật khẩu, API token vào Dockerfile hay commit chúng vào image.
- **Compose:** có thể khai báo image/build, cổng, network, volume và các service trong một file YAML rồi dùng `docker compose up` để tạo môi trường ứng dụng nhiều thành phần. Compose là công cụ khai báo và quản lý ứng dụng container, không thay thế một hệ điều phối cụm như Kubernetes.

Ví dụ `compose.yaml` cho trang web vừa xây:

```yaml
services:
  web:
    build: .
    ports:
      - "127.0.0.1:8080:80"
```

Trong thư mục dự án, `docker compose up --build -d` dựng image và khởi chạy service, còn `docker compose down` dừng và xóa tài nguyên Compose tạo cho ứng dụng (không mặc định xóa named volume). Ví dụ này giả định cổng `8080` đang rảnh và container `mini-web` ở phần trước đã được xóa.

## 8. Docker giải quyết đến đâu và chưa giải quyết điều gì?

Docker mang lại một đơn vị phân phối ứng dụng dễ lặp lại và quản lý, nhưng cần hiểu rõ giới hạn:

| Docker hỗ trợ tốt | Vẫn cần thiết kế/vận hành thêm |
| --- | --- |
| Đóng gói ứng dụng và các phụ thuộc user-space | Tương thích kernel, kiến trúc CPU và dịch vụ bên ngoài |
| Tạo lại môi trường chạy từ image đã chỉ định | Quản lý cấu hình khác nhau giữa dev, test, production |
| Tách các tiến trình và không gian tệp của container | Sao lưu, phục hồi dữ liệu và thiết kế lưu trữ bền vững |
| Phân phối image qua registry | Kiểm soát nguồn gốc image, lỗ hổng, chữ ký và quyền truy cập registry |
| Đặt giới hạn tài nguyên cơ bản | Dung lượng thực tế, quan sát hệ thống và xử lý khi vượt hạn mức |
| Chạy một hoặc nhiều container trên Docker Engine | Điều phối nhiều máy chủ, tự phục hồi theo yêu cầu và quản lý tải ở cấp cụm |

Đặc biệt, **image chạy được không có nghĩa là an toàn**. Trong môi trường thực tế, cần ưu tiên image từ nguồn tin cậy, cập nhật bản vá, dùng tag/digest xác định khi triển khai, quét lỗ hổng, tạo SBOM khi cần, hạn chế quyền của tiến trình và tránh chạy container ở chế độ `--privileged`. Không gắn `/var/run/docker.sock` vào container nếu không có thiết kế quyền và rủi ro rõ ràng. Dùng cơ chế secret chuyên dụng khi build hoặc triển khai thay vì đưa thông tin nhạy cảm vào image layer.

Docker cũng không bảo đảm một dịch vụ khỏe mạnh chỉ vì container có trạng thái `running`: tiến trình có thể còn sống trong khi ứng dụng không trả lời yêu cầu. Vì vậy, hệ thống thực tế cần health check, log, metric, giới hạn tài nguyên và phương án khởi động lại hoặc thay thế container khi gặp lỗi.

## 9. Cách lựa chọn Docker trong một bài toán thực tế

Docker đặc biệt hữu ích khi ứng dụng có nhiều phụ thuộc, cần triển khai qua nhiều môi trường, có CI/CD, cần tách các dịch vụ hoặc phải đưa cùng một gói ứng dụng đến nhiều máy chủ. Nó cũng giúp tạo môi trường thực hành nhất quán cho nhóm phát triển.

Với một script chạy một lần, không có phụ thuộc phức tạp và không cần phân phối, container có thể tạo thêm chi phí vận hành không cần thiết. Với workload cần kernel tùy biến, ranh giới cách ly mạnh hoặc quyền truy cập thiết bị đặc thù, cần đánh giá cả VM, bare metal và các lớp cách ly bổ sung.

Trước khi chọn cách triển khai, hãy trả lời: **ứng dụng chạy bằng tiến trình nào, dùng image nào, phụ thuộc dữ liệu ở đâu, cần mở cổng nào, cần quyền gì, có thể xóa và tạo lại container an toàn hay không?** Đây cũng là các câu hỏi quan trọng khi xử lý lỗi container trong vận hành.

## 10. Tự kiểm tra kiến thức

1. Vì sao đóng gói ứng dụng vào Docker image giúp giảm lỗi “chạy trên máy tôi” nhưng không loại bỏ hoàn toàn khác biệt môi trường?
2. Một image tạo ra ba container. Nếu container thứ nhất ghi file vào lớp ghi của nó, hai container còn lại có đọc được file đó mặc định không? Vì sao?
3. Lệnh `docker build`, `docker run` và `docker start` khác nhau ở điểm nào?
4. Tại sao `EXPOSE 80` trong Dockerfile chưa đủ để mở trang web bằng `localhost:8080`?
5. Nếu xóa và tạo lại container database, cần thiết kế dữ liệu như thế nào để không mất bản ghi?
6. Container Linux và VM khác nhau về kernel và ranh giới cô lập ra sao?
7. Những biện pháp nào cần bổ sung trước khi đưa image từ máy phát triển lên production?

**Điểm cần ghi nhớ:** Docker chuẩn hóa cách đóng gói và vận hành tiến trình ứng dụng bằng image và container. Để triển khai đáng tin cậy, phải kết hợp cơ chế build, mạng, lưu trữ, cấu hình, giới hạn tài nguyên, kiểm thử và bảo mật phù hợp với môi trường đích.
