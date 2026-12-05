# Đọc GC log để theo dõi pause, tần suất và lượng thu hồi

## 1. GC log trả lời những câu hỏi nào?

Garbage Collector (GC) thu hồi vùng nhớ heap mà ứng dụng không còn sử dụng. Hoạt động này giúp ứng dụng tiếp tục cấp phát object, nhưng cũng tiêu tốn CPU và có thể làm các thread ứng dụng tạm dừng. Nếu chỉ nhìn heap usage hoặc chỉ nhìn thời gian phản hồi, nhóm vận hành khó biết GC có phải nguyên nhân gây latency hay không.

GC log ghi lại các sự kiện của bộ thu gom rác: loại collection, nguyên nhân kích hoạt, thời điểm bắt đầu/kết thúc, thời gian pause, trạng thái heap trước và sau collection, cùng các giai đoạn xử lý khác tùy collector và phiên bản JVM.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, GC log là một phần của việc quản lý heap và ngân sách bộ nhớ bên cạnh off-heap, thread stack, metaspace, direct buffer và bộ nhớ container. Bài này tập trung vào ba nhóm thông tin cần đọc:

- **Pause:** ứng dụng bị tạm dừng bao lâu trong từng sự kiện và các khoảng dừng phân bố ra sao.
- **Tần suất:** GC xảy ra bao nhiêu lần, khoảng cách giữa các lần và loại collection nào đang lặp lại.
- **Lượng thu hồi:** heap used thay đổi bao nhiêu trước/sau collection, phần nào được giữ lại hoặc được chuyển sang vùng khác.

GC log giúp hình thành giả thuyết và xác định thời điểm cần điều tra sâu hơn. Nó không tự chỉ ra object nào đang giữ bộ nhớ; khi cần tìm reference path, phải kết hợp heap dump, JFR hoặc profiler.

## 2. Bật GC logging theo phiên bản JVM

### 2.1. Unified logging trên JDK 9 trở lên

Từ JDK 9, HotSpot dùng unified logging. Có thể bật GC và safepoint log bằng tùy chọn JVM:

    -Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags:filecount=5,filesize=20M

Ý nghĩa:

| Thành phần | Tác dụng |
|---|---|
| gc* | Ghi các tag thuộc nhóm GC, gồm nhiều chi tiết về collection và heap |
| safepoint | Ghi sự kiện safepoint có thể làm thread ứng dụng dừng |
| file=... | Ghi log vào file chỉ định |
| time | Thêm thời gian theo đồng hồ hệ thống |
| uptime | Thêm thời gian JVM đã chạy |
| level | Hiển thị cấp log |
| tags | Hiển thị tag của từng dòng |
| filecount=5 | Giữ tối đa 5 file log luân phiên |
| filesize=20M | Xoay file khi đạt kích thước khoảng 20 MB |

Đường dẫn log phải tồn tại hoặc có thể được JVM tạo theo quyền của process. Cần bảo đảm user chạy JVM có quyền ghi, dung lượng đĩa đủ và chính sách rotation phù hợp. GC log có thể tăng nhanh khi dùng mức chi tiết cao hoặc workload tạo nhiều collection.

Nếu chỉ cần thông tin tổng quan, có thể bắt đầu bằng mức info. Khi điều tra một sự kiện cụ thể, tăng mức chi tiết có chọn lọc và trong thời gian phù hợp; không nên bật log quá chi tiết vô thời hạn mà chưa đánh giá overhead và dung lượng.

### 2.2. HotSpot trên JDK 8

Với HotSpot JDK 8, cấu hình thường dùng:

    -XX:+PrintGCDetails
    -XX:+PrintGCDateStamps
    -Xloggc:/var/log/app/gc.log

Một số tùy chọn bổ sung như PrintTenuringDistribution có thể cung cấp thông tin về tuổi object trong collector hỗ trợ. Cú pháp và mức thông tin phụ thuộc bản cập nhật JDK và collector đang dùng.

Không trộn cú pháp unified logging của JDK 9+ với bộ cờ logging cũ mà không kiểm tra phiên bản runtime. Khi nâng cấp JDK, hãy xác minh lại tùy chọn JVM và format log trong môi trường staging.

### 2.3. Kiểm tra cấu hình thực tế

Sau khi khởi động, kiểm tra:

- JVM có nhận tùy chọn logging hay không.
- File log có được tạo và tiếp tục tăng khi GC diễn ra không.
- Log có timestamp hoặc uptime để ghép với application log không.
- Rotation có hoạt động và không làm đầy ổ đĩa không.
- Cấu hình đang áp dụng đúng process/replica cần quan sát không.

Không nên chỉ dựa vào file cấu hình triển khai. Hãy kiểm tra command line hoặc flags thực tế của process vì container, script khởi động và biến môi trường có thể ghi đè cấu hình.

## 3. Cấu trúc một dòng GC log

Một dòng GC log thường có các thành phần như thời điểm, cấp log, tag, mã sự kiện, tên pha, số liệu heap và thời gian.

Ví dụ minh họa theo format unified logging:

    [2026-12-04T10:15:30.123+0700][12.345s][info][gc] GC(12) Pause Young (Normal) (G1 Evacuation Pause) 512M->128M(1024M) 18.4ms

Có thể đọc theo thứ tự:

| Thành phần | Ví dụ | Cách hiểu |
|---|---|---|
| Timestamp | 2026-12-04T10:15:30.123+0700 | Thời điểm theo đồng hồ hệ thống |
| Uptime | 12.345s | JVM đã chạy được bao lâu |
| Level/tag | info/gc | Cấp log và nhóm sự kiện |
| Event ID | GC(12) | Mã collection thứ 12 trong log |
| Event type | Pause Young | Một lần young collection có pause |
| Cause/phase | G1 Evacuation Pause | Pha/cơ chế cụ thể của G1 |
| Heap before/after | 512M->128M | Heap used trước và sau sự kiện |
| Heap capacity | 1024M | Dung lượng heap được báo trong dòng này |
| Duration | 18.4ms | Thời gian của sự kiện pause |

Đây là ví dụ tổng hợp để minh họa cách đọc; format thực tế thay đổi theo JDK, collector, log level và các tag được bật. Một event có thể trải trên nhiều dòng có cùng GC(n). Cần nhóm các dòng theo event ID và timestamp để hiểu đầy đủ một collection.

### 3.1. Timestamp và uptime

Timestamp giúp đối chiếu GC với request log, metrics, deployment, traffic spike hoặc cảnh báo. Uptime hữu ích khi so sánh các lần chạy JVM khác nhau hoặc khi đồng hồ hệ thống thay đổi.

Nếu log chỉ có uptime, cần biết thời điểm process bắt đầu để quy đổi sang thời gian thực. Nếu log có timestamp, hãy kiểm tra timezone và đồng bộ thời gian giữa các node trước khi ghép log phân tán.

### 3.2. Event ID

GC(12) là mã dùng để nối các dòng thuộc cùng một GC event. Không nên coi số ID là số lần pause. Một chu kỳ collection có thể gồm nhiều pha và nhiều pause; một số collector có cả pha concurrent không dừng toàn bộ ứng dụng.

### 3.3. Heap before/after

Với ví dụ 512M->128M(1024M), heap used được ghi nhận giảm từ 512 MB xuống 128 MB trong sự kiện, trên dung lượng heap được báo là 1.024 MB. Chênh lệch 384 MB là mức giảm của số liệu used trong ví dụ đó.

Không được hiểu con số 384 MB là tổng bộ nhớ tiến trình trả lại cho hệ điều hành. Heap capacity có thể vẫn giữ nguyên; object được di chuyển giữa các vùng; và GC không nhất thiết giảm committed memory hoặc RSS.

## 4. Nhận diện các loại sự kiện và pause

Tên sự kiện phụ thuộc collector. Với G1, log thường có các loại như:

- **Pause Young:** collection vùng trẻ, thường liên quan Eden và Survivor.
- **Pause Mixed:** G1 thu gom vùng trẻ cùng một số vùng old được chọn.
- **Pause Full:** collection toàn heap với pause dài hơn trong nhiều tình huống; thường cần điều tra nguyên nhân.
- **Concurrent Mark Cycle:** chu kỳ đánh dấu concurrent, có thể gồm các pha pause ngắn xen kẽ các pha chạy đồng thời với ứng dụng.
- **Remark/Cleanup:** các pha trong chu kỳ đánh dấu của G1; một số pha có stop-the-world pause.

Các collector khác như Parallel GC, ZGC và Shenandoah có tên pha, mô hình pause và cách báo cáo riêng. Không nên áp dụng cách diễn giải tên event của G1 cho mọi collector.

### 4.1. Stop-the-world pause

Trong stop-the-world (STW), các thread ứng dụng cần dừng ở safepoint để JVM thực hiện một số công việc. GC pause là một nguyên nhân thường gặp, nhưng không phải mọi safepoint pause đều do GC.

Khi pause xảy ra, request đang chạy trên các thread bị ảnh hưởng có thể không tiến triển. Nếu pause trùng với thời điểm tải cao, p95/p99 latency có thể tăng dù code ứng dụng không thay đổi.

### 4.2. Concurrent phase

Concurrent phase cho phép một phần công việc GC chạy đồng thời với ứng dụng. Nó không đồng nghĩa hoàn toàn không có chi phí: GC thread vẫn dùng CPU, memory bandwidth và có thể cạnh tranh với application thread. Một chu kỳ concurrent có thể có các pause ngắn ở điểm bắt đầu, remark hoặc kết thúc.

Vì vậy, cần tách:

- Thời gian STW pause ảnh hưởng trực tiếp tới việc thread ứng dụng được chạy.
- Thời gian concurrent phase có thể làm giảm CPU capacity còn lại cho ứng dụng.
- Tổng thời gian chu kỳ GC không bằng tổng pause time.

Với ZGC hoặc Shenandoah, nhiều công việc được thực hiện concurrent và các pause thường được thiết kế ngắn. Tuy nhiên, vẫn cần đọc log đúng theo collector và quan sát CPU overhead, allocation pressure cùng latency.

## 5. Theo dõi pause: tổng thời gian, phân bố và đỉnh

Không nên chỉ nhìn pause trung bình. Một vài pause rất dài có thể ảnh hưởng mạnh tới người dùng dù phần lớn pause còn lại ngắn.

Các chỉ số nên tính trong một cửa sổ thời gian:

- Số pause.
- Tổng pause time.
- Pause trung bình.
- p50, p95, p99 và maximum pause.
- Khoảng cách giữa các pause.
- Tổng thời gian STW trên tổng wall-clock của cửa sổ.

Ví dụ trong một phút có 30 pause với tổng thời gian 600 ms:

    STW pause ratio = 600 ms / 60.000 ms = 1%

Tỷ lệ này là phần wall-clock bị pause theo log trong cửa sổ đó. Nó không phản ánh đầy đủ CPU mà GC dùng trong concurrent phase và cũng không phải throughput tổng thể chính xác nếu có các safepoint khác hoặc nhiều process.

### 5.1. Vì sao p99 quan trọng?

Giả sử 99% pause nằm dưới 10 ms nhưng có một pause 300 ms. Trung bình có thể vẫn khá thấp, nhưng request trùng với pause dài có thể tăng latency rõ rệt. Với hệ thống nhạy cảm với tail latency, cần xem p99 và max cùng thời điểm request bị chậm.

### 5.2. Đối chiếu pause với request latency

Dùng timestamp để ghép GC event với:

- Request p95/p99 tăng.
- Error hoặc timeout tăng.
- Traffic spike.
- CPU throttling.
- Deployment hoặc thay đổi heap/collector flags.
- Database hoặc dependency latency.

Nếu nhiều request chậm cùng một thời điểm với STW pause, GC có thể là một phần nguyên nhân. Nếu request chậm nhưng không có pause tương ứng, hãy tiếp tục kiểm tra lock, pool, I/O và scheduler.

### 5.3. Safepoint time không chỉ là thời gian GC

Safepoint log có thể ghi thời gian từ lúc JVM yêu cầu các thread dừng đến lúc tất cả thread đạt safepoint, cùng thời gian thực hiện thao tác tại safepoint. Một số công việc JVM không phải GC cũng cần safepoint.

Nếu tổng thời gian request bị dừng lớn hơn thời gian GC pause được báo, hãy kiểm tra safepoint log và các event runtime khác. Không quy toàn bộ safepoint delay cho GC.

## 6. Theo dõi tần suất GC

Tần suất cần được đọc theo loại event và theo lượng công việc ứng dụng tạo ra.

### 6.1. Đếm sự kiện theo cửa sổ

Có thể đếm số event theo loại trong mỗi phút hoặc mỗi khoảng 5 phút:

| Loại event | Số lần/5 phút | Điều cần xem |
|---|---:|---|
| Young GC | 45 | Allocation rate, Eden capacity, pause distribution |
| Mixed GC | 8 | Old-region occupancy và tiến độ thu gom |
| Full GC | 1 | Cause, heap trước/sau, thời gian pause và điều kiện kích hoạt |

Các số liệu trong bảng chỉ là ví dụ. Young GC thường xuyên có thể là hành vi bình thường nếu ứng dụng tạo nhiều object ngắn hạn và mỗi lần pause vẫn nằm trong ngân sách. Một Full GC không tự động chứng minh có memory leak, nhưng cần đọc cause và bối cảnh.

### 6.2. Khoảng cách giữa các lần GC

Nếu Young GC xảy ra mỗi 2 giây, cần xem đó là mức phù hợp với throughput và allocation rate hay không. Nếu khoảng cách giảm dần trong khi tải ổn định, có thể allocation tăng, vùng Eden nhỏ hơn, hoặc GC không thu hồi đủ nhanh.

Hãy tính:

    GC frequency = số event trong cửa sổ / độ dài cửa sổ

Và:

    Average interval = thời gian cửa sổ / số event

Các giá trị trung bình không thể hiện burst. Nên xem phân bố khoảng cách giữa các event, nhất là khi traffic đến theo đợt.

### 6.3. Tần suất GC phải được chuẩn hóa theo tải

Nếu số request tăng gấp đôi, số Young GC tăng cũng có thể hợp lý. Nên theo dõi thêm:

- Số GC trên 1.000 request.
- Bytes allocated trên request.
- Allocation rate theo giây.
- Tổng request hoặc job hoàn tất trong cửa sổ.
- Tỷ lệ lỗi và timeout.

Nếu GC count tăng theo request rate nhưng bytes allocated/request ổn định, ứng dụng có thể chỉ đang xử lý nhiều công việc hơn. Nếu GC count tăng nhanh hơn tải và allocation/request cũng tăng, cần tìm code path tạo object nhiều hơn.

## 7. Đọc lượng thu hồi và trạng thái heap

### 7.1. Heap used trước và sau collection

Trong dòng:

    GC(12) Pause Young (Normal) (G1 Evacuation Pause) 512M->128M(1024M) 18.4ms

Mức used giảm 384 MB trong ví dụ. Tuy nhiên, đây là thay đổi của tổng heap used được log, không phải phép đo chính xác số byte object chết đã được giải phóng. GC có thể di chuyển object sống, promote object từ vùng trẻ sang vùng già, thay đổi accounting theo region hoặc thu hồi vùng theo cách riêng của collector.

Đọc heap before/after cùng các dòng chi tiết về Eden, Survivor, Old và Humongous regions nếu collector cung cấp.

### 7.2. Phân biệt used, committed và max

Ba khái niệm thường bị nhầm:

- **Used:** lượng heap đang được object sử dụng.
- **Committed:** lượng heap JVM đã cam kết có thể dùng.
- **Max:** giới hạn heap tối đa, thường liên quan Xmx.

GC có thể giảm used nhưng committed vẫn giữ nguyên để phục vụ allocation tiếp theo. Vì vậy, biểu đồ heap sau GC giảm không có nghĩa process RSS cũng giảm tương ứng.

Ví dụ:

| Trước GC | Sau GC | Diễn giải |
|---|---|---|
| Used 700 MB | Used 250 MB | Nhiều object không còn sống hoặc đã được di chuyển/account lại |
| Committed 1.024 MB | Committed 1.024 MB | JVM vẫn giữ vùng heap đã commit |
| Max 2.048 MB | Max 2.048 MB | Giới hạn heap không thay đổi |

Đây là ví dụ minh họa. Cách log thể hiện committed/max thay đổi theo collector và phiên bản JVM.

### 7.3. Young, Survivor và promotion

Với generational collector như G1, object mới thường được cấp phát ở vùng trẻ. Object còn sống qua các lần collection có thể được giữ trong Survivor hoặc được promote sang Old.

Cần quan sát:

- Eden có nhanh chóng đầy sau mỗi lần GC không?
- Survivor có tăng bất thường không?
- Object được promote sang Old với tốc độ nào?
- Old occupancy sau collection có tăng dần không?
- Có nhiều object sống lâu ngoài dự kiến không?

Một Young GC có thể giảm tổng used không nhiều nếu nhiều object vẫn sống hoặc được promote. Điều đó không tự động là lỗi; cần nhìn xu hướng Old occupancy và live set sau các chu kỳ.

### 7.4. Humongous object trong G1

G1 phân loại object lớn hơn một ngưỡng theo region thành humongous object. Các object này có thể chiếm nhiều region liên tiếp và ảnh hưởng khả năng cấp phát hoặc thu gom. Nếu log cho thấy số humongous region tăng, hãy kiểm tra các payload lớn, byte array, buffer hoặc cấu trúc dữ liệu được tạo đột biến.

Không nên kết luận mọi object lớn đều gây vấn đề. Hãy đối chiếu số lượng, lifetime, allocation site và khả năng tái sử dụng buffer.

## 8. Đọc nguyên nhân kích hoạt GC

Một GC event thường có tên hoặc cause giúp giải thích vì sao collection bắt đầu. Cause phụ thuộc collector và phiên bản JVM.

Một số cause có thể gặp:

- Allocation pressure hoặc allocation failure: ứng dụng cần cấp phát nhưng vùng phù hợp không còn đủ.
- System.gc(): ứng dụng hoặc thư viện yêu cầu GC tường minh.
- Metadata GC threshold: metaspace chạm ngưỡng kích hoạt collection trong một số tình huống.
- G1 evacuation/collection causes: các lý do cụ thể liên quan thu gom và di chuyển region.

Khi thấy Full GC, cần trả lời:

1. Cause là gì?
2. Heap used trước và sau giảm bao nhiêu?
3. Old occupancy sau GC còn cao không?
4. Có sự kiện Full GC lặp lại với khoảng cách ngắn không?
5. Có allocation spike, promotion pressure hoặc humongous allocation không?
6. Có lệnh System.gc() hoặc hành vi từ thư viện không?
7. Pause có trùng với request timeout hoặc latency spike không?

Full GC có thể xảy ra vì nhiều nguyên nhân. Một lần Full GC do yêu cầu tường minh khác với chuỗi Full GC do heap pressure. Cause và xu hướng sau sự kiện quan trọng hơn việc chỉ đếm tên event.

## 9. Phân biệt allocation pressure với memory leak

GC log cho biết collection có thường xuyên không và heap thay đổi ra sao. Nó không tự chứng minh có memory leak.

### 9.1. Allocation pressure

Allocation pressure xảy ra khi ứng dụng tạo object nhanh. Young GC có thể diễn ra thường xuyên nhưng sau mỗi lần collection, used heap giảm về mức thấp và ổn định.

Dấu hiệu thường gặp:

- Allocation rate cao.
- Young GC thường xuyên.
- Pause vẫn ngắn và nằm trong mục tiêu.
- Heap sau GC không tăng liên tục.
- Throughput ứng dụng vẫn phù hợp.

Hướng điều tra là tìm allocation hot spot bằng JFR hoặc profiler, giảm object trung gian không cần thiết, tránh copy dữ liệu lớn hoặc batch hợp lý. Chỉ tối ưu khi đo được lợi ích.

### 9.2. Retained heap hoặc memory leak

Nếu object vẫn reachable từ GC root, GC không thể thu hồi nó. Dấu hiệu đáng chú ý là heap after GC tăng dần qua nhiều chu kỳ trong khi tải và điều kiện vận hành tương tự.

Ví dụ xu hướng:

| Chu kỳ | Heap used sau GC |
|---|---:|
| 1 | 300 MB |
| 2 | 340 MB |
| 3 | 390 MB |
| 4 | 450 MB |
| 5 | 520 MB |

Bảng là ví dụ. Nếu xu hướng kéo dài, cần xem live set và reference path. Nguyên nhân có thể là cache không giới hạn, static collection, session giữ object lớn, queue backlog, listener chưa deregister hoặc ThreadLocal không được xóa.

### 9.3. Heap sau GC cao nhưng ổn định

Một live set lớn nhưng ổn định không nhất thiết là leak. Ứng dụng có thể cần giữ cache, session hoặc dữ liệu đang hoạt động. Cần đánh giá:

- Heap after GC có ổn định theo thời gian không?
- Số session và cache entry có nằm trong giới hạn không?
- Có đủ headroom cho allocation spike không?
- Full GC hoặc allocation failure có xuất hiện không?
- RSS và bộ nhớ ngoài heap có còn nằm trong ngân sách không?

Mục tiêu không phải làm heap after GC về gần 0. Mục tiêu là giữ live set có chủ đích, có giới hạn và đủ khoảng trống cho workload.

## 10. Đánh giá throughput và chi phí CPU của GC

Pause time chỉ thể hiện một phần chi phí GC. Concurrent collector có thể dùng CPU trong lúc ứng dụng vẫn chạy. Một collector có pause ngắn nhưng dùng nhiều CPU concurrent vẫn có thể làm throughput giảm.

Có thể ước lượng STW ratio:

    STW ratio = tổng thời gian pause / tổng wall-clock của cửa sổ

Một ước lượng đơn giản về thời gian ứng dụng không bị STW pause là:

    Approximate non-pause time = 1 - STW ratio

Đây không phải application throughput chính xác. Nó không trừ concurrent GC CPU, safepoint work khác, scheduler delay hoặc I/O wait. Để đánh giá throughput, cần đo request/job completed per second và CPU usage của process/container.

Theo dõi thêm:

- GC CPU time hoặc hoạt động GC thread nếu runtime cung cấp.
- Application CPU time và process CPU usage.
- Request throughput.
- Allocation rate.
- Pause distribution.
- CPU throttling trong container.

Nếu STW ratio thấp nhưng CPU container cao và throughput giảm, concurrent GC hoặc allocation cost có thể đang cạnh tranh CPU với ứng dụng. Kết hợp JFR, OS/container metrics và profiler để xác định.

## 11. Kết hợp GC log với ngân sách bộ nhớ JVM/container

Xmx chỉ giới hạn Java heap. Container còn phải chứa các thành phần khác:

    Container memory budget
      = Java heap
      + Metaspace
      + Code cache
      + Thread stacks
      + Direct/native buffers
      + Native libraries
      + Memory-mapped regions
      + Runtime and OS overhead

Công thức là mô hình phân bổ ngân sách, không phải phép cộng chính xác theo cách accounting của mọi hệ điều hành/cgroup. Một số vùng có thể được chia sẻ hoặc tính khác nhau trong RSS và cgroup.

Khi đọc GC log, hãy đối chiếu:

- Heap used/committed/max.
- Metaspace và class loading.
- Số lượng thread và stack footprint.
- Direct buffer usage.
- Process RSS.
- Container memory usage và limit.
- CPU quota và throttling.

Nếu heap used thấp nhưng container memory gần limit, GC log không phải nơi duy nhất cần xem. Điều tra direct memory, thread stack, native library, mapped file và các vùng native khác.

Nếu heap after GC cao và gần Xmx, cần đánh giá live set, allocation headroom và nguy cơ allocation failure. Tăng Xmx chỉ phù hợp khi container còn ngân sách và live set hợp lệ cần thêm chỗ; nếu object bị giữ do leak, tăng heap chỉ trì hoãn sự cố.

## 12. Ví dụ đọc một chuỗi GC event

Giả sử một ứng dụng có các dòng log minh họa sau:

    [12.0s][info][gc] GC(10) Pause Young (Normal) (G1 Evacuation Pause) 640M->180M(1024M) 24.0ms
    [14.1s][info][gc] GC(11) Pause Young (Normal) (G1 Evacuation Pause) 690M->210M(1024M) 28.0ms
    [16.0s][info][gc] GC(12) Pause Young (Normal) (G1 Evacuation Pause) 730M->260M(1024M) 31.0ms
    [18.2s][info][gc] GC(13) Pause Full (G1 Compaction Pause) 980M->620M(1024M) 420.0ms

Có thể rút ra các nhận xét ban đầu:

1. Young GC xuất hiện khoảng 2 giây một lần trong đoạn mẫu.
2. Heap used sau Young GC tăng từ 180 MB lên 260 MB.
3. Full GC xuất hiện sau đó, pause 420 ms.
4. Heap sau Full GC vẫn còn 620 MB trong ví dụ.

Các nhận xét này gợi ý live set hoặc promotion pressure có thể đang tăng, nhưng chưa đủ kết luận leak. Cần xem tải request, allocation rate, Old region, cause của Full GC và các chu kỳ sau đó. Nếu heap after GC tiếp tục tăng dưới tải tương đương, chụp heap dump để tìm object retention.

Nếu cùng thời điểm p99 latency tăng mạnh, pause Full GC có thể góp phần trực tiếp. Nếu CPU usage cao kéo dài cả trước và sau pause, cần xem thêm allocation và concurrent GC work.

## 13. Quy trình phân tích GC log

Có thể dùng quy trình sau cho một sự cố latency hoặc memory pressure:

1. **Chọn cửa sổ thời gian:** xác định thời điểm latency, CPU hoặc memory tăng và lấy GC log tương ứng.
2. **Xác nhận collector và JVM version:** đọc flags thực tế để hiểu format và tên pha.
3. **Nhóm event:** dùng timestamp, uptime và GC(n) để nối các dòng của cùng sự kiện.
4. **Phân loại event:** Young, Mixed, Full, concurrent cycle, remark, cleanup hoặc pha đặc thù của collector.
5. **Tính pause:** đếm event, tổng pause, p95/p99/max và STW ratio trong cửa sổ.
6. **Tính tần suất:** số event theo phút và khoảng cách giữa các lần, phân loại theo loại GC.
7. **Đọc heap before/after:** xem mức giảm used, xu hướng after-GC và dung lượng committed/max.
8. **Kiểm tra promotion/old occupancy:** xác định object sống lâu hoặc áp lực vùng old.
9. **Đọc cause:** tìm allocation pressure, explicit GC, metadata threshold hoặc nguyên nhân đặc thù.
10. **Ghép với application metrics:** latency, throughput, request rate, allocation rate, CPU và container memory.
11. **Đặt giả thuyết:** allocation pressure, retained heap, pause spike, CPU contention hoặc memory budget thiếu.
12. **Xác minh:** dùng JFR, heap dump, thread dump hoặc profiler đúng với giả thuyết.
13. **So sánh sau thay đổi:** dùng cùng loại tải và cửa sổ đo để kiểm tra pause, tần suất, lượng thu hồi và throughput.

## 14. Công cụ hỗ trợ đọc và đối chiếu

### 14.1. JDK Mission Control

JDK Mission Control (JMC) có thể mở JFR recording để xem GC events, allocation, thread, lock, I/O và CPU. JFR giúp nối GC với hoạt động của ứng dụng trong cùng khoảng thời gian.

### 14.2. jcmd

Một số lệnh chẩn đoán phổ biến:

    jcmd <pid> GC.heap_info
    jcmd <pid> VM.flags

GC.heap_info cung cấp thông tin heap tại thời điểm chạy lệnh; VM.flags giúp xem flags đang áp dụng. Output phụ thuộc JVM và phiên bản. Không chạy lệnh tạo heap dump hoặc thay đổi cấu hình trên production nếu chưa đánh giá ảnh hưởng.

### 14.3. jstat

jstat -gcutil <pid> 1000 có thể hiển thị một số tỷ lệ sử dụng vùng heap theo chu kỳ lấy mẫu trên HotSpot hỗ trợ công cụ này. Đây là snapshot định kỳ, không thay thế GC log đầy đủ và có thể khác nhau giữa phiên bản.

### 14.4. Công cụ phân tích GC log

Các công cụ như GCViewer hoặc dịch vụ phân tích GC log có thể giúp tổng hợp pause, frequency và heap trend. Dù dùng công cụ nào, cần kiểm tra parser có hỗ trợ đúng JDK, collector và format log của hệ thống. Không gửi GC log hoặc heap dump lên dịch vụ ngoài nếu chưa được phép theo chính sách dữ liệu; heap dump đặc biệt có thể chứa dữ liệu nhạy cảm.

## 15. Những lỗi diễn giải thường gặp

1. **Coi heap after GC là bộ nhớ tiến trình đã trả cho OS.** Used, committed, max và RSS là các đại lượng khác nhau.
2. **Coi tổng thời gian concurrent cycle là pause time.** Ứng dụng có thể chạy trong nhiều pha concurrent.
3. **Chỉ nhìn pause trung bình.** p99 và max có thể chứa các đợt dừng ảnh hưởng lớn tới người dùng.
4. **Coi Young GC thường xuyên là lỗi.** Cần so với allocation rate, bytes/request và pause budget.
5. **Coi Full GC một lần là memory leak.** Đọc cause, xu hướng heap sau GC và điều kiện tải trước khi kết luận.
6. **Cho rằng chênh lệch before/after là toàn bộ object chết.** Promotion và accounting theo vùng có thể làm số liệu thay đổi.
7. **So sánh log giữa các collector như cùng format.** Mỗi collector có mô hình pha và cách báo cáo riêng.
8. **Bỏ qua safepoint.** Một số pause không xuất phát từ GC.
9. **Không kiểm tra log rotation.** File log bị cắt hoặc mất có thể làm sai thống kê tần suất.
10. **Chỉ xem GC mà bỏ qua container.** Native memory, thread stack và direct buffer vẫn tiêu thụ memory limit.
11. **Tăng Xmx ngay khi thấy Full GC.** Cần xác minh container còn ngân sách và live set có hợp lệ không.
12. **Dựa vào một snapshot.** Xu hướng qua nhiều chu kỳ và nhiều cửa sổ tải đáng tin cậy hơn một event đơn lẻ.

## 16. Checklist vận hành

Khi thiết lập hoặc điều tra GC logging, hãy xác nhận:

- JVM version và collector đang chạy đã được xác định.
- GC log được bật với timestamp/uptime và tag cần thiết.
- Log file có quyền ghi, rotation và giới hạn dung lượng.
- Các event được nhóm đúng theo ID và timestamp.
- Pause được theo dõi bằng tổng, p95, p99 và max.
- Tần suất được phân loại theo Young/Mixed/Full hoặc event tương ứng của collector.
- Heap used before/after được phân biệt với committed, max và RSS.
- Allocation rate và bytes/request được đối chiếu với GC frequency.
- Old occupancy, promotion và vùng đặc thù collector được kiểm tra.
- GC cause được đọc trước khi kết luận.
- Concurrent GC CPU được xem cùng process/container CPU.
- GC pause được ghép với request latency và throughput.
- Safepoint log được kiểm tra khi pause không khớp GC event.
- Heap dump/JFR được bảo vệ và chỉ thu thập khi cần.
- Có baseline trước/sau thay đổi trên tải tương đương.

Đọc GC log đúng cách giúp phân biệt pause dài, collection quá thường xuyên, allocation pressure và retained heap tăng. Hãy xem từng event trong bối cảnh tải, collector, heap capacity và ngân sách container. Khi pause, tần suất và lượng thu hồi được theo dõi cùng application metrics, nhóm vận hành có thể chọn đúng hướng xử lý và tránh tăng heap hoặc đổi collector chỉ dựa trên một con số riêng lẻ.

