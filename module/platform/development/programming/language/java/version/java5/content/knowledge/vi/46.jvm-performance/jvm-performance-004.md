# Cơ chế JVM tự chọn cấu hình theo môi trường chạy (ergonomics)

## 1. JVM ergonomics là gì?

JVM ergonomics là cơ chế HotSpot tự lựa chọn một số cấu hình runtime dựa trên môi trường mà JVM đang chạy. Mục tiêu là cung cấp điểm khởi đầu hợp lý mà ứng dụng không phải chỉ định thủ công mọi tham số.

Các quyết định có thể chịu ảnh hưởng từ:

- Số CPU mà JVM có thể sử dụng.
- Dung lượng RAM mà tiến trình được phép dùng.
- Giới hạn CPU và bộ nhớ của container.
- Hệ điều hành, kiến trúc và loại runtime.
- Phiên bản JDK, vendor và collector được chọn.
- Các tùy chọn JVM mà người vận hành truyền vào.

Ergonomics có thể ảnh hưởng đến heap sizing, lựa chọn garbage collector, số worker nội bộ của GC, compiler threads và một số giới hạn runtime. Đây là các mặc định được tính theo môi trường, không phải một cấu hình cố định giống nhau trên mọi máy.

Điểm quan trọng: JVM tự chọn cấu hình ban đầu và một số tham số thích ứng; ứng dụng vẫn cần được đo đạc trong workload thật. Ergonomics không tự biết mục tiêu latency, throughput, giới hạn request hoặc mô hình concurrency của nghiệp vụ.

## 2. JVM nhìn thấy môi trường nào?

JVM dựa vào tài nguyên mà runtime và hệ điều hành báo cho nó. Trong môi trường bare metal hoặc VM, thông tin thường phản ánh CPU và bộ nhớ mà hệ điều hành cấp cho máy. Trong container, thông tin cần được đối chiếu với quota và memory limit của container.

Ví dụ, một host có 32 logical CPU và 64 GB RAM có thể chạy container chỉ được giới hạn 2 CPU và 2 GB RAM. JVM container-aware nên tính toán dựa trên tài nguyên mà container được phép sử dụng, không phải mặc nhiên lấy toàn bộ tài nguyên của host.

Một số yếu tố cần phân biệt:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Host CPU/RAM | Tài nguyên vật lý hoặc tài nguyên của VM bên dưới |
| Container CPU quota | Mức CPU runtime/container cho phép sử dụng theo thời gian |
| CPU affinity/cpuset | Tập CPU mà process được phép chạy |
| Container memory limit | Giới hạn bộ nhớ mà container có thể sử dụng |
| Container memory request | Mức tài nguyên được scheduler dùng để lập lịch; không nhất thiết là hard limit |
| JVM available processors | Số processor mà JVM nhận diện để tính toán một số cấu hình nội bộ |

Trong Kubernetes, memory limit và CPU limit có ý nghĩa khác nhau. Memory limit thường là giới hạn cứng; CPU limit thường được thực thi bằng quota/throttling. CPU request là mức tài nguyên dùng cho scheduling, không đồng nghĩa JVM luôn có thể chạy độc quyền số CPU đó.

## 3. Ergonomics và số processor

JVM dùng thông tin processor để lựa chọn một số cấu hình như số GC worker, compiler thread và các thành phần runtime khác. Có thể quan sát số processor JVM nhìn thấy qua API:

~~~java
public class RuntimeResources {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        System.out.println(
                "availableProcessors="
                + runtime.availableProcessors());
    }
}
~~~

`Runtime.availableProcessors()` trả về số processor có sẵn cho JVM theo cách runtime nhận diện. Giá trị này có thể nhỏ hơn số logical CPU của host khi JVM nhận diện container quota, cpuset hoặc giới hạn process.

Không dùng số core của host để suy ra số thread nội bộ JVM cần có. Cũng không nên mặc định rằng tăng số GC worker luôn làm GC nhanh hơn: nếu CPU quota nhỏ, quá nhiều worker có thể tranh CPU với application thread và làm tăng throttling.

## 4. Container-aware JVM

Các HotSpot JDK hiện đại có khả năng nhận diện giới hạn tài nguyên container trên Linux. Hỗ trợ container được đưa vào từ JDK 10 và được backport vào một số bản cập nhật JDK 8, thường gặp từ 8u191; chi tiết hỗ trợ cgroup v1/v2 phụ thuộc bản phân phối và phiên bản cụ thể.

Trên runtime hỗ trợ, container support được bật mặc định trong các môi trường phù hợp. Có thể kiểm tra hoặc cấu hình rõ ràng bằng:

~~~bash
java -XX:+UseContainerSupport -version
~~~

Không phải mọi vendor/JDK cũ đều có cùng hành vi. Trước khi dựa vào container awareness, kiểm tra phiên bản runtime, hệ điều hành, cgroup version và thông tin JVM thực tế.

Một container có memory limit nhỏ có thể làm JVM chọn max heap nhỏ hơn đáng kể so với cùng ứng dụng chạy trực tiếp trên host. Nếu JVM không nhận diện container limit, nó có thể tính heap và thread sizing theo host, làm tăng nguy cơ container bị OOM kill.

## 5. Ergonomics trong heap sizing

Heap là vùng bộ nhớ JVM dùng để cấp phát object. HotSpot tự chọn giá trị khởi đầu và giới hạn heap dựa trên bộ nhớ được nhận diện cùng các quy tắc của runtime.

Hai tùy chọn cơ bản:

| Tùy chọn | Vai trò |
| --- | --- |
| `-Xms` | Kích thước heap ban đầu |
| `-Xmx` | Kích thước heap tối đa |

Nếu không chỉ định, JVM chọn các giá trị theo ergonomics. Giá trị thực tế có thể khác giữa JDK, vendor, kiến trúc, collector và giới hạn container.

Khi cần giới hạn rõ ràng, có thể đặt:

~~~bash
java -Xms512m -Xmx2g -jar application.jar
~~~

Ví dụ này đặt heap ban đầu 512 MB và heap tối đa 2 GB. Đây chỉ là ví dụ cú pháp, không phải khuyến nghị cho mọi ứng dụng. Chọn con số dựa trên heap usage, allocation rate, GC pause, native memory và container limit đo được.

`-Xms` và `-Xmx` tác động đến heap, không phải tổng bộ nhớ process. Nếu đặt `-Xmx` gần bằng memory limit của container, JVM vẫn có thể bị OOM kill do phần bộ nhớ ngoài heap.

## 6. Heap percentage trong container

Các HotSpot runtime hiện đại cung cấp tùy chọn tỷ lệ RAM để tính heap theo lượng memory JVM nhận diện:

- `-XX:MaxRAMPercentage`: tỷ lệ dùng để tính giới hạn heap tối đa theo RAM mà JVM xem là khả dụng.
- `-XX:InitialRAMPercentage`: tỷ lệ dùng để tính heap ban đầu theo RAM khả dụng.

Ví dụ:

~~~bash
java -XX:InitialRAMPercentage=25.0 -XX:MaxRAMPercentage=60.0 -jar application.jar
~~~

Các giá trị 25% và 60% chỉ minh họa cách cấu hình. Giá trị mặc định thay đổi theo JDK/vendor và điều kiện runtime; không sao chép tỷ lệ này nếu chưa đo.

Khi chỉ định `-Xmx`, giá trị max heap được đặt tường minh và thường là yếu tố quyết định thay cho phép tính `MaxRAMPercentage`. Tránh đặt nhiều tham số mâu thuẫn rồi suy luận từ một tham số riêng lẻ; hãy xem flag cuối cùng JVM áp dụng.

Tỷ lệ heap phải để chỗ cho các vùng memory khác:

| Vùng memory | Ví dụ thành phần |
| --- | --- |
| Java heap | Object, array, dữ liệu ứng dụng |
| Metaspace | Metadata của class |
| Code cache | Mã native được JIT compiler tạo |
| Thread stacks | Stack của platform thread |
| Direct/off-heap buffers | NIO direct buffer và thư viện dùng native memory |
| GC/runtime native memory | Cấu trúc quản lý heap, GC và JVM |
| JNI/native libraries | Thư viện native và allocation ngoài heap |

Container limit phải đủ cho tổng memory của process và các thành phần liên quan, không chỉ heap. Nếu heap chiếm quá nhiều, metaspace, direct buffer hoặc thread stack có thể thiếu chỗ dù heap chưa chạm `-Xmx`.

## 7. CPU count và ActiveProcessorCount

Trên JDK 10 trở lên, `-XX:ActiveProcessorCount` cho phép chỉ định số processor mà JVM dùng khi tính toán một số cấu hình nội bộ:

~~~bash
java -XX:ActiveProcessorCount=2 -jar application.jar
~~~

Tùy chọn này hữu ích khi môi trường có CPU quota hoặc giới hạn scheduler mà JVM/provider chưa nhận diện đúng, hoặc khi cần mô phỏng số CPU trong kiểm thử.

Không dùng nó để “tăng CPU” thực tế. Đặt số lớn hơn tài nguyên được cấp không làm container có thêm CPU; có thể khiến JVM tạo quá nhiều worker và tăng contention.

Trước khi override, kiểm tra `Runtime.availableProcessors()`, container CPU quota/cpuset và số worker JVM đang tạo. Chỉ đặt giá trị tường minh khi có bằng chứng runtime nhận diện sai hoặc policy yêu cầu giới hạn cụ thể.

## 8. Ergonomics và lựa chọn garbage collector

HotSpot có thể chọn collector mặc định dựa trên JDK, nền tảng và cấu hình runtime. Collector mặc định đã thay đổi qua các thế hệ JDK; vì vậy không nên giả định một collector cụ thể luôn là mặc định trên mọi máy.

Các collector hiện đại thường gặp gồm:

- G1 GC: collector tổng quát, hướng tới cân bằng throughput và pause time.
- Parallel GC: hướng tới throughput, dùng các pha GC song song.
- ZGC: collector độ trễ thấp, khả năng hỗ trợ và đặc tính phụ thuộc JDK/phiên bản.
- Shenandoah: collector độ trễ thấp trên các bản phân phối hỗ trợ.

Không phải mọi collector đều có sẵn trong mọi vendor, platform hoặc build JDK. Kiểm tra runtime trước khi dùng một collector cụ thể.

Có thể yêu cầu collector tường minh, ví dụ:

~~~bash
java -XX:+UseG1GC -jar application.jar
~~~

Đây là override chính sách mặc định. Chỉ thay collector khi có mục tiêu đo được như pause time, throughput hoặc memory headroom và đã thử với workload đại diện.

## 9. GC ergonomics và pause goal

Collector có thể tự điều chỉnh một số vùng heap, số worker và chu kỳ thu gom dựa trên trạng thái runtime. Với G1, JVM dùng thông tin allocation, occupancy và pause goal để chọn cách thu gom phù hợp.

`-XX:MaxGCPauseMillis` là mục tiêu pause cho một số collector, không phải cam kết mọi pause luôn thấp hơn giá trị đó. Mục tiêu pause quá thấp có thể làm GC tăng công việc hoặc giảm throughput để cố đáp ứng.

Trước khi điều chỉnh GC:

1. Thu thập GC log trong workload đại diện.
2. Xác định pause time, frequency, allocation rate và thời gian concurrent work.
3. Kiểm tra heap occupancy sau GC và dấu hiệu promotion pressure.
4. Đối chiếu CPU throttling và memory limit của container.
5. Chỉ thay một nhóm tham số mỗi lần để biết tác động.

Không sao chép bộ cờ GC cũ từ một server khác. Một số cờ có thể đã đổi ý nghĩa, bị deprecated hoặc bị loại khỏi JDK mới.

## 10. Worker nội bộ và thread sizing

JVM có các thread nội bộ như:

- GC worker cho các pha thu gom song song.
- Concurrent GC worker cho công việc chạy đồng thời với application.
- JIT compiler thread để biên dịch method nóng.
- Service thread và các thread quản lý runtime khác.

Số lượng và hoạt động của chúng chịu ảnh hưởng từ processor count, collector, runtime version và workload. Tùy collector, các flag như `ParallelGCThreads` hoặc `ConcGCThreads` có thể điều chỉnh số worker, nhưng chỉ nên override sau khi quan sát GC log, CPU usage và pause behavior.

Phân biệt thread nội bộ JVM với thread pool của ứng dụng. JVM ergonomics không tự chọn số thread phù hợp cho mọi `ExecutorService` mà ứng dụng tự tạo. Kích thước application pool cần dựa vào loại tác vụ CPU-bound/I/O-bound, giới hạn downstream, latency và backpressure.

Trong container CPU limit nhỏ, application thread và GC/compiler worker cùng cạnh tranh quota. Nếu số thread tăng nhưng CPU quota không đổi, throughput có thể giảm và tail latency tăng.

## 11. Cách xem flag cuối cùng JVM áp dụng

`-XX:+PrintFlagsFinal` hiển thị giá trị flag sau khi JVM xử lý default và các override:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Trong output, chú ý:

- Tên flag.
- Giá trị cuối cùng.
- Nhãn nguồn/loại flag do runtime hiển thị, ví dụ ergonomic hoặc command line.
- Flag liên quan heap, collector, GC worker và compiler.

Để xem các cờ JVM được chọn khi startup:

~~~bash
java -XX:+PrintCommandLineFlags -version
~~~

Output và nhãn có thể thay đổi theo phiên bản JDK. Đây là cách quan sát runtime hiện tại, không phải hợp đồng rằng một giá trị sẽ giữ nguyên sau khi nâng JDK.

## 12. Quan sát một JVM đang chạy bằng jcmd

Với JVM đang chạy, dùng `jcmd` để xem cấu hình thực tế:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
jcmd <pid> GC.heap_info
~~~

Ý nghĩa:

| Lệnh | Thông tin |
| --- | --- |
| `VM.flags` | Các VM flags đang áp dụng |
| `VM.info` | Thông tin runtime/JVM và môi trường mà lệnh cung cấp |
| `GC.heap_info` | Tóm tắt trạng thái heap và collector theo implementation |

Tên lệnh và trường output phụ thuộc JDK. Xem danh sách lệnh được JVM hỗ trợ bằng:

~~~bash
jcmd <pid> help
~~~

Chạy dưới user có quyền attach phù hợp. Không attach tùy tiện vào process production nếu policy vận hành không cho phép.

## 13. Quan sát container và GC log

Trên JDK hỗ trợ container diagnostics, có thể yêu cầu thông tin hệ thống:

~~~bash
java -XshowSettings:system -version
~~~

Tùy chọn này có trên các JDK hiện đại, từ JDK 10. Để chẩn đoán container detection trên HotSpot có hỗ trợ unified logging:

~~~bash
java -Xlog:os+container=trace -version
~~~

GC log có thể được bật bằng unified logging:

~~~bash
java -Xlog:gc*=info -jar application.jar
~~~

Unified logging với `-Xlog` có từ JDK 9. Trên JDK cũ hơn, cú pháp log khác; không dùng lẫn cú pháp giữa runtime versions.

Đối chiếu log với memory limit, CPU quota và metrics của container. Log cho thấy JVM nhìn thấy bao nhiêu CPU/RAM; metrics container cho biết process thực sự tiêu thụ và có bị throttling/OOM hay không.

## 14. Tác động của môi trường và thay đổi cấu hình

Hai lần chạy cùng JAR có thể nhận cấu hình khác nhau khi:

- Chạy trên JDK/vendor khác nhau.
- Chạy ở bare metal, VM hoặc container khác nhau.
- CPU quota, cpuset hoặc memory limit thay đổi.
- Thay collector hoặc truyền thêm JVM options.
- Thay số thread, allocation rate hoặc workload.

Khi nâng JDK, hãy ghi lại baseline flags, heap, collector, GC logs và performance metrics trước/sau. Đừng giả định các giá trị ergonomic trước đây vẫn giữ nguyên.

Kiểm tra cả các nguồn options gián tiếp:

- Script khởi động và service definition.
- Biến môi trường `JAVA_TOOL_OPTIONS`.
- `JDK_JAVA_OPTIONS` trên runtime hỗ trợ.
- Cấu hình container image, orchestration manifest và launcher wrapper.

Một option được inject từ môi trường có thể làm kết quả khác với command line mà người vận hành nhìn thấy trong tài liệu deploy.

## 15. Khi nào nên để JVM tự chọn?

Nên bắt đầu với mặc định của JDK hiện tại khi:

- Ứng dụng chưa có baseline đo đạc đáng tin.
- Workload và giới hạn tài nguyên chưa ổn định.
- Chưa có bằng chứng collector mặc định là nguyên nhân gây vấn đề.
- Muốn tận dụng cải tiến mặc định khi nâng JDK.

Sau đó quan sát heap, GC, CPU, native memory và latency. Ergonomics là baseline tốt để bắt đầu; không phải bảo đảm hiệu năng tối ưu cho mọi workload.

Nếu cần cấu hình khác, ghi rõ mục tiêu và bằng chứng: ví dụ giảm memory footprint, giữ heap trong container limit, giới hạn số worker hoặc đáp ứng pause objective.

## 16. Khi nào nên override?

Override khi có một trong các lý do rõ ràng:

- Container memory limit thấp và cần dành headroom có tính toán cho native memory.
- JVM không nhận diện đúng CPU quota/cpuset.
- Ứng dụng có mục tiêu heap ổn định và đã đo được mức cần thiết.
- Workload có đặc tính latency/throughput cụ thể đã được benchmark.
- Policy vận hành yêu cầu giới hạn tài nguyên rõ ràng.

Một ví dụ cấu hình container:

~~~bash
java \
  -XX:InitialRAMPercentage=25.0 \
  -XX:MaxRAMPercentage=60.0 \
  -XX:ActiveProcessorCount=2 \
  -jar application.jar
~~~

Các giá trị chỉ là minh họa. Chỉ dùng `ActiveProcessorCount` khi cần điều chỉnh số processor JVM nhận diện; chỉ dùng tỷ lệ heap sau khi đã tính phần native memory và đo tải thực tế.

Không đặt đồng thời quá nhiều flag không hiểu rõ. Mỗi override nên có owner, mục tiêu, baseline, kết quả benchmark và kế hoạch bỏ hoặc điều chỉnh khi nâng JDK.

## 17. Ví dụ tính ngân sách bộ nhớ container

Giả sử container có memory limit 2 GiB. Không nên mặc định đặt `-Xmx2g`, vì heap không phải toàn bộ memory process.

Một cách lập ngân sách minh họa:

| Thành phần | Ngân sách minh họa |
| --- | ---: |
| Java heap tối đa | 1.0 GiB |
| Metaspace và code cache | 160 MiB |
| Thread stacks | 160 MiB |
| Direct/native buffers | 180 MiB |
| GC/JVM/native libraries | 180 MiB |
| Headroom cho biến động | 344 MiB |
| Tổng | 2 GiB |

Đây không phải tỷ lệ mặc định của JVM. Mức dùng thực tế phụ thuộc class count, số thread, direct buffer, JNI, collector và workload. Hãy đo RSS/container memory và native memory tracking nếu cần phân tích sâu.

Điểm cần nhớ là heap max phải để chỗ cho native memory và headroom. Nếu container bị OOM kill, JVM có thể không kịp ném `OutOfMemoryError` hoặc ghi heap dump.

Để phân tích native memory do JVM quản lý, có thể bật Native Memory Tracking từ lúc khởi động:

~~~bash
java -XX:NativeMemoryTracking=summary -jar application.jar
jcmd <pid> VM.native_memory summary
~~~

Native Memory Tracking có overhead và không nhất thiết thống kê toàn bộ allocation của thư viện native bên thứ ba. Đối chiếu kết quả với RSS/container metrics; không dùng NMT như phép đo thay thế toàn bộ memory của process.

## 18. Phân biệt Java heap OOM và container OOM kill

Hai tình huống không giống nhau:

| Tình huống | Dấu hiệu |
| --- | --- |
| Java heap hết chỗ | JVM có thể ném `OutOfMemoryError: Java heap space` |
| Native memory hết | Có thể gặp `OutOfMemoryError: unable to create native thread`, direct buffer memory hoặc lỗi native allocation |
| Container vượt memory limit | Kernel/container runtime có thể kill process; JVM có thể không tạo được heap dump hoặc log cuối |

Nếu chỉ theo dõi heap usage, có thể bỏ sót native memory pressure. Theo dõi thêm container working set/RSS, thread count, direct buffer, metaspace và process exit reason.

## 19. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Dùng số CPU/RAM của host cho container | JVM hoặc cấu hình có thể vượt tài nguyên container | Xác minh container-aware support và runtime view |
| Đặt `-Xmx` bằng memory limit | Không còn chỗ cho native memory | Dành headroom và đo tổng process memory |
| Cho rằng request bằng hard limit | Scheduler request không nhất thiết là memory ceiling | Phân biệt request và limit |
| Cố định GC worker quá sớm | Có thể tăng contention và CPU throttling | Đo trước khi override |
| Giả định collector mặc định giống mọi JDK | Default thay đổi theo version/vendor/platform | Kiểm tra flag cuối cùng |
| Coi `MaxGCPauseMillis` là cam kết | Đây là mục tiêu điều khiển, không phải SLA cứng | Đo pause distribution và throughput |
| Dùng `ActiveProcessorCount` để tăng CPU | Flag chỉ thay đổi processor count JVM dùng cho sizing | Điều chỉnh đúng quota và giới hạn thực |
| Chỉ xem heap để tìm OOM | Native memory có thể làm container bị kill | Theo dõi RSS, metaspace, stacks và direct buffers |
| Sao chép bộ cờ GC từ JDK cũ | Một số flag thay đổi hoặc bị loại bỏ | Kiểm tra trên đúng JDK mục tiêu |
| Không kiểm tra options inject từ môi trường | Runtime có thể nhận flag ngoài script chính | Kiểm tra JAVA_TOOL_OPTIONS/JDK_JAVA_OPTIONS |
| Nâng JDK mà không đo lại | Ergonomic defaults có thể thay đổi | So sánh baseline và workload sau nâng cấp |

## 20. Bài tập tự kiểm tra

### Bài 1: Ergonomics

JVM ergonomics giải quyết vấn đề gì?

**Đáp án:** Tự lựa chọn một số cấu hình runtime dựa trên tài nguyên và môi trường để cung cấp điểm khởi đầu hợp lý, giảm nhu cầu chỉ định thủ công mọi tham số.

### Bài 2: Container memory

Container có memory limit 2 GiB. Có nên đặt `-Xmx2g` không?

**Đáp án:** Không nên mặc định như vậy. Heap cần chừa chỗ cho metaspace, code cache, thread stacks, direct/native memory và headroom.

### Bài 3: Processor count

API Java nào cho biết số processor JVM nhận diện?

**Đáp án:** `Runtime.getRuntime().availableProcessors()`.

### Bài 4: Heap percentage

`MaxRAMPercentage` được dùng để làm gì?

**Đáp án:** Tính giới hạn heap tối đa theo tỷ lệ của RAM mà JVM xem là khả dụng; giá trị thực tế phụ thuộc runtime và các override khác.

### Bài 5: ActiveProcessorCount

`-XX:ActiveProcessorCount=2` có cấp thêm CPU vật lý cho container không?

**Đáp án:** Không. Nó chỉ điều chỉnh số processor JVM dùng khi tính một số cấu hình nội bộ.

### Bài 6: GC pause

`MaxGCPauseMillis` có bảo đảm mọi GC pause nhỏ hơn con số đã đặt không?

**Đáp án:** Không. Đây là mục tiêu cho collector, không phải cam kết SLA cứng.

### Bài 7: Quan sát flag

Lệnh nào giúp xem các VM flags sau khi JVM áp dụng default và override?

**Đáp án:** `java -XX:+PrintFlagsFinal -version`; với process đang chạy có thể dùng `jcmd <pid> VM.flags`.

### Bài 8: Container OOM

Vì sao container có thể bị OOM kill dù Java heap chưa đạt `-Xmx`?

**Đáp án:** Tổng memory process còn gồm metaspace, code cache, thread stacks, direct buffers, GC/JVM native memory và thư viện native.

## 21. Tài liệu đối chiếu

- [Java SE 25 Tools — java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): các tùy chọn JVM, heap và runtime flags.
- [Java SE 25 Tools — jcmd](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): quan sát JVM đang chạy.
- [HotSpot Virtual Machine Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/): ergonomics, heap sizing và garbage collector.
- [Java SE 25 API — Runtime.availableProcessors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#availableProcessors()): số processor có sẵn cho JVM.
- [JEP 8182070 — Container Awareness](https://openjdk.org/jeps/8182070): bối cảnh hỗ trợ nhận diện container trong JVM.

**Ghi nhớ:** JVM ergonomics tự chọn một số cấu hình dựa trên CPU, RAM, collector, JDK và container limits. Hãy quan sát giá trị thực tế bằng PrintFlagsFinal, jcmd và log; dành ngân sách cho native memory; chỉ override heap, GC hoặc processor count khi có mục tiêu và số liệu workload. Khi nâng JDK hoặc thay container limits, đo lại vì mặc định có thể thay đổi.
