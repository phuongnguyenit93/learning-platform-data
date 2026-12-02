# Bảo trì tài nguyên và giữ môi trường thực hành ổn định

## Phân biệt image dangling với image không còn container tham chiếu

Khi quản lý Docker host, danh sách image thường có cả image đang được container sử dụng, image vẫn có tag nhưng chưa được container nào dùng, và image không còn tag. Ba trạng thái này không giống nhau. **Dangling image** là image không có tag và không được container nào tham chiếu. **Unused image** là image không được bất kỳ container hiện có nào tham chiếu; nó có thể vẫn có tag. Vì vậy, mọi dangling image đều thuộc nhóm không được container tham chiếu, nhưng một image không được container tham chiếu chưa chắc là dangling.

Sự khác biệt ảnh hưởng trực tiếp đến việc dọn dẹp. Lệnh **docker image prune** mặc định xóa dangling image. Lệnh **docker image prune -a** rộng hơn: xóa tất cả image không được ít nhất một container hiện có tham chiếu, bao gồm cả image còn tag. Container đã dừng vẫn là container hiện có và vẫn giữ tham chiếu tới image; chỉ nhìn danh sách container đang chạy sẽ khiến người vận hành đánh giá sai image nào có thể xóa.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Phân biệt đúng dangling image với unused image giúp kiểm soát dung lượng đĩa, giữ lại artifact cần rollback và tránh xóa nhầm image mà container đã dừng vẫn cần dùng.

### 1. Image, tag, image ID và container reference

Trước khi dọn dẹp, cần phân biệt các định danh:

- **Image:** đối tượng bất biến về nội dung filesystem/configuration được dùng làm mẫu tạo container.
- **Tag:** tên có thể thay đổi, ví dụ team/api:1.4 hoặc team/api:stable, trỏ tới một image.
- **Image ID:** định danh nội bộ của image content/config trong Docker Engine, thường hiển thị dạng sha256.
- **Repo digest:** digest gắn với manifest hoặc image index trên registry, thường dùng để pin artifact chính xác.
- **Container reference:** container lưu image ID mà nó được tạo từ đó; container cũng lưu tên image ban đầu trong cấu hình để phục vụ hiển thị/truy vết.

Tag không phải bản sao image. Nhiều tag có thể cùng trỏ tới một image ID. Khi một tag bị xóa hoặc được cập nhật sang image khác, nội dung image có thể vẫn được giữ vì còn tag khác hoặc container đang tham chiếu.

Kiểm tra danh sách image:

~~~bash
docker image ls
docker image ls --no-trunc --digests
~~~

Kiểm tra container đang chạy và cả container đã dừng:

~~~bash
docker container ls
docker container ls -a
~~~

Lệnh thứ hai quan trọng khi xác định image có còn được tham chiếu hay không. Một container đã exited vẫn tồn tại trong Docker Engine cho tới khi bị xóa; image mà nó sử dụng vẫn được xem là đang được container tham chiếu.

### 2. Dangling image là gì?

Dangling image là image không có repository/tag và không được container nào tham chiếu. Trong kết quả Docker CLI, image không có tên thường xuất hiện với repository và tag là &lt;none&gt;:

~~~text
REPOSITORY   TAG       IMAGE ID       CREATED        SIZE
<none>       <none>    4a12bc34de56   2 hours ago    180MB
~~~

Có thể liệt kê dangling image:

~~~bash
docker image ls --filter dangling=true
~~~

Hoặc lấy ID:

~~~bash
docker image ls --filter dangling=true --quiet
~~~

Các trường hợp thường tạo dangling image:

- Build lại cùng repository/tag khiến tag được chuyển sang image mới; image cũ không còn tag nào.
- Xóa tag cuối cùng của một image bằng docker image rm.
- Quá trình build hoặc retag để lại image trung gian không còn tag và không có container tham chiếu.
- Một thao tác publish/build thất bại hoặc quy trình CI tạo nhiều image tạm rồi không gắn tag cuối cùng.

Không phải mọi dòng &lt;none&gt;:&lt;none&gt; đều nên bị xóa ngay. Hãy kiểm tra container reference và mục đích giữ lại trước khi prune, nhất là trên host dùng chung cho nhiều môi trường.

### 3. Image không còn container tham chiếu là gì?

Unused image là image không được container hiện có tham chiếu. Image này có thể:

- Không có tag và cũng không có container tham chiếu: dangling image.
- Có một hoặc nhiều tag nhưng không có container tham chiếu: unused tagged image.

Ví dụ:

~~~text
REPOSITORY          TAG       IMAGE ID       CREATED       SIZE
team/api            1.4       1ab2cd34ef56   3 days ago    210MB
team/worker         2.1       7ab8cd90ef12   1 day ago     160MB
<none>              <none>    9a10bc11de12   5 days ago    95MB
~~~

Giả sử không có container nào tham chiếu tới ba image trên. Image team/api:1.4 và team/worker:2.1 là unused nhưng vẫn được tag; image &lt;none&gt;:&lt;none&gt; là dangling. Lệnh prune mặc định chỉ nhắm nhóm dangling. Lệnh prune với tùy chọn -a có thể xóa cả hai image còn tag vì không container nào đang dùng chúng.

Một image có tag không đồng nghĩa nó đang được dùng. Tag chỉ giúp con người và công cụ tìm image; việc container có tham chiếu tới image hay không là quan hệ riêng.

### 4. Container đã dừng vẫn giữ tham chiếu image

Đây là điểm dễ gây xóa nhầm nhất. Lệnh docker container ls chỉ liệt kê container đang chạy. Muốn xem tất cả container, phải dùng:

~~~bash
docker container ls -a
~~~

Ví dụ:

~~~text
CONTAINER ID   IMAGE          STATUS
8d2c...        team/api:1.4   Up 3 hours
9e3a...        team/worker:2.1 Exited (0) 2 days ago
~~~

Image team/worker:2.1 vẫn được container đã dừng tham chiếu. Do đó, nó không thuộc nhóm unused theo quy tắc prune dựa trên container hiện có. Nếu xóa container đã dừng bằng docker container rm, image có thể trở thành unused và đủ điều kiện cho docker image prune -a.

Tham chiếu được giữ bởi container object, không phụ thuộc container có đang chạy hay không. Trước khi xóa container đã dừng, cần kiểm tra liệu nó có được giữ để điều tra, audit, rollback, xem log, copy file hoặc tái khởi động hay không.

### 5. Xem image ID mà container thực sự sử dụng

Trường Image trong docker inspect là image ID mà container được tạo từ đó. Trường Config.Image là chuỗi tham chiếu ban đầu, thường là tên repository/tag:

~~~bash
docker container inspect --format \
  'Container={{.Name}} ImageID={{.Image}} ConfigImage={{.Config.Image}} Status={{.State.Status}}' \
  api
~~~

Ví dụ output:

~~~text
Container=/api ImageID=sha256:1ab2... ConfigImage=team/api:1.4 Status=exited
~~~

Config.Image có thể là tag đã thay đổi hoặc không còn tồn tại như tag hiện tại. Image ID cho biết content mà container thực sự tham chiếu. Vì vậy, khi cần đối chiếu image được dùng, ưu tiên trường .Image thay vì chỉ so chuỗi .Config.Image.

Liệt kê ID image của mọi container:

~~~bash
docker container ls -aq
docker container inspect --format '{{.Id}} {{.Image}} {{.Config.Image}} {{.State.Status}}' $(docker container ls -aq)
~~~

Lệnh thứ hai minh họa trên shell kiểu POSIX và giả định có ít nhất một container. Nếu danh sách container rỗng, phần thay thế lệnh sẽ không có argument; trong script tự động cần xử lý trường hợp rỗng trước khi gọi inspect. Với PowerShell, cách truyền danh sách ID cần dùng cú pháp PowerShell tương ứng.

### 6. Tag và image reference thay đổi như thế nào?

Giả sử tag team/api:stable ban đầu trỏ tới image ID A. Sau khi build và push bản mới, tag stable được chuyển sang image ID B:

~~~text
Trước:
team/api:stable  ---> image A

Sau khi cập nhật tag:
team/api:stable  ---> image B

Container cũ:
container-old    ---> image A
Container mới:
container-new    ---> image B
~~~

Image A không còn tag nhưng container-old vẫn tham chiếu. Vì còn container reference, image A không phải dangling theo định nghĩa Docker CLI và không thuộc nhóm unused. Khi container-old bị xóa, image A có thể trở thành dangling nếu không còn tag hoặc container nào khác tham chiếu.

Nếu image A vẫn có một tag khác, ví dụ team/api:1.3, nó là tagged image. Nếu không có container nào dùng nó, nó là unused tagged image và chỉ được dọn bởi phạm vi prune rộng hơn.

### 7. Nhiều tag có thể cùng trỏ tới một image

Ví dụ:

~~~text
team/api:1.4       \
team/api:stable    +----> image ID 1ab2...
team/api:release   /
~~~

Ba tag không có nghĩa là ba image độc lập. Xóa một tag không làm mất image nếu tag khác vẫn trỏ tới cùng image ID hoặc container đang tham chiếu image.

Kiểm tra tag và digest:

~~~bash
docker image ls --digests team/api
docker image inspect team/api:1.4
~~~

Khi đánh giá dung lượng, không cộng SIZE của từng tag như thể mỗi tag chứa một bản dữ liệu riêng. Docker lưu các layer có thể được chia sẻ giữa nhiều image; dung lượng thực sự có thể thu hồi phụ thuộc layer nào còn được image khác hoặc container khác sử dụng.

### 8. Dangling image khác build cache

Image và build cache là hai loại tài nguyên khác nhau:

- Image là artifact có thể được dùng để tạo container.
- Build cache lưu kết quả trung gian để tăng tốc các lần build tiếp theo.
- Layer có thể được chia sẻ giữa nhiều image.
- Cache mount có thể lưu dependency hoặc dữ liệu công cụ build riêng với image cuối.

Lệnh docker image prune dọn image theo quy tắc dangling/unused. Nó không đồng nghĩa với việc dọn toàn bộ BuildKit cache. Các lệnh liên quan build cache gồm:

~~~bash
docker builder prune
docker buildx du
docker buildx prune
~~~

Phạm vi cache phụ thuộc builder/driver và lệnh được sử dụng. Không chạy builder prune chỉ vì thấy dangling image; trước tiên xác định phần dung lượng đang bị chiếm bởi image hay cache bằng docker system df -v.

### 9. Đo dung lượng trước khi dọn

Xem tổng quan:

~~~bash
docker system df
~~~

Xem chi tiết:

~~~bash
docker system df -v
~~~

Kết quả thường phân tách Images, Containers, Local Volumes và Build Cache. Với image, Docker có thể hiển thị số image, dung lượng, số image đang được sử dụng và dung lượng có thể reclaim. Các layer dùng chung khiến tổng kích thước hiển thị không bằng dung lượng thực sự có thể giải phóng.

Nên ghi nhận trước khi dọn:

- Số lượng dangling image.
- Số lượng unused tagged image.
- Container đang chạy và container đã dừng.
- Dung lượng build cache.
- Volume và dữ liệu persistent.
- Image/digest cần giữ để rollback hoặc tái tạo môi trường.

Không dùng tổng SIZE trong docker image ls làm con số chính xác về dung lượng sẽ được giải phóng. Dùng docker system df -v để hiểu layer sharing và reclaimable space.

### 10. Lệnh prune mặc định và prune -a

Lệnh:

~~~bash
docker image prune
~~~

xóa dangling image. Docker thường yêu cầu xác nhận trước khi thực hiện. Đây là phạm vi hẹp hơn, phù hợp cho bảo trì định kỳ khi đã hiểu quy tắc dangling.

Lệnh:

~~~bash
docker image prune -a
~~~

xóa mọi image không được ít nhất một container hiện có tham chiếu. Phạm vi này bao gồm image còn tag nhưng không được container nào sử dụng. Trước khi dùng, hãy kiểm tra image có được giữ làm artifact rollback, cache triển khai hoặc nguồn cho công việc sắp tới hay không.

Trong automation có thể thêm -f để bỏ prompt:

~~~bash
docker image prune -a -f
~~~

Chỉ dùng chế độ không hỏi xác nhận khi policy dọn dẹp đã được định nghĩa, phạm vi host rõ ràng, có retention phù hợp và job có log/audit. Không đặt lệnh prune -a -f tùy tiện trong cron hoặc pipeline dùng chung.

### 11. Bộ lọc thời gian và label

Docker image prune hỗ trợ một số filter, tùy phiên bản Engine:

~~~bash
docker image prune --filter "until=168h"
docker image prune -a --filter "until=168h"
~~~

Filter until giới hạn image theo thời điểm tạo, nhưng không thay thế việc kiểm tra reference. Với prune -a, image vẫn phải thuộc nhóm không được container tham chiếu mới đủ điều kiện. Image mới tạo nhưng không dùng có thể bị dọn nếu thỏa điều kiện filter.

Có thể dùng label để quản lý image tạm:

~~~dockerfile
LABEL cleanup.scope="ci-temporary"
~~~

Và lọc khi prune nếu chính sách hỗ trợ:

~~~bash
docker image prune -a --filter "label=cleanup.scope=ci-temporary"
~~~

Label giúp nhận diện artifact theo quy ước, không phải cơ chế bảo vệ tuyệt đối. Cần kiểm tra filter label được hỗ trợ trong phiên bản Docker Engine đang vận hành và bảo đảm label được gắn vào image cuối cùng.

### 12. Liệt kê dangling image trước khi xóa

Quy trình xem trước:

~~~bash
docker image ls --filter dangling=true --no-trunc
docker image ls --filter dangling=true --quiet
docker system df -v
~~~

Lệnh prune không có chế độ dry-run chuẩn để liệt kê chính xác mọi đối tượng sẽ bị xóa trước khi thực thi. Vì vậy, hãy lưu danh sách image ID, tag/digest và thời điểm tạo trước khi prune. Trong môi trường production, đối chiếu với danh sách image được phép xóa và retention policy.

Không dùng lệnh xóa theo danh sách ID đã lưu quá lâu mà không kiểm tra lại. Trong khoảng thời gian đó, image có thể được tag lại, container mới có thể được tạo hoặc quy trình deploy có thể thay đổi reference.

### 13. Xác định image còn được container nào tham chiếu

Để tìm container theo image hoặc ancestor, có thể dùng filter ancestor:

~~~bash
docker container ls -a --filter ancestor=team/api:1.4
~~~

Filter ancestor có thể trả về container dùng image chỉ định hoặc image dẫn xuất từ nó, tùy quan hệ image. Đây là cách kiểm tra hữu ích nhưng cần hiểu phạm vi filter; để đối chiếu chính xác container với image ID, dùng docker container inspect.

Ví dụ xem container và image ID:

~~~bash
docker container ls -aq | xargs -r docker container inspect \
  --format '{{.Name}} {{.Image}} {{.Config.Image}} {{.State.Status}}'
~~~

Trên Linux, xargs -r tránh gọi inspect khi danh sách rỗng. Nếu chạy trên Windows PowerShell, dùng pipeline object/cú pháp native thay vì sao chép nguyên lệnh POSIX.

Nếu container đã dừng nhưng vẫn được giữ lại để điều tra, image của nó vẫn đang được tham chiếu. Nếu muốn giải phóng image, cần quyết định riêng có xóa container cũ hay không; không xóa container chỉ để làm image đủ điều kiện prune.

### 14. Xóa tag không đồng nghĩa xóa image content

Lệnh:

~~~bash
docker image rm team/api:1.4
~~~

có thể chỉ gỡ tag team/api:1.4. Nếu cùng image ID còn tag khác hoặc container reference, image content vẫn được giữ.

Nếu muốn gỡ một tag cụ thể mà không ảnh hưởng tag khác, chỉ định chính xác repository:tag. Tránh dùng image ID khi mục tiêu chỉ là bỏ một alias, vì thao tác theo ID có thể tác động tới nhiều tag gắn cùng image object.

Kiểm tra trước và sau:

~~~bash
docker image ls --no-trunc
docker image inspect team/api:1.4
~~~

Sau khi xóa tag, inspect theo tag đó sẽ không còn tìm thấy reference nếu tag đã bị gỡ; image vẫn có thể tồn tại dưới tag khác hoặc do container tham chiếu.

### 15. Image dangling có thể được giữ bởi container

Hãy phân biệt việc image không có tag với việc image không còn reference. Nếu một tag cuối cùng bị xóa trong khi container được tạo từ image vẫn tồn tại, container vẫn giữ image reference theo ID. Khi đó không nên kết luận image có thể bị prune chỉ dựa vào việc docker image ls hiển thị &lt;none&gt;.

Kiểm tra:

~~~bash
docker container ls -a
docker container inspect --format '{{.Name}} {{.Image}} {{.State.Status}}' CONTAINER
docker image ls --no-trunc
~~~

Nếu container tham chiếu image ID đó, giữ lại container hoặc image theo mục đích vận hành. Khi container bị xóa và không còn tag/reference nào khác, image có thể trở thành dangling và được prune trong lần dọn tiếp theo.

### 16. Quan hệ với multi-stage build và image trung gian

Multi-stage build tạo nhiều stage nhưng không phải mọi stage đều trở thành image tag có thể triển khai. BuildKit có thể lưu kết quả trung gian trong build cache; một số workflow hoặc builder cũ có thể để lại image trung gian hiển thị trong danh sách image.

Không nên đồng nhất:

- Image cuối cùng có tag phát hành.
- Image trung gian không tag.
- Layer được chia sẻ.
- Build cache của BuildKit.

Nếu cần giữ artifact cho debug, có thể gắn tag rõ ràng cho image debug hoặc publish artifact riêng theo retention policy. Nếu không cần, dọn cache bằng công cụ cache phù hợp thay vì giả định docker image prune sẽ giải phóng tất cả dữ liệu build.

### 17. Tác động của prune tới rollback và môi trường offline

Image không được container hiện có tham chiếu vẫn có thể quan trọng:

- Image của bản phát hành trước dùng cho rollback nhanh.
- Image đã pull sẵn cho môi trường offline hoặc mạng hạn chế.
- Image debug được giữ để điều tra sự cố.
- Image nền được dùng trong build sắp tới.
- Image đã được kiểm thử nhưng chưa triển khai.

Docker không biết ý định giữ lại của đội vận hành. Với prune -a, image có tag nhưng không có container reference vẫn có thể bị xóa. Nếu cần giữ image để rollback hoặc triển khai offline, hãy áp dụng retention policy rõ ràng, lưu image ở registry bền vững và pin bằng digest thay vì dựa vào image local trên một host.

Một quy trình rollback tốt nên có thể pull lại artifact theo digest từ registry. Image local chỉ là cache thuận tiện, không phải kho lưu trữ release đáng tin cậy duy nhất.

### 18. Dọn container và image theo thứ tự có kiểm soát

Nếu mục tiêu là giải phóng cả container đã dừng và image không còn được tham chiếu, cần hiểu thứ tự:

1. Kiểm tra container đang chạy và đã dừng bằng docker container ls -a.
2. Xác định container đã dừng nào cần giữ để audit, log, debug hoặc restart.
3. Xóa có chủ đích các container đã dừng không còn cần thiết.
4. Kiểm tra lại image references sau khi container được xóa.
5. Liệt kê dangling image.
6. Chỉ dùng prune -a nếu chính sách cho phép xóa cả unused tagged image.
7. Đo dung lượng sau cleanup bằng docker system df -v.

Lệnh docker container prune xóa tất cả container đã dừng thỏa filter. Nó không chỉ xóa container không còn image tag; do đó phải đánh giá riêng tác động lên log và metadata container.

Không gộp container prune, image prune -a, volume prune và builder prune thành một lệnh tổng quát nếu chưa có policy. Volume có thể chứa dữ liệu persistent; image cleanup không cần thiết phải xóa volume.

### 19. Phân biệt image prune và system prune

| Lệnh | Phạm vi chính |
|---|---|
| docker image prune | Dangling image |
| docker image prune -a | Image không được container hiện có tham chiếu |
| docker container prune | Container đã dừng |
| docker volume prune | Volume không được container sử dụng, theo quy tắc và filter của Engine |
| docker network prune | Network không được container sử dụng |
| docker builder prune | Build cache của builder |
| docker system prune | Kết hợp dọn một số container dừng, network không dùng, dangling image và build cache |
| docker system prune -a | Phạm vi image rộng hơn, xóa image không được container tham chiếu cùng các loại tài nguyên khác theo lệnh |

Tùy chọn --volumes có thể mở rộng system prune tới volume không dùng. Hãy đọc help của đúng phiên bản Docker trước khi dùng lệnh tổng hợp:

~~~bash
docker system prune --help
docker image prune --help
~~~

Image và volume có vòng đời khác nhau. Image là artifact có thể tải lại từ registry; volume có thể chứa dữ liệu nghiệp vụ không thể tái tạo. Không dùng image cleanup làm lý do để xóa volume.

### 20. Quy trình cleanup an toàn trên host dùng chung

Một quy trình thực tế:

**Bước 1 — Chụp trạng thái hiện tại**

~~~bash
docker system df -v
docker image ls --no-trunc --digests
docker container ls -a
~~~

**Bước 2 — Xác định dangling image**

~~~bash
docker image ls --filter dangling=true --no-trunc
~~~

**Bước 3 — Đối chiếu container references**

~~~bash
docker container ls -aq | xargs -r docker container inspect \
  --format '{{.Name}} {{.Image}} {{.Config.Image}} {{.State.Status}}'
~~~

**Bước 4 — Đánh dấu image cần giữ**

Giữ image được dùng cho rollback, điều tra, offline deployment hoặc công việc đã lên lịch. Đối chiếu digest với release inventory nếu có.

**Bước 5 — Dọn dangling image**

~~~bash
docker image prune
~~~

**Bước 6 — Chỉ mở rộng sang unused tagged image khi được phép**

~~~bash
docker image prune -a
~~~

**Bước 7 — Đo lại dung lượng và xác nhận**

~~~bash
docker system df -v
docker image ls
docker container ls -a
~~~

Trên production, thực hiện trong cửa sổ bảo trì phù hợp hoặc theo lịch cleanup có giám sát. Ghi lại số image, dung lượng reclaim, thời điểm và người/automation thực hiện.

### 21. Tự động hóa cleanup có retention

Không nên chỉ dựa vào quy tắc “xóa mọi image không có container”. Có thể cần giữ một số bản phát hành gần nhất hoặc image theo label:

- Giữ các release tag gần nhất trong registry.
- Giữ digest đang được deployment manifest tham chiếu.
- Giữ image phục vụ rollback theo thời hạn được thống nhất.
- Xóa image CI tạm sau thời gian retention.
- Dọn local cache theo dung lượng và lịch, không thay thế registry retention.

Nếu tự động chạy prune, tách giai đoạn discovery và deletion. Discovery tạo danh sách ứng viên; policy kiểm tra tag/digest, thời gian tạo, owner và trạng thái deploy; deletion mới thực hiện trên tập đã được phê duyệt.

Với host nhiều team, không nên để một pipeline của project xóa image dùng chung mà không có quyền quản trị host. Dùng runner riêng, quota, registry retention hoặc cơ chế dọn theo label/namespace.

### 22. Bài thực hành: quan sát dangling và unused image

Tạo một image thử nghiệm:

~~~bash
docker build -t lab/resource-demo:v1 .
docker image ls lab/resource-demo
~~~

Tạo container rồi dừng:

~~~bash
docker run -d --name resource-demo lab/resource-demo:v1 sleep 300
docker stop resource-demo
~~~

Kiểm tra:

~~~bash
docker container ls -a --filter name=resource-demo
docker image ls --filter dangling=true
~~~

Image vẫn được container đã dừng tham chiếu nên chưa thuộc nhóm unused. Xóa container lab:

~~~bash
docker rm resource-demo
~~~

Lúc này image có tag nhưng không còn container tham chiếu. Nó là unused tagged image, không phải dangling. Kiểm tra:

~~~bash
docker image ls lab/resource-demo
docker image ls --filter dangling=true
~~~

Thử xóa tag:

~~~bash
docker image rm lab/resource-demo:v1
docker image ls --filter dangling=true
~~~

Nếu image không còn tag và không có container tham chiếu, nó có thể xuất hiện trong danh sách dangling. Dọn image thử nghiệm:

~~~bash
docker image prune
~~~

Chỉ thực hiện bài lab trên Docker host dành cho thực hành. Nếu image dùng chung với công việc khác, không xóa tag hoặc container đó.

### 23. Các hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế |
|---|---|
| Dangling và unused là một khái niệm | Dangling là image không tag và không container tham chiếu; unused có thể vẫn có tag |
| Container đã dừng không còn giữ image | Container exited vẫn giữ reference cho tới khi container bị xóa |
| Image có tag thì chắc chắn đang dùng | Tag chỉ là tên; image có thể không được container nào tham chiếu |
| Xóa một tag luôn giải phóng image | Tag khác hoặc container reference có thể giữ image content |
| docker image prune xóa tất cả image không dùng | Mặc định chỉ xóa dangling image; -a mở rộng sang mọi image không được container hiện có dùng |
| docker image prune dọn build cache | Build cache có lệnh prune riêng |
| SIZE của các image cộng lại bằng dung lượng có thể giải phóng | Layer có thể được chia sẻ giữa image; dung lượng reclaim khác tổng SIZE |
| Có thể dùng system prune mà không ảnh hưởng dữ liệu | System prune có phạm vi rộng hơn; volume cần được xem xét riêng |
| Image local không có container reference là vô dụng | Nó có thể cần cho rollback, offline deploy hoặc công việc sắp tới |

### 24. Checklist trước khi xóa image

- [ ] Đã phân biệt dangling image với unused tagged image.
- [ ] Đã xem toàn bộ container bằng docker container ls -a, không chỉ container đang chạy.
- [ ] Đã kiểm tra image ID thực tế trong trường .Image của container inspect.
- [ ] Đã kiểm tra tag, digest và các alias cùng trỏ tới image.
- [ ] Đã xác định image có cần cho rollback, debug hoặc offline deployment không.
- [ ] Đã xem dung lượng bằng docker system df -v.
- [ ] Đã phân biệt image với BuildKit cache và volume.
- [ ] Đã liệt kê ứng viên trước khi chạy prune.
- [ ] Chỉ dùng docker image prune -a khi policy cho phép xóa cả unused tagged image.
- [ ] Không dùng -f trong automation nếu chưa có retention, audit và scope rõ ràng.
- [ ] Đã xác nhận container dừng không còn cần giữ trước khi xóa container.
- [ ] Đã đo lại dung lượng và lưu kết quả sau cleanup.

Dangling image và image không còn container tham chiếu là hai khái niệm có quan hệ nhưng không đồng nhất. Dangling image vừa không có tag vừa không được container nào tham chiếu; unused image chỉ cần không có container reference và vẫn có thể mang tag. Container đã dừng vẫn giữ image reference, tag có thể thay đổi mà image ID không đổi, và layer có thể được chia sẻ giữa nhiều image. Dùng docker image prune cho dangling image, chỉ dùng docker image prune -a khi muốn dọn cả unused tagged image và đã kiểm tra retention. Đối chiếu container, image ID, digest, build cache và volume trước khi cleanup giúp giải phóng dung lượng mà vẫn giữ được artifact cần cho vận hành và rollback.
