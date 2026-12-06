# ZGC và mô hình thu gom có độ trễ thấp

Z Garbage Collector (ZGC) là garbage collector của HotSpot được thiết kế cho ứng dụng cần thời gian tạm dừng rất ngắn, kể cả khi heap lớn. ZGC thực hiện phần lớn công việc đánh dấu, di chuyển và tái ánh xạ object đồng thời với ứng dụng. Những pha cần dừng thread vẫn tồn tại, nhưng mục tiêu là giữ chúng ngắn và hạn chế sự phụ thuộc của pause vào dung lượng heap.

Để làm được điều đó, ZGC dùng các kỹ thuật như colored pointers, load barriers, concurrent marking, concurrent relocation và remapping. Khi ứng dụng đọc reference, load barrier có thể kiểm tra trạng thái pointer và sửa/remap reference nếu object đã được di chuyển. Nhờ vậy collector có thể di chuyển object trong lúc Java thread tiếp tục chạy mà vẫn duy trì tính đúng đắn của reference.

ZGC ưu tiên latency thấp, nhưng không miễn phí: collector cần CPU để chạy concurrent work, heap headroom để cấp phát trong lúc collection diễn ra và metadata/barrier trên đường truy cập reference. Cấu hình tốt phải cân bằng latency, throughput, CPU quota, allocation rate và live set. Generational ZGC cũng thay đổi theo các bản JDK, vì vậy cần xác định chính xác phiên bản runtime trước khi chọn flags.

## 1. ZGC giải quyết bài toán gì?

### 1.1 Pause time và tail latency

Một GC pause dừng Java thread trong một khoảng thời gian. Nếu pause xảy ra trong lúc server xử lý request, request đang chạy có thể bị kéo dài; request mới có thể chờ; hàng đợi tăng và tail latency như p99/p99.9 có thể xấu đi dù average latency vẫn ổn.

Các collector truyền thống thường thực hiện một phần đáng kể công việc GC trong stop-the-world pause. Khi heap hoặc live set lớn, các pha quét/di chuyển object có thể làm pause dài. ZGC chuyển phần lớn công việc đó sang concurrent phases để giảm thời gian ứng dụng bị dừng.

### 1.2 Mục tiêu của ZGC

- Giữ pause rất ngắn và ít phụ thuộc vào kích thước heap hơn các collector có nhiều công việc stop-the-world.
- Thực hiện marking và relocation concurrent với ứng dụng.
- Hỗ trợ heap lớn và workload có yêu cầu latency nghiêm ngặt.
- Dùng load barrier và metadata reference để duy trì tính đúng đắn trong khi object có thể được di chuyển.
- Cung cấp chế độ generational để tận dụng vòng đời object ngắn và dài khác nhau.

ZGC thường được chọn cho dịch vụ có SLA tail latency chặt, heap lớn hoặc không thể chấp nhận pause kéo dài. Với workload ưu tiên throughput tuyệt đối và có thể chấp nhận pause dài hơn, một collector khác có thể phù hợp hơn.

### 1.3 “Low latency” không phải cam kết mọi pause dưới một con số

ZGC hướng tới pause rất ngắn, thường được mô tả ở mức dưới millisecond trong điều kiện phù hợp. Đây là mục tiêu thiết kế, không phải SLA được bảo đảm cho mọi ứng dụng và mọi môi trường.

Pause thực tế còn chịu ảnh hưởng bởi:

- Phiên bản JDK, collector mode và cấu hình runtime.
- Số lượng thread cần phối hợp ở safepoint.
- CPU availability, container quota và scheduler delay.
- Allocation rate, live set và heap headroom.
- Native memory, JNI, pinning và hoạt động ngoài heap.
- Workload burst, object graph và áp lực cấp phát.

Vì vậy, đánh giá ZGC phải dùng workload thực tế và đo phân phối latency, không chỉ nhìn một GC pause mẫu.

## 2. Cách bật ZGC và chọn chế độ theo JDK

### 2.1 Bật ZGC

Trên các JDK hiện đại có hỗ trợ ZGC, có thể chọn collector bằng:

```bash
java -XX:+UseZGC -jar app.jar
```

Luôn xác nhận runtime thực tế bằng `java -version` và các JVM flags đang có hiệu lực. Một số bản JDK/vendor có thể có khác biệt về hỗ trợ hoặc cách đặt mặc định.

### 2.2 Generational ZGC thay đổi theo phiên bản

Generational ZGC chia heap thành các vùng tuổi khác nhau để thu gom object trẻ thường xuyên và object sống lâu ít thường xuyên hơn. Trạng thái mặc định/flags đã thay đổi qua các JDK:

| JDK | Hành vi cần biết |
|---|---|
| JDK 21–22 | Generational ZGC có thể được bật tường minh bằng `-XX:+ZGenerational`; kiểm tra trạng thái experimental/support theo bản phân phối cụ thể. |
| JDK 23 | Generational ZGC trở thành chế độ mặc định; chế độ non-generational bị deprecated. |
| JDK 24 trở lên | Chế độ non-generational ZGC đã bị loại bỏ; ZGC là generational. |

Các thay đổi này liên quan JEP 439 (Generational ZGC), JEP 474 (Generational ZGC mặc định) và JEP 490 (loại bỏ non-generational ZGC). Khi chạy JDK 21/22, hãy xác minh cờ được hỗ trợ và trạng thái của nó; trên JDK 23/24+, không sao chép flags cũ một cách máy móc.

### 2.3 Kiểm tra flags thay vì đoán

```bash
java -XX:+PrintFlagsFinal -version
```

Có thể lọc output theo tên flag bằng công cụ của hệ điều hành, nhưng danh sách flag thay đổi theo phiên bản. Với flag cụ thể, hãy dùng tài liệu đúng JDK hoặc:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+PrintFlagsFinal -version
```

Chỉ thêm `UnlockExperimentalVMOptions` khi runtime yêu cầu cho flag đang kiểm tra. Không bật một nhóm flag experimental chỉ để lấy thông tin.

## 3. Tổng quan kiến trúc và chu kỳ ZGC

### 3.1 Concurrent work và các pha cần phối hợp

ZGC thực hiện nhiều pha khi ứng dụng vẫn chạy. Ở mức khái quát, một chu kỳ có thể gồm:

1. Khởi động marking và lấy trạng thái cần thiết của roots.
2. Concurrent marking để xác định object reachable.
3. Xác định vùng có thể thu hồi/relocate và chuẩn bị relocation metadata.
4. Concurrent relocation để di chuyển object được chọn.
5. Remapping/reference healing để bảo đảm các reference cũ được xử lý khi truy cập.
6. Kết thúc chu kỳ và chuẩn bị cho các chu kỳ tiếp theo.

Đây là mô hình khái niệm; tên pha, số safepoint và thứ tự chi tiết có thể khác theo phiên bản ZGC. Một số pha ngắn cần stop-the-world coordination, trong khi phần lớn scan/relocation diễn ra concurrent.

```mermaid
flowchart TD
    A[Start GC cycle] --> B[Initial root processing]
    B --> C[Concurrent marking]
    C --> D[Select relocation set]
    D --> E[Prepare relocation]
    E --> F[Concurrent relocation]
    F --> G[Load barrier / remapping / healing]
    G --> H[Cycle completion]
    H --> I[Application continues; next cycle as needed]
```

Sơ đồ giản lược để giải thích các trách nhiệm chính, không phải timeline chính xác của mọi bản ZGC.

### 3.2 Stop-the-world vẫn tồn tại

ZGC không loại bỏ safepoint. JVM vẫn cần phối hợp thread cho một số thao tác như root processing hoặc thay đổi trạng thái GC. Điểm khác biệt là các pha tốn nhiều thời gian như marking và relocation được thực hiện concurrent, nhờ đó pause được giữ ngắn hơn.

Khi điều tra pause, hãy phân biệt:

- Thời gian thread đạt safepoint.
- Thời gian VM operation thực hiện tại safepoint.
- Thời gian concurrent GC tiêu thụ CPU trong khi ứng dụng chạy.
- Latency do ứng dụng bị cạnh tranh CPU với GC worker.

Một ứng dụng có thể có pause rất ngắn nhưng throughput giảm do concurrent GC tiêu thụ nhiều CPU. Chỉ nhìn pause duration sẽ bỏ lỡ trade-off này.

## 4. Colored pointers

### 4.1 Metadata được gắn với reference

ZGC dùng pointer metadata để mã hóa trạng thái liên quan đến object/reference. Khái niệm **colored pointer** mô tả reference có các bit metadata (màu) bên cạnh phần địa chỉ object. Các bit này giúp runtime biết reference cần xử lý như thế nào trong các pha marking, relocation hoặc remapping.

Một reference có thể mang trạng thái cho biết nó đã được đánh dấu, cần remap hoặc cần xử lý theo forwarding metadata. Khi ứng dụng đọc reference, load barrier kiểm tra trạng thái đó và chuyển sang fast path hoặc slow path phù hợp.

### 4.2 Vì sao dùng pointer metadata?

Concurrent relocation tạo ra tình huống object có thể đã chuyển sang địa chỉ mới trong khi một field hoặc local reference vẫn chứa địa chỉ cũ. Nếu ứng dụng dereference địa chỉ cũ trực tiếp, nó có thể đọc sai object hoặc truy cập vùng đã được tái sử dụng.

Pointer metadata và forwarding information cho phép runtime phát hiện reference cần được sửa. Nhờ đó object có thể được di chuyển mà không yêu cầu mọi reference trong heap phải được cập nhật đồng bộ ngay tại thời điểm relocation.

### 4.3 Không hard-code layout của colored pointer

Chi tiết pointer encoding, số bit metadata, address space và cách sử dụng virtual memory phụ thuộc kiến trúc CPU, cấu hình JVM và phiên bản ZGC. Không nên viết code ứng dụng giả định bit layout của object pointer hoặc tự thao tác bit trên reference.

Colored pointer là chi tiết implementation của JVM; Java code tiếp tục dùng reference theo ngữ nghĩa ngôn ngữ.

## 5. Load barrier và reference healing

### 5.1 Load barrier nằm trên đường đọc reference

Khi Java code đọc một field reference, ZGC có thể thực hiện load barrier. Barrier kiểm tra trạng thái pointer và quyết định:

- Fast path: reference đã ở trạng thái có thể dùng, tiếp tục ngay.
- Slow path: cần tra cứu forwarding metadata, remap reference hoặc thực hiện công việc runtime bổ sung.

```text
ref = load(object.field)
ref = load_barrier(ref)
use(ref)
```

Đây là pseudocode minh họa. Compiler/JVM có thể gộp barrier vào mã máy và tối ưu fast path; không nhất thiết tồn tại một lời gọi method riêng cho mỗi field read.

### 5.2 Forwarding và remapping

Khi object được relocation, collector lưu thông tin để ánh xạ địa chỉ cũ sang object ở vị trí mới. Nếu thread đọc reference cũ, load barrier có thể tìm forwarding target và trả reference đã được remap.

### 5.3 Reference healing

Sau khi phát hiện reference cũ, runtime có thể cập nhật nơi lưu reference để lần đọc sau không phải đi qua cùng slow path. Quá trình sửa reference đó thường được gọi là **reference healing**.

Healing có thể xảy ra ở field heap hoặc các vị trí reference phù hợp khác theo implementation. Không phải mọi reference đều được sửa ngay trong một lượt; load barrier giúp bảo đảm lần sử dụng vẫn nhận được object hợp lệ trong khi việc remap tiếp tục.

### 5.4 Chi phí và lợi ích

Load barrier thêm công việc trên đường đọc reference, vốn có thể rất nóng trong ứng dụng. ZGC cần tối ưu fast path để chi phí thường ngày thấp, đồng thời giữ slow path đúng khi relocation/remapping đang diễn ra.

Trade-off:

- Tăng một phần chi phí đọc reference và metadata handling.
- Có thể phát sinh slow path hoặc healing khi reference cũ được truy cập.
- Đổi lại, collector di chuyển object concurrent và giảm pause dài.

Đây là một lý do ZGC cần benchmark trên workload thực tế: ứng dụng có tỷ lệ đọc reference cao, object graph lớn hoặc allocation pattern đặc thù có thể thể hiện overhead khác nhau.

## 6. Concurrent marking

### 6.1 Xác định object reachable

Marking bắt đầu từ GC roots rồi lần theo reference để xác định object còn sống. Với concurrent marking, Java thread vẫn thay đổi heap trong lúc collector đánh dấu. Barrier và giao thức marking phải bảo đảm collector không bỏ sót object reachable theo snapshot/thuật toán của ZGC.

### 6.2 Roots và thread stacks

Các roots gồm reference từ thread stack/register, static state, JNI handles và cấu trúc runtime. JVM cần lấy trạng thái root chính xác tại các điểm phối hợp thích hợp. Đây là phần có thể yêu cầu pause ngắn, sau đó collector tiếp tục marking concurrent.

### 6.3 Marking không đồng nghĩa thu hồi ngay lập tức

Một object không còn reachable có thể chỉ được thu hồi khi collector hoàn thành các pha cần thiết và vùng chứa nó được xử lý. Concurrent marking xác định reachability; relocation và reclaim thực hiện các bước tiếp theo. Vì vậy, heap occupancy không nhất thiết giảm ngay tại thời điểm marking kết thúc.

## 7. Concurrent relocation

### 7.1 Vì sao phải di chuyển object?

Relocation di chuyển object khỏi các vùng được chọn để tạo vùng trống, giảm phân mảnh và giúp quản lý heap. Với collector moving, object có thể được copy sang vị trí khác và reference phải tiếp tục trỏ đến object logic tương ứng.

### 7.2 Relocation set

Collector chọn các page/region phù hợp để relocation dựa trên mức sử dụng, khả năng thu hồi và chiến lược GC. ZGC dùng các page size khác nhau theo nhu cầu cấp phát/object; cách chọn page và relocation set là chi tiết implementation.

### 7.3 Ứng dụng vẫn chạy trong lúc relocation

Đây là điểm cốt lõi của ZGC. Khi collector copy object, Java thread có thể vẫn giữ reference cũ. Load barrier/forwarding metadata bảo đảm lần đọc reference có thể tìm object mới. Collector không cần dừng tất cả Java thread trong toàn bộ thời gian copy/relocation.

### 7.4 Object lớn

Object rất lớn có thể được quản lý theo page/large-object path riêng. Chúng có thể ảnh hưởng đến cấp phát, relocation và khả năng thu hồi vùng heap. Nếu ứng dụng tạo nhiều array hoặc buffer lớn, hãy theo dõi humongous/large allocation behavior theo log của JDK đang chạy thay vì giả định mọi object đều có cùng chi phí relocation.

## 8. Generational ZGC

### 8.1 Vì sao chia thế hệ?

Nhiều ứng dụng có đặc điểm generational hypothesis: phần lớn object mới tạo sẽ chết sớm, còn một phần nhỏ sống lâu. Nếu collector thu gom mọi object với cùng tần suất, nó có thể tốn công xem xét object cũ vẫn còn sống.

Generational ZGC phân chia object theo tuổi:

- **Young generation:** nơi tập trung allocation mới và object chưa chứng minh sống lâu.
- **Old generation:** nơi chứa object sống lâu hơn hoặc đã được promote theo quy tắc collector.

Young collection diễn ra thường xuyên hơn để thu hồi object ngắn hạn; old collection xử lý object sống lâu ít thường xuyên hơn.

### 8.2 Allocation và promotion

Object mới thường được cấp phát vào young generation. Nếu object còn sống qua các chu kỳ young collection, nó có thể được promote sang old generation. Chi tiết age, promotion và page allocation là implementation-specific; không nên suy từ số lần minor GC theo mô hình collector cũ sang ZGC một cách máy móc.

### 8.3 Barrier trong generational mode

Generational GC cần theo dõi reference giữa các thế hệ. Khi old object trỏ đến young object, collector phải tìm được incoming reference khi thu gom young generation. Write barriers và remembered metadata giúp theo dõi các cross-generation edges.

Generational ZGC sử dụng barrier strategy được thiết kế cho các chu kỳ young/old concurrent. Không nên đồng nhất chính xác card table/RSet của G1 với cấu trúc metadata nội bộ của ZGC; cả hai cùng giải quyết bài toán reference tracking nhưng implementation khác nhau.

### 8.4 Khi nào generational mode hữu ích?

Generational mode thường có lợi khi:

- Allocation rate cao và phần lớn object sống ngắn.
- Có nhiều temporary object trong request processing.
- Live set nhỏ hơn đáng kể so với tổng allocation trong một khoảng thời gian.
- Workload có sự khác biệt rõ giữa object ngắn hạn và dài hạn.

Nếu phần lớn object đều sống lâu hoặc object graph có retention phức tạp, lợi ích có thể ít hơn. Hãy đo young/old collection, allocation, promotion và live set thay vì giả định generational luôn tốt hơn cho mọi workload.

## 9. Heap sizing và headroom

### 9.1 Vì sao ZGC cần headroom?

ZGC làm nhiều công việc concurrent. Trong khi collector đang đánh dấu hoặc di chuyển object, ứng dụng vẫn tiếp tục cấp phát. Heap cần đủ chỗ để đáp ứng allocation trong khoảng collection đang chạy.

Nếu allocation rate cao, live set lớn và heap quá sát giới hạn, collector có thể không kịp thu hồi vùng trống trước khi ứng dụng cần thêm memory. Điều này có thể dẫn đến allocation stall, GC pressure hoặc cuối cùng là `OutOfMemoryError`.

### 9.2 `-Xms` và `-Xmx`

- `-Xms` đặt initial/minimum heap size theo cấu hình JVM.
- `-Xmx` đặt maximum Java heap size.

Ví dụ:

```bash
java -XX:+UseZGC -Xms4g -Xmx8g -jar app.jar
```

Đây chỉ là ví dụ cú pháp, không phải khuyến nghị cấp 8 GB cho mọi ứng dụng. Chọn heap dựa trên live set, allocation rate, thời gian collection, native memory, container limit và yêu cầu latency.

### 9.3 SoftMaxHeapSize

ZGC hỗ trợ `-XX:SoftMaxHeapSize` để chỉ định mục tiêu heap mềm thấp hơn hoặc bằng `-Xmx`. ZGC cố gắng giữ heap không vượt mục tiêu mềm khi có thể, nhưng có thể sử dụng thêm heap đến `-Xmx` nếu cần để tránh allocation failure.

```bash
java -XX:+UseZGC -Xms4g -Xmx8g -XX:SoftMaxHeapSize=6g -jar app.jar
```

Soft max không phải hard cap và không thay thế `-Xmx`. Cần xác nhận flag được hỗ trợ trên JDK cụ thể.

### 9.4 Uncommit và footprint

ZGC có thể trả lại một phần heap không sử dụng cho hệ điều hành theo chính sách uncommit. Tùy JDK, `-XX:ZUncommit` và các tham số liên quan điều khiển hành vi này. Uncommit có thể giảm resident memory khi heap co lại, nhưng nếu workload liên tục dao động, commit/uncommit có thể ảnh hưởng đến footprint và latency cấp phát.

Đừng đánh giá memory usage chỉ bằng `-Xmx`: cần xem heap committed/used, RSS, native memory và container memory limit.

## 10. CPU và throughput trade-offs

### 10.1 Concurrent GC dùng CPU trong lúc ứng dụng chạy

ZGC giữ pause ngắn bằng cách chuyển công việc sang concurrent threads. Những thread này dùng CPU cùng với application threads. Nếu CPU quota thấp hoặc host đang oversubscribed, GC và ứng dụng cạnh tranh CPU.

Hệ quả có thể là:

- Pause vẫn ngắn nhưng request latency tăng do CPU contention.
- Throughput giảm khi GC worker chiếm tỷ lệ CPU đáng kể.
- Collection mất lâu hơn vì collector không nhận đủ CPU.
- Heap cần headroom lớn hơn nếu concurrent cycle không theo kịp allocation.

### 10.2 Số GC thread

ZGC có các tham số điều khiển số thread concurrent/parallel trong một số phiên bản. Thay đổi chúng có thể ảnh hưởng tốc độ collection và CPU contention. Không nên tăng thread count một cách tùy tiện: thêm GC thread có thể giúp collector bắt kịp allocation nhưng cũng lấy thêm CPU từ application.

Trước khi chỉnh flag, đo CPU usage, GC cycle duration, allocation rate và CPU throttling. Dùng defaults của JDK trước làm baseline.

### 10.3 Khi nào collector khác phù hợp hơn?

Nếu ứng dụng ưu tiên throughput, có CPU headroom hạn chế và chấp nhận pause dài hơn, G1 hoặc Parallel GC có thể là lựa chọn tốt hơn tùy workload. Nếu latency cực thấp là yêu cầu chính và có đủ CPU/heap headroom, ZGC đáng được benchmark.

Không có collector tốt nhất cho mọi ứng dụng. Hãy chọn theo SLA, allocation/live set, CPU, heap size và hành vi pause.

## 11. Đọc GC log của ZGC

### 11.1 Bật Unified Logging

Trên JDK 9 trở lên:

```bash
java -XX:+UseZGC \
  -Xlog:gc*,safepoint:file=gc-z.log:time,uptime,level,tags \
  -jar app.jar
```

Tag và mức log cụ thể có thể thay đổi theo JDK. Xem các tag được hỗ trợ bằng:

```bash
java -Xlog:help
```

### 11.2 Những chỉ số cần đọc

- Thời điểm bắt đầu/kết thúc từng GC cycle.
- Young/old collection trong Generational ZGC.
- Pause duration và safepoint synchronization time.
- Concurrent phase duration.
- Heap used/committed/capacity trước và sau collection.
- Allocation rate và dấu hiệu allocation stall.
- Promotion/old generation pressure.
- Relocation/remapping activity nếu log cung cấp.

Tên pha và format log phụ thuộc phiên bản. Đừng xây parser dựa vào một chuỗi log duy nhất nếu ứng dụng chạy nhiều JDK khác nhau.

### 11.3 Phân biệt pause với concurrent cycle duration

Một GC cycle có thể kéo dài nhiều millisecond hoặc lâu hơn trong khi các pause riêng lẻ rất ngắn. Cycle duration dài không tự động có nghĩa ứng dụng bị dừng suốt thời gian đó.

Để đánh giá latency, hãy nhìn pause distribution và safepoint logs. Để đánh giá throughput/CPU, hãy xem tổng concurrent GC work và mức sử dụng CPU. Hai góc nhìn trả lời hai câu hỏi khác nhau.

## 12. JFR và công cụ runtime

### 12.1 Bắt đầu JFR

```bash
jcmd <pid> JFR.start name=zgc settings=profile duration=120s filename=zgc.jfr
```

Sau đó:

```bash
jfr summary zgc.jfr
jfr metadata zgc.jfr
```

JFR có thể ghi các event GC, safepoint, CPU load, thread state và allocation tùy JDK/settings. Dùng metadata của recording để xác định event và field thực tế.

### 12.2 Câu hỏi điều tra bằng JFR

- CPU của GC worker có tăng trong lúc latency xấu không?
- Concurrent GC có trùng với CPU throttling hoặc application CPU saturation không?
- Allocation pressure có tăng trước khi cycle kéo dài không?
- Safepoint pause có ngắn nhưng thời gian reaching safepoint dài không?
- Thread nào đang tiêu thụ CPU hoặc giữ lock trong cùng khoảng thời gian?

### 12.3 `jcmd` và heap information

Có thể dùng các lệnh runtime như:

```bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
jcmd <pid> VM.info
```

Output tùy JDK và collector. `GC.heap_info` cung cấp snapshot heap summary; `VM.flags` cho biết flags; `VM.info` cho thêm thông tin runtime. Đây không thay thế GC log/JFR vì chỉ là snapshot hoặc summary.

### 12.4 Native memory

Heap usage không phải toàn bộ memory của process. ZGC và JVM còn dùng metadata, code cache, thread stacks, direct buffers, JNI/native allocations và các vùng native khác. Khi process bị OOM trong container dù Java heap chưa chạm `-Xmx`, hãy xem RSS, native memory tracking (nếu đã bật), direct memory và container limit.

## 13. Quy trình benchmark ZGC

### 13.1 Xác định workload

Trước khi so sánh collector, ghi lại:

- JDK vendor/version và JVM flags.
- Heap size, container memory/CPU quota.
- Allocation rate và live set.
- Tỷ lệ object sống ngắn/dài.
- Request rate, concurrency và payload distribution.
- SLA p50/p95/p99/p99.9 và throughput mục tiêu.

### 13.2 So sánh có kiểm soát

1. Dùng cùng ứng dụng, dataset và traffic profile.
2. Giữ cùng CPU/memory quota và cấu hình môi trường.
3. Chạy đủ warmup và thời gian ổn định.
4. Thu GC log, JFR và application latency metrics.
5. So sánh pause distribution, total GC CPU, throughput, allocation stalls và RSS.
6. Lặp lại nhiều lần để tránh kết luận từ một lần chạy.

Không so sánh một lần chạy ZGC với một lần chạy G1 trong môi trường khác nhau rồi quy toàn bộ chênh lệch cho collector.

### 13.3 Các chỉ số cần đặt cạnh nhau

| Chỉ số | Ý nghĩa |
|---|---|
| p99/p99.9 latency | Tác động tới tail latency mà người dùng cảm nhận. |
| Throughput | Công việc hoàn tất trên một đơn vị thời gian. |
| Pause max/percentiles | Độ dài các lần ứng dụng bị dừng. |
| Concurrent GC CPU | CPU dành cho marking/relocation và các pha concurrent. |
| Allocation rate | Tốc độ tạo object mới. |
| Live set | Dung lượng object còn sống cần giữ. |
| Heap headroom | Khoảng trống còn lại cho allocation trong khi GC chạy. |
| RSS/container memory | Footprint process và nguy cơ vượt memory limit. |

## 14. Khi ZGC không đạt latency kỳ vọng

### 14.1 Pause dài

Kiểm tra safepoint log và GC log để xác định pause đến từ root processing, VM operation, thread synchronization hay pha khác. Đừng giả định mọi pause đều là concurrent relocation.

### 14.2 Throughput giảm nhưng pause ngắn

Khả năng thường gặp là concurrent GC cạnh tranh CPU với ứng dụng. Kiểm tra CPU quota/throttling, GC worker utilization và cycle duration. Có thể cần tăng CPU headroom, thay đổi heap hoặc benchmark collector khác.

### 14.3 Allocation stall hoặc GC không theo kịp

Kiểm tra allocation rate, live set, heap headroom và thời gian concurrent cycle. Heap quá nhỏ hoặc CPU dành cho GC không đủ có thể khiến collector không tạo lại đủ vùng trống trước khi ứng dụng cần allocation.

### 14.4 Memory footprint cao

Xem `-Xms`, `-Xmx`, soft max, committed heap, uncommit behavior, direct memory, thread stacks và native allocation. Heap lớn không đồng nghĩa toàn bộ heap đã resident; ngược lại, process RSS có thể vượt heap usage do native memory.

### 14.5 Generational mode không đem lại lợi ích

Xem phân bố tuổi object, promotion, old generation pressure và số lượng young/old cycles. Nếu live set chủ yếu là object sống lâu, generational hypothesis có thể ít giúp hơn. Đảm bảo đang dùng đúng mode mặc định cho JDK hiện tại trước khi so sánh.

## 15. ZGC trong container

### 15.1 CPU quota và concurrent work

Trong container, CPU quota có thể giới hạn tổng CPU time của application và GC threads. ZGC cần CPU để hoàn tất concurrent cycle. Nếu quota quá thấp, GC có thể kéo dài và cạnh tranh với request processing.

### 15.2 Memory limit và heap headroom

`-Xmx` phải nằm trong giới hạn container cùng với native memory và overhead khác. Không đặt heap bằng toàn bộ memory limit; cần chừa chỗ cho metaspace, code cache, thread stacks, direct buffers, JNI và hệ thống.

### 15.3 Điều tra OOM trong container

Nếu container bị kill hoặc OOM dù heap chưa chạm `-Xmx`, kiểm tra:

- Container memory limit và cgroup memory events.
- Process RSS và native memory.
- Direct buffer usage.
- Thread count/stack memory.
- Heap committed/used và ZGC uncommit behavior.
- Native library hoặc JNI allocation.

GC không thể thu hồi native allocation không được quản lý như Java heap object. Heap dump có thể giúp phân tích Java object graph nhưng không giải thích toàn bộ native memory.

## 16. So sánh khái quát ZGC, G1 và Parallel GC

| Tiêu chí | ZGC | G1 | Parallel GC |
|---|---|---|---|
| Ưu tiên chính | Latency thấp, concurrent work. | Cân bằng latency/throughput với pause target. | Throughput cao, chấp nhận pause stop-the-world. |
| Công việc concurrent | Nhiều pha marking/relocation/remapping. | Có concurrent marking; evacuation chủ yếu trong pause. | Ít công việc concurrent hơn; nhiều work trong pause. |
| Reference barrier | Có load barrier và barrier strategy của ZGC. | Write barrier/card marking và remembered sets. | Có cơ chế GC phù hợp collector nhưng không cùng mô hình load barrier ZGC. |
| Pause | Mục tiêu rất ngắn; không bảo đảm mọi pause dưới ngưỡng cố định. | Có thể dài hơn tùy heap/live set và pause target. | Có thể tăng theo lượng live data/công việc collection. |
| CPU trade-off | Concurrent GC dùng CPU trong lúc ứng dụng chạy. | Có concurrent và stop-the-world phases. | Tập trung CPU vào collection pause. |
| Phù hợp | SLA tail latency nghiêm ngặt, heap lớn, đủ CPU/headroom. | Workload tổng quát cần cân bằng. | Workload throughput-bound, chấp nhận pause. |

Bảng là so sánh định hướng, không phải xếp hạng tuyệt đối. Kết quả thực tế phụ thuộc JDK, heap, live set, CPU và workload.

## 17. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| ZGC không bao giờ stop-the-world. | ZGC vẫn có các pha ngắn cần safepoint; phần lớn marking/relocation được làm concurrent. |
| Mọi pause ZGC luôn dưới 1 ms. | Đây là mục tiêu thiết kế trong điều kiện phù hợp, không phải cam kết tuyệt đối. |
| Heap càng lớn thì ZGC càng chậm theo tỷ lệ tương ứng. | ZGC giảm phụ thuộc pause vào heap size, nhưng live set, allocation và concurrent work vẫn quan trọng. |
| ZGC không dùng CPU vì chạy concurrent. | Concurrent GC tiêu thụ CPU song song với ứng dụng. |
| Colored pointer là API Java. | Đây là chi tiết encoding/reference metadata nội bộ; ứng dụng không được thao tác trực tiếp. |
| Load barrier giống volatile read. | Load barrier phục vụ GC relocation/remapping; volatile phục vụ JMM visibility/order. |
| ZGC luôn non-generational hoặc luôn generational trên mọi JDK. | Chế độ thay đổi theo phiên bản; JDK 23 mặc định generational, JDK 24 loại bỏ non-generational mode. |
| SoftMaxHeapSize là hard cap. | Đây là mục tiêu mềm; `-Xmx` vẫn là giới hạn heap tối đa. |
| Pause ngắn đồng nghĩa latency ứng dụng luôn thấp. | CPU contention, allocation stall, lock, I/O và downstream latency vẫn có thể làm request chậm. |
| Heap dump cho thấy toàn bộ process memory. | Heap dump tập trung Java heap; native/direct memory cần công cụ khác. |

## 18. Quy trình lựa chọn và cấu hình ZGC

1. Xác định SLA latency, throughput và mức pause chấp nhận được.
2. Ghi nhận JDK vendor/version và xác nhận generational mode/flags được hỗ trợ.
3. Đo allocation rate, live set, object lifetime và heap headroom.
4. Đánh giá CPU quota, container memory limit và native memory overhead.
5. Bắt đầu từ cấu hình ZGC đơn giản với `-XX:+UseZGC`; chỉ thêm flags khi có giả thuyết đo được.
6. Bật GC Unified Logging và JFR để quan sát pause, concurrent cycle, CPU và allocation.
7. Benchmark với traffic/dataset đại diện; so sánh p99/p99.9, throughput, GC CPU, RSS và allocation stalls.
8. Điều chỉnh heap/soft max/CPU resources dựa trên bằng chứng, không chỉ theo một pause.
9. Kiểm tra hành vi khi burst traffic, live set tăng và downstream chậm.
10. Ghi lại JDK/flags/metrics để có thể tái lập và so sánh sau nâng cấp.

## 19. Những điểm cần ghi nhớ

- ZGC là collector hướng đến latency thấp, thực hiện phần lớn marking và relocation concurrent với ứng dụng.
- ZGC vẫn có safepoint/stop-the-world phases ngắn; “low pause” không có nghĩa “không pause”.
- Colored pointers mang metadata trạng thái reference để hỗ trợ marking, relocation và remapping.
- Load barrier kiểm tra reference khi đọc; slow path có thể xử lý forwarding/remap và reference healing.
- Concurrent relocation di chuyển object trong lúc ứng dụng chạy; barrier giúp reference cũ tiếp tục được xử lý an toàn.
- Generational ZGC tách young và old để thu gom object ngắn hạn thường xuyên hơn; lợi ích phụ thuộc phân bố lifetime.
- JDK 21–22 có thể cần bật `-XX:+ZGenerational`; JDK 23 mặc định generational; JDK 24+ không còn non-generational mode.
- ZGC cần CPU và heap headroom để concurrent cycle theo kịp allocation; pause ngắn không bảo đảm throughput cao.
- `-Xmx` là hard maximum heap; `SoftMaxHeapSize` là mục tiêu mềm; cần tính cả native memory và container limit.
- Đọc GC log, safepoint log và JFR cùng application latency để phân biệt pause, concurrent CPU cost và allocation pressure.
- ZGC, G1 và Parallel GC phục vụ các ưu tiên khác nhau; lựa chọn phải dựa trên workload và SLA.

Khi chọn ZGC, hãy đánh giá đồng thời pause, concurrent CPU, allocation rate, live set và heap headroom. Colored pointers và load barriers cho phép collector di chuyển object trong khi ứng dụng tiếp tục chạy; generational mode tận dụng vòng đời object; nhưng tất cả đều có chi phí cần đo. Cấu hình tốt là cấu hình đáp ứng tail-latency mục tiêu mà không làm cạn CPU, heap hoặc tài nguyên container.
