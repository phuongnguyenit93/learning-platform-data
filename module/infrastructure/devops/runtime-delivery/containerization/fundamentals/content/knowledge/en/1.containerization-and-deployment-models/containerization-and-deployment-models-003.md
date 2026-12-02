# Phân biệt image, container và registry trong vòng đời ứng dụng

Trong chương **Nền tảng container hóa và lựa chọn mô hình triển khai**, ba khái niệm image, container và registry tạo thành nền tảng để đóng gói, phân phối và chạy ứng dụng. Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, các lớp dữ liệu, runtime, namespaces và cgroups; đồng thời biết cách xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này tập trung làm rõ vai trò của image, container và registry trong toàn bộ quy trình đó.

Điểm mấu chốt là: **image là gói phần mềm dùng để tạo môi trường chạy; container là một thực thể được tạo từ image và đang được quản lý bởi runtime; registry là nơi lưu trữ và phân phối image**. Ba thành phần liên quan chặt chẽ nhưng đảm nhiệm ba công việc khác nhau.

Sau bài học, người học có thể:

- Giải thích được image, container và registry là gì, mỗi thành phần lưu giữ hoặc quản lý những gì.
- Mô tả được mối quan hệ giữa Dockerfile, image, container và registry.
- Phân biệt dữ liệu nằm trong image, lớp ghi của container và dữ liệu lưu trên volume.
- Thực hiện quy trình cơ bản: build image, chạy container, gắn tag, push lên registry và pull về môi trường khác.
- Chọn cách tham chiếu image phù hợp cho phát triển, kiểm thử và triển khai.

## 1. Image: gói đóng gói ứng dụng để có thể phân phối

**Container image** là một gói bất biến về mặt nội dung, chứa filesystem cần thiết để khởi chạy ứng dụng cùng metadata mô tả cách chạy ứng dụng đó. Image thường bao gồm:

- Mã ứng dụng và các tài nguyên cần thiết.
- Thư viện, dependency và một phần user space của hệ điều hành, chẳng hạn các tiện ích hoặc thư viện hệ thống.
- Cấu hình mặc định như working directory, biến môi trường mặc định, user chạy tiến trình, entrypoint và command.
- Thông tin nhận diện và cấu trúc các lớp filesystem.

Image không chứa kernel riêng của hệ điều hành host. Container Linux thường dùng kernel Linux của máy host và dựa vào cơ chế cô lập của kernel để chạy các tiến trình. Đây là một khác biệt quan trọng giữa container và máy ảo.

Image được tạo ra từ một nguồn mô tả quá trình đóng gói, thường là Dockerfile hoặc một cấu hình build tương đương. Ví dụ:

~~~dockerfile
FROM nginx:1.27-alpine
COPY ./site/ /usr/share/nginx/html/
EXPOSE 80
~~~

Trong ví dụ này:

- **FROM** chọn image nền có sẵn.
- **COPY** đưa nội dung website vào filesystem của image mới.
- **EXPOSE** ghi nhận cổng mà ứng dụng dự kiến lắng nghe. Lệnh này là metadata tài liệu hóa cổng, tự nó không mở cổng trên máy host.

Khi build, builder đọc Dockerfile và build context (thư mục hoặc tập tin được cung cấp cho quá trình build), tạo ra image có tên và tag do người xây dựng chọn. Có thể xem image cục bộ bằng:

~~~bash
docker build -t web-demo:1.0.0 .
docker image ls
docker image inspect web-demo:1.0.0
~~~

Dấu chấm cuối lệnh build chỉ thư mục hiện tại làm build context. Những tập tin không cần thiết nên được loại khỏi context bằng **.dockerignore**; việc này giúp giảm dữ liệu gửi cho builder, tránh đưa nhầm tệp nhạy cảm vào quá trình build và cải thiện khả năng tận dụng cache.

### Image được tạo thành từ các layer

Một image thường được tổ chức thành nhiều **layer** filesystem. Những thao tác build làm thay đổi filesystem, chẳng hạn cài package hoặc sao chép tập tin, có thể tạo ra các layer. Các layer được ghép theo thứ tự để hình thành filesystem cuối cùng của image.

Ví dụ đơn giản:

1. Image nền cung cấp user space và các thư viện cơ bản.
2. Layer tiếp theo bổ sung dependency của ứng dụng.
3. Layer khác đưa mã nguồn đã build hoặc artifact của ứng dụng vào image.

Các layer có thể được dùng chung giữa nhiều image nếu nội dung tương ứng giống nhau. Nhờ đó, builder và máy chạy có thể tái sử dụng dữ liệu đã có thay vì tải hoặc tạo lại toàn bộ image. Cơ chế cache cũng giúp rút ngắn thời gian build khi những phần đầu vào không thay đổi.

Image manifest mô tả cấu trúc image, tham chiếu đến cấu hình và các layer. Trong hệ sinh thái OCI, các thành phần thường được nhận diện bằng digest dựa trên nội dung. Cách tổ chức theo nội dung giúp kiểm tra tính toàn vẹn và tái sử dụng layer.

Image được xem là bất biến trong quy trình triển khai: khi cần phiên bản ứng dụng mới, thông thường ta build một image mới thay vì sửa nội dung image đang được dùng. Tag có thể được thay đổi để trỏ đến image khác, nhưng bản thân nội dung được nhận diện bằng digest.

## 2. Container: thực thể chạy được tạo từ image

**Container** là một thực thể được runtime tạo ra từ image, kèm cấu hình chạy cụ thể và trạng thái vòng đời của nó. Khi khởi chạy container, runtime chuẩn bị filesystem, cấu hình tiến trình, mạng, mount và các cơ chế cô lập cần thiết, sau đó khởi chạy tiến trình bên trong container.

Một container thường có:

- Tham chiếu đến image được dùng để tạo nó.
- Cấu hình runtime như biến môi trường, cổng, mạng, giới hạn tài nguyên và chính sách restart.
- Một hoặc nhiều tiến trình, thường được tổ chức quanh tiến trình chính của ứng dụng.
- Một lớp ghi riêng để lưu thay đổi filesystem phát sinh trong thời gian chạy.
- Trạng thái như created, running, paused hoặc stopped, tùy runtime.

Image cung cấp filesystem và cấu hình mặc định. Khi tạo container, người vận hành có thể ghi đè một số mặc định, chẳng hạn truyền biến môi trường, chọn command khác, gắn volume hoặc đặt giới hạn CPU và bộ nhớ. Vì vậy, hai container tạo từ cùng một image vẫn có thể chạy với cấu hình khác nhau.

### Container có lớp ghi riêng

Các layer của image thường được dùng ở chế độ chỉ đọc. Runtime bổ sung một lớp ghi cho từng container. Khi tiến trình tạo, sửa hoặc xóa tập tin trong filesystem của container, thay đổi đó được ghi nhận ở lớp ghi này theo cơ chế lưu trữ mà runtime sử dụng.

Điều này dẫn đến ba hệ quả:

1. Nhiều container có thể dùng chung các layer chỉ đọc của cùng một image.
2. Thay đổi trong lớp ghi của một container không tự động làm thay đổi image gốc hoặc lớp ghi của container khác.
3. Khi xóa container, lớp ghi riêng của container đó thường bị xóa theo. Dữ liệu cần tồn tại qua lần tạo container tiếp theo phải được lưu trên volume hoặc một hệ thống lưu trữ phù hợp.

Vì vậy, không nên xem lớp ghi của container là nơi lưu dữ liệu bền vững của ứng dụng. Database, tệp người dùng tải lên hoặc dữ liệu cần giữ sau khi thay container nên được đặt trên volume, bind mount hoặc dịch vụ lưu trữ bên ngoài. Image nên chứa ứng dụng và dependency; dữ liệu vận hành nên có vòng đời riêng.

### Container được cô lập như thế nào?

Container không phải là một máy ảo thu nhỏ có kernel riêng. Trên Linux, container là các tiến trình chạy trên kernel của host, được cô lập và giới hạn bằng những cơ chế của kernel, nổi bật gồm:

- **Namespaces** tạo các góc nhìn được cô lập đối với tài nguyên như process ID, network, mount, hostname và user ID. Nhờ đó, tiến trình trong container có thể nhìn thấy một không gian tiến trình hoặc mạng riêng theo cấu hình.
- **Cgroups** nhóm tiến trình và áp dụng việc theo dõi, phân bổ hoặc giới hạn tài nguyên như CPU và bộ nhớ.
- **Capabilities, seccomp và cơ chế bảo mật của hệ điều hành** có thể giới hạn quyền mà tiến trình được phép sử dụng.

Runtime thiết lập các cơ chế này theo cấu hình container. Chúng giúp ứng dụng được cô lập ở mức tiến trình và tài nguyên, nhưng không tạo ra ranh giới kernel độc lập như máy ảo. Vì vậy, bảo mật container vẫn phụ thuộc vào việc cập nhật kernel, cấu hình runtime, quyền của tiến trình và cách giới hạn quyền truy cập.

Trong một kiến trúc Docker phổ biến, Docker CLI gửi yêu cầu đến Docker Engine; Engine phối hợp với containerd để quản lý vòng đời container và image; một OCI runtime như **runc** thực hiện việc tạo môi trường tiến trình container ở mức thấp. Đây là cách triển khai thường gặp, không phải định nghĩa bắt buộc cho mọi nền tảng container.

## 3. Registry: nơi lưu trữ và phân phối image

**Container registry** là dịch vụ lưu trữ và phân phối image. Registry giúp đội phát triển, hệ thống CI/CD và các máy chủ triển khai trao đổi cùng một artifact đã được đóng gói.

Registry thường tổ chức dữ liệu theo:

- **Registry host**: địa chỉ dịch vụ, có thể kèm port, ví dụ **registry.example.com**.
- **Namespace hoặc organization**: nhóm sở hữu repository, ví dụ **team**.
- **Repository**: nhóm image liên quan đến một ứng dụng, ví dụ **catalog-api**.
- **Tag**: tên dễ đọc để tham chiếu một phiên bản hoặc một luồng phát hành, ví dụ **1.4.2**, **staging** hoặc **latest**.
- **Digest**: định danh dựa trên nội dung, thường có dạng **sha256:...**, dùng để tham chiếu chính xác nội dung manifest.

Một image reference đầy đủ có thể có dạng:

~~~text
registry.example.com/team/catalog-api:1.4.2
~~~

Trong đó, **registry.example.com** là registry, **team** là namespace, **catalog-api** là repository và **1.4.2** là tag.

Registry không chạy ứng dụng và không quản lý trạng thái container đang hoạt động. Registry lưu các thành phần image để client có thể push hoặc pull. Việc tạo và chạy container diễn ra trên máy hoặc nền tảng có container runtime.

Registry có thể là dịch vụ công cộng hoặc riêng tư. Registry riêng tư thường tích hợp xác thực, phân quyền theo repository, chính sách lưu giữ artifact, quét lỗ hổng hoặc kiểm soát nguồn image. Người dùng cần quyền phù hợp mới có thể pull hoặc push các repository được bảo vệ.

### Tag và digest có ý nghĩa khác nhau

Tag giúp con người dễ đọc và thuận tiện khi phát hành. Tuy nhiên, tag có thể được cập nhật để trỏ đến nội dung image khác. Ví dụ, **web-demo:stable** hôm nay có thể trỏ đến một digest và sau lần push tiếp theo có thể trỏ đến digest khác.

Tag **latest** cũng chỉ là một tag thông thường. Nó không tự bảo đảm rằng image được tham chiếu là bản mới nhất theo thời gian, mức độ ổn định hay chất lượng. Khi lệnh Docker không chỉ rõ tag, client thường mặc định dùng tag **latest**; điều đó không có nghĩa registry tự chọn phiên bản tốt nhất.

Digest nhận diện nội dung cụ thể. Khi cần triển khai lặp lại và xác định chính xác artifact đã được kiểm thử, có thể tham chiếu image bằng digest:

~~~text
registry.example.com/team/catalog-api@sha256:<digest>
~~~

Trong quy trình phát hành, tag phiên bản rõ ràng giúp con người theo dõi release, còn digest giúp xác định chính xác nội dung được triển khai. Cần lưu lại digest của artifact đã kiểm thử để có thể đối chiếu hoặc triển khai lại cùng một nội dung.

## 4. So sánh image, container và registry

| Tiêu chí | Image | Container | Registry |
|---|---|---|---|
| Vai trò | Đóng gói ứng dụng và môi trường filesystem | Tạo và quản lý môi trường chạy của ứng dụng | Lưu trữ, phân phối image |
| Nội dung chính | Các layer, cấu hình và metadata | Cấu hình runtime, tiến trình, trạng thái và lớp ghi riêng | Repository, manifest, layer và thông tin tham chiếu |
| Nơi tồn tại | Có thể nằm trong cache cục bộ hoặc registry | Trên host/nền tảng có runtime | Dịch vụ registry |
| Có trực tiếp chạy ứng dụng không? | Không | Có, thông qua runtime | Không |
| Vòng đời | Build, tag, push, pull, xóa bản cục bộ | Create, start, stop, restart, remove | Tạo repository, push/pull, quản lý tag và chính sách lưu giữ |
| Cách nhận diện | Tên repository, tag hoặc digest | Tên hoặc ID container | Host và repository |
| Dữ liệu thay đổi khi chạy | Nội dung image được giữ nguyên theo digest | Lớp ghi của container có thể thay đổi | Tag có thể được cập nhật; nội dung image được nhận diện bằng digest |

Có thể ghi nhớ bằng ba câu hỏi:

- **Image** trả lời: cần những tập tin và cấu hình mặc định nào để tạo môi trường chạy?
- **Container** trả lời: ứng dụng nào đang chạy, với cấu hình và trạng thái nào?
- **Registry** trả lời: image được lưu ở đâu để các máy hoặc pipeline có thể lấy về?

## 5. Mối quan hệ trong vòng đời ứng dụng

Một quy trình triển khai container thường đi qua các bước sau:

~~~mermaid
flowchart TD
    A["Mã nguồn và dependency"] --> B["Dockerfile và build context"]
    B --> C["Build image"]
    C --> D["Kiểm tra image"]
    D --> E["Gắn tag phiên bản"]
    E --> F["Push image lên registry"]
    F --> G["Máy triển khai pull image"]
    G --> H["Runtime tạo container"]
    H --> I["Ứng dụng chạy và được giám sát"]
    I --> J["Dừng, thay thế hoặc cập nhật container"]
~~~

Ý nghĩa từng bước:

1. **Phát triển ứng dụng**: mã nguồn và dependency được quản lý trong hệ thống phiên bản.
2. **Mô tả cách đóng gói**: Dockerfile chỉ ra image nền, tập tin cần sao chép và lệnh khởi chạy mặc định.
3. **Build image**: builder tạo image từ Dockerfile và build context. Cache có thể được sử dụng lại nếu đầu vào của các bước không đổi.
4. **Kiểm tra image**: nhóm phát triển chạy thử, kiểm tra cấu hình, quét lỗ hổng và xác minh ứng dụng khởi động đúng.
5. **Gắn tag**: image được đặt tên theo phiên bản phát hành hoặc mã commit.
6. **Push**: client gửi manifest và các layer cần thiết lên registry. Những layer registry đã có có thể được tái sử dụng.
7. **Pull**: máy triển khai tải image từ registry. Nếu image hoặc layer đã có trong cache cục bộ, client có thể tránh tải lại phần dữ liệu đó.
8. **Tạo container**: runtime dùng image đã tải cùng cấu hình môi trường để tạo và khởi chạy container.
9. **Vận hành**: hệ thống theo dõi log, health, tài nguyên, mạng và dữ liệu được mount.
10. **Cập nhật hoặc kết thúc**: triển khai phiên bản mới bằng container mới, chuyển lưu lượng theo chiến lược phù hợp, sau đó dừng và xóa container cũ khi an toàn.

Registry là điểm trao đổi artifact giữa môi trường build và môi trường chạy. Một image có thể được dùng để tạo nhiều container trên các host khác nhau. Một container có thể bị xóa và tạo lại từ cùng image, miễn là cấu hình và dữ liệu bền vững của ứng dụng được quản lý phù hợp.

## 6. Thực hành: build, chạy, push và pull một image

Ví dụ dưới đây đóng gói một website tĩnh bằng Nginx. Giả sử thư mục làm việc có cấu trúc:

~~~text
web-demo/
├── Dockerfile
└── site/
    └── index.html
~~~

Nội dung Dockerfile:

~~~dockerfile
FROM nginx:1.27-alpine
COPY ./site/ /usr/share/nginx/html/
EXPOSE 80
~~~

### Bước 1: Build image

Chạy lệnh tại thư mục **web-demo**:

~~~bash
docker build -t web-demo:1.0.0 .
~~~

Lệnh này yêu cầu builder tạo image và gắn tên cục bộ **web-demo** cùng tag **1.0.0**. Kiểm tra image:

~~~bash
docker image ls
docker image inspect web-demo:1.0.0
~~~

Image hiện có trong kho image cục bộ của Docker trên máy build. Chưa cần registry nếu chỉ chạy image trên chính máy này.

### Bước 2: Tạo và chạy container

~~~bash
docker run -d --name web-demo -p 8080:80 web-demo:1.0.0
~~~

Các tham số có ý nghĩa:

- **-d** chạy container ở chế độ nền.
- **--name web-demo** đặt tên dễ nhớ cho container.
- **-p 8080:80** ánh xạ cổng 8080 trên host đến cổng 80 trong container.
- **web-demo:1.0.0** là image được dùng để tạo container.

Sau đó:

~~~bash
docker ps
docker logs web-demo
docker inspect web-demo
~~~

Nếu website phục vụ đúng nội dung, có thể truy cập **http://localhost:8080** từ máy host. Cần phân biệt **EXPOSE 80** trong Dockerfile với **-p 8080:80** khi chạy: **EXPOSE** mô tả cổng ứng dụng dự kiến sử dụng, còn **-p** mới cấu hình ánh xạ cổng từ host vào container.

Lệnh **docker run** tạo container mới rồi khởi chạy nó. Nếu container đã tồn tại nhưng đang dừng, dùng **docker start web-demo** để chạy lại container đó. Lệnh **docker stop web-demo** dừng container nhưng vẫn giữ đối tượng container và lớp ghi của nó; **docker rm web-demo** xóa đối tượng container.

### Bước 3: Gắn tag theo địa chỉ registry và push

Giả sử nhóm có quyền push vào registry tại **registry.example.com**, repository **team/web-demo**:

~~~bash
docker tag web-demo:1.0.0 registry.example.com/team/web-demo:1.0.0
docker login registry.example.com
docker push registry.example.com/team/web-demo:1.0.0
~~~

**docker tag** tạo thêm một tham chiếu tên cho image hiện có. Lệnh này không build lại image. **docker login** xác thực với registry; thông tin xác thực nên được quản lý qua cơ chế bảo mật của môi trường, không ghi vào Dockerfile hoặc mã nguồn. **docker push** gửi image lên repository được chỉ định.

Sau khi push thành công, máy khác có quyền truy cập repository có thể tải image. Registry là nơi phân phối image, còn container chỉ được tạo khi runtime trên máy đích thực hiện lệnh chạy.

### Bước 4: Pull và chạy trên máy khác

Trên máy triển khai:

~~~bash
docker login registry.example.com
docker pull registry.example.com/team/web-demo:1.0.0
docker run -d --name web-demo -p 8080:80 registry.example.com/team/web-demo:1.0.0
~~~

Máy đích không cần mã nguồn hoặc Dockerfile để chạy image đã được push. Nó cần runtime tương thích, quyền truy cập registry, cấu hình chạy phù hợp và những tài nguyên ngoài image mà ứng dụng yêu cầu.

### Bước 5: Dừng và dọn dẹp môi trường thử nghiệm

~~~bash
docker stop web-demo
docker rm web-demo
~~~

Hai lệnh trên dừng và xóa container. Image vẫn có thể còn trong kho image cục bộ. Nếu không cần image thử nghiệm nữa, có thể xóa riêng bằng:

~~~bash
docker image rm web-demo:1.0.0
~~~

Việc xóa container và xóa image là hai thao tác khác nhau. Trước khi dọn dẹp môi trường thật, cần xác nhận container không còn phục vụ lưu lượng và dữ liệu cần giữ đã được lưu ở nơi bền vững.

## 7. Áp dụng trong pipeline CI/CD và môi trường triển khai

Trong một pipeline CI/CD, quy trình thường được tự động hóa như sau:

1. Lấy mã nguồn tại một commit cụ thể.
2. Chạy kiểm thử và kiểm tra chất lượng cần thiết.
3. Build image từ Dockerfile.
4. Quét image và kiểm tra chính sách bảo mật.
5. Gắn tag có thể truy vết, chẳng hạn phiên bản phát hành hoặc mã commit.
6. Push image lên registry.
7. Triển khai image đã được kiểm thử lên môi trường đích.
8. Kiểm tra health và khả năng phục vụ; nếu có sự cố, triển khai lại artifact đã được xác nhận trước đó.

Một nguyên tắc hữu ích là **build một lần, triển khai cùng artifact qua các môi trường**. Ví dụ, image được build và kiểm thử ở môi trường tích hợp có thể được đưa lên staging rồi production bằng cùng digest. Mỗi môi trường truyền cấu hình riêng lúc chạy như URL dịch vụ, biến môi trường, secret và volume. Cách làm này giảm rủi ro do mỗi môi trường vô tình chạy một image được build từ đầu vào khác nhau.

Một số thực hành nên áp dụng:

- Dùng tag có ý nghĩa và có thể truy vết, ví dụ số phiên bản hoặc mã commit. Tránh phụ thuộc duy nhất vào tag có thể thay đổi như **latest**.
- Ghi nhận digest của image đã được kiểm thử và triển khai. Với yêu cầu tái lập nghiêm ngặt, tham chiếu image bằng digest.
- Dùng registry riêng tư và phân quyền tối thiểu cho pipeline, người phát triển và máy triển khai.
- Không đưa mật khẩu, token, private key hoặc secret môi trường vào layer image. Tập tin đã bị xóa ở layer sau vẫn có thể tồn tại trong layer trước.
- Ưu tiên image nền nhỏ, được cập nhật và có nguồn gốc rõ ràng; quét lỗ hổng theo chính sách của tổ chức.
- Chạy tiến trình bằng user không đặc quyền khi có thể; chỉ cấp capabilities và quyền filesystem thật sự cần thiết.
- Đặt dữ liệu bền vững trên volume hoặc dịch vụ lưu trữ riêng. Không dựa vào lớp ghi tạm của container.
- Dùng **.dockerignore** để loại dữ liệu không cần thiết và tránh đưa secret hoặc tệp build cục bộ vào build context.
- Thiết lập giới hạn CPU, bộ nhớ và chính sách restart phù hợp với tải và yêu cầu vận hành.
- Có quy trình lưu giữ, xóa tag cũ và thu hồi quyền truy cập registry để kiểm soát chi phí cũng như bề mặt rủi ro.

## 8. Những nhầm lẫn thường gặp

**“Image và container là một.”** Image là artifact dùng để tạo môi trường chạy. Container là thực thể được tạo từ image, có cấu hình, trạng thái và lớp ghi riêng. Một image có thể tạo ra nhiều container.

**“Container dừng thì đã bị xóa.”** Dừng chỉ kết thúc tiến trình hoặc chuyển trạng thái container. Đối tượng container vẫn có thể tồn tại và được khởi chạy lại. Muốn xóa đối tượng cần thao tác remove.

**“Xóa container sẽ xóa luôn image.”** Hai loại tài nguyên có vòng đời riêng. Xóa container thường xóa lớp ghi của container đó, nhưng không đồng nghĩa xóa image khỏi kho image cục bộ hoặc registry.

**“Dữ liệu ghi trong container luôn được giữ.”** Dữ liệu ở lớp ghi của container gắn với vòng đời container. Khi xóa container, lớp ghi đó thường mất. Dữ liệu cần giữ phải được mount từ volume hoặc lưu ở hệ thống bên ngoài.

**“Registry là nơi chạy container.”** Registry phân phối image. Runtime trên host hoặc nền tảng triển khai mới tạo và chạy container.

**“Tag latest luôn là bản mới nhất.”** **latest** là tên tag có thể được cập nhật hoặc không. Muốn biết chính xác image nào đang được chạy, cần kiểm tra digest hoặc metadata triển khai.

**“EXPOSE tự mở cổng trên host.”** **EXPOSE** chỉ ghi nhận cổng dự kiến của ứng dụng trong metadata image. Muốn publish cổng trên Docker host, cần cấu hình ánh xạ cổng khi tạo container hoặc cấu hình mạng tương ứng trên nền tảng triển khai.

**“Container có kernel riêng giống máy ảo.”** Container Linux thông thường chia sẻ kernel của host và dùng namespaces, cgroups cùng các cơ chế bảo mật để cô lập tiến trình. Máy ảo cung cấp kernel của hệ điều hành khách trong một máy ảo được hypervisor quản lý.

## 9. Kiểm tra mức độ hiểu bài

Hãy thử giải thích hoặc thực hiện các tình huống sau:

1. Một image **catalog-api:2.3.0** được dùng để tạo ba container. Nếu một container ghi thêm tập tin vào filesystem của nó, hai container còn lại và image gốc có tự nhận được tập tin đó không? Giải thích dựa trên lớp ghi của container.
2. Một máy triển khai đã pull image từ registry. Registry tạm thời không truy cập được, container đang chạy có tự dừng ngay không? Phân biệt vai trò của registry và runtime trong câu trả lời.
3. Nhóm phát triển push một image mới lên cùng tag **stable**. Vì sao chỉ nhìn tag chưa đủ để chứng minh hai lần triển khai dùng cùng một artifact?
4. Ứng dụng cần giữ tệp người dùng tải lên qua nhiều lần cập nhật container. Nên lưu tệp ở đâu và vì sao lớp ghi container không phù hợp?
5. Với lệnh **docker run -d --name api -p 9000:8080 registry.example.com/team/api:2.3.0**, hãy xác định image, container name, cổng host và cổng container.
6. Vì sao registry không thay thế được container runtime? Hãy nêu nhiệm vụ riêng của mỗi thành phần trong quy trình build và triển khai.

Một câu trả lời tốt cần chỉ ra đúng đối tượng đang được nói đến: artifact đóng gói, thực thể chạy hay dịch vụ phân phối. Khi phân tích sự cố, hãy lần lượt kiểm tra image reference và digest, quyền truy cập registry, cấu hình tạo container, log tiến trình, mạng, volume và giới hạn tài nguyên.

## 10. Ghi nhớ

- **Image** đóng gói filesystem, dependency và metadata cần thiết để tạo môi trường chạy. Image được tổ chức theo layer và có thể được nhận diện bằng tag hoặc digest.
- **Container** là thực thể được runtime tạo từ image, với cấu hình, tiến trình, trạng thái và lớp ghi riêng. Container Linux thường chia sẻ kernel host và dùng namespaces, cgroups để cô lập, giới hạn tài nguyên.
- **Registry** lưu trữ và phân phối image giữa máy phát triển, pipeline và môi trường triển khai. Registry không trực tiếp chạy ứng dụng.
- Trong vòng đời ứng dụng, nhóm build image, kiểm tra, tag, push lên registry; máy triển khai pull image rồi runtime tạo container.
- Cấu hình môi trường và dữ liệu bền vững cần được quản lý tách khỏi image để có thể triển khai lại, cập nhật và khôi phục một cách nhất quán.
