# Kiểm kê container, image, volume, network và build cache đang tồn tại

Trong chương **Bảo trì tài nguyên và giữ môi trường thực hành ổn định**, kiểm kê là bước đầu tiên trước khi bảo trì Docker. Một môi trường phát triển hoặc máy chủ có thể tích lũy container đã dừng, image cũ, volume không còn được dùng, network của project thử nghiệm và build cache qua nhiều lần build. Nếu không biết tài nguyên nào đang tồn tại, ai sở hữu và thành phần nào còn tham chiếu tới chúng, việc dọn dẹp có thể làm mất dữ liệu hoặc khiến workload đang chạy bị gián đoạn.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, container, image, volume, network và build cache có vòng đời khác nhau. Container là instance được tạo từ image; volume lưu dữ liệu bền vững; network kết nối endpoint; build cache hỗ trợ tái sử dụng kết quả build. Chúng có thể được chia sẻ giữa nhiều project và nhiều lần triển khai. Vì vậy, kiểm kê phải xác định đúng Docker context, daemon, builder và phạm vi lưu trữ trước khi phân loại tài nguyên. Bài học này tập trung vào cách thu thập trạng thái và mối liên hệ của các tài nguyên, tạo inventory có thể đối chiếu và chuẩn bị dữ liệu cho quyết định bảo trì.

## 1. Mục tiêu và phạm vi kiểm kê

Một lần kiểm kê tốt trả lời được các câu hỏi:

- Docker CLI đang điều khiển daemon nào?
- Có những container nào, container nào đang chạy, đã dừng hoặc đang restart?
- Image nào đang được container sử dụng, image nào chỉ còn trong local store?
- Volume nào chứa dữ liệu cần giữ và volume nào không còn được tham chiếu?
- Network nào thuộc project hoặc workload nào?
- Build cache đang nằm trong builder nào và chiếm bao nhiêu dung lượng?
- Tài nguyên nào được chia sẻ giữa nhiều container hoặc project?
- Tài nguyên nào có owner, purpose, môi trường và thời điểm tạo rõ ràng?
- Có tài nguyên nào không xác định được chủ sở hữu hoặc mục đích cần điều tra thêm?

Kiểm kê không chỉ là chạy một lệnh liệt kê. Cần liên kết tài nguyên với nhau. Ví dụ, một image có thể không được container đang chạy sử dụng nhưng vẫn được container đã dừng tham chiếu; một volume có thể không được container nào hiện tại mount nhưng vẫn chứa bản backup hoặc dữ liệu cần lưu; một network có thể không có endpoint nhưng vẫn được giữ để phục vụ một workflow sắp chạy.

### 1.1. Các loại tài nguyên cần kiểm kê

| Loại | Vai trò | Thông tin quan trọng |
|---|---|---|
| Container | Instance chạy hoặc đã chạy từ image | ID, tên, trạng thái, image, command, thời gian, restart, mounts, networks |
| Image | Template filesystem và metadata để tạo container | Repository/tag, digest, image ID, platform, size, container tham chiếu |
| Volume | Lưu dữ liệu ngoài vòng đời container | Tên, driver, mountpoint, labels, container tham chiếu, purpose |
| Network | Kết nối container với nhau hoặc với môi trường ngoài | Tên, driver, scope, subnet, labels, endpoint |
| Build cache | Tái sử dụng layer và kết quả build | Builder, cache record, dung lượng, last used, reclaimable |
| Builder | Môi trường BuildKit thực hiện build | Tên, driver, endpoint, platform, trạng thái |
| Context | Điểm kết nối Docker CLI tới daemon | Tên, endpoint, TLS/SSH context và phạm vi quản lý |

### 1.2. Kiểm kê khác với dọn dẹp

Các lệnh như ps, ls, inspect, stats, system df và buildx du chủ yếu dùng để quan sát. Các lệnh prune, rm, rmi và volume rm có thể xóa tài nguyên hoặc dữ liệu.

Trong giai đoạn kiểm kê:

- Thu thập thông tin trước.
- Xác định tài nguyên thuộc phạm vi nào.
- Kiểm tra mối liên hệ và owner.
- Ghi rõ điều chưa biết.
- Đánh dấu candidate cần xem xét riêng.
- Chỉ lập kế hoạch cleanup sau khi inventory đã được đối chiếu.

Không dùng lệnh xóa để kiểm tra xem tài nguyên có quan trọng hay không. Một lần xóa nhầm volume có thể không khôi phục được dữ liệu.

## 2. Xác định đúng Docker context và daemon

Docker CLI có thể kết nối tới nhiều Docker daemon thông qua context. Một lệnh docker ps không mặc nhiên liệt kê tất cả container trên mọi máy; nó chỉ truy vấn daemon mà context hiện tại trỏ tới.

### 2.1. Xem context hiện tại

~~~bash
docker context show
docker context ls
~~~

Kết quả cho biết context đang được chọn và các context đã cấu hình. Tên context có thể đại diện cho local daemon, máy chủ từ xa hoặc môi trường Docker Desktop.

### 2.2. Xem chi tiết context

~~~bash
docker context inspect
docker context inspect production
~~~

Thông tin context có thể gồm endpoint và cấu hình kết nối. Không chia sẻ nguyên output nếu chứa hostname nội bộ, đường dẫn hoặc thông tin kết nối nhạy cảm.

### 2.3. Kiểm tra daemon thực tế

~~~bash
docker version
docker info
~~~

Ghi lại:

- Docker client version.
- Docker server/Engine version.
- OSType và architecture.
- Operating system của daemon.
- Storage driver.
- Cgroup version nếu được hiển thị.
- Rootless mode hoặc security options nếu liên quan.
- Docker Root Dir.
- Số container và image trong phần summary.
- Các giới hạn hoặc cấu hình daemon ảnh hưởng phạm vi quan sát.

Nếu CLI đang dùng remote context, Docker Root Dir thuộc host từ xa. Không suy ra tài nguyên local của laptop từ kết quả của remote daemon.

### 2.4. Tạo inventory theo từng context

Nếu quản lý nhiều môi trường, thực hiện kiểm kê từng context một cách có chủ đích:

~~~bash
docker --context default ps -a
docker --context staging ps -a
docker --context production ps -a
~~~

Chỉ dùng các context đã được xác định và có quyền truy cập phù hợp. Ghi context name trong mọi bản ghi inventory để tránh ghép nhầm tài nguyên cùng tên từ các daemon khác nhau.

Tên container, image tag, volume và network có thể trùng giữa hai context. ID và endpoint/context giúp phân biệt chúng.

### 2.5. Docker Desktop và Linux VM

Trên Windows hoặc macOS, Docker Desktop thường cung cấp Linux VM để chạy Linux containers. Dung lượng image, writable layer, volume và build cache của Linux daemon có thể nằm trong disk image của VM, không phải là các thư mục thông thường trên host.

Khi kiểm kê:

- Ghi Docker context và daemon platform.
- Phân biệt dung lượng Docker VM với dung lượng filesystem host.
- Không suy luận dung lượng đĩa vật lý từ kích thước một image.
- Kiểm tra Docker Desktop resource/disk settings nếu dung lượng host và daemon khác nhau.
- Xác định builder có chạy trong Docker Desktop hay trên remote endpoint.

## 3. Kiểm kê container

Container có thể đang chạy, đã dừng, đang tạo, đang restart hoặc ở trạng thái bất thường. Kiểm kê chỉ container đang chạy sẽ bỏ sót nhiều tài nguyên vẫn giữ writable layer, metadata và tham chiếu tới image/volume/network.

### 3.1. Liệt kê tất cả container

~~~bash
docker ps -a
~~~

Dùng full ID để đối chiếu:

~~~bash
docker ps -a --no-trunc
~~~

Các trường thường thấy:

- CONTAINER ID.
- IMAGE.
- COMMAND.
- CREATED.
- STATUS.
- PORTS.
- NAMES.

Mặc định docker ps chỉ hiển thị container đang chạy. Tùy chọn -a thêm container đã dừng và các trạng thái khác.

### 3.2. Phân loại theo trạng thái

| Trạng thái | Ý nghĩa kiểm kê |
|---|---|
| Up/Running | Tiến trình chính đang chạy |
| Exited | Tiến trình chính đã kết thúc; container vẫn còn metadata và writable layer |
| Created | Đã tạo nhưng chưa start |
| Restarting | Runtime đang thử khởi động lại |
| Paused | Tiến trình bị tạm dừng |
| Dead | Trạng thái bất thường, cần kiểm tra runtime |

Container Exited không đồng nghĩa có thể xóa. Nó có thể là batch job đã hoàn tất, container debug đang giữ bằng chứng, hoặc một workload tạm dừng để chờ điều tra.

### 3.3. Liệt kê theo filter

Ví dụ:

~~~bash
docker ps -a --filter status=exited
docker ps -a --filter status=running
docker ps -a --filter label=team=platform
docker ps -a --filter ancestor=nginx:alpine
~~~

Filter giúp thu hẹp danh sách. Khi dùng label filter, cần hiểu label có thể được đặt trên container hoặc image tùy lệnh và filter cụ thể.

### 3.4. Tùy chỉnh bảng hiển thị

~~~bash
docker ps -a --format "table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.CreatedAt}}"
~~~

Có thể thêm command hoặc ports:

~~~bash
docker ps -a --format "table {{.Names}}\t{{.Command}}\t{{.Ports}}\t{{.Status}}"
~~~

Output dạng bảng phù hợp đọc nhanh. Với inventory tự động, nên dùng API hoặc output JSON có cấu trúc và ghi rõ phiên bản Docker CLI thay vì parse chuỗi hiển thị phụ thuộc định dạng.

### 3.5. Inspect container để biết cấu hình và tham chiếu

~~~bash
docker inspect api
~~~

Một số trường có thể trích riêng:

~~~bash
docker inspect --format 'ID={{.Id}} Name={{.Name}} ImageID={{.Image}} Status={{.State.Status}} Created={{.Created}} RestartCount={{.RestartCount}}' api
~~~

Xem user, command và working directory:

~~~bash
docker inspect --format 'Path={{.Path}} Args={{json .Args}} User={{.Config.User}} Workdir={{.Config.WorkingDir}}' api
~~~

Xem mounts:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Xem networks:

~~~bash
docker inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

Inspect có thể chứa environment variable, mount path và thông tin nội bộ. Chỉ trích trường cần thiết và che secret trước khi chia sẻ.

### 3.6. Liên kết container với Compose project

Container do Compose tạo thường có labels cho project, service, working directory và configuration files. Có thể lọc theo project hoặc service:

~~~bash
docker ps -a --filter label=com.docker.compose.project=catalog
docker ps -a --filter label=com.docker.compose.service=api
~~~

Trong thư mục project:

~~~bash
docker compose ps --all
~~~

Ghi project name và service name để biết container thuộc stack nào. Một service có thể có nhiều replica hoặc container cũ sau khi recreate.

### 3.7. Kiểm tra container đã dừng nhưng còn dữ liệu

Container đã dừng vẫn có writable layer riêng. Nếu ứng dụng ghi dữ liệu vào filesystem container thay vì volume, dữ liệu đó có thể chỉ còn trong container này.

Trước khi đánh dấu container Exited là candidate dọn dẹp:

- Kiểm tra container thuộc project nào.
- Xem logs và exit code.
- Kiểm tra mounts.
- Xác định có dữ liệu chỉ nằm trong writable layer không.
- Xác định container có được giữ để debug hoặc phục hồi không.
- Kiểm tra có workflow nào sẽ khởi động lại nó không.

Không coi container Exited là tài nguyên vô giá trị chỉ dựa trên trạng thái.

## 4. Kiểm kê image

Image có thể được dùng bởi nhiều container. Các layer có thể được chia sẻ giữa nhiều image; vì vậy kích thước hiển thị không đơn giản là tổng dung lượng vật lý phải xóa nếu bỏ một tag.

### 4.1. Liệt kê image

~~~bash
docker image ls
docker image ls -a
docker image ls --digests
docker image ls --no-trunc
~~~

Các trường thường gặp:

- REPOSITORY.
- TAG.
- IMAGE ID.
- CREATED.
- SIZE.
- DIGEST nếu yêu cầu hiển thị.

Tùy chọn -a hiển thị thêm image trung gian hoặc image không có tag theo cách CLI trình bày. Một số layer có thể được dùng chung và không tương ứng một image độc lập.

### 4.2. Tìm image không có tag

~~~bash
docker image ls --filter dangling=true
~~~

Dangling image thường là image không còn được tag theo cách Docker phân loại. Nó không phải một phép chứng minh đầy đủ rằng nội dung không còn giá trị. Kiểm tra container tham chiếu, lịch sử build và chính sách retention trước khi đánh dấu candidate.

Image không dangling cũng có thể không còn được dùng bởi container nào; ngược lại, image dangling có thể còn hữu ích cho điều tra hoặc cache.

### 4.3. Inspect image

~~~bash
docker image inspect example/api:1.4.2
~~~

Một số trường hữu ích:

~~~bash
docker image inspect --format 'ID={{.Id}} OS={{.Os}} Arch={{.Architecture}} Variant={{.Variant}} Created={{.Created}}' example/api:1.4.2
~~~

Xem cấu hình runtime:

~~~bash
docker image inspect --format 'User={{.Config.User}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' example/api:1.4.2
~~~

Ghi repository/tag, digest, image ID, platform, thời điểm tạo và nguồn registry nếu có.

### 4.4. Kiểm tra lịch sử layer

~~~bash
docker history example/api:1.4.2
docker history --no-trunc example/api:1.4.2
~~~

History giúp hiểu các layer và lệnh tạo image. Nó không thay thế SBOM hoặc package inventory, và không cho biết đầy đủ mọi dependency đang tồn tại trong image.

### 4.5. Image được container tham chiếu

Một image có thể không được container đang chạy sử dụng nhưng vẫn được container đã dừng tham chiếu. Kiểm tra container inventory trước khi phân loại image.

Có thể lọc container theo ancestor:

~~~bash
docker ps -a --filter ancestor=example/api:1.4.2
~~~

Filter ancestor hỗ trợ tìm container dựa trên image hoặc image lineage theo cách Docker định nghĩa. Khi cần độ chính xác, đối chiếu image ID trong inspect container với image ID trong inventory.

### 4.6. Phân biệt image tag, digest và image ID

- Tag là nhãn dễ đọc, có thể thay đổi.
- Registry digest nhận diện nội dung manifest hoặc index.
- Image ID Docker hiển thị gắn với image config object local.
- Layer digest nhận diện nội dung layer.

Một tag có thể trỏ tới digest mới sau lần pull/push khác. Khi inventory phục vụ audit hoặc rollback, lưu cả tag và digest thay vì chỉ lưu tên tag.

### 4.7. Image đa kiến trúc

Một tag có thể trỏ tới OCI index chứa manifest cho nhiều platform. Image local đã pull thường đại diện cho manifest platform được chọn trên daemon.

Khi kiểm kê image đa kiến trúc:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
~~~

Ghi platform list và index digest nếu cần. Không nhầm một image local platform cụ thể với toàn bộ image index trên registry.

## 5. Kiểm kê volume

Volume giữ dữ liệu ngoài vòng đời container và thường là tài nguyên có rủi ro cao nhất khi cleanup. Xóa volume có thể xóa database, file upload, dữ liệu lab hoặc backup.

### 5.1. Liệt kê volume

~~~bash
docker volume ls
~~~

Có thể lọc theo driver hoặc label:

~~~bash
docker volume ls --filter driver=local
docker volume ls --filter label=team=platform
docker volume ls --filter dangling=true
~~~

Filter dangling thường giúp tìm volume không được container tham chiếu theo góc nhìn Docker. Đây chỉ là candidate để điều tra, không phải chỉ thị xóa.

### 5.2. Inspect volume

~~~bash
docker volume inspect app-data
~~~

Thông tin thường có:

- Name.
- Driver.
- Mountpoint.
- Scope.
- Labels.
- Options.
- CreatedAt nếu driver cung cấp.

Mountpoint có thể là đường dẫn trên host/daemon hoặc đường dẫn trong môi trường VM. Không truy cập hoặc chỉnh sửa trực tiếp file trong mountpoint khi chưa hiểu storage driver và trạng thái workload.

### 5.3. Tìm container đang tham chiếu volume

Có thể lọc container theo volume:

~~~bash
docker ps -a --filter volume=app-data
~~~

Để kiểm tra chi tiết:

~~~bash
docker inspect api
~~~

Đối chiếu trường Mounts của mọi container liên quan. Cần tính cả container đã dừng, không chỉ container đang chạy.

Một volume có thể được mount bởi nhiều container. Việc một container không hoạt động không có nghĩa volume không còn được workload khác sử dụng.

### 5.4. Named volume và anonymous volume

| Loại | Đặc điểm | Điểm cần lưu ý |
|---|---|---|
| Named volume | Có tên do người vận hành hoặc Compose đặt | Dễ nhận diện và quản lý theo mục đích |
| Anonymous volume | Docker tạo tên định danh tự động | Dễ bị bỏ quên nếu không ghi lại quan hệ |
| Bind mount | Trỏ tới đường dẫn trên host | Không xuất hiện trong docker volume ls như named volume |
| Volume plugin | Được quản lý bởi driver/plugin | Vòng đời và vị trí lưu trữ phụ thuộc plugin |

Compose có thể tạo tên volume có prefix project. Ghi tên thực tế từ Docker, không chỉ ghi logical key trong file Compose.

### 5.5. Bind mount không phải Docker volume

Bind mount ánh xạ một đường dẫn host vào container. Kiểm kê bind mount qua container inspect:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Ghi source, destination, type và read/write mode. Không đưa đường dẫn chứa dữ liệu nhạy cảm vào báo cáo rộng rãi.

Bind mount có thể trỏ tới thư mục source code, thư mục dữ liệu hoặc file cấu hình. Xóa container không đồng nghĩa xóa dữ liệu ở host path.

### 5.6. Ghi nhận dữ liệu và chủ sở hữu

Với mỗi volume, cần xác định:

- Workload hoặc project sở hữu.
- Loại dữ liệu.
- Có chứa dữ liệu production hay không.
- Backup/snapshot gần nhất.
- Retention và yêu cầu lưu trữ.
- Container đang hoặc đã mount.
- Có thể tái tạo dữ liệu từ nguồn khác không.
- Ai phê duyệt nếu cần xóa.

Nếu không biết nội dung hoặc owner của volume, giữ lại và đánh dấu cần điều tra.

## 6. Kiểm kê network

Docker network xác định cách container kết nối với nhau, host và bên ngoài. Network có thể được dùng bởi nhiều container thuộc cùng ứng dụng hoặc được tạo tự động bởi Compose.

### 6.1. Liệt kê network

~~~bash
docker network ls
~~~

Các trường thường gồm:

- NETWORK ID.
- NAME.
- DRIVER.
- SCOPE.

Một số network mặc định:

- bridge: network bridge mặc định trên Linux Docker Engine.
- host: dùng network namespace của host theo semantics nền tảng.
- none: không gắn network thông thường.

Không xóa hoặc cố thay đổi network mặc định như network do người dùng tạo.

### 6.2. Inspect network

~~~bash
docker network inspect app_backend
~~~

Thông tin hữu ích:

- Driver và scope.
- Subnet, gateway và IPAM.
- Labels.
- Internal flag.
- Attachable.
- Containers/endpoints đang tham gia.
- Options.

Địa chỉ IP có thể thay đổi khi container được recreate. Inventory nên ghi endpoint hiện tại như snapshot có timestamp, không coi IP là định danh lâu dài.

### 6.3. Tìm container gắn với network

Inspect network có thể hiển thị danh sách endpoint và container tham gia. Đối chiếu với container inventory để biết service, project và trạng thái.

~~~bash
docker network inspect app_backend
docker ps -a
~~~

Network không có endpoint có thể là network chưa được dùng tại thời điểm kiểm tra. Nó vẫn có thể được khai báo trong project và chờ workload khởi động.

### 6.4. Network do Compose tạo

Compose thường tạo network theo project và có labels nhận diện project. Ghi project name, logical network key và network name thực tế.

~~~bash
docker compose ls
docker compose ps --all
docker network ls
~~~

Một project có thể dùng external network được chia sẻ với project khác. Không đánh dấu network external là tài nguyên riêng của một stack chỉ vì một file Compose tham chiếu nó.

### 6.5. Network không đồng nghĩa với port publish

Network inventory và port mapping là hai góc nhìn khác nhau. Port publish ánh xạ cổng host tới cổng container; nó không tạo một Docker network riêng.

Xem port mapping:

~~~bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
docker inspect --format '{{json .NetworkSettings.Ports}}' api
~~~

Ghi network membership, port binding và host interface nếu cần điều tra exposure.

## 7. Kiểm kê build cache

Build cache lưu kết quả các bước build để lần build sau có thể tái sử dụng. Cache có thể chiếm nhiều dung lượng, đặc biệt khi build nhiều branch, platform hoặc dependency layer.

Build cache không phải image runtime và cũng không phải dữ liệu ứng dụng trong volume. Xóa cache có thể làm build sau chậm hơn nhưng không nên xóa nhầm artifact hoặc dữ liệu runtime.

### 7.1. Xem builder

~~~bash
docker buildx ls
~~~

Kết quả cho biết builder đang có, driver và endpoint. Builder có thể là:

- docker driver gắn với Docker Engine.
- docker-container driver chạy BuildKit container riêng.
- Kubernetes driver.
- Remote builder.

Mỗi builder có thể có cache riêng. Kiểm kê một builder không có nghĩa đã kiểm kê toàn bộ cache của các builder khác.

### 7.2. Inspect builder

~~~bash
docker buildx inspect
docker buildx inspect --bootstrap
docker buildx inspect remote-builder
~~~

Ghi tên builder, driver, endpoint, platform hỗ trợ và trạng thái. Lệnh bootstrap có thể khởi tạo builder hoặc thành phần cần thiết; nếu chỉ muốn kiểm kê read-only, ưu tiên inspect thông thường và chỉ bootstrap khi đã xác định tác động.

### 7.3. Xem dung lượng cache

~~~bash
docker buildx du
docker buildx du --verbose
~~~

Lệnh hiển thị dung lượng cache của builder hiện tại hoặc builder được chỉ định. Tùy phiên bản Buildx và driver, output có thể bao gồm record, kích thước, last used và thông tin reclaimable.

Có thể chỉ định builder:

~~~bash
docker buildx du remote-builder
~~~

Kiểm tra trợ giúp của phiên bản đang dùng nếu option khác nhau:

~~~bash
docker buildx du --help
~~~

### 7.4. Docker system df

~~~bash
docker system df
docker system df -v
~~~

Lệnh cung cấp tổng quan dung lượng Docker sử dụng, thường gồm image, container, local volume và build cache. Chế độ verbose giúp xem chi tiết hơn theo từng đối tượng.

Cần phân biệt:

- Size: kích thước được báo cáo cho đối tượng.
- Shared size: phần dữ liệu dùng chung với đối tượng khác.
- Unique size: phần chỉ thuộc đối tượng đó theo cách Docker tính.
- Reclaimable: dung lượng Docker ước tính có thể thu hồi theo quy tắc của lệnh.

Không cộng size của mọi image để suy ra dung lượng đĩa vật lý; layer có thể được chia sẻ. Reclaimable cũng không phải cam kết rằng xóa đối tượng sẽ an toàn về mặt nghiệp vụ.

### 7.5. Build cache của nhiều builder

Buildx có thể quản lý nhiều builder cùng lúc. Cache của builder remote hoặc Kubernetes có thể nằm ngoài Docker Root Dir local. Ghi riêng:

- Builder name.
- Driver.
- Endpoint.
- Platform.
- Cache usage.
- Last-used information nếu có.
- Owner/project hoặc pipeline.
- Chính sách retention.

Không dùng kết quả docker system df trên local daemon để kết luận cache của remote builder đã được kiểm kê.

### 7.6. Cache mount và cache export/import

Dockerfile có thể dùng BuildKit cache mount cho package manager hoặc compiler. Cache mount có vòng đời thuộc BuildKit builder và không nhất thiết hiển thị như một image hay volume runtime.

Pipeline cũng có thể export/import cache qua registry hoặc backend khác. Nếu dùng external cache, cần kiểm kê nơi lưu cache và retention ở hệ thống đó; docker buildx du trên builder hiện tại không đại diện toàn bộ cache external.

## 8. Tổng quan dung lượng bằng docker system df

docker system df là điểm bắt đầu hữu ích để đánh giá tổng dung lượng Docker đang sử dụng.

~~~bash
docker system df
~~~

Ví dụ output minh họa:

~~~text
TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
Images          18        7         8.2GB     3.1GB (37%)
Containers      12        4         640MB     420MB (65%)
Local Volumes   9         5         12.4GB    1.8GB (14%)
Build Cache     46        0         5.6GB     4.2GB
~~~

Các số liệu trên chỉ minh họa cách đọc, không phải mức sử dụng thực tế.

### 8.1. Active không phải owner hoặc trạng thái nghiệp vụ

Active là cách Docker phân loại đối tượng đang được sử dụng theo logic của lệnh. Nó không xác định ai sở hữu tài nguyên, dữ liệu có giá trị hay retention đã hết hạn.

Một volume được đánh dấu active vì container tham chiếu vẫn có thể chứa dữ liệu cũ cần archive. Một image inactive vẫn có thể là release rollback đã được phê duyệt.

### 8.2. Reclaimable không phải danh sách được phép xóa

Reclaimable là ước tính theo quan hệ lưu trữ của Docker. Trước khi xóa cần kiểm tra owner, backup, rollback requirement, container reference và retention policy.

Đặc biệt, không diễn giải reclaimable của volume như một khuyến nghị xóa dữ liệu.

### 8.3. So sánh theo thời gian

Chụp số liệu định kỳ giúp phát hiện tăng trưởng:

| Ngày | Images | Containers | Volumes | Build cache | Ghi chú |
|---|---:|---:|---:|---:|---|
| Ngày 1 | 7.8 GB | 0.4 GB | 10.2 GB | 3.1 GB | Baseline |
| Ngày 8 | 8.4 GB | 0.6 GB | 10.4 GB | 5.7 GB | Nhiều build branch |
| Ngày 15 | 9.1 GB | 0.9 GB | 10.5 GB | 7.2 GB | Cần xem cache growth |

Số liệu minh họa. Khi so sánh, dùng cùng daemon/context, builder, đơn vị và cách lấy mẫu. Ghi thay đổi lớn như deploy, build pipeline hoặc backup job để giải thích xu hướng.

## 9. Xác định quan hệ giữa các tài nguyên

Inventory hữu ích phải thể hiện mối liên hệ, không chỉ là danh sách độc lập.

Một service có thể có quan hệ:

~~~text
Compose project: catalog
  ├── Service: api
  │    ├── Container: catalog-api-1
  │    ├── Image: registry.example.com/catalog/api@sha256:...
  │    ├── Network: catalog_frontend
  │    ├── Network: catalog_backend
  │    └── Volume: catalog_uploads
  └── Service: database
       ├── Container: catalog-db-1
       ├── Image: postgres:17
       ├── Network: catalog_backend
       └── Volume: catalog_database
~~~

### 9.1. Liên kết container với image

Dùng inspect container để lấy image ID; đối chiếu image ID với image inventory. Không chỉ so tên tag vì tag có thể thay đổi.

### 9.2. Liên kết container với volume

Đọc Mounts từ inspect. Ghi volume name hoặc bind source, destination, read/write và container ID.

### 9.3. Liên kết container với network

Đọc NetworkSettings.Networks hoặc inspect network. Ghi network name, endpoint và container ID.

### 9.4. Liên kết project với labels

Compose labels giúp nhóm tài nguyên theo project/service. Với tài nguyên tạo thủ công, labels do người vận hành đặt có thể giúp xác định owner, environment và purpose.

Không giả định tất cả tài nguyên đều có labels. Nếu thiếu owner, ghi unknown và yêu cầu xác minh.

## 10. Quy ước đặt tên và labels cho inventory

Một môi trường có quy ước naming/label nhất quán sẽ dễ kiểm kê và bảo trì hơn.

Các nhãn có thể cân nhắc:

- owner: nhóm chịu trách nhiệm.
- team: đơn vị sở hữu.
- project: project hoặc ứng dụng.
- environment: dev, test, staging, production.
- purpose: api, database, cache, test-data, build.
- managed-by: compose, pipeline hoặc công cụ quản lý.
- created-by: người hoặc automation tạo.
- expires-at: thời điểm tài nguyên tạm thời hết hạn.
- retention: thời gian hoặc chính sách giữ lại.
- data-classification: mức phân loại dữ liệu theo quy định nội bộ.

Ví dụ:

~~~bash
docker run -d \
  --name catalog-api \
  --label owner=platform \
  --label project=catalog \
  --label environment=staging \
  --label purpose=api \
  --label managed-by=compose \
  example/catalog-api:1.0
~~~

Label giúp truy vấn và phân nhóm, nhưng bản thân nó không tự động bảo vệ dữ liệu hay thực thi retention. Cần có quy trình cập nhật label và kiểm tra tính chính xác.

### 10.1. Tài nguyên tạm thời nên có hạn dùng

Container lab, volume thử nghiệm và network tạm thời nên có owner và expires-at. Khi kiểm kê, tài nguyên đã quá hạn có thể được đưa vào danh sách review.

Không tự động xóa chỉ dựa trên ngày hết hạn nếu dữ liệu hoặc trạng thái chưa được xác nhận. Expiration là tín hiệu để review theo chính sách.

### 10.2. Nhãn không thay thế registry hoặc CMDB

Label có thể giúp nhóm tài nguyên trong Docker daemon, nhưng không thay thế inventory doanh nghiệp hoặc hệ thống quản lý cấu hình. Các tài nguyên remote, cloud volume, registry artifact và external cache có thể nằm ngoài phạm vi Docker labels.

## 11. Tài nguyên thuộc Compose project và tài nguyên dùng chung

Một số tài nguyên được Compose tạo theo project name; một số được khai báo external và chia sẻ giữa nhiều project.

### 11.1. Liệt kê project

~~~bash
docker compose ls
~~~

Kết hợp với:

~~~bash
docker compose ps --all
~~~

Lệnh cần chạy trong đúng context và project scope. Compose project có thể được tạo từ nhiều file hoặc với project name override, vì vậy ghi lại file/config revision nếu cần truy xuất.

### 11.2. External volume và network

Trong Compose, tài nguyên khai báo external được quản lý ngoài vòng đời project. Compose không tạo hoặc xóa chúng như tài nguyên nội bộ project theo cùng cách.

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - shared-data:/var/lib/app
    networks:
      - shared-backend

volumes:
  shared-data:
    external: true

networks:
  shared-backend:
    external: true
~~~

Inventory phải xác định owner của external volume/network và các project cùng sử dụng. Không gắn tài nguyên dùng chung với một project duy nhất nếu chưa xác minh.

### 11.3. Project đã ngừng nhưng tài nguyên còn lại

Khi một project được dừng hoặc xóa container, volume có thể vẫn tồn tại. Network hoặc image cũng có thể được giữ lại. Điều này có thể là chủ đích để bảo toàn dữ liệu hoặc tái triển khai nhanh.

Không dùng trạng thái project hiện tại để kết luận tất cả tài nguyên mang prefix project đều có thể xóa.

## 12. Kiểm kê storage và vị trí dữ liệu

Dung lượng Docker có thể phân tán ở image layers, container writable layers, volumes và BuildKit cache.

### 12.1. Image layers

Các layer image thường bất biến và có thể chia sẻ giữa nhiều image. Docker quản lý content store và storage driver. Kích thước hiển thị trong image ls không nhất thiết bằng lượng đĩa tăng thêm nếu xóa một image.

### 12.2. Container writable layer

Mỗi container có writable layer. Dữ liệu ghi vào filesystem container thường mất khi container bị xóa, trừ khi được ghi vào volume hoặc bind mount.

Trong inventory, ghi nhận container có writable layer đáng kể hoặc workload có thể lưu dữ liệu không đúng vị trí.

### 12.3. Volume storage

Volume thường chứa dữ liệu bền vững. Driver có thể là local hoặc plugin bên ngoài. Mountpoint không luôn phản ánh đầy đủ nơi dữ liệu vật lý được lưu, nhất là trên Docker Desktop hoặc volume plugin.

### 12.4. Build cache storage

BuildKit cache giữ kết quả build và có thể được quản lý riêng theo builder. Cache có thể chứa artifact trung gian hoặc dữ liệu build cần bảo vệ theo chính sách tổ chức.

Không coi cache là dữ liệu ứng dụng, nhưng cũng không mặc định mọi cache đều có thể xóa ngay; xóa có thể ảnh hưởng pipeline, tốc độ build và chi phí tải dependency.

### 12.5. Dung lượng host và dung lượng Docker

Trên Linux, Docker Root Dir thường cho biết thư mục quản lý dữ liệu daemon. Trên Docker Desktop, dữ liệu Linux daemon nằm trong VM storage. Với remote daemon, dữ liệu thuộc máy chủ từ xa.

Không dùng công cụ filesystem host để đo một đường dẫn không thuộc daemon đang kiểm kê. Ghi rõ nguồn đo và môi trường.

## 13. Tạo inventory chuẩn hóa

Một bảng inventory tối thiểu nên có các cột:

| Trường | Mục đích |
|---|---|
| Context/daemon | Xác định phạm vi |
| Resource type | Container, image, volume, network, cache |
| Resource ID | Định danh ổn định |
| Name/reference | Tên dễ đọc hoặc tag |
| Owner/project | Nhóm hoặc workload sở hữu |
| Environment | Môi trường |
| Status | Trạng thái hiện tại |
| Created/last used | Tuổi tài nguyên hoặc lần dùng gần nhất nếu có |
| References | Container/service/project liên quan |
| Size/usage | Dung lượng hoặc số liệu được công cụ báo |
| Data/purpose | Mục đích và loại dữ liệu |
| Retention/expiry | Chính sách giữ lại |
| Evidence | Lệnh và thời điểm thu thập |
| Review decision | Keep, investigate, cleanup candidate |

### 13.1. Ví dụ inventory tổng hợp

| Type | Name/ID | Owner | Reference | Status | Size/usage | Decision |
|---|---|---|---|---|---|---|
| Container | catalog-api-1 | catalog | api image, frontend network | Running | Writable layer nhỏ | Keep |
| Container | old-migration | catalog | image 1.8.0 | Exited | Writable layer có dữ liệu | Investigate |
| Image | catalog-api:2.1 | catalog | catalog-api-1 | In use | 420 MB reported | Keep |
| Image | test-api:branch-17 | unknown | Chưa thấy container reference | Local only | 310 MB | Investigate |
| Volume | catalog_database | catalog | catalog-db-1 | Mounted | 8.4 GB | Keep |
| Volume | old-lab-data | unknown | Chưa thấy reference | Unreferenced | 1.2 GB | Investigate |
| Network | catalog_backend | catalog | api, database | Active endpoints | N/A | Keep |
| Cache | builder-default | CI | nhiều build record | Used recently | 3.6 GB | Review policy |

Các tên và số liệu chỉ minh họa. “Chưa thấy reference” là kết quả kiểm tra tại một thời điểm, không tự động là quyết định xóa.

### 13.2. Ghi evidence cho mỗi lần kiểm kê

Mỗi inventory nên ghi:

- Ngày giờ và timezone.
- Người hoặc automation thu thập.
- Docker context.
- Daemon endpoint hoặc định danh môi trường.
- Builder được kiểm tra.
- Phiên bản Docker/Buildx.
- Các lệnh đã chạy.
- Phạm vi không truy cập được.
- Dữ liệu đã redaction.
- Hash hoặc vị trí lưu bản snapshot nếu cần.

Nếu inventory được chạy định kỳ, giữ lịch sử để phát hiện tài nguyên tăng nhanh hoặc owner thay đổi.

## 14. Quy trình kiểm kê theo thứ tự

Có thể thực hiện theo quy trình sau để tránh bỏ sót:

### Bước 1: Chốt phạm vi

Xác định context, daemon, host/VM, builder và quyền truy cập. Ghi thời điểm bắt đầu.

### Bước 2: Tổng quan dung lượng

~~~bash
docker system df
docker system df -v
~~~

Lưu output để làm baseline. Không chạy prune.

### Bước 3: Container

~~~bash
docker ps -a --no-trunc
~~~

Phân loại trạng thái, owner, project, image reference, mounts và networks.

### Bước 4: Image

~~~bash
docker image ls -a --digests --no-trunc
~~~

Đối chiếu image ID/digest với container và registry.

### Bước 5: Volume

~~~bash
docker volume ls
~~~

Inspect volume và tìm container tham chiếu. Xác định data owner và backup status.

### Bước 6: Network

~~~bash
docker network ls
~~~

Inspect network, endpoint và project/owner. Ghi external/shared network.

### Bước 7: Builder và build cache

~~~bash
docker buildx ls
docker buildx du --verbose
~~~

Kiểm tra từng builder có liên quan, ghi cache size và last-used information nếu có.

### Bước 8: Chuẩn hóa inventory

Gộp thông tin theo ID/context và liên kết các resource. Không gộp hai resource cùng tên từ hai context khác nhau.

### Bước 9: Đánh dấu điểm chưa rõ

Tài nguyên thiếu owner, không có reference hoặc có dữ liệu không rõ nguồn gốc được đưa vào nhóm investigate. Không xóa trong giai đoạn kiểm kê.

### Bước 10: Review cùng owner

Chuyển danh sách candidate cho owner hoặc người chịu trách nhiệm xác nhận retention, backup và cleanup window.

## 15. Script thu thập thông tin ở mức read-only

Có thể lưu output của các lệnh liệt kê vào thư mục evidence riêng. Ví dụ trên shell Bash:

~~~bash
mkdir -p docker-inventory

date -Is > docker-inventory/collected-at.txt
docker context show > docker-inventory/context-current.txt
docker context ls > docker-inventory/contexts.txt
docker version > docker-inventory/docker-version.txt
docker info > docker-inventory/docker-info.txt

docker system df -v > docker-inventory/system-df.txt
docker ps -a --no-trunc > docker-inventory/containers.txt
docker image ls -a --digests --no-trunc > docker-inventory/images.txt
docker volume ls > docker-inventory/volumes.txt
docker network ls > docker-inventory/networks.txt

docker buildx ls > docker-inventory/builders.txt
docker buildx du --verbose > docker-inventory/build-cache.txt
~~~

Các lệnh trên chủ yếu truy vấn trạng thái; một số môi trường hoặc builder có thể không hỗ trợ mọi lệnh. Nếu một lệnh thất bại, ghi lỗi và phạm vi chưa kiểm kê thay vì bỏ qua mà không chú thích.

### 15.1. Kiểm tra context trước khi chạy script

Script không tự động lặp qua mọi context. Trước khi chạy, xác nhận context hiện tại và quyền truy cập. Nếu cần kiểm kê nhiều context, chạy từng phạm vi riêng và đặt tên evidence theo context.

### 15.2. Output có thể chứa thông tin nhạy cảm

docker info, inspect và context metadata có thể chứa hostname, path, network range, environment hoặc endpoint. Bảo vệ thư mục evidence, chỉ chia sẻ các trường cần thiết và redaction trước khi gửi ra ngoài nhóm.

### 15.3. Lệnh read-only vẫn có thể có tác động vận hành nhỏ

Một số lệnh inspect hoặc Buildx có thể gọi daemon/builder và tạo tải truy vấn nhỏ. Không chạy lặp với tần suất quá cao trên hệ thống bận. Lệnh buildx inspect --bootstrap có thể khởi tạo builder, vì vậy không đưa vào script kiểm kê thuần read-only mặc định.

## 16. Phân loại kết quả sau kiểm kê

Sau khi thu thập, không đưa tất cả tài nguyên vào một danh sách xóa. Phân loại theo mức độ chắc chắn:

| Nhóm | Điều kiện | Bước tiếp theo |
|---|---|---|
| In use | Có workload hoặc container đang tham chiếu | Giữ và ghi owner |
| Retained | Được giữ theo rollback, backup hoặc retention | Giữ đến thời điểm review |
| Unreferenced | Chưa thấy tham chiếu trong phạm vi đã kiểm tra | Xác minh owner và purpose |
| Expired candidate | Đã quá hạn theo label/policy | Yêu cầu owner xác nhận |
| Unknown | Không rõ owner hoặc mục đích | Điều tra, không xóa |
| Cleanup approved | Có xác nhận owner, backup và change window | Chuyển sang quy trình cleanup riêng |

### 16.1. Unused không có nghĩa là không cần

Một image có thể được giữ để rollback. Một volume không mount bởi container hiện tại có thể là bản backup. Một network rỗng có thể được tạo trước cho lần deploy tiếp theo. Build cache có thể giúp CI tránh tải lại dependency.

Inventory chỉ phản ánh trạng thái tại thời điểm thu thập. Quyết định giữ/xóa cần kết hợp chính sách và hiểu biết của owner.

### 16.2. Candidate cần bằng chứng bổ sung

Với mỗi candidate, ghi câu hỏi còn mở:

- Có owner nào xác nhận không?
- Có container đã dừng tham chiếu không?
- Có backup hoặc archive không?
- Có nằm trong rollback window không?
- Có pipeline hoặc scheduled job sẽ dùng không?
- Có external system phụ thuộc network/volume không?
- Có thể tái tạo với chi phí chấp nhận được không?

## 17. Những lệnh cần phân biệt với kiểm kê

Một số lệnh thường xuất hiện trong tài liệu bảo trì nhưng có thể xóa tài nguyên.

| Lệnh | Tác động chính | Có dùng trong inventory thuần read-only? |
|---|---|---|
| docker ps -a | Liệt kê container | Có |
| docker image ls | Liệt kê image | Có |
| docker volume ls | Liệt kê volume | Có |
| docker network ls | Liệt kê network | Có |
| docker system df -v | Báo cáo dung lượng | Có |
| docker buildx du | Báo cáo build cache | Có |
| docker inspect | Đọc metadata | Có |
| docker container prune | Xóa container dừng theo filter | Không |
| docker image prune | Xóa image theo filter | Không |
| docker volume prune | Xóa volume không được tham chiếu theo phạm vi lệnh | Không |
| docker network prune | Xóa network không được dùng | Không |
| docker builder prune | Xóa build cache | Không |
| docker system prune | Xóa nhiều nhóm tài nguyên theo option | Không |

### 17.1. Không dùng prune làm công cụ kiểm kê

Prune thực hiện xóa theo điều kiện của Docker. Nó không hỏi owner, không hiểu ý nghĩa dữ liệu nghiệp vụ và không biết rollback requirement của nhóm.

Chỉ chạy cleanup sau khi có inventory, owner confirmation, backup/retention review và kế hoạch phục hồi.

### 17.2. Đọc kỹ filter và mặc định

Các lệnh prune có thể có filter theo thời gian hoặc label. Cách hiểu filter và phạm vi thay đổi tùy loại tài nguyên và phiên bản. Trước cleanup, đọc help của đúng lệnh và xác nhận đối tượng mục tiêu bằng inventory.

Không dùng lệnh prune rộng trên production hoặc môi trường dùng chung chỉ để giải phóng dung lượng nhanh.

## 18. Sai lầm thường gặp khi kiểm kê

**Chỉ dùng docker ps.** Lệnh mặc định bỏ container đã dừng. Dùng -a để xem toàn bộ container trong daemon.

**Chỉ xem image đang chạy.** Image có thể được container đã dừng tham chiếu hoặc được giữ cho rollback. Đối chiếu container và image ID.

**Coi dangling image là vô dụng.** Dangling là trạng thái tag, không phải quyết định nghiệp vụ. Kiểm tra history và retention.

**Coi volume không được mount là rác.** Volume có thể là backup, dữ liệu archive hoặc phục vụ workflow định kỳ. Xác minh owner và purpose.

**Bỏ qua bind mount.** Bind mount không xuất hiện như named volume. Kiểm tra Mounts của container.

**Coi network rỗng là có thể xóa.** Network có thể được giữ cho deployment hoặc project chưa khởi động. Kiểm tra labels và Compose config.

**Chỉ kiểm tra builder mặc định.** Remote hoặc container builder có cache riêng. Liệt kê Buildx builders và kiểm tra từng builder.

**Cộng size của các image.** Layer được chia sẻ nên tổng hiển thị có thể không bằng dung lượng vật lý có thể thu hồi.

**Nhầm build cache với volume dữ liệu.** Cache và volume có vòng đời, mức độ quan trọng và phương pháp quản lý khác nhau.

**Quên Docker context.** Kết quả có thể thuộc remote daemon hoặc Linux VM, không phải host mà người vận hành đang dùng.

**Chạy prune trước khi lưu inventory.** Có thể làm mất container metadata, image rollback, volume hoặc cache cần thiết.

**Không ghi thời điểm và nguồn.** Inventory cũ hoặc không rõ context không đủ để làm căn cứ cleanup.

## 19. Bài thực hành: kiểm kê một project Docker thử nghiệm

Bài lab tạo các tài nguyên riêng biệt để thực hành nhận diện container, image, volume, network và build cache. Chỉ dùng tên có tiền tố lab-inventory để tránh nhầm với tài nguyên khác.

### 19.1. Xác nhận context

~~~bash
docker context show
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Ghi context và platform vào phiếu lab.

### 19.2. Tạo volume và network thử nghiệm

~~~bash
docker volume create lab-inventory-data
docker network create lab-inventory-net
~~~

Inspect:

~~~bash
docker volume inspect lab-inventory-data
docker network inspect lab-inventory-net
~~~

### 19.3. Tạo container thử nghiệm

~~~bash
docker run -d \
  --name lab-inventory-web \
  --label project=lab-inventory \
  --label purpose=inventory-practice \
  --network lab-inventory-net \
  -v lab-inventory-data:/usr/share/nginx/html \
  nginx:alpine
~~~

Liệt kê và inspect:

~~~bash
docker ps -a --filter name=lab-inventory
docker inspect lab-inventory-web
~~~

Xác định image ID, volume mount, network endpoint, labels và trạng thái container.

### 19.4. Kiểm kê image và dung lượng

~~~bash
docker image ls -a --digests
docker system df -v
~~~

Ghi image nginx:alpine, layer sharing và dung lượng được báo. Không suy luận rằng xóa tag sẽ thu hồi toàn bộ size.

### 19.5. Kiểm tra build cache

Tạo một builder inventory nếu môi trường đã có builder phù hợp; không cần thay đổi builder production chỉ để làm lab. Kiểm tra:

~~~bash
docker buildx ls
docker buildx du --verbose
~~~

Ghi builder name và cache usage. Nếu không có builder hoặc cache record, ghi rõ kết quả thay vì tạo thêm builder ngoài phạm vi lab.

### 19.6. Lập inventory

Điền các trường:

~~~text
Context:
Container ID:
Container name:
Container status:
Image reference:
Image ID/digest:
Volume name:
Volume mount destination:
Network name:
Network driver:
Labels:
Builder:
Build cache usage:
Collected at:
Owner:
Decision: Keep / Investigate
~~~

Trong lab này, các tài nguyên được giữ tới bước dọn lab. Không đưa tài nguyên production vào bảng thử nghiệm.

### 19.7. Dọn đúng tài nguyên lab

Sau khi hoàn tất và xác nhận không cần dữ liệu lab:

~~~bash
docker rm -f lab-inventory-web
docker volume rm lab-inventory-data
docker network rm lab-inventory-net
~~~

Chỉ xóa đúng các tài nguyên do bài lab tạo. Không chạy docker system prune hoặc docker builder prune để dọn toàn daemon.

## 20. Mẫu báo cáo kiểm kê định kỳ

Có thể dùng mẫu sau cho máy phát triển hoặc daemon dùng chung:

~~~text
DOCKER RESOURCE INVENTORY

Collected at:
Operator/automation:
Context:
Daemon endpoint:
Docker Engine version:
Docker CLI version:
OS/architecture:
Docker Root Dir:
Builder(s):

SUMMARY
- Containers: running / stopped / total
- Images: repositories / tags / total size reported
- Volumes: total / referenced / unreferenced candidates
- Networks: total / built-in / custom / external
- Build cache: builder name / usage / reclaimable
- System df snapshot:
- Host or VM disk information:

CONTAINER REVIEW
- ID:
- Name:
- Project/service:
- Image ID:
- Status:
- Created/started:
- Mounts:
- Networks:
- Owner:
- Decision:

IMAGE REVIEW
- Repository/tag:
- Digest:
- Image ID:
- Platform:
- Referencing containers:
- Created:
- Size/shared/unique:
- Retention:
- Decision:

VOLUME REVIEW
- Name:
- Driver:
- Labels:
- Mount references:
- Data purpose:
- Backup/snapshot:
- Owner:
- Retention:
- Decision:

NETWORK REVIEW
- Name:
- Driver/scope:
- Labels:
- Endpoints:
- Project/owner:
- External/shared:
- Decision:

BUILD CACHE REVIEW
- Builder:
- Driver/endpoint:
- Platform:
- Cache usage:
- Last used:
- Reclaimable:
- Pipeline/owner:
- Retention:
- Decision:

UNKNOWN OR FOLLOW-UP
- Resource:
- Missing information:
- Responsible owner:
- Review deadline:

CLEANUP APPROVAL
- Approved resources:
- Owner confirmation:
- Backup verification:
- Change reference:
- Execution window:
- Rollback/recovery plan:
~~~

Không điền thông tin suy đoán. Nếu không có dữ liệu hoặc công cụ không hỗ trợ trường đó, ghi unavailable hoặc not collected kèm lý do.

## 21. Checklist kiểm kê trước bảo trì

- [ ] Đã xác nhận Docker context và daemon endpoint.
- [ ] Đã ghi OS, architecture, Docker Engine version và Docker Root Dir.
- [ ] Đã xác định môi trường local, remote, rootless hoặc Docker Desktop VM.
- [ ] Đã chạy docker system df và lưu baseline.
- [ ] Đã liệt kê toàn bộ container bằng docker ps -a.
- [ ] Đã phân loại Running, Exited, Created, Restarting và trạng thái khác.
- [ ] Đã ghi container ID, owner, project, image, mounts và networks.
- [ ] Đã liệt kê image, digest, image ID và platform.
- [ ] Đã đối chiếu image với cả container đang chạy và container đã dừng.
- [ ] Đã liệt kê và inspect volume.
- [ ] Đã kiểm tra container references của volume.
- [ ] Đã nhận diện bind mount ngoài docker volume ls.
- [ ] Đã ghi purpose, data owner, backup và retention của volume.
- [ ] Đã liệt kê và inspect network.
- [ ] Đã xác định endpoint, project, external/shared network và owner.
- [ ] Đã liệt kê Buildx builder và kiểm tra cache theo từng builder liên quan.
- [ ] Đã phân biệt cache local, remote và external cache.
- [ ] Đã ghi size, shared size, unique size và reclaimable đúng ngữ cảnh.
- [ ] Đã chuẩn hóa inventory theo context và resource ID.
- [ ] Đã đánh dấu tài nguyên unknown/unreferenced để điều tra.
- [ ] Đã bảo vệ output có hostname, path, environment hoặc secret.
- [ ] Chưa chạy lệnh prune/rm trong giai đoạn kiểm kê.
- [ ] Đã chuyển candidate cho owner review trước khi lập kế hoạch cleanup.

## 22. Kết luận

Kiểm kê container, image, volume, network và build cache là nền tảng để giữ môi trường Docker ổn định và có thể bảo trì. Bắt đầu bằng việc xác định context, daemon và builder, sau đó thu thập danh sách đầy đủ gồm cả container đã dừng, image có thể được tham chiếu, volume, bind mount, network và cache. Dùng inspect để xác định mối liên hệ, system df và buildx du để hiểu dung lượng, đồng thời ghi owner, purpose, retention và thời điểm thu thập.

Kết quả inventory cần phân biệt tài nguyên đang được sử dụng, tài nguyên được giữ có chủ đích, candidate chưa thấy tham chiếu và tài nguyên chưa rõ owner. Trạng thái unreferenced hoặc reclaimable chỉ là tín hiệu cần review, không phải lệnh xóa. Khi inventory có đủ bằng chứng và owner xác nhận, nhóm mới có cơ sở lập kế hoạch cleanup riêng, bảo vệ dữ liệu volume và giữ lại artifact cần cho rollback hoặc tái lập môi trường.
