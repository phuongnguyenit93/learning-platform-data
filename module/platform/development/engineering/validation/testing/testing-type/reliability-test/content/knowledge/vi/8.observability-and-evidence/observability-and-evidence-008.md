# Thu thập thread dump, heap dump hoặc log hạ tầng khi cần

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chọn đúng loại bằng chứng theo triệu chứng và giả thuyết sự cố.
- Thu thập thread dump để điều tra request bị treo, deadlock hoặc tranh chấp luồng.
- Thu thập heap dump khi cần tìm đối tượng giữ bộ nhớ hoặc điều tra nguy cơ cạn heap.
- Lấy log và sự kiện hạ tầng để xác định restart, OOM kill, eviction, lỗi node hoặc giới hạn tài nguyên.
- Đồng bộ thời gian, định danh phiên bản và mã tương quan để ghép bằng chứng từ nhiều nguồn.
- Bảo vệ dữ liệu nhạy cảm, giới hạn tác động khi thu thập và lưu bằng chứng đủ để tái hiện kết luận.

## 1. Vì sao cần chọn đúng bằng chứng

Trong kiểm thử độ tin cậy, metric thường cho biết **điều gì đang xấu đi**: độ trễ tăng, tỷ lệ lỗi tăng, bộ nhớ tiến gần giới hạn hoặc số lần restart bất thường. Log và trace giúp tìm request, phụ thuộc hoặc thành phần liên quan. Khi những dữ liệu đó chưa giải thích được nguyên nhân, có thể cần thu thập thêm trạng thái bên trong tiến trình hoặc bằng chứng từ hạ tầng.

Ba loại bằng chứng trong bài học phục vụ các câu hỏi khác nhau:

- **Thread dump** ghi lại các luồng của tiến trình tại một thời điểm, gồm trạng thái, stack trace và thông tin khóa tùy runtime. Nó hữu ích khi request bị treo, luồng chờ lâu, nghi deadlock hoặc pool luồng cạn.
- **Heap dump** ghi lại ảnh chụp các đối tượng trên heap tại thời điểm thu thập. Nó hữu ích khi bộ nhớ heap tăng bất thường, nghi rò rỉ đối tượng hoặc cần tìm thành phần giữ tham chiếu khiến đối tượng không được thu hồi.
- **Log và sự kiện hạ tầng** ghi lại hoạt động của container, pod, node, hệ điều hành, bộ lập lịch và nền tảng triển khai. Chúng hữu ích khi tiến trình bị restart, bị kill, bị eviction, thiếu tài nguyên hoặc mất kết nối ở lớp hạ tầng.

Không loại bằng chứng nào tự nó chứng minh toàn bộ nguyên nhân. Một thread dump cho thấy luồng đang chờ ở đâu nhưng chưa chắc giải thích vì sao phụ thuộc không phản hồi. Một heap dump cho thấy quan hệ tham chiếu nhưng cần đối chiếu với tốc độ tăng bộ nhớ và thời điểm phát sinh. Một sự kiện `OOMKilled` cho biết container bị kết thúc do vượt giới hạn bộ nhớ, nhưng chưa chỉ ra đối tượng hoặc thành phần đã tiêu thụ bộ nhớ.

Vì vậy, hãy bắt đầu từ triệu chứng, giả thuyết và mốc thời gian. Thu thập dữ liệu ít gây tác động trước, sau đó mới chọn artifact có chi phí cao hơn nếu cần.

## 2. Chọn loại bằng chứng theo triệu chứng

| Triệu chứng | Bằng chứng nên lấy trước | Khi nào cần lấy thêm |
| --- | --- | --- |
| Request chậm hoặc treo, số request đang xử lý tăng | Metric độ trễ, log theo request, trace và một số thread dump cách nhau vài giây | Heap dump nếu có thêm dấu hiệu bộ nhớ tăng; log phụ thuộc nếu stack cho thấy chờ I/O hoặc RPC. |
| CPU cao kéo dài | Metric CPU theo tiến trình/container, trace và nhiều thread dump | Phân tích CPU profile nếu cần phân biệt vòng lặp tính toán với tranh chấp hoặc hoạt động nền. Thread dump đơn lẻ chỉ là ảnh chụp. |
| Nghi deadlock hoặc khóa bị giữ lâu | Nhiều thread dump, gồm thông tin khóa và luồng sở hữu khóa | Log giao dịch và trace để nối luồng bị chặn với request hoặc tác vụ nghiệp vụ. |
| Heap tăng liên tục hoặc gần ngưỡng | Metric heap, GC log và lịch sử tải | Heap dump khi tiến trình còn đủ ổn định, dung lượng đĩa và cửa sổ thu thập cho phép. |
| Container restart hoặc thoát đột ngột | Trạng thái container, pod events, log lần chạy trước, exit code và sự kiện node | Heap dump chỉ khi tiến trình còn sống hoặc đã cấu hình tự động tạo dump trước đó. |
| Pod bị eviction, node thiếu tài nguyên hoặc CPU bị throttle | Event của pod/node, metric tài nguyên, log runtime và kernel | Thread dump nếu tiến trình vẫn sống và triệu chứng thể hiện qua luồng chờ; heap dump nếu có dấu hiệu áp lực heap riêng biệt. |
| Lỗi mạng hoặc phụ thuộc chập chờn | Log ứng dụng và hạ tầng, trace phân tán, metric kết nối và event mạng | Thread dump nếu request tích tụ do các luồng bị giữ trong thao tác mạng hoặc pool cạn. |

Một quy tắc thực tế: thread dump giúp trả lời “các luồng đang làm gì?”, heap dump giúp trả lời “đối tượng nào đang chiếm và giữ heap?”, còn log hạ tầng giúp trả lời “nền tảng đã làm gì với tiến trình và tài nguyên?”.

## 3. Thu thập thread dump

### 3.1 Khi nào cần thread dump

Thu thập thread dump khi có bằng chứng về request bị treo, thread pool cạn, độ trễ tăng bất thường, lock contention hoặc nghi deadlock. Với dịch vụ Java, một thread dump thường hiển thị tên luồng, trạng thái như `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`, stack trace và một phần thông tin khóa.

Không nên kết luận chỉ từ tên trạng thái:

- `RUNNABLE` không luôn có nghĩa là luồng đang tiêu thụ CPU; cần đối chiếu CPU và stack trace.
- `BLOCKED` thường liên quan đến chờ lấy monitor lock. Hãy xem luồng nào đang giữ khóa và các luồng khác có cùng chờ một khóa hay không.
- `WAITING` hoặc `TIMED_WAITING` có thể là hành vi bình thường của worker đang chờ hàng đợi, timer hoặc điều kiện đồng bộ. Chỉ đáng ngờ khi số lượng, thời gian chờ hoặc stack không phù hợp với tải.

### 3.2 Lấy nhiều mẫu để thấy diễn biến

Một dump chỉ thể hiện một thời điểm. Khi điều tra request bị treo hoặc CPU cao, hãy lấy một nhóm nhỏ các mẫu cách nhau vài giây trong cùng khoảng sự cố. So sánh stack trace giữa các mẫu để nhận ra luồng đứng yên, cùng chờ một khóa, liên tục chạy một đoạn mã hoặc chuyển trạng thái.

Với JVM HotSpot, có thể dùng `jcmd`:

```bash
# Xác định PID của JVM trong môi trường đang điều tra
jcmd -l

# Ghi thread dump kèm thông tin khóa vào tệp
jcmd <PID> Thread.print -l > /secure/diagnostics/thread-01.txt

# Lấy thêm mẫu sau một khoảng ngắn để so sánh
jcmd <PID> Thread.print -l > /secure/diagnostics/thread-02.txt
```

Nếu môi trường không có `jcmd`, có thể dùng `jstack -l <PID>` nếu công cụ tương thích JDK có sẵn. Trên Linux, tín hiệu `SIGQUIT` (thường gửi bằng `kill -3 <PID>`) có thể yêu cầu HotSpot ghi thread dump ra luồng đầu ra của tiến trình. Cần biết log runtime đang thu stdout/stderr ở đâu trước khi dùng cách này.

Lưu ý khi chạy trong container:

- Xác định đúng PID trong PID namespace của container; PID trên host có thể khác PID nhìn thấy bên trong container.
- Công cụ attach thường cần quyền người dùng phù hợp với tiến trình và cơ chế attach phải được bật.
- Một số image runtime tối giản không cài JDK tools. Chuẩn bị công cụ chẩn đoán tương thích trong quy trình vận hành thay vì tùy tiện cài thêm vào container đang gặp sự cố.
- Ghi lại thời điểm mỗi mẫu được lấy. Không đặt khoảng lấy mẫu quá dày nếu thao tác tạo thêm tải đáng kể.

### 3.3 Đọc và đối chiếu thread dump

Khi phân tích, hãy tìm các dấu hiệu sau:

1. Nhiều luồng request cùng dừng ở một lời gọi phụ thuộc hoặc một đoạn mã giống nhau.
2. Nhiều luồng ở trạng thái `BLOCKED` trên cùng một monitor; xác định luồng giữ khóa và stack trace của nó.
3. Pool worker đã hết luồng khả dụng trong khi hàng đợi request tiếp tục tăng.
4. Cùng một luồng giữ nguyên stack qua nhiều mẫu trong lúc metric cho thấy request vẫn bị treo.
5. Runtime báo phát hiện deadlock; dùng thông tin khóa và luồng liên quan để xác định chu trình chờ.

Đối chiếu thread dump với trace, log và metric cùng thời điểm. Nếu stack dừng ở lời gọi HTTP, cần xem timeout, số kết nối đang dùng, lỗi mạng và trạng thái dịch vụ đích. Nếu nhiều luồng chờ khóa nội bộ, hãy kiểm tra vùng code giữ khóa quá lâu, thứ tự lấy khóa và tác vụ đang giữ khóa.

## 4. Thu thập heap dump

### 4.1 Khi nào cần heap dump

Heap dump phù hợp khi metric cho thấy heap tăng liên tục qua nhiều chu kỳ GC, ứng dụng thường xuyên gặp `OutOfMemoryError`, số lượng đối tượng hoặc collection tăng bất thường, hoặc có nghi vấn một cache, listener hay cấu trúc dữ liệu giữ tham chiếu lâu hơn dự kiến.

Trước khi lấy dump, phân biệt heap với bộ nhớ ngoài heap và bộ nhớ của container. Container có thể bị OOM kill do direct buffer, native memory, thread stack hoặc tổng RSS vượt giới hạn dù Java heap chưa chạm `-Xmx`. Trong tình huống đó, heap dump có thể không giải thích được toàn bộ mức tiêu thụ; cần kết hợp metric RSS, giới hạn cgroup, số luồng và log kernel/runtime.

### 4.2 Lấy heap dump có kiểm soát

Với JVM HotSpot, lệnh thường dùng là:

```bash
jcmd <PID> GC.heap_dump /secure/diagnostics/heap-incident-01.hprof
```

Đường dẫn phải nằm trên volume đủ dung lượng và được bảo vệ quyền truy cập. Có thể cấu hình trước khi khởi động JVM để tạo dump khi gặp `OutOfMemoryError`:

```bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure/diagnostics
```

Tính năng tự động chỉ có ích nếu đường dẫn tồn tại, có quyền ghi và còn dung lượng vào thời điểm lỗi. Hãy kiểm tra cấu hình và cơ chế lưu trữ trước khi chạy thử nghiệm.

Heap dump có thể rất lớn, gây I/O đáng kể và làm ứng dụng tạm dừng hoặc giảm khả năng phục vụ trong lúc thu thập. Vì vậy:

- Ưu tiên môi trường thử nghiệm hoặc cửa sổ đã được phê duyệt nếu có thể tái hiện lỗi.
- Trước khi thu thập, kiểm tra dung lượng trống, quota, loại volume và thời gian lưu trữ.
- Nếu dịch vụ đang ở sát ngưỡng OOM, đánh giá liệu thao tác dump có làm tình hình xấu hơn hay không.
- Chỉ lấy số dump cần thiết để trả lời giả thuyết. Nhiều dump liên tiếp có thể chiếm đầy đĩa.
- Theo dõi metric và tình trạng dịch vụ trong lúc thu thập; dừng theo runbook nếu tác động vượt giới hạn đã định.

### 4.3 Phân tích và xác minh giả thuyết

Trong công cụ phân tích heap tương thích, có thể xem histogram lớp, số lượng đối tượng, retained size, dominator tree và đường dẫn tham chiếu giữ đối tượng. Tập trung vào câu hỏi cụ thể, ví dụ:

- Collection nào tăng theo thời gian và có giữ đối tượng không còn cần thiết?
- Cache có giới hạn kích thước hoặc thời hạn sống không?
- Listener, callback, session hoặc task có bị giữ lại sau khi hoàn tất?
- Có nhiều bản sao dữ liệu lớn được tạo ra trong cùng một luồng xử lý?
- Mức tăng heap có tương ứng với tải đầu vào hay vẫn tiếp tục tăng khi tải đã ổn định?

Một heap dump là ảnh chụp tại thời điểm cụ thể. Để củng cố kết luận, đối chiếu với metric heap trước và sau GC, GC log, tải, số request đang xử lý và thời điểm phát hành phiên bản. Không kết luận “rò rỉ bộ nhớ” chỉ vì một lớp có nhiều instance; cần chứng minh đối tượng được giữ ngoài thời gian sống dự kiến hoặc mức sử dụng tăng không kiểm soát.

## 5. Thu thập log và sự kiện hạ tầng

Log hạ tầng giúp xác định điều gì xảy ra bên ngoài logic ứng dụng: container bị restart, pod bị eviction, node mất tài nguyên, probe thất bại, volume đầy hoặc kernel kết thúc tiến trình. Với sự cố reliability, cần lấy log của cả lần chạy hiện tại và lần chạy ngay trước đó nếu nền tảng hỗ trợ.

### 5.1 Kubernetes và container

Các lệnh dưới đây là ví dụ đọc thông tin trong một cluster mà người vận hành đã được cấp quyền:

```bash
# Log của container hiện tại, có timestamp
kubectl logs -n <NAMESPACE> <POD> -c <CONTAINER> --timestamps --since=30m

# Log của lần chạy container trước nếu container đã restart
kubectl logs -n <NAMESPACE> <POD> -c <CONTAINER> --previous --timestamps

# Trạng thái, restart count, reason và event gắn với pod
kubectl describe pod -n <NAMESPACE> <POD>

# Event gần đây trong namespace
kubectl get events -n <NAMESPACE> --sort-by=.lastTimestamp

# Trạng thái tài nguyên và điều kiện của node chứa pod
kubectl describe node <NODE>
```

Trong kết quả, chú ý `OOMKilled`, exit code, restart count, `Evicted`, `FailedScheduling`, probe thất bại, lỗi mount volume, image pull và thông báo node `MemoryPressure` hoặc `DiskPressure`. `kubectl logs --previous` chỉ lấy log của instance container trước đó nếu runtime còn lưu; log cũ có thể đã bị xoay vòng hoặc thu gom.

### 5.2 Linux và dịch vụ chạy trực tiếp trên máy

Tùy cấu hình hệ thống, có thể lấy log của service và thông báo kernel trong khoảng thời gian sự cố:

```bash
# Log của service trong một cửa sổ thời gian
journalctl -u <SERVICE> --since "2026-12-10 02:00:00 UTC" --until "2026-12-10 02:30:00 UTC"

# Tìm thông báo OOM hoặc tiến trình bị kernel kết thúc
dmesg -T | grep -i -E 'oom|killed process|memory cgroup'
```

Tên service, quyền truy cập và định dạng thời gian phụ thuộc hệ điều hành. Trên một số hệ thống, log kernel được chuyển sang journald hoặc nền tảng log tập trung; `dmesg` có thể bị hạn chế quyền hoặc không giữ đủ lịch sử. Hãy dùng nguồn log được cấu hình chính thức cho môi trường đó.

### 5.3 Các trường cần lưu ý

Khi lấy log hạ tầng, ghi lại tối thiểu:

- Namespace, pod, container, node, hostname và định danh workload.
- Thời điểm bắt đầu/kết thúc, múi giờ và nguồn thời gian.
- Restart count, exit code, termination reason và trạng thái probe.
- CPU/memory request và limit, mức sử dụng thực tế, throttling, disk pressure và dung lượng volume.
- Phiên bản image, deployment revision và cấu hình liên quan.
- Event về scheduling, eviction, network, volume, autoscaling hoặc thay đổi node.

Log ứng dụng, log hạ tầng và metric phải có thể ghép theo cùng instance và khoảng thời gian. Nếu chỉ lưu log của pod hiện tại sau khi pod đã được thay thế, có thể bỏ lỡ bằng chứng quyết định từ instance cũ.

## 6. Quy trình thu thập bằng chứng trong một sự cố

Hãy dùng một quy trình ngắn, có thể lặp lại và có người chịu trách nhiệm:

1. **Ghi nhận triệu chứng.** Ghi incident ID, luồng nghiệp vụ bị ảnh hưởng, thời điểm bắt đầu, phạm vi người dùng, SLI đang vi phạm và các instance liên quan.
2. **Đặt giả thuyết có thể kiểm chứng.** Ví dụ: thread pool cạn do phụ thuộc thanh toán chậm; heap tăng do cache không giới hạn; container bị OOM kill do tổng RSS vượt memory limit.
3. **Chụp dữ liệu ít tác động trước.** Lưu metric, trace, log ứng dụng, trạng thái pod/container và event hạ tầng trong cùng cửa sổ thời gian.
4. **Chọn artifact bổ sung.** Lấy thread dump nếu cần biết trạng thái luồng; lấy heap dump nếu cần xem đối tượng giữ heap và có thể chịu được chi phí; lấy log node/kernel nếu nghi vấn đến từ tài nguyên hoặc nền tảng.
5. **Ghi metadata cho từng artifact.** Ghi ai thu thập, thời điểm UTC, host/pod, PID, phiên bản ứng dụng, công cụ và phiên bản công cụ, lệnh hoặc cấu hình, kích thước tệp và checksum.
6. **Xác minh tính toàn vẹn.** Kiểm tra tệp tồn tại, kích thước hợp lý, đọc được bằng công cụ phù hợp và checksum không thay đổi khi chuyển nơi lưu.
7. **Đối chiếu và kết luận.** Ghép artifact với metric, trace, log và mốc triển khai; nêu rõ giả thuyết được xác nhận, bị bác bỏ hay còn thiếu bằng chứng.
8. **Lưu và kiểm soát truy cập.** Đưa bản gốc vào nơi lưu trữ chẩn đoán được phê duyệt, đặt thời hạn lưu và chỉ cấp quyền cho người cần phân tích.

Một manifest đơn giản cho mỗi lần thu thập có thể dùng cấu trúc sau:

```yaml
incident_id: REL-2026-014
captured_at: "2026-12-10T02:14:30Z"
service: checkout-api
environment: staging
workload:
  namespace: checkout
  pod: checkout-api-7d9c-example
  container: app
  node: worker-03
artifact:
  type: thread-dump
  file: thread-01.txt
  sha256: "<sha256-after-capture>"
  size_bytes: 123456
capture:
  tool: jcmd
  command: "jcmd <PID> Thread.print -l"
  reason: "p99 latency increased and request workers were saturated"
application:
  version: "<image-digest-or-release>"
```

Các giá trị trong ví dụ chỉ minh họa cấu trúc; hãy dùng định danh và giá trị thật của môi trường. Manifest giúp người khác biết artifact đến từ đâu, được tạo lúc nào và có thể ghép với sự kiện nào.

## 7. Bảo vệ dữ liệu và giới hạn tác động

Thread dump, heap dump và log có thể chứa dữ liệu nhạy cảm. Thread stack có thể để lộ tham số hoặc tên tài khoản; heap dump có thể chứa token, session, nội dung request, thông tin cá nhân và dữ liệu nghiệp vụ; log có thể chứa header, query hoặc thông tin xác thực.

Trước khi thu thập và chia sẻ:

- Chỉ thu thập trong phạm vi hệ thống và môi trường đã được cho phép.
- Dùng thư mục hoặc bucket chẩn đoán riêng, quyền truy cập tối thiểu và mã hóa khi lưu/truyền.
- Không đính kèm heap dump hoặc log thô vào ticket công khai, chat nhóm rộng hoặc kho mã nguồn.
- Giữ bản gốc có kiểm soát để bảo toàn bằng chứng; tạo bản đã che dữ liệu nhạy cảm khi cần chia sẻ rộng hơn.
- Đặt thời hạn lưu và xóa theo quy trình dữ liệu của tổ chức sau khi hoàn tất điều tra.
- Không thu thập heap dump trong production chỉ vì tò mò. Phải có giả thuyết, lý do, đánh giá tác động và người chịu trách nhiệm.
- Kiểm tra dung lượng và đường dẫn trước khi ghi. Tệp dump lớn có thể làm đầy volume, khiến log không ghi được hoặc ứng dụng tiếp tục suy giảm.

Trong kiểm thử có fault injection, cần đặt trước điều kiện dừng: mức latency/error, CPU/memory, dung lượng đĩa, restart count và phạm vi ảnh hưởng tối đa. Nếu vượt ngưỡng, dừng tiêm lỗi và thực hiện quy trình khôi phục. Không để thao tác thu thập bằng chứng trở thành nguyên nhân thứ hai làm dịch vụ mất ổn định.

## 8. Ví dụ điều tra: p99 tăng và pod liên tục restart

Giả sử một dịch vụ xử lý đơn hàng có p99 tăng cao, số request đang chờ tăng và một số pod restart. Có thể tiến hành theo thứ tự:

1. Ghi thời điểm p99 bắt đầu tăng, pod bị ảnh hưởng, phiên bản triển khai và số lần restart. Lưu metric CPU, memory, heap, GC, request concurrency và độ dài hàng đợi.
2. Lấy log ứng dụng và `kubectl describe pod`; kiểm tra termination reason. Nếu là `OOMKilled`, lấy log của container trước và event node để xác định giới hạn bộ nhớ hoặc áp lực node.
3. Với pod còn sống, lấy một vài thread dump cách nhau vài giây. Nếu nhiều worker đang chờ cùng một lời gọi phụ thuộc, ghép stack với trace và metric của phụ thuộc đó.
4. Nếu heap tăng đều qua các chu kỳ GC và tiến trình còn đủ ổn định, đánh giá dung lượng đĩa rồi thu heap dump trong cửa sổ được phê duyệt. Phân tích retained size và đường dẫn tham chiếu để tìm cấu trúc giữ đối tượng.
5. Đối chiếu tất cả dữ liệu với thời điểm phát hành, thay đổi cấu hình, lưu lượng và event hạ tầng. Xác định liệu restart do heap OOM, native/container memory, probe thất bại hay node pressure.
6. Sau khi áp dụng biện pháp khắc phục trong môi trường phù hợp, chạy lại tải và kịch bản lỗi. Xác minh p99, tỷ lệ lỗi, memory trend, restart count và các bất biến nghiệp vụ trở về mục tiêu.

Nếu container đã bị kernel kết thúc trước khi có thể lấy heap dump, đừng giả định có thể khôi phục trạng thái heap từ log. Dùng metric, GC log, log lần chạy trước, event và cấu hình dump tự động đã chuẩn bị từ trước để điều tra. Đây là lý do việc chuẩn bị trước đường dẫn dump, quyền ghi và dung lượng lưu trữ là một phần của thiết kế kiểm thử độ tin cậy.

## 9. Những lỗi thường gặp khi thu thập bằng chứng

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ lấy một thread dump | Không phân biệt được trạng thái thoáng qua với luồng bị kẹt lâu. | Lấy một số mẫu có khoảng cách hợp lý và so sánh stack. |
| Coi mọi thread `RUNNABLE` là CPU-bound | Có thể chẩn đoán sai khi luồng đang chờ tài nguyên hệ điều hành hoặc I/O. | Đối chiếu stack, CPU theo thread và nhiều mẫu. |
| Lấy heap dump khi đĩa gần đầy | Có thể làm đầy volume và khiến dịch vụ/log bị ảnh hưởng thêm. | Kiểm tra dung lượng, quota, quyền và tác động trước khi dump. |
| Dùng heap dump để giải thích mọi loại memory OOM | Bỏ sót native memory, direct buffer, thread stack hoặc giới hạn container. | Đối chiếu heap, RSS, cgroup, thread count và log kernel. |
| Chỉ lấy log container hiện tại sau restart | Mất log của instance trước và nguyên nhân kết thúc. | Thu thập `--previous`, pod events, exit code và log node khi còn khả dụng. |
| Không ghi timestamp hoặc định danh instance | Không ghép được artifact với trace, metric và phiên bản triển khai. | Ghi UTC, pod/container/node, PID, release và incident ID trong manifest. |
| Chia sẻ dump thô ở nơi không kiểm soát | Có thể làm lộ token, session hoặc dữ liệu người dùng. | Lưu bản gốc có kiểm soát và chỉ chia sẻ bản đã che dữ liệu phù hợp. |

## 10. Checklist trước khi đóng điều tra

- [ ] Triệu chứng, giả thuyết, incident ID và cửa sổ thời gian đã được ghi lại.
- [ ] Đã chọn artifact phù hợp với giả thuyết và đánh giá tác động thu thập.
- [ ] Thread dump có nhiều mẫu khi cần phân tích trạng thái kéo dài.
- [ ] Heap dump chỉ được lấy khi có lý do, dung lượng và quyền lưu trữ phù hợp.
- [ ] Log của container hiện tại và lần chạy trước, pod/node events hoặc log hệ điều hành đã được lấy khi liên quan.
- [ ] Timestamp, timezone, instance, PID, phiên bản ứng dụng và công cụ thu thập đã được ghi nhận.
- [ ] Tệp được kiểm tra kích thước, khả năng đọc và checksum.
- [ ] Bằng chứng đã được ghép với metric, trace, log và mốc triển khai.
- [ ] Dữ liệu nhạy cảm được bảo vệ, quyền truy cập và thời hạn lưu được xác định.
- [ ] Kết quả kiểm thử sau khắc phục xác minh SLI, trạng thái dịch vụ và bất biến nghiệp vụ.

## Kết luận

Thread dump, heap dump và log hạ tầng là những bằng chứng bổ sung cho metric, log ứng dụng và trace. Chọn đúng loại theo triệu chứng giúp thu hẹp nguyên nhân: xem trạng thái luồng khi request bị treo, xem đối tượng giữ heap khi bộ nhớ tăng, hoặc xem event và log nền tảng khi tiến trình bị restart hay thiếu tài nguyên. Thu thập có kiểm soát, ghi metadata và bảo vệ dữ liệu nhạy cảm giúp kết quả điều tra có thể kiểm chứng, tái hiện và sử dụng làm bằng chứng cho đánh giá độ tin cậy.
