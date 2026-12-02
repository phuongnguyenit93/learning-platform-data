# Thu thập bộ thông tin chẩn đoán tối thiểu mà không làm lộ cấu hình nhạy cảm

Trong chương **Quan sát trạng thái, log và dấu vết vận hành**, chẩn đoán một container thường cần ghép nhiều nguồn thông tin: trạng thái vòng đời, healthcheck, log, sự kiện Docker, tài nguyên đang sử dụng, image và phiên bản runtime. Tuy nhiên, các lệnh quan sát có thể trả về cả biến môi trường, command arguments, đường dẫn mount, header, token hoặc dữ liệu khách hàng. Một gói chẩn đoán hữu ích phải đủ để tái hiện bối cảnh và khoanh vùng nguyên nhân, đồng thời giới hạn dữ liệu được thu thập và chia sẻ.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào cách lập bộ thông tin chẩn đoán tối thiểu, chọn đúng lệnh Docker, giới hạn thời gian và số lượng log, lọc trường inspect theo allowlist, che dữ liệu nhạy cảm và chuyển giao bằng chứng an toàn.

Sau bài học, người học có thể:

- Xác định phạm vi sự cố và khoảng thời gian cần thu thập.
- Chọn thông tin trạng thái, health, image, resource và event có ích.
- Thu thập log với giới hạn thời gian và số dòng phù hợp.
- Tránh xuất toàn bộ cấu hình container hoặc biến môi trường.
- Dùng lệnh inspect với Go template để chỉ lấy các trường cần thiết.
- Nhận biết dữ liệu nhạy cảm trong log, metadata, command và đường dẫn.
- Che dữ liệu trước khi chia sẻ mà vẫn giữ được khả năng đối chiếu.
- Tạo gói chẩn đoán có quyền truy cập hạn chế, thời hạn lưu giữ và manifest nội dung.

## 1. Mục tiêu của bộ chẩn đoán tối thiểu

Khi container gặp lỗi, người hỗ trợ thường cần trả lời một số câu hỏi:

1. Sự cố xảy ra ở service/container nào và vào thời điểm nào?
2. Container đang chạy, thoát, restart hay unhealthy?
3. Image và phiên bản runtime nào đang được sử dụng?
4. Có sự kiện nào xảy ra ngay trước khi lỗi xuất hiện?
5. CPU, memory hoặc số process có chạm giới hạn không?
6. Log có thông báo lỗi nào liên quan tới thao tác thất bại?
7. Gần thời điểm sự cố có thay đổi cấu hình hoặc triển khai không?

Không phải mọi câu hỏi đều cần toàn bộ dữ liệu của host. Bộ chẩn đoán nên bắt đầu từ phạm vi nhỏ nhất có thể: một service, một hoặc vài container liên quan, một khoảng thời gian rõ ràng và một triệu chứng cụ thể.

Một gói tối thiểu thường gồm:

| Nhóm | Thông tin cần thu | Mục đích |
|---|---|---|
| Bối cảnh | Thời điểm UTC, service, môi trường, triệu chứng | Đặt bằng chứng vào đúng sự cố |
| Phiên bản | OS/kernel, Docker Engine, Compose, image digest | Nhận biết khác biệt môi trường |
| Vòng đời | State, exit code, start/finish time, restart count | Xác định container đã làm gì |
| Health | Healthy/unhealthy, failing streak | Nhận biết kiểm tra sức khỏe thất bại |
| Log | Một đoạn log có giới hạn thời gian/số dòng, đã rà soát | Tìm lỗi ứng dụng |
| Resource | CPU, memory, PIDs và giới hạn liên quan | Tìm dấu hiệu cạn tài nguyên |
| Events | Sự kiện create/start/kill/die/OOM/restart liên quan | Dựng lại trình tự vận hành |
| Thay đổi gần đây | Release, config change, image update, thao tác vận hành | Tìm yếu tố kích hoạt |

Chỉ thêm nhóm dữ liệu khác khi có giả thuyết cần kiểm chứng. Ví dụ, lỗi kết nối mới cần kiểm tra DNS, network hoặc endpoint; lỗi đọc file mới cần xem quyền mount và UID/GID.

## 2. Xác định phạm vi trước khi chạy lệnh

Trước khi thu thập, ghi lại:

- Tên service hoặc workload bị ảnh hưởng.
- Môi trường: local, test, staging hay production.
- Thời điểm bắt đầu và thời điểm gần nhất quan sát thấy lỗi, kèm múi giờ.
- Triệu chứng quan sát được, ví dụ HTTP 503, restart loop, OOM hoặc timeout.
- Phạm vi ảnh hưởng: một replica, một node hay nhiều service.
- Thay đổi gần nhất: deploy, đổi image, secret rotation, cấu hình resource, network hoặc storage.

Nên dùng UTC để thống nhất timestamp giữa log, event, CI và hệ thống giám sát:

~~~bash
date -u
~~~

Nếu người báo sự cố chỉ cung cấp giờ địa phương, ghi rõ múi giờ và chuyển đổi sang UTC khi đối chiếu. Không tự suy đoán thời điểm chỉ từ timestamp trong log nếu không biết timezone của ứng dụng.

### Chọn khoảng thời gian có chủ đích

Ví dụ:

- 15 phút gần nhất để xem lỗi vừa xảy ra.
- 1 giờ nếu sự cố xuất hiện không thường xuyên.
- Khoảng trước và sau một lần deploy để so sánh.

Không lấy log nhiều ngày mặc định. Khoảng dữ liệu dài làm tăng dung lượng, khó tìm tín hiệu và tăng nguy cơ thu thập dữ liệu cá nhân hoặc bí mật không liên quan.

## 3. Kiểm tra trạng thái container bằng Docker CLI

Liệt kê container đang chạy:

~~~bash
docker ps
~~~

Liệt kê cả container đã dừng:

~~~bash
docker ps -a
~~~

Với Compose, xem các service trong project:

~~~bash
docker compose ps --all
~~~

Các lệnh này hữu ích để nhận diện container và trạng thái tổng quát. Tuy nhiên, output có thể chứa tên container, image reference, port mapping và command rút gọn. Trước khi chia sẻ, kiểm tra xem tên registry, service, port hoặc command có được xem là thông tin nội bộ hay không.

Đối với gói chẩn đoán, chỉ ghi lại những trường thực sự cần: service alias, container ID rút gọn, trạng thái, thời điểm start/finish và số lần restart. Không cần đính kèm toàn bộ danh sách container của host nếu chỉ một service bị ảnh hưởng.

## 4. Lấy trạng thái chi tiết bằng docker inspect theo allowlist

Lệnh docker inspect có thể trả về cấu hình rất rộng, bao gồm:

- Environment variables.
- Command và arguments.
- Labels.
- Mount source và host paths.
- Network settings và địa chỉ IP.
- Healthcheck command và output.
- Các thông tin runtime khác.

Một số trường này có thể chứa secret hoặc dữ liệu nội bộ. Vì vậy, không dùng output JSON đầy đủ của docker inspect làm gói chẩn đoán mặc định.

Thay vào đó, dùng Go template để chọn đúng trường:

~~~bash
docker inspect --format 'id={{.Id}} name={{.Name}} image={{.Config.Image}} state={{.State.Status}} exit={{.State.ExitCode}} started={{.State.StartedAt}} finished={{.State.FinishedAt}} restarts={{.RestartCount}}' CONTAINER
~~~

Lệnh trên chỉ lấy các trường định danh và vòng đời được chỉ định. Image reference có thể tiết lộ tên registry hoặc repository nội bộ; nếu đó là thông tin cần bảo vệ, thay bằng alias trước khi chia sẻ.

Kiểm tra health status mà không xuất healthcheck output:

~~~bash
docker inspect --format 'health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' CONTAINER
~~~

Nếu cần failing streak:

~~~bash
docker inspect --format 'failing_streak={{if .State.Health}}{{.State.Health.FailingStreak}}{{else}}n/a{{end}}' CONTAINER
~~~

Không xuất State.Health.Log[].Output mặc định. Healthcheck output có thể vô tình chứa URL, username, password hoặc dữ liệu phản hồi.

### Nguyên tắc allowlist

Trước khi thêm một trường vào lệnh inspect, hãy trả lời:

- Trường đó trả lời câu hỏi chẩn đoán nào?
- Có thể chứa token, password, customer data hoặc host path không?
- Có thể thay bằng giá trị tổng quát hoặc alias không?
- Người nhận có thật sự cần giá trị gốc không?

Nếu chưa có lý do rõ ràng, bỏ trường đó khỏi gói chia sẻ.

## 5. Xác định image và phiên bản

Image là một phần quan trọng của bối cảnh. Ghi nhận:

- Image reference đang chạy.
- Image ID.
- Digest nếu có.
- Tag/release hoặc commit liên quan.
- Kiến trúc và hệ điều hành image khi cần điều tra lỗi tương thích.

Lấy thông tin image đã gắn với container:

~~~bash
docker inspect --format 'image_id={{.Image}} image_ref={{.Config.Image}}' CONTAINER
~~~

Kiểm tra metadata image:

~~~bash
docker image inspect --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' IMAGE
~~~

Nếu cần xác minh nội dung đã phát hành, dùng digest từ release manifest hoặc registry:

~~~bash
docker buildx imagetools inspect IMAGE_REFERENCE
~~~

Digest và image ID có thể giúp đối chiếu artifact giữa các môi trường. Không dùng tag làm bằng chứng duy nhất vì tag có thể được cập nhật.

Không xuất toàn bộ image labels hoặc build history khi chưa cần. Labels do pipeline tạo có thể chứa URL nội bộ, commit metadata hoặc dữ liệu nhạy cảm; build history có thể để lộ giá trị build argument hoặc lệnh từng chạy.

## 6. Thu thập phiên bản Docker và môi trường host

Thông tin phiên bản giúp phát hiện lỗi chỉ xảy ra với một kernel, Docker Engine, Compose hoặc kiến trúc cụ thể.

~~~bash
uname -srmo
docker version --format 'client={{.Client.Version}} server={{.Server.Version}}'
docker compose version --short
~~~

Có thể ghi thêm loại OS và kiến trúc từ Docker:

~~~bash
docker info --format 'server={{.ServerVersion}} os={{.OSType}} arch={{.Architecture}} cgroup={{.CgroupVersion}} driver={{.Driver}}'
~~~

Không đính kèm toàn bộ docker info mặc định. Output đầy đủ có thể chứa registry, proxy, network, runtime, plugin và thông tin cấu hình host không cần cho sự cố.

Chỉ lấy thêm thông tin kernel, cgroup hoặc runtime khi giả thuyết chẩn đoán cần đến. Ví dụ, lỗi giới hạn memory có thể cần biết cgroup v1/v2; lỗi network có thể cần biết network driver.

## 7. Thu thập log với giới hạn thời gian và số dòng

Log thường là bằng chứng quan trọng nhất về lỗi ứng dụng, nhưng cũng là nguồn rò rỉ dữ liệu phổ biến. Có thể chứa:

- Authorization header, cookie, session token.
- Password hoặc connection string.
- Email, số điện thoại, địa chỉ và dữ liệu khách hàng.
- Nội dung request/response.
- Query SQL và giá trị tham số.
- URL có query string chứa credential.
- Stack trace có đường dẫn nội bộ, tên user hoặc thông tin tenant.

Lấy một đoạn log có giới hạn:

~~~bash
docker logs --since 15m --tail 200 --timestamps CONTAINER
~~~

Với Compose:

~~~bash
docker compose logs --since 15m --tail 200 --timestamps SERVICE
~~~

Chọn số dòng đủ để thấy lỗi và một ít ngữ cảnh trước/sau. Không mặc định dùng --tail all.

### Log của container đã dừng

docker logs vẫn có thể đọc log của container đã dừng nếu logging driver và cấu hình lưu log hỗ trợ. Nếu không có output, ghi nhận giới hạn đó thay vì suy luận ứng dụng không tạo log.

### Không chia sẻ log thô ngay

Thu log vào nơi lưu tạm có quyền truy cập hạn chế, sau đó rà soát và tạo bản đã che dữ liệu trước khi gửi. Log có thể chứa secret ngay cả khi ứng dụng được thiết kế để không log credential.

Nếu log được chuyển tiếp tới hệ thống tập trung, kiểm tra retention, ACL, quyền truy cập và chính sách xử lý dữ liệu của hệ thống đó.

## 8. Thu thập Docker events để dựng lại trình tự

Docker events ghi lại các sự kiện như create, start, die, kill, destroy, health_status và một số thay đổi liên quan tới container/image/network/volume.

Lấy event trong 15 phút gần nhất cho một container:

~~~bash
docker events \
  --since 15m \
  --filter type=container \
  --filter container=CONTAINER \
  --format '{{.Time}} {{.Type}} {{.Action}}'
~~~

Output chỉ chọn timestamp, loại object và action. Nếu cần actor attributes, chỉ lấy trường cụ thể sau khi đánh giá nguy cơ lộ dữ liệu.

Events giúp trả lời:

- Container được start hoặc stop vào lúc nào?
- Có sự kiện kill hoặc die trước khi restart không?
- Health status thay đổi vào thời điểm nào?
- Container có bị recreate gần lúc deploy không?

Docker events không phải kho audit đầy đủ và lâu dài. Event history có thể không còn sau khi daemon restart hoặc qua khoảng thời gian lưu trữ. Nếu cần điều tra dài hạn, phải có hệ thống audit/event tập trung riêng.

## 9. Thu thập snapshot tài nguyên

docker stats cung cấp snapshot CPU, memory, network I/O, block I/O và số process của container:

~~~bash
docker stats --no-stream \
  --format 'name={{.Name}} cpu={{.CPUPerc}} mem={{.MemUsage}} mem_pct={{.MemPerc}} pids={{.PIDs}}' \
  CONTAINER
~~~

Chỉ lấy các trường liên quan tới giả thuyết. Nếu nghi ngờ network hoặc disk I/O, có thể bổ sung hai trường đó.

Một snapshot không chứng minh được mức dùng tại thời điểm lỗi đã qua. Nếu sự cố ngắn, dùng metrics time series của hệ thống giám sát để xem xu hướng trước/sau sự kiện.

### Phân biệt usage và limit

Memory usage cần được so với giới hạn container hoặc cgroup tương ứng. CPU percentage cũng cần được hiểu theo số CPU được cấp và cách công cụ tính phần trăm.

Với cgroup v2, một số file có thể hữu ích:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Đường dẫn thực tế phụ thuộc cgroup namespace và cách runtime mount cgroup filesystem. Nếu container dùng cgroup v1 hoặc mount cgroup khác, tên file và vị trí có thể khác.

Không đính kèm toàn bộ nội dung /sys/fs/cgroup nếu chỉ cần vài giá trị. Thu đúng controller liên quan tới giả thuyết.

## 10. Kiểm tra dấu hiệu OOM

Khi container bị kill do thiếu memory, cần phân biệt:

- Process bị kernel OOM killer kết thúc.
- Container chạm memory limit của cgroup.
- Ứng dụng tự thoát sau khi nhận lỗi cấp phát.
- Container bị người vận hành hoặc hệ thống khác dừng.

Một số dấu hiệu cần đối chiếu:

- Container exit code và thời điểm finish.
- OOMKilled trong trạng thái container.
- Event oom nếu daemon ghi nhận.
- Memory usage và memory limit.
- Kernel log hoặc metrics của host nếu có quyền.

Lấy cờ OOMKilled:

~~~bash
docker inspect --format 'oom_killed={{.State.OOMKilled}} exit={{.State.ExitCode}} finished={{.State.FinishedAt}}' CONTAINER
~~~

Không kết luận OOM chỉ từ exit code 137. SIGKILL cũng có thể do thao tác dừng cưỡng bức hoặc một tác nhân khác. Cần đối chiếu OOMKilled, event, kernel log và thời điểm.

## 11. Kiểm tra network hoặc storage khi có giả thuyết cụ thể

Không thu thập cấu hình network và mount mặc định cho mọi sự cố. Chỉ bổ sung khi triệu chứng liên quan.

### Nếu nghi ngờ network

Ghi lại:

- Service/container liên quan.
- Network alias hoặc tên network cần thiết.
- Port đích và giao thức.
- Thời điểm lỗi và loại lỗi: DNS failure, timeout, connection refused.
- Kết quả kiểm tra kết nối đã được làm sạch.

Tránh gửi toàn bộ NetworkSettings vì có thể chứa IP, gateway, endpoint và metadata nội bộ. Nếu IP không cần thiết, thay bằng placeholder ổn định.

### Nếu nghi ngờ storage

Ghi lại:

- Loại mount: named volume, bind mount hoặc tmpfs.
- Container destination.
- Trạng thái read-only/read-write.
- UID/GID và permission liên quan.
- Dung lượng hoặc lỗi filesystem có liên quan.

Không gửi host source path đầy đủ nếu nó chứa tên user, cấu trúc dự án nội bộ hoặc vị trí dữ liệu nhạy cảm. Có thể thay bằng alias như [HOST_DATA_PATH_1].

## 12. Những lệnh không nên đưa thẳng vào gói chia sẻ

Các lệnh sau có thể hữu ích khi điều tra tại chỗ, nhưng output thô thường chứa quá nhiều dữ liệu:

| Lệnh/output | Nguy cơ |
|---|---|
| docker inspect CONTAINER | Environment, command, labels, mounts, network và health output |
| docker compose config | Giá trị biến đã resolve, secret hoặc password trong cấu hình |
| docker exec CONTAINER env | Toàn bộ environment variables |
| cat /proc/PID/environ | Biến môi trường của tiến trình |
| docker logs --tail all | Dữ liệu request, token, PII và log không liên quan |
| docker info không lọc | Cấu hình host, registry, proxy và runtime |
| docker history --no-trunc IMAGE | Build command/argument hoặc dữ liệu bị ghi nhầm vào layer |
| docker inspect toàn bộ network/mount | IP, host paths, tên volume và cấu trúc hạ tầng |
| Core dump hoặc memory dump | Có thể chứa credential, khóa và dữ liệu người dùng trong bộ nhớ |

Không có nghĩa là tuyệt đối không được dùng các lệnh này khi điều tra. Nếu cần, giữ output trong môi trường nội bộ có quyền hạn phù hợp, trích đúng trường liên quan và rà soát trước khi chia sẻ.

## 13. Nhận diện dữ liệu nhạy cảm cần che

Trước khi chia sẻ gói chẩn đoán, tìm và xử lý:

| Loại dữ liệu | Ví dụ cần che hoặc thay thế |
|---|---|
| Secret | Password, API key, token, private key |
| Authentication | Authorization header, cookie, session ID |
| Connection string | DSN có username/password, query parameter bí mật |
| PII | Email, số điện thoại, tên, địa chỉ, mã khách hàng |
| Dữ liệu nghiệp vụ | Nội dung request, response, SQL parameter |
| Hạ tầng nội bộ | Hostname, private IP, registry path, bucket hoặc project name |
| Filesystem | Home directory, mount source, đường dẫn chứa tên người dùng |
| Command | Argument có password, token hoặc URL ký tạm thời |

Ưu tiên loại bỏ dữ liệu không cần thiết. Khi cần giữ khả năng đối chiếu, thay giá trị bằng placeholder ổn định:

~~~text
Authorization: Bearer [REDACTED_TOKEN_1]
DB_HOST=[INTERNAL_DB_HOST_1]
customer_id=[CUSTOMER_ID_1]
request_id=req-91ab
~~~

Không thay tất cả giá trị bằng cùng một placeholder nếu điều đó làm mất khả năng biết hai dòng log có liên quan tới cùng một request hay không. Dùng alias nhất quán trong phạm vi một gói, nhưng không tạo mã giả có thể đảo ngược về dữ liệu gốc.

## 14. Redaction phải giữ lại tín hiệu chẩn đoán

Redaction tốt loại bỏ giá trị nhạy cảm nhưng giữ cấu trúc cần thiết để hiểu lỗi.

Ví dụ log ban đầu:

~~~text
2026-12-01T09:12:31Z request failed tenant=acme-corp
url=https://internal.example/api?token=secret-value
authorization=Bearer eyJhbGciOi...
error=connect ETIMEDOUT 10.20.3.15:5432
request_id=req-91ab
~~~

Bản chia sẻ đã làm sạch:

~~~text
2026-12-01T09:12:31Z request failed tenant=[TENANT_1]
url=https://[INTERNAL_SERVICE_1]/api?token=[REDACTED_TOKEN_1]
authorization=Bearer [REDACTED_TOKEN_2]
error=connect ETIMEDOUT [INTERNAL_IP_1]:5432
request_id=req-91ab
~~~

Bản đã làm sạch vẫn giữ:

- Thời điểm lỗi.
- Loại lỗi và thao tác thất bại.
- Cổng dịch vụ.
- Request ID để đối chiếu trong cùng sự cố.
- Quan hệ giữa các dòng log.

Nếu request ID có thể liên kết tới dữ liệu cá nhân hoặc hệ thống khách hàng, cần áp dụng chính sách nội bộ trước khi chia sẻ ra ngoài.

### Vì sao không nên chỉ dùng một biểu thức thay thế đơn giản?

Secret có thể xuất hiện dưới nhiều dạng: URL encoding, base64, JSON escape, header viết hoa/thường hoặc một phần của connection string. Một biểu thức regex đơn lẻ có thể bỏ sót.

Redaction cần kết hợp:

1. Quy ước ứng dụng không ghi secret vào log.
2. Bộ lọc theo tên trường nhạy cảm.
3. Rà soát thủ công phần log đã trích.
4. Kiểm tra file metadata và tên file trước khi đóng gói.
5. Xem lại gói cuối cùng như người nhận sẽ xem.

Nếu nghi ngờ một secret đã bị lộ, không chỉ xóa khỏi gói chẩn đoán. Hãy xử lý theo quy trình rotation/revocation của credential đó.

## 15. Tạo thư mục chẩn đoán có quyền truy cập hạn chế

Trên Linux, có thể tạo thư mục chỉ chủ sở hữu đọc/ghi:

~~~bash
umask 077
OUT="diagnostics-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -m 700 "$OUT"
chmod 700 "$OUT"
~~~

Tạo file metadata với quyền hạn chế:

~~~bash
touch "$OUT/metadata.txt"
chmod 600 "$OUT/metadata.txt"
~~~

Trên Windows, dùng ACL để chỉ cấp quyền đọc cho người vận hành và nhóm hỗ trợ được phép. Không lưu gói tạm trong thư mục chia sẻ công khai hoặc thư mục đồng bộ cloud có quyền truy cập rộng nếu chưa được phê duyệt.

Raw logs nên được giữ riêng với bản đã làm sạch. Không ghi đè bản raw bằng bản đã redacted nếu cần giữ bằng chứng nội bộ; hãy giới hạn quyền và retention cho cả hai.

## 16. Ví dụ thu thập metadata tối thiểu bằng Bash

Script sau minh họa cách lấy một số trường có allowlist cho một service Compose. Script không xuất environment variables, labels, command arguments, mount paths hoặc toàn bộ inspect JSON. Log được lưu riêng dưới dạng raw trong thư mục hạn chế quyền; phải rà soát và tạo bản đã làm sạch trước khi chia sẻ.

~~~bash
#!/usr/bin/env bash
set -eu

if [ "$#" -lt 1 ]; then
  printf 'Usage: collect.sh SERVICE [OUTPUT_DIR]\n' >&2
  exit 2
fi

SERVICE="$1"
if [ "$#" -ge 2 ]; then
  OUT="$2"
else
  OUT="diagnostics-$(date -u +%Y%m%dT%H%M%SZ)"
fi

umask 077
mkdir -p "$OUT"
chmod 700 "$OUT"

CID="$(docker compose ps -q "$SERVICE" | head -n 1)"
if [ -z "$CID" ]; then
  printf 'No container found for service: %s\n' "$SERVICE" >&2
  exit 1
fi

{
  printf 'collected_at_utc='
  date -u +%Y-%m-%dT%H:%M:%SZ
  printf 'service=%s\n' "$SERVICE"
  uname -srmo
  docker version --format 'client={{.Client.Version}} server={{.Server.Version}}'
  docker compose version --short
  docker inspect --format 'id={{.Id}} image_id={{.Image}} image_ref={{.Config.Image}} state={{.State.Status}} exit={{.State.ExitCode}} started={{.State.StartedAt}} finished={{.State.FinishedAt}} restarts={{.RestartCount}}' "$CID"
  docker inspect --format 'health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' "$CID"
  docker stats --no-stream --format 'cpu={{.CPUPerc}} mem={{.MemUsage}} mem_pct={{.MemPerc}} pids={{.PIDs}}' "$CID" || true
  docker events --since 15m --filter "container=$CID" --format '{{.Time}} {{.Type}} {{.Action}}' || true
} > "$OUT/metadata.txt" 2>&1

chmod 600 "$OUT/metadata.txt"

docker compose logs --since 15m --tail 200 --timestamps "$SERVICE" \
  > "$OUT/logs.raw.txt" 2>&1 || true
chmod 600 "$OUT/logs.raw.txt"

printf 'Created restricted diagnostic directory: %s\n' "$OUT"
printf 'Review and redact logs.raw.txt before sharing.\n'
~~~

Script này giả định Bash, Docker CLI, Compose plugin và quyền truy cập daemon. Nếu service có nhiều replica, ps -q có thể trả nhiều container ID; script lấy container đầu tiên. Khi sự cố ảnh hưởng nhiều replica, cần lặp lại có chủ đích cho từng container liên quan và ghi rõ ID tương ứng.

Metadata vẫn cần được rà soát: image reference, service name hoặc thời điểm có thể là thông tin nội bộ. Không chia sẻ thư mục ngay sau khi chạy script.

## 17. Thu thập bằng PowerShell trên Windows

Trên Windows, có thể thực hiện cùng quy trình bằng PowerShell. Ví dụ sau chỉ lấy metadata được chọn và lưu log raw riêng:

~~~powershell
$Service = "api"
$Out = "diagnostics-" + (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
New-Item -ItemType Directory -Path $Out | Out-Null

$Ids = docker compose ps -q $Service
$Id = $Ids | Select-Object -First 1
if ($null -eq $Id -or [string]::IsNullOrWhiteSpace($Id)) {
    throw "No container found for service: $Service"
}
$Id = $Id.Trim()

$Metadata = @()
$Metadata += "collected_at_utc=" + (Get-Date).ToUniversalTime().ToString("o")
$Metadata += "service=$Service"
$Metadata += (docker version --format 'client={{.Client.Version}} server={{.Server.Version}}')
$Metadata += (docker compose version --short)
$Metadata += (docker inspect --format 'id={{.Id}} image_id={{.Image}} image_ref={{.Config.Image}} state={{.State.Status}} exit={{.State.ExitCode}} started={{.State.StartedAt}} finished={{.State.FinishedAt}} restarts={{.RestartCount}}' $Id)
$Metadata += (docker inspect --format 'health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' $Id)
$Metadata += (docker stats --no-stream --format 'cpu={{.CPUPerc}} mem={{.MemUsage}} mem_pct={{.MemPerc}} pids={{.PIDs}}' $Id)
$Metadata | Set-Content -LiteralPath (Join-Path $Out "metadata.txt") -Encoding UTF8

docker compose logs --since 15m --tail 200 --timestamps $Service |
    Set-Content -LiteralPath (Join-Path $Out "logs.raw.txt") -Encoding UTF8

Write-Output "Review and redact logs.raw.txt before sharing."
~~~

Ví dụ này không đặt ACL cho thư mục. Trước khi dùng trong môi trường thật, hãy tạo thư mục trong vị trí được bảo vệ và cấu hình ACL để chỉ người vận hành được phép đọc. Nếu docker stats hoặc docker compose logs trả lỗi, ghi nhận lỗi đó thay vì coi file thiếu dữ liệu là bằng chứng container không có hoạt động.

## 18. Tạo manifest cho gói chẩn đoán

Một file manifest giúp người nhận biết gói gồm những gì và dữ liệu được thu trong phạm vi nào:

~~~yaml
incident_id: INC-2026-1201-01
collected_at_utc: 2026-12-01T09:30:00Z
environment: staging
service: api
container_ref: [CONTAINER_1]
time_window: 2026-12-01T09:15:00Z to 2026-12-01T09:30:00Z
symptom: HTTP 503 after deployment
files:
  - metadata.txt
  - logs.redacted.txt
  - events.txt
redaction: completed
owner: platform-operations
~~~

Manifest không nên chứa secret hoặc dữ liệu khách hàng. Dùng incident ID nội bộ nếu được phép; nếu chia sẻ ra ngoài, thay bằng mã tham chiếu đã được phê duyệt.

Có thể tạo checksum cho các file đã làm sạch để người nhận kiểm tra tính toàn vẹn:

~~~bash
sha256sum metadata.txt logs.redacted.txt events.txt > SHA256SUMS
~~~

Checksum giúp phát hiện thay đổi sau khi tạo manifest. Nó không chứng minh nội dung là đáng tin hay đã được ký bởi người phát hành; nếu cần tính xác thực, dùng cơ chế ký artifact theo quy trình của tổ chức.

## 19. Quy trình rà soát trước khi chia sẻ

Trước khi gửi gói chẩn đoán:

1. Mở danh sách file và bỏ dữ liệu không cần thiết.
2. Kiểm tra log raw, tạo bản redacted riêng.
3. Tìm token, password, private key, cookie và Authorization header.
4. Tìm URL query string, DSN và connection string.
5. Kiểm tra IP, hostname, registry path, mount path và customer identifier.
6. Kiểm tra metadata có chứa command, labels hoặc environment ngoài dự kiến không.
7. Xác minh timestamp, timezone, service alias và incident ID.
8. Đảm bảo mỗi file có mục đích chẩn đoán rõ ràng.
9. Đặt quyền truy cập và thời hạn lưu giữ.
10. Gửi qua kênh đã được tổ chức phê duyệt.

Không gửi private key, token hoạt động hoặc password trong gói. Nếu người hỗ trợ cần xác minh credential, dùng quy trình secret management riêng thay vì đính kèm secret vào log.

## 20. Bảo vệ dữ liệu trong quá trình lưu và chuyển giao

Gói chẩn đoán có thể chứa dữ liệu nhạy cảm ngay cả sau redaction. Hãy áp dụng:

- **Least privilege:** chỉ người tham gia xử lý sự cố được đọc.
- **Encryption:** mã hóa khi lưu và khi truyền theo nền tảng được phê duyệt.
- **Retention:** đặt thời hạn xóa rõ ràng theo chính sách.
- **Audit:** ghi nhận ai tạo, truy cập và tải gói.
- **Separation:** tách dữ liệu raw khỏi bản đã làm sạch.
- **Integrity:** tạo checksum hoặc chữ ký nếu quy trình yêu cầu.

Không dùng kênh chat công khai, paste site hoặc ticket có quyền xem rộng để gửi log thô. Nếu cần chuyển cho nhà cung cấp, chỉ gửi bản đã được phê duyệt và dùng cổng hỗ trợ an toàn của họ.

## 21. Những sai lầm thường gặp

**Gửi toàn bộ docker inspect.** Output có thể chứa environment, labels, command, mount paths và network metadata. Chọn trường theo allowlist.

**Chạy docker compose config rồi đính kèm nguyên output.** Compose có thể resolve biến thành giá trị thực, bao gồm credential được truyền qua environment hoặc file.

**Thu log không giới hạn.** Log dài làm tăng chi phí, khó phân tích và có thể chứa dữ liệu không liên quan. Dùng time window và tail phù hợp.

**Cho rằng log ứng dụng đã tự động che secret.** Cần kiểm tra logger, middleware và các thư viện bên thứ ba; redaction phải được xác minh.

**Chỉ thu một snapshot stats rồi kết luận không có resource pressure.** Snapshot có thể được lấy sau khi sự cố đã qua. Đối chiếu metrics lịch sử và event.

**Dùng exit code 137 để kết luận OOM.** SIGKILL có nhiều nguyên nhân. Kiểm tra OOMKilled, event và kernel evidence.

**Chia sẻ hostname/IP/host path không cần thiết.** Các giá trị này có thể tiết lộ topology và cấu trúc hạ tầng. Dùng alias khi đủ cho phân tích.

**Để thư mục chẩn đoán có quyền đọc rộng.** Gói có thể chứa dữ liệu chưa redacted. Tạo thư mục với quyền hạn chế ngay từ đầu.

**Xóa log raw trước khi tạo bản đã làm sạch có thể kiểm tra.** Giữ raw trong vùng kiểm soát nếu quy trình yêu cầu bằng chứng; chỉ chia sẻ bản đã rà soát.

## 22. Thực hành: tạo gói chẩn đoán cho container restart loop

Giả sử service api liên tục restart sau một lần phát hành. Mục tiêu là xác định container thoát vì lỗi ứng dụng, healthcheck, OOM hay một thao tác dừng từ bên ngoài.

### Bước 1: Ghi phạm vi sự cố

Ghi service, môi trường, thời điểm UTC, release gần nhất và triệu chứng quan sát được.

### Bước 2: Xác định container liên quan

~~~bash
docker compose ps --all api
docker compose ps -q api
~~~

Nếu service có nhiều replica, ghi lại từng container ID liên quan.

### Bước 3: Thu trạng thái vòng đời

~~~bash
docker inspect --format 'id={{.Id}} state={{.State.Status}} exit={{.State.ExitCode}} started={{.State.StartedAt}} finished={{.State.FinishedAt}} restarts={{.RestartCount}} oom={{.State.OOMKilled}}' CONTAINER
docker inspect --format 'health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' CONTAINER
~~~

### Bước 4: Thu log giới hạn

~~~bash
docker logs --since 30m --tail 300 --timestamps CONTAINER
~~~

Lưu bản raw trong thư mục riêng có quyền hạn chế, sau đó redaction trước khi chia sẻ.

### Bước 5: Thu events

~~~bash
docker events --since 30m --filter type=container --filter container=CONTAINER --format '{{.Time}} {{.Action}}'
~~~

### Bước 6: Thu snapshot resource

~~~bash
docker stats --no-stream --format 'cpu={{.CPUPerc}} mem={{.MemUsage}} mem_pct={{.MemPerc}} pids={{.PIDs}}' CONTAINER
~~~

Nếu container đã dừng, stats có thể không trả dữ liệu. Dùng metrics lịch sử nếu có.

### Bước 7: Đối chiếu thay đổi

Ghi nhận image digest, release version và thời điểm deploy. Chỉ bổ sung network, mount hoặc cấu hình resource nếu log/event chỉ ra giả thuyết liên quan.

### Bước 8: Rà soát và chia sẻ

Tạo logs.redacted.txt, manifest và checksum. Kiểm tra không có token, password, customer data hoặc host path nhạy cảm trước khi gửi.

Kết quả mong đợi là một gói đủ để người nhận dựng lại trình tự: container được tạo/chạy lúc nào, thoát ra sao, có OOM hoặc health failure không, log nào xuất hiện gần thời điểm lỗi và resource snapshot có dấu hiệu bất thường nào.

## 23. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Vì sao docker inspect CONTAINER không nên được đính kèm nguyên trạng vào ticket?
2. Chọn những trường nào để biết container restart mà không lấy toàn bộ environment?
3. Vì sao cần ghi timestamp UTC và time window?
4. Một healthcheck chuyển sang unhealthy. Vì sao không nên chia sẻ toàn bộ health log output ngay?
5. Log có Authorization header và URL query token. Làm thế nào giữ lại tín hiệu lỗi nhưng che credential?
6. Vì sao docker compose config có thể làm lộ secret?
7. Khi nào cần dùng Docker events thay vì chỉ xem application logs?
8. Vì sao một lần docker stats không đủ để kết luận container không bị memory pressure?
9. Exit code 137 có đủ để kết luận OOM không? Cần đối chiếu trường và bằng chứng nào?
10. Khi sự cố chỉ liên quan một service, vì sao không nên thu toàn bộ thông tin của host?
11. Một file metadata có image reference tới registry nội bộ. Có thể xử lý thế nào trước khi gửi cho bên ngoài?
12. Gói chẩn đoán đã redacted có còn cần ACL, encryption và retention không? Giải thích.

## 24. Ghi nhớ

- Bắt đầu bằng phạm vi sự cố, service, triệu chứng và khoảng thời gian cụ thể.
- Bộ chẩn đoán tối thiểu thường gồm context, phiên bản, container state, health, image, resource snapshot, events và log đã rà soát.
- Dùng docker inspect --format để chọn trường; tránh xuất JSON đầy đủ theo mặc định.
- Giới hạn log bằng --since và --tail; log raw phải được lưu riêng và redacted trước khi chia sẻ.
- Không xuất environment, command arguments, Compose resolved config, health output hoặc core dump nếu chưa có lý do và kiểm soát phù hợp.
- Phân biệt OOM, restart và health failure bằng nhiều nguồn bằng chứng, không kết luận từ một mã thoát.
- Che token, password, PII, URL query, hostname, IP và host path không cần thiết; giữ placeholder nhất quán để đối chiếu.
- Tạo thư mục và file với quyền hạn chế, bảo vệ kênh chuyển giao và đặt retention.
- Ghi manifest và checksum để người nhận biết phạm vi, thời điểm và tính toàn vẹn của gói.
- Chỉ thu thập thêm dữ liệu khi một giả thuyết chẩn đoán cụ thể cần đến.
