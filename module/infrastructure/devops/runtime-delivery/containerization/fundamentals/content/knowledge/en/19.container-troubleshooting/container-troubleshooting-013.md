# Restart loop, OOM và tiến trình bị kill khi thiếu tài nguyên

Trong chương **Chẩn đoán các lỗi container thường gặp**, restart loop và tình trạng tiến trình bị kill thường xuất hiện khi ứng dụng khởi động thất bại, vượt giới hạn tài nguyên hoặc bị kernel kết thúc. Một container có thể liên tục thoát rồi được Docker khởi động lại; một tiến trình có thể bị OOM killer kết thúc; hoặc ứng dụng có thể không tạo được worker vì cạn PID, file descriptor hay bộ nhớ. Các hiện tượng này nhìn bề ngoài khá giống nhau nhưng nguyên nhân và cách xử lý khác nhau.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào cách đọc vòng đời container, phân biệt restart loop với healthcheck failure, nhận biết OOM ở cấp cgroup hoặc host, điều tra exit code và signal, kiểm tra giới hạn tài nguyên, rồi khắc phục mà vẫn bảo toàn dữ liệu.

Sau bài học, người học có thể:

- Nhận biết restart loop qua trạng thái, restart count, log và Docker events.
- Phân biệt restart policy với healthcheck và cơ chế orchestration.
- Giải thích SIGTERM, SIGKILL và ý nghĩa giới hạn của exit code 137.
- Xác định OOMKilled và kiểm tra bằng chứng từ cgroup, Docker events và kernel log.
- Phân biệt OOM trong memory cgroup với OOM ở cấp host.
- Điều tra memory, CPU, PIDs, file descriptor và các giới hạn tiến trình.
- Khắc phục nguyên nhân gốc thay vì chỉ tăng giới hạn hoặc tắt restart policy.
- Thực hiện rollback, điều chỉnh resource và xác minh container phục hồi an toàn.

## 1. Nhận diện ba hiện tượng thường bị nhầm lẫn

Ba khái niệm cần tách riêng:

| Hiện tượng | Điều quan sát được | Câu hỏi cần trả lời |
|---|---|---|
| Restart loop | Container liên tục thoát rồi khởi động lại | Vì sao tiến trình chính kết thúc? |
| OOM kill | Kernel kết thúc một hoặc nhiều tiến trình vì thiếu memory trong phạm vi liên quan | Bộ nhớ nào cạn: container hay host? |
| Healthcheck failure | Health status chuyển sang unhealthy | Kiểm tra sức khỏe thất bại vì ứng dụng hay dependency? |

Một container có thể unhealthy nhưng vẫn đang chạy. Một container có thể restart vì ứng dụng tự thoát mà không hề bị OOM. Một OOM kill có thể làm tiến trình chính kết thúc và kích hoạt restart policy, nhưng không phải mọi restart đều là OOM.

~~~mermaid
flowchart TD
    START["Container đang chạy"] --> OBSERVE{"Quan sát được gì?"}
    OBSERVE -->|"State unhealthy"| HEALTH["Kiểm tra healthcheck và ứng dụng"]
    OBSERVE -->|"Process exited"| EXIT["Đọc exit code, thời điểm và signal"]
    EXIT --> OOM{"OOMKilled hoặc có OOM evidence?"}
    OOM -->|Có| MEMORY["Điều tra memory cgroup và host"]
    OOM -->|Không| APP["Điều tra lỗi ứng dụng, cấu hình và dependency"]
    MEMORY --> RESTART["Restart policy có thể khởi chạy lại container"]
    APP --> RESTART
    HEALTH -->|"Process vẫn chạy"| RUNNING["Container có thể tiếp tục ở trạng thái unhealthy"]
    HEALTH -->|"Process kết thúc"| EXIT
~~~

## 2. Restart loop là gì?

Restart loop xảy ra khi tiến trình chính của container kết thúc lặp lại và Docker hoặc một hệ thống điều phối tiếp tục khởi động lại container theo chính sách đã cấu hình.

Các dấu hiệu thường gặp:

- Container có trạng thái Restarting hoặc liên tục chuyển giữa Exited và Running.
- Restart count tăng theo thời gian.
- Log lặp lại cùng lỗi khởi động.
- Thời gian sống của mỗi container ngắn.
- Service không ổn định dù image và cấu hình có vẻ không thay đổi.
- Các dependency nhận kết nối rồi mất kết nối theo chu kỳ.

Một số nguyên nhân phổ biến:

- Lệnh khởi động sai hoặc executable không tồn tại.
- Ứng dụng không đọc được file cấu hình hoặc secret.
- Thiếu biến môi trường bắt buộc.
- Database hoặc dependency chưa sẵn sàng.
- Ứng dụng bind vào port đã được sử dụng hoặc không có quyền.
- Process nhận signal rồi thoát.
- Memory limit quá thấp khiến tiến trình bị OOM kill.
- Ứng dụng tạo quá nhiều process/thread hoặc mở quá nhiều file.
- Lỗi trong entrypoint, shell script hoặc cách truyền signal tới PID 1.

Restart loop là triệu chứng vòng đời. Muốn sửa đúng phải xác định tiến trình nào kết thúc và lý do.

## 3. Đọc trạng thái và lịch sử container

Liệt kê cả container đang chạy và đã dừng:

~~~bash
docker ps -a
~~~

Với Compose:

~~~bash
docker compose ps --all
~~~

Lấy các trường vòng đời:

~~~bash
docker inspect --format 'state={{.State.Status}} exit={{.State.ExitCode}} error={{.State.Error}} started={{.State.StartedAt}} finished={{.State.FinishedAt}} restarts={{.RestartCount}} oom={{.State.OOMKilled}}' CONTAINER
~~~

Các trường cần chú ý:

- State.Status: trạng thái hiện tại như running, exited, restarting hoặc created.
- State.ExitCode: mã thoát của tiến trình container gần nhất.
- State.Error: lỗi runtime nếu có.
- State.StartedAt và State.FinishedAt: thời điểm bắt đầu và kết thúc.
- RestartCount: số lần Docker ghi nhận container được restart.
- State.OOMKilled: cờ cho biết container có bị OOM kill theo thông tin Docker lưu lại hay không.

RestartCount có thể được reset khi container bị xóa và tạo lại. Vì vậy, khi điều tra một đợt deploy, cần ghi lại container ID và thời điểm, không chỉ dựa vào tên service.

### Theo dõi thay đổi trạng thái

~~~bash
docker events --since 30m \
  --filter type=container \
  --filter container=CONTAINER \
  --format '{{.Time}} {{.Action}}'
~~~

Events có thể cho thấy chuỗi create, start, die, restart, kill, oom hoặc health_status. Event history không phải kho audit lâu dài; nếu cần lịch sử dài hơn, đối chiếu log tập trung và hệ thống giám sát.

## 4. Đọc exit code đúng cách

Exit code là manh mối, không phải kết luận nguyên nhân.

Trên Linux, khi tiến trình kết thúc do signal, nhiều shell và công cụ biểu diễn mã thoát theo quy ước 128 cộng với số signal:

| Exit code | Cách diễn giải thường gặp | Giới hạn |
|---:|---|---|
| 0 | Tiến trình kết thúc thành công | Container có thể dừng bình thường dù service kỳ vọng chạy lâu dài |
| 1 | Lỗi tổng quát do ứng dụng trả về | Cần đọc log và mã lỗi riêng của ứng dụng |
| 2 | Cách dùng lệnh hoặc tham số không hợp lệ trong nhiều chương trình | Không phải quy ước bắt buộc cho mọi ứng dụng |
| 137 | 128 + SIGKILL (9) theo quy ước phổ biến | Không chứng minh nguyên nhân là OOM |
| 143 | 128 + SIGTERM (15) theo quy ước phổ biến | Có thể là lần dừng có chủ đích hoặc signal từ hệ thống khác |
| 139 | 128 + SIGSEGV (11) theo quy ước phổ biến | Cần core dump hoặc stack trace để xác định lỗi |

### Vì sao exit code 137 không đồng nghĩa OOM?

137 thường cho biết tiến trình bị SIGKILL. OOM killer có thể gửi SIGKILL, nhưng SIGKILL cũng có thể đến từ:

- Người vận hành dùng docker kill.
- Docker gửi SIGKILL sau khi hết thời gian chờ SIGTERM khi stop.
- Orchestrator hoặc supervisor kết thúc tiến trình.
- Một tiến trình có quyền gửi signal đã kill process.

Để kết luận OOM, cần đối chiếu State.OOMKilled, cgroup memory events, Docker events, kernel log và thời điểm. Nếu các bằng chứng không thống nhất, ghi nhận nguyên nhân chưa xác định.

## 5. Restart policy của Docker

Restart policy quyết định Docker có thử khởi động lại container sau khi tiến trình kết thúc hay không.

| Policy | Hành vi tổng quát |
|---|---|
| no | Không tự restart |
| on-failure | Restart khi tiến trình kết thúc với mã khác 0 |
| on-failure:N | Restart khi lỗi, giới hạn số lần thử theo N |
| always | Luôn restart sau khi container kết thúc, với ngoại lệ theo trạng thái dừng có chủ đích của Docker |
| unless-stopped | Tự restart, nhưng giữ trạng thái dừng khi người vận hành đã chủ động stop container |

Ví dụ Docker CLI:

~~~bash
docker run -d \
  --name api \
  --restart unless-stopped \
  my-api:1.0
~~~

Ví dụ Docker Compose:

~~~yaml
services:
  api:
    image: my-api:1.0
    restart: unless-stopped

  worker:
    image: my-worker:1.0
    restart: on-failure:5
~~~

Restart policy có thể che khuất lỗi nếu chỉ nhìn thấy container liên tục quay lại trạng thái running. Khi điều tra, cần xem restart count và log của nhiều lần khởi động.

Docker áp dụng khoảng chờ tăng dần giữa các lần restart để tránh lặp quá nhanh. Nếu tiến trình chạy ổn định một khoảng thời gian rồi mới thoát, chu kỳ backoff có thể được đặt lại theo quy tắc của Docker Engine.

### Restart policy không thay thế giám sát

Restart policy chỉ phản ứng với việc tiến trình container kết thúc theo các quy tắc của policy. Trong Docker Engine độc lập, trạng thái unhealthy do healthcheck không tự động khiến Docker restart container.

Healthcheck có thể chuyển container sang unhealthy trong khi process vẫn chạy. Một hệ thống bên ngoài như orchestrator, auto-healing controller hoặc automation riêng có thể quyết định thay thế workload dựa trên health status.

Với Compose, depends_on và condition service_healthy có thể kiểm soát thứ tự khởi động hoặc chờ dependency ở giai đoạn tạo stack; nó không phải cơ chế tự sửa mọi lỗi runtime sau khi service đã chạy.

## 6. Phân biệt healthcheck failure và process exit

Healthcheck chạy một lệnh kiểm tra trong container theo chu kỳ. Kết quả thường được biểu diễn là starting, healthy hoặc unhealthy.

Kiểm tra health status:

~~~bash
docker inspect --format 'health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' CONTAINER
~~~

Xem số lần healthcheck thất bại liên tiếp:

~~~bash
docker inspect --format 'failing_streak={{if .State.Health}}{{.State.Health.FailingStreak}}{{else}}n/a{{end}}' CONTAINER
~~~

Healthcheck có thể thất bại vì:

- Ứng dụng chưa sẵn sàng.
- Endpoint health trả mã lỗi.
- Dependency tạm thời không truy cập được.
- Lệnh healthcheck thiếu trong image hoặc dùng sai đường dẫn.
- Timeout quá ngắn.
- Công cụ cần thiết không có trong image tối giản.
- Process chính vẫn chạy nhưng worker nội bộ bị treo.

Nếu container unhealthy nhưng State.Status vẫn là running, hãy điều tra healthcheck và ứng dụng. Đừng kết luận process đã bị kill.

## 7. OOM là gì?

OOM (Out Of Memory) xảy ra khi hệ thống hoặc một memory cgroup không thể đáp ứng nhu cầu bộ nhớ theo giới hạn và chính sách hiện hành. Kernel có thể chọn một hoặc nhiều tiến trình để kết thúc nhằm giải phóng bộ nhớ.

Trong môi trường container, cần phân biệt:

1. **Cgroup OOM:** workload chạm giới hạn memory của cgroup. Kernel có thể kill tiến trình trong cgroup đó.
2. **Host-level OOM:** toàn host thiếu memory và kernel phải chọn tiến trình để kill. Tiến trình bị chọn có thể thuộc container hoặc dịch vụ host.
3. **Ứng dụng tự xử lý lỗi cấp phát:** chương trình nhận lỗi cấp phát hoặc runtime ném exception rồi tự thoát, không nhất thiết có OOM kill.
4. **Memory pressure không dẫn tới kill:** hệ thống chậm, reclaim hoặc swap nhiều nhưng process chưa bị kết thúc.

Container không có một kernel riêng. Memory isolation và accounting được thực hiện qua cgroups của kernel host. Vì vậy, một container có thể bị OOM kill dù các container khác vẫn hoạt động.

## 8. Memory limit và memory usage

Docker có thể đặt giới hạn memory cho container:

~~~bash
docker run -d \
  --name api \
  --memory 1g \
  --memory-swap 1g \
  my-api:1.0
~~~

Trong ví dụ, memory limit là 1 GiB và tổng memory cộng swap được đặt bằng cùng giá trị theo cách Docker diễn giải tùy cấu hình host; điều này thường có nghĩa container không có phần swap bổ sung ngoài memory limit. Cần kiểm tra hỗ trợ swap và cấu hình kernel trên host.

Xem snapshot:

~~~bash
docker stats --no-stream CONTAINER
~~~

Đọc usage, limit, cache và phần trăm memory. Cách tính hiển thị có thể khác nhau theo nền tảng và phiên bản Docker; không nên so sánh số liệu từ các host khác cấu hình mà không hiểu cách tính.

Nếu container đã dừng, docker stats có thể không còn dữ liệu hữu ích cho thời điểm sự cố. Cần dùng metrics lịch sử, cgroup counters hoặc kernel log.

### Compose resource limit

~~~yaml
services:
  api:
    image: my-api:1.0
    mem_limit: 1g
    cpus: 1.5
    pids_limit: 256
~~~

Các trường Compose và khả năng áp dụng phụ thuộc phiên bản Compose và runtime. Với workload triển khai qua Swarm, resource limits thường được khai báo trong deploy.resources. Tránh khai báo hai nguồn giới hạn mâu thuẫn cho cùng một service.

## 9. Kiểm tra cgroup v2 khi nghi ngờ OOM

Trên hệ thống Linux dùng cgroup v2, các file sau thường hữu ích trong cgroup của container:

| File | Ý nghĩa |
|---|---|
| memory.current | Bộ nhớ hiện tại được tính cho cgroup |
| memory.max | Giới hạn memory của cgroup |
| memory.high | Ngưỡng áp lực/reclaim trước giới hạn cứng, nếu được cấu hình |
| memory.peak | Mức sử dụng đỉnh nếu kernel hỗ trợ |
| memory.events | Bộ đếm sự kiện như high, max, oom và oom_kill |
| memory.stat | Thống kê chi tiết các loại memory |

Ví dụ kiểm tra từ bên trong container nếu cgroup filesystem được mount và có quyền đọc:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

Một output memory.events có thể chứa các bộ đếm:

~~~text
low 0
high 12
max 4
oom 2
oom_kill 1
oom_group_kill 0
~~~

Tên trường và khả năng có mặt phụ thuộc kernel. Bộ đếm tăng cho biết sự kiện đã xảy ra trong vòng đời cgroup; cần so sánh giá trị trước/sau hoặc thời điểm tạo cgroup để liên hệ với sự cố cụ thể.

Đường dẫn /sys/fs/cgroup bên trong container có thể không phản ánh toàn bộ host hierarchy do cgroup namespace và mount. Nếu cần, quản trị viên có thể xác định cgroup path trên host và đọc đúng file tương ứng.

## 10. Kiểm tra cgroup v1

Trên hệ thống cgroup v1, memory controller có tên file khác. Các file thường gặp:

| File | Ý nghĩa |
|---|---|
| memory.usage_in_bytes | Memory usage được accounting |
| memory.limit_in_bytes | Giới hạn memory |
| memory.max_usage_in_bytes | Mức usage cao nhất được ghi nhận |
| memory.failcnt | Số lần chạm giới hạn theo accounting |
| memory.oom_control | Thông tin trạng thái OOM control |
| memory.stat | Thống kê memory chi tiết |

Ví dụ:

~~~bash
cat memory.usage_in_bytes
cat memory.limit_in_bytes
cat memory.failcnt
cat memory.oom_control
~~~

Các file này nằm trong thư mục memory cgroup tương ứng, không nhất thiết ở thư mục hiện tại. memory.failcnt tăng cho biết workload đã chạm ngưỡng accounting; tự nó không chứng minh process đã bị kill.

## 11. Phân biệt cgroup OOM và host OOM

Một container chạm memory limit thường có bằng chứng ở memory controller của cgroup đó. Host-level OOM có thể ảnh hưởng nhiều dịch vụ và để lại thông tin trong kernel log.

| Dấu hiệu | Cgroup OOM | Host-level OOM |
|---|---|---|
| Phạm vi thiếu memory | Một cgroup hoặc nhánh workload | Toàn host |
| memory.events của container | Có thể tăng oom/oom_kill | Có thể không tăng nếu tiến trình bị kill ngoài cgroup limit |
| OOMKilled trong inspect | Có thể là true | Có thể true nếu process container bị kernel kill |
| Kernel log | Có thể nhắc memory cgroup | Có thể ghi global OOM và task được chọn |
| Ảnh hưởng | Thường tập trung trong workload | Có thể ảnh hưởng container khác và dịch vụ host |

Không phải mọi host OOM đều có thể được nhận diện chỉ từ container inspect. Cần có quyền đọc kernel log hoặc metrics của node.

## 12. Đọc kernel log và Docker events

Trên host dùng systemd:

~~~bash
sudo journalctl -k --since "30 minutes ago"
~~~

Hoặc lọc các dòng liên quan OOM:

~~~bash
sudo journalctl -k --since "30 minutes ago" | grep -i -E 'oom|killed process|memory cgroup'
~~~

Trên một số hệ thống có thể dùng:

~~~bash
sudo dmesg -T | grep -i -E 'oom|killed process|memory cgroup'
~~~

Quyền và chính sách kernel có thể hạn chế đọc dmesg. Log kernel có thể chứa tên tiến trình, PID, đường dẫn hoặc thông tin host; chỉ chia sẻ đoạn liên quan sau khi rà soát.

Kiểm tra Docker events:

~~~bash
docker events --since 1h \
  --filter type=container \
  --filter container=CONTAINER
~~~

Nếu event oom được ghi nhận, đối chiếu timestamp với container die, restart và kernel log. Không phải mọi phiên bản hoặc cấu hình runtime đều phát ra cùng loại event.

## 13. OOM score và tiến trình được chọn

Khi host thiếu memory, kernel OOM killer chọn tiến trình dựa trên nhiều yếu tố, trong đó có mức sử dụng memory, khả năng phục hồi và OOM adjustment. Một tiến trình quan trọng vẫn có thể bị chọn nếu không có đủ memory.

Một số thông tin trên host:

~~~bash
cat /proc/<PID>/oom_score
cat /proc/<PID>/oom_score_adj
~~~

- oom_score là điểm kernel tính để hỗ trợ lựa chọn nạn nhân OOM.
- oom_score_adj điều chỉnh mức ưu tiên tương đối; giá trị cao hơn khiến tiến trình dễ bị chọn hơn, giá trị thấp hơn làm giảm khả năng bị chọn.

Không tùy tiện đặt oom_score_adj thành giá trị cực thấp để bảo vệ một service. Điều đó có thể đẩy OOM risk sang tiến trình quan trọng khác trên host. Trong container, quyền điều chỉnh có thể bị giới hạn và tác động phụ thuộc namespace/capability/runtime.

## 14. Nguyên nhân memory tăng bất thường

Memory usage tăng có thể do:

- Memory leak trong ứng dụng.
- Cache không có giới hạn.
- Request hoặc batch quá lớn.
- Tăng số kết nối hoặc worker đồng thời.
- Buffer và queue tích tụ khi downstream chậm.
- Runtime heap hoặc garbage collector cần thêm headroom.
- Native allocation không nằm trong heap được ứng dụng quan sát.
- Memory-mapped file hoặc shared memory.
- Sidecar và process phụ cùng tiêu thụ memory trong container.

Một container có thể bị OOM dù heap metric của runtime còn thấp, vì memory cgroup tính cả các loại memory được accounting theo kernel. Khi điều tra, so sánh metric ứng dụng với cgroup usage và host metrics.

### Đọc xu hướng thay vì một điểm đo

Quan sát:

- Memory tăng đều theo thời gian hay tăng đột ngột?
- Usage có trở về mức nền sau mỗi request/batch không?
- Số request, queue depth, connection count có tăng cùng lúc không?
- OOM xảy ra sau deploy hay khi tải đạt một ngưỡng?
- Có nhiều replica cùng tăng memory hay chỉ một replica?

Nếu usage tăng đều trong thời gian dài và không giảm, nghi ngờ leak hoặc cache không giới hạn. Nếu usage tăng đột ngột theo tải, kiểm tra concurrency, request size và buffering.

## 15. CPU throttling khác với OOM

CPU limit thường làm container bị throttling khi dùng hết quota trong chu kỳ, không trực tiếp kill process.

Các dấu hiệu:

- CPU usage có thể thấp hơn kỳ vọng dù request chậm.
- Cgroup CPU throttling counters tăng.
- Latency tăng khi concurrency cao.
- Process vẫn chạy nhưng hoàn thành công việc chậm.

Với cgroup v2, kiểm tra cpu.stat:

~~~bash
cat /sys/fs/cgroup/cpu.stat
~~~

Các trường như nr_periods, nr_throttled và throttled_usec có thể cho biết mức throttling. Đường dẫn và bộ đếm phụ thuộc cgroup version.

Tăng CPU limit có thể cải thiện latency nếu quota quá thấp, nhưng cần xem capacity của host và các workload khác. Đừng chẩn đoán CPU throttling là OOM chỉ vì container phản hồi chậm hoặc healthcheck timeout.

## 16. Process bị kill hoặc không tạo được process vì PIDs limit

Docker có thể giới hạn số task/process của container bằng pids controller:

~~~bash
docker run -d \
  --name worker \
  --pids-limit 256 \
  my-worker:1.0
~~~

Khi chạm giới hạn, thao tác tạo process hoặc thread mới có thể thất bại. Ứng dụng có thể báo fork failed, resource temporarily unavailable hoặc không tạo được worker.

Với cgroup v2:

~~~bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events
~~~

Các file này cho biết số task hiện tại, giới hạn và bộ đếm sự kiện nếu controller được mount và cho phép đọc.

Phân biệt pids cgroup với RLIMIT_NPROC:

- pids controller giới hạn task trong cgroup.
- RLIMIT_NPROC có ngữ nghĩa theo real UID trên Linux và có thể ảnh hưởng nhiều process cùng UID.

Nếu ứng dụng không tạo được thread, kiểm tra cả hai cơ chế và các giới hạn host liên quan.

## 17. File descriptor limit và lỗi EMFILE

Một tiến trình có thể không mở được socket hoặc file mới khi chạm RLIMIT_NOFILE. Lỗi thường gặp là EMFILE (Too many open files).

Kiểm tra trong container:

~~~bash
cat /proc/1/limits
ls -1 /proc/1/fd | wc -l
~~~

Nếu PID 1 không phải ứng dụng, xác định PID thực tế rồi đọc /proc/<PID>/limits và /proc/<PID>/fd.

Kiểm tra ulimit trong shell:

~~~bash
ulimit -Sn
ulimit -Hn
~~~

Tăng nofile có thể cần thiết với server nhiều kết nối, nhưng nếu ứng dụng rò rỉ descriptor thì tăng giới hạn chỉ trì hoãn lỗi. Cần kiểm tra socket/file không được đóng, connection pool và vòng đời tài nguyên.

## 18. PID 1, signal và thời gian dừng container

Docker gửi signal tới tiến trình chính của container khi stop. Theo cấu hình thông thường, Docker gửi SIGTERM và chờ hết grace period; sau đó có thể gửi SIGKILL nếu tiến trình chưa thoát.

Ví dụ:

~~~bash
docker stop --time 20 CONTAINER
~~~

Container có tối đa 20 giây để xử lý SIGTERM trước khi Docker buộc kết thúc tiến trình.

### Vì sao PID 1 quan trọng?

PID 1 trong container có trách nhiệm nhận signal và quản lý tiến trình con. Nếu image dùng shell form hoặc wrapper không chuyển tiếp signal đúng cách, ứng dụng có thể không nhận SIGTERM và bị SIGKILL khi hết timeout.

Dockerfile nên dùng exec form khi chạy ứng dụng:

~~~dockerfile
ENTRYPOINT ["/app/server"]
~~~

Nếu cần shell script làm entrypoint, script nên dùng exec để thay thế shell bằng ứng dụng sau khi chuẩn bị xong:

~~~sh
#!/bin/sh
set -e
prepare_runtime
exec /app/server
~~~

Ứng dụng cần xử lý SIGTERM, dừng nhận request mới, hoàn tất hoặc hủy công việc đang chạy và đóng tài nguyên trong thời gian cho phép.

Một exit code 137 xuất hiện sau docker stop có thể do ứng dụng không thoát kịp grace period. Đây là tình huống khác với OOM và cần đối chiếu thời điểm stop, signal và State.OOMKilled.

## 19. Các nguyên nhân restart loop không liên quan tài nguyên

Trước khi tăng memory hoặc CPU, kiểm tra:

- Image tag/digest có đúng release dự kiến không?
- Entrypoint và command có hợp lệ không?
- File cấu hình có được mount đúng đường dẫn không?
- UID/GID của ứng dụng có đọc được file không?
- Secret có tồn tại và đúng format không?
- Port có bị chiếm hoặc bind sai interface không?
- Dependency có DNS và network route đúng không?
- Ứng dụng có thoát bình thường sau khi hoàn tất một tác vụ one-shot không?
- Restart policy có phù hợp với loại workload không?

Một migration job hoặc batch job có thể kết thúc với exit code 0 một cách đúng đắn. Nếu cấu hình restart always cho một tác vụ vốn chạy một lần, container có thể lặp lại công việc ngoài ý muốn.

## 20. Quy trình chẩn đoán restart loop và OOM

Thực hiện theo trình tự:

1. **Ghi nhận bối cảnh:** service, container ID, image digest, thời điểm, release và triệu chứng.
2. **Xác định trạng thái:** running, exited, restarting hay unhealthy.
3. **Đọc lịch sử:** exit code, State.OOMKilled, start/finish time và restart count.
4. **Lấy log có giới hạn:** xem lần khởi động cuối và các lần trước, giữ timestamp.
5. **Đọc events:** tìm die, kill, oom, restart và health_status.
6. **Kiểm tra memory:** docker stats, memory limit, memory.events hoặc memory.failcnt.
7. **Kiểm tra kernel:** journalctl/dmesg nếu có quyền và nghi ngờ host OOM.
8. **Kiểm tra các resource khác:** CPU throttling, pids, nofile, disk và network theo triệu chứng.
9. **Kiểm tra thay đổi:** image, cấu hình, secret, dependency và resource limit.
10. **Đưa ra giả thuyết:** nêu bằng chứng ủng hộ và bằng chứng còn thiếu.
11. **Thử một thay đổi có kiểm soát:** rollback, tăng headroom hoặc sửa cấu hình nguyên nhân.
12. **Xác minh phục hồi:** restart count ổn định, health tốt, log sạch và resource có headroom.

Không thay đổi nhiều giới hạn cùng lúc vì sẽ khó biết yếu tố nào đã giải quyết sự cố.

## 21. Xử lý tạm thời và khắc phục lâu dài

### Nếu memory limit quá thấp

- Xác định mức memory đỉnh dưới tải đại diện.
- So sánh với memory limit và host capacity.
- Tăng limit có kiểm soát nếu host còn khả năng.
- Điều chỉnh concurrency, batch size hoặc cache.
- Theo dõi memory sau thay đổi.

### Nếu có memory leak

- Xác định loại memory tăng: heap, native, cache, mmap hoặc buffer.
- Thu profile hoặc heap dump trong môi trường được bảo vệ.
- Tìm object hoặc allocation không được giải phóng.
- Sửa ứng dụng và thêm metric/regression test phù hợp.
- Không chỉ tăng limit để che leak.

### Nếu host-level OOM

- Xác định các process/container bị ảnh hưởng.
- Kiểm tra tổng memory demand của node.
- Khôi phục workload quan trọng theo thứ tự ưu tiên.
- Giảm tải hoặc chuyển workload sang node còn capacity.
- Điều chỉnh scheduling, reservation và capacity planning.
- Theo dõi host memory pressure và OOM events.

### Nếu PIDs hoặc nofile cạn

- Đếm task hoặc file descriptor theo PID/cgroup.
- Tìm vòng lặp tạo process/thread hoặc rò rỉ descriptor.
- Điều chỉnh concurrency và pool.
- Tăng giới hạn nếu workload hợp lệ cần thêm tài nguyên và host đủ capacity.
- Theo dõi số task/FD theo thời gian.

### Nếu PID 1 không xử lý signal đúng

- Sửa ENTRYPOINT/CMD để signal đến ứng dụng.
- Bổ sung graceful shutdown.
- Đặt stop timeout phù hợp với thời gian hoàn tất công việc.
- Kiểm thử docker stop và rolling replacement.

## 22. Cấu hình Compose cho service có giới hạn tài nguyên

Ví dụ service API có memory, CPU và PIDs limit cùng restart policy:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.4.2
    restart: unless-stopped
    mem_limit: 1g
    cpus: 1.5
    pids_limit: 256
    stop_grace_period: 20s
~~~

Giải thích:

- mem_limit đặt giới hạn memory cho container.
- cpus đặt quota CPU theo cấu hình Compose/runtime.
- pids_limit giới hạn task/process theo cgroup.
- stop_grace_period cho ứng dụng thời gian xử lý SIGTERM trước khi runtime gửi SIGKILL.
- restart xác định hành vi sau khi tiến trình kết thúc.

Các giới hạn cần được chọn theo số liệu tải và capacity host. Cấu hình này không thay thế việc quan sát usage, OOM event và restart count.

## 23. Tránh tạo restart storm

Khi nhiều container cùng restart, hệ thống có thể tạo ra restart storm:

- Dependency bị quá tải do client reconnect liên tục.
- Database nhận nhiều kết nối mới cùng lúc.
- Log tăng nhanh và chiếm dung lượng.
- CPU bị tiêu thụ bởi vòng lặp khởi động.
- Healthcheck và alert liên tục phát cảnh báo.

Biện pháp giảm tác động:

- Dùng restart policy phù hợp và giới hạn retry khi workload cho phép.
- Dùng exponential backoff và jitter trong ứng dụng khi retry dependency.
- Tránh retry tức thì không giới hạn.
- Có readiness/startup check phù hợp.
- Giới hạn concurrency trong lúc khởi động.
- Không restart toàn bộ replica cùng lúc nếu có thể rollout theo đợt.
- Theo dõi restart rate, không chỉ trạng thái running.

Restart policy của Docker có backoff riêng, nhưng ứng dụng cũng cần kiểm soát retry kết nối tới dependency. Hai lớp retry không nên tạo thành vòng lặp đồng bộ gây quá tải.

## 24. Bảo toàn dữ liệu khi điều tra và khôi phục

Khi container restart loop, tránh xóa container, volume hoặc image trước khi thu thập bằng chứng cần thiết.

Trình tự an toàn:

1. Ghi container ID, state, exit code, restart count và timestamps.
2. Lưu log liên quan trong time window phù hợp.
3. Ghi image digest và cấu hình resource được chọn.
4. Thu events và OOM evidence nếu có.
5. Xác định dữ liệu ứng dụng nằm trong named volume, bind mount hay writable layer.
6. Sao lưu dữ liệu cần bảo toàn trước thao tác thay thế hoặc migration.
7. Thực hiện rollback hoặc recreate theo quy trình.
8. Kiểm tra dữ liệu sau khi service phục hồi.

Không dùng docker compose down -v hoặc xóa volume như một bước chẩn đoán thông thường. Các thao tác đó có thể xóa dữ liệu database hoặc state cần thiết để điều tra.

Nếu cần giữ container đã thoát để điều tra, không xóa nó trước khi lấy log, inspect metadata và dữ liệu liên quan. Cần lưu ý writable layer của container có thể mất khi container bị xóa.

## 25. Ví dụ thực hành: container API liên tục restart

Giả sử API service bắt đầu restart sau khi tăng lưu lượng. Người vận hành quan sát thấy một số request trả 503 và container có exit code 137.

### Bước 1: Xác định container và trạng thái

~~~bash
docker compose ps --all api
docker compose ps -q api
~~~

Ghi lại container ID và image reference.

### Bước 2: Kiểm tra vòng đời

~~~bash
docker inspect --format 'state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' CONTAINER
~~~

Nếu OOMKilled là true, đây là bằng chứng mạnh cho OOM kill của container. Nếu false, không kết luận OOM chỉ từ 137; tiếp tục đối chiếu signal và kernel evidence.

### Bước 3: Thu log và events

~~~bash
docker logs --since 30m --tail 300 --timestamps CONTAINER
docker events --since 30m --filter container=CONTAINER
~~~

Tìm log cuối trước khi process kết thúc và event gần cùng timestamp.

### Bước 4: Kiểm tra memory và cgroup

~~~bash
docker stats --no-stream CONTAINER
docker inspect --format 'oom={{.State.OOMKilled}}' CONTAINER
~~~

Nếu container còn chạy, kiểm tra memory.current, memory.max và memory.events trong cgroup v2. Nếu đã dừng, dùng cgroup path trên host hoặc metrics lịch sử.

### Bước 5: Đối chiếu kernel log

~~~bash
sudo journalctl -k --since "30 minutes ago" | grep -i -E 'oom|killed process|memory cgroup'
~~~

Xác định log nhắc tới memory cgroup của container hay global OOM. Không chia sẻ toàn bộ kernel log nếu chỉ một số dòng liên quan.

### Bước 6: Kiểm tra giả thuyết

Nếu memory usage tăng sát limit và memory.events có oom_kill tăng, giả thuyết cgroup OOM được củng cố. Nếu kernel log ghi global OOM và nhiều dịch vụ khác bị ảnh hưởng, điều tra capacity toàn host.

Nếu không có OOM evidence, kiểm tra SIGKILL từ thao tác stop, stop timeout, supervisor hoặc process khác.

### Bước 7: Khắc phục và xác minh

Thử rollback image hoặc điều chỉnh memory/concurrency theo giả thuyết đã có bằng chứng. Sau thay đổi, theo dõi:

- Restart count có ngừng tăng không?
- Container có giữ trạng thái running không?
- Healthcheck có healthy không?
- Memory usage có headroom không?
- Latency và error rate có trở về bình thường không?
- Các dependency có bị reconnect storm không?

Không coi việc container chạy lại được một lần là đã khắc phục. Cần quan sát qua khoảng tải đại diện.

## 26. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Container có restart count tăng nhưng State.OOMKilled là false. Cần kiểm tra những bằng chứng nào?
2. Vì sao exit code 137 không đủ để kết luận OOM?
3. Container chuyển unhealthy nhưng vẫn running. Điều này khác restart loop như thế nào?
4. Phân biệt OOM của memory cgroup với global OOM trên host.
5. memory.events có oom_kill tăng. Cần đối chiếu những thông tin nào để xác định đúng container và thời điểm?
6. Vì sao docker stats sau khi container đã dừng có thể không giải thích được peak memory trước đó?
7. Ứng dụng không tạo được worker và báo resource temporarily unavailable. Cần kiểm tra pids limit và RLIMIT_NPROC ra sao?
8. Ứng dụng báo EMFILE. Vì sao chỉ tăng nofile có thể không giải quyết được nguyên nhân?
9. Docker stop kết thúc bằng 137. Làm thế nào xác định ứng dụng không xử lý SIGTERM kịp?
10. Vì sao CPU throttling thường gây chậm thay vì trực tiếp kill process?
11. Một Compose service dùng restart: always nhưng thực tế là batch job chạy một lần. Điều gì có thể xảy ra?
12. Khi khắc phục restart loop, vì sao cần giữ lại container metadata và volume trước khi recreate?

## 27. Ghi nhớ

- Restart loop là triệu chứng tiến trình kết thúc lặp lại; phải tìm nguyên nhân của lần thoát.
- Restart policy quyết định hành vi restart sau khi process kết thúc; healthcheck unhealthy không tự động restart container Docker độc lập.
- Exit code 137 thường biểu diễn SIGKILL, nhưng không chứng minh nguyên nhân là OOM.
- Dùng State.OOMKilled, cgroup memory events, Docker events và kernel log để xác minh OOM.
- Phân biệt OOM trong memory cgroup với global OOM của host.
- Dùng docker stats và metrics lịch sử để đánh giá memory, CPU và PIDs; một snapshot không đủ để kết luận.
- PIDs limit, RLIMIT_NPROC và RLIMIT_NOFILE có phạm vi khác nhau và có thể khiến ứng dụng không tạo được process hoặc mở file.
- CPU throttling thường gây giảm hiệu năng; OOM kill và SIGKILL mới trực tiếp kết thúc tiến trình.
- PID 1 cần nhận signal đúng cách; dùng exec form hoặc exec trong entrypoint và cấu hình graceful shutdown.
- Thu thập bằng chứng trước khi recreate hoặc xóa container; bảo toàn volume và dữ liệu ứng dụng.
- Khắc phục theo giả thuyết có bằng chứng, thay đổi từng yếu tố và xác minh qua tải đại diện.
