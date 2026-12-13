# Dùng Java Flight Recorder để quan sát cấp phát và hành vi thực thi

Trong **DATA_ORIENTED_PROGRAMMING**, muốn tối ưu dữ liệu cần biết chương trình thực sự dành thời gian và bộ nhớ vào đâu. Một vòng quét mảng có thể được thiết kế để tận dụng cache locality, nhưng một bước tạo object trung gian trước vòng quét lại gây ra hàng gigabyte cấp phát. Một thao tác có vẻ CPU-bound có thể thực ra bị chặn bởi monitor, I/O hoặc các lần dừng của GC. Nếu chỉ nhìn thời gian chạy rồi kết luận “Java Stream chậm”, “GC là nguyên nhân” hoặc “cần SIMD”, ta có thể tối ưu sai chỗ.

**Java Flight Recorder (JFR)** là cơ chế ghi nhận sự kiện chẩn đoán được tích hợp trong JVM hiện đại. Nó cho phép quan sát một số hoạt động như **cấp phát object, lấy mẫu stack thực thi, garbage collection, thread, lock và I/O** với cấu hình và chi phí ghi nhận có thể kiểm soát. JFR không thay thế kiểm thử tính đúng, benchmark hay heap dump; nó bổ sung **bằng chứng về những gì JVM đã làm trong một khoảng thời gian**.

Bài thuộc chương **Chẩn đoán** của module **DATA_ORIENTED_PROGRAMMING**: biểu diễn rõ hợp đồng dữ liệu, giảm trạng thái biến đổi không cần thiết, tách xử lý khỏi mô hình dữ liệu và đánh giá bố trí bộ nhớ, tính cục bộ, ECS, batch, SIMD bằng phép đo. Mục tiêu là thiết kế quy trình **giả thuyết → ghi JFR → phân tích → thử thay đổi có đối chứng → đo lại**, không đọc một biểu đồ rồi vội vàng quy nguyên nhân.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích JFR ghi **event có timestamp, loại, metadata và đôi khi stack trace**, chứ không phải một bản ghi đầy đủ mọi câu lệnh Java.
- Khởi động và kiểm tra recording bằng `-XX:StartFlightRecording`, `jcmd`, `jfr`, sau đó mở tệp trong **JDK Mission Control (JMC)**.
- Phân biệt **allocation rate**, **allocation sample**, **số byte còn sống**, **heap committed/RSS** và **memory leak**.
- Dùng dữ liệu **execution samples** để phát hiện phương thức thường xuất hiện trên stack khi CPU đang hoạt động, đồng thời biết hạn chế của sampling.
- Đọc các dấu hiệu GC pause, heap pressure, lock contention, thread parking và blocking I/O mà không đồng nhất chúng với CPU hotspot.
- Thiết kế ví dụ Java 17 có hai cách biểu diễn cùng kết quả logic để tìm hiểu sự thay đổi của object allocation.
- Ghi nhận **điều kiện thu thập** (JDK, CPU, cài đặt JFR, thời gian, tải, GC) và tránh dùng bản ghi có độ phủ khác nhau làm bằng chứng so sánh tuyệt đối.
- Liên hệ các phát hiện với tối ưu **mảng nguyên thủy, SoA, ECS, batch, reuse buffer và SIMD** mà không làm sai hợp đồng về giá trị, sở hữu hay vòng đời dữ liệu.
- Xây checklist an toàn cho ghi JFR trong môi trường có dữ liệu nhạy cảm và kiểm tra sau tối ưu.

## 2. Bắt đầu bằng câu hỏi chẩn đoán cụ thể

Giả sử một dịch vụ xử lý hoạt động học tập:

```text
Nhận sự kiện → giải mã → validate → tạo batch
             → lọc và tính toán → tổng hợp → ghi kết quả
```

Mỗi sự kiện có `eventId`, `courseId`, `durationMs` và một payload. Nhóm phát triển nhận thấy khi tăng lượng sự kiện, **CPU cao và p95 latency tăng**. Có nhiều giả thuyết hợp lý:

1. Parser và serializer tạo nhiều `String`/`byte[]` ngắn sống.
2. Pipeline tạo một `Reading` object cho mỗi hàng dù phép tính chỉ cần `durationMs`.
3. Vòng tính truy cập object qua nhiều lớp tham chiếu, không tận dụng dữ liệu nguyên thủy liền nhau.
4. GC pause tăng vì live set hoặc allocation rate tăng.
5. Hàng đợi hoặc lock gây chờ; thread không thực sự dùng CPU để tính.
6. I/O đến nguồn hoặc sink là nút thắt.
7. Dữ liệu bị giữ trong cache/job registry, làm heap tăng qua nhiều lượt.

Không giả thuyết nào được xác nhận chỉ bằng một đồ thị “CPU 90%”. JFR giúp thu thập **loại bằng chứng tương ứng**:

| Câu hỏi | Nguồn JFR nên xem | Điều không thể kết luận từ đó |
| --- | --- | --- |
| Object nào được cấp phát đáng kể? | Allocation samples/event, thread allocation statistics | Không tự chỉ ra object nào còn sống lâu |
| Stack nào thường chạy khi CPU bận? | Execution samples và CPU load | Không bảo đảm đo chính xác thời gian cho từng lệnh |
| Có nhiều đợt GC dừng ứng dụng? | GC events, pause durations, heap summaries | Không tự chứng minh GC là nguyên nhân gốc |
| Có thời gian chờ lock/park? | Monitor enter, thread park, thread states | Không tự chứng minh lock là lỗi; có thể là chờ hợp lệ |
| I/O có chặn tiến trình? | File/socket read-write events nếu bật | Không thay thế distributed tracing end-to-end |
| Có leak/retention? | Old object sampling nếu hỗ trợ và được cấu hình; thêm heap dump | Allocation nhiều chưa phải retention |

Một báo cáo tốt viết **“trong giai đoạn ghi X, các allocation sample tập trung ở đường giải mã Y”** thay vì **“hàm Y đã cấp phát chính xác Z byte”** nếu công cụ chỉ lấy mẫu.

## 3. JFR ghi nhận điều gì?

JFR cung cấp **các sự kiện có tên**, ví dụ `jdk.ExecutionSample` và `jdk.GarbageCollection`. Sự kiện có thể mang:

- Thời điểm bắt đầu và/hoặc khoảng kéo dài.
- Loại event, các trường được mô tả trong metadata.
- Thread liên quan.
- Stack trace nếu event/recording đã bật và hỗ trợ.
- Thuộc tính riêng: class của object cấp phát, dung lượng, nguyên nhân GC, loại I/O, thời gian chờ...

**Không phải mọi sự kiện đều được ghi cho mỗi lần xảy ra.** Có cơ chế **sampling**, **threshold**, **periodic events** và **event disabled**. Một lệnh gọi rất nhanh có thể không xuất hiện trong mẫu CPU. Một monitor bị giữ trong thời gian ngắn hơn threshold có thể không tạo event contention mà bạn đang tìm.

### Mô hình khái niệm

```mermaid
flowchart TD
    A["JVM thực thi ứng dụng"] --> B["JFR events được bật"]
    B --> C["Sampling / threshold / periodic emission"]
    C --> D["Buffer JFR trong JVM"]
    D --> E["Recording .jfr"]
    E --> F["jfr CLI / JDK Mission Control"]
    F --> G["Giả thuyết và bằng chứng"]
    G --> H["Đối chứng + benchmark + kiểm thử"]
```

JFR thường có overhead tương đối thấp khi dùng một cấu hình phù hợp, nhưng **không phải zero-cost**. Bật nhiều event chi tiết, stack trace dày, ghi lâu hoặc cấu hình quá nhỏ có thể ảnh hưởng hoạt động và chất lượng dữ liệu; mức overhead phụ thuộc JDK, ứng dụng, tải và cấu hình.

## 4. Chuẩn bị môi trường và ranh giới phép quan sát

Các ví dụ dùng **JDK 17** và các công cụ đi kèm bản JDK thích hợp:

```text
java -version
javac -version
jcmd -l
jfr --help
```

`jcmd -l` liệt kê những tiến trình Java mà công cụ có thể quan sát theo quyền truy cập hiện có; không phải mọi tiến trình/container đều hiển thị hoặc cho attach. Cấu hình quyền, namespace/PID, quyền của người dùng chạy JVM và chính sách môi trường có thể hạn chế `jcmd`.

**Trước khi ghi**, xác định:

| Thông tin | Ví dụ mô tả | Ý nghĩa |
| --- | --- | --- |
| Phiên bản JVM | JDK 17, vendor và build cụ thể | Event, sampler, GC và tối ưu có thể khác |
| Nền tảng | OS, CPU, core, container/cgroup | Ảnh hưởng scheduling và giới hạn tài nguyên |
| GC và heap | GC được dùng, `-Xmx`, các cờ liên quan | Giúp phân tích allocation/GC |
| Workload | Số event, kích thước batch, phân bố payload | Giữ dữ liệu tương đương giữa lần đo |
| Pha ứng dụng | Warm-up, steady state, spike, shutdown | Không trộn startup với đường nóng |
| Recording | Settings, event/threshold, thời lượng, giới hạn file | Quyết định độ phủ dữ liệu |
| Các chỉ số ngoài JFR | Request rate, p95/p99, error rate, queue size | Liên hệ hiện tượng JVM với hành vi nghiệp vụ |

**Đừng chỉ ghi lúc service rảnh** rồi suy ra đường xử lý khi tải cao. Nên tái hiện workload và chọn thời gian ghi đủ chứa giai đoạn cần điều tra; khi có thể, đánh dấu thời gian sự kiện trên dashboard/tracing để so cùng khoảng với tệp JFR.

## 5. Khởi động recording ngay cùng chương trình

Nếu kiểm soát được lệnh chạy Java, có thể khởi động JFR từ lúc JVM bắt đầu:

```text
java -XX:StartFlightRecording=filename=startup.jfr,settings=profile,dumponexit=true -Xms256m -Xmx512m YourMainClass
```

Ở đây:

- `-XX:StartFlightRecording` yêu cầu JVM khởi động một recording.
- `filename=startup.jfr` chọn nơi xuất dữ liệu recording.
- `settings=profile` dùng bộ cấu hình thu thập định hướng profiling; chi tiết event/threshold phụ thuộc tập tin cấu hình/JDK.
- `dumponexit=true` yêu cầu ghi recording khi JVM thoát bình thường theo cơ chế hỗ trợ.
- `-Xms256m -Xmx512m` là ví dụ heap cho chương trình demo, **không** phải thông số nên áp vào mọi ứng dụng production.

Tạo recording từ lúc startup giúp quan sát class loading hoặc hoạt động khởi tạo, nhưng khi muốn đo **steady state**, dữ liệu startup có thể gây nhiễu. Có thể ghi một recording thứ hai trong lúc tải đã ổn định.

**Không coi `dumponexit=true` là bảo đảm dữ liệu sẽ được ghi nếu tiến trình bị kill đột ngột, máy mất điện hoặc ổ đĩa hỏng.** Với sự cố cần giữ khoảng thời gian trước đó, nên cân nhắc recording có vòng đệm và quy trình dump phù hợp.

## 6. Attach vào một JVM đang chạy bằng `jcmd`

Khi tiến trình đã hoạt động, dùng PID thực lấy từ `jcmd -l` hoặc công cụ vận hành được phép. Ví dụ giả sử PID là `12345`:

```text
jcmd 12345 JFR.start name=diagnose settings=profile disk=true maxage=5m maxsize=128m
jcmd 12345 JFR.check
jcmd 12345 JFR.dump name=diagnose filename=diagnose.jfr
jcmd 12345 JFR.stop name=diagnose
```

Ý nghĩa:

1. `JFR.start` tạo một recording tên `diagnose`, chọn cấu hình `profile` và đặt giới hạn **tuổi/dung lượng bản ghi** như ví dụ.
2. `JFR.check` cho biết các recording đang chạy và thông tin liên quan.
3. `JFR.dump` chụp dữ liệu đã ghi được ra tệp `.jfr` tại thời điểm yêu cầu, trong khi recording có thể tiếp tục tùy thao tác/cấu hình.
4. `JFR.stop` dừng recording theo tên; nên thực hiện theo kế hoạch, tránh bỏ lại các recording thử nghiệm không cần thiết.

Đường dẫn output được hiểu trong **môi trường/working directory của JVM đích hoặc theo quy tắc công cụ**, không mặc định là thư mục hiện tại của terminal đang chạy `jcmd`. Khi vận hành thực, chọn **đường dẫn tuyệt đối trong vùng được cấp quyền**, giới hạn dung lượng và kiểm tra file dump xuất hiện nơi dự kiến.

Một cách khác là recording có thời lượng xác định, ví dụ:

```text
jcmd 12345 JFR.start name=oneMinute settings=profile duration=60s filename=one-minute.jfr
```

Recording theo `duration` tự kết thúc theo cấu hình được chỉ định. Các tùy chọn cụ thể có thể khác nhau giữa bản JDK; xem `jcmd 12345 help JFR.start` ngay trên JVM mục tiêu thay vì đoán cú pháp từ tài liệu cho phiên bản khác.

### Khi attach không thành công

Kiểm tra đúng PID, tài khoản chạy tiến trình, namespace/container, quyền truy cập và việc JVM có hỗ trợ/cho phép attach hay không. Một vài môi trường hạn chế attach vì chính sách vận hành. Không đề xuất tắt cơ chế bảo mật hoặc chạy `root` chỉ để lấy một bản ghi khi chưa có phê duyệt.

## 7. Hai bộ cài đặt phổ biến: `default` và `profile`

Các JDK có thể cung cấp bộ cấu hình JFR như `default.jfc` và `profile.jfc`. Để chọn:

| Mục tiêu | Gợi ý bắt đầu | Đánh đổi |
| --- | --- | --- |
| Quan sát tổng thể lâu hơn trong production | `settings=default` nếu phù hợp | Thường ưu tiên lượng event/chi phí thấp hơn |
| Điều tra allocation/CPU/lock trong cửa sổ ngắn | `settings=profile` | Có thể tăng độ chi tiết và overhead |
| Điều tra một loại event cụ thể | Cấu hình `.jfc` được phê duyệt, chỉ bật event/stack trace cần thiết | Cần hiểu threshold và dữ liệu thu được |
| Sự cố đã qua cần vòng đệm liên tục | Recording giới hạn `maxage`, `maxsize` | Chỉ giữ lại cửa sổ và dung lượng trong giới hạn |

Không được phát biểu rằng **mọi JDK 17 đều bật cùng một tập allocation events** khi dùng `profile`. Hãy xem cấu hình thực tế và metadata trong recording. Từng event có thể bị disable hoặc có threshold khác khiến nó không xuất hiện, dù chương trình vẫn tạo object.

Một phương án đo tốt là ghi lại **file cấu hình JFR** hoặc tên preset, phiên bản JDK và các override được dùng; sau này có thể so hai recording mà không nhầm “A có nhiều event hơn” với “A làm nhiều công việc hơn” khi preset khác nhau.

## 8. Đọc recording bằng công cụ `jfr` đi kèm JDK

Giả sử đã có tệp `diagnose.jfr`:

```text
jfr summary diagnose.jfr
jfr metadata diagnose.jfr
jfr print --events jdk.ExecutionSample diagnose.jfr
jfr print --events jdk.ObjectAllocationSample diagnose.jfr
jfr print --events jdk.GarbageCollection diagnose.jfr
```

`jfr summary` giúp xem các event types và số event hiện có. `jfr metadata` giúp hiểu event/field trong recording. `jfr print --events` in những event thuộc loại được chọn; với bản ghi lớn, output có thể rất dài.

**Tên event và các trường** cần được xác minh bằng metadata của JDK/recording đang dùng. Nếu `jdk.ObjectAllocationSample` không có trong tệp, có thể do chưa bật, không đủ mẫu trong khoảng ghi hoặc đường thực thi đã khác kỳ vọng; không vội kết luận chương trình **không cấp phát**.

JFR CLI thích hợp để:

- Kiểm tra recording có dữ liệu hay không.
- Xem event có mặt, thời điểm và trường liên quan.
- Lấy một đoạn event để xác minh phương thức/class đang được ghi nhận.
- Tự động hóa một số bước phân tích **sau khi đã có một hợp đồng metric rõ ràng**.

Để khám phá call stack, biểu đồ hoạt động thread hoặc so các nhóm sự kiện trực quan, **JDK Mission Control** thường thuận tiện hơn việc cuộn qua hàng nghìn dòng văn bản.

## 9. Dùng JDK Mission Control để đọc nhiều góc nhìn

**JDK Mission Control (JMC)** là công cụ giao diện đồ họa dùng để phân tích recording JFR. Trong một bản JMC tương thích, có thể mở tệp `.jfr` và khảo sát các mục tương đương:

1. **Overview/Automated Analysis:** nhận diện tín hiệu nổi bật để đặt câu hỏi, không xem cảnh báo tự động là kết luận cuối.
2. **Memory/Allocations:** class và call stack liên quan đến allocation samples, phân bố theo thời gian.
3. **Method Profiling / Execution Samples:** stack nào xuất hiện thường xuyên trong các mẫu thực thi.
4. **Garbage Collections:** tần suất, thời điểm, khoảng pause và các chỉ số heap liên quan.
5. **Threads/Locks:** thread đang chạy, chờ monitor, park hoặc trạng thái liên quan.
6. **I/O:** các event file/socket nếu recording đã bật đúng loại/threshold.

Tên tab/menu, filter và cách hiện event có thể khác theo phiên bản JMC; hãy tìm theo **loại event**, không dựa tuyệt đối vào một đường menu cố định.

### Ba thao tác đọc quan trọng

- **Chọn đúng time range:** đối chiếu với giai đoạn workload đang gây p95 cao, tránh trộn startup/shutdown.
- **Lọc thread/class/stack:** tránh để các thread nền của JVM hoặc thư viện không liên quan che khuất đường xử lý cần chẩn đoán.
- **Đi từ tổng thể tới stack:** từ biểu đồ allocation hoặc CPU tìm đường gọi cụ thể, rồi quay lại code và workload để xác định nguyên nhân.

Giao diện đẹp không có nghĩa số liệu đầy đủ. Nếu event lấy mẫu, phải xem **sampling semantics**, số mẫu, weight, threshold và độ dài recording trước khi suy ra tỷ trọng.

## 10. Phân biệt allocation rate, live memory và retention

Ba hiện tượng có thể đồng thời xảy ra nhưng không giống nhau:

| Khái niệm | Đo/quan sát gì? | Kết luận đúng |
| --- | --- | --- |
| **Allocation rate** | Số byte/object được tạo trong một khoảng thời gian | Đường xử lý tạo dữ liệu tạm nhiều hay ít |
| **Live heap** | Object vẫn reachable ở thời điểm xét | Tập dữ liệu cần giữ thực tế và áp lực heap |
| **Retention / leak logic** | Dữ liệu đã hết vai trò nhưng còn đường strong reference giữ sống | Cần tìm chủ sở hữu/cache/listener/queue |
| **Heap committed** | Vùng heap JVM đã dành từ hệ điều hành | Không đồng nghĩa byte object hiện còn sống |
| **RSS/native memory** | Bộ nhớ tiến trình tại mức OS, gồm nhiều vùng | Không mặc nhiên là heap Java hoặc direct buffer |

Ví dụ một service tạo 1 GiB object tạm mỗi phút nhưng toàn bộ chết nhanh có thể có **allocation rate rất cao** mà live heap tương đối ổn định. Ngược lại, một static cache giữ thêm 20 MiB mỗi phút có thể có allocation rate vừa phải nhưng **live heap tăng liên tục**.

JFR allocation samples hỗ trợ điều tra **chỗ tạo object**, nhưng không tự kết luận object đó được giữ bao lâu. Khi nghi leak, cần kết hợp:

- Số cache entry, queue length, snapshot age do ứng dụng ghi lại.
- Đường tới GC roots và retained size từ heap dump/heap analyzer khi được phép.
- Old-object sampling của JFR nếu phù hợp và đã bật, với nhận thức đây là **mẫu**, không phải đồ thị heap đầy đủ.
- So dữ liệu ở cùng mức tải qua nhiều chu kỳ GC và thời gian đủ dài.

**Không gọi `System.gc()` lặp đi lặp lại để “chứng minh không leak”**; GC không làm biến mất những strong references không còn cần về nghiệp vụ.

## 11. Allocation events: mẫu nào đại diện cho điều gì?

Một số loại event JFR liên quan allocation trong JDK hiện đại:

| Event | Góc nhìn | Thận trọng khi đọc |
| --- | --- | --- |
| `jdk.ObjectAllocationSample` | Lấy mẫu allocation, thường hữu ích để xác định class/stack chi phối số byte được phân bổ | Không phải mọi object; phải xét weight/cách sampling |
| `jdk.ObjectAllocationInNewTLAB` | Event liên quan cấp phát làm cần vùng TLAB mới | Không phải một event cho **mọi** object cấp phát trong TLAB |
| `jdk.ObjectAllocationOutsideTLAB` | Cấp phát ngoài TLAB | Không phải toàn bộ allocation của mọi đường thực thi |
| `jdk.ThreadAllocationStatistics` | Thống kê lượng cấp phát theo thread theo chu kỳ/cấu hình | Thường không đủ stack chi tiết để chỉ ra chính xác vị trí tạo object |
| `jdk.OldObjectSample` | Mẫu một số object còn sống lâu trong điều kiện và cấu hình thích hợp | Không thay thế heap dump hoặc chứng minh “không có leak” |

Trong JMC, phần phân tích allocation thường giúp **ước lượng tỷ trọng** của các stack/class thông qua sampling và các trường trọng số phù hợp. Không lấy **số dòng event** nhân với kích thước một object rồi tuyên bố đó là tổng số byte chương trình đã cấp phát nếu event chỉ ghi một mẫu theo quy tắc nhất định.

### TLAB là gì?

**Thread-Local Allocation Buffer (TLAB)** là vùng bộ nhớ heap mà JVM có thể cấp cho một thread để giúp những lần cấp phát object nhỏ diễn ra nhanh hơn. Khi một thread cần TLAB mới, JFR có thể ghi loại event liên quan. Phần lớn các lần cấp phát thông thường trong TLAB **không tạo riêng một event kiểu `InNewTLAB` cho từng object**.

Object lớn hoặc những trường hợp đặc biệt có thể được cấp phát ngoài TLAB. Vì vậy, nếu muốn xác định **những loại object nào đang tạo áp lực**, phải đọc đúng semantics của event và dùng một thống kê phù hợp, không đánh đồng `InNewTLAB` với toàn bộ tổng số allocation.

## 12. Ví dụ Java 17: hai pipeline cho cùng kết quả logic

Chúng ta tạo chương trình mô phỏng dữ liệu hoạt động học tập. Hai đường xử lý:

- **`allocate`:** tạo `Reading` object cùng `byte[]` cho mỗi hàng, giữ trong `ArrayList` cho tới khi batch được tính xong.
- **`fused`:** tính cùng một hàm đóng góp trực tiếp theo từng hàng, không cần materialize object hay payload cho từng hàng.

Hợp đồng đầu ra của cả hai là **một số checksum `long` giống nhau** trên cùng chuỗi giá trị sinh xác định. Đường `allocate` có chủ đích tạo object trung gian để JFR có đối tượng quan sát; đường `fused` thể hiện một thiết kế giảm materialization.

**Quan trọng:** đây là ví dụ về **chẩn đoán khác biệt của hai pipeline**, không phải một thí nghiệm vi mô “chỉ thay cú pháp”. `allocate` lưu toàn bộ batch và đọc lại, còn `fused` tính ngay; cả chiến lược lưu trữ và số lượt truy cập đã thay đổi. Nếu muốn kết luận riêng về `for` so với Stream, hoặc AoS so với SoA, cần benchmark đối chứng tách riêng.

### Mã Java độc lập

Lưu vào `JfrAllocationDemo.java`, dùng JDK 17:

```java
import java.util.ArrayList;
import java.util.List;

public final class JfrAllocationDemo {
    private static final int ROWS_PER_BATCH = 1024;
    private static final int PAYLOAD_BYTES = 256;

    // Object + payload tồn tại ít nhất trong suốt pha tích lũy batch.
    record Reading(int durationMs, byte[] payload) {}

    static int value(int batch, int row) {
        // Cùng dữ liệu logic cho cả hai mode, không đọc đồng hồ/random.
        return ((batch * 31 + row * 17) & 1023) - 512;
    }

    static long contribution(int durationMs, int firstByteUnsigned) {
        long accepted = durationMs >= 0 ? (long) durationMs : 0L;
        return accepted + firstByteUnsigned;
    }

    static long allocating(int batches) {
        long total = 0L;
        for (int batch = 0; batch < batches; batch++) {
            List<Reading> rows = new ArrayList<>(ROWS_PER_BATCH);
            for (int i = 0; i < ROWS_PER_BATCH; i++) {
                int duration = value(batch, i);
                byte[] payload = new byte[PAYLOAD_BYTES];
                payload[0] = (byte) duration;
                rows.add(new Reading(duration, payload));
            }
            for (Reading reading : rows) {
                int unsignedByte =
                    Byte.toUnsignedInt(reading.payload()[0]);
                total += contribution(
                    reading.durationMs(), unsignedByte
                );
            }
        }
        return total;
    }

    static long fused(int batches) {
        long total = 0L;
        for (int batch = 0; batch < batches; batch++) {
            for (int i = 0; i < ROWS_PER_BATCH; i++) {
                int duration = value(batch, i);
                int unsignedByte = Byte.toUnsignedInt((byte) duration);
                total += contribution(duration, unsignedByte);
            }
        }
        return total;
    }

    public static void main(String[] args) {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Cách dùng: allocate|fused batches"
            );
        }
        String mode = args[0];
        int batches = Integer.parseInt(args[1]);
        if (batches < 1 || batches > 5000) {
            throw new IllegalArgumentException(
                "batches phải trong 1..5000"
            );
        }
        if (!mode.equals("allocate") && !mode.equals("fused")) {
            throw new IllegalArgumentException("mode không hợp lệ");
        }

        long answer = mode.equals("allocate")
            ? allocating(batches)
            : fused(batches);
        System.out.printf(
            "mode=%s batches=%d rows=%d checksum=%d%n",
            mode, batches,
            (long) batches * ROWS_PER_BATCH,
            answer
        );
    }
}
```

Với `batches=1500`, chương trình xử lý `1.536.000` hàng logic. Nhánh `allocate` có thể tạo nhiều object và mảng byte ngắn sống, nhưng **không giữ vô hạn tất cả batch**: danh sách `rows` của batch trước sẽ không còn cần thiết sau vòng lặp nếu không có đường tham chiếu khác. Nhánh `fused` không cần `byte[]` riêng vì nghiệp vụ minh họa chỉ đọc **byte đầu tiên** tương ứng với duration; hai mode vẫn trả cùng checksum logic.

Do JIT có thể thay đổi đường cấp phát qua inlining/escape analysis và những tối ưu khác, **đừng khẳng định số object thực cấp phát chỉ bằng cách đếm chữ `new` trong mã**. JFR được dùng để kiểm tra hành vi trong môi trường cụ thể.

## 13. Ghi hai recording và đọc chúng

Biên dịch:

```text
javac JfrAllocationDemo.java
```

Chạy hai cấu hình ở **hai JVM riêng**, với cùng số batch, JDK và giới hạn heap:

```text
java -Xms256m -Xmx512m -XX:StartFlightRecording=filename=allocate.jfr,settings=profile,dumponexit=true JfrAllocationDemo allocate 1500

java -Xms256m -Xmx512m -XX:StartFlightRecording=filename=fused.jfr,settings=profile,dumponexit=true JfrAllocationDemo fused 1500
```

Đọc tóm tắt:

```text
jfr summary allocate.jfr
jfr summary fused.jfr

jfr print --events jdk.ObjectAllocationSample allocate.jfr
jfr print --events jdk.ExecutionSample allocate.jfr
jfr print --events jdk.GarbageCollection allocate.jfr
```

Các lệnh là **hướng dẫn để người học tự thực hiện**, không phải kết quả đã chạy trong khi soạn bài. Không đưa số liệu giả vào phần kết luận.

### Thứ cần xác minh trước khi so sánh

1. **Checksum và số hàng** hai mode phải giống nhau; nếu không, dừng phân tích tốc độ.
2. `jfr summary` phải xác nhận loại event cần xem **đã được ghi** ở cả hai recording.
3. Thời lượng thực tế của hai mode có thể khác nhau rất nhiều; số event thô không phải thước đo tỷ lệ allocation/op.
4. Cả hai recording chứa startup và teardown; nếu mục tiêu là steady state, cần một quy trình warm-up/recording riêng để loại ảnh hưởng đó.
5. Cần ghi phiên bản JVM, cấu hình JFR, seed/hàm sinh input và môi trường.
6. Đối với một kết luận hiệu năng đáng tin, cần thêm **JMH hoặc workload end-to-end** với nhiều fork/iteration, không suy ra tốc độ từ lượng mẫu JFR.

Một hướng dự đoán hợp lý là stack của `JfrAllocationDemo.allocating` có thể xuất hiện cùng các class `byte[]`, `Reading` hoặc cấu trúc collection trong phần allocation, nhưng kết quả thực còn phụ thuộc JIT, preset event, sampling và độ dài recording. **Không cam kết loại event sẽ được ghi hoặc số mẫu tối thiểu** trên mọi máy.

## 14. Allocation hotspot: tìm stack tạo object, không chỉ tên class

Giả sử phần Allocation của JMC cho thấy `byte[]` là class nổi bật. Câu hỏi tiếp theo không phải “xóa hết mọi byte array”, mà là:

1. **Stack cấp phát nào?** Parser tạo byte mới, codec đổi chuỗi, buffer của network, hay một temporary trong vòng lặp?
2. **Mỗi lần cấp phát lớn bao nhiêu?** Nhiều object nhỏ hay một vài mảng khổng lồ?
3. **Đối tượng sống đến khi nào?** Chết sau request hay bị giữ trong cache?
4. **Có cần dữ liệu đó không?** API downstream có dùng payload hay chỉ dùng một vài trường?
5. **Đổi thiết kế có làm sai ownership?** Buffer reuse có thể làm snapshot cũ thay đổi nếu còn consumer giữ view.

Nếu thấy class `java.lang.String` nhiều, có thể do parse/decode, tạo key group, `substring`, normalize Unicode hoặc ghi log. Cần xem **stack và dữ liệu** để biết thay đổi nào phù hợp. Chẳng hạn dictionary hóa `courseId` theo batch có thể giảm lặp chuỗi trong vòng nóng, nhưng tạo dictionary không giới hạn cho hàng triệu khóa cũng có thể tăng retention.

### Cấp phát nhiều chưa chắc là việc cần tối ưu đầu tiên

Nếu throughput/p99 đều đạt SLO, các object ngắn sống được GC xử lý tốt và CPU ở mức thấp, việc viết một object pool phức tạp có thể tăng bug và memory retention. Tối ưu chỉ đáng thực hiện khi **lợi ích đo được** lớn hơn chi phí độ phức tạp và rủi ro hợp đồng dữ liệu.

## 15. CPU execution samples và ý nghĩa của “hot method”

`jdk.ExecutionSample` có thể ghi các stack của thread đang thực thi trong những thời điểm lấy mẫu. Khi gộp nhiều sample, ta có thể nhận diện các hàm thường xuất hiện khi CPU thực hiện công việc:

```text
RequestWorker.run
  → EventPipeline.consume
    → Decoder.decode
      → parseDuration
```

Nếu `parseDuration` xuất hiện trên một tỷ lệ lớn các sample của thread xử lý, đó là **manh mối** để xem xét. Nhưng phải phân biệt:

- **Top frame**: hàm trên đỉnh stack trong mẫu, thường gần nơi CPU đang thực hiện.
- **Inclusive stack**: hàm ở đường gọi phía trên, có thể xuất hiện nhiều vì nó gọi đoạn code nóng.
- **Event thread và trạng thái**: không phải mọi thread đều thực hiện cùng nhiệm vụ.
- **Sampling interval**: công việc ngắn hoặc hiếm có thể bị bỏ qua.
- **JIT/inlining**: stack hiển thị có thể được runtime dựng lại theo thông tin debug/profiling, không phải sơ đồ “mỗi lần gọi hàm” một-một.

Không lấy số sample của một hàm rồi gán chắc chắn đó là **phần trăm wall time của request**. Thread chờ I/O hoặc lock có thể không tiêu tốn CPU nhưng vẫn làm response chậm. Muốn chẩn đoán latency phải kết hợp execution samples với các event chờ, GC và tracing theo request.

## 16. GC events: tìm tác động chứ không chỉ đếm lần thu gom

Với GC, quan sát ít nhất ba chiều:

| Chiều | Câu hỏi | Thận trọng |
| --- | --- | --- |
| **Tần suất/độ dài pause** | Ứng dụng bị dừng bao lâu trong cửa sổ tải? | Các GC có nhiều pha concurrent; không gom mọi “GC duration” thành stop-the-world pause |
| **Heap trước/sau thu gom** | Live set có tăng theo thời gian không? | Không phải mọi collection đều thu toàn bộ thế hệ |
| **Allocation rate / promotion** | Dữ liệu ngắn sống được tạo nhanh hay object sống qua nhiều chu kỳ? | Phụ thuộc collector, cấu hình và tuổi object |

Các event có thể quan sát gồm `jdk.GarbageCollection`, những loại GC pause/phase event, và heap summary theo khả năng của JDK/collector. Xem metadata và các sự kiện hiện diện thay vì giả định mọi collector đều phát cùng biểu đồ.

**Ví dụ diễn giải đúng:** “Trong khoảng p95 tăng, có nhiều pause GC dài hơn ngưỡng quan sát; cần đối chiếu timestamp và xem allocation/live set.” **Diễn giải chưa đủ bằng chứng:** “GC là lỗi gốc vì có 50 GC events trong file.”

### Đừng nhầm GC duration và pause của thread ứng dụng

Một garbage collector có thể làm việc **đồng thời** với ứng dụng trong một phần chu kỳ. Thời lượng toàn chu kỳ không nhất thiết bằng thời gian mọi application thread bị dừng. Đối với yêu cầu latency, cần phân tích **thời gian pause ảnh hưởng thread** và các chỉ số request đúng cửa sổ.

Nếu thấy GC nhiều khi cấp phát tăng, câu hỏi tiếp theo là vì sao đường thực thi tạo dữ liệu đó; tăng heap có thể giảm một số pause nhưng **không chữa** cache không giới hạn hoặc thuật toán đang tạo object thừa.

## 17. Thread, monitor, park và I/O: khi CPU không phải nguyên nhân

Một phương thức có thể bị quan sát là chậm nhưng phần lớn thời gian nó **không chạy trên CPU**:

- Chờ `synchronized` monitor.
- Chờ condition hoặc `LockSupport.park()`.
- Chờ socket hoặc file.
- Đợi kết quả từ task khác, queue hoặc connection pool.
- Chờ GC safepoint/pause hoặc một điều kiện hệ thống khác.

Các event JFR như `jdk.JavaMonitorEnter`, `jdk.ThreadPark`, `jdk.FileRead`, `jdk.SocketRead` có thể hỗ trợ quan sát **những lần chờ đủ điều kiện ghi event**. Mỗi loại có threshold và trường riêng; absence of events không chứng minh không có chờ.

### Ví dụ chẩn đoán

Dashboard cho thấy p99 tăng ở bước `BatchWriter.flush()`. Execution samples không thấy `flush()` dùng nhiều CPU, trong khi I/O event cho thấy những lần ghi kéo dài. Nếu đúng, tối ưu vòng tính trong `BatchAggregator` có thể không thay đổi p99 đáng kể.

Một nguyên nhân khác: nhiều worker cùng cập nhật `Map` được khóa, dẫn tới monitor contention. Giảm allocation trong worker có thể không cải thiện throughput bằng **chia partial map theo worker và merge tại pha công bố**. Tuy nhiên, phép chuyển đó phải giữ tính đúng của reduction, idempotency và phạm vi khóa nhóm.

## 18. JFR giúp điều tra memory retention đến đâu?

Một live heap tăng qua nhiều giờ có thể đến từ:

```text
GC root → static Registry
        → Map<batchId, Batch>
        → Event[]
        → byte[] payload
```

JFR có thể cho thấy:

- Đường cấp phát gốc của một số object.
- Mẫu object tồn tại lâu khi bật tính năng **old object sampling** phù hợp.
- Một số sự kiện heap/GC và mức allocation theo thời gian.

Nhưng JFR **không tự cung cấp mọi đường tham chiếu tới GC root** hoặc retained size của toàn bộ heap trong một recording mặc định. Một heap dump/heap analyzer phù hợp thường cần để xác định **dominator tree** và những object đang giữ vùng dữ liệu lớn. Tính năng old-object profiling có thể thêm overhead và dữ liệu nhạy cảm; chỉ bật khi mục tiêu điều tra đủ rõ.

### Ba loại kết luận khác nhau

1. **Allocation hotspot:** “`Decoder` tạo phần lớn sample byte array.” Có thể đúng dù tất cả object chết sớm.
2. **Live-set growth:** “Sau những giai đoạn GC tương đương, tập object còn sống tăng theo số batch hoàn tất.” Đây là một triệu chứng retention cần điều tra.
3. **Retention root:** “Một static `Map` giữ các batch đã xử lý.” Cần bằng chứng đường tham chiếu/heap dump hoặc quan sát trực tiếp cấu trúc và metrics.

Không thay thế bước (3) bằng bước (1). Dùng `-Xmx` lớn hơn để “chữa leak” chỉ tăng khoảng đệm nếu reference không được release.

## 19. Đặt giả thuyết cải thiện theo hướng dữ liệu

Giả sử JFR gợi ý allocation tại bước chuyển các hàng `Reading` thành object ngắn sống. Một số phương án có thể khảo sát:

| Phương án | Lợi ích giả thuyết | Chi phí/rủi ro cần đo |
| --- | --- | --- |
| Chỉ tính những field cần thiết | Giảm materialization và payload tạm | Không được bỏ validation nghiệp vụ |
| Dùng `int[]`/`long[]` sau parse | Giảm overhead wrapper/object, tăng locality | Chi phí chuyển đổi, quyền sở hữu và buffer lifetime |
| SoA cho những cột thường dùng | Quét dữ liệu liên tiếp, bỏ qua cột lạnh | Cần cùng row/entity mapping; nhiều phép tính có thể cần AoS |
| Dùng buffer theo batch có một owner | Tái sử dụng vùng nhớ, giảm allocation | Có nguy cơ aliasing và tái sử dụng khi consumer chưa hoàn tất |
| Local partial aggregation | Giảm object/mạng trong shuffle | Số khóa phân biệt vẫn có thể tăng; skew |
| ECS archetype/chunk | Tăng locality khi system quét cùng tập component | Structural change, migration và query complexity |
| SIMD/vectorized kernel | Tăng thông lượng phép tính số phù hợp | Compiler, data type, tail/mask, sai số và alias |

Không chọn tất cả phương án cùng lúc trong thí nghiệm đầu. Ví dụ, để đánh giá **chi phí của AoS/SoA**, hãy giữ cùng thuật toán và cùng dữ liệu logic, rồi thay layout **có chủ đích**; đo riêng thời gian convert và kernel. Để đánh giá **buffer pooling**, cần hợp đồng ownership mới và kiểm thử snapshot không bị thay đổi.

**JFR giúp xác định điểm đáng đặt thí nghiệm**, nhưng **benchmark có đối chứng và kiểm thử tính đúng** mới giúp quyết định thay đổi có hữu ích và an toàn hay không.

## 20. Chẩn đoán false sharing và đa luồng có giới hạn

Với ECS hoặc batch processing song song, hai worker có thể ghi hai biến khác nhau nằm trên cùng **cache line**. Đây là **false sharing**: logic không cần đồng bộ trực tiếp nhưng coherence traffic làm giảm throughput.

JFR có thể giúp thấy:

- Thread nào đang thực hiện công việc và CPU load.
- Lock/park hoặc hoạt động GC có đi kèm vấn đề hay không.
- Các đoạn code xuất hiện trong CPU samples.

Nhưng **execution samples thông thường không trực tiếp chứng minh false sharing**. Muốn kết luận phải kết hợp:

1. Đối chứng layout với cùng số worker/cùng công việc: cập nhật hai vùng gần nhau so với tách xa.
2. Kiểm tra không có data race, true sharing hoặc lock contention bị nhầm.
3. Đo throughput/latency và độ biến thiên qua nhiều lượt.
4. Dùng hardware performance counters/coherence events nếu hệ thống hỗ trợ và đủ thẩm quyền.

Không gọi “false sharing” chỉ vì CPU cao và nhiều thread. Nút thắt còn có thể là bandwidth, NUMA, cache miss do truy cập ngẫu nhiên, lock hoặc GC.

### Liên hệ với SIMD

JFR có thể cho biết đường tính có đáng kể trong CPU samples, nhưng **không cam kết xác nhận lệnh SIMD nào đã được sinh**. Nếu cần chứng minh vectorization, dùng công cụ phù hợp để xem mã máy/counters trên JDK/CPU mục tiêu. Một vòng SoA chạy nhanh có thể đến từ locality tốt hoặc ít allocation hơn, chứ không nhất thiết vì SIMD.

## 21. Phép đo trước/sau: giữ workload và recording tương đương

Ví dụ một nhóm muốn kiểm tra giả thuyết “giảm materialization giúp tăng throughput”:

```text
Baseline A:
  JDK, CPU, heap, GC cố định
  Dataset D có N sự kiện và phân bố đã mô tả
  Pipeline materialize object/batch

Candidate B:
  Cùng JDK, CPU, heap, GC
  Chính cùng dataset D
  Pipeline tính từ primitive columns

Cả hai:
  Cùng hợp đồng về validation, số học, retry và output
  Kiểm thử tương đương trước khi đo
  JFR settings + thời gian ghi tương ứng
  Benchmark throughput, latency, allocation và peak memory
```

Chia phép đo thành:

- **Preparation:** parse/validate/convert/cấp phát cấu trúc.
- **Compute kernel:** phép tính trên dữ liệu đã sẵn sàng.
- **End-to-end:** nhận dữ liệu đến commit/ack kết quả, kể cả queue và I/O.

Một hướng tối ưu có thể làm kernel nhanh gấp đôi nhưng end-to-end gần như không đổi vì parser và I/O chiếm nhiều thời gian. Cần công bố cả ba góc nhìn; nếu chỉ dùng JFR để chỉ hotspot mà không đo thời gian thực tế, quyết định tối ưu dễ bị thiên lệch.

### Không so số event thô giữa hai recording khác thời lượng

Nếu A chạy 30 giây còn B chạy 5 giây, A có thể chứa nhiều sample hơn chỉ vì thời gian ghi dài hơn. Nên so **đơn vị được chuẩn hóa theo số hàng/operation** và dùng thống kê phù hợp với sampling, kết hợp benchmark end-to-end. Khi workload nhanh đến mức kết thúc trước khi có đủ sample, tăng khối lượng/lặp hợp lý để có quan sát hữu ích, nhưng không biến benchmark thành phép đo startup.

## 22. Tài liệu hóa những điều JFR không thể suy ra trực tiếp

| Nhận định thường nghe | JFR có thể hỗ trợ gì? | Cần thêm gì? |
| --- | --- | --- |
| “`new` nhiều làm GC chậm” | Allocation/GC theo thời gian | Thử giảm allocation và đo GC/latency tương ứng |
| “Hàm X tiêu tốn chính xác 35% CPU” | Tỷ trọng sample stack | Thống kê đủ mẫu, đối chứng profiler và phạm vi CPU |
| “Cache này leak” | Live heap trends/old object sample nếu bật | Heap roots, cache metrics, vòng đời nghiệp vụ |
| “Bộ xử lý dùng SIMD” | Hotspot và đặc điểm thời gian | Compiler output hoặc counters phù hợp |
| “Có false sharing” | Thread activity, CPU pressure | Đối chứng layout, coherence PMU nếu có |
| “Đã tối ưu end-to-end” | Có thể đối chiếu CPU/GC trước/sau | Benchmark request/job và SLO thực |
| “GC thu hết vì heap used giảm” | Heap state qua thời gian | Phân biệt GC thế hệ, roots, retention và native memory |
| “Không có lock contention vì JFR không thấy event” | Event có thể vắng mặt | Kiểm tra threshold, stack/metrics và nguồn khác |

Một công cụ đo tốt giúp đặt **câu hỏi có cơ sở**, không thay thế kiểm thử hợp đồng dữ liệu hoặc suy luận nhân quả.

## 23. An toàn vận hành và bảo mật recording

Tệp `.jfr` có thể chứa thông tin nội bộ như **tên class/method, đường dẫn file, địa chỉ mạng, thread names, stack traces**, và tùy cấu hình/event có thể chứa dữ liệu ứng dụng nhạy cảm. Do đó:

1. Chỉ ghi trên tiến trình được phép quan sát; tuân thủ chính sách vận hành.
2. Đặt giới hạn thời gian và dung lượng; chọn recording **đủ để trả lời câu hỏi**.
3. Chọn thư mục output có quyền truy cập phù hợp; kiểm soát thời gian lưu và xóa theo chính sách.
4. Không tải tệp recording của production lên nơi công cộng hoặc chia sẻ tùy tiện.
5. Kiểm tra và loại bỏ thông tin nhạy cảm khi cần gửi cho bên khác, nhưng hiểu rằng **ẩn vài chuỗi không chắc đã làm sạch mọi metadata**.
6. Ghi chú cấu hình, môi trường, cửa sổ thời gian và phiên bản JDK cùng tệp để có thể phân tích chính xác.
7. Kiểm tra disk pressure, kích thước file và overhead sau khi bật recording; có phương án dừng.
8. Tránh bật event chi tiết trong thời gian dài chỉ vì “thu càng nhiều càng tốt”.

Trong môi trường container, còn cần xét giới hạn CPU/memory/disk, namespace PID, đường lưu tệp từ **bên trong** container và khả năng lấy recording ra theo cơ chế được phê duyệt. Nếu không attach được, hãy dùng phương án cấu hình startup hoặc một kế hoạch vận hành khác **được phép**, không tự nới quyền.

## 24. Quy trình chẩn đoán có thể lặp lại

```mermaid
flowchart TD
    A["1. Triệu chứng + SLO + workload"] --> B["2. Kiểm tra tính đúng và metrics nền"]
    B --> C["3. Đặt giả thuyết cụ thể"]
    C --> D["4. Thu JFR đúng cửa sổ"]
    D --> E["5. Lọc event/time/thread và xem stack"]
    E --> F{"6. Có bằng chứng hỗ trợ?"}
    F -->|"Không"| G["Điều chỉnh event/threshold/cửa sổ hoặc giả thuyết"]
    G --> D
    F -->|"Có"| H["7. Thiết kế thay đổi một yếu tố"]
    H --> I["8. Kiểm thử cùng output + ownership"]
    I --> J["9. JMH / load test end-to-end + JFR đối chứng"]
    J --> K["10. Ghi kết luận, giới hạn và rollback"]
```

Một mẫu nhật ký điều tra:

```text
Triệu chứng: ________________________________
Thời gian xảy ra: ____________________________
Workload: N=____, batch=____, concurrency=_____
Mục tiêu: throughput / p95 / allocation / GC / retention
Giả thuyết: _________________________________

JDK / GC / CPU / heap: ______________________
JFR settings / threshold: ___________________
Recording time range: _______________________
Event types có mặt: _________________________
Các stack/class đáng chú ý: _________________
Hạn chế sampling/overhead: ___________________

Thay đổi một yếu tố: ________________________
Tính đúng & data ownership: PASS / FAIL
Benchmark + môi trường: _____________________
Kết quả đối chứng: [chưa đo]
Kết luận: [chưa kết luận]
```

Điền **`[chưa đo]`** khi chưa có bằng chứng. Không viết các số như “giảm GC 80%” mà không có bản ghi, phép đo cùng workload và thống kê mô tả.

## 25. Ma trận kiểm chứng sau khi thay đổi dữ liệu

| Tình huống | Kiểm chứng trước khi tin kết quả hiệu năng |
| --- | --- |
| Bỏ tạo `Reading` object trung gian | Output/validation giống cũ cho mọi giá trị, không mất metadata cần thiết |
| Dùng `int[]` thay `List<Integer>` | Giữ thứ tự ID, giá trị, miền số, null policy và snapshot |
| Chuyển AoS → SoA | Các cột cùng row thuộc cùng entity, đủ số phần tử và cùng version |
| Reuse buffer theo batch | Consumer không đọc buffer sau khi bị trả vào pool; ownership rõ |
| Group partial theo worker | Tổng/đếm đúng sau retry, không double count, merge có tính kết hợp |
| Parallel pipeline | Không data race, quyền ghi tách biệt, tương đương với baseline |
| ECS swap-remove | Dense index/handle generation không trỏ nhầm entity |
| SIMD | Đúng tail/mask, miền số, overflow/rounding và phép reduction |
| Ít allocation hơn nhưng cache giữ lâu hơn | Live set/retained memory không tăng ngoài ngân sách |
| Tăng kích thước batch | Throughput, p95/p99, peak memory và thời gian chờ gom batch đều trong SLO |
| Đổi schema dữ liệu | Đơn vị, missing/null, thời điểm, phiên bản và backward reader giữ đúng |

Một cải thiện hiệu năng chỉ hợp lệ khi **chương trình vẫn đáp ứng cùng hợp đồng**, trừ trường hợp sản phẩm **chủ động thay đổi yêu cầu** và các consumer đã được cập nhật tương ứng.

## 26. Những sai lầm thường gặp

1. **Coi JFR là đồng hồ đo chính xác từng lệnh:** execution samples là bằng chứng thống kê, không phải trace đầy đủ mọi instruction.
2. **Đọc số sample allocation thành tổng số object cấp phát:** không xét sampling, weight hoặc sự kiện chỉ xảy ra ở ranh giới TLAB.
3. **Thấy nhiều `byte[]` rồi kết luận memory leak:** allocation nhiều không đồng nghĩa byte vẫn reachable lâu.
4. **Chỉ nhìn allocation class mà không nhìn stack:** class nổi bật có thể đến từ nhiều đường gọi.
5. **Nhầm heap committed hoặc RSS với live heap:** JVM và hệ điều hành quản lý nhiều vùng khác nhau.
6. **Gom toàn bộ GC duration thành stop-the-world pause:** nhiều collector có pha concurrent.
7. **Cho rằng không có event lock tức không có contention:** threshold/enablement/time window có thể bỏ sót.
8. **Lấy CPU samples làm latency của request:** blocking I/O và chờ có thể không xuất hiện như CPU hotspot.
9. **Ghi lúc startup rồi kết luận cho steady state:** class loading/JIT/GC ban đầu gây nhiễu.
10. **Dùng `profile` trong thời gian dài mà không xét overhead/dung lượng file:** có thể tự ảnh hưởng dịch vụ.
11. **So hai recording khác settings/threshold rồi quy chênh lệch cho code.**
12. **So số event thô của chương trình chạy 5 giây với chương trình 1 phút.**
13. **Đọc mô tả event từ JDK khác mà không kiểm tra metadata phiên bản đang chạy.**
14. **Chỉ chạy một lần rồi tuyên bố thay đổi nhanh hơn:** cần benchmark cùng workload và độ phân tán.
15. **Đổi đồng thời AoS/SoA, thuật toán, batch size và concurrency:** không tách được nguyên nhân.
16. **Bỏ bước chuyển layout khi đo end-to-end:** làm lợi ích trông lớn hơn thực tế.
17. **Coi code ít `new` chắc chắn ít cấp phát hơn:** JIT, library internals và escape analysis có thể thay đổi thực tế.
18. **Kết luận SIMD chỉ từ throughput:** có thể do cache hoặc ít allocation hơn.
19. **Gọi mọi vấn đề đa luồng là false sharing:** có thể là lock, bandwidth, NUMA hoặc data race.
20. **Dùng pooling để giảm allocation nhưng tái sử dụng buffer khi còn consumer:** phá tính đúng.
21. **Tăng `-Xmx` như cách sửa cache giữ vô hạn:** chỉ trì hoãn áp lực bộ nhớ.
22. **Chia sẻ tệp JFR production mà không kiểm tra thông tin nhạy cảm.**
23. **Dừng recording nhưng quên kiểm tra nó đã ghi ra đường dẫn mong muốn.**
24. **Tối ưu theo số mẫu mà quên SLO, throughput, p99, peak memory và chất lượng đầu ra.**

## 27. Bài tập vận dụng

Một dịch vụ xử lý **15 triệu sự kiện học tập mỗi ngày**. Trước khi lưu trữ, hệ thống giải mã JSON, xây object `LearningEvent`, tạo danh sách batch, tổng hợp theo `courseId`, ghi summary. Nhóm phát hiện **p95 tăng vào giờ cao điểm, CPU lớn, allocation rate tăng và GC xuất hiện thường xuyên hơn**. Hệ thống dùng JDK 17 với nhiều worker; có một số cache và hàng đợi đang chạy.

Hãy thực hiện:

1. **Đặt ít nhất ba giả thuyết có thể kiểm chứng**: allocation trong parser, object trung gian, GC pause, lock hoặc I/O. Ghi rõ dấu hiệu nào của JFR hoặc metric ứng dụng sẽ hỗ trợ/bác bỏ từng giả thuyết.
2. Định nghĩa workload đo: dữ liệu đầu vào cố định, số batch, kích thước payload, tỷ lệ bản ghi hợp lệ, số worker và điều kiện đầu ra; phân biệt startup với steady state.
3. Viết lệnh **khởi động recording cùng JVM** bằng `-XX:StartFlightRecording` và lệnh **attach** bằng `jcmd`, có giới hạn file/duration và đường output.
4. Dùng `jfr summary` và `jfr metadata` để xác định event types hiện diện. Nếu không thấy `jdk.ObjectAllocationSample`, nêu các nguyên nhân có thể ngoài “không cấp phát”.
5. Mô tả cách dùng JMC để tìm **class và stack allocation**, sau đó phân biệt allocation hotspot với object đang bị giữ lâu.
6. Dùng execution samples, monitor/thread park, GC và I/O events để giải thích vì sao **CPU hotspot** khác **request latency hotspot**.
7. Với mã `JfrAllocationDemo`, đề xuất hai recording `allocate` và `fused` có cùng số batch/heap/JDK. So checksum, số hàng, độ dài recording và sampling trước khi diễn giải.
8. Tạo một benchmark riêng trên cùng `int[]` so vòng `for` và `IntStream`, không trộn với câu hỏi “materialize hay fused”.
9. Thiết kế phiên bản SoA cho các trường số, kiểm tra các cột cùng hàng/entity và dùng cùng phép tính. Đo preparation, compute kernel và end-to-end.
10. Đề xuất kế hoạch dùng buffer pooling hoặc ECS chunk nếu JFR gợi ý nhiều allocation. Nêu kiểm thử **ownership**, cancel, reuse và snapshot stability.
11. Với dữ liệu bị lệch khóa, đề xuất partial aggregation theo worker; giải thích vì sao hash skew/queue còn có thể giới hạn throughput dù allocation giảm.
12. Phân tích một tình huống **execution samples tập trung ở parser nhưng p99 tăng do network I/O**: cần những dữ liệu nào để chứng minh và tối ưu đúng nơi?
13. Chọn một sự cố **live heap tăng trong nhiều giờ** nhưng allocation rate không quá cao. Vẽ GC-root path có thể có và giải thích khi nào cần heap dump thay vì chỉ JFR.
14. Thiết kế một báo cáo trước/sau có **throughput, p95/p99, allocation/op, GC pause, peak heap/RSS, sample stack**, nhiều lượt đo và điều kiện không kết luận khi dữ liệu còn nhiễu.
15. Tạo checklist vận hành khi thu JFR ở production: quyền truy cập, kích thước recording, dữ liệu nhạy cảm, đường lưu tệp, dừng recording và bảo quản file.

**Tự kiểm tra:** nếu phần allocation nổi bật nhưng live heap ổn định, chưa đủ để gọi đó là leak. Nếu CPU samples ít ở bước ghi nhưng request vẫn chậm, hãy tìm blocking I/O/queue/lock. Nếu sau tối ưu object allocation giảm nhưng tổng end-to-end không đổi, có thể nút thắt nằm ở khâu khác. Và nếu một bản ghi JFR chỉ lấy mẫu, **không được lấy số event thô làm số allocation tuyệt đối**.

**Ghi nhớ:** Java Flight Recorder là công cụ **quan sát hành vi JVM theo thời gian**, đặc biệt hữu ích cho allocation, execution samples, GC, thread, lock và I/O. Đọc đúng **event, sampling, threshold, stack và cửa sổ workload**, rồi đối chứng với metrics ứng dụng và benchmark cùng dữ liệu. Trong lập trình hướng dữ liệu, việc giảm cấp phát, tổ chức SoA/ECS, batch hay SIMD chỉ đáng giá khi **tính đúng, quyền sở hữu, bộ nhớ và hiệu năng end-to-end** đều được kiểm chứng. JFR giúp tìm nơi cần thử nghiệm; nó không tự thay thế thử nghiệm.
