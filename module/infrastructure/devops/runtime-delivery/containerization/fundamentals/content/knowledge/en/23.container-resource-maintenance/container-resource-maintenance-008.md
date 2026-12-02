# Hiểu phạm vi từng lệnh prune trước khi áp dụng bộ lọc

Trong chương **Bảo trì tài nguyên và giữ môi trường thực hành ổn định**, module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi Docker host tích lũy container đã dừng, image cũ, network không còn sử dụng, volume và build cache, các lệnh prune giúp thu hồi dung lượng. Tuy nhiên, mỗi lệnh có phạm vi tài nguyên riêng; chọn sai lệnh hoặc bộ lọc có thể xóa dữ liệu cần giữ, làm mất khả năng rollback hoặc khiến lần build sau phải tải và biên dịch lại.

Nguyên tắc quan trọng là **xác định loại tài nguyên mà lệnh có thể xóa trước, sau đó mới dùng filter để thu hẹp tập ứng viên**. Filter không biến một lệnh prune thành lệnh khác và cũng không tự bảo đảm dữ liệu an toàn. Cần biết rõ Docker context đang trỏ tới daemon nào, tài nguyên nào được coi là unused, tùy chọn nào mở rộng phạm vi và dữ liệu nào không thể khôi phục sau khi xóa.

## 1. Prune là gì?

Prune là thao tác dọn dẹp tài nguyên không còn được tham chiếu hoặc không còn được sử dụng theo tiêu chí của Docker. Các lệnh prune không có cùng phạm vi:

| Lệnh | Loại tài nguyên chính | Phạm vi mặc định |
| --- | --- | --- |
| docker container prune | Container | Container đã dừng |
| docker image prune | Image | Image dangling, thường là image không còn tag |
| docker network prune | Network | Network không được container nào sử dụng |
| docker volume prune | Volume | Volume local không được container tham chiếu; mặc định tập trung vào anonymous volume |
| docker builder prune | Build cache | Cache build không còn được giữ theo chính sách builder |
| docker buildx prune | Build cache của builder Buildx | Cache thuộc builder được chọn |
| docker system prune | Nhiều loại tài nguyên | Container đã dừng, network không dùng, dangling image và build cache; volume cần tùy chọn riêng |

Từ “unused” phải được hiểu theo loại tài nguyên. Ví dụ, một container đã dừng vẫn có thể tham chiếu volume; volume đó chưa chắc là unused. Một image có thể không còn tag nhưng vẫn được container hiện có sử dụng. Một network có thể không có traffic nhưng vẫn được container kết nối.

Prune thường tác động lên Docker daemon hoặc builder đang được chọn, không phải toàn bộ registry hay mọi máy trong hệ thống. Vì vậy, xác định target trước khi chạy lệnh là bước bắt buộc.

## 2. Phân biệt phạm vi từng lệnh prune

### docker container prune

Lệnh này xóa các container đã dừng. Container đang chạy không thuộc tập ứng viên của container prune.

~~~bash
docker container prune
~~~

Các container đã exited có thể vẫn chứa metadata, log hoặc writable layer hữu ích cho điều tra. Khi xóa container, writable layer và log gắn với container đó cũng mất. Dữ liệu đã ghi vào volume riêng thường vẫn còn nếu volume chưa bị xóa.

Dùng filter để chỉ chọn container cũ hoặc có nhãn phù hợp:

~~~bash
docker container prune \
  --filter "until=168h" \
  --filter "label=ci.ephemeral=true"
~~~

Ví dụ này hướng tới container đã dừng, đủ cũ theo điều kiện until và có label ci.ephemeral=true. until của container prune dựa trên thời điểm tạo container theo semantics của Docker; nó không nhất thiết có nghĩa “đã dừng được bảy ngày”. Cần kiểm tra help và tài liệu đúng phiên bản daemon nếu dựa vào mốc thời gian cho policy.

### docker image prune

Mặc định, lệnh xóa dangling images: image không còn tag và không được container tham chiếu.

~~~bash
docker image prune
~~~

Tùy chọn -a hoặc --all mở rộng phạm vi tới tất cả image không được container hiện có sử dụng, bao gồm cả image còn tag. Vì vậy, image đã pull để rollback nhưng chưa có container sử dụng có thể bị xóa nếu chạy image prune -a.

~~~bash
docker image prune -a
~~~

Có thể lọc theo tuổi hoặc label:

~~~bash
docker image prune -a \
  --filter "until=168h" \
  --filter "label=ci.ephemeral=true"
~~~

Image prune không xóa image đang được container tham chiếu. Tuy nhiên, khi image bị xóa, các layer chỉ được thu hồi nếu không còn image nào khác tham chiếu chúng. Layer dùng chung có thể vẫn chiếm dung lượng.

### docker network prune

Lệnh này xóa network không được container nào sử dụng. Network mặc định do Docker tạo như bridge, host và none không phải mục tiêu dọn dẹp thông thường của lệnh này.

~~~bash
docker network prune
~~~

Có thể lọc theo label hoặc thời điểm tạo nếu phiên bản hỗ trợ:

~~~bash
docker network prune \
  --filter "until=168h" \
  --filter "label=owner=ci"
~~~

Một network không có traffic vẫn có thể đang được container gắn vào. Docker xét quan hệ tham chiếu của container, không chỉ lưu lượng mạng. Kiểm tra network trước khi xóa nếu nó thuộc Compose project, môi trường tích hợp hoặc hệ thống dùng chung.

### docker volume prune

Volume thường chứa dữ liệu lâu dài như database, upload hoặc state của ứng dụng. Đây là nhóm cần thận trọng nhất.

~~~bash
docker volume prune
~~~

Mặc định, volume prune tập trung vào anonymous volumes không còn được container tham chiếu. Tùy chọn --all mở rộng phạm vi tới cả named volumes không được container tham chiếu:

~~~bash
docker volume prune --all
~~~

Kết hợp filter khi có nhãn quản lý:

~~~bash
docker volume prune --all \
  --filter "label=retention=ephemeral"
~~~

Chỉ dùng filter label nếu volume đã được gắn nhãn theo quy ước tin cậy. Volume có thể chứa dữ liệu quan trọng dù tên có vẻ tạm thời. Trước khi xóa, cần kiểm tra volume inspect, owner, mục đích, backup và khả năng restore.

### docker builder prune

Lệnh này dọn build cache của builder mặc định mà Docker CLI sử dụng:

~~~bash
docker builder prune
~~~

Tùy chọn --all mở rộng từ cache dangling sang toàn bộ build cache không còn được giữ theo tiêu chí của builder:

~~~bash
docker builder prune --all
~~~

Có thể giữ lại một phần dung lượng cache hoặc lọc cache theo thời gian, tùy phiên bản CLI/builder:

~~~bash
docker builder prune \
  --filter "until=168h" \
  --keep-storage 20GB
~~~

Xóa cache không xóa image đã được push lên registry, nhưng có thể khiến lần build sau tải dependency và chạy lại các bước tốn thời gian. Cache dùng chung cũng có thể phục vụ nhiều project; cần đánh giá tác động tới tốc độ và chi phí build.

### docker buildx prune

Buildx có thể quản lý nhiều builder và cache ở các worker khác nhau. Lệnh prune tác động tới builder đang được chọn hoặc builder được chỉ định bằng tùy chọn tương ứng của phiên bản CLI:

~~~bash
docker buildx ls
docker buildx inspect
docker buildx du
docker buildx prune
~~~

Buildx builder có thể là docker driver, docker-container driver, Kubernetes hoặc remote driver. Cache có thể nằm ngoài daemon local. Không mặc định rằng docker system df hiển thị toàn bộ cache của mọi Buildx builder. Hãy kiểm tra builder đang chọn và dùng lệnh du của Buildx để xem dung lượng/cache record liên quan.

### docker system prune

Đây là lệnh tổng hợp, có thể xóa nhiều loại tài nguyên cùng lúc:

~~~bash
docker system prune
~~~

Phạm vi mặc định gồm:

- Container đã dừng.
- Network không được container sử dụng.
- Dangling images.
- Build cache không còn được giữ theo tiêu chí của builder.

Tùy chọn -a hoặc --all mở rộng image cleanup tới tất cả image không được container sử dụng, kể cả image còn tag:

~~~bash
docker system prune --all
~~~

Tùy chọn --volumes thêm bước dọn anonymous volumes không còn được container tham chiếu:

~~~bash
docker system prune --all --volumes
~~~

Lệnh tổng hợp không đồng nghĩa với xóa mọi named volume. Muốn dọn named volume không được tham chiếu, cần xem xét docker volume prune --all riêng. Không dùng system prune --all --volumes như một lệnh “giải phóng dung lượng chung” khi chưa kiểm kê image rollback và dữ liệu volume.

## 3. Nhìn phạm vi bằng sơ đồ

~~~mermaid
flowchart TD
    P[docker system prune] --> C[Container đã dừng]
    P --> N[Network không được dùng]
    P --> I[Dangling images]
    P --> B[Build cache]
    A[--all / -a] --> IA[Mở rộng image tới mọi image không được container dùng]
    V[--volumes] --> VA[Thêm anonymous volumes không được tham chiếu]
    VP[docker volume prune --all] --> VN[Thêm named volumes không được tham chiếu]
    BP[docker builder/buildx prune] --> BC[Cache của builder được chọn]
~~~

Sơ đồ thể hiện phạm vi khái quát. Tùy chọn và loại cache cụ thể có thể khác theo Docker CLI, Engine, builder driver và phiên bản. Luôn xem help của lệnh đang dùng trước khi áp dụng trong automation.

## 4. “Unused” không có cùng nghĩa với “không chạy”

Một tài nguyên có thể không hoạt động nhưng vẫn đang được tham chiếu:

| Tài nguyên | Trạng thái | Có thể bị prune không? |
| --- | --- | --- |
| Container đã dừng | Không chạy | Có, container prune có thể xóa |
| Container đang chạy | Đang chạy | Không thuộc container prune |
| Image được container đã dừng tham chiếu | Không nhất thiết đang chạy | Thường vẫn được giữ vì còn được tham chiếu |
| Network được container đã dừng tham chiếu | Không có traffic | Vẫn được xem là đang dùng |
| Volume được container đã dừng tham chiếu | Không có ghi mới | Vẫn được xem là đang dùng |
| Named volume không còn container tham chiếu | Có thể chứa dữ liệu cũ | Có thể bị volume prune --all xóa |
| Build cache cũ | Không phải container/image runtime | Có thể bị builder prune xóa theo policy |

Điểm cần nhớ: container stopped vẫn tồn tại và có thể giữ tham chiếu tới image, network và volume. Xóa container có thể làm những tài nguyên liên quan trở thành unused, khiến lần prune sau có thể chọn chúng.

Vì vậy, không nên chạy một chuỗi prune liên tiếp mà không kiểm tra tác động của từng bước. Xóa container trước có thể làm volume hoặc network trước đó còn được tham chiếu trở thành ứng viên cho lệnh tiếp theo.

## 5. Filter thu hẹp tập ứng viên như thế nào?

Filter là điều kiện bổ sung cho tập tài nguyên mà lệnh prune vốn đã quản lý. Filter không thay đổi loại tài nguyên của lệnh.

Ví dụ:

~~~bash
docker image prune -a --filter "until=168h"
~~~

Lệnh vẫn chỉ dọn image; -a mở rộng phạm vi image không được container sử dụng, còn until giới hạn theo tuổi image. Nó không xóa container, network hoặc volume.

Các loại filter thường gặp:

| Filter | Ý nghĩa tổng quát | Lưu ý |
| --- | --- | --- |
| until | Chọn tài nguyên cũ hơn mốc thời gian hoặc khoảng thời gian | Cách diễn giải phụ thuộc loại tài nguyên/lệnh |
| label | Chọn tài nguyên có label phù hợp | Label phải tồn tại trên resource được xét |
| label!= | Loại trừ tài nguyên có label phù hợp | Chỉ dùng nếu lệnh/phiên bản hỗ trợ |
| Filter riêng của builder | Chọn cache theo trạng thái, loại hoặc thuộc tính cache | Không dùng filter của image/container cho build cache nếu builder không hỗ trợ |

Ví dụ lọc container ephemeral:

~~~bash
docker container prune \
  --filter "label=ci.ephemeral=true"
~~~

Ví dụ loại trừ image được đánh dấu giữ lại:

~~~bash
docker image prune -a \
  --filter "label!=retention=keep"
~~~

Ví dụ lọc network thuộc CI:

~~~bash
docker network prune \
  --filter "label=owner=ci"
~~~

Cú pháp filter label và các khóa hỗ trợ phải được xác nhận bằng help/tài liệu của lệnh và phiên bản đang chạy. Đừng giả định mọi prune command hỗ trợ cùng một tập filter.

### Filter không thay thế tùy chọn mở rộng phạm vi

| Thành phần lệnh | Vai trò |
| --- | --- |
| docker image prune | Chọn nhóm dangling images |
| docker image prune -a | Mở rộng tới image không được container dùng |
| docker volume prune | Dọn anonymous volume unused theo mặc định |
| docker volume prune --all | Mở rộng tới named volume unused |
| docker system prune | Chạy cleanup trên nhiều nhóm tài nguyên mặc định |
| docker system prune --all | Mở rộng phạm vi image |
| docker system prune --volumes | Thêm anonymous volume vào phạm vi |
| --filter | Thu hẹp tập ứng viên trong phạm vi lệnh/tùy chọn đã chọn |
| --force | Bỏ bước xác nhận tương tác; không phải bộ lọc |

Một lệnh có filter rất hẹp vẫn có thể nguy hiểm nếu tùy chọn -a hoặc --all đã mở rộng loại tài nguyên được chọn. Ngược lại, filter không làm một lệnh container prune bắt đầu xóa image.

## 6. Hiểu filter until trước khi chọn thời hạn

Filter until thường nhận thời điểm hoặc khoảng thời gian. Ví dụ:

~~~bash
docker image prune -a --filter "until=168h"
~~~

Ý định thường là chỉ xét image cũ hơn khoảng bảy ngày. Tuy nhiên, mốc thời gian được so sánh với metadata thời gian của loại resource mà lệnh đang xử lý; nó không phải lúc nào cũng là thời điểm resource ngừng được sử dụng.

Cần phân biệt:

- Tuổi image thường dựa trên thời điểm image được tạo.
- Tuổi container dựa trên thời điểm container được tạo, không nhất thiết là thời gian kể từ khi stop.
- Network và volume có metadata thời gian riêng.
- Build cache có semantics tuổi/last-used do builder quản lý.

Một policy “xóa tài nguyên không hoạt động trong bảy ngày” không thể được triển khai chính xác bằng cách áp dụng until=168h cho mọi loại prune mà không kiểm tra semantics từng lệnh.

Khi chạy trên daemon remote, thời gian được diễn giải ở phía daemon/builder theo cơ chế của công cụ. Hãy đồng bộ thời gian hệ thống và ghi lại thời điểm chạy cleanup.

## 7. Dùng label làm chính sách giữ/xóa

Label giúp phân loại resource ngay khi tạo. Ví dụ container CI:

~~~bash
docker run -d \
  --label ci.ephemeral=true \
  --label owner=team-orders \
  --label retention=7d \
  example/orders-api:test
~~~

Sau đó có thể chọn container có label phù hợp:

~~~bash
docker container prune \
  --filter "label=ci.ephemeral=true"
~~~

Image cũng có thể được gắn label trong Dockerfile:

~~~dockerfile
LABEL ci.ephemeral=true
LABEL owner=team-orders
LABEL retention=7d
~~~

Không phải mọi metadata label đều được truyền hoặc áp dụng giống nhau cho mọi loại resource. Với image, label trong image config có thể được dùng để lọc image; với container, label có thể được thêm khi tạo container; với volume/network, cần khai báo label lúc tạo resource.

Một quy ước label nên có:

- owner hoặc team chịu trách nhiệm.
- môi trường như dev/test/staging/prod.
- mục đích resource.
- retention class.
- trạng thái giữ lại hoặc loại trừ cleanup.
- ticket/change reference nếu resource cần tồn tại tạm thời.

Không dùng label do mã không tin cậy tự khai báo làm căn cứ duy nhất để xóa resource nhạy cảm. Pipeline cleanup nên kiểm tra owner, project và phạm vi daemon.

## 8. Kiểm kê trước khi prune

Docker không cung cấp một chế độ dry-run phổ quát cho mọi prune command. Lệnh docker system df giúp xem mức sử dụng, nhưng không phải bản mô phỏng chính xác danh sách sẽ bị xóa.

Bắt đầu bằng việc xác nhận daemon/context:

~~~bash
docker context show
docker info
~~~

Nếu context trỏ tới remote daemon, các lệnh prune sẽ tác động lên daemon đó. Không dựa vào hostname của terminal để đoán target.

Xem dung lượng:

~~~bash
docker system df
docker system df -v
~~~

Liệt kê container:

~~~bash
docker ps -a
docker ps -a --filter status=exited
~~~

Liệt kê image:

~~~bash
docker image ls -a
docker image ls --filter dangling=true
~~~

Liệt kê network và volume:

~~~bash
docker network ls
docker volume ls
docker volume inspect VOLUME_NAME
~~~

Xem Buildx builder/cache:

~~~bash
docker buildx ls
docker buildx inspect
docker buildx du
~~~

Các lệnh liệt kê hỗ trợ xác định ứng viên nhưng không thay thế việc kiểm tra quan hệ tham chiếu, owner và retention policy. Với dữ liệu quan trọng, cần xác nhận backup/restore trước khi xóa.

## 9. Vì sao docker system df không phải dry-run?

docker system df báo cáo dung lượng Docker đang sử dụng và phần có thể reclaim theo cách Docker tính toán. Nó không nhất thiết cho biết chính xác resource nào sẽ bị xóa sau một chuỗi lệnh prune có filter.

Các lý do:

- Layer có thể được chia sẻ giữa nhiều image.
- Image không được container dùng có thể vẫn cần cho rollback.
- Volume có thể chứa dữ liệu không thể tái tạo.
- Filter label hoặc until thay đổi tập ứng viên.
- Buildx cache có thể nằm ở builder khác.
- Resource có thể được tạo hoặc sử dụng trong lúc kiểm kê.
- Remote context có thể trỏ tới daemon khác với daemon người vận hành nghĩ.

Hãy xem df là bước quan sát dung lượng, rồi kiểm tra resource cụ thể bằng ps, image ls, volume inspect, network inspect và builder du. Nếu yêu cầu chính xác danh sách sẽ xóa, cần công cụ inventory riêng mô phỏng cùng điều kiện filter hoặc kiểm tra từng resource; không giả định lệnh prune có dry-run.

## 10. Quy trình dọn dẹp an toàn theo từng loại

Một runbook thận trọng có thể gồm:

1. Xác nhận Docker context và builder target.
2. Ghi lại dung lượng trước cleanup bằng docker system df -v và docker buildx du.
3. Liệt kê resource theo loại.
4. Xác định owner, môi trường, label và mục đích.
5. Kiểm tra image có cần cho rollback/offline deployment không.
6. Kiểm tra volume có dữ liệu cần giữ và backup restore đã thử chưa.
7. Chọn lệnh prune cụ thể, không bắt đầu bằng system prune rộng.
8. Dùng filter hẹp đã kiểm chứng.
9. Đọc prompt xác nhận và số lượng resource trước khi tiếp tục.
10. Chạy cleanup trong maintenance window nếu host dùng chung.
11. Kiểm tra lại resource, dung lượng và workload sau cleanup.
12. Ghi log người chạy, daemon target, lệnh, filter, thời gian và kết quả.

Ví dụ dọn container CI cũ:

~~~bash
docker container prune \
  --filter "until=168h" \
  --filter "label=ci.ephemeral=true"
~~~

Sau đó mới xem xét image candidate cùng label:

~~~bash
docker image prune -a \
  --filter "until=168h" \
  --filter "label=ci.ephemeral=true"
~~~

Hai lệnh có phạm vi khác nhau. Xóa container có thể làm image/volume/network mất tham chiếu; hãy kiểm tra dữ liệu trước khi chạy lệnh tiếp theo.

## 11. Ví dụ chính sách cleanup theo từng nhóm

### Container tạm của CI

Gắn label khi tạo container:

~~~bash
docker run --label ci.ephemeral=true \
  --label owner=ci-runner-01 \
  example/test-runner:latest
~~~

Cleanup container đã dừng theo tuổi và label:

~~~bash
docker container prune \
  --filter "until=72h" \
  --filter "label=ci.ephemeral=true"
~~~

Nếu container vẫn chạy, container prune không xóa nó. Cần có quy trình stop/terminate riêng sau khi xác định job đã kết thúc và không còn cần process.

### Image build tạm

~~~bash
docker image prune -a \
  --filter "until=168h" \
  --filter "label=ci.ephemeral=true"
~~~

Chỉ dùng nếu image được tạo với label phù hợp và không cần giữ làm release candidate. Image release nên có retention policy khác và được giữ theo digest.

### Build cache

~~~bash
docker builder prune \
  --filter "until=168h" \
  --keep-storage 20GB
~~~

Mục tiêu là dọn cache cũ và giữ một mức dung lượng cache theo khả năng của builder/CLI. Trước khi đưa vào cron hoặc CI, kiểm tra docker builder prune --help vì cờ và filter hỗ trợ có thể khác phiên bản.

### Volume tạm

~~~bash
docker volume prune \
  --filter "label=retention=ephemeral"
~~~

Lệnh mặc định không bao gồm named volume trong cùng phạm vi với tùy chọn --all. Nếu dùng:

~~~bash
docker volume prune --all \
  --filter "label=retention=ephemeral"
~~~

thì named volume không còn được container tham chiếu cũng có thể trở thành ứng viên. Không gắn label ephemeral cho volume chứa database hoặc dữ liệu người dùng.

## 12. Tác động tới Compose project

Compose có lệnh down riêng:

~~~bash
docker compose down
~~~

Lệnh này dừng và xóa container cùng network do Compose project tạo, nhưng mặc định giữ named volumes được khai báo trong project. Tùy chọn -v hoặc --volumes có thể xóa named volumes khai báo trong Compose file và anonymous volumes gắn với container; external volumes không bị xóa theo cách đó.

~~~bash
docker compose down --volumes
~~~

Đây không phải lệnh prune. Nó có phạm vi theo project Compose và có thể xóa dữ liệu persistent của project. Không dùng down --volumes như bước cleanup mặc định cho database development hoặc production.

Docker prune hoạt động trên tài nguyên của daemon theo tiêu chí unused, không chỉ một Compose project. Nếu nhiều project dùng chung daemon, một lệnh prune rộng có thể tác động tới tài nguyên của project khác nếu tài nguyên đó đủ điều kiện.

## 13. Build cache và chi phí của việc dọn quá thường xuyên

Build cache giúp tránh chạy lại các bước không thay đổi. Khi cache bị xóa:

- Dependency có thể phải tải lại.
- Package manager phải resolve/cài lại.
- Compiler phải biên dịch lại.
- Build multi-stage có thể tốn thời gian hơn.
- CI có thể tăng network egress và tải lên registry.
- Nhiều job đồng thời có thể cạnh tranh tài nguyên khi cache lạnh.

Không nên đặt lịch prune toàn bộ build cache quá thường xuyên chỉ vì dung lượng tăng. Cần đo cache hit rate, thời gian build, dung lượng và tốc độ tăng cache trước khi chọn retention.

Với Buildx remote builder, cache có thể được chia sẻ hoặc lưu ở worker riêng. Dọn cache trên builder A không đồng nghĩa cache trên builder B được dọn. Ghi rõ builder name và storage target trong automation.

## 14. Bảo vệ volume và dữ liệu lâu dài

Volume có thể chứa dữ liệu mà image không thể tái tạo:

- Database files.
- Upload của người dùng.
- Queue state.
- Index hoặc search data.
- Chứng thư và file cấu hình được quản lý riêng.
- Dữ liệu phục vụ test có giá trị.

Trước khi prune volume:

1. Kiểm tra volume inspect để xem driver, mountpoint và labels.
2. Xác định container nào từng dùng volume.
3. Xác nhận dữ liệu có thể tái tạo hay không.
4. Kiểm tra backup gần nhất và thử restore.
5. Kiểm tra retention, owner và môi trường.
6. Xóa theo label hoặc danh sách được phê duyệt.
7. Xác minh ứng dụng còn dữ liệu cần thiết sau cleanup.

Một volume không được container tham chiếu không đồng nghĩa dữ liệu vô dụng. Có thể nó là bản backup tạm, dữ liệu chờ migration hoặc volume của container đã bị xóa ngoài quy trình.

## 15. Prune trên host dùng chung và CI runner

Docker daemon dùng chung là vùng tài nguyên chung. Một job cleanup có thể ảnh hưởng tới build hoặc test của job khác.

Rủi ro:

- Job khác đang cần image local để test offline.
- Cache bị xóa khi pipeline khác sắp build.
- Container đã dừng nhưng đang được giữ để debug.
- Network/volume được tạo cho một workflow chưa kết thúc.
- Runner đang phục vụ project khác có retention khác nhau.

Biện pháp:

- Tách daemon/runner theo nhóm tin cậy và mức độ quan trọng.
- Dùng label chứa owner, project và retention class.
- Chạy cleanup theo lịch và có lock khi cần.
- Không chạy prune rộng trong mỗi job pull request.
- Giới hạn quyền thực thi prune cho identity quản trị runner.
- Giữ image release và cache quan trọng theo policy.
- Ghi audit log và gửi thông báo khi cleanup vượt ngưỡng.
- Với runner ephemeral, ưu tiên hủy toàn bộ VM/worker sau job thay vì dọn thủ công nhiều resource dùng chung.

Nếu runner dùng remote Docker context, cleanup cần được điều phối ở đúng nơi quản lý daemon. Không để một job từ repository không tin cậy tự chọn context rồi chạy prune trên shared host.

## 16. Prune local daemon khác với xóa image trên registry

Các lệnh docker image prune và docker system prune dọn tài nguyên local của daemon đang được chọn. Chúng không xóa image trên registry như Docker Hub hoặc private registry.

Xóa artifact trên registry là thao tác quản lý repository/tag/manifest/blob riêng. Garbage collection của registry có thể có tác động lớn và chính sách retention riêng.

Cần phân biệt:

| Nơi lưu | Cách quản lý |
| --- | --- |
| Local Docker images | docker image prune hoặc system prune |
| Local containers/networks/volumes | Các lệnh prune theo loại |
| Local/selected builder cache | docker builder prune hoặc docker buildx prune |
| Remote registry tags/manifests | Registry API, retention policy hoặc công cụ quản trị registry |
| Registry blob storage | Garbage collection theo quy trình của registry |
| Backup volume/database | Backup lifecycle và storage retention riêng |

Xóa image local không làm mất artifact trong registry, nhưng nếu registry đã xóa artifact hoặc mất quyền truy cập, local prune có thể làm mất bản cuối cùng còn dùng được. Kiểm tra registry retention trước khi xóa image local quan trọng.

## 17. Các lỗi thường gặp khi chọn sai phạm vi

| Triệu chứng | Nguyên nhân | Cách phòng tránh |
| --- | --- | --- |
| Mất image rollback | Dùng image prune -a trên image không có container tham chiếu | Giữ release digest theo retention policy |
| Database không còn dữ liệu | Dùng volume prune --all hoặc compose down -v | Kiểm tra volume và backup trước khi xóa |
| Build CI chậm đột ngột | Xóa build cache quá rộng/quá thường xuyên | Theo dõi cache hit rate và giữ storage hợp lý |
| Network test bị mất | Prune network khi container/project chưa được kiểm kê | Kiểm tra network inspect và project owner |
| Resource ở daemon khác bị xóa | Docker context đang trỏ remote host | Xác nhận docker context show và docker info |
| Filter không chọn đúng | Label thiếu/sai hoặc filter không được lệnh hỗ trợ | Kiểm tra resource labels và command help |
| Tài nguyên mới tạo cũng bị chọn | Dùng until không hiểu semantics của loại resource | Xác nhận mốc thời gian và metadata |
| Dọn xong vẫn thiếu dung lượng | Layer dùng chung hoặc dữ liệu nằm ngoài phạm vi prune | Xem system df -v và storage host |
| Cleanup ảnh hưởng job khác | Shared daemon và không có điều phối | Runner riêng, lock và cleanup theo owner |
| Nghĩ registry đã bị xóa | Nhầm local prune với registry deletion | Kiểm tra local daemon và registry riêng |

## 18. Checklist trước khi chạy prune

| Hạng mục | Câu hỏi cần xác nhận |
| --- | --- |
| Target | Docker context và daemon có đúng host không? |
| Scope | Lệnh đang xóa container, image, network, volume hay cache? |
| Expansion | Có dùng -a, --all hoặc --volumes làm rộng phạm vi không? |
| References | Resource có đang được container hoặc project tham chiếu không? |
| Labels | Label có phản ánh owner và retention policy đáng tin cậy không? |
| Age | until được diễn giải theo thời điểm nào của loại resource này? |
| Volumes | Dữ liệu có cần giữ và backup có thể restore không? |
| Images | Image có cần cho rollback hoặc môi trường offline không? |
| Cache | Xóa cache ảnh hưởng thời gian/chi phí build ra sao? |
| Builder | Buildx đang dùng builder nào và cache nằm ở đâu? |
| Shared host | Có job/project khác đang dùng cùng daemon không? |
| Preview | Đã kiểm kê resource cụ thể chưa; có hiểu df không phải dry-run không? |
| Confirmation | Có bỏ qua prompt bằng --force không? Có thật sự cần không? |
| Audit | Có lưu command, filter, target, người chạy và kết quả không? |
| Verification | Đã kiểm tra dung lượng và workload sau cleanup chưa? |

## Những ngộ nhận thường gặp

**“docker system prune xóa tất cả tài nguyên Docker.”** Lệnh chỉ dọn các nhóm tài nguyên thuộc phạm vi mặc định và điều kiện unused; volumes cần tùy chọn, named volumes có quy tắc riêng, còn registry là hệ thống khác.

**“Filter until=168h nghĩa là mọi thứ không hoạt động bảy ngày.”** until được áp dụng theo metadata và semantics của từng loại tài nguyên; với container, mốc có thể dựa trên thời điểm tạo chứ không phải lúc dừng.

**“Image còn tag thì image prune không thể xóa.”** image prune -a có thể xóa image còn tag nếu không được container tham chiếu.

**“Volume không được container chạy dùng thì có thể xóa.”** Container đã dừng vẫn có thể tham chiếu volume. Ngược lại, volume không còn container tham chiếu vẫn có thể chứa dữ liệu cần giữ.

**“Mount volume không có nghĩa dữ liệu lâu dài.”** Volume là cơ chế lưu trữ; độ bền và khả năng phục hồi phụ thuộc driver, host/storage backend và backup policy.

**“docker system df là dry-run.”** Đây là báo cáo dung lượng, không mô phỏng chính xác danh sách resource sẽ bị xóa bởi filter cụ thể.

**“Read-only hoặc filter label tự bảo đảm an toàn.”** Filter chỉ giới hạn ứng viên theo điều kiện; cần xác minh label, target daemon và nội dung dữ liệu.

**“Prune local sẽ xóa image trên registry.”** Local daemon và registry có vòng đời riêng. Xóa local image không đồng nghĩa xóa remote artifact.

**“Chạy prune thường xuyên luôn tốt.”** Dọn quá rộng làm mất cache, tăng thời gian build và có thể xóa artifact cần cho rollback.

## Kết luận

Mỗi lệnh prune quản lý một nhóm tài nguyên và có định nghĩa riêng về unused. Container prune xóa container đã dừng; image prune mặc định tập trung vào dangling images và -a mở rộng tới image không được container dùng; network prune dọn network không được container tham chiếu; volume prune cần đặc biệt chú ý anonymous và named volume; builder/buildx prune quản lý cache của builder; system prune kết hợp nhiều nhóm nhưng không thay thế mọi lệnh cleanup chuyên biệt.

Trước khi áp dụng filter, hãy xác nhận Docker context, hiểu phạm vi mặc định, nhận diện tùy chọn mở rộng như -a, --all và --volumes, rồi mới chọn until hoặc label. Dùng system df, danh sách resource, inspect và builder du để kiểm kê; nhớ rằng các báo cáo này không phải dry-run. Với volume, image rollback và shared builder, cần retention, backup và approval rõ ràng. Cleanup an toàn là thao tác có mục tiêu, có bằng chứng và có thể kiểm tra sau khi chạy, không phải một lệnh prune rộng được đưa vào cron mà không hiểu tác động.
