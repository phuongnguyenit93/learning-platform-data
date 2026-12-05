# Chi phí cấp phát bộ nhớ và GC đối với ngân sách CPU

CPU của một ứng dụng Java không chỉ được dùng để chạy logic nghiệp vụ. JVM còn tiêu thụ CPU để cấp phát object, khởi tạo vùng nhớ, theo dõi tham chiếu và thu hồi object không còn được sử dụng. Khi ứng dụng tạo nhiều object tạm thời, allocation rate tăng và garbage collector (GC) phải làm việc thường xuyên hơn. Kết quả có thể là CPU usage tăng, throughput giảm hoặc latency biến động dù thuật toán nghiệp vụ không thay đổi.

Vì vậy, khi lập ngân sách CPU cho runtime, cần tính cả **chi phí cấp phát và chi phí GC**. Heap là nơi chứa object, nhưng tác động của heap lên CPU phụ thuộc vào tốc độ tạo object, số object còn sống, cấu trúc object graph, collector đang dùng và tải đồng thời. Tăng heap có thể giảm tần suất một số chu kỳ GC, nhưng không tự động làm chi phí GC biến mất; giảm allocation cũng không đồng nghĩa phải tái sử dụng mọi object bằng pooling.

Bài học này thuộc phạm vi quản lý tài nguyên runtime: kết nối chi phí tính toán với heap/off-heap, vòng đời object, chỉ số JVM/container và khả năng giữ CPU trong ngân sách khi tải tăng.

## 1. Vì sao cấp phát bộ nhớ tiêu tốn CPU?

Khi chương trình tạo object bằng `new`, JVM phải cung cấp vùng nhớ phù hợp, khởi tạo object và cập nhật các cấu trúc runtime cần thiết. Với nhiều workload, đường cấp phát thông thường khá nhanh: thread có thể lấy vùng nhớ từ *Thread-Local Allocation Buffer* (TLAB) bằng cách dịch con trỏ cấp phát. Tuy nhiên, thao tác này vẫn có chi phí và không phải mọi allocation đều đi theo fast path.

Các công việc có thể tiêu thụ CPU trong quá trình cấp phát gồm:

- Kiểm tra vùng nhớ còn đủ hay cần lấy TLAB mới hoặc đi qua slow path.
- Cấp phát và khởi tạo object, bao gồm việc bảo đảm vùng nhớ có giá trị ban đầu theo quy tắc JVM.
- Cập nhật header, metadata và các cấu trúc liên quan tới object.
- Xử lý trường hợp object lớn, TLAB hết chỗ hoặc heap cần mở rộng/GC trước khi cấp phát tiếp.
- Tạo thêm áp lực lên cache CPU và băng thông bộ nhớ khi số lượng object hoặc kích thước dữ liệu lớn.

Với TLAB, nhiều allocation nhỏ có thể rất rẻ vì mỗi thread cấp phát trong vùng riêng mà không cần đồng bộ toàn cục ở mỗi lần. Nhưng khi allocation rate rất cao, tổng chi phí của hàng triệu thao tác nhỏ vẫn đáng kể. Object lớn hoặc các trường hợp không phù hợp với TLAB có thể đi qua đường cấp phát khác; hành vi cụ thể tùy JVM và collector.

Ví dụ:

```java
List<CustomerView> views = customers.stream()
        .map(customer -> new CustomerView(
                customer.getId(),
                customer.getName().trim(),
                normalizeStatus(customer.getStatus())))
        .toList();
```

Đoạn code có thể tạo `CustomerView`, chuỗi đã trim, chuỗi trạng thái đã chuẩn hóa và các object trung gian khác. Nếu xử lý hàng chục nghìn bản ghi cho mỗi request với nhiều request đồng thời, lượng allocation có thể lớn dù mỗi object riêng lẻ nhỏ.

## 2. Allocation rate và vòng đời object

### 2.1. Allocation rate là gì?

**Allocation rate** là tốc độ ứng dụng tạo bộ nhớ mới cho object, thường được biểu diễn bằng MiB/s hoặc bytes/s. Có thể ước lượng sơ bộ từ tải:

\[
R_{alloc} \approx \lambda \times A_{request}
\]

Trong đó:

- \(R_{alloc}\) là allocation rate, tính bằng byte/giây.
- \(\lambda\) là số request xử lý mỗi giây.
- \(A_{request}\) là số byte được cấp phát trung bình cho mỗi request.

Ví dụ, một API nhận 120 request/giây và mỗi request tạo trung bình 400 KiB object:

\[
120 \times 400\ \text{KiB} = 48{,}000\ \text{KiB/s}
\]

Tương đương khoảng 46,9 MiB/s. Đây là lượng bộ nhớ mới được tạo ra, không phải lượng heap còn sống sau GC. Nếu phần lớn object tồn tại rất ngắn, live set có thể nhỏ hơn nhiều so với tổng allocation trong một giây.

### 2.2. Object sống ngắn và object sống lâu

Object có vòng đời khác nhau:

- **Object sống ngắn:** object tạm thời trong parse, mapping, serialize hoặc tính toán. Nhiều object loại này có thể được thu hồi trong các chu kỳ young generation của collector phân thế hệ.
- **Object sống lâu:** cache, session, cấu hình, dữ liệu dùng chung hoặc object được giữ bởi queue. Chúng tiếp tục tồn tại qua nhiều chu kỳ và có thể được promote sang vùng quản lý object lâu sống.
- **Object bị giữ ngoài dự kiến:** object không còn cần thiết nhưng vẫn có tham chiếu từ collection, listener, static field hoặc task đang chờ. Đây có thể là dấu hiệu retention hoặc memory leak.

Collector phân thế hệ thường tận dụng thực tế rằng nhiều object chết sớm. Young collection có thể thu hồi vùng chứa object ngắn hạn hiệu quả. Object sống lâu phải được theo dõi hoặc xử lý trong các chu kỳ khác; khi live set tăng, công việc đánh dấu, cập nhật tham chiếu và thu hồi có thể tốn kém hơn. Cấu trúc generation và cách xử lý cụ thể phụ thuộc collector.

### 2.3. Allocation rate cao không đồng nghĩa heap luôn đầy

Ứng dụng có thể cấp phát hàng trăm MiB mỗi giây nhưng phần lớn object được thu hồi nhanh. Ngược lại, allocation rate không quá cao nhưng một cache giữ object lớn trong thời gian dài có thể khiến heap gần đầy.

Do đó, cần phân biệt:

| Khái niệm | Trả lời câu hỏi |
|---|---|
| Allocation rate | Ứng dụng tạo object mới nhanh đến mức nào? |
| Live set / heap after GC | Còn bao nhiêu object được giữ lại sau thu hồi? |
| Heap occupancy | Heap đang sử dụng bao nhiêu tại thời điểm đo? |
| Promotion rate | Object sống qua các chu kỳ trẻ được chuyển sang vùng lâu sống với tốc độ nào? |
| GC frequency và pause | Collector phải chạy bao thường xuyên và các pha dừng ứng dụng kéo dài bao lâu? |

Chỉ nhìn heap occupancy tại một thời điểm sẽ không giải thích đầy đủ chi phí CPU do allocation và GC.

## 3. GC tiêu thụ CPU như thế nào?

GC tìm và thu hồi vùng nhớ của object không còn reachable từ các GC root. Tùy collector, các pha có thể bao gồm xác định root, duyệt object graph, đánh dấu object sống, sao chép/evacuate object, cập nhật tham chiếu, giải phóng vùng nhớ và compact heap.

Các hoạt động này tiêu thụ CPU theo nhiều cách:

- **Tracing và marking:** duyệt đồ thị tham chiếu để xác định object còn sống.
- **Copying/evacuation:** di chuyển object sống sang vùng khác và cập nhật tham chiếu.
- **Compaction:** gom vùng nhớ để giảm phân mảnh, nếu collector thực hiện pha này.
- **Remembered set/card table:** theo dõi tham chiếu giữa các vùng hoặc generation để không phải quét toàn bộ heap trong mọi chu kỳ.
- **Reference processing:** xử lý weak, soft, phantom reference và các cấu trúc đặc biệt.
- **Concurrent work:** một số collector thực hiện một phần công việc khi application thread vẫn chạy; GC thread khi đó cạnh tranh CPU với ứng dụng.

Không phải collector nào cũng có đủ các pha trên, và tên gọi/chi phí khác nhau theo thuật toán. Một collector stop-the-world có thể dùng nhiều GC worker song song trong pause. Collector concurrent có thể giảm một số pause nhưng tiêu thụ CPU trong lúc ứng dụng đang xử lý request. Vì vậy, giảm pause time không nhất thiết đồng nghĩa giảm tổng CPU time dành cho GC.

### 3.1. Pause time và CPU time không giống nhau

- **GC pause time** là khoảng thời gian application thread bị dừng ở một pha GC.
- **GC CPU time** là lượng thời gian CPU thực sự được các GC thread sử dụng.

Nếu GC chạy song song trên nhiều core, tổng CPU time của các worker có thể lớn hơn wall-clock pause time. Nếu collector chạy concurrent, CPU của GC có thể được tiêu thụ trong khi request vẫn chạy, làm giảm phần CPU còn lại cho nghiệp vụ mà không tạo một pause tương ứng.

Do đó, không thể lấy tổng pause time rồi coi đó là toàn bộ CPU cost của GC. Cần kết hợp GC log, process/container CPU, profiler hoặc dữ liệu JFR để đánh giá cả thời gian dừng lẫn CPU tiêu thụ.

### 3.2. Tác động của GC lên ứng dụng

GC ảnh hưởng đến hiệu năng qua nhiều đường:

1. GC worker trực tiếp sử dụng CPU, giảm phần năng lực dành cho logic nghiệp vụ.
2. Stop-the-world pause làm request đang chạy tạm ngừng, có thể đẩy p95/p99 latency lên cao.
3. Khi allocation vượt tốc độ thu hồi, ứng dụng có thể phải chờ GC hoặc gặp allocation stall.
4. Concurrent GC cạnh tranh CPU và băng thông bộ nhớ với application thread.
5. Nếu CPU container bị throttling, cả ứng dụng và GC có thể hoàn tất công việc chậm hơn; collector có thể khó giữ nhịp theo tốc độ cấp phát.

Một service có thể đạt CPU usage cao do GC dù business code không thay đổi. Ngược lại, GC pause ngắn nhưng concurrent GC dùng nhiều CPU vẫn có thể làm throughput giảm.

## 4. Các yếu tố làm tăng chi phí GC

### 4.1. Allocation rate quá cao

Nhiều object được tạo liên tục khiến vùng cấp phát nhanh chóng đầy và collector phải chạy thường xuyên. Điều này thường gặp trong pipeline parse/map/serialize, xử lý JSON lớn, chuyển đổi DTO nhiều tầng, boxing không cần thiết hoặc tạo chuỗi trung gian.

### 4.2. Live set lớn

Collector phải nhận diện và giữ lại object còn sống. Live set càng lớn, lượng object cần xem xét hoặc di chuyển có thể càng nhiều. Cache không giới hạn, session tồn tại lâu, queue giữ task hoặc collection tích lũy có thể làm tăng live set.

### 4.3. Promotion pressure

Nếu object sống qua nhiều chu kỳ young GC, chúng có thể được promote sang vùng lâu sống. Promotion rate cao có thể làm old generation tăng nhanh và gây thêm chu kỳ thu hồi ở vùng này. Nguyên nhân có thể là object thực sự cần sống lâu, batch giữ dữ liệu quá lâu hoặc queue/cache giữ tham chiếu quá mức.

### 4.4. Object graph và tham chiếu phức tạp

Một số cấu trúc dữ liệu có nhiều object nhỏ, tham chiếu phân tán và collection lồng nhau. Collector có thể cần duyệt nhiều node và cập nhật nhiều tham chiếu. Cấu trúc dữ liệu còn có thể làm tăng cache miss và giảm locality của CPU.

### 4.5. Heap quá nhỏ hoặc quá lớn so với workload

- Heap quá nhỏ có thể khiến allocation nhanh chạm ngưỡng, GC diễn ra thường xuyên và ứng dụng mất thời gian chờ thu hồi.
- Heap lớn hơn có thể tạo thêm khoảng trống cho allocation và giảm tần suất một số chu kỳ. Tuy nhiên, nếu live set lớn hoặc collector cần quét nhiều vùng hơn, một số pha có thể tốn thêm thời gian/CPU. Tác động phụ thuộc collector, cấu hình và workload.
- Đặt `-Xmx` lớn không đồng nghĩa JVM lập tức sử dụng toàn bộ heap đó, nhưng cấu hình heap vẫn phải nằm trong ngân sách memory của container cùng native memory và headroom.

Không có quy tắc “heap càng lớn càng tốt” hoặc “heap càng nhỏ càng ít GC cost”. Cần đo cả allocation rate, live set, GC CPU, pause và RSS.

### 4.6. Object lớn và cấp phát ngoài TLAB

Object lớn hoặc allocation không phù hợp với TLAB có thể đi qua slow path. Với một số collector, object rất lớn có cách quản lý riêng; ví dụ G1 có khái niệm humongous object. Việc tạo nhiều object lớn có thể gây áp lực lên vùng heap đặc biệt và làm GC phức tạp hơn. Ngưỡng và hành vi phụ thuộc collector, nên hãy dùng log/profiler của JVM đang chạy để xác nhận.

## 5. Đưa allocation và GC vào ngân sách CPU

### 5.1. Chia CPU thành các nhóm chi phí

CPU của process có thể được xem theo mô hình:

\[
C_{total} = C_{business} + C_{allocation} + C_{GC} + C_{runtime} + C_{other}
\]

Trong đó:

- \(C_{business}\): CPU time cho logic nghiệp vụ.
- \(C_{allocation}\): CPU time gắn với việc cấp phát/khởi tạo object.
- \(C_{GC}\): CPU time của GC worker.
- \(C_{runtime}\): JVM, JIT, class loading và hoạt động runtime khác.
- \(C_{other}\): logging, agent, thư viện native và công việc khác trong process.

Đây là mô hình phân tích. Trong profiler, allocation và runtime có thể nằm trong call path của nghiệp vụ hoặc GC; không phải công cụ nào cũng tách được thành các nhóm độc lập. Tránh cộng hai lần cùng một CPU sample. Nếu khó tách chính xác, hãy dùng CPU time/request tổng ở steady state làm baseline rồi so sánh trước/sau khi giảm allocation.

### 5.2. Ước lượng CPU cores từ CPU time mỗi request

Ở tải ổn định, có thể ước lượng số core trung bình từ throughput và CPU time trên mỗi request:

\[
Cores_{avg} \approx \lambda \times S_{CPU,total}
\]

Trong đó \(S_{CPU,total}\) bao gồm chi phí xử lý nghiệp vụ, allocation, GC được phân bổ theo tải và runtime overhead liên quan. Nếu dùng CPU time đo trực tiếp ở cấp process, cần cộng thêm hoạt động nền phù hợp.

Nếu GC chiếm tỷ lệ \(f_{GC}\) trong tổng CPU process:

\[
C_{GC} \approx C_{total} \times f_{GC}
\]

**Ví dụ:** một instance dùng trung bình 1,5 core ở tải mục tiêu. Profiling và số liệu vận hành ước lượng GC tiêu thụ 20% CPU process:

\[
C_{GC} \approx 1.5 \times 0.20 = 0.30\ \text{core}
\]

Khoảng 0,3 core đang dành cho GC; phần còn lại phục vụ nghiệp vụ, allocation và các hoạt động runtime khác. Nếu giảm allocation làm GC CPU share giảm, phần CPU tiết kiệm có thể được dùng để tăng throughput hoặc giữ headroom. Cần đo lại ở cùng tải vì GC cost không cố định khi throughput và heap occupancy thay đổi.

### 5.3. Tính cả khoảng dự phòng

CPU limit không nên được lập bằng đúng mức CPU trung bình đo được. Cần tính tới burst, GC cycle, JIT compilation, tác vụ nền, biến động kích thước request và CPU throttling. Mức sử dụng mục tiêu phải được chọn theo latency SLO và khả năng mở rộng, không có một tỷ lệ chung cho mọi service.

Khi container gần CPU quota, GC concurrent có thể phải cạnh tranh với application thread. Nếu chỉ tăng thread pool để bù độ trễ, CPU contention có thể tăng thêm. Cần xem GC CPU, application CPU, throttling và latency trong cùng khoảng thời gian.

## 6. Đo chi phí cấp phát và GC

### 6.1. Các chỉ số cần theo dõi

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Allocation | Allocation rate, bytes/request, allocation theo class | Ứng dụng tạo bao nhiêu bộ nhớ và object nào tạo nhiều |
| Heap | Used/committed, heap after GC, live set | Dung lượng đang dùng và lượng object còn sống |
| GC | Số chu kỳ, loại chu kỳ, pause duration, thời gian các pha | Collector chạy bao thường xuyên và dừng ứng dụng bao lâu |
| GC CPU | CPU sample của GC thread, GC worker time nếu có | CPU thực tế dành cho thu hồi bộ nhớ |
| Promotion | Promotion rate, old-gen occupancy | Object sống lâu tăng nhanh đến đâu |
| Container | CPU usage, throttling, memory working set/RSS | GC và ứng dụng có bị giới hạn tài nguyên bên ngoài không |
| Service | Throughput, p95/p99, timeout và error | Tác động của allocation/GC lên người dùng |

### 6.2. GC log

Với các phiên bản HotSpot hỗ trợ unified logging (JDK 9 trở lên), có thể bật log GC trong môi trường phù hợp:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
```

Log giúp quan sát loại GC, occupancy trước/sau, thời gian pause và các pha được ghi. Tên tag và mức chi tiết có thể khác giữa các phiên bản JVM. Với JDK 8, cơ chế và tùy chọn logging khác; cần dùng tùy chọn tương ứng với phiên bản đang triển khai.

GC log chủ yếu cho biết sự kiện và thời gian theo cách collector ghi nhận. Không nên coi tổng pause là tổng CPU time của GC. Kết hợp log với CPU metric và profiling để xác định collector có đang tiêu thụ nhiều core hay không.

### 6.3. Java Flight Recorder và profiler

JFR có thể giúp xác định allocation theo class, nơi phát sinh object và các sự kiện GC. Tùy JDK/settings, các event hữu ích có thể gồm:

- `jdk.ObjectAllocationInNewTLAB`
- `jdk.ObjectAllocationOutsideTLAB`
- `jdk.GarbageCollection`
- Các event pha GC và safepoint phù hợp với phiên bản JVM.

Profiler CPU cho biết call path nào tiêu tốn CPU; allocation profiling cho biết call path nào tạo nhiều object. Kết hợp hai góc nhìn giúp phân biệt một hàm vừa tính toán nặng với một hàm tạo quá nhiều object tạm thời.

### 6.4. Đo trong điều kiện có thể so sánh

Khi so sánh hai phiên bản, giữ gần giống nhau về throughput, concurrency, kích thước dữ liệu, thời gian warm-up và giới hạn CPU/memory. Ghi nhận ít nhất:

- CPU seconds trên mỗi request hoặc mỗi message.
- Allocation bytes trên mỗi request.
- GC CPU share và GC pause distribution.
- Heap after GC và RSS/container memory.
- Throughput, p95/p99 và error rate.

Nếu throughput giữa hai lần đo khác nhau nhiều, GC frequency và allocation rate cũng thay đổi. Không nên kết luận một tối ưu làm giảm GC cost chỉ từ một lần chạy tải khác nhau.

## 7. Giảm chi phí cấp phát và GC

### 7.1. Giảm object tạm thời không cần thiết

- Tránh tạo nhiều bản sao chuỗi hoặc collection khi có thể xử lý trực tiếp dữ liệu hiện có.
- Hạn chế boxing/unboxing không cần thiết trong vòng lặp nóng.
- Chọn cấu trúc dữ liệu phù hợp với thao tác thực tế; tránh collection lồng nhau quá nhiều nếu không cần.
- Khởi tạo capacity hợp lý cho collection khi có thể ước lượng kích thước, để giảm resize và copy.
- Tránh parse hoặc serialize cùng một dữ liệu nhiều lần trong một request.
- Dùng streaming hoặc batch có giới hạn để không tạo toàn bộ object graph lớn trong heap.

Ví dụ, nếu biết gần đúng số phần tử, khởi tạo capacity giúp tránh nhiều lần mở rộng mảng nội bộ:

```java
List<CustomerView> result = new ArrayList<>(expectedCount);
for (Customer customer : customers) {
    result.add(toView(customer));
}
```

Đoạn này không loại bỏ allocation của `CustomerView`, nhưng có thể giảm allocation/copy phát sinh do resize của backing array. Tối ưu chỉ có ích nếu profiler cho thấy resize là chi phí đáng kể.

### 7.2. Giảm dữ liệu sống lâu không cần thiết

- Đặt giới hạn kích thước và TTL cho cache.
- Xóa tham chiếu tới object sau khi hoàn tất xử lý nếu scope dài hạn vẫn giữ chúng.
- Giới hạn queue và số request in-flight.
- Tránh giữ toàn bộ kết quả query khi chỉ cần xử lý theo trang hoặc batch.
- Không giữ request/response body lớn trong log hoặc context nếu không cần.

Giảm live set có thể làm GC ít phải theo dõi object sống và giảm áp lực old generation. Tuy nhiên, cần bảo đảm thay đổi không làm tăng I/O hoặc CPU nhiều hơn ở nơi khác.

### 7.3. Cẩn trọng với object pooling

Object pooling có thể giảm số lần tạo/hủy một số object đắt đỏ, nhưng với object Java nhỏ, allocation trong TLAB thường đã rất nhanh. Pool có thể gây thêm chi phí:

- Giữ object sống lâu hơn, làm tăng live set và promotion.
- Cần đồng bộ hoặc quản lý queue để lấy/trả object.
- Tạo reset logic phức tạp và nguy cơ giữ lại dữ liệu cũ.
- Làm tăng retention nếu object không được trả về pool đúng cách.
- Làm tăng CPU do contention hoặc cache locality kém.

Chỉ dùng pooling khi đo được chi phí tạo tài nguyên lớn hơn chi phí quản lý pool. Pool phù hợp hơn với tài nguyên khan hiếm hoặc có chi phí tạo kết nối/khởi tạo cao như connection, thread worker hay buffer được thư viện yêu cầu quản lý; ngay cả khi đó cũng phải giới hạn pool và vòng đời.

### 7.4. Cân nhắc cấu trúc dữ liệu và locality

Nhiều object nhỏ có thể làm tăng pointer chasing, cache miss và công việc tracing. Khi phù hợp, cấu trúc dữ liệu liên tục hơn hoặc biểu diễn dữ liệu gọn hơn có thể cải thiện cache locality và giảm số object. Ví dụ, lưu các giá trị số trong primitive array có thể tránh boxing so với collection chứa wrapper object. Đổi lại, cấu trúc mới phải được cân nhắc về khả năng đọc, bảo trì và chi phí chuyển đổi dữ liệu.

### 7.5. Không tối ưu allocation bằng cách giữ dữ liệu vô hạn

Tái sử dụng buffer hoặc cache có thể giảm allocation ngắn hạn nhưng dễ biến thành memory retention. Mọi vùng tái sử dụng cần có giới hạn kích thước, quy tắc trả lại và cách xử lý khi request bị hủy. Nếu buffer được chia sẻ giữa thread, cần kiểm soát ownership và đồng bộ.

## 8. Điều chỉnh heap và collector theo số liệu

### 8.1. Khi heap quá nhỏ

Nếu heap thường xuyên chạm ngưỡng, GC chạy dày và allocation bị stall, cần kiểm tra live set, allocation rate và giới hạn container. Nếu live set hợp lệ nhưng heap thiếu khoảng trống cho allocation burst, tăng heap có thể giảm tần suất GC. Tuy nhiên, phải bảo đảm tổng heap + native memory + headroom nằm trong memory limit.

### 8.2. Khi heap quá lớn

Heap lớn không nhất thiết làm CPU GC cao hơn trong mọi collector, nhưng có thể làm tăng lượng dữ liệu collector phải quản lý, thay đổi thời gian/nhịp chu kỳ và tăng rủi ro vượt memory limit nếu native memory cũng tăng. Cần đánh giá pause, GC CPU, occupancy và RSS thay vì chỉ nhìn `Xmx`.

### 8.3. Chọn collector theo mục tiêu

Collector khác nhau có trade-off về throughput, pause, CPU overhead và footprint bộ nhớ. Một số collector ưu tiên throughput với các pha stop-the-world; một số collector thực hiện nhiều công việc concurrent để giảm pause nhưng dùng CPU trong lúc ứng dụng chạy. Việc chọn collector phải căn cứ vào:

- Mục tiêu latency p95/p99 và pause tối đa chấp nhận được.
- Throughput và CPU quota thực tế.
- Kích thước heap và live set.
- Allocation rate và tỷ lệ object sống lâu.
- Khả năng chấp nhận thêm CPU/native memory để đổi lấy pause ngắn hơn.

Không có collector tốt nhất cho mọi workload. Thay collector hoặc tham số GC cần được load test với cùng điều kiện tải và cùng giới hạn container.

### 8.4. Tránh ép GC thủ công theo lịch

Gọi `System.gc()` thường xuyên có thể kích hoạt hoạt động thu hồi tốn kém và làm gián đoạn ứng dụng; hiệu quả còn phụ thuộc collector và cờ JVM. Không dùng gọi GC thủ công để thay thế việc kiểm soát allocation, live set hoặc leak. Chỉ cân nhắc khi có lý do rõ ràng, đã đo tác động và hiểu hành vi của môi trường chạy.

## 9. Ví dụ phân tích chi phí GC của một API

Giả sử một API xử lý 100 request/giây. Mỗi request parse JSON, ánh xạ 1.000 bản ghi sang DTO, tính toán rồi serialize response. Đo ở tải ổn định cho kết quả minh họa:

| Chỉ số | Giá trị |
|---|---:|
| Throughput | 100 request/s |
| Allocation trung bình | 600 KiB/request |
| Allocation rate | Khoảng 58,6 MiB/s |
| CPU time trung bình toàn process | 14 ms/request quy đổi |
| GC CPU share | 22% |
| CPU usage trung bình | 1,4 core |
| GC pause p99 | 35 ms |

GC CPU tương đương:

\[
1.4 \times 0.22 = 0.308\ \text{core}
\]

Đây là phần CPU trung bình dành cho GC theo tỷ lệ đo được. Nếu profiler chỉ ra phần lớn allocation đến từ DTO trung gian, chuỗi đã normalize và collection resize, nhóm phát triển có thể thử giảm các object trung gian và điều chỉnh capacity collection.

Sau thay đổi, giả sử cùng tải có allocation giảm còn 380 KiB/request, GC CPU share giảm còn 15%, CPU usage còn 1,25 core và latency p99 tốt hơn. Kết quả này gợi ý thay đổi đã giảm áp lực allocation/GC trong điều kiện thử nghiệm. Tuy nhiên, cần kiểm tra thêm live set, RSS, error rate và các workload khác để chắc rằng tối ưu không chuyển chi phí sang native memory hoặc giữ object lâu hơn.

Nếu GC CPU giảm nhưng pause p99 tăng, có thể collector đang thực hiện ít công việc concurrent hơn nhưng có pause dài hơn; phải xem cả CPU và latency. Nếu pause giảm nhưng CPU usage tăng, collector có thể dùng thêm concurrent work. Quyết định cuối cùng phải dựa trên SLO và ngân sách CPU/memory của service.

## 10. Quy trình điều tra CPU tăng do allocation/GC

### Bước 1: Xác nhận CPU tăng ở đâu

Đối chiếu process/container CPU, CPU quota, throttling và latency. Xác định CPU tăng ở application thread, GC thread hay hoạt động runtime khác bằng profiler/JFR.

### Bước 2: Đo allocation rate và live set

Ghi allocation bytes/s, allocation bytes/request, heap after GC, promotion rate và occupancy theo thời gian. Nếu allocation rate cao nhưng live set ổn định, tập trung vào object churn. Nếu live set tăng liên tục, điều tra retention/cache/queue hoặc leak.

### Bước 3: Đọc GC log

Xác định collector, loại chu kỳ, tần suất, pause duration, occupancy trước/sau và các pha đáng chú ý. Tìm allocation stall, promotion failure hoặc chu kỳ thu hồi kéo dài nếu log của collector ghi nhận.

### Bước 4: Tìm call path tạo object

Dùng allocation profiling/JFR để xếp hạng class và call path theo lượng allocation. Dùng CPU profiler để xác định chi phí thực thi. Tập trung vào đường xử lý nóng và dữ liệu có kích thước lớn.

### Bước 5: Thử một thay đổi có thể đo

Ví dụ giảm một lần mapping, giới hạn batch, thay collection, bỏ boxing hoặc giới hạn cache. Chạy lại cùng tải và so sánh CPU seconds/request, allocation bytes/request, GC CPU, pause, live set, RSS và latency.

### Bước 6: Cập nhật ngân sách

Khi có số liệu ổn định, cập nhật CPU budget bao gồm GC/runtime overhead và headroom cho burst. Nếu thay đổi workload hoặc collector, đo lại; không giữ nguyên giả định từ lần benchmark cũ.

## 11. Những nhầm lẫn thường gặp

- **“Cấp phát object luôn rất đắt.”** Fast path qua TLAB có thể rất nhanh; vấn đề thường nằm ở tổng lượng allocation, slow path, khởi tạo và áp lực GC. Hãy đo trước khi tối ưu.
- **“GC pause thấp nghĩa là GC không tốn CPU.”** Concurrent GC có thể dùng CPU trong khi request vẫn chạy.
- **“Allocation rate cao nghĩa là heap leak.”** Allocation rate đo lượng tạo mới; leak liên quan tới object bị giữ lại ngoài ý muốn.
- **“Tăng heap luôn giảm CPU GC.”** Heap lớn có thể giảm tần suất một số chu kỳ nhưng không giải quyết object churn hoặc live set lớn; tác động tùy collector.
- **“Object pooling luôn nhanh hơn new.”** Pool có thể làm tăng retention, contention và chi phí quản lý.
- **“Chỉ cần xem GC pause.”** Cần xem thêm GC CPU, allocation rate, heap after GC, throughput và container throttling.
- **“CPU tăng chắc chắn do business code.”** GC, JIT, allocation và native library cũng tiêu thụ CPU.
- **“Tăng thread sẽ xử lý được GC chậm.”** Khi CPU quota đã bão hòa, thêm thread có thể làm GC và ứng dụng cạnh tranh nhiều hơn.

## 12. Checklist đưa chi phí GC vào ngân sách CPU

- [ ] Đã đo CPU time/request hoặc CPU time/job ở tải đại diện.
- [ ] Đã đo allocation rate và allocation bytes trên mỗi request.
- [ ] Đã theo dõi heap after GC, live set và promotion rate.
- [ ] Đã phân biệt GC pause với CPU time của GC worker.
- [ ] Đã đối chiếu GC log/JFR với process CPU và container throttling.
- [ ] Đã xác định call path hoặc class tạo nhiều object bằng allocation profiling.
- [ ] Đã kiểm tra cache, queue, batch và object retention.
- [ ] Đã cân nhắc tác động của heap size và collector trong cùng giới hạn container.
- [ ] Đã kiểm chứng tối ưu bằng cùng workload, concurrency và dữ liệu.
- [ ] Đã tính GC/runtime overhead và khoảng dự phòng vào CPU budget.

Ngân sách CPU của ứng dụng Java cần phản ánh toàn bộ công việc mà process thực hiện, bao gồm cấp phát object và GC. Allocation rate cho biết tốc độ tạo bộ nhớ mới; live set cho biết lượng dữ liệu còn được giữ; GC CPU và pause cho biết chi phí thu hồi theo hai góc nhìn khác nhau. Khi các chỉ số này được đo cùng CPU, latency và giới hạn container, nhóm vận hành có thể xác định đúng nguyên nhân CPU tăng, giảm object churn hoặc retention phù hợp, rồi cập nhật ngân sách dựa trên kết quả thực tế.
