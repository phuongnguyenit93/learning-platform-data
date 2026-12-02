# JVM runtime metrics, heap, GC và luồng thực thi

Một trace chậm cho biết request mất thời gian ở đâu trong đường gọi đã được instrument. JVM runtime metrics bổ sung góc nhìn về trạng thái của tiến trình trong cùng thời điểm: heap có chịu áp lực không, garbage collection có tăng không, thread có tăng bất thường không và tài nguyên có đang bị giới hạn không.

Để điều tra đúng, cần đọc các tín hiệu này cùng nhau. Heap cao chưa chứng minh memory leak; nhiều thread chờ chưa chứng minh deadlock; GC count tăng chưa nói được request đã bị dừng bao lâu. Bài học này trình bày cách thu và sử dụng runtime metrics của ứng dụng Java/Spring Boot trong Datadog để xây giả thuyết có bằng chứng.

## 1. Runtime metrics trả lời câu hỏi nào?

Phân biệt ba lớp quan sát:

| Lớp dữ liệu | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Metrics ứng dụng/APM | Người dùng đang nhận kết quả như thế nào? | Request rate, error rate, latency |
| JVM runtime metrics | Tiến trình Java đang sử dụng và chờ tài nguyên ra sao? | Heap, GC, thread count, direct buffers |
| Metrics host/container | Môi trường cấp tài nguyên cho tiến trình như thế nào? | CPU, memory limit, throttling, restart |

Ví dụ cùng một triệu chứng latency tăng có thể đi theo nhiều hướng:

```text
Latency tăng
├─ Dependency span tăng mạnh → kiểm tra dịch vụ bên ngoài
├─ GC pause tăng cùng thời điểm → kiểm tra áp lực bộ nhớ và cấp phát
├─ Worker bận, queue tăng → kiểm tra bão hòa pool hoặc dependency chậm
├─ CPU bị giới hạn → kiểm tra CPU thực tế, throttling và tải
└─ Chỉ một instance khác biệt → kiểm tra JVM và cấu hình của instance đó
```

Đây là sơ đồ đặt giả thuyết. Việc hai đồ thị tăng cùng lúc chưa đủ chứng minh quan hệ nhân quả; cần dữ liệu chi tiết hơn để xác nhận.

## 2. Xác nhận đường thu runtime metrics

Trong cấu hình Java tracer hỗ trợ runtime metrics, dữ liệu runtime được thu từ JVM và gửi tới Datadog Agent. Java có các tùy chọn như `DD_RUNTIME_METRICS_ENABLED` và `DD_RUNTIME_METRICS_RUNTIME_ID_ENABLED`; kiểm tra giá trị và phạm vi hỗ trợ của phiên bản tracer đang dùng thay vì suy từ việc trace HTTP đã xuất hiện. [Tài liệu cấu hình Java SDK](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Một cấu hình lab minh họa khi JVM và Agent cùng host, dùng DogStatsD qua UDP:

```bash
DD_SERVICE=orders-api \
DD_ENV=dev \
DD_VERSION=1.4.0 \
DD_RUNTIME_METRICS_ENABLED=true \
DD_AGENT_HOST=127.0.0.1 \
DD_DOGSTATSD_PORT=8125 \
DD_TRACE_AGENT_URL=http://127.0.0.1:8126 \
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -jar /opt/orders/orders-api.jar
```

Ví dụ giả định tracer, artifact và Agent đã được chuẩn bị. Không coi nó là cấu hình chung cho mọi container, socket hay phiên bản JMXFetch. Nếu đã có cấu hình riêng cho đích gửi metrics, đối chiếu giá trị thực tế của đường thu đó.

Hai cổng trong ví dụ có mục đích khác nhau:

| Luồng | Đích minh họa | Điều cần kiểm tra |
| --- | --- | --- |
| Trace APM | HTTP tới trace receiver ở 8126 | Tracer gửi và Agent nhận trace |
| Runtime metrics qua DogStatsD | UDP tới 8125 | Client gửi metrics và Agent nhận được datagram |

DogStatsD mặc định dùng UDP 8125 trong cấu hình Agent thông thường và cũng hỗ trợ các cách kết nối khác tùy môi trường. Trace đi được qua một endpoint không chứng minh đường metrics hoạt động. [Tài liệu DogStatsD](https://docs.datadoghq.com/extend/dogstatsd/).

Trong container, `127.0.0.1` là loopback của môi trường mạng container. Đổi sang endpoint mà JVM thực sự truy cập được và cấu hình receiver tương ứng; đừng chỉ đổi endpoint trace rồi quên đường metrics.

## 3. Tránh thu cùng JVM qua nhiều đường mà không biết

Một JVM có thể đã được thu qua Java tracer, một cấu hình JMX của Agent, Micrometer hoặc một pipeline OpenTelemetry. Các nguồn này có thể khác tên metric, tag, đơn vị, khoảng lấy mẫu và ý nghĩa.

Trước khi dựng dashboard, xác định:

- Metric đến từ nguồn nào.
- Nó mô tả một JVM, một pool hay tổng của nhiều tiến trình.
- Tag nào phân biệt đúng instance.
- Có đường thu thứ hai đang gửi cùng metric với cùng tập tag không.

Không cộng hai đường thu cùng một giá trị rồi gọi đó là tổng heap. Nếu cần giữ hai nguồn để chuyển đổi, đặt phạm vi hoặc nhận diện rõ ràng và kiểm tra kết quả trong giai đoạn song song.

Với Agent JMX integration, có quy trình cấu hình và xác nhận riêng. Không cần mở remote JMX chỉ vì muốn xem heap nếu đường runtime metrics đang dùng đã đáp ứng nhu cầu. [Tài liệu Java integration](https://docs.datadoghq.com/integrations/java/).

## 4. Dùng đúng danh tính tiến trình khi xem metrics

`service`, `env` và `version` giúp chọn ứng dụng và phiên bản. Với điều tra một JVM, cần thêm chiều nhận diện instance phù hợp, chẳng hạn host/container cùng `runtime_id` khi đường thu hỗ trợ.

`runtime_id` giúp liên hệ dữ liệu với một lần chạy ứng dụng. Không xem nó là tên service, không mặc định nó bằng PID của hệ điều hành và không nối các lần restart thành một tiến trình liên tục chỉ vì chúng cùng `service`.

Khi service có nhiều instance, xem ít nhất hai góc nhìn:

| Góc nhìn | Mục đích |
| --- | --- |
| Tổng quan service | Phát hiện xu hướng chung và thời điểm bắt đầu bất thường |
| Từng instance/JVM | Phát hiện một tiến trình lệch khỏi phần còn lại |

Ví dụ chín instance dùng heap 30%, một instance dùng 95%. Trung bình có thể vẫn trông bình thường trong khi instance 95% đang xử lý nhiều request lỗi hoặc sắp restart. Cần bảng hoặc biểu đồ theo instance để nhìn thấy ngoại lệ.

Giữ mức cardinality có mục đích. Không gắn request ID, user ID hoặc nội dung URL động vào mọi runtime metric. Những chiều đó không cần thiết để mô tả một JVM và có thể làm lượng time series tăng mạnh.

## 5. Hiểu used, committed và max của heap

Heap là vùng bộ nhớ JVM dùng cho các đối tượng và mảng. Khi xem memory usage, ba khái niệm thường gặp là:

| Giá trị | Cách đọc |
| --- | --- |
| Used | Phần đang được ghi nhận là sử dụng trong vùng đo |
| Committed | Phần JVM đã được cấp để có thể sử dụng cho vùng đó |
| Max | Giới hạn tối đa được báo cáo cho vùng đo, nếu xác định được |

Các giá trị mô tả bộ nhớ do JVM quản lý; chúng không phải ba phần để cộng lại. Ví dụ used 1,2 GiB, committed 2 GiB và max 3 GiB không có nghĩa tiến trình dùng 6,2 GiB. [Tài liệu MemoryMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html).

Một số tên metric phổ biến của đường thu Java Datadog:

```text
jvm.heap_memory
jvm.heap_memory_committed
jvm.heap_memory_max
jvm.non_heap_memory
jvm.thread_count
```

Danh sách metric và đơn vị cần được kiểm tra theo đường thu thực tế trong Metrics Explorer. Không thay một tên metric Micrometer hoặc OpenTelemetry vào công thức dùng metric JMX rồi mặc định chúng có cùng cấu trúc. [Danh sách Java runtime metrics](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/?tab=java).

Nếu `max` không được xác định hoặc không có giá trị dương hợp lệ, không tính phần trăm bằng cách chia cho nó. Hiển thị thiếu dữ liệu hoặc chọn một chỉ số phù hợp hơn; biến mẫu số không hợp lệ thành 0% sẽ che vấn đề.

## 6. Tính tỷ lệ heap theo đúng JVM

Khi cả used và max cùng mô tả một JVM trong cùng thời điểm:

```text
Heap usage ratio = heap used / heap max
```

Ví dụ:

```text
Used = 1,5 GiB
Max  = 2,0 GiB
Ratio = 75%
```

Đây là tỷ lệ sử dụng heap được báo cáo, không phải tỷ lệ bộ nhớ container đã dùng. Cần giữ cùng phạm vi tag và cùng cách tổng hợp thời gian cho tử số và mẫu số.

Không lấy maximum used của instance A chia maximum max của instance B. Với nhiều JVM có heap khác nhau, hai cách tổng hợp có ý nghĩa khác nhau:

```text
Tỷ lệ theo dung lượng toàn nhóm = tổng used / tổng max
JVM chịu áp lực nhất            = max(tỷ lệ used/max của từng JVM)
```

Ví dụ JVM A dùng 1/2 GiB, JVM B dùng 7/8 GiB:

```text
Toàn nhóm: (1 + 7) / (2 + 8) = 80%
JVM cao nhất: max(50%, 87,5%) = 87,5%
```

Cả hai đều có thể hữu ích, nhưng phục vụ hai quyết định khác nhau. Điều tra một instance sắp cạn heap cần góc nhìn thứ hai.

Với biểu đồ gauge, quan sát mức hiện tại, xu hướng và phân bố theo instance; không cộng các điểm used theo thời gian rồi gọi đó là lượng bộ nhớ đã tiêu thụ.

## 7. Heap cao, răng cưa và dấu hiệu giữ đối tượng

Đồ thị heap thường có các đoạn tăng do cấp phát rồi giảm khi GC thu hồi được bộ nhớ. Hình răng cưa có thể hoàn toàn phù hợp với hoạt động bình thường.

Để phân biệt các tình huống, hỏi:

| Quan sát | Giả thuyết ban đầu | Bằng chứng tiếp theo |
| --- | --- | --- |
| Used tăng rồi giảm về mức nền tương tự | Cấp phát tạm thời và GC vẫn thu hồi được | Traffic, allocation và GC behavior |
| Mức nền sau những lần thu gom phù hợp tăng dần | Tập đối tượng được giữ đang lớn lên | Cache, queue, session, workload và phân tích đối tượng |
| Used luôn cao nhưng latency ổn định | Working set lớn hoặc chính sách GC phù hợp | Xu hướng dài hơn, headroom và mục tiêu độ trễ |
| Used tăng khi dependency chậm | Request/queue giữ nhiều dữ liệu trong lúc chờ | Số request đồng thời, queue, retry và timeout |
| Heap ổn định nhưng memory process/container tăng | Nguồn ngoài heap hoặc thay đổi cách đo | Direct buffers, thread, native memory và metrics hệ điều hành |

“Mức nền sau GC tăng” chỉ là tín hiệu cần điều tra. Nó còn có thể do cache warmup, tăng dữ liệu hợp lệ, batch dài hoặc workload thay đổi. Chứng minh leak cần xác định đối tượng được giữ và đường tham chiếu ngoài ý định, không chỉ nhìn một đường metric đi lên.

Không ép chạy full GC trên production chỉ để làm đẹp biểu đồ hoặc để có một điểm đo. Một phép thử can thiệp GC có thể ảnh hưởng độ trễ và làm thay đổi chính hành vi đang điều tra.

## 8. Heap không bằng bộ nhớ toàn tiến trình

Ngoài heap, tiến trình Java còn có các vùng và chi phí khác: metadata lớp, code do JIT tạo, direct buffers, thread stacks và các phần native của JVM/thư viện. Giá trị RSS hoặc bộ nhớ container còn chịu định nghĩa của hệ điều hành, chia sẻ trang nhớ và cách tính của nền tảng.

Vì vậy, không dùng một đẳng thức giản đơn như:

```text
RSS = heap used
```

Cũng không mặc định cộng mọi metric pool với nhau sẽ tái tạo chính xác memory usage của container.

Một ngân sách bộ nhớ cần chừa chỗ cho các thành phần ngoài heap. Đặt `-Xmx` bằng toàn bộ memory limit của container có thể làm tiến trình thiếu chỗ cho các phần còn lại dù heap chưa đạt giới hạn.

Ví dụ minh họa:

```text
Container limit:      4 GiB
Heap max:            3 GiB
Heap used:           2 GiB
Container memory:    gần giới hạn
```

Tình huống này chưa cho phép kết luận “còn 1 GiB heap nên an toàn”. Cần kiểm tra memory toàn container, native/direct memory, thread và những thành phần khác trong phạm vi container. Nếu container có sidecar, phải phân biệt memory từng container với tổng pod.

Một restart do OOM ở tầng container cũng khác với Java ném `OutOfMemoryError`. Đối chiếu trạng thái kết thúc tiến trình, event nền tảng và log JVM để biết cơ chế nào đã xảy ra.

## 9. Đọc GC bằng tần suất, thời gian và mức thu hồi

Ba câu hỏi cần tách:

1. GC xảy ra thường xuyên đến mức nào?
2. Nó dùng bao nhiêu thời gian hoặc gây những pause nào?
3. Sau các đợt thu gom thích hợp, bộ nhớ được thu hồi có đủ không?

GC count cao không tự chứng minh hệ thống chậm. Nhiều lần thu gom ngắn có thể ít ảnh hưởng hơn một số lần pause dài. Ngược lại, tổng thời gian GC thấp không loại trừ một pause đơn lẻ gây timeout.

Tên và ý nghĩa GC metrics phụ thuộc collector, JVM và cấu hình thu. Với Datadog Java integration, một số metric có chữ `count` nhưng được mô tả là rate; một số metric `collection_time` được mô tả theo phần thời gian và đơn vị permille khi dùng cấu hình GC metrics tương ứng. Đọc metadata thay vì suy từ hậu tố tên. [Mô tả metric GC của Java integration](https://docs.datadoghq.com/integrations/java/).

Các nguyên tắc tính toán:

| Dạng dữ liệu thực tế | Cách sử dụng |
| --- | --- |
| Counter tích lũy từ lúc JVM chạy | Tính chênh lệch/rate, xử lý reset khi restart |
| Rate đã được tính sẵn | Không tự đạo hàm thêm lần nữa |
| Fraction hoặc phần nghìn thời gian | Đổi đơn vị đúng trước khi biểu diễn phần trăm |
| Thời lượng pause từng sự kiện | Phân tích phân bố, cực trị và cửa sổ request bị ảnh hưởng |
| Tổng thời gian collection | Không mặc định bằng phân bố pause của request |

Không mặc định young/minor, old/major và full GC là các nhóm có ý nghĩa hoàn toàn giống nhau với mọi collector. Đọc tên collector và loại sự kiện thực tế trước khi tạo ngưỡng hoặc kết luận.

## 10. Ví dụ đọc thời gian GC đúng đơn vị

Giả sử một nguồn chẩn đoán đã xác nhận có các pause không chồng lấn, tổng 800 ms trong cửa sổ 60 giây:

```text
Pause fraction = 800 ms / 60.000 ms ≈ 1,33%
```

Nếu 800 ms gồm một pause 700 ms và các pause nhỏ còn lại, request trùng pause 700 ms có thể bị ảnh hưởng rõ rệt dù tỷ lệ 1,33% nhìn có vẻ nhỏ. Không thể suy p95 hoặc p99 pause chỉ từ tổng 800 ms.

Đây là ví dụ toán học cho nguồn pause đã biết, không phải công thức áp thẳng lên mọi `jvm.gc.*` metric. Nếu metric đã là phần nghìn thời gian, ví dụ 10‰, nó tương đương 1%; không chia tiếp cho độ dài cửa sổ như một counter milliseconds.

Các collector có thể làm một phần công việc đồng thời với ứng dụng. Thời gian collection và thời gian stop-the-world không phải lúc nào cũng cùng một đại lượng. Để xác nhận pause ảnh hưởng request, có thể cần GC logs hoặc sự kiện JFR đúng thời gian, không chỉ metric tổng hợp.

## 11. Đọc thread count cùng pool, queue và trạng thái

Thread count cho biết quy mô luồng theo phạm vi collector đo, không cho biết trực tiếp bao nhiêu worker đang xử lý request hay mức sử dụng CPU.

Trong Spring Boot, cần phân biệt:

| Đối tượng | Điều nên quan sát |
| --- | --- |
| Tổng thread JVM | Xu hướng tăng/giảm, thay đổi sau release hoặc restart |
| HTTP worker pool | Active, giới hạn, queue và thời gian chờ nếu có metrics |
| Executor nghiệp vụ | Active, queue, completed, rejected theo cấu hình có thật |
| Connection pool | Active, idle, pending, timeout |
| Event loop/reactive scheduler | Tác vụ chặn, backlog và khả năng phục vụ |

Không mặc định runtime metrics tự có mọi metric executor hoặc pool. Có thể cần instrumentation ứng dụng, Micrometer hay integration bổ sung; giữ rõ nguồn dữ liệu.

Ví dụ dependency chậm làm worker chờ I/O lâu. Tổng thread JVM có thể không tăng nếu pool bị giới hạn, nhưng queue và latency tăng mạnh. Chỉ đặt cảnh báo “thread count tăng” sẽ bỏ sót dạng bão hòa này.

Ngược lại, một pool khởi tạo sẵn nhiều thread đang chờ công việc có thể có thread count cao trong khi ứng dụng khỏe. Tăng thread pool tiếp chưa chắc cải thiện throughput; nó có thể tăng cạnh tranh CPU, bộ nhớ stack và tải downstream.

## 12. Hiểu trạng thái thread trước khi kết luận

Các trạng thái Java thường gặp:

| Trạng thái | Ý nghĩa khái quát khi đọc thread dump |
| --- | --- |
| `RUNNABLE` | Đang thực thi hoặc có thể thực thi theo góc nhìn JVM |
| `BLOCKED` | Chờ monitor lock để đi vào vùng đồng bộ tương ứng |
| `WAITING` | Chờ một hành động khác mà không có timeout xác định |
| `TIMED_WAITING` | Chờ với giới hạn thời gian |

Trạng thái JVM không tương đương trạng thái lập lịch của hệ điều hành. `RUNNABLE` không chứng minh thread đang dùng CPU liên tục; `BLOCKED` có nghĩa cụ thể về monitor, không phải nhãn chung cho mọi kiểu chờ I/O. [Tài liệu Thread.State](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.State.html).

Một worker chờ queue rỗng có thể ở `WAITING` hoặc `TIMED_WAITING` và đó là trạng thái bình thường. Một luồng chờ connection pool cũng cần được giải thích bằng stack và trạng thái pool, thay vì chỉ dựa vào tên trạng thái.

Để nhận diện contention hoặc deadlock, xem stack, lock owner và quan hệ chờ giữa các thread. Lấy nhiều snapshot trong một khoảng ngắn có thể giúp phân biệt trạng thái thoáng qua với đường chờ kéo dài. Chỉ nhiều thread `BLOCKED` chưa đủ chứng minh có chu trình deadlock.

## 13. Giới hạn khi ứng dụng dùng virtual threads

Nếu ứng dụng dùng virtual threads, phải biết metric thread đang đếm loại nào. `ThreadMXBean` trong Java 21 quản lý platform threads và không bao gồm virtual threads trong những bộ đếm tương ứng. Do đó, một chỉ số lấy từ nguồn này không thể được mặc định xem là tổng số virtual thread của ứng dụng. [Tài liệu ThreadMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html).

Không so sánh trực tiếp “thread count trước và sau chuyển virtual threads” nếu định nghĩa dữ liệu không còn tương đương. Kiểm tra thêm số tác vụ đang xử lý, giới hạn downstream, độ dài hàng chờ và công cụ profiling/chẩn đoán phù hợp với JDK đang chạy.

Cũng không chuyển từ triệu chứng “ít platform threads” sang kết luận “còn nhiều khả năng xử lý”. Hệ thống vẫn có thể bão hòa CPU, connection pool hoặc dịch vụ ngoài dù số thread nền không lớn.

Các chi tiết về scheduler, carrier và hành vi pinning có thể thay đổi theo JDK. Dùng tài liệu đúng phiên bản và bằng chứng của tiến trình thực tế trước khi tối ưu.

## 14. Tổ chức dashboard để nhìn được quan hệ

Một dashboard JVM hữu ích có thể chia thành bốn vùng:

### Tác động lên ứng dụng

Request rate, error rate, latency cùng thông tin deployment. Đây là nơi xác định bất thường có ảnh hưởng thực tế hay chỉ là biến động tài nguyên.

### Bộ nhớ

Heap used/committed/max, tỷ lệ per JVM, non-heap, direct buffers nếu có và memory container/process. Hiển thị instance khác biệt thay vì chỉ trung bình service.

### GC

Tần suất, thời gian theo đúng đơn vị, collector và dữ liệu pause bổ sung khi có. Cùng một trục thời gian với heap và latency giúp đặt giả thuyết dễ hơn.

### Thực thi và giới hạn

Thread count, CPU, throttling, pool/queue/connection metrics và restart. Đặt annotation khi có scale, đổi giới hạn tài nguyên hoặc nâng cấp JVM/tracer.

Ví dụ phân tích một sự kiện:

```text
10:10  Dependency payment bắt đầu tăng latency
10:11  Request đồng thời và hàng chờ trong orders tăng
10:12  Heap used tăng do nhiều request đang giữ dữ liệu
10:13  GC tăng, latency orders tiếp tục xấu đi
```

Chuỗi thời gian gợi ý dependency chậm có thể là tác nhân đầu, còn heap/GC là hậu quả khuếch đại. Đây vẫn là giả thuyết cần kiểm tra trace và dữ liệu pool. Nếu chỉ thấy heap cao rồi tăng `-Xmx`, có thể bỏ qua nguyên nhân tạo backlog.

## 15. Quy trình điều tra một JVM có latency tăng

### Bước 1: Khoanh vùng tác động

Chọn service, môi trường, phiên bản và thời gian. Xác định tất cả instance bị ảnh hưởng hay chỉ một nhóm. Đối chiếu traffic và release.

### Bước 2: Kiểm tra chất lượng dữ liệu

Xác nhận runtime metrics còn về đều, tiến trình có restart không và tag có thay đổi không. Một đường heap đột ngột về thấp có thể do JVM mới khởi động, không phải GC vừa giải phóng hết.

### Bước 3: Đặt metrics cạnh traces

Mở các trace lỗi/chậm cùng instance nếu liên kết có sẵn. Xem dependency, thời gian chờ và các đoạn không được instrument. Một khoảng trống trong trace không tự chứng minh có GC pause; cần nguồn sự kiện phù hợp để xác nhận.

### Bước 4: Chọn giả thuyết rồi thu bằng chứng chi tiết

| Giả thuyết | Bằng chứng có thể bổ sung |
| --- | --- |
| Cấp phát quá nhiều đối tượng tạm thời | Allocation profiling hoặc JFR |
| Giữ đối tượng ngoài ý định | Phân tích heap/đường tham chiếu theo quy trình chẩn đoán |
| Contention hoặc deadlock | Thread dump, lock owner và snapshot lặp |
| Thread chờ downstream | Trace dependency, stack và pool metrics |
| Container thiếu CPU/bộ nhớ | Metrics giới hạn, throttling, event và trạng thái kết thúc |

Dùng công cụ tương thích với JDK và quyền tiến trình. Thread dump, JFR và heap dump có chi phí cùng mức chi tiết khác nhau; chọn theo giả thuyết. Heap dump còn có thể chứa dữ liệu ứng dụng, nên phải quản lý nơi lưu và quyền truy cập theo quy trình vận hành.

### Bước 5: Thay đổi nhỏ và đo lại

Nếu sửa timeout, giới hạn pool, cache hoặc heap, ghi thời điểm và phạm vi áp dụng. So sánh cùng loại traffic sau warmup. Đo cả latency/error lẫn tài nguyên để tránh đẩy nút nghẽn sang dependency khác.

## 16. Xây cảnh báo từ áp lực thực tế

Không có một ngưỡng heap hoặc thread count dùng tốt cho mọi JVM. Chọn ngưỡng từ baseline, collector, giới hạn và mục tiêu vận hành.

Một số ý tưởng cần điều chỉnh theo hệ thống:

| Điều kiện quan sát | Cách làm cảnh báo hữu ích hơn |
| --- | --- |
| Heap gần giới hạn kéo dài | Xem per JVM, GC behavior, traffic và mức nền sau thu gom phù hợp |
| GC overhead tăng | Dùng đúng đơn vị, cửa sổ đủ dài và đối chiếu latency |
| Thread tăng không giảm | Kiểm tra xu hướng, pool cấu hình và memory liên quan |
| Queue hoặc connection pending tăng | Kết hợp active/limit, timeout và downstream latency |
| Không có runtime metrics | Xử lý như thiếu quan sát, không diễn giải thành JVM dùng 0 tài nguyên |
| Một instance lệch mạnh | So với các instance cùng phiên bản và loại tải |

Một cảnh báo phải giúp người nhận biết service, instance, khoảng thời gian và bước kiểm tra tiếp theo. Chỉ gửi thông báo “heap cao” mà không có max hợp lệ, lịch sử hoặc liên kết dashboard thường tạo nhiều công việc phân loại lại.

Đừng dùng restart định kỳ như lời giải mặc định cho heap tăng. Restart có thể giảm tác động tạm thời, nhưng cần tiếp tục xác định dữ liệu nào bị giữ và tại sao.

## 17. Các sai lầm thường gặp

| Cách đọc sai | Cách kiểm tra lại |
| --- | --- |
| Heap used bằng RAM của JVM | Đối chiếu non-heap, native/direct và memory process/container |
| Heap lên cao là memory leak | Xem xu hướng sau thu gom phù hợp, workload và retained objects |
| GC count cao nghĩa là pause dài | Xem thời gian, phân bố pause và collector |
| Metric có hậu tố time luôn là milliseconds tích lũy | Đọc metadata, đơn vị và loại metric |
| Tổng thread là số request đang chạy | Xem worker pool, active/queue và loại thread |
| WAITING là lỗi | Xem stack và vai trò thread |
| Nhiều BLOCKED chắc chắn deadlock | Kiểm tra lock owner và chu trình chờ |
| RUNNABLE chắc chắn đang đốt CPU | Đối chiếu CPU profiling và trạng thái hệ điều hành |
| Trace về được thì runtime metrics phải về | Kiểm tra riêng đường metrics tới Agent |
| Trung bình service đủ để phát hiện JVM gần cạn heap | Xem phân bố và instance cao nhất |
| Thread metric luôn đếm cả virtual threads | Xác nhận nguồn và phạm vi đếm |
| Tăng heap hoặc pool luôn tăng throughput | Đo lại cả ứng dụng, GC, CPU và downstream |

## 18. Bài thực hành

Dùng một Spring Boot service thử nghiệm đã có tracing và runtime metrics. Giới hạn traffic thử, không tạo tải bộ nhớ không kiểm soát trên production.

Thực hiện:

1. Xác nhận nguồn runtime metrics, danh tính service và chiều nhận diện JVM.
2. Tạo dashboard gồm latency/error, heap, GC, thread và memory/CPU của môi trường.
3. Ghi baseline khi traffic ổn định, gồm Java version, collector, giới hạn tài nguyên và cấu hình heap.
4. Chạy một kịch bản tạo đối tượng tạm thời trong phạm vi thử, quan sát heap và GC rồi đối chiếu latency.
5. Chạy một kịch bản dependency chậm có kiểm soát, quan sát request đồng thời, queue/pool và heap.
6. Phân biệt các trạng thái thread bình thường với đường chờ kéo dài bằng công cụ chẩn đoán phù hợp.
7. Chọn một instance và giải thích vì sao số đo của nó khác trung bình service.
8. Viết một giả thuyết có bằng chứng, một giả thuyết đã loại và dữ liệu còn thiếu để kết luận.

Bài thực hành đạt mục tiêu khi có thể đọc các tín hiệu JVM trong bối cảnh request thực tế: bộ nhớ nào đang tăng, GC đang làm gì, thread đang chờ hay chạy ở đâu và giới hạn nào của môi trường có thể ảnh hưởng ứng dụng.