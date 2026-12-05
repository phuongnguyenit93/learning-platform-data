# Chuẩn bị heap dump và dự phòng dung lượng lưu trữ

Heap dump là bản ghi mô tả các object và quan hệ tham chiếu trong heap JVM tại một thời điểm. Nó giúp điều tra memory leak, retained object tăng, cache giữ dữ liệu quá lâu hoặc heap gần cạn. Tuy nhiên, tạo heap dump có thể gây pause, tạo tải I/O lớn và sinh ra một file nhiều GiB. Nếu đường dẫn dump nằm trên volume thiếu dung lượng, không có quyền ghi hoặc bị xóa cùng container, quá trình thu thập có thể thất bại đúng lúc cần dữ liệu nhất.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, chuẩn bị heap dump là một phần của quản lý heap, file system và tài nguyên container. Mục tiêu là xác định trước cách tạo dump, nơi lưu, dung lượng dự phòng, quyền truy cập, thời gian lưu giữ và cách chuyển dữ liệu đến công cụ phân tích mà không làm hệ thống đang chạy chịu thêm rủi ro không cần thiết.

## 1. Heap dump chứa những gì?

Heap dump thường lưu thông tin về object trong heap, lớp của object, field và các quan hệ tham chiếu. Công cụ phân tích có thể dùng dữ liệu này để tìm:

- Loại object chiếm nhiều heap nhất.
- Object nào còn reachable và được giữ bởi GC root.
- Đường tham chiếu khiến object không được thu hồi.
- Dominator và retained heap của một object hoặc nhóm object.
- Collection, cache, queue, listener hoặc ThreadLocal giữ dữ liệu quá lâu.
- Các nhóm object có số lượng hoặc kích thước tăng bất thường.

Heap dump là ảnh chụp tại một thời điểm. Nó không trực tiếp cho biết object đã được tạo khi nào, tồn tại bao lâu hoặc đường tăng bộ nhớ theo thời gian. Để hiểu xu hướng, cần ghép dump với GC log, JFR, metric heap và thông tin tải tại thời điểm thu thập.

Một heap dump cũng không phải bản sao toàn bộ bộ nhớ process. Nó tập trung vào object heap theo định dạng dump. Metaspace, thread stack, native allocation, direct memory và các vùng nhớ khác có thể cần công cụ hoặc metric riêng.

## 2. Khi nào cần chuẩn bị và tạo heap dump?

Heap dump hữu ích khi có bằng chứng về vấn đề giữ object hoặc cần xác định cấu trúc heap tại thời điểm sự cố. Một số tình huống:

- Post-GC occupancy tăng đều qua nhiều chu kỳ dưới tải tương đương.
- Heap thường xuyên tiến sát **-Xmx**, GC dày hoặc xuất hiện **OutOfMemoryError: Java heap space**.
- Một cache, map, queue hoặc session store có dấu hiệu tăng không giới hạn.
- Cần so sánh object graph giữa trước và sau một lần triển khai.
- Cần xác định object nào giữ tham chiếu đến buffer, request hoặc dữ liệu người dùng đã hết vòng đời.

Không nên tạo dump chỉ vì heap used tăng trong một khoảng ngắn. Heap used có thể chứa object tạm chưa được GC thu hồi. Trước khi dump, hãy xem post-GC occupancy, GC log, allocation rate và xu hướng live set để xác định câu hỏi cần trả lời.

Heap dump có thể gây tác động đáng kể đến ứng dụng. Tùy JVM, collector, kích thước heap và phương thức tạo dump, JVM có thể thực hiện full GC hoặc pause trong quá trình thu thập. File cũng cần được ghi ra storage, gây I/O và có thể làm chậm các workload khác trên cùng volume.

## 3. Các cách tạo heap dump

Có hai cách phổ biến: bật dump tự động khi JVM phát sinh OutOfMemoryError hoặc chủ động yêu cầu JVM tạo dump trong lúc điều tra.

### 3.1. Tạo dump tự động khi OutOfMemoryError

Có thể cấu hình JVM ngay từ lúc khởi động:

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/diagnostics/heap
~~~

JVM sẽ cố gắng ghi heap dump khi phát sinh OutOfMemoryError. Đường dẫn cần tồn tại, có thể ghi bởi user chạy JVM và nằm trên storage còn đủ dung lượng. Với cấu hình thư mục, JVM thường tạo file có tên chứa PID; cần xác minh cách đặt tên theo phiên bản JVM đang sử dụng.

Có thể đặt các flag trong biến môi trường hoặc cấu hình startup của service, nhưng phải xác minh chúng thực sự được truyền vào tiến trình Java. Kiểm tra command line hoặc log khởi động thay vì chỉ nhìn file cấu hình.

Ví dụ chạy ứng dụng:

~~~bash
java \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/diagnostics/heap \
  -jar app.jar
~~~

Tự động dump là cơ chế dự phòng hữu ích, nhưng không bảo đảm dump luôn được tạo. Các trường hợp sau có thể khiến việc thu thập thất bại:

- Volume hết dung lượng hoặc chạm quota.
- Thư mục không tồn tại hoặc user JVM không có quyền ghi.
- Container bị kernel hoặc orchestrator OOM-kill trước khi JVM xử lý OutOfMemoryError.
- Process bị kill cưỡng bức, node mất điện hoặc volume bị detach.
- Filesystem lỗi hoặc mount chuyển sang read-only.
- JVM không còn đủ tài nguyên hoặc trạng thái runtime không cho phép hoàn tất thao tác.

Đặc biệt, OOM-kill ở cấp container khác với OutOfMemoryError do JVM ném ra. Nếu cgroup memory limit bị vượt và kernel kết thúc process, hook **HeapDumpOnOutOfMemoryError** có thể không có cơ hội chạy. Vì vậy, đừng coi dump tự động là bản sao lưu thay thế cho giám sát memory và dung lượng storage.

### 3.2. Tạo dump chủ động bằng jcmd

Khi JVM còn hoạt động và cần chụp heap tại một thời điểm cụ thể, có thể dùng **jcmd**:

~~~bash
jcmd -l
jcmd <pid> help GC.heap_dump
jcmd <pid> GC.heap_dump /var/diagnostics/heap/incident-2026-12-04.hprof
~~~

Thay **<pid>** bằng PID của tiến trình Java. Lệnh help cho biết cú pháp và tùy chọn đúng với JDK đang chạy. Nên dùng công cụ từ JDK tương thích và chạy dưới user có quyền attach vào tiến trình.

Trên nhiều bản HotSpot, **GC.heap_dump** có thể yêu cầu full GC trước khi tạo dump, trừ khi dùng tùy chọn bao gồm object unreachable. Hành vi và option thay đổi theo phiên bản JVM; hãy kiểm tra help trước khi chạy. Dump chỉ object reachable thường phù hợp khi phân tích live set và đường giữ tham chiếu. Dump bao gồm object unreachable có thể lớn hơn và trả lời câu hỏi khác.

Lệnh tạo dump có thể có tác động cao đến ứng dụng. Nên ghi lại thời điểm, PID, instance, mức heap, trạng thái GC và tải đang chạy trước khi thực hiện. Nếu dịch vụ nhạy với latency, hãy chọn thời điểm ít tải hoặc dùng một replica có thể chấp nhận tác động.

### 3.3. Công cụ khác

Một số môi trường vẫn sử dụng **jmap** để tạo HPROF dump. Cú pháp và tác động phụ thuộc JDK; hãy xem trợ giúp của đúng phiên bản. Với JVM hiện đại, **jcmd** thường là điểm bắt đầu thuận tiện hơn vì có thể xem trợ giúp lệnh theo tiến trình.

Các công cụ phân tích như Eclipse Memory Analyzer (MAT) thường đọc file HPROF sau khi thu thập. Nên tách bước tạo dump khỏi bước phân tích để tránh chạy công cụ nặng trên chính instance đang gặp sự cố.

## 4. Ước lượng kích thước file dump

Không nên mặc định kích thước heap dump bằng đúng **-Xmx**. Kích thước thực tế phụ thuộc:

- Số lượng object và số lượng reference được ghi.
- Kích thước dữ liệu đang sống tại thời điểm dump.
- Dump chỉ object reachable hay gồm cả object unreachable.
- Định dạng và option của công cụ.
- Phiên bản JVM và metadata trong file.
- Cách nén và mức nén nếu công cụ hỗ trợ.

Một dump chỉ ghi object reachable có thể nhỏ hơn max heap đáng kể nếu live set thấp. Ngược lại, metadata và cấu trúc tham chiếu có thể khiến kích thước file khác với số heap used được hiển thị. Dump bao gồm object unreachable có thể lớn hơn dump chỉ ghi object sống.

**Cách ước lượng tốt nhất là tạo dump thử trên môi trường đại diện**, với cùng JDK, collector, cấu hình heap, workload và loại dump dự kiến. Đo kích thước lớn nhất trong một số kịch bản, bao gồm peak traffic hoặc batch lớn. Dùng kết quả đó làm cơ sở lập dung lượng, rồi bổ sung dự phòng cho biến động object graph và thao tác xử lý file.

Nếu chưa có dump mẫu, có thể dùng max heap làm mốc ban đầu để chuẩn bị storage, nhưng không xem đó là giới hạn trên bảo đảm. Cần thêm margin và xác minh bằng thử nghiệm trước khi dựa vào cấu hình đó trong production.

### Công thức lập dung lượng

Một cách ước lượng dung lượng trống cần có:

~~~text
Dung lượng trống cần có
  >= số dump đồng thời x kích thước dump lớn nhất
   + dung lượng bản sao/staging
   + phần dự phòng vận hành
~~~

Trong đó:

- **Số dump đồng thời:** số JVM hoặc replica có thể tạo dump trên cùng volume trong một sự cố.
- **Kích thước dump lớn nhất:** kích thước lớn nhất đã đo trong kịch bản đại diện.
- **Bản sao/staging:** dung lượng cần khi copy, nén hoặc giữ cả bản gốc lẫn bản đã xử lý.
- **Dự phòng vận hành:** chỗ cho log, metadata filesystem, file tạm và biến động dung lượng.

Không giả định file nén luôn nhỏ hơn một tỷ lệ cố định. Nếu giữ file gốc trong lúc tạo bản nén, hãy dự trù bản nén có thể gần bằng kích thước file gốc trong trường hợp dữ liệu khó nén.

### Ví dụ tính dung lượng

Giả sử kiểm thử đại diện cho thấy dump lớn nhất là 5,5 GiB. Một volume có thể nhận dump từ hai replica cùng lúc. Quy trình điều tra còn giữ một bản sao staging và cần 8 GiB dự phòng cho log, file tạm và khoảng trống vận hành.

~~~text
2 x 5,5 GiB + 1 x 5,5 GiB + 8 GiB
= 24,5 GiB dung lượng trống
~~~

Đây là ví dụ theo các giả định trên. Nếu mỗi replica có volume riêng, số dump đồng thời trên từng volume có thể khác. Nếu pipeline tạo nhiều bản sao hoặc nhiều pod có thể OOM cùng lúc, cần tính lại theo số file thực tế.

Nên tính theo **dung lượng trống khả dụng**, không chỉ dung lượng danh nghĩa của volume. Filesystem reservation, quota, snapshot, log và các workload khác có thể làm phần dung lượng thực dùng được thấp hơn.

## 5. Chọn nơi lưu dump

Đường dẫn dump nên được chuẩn bị trước và có vòng đời rõ ràng. Một số lựa chọn:

| Vị trí | Ưu điểm | Rủi ro/cần kiểm tra |
|---|---|---|
| Dedicated persistent volume | Tách khỏi dữ liệu ứng dụng, có thể giữ qua restart | Cần quản lý capacity, mount, quota và quyền truy cập |
| Shared network storage | Có thể gom dump từ nhiều replica về một nơi | I/O và network có thể chậm; cần kiểm tra throughput và tính nhất quán |
| Container writable layer | Dễ cấu hình ban đầu | Dữ liệu có thể mất khi container bị thay thế; dễ làm đầy ephemeral storage |
| **emptyDir** trên node | Dễ dùng cho staging ngắn hạn | Phụ thuộc ephemeral storage của node; pod bị xóa có thể mất file |
| **emptyDir** dạng memory/tmpfs | Truy cập nhanh | Dump tiêu thụ memory của node/container và có thể làm tăng nguy cơ OOM |

Với production, thường nên dùng volume chẩn đoán được quản lý riêng, có capacity và quyền truy cập xác định. Nếu dùng Kubernetes, hãy phân biệt PersistentVolumeClaim với **emptyDir** và writable layer. **emptyDir.medium: Memory** dùng tmpfs; không phù hợp để chứa heap dump nhiều GiB vì dung lượng đó có thể được tính vào memory usage của pod.

Nếu cần staging trên local disk trước khi upload, hãy bảo đảm node có đủ ephemeral storage và có quy trình chuyển file ra storage bền vững trước khi pod hoặc node bị thay thế.

Không nên lưu dump trên cùng volume nhỏ đang chứa log hoặc dữ liệu quan trọng nếu một dump có thể làm đầy volume và ảnh hưởng các thành phần khác. Tách volume giúp khoanh vùng rủi ro và đặt quota/retention riêng.

## 6. Kiểm tra filesystem trước khi sự cố xảy ra

Đừng đợi đến khi OutOfMemoryError mới kiểm tra đường dẫn. Trong lúc triển khai, hãy xác minh:

- Thư mục tồn tại trước khi JVM khởi động.
- User/group chạy JVM có quyền tạo file và ghi file.
- Mount đúng volume dự kiến, không rơi về thư mục trong container.
- Dung lượng trống đủ theo kịch bản dump đồng thời.
- Inode còn đủ nếu filesystem có giới hạn inode.
- Quota của user, project hoặc volume không thấp hơn capacity dự kiến.
- Filesystem không ở chế độ read-only.
- Storage có tốc độ ghi phù hợp để giảm thời gian dump.
- Monitoring theo dõi dung lượng và cảnh báo trước khi chạm ngưỡng.

Ví dụ trên Linux:

~~~bash
df -h /var/diagnostics/heap
df -i /var/diagnostics/heap
mount | grep diagnostics
test -w /var/diagnostics/heap
~~~

Lệnh cuối trả về mã thành công khi user hiện tại có quyền ghi thư mục. Hãy chạy kiểm tra bằng đúng user và trong đúng container/namespace mà JVM sử dụng; kiểm tra từ host có thể cho kết quả khác.

Có thể thử ghi một file nhỏ vào thư mục để xác minh mount và quyền ghi. Không cần tạo heap dump lớn chỉ để kiểm tra quyền, nhưng cần có bài thử dung lượng thực tế trên môi trường staging.

## 7. Chuẩn bị trong container và Kubernetes

Với container, đường dẫn tuyệt đối trong container không tự động là storage bền vững. Nếu dump được ghi vào writable layer, file có thể mất khi container bị xóa hoặc thay thế. Nếu pod chạy trên node có ephemeral storage giới hạn, dump có thể làm cạn dung lượng node và ảnh hưởng các pod khác.

Một cấu hình triển khai nên xác định:

1. Volume nào được mount vào thư mục dump.
2. Dung lượng PVC hoặc ephemeral storage request/limit.
3. User/group và security context cần để JVM ghi.
4. Chính sách khi nhiều pod cùng ghi.
5. Cách chuyển dump ra kho lưu trữ điều tra.
6. Retention và xóa file sau khi xác minh đã lưu an toàn.

Nếu nhiều replica dùng chung một thư mục, tên file phải duy nhất theo pod, container, PID và thời điểm. Tránh để hai tiến trình ghi vào cùng tên file. Với volume chia sẻ, kiểm tra giới hạn số kết nối, throughput và hành vi khi nhiều file lớn được ghi đồng thời.

Nếu dùng sidecar hoặc debug container để lấy dump, cần xác minh nó nhìn thấy đúng PID namespace, filesystem mount và quyền attach. Một công cụ nằm trên host nhưng không nhìn thấy PID/container namespace có thể không kết nối được với JVM.

## 8. Quyền truy cập và bảo vệ dữ liệu dump

Heap dump có thể chứa dữ liệu nhạy cảm mà ứng dụng đang giữ trong heap:

- Access token, session ID, cookie và credential.
- Dữ liệu cá nhân, địa chỉ, email hoặc thông tin giao dịch.
- Nội dung request/response và payload nghiệp vụ.
- SQL parameter, cấu hình hoặc thông tin nội bộ.
- Khóa hoặc dữ liệu nhạy cảm nếu ứng dụng giữ chúng trong object.

Vì vậy, heap dump cần được xem là dữ liệu nhạy cảm. Nên áp dụng:

- Lưu trên volume hoặc bucket có mã hóa at rest.
- Hạn chế quyền đọc theo nhóm điều tra được phê duyệt.
- Dùng TLS khi chuyển file qua mạng.
- Bật audit cho thao tác đọc, tải xuống và xóa nếu hệ thống hỗ trợ.
- Không gửi dump qua email, chat công khai hoặc kho lưu trữ không được phê duyệt.
- Đặt thời hạn lưu và xóa an toàn sau khi hoàn tất điều tra.
- Không đưa file dump vào repository hoặc artifact công khai.
- Giữ checksum và metadata mà không công khai nội dung dump.

Nếu cần chia sẻ với nhà cung cấp hoặc nhóm khác, hãy dùng kênh được tổ chức phê duyệt và xác nhận phạm vi dữ liệu được phép chuyển. Không nên mặc định dump đã an toàn chỉ vì nó là file kỹ thuật.

## 9. Lập quy trình thu thập có kiểm soát

Một quy trình incident nên ghi lại bối cảnh trước khi dump:

- Service, environment, version/build và instance/pod.
- PID JVM, JDK version, collector và các flag heap.
- Timestamp và múi giờ.
- Heap used, committed, max và post-GC occupancy gần nhất.
- GC log, allocation rate, CPU và container memory.
- Traffic, concurrency, batch hoặc sự kiện vừa xảy ra.
- Lý do cần dump và câu hỏi điều tra.

Sau đó:

1. Xác nhận volume đã mount, còn đủ dung lượng và user JVM có quyền ghi.
2. Kiểm tra không có dump khác đang ghi trên cùng volume vượt capacity.
3. Chọn instance và thời điểm có thể chấp nhận tác động.
4. Tạo dump bằng cơ chế tự động hoặc lệnh chủ động đã kiểm chứng.
5. Chờ lệnh kết thúc; không copy hoặc nén file khi JVM còn đang ghi.
6. Xác minh file tồn tại, kích thước khác 0 và thời điểm sửa đổi hợp lý.
7. Tính checksum, copy sang storage điều tra và xác minh checksum bản nhận.
8. Ghi nhận đường dẫn, kích thước, checksum, thời điểm và người thực hiện.
9. Chỉ xóa bản staging sau khi bản lưu bền vững đã được xác minh.

Không nên chạy nhiều heap dump đồng thời trên cùng JVM hoặc nhiều replica nếu chưa tính đủ tác động CPU, pause, I/O và storage. Nếu cần so sánh nhiều instance, hãy thu thập theo thứ tự hoặc giới hạn concurrency.

## 10. Xác minh dump có thể sử dụng được

Một file có đuôi **.hprof** chưa chắc là dump hoàn chỉnh. Nếu tiến trình bị kill hoặc filesystem hết dung lượng trong lúc ghi, file có thể bị cắt cụt.

Sau khi dump hoàn tất, hãy xác minh:

- Lệnh tạo dump kết thúc thành công.
- File có kích thước hợp lý so với heap và kết quả thử nghiệm trước đó.
- File không còn thay đổi kích thước.
- Checksum được tính sau khi ghi xong.
- Bản sao sau khi chuyển có checksum trùng với bản gốc.
- Công cụ phân tích có thể mở file và đọc object graph.

Nếu công cụ phân tích báo lỗi định dạng hoặc file truncated, kiểm tra log tạo dump, dung lượng filesystem, quota và việc process có bị dừng giữa chừng hay không. Không dùng một file lỗi làm bằng chứng duy nhất để kết luận object graph.

Có thể kiểm tra checksum trên Linux:

~~~bash
sha256sum incident-2026-12-04.hprof
~~~

Lưu checksum cùng metadata của incident. Khi copy qua storage khác, tính lại checksum để xác minh dữ liệu không bị thay đổi.

## 11. Quản lý retention và dọn dẹp

Heap dump thường lớn và không nên được giữ vô thời hạn trên volume ứng dụng. Cần có chính sách retention rõ ràng:

- Số dump tối đa giữ trên mỗi instance hoặc volume.
- Thời gian giữ bản staging.
- Thời hạn lưu bản đã chuyển sang kho điều tra.
- Điều kiện xóa: dump đã được xác minh, incident đã đóng và không còn yêu cầu giữ dữ liệu.
- Chủ thể chịu trách nhiệm dọn dẹp.
- Cảnh báo khi dung lượng tiến gần ngưỡng.

Không xóa file chỉ dựa trên tuổi nếu incident vẫn đang được phân tích. Ngược lại, không để dump cũ tích lũy đến khi volume đầy và lần thu thập tiếp theo thất bại.

Nếu nén file, hãy tính dung lượng tạm trong thời gian file gốc và file nén cùng tồn tại. Nếu phân tích trực tiếp trên storage dùng chung, theo dõi I/O và không để nhiều tiến trình phân tích cạnh tranh với ứng dụng đang chạy.

## 12. Các tình huống thất bại thường gặp

| Tình huống | Nguyên nhân có thể | Cách phòng ngừa |
|---|---|---|
| Không có file sau OOM | JVM không ném OOME mà bị OOM-kill; flag chưa được bật | Theo dõi cgroup OOM, xác minh startup flags và có phương án dump chủ động |
| File dump có kích thước 0 hoặc quá nhỏ | Thiếu dung lượng, lỗi ghi hoặc process bị dừng | Dự phòng capacity, theo dõi filesystem và xác minh file sau khi ghi |
| JVM không ghi được | Sai quyền, thư mục không tồn tại, mount read-only | Kiểm tra bằng đúng user và container namespace |
| Dump làm đầy volume log | Dùng chung volume không có quota | Tách volume chẩn đoán và đặt capacity riêng |
| Pod bị thay thế làm mất dump | File nằm trên writable layer hoặc ephemeral storage | Dùng persistent volume hoặc upload sau khi thu thập |
| Nhiều pod ghi đè/đụng tên file | Đường dẫn cố định dùng chung | Tạo tên duy nhất theo instance, PID và thời điểm |
| Ứng dụng bị chậm mạnh | Dump gây GC/pause và I/O lớn | Chọn thời điểm, giới hạn số dump đồng thời và kiểm thử tác động |
| Không thể mở HPROF | File bị cắt hoặc không tương thích với công cụ | Kiểm tra lệnh, checksum, JDK và phiên bản analyzer |
| Lộ dữ liệu nhạy cảm | Dump được chia sẻ hoặc lưu không kiểm soát | Mã hóa, ACL, audit, retention và kênh truyền được phê duyệt |

## 13. Ví dụ kế hoạch dự phòng cho một dịch vụ

Giả sử service có 4 replica, mỗi replica có max heap 8 GiB. Kiểm thử trên tải cao cho thấy dump reachable lớn nhất là 5,5 GiB. Sự cố có thể ảnh hưởng hai replica cùng lúc. Nhóm vận hành muốn giữ hai dump gốc và tạo một bản staging để chuyển sang kho điều tra.

Kế hoạch storage cần tính:

- Hai file dump gốc: 2 × 5,5 GiB.
- Một bản staging: 1 × 5,5 GiB.
- Dự phòng cho log, metadata, file tạm và khoảng trống vận hành: ví dụ 8 GiB.

Tổng dung lượng trống mục tiêu trong ví dụ là 24,5 GiB. Nếu quy trình tạo thêm bản nén trong lúc giữ bản gốc, cần tính thêm dung lượng cho bản nén theo kích thước thực tế hoặc giả định bảo thủ rằng nó có thể gần bằng file gốc.

Với mỗi replica có volume riêng, có thể chỉ cần chuẩn bị cho một dump trên volume đó, nhưng cần bảo đảm hai volume có thể được cấp dung lượng cùng lúc ở cấp node/storage backend. Với một volume chia sẻ, cần dự trù hai dump đồng thời và kiểm tra throughput khi hai JVM ghi cùng lúc.

Trước khi đưa kế hoạch vào production, hãy chạy thử tạo dump trên môi trường staging với cấu hình JVM tương đương. Đo thời gian tạo, kích thước, mức pause, I/O và khả năng analyzer mở file. Sau đó diễn tập cả tình huống storage gần đầy để xác minh cảnh báo và quy trình xử lý.

## 14. Checklist trước khi bật heap dump trong production

- [ ] Đã xác định tình huống cần dump và câu hỏi điều tra.
- [ ] Đã kiểm tra JDK version, cú pháp **jcmd** và tùy chọn dump.
- [ ] Đã bật **HeapDumpOnOutOfMemoryError** nếu phù hợp với chính sách vận hành.
- [ ] **HeapDumpPath** trỏ đến volume đã mount và có quyền ghi.
- [ ] Đã xác minh OOM-kill ở cấp container có thể không tạo được dump.
- [ ] Đã đo kích thước dump trên workload đại diện.
- [ ] Đã tính số dump đồng thời, bản staging và phần dự phòng.
- [ ] Volume có đủ free space, inode và quota.
- [ ] Volume không phải tmpfs dùng chung memory budget của container.
- [ ] Tên file không xung đột giữa replica và lần incident.
- [ ] Có metric/cảnh báo dung lượng và lỗi ghi.
- [ ] Có quy trình xác minh, checksum và chuyển file.
- [ ] Có kiểm soát truy cập, mã hóa và retention.
- [ ] Đã diễn tập tạo dump và mở file bằng công cụ phân tích.

Chuẩn bị heap dump không chỉ là bật một JVM flag. Cần có storage đủ chỗ, quyền ghi, khả năng giữ file qua vòng đời container, bảo vệ dữ liệu và quy trình xác minh. Khi đã thử nghiệm kích thước dump, tác động lên ứng dụng và đường chuyển file trước sự cố, đội vận hành có thể thu thập bằng chứng về memory leak đúng lúc mà không biến quá trình điều tra thành một sự cố storage mới.

