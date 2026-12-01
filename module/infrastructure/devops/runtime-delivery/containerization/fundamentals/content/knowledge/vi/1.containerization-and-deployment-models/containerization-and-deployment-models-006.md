# Tính bất biến của image và tính có thể thay thế của container

Trong container hóa, image là đơn vị đóng gói ứng dụng để phân phối, còn container là một lần chạy cụ thể của image đó. Image nên được xem như một bản phát hành bất biến: khi nội dung ứng dụng thay đổi, ta tạo và phân phối image mới. Container nên được thiết kế để có thể dừng, xóa và tạo lại bất cứ lúc nào từ image đã chọn cùng cấu hình triển khai.

Hai nguyên tắc này bổ trợ cho nhau. Image bất biến giúp xác định chính xác phần mềm đang được triển khai; container có thể thay thế giúp cập nhật, mở rộng, khôi phục và vận hành ứng dụng theo cách nhất quán. Chúng là nền tảng của quy trình xây dựng, phân phối và chạy container trong module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS`, nơi ta tìm hiểu cách image, layers và runtime đóng gói, cô lập ứng dụng, đồng thời phối hợp với mạng, lưu trữ, giới hạn tài nguyên và cơ chế bảo mật.

## 1. Phân biệt image và container

Image là một gói chỉ đọc chứa filesystem và metadata cần thiết để khởi chạy một tiến trình. Gói này thường bao gồm các lớp filesystem, cấu hình mặc định, lệnh khởi chạy, biến môi trường mặc định và thông tin khác theo định dạng image của hệ sinh thái OCI.

Container là một môi trường thực thi được tạo từ image. Runtime như containerd hoặc một runtime tương thích OCI chuẩn bị filesystem, thiết lập namespace và cgroup, kết nối mạng, gắn volume, áp dụng cấu hình bảo mật rồi khởi chạy tiến trình. Container dùng nội dung image làm nền và thường có thêm một lớp ghi riêng ở phía trên.

| Khía cạnh | Image | Container |
|---|---|---|
| Vai trò | Đóng gói ứng dụng và môi trường chạy | Thực thi một phiên bản image với cấu hình cụ thể |
| Tính chất | Nội dung được quản lý theo hướng bất biến | Có trạng thái trong thời gian chạy và có thể thay thế |
| Lưu trữ | Manifest, cấu hình và các layer | Image cùng lớp ghi, mount và metadata runtime |
| Định danh | Tag hoặc digest | Container ID và tên do runtime gán |
| Vòng đời | Build, tag, push, pull và lưu trong kho image | Create, start, stop, restart và remove |
| Dữ liệu | Nội dung ứng dụng, thư viện, tài nguyên đóng gói | Trạng thái tạm thời; dữ liệu bền vững nên nằm ở volume hoặc dịch vụ lưu trữ ngoài |

Một image có thể tạo ra nhiều container. Các container đó dùng chung nội dung image nhưng có ID, cấu hình, mạng, giới hạn tài nguyên và trạng thái tiến trình riêng. Ví dụ, cùng image của một dịch vụ web có thể chạy thành nhiều bản sao để xử lý nhiều yêu cầu đồng thời.

## 2. Image bất biến có nghĩa là gì?

Image bất biến nghĩa là sau khi một image đã được tạo và phát hành, ta không chỉnh sửa nội dung của chính bản phát hành đó. Nếu cần thay mã nguồn, thư viện, cấu hình được đóng gói hoặc bản vá bảo mật, quy trình sẽ build một image mới và phát hành nó dưới một phiên bản hoặc digest mới.

Đây là nguyên tắc vận hành và quản lý phát hành. Một số công cụ cho phép tạo image từ trạng thái container đang chạy, nhưng quy trình triển khai đáng tin cậy nên quay lại Dockerfile hoặc nguồn build có thể kiểm soát, rồi tạo ra một image mới có thể truy vết.

### 2.1. Image được tạo từ các layer

Image thường được tổ chức thành nhiều layer. Mỗi chỉ thị thích hợp trong Dockerfile có thể tạo ra một layer; các layer được kết hợp để hình thành filesystem cuối cùng. Nhiều image có thể dùng chung layer, giúp giảm dung lượng tải xuống và tận dụng cache khi build.

Ví dụ:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/orders.jar app.jar
EXPOSE 8080
USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Image tạo từ Dockerfile này bao gồm nền Java runtime, thư mục làm việc, file JAR và metadata khởi chạy. Khi build một phiên bản mới của `orders.jar`, layer chứa ứng dụng có thể thay đổi trong khi các layer nền vẫn được tái sử dụng nếu đầu vào build tương ứng không đổi.

Các layer được tham chiếu bằng digest nội dung. Manifest của image liên kết đến cấu hình và các layer; vì vậy thay đổi nội dung sẽ dẫn đến digest khác. Cơ chế này hỗ trợ phát hiện sai khác và xác định chính xác nội dung được phân phối. Digest của manifest hoặc image index là định danh nội dung phù hợp khi cần pin một bản phát hành cụ thể.

### 2.2. Tag thuận tiện nhưng có thể thay đổi

Tag như `orders:1.4.2`, `orders:stable` hoặc `orders:latest` là tên dễ đọc để tham chiếu image. Tag không tự bảo đảm tính bất biến: kho image có thể cho phép gắn lại cùng tag vào một image khác. Do đó, hai lần pull cùng một tag ở hai thời điểm khác nhau có thể nhận nội dung khác nhau nếu tag đã bị cập nhật.

Digest biểu diễn định danh theo nội dung, thường có dạng `sha256:...`. Khi triển khai cần tái lập chính xác image đã kiểm thử, có thể tham chiếu image bằng digest thay vì chỉ dựa vào tag.

```bash
# Build một phiên bản có tag rõ ràng
docker build -t registry.example.com/orders:1.4.2 .

# Đẩy image lên registry
docker push registry.example.com/orders:1.4.2

# Xem digest mà registry ghi nhận sau khi push
docker image inspect registry.example.com/orders:1.4.2 \
  --format '{{json .RepoDigests}}'

# Pull đúng nội dung theo digest (thay giá trị minh họa bằng digest thực)
docker pull registry.example.com/orders@sha256:0123456789abcdef...
```

Tag có ích cho con người và quy trình phát hành; digest có ích khi cần cố định chính xác nội dung. Trong hệ thống triển khai, nên ghi nhận cả phiên bản dễ đọc và digest thực tế đã chạy.

### 2.3. Build lại để thay đổi image

Khi ứng dụng cần bản vá hoặc tính năng mới, quy trình chuẩn là cập nhật mã nguồn hay đầu vào build, chạy kiểm tra, build image mới, gắn phiên bản mới, quét và lưu kết quả kiểm tra, sau đó push lên registry. Không nên đăng nhập vào container đang chạy rồi sửa trực tiếp file ứng dụng để coi đó là một bản phát hành.

Ví dụ, khi phát hiện thư viện có lỗ hổng, nhóm phát triển cập nhật phiên bản thư viện trong cấu hình phụ thuộc, build image `orders:1.4.3`, kiểm thử image mới và triển khai nó. Image `orders:1.4.2` vẫn có thể được giữ lại để phục vụ điều tra hoặc rollback trong thời gian chính sách lưu giữ cho phép.

Để build có thể tái lập tốt hơn, cần quản lý Dockerfile, mã nguồn, lockfile của dependency và phiên bản công cụ build. Khi cần kiểm soát chặt hơn, pin image nền theo digest, lưu metadata build, SBOM và kết quả quét. Tính bất biến của image không tự làm cho quá trình build có tính tái lập: đầu vào thay đổi, dependency không được khóa hoặc build phụ thuộc thời gian có thể tạo ra kết quả khác nhau.

## 3. Container có thể thay thế nghĩa là gì?

Container có thể thay thế là container được thiết kế để có thể dừng và xóa, sau đó tạo container mới từ image đã phát hành cùng cấu hình mong muốn. Việc thay container không cần sửa image cũ hoặc khôi phục thủ công các thay đổi trong filesystem tạm của container.

Tính có thể thay thế phù hợp với cách container được cô lập. Runtime tạo ra các ranh giới tiến trình và tài nguyên bằng những cơ chế của hệ điều hành như:

- **Namespaces** giới hạn góc nhìn của tiến trình về các tài nguyên như PID, network, mount, IPC, UTS và user namespace.
- **Cgroups** theo dõi và giới hạn mức sử dụng tài nguyên như CPU, bộ nhớ và I/O theo cấu hình runtime.
- **Filesystem layer** cung cấp nội dung image cùng một lớp ghi riêng cho container.
- **Network và mounts** kết nối container với mạng, volume hoặc các tài nguyên bên ngoài theo cấu hình triển khai.

Những cơ chế này tạo môi trường chạy độc lập ở mức hệ điều hành. Chúng không biến container thành máy ảo có kernel riêng; các container trên cùng host thường chia sẻ kernel của host. Vì thế, container có thể được tạo nhanh và thay thế linh hoạt, nhưng vẫn cần giới hạn tài nguyên và thiết lập bảo mật phù hợp.

### 3.1. Lớp ghi của container là tạm thời

Filesystem của container thường dùng mô hình copy-on-write. Các layer của image ở phía dưới được giữ nguyên; thao tác ghi của tiến trình được ghi vào lớp writable layer của container. Khi container bị xóa, lớp ghi này thường bị xóa cùng container.

Điều đó dẫn đến một quy tắc quan trọng: không lưu dữ liệu nghiệp vụ duy nhất trong filesystem ghi tạm của container. Nếu ứng dụng ghi file tải lên, dữ liệu giao dịch, chỉ mục hoặc trạng thái cần tồn tại qua lần thay thế, hãy lưu chúng trong volume, bind mount được quản lý phù hợp, cơ sở dữ liệu hoặc dịch vụ lưu trữ bên ngoài.

```bash
# Chạy ứng dụng và gắn volume có tên vào thư mục dữ liệu
docker volume create orders-data

docker run -d \
  --name orders \
  -p 8080:8080 \
  -v orders-data:/var/lib/orders \
  registry.example.com/orders:1.4.2
```

Trong ví dụ này, container có thể bị xóa và tạo lại trong khi volume `orders-data` vẫn tồn tại. Volume có vòng đời quản lý riêng; nó không tự động bị xóa chỉ vì container tham chiếu đến nó bị xóa. Người vận hành vẫn phải có chính sách sao lưu, phục hồi, phân quyền và dọn dẹp volume phù hợp.

### 3.2. Phân biệt cấu hình, trạng thái và nội dung image

Để thay container mà không mất dữ liệu hoặc cấu hình cần thiết, hãy xác định rõ từng loại thông tin:

| Loại | Ví dụ | Nơi nên quản lý |
|---|---|---|
| Nội dung ứng dụng | JAR, mã nguồn đã biên dịch, thư viện | Image được phát hành |
| Cấu hình theo môi trường | URL dịch vụ, cổng, mức log, feature flag | Biến môi trường hoặc cấu hình được mount khi chạy |
| Bí mật | Mật khẩu, token, khóa truy cập | Secret manager hoặc cơ chế secrets của nền tảng |
| Dữ liệu cần lưu lâu dài | Hồ sơ, giao dịch, file người dùng | Database, object storage hoặc volume bền vững |
| Trạng thái tạm thời | Cache cục bộ, file tạm, PID | Bộ nhớ hoặc vùng tạm có thể tạo lại |

Không nên truyền mật khẩu, token hay khóa riêng qua Dockerfile, build argument hoặc layer image, vì giá trị có thể bị lưu trong metadata/cache hoặc lộ qua log và quy trình build. Image thường được phân phối qua registry và có thể được nhiều môi trường tải xuống; bí mật cần được cung cấp ở thời điểm chạy qua một kênh quản lý phù hợp.

Ứng dụng càng ít phụ thuộc vào trạng thái cục bộ thì càng dễ thay thế. Với ứng dụng web, điều này thường có nghĩa là phiên đăng nhập được lưu ở một kho dùng chung hoặc token được xác thực độc lập; file người dùng được đưa vào object storage; dữ liệu giao dịch nằm trong database. Cache có thể nằm trong container nếu ứng dụng chấp nhận việc cache bị mất và có thể tái tạo.

## 4. Quy trình phát hành và thay thế container

Một quy trình triển khai phổ biến có thể diễn đạt như sau:

```mermaid
flowchart TD
    A[Thay đổi mã nguồn hoặc dependency] --> B[Build image mới]
    B --> C[Kiểm thử và quét image]
    C --> D[Push image lên registry]
    D --> E[Chọn tag và digest cần triển khai]
    E --> F[Tạo container mới với cấu hình môi trường]
    F --> G[Kiểm tra health và readiness]
    G --> H[Chuyển traffic sang container mới]
    H --> I[Dừng và xóa container cũ]
```

Các nền tảng điều phối như Kubernetes tự động hóa nhiều bước, nhưng nguyên tắc vẫn tương tự: khai báo image và cấu hình mong muốn, tạo bản chạy mới, kiểm tra khả năng phục vụ rồi thu hồi bản cũ. Trên một host đơn giản, người vận hành hoặc công cụ như Docker Compose có thể thực hiện các bước tương ứng.

Ví dụ thay container bằng Docker CLI:

```bash
# Tạo container mới từ image đã phát hành
docker run -d \
  --name orders-v2 \
  -p 8081:8080 \
  -v orders-data:/var/lib/orders \
  registry.example.com/orders:1.4.3

# Kiểm tra trạng thái và log trước khi chuyển lưu lượng
docker ps
docker logs --tail 100 orders-v2

# Sau khi đã chuyển traffic sang bản mới, dừng và xóa bản cũ
docker stop orders-v1
docker rm orders-v1
```

Ví dụ trên dùng cổng host khác để minh họa hai container có thể cùng tồn tại trong lúc chuyển đổi. Trong môi trường thực tế, proxy hoặc load balancer thường quản lý việc đưa container mới vào nhóm backend và loại container cũ khỏi nhóm. Nếu cả hai container cần bind cùng một cổng host, phải điều phối cổng hoặc dùng mạng nội bộ của nền tảng thay vì khởi chạy đồng thời theo đúng lệnh minh họa.

### 4.1. Sẵn sàng phục vụ và dừng an toàn

Một container đang chạy không đồng nghĩa ứng dụng đã sẵn sàng nhận traffic. Ứng dụng có thể cần thời gian khởi tạo kết nối database, nạp cấu hình hoặc làm nóng cache. Cần dùng health check và readiness check phù hợp để chỉ chuyển traffic khi ứng dụng thực sự có thể phục vụ.

Khi thay container, nền tảng nên cho tiến trình cũ thời gian kết thúc yêu cầu đang xử lý và giải phóng tài nguyên. Ứng dụng cần xử lý tín hiệu dừng như `SIGTERM`, đóng kết nối và hoàn tất công việc trong giới hạn thời gian được cấp. Nếu tiến trình bị dừng đột ngột, các tác vụ đang chạy có thể thất bại; do đó, tác vụ nền cần cơ chế retry, lưu trạng thái và xử lý lặp an toàn khi phù hợp.

### 4.2. Các chiến lược triển khai thường gặp

- **Rolling update:** thay từng nhóm container. Dịch vụ tiếp tục hoạt động trong khi các bản mới lần lượt được đưa vào. Cần đủ capacity và kiểm soát tương thích giữa các phiên bản.
- **Blue-green:** duy trì hai nhóm môi trường. Nhóm mới được kiểm tra trước, sau đó chuyển traffic sang nhóm mới. Cách này giúp chuyển đổi nhanh nhưng cần tài nguyên cho hai nhóm trong giai đoạn song song.
- **Canary:** chuyển một phần traffic đến phiên bản mới, theo dõi lỗi và độ trễ rồi tăng dần tỷ lệ. Cách này giúp phát hiện vấn đề trong phạm vi ảnh hưởng nhỏ hơn.

Các chiến lược trên đều dựa vào khả năng tạo bản chạy mới từ image đã xác định và thu hồi bản chạy cũ. Chúng cần phối hợp với migration dữ liệu, tương thích API, giám sát và quy trình rollback.

## 5. Rollback và khả năng truy vết

Khi phát hành mới gây lỗi, rollback có thể triển khai lại image trước đó nếu image vẫn còn trong registry và tương thích với trạng thái dữ liệu hiện tại. Đây là một lợi ích lớn của việc giữ image bất biến: nhóm vận hành biết chính xác bản phát hành trước chứa nội dung nào.

Rollback image không tự động hoàn tác thay đổi trong database hoặc dịch vụ bên ngoài. Ví dụ, phiên bản mới có thể đã thay đổi schema database. Vì vậy, migration nên được thiết kế có khả năng tương thích trong giai đoạn chuyển tiếp; với thay đổi không thể đảo ngược, cần có kế hoạch phục hồi dữ liệu riêng.

Để truy vết một lần triển khai, nên lưu ít nhất:

- Tên dịch vụ, môi trường và thời điểm triển khai.
- Tag phát hành và digest image thực tế được chạy.
- Phiên bản mã nguồn hoặc commit tương ứng.
- Cấu hình triển khai đã áp dụng, trong đó bí mật được che hoặc tham chiếu an toàn.
- Kết quả kiểm thử, quét lỗ hổng và thông tin nguồn gốc build nếu có.

Nhờ đó, khi cần điều tra, nhóm có thể liên kết container đang chạy với image, mã nguồn và quy trình build đã tạo ra nó.

## 6. Những hiểu lầm thường gặp

**“Tag `latest` luôn là phiên bản mới nhất và cố định.”** Tag chỉ là tên tham chiếu có thể được gắn lại. Hãy dùng tag phát hành rõ ràng và digest khi cần xác định nội dung chính xác.

**“Container bị xóa thì mọi dữ liệu đều mất.”** Lớp ghi tạm của container thường mất, nhưng volume và dịch vụ lưu trữ bên ngoài có vòng đời riêng. Dữ liệu còn hay mất phụ thuộc nơi ứng dụng ghi dữ liệu và thao tác xóa được thực hiện.

**“Image bất biến nghĩa là không thể cập nhật.”** Image đã phát hành không nên bị sửa tại chỗ. Muốn cập nhật, hãy build và phát hành image mới.

**“Có thể sửa trực tiếp container để triển khai nóng.”** Thay đổi thủ công trong container khó tái lập, khó kiểm thử và thường biến mất khi container được tạo lại. Hãy đưa thay đổi vào nguồn build hoặc cấu hình triển khai rồi tạo container mới.

**“Chỉ cần thay container là có thể triển khai không gián đoạn.”** Điều đó còn phụ thuộc readiness, khả năng xử lý dừng an toàn, capacity, load balancer, tương thích dữ liệu và cách ứng dụng quản lý trạng thái.

**“Container không có trạng thái.”** Container có trạng thái tiến trình và lớp ghi trong thời gian chạy. Ý định của thiết kế có thể thay thế là làm cho trạng thái quan trọng được quản lý bên ngoài để việc thay container không làm mất dữ liệu nghiệp vụ.

## 7. Thực hành và tiêu chí vận hành

Với một dịch vụ bất kỳ, có thể áp dụng quy trình thực hành sau:

1. Viết Dockerfile để đóng gói artifact đã build; chọn image nền phù hợp, khóa phiên bản dependency và chạy ứng dụng bằng user không đặc quyền.
2. Build image với tag phát hành rõ ràng, kiểm tra metadata và lưu digest sau khi push lên registry.
3. Chạy container với cấu hình môi trường tách biệt, giới hạn tài nguyên, thiết lập mạng và mount volume cho dữ liệu cần giữ lại.
4. Kiểm tra log, health, readiness và khả năng kết nối tới các dịch vụ phụ thuộc.
5. Build image phiên bản kế tiếp, tạo container mới, xác nhận hoạt động rồi chuyển traffic.
6. Dừng và xóa container cũ; xác nhận dữ liệu bền vững vẫn còn và có thể được ứng dụng mới truy cập.
7. Thử triển khai lại digest của phiên bản trước trong môi trường kiểm thử để đánh giá khả năng rollback.

Một bản triển khai được tổ chức tốt thường đáp ứng các tiêu chí sau:

- Image có phiên bản rõ ràng, digest được ghi nhận và không bị thay đổi sau khi phát hành.
- Cùng một image được dùng xuyên suốt các môi trường; khác biệt môi trường được truyền qua cấu hình khi chạy.
- Container không chứa dữ liệu nghiệp vụ duy nhất trong lớp ghi tạm.
- Dữ liệu bền vững có chính sách backup, phục hồi và quyền truy cập rõ ràng.
- Tiến trình chạy với quyền tối thiểu; filesystem có thể đặt ở chế độ chỉ đọc nếu ứng dụng hỗ trợ; tài nguyên CPU và bộ nhớ có giới hạn phù hợp.
- Có health check, readiness, log và giám sát để đánh giá bản mới trước khi thu hồi bản cũ.
- Có thể xác định image đang chạy và triển khai lại một phiên bản trước đó khi cần.

Tính bất biến của image tạo ra một đơn vị phát hành rõ ràng và có thể truy vết. Tính có thể thay thế của container giúp đơn vị phát hành đó được triển khai linh hoạt trên runtime, với cấu hình, mạng, lưu trữ và giới hạn tài nguyên phù hợp. Khi kết hợp hai nguyên tắc này với quản lý dữ liệu bền vững và kiểm tra sức khỏe ứng dụng, việc cập nhật và khôi phục dịch vụ trở nên nhất quán, có thể dự đoán và dễ tự động hóa hơn.
