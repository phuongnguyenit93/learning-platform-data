# Tác vụ dùng nhiều CPU, tác vụ chờ I/O và lựa chọn mô hình thực thi

Một dịch vụ nhận 100 yêu cầu. Một nửa yêu cầu cần tải dữ liệu từ máy chủ khác, mỗi lần mất khoảng 200 mili giây; nửa còn lại phải phân tích một ảnh bằng hàng triệu phép toán. Nếu dùng cùng một cách tổ chức thực thi cho hai nhóm, hệ thống có thể lãng phí tài nguyên: với tác vụ **đang chờ mạng**, CPU có thể rảnh nhưng chương trình vẫn đứng đợi; với tác vụ **đang tính toán**, tăng số luồng không nhất thiết tăng số phép toán được CPU thực hiện mỗi giây.

Vì vậy, trước câu hỏi “nên dùng `async/await`, đa luồng hay đa tiến trình?”, ta cần hỏi câu cơ bản hơn: **tác vụ đang làm gì và thời gian của nó thực sự đi đâu?** CPU có đang bận tính toán, hay chương trình đang chờ đĩa, cơ sở dữ liệu, mạng, bộ tăng tốc hoặc một tài nguyên chung? Tác vụ có cần chia sẻ trạng thái không? Có bao nhiêu lõi CPU khả dụng? Độ trễ của từng yêu cầu hay tổng thông lượng mới là mục tiêu?

~~~text
Tác vụ A: tính toán nhiều                  Tác vụ B: chủ yếu chờ I/O

CPU:  [########][########][######]        CPU: [#]       [#]         [#]
Wait:                              0       Wait:    [......][.......]
          tính liên tục                        gửi     chờ mạng    đọc/parse

CPU-bound: tăng khả năng tính song song    I/O-bound: chồng lấp thời gian chờ
có thể hữu ích nếu có CPU thực              có thể hữu ích ngay trên ít lõi CPU
~~~

Sơ đồ chỉ biểu diễn bản chất hai trường hợp, không phải lịch CPU chính xác. Phần mềm thực tế thường chứa **nhiều pha**: chuẩn bị dữ liệu, gọi DB, tính toán, chờ file, mã hóa kết quả và ghi log. Mô hình phù hợp có thể là **kết hợp** luồng, tiến trình, event loop và hàng đợi có giới hạn.

Bài học **“Tác vụ dùng nhiều CPU, tác vụ chờ I/O và lựa chọn mô hình thực thi”** thuộc chương **Đồng thời và song song** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Mục tiêu là xây dựng nền tảng khoa học máy tính từ tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp, rồi kết nối những khái niệm ấy với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và bài toán thực tế. Các ví dụ dùng Python để dễ chạy thử; những kết luận về khả năng thực thi song song phải được đặt trong **ngôn ngữ, runtime và hạ tầng cụ thể**, không áp dụng máy móc cho mọi môi trường.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Phân biệt **tác vụ**, **tiến trình**, **luồng**, **coroutine**, **worker**, **lõi CPU** và **event loop**.
2. Nêu chính xác khác biệt giữa **đồng thời (*concurrency*)** và **song song (*parallelism*)**.
3. Phân loại tác vụ **CPU-bound**, **I/O-bound**, **memory-bound**, **mixed workload**, và phát hiện giới hạn ở tài nguyên chung.
4. Diễn giải thời gian CPU, thời gian chờ, độ trễ, thông lượng, độ sử dụng và số yêu cầu đang xử lý.
5. Giải thích vì sao chồng lấp thời gian chờ I/O có thể cải thiện thông lượng mà không cần thêm lõi CPU.
6. Chọn giữa **đồng bộ tuần tự**, **đa luồng**, **async/await**, **đa tiến trình**, **pool worker** và **mô hình lai** theo ràng buộc.
7. Hiểu tác động của **GIL trong CPython truyền thống**, các trường hợp thư viện native giải phóng GIL và những khác biệt giữa triển khai/runtime.
8. Biết cách viết ví dụ `asyncio`, `ThreadPoolExecutor` và `ProcessPoolExecutor` có phạm vi và xử lý kết quả rõ ràng.
9. Nhận diện **blocking call trong event loop**, **oversubscription**, overhead tạo worker, serialization và chi phí truyền dữ liệu.
10. Nhận diện và bảo vệ **bất biến trạng thái dùng chung**, kể cả race condition, lost update, deadlock và cách dữ liệu được trao đổi qua tiến trình.
11. Áp dụng **bounded concurrency**, **queue**, **backpressure**, **timeout**, **cancellation** và giới hạn tài nguyên bên ngoài.
12. Dùng mô hình **Amdahl**, ước lượng thời gian tuần tự/chồng lấp, phân tích throughput và độ trễ hàng đợi ở mức thích hợp.
13. Thiết kế phép đo có kiểm soát để chứng minh một mô hình nhanh hơn trên workload mục tiêu.
14. Lập luận mô hình thực thi cho API chờ DB, xử lý ảnh, ETL, crawler và pipeline nhiều giai đoạn.

## 2. Từ chương trình tới tác vụ: những đơn vị nào đang được lập lịch?

Từ “chạy nhiều việc cùng lúc” có thể chỉ những đối tượng rất khác nhau:

| Khái niệm | Vai trò | Mức chia sẻ thường gặp |
|---|---|---|
| **Chương trình** | Tập chỉ thị và dữ liệu cấu thành phần mềm | Chưa nhất thiết có process đang chạy |
| **Tiến trình (*process*)** | Ngữ cảnh OS quản lý, gồm không gian địa chỉ và tài nguyên | Mỗi process thường có không gian địa chỉ ảo riêng |
| **Luồng (*thread*)** | Luồng thực thi được OS/runtime lập lịch trong process | Các thread cùng process thường chia sẻ heap và tài nguyên process |
| **Coroutine / async task** | Đơn vị công việc hợp tác nhường điều khiển theo runtime | Thường chia sẻ event loop, process và bộ nhớ |
| **Worker** | Vai trò nhận/xử lý công việc; có thể là thread, process hoặc dịch vụ | Tùy kiến trúc, không phải một primitive cố định |
| **CPU core / logical CPU** | Nơi chỉ thị máy có thể được thực thi | Số logical CPU không đồng nghĩa số core vật lý độc lập |
| **Event loop** | Cơ chế điều phối callback/task và sự kiện sẵn sàng I/O | Thường chạy trên một thread, tùy runtime |
| **Queue** | Nơi lưu công việc chờ được nhận | Cần quy tắc dung lượng, thứ tự, timeout và xác nhận |

Một chương trình máy tính không chỉ có “một kiểu luồng”. Ví dụ, một API server chạy trong một container, container nằm trong VM, và VM được hypervisor lên lịch trên CPU vật lý; bên trong server có thể có một process với nhiều thread, một event loop, cùng một pool các process chuyên xử lý ảnh.

### 2.1. Process và vùng nhớ

Hai process bình thường có không gian địa chỉ riêng. Một biến Python `counter` trong process A không tự đồng bộ với biến cùng tên ở process B. Để trao dữ liệu cần cơ chế như:

- Pipe, queue hỗ trợ liên tiến trình, socket hoặc shared memory.
- File/DB/Redis/hàng đợi thông điệp với hợp đồng cụ thể.
- Serialization và giao thức xác định kiểu dữ liệu, lỗi và vòng đời.

Process isolation có thể giảm nguy cơ một lỗi ghi vùng nhớ của worker ảnh hưởng trực tiếp worker khác, nhưng không tự bảo đảm **tính đúng của dữ liệu dùng chung qua DB**.

### 2.2. Thread và chia sẻ trạng thái

Các thread của cùng process có thể đọc/sửa các đối tượng chung. Điều đó làm trao dữ liệu thuận tiện, nhưng cũng tạo khả năng tranh chấp. Một thread đang xử lý I/O có thể bị kernel cho ngủ để CPU thực hiện công việc của thread khác.

**Đa luồng** là mô hình concurrency; nó có thể hoặc không tạo **parallel execution thật** cho một workload cụ thể, tùy runtime, khóa, số CPU sẵn có và đoạn mã được thực thi.

### 2.3. Coroutine và việc chủ động nhường điều khiển

Coroutine trong một event loop thường tiếp tục chạy đến lúc nó thực hiện một điểm nhường điều khiển như `await` đối với một awaitable chưa hoàn thành. Trong lúc coroutine A chờ một kết quả I/O, loop có thể điều phối coroutine B.

Một coroutine không phải một CPU core riêng, và việc có một triệu coroutine không có nghĩa một triệu lệnh máy được xử lý **song song**. Chúng có thể ở trạng thái chờ phần lớn thời gian; mức dùng bộ nhớ và scheduler overhead vẫn tồn tại.

## 3. Đồng thời (*concurrency*) và song song (*parallelism*)

### 3.1. Đồng thời là tổ chức tiến độ của nhiều việc

**Concurrency** là khả năng tổ chức nhiều tác vụ để chúng có thể **tiến triển xen kẽ hoặc có khoảng chồng lấp**, dù phần thực thi có thể diễn ra trên một CPU tại một thời điểm.

~~~text
Một lõi CPU:
Thời gian ───────────────────────────────────────────>
Task A:    [A1]        [A2]        [A3]
Task B:         [B1]        [B2]
CPU:       A1 → B1 → A2 → B2 → A3 → ...
~~~

Một lõi chạy các đoạn của nhiều task theo lịch xen kẽ. Tính đồng thời ở đây giúp phối hợp công việc chứ không làm lõi CPU tự nhân đôi khả năng tính.

### 3.2. Song song là thực thi cùng thời điểm

**Parallelism** là nhiều phần công việc **thực thi cùng lúc trên những đơn vị xử lý khác nhau**.

~~~text
Hai lõi CPU:
Thời gian ───────────────────────────────────────────>
Core 1:   [ A1 ][ A2 ][ A3 ][ A4 ]
Core 2:   [ B1 ][ B2 ][ B3 ][ B4 ]
~~~

Nếu hai tác vụ cùng dùng nhiều CPU và độc lập, chạy trên các core thật có thể giảm thời gian hoàn thành tổng thể. Nhưng lợi ích còn bị chặn bởi phần tuần tự, chia sẻ bộ nhớ, overhead điều phối, bandwidth và giới hạn tài nguyên.

### 3.3. Một chương trình có thể vừa concurrent vừa parallel

Một web server dùng nhiều process, mỗi process chạy event loop, có thể:

- Có nhiều request đồng thời đang chờ network trong mỗi loop.
- Có nhiều process thật sự chạy song song trên nhiều core.
- Có một số request được gửi sang worker CPU-bound.
- Có những phần tuần tự như xử lý một transaction hay cập nhật một bộ đếm có khóa.

**Không phải lựa chọn nhị phân** giữa concurrency và parallelism. Chúng là hai trục thiết kế có thể kết hợp.

### 3.4. Vì sao “nhiều việc cùng lúc” có thể không nhanh hơn?

Giả sử hai hàm mỗi hàm cần 2 giây CPU thực, không phải chờ I/O, và chỉ có một lõi CPU. Tổng công việc CPU vẫn là khoảng 4 giây. Việc chuyển luồng qua lại có thể còn thêm overhead, nên **không có lợi thế tăng throughput tính toán** chỉ nhờ xen kẽ.

Ngược lại, nếu hai hàm mỗi hàm chờ 2 giây network và chỉ tốn vài mili giây CPU, chồng lấp hai khoảng chờ có thể giảm wall-clock từ khoảng 4 giây xuống gần 2 giây (nếu network/server cho phép), dù chỉ cần một lõi CPU.

## 4. Phân loại tác vụ theo nút thắt tài nguyên

### 4.1. CPU-bound: thời gian chủ yếu để tính

**CPU-bound workload** là công việc có thời gian hoàn thành/thông lượng chủ yếu bị giới hạn bởi năng lực thực thi chỉ thị CPU trong điều kiện đang xét.

Ví dụ:

- Tính một hàm toán học hàng triệu lần.
- Nén, mã hóa hoặc giải mã dữ liệu trên CPU.
- Phân tích hình ảnh bằng thuật toán CPU.
- Biến đổi một lượng lớn dữ liệu trong bộ nhớ với nhiều phép tính.
- Huấn luyện một mô hình nhỏ trên CPU (với những ràng buộc tương ứng).
- Kiểm tra một số lượng lớn ứng viên trong bài toán tổ hợp.

**Điểm cần chú ý:** một hàm Python dùng nhiều vòng lặp có thể bị giới hạn bởi interpreter overhead; một hàm native tối ưu có thể bị giới hạn bởi memory bandwidth. Cùng tên bài toán không đồng nghĩa cùng nút thắt.

### 4.2. I/O-bound: thời gian chủ yếu để đợi hoặc di chuyển dữ liệu

**I/O-bound workload** có thời gian tổng chủ yếu bị giới hạn bởi đọc/ghi, network, thiết bị hoặc hệ thống bên ngoài.

Ví dụ:

- Gọi HTTP API, chờ response từ dịch vụ khác.
- Truy vấn DB qua network.
- Đọc nhiều file từ thiết bị lưu trữ có latency cao.
- Upload/download object storage.
- Đợi queue nhận job hoặc broker xác nhận.
- Ghi log từ xa hoặc trao đổi socket.

Trong lúc một yêu cầu network đang chờ, CPU xử lý request có thể rảnh để thực hiện việc khác. Nhưng một tác vụ I/O-bound có thể vẫn có pha CPU lớn sau khi dữ liệu đến, ví dụ giải nén, parse JSON hoặc xây dựng chỉ mục.

### 4.3. Memory-bound và bandwidth-bound

Một thuật toán có thể không bị giới hạn bởi số phép tính toán học mà bởi **tốc độ truy cập RAM/cache và bandwidth**.

Ví dụ: cộng nhiều mảng rất lớn với ít phép toán mỗi phần tử. Dù thêm CPU core, tổng throughput có thể sớm chạm giới hạn memory bandwidth. Ta không nên tự động gọi mọi tác vụ “đọc dữ liệu” là I/O-bound theo nghĩa đang đợi mạng/đĩa: đọc RAM, cache misses, NUMA, SSD và network là những tầng chi phí khác nhau.

### 4.4. GPU-bound hoặc accelerator-bound

Một tác vụ sử dụng GPU có thể có pha CPU gửi lệnh và **đợi GPU hoàn thành**. CPU thấp không nhất thiết nghĩa ứng dụng đang I/O-bound thông thường; nút thắt có thể là GPU compute, GPU memory bandwidth, host-to-device transfer hoặc synchronization giữa CPU–GPU.

Việc chọn async/threads/processes cho phía host vẫn cần xem GPU runtime, streams, batch size và chính sách đồng bộ. Thêm process có thể tăng tranh chấp GPU thay vì tăng tốc.

### 4.5. Mixed workload: phần lớn ứng dụng thật

Một request điển hình:

~~~text
Receive request
      |
      v
Parse JSON (CPU)
      |
      v
Query DB (network + wait)
      |
      v
Apply business rules (CPU)
      |
      v
Write file / call API (I/O + wait)
      |
      v
Serialize response (CPU)
~~~

Không nên phân loại cả hệ thống chỉ theo một bước nổi bật. Hãy đo **tỷ lệ thời gian, số request đang chờ, mức sử dụng CPU, bandwidth và latency từng dependency**.

### 4.6. Nút thắt là thuộc tính của workload *và* môi trường

Một phép xử lý có thể CPU-bound khi dữ liệu đã ở RAM, nhưng I/O-bound khi phải tải từ remote storage; có thể chạy nhanh trên một core nhưng trở thành memory-bound khi mở rộng lên 16 core. Nút thắt **có thể chuyển nơi** khi tải, kích thước dữ liệu, phần cứng hoặc số worker thay đổi.

| Dấu hiệu quan sát | Nút thắt khả dĩ | Cần kiểm chứng |
|---|---|---|
| CPU gần bão hòa, ít chờ I/O | CPU-bound hoặc busy-wait | Per-core CPU, profiler, thuật toán |
| CPU thấp, nhiều request đang chờ DB | I/O/network/DB-bound | DB latency, pool, network, query plan |
| CPU tăng nhưng throughput không tăng khi thêm core | Contention/memory bandwidth/serial section | Lock metrics, cache misses, CPU quota |
| Memory tăng liên tục | Retention, leak, queue không giới hạn | Heap/profile, số task đang chờ |
| Nhiều thread nhưng CPU chỉ dùng khoảng một core ở CPython truyền thống | Có thể bị GIL hoặc serial work | Runtime/GIL, native library, profiler |
| p99 latency tăng mạnh dưới tải | Queueing, contention, tail of dependencies | Arrival rate, queue depth, pool wait, tracing |

Không kết luận chỉ từ một số. “CPU 100%” có thể nghĩa 100% **một core**, 100% quota container, hoặc 100% tất cả core tùy công cụ; trước hết phải hiểu **mẫu số của metric**.

## 5. Mô hình thời gian: CPU, chờ I/O, latency và throughput

Muốn chọn mô hình thực thi, trước hết phải biết ta đang **tối ưu đại lượng nào**.

### 5.1. Wall-clock time khác CPU time

- **Wall-clock time** là thời gian thực trôi qua từ khi bắt đầu tới khi kết thúc, gồm cả chờ CPU, I/O, lock, sleep, scheduler và external service.
- **CPU time** là lượng thời gian CPU đã được dùng để chạy công việc của process/thread theo cách OS đo; một process có nhiều thread chạy thật song song có thể tích lũy CPU time lớn hơn wall-clock time.
- **I/O wait** là thời gian tác vụ đang phải đợi dữ liệu/tài nguyên; nó không nhất thiết xuất hiện như một hạng mục cộng riêng trong mọi công cụ quan sát.

Một công việc có thể có wall-clock 1000 ms nhưng chỉ dùng 20 ms CPU, phần còn lại là chờ network. Công việc khác có wall-clock 1000 ms và dùng gần 1000 ms CPU trên một core. Chúng có độ trễ một yêu cầu tương tự nhưng **cách tăng throughput có thể khác hẳn**.

### 5.2. Latency và throughput

- **Latency**: thời gian xử lý một request hay một task theo góc nhìn được định nghĩa (ví dụ từ khi request đến tới lúc nhận response).
- **Throughput**: số request/task hoàn thành mỗi đơn vị thời gian, ví dụ 500 requests/giây.
- **Concurrency in flight**: số request đang được phục vụ hoặc chờ tại một thời điểm.
- **Queue length**: số request chưa được worker nhận hoặc chưa qua một bước.
- **Utilization**: tỷ lệ thời gian/công suất tài nguyên đang bận theo metric cụ thể.

Thêm concurrent requests có thể tăng throughput khi nhiều thời gian bị chờ I/O, nhưng nếu hệ thống đã bão hòa, việc tăng concurrency thường **tăng hàng đợi và latency** thay vì tăng throughput.

### 5.3. Ước lượng tuần tự và chồng lấp thời gian chờ

Giả sử \(N\) tác vụ độc lập, mỗi tác vụ cần \(c\) giây CPU và \(w\) giây chờ network, và thao tác network của chúng có thể chồng lấp mà **không gặp giới hạn tài nguyên chung**.

Thời gian tuần tự gần đúng:

\[
T_{\mathrm{serial}}\approx N(c+w).
\]

Nếu mỗi tác vụ làm toàn bộ pha CPU trước, sau đó mới đợi I/O, và có thể khởi động các pha chờ đồng thời, một ước lượng lịch xử lý đơn giản là:

\[
T_{\mathrm{overlap}}\approx Nc+w,
\]

khi chỉ có một CPU thực thi các pha CPU; ước lượng này giả định **pha chờ của tác vụ cuối bắt đầu sau phần CPU của tác vụ cuối**. Đây **không phải cận dưới tổng quát**: nếu mỗi tác vụ có nhiều pha CPU trước/sau I/O thì có thể chồng lấp một phần CPU với thời gian chờ của tác vụ khác, dẫn tới lịch nhanh hơn ước lượng. Mặt khác, contention, queue và setup có thể làm lịch thực tế chậm hơn. Một cận dưới thô hơn với CPU không thực thi song song là `max(Nc, c+w)` khi mỗi task có một đường quan trọng dài `c+w` và tổng tải CPU là `Nc`.

Ví dụ \(N=10\), \(c=0{,}005\) giây và \(w=0{,}2\) giây:

- Tuần tự: khoảng \(10(0{,}005+0{,}2)=2{,}05\) giây.
- Có thể chồng lấp chờ: thời gian gần phần chờ chung 0,2 giây cộng lượng CPU nhỏ và overhead.

Không cam kết 10 lần nhanh hơn: dịch vụ phía ngoài có thể giới hạn 3 kết nối, rate limit, hoặc mất thời gian tăng theo số request đồng thời.

### 5.4. Amdahl: giới hạn phần tuần tự khi tăng song song

Nếu một công việc có tỷ lệ \(s\) không thể song song hóa và phần còn lại có thể chia đều lý tưởng cho \(P\) đơn vị xử lý, **định luật Amdahl** cho giới hạn tốc độ tăng lý tưởng:

\[
S(P)\le \frac{1}{s+\frac{1-s}{P}}.
\]

Ví dụ nếu \(s=0{,}2\):

\[
S(4)\le \frac{1}{0{,}2+0{,}8/4}=2{,}5.
\]

Ngay cả khi \(P\) tăng rất lớn, phần tuần tự khiến mức tăng tốc không vượt khoảng \(1/s=5\) theo mô hình này. Trong thực tế, overhead chia việc, truyền dữ liệu, đồng bộ và memory contention thường làm kết quả thấp hơn cận lý tưởng.

**Amdahl không phải công thức áp trực tiếp để dự đoán việc chồng lấp network I/O**: nó mô tả bài toán tính toán có phần song song hóa. Với I/O, phải xét mức đồng thời và giới hạn của hệ thống bên ngoài.

### 5.5. Không nhầm “khối lượng công việc” với “số tác vụ”

Một tác vụ xử lý 100 triệu phần tử có thể khó chia đều; 100 tác vụ xử lý một triệu phần tử mỗi tác vụ có thể dễ chia nhưng mỗi lần gửi công việc qua process/network tốn overhead. Kích thước đầu vào, phần có thể chia, số lần trao đổi và kích thước kết quả là những biến số quan trọng hơn **chỉ đếm số task**.

### 5.6. Little's Law và hàng đợi

Với một hệ thống **ổn định** ở trạng thái trung bình phù hợp, định luật Little nói rằng:

\[
L=\lambda W,
\]

trong đó \(L\) là số công việc trung bình trong hệ thống, \(\lambda\) là tốc độ công việc hoàn thành/đến trung bình ở trạng thái ổn định, \(W\) là thời gian ở trong hệ thống trung bình.

Ví dụ, nếu hệ thống xử lý ổn định 100 request/giây và mỗi request tồn tại 0,2 giây từ lúc vào tới lúc ra, trung bình có khoảng 20 request in flight.

**Hệ quả:** số request đang chờ không phải “miễn phí”. Nếu throughput đã bị giới hạn, tăng số in-flight có thể tăng thời gian chờ, dùng thêm RAM và kéo p99 latency lên cao. Little's Law không tự khẳng định tăng concurrency sẽ tăng throughput; nó giúp kiểm tra sự phù hợp giữa **mức đồng thời, tốc độ và thời gian**.

## 6. Các mô hình thực thi: bản đồ lựa chọn

Trước khi đi sâu vào thư viện, hãy so sánh về nguyên tắc:

| Mô hình | Điểm mạnh thường thấy | Chi phí/rủi ro | Thường phù hợp |
|---|---|---|---|
| **Tuần tự, đồng bộ** | Đơn giản, ít đồng bộ, dễ debug | Không chồng lấp chờ I/O | Tool nhỏ, tác vụ ngắn, khởi đầu đo đạc |
| **Nhiều thread OS** | Có thể chồng lấp blocking I/O, chia sẻ dữ liệu thuận tiện | Race/lock/deadlock, stack/scheduler overhead | I/O client đồng bộ, một số tính toán native |
| **Async event loop** | Nhiều lượt chờ I/O mà không cần một thread cho mỗi task | Blocking call làm nghẽn loop; cần async-compatible API | Network server/client, nhiều socket |
| **Nhiều process** | Tách address space; có thể tận dụng nhiều lõi CPU với interpreter độc lập | Start/IPC/serialization/memory overhead | CPU-bound, isolation hoặc tính toán batch |
| **Thread/process pool** | Tái sử dụng worker, giới hạn số lượng | Queue có thể đầy, pool contention | Nhiều task cùng dạng |
| **Pipeline/queue** | Phân pha CPU/I/O, backpressure, mở rộng từng tầng | Thêm buffer, trạng thái và lỗi hệ thống | ETL, media processing, event handling |
| **GPU/accelerator** | Song song dữ liệu/hardware chuyên dụng | Transfer/batching/driver, contention | Workload phù hợp GPU |

**Chú ý:** đây là những xu hướng, không phải công thức “async luôn tốt nhất cho network” hoặc “process luôn nhanh nhất cho CPU”. Runtime, thư viện native, cấu trúc dữ liệu và giới hạn bên ngoài có thể đảo chiều lựa chọn.

### 6.1. Khi tuần tự là lựa chọn đúng

Nếu chỉ có ba file nhỏ cần đọc một lần ở startup, thời gian tạo pool và quản lý lỗi có thể lớn hơn thời gian xử lý. Một hàm đơn giản:

~~~python
def compute_total(items: list[int]) -> int:
    return sum(items)
~~~

đã thể hiện chính xác ý định. Không cần tạo một process riêng để cộng vài số nếu không có yêu cầu mở rộng hoặc isolation cụ thể.

**Bắt đầu với baseline tuần tự** cho phép đo lợi ích thật của mô hình phức tạp về sau.

### 6.2. Một task có thể gồm nhiều bước khác bản chất

Một API xử lý file upload có thể:

1. Chờ bytes đến qua network → I/O-bound.
2. Giải nén → có thể CPU-bound.
3. Chạy OCR hoặc mô hình ML → có thể CPU/GPU-bound.
4. Lưu kết quả vào DB → I/O-bound.
5. Trả response → I/O-bound.

Việc chọn **event loop ở lớp HTTP** và **process pool ở pha tính toán** không mâu thuẫn: ta dùng các mô hình ở đúng ranh giới của từng loại công việc.

## 7. Luồng (*threads*): phù hợp khi cần chồng lấp blocking I/O

### 7.1. Blocking call là gì?

Một **blocking call** giữ luồng đang gọi ở trạng thái chưa thể tiếp tục cho tới khi có sự kiện/kết quả hoặc timeout. Ví dụ một hàm HTTP đồng bộ có thể chờ socket/response; OS có thể không cho thread đang chờ dùng CPU trong khoảng ấy.

Nếu chương trình chỉ có một thread làm mọi việc tuần tự, thời gian chờ làm **cả luồng xử lý chính** không nhận việc mới. Dùng nhiều thread có thể cho các request khác tiến triển.

### 7.2. `ThreadPoolExecutor` cho tác vụ chờ

~~~python
from concurrent.futures import ThreadPoolExecutor
import time


def fetch_simulated(item_id: int) -> tuple[int, str]:
    # Chỉ mô phỏng I/O: sleep nhường CPU khi đang chờ.
    time.sleep(0.2)
    return item_id, f"data-{item_id}"


def run_in_threads(ids: list[int]) -> list[tuple[int, str]]:
    with ThreadPoolExecutor(max_workers=5) as pool:
        # map trả kết quả theo thứ tự input; các công việc có thể chạy chồng lấp.
        return list(pool.map(fetch_simulated, ids))


if __name__ == "__main__":
    result = run_in_threads(list(range(10)))
    assert len(result) == 10
    print(result[:2])
~~~

Với 10 tác vụ ngủ 0,2 giây và 5 worker, **giới hạn lý tưởng về các đợt chờ** là khoảng hai đợt, tức gần 0,4 giây cộng overhead, thay vì khoảng 2 giây nếu chạy lần lượt. Đây **không phải benchmark của network thật**; `sleep` mô phỏng tác vụ chờ mà không tạo tải server, rate limit hay truyền dữ liệu.

### 7.3. Vì sao không tăng số thread vô hạn?

Mỗi thread có overhead quản lý, stack, scheduling, context switch, lock contention và tác động tới bộ nhớ. Nếu tạo một thread cho mỗi request không giới hạn, dưới tải lớn có thể cạn tài nguyên.

Pool giúp giới hạn worker, nhưng **không tự giới hạn số job chờ nếu nguồn nộp việc không có backpressure**. Cần quan sát queue depth và giới hạn số job đang gửi hoặc lưu, không chỉ `max_workers`.

### 7.4. Thread chia sẻ RAM nên cần kiểm soát trạng thái

~~~python
shared_results: list[str] = []


def worker(value: str) -> None:
    shared_results.append(value)
~~~

Việc có nhiều thread cùng thấy list là một lợi thế về chia sẻ dữ liệu; nhưng không được suy mọi thao tác phức hợp trên list đều an toàn. Nếu kết quả phải có **thứ tự xác định**, hoặc cần thao tác đọc–kiểm tra–ghi nguyên tử, phải thiết kế ownership, lock, queue hoặc trả kết quả qua future để tránh phụ thuộc thời điểm chạy.

Một hướng giảm chia sẻ mutable là **mỗi worker trả giá trị**, main thread gom kết quả từ các future theo quy tắc rõ ràng.

### 7.5. Thread tốt cho network nhưng thư viện phải thread-safe

Một HTTP client, database connection hoặc session object có thể **không được phép sử dụng đồng thời từ nhiều thread**. Nhiều worker dùng chung object không bảo đảm đúng chỉ vì Python cho phép tham chiếu nó.

Cần đọc hợp đồng của thư viện: một connection có dùng được đa luồng không? Có cần pool và mỗi thread mượn lease riêng? Có giới hạn kết nối tới DB không? Có thể đọc phản hồi theo stream sau khi worker trả connection không?

## 8. GIL và CPU-bound Python: điều đúng và những ngoại lệ

### 8.1. Global Interpreter Lock trong CPython truyền thống

Trong **CPython có GIL** (một cấu hình phổ biến), GIL giới hạn việc nhiều thread cùng thực thi **Python bytecode** trong một interpreter tại cùng một thời điểm. Vì vậy, nếu hai thread cùng chạy vòng lặp Python thuần CPU-bound, chúng thường **không tận dụng hai lõi đồng thời để chạy bytecode**; đôi khi còn chậm hơn do overhead.

Ví dụ CPU-bound:

~~~python
def count_matches(limit: int) -> int:
    count = 0
    for value in range(limit):
        if value % 7 == 0 and value % 11 == 0:
            count += 1
    return count


assert count_matches(100) == 2
~~~

Chạy hai lời gọi độc lập của hàm này qua thread trên một runtime CPython có GIL **không phải** cách mặc định để nhân đôi tốc độ tính toán Python. Không cần chạy thử để xác nhận nguyên lý, nhưng đo thực tế vẫn cần khi tối ưu hóa.

### 8.2. GIL không có nghĩa thread vô ích

GIL có thể được giải phóng khi thread chờ I/O hoặc trong một số thư viện native có cơ chế giải phóng GIL khi làm việc. Do đó:

- Thread vẫn có lợi khi **chồng lấp I/O chờ**.
- Một số thao tác native/extension có thể chạy tính toán song song.
- Những thư viện số có thể tự có thread pool bên trong.
- Hiệu năng phải được đo theo thư viện và cấu hình thật.

Không lấy câu “Python có GIL” để suy mọi ứng dụng Python dùng thread đều không có parallelism.

### 8.3. Không áp kết luận CPython cho mọi runtime

Một số triển khai hoặc cấu hình Python có mô hình threading khác. CPython cũng có các hướng cấu hình **free-threaded** ở những phiên bản hiện đại khi được xây dựng và chạy theo chế độ thích hợp. Vì thế:

**Hãy xác định phiên bản, bản build, triển khai và đặc tính thư viện** trước khi khẳng định một đoạn Python có thể hoặc không thể chạy bytecode song song. Những ví dụ của bài dùng CPython có GIL như một **trường hợp phổ biến để hiểu tradeoff**, không phải định luật ngôn ngữ Python bất biến qua mọi thời kỳ.

### 8.4. GIL không thay thế lock cho bất biến nghiệp vụ

Một đoạn mã:

~~~python
if stock["P01"] >= 1:
    stock["P01"] -= 1
    confirm_order()
~~~

có nhiều bước logic. Không được dùng GIL làm lý do bỏ qua kiểm soát trạng thái, vì giữa các bước có thể xảy ra xen kẽ, I/O, callback hoặc chuyển sang môi trường chạy khác. Đặc biệt, nhiều **process** và các **máy chủ** cùng ghi database thì GIL trong một interpreter hoàn toàn không thể bảo vệ dữ liệu chung.

### 8.5. Native library cũng có giới hạn song song

Nếu NumPy hoặc thư viện native dùng đa luồng nội bộ để làm phép toán lớn, rồi ứng dụng lại tạo nhiều worker thực thi cùng phép toán, tổng số native threads có thể vượt số core hữu hiệu. Kết quả là **oversubscription**, tranh chấp CPU, cache và memory bandwidth.

Trước khi thêm process/thread ở ngoài, cần hiểu thư viện có **internal parallelism** không và giới hạn thread/pool bên trong thế nào.

## 9. Process: dùng nhiều interpreter/không gian địa chỉ để xử lý CPU

### 9.1. Vì sao process phù hợp CPU-bound trong CPython có GIL?

Mỗi worker process thường có interpreter và không gian địa chỉ riêng; nếu OS cấp nhiều CPU core thực, các worker có thể thực thi đoạn mã CPU-bound **thật sự song song** mà không bị một GIL chung trong cùng interpreter.

**Đổi lại:** tạo process tốn thời gian/bộ nhớ, và truyền đối số/kết quả qua process boundary cần IPC hoặc serialization. Với bài toán quá nhỏ, overhead có thể lấn át phần CPU tiết kiệm được.

### 9.2. `ProcessPoolExecutor`

~~~python
from concurrent.futures import ProcessPoolExecutor


def count_matches(limit: int) -> int:
    count = 0
    for value in range(limit):
        if value % 7 == 0 and value % 11 == 0:
            count += 1
    return count


def run_cpu_jobs(limits: list[int]) -> list[int]:
    with ProcessPoolExecutor(max_workers=4) as pool:
        return list(pool.map(count_matches, limits))


if __name__ == "__main__":
    workloads = [1_000_000, 1_500_000, 2_000_000, 2_500_000]
    results = run_cpu_jobs(workloads)
    print(results)
~~~

**Điều kiện thực hành:** ví dụ được tổ chức thành script với guard `if __name__ == "__main__":` để worker process có thể khởi tạo an toàn theo cơ chế spawn/forkserver thích hợp. Trong môi trường notebook, REPL hoặc ứng dụng đóng gói khác, importability của hàm và cấu hình multiprocessing có thể cần chú ý thêm. Không giả định mọi hệ điều hành có cùng phương thức tạo process.

### 9.3. Chi phí serialization

Đối số và kết quả được truyền qua process boundary có thể phải serialize/deserialize (ví dụ pickle trong nhiều API multiprocessing của Python). Nếu một task chỉ cộng mười số nhưng cần truyền một cấu trúc dữ liệu vài trăm megabyte, việc truyền dữ liệu có thể đắt hơn phép tính.

Không phải mọi kiểu object đều gửi được qua process pool. Closure, socket/file handle, lock hoặc object do thư viện tạo có thể không pickle được hoặc không có nghĩa khi copy sang process khác.

### 9.4. Chia việc đủ lớn (*task granularity*)

Nếu tạo 1 triệu task, mỗi task tính một phép cộng, số lần scheduling, queueing và IPC khổng lồ. Một chiến lược thường tốt hơn:

1. Chia tập đầu vào thành các chunk đủ lớn.
2. Mỗi process xử lý nhiều phần tử liên tục.
3. Trả **kết quả gọn** như một tổng hoặc thống kê.
4. Gộp kết quả ở coordinator.

Ví dụ:

~~~python
def count_multiples_in_range(bounds: tuple[int, int]) -> int:
    start, stop = bounds
    return sum(1 for n in range(start, stop) if n % 7 == 0)


def chunks(start: int, stop: int, chunk_size: int):
    for left in range(start, stop, chunk_size):
        yield left, min(left + chunk_size, stop)


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    ranges = list(chunks(0, 1_000_000, 100_000))
    with ProcessPoolExecutor(max_workers=4) as pool:
        total = sum(pool.map(count_multiples_in_range, ranges))

    assert total == (1_000_000 - 1) // 7 + 1
~~~

Ở đây mỗi worker nhận một cặp số nguyên nhỏ, xử lý 100.000 phần tử trong process, rồi trả một số nguyên: **đầu vào/kết quả truyền qua IPC nhỏ so với lượng tính toán**.

### 9.5. Process không tự giải quyết concurrency correctness

Nếu nhiều process cùng ghi tệp hoặc một bảng DB, chúng có thể gây **race condition trên nguồn dữ liệu chung**. Isolation về bộ nhớ process không có nghĩa một tài nguyên ngoài process được bảo vệ.

Ngoài ra, một process pool cần chính sách timeout, cancellation, crash recovery và xác định liệu kết quả của task đang lỗi đã gây tác dụng phụ hay chưa. **Retry tác vụ chỉ đọc/tính toán thuần** thường đơn giản hơn retry tác vụ thanh toán hoặc cập nhật số dư.

## 10. Async event loop: chồng lấp công việc chờ mà không cần một thread cho mỗi request

**Lập trình bất đồng bộ** dùng một mô hình trong đó tác vụ có thể **tạm dừng có chủ đích** trong lúc chờ điều kiện hoặc I/O, để event loop chạy tác vụ khác. Nó đặc biệt hữu ích khi có **nhiều socket hoặc kết nối** chủ yếu đang chờ.

### 10.1. `async def` tạo coroutine, chưa tự chạy song song

~~~python
import asyncio


async def delayed_value(name: str, seconds: float) -> str:
    await asyncio.sleep(seconds)
    return f"{name}:done"


async def main() -> None:
    values = await asyncio.gather(
        delayed_value("A", 0.2),
        delayed_value("B", 0.2),
        delayed_value("C", 0.2),
    )
    print(values)


if __name__ == "__main__":
    asyncio.run(main())
~~~

Lời gọi hàm định nghĩa bằng `async def` tạo coroutine object. `await asyncio.gather(...)` sắp xếp các coroutine để tiến triển đồng thời trong event loop; `asyncio.sleep` tạm dừng coroutine mà không chặn toàn bộ thread loop.

Trong điều kiện lý tưởng, ba khoảng ngủ 0,2 giây **chồng lấp nhau**, nên wall-clock gần 0,2 giây cộng overhead, không phải 0,6 giây. Đây là **mô phỏng chờ**, chưa đo HTTP thật.

### 10.2. Coroutine không phải background thread tự động

~~~python
async def work() -> int:
    return 42


async def example() -> None:
    result = work()          # Chỉ tạo coroutine object.
    number = await result    # Bây giờ coroutine được thực thi theo event loop.
    assert number == 42
~~~

Nếu gọi `work()` rồi bỏ qua coroutine không await hoặc không schedule, thân hàm có thể **không được thực thi**, và runtime có thể cảnh báo coroutine chưa được await.

Với `asyncio.create_task(...)`, coroutine được schedule để loop chạy. Nhưng tác vụ cần **owner** theo dõi, await kết quả hoặc hủy khi thích hợp; không nên tạo task rồi quên mất lỗi hoặc lifecycle.

### 10.3. I/O thực sự cần API bất đồng bộ phù hợp

Một HTTP client có phương thức kiểu `await client.get(url)` chỉ có lợi khi chính thư viện kết hợp với event loop, không chặn loop trong lúc chờ I/O. Không thể chỉ đổi chữ ký từ `def` sang `async def` mà biến mọi thư viện đồng bộ thành non-blocking.

Một số framework hỗ trợ chạy blocking I/O trong thread pool; khi đó ứng dụng cần biết số thread, giới hạn pool, timeout và đặc tính thread-safe của client bên trong.

### 10.4. Vì sao async hợp với nhiều socket?

Trong mô hình async I/O event-driven, kernel/runtime thông báo khi một socket sẵn sàng đọc/ghi hoặc khi thao tác I/O đã hoàn tất. Event loop không cần giữ một thread riêng bị block cho mỗi kết nối; nó chuyển task khi có sự kiện.

Điều này có thể giảm overhead thread khi có rất nhiều kết nối phần lớn nhàn rỗi. Nhưng mỗi connection/task vẫn cần file descriptor, buffer, trạng thái và bộ nhớ; server phía ngoài vẫn có giới hạn kết nối.

### 10.5. Async không tự làm CPU-bound chạy đa lõi

~~~python
async def compute_bad(n: int) -> int:
    # Không có await bên trong vòng tính toán.
    total = 0
    for i in range(n):
        total += i * i
    return total
~~~

Dù có `async def`, đoạn CPU-bound này không chủ động nhường điều khiển trong suốt vòng lặp. Nếu chạy trên một event loop một thread, nó có thể **giữ loop**, khiến các coroutine I/O khác không được resume đúng lúc.

Chèn `await asyncio.sleep(0)` vào vài chỗ có thể giúp nhường **quyền điều phối**, nhưng **không tạo thêm lõi CPU** và có thể làm tổng CPU work chậm hơn vì overhead. Đối với CPU-bound nặng, thường cân nhắc process/native extension/accelerator theo điều kiện thực tế.

### 10.6. Async và thread là hai cách khác nhau để chồng lấp chờ

| Khía cạnh | Thread + blocking I/O | Async coroutine + non-blocking I/O |
|---|---|---|
| Đơn vị phục vụ nhiều việc | Nhiều OS threads | Nhiều coroutine trên loop |
| Chờ I/O | Thread có thể bị block/ngủ, OS chạy thread khác | Coroutine await, loop chạy task khác |
| Điểm chuyển ngữ cảnh | OS/runtime lập lịch, có thể xảy ra nhiều nơi | Thường ở điểm await/callback rõ, nhưng có runtime/OS effects |
| Thư viện phù hợp | Blocking APIs, thread-safe clients | Async-compatible APIs |
| Overhead | Stack/scheduler/lock của threads | Coroutine state, event loop, descriptor/buffer |
| Chia sẻ bộ nhớ | Có, cần đồng bộ | Có, vẫn cần bảo vệ bất biến qua await |
| CPU-heavy Python trên một interpreter có GIL | Không kỳ vọng scale bytecode theo cores | Không kỳ vọng scale bytecode theo cores |
| Điểm khó | Race, lock, deadlock, pool limit | Blocking loop, task lifecycle, cancellation, unawaited work |

Không có một ngưỡng số kết nối duy nhất áp dụng cho mọi hệ thống để “phải chuyển sang async”. Đo mức tải và kỹ năng vận hành cũng quan trọng.

## 11. Blocking event loop: lỗi nhỏ nhưng ảnh hưởng lớn

### 11.1. `time.sleep` khác `asyncio.sleep`

~~~python
import asyncio
import time


async def bad_wait() -> None:
    time.sleep(0.2)          # Chặn thread đang chạy event loop.


async def good_wait() -> None:
    await asyncio.sleep(0.2) # Nhường loop để task khác tiến triển.
~~~

Trong một event loop một thread, nếu gọi `bad_wait` giữa nhiều task, nó có thể khiến **các task khác không được chạy** cho tới khi sleep kết thúc. Trong khi đó `good_wait` cho phép chồng lấp chờ.

Điều cần hiểu là **tính chặn của lời gọi**, không chỉ tên hàm.

### 11.2. Blocking HTTP/DB call trong hàm async

~~~python
# Giả mã:
async def bad_handler():
    response = blocking_http_client.get("https://example.test/data")
    return response.text
~~~

Nếu `get` là lời gọi blocking và chạy trên thread event loop, request đó có thể làm loop ngừng phục vụ những task khác trong lúc chờ.

Phương án thường xét:

- Dùng **async HTTP client** thật với await/timeout.
- Đưa blocking call vào một **thread pool có giới hạn**.
- Nếu là tính toán nặng, chuyển sang **process pool** hoặc worker chuyên trách.
- Xem lại số kết nối/timeout/điều kiện retry; không tăng vô hạn.

### 11.3. Offload một hàm blocking sang thread

~~~python
import asyncio
import time


def blocking_lookup(item_id: int) -> str:
    time.sleep(0.2)          # Tượng trưng cho thư viện blocking I/O.
    return f"item-{item_id}"


async def main() -> None:
    values = await asyncio.gather(
        asyncio.to_thread(blocking_lookup, 1),
        asyncio.to_thread(blocking_lookup, 2),
    )
    print(values)


if __name__ == "__main__":
    asyncio.run(main())
~~~

`asyncio.to_thread` chạy hàm đồng bộ trong một thread của executor thích hợp thay vì chặn loop. Nó phù hợp với nhiều tác vụ **blocking I/O**; đối với Python CPU-bound trong CPython có GIL, nó không phải cơ chế mặc định để tăng hiệu năng đa lõi.

**Giới hạn quan trọng:** Hủy coroutine đang await `to_thread` không nhất thiết dừng ngay hàm đồng bộ đang chạy trong thread. Nếu hàm giữ connection hoặc ghi DB, cần chính sách timeout/cancellation và owner của tài nguyên phù hợp, không giả định hủy `await` làm tác dụng phụ biến mất.

### 11.4. Offload không có nghĩa mở rộng vô hạn

Ngay cả khi event loop không bị block, một thread pool quá lớn có thể cạn RAM và chiếm nhiều connection DB; một process pool quá lớn có thể oversubscribe CPU. Điều cần kiểm soát là **độ rộng của mọi tầng**: số request, tác vụ đang chạy, pool, DB connections, hàng đợi, API rate limit.

## 12. Bounded concurrency: chồng lấp vừa đủ, không làm ngập tài nguyên

Nếu có 100.000 URL, không nên tự động mở 100.000 kết nối HTTP và tạo 100.000 task cùng lúc. Ngoài hạn chế OS/file descriptors, phía server có thể có rate limit và memory của ứng dụng có thể tăng đột biến.

### 12.1. Semaphore giới hạn số thao tác hoạt động

~~~python
import asyncio


async def fetch_simulated(
    item_id: int,
    semaphore: asyncio.Semaphore,
) -> tuple[int, str]:
    async with semaphore:
        await asyncio.sleep(0.1)  # Mô phỏng I/O.
        return item_id, "ok"


async def main() -> None:
    semaphore = asyncio.Semaphore(3)
    results = await asyncio.gather(
        *(fetch_simulated(i, semaphore) for i in range(10))
    )
    print(len(results))


if __name__ == "__main__":
    asyncio.run(main())
~~~

`Semaphore(3)` cho phép tối đa ba task ở **vùng được bảo vệ** cùng lúc theo loop và phạm vi semaphore đó. Nó không tự giới hạn số coroutine được tạo trong `gather`; trong ví dụ vẫn tạo 10 công việc. Với hàng triệu phần tử, cần **producer/consumer có hàng đợi và số worker hữu hạn** hoặc cách nộp job theo batch.

### 12.2. Semaphore không phải rate limiter hoàn chỉnh

Giới hạn “tối đa 3 request in flight” khác “tối đa 3 request mỗi giây”. Semaphore bảo vệ số thao tác đồng thời, nhưng nếu mỗi request kết thúc trong 10 ms, nó có thể cho rất nhiều request mỗi giây.

Nếu API có quota 100 request/phút, cần **rate limiter** dựa trên thời gian/token/permit theo hợp đồng. Có thể cần kết hợp:

- Concurrency limit để bảo vệ số kết nối.
- Rate limit để tuân thủ chính sách provider.
- Retry/backoff khi lỗi tạm thời.
- Timeout cho request.
- Queue bound để tránh tích lũy vô hạn.

### 12.3. Hàng đợi hữu hạn và worker cố định

~~~python
import asyncio


async def worker(
    queue: asyncio.Queue[int],
    results: list[int],
) -> None:
    while True:
        item = await queue.get()
        try:
            # I/O giả định; trong bài toán thật có thể await client.get(...).
            await asyncio.sleep(0.01)
            results.append(item * 2)
        finally:
            queue.task_done()


async def run_pipeline(items: range) -> list[int]:
    queue: asyncio.Queue[int] = asyncio.Queue(maxsize=20)
    results: list[int] = []
    workers = [asyncio.create_task(worker(queue, results)) for _ in range(4)]

    try:
        for item in items:
            await queue.put(item)       # Đợi nếu queue đã đầy.
        await queue.join()              # Đợi tất cả item được task_done.
    finally:
        for task in workers:
            task.cancel()
        await asyncio.gather(*workers, return_exceptions=True)

    return results


if __name__ == "__main__":
    data = asyncio.run(run_pipeline(range(100)))
    assert sorted(data) == [x * 2 for x in range(100)]
~~~

Đây là một mô hình **producer tạo việc, bốn worker xử lý, queue tối đa 20 phần tử đang chờ**. `await queue.put(...)` sẽ chờ khi queue đầy, nên producer không tăng backlog vô hạn trong queue.

Nhưng cần đọc rõ những giới hạn:

- `results.append(...)` trong ví dụ chạy trên một event loop một thread và chỉ append sau một await, không yêu cầu thứ tự kết quả đúng thứ tự input; kết quả được so sánh bằng `sorted`.
- Nếu worker ném lỗi, mẫu đơn giản trên **không tự báo lỗi về producer** và có thể đánh dấu task_done mà không lưu kết quả. Một chương trình production cần supervisor/lỗi tập trung, retry có giới hạn và chính sách thất bại.
- Cancellation/timeout xảy ra trong lúc worker đang xử lý có thể cần cơ chế **requeue/ack**; `task_done` chỉ nói một item đã được đánh dấu hoàn tất theo API queue, không chứng minh tác dụng nghiệp vụ thành công.
- `queue.maxsize` giới hạn **item đang chờ trong queue**, không giới hạn tổng mọi object đã được tải vào `items` hay các kết quả đang lưu trong list.
- Nếu đưa task tới DB/network thật, còn cần pool và quota của dependency.

### 12.4. Backpressure là tín hiệu “bên nhận không theo kịp”

**Backpressure** là việc làm cho bên tạo việc chậm lại hoặc tạm dừng khi downstream không đủ khả năng xử lý. Không chỉ là “có queue”: queue không giới hạn có thể che giấu quá tải trong một khoảng ngắn rồi dẫn đến OOM.

~~~text
Producer → [queue bounded] → workers → DB/API
             ▲        │
             └─ đầy ──┘
        producer phải chờ/throttle
~~~

Hệ thống phân tán còn cần những cơ chế như trả HTTP 429/503, điều chỉnh consumer rate, giới hạn số message chưa ack, lưu bền công việc hoặc đưa vào dead-letter queue tùy hợp đồng.

### 12.5. Tại sao timeout là một phần của chọn mô hình?

Một task I/O chờ vô hạn có thể chiếm connection, semaphore permit, memory và slot worker vô thời hạn. Khi thiết kế I/O-bound, phải quy định:

- Connection timeout, read timeout, total request deadline.
- Tác vụ hết hạn được retry hay báo lỗi?
- Hủy thao tác có đảm bảo đóng connection/giải phóng semaphore?
- Có tác dụng phụ nào đã thực hiện trước khi timeout?
- Retry có gây **hiệu ứng nghiệp vụ trùng** không?

Async giúp thao tác chờ không chiếm CPU, **không tự làm một request chờ vô hạn trở nên vô hại**.

## 13. Pipeline nhiều giai đoạn: chọn mô hình riêng cho từng pha

Một hệ thống đọc ảnh từ object storage, biến đổi ảnh, ghi metadata vào DB có thể có ba pha với nút thắt khác nhau:

~~~text
                 I/O-bound               CPU-bound                 I/O-bound
     ┌──────────────────┐    ┌────────────────────────┐    ┌─────────────────┐
     │ Download images  ├───>│ Decode/transform/image│───>│ Persist results │
     │ async / I/O pool │    │ process/native workers │    │ async / DB pool │
     └──────────────────┘    └────────────────────────┘    └─────────────────┘
                Queue A, bounded           Queue B, bounded
~~~

Thay vì chọn một model cho toàn chương trình, có thể dùng:

- **Async** để nhận nhiều lượt network chờ.
- **Process pool** để xử lý CPU-bound Python thuần hoặc native workers khi có lợi.
- **Async DB client hoặc thread pool blocking I/O** để ghi dữ liệu.
- **Queue hữu hạn** để tránh downloader tạo 10 GB ảnh trong RAM khi CPU xử lý không kịp.
- **Storage tạm bền hoặc object store** khi dữ liệu quá lớn để giữ toàn bộ trong memory.

### 13.1. Độ rộng pipeline bị quyết định bởi pha chậm nhất

Nếu download cung cấp 200 ảnh/giây nhưng biến đổi CPU chỉ xử lý 20 ảnh/giây, queue A sẽ tăng khoảng 180 ảnh/giây khi không giới hạn. Tăng số downloader không tăng throughput cuối, chỉ làm nhanh hơn việc tích tụ backlog.

Cần tối ưu **bottleneck stage** hoặc điều chỉnh upstream bằng backpressure. Nếu downstream là DB chỉ ghi 10 ảnh/giây, khi tối ưu CPU lên 100 ảnh/giây, **nút thắt sẽ chuyển sang DB**.

### 13.2. Pipeline có thể cải thiện throughput mà không giảm latency một item

Nếu một ảnh cần 0,2 giây tải, 0,5 giây CPU và 0,1 giây lưu, latency đơn ảnh vẫn có thể gần 0,8 giây (chưa kể queue). Nhưng khi các giai đoạn hoạt động chồng lấp trên nhiều item và có tài nguyên độc lập, hệ thống có thể hoàn thành ảnh mới với khoảng cách nhỏ hơn 0,8 giây.

Không nhầm **thông lượng pipeline** với **độ trễ từng item**; đôi khi throughput tăng trong khi latency end-to-end tăng vì queue.

### 13.3. Cấp phát memory phải gắn với dung lượng queue

Nếu mỗi ảnh giải nén thành buffer 20 MiB và queue giữ tối đa 100 ảnh, riêng payload có thể cần khoảng 2 GiB bộ nhớ (chưa tính overhead, bản sao và task đang chạy). Cần tính:

\[
M_{\mathrm{queue}}\approx Q\cdot B,
\]

với \(Q\) là số phần tử đang nằm trong queue và \(B\) là kích thước trung bình mỗi phần tử. Nếu kích thước ảnh biến động, cần giới hạn theo **tổng số byte**, không chỉ số item.

### 13.4. Dữ liệu lớn và IPC

Giữa hai process, việc gửi cả ảnh giải nén lớn có thể tốn serialization/copy. Một số phương án giảm chi phí:

- Chuyển **đường dẫn/file ID** hoặc ID object storage thay cho buffer quá lớn.
- Dùng shared memory hoặc memory-mapped file với hợp đồng ownership/synchronization rõ.
- Xử lý một chunk đủ lớn trong cùng worker trước khi gửi kết quả.
- Gửi kết quả gọn như checksum, thống kê hoặc metadata.

Không có phương án nào miễn phí: shared memory tăng rủi ro race và trách nhiệm thu hồi; chuyển file ID có thể tăng I/O; chunk quá lớn có thể gây mất cân bằng giữa worker.

### 13.5. Phân tán qua hàng đợi không tự bảo đảm đúng một lần

Nếu pipeline dùng message broker để chia việc giữa nhiều máy, việc consumer crash sau khi ghi DB nhưng trước khi xác nhận message có thể khiến message được giao lại. Nhiều hệ thống cung cấp **at-least-once delivery** ở những cấu hình nhất định. Ứng dụng cần **idempotency key**, transaction/atomic check, deduplication hoặc thiết kế bù trừ theo nghiệp vụ.

“Dùng nhiều worker” không tự có nghĩa xử lý đúng một lần; concurrency model và delivery semantics phải được phân biệt.

## 14. Độ đúng khi chạy đồng thời: dữ liệu chung và bất biến

Lựa chọn mô hình thực thi không chỉ là bài toán tốc độ. Một chương trình nhanh hơn nhưng **cập nhật sai số dư hoặc tồn kho** là một chương trình sai.

### 14.1. Race condition: kết quả phụ thuộc lịch xen kẽ

Giả sử một tài khoản có số dư 1.000 và hai tác vụ cùng muốn rút 700:

~~~text
Task A                          Task B
---------------------------     ---------------------------
Đọc balance = 1000              Đọc balance = 1000
Kiểm tra >= 700: đúng           Kiểm tra >= 700: đúng
Dự định ghi balance = 300       Dự định ghi balance = 300
Ghi balance = 300               Ghi balance = 300
Báo rút thành công              Báo rút thành công
~~~

Số dư cuối 300 không âm, nhưng hai giao dịch cùng báo thành công cho tổng 1.400 đã được rút. **Bất biến nghiệp vụ** không được giữ, dù mỗi task thực hiện các bước hợp lý khi nhìn riêng lẻ.

### 14.2. Khóa phải bao toàn bộ chuyển trạng thái

Với dữ liệu trong một process và nhiều thread cùng tuân thủ cùng lock:

~~~python
from threading import Lock


class InMemoryWallet:
    def __init__(self, initial: int) -> None:
        if type(initial) is not int or initial < 0:
            raise ValueError("initial phải là số nguyên không âm")
        self._balance = initial
        self._lock = Lock()

    def withdraw(self, amount: int) -> bool:
        if type(amount) is not int or amount <= 0:
            raise ValueError("amount phải nguyên dương")

        with self._lock:
            if self._balance < amount:
                return False
            self._balance -= amount
            return True

    def balance(self) -> int:
        with self._lock:
            return self._balance


wallet = InMemoryWallet(1000)
assert wallet.withdraw(700)
assert not wallet.withdraw(700)
assert wallet.balance() == 300
~~~

Khóa bảo vệ **đọc–kiểm tra–ghi**, không chỉ bước ghi. Nếu mọi truy cập vào trạng thái nội bộ đều đi qua API tuân thủ lock, nó có thể giữ bất biến của **instance trong cùng process**.

Nhưng `threading.Lock` không tự bảo vệ hai **process** khác nhau hoặc hai server cùng ghi database. Với số dư nằm trong DB, cần transaction hoặc một thao tác nguyên tử phù hợp tại **nguồn sự thật chung**.

### 14.3. Thread-safe khác process-safe và distributed-safe

| Cấp phạm vi | Ví dụ trạng thái | Cơ chế thường xem xét |
|---|---|---|
| Trong một coroutine không chia sẻ mutable state | Biến cục bộ trong lời gọi | Hợp đồng và vòng đời task |
| Nhiều coroutine trong một event loop | Dictionary mutable chung | Không await giữa thao tác cần nguyên tử, hoặc dùng `asyncio.Lock` theo scope |
| Nhiều thread cùng process | Object/list/counter chung | Threading lock, queue, atomic primitive phù hợp |
| Nhiều process cùng host | Shared memory/file | Multiprocessing synchronization hoặc thiết kế IPC |
| Nhiều process/server | Database, cache phân tán | DB transaction, compare-and-swap, distributed protocol |
| Nhiều hệ thống ngoài | Thanh toán, email, broker | Idempotency, event/transaction boundaries, reconciliation |

Đừng dùng một primitive ở cấp thấp rồi tuyên bố giải quyết **mọi cấp**. Một `asyncio.Lock` không tự bảo vệ một bản ghi DB được hai server cập nhật; một transaction DB cũng không tự bảo vệ một list Python dùng chung mà code sửa ngoài DB.

### 14.4. Async vẫn có race giữa các điểm `await`

Trong event loop một thread, một đoạn code không await thường chạy đến khi nó nhường quyền điều khiển theo mô hình coroutine. Nhưng nếu thao tác gồm một lần đọc, một `await`, rồi ghi lại dữ liệu, một task khác có thể xen vào.

~~~python
import asyncio


async def unsafe_increment(state: dict[str, int]) -> None:
    observed = state["count"]
    await asyncio.sleep(0)    # Task khác có thể chạy tại đây.
    state["count"] = observed + 1


async def demo() -> None:
    state = {"count": 0}
    await asyncio.gather(
        unsafe_increment(state),
        unsafe_increment(state),
    )
    print(state["count"])      # Có thể chỉ là 1, không phải 2.


if __name__ == "__main__":
    asyncio.run(demo())
~~~

Đây là một ví dụ về **lost update**; hai coroutine có thể cùng đọc 0 trước khi ghi 1. Tính đúng không đến từ việc “async chỉ có một thread”.

Nếu cần chuyển trạng thái nguyên tử qua `await`, một lựa chọn trong cùng event loop là dùng `asyncio.Lock`:

~~~python
async def safe_increment(
    state: dict[str, int],
    lock: asyncio.Lock,
) -> None:
    async with lock:
        observed = state["count"]
        await asyncio.sleep(0)
        state["count"] = observed + 1
~~~

Trong ví dụ này, hai task dùng **cùng lock** không thể cùng vào critical section ở cùng thời điểm. Nhưng cần tránh giữ lock trong một thao tác I/O rất dài nếu không bắt buộc, đồng thời tránh deadlock giữa nhiều khóa.

### 14.5. Chia dữ liệu theo owner thay cho khóa chung

Một mô hình khác là **một owner xử lý mọi message cập nhật**:

~~~text
Task A ──request/update──┐
Task B ──request/update──┼──> Queue ──> Single owner ──> State
Task C ──request/update──┘
~~~

Nếu tất cả cập nhật đi qua một owner và owner xử lý tuần tự, việc giữ bất biến có thể đơn giản hơn nhiều thread cùng ghi object. Tuy nhiên đây vẫn là một giới hạn thông lượng của owner; cần xử lý lỗi, backlog, restart và tính bền nếu message đại diện cho giao dịch quan trọng.

Mô hình actor/message passing hữu ích khi quyền sở hữu dữ liệu rõ, nhưng **không tự bảo đảm đúng** nếu có nhiều owner cùng cập nhật một nguồn ngoài, hoặc message được xử lý lặp.

### 14.6. Deadlock, starvation, livelock

- **Deadlock:** hai hay nhiều task chờ tài nguyên do nhau giữ, không tiến triển.
- **Starvation:** một task chờ rất lâu vì tài nguyên/lượt chạy luôn dành cho task khác.
- **Livelock:** các task liên tục thay đổi trạng thái/nhường nhau nhưng không hoàn thành công việc hữu ích.

Ví dụ deadlock do thứ tự khóa:

~~~text
Thread A: lock X → đợi lock Y
Thread B: lock Y → đợi lock X
~~~

Biện pháp: thứ tự lấy khóa nhất quán, vùng khóa đủ nhỏ, tránh callback/I/O bất ngờ dưới khóa, timeout/quan sát khi phù hợp. **Timeout không thay thế bất biến**; nó chỉ tạo đường thoát và cơ hội phục hồi.

## 15. Giao tiếp giữa process: chia sẻ ít hơn nhưng phải trao đổi rõ hơn

### 15.1. Object không tự chia sẻ chỉ vì tên giống

~~~python
counter = 0
~~~

Nếu hai process độc lập đều tạo biến `counter` này, mỗi process thường có một bản trạng thái của riêng mình. Một process tăng counter không tự thay đổi counter ở process kia.

Cơ chế **fork** có thể khởi tạo process con từ snapshot trạng thái parent theo hệ điều hành, nhưng không có nghĩa hai bên tiếp tục sửa cùng object Python thông thường. Với **spawn**, worker được khởi tạo theo cơ chế khác. Không nên dựa vào chi tiết khởi tạo để trao đổi mutable state.

### 15.2. Process pool ưu tiên tác vụ thuần

Một hàm:

~~~python
def sum_squares(bounds: tuple[int, int]) -> int:
    start, stop = bounds
    return sum(i * i for i in range(start, stop))
~~~

nhận dữ liệu nhỏ và trả kết quả gọn; **không cần chia sẻ mutable state**. Điều này làm phép tính dễ chia, retry và kiểm thử.

Ngược lại, một task cần sửa list chung liên tục có thể phải dùng shared memory/lock hoặc IPC nhiều lần, làm mất lợi ích song song.

### 15.3. Queue liên tiến trình và thông điệp

Một mô hình producer/consumer qua `multiprocessing.Queue`:

~~~text
Coordinator process
    │ send job payload
    v
Inter-process queue
    │ deserialize / receive
    v
Worker process ──compute──> result queue / future
~~~

Ưu điểm là một contract thông điệp có thể hạn chế chia sẻ state và làm owner của kết quả rõ. Nhược điểm là serialization, copy/IPC, queue lifecycle, lỗi worker và kích thước payload.

Với data lớn, có thể trao **chỉ dẫn tới dữ liệu** (file ID, offset, shared memory handle), nhưng phải bổ sung hợp đồng về quyền truy cập, đồng bộ và thời điểm thu hồi.

### 15.4. Shared memory giúp giảm copy nhưng không xóa race

Hai process có thể cùng truy cập một vùng shared memory thông qua cơ chế OS và thư viện thích hợp. Việc không copy buffer có thể tiết kiệm thời gian/bộ nhớ nhưng làm phát sinh yêu cầu:

- Ai tạo, ai hủy/unlink vùng shared memory?
- Ai được đọc hoặc ghi, theo định dạng nào?
- Khi writer thay dữ liệu, reader nhìn snapshot hay dữ liệu đang cập nhật?
- Có cần lock/semaphore/atomic version counter?
- Nếu một process chết giữa chừng, trạng thái được khôi phục thế nào?

Shared memory là một cách đổi **chi phí copy** lấy **độ phức tạp ownership và synchronization**. Không nên dùng chỉ vì mọi thao tác copy đều bị xem là xấu.

### 15.5. Bài toán dữ liệu dùng chung ở DB

Nếu cả process A và process B cùng xử lý đơn hàng ở DB, biến Python độc lập không ngăn hai bên cùng xác nhận một đơn. Cần một điều kiện kiểu:

~~~sql
UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = :order_id
  AND status = 'PENDING';
~~~

Sau đó phải kiểm tra **số hàng được cập nhật** trong transaction/contract DB phù hợp. Nếu ghi nhiều bảng, cần thêm giao dịch bảo đảm nhất quán. Một update thành công không tự có nghĩa gửi thông báo email chỉ một lần; cần thêm ranh giới idempotency và event delivery.

### 15.6. Khi nào tách process vì độ tin cậy, không vì tốc độ?

Có những lý do chọn process riêng:

- Cô lập thư viện native không ổn định.
- Hạn chế bộ nhớ/CPU của từng loại tác vụ qua OS/container.
- Restart worker bị lỗi mà không dừng process nhận request.
- Chạy workload có lifetime/secret/quyền riêng.
- Tránh một đoạn CPU-heavy giữ event loop HTTP.

Các lý do này có giá trị dù có chỉ một core CPU và **không đạt speedup tính toán**. Mô hình thực thi còn là quyết định về **failure isolation và vận hành**.

## 16. Worker count, CPU quota và giới hạn phần cứng thực

### 16.1. “Máy có 16 CPU” chưa chắc có 16 CPU sử dụng được

Một process trong VM/container có thể thấy số logical CPU khác **quota CPU thực sự được cấp**. Ví dụ host có 32 logical CPU nhưng container bị giới hạn tương đương 2 CPU, nên chạy 16 process CPU-bound có thể gây throttling và context switching thay vì 8 lần nhanh hơn.

Cần quan sát:

- CPU affinity/cpuset hoặc quy tắc scheduler.
- Cgroup CPU quota và throttling.
- Số vCPU của VM cùng mức contention tại hypervisor.
- Processors mà thư viện native được phép dùng.
- Memory limit và NUMA topology.

**Số worker tối ưu không suy từ `os.cpu_count()` một mình** trên mọi nền tảng.

### 16.2. Worker cho CPU-bound

Một điểm bắt đầu thực nghiệm là đặt số worker CPU-bound gần số CPU **hiệu dụng** mà workload có thể sử dụng, rồi đo. Nhưng đây không phải công thức chung:

- Nếu task dùng nhiều RAM/memory bandwidth, ít worker hơn có thể tốt.
- Nếu mỗi process spawn thêm native threads, worker quá nhiều gây oversubscription.
- Nếu cần dành CPU cho web server/OS, không nên chiếm hết quota cho batch workers.
- Nếu task có phần I/O đáng kể, số worker tối ưu có thể lớn hơn số core.
- Nếu tác vụ rất ngắn, overhead pool/queue có thể khiến tuần tự nhanh hơn.

### 16.3. Worker cho I/O-bound

Có thể cần **nhiều request in flight hơn số core** vì phần lớn đang chờ. Nhưng mức phù hợp do:

- Số kết nối tối đa của client/pool.
- Quota/rate limit của API ngoài.
- Khả năng phục vụ của DB.
- Memory mỗi request và queue depth.
- Timeout và tail latency dưới tải.
- Tác dụng phụ khi retry.

Mô hình thread hay async cần **giới hạn hữu hiệu** ở những tầng này.

### 16.4. Oversubscription của CPU

Giả sử server có 8 core hiệu dụng. Một process pool tạo 8 worker; mỗi worker gọi thư viện số tự mở 8 native threads. Hệ thống có thể tạo tới hàng chục worker threads cạnh tranh 8 core.

Kết quả có thể:

- CPU context switches nhiều hơn.
- Cache locality kém hơn.
- Memory bandwidth contention.
- Tail latency tăng.
- Không tăng throughput và thậm chí giảm.

Có thể điều chỉnh **số process × số native thread mỗi process**, pinning hoặc chia workload theo khối. Điều kiện tối ưu phải đo thay vì mặc định “càng nhiều thread càng nhanh”.

### 16.5. False sharing và locality

Trong tính toán đa lõi, các worker cập nhật những biến khác nhau nhưng nằm gần nhau trong cùng cache line có thể gây **cache-coherence traffic** không cần thiết (*false sharing*). Một chương trình cũng có thể chậm vì dữ liệu phân tán trong RAM, quá nhiều random accesses hoặc truy cập NUMA xa.

Đây là lý do **CPU-bound không đồng nghĩa chỉ tăng core là xong**. Cách tổ chức dữ liệu, chunking và memory access patterns có thể có tác động lớn.

### 16.6. CPU-bound tác động đến dịch vụ I/O chung

Nếu một API dùng một process/loop để phục vụ request, một tác vụ CPU-bound dài giữ loop sẽ làm tăng latency của các request chỉ muốn chờ/nhận dữ liệu. Có thể:

- Dời tác vụ CPU nặng sang worker process.
- Tách service CPU-heavy khỏi API nhận request.
- Hạn chế số job CPU và ưu tiên phản hồi nhanh.
- Dùng queue/batch để tránh request path chờ quá lâu.
- Chỉ đo đạc để xác định bottleneck rồi mới tăng worker.

Đừng giải quyết bằng cách tăng vô hạn process/web worker: điều đó có thể làm DB pool và bộ nhớ bị bão hòa.

## 17. Xử lý lỗi, cancellation và vòng đời worker

Concurrency làm tăng số trạng thái trung gian: một số task đang chạy, một số hoàn tất, một số lỗi, một số chưa bắt đầu. **Kết quả cần được thu thập và tài nguyên cần được thu hồi** theo một hợp đồng nhất quán.

### 17.1. Future có ba câu hỏi quan trọng

Với một `Future` hoặc task:

1. Công việc đã hoàn tất hay chưa?
2. Nếu hoàn tất, **giá trị trả hoặc ngoại lệ** là gì?
3. Nếu bị hủy hoặc timeout, công việc có **thật sự ngừng tác dụng phụ** chưa?

Không nên chỉ “fire and forget” rồi không bao giờ đọc kết quả/ngoại lệ.

### 17.2. `as_completed` giúp xử lý kết quả sẵn trước

~~~python
from concurrent.futures import ThreadPoolExecutor, as_completed


def square(value: int) -> int:
    return value * value


def main() -> None:
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(square, i) for i in range(5)]
        results = [future.result() for future in as_completed(futures)]
    assert sorted(results) == [0, 1, 4, 9, 16]


if __name__ == "__main__":
    main()
~~~

`as_completed` trả future theo thứ tự **hoàn tất**, không nhất thiết theo thứ tự input. Truy cập `future.result()` làm ngoại lệ worker được đưa ra ở phía caller; cần policy nếu một worker lỗi nhưng các task khác vẫn chạy.

### 17.3. Hủy future không nhất thiết dừng task đang chạy

Trong `concurrent.futures`, hủy một future thường chỉ thành công nếu công việc **chưa bắt đầu**. Không thể giả định một thread đang gọi blocking API sẽ ngừng tức thì chỉ vì caller timeout.

Với process, dừng cưỡng bức worker có thể làm mất phần việc đang xử lý và để lại tác dụng phụ ngoài (ví dụ đã gửi request thanh toán). Cần phân biệt **hủy chờ kết quả** và **hủy thao tác thực tế**.

### 17.4. Structured concurrency

Ý tưởng của **structured concurrency**: task con được gắn vòng đời với một scope/owner, và khi scope kết thúc phải thu nhận kết quả hoặc hủy/đợi tác vụ con theo hợp đồng.

~~~python
import asyncio


async def fetch_simulated(i: int) -> str:
    await asyncio.sleep(0.01)
    return str(i)


async def main() -> None:
    async with asyncio.TaskGroup() as group:
        tasks = [
            group.create_task(fetch_simulated(i))
            for i in range(5)
        ]

    # Khi thoát TaskGroup thành công, task con đã hoàn tất.
    assert [task.result() for task in tasks] == ["0", "1", "2", "3", "4"]


if __name__ == "__main__":
    asyncio.run(main())
~~~

Ví dụ cần Python có `asyncio.TaskGroup`. Khi một task lỗi, TaskGroup có cơ chế hủy các task còn lại và báo lỗi nhóm theo hợp đồng; phải xử lý khi áp dụng vào sản phẩm.

### 17.5. Retry: phù hợp hay nguy hiểm?

- **Tác vụ thuần** tính tổng từ input bất biến: retry thường đơn giản nếu không có side effect.
- **HTTP GET** có thể retry có điều kiện, nhưng vẫn cần timeout/rate limit/cache semantics.
- **Ghi DB, thanh toán, gửi email, đặt hàng**: retry có thể lặp tác dụng; cần idempotency key, transaction hoặc cơ chế trạng thái rõ.
- **Tác vụ xử lý file output**: cần quy định file tạm, rename/commit và làm gì nếu writer chết giữa chừng.

Async/thread/process không tự quyết định retry có an toàn hay không; đó là **hợp đồng thao tác và trạng thái**.

### 17.6. Graceful shutdown

Khi service bị yêu cầu dừng:

1. Ngừng nhận công việc mới.
2. Cho các tác vụ đang chạy cơ hội hoàn tất hoặc hủy theo deadline.
3. Đóng/kết thúc kết nối, release semaphore/lock/lease.
4. Ghi nhận trạng thái công việc cần retry.
5. Thu nhận ngoại lệ và metric về task chưa hoàn tất.

Một thread/process/task bị bỏ quên có thể tiếp tục giữ tài nguyên sau khi request mà nó phục vụ đã kết thúc. Bài toán lifecycle cần được thiết kế song song với mô hình concurrency.

### 17.7. Timeout không phải rollback

Nếu task gửi lệnh ghi DB rồi caller timeout, tác vụ bên ngoài có thể **đã được commit** dù caller chưa nhận response. Khởi chạy lại job với một ID mới có thể tạo trùng. Cần kiểm tra trạng thái nghiệp vụ, idempotency hoặc reconciliation; không thể suy timeout = thao tác chưa chạy.

## 18. I/O-bound không phải chỉ là “chờ mạng”: DB, disk, pool và rate limit

Hai ứng dụng đều có CPU thấp nhưng có thể cần giải pháp khác nhau: một ứng dụng chờ response HTTP, ứng dụng khác chờ DB lock, ứng dụng khác lại đọc file trên SSD gần hết bandwidth.

### 18.1. Gọi HTTP qua network

Thời gian một HTTP request có thể gồm:

~~~text
DNS lookup → TCP/TLS connection → send request → server queue
    → server processing → response transfer → JSON parse
~~~

Những phần **đợi mạng và server** có thể chồng lấp giữa các request nếu client, server và mạng cho phép. Nhưng:

- Mở connection mới mỗi request có thể đắt; connection pooling có thể hữu ích.
- Server có thể hạn chế concurrent connections, requests/second hoặc request body size.
- TLS và JSON parse vẫn cần CPU.
- Network bandwidth, flow control và timeout có thể thành bottleneck.
- Những request phụ thuộc kết quả của request trước **không thể song song hóa tùy ý**.

Một async HTTP client phù hợp có thể chồng lấp nhiều lượt chờ, nhưng **không biến server chậm thành server nhanh**.

### 18.2. DB connection pool và lock wait

Một truy vấn DB có thể chậm vì:

1. Query plan không hiệu quả và thực hiện nhiều công việc CPU/I/O ở DB.
2. Thiếu chỉ mục, quét bảng lớn hoặc đọc storage chậm.
3. Đang chờ lock từ transaction khác.
4. Client đang chờ một connection từ pool.
5. Network RTT hoặc server queue lớn.
6. Serialization/deserialization nhiều dữ liệu.

Nếu chỉ tăng async concurrency ở client, đôi khi còn làm DB nhiều request đồng thời hơn và **tăng contention**, dẫn tới p99 xấu hơn.

### 18.3. Connection pool không tương đương số request

Giả sử HTTP layer có 200 request in flight nhưng DB pool chỉ có 10 connection. Tối đa khoảng 10 request có thể dùng connection DB cùng lúc trong mô hình đơn giản; phần còn lại sẽ chờ, chưa kể transaction giữ connection lâu.

Chọn `max_workers=200` hoặc tạo 200 coroutine không có nghĩa DB xử lý 200 query song song. Cần đo:

- Thời gian chờ để mượn connection.
- Thời gian query thực tế.
- Số connection đang dùng/tối đa.
- Thời gian transaction giữ lock.
- Queue depth của DB và tài nguyên server.

Tăng connection pool vô hạn không tự giúp query nhanh; có thể làm server DB thiếu RAM/CPU.

### 18.4. Disk I/O và page cache

Đọc file có thể được phục vụ từ **page cache trong RAM** hoặc từ thiết bị lưu trữ; hai trường hợp có chi phí khác nhau. Với SSD/NVMe, thực thi nhiều I/O đồng thời có thể tăng throughput đến mức queue depth phù hợp, nhưng không có chuyện thêm 10.000 task đọc cùng một ổ làm throughput tăng vô hạn.

Một số ngôn ngữ/runtime không cung cấp **async file I/O thực sự không chặn** cho mọi loại file trên mọi OS. Một thư viện `async_read_file` có thể dùng thread pool dưới nền, chứ không nhất thiết dùng đúng cùng cơ chế event loop socket. Cần hiểu thư viện và platform.

### 18.5. Các tác vụ I/O nối tiếp do phụ thuộc dữ liệu

Nếu bước B cần ID được trả từ bước A:

~~~text
A: create_order() ── trả order_id ──> B: submit_payment(order_id)
~~~

không thể chạy B độc lập với A chỉ để tăng parallelism mà vẫn giữ đúng đặc tả. Có thể chồng lấp **những đơn hàng độc lập**, nhưng **quan hệ phụ thuộc trong từng đơn** vẫn phải được giữ.

### 18.6. Caching và batching có thể quan trọng hơn concurrency

Nếu server chậm vì truy vấn DB lặp lại, dùng cache có policy hợp lệ hoặc gom nhiều truy vấn thành batch có thể giảm work hiệu quả hơn tạo thêm worker.

Ví dụ thay vì xử lý 100 item và gọi 100 lần truy vấn riêng, một truy vấn batch có thể giảm round-trip. Nhưng cần xét:

- Giới hạn kích thước batch/SQL.
- Dữ liệu stale và invalidation cache.
- Quyền truy cập/tenant isolation.
- Cách ghi lỗi từng phần.
- Memory của kết quả batch.

**Tối ưu mô hình thực thi không thay tối ưu lượng công việc phải làm.**

### 18.7. I/O không có nghĩa side effect được retry tùy ý

Một tác vụ chờ response từ ngân hàng hoặc dịch vụ tạo đơn có thể **đã thành công ở phía server** trước khi client timeout. Retry mù có thể tạo thanh toán trùng. Chọn async hay thread chỉ thay cách chương trình **đợi**; không thay semantics của giao dịch bên ngoài.

## 19. Đo và chẩn đoán: bằng chứng trước khi tối ưu

Cách chọn mô hình tốt phải dựa trên quan sát: CPU core nào bận, thread nào chờ, request nào nằm trong queue, dependency nào có p99 cao.

### 19.1. Một mô hình đo lường nhiều lớp

~~~text
Client observed latency
├─ Network tới server
├─ Admission / queue / rate limiter
├─ Application execution
│  ├─ CPU compute/serialization
│  ├─ Wait for lock/semaphore
│  ├─ Wait for pool/worker
│  ├─ DB/network/storage calls
│  └─ Result handling
└─ Response transfer
~~~

Không nên gọi một request “CPU-bound” chỉ vì toàn bộ latency lớn, hoặc “I/O-bound” chỉ vì CPU của một process thấp. CPU thấp có thể là do task chờ mutex, pool, scheduler quota hoặc công việc đã chuyển sang worker khác.

### 19.2. So sánh `perf_counter` với `process_time`

Trong Python:

~~~python
import time


def measure_one(callable_fn):
    wall_start = time.perf_counter()
    cpu_start = time.process_time()

    result = callable_fn()

    wall_seconds = time.perf_counter() - wall_start
    cpu_seconds = time.process_time() - cpu_start
    return result, wall_seconds, cpu_seconds
~~~

`time.perf_counter()` dùng đo thời gian thực trôi qua ở độ phân giải thích hợp. `time.process_time()` đo CPU time của **process đang chạy**, không gồm thời gian sleep; nếu workload tạo process con, CPU time của con **không tự được cộng** vào metric của parent này.

Với nhiều worker, cần thêm đo per-process/per-thread hoặc số liệu của host/container. Không dùng một con số `process_time` trên coordinator để kết luận mọi worker dùng ít CPU.

### 19.3. Thử nghiệm mô phỏng chờ

~~~python
import time
from concurrent.futures import ThreadPoolExecutor


def simulated_wait(_: int) -> None:
    time.sleep(0.05)


def sequential(n: int) -> None:
    for i in range(n):
        simulated_wait(i)


def threaded(n: int) -> None:
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(simulated_wait, range(n)))


if __name__ == "__main__":
    start = time.perf_counter()
    sequential(20)
    sequential_wall = time.perf_counter() - start

    start = time.perf_counter()
    threaded(20)
    threaded_wall = time.perf_counter() - start

    print("Tuần tự:", round(sequential_wall, 3))
    print("Threaded:", round(threaded_wall, 3))
~~~

Đây là một **thí nghiệm minh họa** chồng lấp wait. Không coi số đo `sleep` như kết quả benchmark HTTP/DB thật; nó không có connection setup, rate limit, parse result, contention hoặc lỗi. Thời gian đo biến động theo scheduler/máy.

### 19.4. Thử nghiệm CPU-bound phải tránh nhập nhằng

Một phép thử tốt nên:

- Chạy cùng **tổng lượng công việc** giữa các mô hình.
- Không vô tình gọi một hàm nhanh hơn hoặc xử lý ít input hơn trong phiên song song.
- Tính cả chi phí khởi tạo pool/serialize khi đó là một phần của workload thật.
- Cố định process/thread counts và CPU quota hữu hiệu.
- Đo nhiều lần, làm warm-up khi thích hợp.
- Kiểm tra kết quả tính đúng.
- Báo median/percentile và độ biến động, không chỉ lần tốt nhất.
- Xem memory/CPU/IPC/network, không chỉ wall-clock.

Ví dụ một process pool xử lý bốn khối độc lập có thể nhanh trên máy nhiều core, nhưng không có bảo đảm trên máy bị giới hạn một core hoặc khi mỗi task quá nhỏ.

### 19.5. CPU profiler và tracing khác nhau

- **CPU profiler:** chỉ ra nơi code dùng CPU thực, các hàm/phần native tốn thời gian.
- **Wall-clock tracing:** thể hiện request đang chờ gì, các span I/O và queue.
- **Memory profiler:** cho thấy allocation, object retention, buffer lớn, queue growth.
- **Lock contention metrics:** cho biết thời gian chờ và giữ mutex/semaphore.
- **Database tracing/slow query logs:** phân biệt query execution với pool wait.
- **Network diagnostics:** RTT, reconnect, packet loss, bandwidth hoặc timeout.
- **OS scheduling/CPU metrics:** cho thấy throttling, runnable queue, per-core usage.

Một CPU profiler ít samples trong `await client.get(...)` có thể là **đúng**, vì task đang chờ; phải dùng wall-time tracing để thấy chỗ chậm đó.

### 19.6. p95/p99 thường quan trọng hơn trung bình

Trong một server 1.000 request, 990 request mất 20 ms và 10 request mất 5 giây. Trung bình có thể che giấu trải nghiệm của nhóm request cuối; p99/p99.9 có thể phản ánh rủi ro thời gian chờ dài hơn.

Tăng concurrency có thể giữ throughput cao nhưng làm **tail latency** tăng khi queue bão hòa. Cần xác định SLO là throughput, độ trễ trung bình, p99, deadline hay thời gian hoàn thành batch.

### 19.7. Chẩn đoán theo các dấu hiệu

| Quan sát | Giả thuyết trước | Bước đo tiếp |
|---|---|---|
| 1 core bận gần đầy, nhiều worker Python chờ | CPU Python + GIL/serial work | CPU profiler, runtime config, native threads |
| 8 core cùng bận, throughput chưa đạt | CPU-bound có thể chia thêm/thuật toán chậm | Profile, Amdahl, bộ nhớ/bandwidth |
| CPU thấp, DB pool wait cao | Pool hoặc DB saturation | Pool metrics, query latency, DB locks |
| Async server p99 tăng khi chạy tính toán | Blocking CPU trong event loop | Event loop lag, CPU profile, offload |
| Process pool chậm dù có nhiều core | Serialization/khởi tạo/chunk quá nhỏ | IPC bytes, startup time, task granularity |
| Worker count tăng, CPU throttling tăng | Quota/container oversubscription | Cgroup throttle metrics, CPU limit |
| Queue length tăng liên tục | Arrival > service capacity | Ingress rate, worker service rate, backlog |
| RAM tăng theo concurrency | Too many in-flight tasks/buffers | Heap/queue sizes, result retention |
| DB timeout nhiều sau khi tăng async tasks | Quá tải downstream | DB concurrent queries, lock waits, rate limit |
| Kết quả sai khi tăng worker | Race/aliasing/transaction thiếu | Bất biến, concurrency tests, audit |

### 19.8. Không tối ưu một số đo mà làm hệ thống sai

Nếu tăng throughput bằng cách bỏ kiểm tra số dư hoặc không chờ transaction commit, benchmark có thể “đẹp” nhưng hệ thống sai. Mọi tối ưu cần giữ nguyên **đặc tả đầu vào–đầu ra, bất biến, lỗi và tác dụng phụ**. Tính đúng là điều kiện trước khi so sánh hiệu năng.

## 20. Quy trình quyết định mô hình thực thi

Một quyết định có thể được đưa ra qua những câu hỏi tuần tự thay vì đoán theo tên framework.

### 20.1. Bước 1 — Tách tác vụ thành các pha

Với mỗi pha, ghi:

- Đầu vào/đầu ra và khối lượng dữ liệu.
- CPU time và wall time.
- Chờ network/DB/file/lock hay thật sự tính toán?
- Pha có thể chạy độc lập với pha nào?
- Phần nào chứa tác dụng phụ không được retry mù?

Nếu CPU profile không chiếm nhiều thời gian nhưng request vẫn chậm, hãy tìm **I/O, queue và lock wait** trước khi tạo process pool.

### 20.2. Bước 2 — Xác định điều cần tối ưu

- **Latency một request**: song song các nhánh độc lập, giảm critical path, giảm queue.
- **Throughput dưới tải**: chồng lấp I/O, xử lý nhiều job song song tới ngưỡng resource.
- **Batch makespan**: tăng parallel CPU stages/chunking khi lợi ích > overhead.
- **RAM/CPU budget**: hạn chế in-flight work, kiểm soát pool và memory buffers.
- **Tính đúng khi retry**: có transaction, idempotency và owner của state.

Không chọn số worker khi chưa biết mục tiêu là **phản hồi nhanh** hay **làm xong nhiều công việc**.

### 20.3. Bước 3 — Chọn baseline đơn giản

Một tác vụ ít việc hoặc có đường xử lý chủ yếu tuần tự nên bắt đầu từ phiên bản dễ kiểm chứng. Benchmark baseline giúp biết lợi ích cải tiến có thật hay không.

### 20.4. Bước 4 — Nếu chủ yếu chờ I/O

Ưu tiên cân nhắc:

1. Batching/caching/giảm số round-trip trước.
2. Chồng lấp các request **độc lập**.
3. Dùng thread pool nếu thư viện chỉ có blocking API phù hợp và thread-safe.
4. Dùng async nếu nhiều tác vụ I/O phù hợp với async ecosystem.
5. Đặt concurrency limit, timeout, retry/backoff và backpressure.
6. Đo quota của DB/API bên ngoài và bão hòa downstream.

Không dùng `async def` để bọc lời gọi blocking rồi cho rằng nó đã non-blocking.

### 20.5. Bước 5 — Nếu chủ yếu tính CPU

Ưu tiên cân nhắc:

1. Cải thiện thuật toán, tránh tính lại hoặc dùng vectorization/native library.
2. Kiểm tra phần nào có thể chia độc lập và phần tuần tự.
3. Tận dụng core bằng process pool hoặc native threads khi runtime hỗ trợ.
4. Chia chunk đủ lớn, giảm serialization/IPC.
5. Kiểm tra số core/quota, memory bandwidth và internal library threads.
6. Đo hiệu quả khi tăng 1, 2, 4, 8 worker; dừng khi thêm worker không còn lợi.

**Process pool không tự làm thuật toán bậc hai thành tuyến tính**. Nếu thuật toán có \(\Theta(n^2)\) công việc, chia qua \(P\) worker có thể giảm thời gian tới gần \(\Theta(n^2/P)\) trong mô hình lý tưởng, nhưng tổng công việc vẫn lớn và có thêm phần tuần tự/truyền dữ liệu.

### 20.6. Bước 6 — Nếu có nhiều pha khác nhau

Thiết kế pipeline:

- Ingest I/O async/thread.
- CPU transform ở worker phù hợp.
- Persist I/O qua DB client/pool thích hợp.
- Bounded queues và quản lý memory budget.
- Định nghĩa hợp đồng khi worker lỗi, requeue, retry và duplicate.
- Giám sát throughput từng pha để biết bottleneck di chuyển.

### 20.7. Bước 7 — Nếu cần chia sẻ dữ liệu mutable

Hỏi thêm:

- Có thể đổi sang truyền dữ liệu bất biến/message passing không?
- Nếu cùng process: khóa có bảo vệ **toàn bộ bất biến** không?
- Nếu nhiều process: shared memory/queue có overhead và ownership ra sao?
- Nếu nhiều máy: DB transaction, distributed state, lease và idempotency thế nào?
- Nếu dữ liệu quá lớn: copy hay view/shared buffer phù hợp hơn?

Việc tránh chia sẻ có thể **đơn giản hóa lập luận**, đôi khi còn tăng tốc nhờ giảm lock contention dù phải copy một số dữ liệu.

### 20.8. Bước 8 — Kiểm chứng trước khi mở rộng

Dùng cùng dữ liệu và điều kiện, đo:

- Kết quả đúng và số tác dụng phụ thành công.
- CPU/RAM/worker utilization.
- p50/p95/p99 latency, throughput, queue depth.
- Pool wait, DB/HTTP error rates, timeout.
- Scaling efficiency và overhead.
- Sự ổn định qua nhiều lượt chạy.

Khi workload hoặc hạ tầng thay đổi, **quyết định mô hình có thể cần đổi theo**.

### 20.9. Cây quyết định thực dụng

~~~text
Một công việc cần chạy nhiều lần?
         |
         v
Đã đo nơi dùng wall-clock và CPU chưa?
  | chưa → baseline và đo
  v
Có đang chờ I/O chiếm ưu thế?
  | có
  +--> Các request độc lập? → chồng lấp bằng async hoặc threads
  |                           + giới hạn kết nối/rate/queue
  |
  | không: chủ yếu CPU
  +--> Có chia thành phần độc lập?
         | không → tối ưu thuật toán/serial bottleneck
         | có
         v
       CPU cores hiệu dụng, runtime và overhead phù hợp?
         | có → process pool/native parallelism, đo scaling
         | không → giữ tuần tự hoặc xử lý batch/chunk lại
         
Nếu có cả CPU và I/O → tách pipeline/hybrid và backpressure.
Nếu có state chung → thiết kế bất biến và đồng bộ ở nguồn sự thật.
~~~

**Đây là quy trình ra quyết định, không phải sơ đồ luật cứng.** Một tác vụ có thể có nhiều bottleneck và phải tối ưu một nút thắt cho tới khi giới hạn chuyển sang chỗ khác.

## 21. Tình huống tổng hợp: chọn mô hình cho ứng dụng thật

Không có mô hình đúng cho mọi ứng dụng. Bốn tình huống sau buộc ta xét **mục tiêu, nút thắt, dữ liệu chung và ranh giới lỗi** trước khi quyết định.

### 21.1. Dịch vụ API tổng hợp dữ liệu từ ba dịch vụ ngoài

**Bài toán:** Một endpoint nhận yêu cầu và phải gọi ba API độc lập để tổng hợp thông tin. Mỗi API thường mất 100–400 ms, CPU xử lý JSON chỉ vài mili giây.

**Phân tích:**

- Phần lớn thời gian request nằm ở **chờ network**.
- Ba lời gọi độc lập có thể **chồng lấp thời gian chờ**.
- Độ trễ tổng hợp theo hướng tuần tự gần tổng thời gian của ba API; đồng thời hóa có thể gần thời gian API chậm nhất, cộng overhead và bước hợp nhất, nếu không có giới hạn/phụ thuộc.
- Nếu mỗi API đòi kết quả của API trước, không được chồng lấp tùy ý.

**Mô hình đề xuất:** một async HTTP client hoặc thread pool giới hạn cho blocking HTTP client, tùy hệ sinh thái. Có connection reuse, timeout riêng/tổng, concurrency limit và xử lý partial failure. Nếu endpoint cần cả ba kết quả, quy tắc “một API lỗi thì trả gì?” phải được đặc tả.

**Điểm không được nhầm:** Tăng từ 3 lên 3000 request đồng thời có thể làm provider rate-limit, tăng p99 và dẫn tới retry storm. Nếu 10.000 client cùng gọi endpoint, cần tính concurrency toàn server chứ không chỉ mỗi request.

### 21.2. Xử lý 5.000 ảnh từ object storage

**Bài toán:** Tải ảnh, resize/biến đổi bằng thuật toán CPU, ghi ảnh và metadata.

**Phân tích:**

- Download/upload là pha chờ I/O.
- Resize có thể CPU-bound nếu triển khai CPU; nếu thư viện dùng native thread/GPU, cần kiểm tra cơ chế nội bộ.
- Ảnh giải nén có thể rất lớn, không thể tải tất cả trước rồi giữ trên RAM.
- Ghi metadata DB cần transaction/idempotency để retry không tạo dữ liệu mâu thuẫn.

**Mô hình đề xuất:** pipeline có **hàng đợi hữu hạn** giữa download và compute; compute workers là process/native threads theo profiler; persist I/O pool riêng. Chia batch/chunk, dùng định dạng trao đổi gọn để hạn chế serialization; giám sát throughput từng tầng.

**Điểm không được nhầm:** Nếu 5.000 ảnh × 20 MiB/ảnh, chỉ riêng buffer giải nén có thể lên tới khoảng 100 GiB nếu giữ tất cả, chưa tính bản sao. Bounded queue và streaming là yêu cầu về **bộ nhớ**, không chỉ hiệu năng.

### 21.3. API checkout giao dịch tiền/tồn kho

**Bài toán:** Nhiều request cùng đặt hàng. Mỗi request kiểm tra tồn kho, lưu đơn, gọi cổng thanh toán và gửi thông báo.

**Phân tích:**

- DB/network có thể I/O-bound.
- Nút thắt có thể là DB transaction/row lock chứ không phải CPU.
- Trạng thái chia sẻ ở DB phải có bất biến, atomic update/transaction phù hợp.
- Timeout từ payment provider không chứng minh thanh toán chưa xảy ra.
- Retry ở request hoặc worker có thể gây hiệu ứng nghiệp vụ lặp.

**Mô hình đề xuất:** xử lý request bằng async hoặc threads phù hợp client; đặt **concurrency limit** và timeout. Dữ liệu nhất quán qua transaction/constraints, idempotency key, event/outbox hoặc quy trình phục hồi phù hợp; tách công việc hậu xử lý khỏi đường request nếu có lợi.

**Điểm không được nhầm:** Thêm 50 process để “đẩy nhanh DB” có thể chỉ làm tranh chấp khóa cao hơn. **Tính đúng và giới hạn hệ thống bên ngoài** quan trọng hơn số worker.

### 21.4. Chương trình tính toán tổ hợp độc lập

**Bài toán:** Chia một tập số đầu vào thành nhiều nhóm; mỗi nhóm cần một phép tìm kiếm phức tạp CPU-bound, trả về kết quả thống kê nhỏ.

**Phân tích:**

- Các nhóm không phụ thuộc nhau.
- Phần tính CPU lớn so với số byte truyền cho worker.
- Có nhiều core CPU hiệu dụng.
- Kết quả có thể gộp từ từng nhóm.
- Không có side effect ngoài vùng kết quả.

**Mô hình đề xuất:** process pool trong CPython có GIL hoặc native parallelism khi phù hợp; chunking và giới hạn worker gần năng lực CPU thực tế, đo scaling. Nếu thuật toán có phần tuần tự đáng kể, áp dụng Amdahl để ước lượng trần speedup.

**Điểm không được nhầm:** Tạo một process mới cho mỗi phép so sánh nhỏ, hoặc gửi object graph khổng lồ cho từng job, có thể khiến phiên parallel chậm hơn tuần tự.

### 21.5. Crawler dữ liệu có rate limit

**Bài toán:** Crawler 100.000 trang từ một số domain, mỗi domain giới hạn request/giây; cần lưu trạng thái đã thu thập để tiếp tục sau crash.

**Phân tích:**

- Network thường là nút thắt, nhưng HTML parsing và index có thể CPU-heavy.
- Cần **rate limit theo domain**, không chỉ semaphore chung.
- Nếu queue không giới hạn, memory và số kết nối có thể bùng nổ.
- Nếu crawler crash sau khi lưu dữ liệu nhưng trước khi ack job, sẽ cần retry có kiểm soát.

**Mô hình đề xuất:** async HTTP client có connection pool, rate limiter per-domain, bounded queue, worker parse phù hợp, storage với khóa định danh/đảm bảo idempotent. Hạn chế retry khi bị 429, tôn trọng chính sách truy cập và lỗi.

**Điểm không được nhầm:** “10.000 coroutine” không tự hợp pháp hóa hay tăng băng thông của domain; concurrency không giống rate-limit compliance.

### 21.6. Trình xử lý log và báo cáo theo lô

**Bài toán:** Mỗi phút đọc hàng GB log nén, giải nén, parse, group/count và ghi báo cáo.

**Phân tích:**

- Đọc storage có thể I/O-bound nếu không cache.
- Giải nén/parse có thể CPU-bound, nhưng thư viện có thể dùng native vectorization.
- Group/count có thể bị giới hạn memory bandwidth và hash-table contention.
- Ghi báo cáo cuối có thể I/O-bound.

**Mô hình đề xuất:** đo từng stage, xử lý stream/chunk, giảm cấp phát dữ liệu trung gian, dùng process/native parallelism ở stage CPU khi có lợi, ghi output theo batch. Không tự động tạo thread pool cho mọi vòng lặp: nếu bottleneck là memory bandwidth, nhiều core có thể không giúp.

### 21.7. Hệ thống thời gian thực mềm và độ trễ đuôi

**Bài toán:** Một ứng dụng phải phản hồi trong dưới 100 ms ở p99 trong điều kiện tải đã định, đồng thời xử lý báo cáo định kỳ CPU-heavy.

**Phân tích:** Một tác vụ tính toán dài trong request loop hoặc cùng CPU quota có thể gây lag ngay cả khi throughput trung bình chưa xấu. Cần ưu tiên **tail latency và scheduling isolation**.

**Mô hình đề xuất:** tách CPU-heavy batch khỏi event loop, giới hạn số CPU workers, cân nhắc tách process/node/quota, theo dõi p99 latency, CPU throttling và queue wait. Một số trường hợp cần ưu tiên job, loại bỏ công việc quá deadline hoặc áp dụng admission control.

**Điểm không được nhầm:** Một benchmark batch có throughput cao không chứng minh đáp ứng latency deadline của dịch vụ tương tác.

### 21.8. So sánh nhanh các tình huống

| Workload | Nút thắt nên kiểm tra trước | Mô hình khởi đầu đáng cân nhắc | Ràng buộc cần bảo vệ |
|---|---|---|---|
| HTTP fan-out | Network/provider latency | Async hoặc bounded threads | Timeout, fan-out limit, partial errors |
| Xử lý ảnh hàng loạt | CPU, RAM ảnh giải nén, storage | Pipeline + CPU workers | Memory budget, retry/idempotency |
| Checkout | DB locks và dịch vụ ngoài | I/O concurrency có kiểm soát | Transaction, thanh toán trùng |
| Tính toán tổ hợp | CPU/core, phần tuần tự | Process/native parallelism | Chunking, IPC, kết quả đúng |
| Crawler | Network, rate limit, parsing | Async + rate limiter + queue | Policy, memory, deduplication |
| ETL log | Disk, CPU parse, memory bandwidth | Chunked pipeline | Checkpoint, partial failure |
| API p99 thấp + batch | CPU contention/loop lag | Tách worker CPU | Priority, quota, deadline |

## 22. Những ngộ nhận và sai lầm phổ biến

| Ngộ nhận hoặc lỗi | Vấn đề thực tế | Cách sửa hoặc kiểm tra |
|---|---|---|
| “Concurrent nghĩa là parallel” | Một CPU vẫn có thể xen kẽ nhiều task | Phân biệt progress và thực thi cùng lúc |
| “Có nhiều task là nhanh hơn” | Có thể chỉ tăng context switch/queue | Đo workload và mục tiêu |
| “CPU 100% nghĩa là bận tất cả core” | Metric có mẫu số khác nhau | Xem per-core/quota và công cụ |
| “CPU thấp nghĩa là không có bottleneck” | Có thể chờ DB/lock/pool/network | Trace wall-clock và queue |
| “I/O-bound thì lúc nào async cũng tốt nhất” | Blocking client, quy mô nhỏ hoặc library thread-safe | So async vs thread theo ecosystem |
| “Đổi `def` thành `async def` làm I/O non-blocking” | Blocking call vẫn chặn event loop | Dùng async-compatible API hoặc offload |
| “`time.sleep` trong async không sao” | Chặn thread event loop | Dùng `await asyncio.sleep` cho mô phỏng chờ |
| “Async tạo thêm core CPU” | Coroutine không phải CPU worker riêng | Dùng process/native parallelism cho tính nặng |
| “Chèn `await sleep(0)` làm phép tính nhanh” | Chỉ nhường scheduler, không tạo CPU work capacity | Tách CPU-heavy khỏi loop |
| “Thread trong Python luôn không có tác dụng” | Blocking I/O có thể chồng lấp; native code có thể giải phóng GIL | Phân biệt GIL, I/O và native |
| “GIL bảo vệ tất cả trạng thái chung” | Bất biến nhiều bước vẫn có race; process/DB nằm ngoài GIL | Lock/transaction ở đúng phạm vi |
| “Python vĩnh viễn chỉ có một threading model” | Triển khai và cấu hình runtime thay đổi | Kiểm tra phiên bản/bản build |
| “Nhiều process luôn nhanh hơn CPU tuần tự” | Start/IPC/serialize/chunk overhead | Đo với kích thước công việc đủ lớn |
| “Mỗi process dùng chung một dictionary global” | Không có shared object thông thường | Dùng IPC/shared memory/DB có contract |
| “Shared memory không cần lock” | Nhiều writer có race | Ownership, atomics và synchronization |
| “Thêm worker càng nhiều càng tốt” | Oversubscription, GIL, pool contention | Đo theo quota CPU/threads nội bộ |
| “`os.cpu_count()` là quota container chắc chắn” | Logical CPUs có thể khác CPU hiệu dụng | Kiểm tra cpuset/cgroup/vCPU |
| “Hàng đợi vô hạn giúp hấp thụ mọi tải” | RAM tăng, OOM, latency đuôi cao | Bounded queue/backpressure |
| “Semaphore 10 nghĩa là tối đa 10 request/giây” | Semaphore giới hạn in-flight, không phải rate | Kết hợp rate limiter theo thời gian |
| “Pool 20 connection làm DB nhanh gấp đôi pool 10” | DB có thể quá tải/lock nhiều hơn | Đo pool wait + DB execution |
| “Một task timeout nghĩa là server chưa làm gì” | Side effect có thể đã commit | Idempotency/reconciliation |
| “Cancel async task sẽ dừng thread đồng bộ đang chạy” | Thread offloaded có thể tiếp tục | Hiểu cancellation scope và resource owner |
| “TaskGroup tự sửa mọi lỗi ứng dụng” | Chỉ quản lý vòng đời/lỗi con theo contract | Xử lý nghiệp vụ, rollback và retry |
| “`queue.task_done()` nghĩa là nghiệp vụ đã commit” | Chỉ cập nhật bộ đếm queue | Ack sau commit theo hệ thống thực |
| “Hai request DB độc lập có thể chạy cùng lúc với một connection” | Connection/transaction có hạn chế thư viện | Pool/lease theo contract |
| “Tăng concurrency khắc phục query SQL chậm” | Có thể tăng load DB | Tối ưu query/index/cache trước |
| “I/O file lúc nào non-blocking trong async” | Một số API dùng threads hoặc block theo OS | Kiểm tra thư viện/file I/O implementation |
| “Dùng process giúp tăng băng thông RAM vô hạn” | Memory bandwidth có giới hạn | Profile cache/NUMA/bandwidth |
| “GPU-bound nghĩa là mở thêm CPU threads vô hạn” | GPU có queue, memory và capacity riêng | Batching/streams theo runtime |
| “Kết quả trả theo thứ tự job hoàn tất” | `map`, `as_completed` có semantics khác nhau | Dùng index/ID để ghép kết quả |
| “Chạy test một lần chứng minh không có race” | Lịch xen kẽ có vô số biến thể | Lập luận bất biến + concurrency tests |
| “p50 đẹp là p99 chắc chắn đẹp” | Queueing và tail of dependencies | Theo dõi percentile đúng SLO |
| “Tăng thông lượng luôn giảm latency” | Queue tăng khi saturation | Tối ưu theo throughput lẫn tail |
| “Container có nhiều CPU host nên dùng được hết” | Cgroup quota/affinity có thể thấp | Kiểm tra CPU hiệu dụng/throttling |
| “Nhiều replica xử lý DB transaction tự đúng” | Shared DB cần concurrency control | Atomic update/transaction |
| “Đổi mô hình thực thi thay đổi Big-O thuật toán” | Tổng công việc thuật toán có thể giữ nguyên | Tối ưu thuật toán trước, rồi song song |
| “Thí nghiệm `sleep` chứng minh HTTP thật nhanh hơn” | Không mô phỏng DB/provider/rate limits | Benchmark workload thật với lỗi và tải |
| “Nút thắt sau tối ưu sẽ biến mất” | Bottleneck thường chuyển sang tài nguyên khác | Đo lại sau mỗi thay đổi |

## 23. Bài luyện tập có lời giải định hướng

Mỗi bài yêu cầu **đọc workload, xác định tài nguyên đang giới hạn và nêu mô hình thực thi có lý do**. Với bài tính toán, hãy ghi rõ những giả định lý tưởng; với bài có dữ liệu chung, hãy nêu bất biến cần giữ. Các lời giải là định hướng, không phải lời hứa một số worker cố định luôn tối ưu.

### Bài 1 — Phân loại CPU-bound và I/O-bound

Một hệ thống có bốn tác vụ:

A. Gửi HTTP GET và chờ response 300 ms, sau đó parse JSON nhỏ.

B. Chạy vòng lặp tính 20 triệu giá trị băm trên CPU.

C. Đọc 2 GB từ network storage và kiểm tra checksum.

D. Nhân hai ma trận rất lớn bằng thư viện native có hỗ trợ SIMD/đa luồng.

**Yêu cầu:** Phân loại và giải thích tác vụ có thể đổi bottleneck khi nào.

**Hướng giải:** A chủ yếu **I/O/network-bound**. B có thể **CPU-bound**. C vừa có phần đọc I/O vừa có phần CPU checksum; nếu network chậm thì I/O-bound, nếu dữ liệu có trong cache và checksum nặng thì CPU hoặc memory-bandwidth-bound. D có thể bị giới hạn bởi CPU, memory bandwidth hoặc cơ chế accelerator/runtime tùy kích thước ma trận, thuật toán và thư viện. Không chọn mô hình chỉ từ tên phép toán.

### Bài 2 — Một lõi CPU có thể chạy “đồng thời” không?

Một OS có một lõi CPU; ba thread luân phiên thực thi lệnh trong các time slice.

**Yêu cầu:** Có concurrency hay parallelism của các chỉ thị trên lõi đó?

**Hướng giải:** Có **concurrency** theo lịch xen kẽ, không có parallel execution của ba đoạn lệnh trên ba core vì chỉ có một core được nêu. Nếu thread đang chờ I/O, OS có thể cho thread khác chạy, cải thiện responsiveness; tổng năng lực CPU không tự nhân ba.

### Bài 3 — Wall time và CPU time

Một request mất 1,2 giây wall-clock; trong process xử lý, các phần tính chỉ dùng 30 ms CPU; phần lớn thời gian đang chờ API ngoài.

**Yêu cầu:** Nút thắt ứng viên là gì? Có nên ưu tiên thêm CPU processes?

**Hướng giải:** Nút thắt ứng viên là **network/external service latency**, connection pool hoặc queue wait; thêm process CPU-bound chưa chắc giúp. Cần tracing phân biệt chờ network, pool, lock, server downstream. Có thể chồng lấp nhiều request độc lập, cải thiện cache/batching hoặc giảm round-trip, nhưng phải đo và tôn trọng quota provider.

### Bài 4 — Chồng lấp thời gian chờ

Có 10 thao tác I/O độc lập, mỗi thao tác cần khoảng 200 ms chờ và CPU xử lý không đáng kể. Thao tác có thể diễn ra cùng lúc không có rate limit.

**Yêu cầu:** Ước lượng thời gian tuần tự so với chồng lấp lý tưởng.

**Hướng giải:** Tuần tự khoảng \(10\times 0{,}2=2\) giây. Chồng lấp lý tưởng gần 0,2 giây cộng overhead. Thời gian thật có thể dài hơn do kết nối, server, scheduler và network; không cam kết chính xác 10 lần.

### Bài 5 — Giới hạn Amdahl

Một thuật toán có 25% thời gian không thể song song hóa và 75% có thể chia đều lý tưởng. Có bốn worker CPU.

**Yêu cầu:** Speedup lý tưởng tối đa theo Amdahl?

**Hướng giải:**

\[
S(4)\le\frac{1}{0{,}25+0{,}75/4}
=\frac{1}{0{,}4375}\approx2{,}286.
\]

Không thể khẳng định speedup bằng 4; overhead IPC/lock/memory thường còn kéo thấp kết quả.

### Bài 6 — Little's Law

Một dịch vụ ổn định xử lý trung bình 200 request/giây. Thời gian từ lúc nhận tới khi hoàn tất trung bình 150 ms.

**Yêu cầu:** Ước lượng số request in flight trung bình.

**Hướng giải:** \(L=\lambda W=200\times0{,}15=30\) request. Công thức dùng **trạng thái ổn định và thời gian đo có cùng phạm vi**. Không suy từ đó rằng tạo 300 request in flight sẽ làm throughput tăng 10 lần.

### Bài 7 — Hai task CPU trên một CPU

Hai task độc lập, mỗi task cần 3 giây CPU và không chờ I/O. Máy chỉ có một CPU core hiệu dụng cho chúng.

**Yêu cầu:** Thêm hai thread có khiến tổng hoàn thành gần 3 giây không?

**Hướng giải:** Không theo mô hình một core. Tổng công việc cần khoảng 6 giây CPU; chuyển qua lại có thể thêm overhead. Nếu mục tiêu chỉ là responsiveness, concurrency có thể vẫn có lợi cho giao diện, nhưng không tăng năng lực tính toán CPU thực.

### Bài 8 — Số đợt của thread pool

12 job độc lập, mỗi job chờ 100 ms trong blocking I/O và gần như không dùng CPU. Thread pool có 3 worker; không có giới hạn server ngoài.

**Yêu cầu:** Thời gian chờ lý tưởng xấp xỉ bao nhiêu đợt?

**Hướng giải:** \(12/3=4\) đợt, tức khoảng \(4\times100=400\) ms, cộng overhead. Nếu một job chậm bất thường hoặc pool bị tranh chấp, tổng có thể cao hơn. Mô hình này giả định mỗi worker chỉ làm một job tại một thời điểm.

### Bài 9 — Thread + CPython có GIL

Hai thread của cùng một interpreter CPython có GIL chạy vòng lặp Python thuần 100% CPU-bound trên máy hai core.

**Yêu cầu:** Có kỳ vọng chúng thực thi Python bytecode đồng thời trên hai core không?

**Hướng giải:** Không trong mô hình CPython có GIL đang xét. Hai thread không tự biến vòng lặp bytecode thành parallel compute đa lõi. Có thể cân nhắc process pool, thuật toán tốt hơn hoặc thư viện native; phải xác nhận phiên bản/bản build runtime.

### Bài 10 — Native extension và GIL

Một thư viện số native giải phóng GIL trong lúc chạy một phép biến đổi dữ liệu CPU-heavy.

**Yêu cầu:** Có thể khẳng định đa luồng Python không bao giờ giúp tính song song không?

**Hướng giải:** Không. Nếu phần native giải phóng GIL và phép tính/thiết bị cho phép, các thread có thể có parallelism thật. Tuy nhiên thư viện có thể đã tự dùng nhiều threads, có memory bandwidth limit và overhead; cần benchmark số thread bên trong và ngoài để tránh oversubscription.

### Bài 11 — `ProcessPoolExecutor` chậm hơn tuần tự

Mỗi task chỉ cộng hai số nguyên, nhưng ứng dụng gửi 100.000 task qua process pool.

**Yêu cầu:** Tại sao có thể chậm hơn một vòng lặp?

**Hướng giải:** Chi phí submit/scheduling, IPC, serialization, quản lý process và nhận kết quả có thể lớn hơn phép cộng. Có thể gom nhiều phép cộng vào chunk hoặc tính tuần tự. Việc chạy trên nhiều core không xóa overhead tạo task.

### Bài 12 — Dùng process pool với input lớn

Một job CPU-bound cần xử lý 1 GB dữ liệu trong RAM nhưng mỗi process sẽ nhận bản sao riêng của toàn bộ object graph.

**Yêu cầu:** Vấn đề gì có thể xảy ra? Những cách giảm chi phí?

**Hướng giải:** Sao chép/serialize nhiều lần có thể tốn RAM, thời gian và làm hệ thống OOM. Có thể chia input thành chunk, gửi đường dẫn/offset, dùng memory-mapped file hoặc shared memory với ownership/đồng bộ rõ, hoặc xử lý nhiều bước trong một worker. Không nên chia sẻ mutable buffer mà bỏ qua race.

### Bài 13 — Phân biệt `await` và một lời gọi blocking

~~~python
async def handler():
    time.sleep(1)
    return "ok"
~~~

**Yêu cầu:** Vì sao chạy nhiều `handler()` trên một event loop một thread không đem lại chồng lấp chờ hợp lý?

**Hướng giải:** `time.sleep(1)` chặn thread event loop. Trong khoảng chờ, loop không thể resume những coroutine khác. Với mô phỏng chờ, dùng `await asyncio.sleep(1)`. Với blocking HTTP thật, dùng async-compatible client hoặc offload sang thread pool phù hợp.

### Bài 14 — `gather` và thứ tự kết quả

Ba coroutine có thời gian hoàn thành lần lượt 300 ms, 100 ms và 200 ms; được truyền vào `asyncio.gather(A, B, C)`.

**Yêu cầu:** Thứ tự danh sách kết quả khi tất cả thành công có nhất thiết là B, C, A?

**Hướng giải:** Không. `gather` trả kết quả **theo thứ tự awaitable đầu vào** khi thành công: A, B, C, dù B hoàn tất trước. Nếu muốn xử lý ngay khi công việc hoàn tất, dùng cơ chế thu nhận hoàn tất phù hợp và gắn ID/index để biết kết quả thuộc task nào.

### Bài 15 — Semaphore khác rate limiter

Một semaphore giới hạn tối đa 5 request HTTP đang chạy, mỗi request mất 10 ms.

**Yêu cầu:** Có thể có hơn 5 request hoàn tất mỗi giây không?

**Hướng giải:** Có thể rất nhiều. Semaphore giới hạn **in-flight concurrency**; khi request nhanh, permit được tái dùng nhiều lần mỗi giây. Nếu provider giới hạn 5 request/giây, cần cơ chế rate limit theo thời gian ngoài hoặc kết hợp semaphore.

### Bài 16 — Bounded queue và RAM

Một queue chứa tối đa 50 ảnh đã giải nén, trung bình 8 MiB/ảnh.

**Yêu cầu:** Chỉ riêng payload trong queue có thể gần bao nhiêu MiB? Queue maxsize có giới hạn mọi RAM của pipeline không?

**Hướng giải:** Khoảng \(50\times8=400\) MiB payload, chưa tính object, buffer copy, ảnh ở worker hoặc kết quả. `maxsize=50` giới hạn số item **trong queue**, không phải tổng bộ nhớ toàn ứng dụng. Có thể cần giới hạn theo tổng byte hoặc giảm kích thước item.

### Bài 17 — Race condition của số dư

Hai request cùng thấy số dư 1000, mỗi request rút 700, đều báo thành công và cuối cùng số dư 300.

**Yêu cầu:** Vì sao số dư cuối không âm chưa chứng minh đúng?

**Hướng giải:** Hai lần rút tổng 1400 đã được chấp nhận dù ban đầu chỉ có 1000. Kiểm tra và giảm số dư phải là một chuyển trạng thái nhất quán. Với DB nhiều worker, dùng transaction/atomic update và kiểm tra số hàng/trạng thái, không chỉ lock process cục bộ.

### Bài 18 — Async race khi có `await`

~~~python
async def update(state):
    old = state["x"]
    await asyncio.sleep(0)
    state["x"] = old + 1
~~~

Hai task cùng gọi `update(state)` khi `state["x"]==0`.

**Yêu cầu:** Kết quả cuối luôn là 2 không? Vì sao?

**Hướng giải:** Không. Hai task có thể cùng đọc 0 trước khi ghi 1, gây lost update. Nếu cần đúng trong một event loop, bảo vệ chuyển trạng thái bằng `asyncio.Lock` dùng chung hoặc tổ chức một owner tuần tự; nếu dữ liệu được chia sẻ qua DB/process, cần cơ chế ở cấp đó.

### Bài 19 — Process có chia sẻ global không?

~~~python
counter = 0
~~~

Một coordinator tạo hai process worker, mỗi process tăng `counter` cục bộ của mình.

**Yêu cầu:** Có thể dùng hai biến ấy để tạo ID toàn hệ thống duy nhất không?

**Hướng giải:** Không. Mỗi process thường có bản trạng thái riêng; cả hai có thể tạo cùng ID. Cần một nguồn cấp ID chung có contract, UUID thích hợp, sequence DB hoặc coordinator thông điệp phù hợp. Quyền riêng process không bảo đảm tính duy nhất logic.

### Bài 20 — Async server chậm khi xử lý ảnh

Một API async đang xử lý network tốt, nhưng mỗi request tải xong ảnh thì chạy vòng CPU 2 giây trong event loop trước khi trả response.

**Yêu cầu:** Hiện tượng nào xảy ra với những request khác? Hướng sửa?

**Hướng giải:** Vòng CPU giữ loop làm các coroutine khác bị chậm resume, tăng tail latency. Có thể offload tính toán sang process pool/native worker, đặt giới hạn số job CPU; đo startup/serialization và CPU quota. Chèn `sleep(0)` chỉ cải thiện cơ hội nhường quyền, không tạo khả năng tính CPU mới.

### Bài 21 — DB pool chỉ có 8 kết nối

API có 100 coroutine đang chờ làm query; DB pool giới hạn 8 connections.

**Yêu cầu:** Có phải 100 query đang thực thi đồng thời trên DB không?

**Hướng giải:** Không nhất thiết. Nhiều coroutine đang chờ connection; chỉ số query chạy thực tế còn phụ thuộc pool, transaction và DB scheduler. Tăng pool cũng không bảo đảm nhanh hơn; cần đo thời gian chờ pool, execution, lock contention và năng lực DB.

### Bài 22 — CPU quota trong container

Host có 32 logical CPU, nhưng container worker bị giới hạn CPU quota khoảng 2 cores hiệu dụng. Ứng dụng chạy 16 process CPU-heavy.

**Yêu cầu:** Vì sao không chắc nhanh hơn 2 process?

**Hướng giải:** Các process cạnh tranh khoảng 2 core hiệu dụng, có thể bị throttling/scheduling overhead, tăng RAM và contention. Cần đo CPU effective quota, affinity, memory bandwidth và native internal threads. `os.cpu_count()` không tự là ngân sách core thực của container trong mọi runtime.

### Bài 23 — Oversubscription của native library

Máy có 8 core. 8 process cùng chạy phép tính native, mỗi process tạo 8 compute threads.

**Yêu cầu:** Tại sao throughput có thể giảm?

**Hướng giải:** Nhiều worker threads cạnh tranh trên 8 core, dẫn tới context switches, cache misses, memory bandwidth contention và scheduler overhead. Có thể giảm số process hoặc giới hạn native threads mỗi process, so sánh các tổ hợp trên cùng workload.

### Bài 24 — Timeout và giao dịch bên ngoài

Một task gọi API thanh toán đã xử lý thành công nhưng response bị mất. Caller timeout và chạy lại cùng giao dịch với ID mới.

**Yêu cầu:** Việc retry có thể gây lỗi gì? Lớp thực thi async/process có tự giải quyết không?

**Hướng giải:** Có thể tạo thanh toán trùng. Cần idempotency key, constraint hoặc cơ chế đối chiếu trạng thái đã commit; không thể dựa vào timeout để suy thao tác chưa xảy ra. Async/process chỉ quyết định cách thực thi/đợi, không quyết định semantics thanh toán.

### Bài 25 — Pipeline và throughput

Một pipeline có ba stage độc lập về tài nguyên: download tối đa 100 item/s, CPU xử lý tối đa 30 item/s, ghi DB tối đa 50 item/s.

**Yêu cầu:** Throughput dài hạn không vượt khoảng bao nhiêu nếu không tối ưu thêm? Tăng download lên 200 item/s có giúp không?

**Hướng giải:** Theo các giới hạn đơn giản, throughput dài hạn không vượt **30 item/s** do CPU stage chậm nhất. Tăng download lên 200 không cải thiện throughput cuối, chỉ có thể tăng queue nếu upstream không bị backpressure. Nếu nâng CPU lên 60, DB stage 50 item/s có thể thành bottleneck tiếp theo.

### Bài 26 — N+1 I/O thay vì thêm worker

Một dịch vụ tổng hợp 100 record, mỗi record thực hiện một truy vấn DB nhỏ; DB latency trung bình 20 ms/query. Nhóm đề xuất tạo 100 thread để chạy các truy vấn.

**Yêu cầu:** Có một cách cải thiện trước khi tăng thread không?

**Hướng giải:** Có thể **batch** các truy vấn nếu nghiệp vụ/DB hỗ trợ, hoặc tối ưu query/index/cache để giảm round-trip. Chạy 100 query cùng lúc có thể làm quá tải DB connection pool, lock hoặc rate limit. Đánh giá cả phương án giảm **số I/O cần thiết**, không chỉ chồng lấp những I/O ấy.

### Bài 27 — Tác vụ memory-bound

Một phép biến đổi tuyến tính trên mảng rất lớn đã dùng tối đa băng thông RAM khi chạy 4 core. Thêm 12 core không tăng throughput.

**Yêu cầu:** Có nên kết luận scheduler bị lỗi không?

**Hướng giải:** Không. Workload có thể đã **memory-bandwidth-bound** hoặc bị cache/NUMA contention, không còn giới hạn bởi số core tính toán. Nên profile memory access, locality, vectorization và bố cục dữ liệu, thay vì thêm worker.

### Bài 28 — So sánh công bằng

Một benchmark so sánh phiên thread trên một máy với DB cùng vùng mạng, phiên process trên máy khác và DB ở vùng mạng xa hơn. Phiên thread nhanh hơn.

**Yêu cầu:** Có thể kết luận thread luôn tốt hơn process cho workload ấy không?

**Hướng giải:** Không. Điều kiện DB placement/RTT, CPU, process count, pool limit và hardware khác nhau gây nhiễu. Cần chạy hai mô hình trên cấu hình đối chứng, đo cùng tổng work, dữ liệu, tài nguyên và số lần lặp; tách CPU time khỏi wait time.

### Bài 29 — Trả kết quả theo thứ tự nào?

Một pool được gọi bằng `executor.map(func, inputs)`; một cách khác dùng `as_completed(futures)`. Các job có thời gian chạy khác nhau.

**Yêu cầu:** Khác biệt nào ảnh hưởng cách ghép dữ liệu về input?

**Hướng giải:** `map` trả kết quả theo thứ tự input, dù có thể phải chờ job trước; `as_completed` cho future theo thứ tự hoàn tất. Nếu dùng cách thứ hai cần lưu ID/index của input gắn với future để ghép đúng, thay vì cho rằng kết quả thứ nhất thuộc input thứ nhất.

### Bài 30 — Đề xuất kiến trúc kết hợp

Một ứng dụng nhận upload qua HTTP, cần tính mã băm dữ liệu lớn, xử lý ảnh bằng CPU rồi lưu metadata. Số upload có thể đột biến gấp 10 lần bình thường; DB có giới hạn connection và mỗi upload phải có một kết quả nhất quán.

**Yêu cầu:** Phác thảo mô hình thực thi và ba kiểm soát quan trọng.

**Hướng giải:** HTTP layer dùng async hoặc thread pool phù hợp để nhận stream/I/O; job CPU được đưa tới một pool/process/native worker có giới hạn; các bước lưu DB dùng pool/transaction phù hợp. Cần ít nhất: **(1)** queue có giới hạn byte/backpressure để tránh OOM, **(2)** CPU worker count theo quota và benchmark, **(3)** transaction/idempotency để retry upload không ghi kết quả trùng. Bổ sung timeout, cancellation, việc đóng stream, giám sát queue depth, p99 latency và recovery khi worker crash.

## 24. Tổng kết và checklist chọn mô hình thực thi

### 24.1. Bảng quyết định ngắn

| Nếu phần lớn thời gian là… | Việc đầu tiên nên xét | Mô hình thường xem xét | Đừng quên |
|---|---|---|---|
| **CPU thực thi chỉ thị** | Thuật toán, native/vectorization, phần song song hóa | Process/native threads/accelerator | GIL/runtime, CPU quota, Amdahl, IPC |
| **Chờ HTTP/socket** | Network RTT, server latency, round-trip | Async hoặc bounded threads | Connection pool, timeout, rate limit |
| **Chờ database** | Query plan, pool/lock wait, DB saturation | Bounded async/threads và tối ưu SQL | Transaction, side effect, contention |
| **Chờ disk** | Page cache, queue depth, storage bandwidth | I/O batching/async API theo platform | Memory/buffer, filesystem semantics |
| **Chờ mutex/semaphore** | Lock ownership và critical section | Giảm tranh chấp, chia state hoặc message passing | Bất biến dữ liệu và fairness |
| **Giới hạn RAM/bandwidth** | Bố cục dữ liệu, copy/chunk, memory profile | Streaming/partitioning phù hợp | Queue bytes, locality, NUMA |
| **Nhiều pha khác nhau** | Đo từng stage | Hybrid pipeline, bounded queues | Backpressure, owner, retry |
| **Độ trễ p99 kém dưới tải** | Queueing, event loop lag, throttling | Admission control, isolate CPU workers | SLO, fairness, deadline |

### 24.2. Checklist chẩn đoán trước khi viết mã song song

- [ ] Có mô tả rõ **đầu vào, đầu ra, tính đúng và tác dụng phụ**?
- [ ] Đã đo **wall time, CPU time** và nguồn chờ trên workload thực?
- [ ] Đã phân biệt **CPU-bound, I/O-bound, memory-bound, GPU-bound và mixed**?
- [ ] Nút thắt có nằm ở **DB, network, pool, lock hoặc queue** bên ngoài không?
- [ ] Mục tiêu là **latency, throughput, batch makespan, resource budget hay độ ổn định**?
- [ ] Tác vụ có **phụ thuộc dữ liệu** làm hạn chế song song hóa không?
- [ ] Đã có baseline tuần tự hoặc model hiện tại được đo cùng điều kiện?
- [ ] Đã cân nhắc giảm tổng work qua thuật toán, cache, batching hoặc vectorization trước?

### 24.3. Checklist chọn threads, async và processes

- [ ] Nếu dùng threads cho I/O, thư viện/client có **thread-safe theo contract**?
- [ ] Nếu dùng async, các API được `await` có thực sự **non-blocking** trong loop?
- [ ] Không có CPU-heavy loop hoặc blocking call vô ý chiếm event loop?
- [ ] Nếu dùng process pool, hàm/task có thể được truyền/import và IPC/serialization phù hợp?
- [ ] Đã chia chunk đủ lớn để overhead không lấn át lợi ích?
- [ ] Đã kiểm tra **GIL của runtime**, native library threads và khả năng parallelism thật?
- [ ] Đã biết số CPU core/vCPU **hiệu dụng** và cgroup quota, không suy từ host CPU count?
- [ ] Không oversubscribe CPU, memory bandwidth hoặc DB connections?
- [ ] Có giới hạn số worker, job chờ và số request đang hoạt động?

### 24.4. Checklist về tính đúng và vòng đời

- [ ] Mọi mutable shared state đều có owner và bất biến rõ?
- [ ] Lock/transaction bảo vệ **toàn bộ chuyển trạng thái**, không chỉ một câu lệnh?
- [ ] Đồng bộ nằm đúng phạm vi **event loop, thread, process hay nhiều máy**?
- [ ] Các job độc lập có dùng dữ liệu bất biến/message passing khi hợp lý?
- [ ] Có kiểm soát **timeout, cancellation, retry, backoff và idempotency**?
- [ ] Worker exception được thu nhận/giám sát, không bị bỏ quên?
- [ ] Queue có dung lượng hữu hạn, memory budget và backpressure?
- [ ] Pool connection/threads/processes có được đóng/thu hồi theo lifecycle?
- [ ] Các tác vụ ngoài DB có thể tiếp tục sau timeout thì hệ thống xử lý trạng thái thế nào?
- [ ] Có test race condition, partial failure và độ nhất quán khi nhiều worker chạy đồng thời?

### 24.5. Checklist về hiệu năng và vận hành

- [ ] Đo throughput, p50/p95/p99 latency, CPU/RAM và queue depth cùng lúc?
- [ ] Có profile **CPU-bound, lock wait, pool wait và external I/O** theo tầng?
- [ ] Benchmark giữ nguyên input, worker count, quota, network/DB placement và số lần chạy?
- [ ] Có phát hiện bottleneck dịch chuyển sau mỗi lần tối ưu?
- [ ] Có cân nhắc chi phí IPC, serialization, buffer và startup?
- [ ] Có phân biệt throughput tăng với **latency từng item giảm**?
- [ ] Có admission control/deadline theo SLO khi downstream quá tải?
- [ ] Có metric lỗi, throttling, OOM và worker restart?
- [ ] Đã đo trong điều kiện phát sinh burst/tải cao, không chỉ khi hệ thống rảnh?

### 24.6. Bảy kết luận phải ghi nhớ

1. **Concurrency** là tổ chức nhiều tác vụ cùng tiến triển; **parallelism** là thực thi cùng thời điểm trên các tài nguyên xử lý độc lập.
2. **CPU-bound** cần xem thuật toán, CPU core hiệu dụng và khả năng chia công việc; tăng số thread/coroutine không tự tăng công suất tính toán.
3. **I/O-bound** thường được lợi từ **chồng lấp thời gian chờ**, nhưng giới hạn ở network, DB, API và pool vẫn tồn tại.
4. **Async** giúp một event loop phục vụ nhiều lượt chờ khi dùng API không chặn; một `async def` chứa blocking call vẫn có thể làm nghẽn loop.
5. **Threads và processes có tradeoff riêng**: chia sẻ bộ nhớ thuận tiện nhưng dễ race; process có thể dùng nhiều core trong CPython có GIL nhưng phải trả chi phí IPC/memory.
6. **Backpressure và correctness là bắt buộc**: không dùng concurrency vô hạn, không bỏ qua transaction, idempotency hoặc vòng đời job.
7. **Đo mới quyết định tối ưu nào có ích**: throughput, latency, CPU, I/O, queue và sự đúng đắn phải được kiểm tra cùng một lúc.

**Kết luận:** Để chọn mô hình thực thi, hãy bắt đầu từ **thời gian CPU và thời gian chờ**, xác định phần công việc có thể độc lập, rồi chọn **tuần tự, thread, async, process hoặc pipeline lai** cho đúng phạm vi. Cần kiểm soát giới hạn CPU/RAM, số kết nối, queue, đồng bộ và tác dụng phụ; sau cùng kiểm chứng bằng thí nghiệm có điều kiện tương đương. Hiểu đúng ranh giới giữa tác vụ dùng nhiều CPU và tác vụ chờ I/O giúp thiết kế chương trình vừa nhanh, vừa đúng và có thể vận hành đáng tin cậy khi tải và hạ tầng thay đổi.
