# Ghi lại giả thuyết, bằng chứng và cách tái hiện trước khi thay cấu hình

Trong chương **Chẩn đoán các lỗi container thường gặp**, việc sửa lỗi bắt đầu bằng một hồ sơ sự cố đủ rõ để người khác hiểu điều gì đã xảy ra, vì sao nhóm nghi ngờ một nguyên nhân và cách kiểm chứng nhận định đó. Khi thay cấu hình ngay sau khi thấy một triệu chứng, ta có thể vô tình xóa mất bằng chứng, thay đổi nhiều biến cùng lúc hoặc làm lỗi biến mất mà không biết yếu tố nào đã tác động.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, sự cố container có thể xuất phát từ image, command, runtime, namespaces, cgroups, network, volume, quyền file hoặc dependency bên ngoài. Một báo cáo tốt phải phân biệt dữ kiện quan sát được với suy luận, ghi lại image và cấu hình đúng tại thời điểm xảy ra, mô tả giả thuyết có thể kiểm chứng, rồi đưa ra cách tái hiện an toàn. Chỉ sau khi đã lưu bằng chứng và xác định thử nghiệm, nhóm mới thay đổi cấu hình trong phạm vi kiểm soát.

## 1. Vì sao phải ghi nhận trước khi thay đổi?

Một sự cố thường chỉ tồn tại trong một trạng thái nhất định: container có thể restart, image được cập nhật, volume bị thay thế, log bị rotate hoặc cấu hình được deploy lại. Mỗi hành động sửa chữa có thể làm trạng thái ban đầu biến mất.

Ghi nhận trước giúp:

- Giữ lại trạng thái và dấu vết tại thời điểm lỗi.
- Phân biệt nguyên nhân gốc với triệu chứng đi kèm.
- Cho phép người khác kiểm tra lại kết luận.
- Tránh thay nhiều tham số rồi không biết thay đổi nào có tác dụng.
- Tạo điều kiện tái hiện trong môi trường an toàn.
- So sánh trước và sau khi sửa.
- Rút kinh nghiệm và ngăn sự cố tái diễn.

Một câu như “container không chạy, tăng memory lên 2 GiB thì hết” chưa phải hồ sơ điều tra. Nó không cho biết container đã dùng bao nhiêu memory, có OOM event hay không, image nào được chạy, giới hạn cũ là bao nhiêu, tải tại thời điểm đó thế nào và vì sao 2 GiB là mức phù hợp.

Một hồ sơ có thể kiểm chứng sẽ ghi rõ: container nào gặp lỗi, thời điểm nào, biểu hiện quan sát được, số liệu liên quan, giả thuyết, bằng chứng ủng hộ và phản bác, cách tái hiện, thay đổi đã thử và kết quả đo lại.

## 2. Phân biệt sự kiện, quan sát, suy luận và giả thuyết

Bốn khái niệm này cần được tách rõ.

- **Sự kiện (event):** điều đã xảy ra và có dấu thời gian, chẳng hạn container chuyển sang Exited lúc 10:42:18.
- **Quan sát (observation):** dữ liệu thu được từ công cụ hoặc hệ thống, chẳng hạn exit code là 137 và OOMKilled là true.
- **Suy luận (interpretation):** ý nghĩa mà người điều tra rút ra từ dữ liệu, chẳng hạn tiến trình có khả năng bị kernel kết thúc do memory pressure.
- **Giả thuyết (hypothesis):** một lời giải thích có thể kiểm chứng, chẳng hạn memory limit 256 MiB không đủ cho peak native memory của ứng dụng trong lúc khởi động.

Ví dụ:

| Loại | Ghi nhận |
|---|---|
| Sự kiện | API restart ba lần từ 10:40 đến 10:43 |
| Quan sát | Hai lần thoát có exit code 137; lần gần nhất OOMKilled=true |
| Suy luận | Có bằng chứng container bị kết thúc do OOM trong ít nhất hai lần |
| Giả thuyết | Peak memory khi nạp cache vượt giới hạn cgroup 256 MiB |
| Cách kiểm chứng | Thu thập memory.current, memory.events và tải khởi động trong môi trường tái hiện |

Không ghi suy luận thành sự thật. “Database chậm” có thể chỉ là giả thuyết khi dữ liệu hiện có mới cho thấy API timeout. Có thể nguyên nhân là DNS, network, connection pool, CPU throttling hoặc cấu hình timeout quá thấp.

### 2.1. Viết quan sát có thể kiểm chứng

Một quan sát tốt thường trả lời:

- Thành phần nào được đo?
- Công cụ hoặc nguồn dữ liệu nào cung cấp?
- Giá trị và đơn vị là gì?
- Thời điểm hoặc khoảng thời gian nào?
- Môi trường nào?
- Có giới hạn hoặc sai số nào?

Ví dụ chưa đủ rõ:

~~~text
CPU cao và app chậm.
~~~

Ví dụ tốt hơn:

~~~text
Trong khoảng 10:41:00-10:46:00 UTC+7, docker stats của container
catalog-api ghi nhận CPU dao động 185%-205%. Cùng thời gian,
p95 latency của endpoint /orders tăng từ 180 ms lên 1,4 s.
Container ID và image digest được ghi trong hồ sơ triển khai.
~~~

Ví dụ thứ hai cho biết metric, khoảng thời gian, đơn vị và mối tương quan. Nó vẫn chưa chứng minh CPU cao là nguyên nhân; cần thêm bằng chứng và thử nghiệm.

### 2.2. Không trộn dữ liệu đo với nhận xét

Trong incident record, tách cột “bằng chứng” và “diễn giải”. Ví dụ:

| Bằng chứng | Diễn giải tạm thời |
|---|---|
| DNS lookup từ API trả về IP của service database | DNS service name đang phân giải được tại thời điểm thử |
| TCP connect tới database:5432 timeout | Đường kết nối hoặc service đích chưa phản hồi trong thời hạn |
| Database log ghi recovery in progress | Database chưa hoàn tất recovery |
| API restart sau 3 lần connect timeout | Ứng dụng có thể thoát khi dependency chưa sẵn sàng |

Cách ghi này giúp người đọc biết điều gì đã đo được và điều gì vẫn cần chứng minh.

## 3. Xác định phạm vi và tác động của sự cố

Trước khi tìm nguyên nhân, cần xác định chính xác phạm vi. Một lỗi chỉ ảnh hưởng một replica có thể khác với lỗi trên toàn bộ service hoặc toàn cluster.

Ghi nhận:

- Service, project hoặc workload bị ảnh hưởng.
- Container ID và tên container.
- Host hoặc node đang chạy.
- Environment: development, staging hay production.
- Region, availability zone hoặc cluster nếu có.
- Phiên bản ứng dụng và image digest.
- Thời điểm bắt đầu, thời điểm phát hiện và thời điểm phục hồi.
- Số replica bị ảnh hưởng và số replica còn hoạt động.
- Chức năng người dùng bị ảnh hưởng.
- Mức độ ảnh hưởng: request lỗi, latency tăng, dữ liệu chậm cập nhật hay downtime.
- Có workload khác trên cùng host gặp triệu chứng tương tự không.

### 3.1. Phân biệt triệu chứng theo phạm vi

| Phạm vi quan sát | Hướng điều tra ban đầu |
|---|---|
| Một container | Command, process, local filesystem, resource limit hoặc instance-specific state |
| Tất cả replica của một service | Image/config rollout, dependency chung, network policy hoặc secret |
| Nhiều service trên cùng host | Host resource pressure, daemon, kernel, storage hoặc network |
| Nhiều node trong cluster | Control plane, shared storage, DNS, registry hoặc hạ tầng chung |
| Chỉ một vùng hoặc một nhóm người dùng | Routing, load balancer, zone dependency hoặc dữ liệu theo vùng |

Đây là hướng ưu tiên, không phải kết luận. Một lỗi ở dependency chung có thể chỉ biểu hiện trên một replica do tải hoặc timing khác nhau.

### 3.2. Ghi rõ điều chưa biết

Không cần chờ hiểu toàn bộ sự cố mới tạo hồ sơ. Hãy ghi rõ các khoảng trống:

~~~text
Đã xác nhận:
- Chỉ replica api-2 restart.
- Hai replica còn lại vẫn phục vụ request.
- Image digest giống nhau trên cả ba replica.

Chưa xác nhận:
- Host api-2 có memory pressure hay không.
- Volume của api-2 có khác quyền sở hữu không.
- Lỗi bắt đầu trước hay sau lần rotate secret gần nhất.
~~~

Danh sách chưa biết giúp nhóm chọn bước thu thập tiếp theo mà không biến suy đoán thành kết luận.

## 4. Ghi nhận định danh chính xác của container và image

Tên container có thể được tái sử dụng. Tag image như latest có thể trỏ tới digest khác theo thời gian. Để tái hiện, cần nhận diện chính xác artifact và instance đã gặp lỗi.

Thu thập ít nhất:

- Container ID đầy đủ.
- Container name và Compose project/service nếu có.
- Image reference và image ID.
- Registry digest của image đã chạy.
- Platform/architecture.
- Creation time, StartedAt, FinishedAt.
- Hostname hoặc node.
- Docker Engine/runtime version nếu liên quan.
- Restart count và exit code.

Các lệnh hữu ích:

~~~bash
docker ps -a --no-trunc
docker inspect api
docker image inspect example/api:1.4.2
docker version
docker info
~~~

Để lấy một số trường ngắn:

~~~bash
docker inspect --format 'ID={{.Id}} Name={{.Name}} Image={{.Image}} Status={{.State.Status}} Exit={{.State.ExitCode}}' api
~~~

Lấy image ID của container:

~~~bash
docker inspect --format '{{.Image}}' api
~~~

Lấy metadata image:

~~~bash
docker image inspect --format 'ID={{.Id}} OS={{.Os}} Arch={{.Architecture}} User={{.Config.User}}' example/api:1.4.2
~~~

Khi cần tái hiện chính xác, dùng digest bất biến nếu registry cung cấp. Không dựa vào tag có thể thay đổi mà không ghi lại digest tương ứng.

### 4.1. Image digest và tag

Tag là nhãn dễ đọc, ví dụ example/api:1.4.2. Digest nhận diện nội dung image manifest hoặc index cụ thể. Nếu tag được đẩy lại, cùng một tag có thể trỏ tới nội dung khác.

Ghi nhận cả hai:

~~~text
Image reference: registry.example.com/catalog/api:1.4.2
Resolved digest: sha256:...
Platform: linux/amd64
~~~

Không điền digest giả vào hồ sơ. Nếu chưa lấy được, ghi “chưa thu thập” và chỉ rõ nguồn cần kiểm tra.

### 4.2. Container ID và service name

Trong Compose, service name có thể giữ nguyên qua nhiều lần recreate nhưng container ID thay đổi. Nếu so sánh logs hoặc metrics, phải xác định đúng instance và thời điểm.

Ghi service name để hiểu vai trò, container ID để phân biệt instance, image digest để xác định artifact.

## 5. Lưu cấu hình hiệu lực tại thời điểm xảy ra lỗi

Dockerfile chỉ mô tả mặc định của image. Cấu hình container thực tế còn chịu ảnh hưởng của docker run, Compose, runtime override và môi trường triển khai.

Những nhóm cấu hình cần ghi:

- Entrypoint, Cmd, Path và Args.
- Working directory và user.
- Environment variable names và trạng thái có/không; không lưu secret dạng rõ.
- CPU, memory, swap và PIDs limit.
- Restart policy và health check.
- Network mode, network membership và port mapping.
- Mounts, volume source/destination và read-only flag.
- Capability, security options và read-only root filesystem.
- DNS, hostname và resolver configuration nếu liên quan.

Dùng inspect:

~~~bash
docker inspect api
~~~

Có thể xuất một số trường cần thiết:

~~~bash
docker inspect --format 'Path={{.Path}} Args={{json .Args}} User={{.Config.User}} Workdir={{.Config.WorkingDir}} Restart={{.HostConfig.RestartPolicy.Name}} Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' api
~~~

Không đưa toàn bộ inspect output vào ticket công khai nếu có thể chứa environment, mount path hoặc thông tin nhạy cảm. Chọn trường cần thiết và rà soát trước khi chia sẻ.

### 5.1. Cấu hình Compose đã resolve

Với Compose, có thể xem cấu hình đã hợp nhất và nội suy:

~~~bash
docker compose config
~~~

Lệnh này có thể hiển thị giá trị secret hoặc credential được nội suy. Chỉ lưu bản đã che dữ liệu nhạy cảm, hoặc trích đúng phần cấu hình cần thiết. Ghi phiên bản Compose và các file override được sử dụng.

Cần phân biệt:

- File Compose nguồn.
- Giá trị sau nội suy từ environment.
- Cấu hình container thực tế đã tạo.
- Giá trị ứng dụng thực sự đọc sau khi áp dụng precedence bên trong framework.

Nếu cần xác định điều gì thực sự có hiệu lực, kiểm tra cả container metadata và diagnostics an toàn từ ứng dụng.

### 5.2. Lưu dấu vết cấu hình trước và sau deploy

Nếu sự cố bắt đầu ngay sau deploy, ghi lại:

- Image digest trước và sau.
- Commit/source revision.
- Thay đổi Dockerfile hoặc Compose.
- Environment/config revision.
- Secret version hoặc rotation timestamp, không ghi secret value.
- Thay đổi resource limit.
- Thay đổi network, volume hoặc policy.
- Thời điểm rollout và thời điểm lỗi đầu tiên.

Không chỉ ghi “vừa deploy”. Hãy xác định thay đổi nào diễn ra, thời gian nào và workload nào nhận thay đổi.

## 6. Thu thập logs, events và timestamps

Logs thường cung cấp ngữ cảnh ứng dụng, còn events ghi nhận thay đổi trạng thái ở runtime. Hai nguồn này bổ sung cho nhau.

### 6.1. Container logs

~~~bash
docker logs --timestamps --tail 300 api
docker logs --since 15m api
~~~

Lưu ý:

- Giữ timestamp.
- Ghi rõ timezone.
- Thu thập khoảng trước và sau thời điểm lỗi.
- Lấy log của các lần restart liên quan.
- Ghi logging driver và giới hạn retention.
- Phân biệt log ứng dụng với log daemon.
- Che token, password, session ID và dữ liệu cá nhân.

Nếu ứng dụng ghi log vào file thay vì stdout/stderr, xác định đường dẫn và nơi lưu file. Đừng giả định docker logs chứa toàn bộ log của ứng dụng.

### 6.2. Docker events

Có thể xem events trong một khoảng thời gian:

~~~bash
docker events --since 15m --until 0m
~~~

Events có thể cho thấy container create, start, die, stop, kill, health_status hoặc các thay đổi liên quan. Event retention và chi tiết có thể phụ thuộc daemon/runtime; thu thập sớm khi sự cố đang diễn ra.

Lọc theo container khi phù hợp:

~~~bash
docker events --filter container=api --since 15m
~~~

Nếu tên container có thể được tái sử dụng, ưu tiên xác định ID chính xác.

### 6.3. Đồng bộ thời gian

Khi ghép log từ nhiều nguồn, timestamp không đồng bộ có thể làm sai thứ tự sự kiện. Ghi:

- Timezone hiển thị.
- Nguồn timestamp.
- Host/node phát sinh.
- Độ lệch đồng hồ nếu đã biết.
- Khoảng thời gian log được thu thập.

Nếu một hệ thống ghi UTC và hệ thống khác ghi giờ địa phương, chuẩn hóa khi phân tích nhưng giữ lại timestamp gốc trong bằng chứng.

### 6.4. Tạo timeline

Ví dụ:

| Thời điểm (UTC+7) | Nguồn | Sự kiện |
|---|---|---|
| 10:00:00 | Deployment log | Bắt đầu rollout image mới |
| 10:01:12 | Docker event | Container api-2 start |
| 10:01:14 | Application log | Kết nối database timeout |
| 10:01:16 | Docker event | Container api-2 die, exit 1 |
| 10:01:20 | Runtime metadata | Restart count tăng |
| 10:02:05 | Monitoring | Error rate của API tăng |

Timeline không chứng minh quan hệ nhân quả. Nó giúp sắp xếp các dấu vết và xác định giả thuyết nào đáng kiểm tra trước.

## 7. Thu thập metrics và resource state

Metrics giúp kiểm tra giả thuyết về CPU, memory, I/O, network hoặc số process. Một số liệu đơn lẻ thường không đủ; cần khoảng thời gian bao quanh sự cố.

### 7.1. docker stats

~~~bash
docker stats --no-stream api
~~~

Nếu sự cố đã qua, có thể không còn lấy được usage tại thời điểm lỗi. Dùng hệ thống metrics có lưu lịch sử nếu đã được cấu hình. Không suy ra mức memory lúc OOM từ số đo sau khi container đã restart.

### 7.2. Kiểm tra OOM và restart

~~~bash
docker inspect --format 'Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Restarts={{.RestartCount}}' api
~~~

Trên Linux cgroup v2, các file như memory.current, memory.max và memory.events giúp kiểm tra memory usage, limit và sự kiện OOM. Cần xác định đúng cgroup path và parent hierarchy.

### 7.3. CPU và throttling

CPU usage cao không tự chứng minh container thiếu CPU. Ghi thêm quota, weight, cpuset, throttling counter, latency và throughput. Với cgroup v2, cpu.stat và cpu.max có thể cung cấp bằng chứng bổ sung.

### 7.4. Network và storage

Nếu giả thuyết liên quan network, ghi RX/TX, connection errors, DNS result, timeout, retransmission hoặc metric của network plugin. Nếu liên quan storage, ghi block I/O, latency, queue depth, filesystem usage và volume driver metrics.

Không dùng NET I/O thay cho latency hoặc BLOCK I/O thay cho dung lượng volume. Mỗi metric phải có tên, đơn vị, nguồn và khoảng lấy mẫu.

## 8. Kiểm tra network, mount và filesystem

Container có thể gặp lỗi do cấu hình mount hoặc network khác với giả định của người vận hành.

### 8.1. Network membership

~~~bash
docker inspect --format '{{json .NetworkSettings.Networks}}' api
docker network ls
docker network inspect app_backend
~~~

Ghi network name, driver, subnet, alias, IP tại thời điểm quan sát và service nào cùng network. IP container có thể thay đổi khi recreate; không dùng IP cũ làm bằng chứng cho lần chạy mới.

Nếu service name không phân giải được, lưu kết quả DNS từ đúng network và đúng container client.

### 8.2. Mounts và volume

~~~bash
docker inspect --format '{{json .Mounts}}' api
docker volume inspect app-data
~~~

Ghi source, destination, type, read/write mode và volume driver. Với bind mount, ghi filesystem/host path ở mức cần thiết; không đưa đường dẫn chứa thông tin nhạy cảm vào báo cáo không phù hợp.

Mount có thể che nội dung sẵn có trong image. Nếu executable hoặc config biến mất sau khi mount, cần ghi cả image path ban đầu và mount destination thực tế.

### 8.3. Permission và danh tính tiến trình

Ghi UID/GID hiệu lực, owner/group/mode của đường dẫn cần đọc/ghi, supplementary groups và user namespace mapping nếu liên quan.

Không chỉ ghi “permission denied”. Ghi chính xác process nào, thao tác nào, đường dẫn nào và quyền file tại thời điểm đó.

### 8.4. Không thay đổi dữ liệu để thử trước khi sao lưu

Không chown đệ quy, xóa file, sửa permission hoặc mount lại volume production chỉ để xem lỗi có biến mất. Trước khi thử, lưu metadata và xác định ảnh hưởng tới dữ liệu. Nếu cần kiểm chứng, dùng snapshot hoặc bản sao dữ liệu phù hợp trong môi trường cô lập.

## 9. Xây dựng giả thuyết có thể kiểm chứng

Một giả thuyết tốt giải thích được triệu chứng và đưa ra dự đoán quan sát được. Nó phải có khả năng bị bác bỏ bằng một phép thử.

Mẫu viết:

~~~text
Giả thuyết:
Do [nguyên nhân cụ thể], thành phần [X] tạo ra [triệu chứng Y]
trong điều kiện [điều kiện Z].

Bằng chứng ủng hộ:
- [Bằng chứng 1]
- [Bằng chứng 2]

Bằng chứng phản bác hoặc còn thiếu:
- [Bằng chứng 3]
- [Thông tin chưa thu thập]

Dự đoán nếu giả thuyết đúng:
- [Kết quả có thể quan sát khi tái hiện]

Phép thử:
- [Thao tác cụ thể, có kiểm soát]

Tiêu chí bác bỏ:
- [Điều kiện cho thấy giả thuyết không giải thích được lỗi]
~~~

Ví dụ:

~~~text
Giả thuyết H1:
API thoát trong startup vì database chưa sẵn sàng và ứng dụng
kết thúc sau lần kết nối đầu tiên thất bại.

Bằng chứng ủng hộ:
- Log API ghi connection timeout lúc 10:01:14.
- Database health status chuyển healthy lúc 10:01:32.
- Container API exit code 1 lúc 10:01:16.

Bằng chứng còn thiếu:
- Chưa xác nhận API có retry hay không.
- Chưa tái hiện với cùng image digest và cấu hình.

Dự đoán:
Nếu database khởi động chậm hơn API, lỗi sẽ xuất hiện lặp lại.
Nếu database đã healthy trước khi API start, lỗi có thể không xuất hiện.

Phép thử:
Trong staging, khởi động database với delay có kiểm soát,
giữ nguyên image và cấu hình API, thu thập logs/timestamps.
~~~

### 9.1. Tránh giả thuyết mơ hồ

Giả thuyết “Docker bị lỗi” không chỉ rõ cơ chế và khó kiểm chứng. Hãy thu hẹp:

- “Container không resolve được hostname database trên network backend.”
- “Runtime image thiếu dynamic loader mà binary yêu cầu.”
- “UID 10001 không có quyền ghi vào volume được mount tại /var/lib/app.”
- “Memory cgroup chạm memory.max trong giai đoạn nạp cache.”
- “Compose command override truyền thiếu tham số bắt buộc.”

Mỗi giả thuyết nên gắn với một dự đoán cụ thể.

### 9.2. Xếp hạng giả thuyết

Có thể xếp theo:

- Mức độ phù hợp với bằng chứng hiện có.
- Tần suất hoặc tính hợp lý trong kiến trúc.
- Khả năng kiểm chứng an toàn.
- Chi phí và thời gian kiểm tra.
- Tác động nếu giả thuyết đúng.

Không cần gán điểm số chính xác nếu dữ liệu không hỗ trợ. Có thể ghi “ưu tiên cao”, “cần thêm dữ liệu” hoặc “ít khả năng” kèm lý do.

### 9.3. Ghi cả bằng chứng phản bác

Nếu log cho thấy database đã healthy trước khi API start, giả thuyết “API start quá sớm” yếu đi. Nếu memory.current thấp và không có memory event, giả thuyết OOM cần được xem xét lại, dù vẫn cần kiểm tra host-level OOM hoặc dữ liệu đã bị reset sau restart.

Chủ động tìm bằng chứng phản bác giúp tránh chỉ chọn dữ liệu phù hợp với nhận định ban đầu.

## 10. Thiết kế cách tái hiện sự cố

Tái hiện là quá trình tạo lại điều kiện đủ gần để quan sát triệu chứng. Mục tiêu không phải sao chép mọi chi tiết production bằng mọi giá, mà là cô lập biến có khả năng gây lỗi và kiểm tra dự đoán.

Một bản tái hiện nên ghi:

- Image digest và platform.
- Command, entrypoint, arguments.
- Environment/config version đã che secret.
- UID/GID và quyền filesystem.
- Resource limits.
- Network topology và dependency.
- Volume type, mount path và dữ liệu mẫu.
- Phiên bản Docker/runtime/kernel nếu liên quan.
- Tải đầu vào, concurrency và thời lượng.
- Kết quả mong đợi và kết quả thực tế.

### 10.1. Tái hiện tối thiểu

Bắt đầu bằng một môi trường nhỏ nhất vẫn giữ được yếu tố nghi ngờ. Ví dụ nếu nghi ngờ command sai, không cần dựng toàn bộ hệ thống database và queue; chỉ cần cùng image, entrypoint, arguments và environment tối thiểu.

Nếu nghi ngờ network, cần giữ network topology và DNS alias liên quan. Nếu nghi ngờ memory limit, giữ giới hạn và workload tạo ra peak memory tương tự.

### 10.2. Giữ nguyên baseline

Trước thử nghiệm, lưu một bản cấu hình baseline:

~~~text
Image digest: sha256:...
Command: /app/server --config /etc/app/config.yml
User: 10001:10001
Memory limit: 512 MiB
CPU quota: 1.5 cores
Network: app_frontend, app_backend
Mount: app-data -> /var/lib/app (rw)
Environment revision: config-2026-12-01.3
~~~

Không ghi secret value. Ghi version hoặc reference có thể truy xuất theo quyền phù hợp.

### 10.3. Dùng dữ liệu giả lập hoặc đã khử định danh

Không sao chép dữ liệu production nhạy cảm vào laptop hoặc môi trường debug không được phê duyệt. Tạo dataset tổng hợp hoặc bản sao đã khử định danh có cùng đặc tính cần tái hiện như kích thước, phân bố hoặc concurrency.

Nếu cần dữ liệu thật để tái hiện, tuân theo quy trình truy cập, masking, retention và xóa dữ liệu của tổ chức.

### 10.4. Tách dependency khi cần

Có thể dùng service giả lập hoặc stub để kiểm tra hành vi của client, nhưng phải ghi rõ khác biệt với dependency thật. Stub phù hợp để xác nhận timeout, retry hoặc xử lý response; nó không chứng minh database hoặc network production hoạt động giống hệt.

Khi cần tái hiện tương tác thực, dùng staging hoặc môi trường cô lập có dependency cùng phiên bản và cấu hình tương đương.

## 11. Thử nghiệm từng biến một

Khi đã có baseline, thay đổi một yếu tố có chủ đích. Nếu thay cùng lúc memory limit, image, command và timeout, kết quả không thể cho biết yếu tố nào đã sửa lỗi.

Ví dụ bảng thử nghiệm:

| Lần thử | Thay đổi duy nhất | Kết quả quan sát | Kết luận tạm thời |
|---|---|---|---|
| T0 | Baseline | Lỗi tái hiện 3/3 lần | Điều kiện tái hiện ổn định |
| T1 | Chỉ tăng memory limit | Lỗi không xuất hiện 3/3 lần | Hỗ trợ giả thuyết memory pressure, cần metrics xác nhận |
| T2 | Trả memory limit về baseline, chỉ giảm cache warmup | Lỗi không xuất hiện 3/3 lần | Có thể peak memory trong warmup là yếu tố |
| T3 | Giữ warmup cũ, tăng limit | Lỗi không xuất hiện | Cần thêm thử nghiệm để phân biệt tương tác |

Bảng này chỉ minh họa. Kết quả “không còn lỗi” không tự chứng minh nguyên nhân nếu chưa đo metric liên quan và chưa loại trừ biến động ngẫu nhiên.

### 11.1. Xác định tiêu chí thành công trước khi thử

Ví dụ:

- Container phải ở trạng thái Running trong ít nhất 15 phút.
- Health check chuyển healthy trong 60 giây.
- Không có restart mới.
- p95 latency dưới ngưỡng của service.
- Không có OOM hoặc throttling kéo dài.
- Request mẫu thành công.
- Không có dữ liệu bị mất hoặc ghi trùng.

Tiêu chí phải phù hợp workload. Với job chạy một lần, trạng thái Exited (0) có thể là thành công; không đặt tiêu chí Running cho mọi loại container.

### 11.2. Lặp lại thử nghiệm

Một lần chạy thành công có thể do timing. Nếu sự cố không ổn định, lặp lại đủ số lần và giữ các điều kiện quan trọng tương tự. Ghi cả lần thất bại và lần thành công.

Không loại bỏ các lần chạy “không thuận lợi” khỏi báo cáo. Tần suất tái hiện là một phần của bằng chứng.

### 11.3. Tránh nhiều người cùng thay đổi một môi trường

Nếu nhiều người cùng deploy hoặc sửa cấu hình trong lúc điều tra, baseline không còn ổn định. Ghi rõ owner của môi trường thử nghiệm và khóa hoặc điều phối thay đổi theo quy trình nhóm.

Trong production, phối hợp thay đổi theo incident commander hoặc người chịu trách nhiệm. Không chạy các thử nghiệm phá hoại hoặc thay resource limit tùy tiện trên workload đang phục vụ người dùng.

## 12. Ví dụ điều tra: container bị OOM trong startup

Giả sử API restart khi nạp cache sau deploy.

### 12.1. Quan sát ban đầu

~~~text
Service: catalog-api
Container: catalog-api-2
Image: registry.example.com/catalog/api:2.8.1
Symptom: container restart trong giai đoạn startup
Exit code: 137
OOMKilled: true
Memory limit: 512 MiB
Thời điểm: 09:15-09:17 UTC+7
~~~

Các dữ liệu này cho thấy có OOM event được Docker ghi nhận. Chưa đủ để kết luận chính xác thành phần nào tiêu thụ memory.

### 12.2. Giả thuyết

~~~text
H1: Startup cache warmup tạo peak memory vượt 512 MiB.

Dự đoán:
- memory.events oom_kill tăng trong lúc warmup.
- Memory usage tăng nhanh trước khi container die.
- Khi tắt warmup trong staging, peak memory giảm và container không OOM.

H2: Host thiếu memory do workload khác.

Dự đoán:
- Host memory pressure tăng cùng thời điểm.
- Có thể xuất hiện host-level OOM event.
- Container khác trên cùng host cũng có dấu hiệu bị ảnh hưởng.
~~~

### 12.3. Bằng chứng cần thu thập

- docker inspect: OOMKilled, exit code, restart count, memory limit.
- Metrics memory theo thời gian của container và host.
- Cgroup memory.current, memory.max và memory.events nếu còn dữ liệu.
- Log startup và thời điểm bắt đầu warmup.
- Workload khác trên cùng host.
- Image digest và config revision trước/sau deploy.

Nếu container đã restart, bộ đếm cgroup của instance cũ có thể không còn. Cần lấy dữ liệu từ monitoring hoặc host logs đã lưu.

### 12.4. Tái hiện

Trong staging:

1. Dùng cùng image digest.
2. Dùng cùng cấu hình memory limit.
3. Dùng dataset tổng hợp có kích thước tương đương.
4. Chạy warmup theo concurrency tương tự.
5. Thu thập memory metrics và log.
6. Lặp lại baseline để xác nhận lỗi.
7. Thử tắt warmup hoặc giảm batch size như một biến riêng.

### 12.5. Đánh giá

Nếu baseline tái hiện OOM và phép thử chỉ thay warmup khiến peak memory giảm rõ rệt, giả thuyết được hỗ trợ. Nếu tăng memory limit làm lỗi biến mất nhưng không có số liệu memory, chưa thể phân biệt ứng dụng cần thêm RAM với workload có leak hoặc cache không giới hạn.

Kết luận nên nêu mức độ tin cậy và bằng chứng còn thiếu, sau đó đề xuất thay đổi có kiểm soát cùng tiêu chí theo dõi.

## 13. Ví dụ điều tra: API thoát vì dependency chưa sẵn sàng

Giả sử API khởi động cùng database bằng Compose. Một số lần API thoát với exit code 1.

### 13.1. Bằng chứng ban đầu

~~~text
10:00:01 API container started
10:00:02 API log: connection timeout to database:5432
10:00:03 API process exited with code 1
10:00:18 Database health status became healthy
~~~

Điều này phù hợp với giả thuyết API kết nối quá sớm, nhưng vẫn cần kiểm tra DNS, port, credential và khả năng database nhận kết nối.

### 13.2. Giả thuyết có thể kiểm chứng

~~~text
H1: API không retry khi database chưa ready.

Dự đoán:
- Khi database khởi động chậm, API thoát sau lần connect đầu.
- Khi database healthy trước API start, API hoạt động.
- Khi giữ nguyên startup order nhưng thêm retry có giới hạn, API vượt qua khoảng database chưa ready.
~~~

### 13.3. Tái hiện

- Dùng cùng Compose configuration và image digest.
- Khởi động database với thời gian recovery có kiểm soát.
- Thu thập database health, API logs và Docker events.
- Chạy baseline không thay đổi.
- Thử riêng health condition trong Compose.
- Thử riêng retry policy trong ứng dụng.
- So sánh số lần start thành công, thời gian ready và error rate.

### 13.4. Kết luận có giới hạn

Nếu health condition giải quyết lỗi startup trong thử nghiệm nhưng API vẫn thất bại khi database restart sau đó, cần retry/reconnect trong ứng dụng. depends_on không bảo đảm dependency luôn sẵn sàng trong toàn bộ vòng đời container.

## 14. Ví dụ điều tra: lỗi sau khi đổi base image

Giả sử runtime image được chuyển từ Debian slim sang Alpine để giảm kích thước. Build thành công nhưng container thoát với lỗi dynamic library.

### 14.1. Giả thuyết

Binary hoặc native dependency được build cho glibc, trong khi Alpine dùng musl libc; runtime không có loader hoặc ABI mà artifact yêu cầu.

### 14.2. Bằng chứng

- Image digest trước và sau.
- Base image tag/digest và architecture.
- Logs có thông báo loader/library.
- ELF interpreter của binary.
- Danh sách shared library cần thiết.
- Kết quả test trên runtime image cũ và mới.

### 14.3. Tái hiện

Giữ nguyên source, command, environment và workload. Chỉ thay base image trong thử nghiệm để so sánh. Dùng readelf hoặc công cụ phân tích ELF trong build/debug stage; không cần cài compiler vào runtime image.

Nếu dùng lại base image tương thích và container chạy, giả thuyết được hỗ trợ. Nếu vẫn lỗi, tiếp tục kiểm tra file artifact, architecture và dependency khác.

## 15. Quản lý bằng chứng và khả năng truy xuất

Bằng chứng cần đủ để người khác truy cập và xác minh, nhưng không nên sao chép dữ liệu nhạy cảm vào nơi không phù hợp.

Mỗi bằng chứng nên có:

- ID hoặc tên file.
- Nguồn thu thập.
- Thời điểm thu thập.
- Container ID/image digest liên quan.
- Khoảng thời gian dữ liệu bao phủ.
- Người hoặc hệ thống thu thập.
- Mức độ nhạy cảm và quyền truy cập.
- Ghi chú về redaction hoặc biến đổi.
- Hash nếu cần bảo đảm tính toàn vẹn của file.

Ví dụ:

| Evidence ID | Nguồn | Nội dung | Khoảng thời gian | Ghi chú |
|---|---|---|---|---|
| E-01 | Docker inspect | State, ExitCode, OOMKilled, image ID | 09:17 | Đã loại environment |
| E-02 | Application logs | Startup và connection error | 09:14-09:18 | Đã che token |
| E-03 | Metrics store | Memory usage và limit | 09:10-09:20 | Interval 15 giây |
| E-04 | Deployment record | Image digest và config revision | 09:00 | Read-only export |

Không ghi “đã kiểm tra logs” mà không chỉ rõ log nào, thời gian nào và lưu ở đâu. Nếu bằng chứng không thể lưu, ghi lý do và người có thể truy xuất lại.

### 15.1. Giữ bản gốc và bản đã che dữ liệu

Khi được phép lưu log gốc, đặt quyền truy cập phù hợp và giữ bản đã redaction để chia sẻ. Không sửa trực tiếp bằng chứng gốc. Ghi rõ trường nào đã được che hoặc chuẩn hóa.

### 15.2. Kiểm tra tính toàn vẹn khi cần

Với file evidence quan trọng, có thể ghi SHA-256:

~~~bash
sha256sum incident-api-logs.txt
~~~

Hash giúp xác nhận file không bị thay đổi sau khi thu thập. Nó không chứng minh nội dung ban đầu là đúng; nguồn và thời điểm thu thập vẫn phải được ghi.

## 16. Mẫu incident record

Dưới đây là mẫu có thể dùng trong ticket hoặc tài liệu nội bộ. Điền dữ kiện đã xác minh; đánh dấu rõ phần còn thiếu.

~~~text
INCIDENT ID:
Tiêu đề:
Người ghi nhận:
Người điều phối:
Trạng thái:
Mức độ ảnh hưởng:

1. TÓM TẮT
- Service/workload:
- Environment/cluster/host:
- Triệu chứng:
- Người dùng/chức năng bị ảnh hưởng:
- Thời điểm bắt đầu:
- Thời điểm phát hiện:
- Thời điểm phục hồi:

2. ĐỊNH DANH RUNTIME
- Container name:
- Container ID:
- Image reference:
- Image digest:
- Platform/architecture:
- Docker/Compose/runtime version:
- Source revision:
- Config revision:

3. TRẠNG THÁI VÀ LỆNH
- Container state:
- Exit code:
- OOMKilled:
- Restart count:
- Path/Args:
- Entrypoint/Cmd:
- Working directory:
- User UID/GID:
- Restart policy:

4. CẤU HÌNH LIÊN QUAN
- CPU/memory/PIDs limit:
- Environment variable presence (không ghi secret):
- Network/mode/aliases:
- Mounts/volumes:
- Read-only/capabilities/security options:
- Dependency và health status:

5. TIMELINE
- Timestamp:
- Source:
- Event/observation:

6. BẰNG CHỨNG
- Evidence ID:
- Source:
- Time range:
- File/link:
- Redaction/integrity note:

7. GIẢ THUYẾT
- H1:
- Evidence supporting H1:
- Evidence against H1:
- Prediction if H1 is true:
- Test and falsification criteria:
- Confidence:
- Owner:

8. TÁI HIỆN
- Environment:
- Image digest:
- Config baseline:
- Input/data:
- Steps:
- Expected result:
- Actual result:
- Reproduction frequency:

9. THỬ NGHIỆM VÀ THAY ĐỔI
- Trial ID:
- Single variable changed:
- Before:
- After:
- Result:
- Rollback:
- Approval/change reference:

10. KẾT LUẬN
- Root cause / most likely cause:
- Evidence:
- Remaining uncertainty:
- Corrective action:
- Preventive action:
- Follow-up owner:
- Review date:
~~~

Mẫu này có thể rút gọn với sự cố nhỏ. Không được bỏ các trường quan trọng như image identity, thời gian, bằng chứng, giả thuyết và kết quả tái hiện nếu chúng ảnh hưởng tới khả năng kiểm chứng.

## 17. Mẫu nhật ký giả thuyết và thử nghiệm

Một sự cố có thể có nhiều giả thuyết cạnh tranh. Dùng bảng riêng để theo dõi trạng thái từng giả thuyết:

| ID | Giả thuyết | Bằng chứng chính | Bằng chứng phản bác | Phép thử | Trạng thái |
|---|---|---|---|---|---|
| H1 | Memory limit quá thấp | OOMKilled, memory events | Chưa có memory time series | Tái hiện startup với cùng limit | Đang kiểm chứng |
| H2 | Database chưa ready | Connection timeout trước healthy | Chưa thử retry | Delay database startup | Chưa thử |
| H3 | Binary thiếu shared library | Loader error trong log | Chưa phân tích ELF | Kiểm tra runtime dependency | Ưu tiên cao |

Trạng thái có thể là:

- Mới ghi nhận.
- Chờ bằng chứng.
- Đang kiểm chứng.
- Được hỗ trợ.
- Bị bác bỏ.
- Chưa thể kết luận.

Không xóa giả thuyết bị bác bỏ. Ghi lại lý do bác bỏ để nhóm không lặp lại cùng một hướng điều tra mà thiếu dữ liệu mới.

### 17.1. Ghi kết quả từng lần thử

| Trial | Baseline | Thay đổi duy nhất | Số lần chạy | Kết quả | Kết luận |
|---|---|---|---:|---|---|
| T0 | Config A | Không thay đổi | 3 | Lỗi 3/3 | Tái hiện được |
| T1 | Config A | Memory limit 512 → 768 MiB | 3 | Không lỗi | Có liên quan, chưa đủ chứng minh |
| T2 | Config A | Giảm batch size | 3 | Không lỗi | Cần so peak memory |
| T3 | Config A | Thay base image | 3 | Lỗi loader | Phát hiện dependency không tương thích |

Mỗi lần thử cần lưu command, image digest, config revision và thời điểm. Nếu thay đổi nhiều yếu tố bắt buộc cùng lúc, ghi rõ vì sao và không tuyên bố đã cô lập được nguyên nhân riêng lẻ.

## 18. Quy tắc thay đổi cấu hình sau khi có bằng chứng

Khi đã có giả thuyết ưu tiên và cách tái hiện, lập kế hoạch thay đổi:

1. Mục tiêu thay đổi và giả thuyết được kiểm chứng.
2. Tham số hoặc file cấu hình cụ thể.
3. Giá trị hiện tại và giá trị đề xuất.
4. Phạm vi workload bị ảnh hưởng.
5. Tác động tới tài nguyên, bảo mật và dữ liệu.
6. Tiêu chí thành công.
7. Cách rollback.
8. Người chịu trách nhiệm và cửa sổ thay đổi.
9. Metrics/logs cần theo dõi sau deploy.

### 18.1. Thay một biến trong mỗi thử nghiệm

Nếu nghi ngờ CPU quota, chỉ thay CPU quota trong thử nghiệm đầu. Giữ image, memory, command và workload không đổi. Nếu nghi ngờ image, giữ cấu hình runtime không đổi và thay image digest có chủ đích.

Trong thực tế, một thay đổi có thể kéo theo thay đổi phụ thuộc. Hãy ghi rõ các yếu tố bắt buộc đi cùng và giới hạn kết luận tương ứng.

### 18.2. Ghi before/after

Ví dụ:

~~~text
Tham số: memory limit
Before: 512 MiB
After: 768 MiB
Image digest: không đổi
Config revision: không đổi
Workload: dataset và concurrency giữ nguyên
Kết quả:
- Peak memory: 498 MiB -> 612 MiB
- OOM event: 2 -> 0 trong 5 lần thử
- p95 startup: 42 s -> 44 s
Kết luận:
Kết quả hỗ trợ giả thuyết memory limit không đủ trong workload này.
Cần theo dõi production và kiểm tra xu hướng memory dài hạn.
~~~

Đây là dữ liệu minh họa. Khi ghi sự cố thật, dùng số liệu đo được và đơn vị rõ ràng.

### 18.3. Rollback có thể kiểm chứng

Rollback phải khôi phục được image/config revision đã biết. Ghi rõ:

- Phiên bản trước đó.
- Cách khôi phục.
- Điều kiện kích hoạt rollback.
- Dữ liệu có bị biến đổi không thể đảo ngược hay không.
- Kiểm tra sau rollback.

Không chỉ ghi “rollback nếu lỗi”. Hãy xác định ai thực hiện, lệnh hoặc quy trình nào được dùng và tiêu chí nào xác nhận đã trở lại trạng thái ổn định.

## 19. Những hành động có thể làm mất bằng chứng

Trước khi thực hiện thao tác dưới đây, cân nhắc dữ liệu cần thu thập:

- docker rm hoặc docker compose down làm mất container metadata và đối tượng để inspect.
- docker compose up với image/config mới có thể thay instance đang gặp lỗi.
- Restart có thể reset process state và một số bộ đếm cgroup.
- Xóa hoặc recreate volume có thể phá hủy dữ liệu cần điều tra.
- Chown/chmod có thể làm thay đổi metadata quyền ban đầu.
- Xóa log hoặc rotate thủ công có thể làm mất timeline.
- Build lại cùng tag có thể khiến image tag không còn trỏ tới artifact cũ.
- Thay secret có thể làm mất khả năng tái hiện credential state ban đầu.

Nếu cần khôi phục dịch vụ khẩn cấp, availability có thể được ưu tiên theo quy trình incident. Trong trường hợp đó, ghi lại bằng chứng tối thiểu trước hành động nếu có thể và nêu rõ dữ liệu nào không thu thập được vì yêu cầu phục hồi.

## 20. Bảo vệ dữ liệu nhạy cảm trong hồ sơ sự cố

Incident record có thể chứa thông tin nội bộ, địa chỉ mạng, tên host, đường dẫn mount, token hoặc dữ liệu người dùng. Chỉ thu thập dữ liệu cần thiết và lưu trong hệ thống có quyền truy cập phù hợp.

Không đưa vào ticket phổ thông:

- Password, API token, private key.
- Toàn bộ environment có secret.
- Nội dung file secret mount.
- Connection string có credential.
- Dữ liệu cá nhân hoặc payload người dùng không cần cho chẩn đoán.
- Snapshot volume production không có phê duyệt.

Có thể ghi secret reference, version hoặc trạng thái tồn tại thay cho giá trị:

~~~text
DATABASE_PASSWORD: injected=true
Secret reference: catalog-db-credentials
Secret version: v17
Secret value: [REDACTED]
~~~

Khi cần so sánh hai secret version, dùng metadata hoặc quy trình xác minh được phép. Không hash secret yếu để đưa vào ticket công khai vì hash có thể hỗ trợ dò đoán.

## 21. Chia sẻ hồ sơ để người khác có thể tiếp tục điều tra

Một hồ sơ có ích khi người tiếp nhận không cần hỏi lại những dữ kiện cơ bản.

Trước khi handoff, bảo đảm:

- Tiêu đề mô tả triệu chứng cụ thể.
- Phạm vi và tác động được xác định.
- Timeline có timezone và nguồn.
- Container ID và image digest được ghi.
- Logs/metrics có link hoặc evidence ID.
- Giả thuyết có dự đoán và tiêu chí bác bỏ.
- Cách tái hiện có các bước rõ ràng.
- Kết quả từng thử nghiệm được ghi.
- Trạng thái hiện tại và câu hỏi còn mở được nêu.
- Có owner và bước tiếp theo.

Ví dụ handoff:

~~~text
Đã xác nhận:
- API container thoát với exit 1.
- Logs ghi database connection timeout.
- Database health chuyển healthy sau API khoảng 16 giây.

Giả thuyết ưu tiên:
- API không retry khi dependency chưa ready.

Đã tái hiện:
- 3/3 lần khi database startup delay 20 giây.
- 0/3 lần khi database ready trước API.

Chưa thử:
- Retry/backoff trong ứng dụng.
- Database restart sau khi API đã healthy.

Bước tiếp theo:
- Kiểm tra retry behavior trong staging, giữ nguyên image digest.
Owner: platform-on-call
~~~

Handoff phải nêu rõ kết luận hiện tại là tạm thời hay đã xác nhận.

## 22. Bài thực hành: lập hồ sơ sự cố container

Bài lab mô phỏng container thoát do command sai, sau đó ghi lại bằng chứng, giả thuyết và cách tái hiện trước khi sửa.

### 22.1. Tạo baseline có lỗi

~~~bash
docker run --name incident-lab alpine:3.20 bash -c 'echo service started'
~~~

Alpine có thể không có bash mặc định. Container có khả năng thoát với lỗi command not found.

Giữ lại container để điều tra; không dùng --rm.

### 22.2. Thu thập bằng chứng

~~~bash
docker ps -a --no-trunc --filter name=incident-lab
docker inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Error={{.State.Error}} Image={{.Image}}' incident-lab
docker logs --timestamps incident-lab
docker image inspect alpine:3.20
~~~

Ghi thời điểm, image ID/digest nếu truy xuất được, command đã chạy, exit code và thông báo stderr. Ghi nhận rằng tag alpine:3.20 có thể thay đổi theo thời gian; với lab có thể pull một lần và lưu image ID đang dùng.

### 22.3. Viết giả thuyết

~~~text
H1:
Container thoát vì command bash không tồn tại trong image.

Bằng chứng:
- Logs báo executable bash không tìm thấy.
- Image là Alpine base chưa cài bash.

Dự đoán:
- /bin/sh có mặt và chạy được.
- Thay command thành /bin/sh sẽ cho kết quả thành công.

Phép thử:
- Giữ nguyên image và phần còn lại, chỉ thay executable bash bằng /bin/sh.
~~~

### 22.4. Tái hiện với một thay đổi

~~~bash
docker run --name incident-lab-fixed alpine:3.20 /bin/sh -c 'echo service started'
~~~

Container mới kết thúc với exit code 0 vì command echo hoàn tất. Với bài lab này, đây là kết quả mong đợi của command kiểm tra. Nếu mục tiêu là service chạy nền, cần dùng một tiến trình server foreground phù hợp.

### 22.5. So sánh và ghi kết luận

Ghi lại:

- Baseline thất bại với command bash.
- Bằng chứng từ logs và inspect.
- Thử nghiệm chỉ thay executable.
- Kết quả với /bin/sh.
- Giới hạn: lab chỉ xác nhận command shell; chưa kiểm tra startup của ứng dụng thực.

### 22.6. Dọn lab

~~~bash
docker rm incident-lab incident-lab-fixed
~~~

Chỉ xóa đúng hai container lab đã tạo. Không xóa container hoặc volume khác trên host.

## 23. Những sai lầm thường gặp khi điều tra

**Sửa trước rồi mới đọc logs.** Trạng thái gốc có thể mất hoặc bị thay thế. Thu thập tối thiểu inspect, logs, image identity và timeline trước khi thay đổi nếu tình huống cho phép.

**Gọi suy đoán là root cause.** Một metric tương quan chưa chứng minh quan hệ nhân quả. Viết giả thuyết và dự đoán cần kiểm tra.

**Chỉ ghi tên image tag.** Tag có thể được cập nhật. Ghi image ID/digest và platform.

**Chỉ ghi “container restart”.** Ghi container ID, exit code, OOMKilled, restart count và timestamps.

**Không ghi cấu hình hiệu lực.** Dockerfile có thể bị override bởi Compose hoặc runtime. Lưu Path/Args, user, mounts, limits và cấu hình liên quan.

**Thay nhiều biến cùng lúc.** Kết quả không thể quy về một nguyên nhân. Thiết kế thử nghiệm từng biến và ghi rõ ngoại lệ.

**Tái hiện bằng môi trường khác biệt quá nhiều.** Một thử nghiệm không giữ image, resource limit hoặc dependency quan trọng có thể không đại diện cho production. Ghi rõ sai khác.

**Dùng dữ liệu production không kiểm soát.** Có thể lộ thông tin hoặc làm hỏng dữ liệu. Dùng dataset tổng hợp/đã khử định danh và môi trường cô lập.

**Chỉ lưu kết quả thành công.** Các lần thất bại và tần suất tái hiện cũng là bằng chứng. Ghi toàn bộ lần thử.

**Không ghi tiêu chí bác bỏ.** Giả thuyết trở thành nhận định khó kiểm chứng. Nêu rõ kết quả nào sẽ làm giả thuyết yếu đi hoặc bị bác bỏ.

**Không lưu trạng thái trước thay đổi.** Không thể rollback hoặc so sánh. Lưu baseline và revision trước khi sửa.

**Chia sẻ nguyên output có secret.** Rà soát và redaction trước khi gửi ticket hoặc handoff.

## 24. Checklist trước khi thay cấu hình

- [ ] Đã xác định phạm vi, tác động và thời điểm sự cố.
- [ ] Đã ghi container ID, image ID/digest, platform và host/node.
- [ ] Đã lưu State, ExitCode, OOMKilled, RestartCount và timestamps.
- [ ] Đã thu thập logs và Docker events trong khoảng thời gian liên quan.
- [ ] Đã lưu command, Path, Args, Entrypoint, Cmd và WorkingDir.
- [ ] Đã ghi user UID/GID, resource limits, network và mounts.
- [ ] Đã lưu config revision và deployment timeline.
- [ ] Đã tách observation khỏi interpretation.
- [ ] Mỗi giả thuyết có bằng chứng ủng hộ và phản bác.
- [ ] Mỗi giả thuyết có dự đoán và tiêu chí bác bỏ.
- [ ] Đã xác định cách tái hiện an toàn và dữ liệu đầu vào.
- [ ] Đã lưu baseline để so sánh.
- [ ] Đã xác định biến duy nhất cần thay trong thử nghiệm.
- [ ] Đã định nghĩa tiêu chí thành công và số lần lặp.
- [ ] Đã có phương án rollback và người chịu trách nhiệm.
- [ ] Đã che secret và dữ liệu nhạy cảm trong evidence.
- [ ] Đã ghi những thông tin chưa thể thu thập và lý do.
- [ ] Đã chuẩn bị timeline và handoff để người khác tiếp tục.

## 25. Kết luận

Ghi lại giả thuyết, bằng chứng và cách tái hiện trước khi thay cấu hình giúp quá trình troubleshooting có thể kiểm chứng và có thể bàn giao. Bắt đầu bằng việc xác định đúng workload, container ID, image digest, trạng thái, logs, events, metrics và cấu hình hiệu lực. Tách sự kiện quan sát được khỏi suy luận, viết giả thuyết có dự đoán và tiêu chí bác bỏ, rồi tạo baseline đủ gần với điều kiện xảy ra lỗi.

Trong môi trường tái hiện, thay một biến có chủ đích, lặp lại phép thử và ghi kết quả cả khi thành công lẫn thất bại. Trước thay đổi production, xác định phạm vi, tiêu chí thành công và rollback; bảo vệ secret và dữ liệu; giữ lại dấu vết trước khi restart, recreate hoặc sửa volume. Hồ sơ tốt giúp nhóm hiểu vì sao một thay đổi được thực hiện, bằng chứng nào hỗ trợ quyết định và cách xác nhận sự cố đã được khắc phục.
