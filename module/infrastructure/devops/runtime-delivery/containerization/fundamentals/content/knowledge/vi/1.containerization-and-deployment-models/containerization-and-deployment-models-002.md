# Container là tiến trình được cô lập với môi trường thực thi riêng

Trong chương **Nền tảng container hóa và lựa chọn mô hình triển khai**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` giúp người học hiểu cách đóng gói và cô lập ứng dụng bằng container. Một container có thể được xem là một tiến trình (hoặc một nhóm tiến trình liên quan) đang chạy trên hệ điều hành máy chủ, nhưng được cung cấp một góc nhìn riêng về hệ thống tệp, mạng, tiến trình và các tài nguyên được phép sử dụng.

Điểm cốt lõi là container không phải một máy tính hoàn chỉnh. Container sử dụng kernel của hệ điều hành máy chủ và dựa vào các cơ chế cô lập, giới hạn tài nguyên của kernel để tạo môi trường thực thi riêng. Vì vậy, khi chạy một container, hệ điều hành không cần khởi động thêm một kernel như khi chạy máy ảo; thay vào đó, runtime tạo tiến trình với các thiết lập cô lập phù hợp.

Sau bài học này, người học có thể giải thích container là gì, phân biệt image với container đang chạy, mô tả vai trò của namespaces, cgroups và runtime, đọc được vòng đời cơ bản của container, đồng thời nhận biết các giới hạn quan trọng khi so sánh container với máy ảo.

## 1. Container thực chất là gì?

Một tiến trình thông thường chạy trên máy chủ có thể nhìn thấy nhiều thông tin của hệ thống: cây tiến trình, giao diện mạng, tên máy, hệ thống tệp và tài nguyên mà người dùng của tiến trình được phép truy cập. Khi chạy ứng dụng trong container, runtime yêu cầu kernel tạo tiến trình với một tập không gian tên và chính sách tài nguyên riêng. Nhờ đó, ứng dụng có cảm giác đang hoạt động trong một môi trường độc lập.

Ví dụ, hai container có thể cùng chạy một tiến trình web server. Mỗi container có thể nhìn thấy một hostname khác nhau, có địa chỉ mạng riêng trong mạng container, có cây tiến trình riêng và có hệ thống tệp gốc riêng. Tuy nhiên, cả hai vẫn dùng chung kernel Linux của máy chủ. Kernel tiếp tục lập lịch CPU, quản lý bộ nhớ, xử lý lời gọi hệ thống và thực hiện các thao tác I/O cho những tiến trình đó.

Do đó, có thể mô tả container qua ba thành phần phối hợp:

- **Tiến trình ứng dụng:** chương trình thực sự được thực thi, chẳng hạn web server, worker xử lý hàng đợi hoặc tiến trình chạy API.
- **Môi trường thực thi:** hệ thống tệp, biến môi trường, cấu hình mạng, thư mục làm việc, người dùng và các thiết lập mà tiến trình nhìn thấy.
- **Cơ chế cô lập và giới hạn:** namespaces tạo các góc nhìn hệ thống riêng; cgroups kiểm soát mức sử dụng tài nguyên; các cơ chế bảo mật của kernel giới hạn những hành động tiến trình được phép thực hiện.

Container thường được quản lý như một đơn vị triển khai, nhưng về mặt thực thi, nó gắn với tiến trình khởi chạy bên trong. Nếu tiến trình chính kết thúc, container thường chuyển sang trạng thái đã dừng, ngay cả khi hệ thống tệp của container vẫn còn để kiểm tra hoặc khởi động lại.

## 2. Phân biệt image, container và runtime

Ba khái niệm này liên quan chặt chẽ nhưng có vai trò khác nhau.

| Thành phần | Vai trò | Đặc điểm |
| --- | --- | --- |
| Image | Bản mẫu dùng để tạo container | Được đóng gói thành các lớp; thường bất biến trong quá trình chạy |
| Container | Một phiên bản thực thi được tạo từ image | Có cấu hình riêng, tiến trình riêng và lớp ghi có thể thay đổi |
| Container runtime | Tạo và quản lý môi trường thực thi | Thiết lập namespaces, cgroups, mount và khởi chạy tiến trình |

Image chứa những gì ứng dụng cần để chạy, ví dụ mã ứng dụng, thư viện, runtime ngôn ngữ, công cụ hệ thống và metadata mặc định. Image thường được tạo từ nhiều lớp. Khi tạo container từ image, hệ thống kết hợp các lớp chỉ đọc với một lớp ghi của container. Các thay đổi trong lúc chạy thường đi vào lớp ghi này, không làm thay đổi image gốc.

Một image có thể được dùng để tạo nhiều container. Chẳng hạn, cùng image `web-api:1.0` có thể tạo ba container chạy ba bản sao của API. Mỗi container có cấu hình, địa chỉ mạng và trạng thái tiến trình riêng, trong khi cùng tham chiếu đến nội dung image ban đầu.

Runtime là thành phần chuyển cấu hình container thành tiến trình có thể chạy được. Trong một triển khai Docker Engine phổ biến, Docker CLI gửi yêu cầu đến Docker Engine; các thành phần quản lý như `containerd` điều phối vòng đời; runtime mức thấp như `runc` cấu hình môi trường theo chuẩn OCI và yêu cầu kernel khởi chạy tiến trình. Các nền tảng khác có thể dùng thành phần khác nhau, nhưng nguyên tắc chung vẫn là có một lớp quản lý và một runtime thực hiện việc tạo môi trường cô lập.

```mermaid
flowchart TD
    A[Người vận hành hoặc hệ thống triển khai] --> B[Container engine / API]
    B --> C[Runtime quản lý vòng đời]
    C --> D[OCI runtime]
    D --> E[Kernel hệ điều hành máy chủ]
    E --> F[Tiến trình trong container]
    G[Image và cấu hình] --> C
    H[Namespaces, cgroups, mounts] --> D
```

Chuẩn OCI (Open Container Initiative) định nghĩa các đặc tả quan trọng cho image, runtime và cách phân phối image. Nhờ các chuẩn này, image và cấu hình container có thể được sử dụng bởi nhiều công cụ tương thích mà không phụ thuộc hoàn toàn vào một sản phẩm cụ thể.

## 3. Namespaces tạo góc nhìn hệ thống riêng

Namespaces là một nhóm cơ chế của Linux cho phép các tiến trình thuộc những namespace khác nhau nhìn thấy các tài nguyên hệ thống theo những phạm vi khác nhau. Runtime kết hợp một hoặc nhiều namespace khi tạo container. Namespaces cung cấp khả năng cô lập góc nhìn; chúng không tự đặt hạn mức CPU hay bộ nhớ.

Các loại namespace thường gặp gồm:

| Namespace | Phạm vi được cô lập | Ví dụ tác dụng trong container |
| --- | --- | --- |
| PID | Mã định danh và cây tiến trình | Tiến trình trong container có thể thấy PID 1 của riêng mình và không nhìn thấy toàn bộ cây tiến trình của máy chủ |
| Network | Thiết bị, địa chỉ IP, bảng định tuyến, cổng và một số cấu hình mạng | Mỗi container có thể có giao diện mạng và địa chỉ IP riêng |
| Mount | Các điểm gắn kết hệ thống tệp | Container có thể có một hệ thống tệp gốc riêng và chỉ thấy các mount được cung cấp |
| UTS | Hostname và domain name | Mỗi container có thể có hostname riêng |
| IPC | Một số cơ chế giao tiếp liên tiến trình | Phạm vi tài nguyên IPC được tách biệt theo cấu hình |
| User | Ánh xạ UID/GID giữa container và máy chủ | Người dùng có quyền root trong user namespace có thể được ánh xạ thành một UID không đặc quyền trên máy chủ |
| Cgroup | Góc nhìn về cây cgroup | Có thể giới hạn phần cây cgroup mà tiến trình nhìn thấy; việc đặt hạn mức tài nguyên do cgroups thực hiện |

Ví dụ, nếu hai container dùng PID namespace riêng, tiến trình chính của mỗi container có thể có PID 1 trong góc nhìn của container đó. PID 1 bên trong container không nhất thiết là PID 1 của máy chủ. Tương tự, network namespace cho phép mỗi container có cấu hình mạng riêng, nhưng để giao tiếp với máy chủ hoặc Internet, hệ thống vẫn cần cấu hình kết nối như bridge, veth, route, DNS và quy tắc lọc gói phù hợp.

Namespaces không biến container thành một kernel độc lập. Các tiến trình vẫn gọi vào kernel máy chủ. Vì thế, việc cô lập phụ thuộc vào cách kernel triển khai namespace và các chính sách bảo mật đi kèm.

## 4. Cgroups kiểm soát tài nguyên

Nếu namespaces quy định tiến trình nhìn thấy phần nào của hệ thống, thì **control groups (cgroups)** cho phép kernel theo dõi và áp dụng giới hạn tài nguyên cho một nhóm tiến trình. Runtime hoặc container engine có thể cấu hình cgroup cho container khi khởi chạy.

Các nhóm tài nguyên thường được kiểm soát gồm:

- **CPU:** giới hạn tỷ lệ CPU hoặc thời gian CPU mà nhóm tiến trình được sử dụng. Khi có nhiều container cạnh tranh CPU, kernel phân phối thời gian xử lý theo cấu hình và mức ưu tiên.
- **Memory:** đặt giới hạn bộ nhớ. Nếu nhóm tiến trình vượt giới hạn, kernel có thể từ chối cấp phát hoặc kích hoạt cơ chế xử lý thiếu bộ nhớ, có thể bao gồm việc kết thúc một tiến trình.
- **PIDs:** giới hạn số tiến trình hoặc luồng được tạo trong nhóm, giúp giảm nguy cơ một container tạo quá nhiều tiến trình.
- **Block I/O:** điều tiết hoặc theo dõi hoạt động đọc ghi trên thiết bị khối, tùy khả năng của kernel và cấu hình hệ thống.

Ví dụ với Docker, lệnh sau chạy một container web với giới hạn bộ nhớ và CPU:

```bash
docker run -d \
  --name web-limited \
  --memory=256m \
  --cpus=0.5 \
  -p 8080:80 \
  nginx:alpine
```

Trong ví dụ này, `--memory=256m` đặt giới hạn bộ nhớ 256 MiB cho container và `--cpus=0.5` giới hạn mức CPU tương đương nửa CPU theo cách Docker biểu diễn. Đây là cấu hình hạn mức của container; ứng dụng vẫn phải được thiết kế để xử lý tải, lỗi cấp phát và thời gian phản hồi phù hợp.

Cgroups không thay thế namespaces. Một container có thể có PID namespace riêng nhưng vẫn cần cgroups để hạn chế số tiến trình và lượng CPU hoặc bộ nhớ mà chúng tiêu thụ. Ngược lại, chỉ đặt cgroups không tạo ra hệ thống tệp hay mạng riêng.

## 5. Hệ thống tệp và các lớp image

Container cần một hệ thống tệp để ứng dụng đọc chương trình, thư viện, cấu hình và dữ liệu. Khi chạy từ image, container thường nhận một root filesystem được ghép từ các lớp image chỉ đọc cùng một lớp ghi riêng.

Mô hình lớp giúp tái sử dụng nội dung. Nếu nhiều image dùng chung một lớp nền, engine có thể lưu trữ và chia sẻ lớp đó thay vì tải hoặc lưu nhiều bản sao độc lập. Khi xây dựng image, mỗi chỉ thị tạo lớp có thể ảnh hưởng đến khả năng tận dụng cache; sắp xếp các bước cài đặt và sao chép hợp lý giúp giảm thời gian build và dung lượng truyền tải.

Lớp ghi của container phù hợp với thay đổi tạm thời trong vòng đời thực thi. Dữ liệu cần tồn tại sau khi container bị xóa nên được lưu ở volume hoặc bind mount. Ví dụ:

```bash
docker volume create app-data

docker run -d \
  --name app \
  -v app-data:/var/lib/app \
  my-app:1.0
```

Volume `app-data` được gắn vào `/var/lib/app` bên trong container. Khi container bị xóa, volume vẫn có thể tồn tại và được gắn vào container khác. Với bind mount, một đường dẫn cụ thể trên máy chủ được gắn vào container; cách này hữu ích trong phát triển nhưng cần quản lý quyền truy cập và sự khác biệt đường dẫn giữa các môi trường.

Không nên lưu dữ liệu quan trọng chỉ trong lớp ghi tạm thời của container. Khi container được tạo lại từ image, lớp ghi cũ không tự động trở thành một phần của container mới. Việc tách dữ liệu khỏi vòng đời container giúp nâng cấp, thay thế và mở rộng số bản sao ứng dụng dễ kiểm soát hơn.

## 6. Mạng container và khả năng giao tiếp

Network namespace cho phép container có cấu hình mạng riêng. Trong một cấu hình Linux thường gặp, runtime tạo cặp thiết bị ảo `veth`: một đầu nằm trong network namespace của container, đầu còn lại kết nối vào bridge trên máy chủ. Bridge chuyển tiếp lưu lượng giữa các container hoặc tới mạng bên ngoài theo cấu hình định tuyến và lọc gói.

Lệnh `-p 8080:80` trong ví dụ Docker ánh xạ cổng 8080 trên máy chủ tới cổng 80 của container. Người dùng truy cập cổng máy chủ, còn ứng dụng bên trong tiếp tục lắng nghe trên cổng 80 trong network namespace của container. Việc công bố cổng cần được cân nhắc vì nó có thể làm dịch vụ tiếp cận được từ những vùng mạng mà người vận hành không dự định.

Các container trong cùng một mạng do engine quản lý thường có thể giao tiếp qua tên dịch vụ hoặc tên container nếu mạng hỗ trợ phân giải tên. Khi triển khai nhiều thành phần, chẳng hạn API và cơ sở dữ liệu, nên xác định rõ mạng nào cho phép chúng giao tiếp, cổng nào cần công bố ra ngoài và thành phần nào chỉ nên truy cập nội bộ.

## 7. Vòng đời của một container

Container có vòng đời gắn với cấu hình được tạo từ image và trạng thái tiến trình bên trong. Các lệnh quản lý phổ biến của Docker minh họa những bước cơ bản:

```bash
# Tạo và chạy container từ image
docker run -d --name demo-web -p 8080:80 nginx:alpine

# Liệt kê container đang chạy
docker ps

# Xem cấu hình và trạng thái chi tiết
docker inspect demo-web

# Xem đầu ra của tiến trình
docker logs demo-web

# Mở một tiến trình shell bổ sung trong container
docker exec -it demo-web sh

# Yêu cầu tiến trình chính dừng lại
docker stop demo-web

# Xóa container đã dừng
docker rm demo-web
```

`docker run` thường bao gồm việc tạo đối tượng container từ image và khởi chạy nó. `docker ps` hiển thị các container đang chạy; thêm `-a` để xem cả container đã dừng. `docker inspect` cung cấp thông tin về cấu hình, mount, mạng và trạng thái. `docker logs` đọc đầu ra được runtime thu thập từ tiến trình. `docker exec` tạo một tiến trình mới trong môi trường container đang chạy, không thay thế tiến trình chính.

Khi thực hiện `docker stop`, engine gửi tín hiệu dừng tới tiến trình chính và chờ trong một khoảng thời gian trước khi có thể buộc kết thúc. Vì vậy, ứng dụng cần xử lý tín hiệu kết thúc đúng cách, đóng kết nối và giải phóng tài nguyên. Trong container, tiến trình chính thường được nhìn thấy là PID 1. PID 1 có một số hành vi đặc biệt trong Linux, bao gồm vai trò nhận và chuyển tiếp tín hiệu, thu hồi tiến trình con đã kết thúc. Nếu chương trình khởi chạy không xử lý tín hiệu hoặc không thu hồi tiến trình con phù hợp, container có thể dừng chậm hoặc để lại tiến trình zombie. Có thể dùng một init nhỏ hoặc thiết kế entrypoint phù hợp để xử lý tình huống này.

Trạng thái container cũng không đồng nghĩa với trạng thái sẵn sàng của ứng dụng. Container có thể đang chạy trong khi ứng dụng chưa hoàn tất khởi tạo hoặc không thể phục vụ yêu cầu. Hệ thống triển khai cần có health check hoặc cơ chế kiểm tra khả năng phục vụ riêng khi yêu cầu vận hành đòi hỏi.

## 8. Container và máy ảo khác nhau như thế nào?

Container và máy ảo đều giúp đóng gói môi trường chạy và phân tách ứng dụng, nhưng chúng dùng các lớp ảo hóa khác nhau.

| Tiêu chí | Container | Máy ảo (VM) |
| --- | --- | --- |
| Đơn vị thực thi | Tiến trình hoặc nhóm tiến trình trên kernel máy chủ | Một hệ điều hành khách chạy trên phần cứng ảo |
| Kernel | Dùng chung kernel của máy chủ | Có kernel riêng trong từng máy ảo |
| Cách cô lập | Namespaces, cgroups, filesystem, network và cơ chế bảo mật của kernel | Hypervisor và ranh giới máy ảo, cùng cơ chế bảo mật của hệ điều hành khách |
| Khởi động | Thường nhanh vì không phải khởi động một hệ điều hành khách đầy đủ | Thường lâu hơn do phải khởi động hệ điều hành khách |
| Mức tiêu thụ tài nguyên nền | Thường thấp hơn khi các container dùng chung kernel và dịch vụ nền | Thường cao hơn do mỗi VM cần tài nguyên cho hệ điều hành khách |
| Tính tương thích hệ điều hành | Phải tương thích với kernel máy chủ; container Linux cần môi trường kernel Linux | Có thể chạy hệ điều hành khách khác với hệ điều hành máy chủ nếu hypervisor hỗ trợ |
| Trường hợp sử dụng | Đóng gói dịch vụ, triển khai nhất quán, mở rộng nhiều bản sao ứng dụng | Cần kernel riêng, hệ điều hành khách khác biệt hoặc ranh giới VM rõ ràng |

Vì container dùng chung kernel, container Linux không thể tự mang theo một kernel Linux riêng để chạy độc lập trên một máy chủ không có kernel tương thích. Trên một số nền tảng, công cụ container có thể dùng máy ảo Linux nhẹ ở lớp bên dưới để cung cấp kernel cho container Linux; khi đó cần phân biệt máy ảo nền tảng với từng container được chạy bên trong.

Container thường có thời gian khởi động nhanh và mật độ triển khai cao, phù hợp với các dịch vụ cần đóng gói nhất quán và mở rộng theo số bản sao. Máy ảo cung cấp kernel và môi trường hệ điều hành khách riêng, hữu ích khi cần chạy hệ điều hành khác, kernel tùy chỉnh hoặc ranh giới cô lập ở mức máy ảo. Hai mô hình có thể kết hợp: máy chủ chạy hypervisor, bên trong một VM chạy container runtime và nhiều container ứng dụng.

## 9. Ranh giới cô lập và các lưu ý bảo mật

Container tạo ra ranh giới cô lập hữu ích cho triển khai ứng dụng, nhưng mức bảo vệ phụ thuộc vào kernel, cấu hình runtime và quyền mà tiến trình nhận được. Vì kernel được chia sẻ, lỗ hổng kernel có thể ảnh hưởng đến nhiều container hoặc máy chủ. Một cấu hình cấp quyền quá rộng cũng có thể làm giảm đáng kể hiệu quả cô lập.

Khi vận hành container, cần chú ý các nguyên tắc sau:

- Chạy ứng dụng bằng người dùng không có đặc quyền khi có thể; cân nhắc user namespace để ánh xạ UID/GID trong container sang danh tính ít quyền trên máy chủ.
- Chỉ cấp Linux capabilities cần thiết. Tránh bật chế độ `privileged` nếu ứng dụng không có yêu cầu đặc biệt đã được đánh giá.
- Giữ các bộ lọc system call như seccomp và cơ chế kiểm soát truy cập của hệ điều hành như AppArmor hoặc SELinux ở cấu hình phù hợp.
- Giới hạn CPU, bộ nhớ và số tiến trình để giảm nguy cơ một container chiếm tài nguyên của các workload khác.
- Chỉ mount những thư mục cần thiết; hạn chế mount đường dẫn nhạy cảm của máy chủ và dùng chế độ chỉ đọc nếu ứng dụng không cần ghi.
- Dùng image có nguồn gốc rõ ràng, cập nhật bản vá và tránh đưa secret vào image hoặc lớp image có thể được phân phối.
- Công bố cổng mạng và cấp quyền truy cập volume theo nhu cầu thực tế.

Không nên coi việc chạy trong container là bằng chứng rằng ứng dụng đã an toàn. Container là một lớp trong kiến trúc bảo mật; quyền người dùng, cấu hình kernel, mạng, secret, image, giám sát và quy trình cập nhật đều cần được quản lý.

## 10. Ví dụ tổng hợp: đóng gói và chạy một web server

Giả sử nhóm phát triển cần phân phối một trang web tĩnh bằng Nginx. Tạo file `index.html` chứa nội dung trang, sau đó tạo `Dockerfile`:

```dockerfile
FROM nginx:alpine
COPY index.html /usr/share/nginx/html/index.html
```

Build image và chạy container:

```bash
docker build -t demo-web:1.0 .

docker run -d \
  --name demo-web \
  --publish 8080:80 \
  --memory=256m \
  --cpus=0.5 \
  demo-web:1.0
```

Khi lệnh chạy thành công, container engine tạo môi trường từ image `demo-web:1.0`, thiết lập hệ thống tệp và mạng, áp dụng giới hạn tài nguyên, rồi khởi chạy tiến trình Nginx. Có thể truy cập trang qua cổng 8080 của máy chủ nếu quy tắc mạng cho phép. Dùng `docker logs demo-web` để xem đầu ra, `docker inspect demo-web` để kiểm tra cấu hình và `docker stop demo-web` để yêu cầu dừng dịch vụ.

Trong ví dụ này:

1. `demo-web:1.0` là image có thể phân phối và dùng để tạo nhiều container.
2. `demo-web` là container cụ thể với trạng thái thực thi riêng.
3. Tiến trình Nginx chạy trong container nhưng được kernel máy chủ lập lịch và phục vụ.
4. Namespaces tạo góc nhìn riêng về tiến trình, mạng và hệ thống tệp.
5. Cgroups áp dụng giới hạn CPU và bộ nhớ đã cấu hình.
6. Ánh xạ cổng cho phép client truy cập dịch vụ qua giao diện mạng của máy chủ.

Khi cập nhật ứng dụng, nhóm có thể build image phiên bản mới, tạo container mới từ image đó, kiểm tra khả năng phục vụ rồi chuyển lưu lượng sang phiên bản mới. Cách triển khai này giúp thay thế container theo phiên bản image và giảm phụ thuộc vào việc chỉnh sửa thủ công môi trường của máy chủ.

## 11. Những ngộ nhận thường gặp

**“Container là một máy ảo nhỏ.”** Container có thể cung cấp cảm giác về một môi trường riêng, nhưng nó không khởi động kernel khách độc lập. Nó là tiến trình sử dụng kernel máy chủ với các cơ chế cô lập.

**“Image và container là một.”** Image là bản mẫu; container là một thực thể được tạo từ bản mẫu đó và có trạng thái riêng. Một image có thể tạo nhiều container.

**“Namespaces đã giới hạn tài nguyên.”** Namespaces cô lập góc nhìn hệ thống. CPU, bộ nhớ, số tiến trình và I/O cần được kiểm soát bằng cgroups và cấu hình liên quan.

**“Xóa container luôn xóa dữ liệu ứng dụng.”** Dữ liệu trong lớp ghi của container thường mất cùng container, nhưng volume và bind mount có vòng đời riêng. Cần xác định dữ liệu được lưu ở đâu trước khi xóa.

**“Container đang chạy nghĩa là ứng dụng khỏe mạnh.”** Trạng thái chạy chỉ cho biết tiến trình container còn hoạt động theo góc nhìn runtime. Muốn xác định ứng dụng sẵn sàng, cần kiểm tra health hoặc thực hiện probe phù hợp.

**“Container mặc định là ranh giới bảo mật tuyệt đối.”** Hiệu quả cô lập phụ thuộc vào kernel và cấu hình. Quyền đặc biệt, mount nhạy cảm hoặc cấu hình mạng rộng có thể làm tăng rủi ro.

## Kết luận

Container là một cách đóng gói và vận hành ứng dụng dựa trên tiến trình được kernel máy chủ thực thi trong môi trường có phạm vi nhìn thấy và quyền sử dụng tài nguyên được kiểm soát. Image cung cấp nội dung và cấu hình làm đầu vào; runtime tạo môi trường thực thi; namespaces cô lập góc nhìn hệ thống; cgroups quản lý tài nguyên; filesystem và network namespace cung cấp những phần thiết yếu để ứng dụng hoạt động.

Hiểu container như một tiến trình được cô lập giúp người vận hành lựa chọn mô hình triển khai phù hợp, đọc được hành vi của container khi chạy, quản lý dữ liệu và mạng đúng cách, cũng như đánh giá chính xác ranh giới bảo mật khi triển khai ứng dụng trong môi trường DevOps.
