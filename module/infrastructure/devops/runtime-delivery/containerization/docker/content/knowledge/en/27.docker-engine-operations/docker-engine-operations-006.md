# Phân biệt dọn container, image, volume, network và build cache

Một Docker host có thể dần hết dung lượng dù không chạy thêm ứng dụng: container đã dừng vẫn còn, image cũ không dùng nữa, nhiều lớp build cache tích lũy sau các lần build, network thí nghiệm chưa được dọn, và các volume chứa dữ liệu đã bị bỏ quên. Khi thấy ổ đĩa gần đầy, không ít người dùng chạy ngay `docker system prune -a --volumes`. Đây là **cách xử lý rủi ro cao**: lệnh có thể dọn hàng loạt tài nguyên trên Docker Engine đang dùng chung, trong khi chưa biết dữ liệu nào còn cần khôi phục.

Trong chương **Vận hành Docker Engine** thuộc module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, bài này giúp bạn **nhận diện và dọn đúng loại đối tượng**, hiểu khi nào chúng còn được tham chiếu, khi nào được xem là unused/dangling và **tác động của từng lệnh xóa**. Kiến thức liên kết image/layers, vòng đời container, volume dữ liệu bền, mạng Docker, Dockerfile/BuildKit/Buildx và Compose, đồng thời xem xét bảo mật, bảo toàn dữ liệu và hiệu suất build.

**Tư duy cốt lõi:** trước khi dọn, phải hỏi **“Tôi đang xóa đối tượng gì, đối tượng này được ai sử dụng và dữ liệu nào sẽ không thể phục hồi?”**. `prune` không phải lệnh “xóa rác vô hại”; nó là một chính sách thu gom tài nguyên theo tiêu chí mà Docker Engine/Builder xác định ở thời điểm thực thi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **container**, **image**, **named/anonymous volume**, **network** và **BuildKit build cache** theo vòng đời và cách tham chiếu.
2. Sử dụng `docker ps -a`, `docker image ls`, `docker volume ls`, `docker network ls`, `docker system df -v`, `docker buildx du` để kiểm kê trước khi xóa.
3. Giải thích khác biệt giữa **stopped**, **unused**, **dangling**, **reclaimable** và tài nguyên **đang được tham chiếu bởi container đã dừng**.
4. Chọn đúng các lệnh `docker container rm/prune`, `docker image rm/prune`, `docker volume rm/prune`, `docker network rm/prune` và `docker builder/buildx prune`.
5. Phân tích chính xác các mức tác động của `docker system prune`, `-a`, `--volumes` và `--force`.
6. Hiểu vì sao xóa một container có thể làm image/volume/network trở thành đối tượng đủ điều kiện dọn trong bước sau.
7. Phân biệt `docker compose down`, `down -v`, `down --rmi` và việc dọn BuildKit cache nằm **ngoài phạm vi một project Compose**.
8. Thiết kế quy trình cleanup có inventory, owner, backup, ngưỡng dung lượng và xác nhận trước thao tác phá hủy.
9. Thực hiện lab riêng biệt, không xóa nhầm image, container hay volume thuộc workload khác trên cùng Engine.
10. Chẩn đoán vì sao dung lượng không giảm nhiều sau khi prune, hoặc vì sao một object chưa được xóa.

## 1. Năm loại tài nguyên, năm ý nghĩa khác nhau

Docker sử dụng một số loại đối tượng tồn tại độc lập nhưng liên hệ với nhau:

~~~mermaid
flowchart TD
    I["Image\nlayers + config"] --> C1["Container running\nwritable layer"]
    I --> C2["Container stopped\nvẫn tham chiếu image"]
    V["Docker named / anonymous volume\nstorage độc lập"] --- C1
    V --- C2
    N["Docker network\nendpoints/DNS/config"] --- C1
    N --- C2
    B["BuildKit build cache\nrecords, snapshots, cache mounts"] -.->|"giúp build nhanh hơn"| I
    C1 --> L["Logs, runtime state\nvòng đời container"]
~~~

Sơ đồ là **mô hình khái niệm**: build cache có thể chia sẻ dữ liệu/layers với image và Docker Engine có cách quản lý content store tùy backend. Không giả định mọi ô trên sơ đồ có một thư mục vật lý hoặc luôn chiếm dung lượng độc lập.

| Đối tượng | Ví dụ | Dữ liệu/ý nghĩa chính | Thao tác dọn đích danh |
| --- | --- | --- | --- |
| **Container** | `api-1`, container ID | Process config, writable layer, logs, runtime metadata | `docker rm` |
| **Image** | `myapi:1.2`, image ID/digest | Filesystem layers + cấu hình dùng để tạo container | `docker image rm` |
| **Volume** | `db-data`, anonymous volume ID | Dữ liệu sống độc lập với writable layer | `docker volume rm` |
| **Network** | `project_default`, `my-bridge` | Cấu hình kết nối, IPAM, network endpoints | `docker network rm` |
| **Build cache** | BuildKit cache records | Snapshot/layer/cache mount phục vụ tăng tốc build | `docker builder prune` / `docker buildx prune` |

**Không được đánh đồng:** xóa image không tự xóa dữ liệu trong named volume; xóa container không mặc nhiên xóa image; xóa build cache không giống xóa volumes; xóa network không xóa image. Ngược lại, một lệnh tổng hợp có thể **tác động nhiều nhóm cùng lúc**.

### 1.1. Container writable layer khác volume dữ liệu bền

Khi một container ghi vào đường dẫn không được mount thành volume/bind mount, dữ liệu thường nằm trong **writable layer riêng của container**. Xóa container có thể làm mất lớp dữ liệu đó; một container khác tạo từ cùng image **không thừa hưởng** nội dung đã ghi ở writable layer.

Nếu container ghi vào `/var/lib/postgresql/data` trên named volume, dữ liệu tồn tại ở volume đó và có thể sống tiếp sau khi container bị xóa. Tuy nhiên, việc xóa **chính volume** sẽ loại bỏ dữ liệu do Docker quản lý ở volume đó; nếu không có bản sao/backup, thường không thể phục hồi.

**Bind mount** (ví dụ `./db:/var/lib/postgresql/data`) là dữ liệu ở đường dẫn host/VM chứ không phải Docker-managed volume. Các lệnh `docker volume prune` không có nhiệm vụ xóa thư mục bind mount trên host; nhưng các thao tác thủ công trên host và lifecycle ứng dụng vẫn có thể làm mất dữ liệu.

### 1.2. Image tag không phải một bản sao dung lượng riêng

Image có thể có nhiều tags cùng trỏ đến một image ID/layers. Nếu bạn xóa một tag bằng `docker image rm myapi:old`, Docker có thể **chỉ untag**, còn bytes được tham chiếu từ tag khác hoặc container khác vẫn tồn tại. Thông báo `Untagged` và `Deleted` trong output có ý nghĩa khác nhau.

Một image có nhiều layers chia sẻ với images khác. Vì vậy số dung lượng “SIZE” của các images **không được cộng thẳng** để suy lượng disk có thể thu hồi.

### 1.3. Network không phải một nơi lưu database

Một user-defined bridge network chủ yếu quản lý kết nối/DNS/endpoints. Xóa một network không dùng có thể thu hồi ít dung lượng, nhưng nếu vẫn có container cần network thì Docker thường từ chối remove. Không xóa `bridge`, `host`, `none` mặc định như thể chúng là mạng thí nghiệm dùng xong có thể dọn.

### 1.4. Build cache không phải image runtime

BuildKit cache lưu lại kết quả các bước build (cache records/snapshots) để lần build sau không phải chạy lại toàn bộ. Cache có thể bao gồm:

- Cache của `RUN` và `COPY`, các snapshot phục vụ layer reuse.
- Dữ liệu tạm của build source/git checkout theo BuildKit.
- `RUN --mount=type=cache` dùng giữ package cache giữa các lần build.
- Records của Dockerfile frontend/internal helper tùy builder.

Xóa cache thường **không làm mất dữ liệu ứng dụng trong named volume**, nhưng có thể khiến build sau chậm đi và tải lại nhiều dependencies. Nếu CI dựa vào builder cache, dung lượng vừa thu hồi có thể được dùng lại nhanh chóng.

## 2. Ba từ khóa dễ gây hiểu nhầm: stopped, unused, dangling

### 2.1. Stopped container vẫn là container đang tồn tại

~~~bash
docker ps
docker ps -a
docker ps -a --filter status=exited
docker ps -a --filter status=created
~~~

`docker ps` mặc định hiển thị containers đang chạy; `docker ps -a` còn hiển thị containers đã thoát/dừng. Một stopped container **vẫn có thể giữ tham chiếu tới image và volume**, do đó:

- Image mà nó dùng có thể không đủ điều kiện `docker image prune -a`.
- Named/anonymous volume mà nó tham chiếu có thể không đủ điều kiện volume prune.
- Container metadata, writable layer và logs của nó vẫn có thể chiếm dung lượng.

**Lưu ý:** không xóa một stopped container chỉ vì nó không chạy. Nó có thể là dữ liệu phân tích sự cố, batch job result, one-off migration cần audit, hoặc container dự kiến `docker start` lại.

### 2.2. Unused là không còn được tham chiếu theo quy tắc của lệnh

Từ `unused` có tiêu chí **khác nhau theo đối tượng**:

| Đối tượng | Ý nghĩa thường dùng |
| --- | --- |
| Container | Không có trạng thái running; `container prune` xét các containers đã dừng |
| Image | Không được container nào tham chiếu; `image prune -a` xét image không dùng |
| Volume | Không được container nào tham chiếu; mặc định `volume prune` chỉ xét anonymous volumes |
| Network | Không có container sử dụng kết nối của network, theo semantics Docker Engine |
| Build cache | Cache records không còn được builder giữ ở trạng thái đang sử dụng/được bảo vệ theo GC |

Một stopped container có thể làm volume/image **vẫn là referenced**, dù không có process nào đang dùng dữ liệu ấy.

### 2.3. Dangling image là một trường hợp hẹp hơn unused image

Trong hướng dẫn dọn image, **dangling** là image không có tag hữu ích và không được container tham chiếu, thường xuất hiện sau các lần build/re-tag. Còn **unused image** có thể vẫn mang tag như `myapp:old-release` nhưng hiện không container nào sử dụng.

~~~bash
docker image ls
docker image ls --filter dangling=true
docker image ls --filter dangling=false
~~~

**Quan trọng:** `docker image prune` mặc định dọn dangling images; `-a` mở rộng tới **all unused images**, kể cả ones có tag. Một tagged image đang được giữ cho rollback có thể trở thành đối tượng bị xóa bởi `-a` nếu không container nào tham chiếu.

## 3. Kiểm kê an toàn trước khi đụng tới prune

Một bộ lệnh **chỉ đọc** nên được thực hiện trước tiên:

~~~bash
docker context show
docker info --format '{{.Name}} {{.OperatingSystem}}'
docker ps -a
docker image ls --digests
docker volume ls
docker network ls
docker system df
docker system df -v
docker buildx ls
docker buildx du
~~~

Các lệnh này giúp trả lời: bạn đang kết nối tới **Docker Engine nào**, có bao nhiêu containers/volumes/images/cache records, dung lượng nào được đánh dấu reclaimable. Việc kiểm tra `docker context show` quan trọng khi cùng máy quản lý local Docker Desktop, remote Docker host hoặc môi trường CI.

**Không suy ra “RECLAIMABLE = chắc chắn an toàn để xóa”.** Reclaimable chỉ phản ánh điều kiện của Docker đối với objects được tham chiếu và dung lượng, **không biết** image nào cần rollback hoặc volume nào chứa dữ liệu chưa backup.

### 3.1. docker system df -v có ích nhưng không toàn năng

~~~bash
docker system df -v
~~~

Thông tin có thể gồm:

- Images: total/active/size/reclaimable; chi tiết shared/unique sizes.
- Containers: container count, writable-layer sizes và trạng thái liên quan.
- Local volumes: tổng dung lượng và reference counts.
- Build cache: cache entries và dung lượng.

Giá trị thay đổi theo Docker version, image store (classic/containerd), BuildKit driver, backend storage và khả năng thống kê. `df` không phải kế toán đầy đủ cho OS: log files, volume bind mounts, host filesystem snapshots, registry storage và các processes khác vẫn có thể chiếm disk ngoài con số hiển thị.

### 3.2. Phân biệt builder đang chọn và cache ở builder khác

~~~bash
docker buildx ls
docker buildx inspect
docker buildx du
docker builder prune --help
docker buildx prune --help
~~~

Với nhiều Buildx builder instances (driver `docker`, `docker-container` hoặc remote), cache có thể nằm ở **những backend khác nhau**. `docker buildx du` hiển thị usage của **builder được chọn**; không tự đại diện cho tất cả cache trên Docker hosts/builders mà tổ chức sở hữu.

Kiểm tra `docker buildx ls` và driver trước khi dùng `buildx prune`; nếu builder là remote, câu lệnh có thể tác động cache của **hạ tầng build chung** thay vì chỉ laptop của bạn.

### 3.3. Kiểm kê ai sở hữu container/volume

Lệnh inspect một container được xác định rõ:

~~~bash
docker inspect --format '{{.Name}} {{.Image}}' CONTAINER_ID
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER_ID
docker inspect --format '{{json .Config.Labels}}' CONTAINER_ID
~~~

Thay `CONTAINER_ID` bằng tên/ID thực. `Mounts` và labels giúp xác định volume, bind mounts, Compose project, người sở hữu và dữ liệu có liên quan. **Không** in environment variables chứa secrets vào ticket hoặc log công khai.

Một volume có thể inspect:

~~~bash
docker volume inspect VOLUME_NAME
~~~

`Mountpoint` là đường dẫn do Docker Engine quản lý; không được coi là địa chỉ an toàn để `rm -rf` thủ công. Docker Desktop có thể đặt dữ liệu trong VM; không sửa trực tiếp volume mountpoint khi thiếu quy trình backup/permission phù hợp.

### 3.4. docker system df không phải dry-run của prune

Docker không cung cấp một `docker system prune --dry-run` phổ quát trong các Docker CLI hiện hành. Vì vậy:

1. Liệt kê đối tượng và tham chiếu bằng lệnh đọc.
2. Kiểm tra project/owner, nhãn và retention rules.
3. Ưu tiên xóa **một đối tượng cụ thể** hoặc prune một loại có filter phù hợp.
4. Đọc cảnh báo xác nhận của Docker; không thêm `-f` chỉ để bỏ qua bước review.
5. Đo lại bằng `docker system df -v` và kiểm tra dịch vụ.

Không gọi `docker image prune -a` là “dry-run” chỉ vì Docker hỏi `Are you sure?`. Đó là **lệnh xóa thật** nếu bạn xác nhận.

## 4. Dọn container: xóa vòng đời process và writable layer

### 4.1. Dừng một container không đồng nghĩa xóa container

~~~bash
docker stop CONTAINER_NAME
docker ps -a --filter name=CONTAINER_NAME
docker start CONTAINER_NAME
~~~

`docker stop` thường gửi tín hiệu dừng mềm (mặc định SIGTERM, theo cấu hình `STOPSIGNAL`/`stop_signal` nếu có), chờ trong thời hạn rồi cưỡng bức kết thúc. Container sau đó vẫn tồn tại ở trạng thái stopped; tùy ứng dụng, writable layer/logs/metadata vẫn còn và có thể start lại.

Trên một service có database hoặc queue worker, cần graceful shutdown, ghi trạng thái bền và backup; **không** dùng `docker kill` hoặc `docker rm -f` như bước mặc định khi chỉ muốn dọn log/disk.

### 4.2. Xóa một container đã dừng

~~~bash
docker container rm CONTAINER_NAME
docker rm CONTAINER_NAME
~~~

Hai lệnh tương đương về ý nghĩa. Container đã bị xóa sẽ không thể `docker start` lại bằng cùng ID; writable layer và metadata gắn với nó bị loại bỏ. Image dùng để tạo container và **named volumes gắn vào nó** không mặc nhiên bị xóa.

Nếu container còn đang chạy, `docker rm` thường từ chối; sử dụng `docker stop` trước khi `docker rm` để cho ứng dụng dừng mềm.

**Cẩn thận với `-f`:**

~~~bash
# Ví dụ cần hiểu, KHÔNG chạy trên container production chưa được duyệt.
docker rm -f CONTAINER_NAME
~~~

`-f` có thể gửi SIGKILL cho container đang chạy rồi remove ngay. Điều này bỏ qua graceful drain, có thể làm dở transactions, gián đoạn request và mất dữ liệu chỉ nằm trong writable layer.

### 4.3. docker rm -v chỉ liên quan anonymous volumes

~~~bash
docker rm -v CONTAINER_NAME
~~~

Tùy chọn `--volumes`/`-v` của `docker rm` dọn **anonymous volumes liên quan container** theo semantics Engine. **Named volumes không bị xóa chỉ vì thêm `docker rm -v`**.

Tuy vậy, anonymous volume cũng có thể chứa dữ liệu cần giữ. Nếu cần bảo toàn dữ liệu trước khi remove container, inspect `Mounts` và thực hiện backup/export phù hợp.

### 4.4. Container prune dọn tất cả stopped containers đủ điều kiện

~~~bash
# CẢNH BÁO: phạm vi toàn Engine, không phải chỉ project hiện tại.
docker container prune
~~~

Mặc định lệnh tìm **stopped containers**; nó có thể xóa containers đã dừng từ nhiều project, kể cả containers cần cho postmortem hoặc rollback. Đừng nhầm với việc dọn chỉ một service Compose.

Có thể giới hạn theo thời gian/labels:

~~~bash
# Minh họa phạm vi lọc; chỉ chạy sau khi xem danh sách và owner.
docker container prune --filter "until=24h"
docker container prune --filter "label=training.project=gc-lab"
~~~

Với container prune, `until=24h` dùng **thời điểm tạo container** theo semantics của Docker, không nhất thiết là “container đã dừng được 24 giờ”. Vì vậy nếu một container đã chạy suốt hai tháng rồi mới dừng hôm nay, filter `until=24h` vẫn có thể coi nó đủ cũ. Cần xem owner và state, không chỉ age.

### 4.5. Không gộp prune với retention policy

Một batch container đã `exited (0)` chưa chắc nên xóa ngay: có thể cần giữ stdout logs hoặc artifact nội bộ để điều tra. Hãy đặt thời hạn giữ log/artifacts ở nơi bền phù hợp, sau đó mới dọn container. Một database container stopped có thể là cơ hội cuối để gắn lại volume trước khi maintenance; không xóa chỉ vì trạng thái stopped.

**Kết luận cho container:** xóa container giúp dọn runtime metadata/writable layer/logs và **thay đổi tham chiếu** tới image/volume/network. Nó có thể tạo điều kiện để **các lệnh prune khác** xóa thêm đối tượng ở bước sau.

## 5. Dọn image: khác biệt untag, rm, dangling và unused

### 5.1. Xóa một tag hoặc image đích danh

~~~bash
docker image ls
docker image inspect myapp:old
docker image rm myapp:old
~~~

`docker image rm`/`docker rmi` tháo tham chiếu tag/digest hoặc xóa image khi không còn được sử dụng. Nếu image vẫn được container tham chiếu hoặc nhiều tags/layers cùng trỏ tới bytes, phần dung lượng thu hồi có thể ít hoặc bằng 0.

Không xóa image đang dùng cho **rollback** chỉ vì không có container hiện chạy; ở đợt triển khai kế tiếp, host có thể phải pull lại, ảnh hưởng băng thông, thời gian phục hồi và khả năng deploy khi registry outage.

### 5.2. docker image prune mặc định chỉ dọn dangling images

~~~bash
docker image ls --filter dangling=true
docker image prune
~~~

Docker tìm các dangling image đủ điều kiện: thường là layers/images không tag và không được container tham chiếu. Đây là phạm vi **hẹp hơn** so với xóa mọi image không dùng.

### 5.3. Thêm -a làm phạm vi rộng hơn đáng kể

~~~bash
# CẢNH BÁO: có thể xóa images tagged dùng cho rollback khi không container tham chiếu.
docker image prune -a
~~~

`-a`/`--all` mở rộng tới **all images không được ít nhất một container tham chiếu**. Một image có tag `myapp:release-previous` nhưng chưa có container nào giữ tham chiếu cũng có thể bị xóa.

So sánh:

| Tình trạng image | `image prune` mặc định | `image prune -a` |
| --- | --- | --- |
| Dangling, không container tham chiếu | Có thể xóa | Có thể xóa |
| Tagged, không container tham chiếu | **Giữ** | **Có thể xóa** |
| Referenced bởi stopped container | Thường giữ | **Giữ**, vì vẫn có container tham chiếu |
| Referenced bởi running container | Giữ | Giữ |
| Chỉ có ở registry, chưa pull local | Không nằm trên Engine để dọn | Không nằm trên Engine để dọn |

Chú ý: sau khi chạy `container prune`, stopped containers biến mất, và một số images **trước đó được giữ** có thể trở nên đủ điều kiện `image prune -a`. Đây là lý do **thứ tự cleanup làm thay đổi hậu quả**.

### 5.4. Lọc theo tuổi và label không thay thế xác nhận

~~~bash
# Ví dụ cần review trước, không phải khuyến nghị chạy định kỳ vô điều kiện.
docker image prune -a --filter "until=168h"
docker image prune -a --filter "label=training.project=gc-lab"
~~~

Filter `until=168h` dựa trên **thời điểm tạo image**, không phải “image không được dùng từ bảy ngày”. Một image được build từ lâu nhưng vẫn cần cho rollback có thể thỏa filter.

Với positive label filter, hãy thử liệt kê các images có label tương ứng:

~~~bash
docker image ls --filter "label=training.project=gc-lab"
~~~

**Không nhầm label của image với label của container**: `docker run --label` gắn label cho container, không retroactively gắn label vào image.

### 5.5. Vấn đề bảo mật khi xóa image

Xóa image local không thu hồi image đã push lên registry, không xóa tags ở mọi host, không khắc phục lỗ hổng trong artifact production. Nếu một image chứa credential trong layer cũ, việc xóa local copy **không** đảm bảo thông tin đã được thu hồi khỏi registry, build cache, backup hoặc máy khác.

Ngược lại, việc xóa image cũ có thể giúp giảm diện tích đĩa và tránh chạy nhầm version EOL, nhưng phải kèm chính sách retention và image provenance thay vì “chạy prune để hết CVE”.

## 6. Dọn volume: thao tác nguy hiểm nhất đối với dữ liệu bền

Một volume thường được dùng để giữ database files, uploads, indexes, secrets tạm được nạp dưới dạng file hoặc cache nghiệp vụ. Docker **không biết** dữ liệu nào đã backup hay có thể tái tạo. Vì vậy “không có container tham chiếu” **không có nghĩa** “dữ liệu không còn cần”.

### 6.1. Named volume và anonymous volume

Ví dụ:

~~~bash
docker volume create db-data
docker volume ls
docker volume inspect db-data
~~~

`db-data` là **named volume** được đặt tên. Anonymous volume có thể được Docker tạo tự động khi một container mount `VOLUME` khai báo trong image hoặc sử dụng cú pháp không đặt tên.

| Loại volume | Ví dụ | Cách tham chiếu | Nguy cơ |
| --- | --- | --- | --- |
| Named | `db-data` | Dùng lại theo tên | Dữ liệu quan trọng dễ bị xóa khi `volume rm`/`prune -a` |
| Anonymous | ID tự sinh | Gắn qua container hoặc ID | Không có tên dễ nhận diện; có thể chứa dữ liệu thật dù là anonymous |
| External named | `volumes: data: external: true` trong Compose | Compose tham chiếu đối tượng có sẵn | Không thuộc lifecycle xóa volume của Compose, nhưng `docker volume rm` trực tiếp vẫn có thể xóa nếu không dùng |
| Bind mount | `./db:/var/lib/db` | Đường dẫn host/VM | Không do `docker volume prune` dọn, nhưng dữ liệu vẫn cần backup |

### 6.2. docker volume rm chỉ một volume cụ thể

~~~bash
docker volume ls
docker volume inspect db-data
docker volume rm db-data
~~~

**Không chạy `docker volume rm db-data` nếu chứa dữ liệu thật chưa backup.** Docker thường từ chối xóa volume còn được container tham chiếu; để xóa được, bạn có thể phải remove containers cũ — chính quá trình đó làm mất cơ hội inspect/recover nếu không kiểm tra.

### 6.3. docker volume prune mặc định: chỉ anonymous, unused

Theo tài liệu Docker hiện hành:

~~~bash
docker volume prune
~~~

Mặc định chỉ thu gom **anonymous local volumes không còn được container nào tham chiếu**. Named volumes không được dọn bởi lệnh này ở chế độ mặc định.

**Không được hiểu “anonymous = vô giá trị”**. Một container đã bị xóa có thể để lại anonymous volume chứa SQLite/DB data, và `volume prune` sẽ khiến dữ liệu này biến mất.

### 6.4. docker volume prune -a mở rộng sang named volumes

~~~bash
# CẢNH BÁO NGHIÊM TRỌNG: named volumes không dùng cũng đủ điều kiện bị xóa.
docker volume prune --all
~~~

`-a`/`--all` trong `docker volume prune` có nghĩa **remove all unused local volumes**, bao gồm **named và anonymous** (trong Docker Engine/API hỗ trợ). Đó là khác biệt quan trọng với `docker image prune -a`, dù cùng chữ `--all`.

| Tình huống volume | `volume prune` | `volume prune --all` |
| --- | --- | --- |
| Anonymous, không container tham chiếu | Có thể xóa | Có thể xóa |
| Named, không container tham chiếu | **Giữ** | **Có thể xóa** |
| Named/anonymous, có stopped container tham chiếu | Giữ | Giữ |
| Named/anonymous, có running container tham chiếu | Giữ | Giữ |
| Bind mount host directory | Không thuộc phạm vi | Không thuộc phạm vi |

**Điều nguy hiểm:** sau `docker compose down`, named volume có thể **không còn container nào tham chiếu**, dù bạn chủ ý giữ để đưa database lên trở lại. Một lệnh `docker volume prune --all` sau đó có thể xóa volume này, kể cả khi `compose down` vừa hoàn tất mà không dùng `-v`.

### 6.5. Volume không được tự gắn nhãn theo data criticality

Nên có một quy ước ownership/retention rõ ràng:

- Labels như `owner=team-x`, `environment=dev`, `retention=keep` hoặc định danh project.
- Inventory ứng dụng nào đang sử dụng và backup đã được thử restore lần cuối khi nào.
- Cảnh báo và review trước khi xóa volume không còn container tham chiếu.
- Quy trình decommission riêng cho database và stateful services.

**Lưu ý:** gắn label không tự khiến volume bất khả xâm phạm. Một prune có filter loại trừ thiếu chính xác hoặc một `docker volume rm` trực tiếp vẫn có thể xóa; labels chỉ hữu ích khi quy trình và quyền được thiết kế đúng.

### 6.6. Backup phải được xác minh trước khi xóa

Với database, backup nên dựa trên cơ chế nhất quán của database (dump, snapshot đã quiesce, WAL/PITR...) thay vì chỉ copy tệp đang được ghi. Với files, có thể dùng công cụ archive/copy có kiểm tra checksum và restore drill.

**Không** lưu bản backup duy nhất trong **cùng volume sắp xóa**. Kết quả backup phải nằm ở storage độc lập, có quyền phù hợp và được thử khôi phục trước khi decommission dữ liệu quan trọng.

## 7. Dọn network: không xóa dữ liệu volume nhưng có thể phá kết nối

Docker network chứa cấu hình network driver/IPAM, các endpoints, aliases và quan hệ kết nối của containers. Với user-defined bridge, network thường hỗ trợ service discovery/DNS giữa containers, còn host publishing do `-p`/`ports` quản lý riêng.

### 7.1. Xem network và containers đang kết nối

~~~bash
docker network ls
docker network inspect NETWORK_NAME
~~~

Trong kết quả inspect, xem driver, scope, labels, IPAM và containers/endpoints. Đối với Compose, network thường được đặt tên theo project, ví dụ `shop_default`; nhưng có thể khác nếu file khai báo `name:` hoặc `external: true`.

### 7.2. docker network rm xóa network đích danh

~~~bash
docker network rm NETWORK_NAME
~~~

Engine thường không cho xóa network đang có containers tham chiếu/endpoints đang sử dụng. Không cố ngắt toàn bộ containers khỏi một network production để cho lệnh `rm` chạy thành công: kết nối giữa API/database/queue có thể bị gián đoạn.

Nếu cần decommission một mạng, hãy xác định tất cả workloads, chuyển traffic/đổi cấu hình trước và xác minh không còn dependency. Đối với Compose, `docker compose down` thường quản lý cleanup networks do project sở hữu.

### 7.3. docker network prune: tất cả user-defined networks unused

~~~bash
# CẢNH BÁO: phạm vi Docker Engine, không chỉ project đang đứng.
docker network prune
~~~

Theo tài liệu Docker, mặc định dọn **custom networks không được container nào tham chiếu**; built-in networks `bridge`, `host` và `none` không được prune.

Có thể dùng:

~~~bash
docker network prune --filter "until=24h"
docker network prune --filter "label=training.project=gc-lab"
~~~

**`until=24h` của network prune dựa vào thời điểm tạo network**, không phải “network đã unused suốt 24 giờ”. Với một mạng được tạo từ lâu cho hệ thống sắp restart, Docker có thể xem nó là unused nhưng người vận hành vẫn cần để phục vụ deployment kế tiếp.

### 7.4. Network có ít MB nhưng tác động vận hành có thể lớn

Xóa một network thường không phải cách giải phóng hàng chục GB disk: nó chủ yếu dọn bridge devices, routing/iptables state, network configuration và endpoints. Nhưng nếu một deployment sau đó trông chờ **external network** đã xóa, `docker compose up` có thể báo network không tồn tại hoặc ứng dụng mất liên lạc.

**Câu cần nhớ:** tài nguyên ít chiếm disk không đồng nghĩa ít quan trọng. Dọn network theo **owner và lifecycle của kết nối**, không theo kỳ vọng tiết kiệm dung lượng lớn.

## 8. Dọn BuildKit build cache: giải phóng dung lượng nhưng đánh đổi thời gian build

Build cache là dữ liệu có thể **được tái tạo qua build** trong nhiều trường hợp, nhưng thời gian tái tạo, phụ thuộc registry, package repositories và mạng có thể rất lớn. Một số cache mounts cũng chứa dependencies chưa được tải về nơi khác, dù không nên coi cache là backup dữ liệu nghiệp vụ.

### 8.1. Xem builder trước khi prune

~~~bash
docker buildx ls
docker buildx inspect
docker buildx du
docker buildx du --verbose
~~~

Một builder dùng driver `docker` có cách quản lý cache khác một builder `docker-container` riêng biệt hoặc remote builder. Nếu công ty có builder chung cho CI, bạn phải biết **đang chọn builder nào** trước khi dọn.

Trong output `docker buildx du`, các trường như `RECLAIMABLE`, `SIZE`, `LAST ACCESSED` và record type giúp nhận diện cache candidates. `RECLAIMABLE=true` phản ánh cache có thể được builder loại bỏ, **không** phải xác nhận người dùng khác không cần cache để tăng tốc build.

### 8.2. docker builder prune

~~~bash
# CẢNH BÁO: xóa build cache đủ điều kiện ở builder thuộc Docker Engine.
docker builder prune
~~~

`docker builder prune` dọn build cache đủ điều kiện; theo CLI reference, mặc định dọn dangling cache và `-a`/`--all` mở rộng sang tất cả **unused build cache**. Nó không có nhiệm vụ dọn Docker containers, named volumes hoặc network.

Ví dụ giới hạn tuổi và ngân sách giữ cache:

~~~bash
docker builder prune --filter "until=24h"
docker builder prune --keep-storage 10GB
~~~

Không mặc định `10GB` là ngưỡng phù hợp cho mọi builder: tùy dung lượng disk, tần suất build, tốc độ tải dependencies và số dự án sử dụng. Tùy phiên bản/driver, ý nghĩa chính xác của retention options cần đọc `docker builder prune --help`.

### 8.3. docker buildx prune tác động builder được chọn

~~~bash
# Xem selected builder trước:
docker buildx ls
docker buildx du

# Các ví dụ chỉ nên chạy khi được phép dọn builder này.
docker buildx prune
docker buildx prune --filter "until=24h"
~~~

Theo tài liệu Buildx, `docker buildx prune` xóa build cache của **selected builder** (hoặc builder bạn chỉ định). Nếu builder là remote hoặc dùng chung cho CI, phạm vi đó có thể ảnh hưởng nhiều người dùng, dù bạn gọi lệnh từ laptop.

Để chọn rõ builder:

~~~bash
docker buildx du --builder mybuilder
docker buildx --builder mybuilder prune --filter "until=168h"
~~~

`mybuilder` là tên minh họa, phải đối chiếu với `docker buildx ls`. Đừng tự tạo/xóa builder chỉ để giải phóng dung lượng nếu bạn không biết driver và backend.

### 8.4. Khác biệt về -a giữa builder prune và buildx prune

| Lệnh | Ý nghĩa của `-a`/`--all` |
| --- | --- |
| `docker builder prune -a` | Dọn tất cả **unused build cache**, không chỉ dangling |
| `docker buildx prune -a` | Bao gồm **internal/frontend images** của BuildKit ngoài cache mặc định |

Hai lệnh tương tự tên nhưng không hoàn toàn giống option semantics. Kiểm tra version của Docker/Buildx và `--help` trước khi viết automation dùng flags.

### 8.5. Dọn có ngưỡng thay vì xóa sạch

Buildx có các giới hạn dung lượng dùng làm retention mục tiêu:

~~~bash
# Ví dụ minh họa, xác minh giới hạn và quyền trước khi chạy.
docker buildx prune --max-used-space 8GB
docker buildx prune --min-free-space 20GB
docker buildx prune --reserved-space 2GB
~~~

- `--max-used-space`: đặt trần lượng cache nên được giữ.
- `--min-free-space`: mục tiêu dung lượng disk còn trống.
- `--reserved-space`: mức cache có thể được giữ lại trước các chính sách pruning tùy backend.

Các tùy chọn nhằm quản trị **cache** theo chính sách chứ không trực tiếp xóa database volumes. Không áp dụng số `8GB`/`20GB`/`2GB` ở ví dụ như chuẩn chung; trên host nhỏ, `--min-free-space 20GB` có thể không khả thi.

### 8.6. Build cache mounts cũng có thể bị prune

Dockerfile có thể chứa:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
~~~

Đây chỉ là **đoạn Dockerfile minh họa**, chưa đủ để build một ứng dụng độc lập. Cache mount ở `/root/.cache/pip` là **BuildKit cache**, không phải Docker named volume của container runtime. Theo Docker docs, `docker system prune` có thể dọn cả BuildKit cache mounts khi đủ điều kiện.

Với `docker buildx prune`, có thể lọc theo loại record, ví dụ:

~~~bash
# Chỉ nhằm minh họa filter, không chạy khi chưa xác minh selected builder.
docker buildx prune --filter "type=exec.cachemount"
docker buildx prune --filter "type!=exec.cachemount" --filter "until=168h"
~~~

Loại `exec.cachemount` giúp hiểu nguồn cache. Dọn cache mount có thể khiến `pip`/`npm`/`apt` tải lại dependencies lần build sau; nó **không** phải cách reset dữ liệu database/runtime volume.

### 8.7. Build cache nội bộ khác cache trong registry

Một pipeline Buildx có thể dùng external cache:

~~~bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/app:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max \
  .
~~~

Đây là cú pháp minh họa; registry URL không có thật và cần quyền tương ứng. Xóa local BuildKit cache **không tự xóa cache artifact đã đẩy lên registry**. Ngược lại, xóa cache reference trên registry không tự dọn mọi record của local BuildKit builder.

Nếu cần cleanup remote registry artifacts, phải dùng lifecycle/retention policy của registry và giữ lại manifests/attestations/SBOM liên quan release theo thời hạn yêu cầu. Không dùng `docker builder prune` rồi tuyên bố mọi bản sao dữ liệu build đã biến mất.

### 8.8. Buildx builder instance khác build cache record

`docker buildx rm BUILDER_NAME` là thao tác **xóa builder instance/configuration**, có thể ảnh hưởng cache/state tùy driver và options. Nó **không** nên được dùng như biến thể của `docker buildx prune` khi chỉ muốn dọn các cache records đã cũ.

Với CI builder dùng chung, xóa builder có thể làm pipeline thất bại hoặc buộc tạo lại hạ tầng. Hãy ưu tiên quản lý retention/GC theo builder được chỉ định và sao lưu cấu hình cần thiết trước khi decommission.

## 9. docker system prune: một lệnh, nhiều loại tài nguyên bị tác động

`docker system prune` là lệnh tổng hợp. Nó không giới hạn theo Compose project của thư mục hiện tại; nó xem xét **toàn Docker Engine mà Docker context đang trỏ tới**.

### 9.1. System prune mặc định dọn những gì?

~~~bash
# CHỈ MÔ TẢ, KHÔNG chạy trên Engine dùng chung khi chưa review.
docker system prune
~~~

Theo tài liệu Docker hiện hành, mặc định lệnh có thể loại bỏ:

- **Tất cả stopped containers** đủ điều kiện.
- **Custom networks không được container nào sử dụng**.
- **Dangling images**.
- **Unused build cache**, có thể bao gồm BuildKit cache mounts.

**Named volumes không bị xóa theo mặc định**, anonymous volumes cũng không được hệ thống này prune trừ khi bật `--volumes`. Tuy nhiên, stopped containers bị xóa có thể chứa dữ liệu chưa đưa vào volume hoặc giữ thông tin điều tra; đừng gọi system prune là thao tác chỉ xóa cache.

### 9.2. -a mở rộng phạm vi image, không có nghĩa tất cả loại dữ liệu

~~~bash
docker system prune -a
~~~

Với `docker system prune`, `-a`/`--all` mở rộng phần image từ dangling sang **all unused images** (bao gồm tagged images không còn container tham chiếu). Những stopped containers sẽ bị dọn trong cùng lần system prune, làm một số image trở thành unused; vì vậy kết quả có thể rộng hơn việc chỉ gọi `image prune -a` trước khi xóa stopped containers.

**Không đánh đồng `-a` ở đây với `docker volume prune -a`.** `-a` của system prune không tự mở rộng sang tất cả named volumes.

### 9.3. --volumes bổ sung anonymous volumes

~~~bash
# CẢNH BÁO: có thể mất dữ liệu ở anonymous volumes không còn tham chiếu.
docker system prune --volumes
~~~

Tài liệu Docker cho biết tùy chọn `--volumes` của **system prune** dọn thêm các **unused anonymous volumes**. Nó **không** tương đương `docker volume prune --all`, vốn còn có thể dọn named volumes không dùng.

### 9.4. -a --volumes là phạm vi rộng và rủi ro cao

~~~bash
# CHỈ PHÂN TÍCH, không khuyến khích chạy vô điều kiện:
docker system prune -a --volumes
~~~

Kết hợp này có thể dọn **stopped containers, unused custom networks, unused tagged images, unused build cache và unused anonymous volumes**. Do lệnh diễn ra trên Docker Engine, nó có thể ảnh hưởng nhiều dự án cùng lúc và khiến rollback/bản dựng tiếp theo phải pull/rebuild.

**Named volumes không được lệnh này tự prune theo tài liệu hiện hành**, nhưng dữ liệu **trong writable layers** của stopped containers và **anonymous volumes** vẫn có thể mất. Nếu sau đó ai đó còn chạy `docker volume prune --all`, named volumes đã được `down`/container cleanup có thể bị xóa.

### 9.5. Bảng tác động của system prune

| Đối tượng | `system prune` | `system prune -a` | `system prune --volumes` | `system prune -a --volumes` |
| --- | --- | --- | --- | --- |
| Stopped containers | Có | Có | Có | Có |
| Custom networks unused | Có | Có | Có | Có |
| Dangling images | Có | Có | Có | Có |
| Tagged images unused | Không | **Có** | Không | **Có** |
| Unused BuildKit/build cache | Có | Có | Có | Có |
| Anonymous volumes unused | Không | Không | **Có** | **Có** |
| Named volumes unused | Không | Không | Không | Không |
| Bind-mounted host directories | Không trực tiếp | Không trực tiếp | Không trực tiếp | Không trực tiếp |

**Điều kiện đi kèm:** Docker/BuildKit chỉ dọn đối tượng đủ điều kiện theo ref/GC state; bảng là phạm vi loại đối tượng, **không bảo đảm tất cả sẽ được xóa**. Registry artifacts và remote hosts không nằm trong phạm vi local Engine khi bạn gọi lệnh.

### 9.6. --force chỉ bỏ lời nhắc, không làm lệnh an toàn hơn

~~~bash
docker system prune -af --volumes
~~~

Ví dụ này minh họa **tổ hợp cần tránh chạy theo thói quen**: `-f`/`--force` chỉ bỏ bước hỏi xác nhận. Nó không thêm backup, không cho preview danh sách chính xác và không giới hạn theo project.

Nếu CI cần cleanup tự động, hãy thiết kế retention theo owner/age/labels và ngưỡng cache, có monitoring và rollback policy. Không sử dụng `-af --volumes` như một định kỳ toàn host mà không có phạm vi ràng buộc.

### 9.7. Filters không biến system prune thành cleanup một project

~~~bash
# Chỉ mô tả cách giới hạn, không thay thế inventory:
docker system prune --filter "until=168h"
docker system prune --filter "label=training.project=gc-lab"
~~~

Các loại đối tượng có **hỗ trợ filter khác nhau**, trong đó labels có thể nằm trên image/container/network/volume nhưng không bảo đảm cùng được gán chỉ vì chung Compose project. Cache còn do builder quản lý với filter riêng.

**Đặc biệt:** không dựa vào bộ lọc của `system prune` như bảo đảm dọn *chỉ* một Compose project. Để decommission một ứng dụng, ưu tiên Compose commands theo project và xóa đích danh các tài nguyên đã review.

## 10. Docker Compose down: scope theo project và cạm bẫy -v, --rmi

Một project Compose thường sở hữu service containers, networks, named volumes khai báo và có thể dùng images đã build/pull từ bên ngoài. Đây là lý do nhiều người nên bắt đầu bằng **lifecycle của Compose project**, thay vì system prune toàn Engine.

### 10.1. docker compose down mặc định

~~~bash
docker compose -p demo-app ps -a
docker compose -p demo-app down
~~~

Lệnh `down` dừng và xóa:

- Containers của các services trong Compose model.
- Default network và các networks được Compose project sở hữu phù hợp.

Theo tài liệu Compose, **anonymous volumes không bị xóa mặc định**, nhưng không có tên ổn định để tự động reattach trong lần `up` sau. **Named volumes được giữ mặc định**. Các networks/volumes khai báo `external: true` không thuộc phạm vi xóa của Compose down.

Không cho rằng `down` chỉ dọn stopped containers; nó có thể **dừng các services đang chạy**, gây gián đoạn nghiệp vụ. Trước khi dùng trên production, cần maintenance/rollback plan.

### 10.2. docker compose down -v xóa dữ liệu dự án

~~~bash
# NGUY HIỂM nếu project có database/storage:
docker compose -p demo-app down --volumes
~~~

`-v`/`--volumes` của Compose down có thể xóa **named volumes khai báo trong phần volumes của Compose file** và **anonymous volumes gắn với containers**. Đây là một trong những thao tác cleanup có thể phá dữ liệu bền trực tiếp.

Các volume khai báo external không bị Compose down xóa; tuy nhiên lệnh `docker volume rm` hoặc `docker volume prune --all` ở cấp Engine vẫn cần được quản lý riêng.

**Khác nhau:** `docker rm -v` chỉ dọn anonymous volumes liên quan container, còn `docker compose down -v` có thể dọn cả named volumes được project khai báo. Không suy từ cùng tùy chọn `-v` rằng chúng có cùng phạm vi.

### 10.3. --rmi local hoặc all xóa image theo phạm vi Compose

~~~bash
# Cần hiểu rõ tác động trước khi chạy:
docker compose -p demo-app down --rmi local
docker compose -p demo-app down --rmi all
~~~

Theo Compose CLI:

- `--rmi local`: dọn images của service **không có custom tag**.
- `--rmi all`: dọn **images được services sử dụng**, theo khả năng reference/Engine.

Image dùng chung với project khác hoặc được container khác tham chiếu có thể không thể xóa hoàn toàn. Dọn image theo service có thể làm lần `up` sau phải pull lại image, ảnh hưởng rollback/offline deployment.

`--rmi` không đồng nghĩa xóa named volumes hay build cache. Nếu muốn dọn build cache, cần quy trình builder/cache riêng.

### 10.4. --remove-orphans không phải “xóa container không biết tên”

~~~bash
docker compose -p demo-app down --remove-orphans
~~~

Lệnh có thể dọn **orphan containers** được Compose nhận diện thuộc cùng project nhưng service không còn trong file cấu hình đang dùng. Hữu ích khi service đổi tên hoặc một profile/file override không còn được nạp.

**Cẩn thận:** orphan có thể là service có dữ liệu hoặc đang chạy mà bạn bỏ khỏi Compose model do chọn sai `-f`, profiles hoặc working directory. Phải kiểm tra Compose project name và các file Compose hiệu lực trước khi thêm `--remove-orphans`.

### 10.5. Dọn chỉ một service: không buộc down toàn stack

Nếu mục tiêu chỉ là thay/recreate một service, không nên `down` cả project; có thể sử dụng các lệnh Compose theo service sau khi hiểu dependencies:

~~~bash
docker compose -p demo-app ps -a
docker compose -p demo-app stop api
docker compose -p demo-app rm api
~~~

Lệnh trên là **ví dụ**, chỉ hợp lệ nếu service `api` tồn tại và được phép dừng/xóa. `docker compose rm` dọn stopped service containers; nó không tự dọn all images/volumes của toàn Engine.

Khi sửa image/config, `docker compose up -d --no-deps api` có thể recreate đúng service mà không tự start dependencies, nhưng phải có readiness/dependency plan; đây là thao tác triển khai chứ không phải một lệnh prune.

### 10.6. Cùng project name nhưng sai thư mục là rủi ro

Compose dùng project name, các labels và file YAML để xác định resources. Khi người vận hành chạy:

~~~bash
docker compose -p demo-app down
~~~

trong **thư mục Compose của một dự án khác**, kết quả có thể không giống dự kiến. Cần ghi rõ `--project-directory`/`-f` hoặc chạy từ thư mục chứa Compose file đúng; đọc `docker compose config` và `docker compose ps` trước khi dọn.

**Không tự đoán tên network/volume theo folder** và không coi mọi resource có tiền tố tên giống nhau là thuộc cùng ownership.

### 10.7. Compose --dry-run chỉ dùng cho lệnh Compose được hỗ trợ

Docker Compose V2 có **global option `--dry-run`** cho các thao tác được CLI hỗ trợ:

~~~bash
# Ví dụ kiểm tra plan mà không thay đổi stack; xác minh phiên bản CLI.
docker compose --dry-run -p demo-app down
~~~

Tùy phiên bản, các thao tác/đầu ra dry-run có giới hạn. Đây là **Compose CLI dry-run**, **không** phải `docker system prune --dry-run` (không có tương đương phổ quát). Kết quả dry-run hữu ích nhưng vẫn phải review dữ liệu volumes và hành vi script/hooks.

## 11. Bảng so sánh các lệnh cleanup và phạm vi thực tế

| Lệnh | Đối tượng | Phạm vi mặc định | Rủi ro cần chú ý |
| --- | --- | --- | --- |
| `docker rm NAME` | Container đích danh | Một container đã dừng | Mất writable layer và logs của container |
| `docker rm -f NAME` | Container đích danh | Có thể kill container đang chạy | Gián đoạn, mất graceful shutdown |
| `docker rm -v NAME` | Container + anonymous volumes liên quan | Một container | Có thể mất dữ liệu anonymous |
| `docker container prune` | Containers đã dừng | Toàn Engine | Xóa postmortem containers, tháo image/volume refs |
| `docker image rm TAG` | Tag/image được chỉ định | Một image reference | Có thể chỉ untag; ảnh hưởng rollback |
| `docker image prune` | Dangling images | Toàn Engine | Cache image cũ có thể mất |
| `docker image prune -a` | Images unused, kể cả tagged | Toàn Engine | Xóa release images được giữ để rollback |
| `docker volume rm NAME` | Named/anonymous volume đích danh | Một volume không được tham chiếu | **Có thể xóa dữ liệu bền** |
| `docker volume prune` | Unused anonymous volumes | Toàn Engine | Anonymous có thể chứa dữ liệu thật |
| `docker volume prune -a` | Unused named + anonymous volumes | Toàn Engine | **Rất dễ xóa nhầm DB volume sau down** |
| `docker network rm NAME` | Network đích danh | Một network unused | Mất network dependency khi redeploy |
| `docker network prune` | Unused custom networks | Toàn Engine | Mất pre-created network, lỗi deploy sau |
| `docker builder prune` | Build cache | Builder/Engine cache | Build lại chậm, tải lại dependencies |
| `docker buildx prune` | BuildKit cache | **Selected builder** | Ảnh hưởng CI nếu builder dùng chung |
| `docker system prune` | Container, image dangling, network unused, build cache | Toàn Engine | Không chỉ xóa cache |
| `docker system prune -a` | Như trên + tagged unused images | Toàn Engine | Release rollback images bị xóa |
| `docker system prune --volumes` | Như mặc định + anonymous unused volumes | Toàn Engine | Dữ liệu anonymous có thể mất |
| `docker compose -p X down` | Containers, networks thuộc project X | Theo Compose project/model | Dừng dịch vụ; named volume mặc định giữ |
| `docker compose -p X down -v` | Containers/networks + volumes của project | Theo Compose project/model | **Có thể xóa named database volumes** |
| `docker compose -p X down --rmi all` | Containers/networks + images dịch vụ | Theo Compose project/model, chịu image refs | Cần pull lại image, mất bản rollback local |

**Điểm quan trọng:** “Theo Compose project” không bảo đảm 100% vô hại. Một project có thể chứa production database, một named volume có thể còn cần sau khi service down, hoặc một image dùng chung với workload khác. **Xem owner và dependency thực tế**, không dựa duy nhất vào tên project.

### 11.1. Lệnh nào thu hồi được nhiều dung lượng?

Không có thứ hạng cố định:

- Container writable layer lớn hoặc logs chưa rotation → dọn đúng container cũ có thể thu hồi nhiều.
- Có nhiều stale image layers/tags không dùng → image cleanup có thể đáng kể.
- DB volumes lớn → volume cleanup có thể nhiều nhất nhưng **rủi ro mất dữ liệu cao nhất**.
- CI build nhiều lần, BuildKit GC không được cấu hình → buildx cache có thể chiếm phần lớn disk.
- Network nhiều nhưng ít disk → network prune có thể không giúp giải quyết “no space left on device”.

Hãy dựa trên **docker system df -v**, `docker buildx du`, OS disk metrics và tình trạng dữ liệu, không chọn lệnh mạnh nhất theo thói quen.

## 12. Lab an toàn: tạo tài nguyên riêng, kiểm tra references, dọn đích danh

Lab này không sử dụng một lệnh prune toàn Engine. Mục tiêu là **tự chứng minh các mối quan hệ tham chiếu**, sau đó cleanup đúng container/volume/network bạn tự tạo. Nếu Docker host đang chia sẻ với production, chỉ thực hành khi có quyền, đúng Docker context và được phép tạo/xóa tài nguyên thí nghiệm.

### 12.1. Kiểm tra không trùng tên với tài nguyên hiện có

Chọn các tên riêng cho lab:

~~~text
Container: engine-gc-lab-writer
Volume:    engine-gc-lab-data
Network:   engine-gc-lab-net
Image tag: engine-gc-lab:demo
Label:     training.project=engine-gc-lab
~~~

**Trước khi tạo**, kiểm tra:

~~~bash
docker context show
docker ps -a --filter "name=engine-gc-lab"
docker volume ls --filter "name=engine-gc-lab"
docker network ls --filter "name=engine-gc-lab"
docker image ls engine-gc-lab
~~~

Nếu tên đã tồn tại, **không ghi đè hoặc xóa**; chọn một bộ tên khác và thay đồng bộ trong toàn bộ lab. Dùng Docker Desktop/Engine trong môi trường dev hoặc host lab, không dùng context production chỉ vì lệnh đang chạy được.

### 12.2. Tạo named volume và network riêng

~~~bash
docker volume create \
  --label "training.project=engine-gc-lab" \
  engine-gc-lab-data

docker network create \
  --label "training.project=engine-gc-lab" \
  engine-gc-lab-net
~~~

Hai lệnh chỉ tạo **đối tượng của lab**, chưa có container nào dùng chúng. Sau đó:

~~~bash
docker volume inspect engine-gc-lab-data
docker network inspect engine-gc-lab-net
~~~

Khi cần phân quyền/retention thực tế, phải có quy ước ownership ngoài label. Không coi việc gắn label là biện pháp chống xóa tuyệt đối.

### 12.3. Tạo một container ghi dữ liệu rồi tự dừng

~~~bash
docker run --name engine-gc-lab-writer \
  --label "training.project=engine-gc-lab" \
  --network engine-gc-lab-net \
  --mount type=volume,source=engine-gc-lab-data,target=/data \
  alpine:3.21 sh -c "echo lab-value > /data/lesson.txt"
~~~

Lệnh tải image `alpine:3.21` nếu chưa có. Container chạy một lệnh shell đơn giản, ghi file trong volume rồi kết thúc với exit code dự kiến 0. **Không** dùng `--rm` ở bước này vì ta muốn quan sát stopped container còn tồn tại.

Kiểm tra:

~~~bash
docker ps -a --filter "name=engine-gc-lab-writer"
docker inspect --format '{{json .Mounts}}' engine-gc-lab-writer
docker inspect --format '{{.Image}}' engine-gc-lab-writer
docker network inspect engine-gc-lab-net
~~~

Nhận xét quan trọng:

- Container đã dừng vẫn có record, mount reference và image reference.
- Named volume vẫn tồn tại, chứa `lesson.txt`.
- Image `alpine:3.21` không tự trở thành unused vì container lab còn tham chiếu (và có thể có containers khác cũng dùng).
- Network có thể vẫn ghi lại endpoint/reference của stopped container; inspect trạng thái thực tế trên Engine.

### 12.4. Thử xem named volume bằng một container tạm

~~~bash
docker run --rm \
  --mount type=volume,source=engine-gc-lab-data,target=/data,readonly \
  alpine:3.21 cat /data/lesson.txt
~~~

Kỳ vọng in `lab-value`. Container đọc tạm được xóa sau khi hoàn tất do `--rm`; named volume không mất dữ liệu. Đây là minh họa vì sao dữ liệu gắn với **volume** có thể sống độc lập với từng container.

Lệnh trên không expose host port, không cấp `--privileged` và không mount Docker socket. Trên môi trường không phải shell Bash, ví dụ cú pháp xuống dòng có thể cần nhập thành một dòng hoặc dùng ký tự nối lệnh của shell tương ứng.

### 12.5. Kiểm tra hành vi khi volume vẫn được container tham chiếu

**Chỉ với volume lab**, bạn có thể thử lệnh sau để quan sát lỗi bảo vệ tham chiếu:

~~~bash
docker volume rm engine-gc-lab-data
~~~

Vì `engine-gc-lab-writer` vẫn còn và gắn volume, Docker thường **từ chối xóa volume đang được sử dụng**. Đây là kết quả mong đợi về mối quan hệ container → volume. Nếu không phải host lab hoặc nhận thấy kết quả khác, dừng thí nghiệm, kiểm tra context/ID và không tiếp tục thao tác dọn.

**Không lặp lại lệnh với volume thật**, và không sử dụng những thủ thuật xóa trực tiếp mountpoint để “vượt qua” kiểm tra của Docker.

### 12.6. Xóa đúng stopped container, quan sát volume còn

~~~bash
docker rm engine-gc-lab-writer
docker ps -a --filter "name=engine-gc-lab-writer"
docker volume ls --filter "name=engine-gc-lab-data"
~~~

Kỳ vọng: container biến mất, **named volume vẫn còn**. Sau đó đọc lại:

~~~bash
docker run --rm \
  --mount type=volume,source=engine-gc-lab-data,target=/data,readonly \
  alpine:3.21 cat /data/lesson.txt
~~~

Nếu file vẫn in `lab-value`, bạn đã thấy sự khác biệt giữa **xóa container** và **xóa dữ liệu named volume**.

### 12.7. Dùng label để xác định ownership trước khi dọn

~~~bash
docker volume ls --filter "label=training.project=engine-gc-lab"
docker network ls --filter "label=training.project=engine-gc-lab"
docker ps -a --filter "label=training.project=engine-gc-lab"
~~~

Những lệnh này **chỉ xem** các đối tượng có labels của lab. Docker image `alpine:3.21` được pull từ bên ngoài **không** tự mang label này chỉ vì container có label. Không dùng label filter của image prune để tưởng nó sẽ dọn image có container label tương ứng.

### 12.8. Dọn đúng named volume và network khi không cần giữ dữ liệu

**Chỉ chạy sau khi đã lưu những gì cần giữ và xác minh đúng tên lab.** Đây là thao tác xóa dữ liệu thí nghiệm:

~~~bash
docker volume rm engine-gc-lab-data
docker network rm engine-gc-lab-net
~~~

Volume được xóa sẽ mất file `lesson.txt`. Trong production, phải có backup/restore/approval trước khi làm điều tương tự; không dùng `down -v` hoặc `volume prune -a` để dọn chỉ một volume đã biết tên.

### 12.9. Tạo và gỡ một image tag riêng không làm mất base image

Nếu image `alpine:3.21` đã có local từ lab:

~~~bash
docker image tag alpine:3.21 engine-gc-lab:demo
docker image ls engine-gc-lab
docker image inspect --format '{{.Id}}' engine-gc-lab:demo
docker image inspect --format '{{.Id}}' alpine:3.21
docker image rm engine-gc-lab:demo
~~~

Hai tags có thể trỏ tới **cùng một image ID**. Khi gỡ chỉ tag `engine-gc-lab:demo`, bytes của image `alpine:3.21` thường vẫn tồn tại vì tag gốc còn tham chiếu. Đừng xóa `alpine:3.21` trong lab nếu nó đang được workload khác dùng.

Đây là minh họa quan trọng: **docker image rm một tag không nhất thiết giải phóng dung lượng**.

### 12.10. So sánh dung lượng trước và sau lab

~~~bash
docker system df -v
docker buildx du
~~~

Kết quả có thể không thay đổi nhiều vì lab nhỏ, image layers chia sẻ hoặc builder cache được giữ riêng. Không vì thấy ít dung lượng thu hồi mà chạy `docker system prune -a --volumes` để cố làm số liệu thay đổi.

**Đã học được gì?** Container đã dừng vẫn giữ references; named volume không bị xóa bởi `docker rm`; image tag không đại diện cho bytes độc lập; cleanup theo tên/owner có phạm vi hẹp hơn global prune.

## 13. Quy trình cleanup theo rủi ro: đo, xác minh, dọn từng tầng

Khi cần giảm dung lượng ổ đĩa Docker host, nên thực hiện quy trình có bằng chứng thay vì đi từ một lệnh toàn cục.

~~~mermaid
flowchart TD
    A["Ổ đĩa gần đầy / muốn dọn môi trường"] --> B["Xác nhận Docker context và owner host"]
    B --> C["system df -v + buildx du + OS disk metrics"]
    C --> D{"Dung lượng tập trung ở đâu?"}
    D -->|Build cache| E["Chọn đúng builder, retention/GC cache"]
    D -->|Stopped containers| F["Xem owner, artifacts, writable layer, logs"]
    D -->|Images| G["Xem active refs, rollback retention, tags/layers"]
    D -->|Volumes| H["Xem dataset/backup/refs, quyền phê duyệt"]
    D -->|Networks| I["Xem endpoints/external dependencies"]
    E --> J["Chọn mục tiêu hẹp và filter phù hợp"]
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Review/approval trước lệnh phá hủy"]
    K --> L["Xóa theo nhóm nhỏ, ghi nhận kết quả"]
    L --> M["df -v + ứng dụng/restore check"]
    M --> N{"Đã đạt mục tiêu?"}
    N -->|Có| O["Kết thúc, ghi audit"]
    N -->|Chưa| C
~~~

### 13.1. Bước 1 — Xác nhận Docker context/Engine

~~~bash
docker context show
docker version
docker info --format '{{.Name}} {{.DockerRootDir}}'
~~~

Một laptop có thể điều khiển remote production Engine qua Docker context mà người dùng không nhận ra. **Mọi lệnh prune sau đó sẽ áp lên daemon được kết nối**, không nhất thiết máy đang gõ lệnh.

Trong Docker Desktop, Docker data thường nằm trong VM/disk image và dung lượng host nhìn thấy có thể khác cách `docker system df` báo. DockerRootDir giúp nhận diện storage root của daemon nhưng **không** phải lời mời xóa trực tiếp các thư mục bên dưới.

### 13.2. Bước 2 — Xác định nhóm tiêu tốn dung lượng

~~~bash
docker system df -v
docker buildx ls
docker buildx du
docker ps -a --size
~~~

`docker ps -a --size` hiển thị kích thước writable layer/virtual size theo Docker, nhưng không phải tổng dung lượng volume hoặc bind mount của container. Không dùng trường SIZE của một container để kết luận volume database chỉ vài KB.

Với Linux host, các lệnh hệ điều hành như `df -h` và công cụ xem disk/inode có thể bổ sung bức tranh; nhưng không cần (và không nên) `rm -rf /var/lib/docker` để chữa “no space left on device”.

### 13.3. Bước 3 — Xác định resource có owner và thời hạn giữ

Tối thiểu, ghi:

~~~text
Docker context / host:
Object type / exact ID:
Object owner / Compose project:
Running/stopped status:
Referenced by:
Data importance:
Backup and restore verified:
Retention deadline:
Expected reclaimed space:
Rollback consequence:
Approver:
~~~

**Đừng xóa khi owner chưa xác định.** Nếu object không có label hoặc tag hữu ích, hãy kiểm tra `docker inspect`, Compose metadata và lịch sử triển khai. Sự thiếu metadata là **lý do điều tra thêm**, không phải bằng chứng “object rác”.

### 13.4. Bước 4 — Chọn lệnh hẹp nhất có thể

Ví dụ:

| Nhu cầu thực | Hướng xử lý ưu tiên |
| --- | --- |
| Một container test đã dừng và không cần | `docker rm TEST_CONTAINER` |
| Một image tag thử nghiệm không ai dùng | `docker image rm TEST_IMAGE:TAG` |
| Một volume thử nghiệm đã được backup và decommission | `docker volume rm TEST_VOLUME` |
| Một bridge network tự tạo không còn endpoints | `docker network rm TEST_NETWORK` |
| Builder cá nhân chiếm cache lớn | `docker buildx du` rồi `buildx prune` có retention phù hợp |
| Dọn một project Compose dev có dữ liệu cần giữ | `docker compose -p PROJECT down` **không `-v`** |
| Dọn một project Compose hoàn toàn bỏ và đã backup | Review `down -v`/`--rmi` từng phần, không mặc định |
| Dọn toàn Engine nhiều team | Chỉ dùng policy được review, lọc/retention/backup và maintenance window |

Trong production, có khi **không nên dọn ngay** dù disk gần đầy: tăng dung lượng tạm, chuyển log/backup hoặc giảm build concurrency có thể an toàn hơn việc xóa dữ liệu không rõ nguồn.

### 13.5. Bước 5 — Ghi nhận trước/sau và thử chức năng

Sau khi dọn một nhóm nhỏ:

~~~bash
docker system df -v
docker ps -a
docker volume ls
docker network ls
~~~

Kiểm tra service health, logs, kết nối network, khả năng đọc dữ liệu, backup/restore và thời gian build. Nếu cần rollback, xác minh image vẫn có thể pull từ registry hoặc digest artifact vẫn còn; không giả định chỉ cần `docker start` là khôi phục được một container đã bị xóa.

## 14. Những nhầm lẫn nguy hiểm thường gặp

### 14.1. “Container exited rồi, xóa gì cũng được”

Không đúng. Một stopped container có thể đang giữ **writable layer duy nhất** chứa một kết quả xử lý chưa export, hoặc là container postmortem để điều tra crash. Nó cũng có thể tham chiếu một named/anonymous volume chứa database.

**Cách xử lý:** inspect mounts, logs, owner và trạng thái jobs trước khi remove; backup dữ liệu cần giữ; tránh `rm -f` khi không cần.

### 14.2. “Prune image sẽ xóa luôn volume database”

Sai về phạm vi: `docker image prune` tác động images, không tự xóa named volumes. Nhưng một chuỗi operations như `compose down -v` hoặc `volume prune -a` sau đó có thể xóa volume. Phân tích **toàn bộ runbook**, không chỉ một lệnh riêng.

### 14.3. “docker volume prune -a chỉ xóa volumes chưa bao giờ dùng”

Sai. Tiêu chí là **không được container nào tham chiếu tại thời điểm prune**, không phải “chưa từng chứa dữ liệu”. Một named volume được tạo cách đây một năm, có backup chưa hoàn chỉnh và vừa được detach có thể đủ điều kiện bị xóa.

### 14.4. “docker system prune --volumes xóa mọi named volume”

Theo tài liệu Docker hiện hành, **không**: `--volumes` của system prune thêm **unused anonymous volumes**. Muốn mở rộng sang unused named volumes là phạm vi của `docker volume prune --all` hoặc xóa đích danh với `docker volume rm`.

**Tuy nhiên:** không vì thế mà gọi `system prune --volumes` an toàn. Nó vẫn dọn stopped containers, cache, image/network đủ điều kiện và dữ liệu anonymous volume.

### 14.5. “docker image prune -a xóa các image đang chạy”

Mặc định Engine không prune image vẫn được container tham chiếu, kể cả container đang chạy hay đã dừng. Nhưng **unused release images** phục vụ rollback có thể bị xóa; vì vậy cần kiểm tra retention.

### 14.6. “Named volume được Docker tự bảo vệ vì có tên”

Docker bảo vệ volume khi còn container tham chiếu, không bảo vệ chỉ vì volume có tên hoặc dữ liệu quan trọng. `docker volume prune --all` có thể xóa **named unused volumes**. Named volume không phải bản backup.

### 14.7. “Cache build không phải dữ liệu ứng dụng nên cứ xóa sạch”

Việc xóa build cache có thể làm pipeline phải tải lại nhiều GB dependencies hoặc build hàng giờ, gây outage do registry/rate limits. Cache không phải dữ liệu nghiệp vụ bền, nhưng vẫn là một **tài nguyên vận hành** cần budget và GC policy.

### 14.8. “Lệnh prune không nói gì về production vì đang đứng ở thư mục dev”

Sai. Docker CLI áp lệnh lên **Docker daemon/context**, không theo directory của terminal. `docker system prune`/`docker image prune` không tự giới hạn vào project của file Compose gần nhất.

### 14.9. “Thêm -f để script không bị treo thì an toàn”

`--force` chỉ bỏ confirmation prompt. Nếu filter sai hoặc Docker context trỏ nhầm, `prune -f` có thể xóa ngay tài nguyên không có đường khôi phục. Automation cần role/access control, scope, metrics, logging và quy trình phê duyệt.

### 14.10. “Thấy image reclaimable 15GB sẽ lấy lại đúng 15GB”

Không hẳn. Layers/cache có thể được chia sẻ giữa images/build records, dung lượng filesystem có thể được phân bổ qua backend storage khác; output là ước lượng theo quản lý của Engine. Đo disk thực sau cleanup và đừng cộng SIZE rows như các tệp độc lập.

### 14.11. “Bỏ volume khỏi Compose là dữ liệu tự biến mất”

Việc sửa file Compose không tự xóa named volume cũ; đây có thể là cơ chế bảo vệ dữ liệu. Nhưng nếu sau đó dùng `docker volume prune --all`, volume không còn tham chiếu có thể bị xóa. Cần quy trình decommission dữ liệu rõ ràng.

### 14.12. “Xóa network là cách giải quyết lỗi kết nối”

Xóa bridge network không giải quyết DNS/service discovery sai cấu hình; có thể làm hệ thống tệ hơn khi dependency network bị remove. Trước tiên inspect network membership, container status và application listening address.

## 15. Chẩn đoán khi dọn không được hoặc disk vẫn đầy

### 15.1. docker rm báo container đang chạy

Nguyên nhân: bạn đang cố remove container running. Kiểm tra:

~~~bash
docker ps -a --filter "name=CONTAINER_NAME"
docker logs --tail 100 CONTAINER_NAME
docker inspect --format '{{.State.Status}}' CONTAINER_NAME
~~~

Nếu được phép decommission, dùng `docker stop` với graceful period trước, rồi `docker rm`. Đừng chọn `rm -f` chỉ vì báo lỗi “container is running”.

### 15.2. docker image rm báo image đang được container tham chiếu

Một stopped container hoặc image alias có thể giữ reference. Kiểm tra:

~~~bash
docker ps -a --filter "ancestor=IMAGE_REF"
docker image inspect IMAGE_REF
~~~

Nếu container còn giá trị, giữ image. Nếu container đã đủ điều kiện xóa, có thể dọn container **theo ID** sau khi review rồi thử lại. Không tự ép xóa `docker image rm -f` để vượt kiểm tra dependency.

### 15.3. docker volume rm báo volume is in use

Một stopped container cũng có thể giữ volume reference. Đọc:

~~~bash
docker volume inspect VOLUME_NAME
docker ps -a --filter "volume=VOLUME_NAME"
~~~

Tùy Docker API/CLI version, filter `volume=` hỗ trợ tìm các containers dùng volume; cũng có thể kiểm tra `docker inspect --format '{{json .Mounts}}'` đối với container nghi ngờ. Chỉ remove container nếu dữ liệu đã backup và chủ sở hữu đồng ý.

**Không** dùng `rm -rf` trên volume mountpoint của Docker để ép xóa khi Engine đang quản lý volume.

### 15.4. docker network rm báo active endpoints

Kiểm tra:

~~~bash
docker network inspect NETWORK_NAME
docker ps -a
~~~

Nếu endpoint còn gắn container, cần hiểu service nào đang dùng. Không disconnect network của production database hoặc gateway chỉ vì muốn dọn tên cũ. Nếu network là `external: true` của Compose, owner có thể là **hạ tầng chung**, không phải ứng dụng hiện tại.

### 15.5. docker system prune chạy xong nhưng ổ đĩa vẫn đầy

Các khả năng:

1. **Named volumes** đang chứa database/uploads lớn nhưng system prune không xóa chúng.
2. **Running containers** vẫn có writable layers/logs lớn.
3. Buildx cache nằm ở **builder khác** hoặc remote builder không được dọn bởi lệnh hiện tại.
4. Docker Desktop VM disk allocation chưa được thu gọn trên filesystem host dù dữ liệu trong VM đã giải phóng.
5. Bind mounts/host directories, registry storage hoặc OS logs nằm ngoài thống kê Docker-managed volumes/cache.
6. Nhiều image layers/cache records còn referenced hoặc shared.
7. Host hết **inode** chứ không hẳn hết bytes; cần kiểm tra bằng công cụ OS.

**Không tiếp tục chạy prune mạnh hơn theo cảm tính.** Lặp lại inventory, xem storage backend thực và hỏi owner trước khi đụng named volumes hoặc host filesystems.

### 15.6. Build sau khi prune chậm đột ngột

Đây có thể là kết quả dự kiến khi xóa BuildKit cache records/mounts. Kiểm tra:

- Builder selection có bị đổi không?
- `docker buildx du` còn cache records nào?
- Dockerfile/lockfiles có làm cache invalidation không?
- Package manager có đang tải lại dependencies từ Internet?
- External `--cache-from` có hợp lệ và có quyền registry không?
- Disk/CI retention policy có prune quá mạnh giữa các builds không?

Đặt cache budget, retention và external cache phù hợp thay vì tắt hoàn toàn GC. Không dùng `docker volume prune` để cố chữa build cache chậm — hai loại đối tượng khác nhau.

### 15.7. Docker Desktop báo disk usage khác docker system df

Docker Desktop có thể lưu dữ liệu Linux backend trong virtual disk image. Việc Engine giải phóng filesystem blocks không luôn làm file VM image thu nhỏ tức thời trên host. Xem hướng dẫn hiện hành của Docker Desktop về **disk image location/size và reclaim**; không tự xóa file backing VM khi Engine đang chạy.

### 15.8. Không có cách undo prune mặc định

Sau `docker volume rm` hoặc `docker volume prune`, Docker không cung cấp nút “undo” để khôi phục dữ liệu đã xóa. Phục hồi phụ thuộc backup/replication ở tầng lưu trữ. Với image, có thể pull lại nếu registry còn artifact; nếu image chưa từng push hoặc registry đã xóa, có thể mất binary build. Với cache, có thể rebuild nhưng chịu chi phí.

**Biện pháp an toàn phải diễn ra trước thao tác xóa**, không phải sau khi nhận ra tên volume có chữ `prod`.

## 16. Bài tập tình huống: chọn đúng đối tượng cần dọn

### Bài A — Phân loại đối tượng và tác động

Một Docker Engine có:

~~~text
Container web-1       running, uses image web:v2 and network app_default
Container web-old     exited, uses image web:v1, named volume uploads
Image web:v1          tagged, referenced by web-old
Image web:v2          tagged, referenced by web-1
Image old-test:v1     tagged, no container reference
Volume uploads        named, contains customer files
Volume tmp-abcdef     anonymous, no container reference
Network app_default   used by web-1 and web-old
Network old-ci        custom, no container reference
Build cache records   15 GB, builder selected in CI
~~~

Với **mỗi** lệnh dưới, nêu các đối tượng **có thể** đủ điều kiện xóa và những dữ liệu phải bảo vệ:

1. `docker container prune`
2. `docker image prune`
3. `docker image prune -a`
4. `docker volume prune`
5. `docker volume prune --all`
6. `docker network prune`
7. `docker system prune`
8. `docker system prune -a --volumes`
9. `docker buildx prune` với selected builder CI

**Điều cần nhận ra:** `container prune` có thể xóa `web-old`, làm image `web:v1` và volume `uploads` không còn container tham chiếu; trong bước cleanup kế tiếp, `image prune -a` có thể xóa image còn tag, còn `volume prune --all` có thể xóa uploads. Vì `uploads` chứa customer files, **không** được thực hiện chuỗi lệnh này theo kiểu tự động nếu chưa có backup/approval.

### Bài B — Vì sao volume prune mặc định và -a khác nhau?

Cho hai volumes:

~~~text
orders-db     named, không container tham chiếu, chứa DB backup chưa đầy đủ
anon-xyz      anonymous, không container tham chiếu, chỉ chứa test scratch
~~~

Hãy trả lời:

- `docker volume prune` mặc định nhắm tới volume nào?
- `docker volume prune -a` có thể nhắm tới những volume nào?
- `docker system prune --volumes` có tự xóa `orders-db` không?
- Vì sao việc `orders-db` không được container nào dùng **không** đủ để quyết định xóa?
- Cần xác minh backup như thế nào trước khi decommission một database volume?

### Bài C — Một stopped container giữ tham chiếu

Với lab phần 12:

1. Tạo `engine-gc-lab-data` và `engine-gc-lab-writer`.
2. Xác minh container đã exited nhưng vẫn có mount `/data`.
3. Tại sao `docker volume rm engine-gc-lab-data` bị từ chối khi stopped container vẫn tham chiếu?
4. Sau `docker rm engine-gc-lab-writer`, volume có tự bị xóa không?
5. Đọc lại `lesson.txt` bằng một ephemeral container rồi mới quyết định xóa volume.
6. Giải thích khác biệt giữa `docker rm -v` và `docker compose down -v`.

**Tiêu chí:** không dùng `docker volume prune --all` để xóa chỉ một lab volume đã biết tên.

### Bài D — Tính đúng tác động của Compose cleanup

Project `shop-prod` có:

~~~yaml
services:
  api:
    image: example/api:2
  db:
    image: postgres:17
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
~~~

Đây là ví dụ kiến trúc, image/API chưa có cấu hình production cần thiết. Hãy so sánh:

1. `docker compose -p shop-prod stop api`
2. `docker compose -p shop-prod rm api`
3. `docker compose -p shop-prod down`
4. `docker compose -p shop-prod down --rmi local`
5. `docker compose -p shop-prod down -v`
6. `docker compose -p shop-prod down --rmi all -v`

Hãy chỉ rõ những lệnh **có thể dừng database**, những lệnh **có thể xóa volume chứa data** và những lệnh **chỉ liên quan API container/image**. Không chạy ví dụ này trên môi trường thật; dùng để phân tích rủi ro.

### Bài E — Dọn build cache mà không xóa database

Giả sử `docker system df -v` cho thấy:

~~~text
Build cache: 95 GB
Named DB volumes: 240 GB
Unused tagged images: 12 GB
Stopped test containers: 0.8 GB
~~~

Yêu cầu: thu hồi khoảng 25 GB cho CI build mới, không làm mất DB data và không xóa rollback images.

1. Vì sao `docker volume prune -a` là lựa chọn sai?
2. Vì sao `docker system prune -a` có thể xóa nhiều hơn mong muốn?
3. Bạn sẽ chạy lệnh **chỉ đọc** nào để xác định Buildx builder và cache reclaimable?
4. Lựa chọn retention nào trong `docker buildx prune` phù hợp với yêu cầu giới hạn disk?
5. Sau cleanup sẽ kiểm tra số liệu nào và mức tăng thời gian build có thể chấp nhận?
6. Nếu selected builder là remote/shared, phải xin approval của ai và tác động tới pipeline khác là gì?

### Bài F — Image tag dùng cho rollback

Image `web:v1` đã không có container nào chạy, còn `web:v2` là production hiện tại. Một người đề xuất:

~~~bash
docker image prune -a
~~~

Hãy xác định:

- Nếu còn stopped container `web-old` tham chiếu `web:v1`, image có đủ điều kiện prune không?
- Nếu `web-old` bị xóa, điều gì thay đổi?
- Vì sao `web:v1` vẫn có giá trị rollback dù không container dùng?
- Registry có còn digest/image để pull lại không? Có được ký/kiểm tra integrity không?
- Cần retention policy nào trước khi xóa old releases khỏi host?

### Bài G — Docker context bị trỏ nhầm

Một kỹ sư ở thư mục `~/local-project` nhưng `docker context show` trả `prod-remote`. Người này muốn dọn “rác local” bằng:

~~~bash
docker system prune -af --volumes
~~~

Hãy giải thích Docker Engine nào sẽ chịu tác động, vì sao working directory không giới hạn phạm vi và những bước kiểm tra/phê duyệt cần thực hiện trước. Đề xuất lệnh **chỉ đọc** để xác định context, tài nguyên đang chạy, volume data và builder.

### Bài H — Tìm nguồn dung lượng sau prune

Sau `docker system prune`, OS vẫn báo disk 92% full. Hãy liệt kê các nguồn cần kiểm tra:

- Running container logs/writable layers.
- Named volumes và bind-mounted host directories.
- Remote/alternate Buildx builders.
- Docker Desktop VM backing disk và reclaim behavior.
- Image layers/cache records còn shared/referenced.
- Host logs, registry storage, inode exhaustion.

Đề xuất trình tự điều tra dựa vào `docker system df -v`, `docker buildx du` và công cụ OS thay vì tự động chạy thêm `volume prune --all`.

### Bài I — Thiết kế retention policy cho nhóm phát triển

Nhóm vận hành 20 projects trên một Docker host dev, có các loại dữ liệu:

~~~text
CI build cache                 tái tạo được, nhưng build tốn thời gian
Disposable test containers     không cần giữ sau pipeline
Release image N và N-1         cần cho rollback
Database dev named volumes    cần giữ đến khi owner xác nhận
Anonymous test volumes         có thể dọn sau một thời hạn
Compose custom networks        dọn khi project kết thúc
Production secrets/credentials tuyệt đối không đưa vào image/cache
~~~

Hãy xây dựng policy có:

1. Owner/labels/retention cho từng loại đối tượng.
2. Cache budget và ngưỡng disk free theo builder.
3. Điều kiện xóa release images cũ và khả năng pull lại từ registry.
4. Quy trình backup + restore drill cho named volumes.
5. Quy trình decommission Compose project.
6. Cảnh báo trước khi đạt ngưỡng disk critical.
7. Audit log cho lệnh cleanup tự động và cách xử lý rollback.

**Yêu cầu:** không chọn một lệnh `docker system prune -af --volumes` chạy mỗi đêm thay cho toàn bộ policy.

## 17. Checklist vận hành trước khi xóa

| Hạng mục | Câu hỏi phải trả lời | Hành động/bằng chứng |
| --- | --- | --- |
| Docker context | Lệnh sẽ chạy trên host nào? | `docker context show`, `docker info` |
| Owner | Project/team nào sở hữu resource? | Labels, metadata, deployment inventory |
| Loại đối tượng | Container/image/volume/network/cache? | `ls`/`inspect` đúng loại |
| Trạng thái | Running, stopped, unused, dangling, inuse? | `ps -a`, references, `buildx du` |
| Data classification | Có DB, uploads, credentials, job results? | Data inventory và owner |
| Backup | Backup gần nhất có đọc/restore được? | Restore drill, checksum, TTL |
| Resource sharing | Nhiều containers/tags/builders cùng tham chiếu? | Inspect refs, disk usage |
| Image rollback | Images cũ có cần cho rollback/offline deploy? | Retention list, registry digest |
| Builder ownership | Builder local hay CI/remote dùng chung? | `docker buildx ls` |
| Prune scope | Lệnh chỉ tác động resource nào, có `-a`/`-v`? | CLI help, preview bằng inventory |
| Filters | Labels và `until` có đúng semantics cho object này? | Lọc liệt kê trước |
| Confirmation | Có dùng `-f` bỏ prompt không? | Chỉ khi automation đã được review |
| Approval | Ai được phê duyệt dữ liệu bị xóa? | Change/ticket/maintenance window |
| Security | Có lộ Docker API, secret/logs không? | Least privilege, restricted logging |
| Expected savings | Có đúng loại tiêu tốn dung lượng lớn? | `system df -v` và `buildx du` |
| Post-check | Service/DB/CI build có tiếp tục hoạt động? | Health/smoke tests và metrics |
| Audit | Có lưu danh sách IDs đã xóa và quyết định? | Change record |
| Recovery | Nếu cleanup sai, rollback/restoration từ đâu? | Backups, registry, rebuild plan |

## 18. Bảng quyết định nhanh

| Bạn muốn làm gì? | Lệnh/khu vực cần cân nhắc | Lệnh nên tránh dùng bừa |
| --- | --- | --- |
| Xóa một test container đã dừng | `docker rm TEST_CONTAINER` | `docker container prune` toàn Engine |
| Xóa một image tag test | `docker image rm TEST:TAG` | `docker image prune -a` không lọc |
| Xóa một volume test đã backup | `docker volume rm TEST_VOLUME` | `docker volume prune --all` toàn Engine |
| Dọn một network riêng không dùng | `docker network rm TEST_NETWORK` | `docker network prune` thiếu owner review |
| Dọn build cache builder của mình | `docker buildx du` + `buildx prune` có policy | `docker system prune -a --volumes` |
| Dừng/dọn một project Compose | `docker compose -p PROJECT down` | `down -v` khi còn cần DB |
| Loại bỏ build cache stale có tuổi | `builder/buildx prune --filter "until=..."` | Dọn builder dùng chung không có approval |
| Muốn giải phóng disk nhưng chưa rõ nguồn | `docker system df -v`, `buildx du` | Bất kỳ `prune -f` nào |

### Sơ đồ chọn lệnh

~~~mermaid
flowchart TD
    A["Muốn dọn tài nguyên nào?"] --> B{"Container?"}
    B -->|Có| C["ps -a, inspect, logs/volume refs"]
    C --> D["stop nếu running, rồi rm ID được duyệt"]
    B -->|Không| E{"Image?"}
    E -->|Có| F["Kiểm tra tags/digests/container refs/rollback"]
    F --> G["image rm đích danh hoặc prune đã giới hạn"]
    E -->|Không| H{"Volume?"}
    H -->|Có| I["Xem dataset, owner, backup, container refs"]
    I --> J["volume rm đích danh sau approval"]
    H -->|Không| K{"Network?"}
    K -->|Có| L["network inspect, endpoints, external deps"]
    L --> M["network rm đúng object"]
    K -->|Không| N{"Build cache?"}
    N -->|Có| O["buildx ls/du, selected builder, retention"]
    O --> P["builder/buildx prune theo cache budget"]
    N -->|Không| Q["Quay lại inventory trước khi chọn system prune"]
~~~

## 19. Tóm tắt cần nhớ

| Nhận định | Đúng hay sai? | Lý do |
| --- | --- | --- |
| `docker stop` xóa container | **Sai** | Chỉ dừng process; container vẫn tồn tại |
| `docker rm` xóa image gốc | **Sai** | Image là đối tượng riêng |
| `docker rm -v` xóa mọi named volume của container | **Sai** | Chỉ liên quan anonymous volumes |
| Stopped container có thể giữ reference tới image/volume | **Đúng** | Dù không chạy process |
| `docker image prune` mặc định dọn tagged image không dùng | **Sai** | Mặc định chỉ dangling images |
| `docker image prune -a` có thể dọn unused tagged image | **Đúng** | Kể cả image để rollback nếu không container tham chiếu |
| `docker volume prune` mặc định dọn unused named volumes | **Sai** | Mặc định chỉ anonymous local volumes |
| `docker volume prune -a` có thể xóa named volume không được tham chiếu | **Đúng** | Rủi ro dữ liệu lớn |
| `docker network prune` là cách dọn dung lượng DB | **Sai** | Network không phải DB volume |
| `docker buildx prune` xóa container runtime và named volumes | **Sai** | Dọn build cache của selected builder |
| `docker system prune` chỉ dọn cache, không dọn container | **Sai** | Dọn cả stopped containers, network/image/cache |
| `docker system prune --volumes` tự xóa toàn bộ unused named volumes | **Sai** | Theo Docker docs, chỉ thêm anonymous volumes |
| `docker compose down` mặc định giữ named volumes | **Đúng** | Trừ khi có thao tác xóa volumes khác |
| `docker compose down -v` có thể xóa DB named volume | **Đúng** | Xóa named volumes khai báo của project |
| `docker system df` là bản preview chính xác của prune | **Sai** | Chỉ là inventory/usage estimate |
| `prune -f` an toàn hơn do không có prompt | **Sai** | Chỉ bỏ bước xác nhận |

**Kết luận:** Docker có **năm nhóm tài nguyên có vòng đời khác nhau**: container, image, volume, network và build cache. Dọn đúng cần biết tài nguyên nào **còn được tham chiếu**, dữ liệu nào **không thể tái tạo**, project/builder nào **sở hữu** đối tượng và lệnh `rm`/`prune`/`down` nào **thực sự áp dụng**. Hãy bắt đầu bằng `docker system df -v` và `docker buildx du`, ưu tiên **xóa đối tượng được xác định rõ**, và coi `docker system prune -a --volumes` là thao tác phạm vi rộng phải review — không phải phản xạ mặc định khi ổ đĩa đầy.

### Tài liệu tham khảo chính thức

- [Docker: Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/)
- [Docker CLI: docker container rm](https://docs.docker.com/reference/cli/docker/container/rm/)
- [Docker CLI: docker container prune](https://docs.docker.com/reference/cli/docker/container/prune/)
- [Docker CLI: docker image rm](https://docs.docker.com/reference/cli/docker/image/rm/)
- [Docker CLI: docker image prune](https://docs.docker.com/reference/cli/docker/image/prune/)
- [Docker CLI: docker volume rm](https://docs.docker.com/reference/cli/docker/volume/rm/)
- [Docker CLI: docker volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/)
- [Docker CLI: docker network rm](https://docs.docker.com/reference/cli/docker/network/rm/)
- [Docker CLI: docker network prune](https://docs.docker.com/reference/cli/docker/network/prune/)
- [Docker CLI: docker builder prune](https://docs.docker.com/reference/cli/docker/builder/prune/)
- [Docker CLI: docker buildx du](https://docs.docker.com/reference/cli/docker/buildx/du/)
- [Docker CLI: docker buildx prune](https://docs.docker.com/reference/cli/docker/buildx/prune/)
- [Docker CLI: docker system df](https://docs.docker.com/reference/cli/docker/system/df/)
- [Docker CLI: docker system prune](https://docs.docker.com/reference/cli/docker/system/prune/)
- [Docker CLI: docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker CLI: docker compose rm](https://docs.docker.com/reference/cli/docker/compose/rm/)
- [Docker: Compose project names](https://docs.docker.com/compose/how-tos/project-name/)
- [Docker: Build cache garbage collection](https://docs.docker.com/build/cache/garbage-collection/)
- [Docker: BuildKit cache mounts](https://docs.docker.com/build/cache/optimize/)
- [Docker: Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker: Docker Desktop disk usage settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/)






