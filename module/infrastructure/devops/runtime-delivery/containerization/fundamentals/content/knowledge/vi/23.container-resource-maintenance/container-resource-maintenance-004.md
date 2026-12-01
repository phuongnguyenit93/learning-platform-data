# Dọn container đã dừng và image cũ sau khi xác minh nhu cầu khôi phục

Trong chương **Bảo trì tài nguyên và giữ môi trường thực hành ổn định**, bài học này hướng dẫn cách thu hồi dung lượng từ container đã dừng và image cũ mà vẫn giữ được khả năng khôi phục ứng dụng. Container exited có thể chỉ là một lần chạy thử đã kết thúc, nhưng cũng có thể là instance vừa gặp sự cố và còn chứa log, cấu hình hoặc dữ liệu duy nhất trong writable layer. Image cũ có thể không còn được dùng, nhưng đôi khi là artifact cần thiết để rollback hoặc tái tạo môi trường. Vì vậy, dọn dẹp phải bắt đầu bằng kiểm kê và xác minh nhu cầu khôi phục.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bảo trì container và image là một phần của vận hành runtime: tài nguyên không còn cần thiết cần được thu hồi đúng lúc, trong khi dữ liệu, image digest và thông tin phục hồi phải được giữ theo chính sách.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt container đã dừng, container đang chạy và image không còn được tham chiếu.
- Giải thích dữ liệu nằm trong writable layer khác với dữ liệu nằm trong volume.
- Kiểm tra container, image, volume, network và dung lượng đang sử dụng.
- Xác định container đã dừng có còn cần cho điều tra, phục hồi hoặc rollback không.
- Xác minh image cũ có thể được pull lại từ registry theo digest hay không.
- Dùng lệnh prune có filter và phạm vi phù hợp.
- Tránh xóa nhầm container, image, volume hoặc tài nguyên của project khác.
- Hiểu tác động của Docker Compose down và các tùy chọn xóa image/volume.
- Thực hiện cleanup theo từng bước, có log và có thể kiểm toán.
- Áp dụng quy trình tương tự với Podman và môi trường rootless.
- Thiết kế chính sách retention và nhãn quản lý tài nguyên cho CI/CD.

## 1. Vì sao cần dọn container và image?

Mỗi container và image có thể chiếm dung lượng lưu trữ trên host. Trong quá trình phát triển và triển khai, host thường tích lũy:

- Container thử nghiệm đã exited.
- Container cũ sau khi thay phiên bản ứng dụng.
- Image trung gian từ nhiều lần build.
- Image tag candidate hoặc release đã hết thời hạn giữ.
- Build cache không còn hữu ích.
- Network và volume không còn được sử dụng.
- Log hoặc dữ liệu tạm còn sót lại.

Dung lượng tăng có thể dẫn tới disk pressure, lỗi ghi log, không pull được image mới hoặc không thể tạo container. Trên CI runner, tài nguyên sót lại còn làm job sau chậm hơn và gây xung đột tên, port hoặc dữ liệu.

Tuy nhiên, xóa quá sớm có thể làm mất bằng chứng điều tra, writable layer chưa được sao lưu hoặc image cần để rollback. Một quy trình cleanup tốt cân bằng hai mục tiêu: thu hồi tài nguyên thực sự không còn cần và duy trì đường phục hồi đã được xác nhận.

## 2. Phân biệt container, image và volume

Ba loại tài nguyên có vòng đời khác nhau:

| Tài nguyên | Chứa gì? | Xóa tài nguyên có thể làm mất gì? |
|---|---|---|
| Container | Cấu hình runtime, metadata, writable layer và trạng thái process | Writable layer, log/container metadata và khả năng restart chính container |
| Image | Các layer filesystem và image configuration dùng để tạo container | Khả năng tạo container từ image local nếu không còn bản sao khác |
| Volume | Dữ liệu được lưu ngoài writable layer của container | Dữ liệu ứng dụng được giữ qua vòng đời container |

Một container được tạo từ image có writable layer riêng. Khi ứng dụng ghi vào filesystem container mà không dùng mount, dữ liệu đó nằm trong writable layer. Xóa container sẽ xóa lớp ghi này.

Volume và bind mount có vòng đời độc lập hơn. Xóa container thường không tự động xóa named volume; tùy lệnh, anonymous volume cũng có thể được giữ hoặc xóa. Không suy đoán trạng thái dữ liệu từ việc container đã bị xóa: hãy inspect mount và kiểm kê volume trước.

Image là mẫu filesystem bất biến theo layer. Xóa image không xóa dữ liệu trong volume, nhưng làm mất một nguồn artifact local để tạo container mới. Nếu image đã được push tới registry và digest còn được giữ, có thể pull lại; điều này phải được xác minh theo quyền truy cập và retention thực tế.

~~~mermaid
flowchart TD
    I["Image: các layer dùng chung"] --> C["Container"]
    C --> W["Writable layer riêng"]
    C --> V["Volume / bind mount"]
    W --> X["Bị xóa cùng container"]
    V --> P["Có thể tồn tại sau khi xóa container"]
    I --> R["Có thể pull lại nếu registry còn giữ digest"]
~~~

## 3. Container đã dừng có thể vẫn cần được giữ

Container exited không đồng nghĩa container vô dụng. Nó có thể chứa thông tin cần thiết để trả lời:

- Vì sao process thoát?
- Exit code là gì?
- Ứng dụng đã nhận cấu hình nào?
- Container được tạo từ image ID/digest nào?
- Những mount nào đã được gắn?
- Có file nào được ghi vào writable layer?
- Container có phải instance cần restart sau khi dependency phục hồi không?
- Có cần giữ trạng thái để so sánh với phiên bản mới không?

Trước khi xóa, phân loại container:

| Nhóm container | Hành động đề xuất |
|---|---|
| Job thử nghiệm đã pass, log đã lưu, không có dữ liệu cần giữ | Có thể đưa vào cleanup |
| Container thất bại đang cần điều tra | Giữ lại đến khi thu thập log và metadata |
| Instance cũ còn cần rollback hoặc đối chiếu | Giữ theo thời hạn rollback |
| Container chứa dữ liệu duy nhất trong writable layer | Sao lưu/xuất dữ liệu trước khi xóa |
| Container được Compose hoặc automation quản lý | Cleanup qua đúng project/workflow để tránh lệch trạng thái |
| Container exited do sự cố vừa xảy ra | Điều tra nguyên nhân trước khi xóa |

Nếu chưa xác định được container thuộc nhóm nào, chưa nên đưa nó vào lệnh prune rộng.

## 4. Kiểm kê container trước khi cleanup

Liệt kê mọi container, kể cả đã dừng:

~~~bash
docker ps -a
~~~

Chỉ xem container đang chạy:

~~~bash
docker ps
~~~

Lọc container đã exited:

~~~bash
docker ps -a --filter status=exited
~~~

Lọc container đã tạo nhưng chưa chạy:

~~~bash
docker ps -a --filter status=created
~~~

Lọc theo tên hoặc image:

~~~bash
docker ps -a --filter name=orders
docker ps -a --filter ancestor=registry.example.com/team/orders-api:1.4
~~~

Lệnh ps chỉ là bước kiểm kê. Trước khi xóa một container cụ thể, ghi lại ID, tên, image, trạng thái, thời điểm tạo, thời điểm kết thúc và nhãn quản lý.

Có thể xem thông tin cơ bản:

~~~bash
docker inspect \
  --format 'Name={{.Name}} Image={{.Image}} Status={{.State.Status}} Exit={{.State.ExitCode}} Finished={{.State.FinishedAt}}' \
  old-orders-api
~~~

Kiểm tra restart policy, labels và mount:

~~~bash
docker inspect \
  --format 'Restart={{json .HostConfig.RestartPolicy}} Labels={{json .Config.Labels}} Mounts={{json .Mounts}}' \
  old-orders-api
~~~

Không chỉ dựa vào tên container. Tên có thể được tái sử dụng hoặc đặt thủ công. ID và metadata giúp xác định chính xác đối tượng.

## 5. Thu thập bằng chứng trước khi xóa container

Nếu container đã dừng do lỗi, lưu log trước:

~~~bash
docker logs --timestamps --details old-orders-api
docker inspect old-orders-api
docker diff old-orders-api
~~~

Các lệnh có mục đích khác nhau:

- logs: đọc stdout/stderr còn được logging driver cung cấp.
- inspect: lưu cấu hình, trạng thái, exit code, mount và metadata.
- diff: liệt kê thay đổi trong filesystem container so với image ban đầu.

docker diff giúp phát hiện đường dẫn đã được thay đổi trong writable layer. Nó không phải bản sao lưu đầy đủ và không cho biết dữ liệu trong volume đã được backup hay chưa.

Nếu cần lưu bằng chứng, ghi ra thư mục artifact của hệ thống vận hành với quyền truy cập phù hợp. Không ghi secret hoặc nội dung nhạy cảm vào report công khai. Với dữ liệu cần giữ, dùng quy trình backup ứng dụng hoặc sao chép file cụ thể từ container trước khi xóa.

Ví dụ sao chép một file từ container đã dừng:

~~~bash
docker cp old-orders-api:/var/lib/app/export.db ./recovery/export.db
~~~

docker cp có thể sao chép dữ liệu từ container đã dừng. Cần bảo vệ file nhận được và xác minh nội dung/consistency theo định dạng dữ liệu. Sao chép một file database đang ở trạng thái không nhất quán không thay thế backup đúng quy trình.

## 6. Kiểm tra writable layer và mount

Một trong những rủi ro lớn nhất khi xóa container là mất dữ liệu nằm trong writable layer. Hãy xác định dữ liệu nào được ghi vào filesystem container và dữ liệu nào nằm trong mount.

Xem mount:

~~~bash
docker inspect --format '{{json .Mounts}}' old-orders-api
~~~

Xem thay đổi filesystem:

~~~bash
docker diff old-orders-api
~~~

Các trường hợp cần chú ý:

- File được ghi vào /app/data nhưng không mount: có thể chỉ tồn tại trong writable layer.
- Thư mục /var/lib/app được mount tới named volume: dữ liệu nằm ngoài writable layer.
- Bind mount trỏ tới host path: dữ liệu thuộc filesystem host.
- Anonymous volume được tạo tự động: có thể không dễ nhận diện bằng tên nghiệp vụ.
- Tmpfs mount: dữ liệu nằm trong bộ nhớ và mất khi container dừng/xóa.

Không giả định mọi dữ liệu ứng dụng đều nằm trong volume. Ngược lại, cũng không xóa volume chỉ vì container sử dụng nó. Xác minh volume có được dùng chung bởi container khác hoặc cần cho restore hay không.

### Giới hạn của export và commit

docker export tạo archive filesystem của container nhưng không bao gồm nội dung của mounted volumes. docker commit tạo image mới từ thay đổi filesystem của container nhưng không đóng gói dữ liệu volume. Hai lệnh này không thay thế backup ứng dụng có kiểm tra tính nhất quán.

Nếu cần giữ dữ liệu, chọn phương pháp dựa trên loại dữ liệu: database backup native, volume snapshot, file-level copy khi ứng dụng đã dừng hoặc công cụ backup của nền tảng.

## 7. Xác minh nhu cầu khôi phục trước khi xóa image

Image cũ có thể cần cho rollback, tái tạo container hoặc điều tra một phiên bản lỗi. Trước khi xóa image, trả lời:

1. Có workload nào còn cần image này không?
2. Có container đang chạy hoặc đã dừng tham chiếu image không?
3. Image có phải artifact release cần giữ theo retention policy không?
4. Registry có còn giữ đúng digest không?
5. Tài khoản triển khai có quyền pull lại không?
6. Registry có thể đang giới hạn region, project hoặc network không?
7. Có signature, provenance hoặc SBOM cần đối chiếu không?
8. Thời gian pull lại có phù hợp với mục tiêu RTO không?
9. Có bản cache/mirror được quản lý và sẵn sàng không?
10. Có quy trình rollback đã thử nghiệm cho image đó không?

Kiểm tra image local:

~~~bash
docker image ls --digests
docker image inspect registry.example.com/team/orders-api:1.4
~~~

Ghi lại RepoDigests nếu có:

~~~bash
docker image inspect \
  --format '{{json .RepoDigests}}' \
  registry.example.com/team/orders-api:1.4
~~~

Tag là tên tham chiếu có thể được di chuyển. Digest xác định nội dung manifest cụ thể và phù hợp hơn cho việc xác minh artifact cần rollback.

### Kiểm tra registry có giữ artifact không

Nếu image phải được pull lại, xác minh digest trên registry bằng quyền truy cập tương đương với môi trường triển khai. Ví dụ:

~~~bash
docker pull registry.example.com/team/orders-api@sha256:<digest>
~~~

Lệnh này minh họa việc pull theo digest. Cần dùng digest thực tế đã ghi nhận và xác minh kết quả. Không coi việc registry UI còn hiển thị tag là bằng chứng chắc chắn digest vẫn có thể pull; retention, replication, permission hoặc garbage collection có thể ảnh hưởng artifact.

Nếu chưa xác minh được nguồn khôi phục, giữ image local hoặc chuyển artifact tới kho lưu trữ được quản lý trước khi dọn.

## 8. Xem dung lượng trước khi dọn

Docker cung cấp lệnh xem mức sử dụng dung lượng:

~~~bash
docker system df
docker system df -v
~~~

Kết quả có thể phân loại dung lượng image, container, local volume và build cache. Chế độ verbose cung cấp chi tiết hơn theo từng đối tượng và mức reclaimable.

Cần hiểu:

- Image có thể dùng chung layer; xóa một tag không đồng nghĩa giải phóng toàn bộ kích thước hiển thị.
- Container có thể dùng chung image layer nhưng có writable layer riêng.
- Volume có thể chiếm nhiều dung lượng dù không còn container gắn vào.
- Build cache là loại tài nguyên riêng, không phải image đang được triển khai.
- Dung lượng có thể thay đổi khi job đang build, pull hoặc ghi dữ liệu.

Dùng docker system df trước và sau cleanup để đo dung lượng thực tế thu hồi. Không chỉ cộng kích thước image trên danh sách vì layer sharing có thể khiến tổng số khác với dung lượng được giải phóng.

## 9. Xóa một container cụ thể đã được xác minh

Khi đã lưu bằng chứng và xác nhận không cần giữ container, có thể xóa theo tên hoặc ID:

~~~bash
docker rm old-orders-api
~~~

Nếu container vẫn đang chạy, lệnh thông thường từ chối xóa. Cần dừng có chủ đích trước:

~~~bash
docker stop old-orders-api
docker rm old-orders-api
~~~

Không dùng force như cách mặc định. docker rm -f có thể dừng process và xóa container ngay, khiến người vận hành bỏ qua bước drain, log capture hoặc kiểm tra trạng thái.

Với container đã exited, docker rm xóa metadata container và writable layer. Volume được quản lý riêng; không mặc định rằng mọi dữ liệu mount sẽ bị xóa hoặc được giữ trong mọi lệnh. Kiểm tra tài liệu phiên bản và mount cụ thể trước khi thêm tùy chọn xóa volume.

Xác minh sau khi xóa:

~~~bash
docker ps -a --filter name=old-orders-api
~~~

Lệnh không còn trả container tương ứng là một dấu hiệu xác nhận container đã bị loại khỏi danh sách. Ghi lại ID đã xóa và lý do trong maintenance log nếu môi trường yêu cầu audit.

## 10. Dọn hàng loạt container đã dừng

Docker hỗ trợ prune container:

~~~bash
docker container prune
~~~

Lệnh này xóa các container đã dừng trên daemon đang được CLI kết nối. Trước khi xác nhận, cần kiểm tra danh sách ứng viên bằng docker ps -a và bảo đảm mọi container đủ điều kiện đã được phân loại.

Có thể giới hạn theo thời gian:

~~~bash
docker container prune --filter "until=168h"
~~~

Ví dụ này chỉ nhắm container đã dừng được tạo trước khoảng thời gian tương ứng theo quy tắc filter của Docker. Giá trị thời gian và cú pháp cần được kiểm tra theo phiên bản Engine.

Có thể dùng label filter nếu quy trình đã gắn nhãn cleanup ngay từ lúc tạo container:

~~~bash
docker container prune --filter "label=cleanup=eligible"
~~~

Label filter giúp cleanup theo nhóm được cho phép. Nó chỉ an toàn khi label được quản lý đúng và không bị gắn nhầm cho container cần giữ.

### Không có dry-run mặc định cho prune

Các lệnh prune không cung cấp chế độ preview đầy đủ tương đương dry-run cho mọi loại tài nguyên. Hãy tự liệt kê và inspect ứng viên trước khi chạy prune. Với host production, nên lưu danh sách ID và policy chọn tài nguyên vào maintenance record.

Nếu chưa thể chứng minh toàn bộ container dừng trong phạm vi filter đều có thể xóa, hãy xóa từng container cụ thể thay vì prune hàng loạt.

## 11. Xóa image dangling và image không còn được dùng

Image dangling thường là image không còn tag tham chiếu, hay xuất hiện sau build lại một tag. Xem image và digest:

~~~bash
docker image ls --filter dangling=true
~~~

Xóa dangling image:

~~~bash
docker image prune
~~~

Lệnh này mặc định nhắm các dangling image đủ điều kiện. Đây thường là bước ít rộng hơn so với xóa mọi image không được container tham chiếu, nhưng vẫn cần kiểm tra môi trường và chính sách lưu artifact.

Để xem các image không còn được dùng bởi container và muốn xóa rộng hơn:

~~~bash
docker image prune -a
~~~

Tùy chọn -a mở rộng phạm vi tới các image không được bất kỳ container hiện có nào tham chiếu. Container đã dừng vẫn là container hiện có và có thể tiếp tục giữ image được tham chiếu. Vì vậy, image cũ có thể chỉ trở thành ứng viên sau khi container liên quan được xóa.

Có thể giới hạn theo tuổi:

~~~bash
docker image prune -a --filter "until=720h"
~~~

Ví dụ minh họa giữ lại image mới hơn khoảng 30 ngày theo cách diễn giải filter của Docker. Cần xác minh thời gian retention theo chính sách và phiên bản trước khi chạy.

### Không nhầm image không được dùng với image không cần thiết

Một image không được container nào tham chiếu có thể vẫn cần để:

- Rollback phiên bản gần nhất.
- Tái tạo môi trường phục vụ điều tra.
- Dùng cho job chạy định kỳ chưa tới thời điểm.
- Hỗ trợ offline deployment khi registry không truy cập được.
- Đáp ứng retention, audit hoặc quy định phát hành.

Do đó, prune chỉ nên chạy sau khi đối chiếu image với danh sách release/rollback được giữ.

## 12. Dọn container và image theo trình tự

Trình tự thường dùng trên host có nhiều tài nguyên:

1. Kiểm kê container và image.
2. Xác định container exited có còn cần log, writable layer hoặc rollback không.
3. Sao lưu dữ liệu và lưu metadata cần thiết.
4. Xóa container đã được duyệt.
5. Kiểm tra image nào trở thành unused.
6. Xác minh digest và nguồn khôi phục cho image cũ.
7. Xóa dangling/unused image theo filter đã duyệt.
8. Kiểm tra volume riêng biệt.
9. Đo lại dung lượng và lưu maintenance record.

~~~mermaid
flowchart TD
    A["Kiểm kê container / image"] --> B["Container đã dừng?"]
    B --> C["Kiểm tra log, metadata, writable layer và mount"]
    C --> D{"Còn cần phục hồi hoặc điều tra?"}
    D -->|Có| E["Giữ lại hoặc backup trước"]
    D -->|Không| F["Duyệt xóa container"]
    E --> G["Đánh giá image digest và retention"]
    F --> G
    G --> H{"Image có nguồn rollback đã xác minh?"}
    H -->|Không| I["Giữ local hoặc lưu artifact"]
    H -->|Có| J["Duyệt prune image theo filter"]
    I --> K["Kiểm tra volume riêng"]
    J --> K
    K --> L["Đo dung lượng và ghi audit"]
~~~

Trình tự này giúp tránh xóa image khi container cũ vẫn cần, hoặc xóa container trước khi lưu dữ liệu duy nhất của nó.

## 13. docker system prune có phạm vi rộng hơn

Docker cung cấp lệnh tổng hợp:

~~~bash
docker system prune
~~~

Lệnh này có thể xóa các nhóm tài nguyên không sử dụng như container đã dừng, network không được container sử dụng, dangling image và build cache theo phạm vi mặc định của phiên bản.

Tùy chọn -a mở rộng việc xóa image tới các image không được container tham chiếu:

~~~bash
docker system prune -a
~~~

Tùy chọn volumes có thể mở rộng cleanup sang volume không được sử dụng theo semantics của phiên bản Docker:

~~~bash
docker system prune -a --volumes
~~~

Đây là lệnh có phạm vi rộng. Trước khi chạy trên host có dữ liệu quan trọng, hãy đọc help của đúng phiên bản, kiểm tra từng nhóm tài nguyên và xác minh backup/retention. Không dùng lệnh tổng hợp như thao tác định kỳ mù quáng trên production.

Một số phiên bản có thêm tùy chọn liên quan build cache hoặc filter. Hãy kiểm tra:

~~~bash
docker system prune --help
docker image prune --help
docker container prune --help
~~~

Không giả định hành vi giống hệt nhau giữa mọi phiên bản Docker Engine.

## 14. Volume phải được xử lý riêng

Volume thường chứa dữ liệu ứng dụng và có thể tồn tại sau khi container bị xóa. Kiểm kê volume:

~~~bash
docker volume ls
docker volume inspect app-data
~~~

Tìm container đang tham chiếu volume bằng cách inspect các container liên quan:

~~~bash
docker inspect --format '{{json .Mounts}}' orders-api
~~~

Docker có lệnh prune volume:

~~~bash
docker volume prune
~~~

Phạm vi mặc định và tùy chọn bao gồm named volume có thể khác theo phiên bản. Một số phiên bản cung cấp tùy chọn -a để mở rộng tới tất cả unused volume, bao gồm named volume. Hãy đọc docker volume prune --help và inspect volume cụ thể trước khi xóa.

Một volume không còn được gắn vào container có thể vẫn chứa dữ liệu cần khôi phục. Tình trạng unused chỉ phản ánh quan hệ tham chiếu hiện tại, không chứng minh dữ liệu bên trong không còn giá trị.

Trước khi xóa volume:

- Xác định chủ sở hữu và service từng sử dụng.
- Kiểm tra thời điểm ghi gần nhất nếu có metadata.
- Đối chiếu backup và khả năng restore.
- Kiểm tra volume có được dùng ngoài container hiện tại không.
- Xác nhận retention và phê duyệt xóa.
- Thử restore khi dữ liệu có giá trị cao.

Không đưa volume vào cleanup tự động chỉ vì container tương ứng đã exited.

## 15. Docker Compose: dọn đúng project

Compose tạo và quản lý container, network và volume theo project. Nên dùng đúng project name khi kiểm kê:

~~~bash
docker compose -p orders-test ps -a
docker compose -p orders-test config
~~~

Dừng và xóa container/network của project:

~~~bash
docker compose -p orders-test down
~~~

Lệnh down mặc định xóa container và network do Compose quản lý cho project đó. Named volume và image không bị xóa theo mặc định.

Một số tùy chọn có tác động lớn hơn:

~~~bash
docker compose -p orders-test down --rmi local
docker compose -p orders-test down --volumes
~~~

- --rmi local yêu cầu xóa image local được build hoặc pull theo điều kiện của Compose.
- --volumes yêu cầu xóa named volume được khai báo trong Compose và anonymous volume gắn với container theo hành vi của lệnh.

Không dùng cả hai tùy chọn nếu chưa xác minh nhu cầu rollback và dữ liệu. Project name dùng chung hoặc sai có thể khiến cleanup tác động tới môi trường không liên quan.

Trước khi down, kiểm tra file Compose đã hợp nhất, project name và volume mapping. Nếu chỉ muốn dọn một container thử nghiệm, thao tác theo ID/container cụ thể có thể dễ kiểm soát hơn.

## 16. Podman và môi trường rootless

Podman cung cấp các lệnh tương tự để liệt kê và dọn container/image:

~~~bash
podman ps -a
podman container prune
podman images --digests
podman image prune
podman system df
podman system prune
~~~

Podman có thể chạy rootless hoặc rootful. Storage, container và image của user thường tách biệt với store của root. Vì vậy:

- Chạy podman dưới user thường sẽ thao tác store rootless của user đó.
- Chạy sudo podman sẽ thao tác store rootful.
- Không dùng sudo để “dọn sạch hơn” nếu mục tiêu là tài nguyên rootless.
- Kiểm tra đúng user, storage path và connection trước khi prune.
- Xác minh volume và mount theo quyền của user sở hữu.

Với môi trường nhiều user, cleanup cần chạy trong đúng account hoặc service account sở hữu tài nguyên. Một lệnh prune ở rootless store không dọn tài nguyên của user khác, và cũng không nên cố làm điều đó bằng cách đổi quyền tùy tiện.

## 17. Lập chính sách retention cho container và image

Cleanup thủ công không đủ cho host có nhiều pipeline hoặc nhiều service. Nên định nghĩa retention theo loại tài nguyên:

| Loại tài nguyên | Chính sách có thể áp dụng | Điều kiện trước khi xóa |
|---|---|---|
| Container smoke test đã pass | Xóa ngay sau khi lưu report | Test hoàn tất, log cần thiết đã lưu |
| Container thất bại | Giữ ngắn hạn theo thời gian điều tra | Đã có log/metadata và ticket nếu cần |
| Container release cũ | Giữ tới hết cửa sổ rollback | Phiên bản mới ổn định và rollback đã được xác minh |
| Candidate image | Giữ theo số ngày hoặc số build | Không còn job đang tham chiếu |
| Release image | Giữ theo chính sách phát hành | Digest có thể pull và retention đáp ứng RTO |
| Dangling image | Dọn định kỳ | Không cần cho cache/debug và không bị build đang chạy dùng |
| Volume test | Xóa sau job nếu sở hữu riêng | Không có dữ liệu cần giữ |
| Volume production | Theo backup/retention riêng | Có restore point và phê duyệt |

Các giá trị retention cụ thể phải theo mục tiêu vận hành, dung lượng, tần suất phát hành, chi phí registry và RTO/RPO. Không chọn số ngày chỉ dựa trên dung lượng hiện tại.

### Gắn label để quản lý vòng đời

Khi tạo container, có thể gắn nhãn:

~~~bash
docker run -d \
  --label owner=ci \
  --label project=orders \
  --label cleanup=eligible \
  --label created-by=pipeline \
  nginx:alpine
~~~

Labels hỗ trợ kiểm kê và filter. Chỉ tự động xóa tài nguyên có nhãn được quản lý bởi pipeline, và phải bảo đảm nhãn cleanup không thể được gắn nhầm vào workload cần giữ.

Với image, có thể dùng tag convention và metadata build để phân biệt candidate, release và debug. Tag chỉ là nhãn tham chiếu; chính sách retention vẫn phải đối chiếu digest và release records.

## 18. Cleanup tự động trong CI/CD

CI runner thường tạo container và image tạm. Một job có thể dọn tài nguyên của chính nó ở cuối pipeline:

~~~bash
docker rm -f smoke-api-4821 2>/dev/null || true
docker network rm smoke-net-4821 2>/dev/null || true
~~~

Đây là ví dụ cleanup theo tên riêng của job. Nếu cần dọn image candidate, chỉ xóa tag hoặc image ID mà job vừa tạo sau khi report đã lưu và artifact không cần giữ local.

Không nên để mỗi job chạy lệnh prune toàn host khi runner được chia sẻ. Một job có thể xóa container/image của job khác đang chạy hoặc xóa cache mà job khác cần.

Mô hình an toàn hơn:

1. Mỗi job dùng tên, label, network và project riêng.
2. Job chỉ xóa tài nguyên do chính nó tạo.
3. Tài nguyên lỗi được giữ trong thời gian điều tra có giới hạn.
4. Một maintenance task riêng kiểm kê tài nguyên mồ côi.
5. Maintenance task chỉ prune theo label/age đã được duyệt.
6. Ghi log danh sách ID và dung lượng trước/sau.

Với runner dùng một daemon dùng chung, cleanup phải phối hợp với trạng thái job đang chạy và không được suy luận ownership chỉ từ tuổi tài nguyên.

## 19. Kịch bản cleanup có kiểm soát

Một quy trình mẫu cho host phát triển hoặc CI runner:

### Bước 1: Xem dung lượng

~~~bash
docker system df -v
~~~

Ghi lại dung lượng trước khi dọn.

### Bước 2: Liệt kê container dừng

~~~bash
docker ps -a --filter status=exited
~~~

Đối chiếu từng container với project, owner, log và nhu cầu khôi phục.

### Bước 3: Lưu bằng chứng cần thiết

~~~bash
docker logs --timestamps old-test-api
docker inspect old-test-api > old-test-api.inspect.json
docker diff old-test-api
~~~

Lưu file inspect ở nơi phù hợp, kiểm soát quyền truy cập và loại bỏ thông tin nhạy cảm nếu cần chia sẻ.

### Bước 4: Xóa container đã duyệt

~~~bash
docker rm old-test-api
~~~

### Bước 5: Kiểm tra image sau khi container được xóa

~~~bash
docker image ls --digests
docker image prune
~~~

Chỉ mở rộng sang image prune -a sau khi đối chiếu retention và rollback.

### Bước 6: Kiểm tra volume riêng

~~~bash
docker volume ls
docker system df -v
~~~

Không xóa volume nếu chưa xác minh backup/restore và chủ sở hữu.

### Bước 7: Đo lại dung lượng và ghi nhận

~~~bash
docker system df -v
~~~

Lưu thời điểm, host/context, lệnh đã chạy, ID tài nguyên bị xóa, dung lượng trước/sau và người hoặc job thực hiện.

## 20. Những điều kiện cần dừng cleanup

Không tiếp tục xóa nếu gặp một trong các tình huống:

- Không xác định được container thuộc project hoặc owner nào.
- Container exited gần đây sau một incident chưa điều tra xong.
- Writable layer có dữ liệu chưa được sao lưu.
- Volume có dữ liệu không rõ chủ sở hữu.
- Image là bản duy nhất có thể dùng cho rollback.
- Registry chưa xác minh giữ digest hoặc môi trường không có quyền pull.
- Deployment mới chưa ổn định hoặc rollback window chưa kết thúc.
- Có job đang chạy tham chiếu tài nguyên sắp xóa.
- Context đang trỏ tới daemon khác với host dự kiến.
- Filter prune rộng hơn phạm vi đã được duyệt.

Khi có bất định, giữ tài nguyên và chuyển thông tin cho người sở hữu service hoặc quy trình release. Dung lượng có thể được thu hồi sau; dữ liệu hoặc artifact bị xóa không có bản sao có thể không phục hồi được.

## 21. Bảng lỗi và hướng xử lý

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| docker rm báo container đang chạy | Container chưa dừng | Kiểm tra owner và workload; dừng có kiểm soát |
| Container exited nhưng không xóa được | Sai ID, quyền hoặc daemon context | Kiểm tra context, inspect và quyền |
| Image prune không xóa image mong muốn | Image còn được container tham chiếu hoặc chưa dangling | Kiểm tra container references và phạm vi -a |
| Disk không giảm nhiều sau prune | Layer dùng chung, volume hoặc build cache còn lớn | Xem docker system df -v |
| Volume không hiện trong prune dự kiến | Volume còn được tham chiếu hoặc filter không phù hợp | Inspect mount và volume riêng |
| Rollback thất bại sau cleanup | Digest/tag không còn trong registry hoặc thiếu quyền | Xác minh retention, pull theo digest và access |
| Dọn nhầm tài nguyên project khác | Dùng context/project/filter quá rộng | Dừng cleanup, kiểm tra audit và restore |
| Rootless Podman không thấy image | Đang dùng user/store khác | Kiểm tra user và Podman storage context |
| Compose down xóa dữ liệu ngoài dự kiến | Dùng --volumes hoặc project name sai | Kiểm tra Compose config và volume mapping |
| Tài nguyên thử nghiệm liên tục tái xuất hiện | Pipeline tạo tài nguyên nhưng cleanup không chạy | Kiểm tra job failure và orphan cleanup |

## 22. Checklist trước khi xóa container đã dừng

- [ ] Xác định đúng Docker context/daemon host.
- [ ] Ghi lại container ID, tên, image, owner và project.
- [ ] Kiểm tra thời điểm dừng và exit code.
- [ ] Đọc log nếu container kết thúc bất thường.
- [ ] Inspect restart policy, labels, environment và mounts.
- [ ] Kiểm tra writable layer bằng docker diff khi cần.
- [ ] Xác minh không còn nhu cầu điều tra hoặc rollback từ container.
- [ ] Backup/copy dữ liệu cần giữ trước khi xóa.
- [ ] Kiểm tra volume có được dùng chung hoặc cần restore không.
- [ ] Xóa theo ID cụ thể hoặc filter hẹp đã được duyệt.
- [ ] Ghi nhận kết quả và xác minh container đã biến mất.

## 23. Checklist trước khi xóa image cũ

- [ ] Xác định repository, tag, image ID và digest.
- [ ] Kiểm tra container đang chạy hoặc đã dừng có tham chiếu image.
- [ ] Xác định image có thuộc release/rollback window không.
- [ ] Xác minh registry còn giữ đúng digest.
- [ ] Kiểm tra tài khoản triển khai có quyền pull.
- [ ] Xác minh signature/provenance nếu quy trình yêu cầu.
- [ ] Đối chiếu retention và RTO của service.
- [ ] Kiểm tra có job build/deploy đang sử dụng image không.
- [ ] Bắt đầu bằng dangling image prune nếu phù hợp.
- [ ] Chỉ dùng image prune -a khi đã duyệt phạm vi unused image.
- [ ] Ghi lại digest và dung lượng trước/sau cleanup.

## Những nhầm lẫn thường gặp

### Container exited có thể xóa ngay

Container dừng có thể còn log, metadata hoặc dữ liệu trong writable layer. Cần xác minh nhu cầu điều tra và khôi phục trước.

### Xóa container sẽ xóa toàn bộ volume

Container writable layer và volume có vòng đời khác nhau. Volume thường tồn tại riêng, nhưng các tùy chọn xóa có thể thay đổi hành vi. Inspect mount trước khi thao tác.

### Image không có tag là image không cần thiết

Dangling image có thể còn giá trị cho điều tra hoặc cache. Kiểm tra retention và nhu cầu build trước khi prune.

### Image không được container tham chiếu thì chắc chắn có thể xóa

Image có thể là artifact duy nhất để rollback hoặc phục hồi offline. Xác minh digest và khả năng pull lại trước.

### docker image prune và docker image prune -a giống nhau

Lệnh mặc định chủ yếu nhắm dangling image; -a mở rộng tới image không được container tham chiếu. Phạm vi khác nhau đáng kể.

### docker system prune chỉ xóa image

Lệnh tổng hợp có thể xóa container dừng, network không dùng, dangling image và build cache; tùy chọn bổ sung mở rộng phạm vi. Đọc help và kiểm kê trước.

### docker system prune --volumes luôn an toàn

Volume có thể chứa dữ liệu duy nhất. Chỉ xóa sau khi xác định chủ sở hữu và xác minh backup/restore.

### Tag đủ để bảo đảm rollback

Tag có thể được di chuyển hoặc xóa. Lưu digest của artifact và kiểm tra registry retention.

### Dùng prune toàn host trong mỗi CI job

Runner chia sẻ daemon có thể chứa tài nguyên của job khác. Job nên dọn tài nguyên có ownership riêng; maintenance task mới xử lý orphan theo policy.

### docker export là backup đầy đủ của container

Export không bao gồm nội dung mounted volumes và không đảm bảo tính nhất quán của database. Dùng backup phù hợp với loại dữ liệu.

## Tự kiểm tra

1. Container, image và volume khác nhau như thế nào về vòng đời và dữ liệu?
2. Vì sao container exited vẫn có thể cần giữ?
3. Writable layer bị ảnh hưởng thế nào khi xóa container?
4. Cần dùng inspect và diff để xác minh điều gì trước cleanup?
5. Vì sao docker export không phải backup đầy đủ khi container dùng volume?
6. Image ID, tag và digest khác nhau ra sao trong quy trình rollback?
7. docker container prune xóa nhóm tài nguyên nào?
8. docker image prune mặc định khác docker image prune -a ở điểm nào?
9. Vì sao cần xem docker system df -v trước và sau cleanup?
10. Những rủi ro nào xuất hiện khi dùng docker system prune --volumes?
11. Làm thế nào dùng label và filter để giới hạn cleanup?
12. Vì sao không nên chạy prune toàn host từ mọi CI job?
13. Khi dùng Podman rootless, cần kiểm tra store và user nào?
14. Trước khi xóa image cũ, cần xác minh điều gì ở registry?
15. Hãy thiết kế quy trình cleanup container và image có bước backup, kiểm tra rollback, phê duyệt, thực thi và audit.

Khi kiểm kê đúng container, image và volume, xác minh nguồn khôi phục rồi mới dọn theo phạm vi hẹp, người vận hành có thể kiểm soát dung lượng host mà vẫn duy trì khả năng điều tra và rollback ứng dụng.

