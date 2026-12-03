# Hạn mức mềm, hạn mức cứng và phạm vi áp dụng

Một chương trình có thể chạy ổn định khi chỉ có vài request, nhưng bắt đầu chậm, từ chối công việc hoặc bị hệ điều hành dừng khi tải tăng. Nguyên nhân có thể là bộ nhớ, CPU, số thread, file descriptor, connection, dung lượng lưu trữ hoặc quota của một dịch vụ đã chạm giới hạn. Để kiểm soát mức tiêu thụ, hệ thống thường đặt **hạn mức mềm (soft limit)** và **hạn mức cứng (hard limit)**. Tuy nhiên, ý nghĩa chính xác của hai thuật ngữ phụ thuộc cơ chế đang dùng; đồng thời, một giới hạn chỉ có ý nghĩa khi biết nó áp dụng cho process, user, container, host, service hay toàn bộ tenant.

Bài thuộc chương **Tài nguyên và giới hạn** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Bài giải thích các cách dùng soft/hard limit, cách giới hạn được thực thi, sự khác nhau giữa limit, quota, rate limit và budget, cũng như cách xác định phạm vi và giới hạn hiệu lực khi nhiều tầng chính sách cùng tác động.

Sau bài học, bạn có thể:

- Phân biệt hạn mức mềm, hạn mức cứng và ngưỡng cảnh báo.
- Nhận diện sự khác nhau giữa thuật ngữ chung và semantics cụ thể như POSIX resource limits.
- Phân biệt limit, quota, rate limit, concurrency limit và budget.
- Xác định phạm vi áp dụng: operation, thread, process, user, container, host, service, tenant hoặc cluster.
- Hiểu giới hạn riêng từng instance khác với quota dùng chung.
- Phân tích cách hệ thống phản ứng khi chạm giới hạn: reject, block, throttle, reclaim, degrade hoặc terminate.
- Đọc giới hạn CPU, memory, file descriptor, process/thread, storage và network.
- Thiết kế cảnh báo, burst allowance, fairness và chính sách phục hồi.
- Kiểm tra giới hạn hiệu lực trong môi trường triển khai thực tế.

## 1. Tài nguyên và giới hạn trong runtime

Một chương trình sử dụng tài nguyên để thực hiện công việc. Tài nguyên có thể được cấp phát, giữ trong một khoảng thời gian, chia sẻ với process khác hoặc tiêu thụ từ dịch vụ bên ngoài.

Các loại thường gặp:

- **CPU:** thời gian xử lý, số core hoặc tỷ lệ CPU được phép sử dụng.
- **Memory:** RAM, virtual memory, heap, page cache hoặc bộ nhớ được cấp cho container.
- **Process và thread:** số process, thread hoặc task hoạt động đồng thời.
- **File descriptor/handle:** file, socket, pipe và đối tượng hệ điều hành đang mở.
- **Storage:** dung lượng, số lượng file, inode hoặc dung lượng tạm.
- **Network:** băng thông, số connection, request hoặc số gói tin.
- **Queue:** số công việc chờ và dung lượng buffer.
- **External service quota:** số request, transaction, object hoặc đơn vị tính phí được phép sử dụng.

Giới hạn đặt ra để bảo vệ tính ổn định, kiểm soát chi phí, chia sẻ công bằng và ngăn một thành phần chiếm hết tài nguyên của thành phần khác.

### 1.1. Giới hạn có thể nằm ở nhiều tầng

Một ứng dụng có thể đồng thời chịu:

- Giới hạn nội bộ do chính ứng dụng đặt.
- Giới hạn của runtime hoặc thư viện quản lý.
- Giới hạn của process/user do hệ điều hành áp dụng.
- Giới hạn của container hoặc nhóm tài nguyên.
- Giới hạn của host.
- Quota do dịch vụ bên ngoài hoặc nhà cung cấp áp dụng.

Một giới hạn nội bộ lớn hơn giới hạn của container không làm container có thêm tài nguyên. Ngược lại, giới hạn nội bộ thấp hơn có thể chủ động bảo vệ ứng dụng khỏi việc chạm trần hệ thống.

## 2. Hạn mức mềm và hạn mức cứng: ý nghĩa khái quát

Trong cách dùng khái quát của quản trị tài nguyên:

- **Hạn mức mềm (soft limit):** ngưỡng vận hành thông thường hoặc ngưỡng cần chú ý. Khi tiến gần hoặc vượt ngưỡng, hệ thống có thể cảnh báo, điều tiết, yêu cầu giảm tải hoặc áp dụng chính sách chuyển tiếp.
- **Hạn mức cứng (hard limit):** trần tối đa được phép. Khi chạm trần, hệ thống từ chối cấp thêm tài nguyên, chặn operation, buộc giảm tiêu thụ hoặc kết thúc workload theo cơ chế thực thi.

~~~mermaid
flowchart TD
    A["Mức sử dụng tài nguyên tăng"] --> B{"Đã chạm soft threshold?"}
    B -- "Chưa" --> C["Hoạt động trong vùng thông thường"]
    B -- "Rồi" --> D["Cảnh báo / điều tiết / reclaim / giảm tải"]
    D --> E{"Đã chạm hard limit?"}
    E -- "Chưa" --> F["Tiếp tục trong chính sách giới hạn"]
    E -- "Rồi" --> G["Từ chối / block / throttle mạnh / terminate"]
~~~

Sơ đồ thể hiện một mô hình chính sách thường gặp. Không phải mọi nền tảng đều dùng soft và hard theo đúng ý nghĩa cảnh báo và trần tuyệt đối này.

### 2.1. Soft limit không phải lúc nào cũng chỉ là cảnh báo

Thuật ngữ **soft limit** có nhiều semantics:

- Trong tài liệu vận hành, soft limit thường là ngưỡng cảnh báo hoặc mục tiêu sử dụng.
- Trong một số bộ điều khiển tài nguyên, soft limit là ngưỡng có thể vượt tạm thời hoặc bị điều tiết khi áp lực tăng.
- Trong POSIX resource limits (`getrlimit`/`setrlimit`), soft limit là giới hạn hiện hành được kernel thực thi; hard limit là trần mà process không có đặc quyền không thể nâng vượt qua. Soft limit ở đây không chỉ là cảnh báo.
- Trong một số sản phẩm, soft/hard có thể mang nghĩa riêng được định nghĩa trong API hoặc cấu hình của sản phẩm.

Vì vậy, khi đọc một cấu hình hoặc tài liệu, cần xác định **soft/hard đang được định nghĩa theo cơ chế nào**, thay vì suy luận từ tên gọi.

## 3. POSIX resource limits: một semantics cụ thể

Trên các hệ thống Unix/POSIX có resource limit, mỗi loại tài nguyên có thể có một cặp giá trị:

- **Soft limit (`rlim_cur`):** giới hạn hiện hành mà process bị ràng buộc.
- **Hard limit (`rlim_max`):** mức tối đa mà soft limit có thể được nâng lên; process không có đặc quyền phù hợp không thể nâng hard limit vượt quá mức được phép.

Process có thể hạ soft limit; trong phạm vi quyền cho phép, có thể nâng soft limit tới hard limit. Việc nâng hard limit thường cần đặc quyền phù hợp. Cách xử lý khi chạm soft limit phụ thuộc loại resource.

Ví dụ các resource limit thường gặp trên hệ Unix-like:

- Số file descriptor mở.
- Kích thước file tối đa.
- CPU time của process.
- Kích thước stack hoặc address space theo nền tảng.
- Số process thuộc user.
- Kích thước core dump.

### 3.1. Hành vi phụ thuộc loại resource

Không có một phản ứng duy nhất cho mọi POSIX resource limit. Ví dụ:

- Khi chạm giới hạn số file descriptor, thao tác mở thêm file/socket có thể thất bại.
- Với giới hạn CPU time, hệ thống có thể gửi signal khi chạm soft limit và có hành vi mạnh hơn khi vượt hard limit theo semantics của nền tảng.
- Với giới hạn kích thước file, thao tác ghi vượt mức có thể phát sinh signal hoặc lỗi ghi.

Chi tiết cần kiểm tra tài liệu của OS và resource cụ thể. Không nên diễn giải mọi soft limit POSIX thành cảnh báo hoặc mọi hard limit thành process bị kill ngay lập tức.

### 3.2. Giới hạn của process không giống quota của container

POSIX resource limit thường được cấu hình cho process và có thể được kế thừa qua fork/exec theo quy tắc hệ điều hành. Container resource control hoặc cgroup có thể tính tổng mức sử dụng của nhiều process trong một nhóm. Hai cơ chế có thể cùng tồn tại và cùng giới hạn một workload.

## 4. Hạn mức mềm dạng cảnh báo và vùng đệm

Trong hệ thống giám sát hoặc quản trị quota, soft threshold thường được dùng để báo rằng tài nguyên đang tiến gần mức tối đa.

Ví dụ:

- Cảnh báo khi dung lượng volume đạt 80%.
- Cảnh báo khi connection pool sử dụng 75% số connection.
- Cảnh báo khi queue depth vượt mức bình thường.
- Cảnh báo khi tenant tiêu thụ gần hết quota tháng.

### 4.1. Vì sao cần soft threshold?

Soft threshold tạo thời gian phản ứng trước khi hard limit bị chạm. Đội vận hành có thể:

- Tăng capacity hoặc điều chỉnh quota.
- Giảm concurrency hoặc admission rate.
- Xóa dữ liệu tạm/cache có thể tái tạo.
- Chuyển workload sang node khác.
- Điều tra leak hoặc tải bất thường.
- Thông báo cho tenant hoặc chủ dịch vụ.

### 4.2. Vùng đệm không bảo đảm tránh được hard limit

Nếu tải tăng đột ngột, một hệ thống có thể đi từ dưới soft threshold tới hard limit rất nhanh. Cần chọn ngưỡng dựa trên tốc độ tăng tiêu thụ và thời gian cần để phản ứng.

Ví dụ, nếu volume còn 20 GB khi cảnh báo nhưng workload ghi 10 GB mỗi phút, cảnh báo ở 80% có thể chỉ còn khoảng hai phút trước khi hết dung lượng. Tỷ lệ phần trăm đơn lẻ không đủ; cần xem tốc độ tiêu thụ và headroom tuyệt đối.

## 5. Hard limit và hành vi khi chạm trần

Hard limit đặt ra ranh giới tối đa theo một chính sách cụ thể. Khi chạm giới hạn, hệ thống có thể:

- **Reject:** từ chối yêu cầu mới.
- **Fail allocation:** không cấp thêm memory, handle hoặc object.
- **Block/backpressure:** buộc producer chờ consumer giải phóng capacity.
- **Throttle:** giảm tốc độ xử lý hoặc CPU time.
- **Reclaim/evict:** thu hồi cache hoặc loại bỏ workload theo policy.
- **Degrade:** tắt tính năng phụ hoặc dùng kết quả đơn giản hơn.
- **Terminate/kill:** kết thúc process/container khi cơ chế quản lý chọn hành động này.

### 5.1. Hard limit không đồng nghĩa luôn kill process

Ví dụ:

- Queue đầy có thể khiến producer nhận lỗi hoặc bị block.
- API quota có thể trả response từ chối request.
- CPU quota trong container có thể làm thread bị throttled.
- Memory limit trong một số môi trường có thể dẫn tới OOM kill khi không thể đáp ứng cấp phát.
- File descriptor limit có thể khiến thao tác open thất bại nhưng process vẫn tiếp tục xử lý công việc khác.

Hành vi phải được xác định theo loại tài nguyên và cơ chế enforcement.

### 5.2. Hard cap cần có error semantics

Ứng dụng cần phân biệt:

- Hết quota tạm thời.
- Hết quota theo chu kỳ.
- Resource allocation thất bại.
- Bị throttled nhưng vẫn có thể hoàn tất.
- Bị từ chối do policy.
- Bị hệ thống kết thúc.

Nếu mọi trường hợp đều được chuyển thành “internal error”, việc phục hồi và điều tra sẽ khó hơn.

## 6. Limit, quota, rate limit, concurrency limit và budget

Các thuật ngữ này có liên quan nhưng đo những khía cạnh khác nhau.

| Khái niệm | Đo hoặc giới hạn | Ví dụ |
|---|---|---|
| **Resource limit** | Mức sử dụng đồng thời hoặc tối đa của tài nguyên | Memory tối đa, số file descriptor |
| **Quota** | Lượng tài nguyên được phân bổ trong một phạm vi hoặc chu kỳ | 10.000 API calls mỗi ngày |
| **Rate limit** | Tốc độ yêu cầu trong một cửa sổ thời gian | 100 requests/giây |
| **Concurrency limit** | Số operation đang hoạt động cùng lúc | Tối đa 50 request in-flight |
| **Budget** | Ngân sách tài nguyên hoặc chi phí được phép tiêu thụ | 500 USD/tháng hoặc 2 giờ CPU |
| **Capacity** | Khả năng phục vụ tổng thể của hệ thống | 8 CPU cores, 32 GB RAM |

### 6.1. Rate limit khác concurrency limit

Rate limit kiểm soát tốc độ bắt đầu operation. Concurrency limit kiểm soát số operation đang diễn ra tại một thời điểm.

Một service có thể nhận 100 request/giây nhưng mỗi request kéo dài 10 giây. Khi đó số request đồng thời có thể rất lớn. Rate limit và concurrency limit thường cần phối hợp.

### 6.2. Quota khác hard resource cap

Quota có thể được tính theo ngày/tháng hoặc theo tenant. Một process có thể đang dùng ít memory nhưng đã tiêu hết quota API của tháng. Ngược lại, quota API còn nhiều nhưng container đã chạm memory cap.

### 6.3. Budget có thể là mục tiêu thay vì enforcement tức thời

Budget chi phí có thể tạo cảnh báo khi đạt ngưỡng và chặn chi tiêu khi vượt mức, nhưng nhiều hệ thống chỉ báo cáo hoặc yêu cầu phê duyệt. Cần kiểm tra budget có được thực thi tự động hay chỉ phục vụ quản trị.

## 7. Phạm vi áp dụng: giới hạn thuộc về ai?

Một giới hạn phải xác định đối tượng hoặc nhóm đối tượng bị tính mức sử dụng.

Các phạm vi thường gặp:

1. Một operation hoặc request.
2. Một thread/task.
3. Một process.
4. Một user/account hệ điều hành.
5. Một container hoặc cgroup.
6. Một host/máy vật lý hoặc máy ảo.
7. Một service hoặc deployment.
8. Một tenant/customer.
9. Một namespace/project.
10. Một cluster hoặc toàn tổ chức.

~~~mermaid
flowchart TD
    A["Tổ chức / cluster quota"] --> B["Tenant / project"]
    B --> C["Service / deployment"]
    C --> D["Host / node"]
    D --> E["Container / cgroup"]
    E --> F["Process"]
    F --> G["Thread / task / operation"]
~~~

Đây là một ví dụ về các tầng phạm vi. Thứ tự và cấu trúc thực tế phụ thuộc nền tảng; một tenant có thể trải trên nhiều cluster, và một host có thể chạy nhiều tenant.

### 7.1. Phạm vi quyết định cách tính usage

Giới hạn 1 GB có thể có nghĩa:

- Mỗi process được dùng tối đa 1 GB.
- Cả container được dùng tối đa 1 GB.
- Tất cả process của một user cộng lại tối đa 1 GB.
- Mỗi tenant được dùng 1 GB trên toàn cluster.

Các trường hợp này có hành vi rất khác nhau dù con số giống nhau.

### 7.2. Phạm vi cũng quyết định ai có quyền thay đổi

Process thường không thể tự nâng giới hạn host hoặc quota tenant. Một service có thể được cấu hình bởi deployment controller; quota tenant có thể do control plane hoặc quản trị viên điều chỉnh.

## 8. Giới hạn riêng từng instance và giới hạn dùng chung

Một giới hạn có thể được áp dụng độc lập cho mỗi instance hoặc được chia sẻ giữa nhiều instance.

### 8.1. Per-instance limit

Mỗi instance có quota riêng. Ví dụ, mỗi worker được phép mở tối đa 100 connection.

Nếu có 10 worker, tổng connection có thể lên tới 1.000, miễn là mỗi worker không vượt giới hạn riêng.

### 8.2. Shared/global quota

Nhiều instance cùng tiêu thụ một quota. Ví dụ, toàn bộ service chỉ được gửi 10.000 request tới đối tác trong một ngày.

Nếu mỗi instance tự đặt local counter 10.000 mà không phối hợp, 10 instance có thể cùng gửi 100.000 request và vượt quota toàn cục.

### 8.3. Kết hợp local limit và global limit

Một thiết kế thường dùng:

- Local limit để bảo vệ tài nguyên của từng instance.
- Global quota để bảo vệ dependency hoặc hợp đồng với nhà cung cấp.
- Admission control để phân phối quota giữa các instance.

### 8.4. Race condition trong quota dùng chung

Nếu nhiều worker cùng đọc số dư quota rồi cùng quyết định sử dụng, tất cả có thể thấy còn capacity và vượt trần khi thực thi đồng thời. Quota dùng chung cần cơ chế atomic reservation, transaction, token bucket tập trung hoặc phân bổ quota con có giới hạn.

## 9. Giới hạn phân cấp và giới hạn hiệu lực

Một workload có thể nằm dưới nhiều giới hạn cùng lúc. Giới hạn hiệu lực không nhất thiết bằng giá trị lớn nhất hoặc nhỏ nhất nhìn thấy trong một file cấu hình; cần xét đúng phạm vi và cơ chế tính.

Ví dụ:

- Process có memory limit 2 GB.
- Container có memory limit 1,5 GB.
- Node còn 1 GB capacity khả dụng.
- Nhóm container có quota tổng 4 GB.

Process có thể bị ràng buộc bởi container trước khi đạt 2 GB. Tuy nhiên, node pressure hoặc quota nhóm cũng có thể tác động tới workload khác.

### 9.1. Quy tắc min chỉ dùng trong trường hợp phù hợp

Nếu nhiều giới hạn là các hard cap độc lập áp dụng trực tiếp cho cùng một đối tượng, cùng đơn vị và cùng cách đo, cap nhỏ nhất thường là trần hiệu lực. Nhưng trong hệ thống phân cấp:

- Parent có thể giới hạn tổng của nhiều child.
- Quota có thể được phân bổ động.
- CPU có thể được chia theo weight thay vì một trần cố định.
- Một soft threshold có thể kích hoạt reclaim trước khi hard cap.
- Một giới hạn theo thời gian không thể so trực tiếp với giới hạn theo dung lượng.

Vì vậy, cần mô hình hóa quan hệ phạm vi và phép tính usage thay vì chỉ lấy số nhỏ nhất.

### 9.2. Parent quota và child quota

Nếu một tenant có quota tổng 100 GB và mỗi service có quota 60 GB, hai service không thể đồng thời sử dụng 60 GB nếu tổng tenant phải giữ trong 100 GB. Parent cap giới hạn tổng usage của các child.

Nếu service A chỉ dùng 20 GB, service B có thể còn khả năng sử dụng nhiều hơn 60 GB chỉ khi policy cho phép quota động hoặc cấp phát lại; không thể giả định quota con tự tăng.

## 10. Ví dụ phạm vi trong container và hệ điều phối

Container thường chịu resource control ở cấp nhóm process. Hệ điều phối có thể định nghĩa request, limit hoặc quota theo container, pod, namespace hoặc node.

### 10.1. CPU và memory không nhất thiết có cùng semantics

Trong một số môi trường điều phối:

- CPU request biểu thị lượng CPU được dùng để lập lịch/cấp phát tương đối.
- CPU limit có thể được thực thi bằng throttling theo quota thời gian.
- Memory request ảnh hưởng quyết định placement/scheduling.
- Memory limit có thể khiến container bị OOM-kill khi vượt mức và hệ thống không thể đáp ứng cấp phát.

Không nên coi CPU request là soft limit hoặc memory request là ngưỡng cảnh báo theo nghĩa chung. Đây là các trường cấu hình có semantics riêng của hệ điều phối.

### 10.2. Cgroup và giới hạn nhóm

Trên Linux, cgroup có thể theo dõi và giới hạn tài nguyên cho một nhóm process:

- CPU bandwidth hoặc weight.
- Memory usage và pressure.
- Số process/task.
- Một số loại I/O hoặc device access.

Tên file, hành vi và khả năng phụ thuộc cgroup version, kernel và cấu hình. Giới hạn của nhóm có thể tác động tới nhiều process trong container.

### 10.3. Không suy luận từ cấu hình mà bỏ qua trạng thái thực tế

Một pod có thể được khai báo limit nhưng runtime/container chưa chạy đúng cấu hình dự kiến do admission policy, override, node capacity hoặc phiên bản API. Cần kiểm tra giá trị effective trong môi trường đang chạy.

## 11. Phạm vi theo loại tài nguyên

Không phải mọi tài nguyên đều được tính theo cùng một cách.

| Tài nguyên | Đơn vị/metric thường gặp | Phạm vi có thể áp dụng |
|---|---|---|
| Memory | Byte, working set, resident usage, limit | Process, container, host, tenant |
| CPU | CPU time, core quota, utilization, weight | Process, cgroup, container, host |
| File descriptor | Số handle đang mở | Process, user, host |
| Process/thread | Số process hoặc task | User, cgroup, container, host |
| Storage | Byte, inode, file count, IOPS | Volume, filesystem, user, tenant |
| Network | Bytes/s, packets/s, connection count | Interface, process, container, service |
| Queue | Số item, byte, age | Queue, worker pool, tenant |
| API quota | Request, token, operation unit | API key, user, tenant, organization |

### 11.1. Cần định nghĩa metric rõ ràng

“Memory usage” có thể là RSS, virtual size, working set, committed memory hoặc tổng memory do cgroup tính. Các metric này không thể thay thế nhau.

“CPU usage” có thể là phần trăm core, CPU time hoặc quota period consumption. Cần biết cách đo trước khi đặt ngưỡng.

### 11.2. Capacity không giống usage

Node có 16 GB RAM không có nghĩa một container có thể dùng toàn bộ 16 GB. Một phần được dùng bởi OS, kernel, daemon và workload khác. Capacity khả dụng còn phụ thuộc reservation, overcommit và policy.

### 11.3. Tài nguyên có thể là số lượng hoặc tốc độ

Số connection mở là quantity đồng thời; requests per second là rate; CPU seconds là lượng thời gian tích lũy; bandwidth là rate. Không nên áp dụng cùng một cửa sổ tính hoặc cùng cách cảnh báo cho mọi loại.

## 12. Burst, grace period và cửa sổ thời gian

Một hệ thống có thể cho phép usage vượt mức thông thường trong thời gian ngắn, miễn là tổng tiêu thụ hoặc mức trung bình vẫn trong policy.

### 12.1. Burst allowance

Burst allowance cho phép sử dụng cao hơn mức mục tiêu trong một khoảng thời gian. Ví dụ, một tenant thường gửi 100 request/giây nhưng có thể burst lên 300 request/giây trong vài giây.

### 12.2. Grace period

Grace period là thời gian được cho phép vượt một ngưỡng trước khi enforcement mạnh hơn. Nó có thể hữu ích khi usage dao động ngắn hạn, nhưng cần quy định:

- Thời gian bắt đầu tính.
- Mức vượt được phép.
- Cách reset hoặc gia hạn.
- Điều gì xảy ra khi hết grace period.
- Có giới hạn tổng thời gian vượt hay không.

### 12.3. Rolling window và fixed window

Rate limit/quota có thể dùng:

- Fixed window: đếm theo các khoảng cố định.
- Sliding/rolling window: xét một khoảng thời gian trượt.
- Token bucket: tích lũy token theo tốc độ và cho phép burst tới dung lượng bucket.
- Leaky bucket: điều tiết tốc độ xử lý đầu ra.

Các thuật toán này quyết định cách burst được tính và thời điểm quota phục hồi. Tên “soft/hard” không đủ để suy ra thuật toán.

## 13. Cách thực thi giới hạn và backpressure

Giới hạn có thể được thực thi ở thời điểm cấp phát, nhận request, enqueue task hoặc trong lúc tài nguyên đang được sử dụng.

### 13.1. Admission control

Admission control quyết định có nhận thêm công việc hay không. Khi số operation đang chạy đạt concurrency limit, hệ thống có thể từ chối request, đưa vào queue có giới hạn hoặc trả tín hiệu retry sau.

### 13.2. Backpressure

Backpressure truyền tín hiệu ngược về producer rằng consumer không thể tiếp nhận thêm dữ liệu ở tốc độ hiện tại. Producer có thể giảm tốc độ, chờ hoặc tạm ngừng gửi.

### 13.3. Throttle

Throttling giới hạn tốc độ hoặc thời gian sử dụng tài nguyên. Ví dụ, CPU quota có thể khiến thread chỉ được chạy một phần thời gian trong mỗi period; API gateway có thể trì hoãn hoặc từ chối request vượt rate.

### 13.4. Reclaim và eviction

Hệ thống có thể giải phóng cache, buffer hoặc dữ liệu có thể tái tạo trước khi từ chối cấp phát. Reclaim giúp duy trì hoạt động nhưng có thể làm tăng latency hoặc gây tải đọc lại.

### 13.5. Termination

Một số hard limit được thực thi bằng cách kết thúc process hoặc container. Ứng dụng cần được thiết kế để phục hồi sau restart, lưu trạng thái bền vững và không giả định cleanup luôn có thời gian hoàn tất.

## 14. Cảnh báo và ngưỡng vận hành

Soft threshold hữu ích nhất khi cảnh báo dẫn tới hành động cụ thể.

### 14.1. Chọn ngưỡng theo headroom và tốc độ tăng

Giả sử dung lượng volume còn 100 GB và trung bình tăng 5 GB mỗi giờ. Nếu cần 4 giờ để mở rộng volume, cảnh báo phải xuất hiện trước khi headroom còn dưới 20 GB, cộng thêm biên an toàn cho biến động.

Có thể ước lượng thời gian tới hard limit:

\[
\text{Time to exhaustion} \approx \frac{\text{Headroom}}{\text{Consumption rate}}
\]

Đây là ước lượng khi tốc độ tiêu thụ tương đối ổn định. Với workload burst hoặc có chu kỳ, cần dùng phân phối và kịch bản tải thay vì chỉ average.

### 14.2. Alert threshold không phải enforcement threshold

Alert threshold chỉ phát tín hiệu cho người hoặc hệ thống giám sát. Enforcement threshold thay đổi hành vi cấp phát/operation. Có thể đặt alert ở 70%, soft operational threshold ở 80% và hard cap ở 100%, nhưng chỉ khi các cơ chế đó thực sự được triển khai và tài liệu hóa.

### 14.3. Hysteresis tránh cảnh báo chập chờn

Nếu cảnh báo bật ở 80% và tắt ngay khi usage giảm xuống 79,9%, hệ thống có thể liên tục bật/tắt. Hysteresis dùng ngưỡng bật và ngưỡng tắt khác nhau, ví dụ bật ở 80% và chỉ tắt khi xuống dưới 70%.

### 14.4. Cảnh báo cần gắn owner và runbook

Một alert hữu ích cần:

- Resource và scope cụ thể.
- Current usage, limit và headroom.
- Tốc độ tăng hoặc thời gian dự kiến tới exhaustion.
- Service/tenant/owner chịu trách nhiệm.
- Hành động xử lý và mức độ khẩn cấp.

## 15. Fairness và noisy neighbor

Trong hệ thống chia sẻ, một workload có thể sử dụng nhiều tài nguyên và ảnh hưởng workload khác. Đây là vấn đề **noisy neighbor**.

### 15.1. Giới hạn giúp bảo vệ phần dùng chung

Per-tenant quota, per-container memory cap hoặc per-client rate limit giúp ngăn một thành phần chiếm toàn bộ capacity.

### 15.2. Hard cap không tự bảo đảm công bằng

Nếu mỗi tenant được cấp cùng hard limit nhưng nhu cầu khác nhau, một số tenant có thể bị thiếu tài nguyên trong khi phần khác nhàn rỗi. Fairness có thể cần:

- Weight hoặc priority.
- Quota theo nhu cầu và hợp đồng.
- Reservation.
- Scheduling policy.
- Borrowing capacity có giới hạn.
- Per-tenant queue và admission control.

### 15.3. Tổng quota phải khớp capacity

Nếu tổng quota được cấp vượt capacity vật lý, hệ thống đang dựa vào overcommit hoặc giả định không phải mọi tenant dùng tối đa cùng lúc. Cần hiểu rõ xác suất đồng thời, policy khi peak và failure behavior khi giả định không còn đúng.

## 16. Điều chỉnh giới hạn và thay đổi trong lúc chạy

Giới hạn có thể được đặt khi process khởi động hoặc thay đổi trong quá trình vận hành.

### 16.1. Static limit

Static limit được đọc lúc startup và giữ nguyên trong vòng đời process. Cách này đơn giản nhưng cần restart/redeploy để áp dụng thay đổi.

### 16.2. Dynamic limit

Dynamic limit có thể được cập nhật từ control plane hoặc cấu hình runtime. Cần xác định:

- Thay đổi có áp dụng ngay không?
- Operation đang chạy có dùng limit cũ hay mới?
- Giảm limit thấp hơn usage hiện tại thì xử lý thế nào?
- Update có atomic không?
- Nếu control plane mất kết nối, giữ giá trị cuối hay chuyển sang default?
- Ai có quyền thay đổi và có audit không?

### 16.3. Hạ giới hạn khi đang vượt mức

Nếu memory usage hiện tại là 8 GB và operator hạ hard limit xuống 6 GB, hệ thống có thể reclaim, từ chối cấp phát mới hoặc terminate workload tùy cơ chế. Không nên giả định usage tự giảm tức thời về mức mới.

### 16.4. Thay đổi limit không thay đổi capacity vật lý

Tăng limit chỉ nới policy. Nó không tự tạo thêm RAM, CPU, disk hoặc connection ở dependency. Nếu tổng nhu cầu vượt capacity thật, tăng limit có thể làm sự cố nghiêm trọng hơn.

## 17. Thiết kế ứng dụng có nhận thức về giới hạn

Ứng dụng nên biết giới hạn có thể bị chạm và phản ứng có kiểm soát.

### 17.1. Đặt giới hạn nội bộ thấp hơn hard cap khi cần

Ví dụ, nếu process có tối đa 1.000 file descriptor, ứng dụng có thể dành một phần cho log, socket quản trị và hoạt động nền, rồi giới hạn connection pool ở mức thấp hơn. Điều này giữ headroom cho những nhu cầu không nằm trong pool.

### 17.2. Giới hạn queue và buffer

Queue không giới hạn có thể chuyển một đợt quá tải thành memory exhaustion. Queue có capacity rõ ràng giúp tạo backpressure hoặc reject sớm.

### 17.3. Dùng deadline tổng

Mỗi dependency call có thể có timeout riêng, nhưng request nên có deadline tổng. Khi deadline gần hết, không nên tiếp tục retry hoặc bắt đầu công việc không thể hoàn tất kịp.

### 17.4. Phân biệt overload với lỗi nghiệp vụ

Khi hệ thống từ chối request vì concurrency/rate/resource limit, nên trả trạng thái phù hợp và thông tin retry khi có thể. Không nên ghi nhận nó như lỗi logic của người dùng nếu nguyên nhân là capacity.

### 17.5. Dự phòng tài nguyên cho recovery

Process có thể cần memory, thread hoặc file descriptor để ghi log, flush state và đóng kết nối khi đang quá tải. Nếu mọi tài nguyên đều bị tiêu thụ bởi workload chính, cơ chế recovery cũng có thể không chạy được.

## 18. Kiểm tra giới hạn hiệu lực

Không nên chỉ đọc file cấu hình rồi kết luận workload đang chịu giới hạn đó. Cần xác định giá trị thực tế được áp dụng sau khi mọi tầng policy và override có hiệu lực.

### 18.1. Những điều cần xác minh

- Loại resource và metric chính xác.
- Đơn vị và cửa sổ thời gian.
- Giá trị soft/hard và semantics của từng giá trị.
- Phạm vi đối tượng bị tính usage.
- Parent/child quota và shared pool.
- Cơ chế enforcement.
- Quyền có thể thay đổi limit.
- Giá trị effective trong process/container/service đang chạy.
- Hành vi khi vượt giới hạn.

### 18.2. Quan sát usage và limit cùng nhau

Dashboard nên hiển thị:

- Current usage.
- Soft threshold hoặc target.
- Hard cap.
- Headroom còn lại.
- Tốc độ tăng.
- Số lần bị throttle/reject/evict.
- Scope và owner.

Một con số usage riêng lẻ không cho biết nó nguy hiểm đến đâu nếu không có limit và phạm vi tương ứng.

### 18.3. Test enforcement an toàn

Trong môi trường kiểm thử, có thể tạo tải tăng dần để xác nhận:

- Cảnh báo xuất hiện đúng ngưỡng.
- Soft behavior đúng semantics được công bố.
- Hard limit được thực thi như dự kiến.
- Error code và telemetry có đủ thông tin.
- Backpressure/retry không gây retry storm.
- Process phục hồi hoặc shutdown đúng cách.

Không nên thử vượt hard limit trên production nếu có nguy cơ làm gián đoạn dịch vụ hoặc mất dữ liệu.

## 19. Ví dụ tổng hợp: giới hạn của một service nhiều instance

Một service chạy 4 container. Mỗi container có memory cap 2 GB và concurrency limit 100 request. Toàn tenant có quota 20.000 request mỗi giờ tới API đối tác.

### 19.1. Phân loại giới hạn

| Giới hạn | Giá trị | Phạm vi | Ý nghĩa |
|---|---:|---|---|
| Memory hard cap | 2 GB | Mỗi container | Nhóm process trong container bị giới hạn |
| Concurrency limit | 100 | Mỗi instance | Mỗi instance tối đa 100 request đang xử lý |
| Tenant API quota | 20.000/giờ | Dùng chung toàn tenant | Tất cả instance cùng tiêu thụ |
| Alert threshold | 16.000/giờ | Tenant | Cảnh báo khi đã dùng 80% quota |

### 19.2. Tính tổng và tránh nhầm phạm vi

Concurrency tối đa theo local limit có thể đạt 4 × 100 = 400 request đồng thời nếu cả bốn instance đều hoạt động và không có giới hạn cấp cao hơn.

Tenant quota vẫn là 20.000 request/giờ cho cả bốn instance, không phải 20.000 request/giờ cho mỗi container.

### 19.3. Hành vi khi quota gần hết

Khi tenant dùng 16.000 request:

1. Alert được phát để owner kiểm tra tốc độ tiêu thụ.
2. Admission controller có thể giảm tốc độ gọi API đối tác.
3. Các operation không khẩn cấp có thể được xếp hàng nếu queue còn capacity.
4. Khi hard quota hết, request mới có thể bị từ chối hoặc chờ tới chu kỳ quota mới theo hợp đồng.
5. Request đã được gửi nhưng timeout cần được xử lý theo idempotency semantics; không tự động gửi lại nếu có nguy cơ tạo side effect trùng.

### 19.4. Điều gì xảy ra nếu tăng số instance?

Tăng từ 4 lên 8 container có thể tăng tổng concurrency local tối đa lên 800 nếu không có giới hạn service-wide. Nhưng tenant API quota vẫn là 20.000/giờ. Nếu mỗi instance tự giả định quota riêng, hệ thống có thể vượt quota đối tác.

Ví dụ này cho thấy tăng capacity compute không tự tăng quota của dependency bên ngoài.

## 20. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Soft limit luôn chỉ là cảnh báo.” | Trong POSIX RLIMIT, soft limit là giới hạn hiện hành được thực thi; nghĩa phụ thuộc cơ chế. |
| “Hard limit luôn làm process bị kill.” | Có thể reject, block, throttle, fail allocation, reclaim hoặc terminate. |
| “Limit 1 GB nghĩa là mỗi process được 1 GB.” | Cần xác định scope: process, user, container, host hay tenant. |
| “Mỗi instance có quota riêng thì tổng service cũng bị giới hạn.” | Tổng có thể bằng số instance nhân quota local nếu không có global cap. |
| “Quota API và memory limit là cùng loại.” | Một bên có thể là lượng request theo chu kỳ, bên kia là dung lượng đồng thời. |
| “Rate limit và concurrency limit giống nhau.” | Một bên giới hạn tốc độ bắt đầu, bên kia giới hạn số operation đang chạy. |
| “Tăng limit làm tăng capacity.” | Tăng limit chỉ nới policy, không tạo thêm tài nguyên vật lý hoặc quota dependency. |
| “Giới hạn nhỏ nhất luôn là giới hạn hiệu lực.” | Chỉ đúng trong một số trường hợp cùng resource, scope và semantics; parent quota có thể giới hạn tổng child. |
| “Alert ở 80% bảo đảm còn thời gian xử lý.” | Cần xét headroom, consumption rate và thời gian phản ứng. |
| “CPU và memory request có cùng semantics.” | Cơ chế scheduler và enforcement có thể khác nhau theo loại resource. |
| “Tăng số replica sẽ tăng quota của đối tác.” | Quota tenant/global có thể vẫn giữ nguyên khi số replica tăng. |
| “Có thể giảm hard limit thấp hơn usage mà không ảnh hưởng.” | Hệ thống có thể reclaim, reject allocation hoặc terminate workload. |
| “Quota counter local đủ cho quota toàn cục.” | Nhiều instance cần reservation hoặc phối hợp atomic để tránh vượt quota. |

## 21. Ghi nhớ và áp dụng

Khi cấu hình hoặc điều tra một giới hạn tài nguyên, hãy hỏi:

1. **Giới hạn loại tài nguyên nào?** Memory, CPU, handle, storage, queue, connection, request hay chi phí?
2. **Soft/hard được định nghĩa theo cơ chế nào?** Cảnh báo, ngưỡng reclaim, current enforceable limit hay trần tối đa?
3. **Phạm vi nào bị tính?** Operation, process, user, container, host, service, tenant hay cluster?
4. **Usage được tính ra sao?** Metric, đơn vị, cửa sổ thời gian và cách cộng dồn có rõ không?
5. **Giới hạn là local hay shared?** Nhiều instance có cùng tiêu thụ một quota không?
6. **Có parent/child cap không?** Quota tổng và quota từng thành phần tương tác thế nào?
7. **Hệ thống phản ứng ra sao khi vượt?** Reject, block, throttle, reclaim, degrade hay terminate?
8. **Có headroom và thời gian phản ứng không?** Alert threshold có đủ sớm so với tốc độ tiêu thụ?
9. **Giới hạn hiệu lực đã được kiểm tra chưa?** Cấu hình khai báo có đúng với trạng thái đang chạy?
10. **Ứng dụng phục hồi thế nào?** Có backpressure, deadline, retry budget và dự phòng cho cleanup không?

**Hạn mức mềm** thường giúp kiểm soát vùng vận hành và cảnh báo sớm, nhưng trong một số API hệ điều hành nó là giới hạn đang được thực thi. **Hạn mức cứng** xác định trần theo policy và có thể dẫn tới nhiều kiểu enforcement khác nhau. **Phạm vi áp dụng** cho biết usage của ai được tính và giới hạn nào có thể chi phối workload. Muốn hiểu đúng một con số, phải biết resource, semantics, scope, đơn vị và hành vi khi chạm giới hạn.

Trong **RUNTIME_FUNDAMENTALS**, quản lý tài nguyên là việc phối hợp giữa chương trình, runtime, hệ điều hành, môi trường triển khai và dịch vụ bên ngoài. Phân biệt đúng soft/hard limit và xác định đúng phạm vi giúp tránh quá tải, chia sẻ tài nguyên công bằng, cảnh báo đủ sớm và phục hồi có kiểm soát — độc lập với ngôn ngữ lập trình.
