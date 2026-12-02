# Giới hạn heap và khoảng trống phục vụ thu gom đồng thời

Generational ZGC thực hiện phần lớn công việc thu gom đồng thời với application threads. Trong khi GC đánh dấu, xử lý reference và thu hồi bộ nhớ, ứng dụng vẫn tiếp tục tạo object. Vì vậy heap phải có đủ chỗ cho dữ liệu còn sống và cho các allocation phát sinh trước khi GC thu hồi được đủ vùng nhớ.

Khi sizing ZGC, cần phân biệt bốn khái niệm: `-Xmx` là giới hạn trên của Java heap; *live set* là lượng dữ liệu còn được giữ sau khi garbage đã được thu hồi; *allocation rate* là tốc độ ứng dụng tạo dữ liệu mới; *heap headroom* là khoảng trống còn lại để tiếp tục cấp phát trong lúc GC đang làm việc. `-XX:SoftMaxHeapSize` bổ sung một ngưỡng mềm để ZGC tối ưu footprint, nhưng không thay thế giới hạn cứng `-Xmx`.

Không có một tỷ lệ headroom cố định phù hợp cho mọi ứng dụng. Hãy đo live set, allocation rate, thời gian concurrent cycle và các đợt allocation burst trên workload thật rồi mới quyết định kích thước heap.

## 1. Trạng thái Generational ZGC trên JDK 27

ZGC là garbage collector độ trễ thấp trong HotSpot. Generational ZGC được giới thiệu trong JDK 21 theo JEP 439. JDK 23 đặt chế độ generational làm mặc định theo JEP 474; JDK 24 loại bỏ chế độ non-generational theo JEP 490.

Trên JDK 27, bật ZGC bằng:

```bash
java -XX:+UseZGC -jar application.jar
```

Không cần bật preview hoặc dùng cờ `-XX:+ZGenerational`. Cờ `ZGenerational` thuộc mô hình cũ và đã bị loại bỏ từ JDK 24. Các nội dung trong bài áp dụng cho Generational ZGC hiện hành.

ZGC tự điều chỉnh kích thước các generation, số GC thread và ngưỡng tenuring theo workload. Tài liệu Oracle khuyến nghị bắt đầu với cấu hình mặc định và xem `-Xmx` là nút điều chỉnh quan trọng nhất. Chỉ thay đổi các cờ nâng cao sau khi có dữ liệu chứng minh cấu hình hiện tại chưa đáp ứng yêu cầu.

## 2. Bốn khái niệm cần tách biệt

| Khái niệm | Ý nghĩa | Câu hỏi cần trả lời |
| --- | --- | --- |
| `-Xmx` | Kích thước Java heap tối đa JVM được phép sử dụng | Heap có đủ dung lượng cho live set và allocation trong khi GC chạy không? |
| Live set | Object vẫn còn reachable và phải được giữ lại sau khi GC thu hồi garbage | Sau một chu kỳ thu gom, ứng dụng thực sự cần giữ bao nhiêu dữ liệu? |
| Allocation rate | Lượng object hoặc byte mới được ứng dụng cấp phát trong một đơn vị thời gian | Ứng dụng tiêu thụ headroom nhanh đến mức nào? |
| Heap headroom | Phần dung lượng còn trống để phục vụ allocation trong lúc GC đang xử lý | Còn đủ chỗ cho allocation burst và thời gian GC hoàn thành không? |

Các đại lượng này liên quan nhưng không thể thay thế nhau. Ứng dụng có thể có live set nhỏ nhưng allocation rate rất cao vì liên tục tạo object tạm. Ngược lại, ứng dụng có live set lớn nhưng allocation rate thấp. Hai trường hợp cần cách sizing khác nhau.

## 3. `-Xmx`: giới hạn trên của Java heap

`-Xmx` đặt maximum heap size. Khi ZGC cần thêm không gian để đáp ứng allocation hoặc giữ đủ headroom trong concurrent cycle, heap có thể tăng đến giới hạn này. Nếu heap đã chạm `-Xmx` mà GC chưa thu hồi đủ bộ nhớ, ứng dụng có thể phải chờ allocation, gặp allocation stall hoặc cuối cùng ném `OutOfMemoryError: Java heap space`.

Ví dụ cấu hình giới hạn heap 8 GB:

```bash
java -XX:+UseZGC -Xms2g -Xmx8g -jar application.jar
```

Các con số trên chỉ minh họa cú pháp. Không thể kết luận 8 GB là đủ chỉ từ kích thước dữ liệu đầu vào, số request đồng thời hoặc dung lượng RAM của máy. Cần đo lượng object còn sống, allocation rate và thời gian GC phải chạy trên workload đại diện.

`-Xmx` là giới hạn của Java heap, không phải giới hạn tổng bộ nhớ của tiến trình. Process còn cần memory ngoài heap, chẳng hạn:

- Metaspace và class metadata.
- JIT code cache.
- Thread stack của platform thread và virtual thread.
- Direct buffer, native allocation và thư viện native.
- Cấu trúc dữ liệu nội bộ của JVM và GC.
- Shared library, memory mapping và các vùng nhớ khác của process.

Trong container, phải chừa ngân sách cho các thành phần ngoài heap và tiến trình phụ trợ. Nếu đặt `-Xmx` sát memory limit của container, RSS có thể vượt giới hạn dù Java heap chưa đạt `-Xmx`, khiến container bị hệ điều hành kết thúc.

## 4. Live set: lượng dữ liệu thực sự phải giữ

Live set là lượng dữ liệu còn được ứng dụng tham chiếu sau khi garbage được thu hồi. Nó thường bao gồm cache, session, object graph đang phục vụ request, dữ liệu nghiệp vụ đang hoạt động và các object sống lâu khác.

Không lấy một lần đọc `heap used` bất kỳ làm live set. Trước khi GC thu gom, heap used có thể bao gồm rất nhiều object đã không còn được tham chiếu nhưng chưa được thu hồi. Để ước lượng live set, hãy quan sát heap occupancy sau các chu kỳ GC tương đương, kết hợp GC log, JFR và dữ liệu về object retention.

Với Generational ZGC, cần quan sát cả young và old generation. Object mới tạo có thể chết sớm trong young generation; object sống qua nhiều chu kỳ có thể được giữ lại hoặc chuyển sang old generation. Vì thế cần ghi nhận:

- Heap occupancy sau các chu kỳ thu gom.
- Dữ liệu sống lâu và tốc độ tăng của old generation.
- Tỷ lệ object sống sót qua các chu kỳ young collection.
- Cache hoặc collection có kích thước tăng theo thời gian.
- Các object giữ tham chiếu ngoài dự kiến, có thể là dấu hiệu memory leak.

Nếu occupancy sau GC tăng đều qua nhiều chu kỳ trong cùng một workload ổn định, cần điều tra live set có đang tăng hay không. Tăng `-Xmx` có thể trì hoãn thời điểm cạn heap, nhưng không sửa được memory leak hoặc cache không có giới hạn.

## 5. Allocation rate: tốc độ tiêu thụ headroom

Allocation rate biểu thị lượng bộ nhớ ứng dụng cấp phát trong một đơn vị thời gian, thường theo MB/s hoặc GB/s. Đây không phải lượng bộ nhớ còn sống. Một ứng dụng có thể cấp phát hàng GB mỗi phút nhưng chỉ giữ lại một phần nhỏ sau GC vì phần lớn object có vòng đời ngắn.

Allocation rate càng cao, ứng dụng càng tiêu thụ nhanh phần headroom còn lại trong khi ZGC đang chạy concurrent. Nếu GC cycle kéo dài do CPU thiếu, live set lớn hoặc workload nặng, ứng dụng có thể cấp phát thêm rất nhiều dữ liệu trước khi bộ nhớ được thu hồi.

Đừng chỉ đo allocation rate trung bình. Hãy quan sát:

- Allocation rate theo từng khoảng thời gian ngắn để tìm burst.
- Peak allocation rate trong giờ cao điểm.
- Allocation theo thread, class và call site.
- Tỷ lệ object sống sót và lượng dữ liệu được giữ lâu.
- Thời gian concurrent GC cycle trong các giai đoạn có allocation cao.
- Mức độ cạnh tranh CPU giữa application threads và GC threads.

Hai ứng dụng có cùng allocation rate trung bình vẫn có thể cần headroom khác nhau. Một ứng dụng cấp phát đều có thể dễ dự đoán; ứng dụng khác tạo burst lớn trong vài giây có thể cần nhiều khoảng trống hơn để tránh allocation stall.

## 6. Heap headroom trong concurrent collection

Với collector dừng ứng dụng trong phần lớn thời gian thu gom, application allocation bị tạm ngưng trong các pause đó. ZGC làm phần lớn công việc concurrent, vì vậy allocation vẫn diễn ra trong thời gian GC đang xử lý heap.

Headroom là phần dung lượng còn lại để đáp ứng allocation cho đến khi GC hoàn tất đủ công việc và có thể tái sử dụng vùng nhớ. Nó phải đủ cho lượng allocation phát sinh trong thời gian GC cần để xử lý workload hiện tại, kể cả biến động của allocation rate và thời gian cycle.

Có thể dùng phép nhân allocation rate quan sát được với thời gian concurrent cycle như một **ước lượng chẩn đoán** về lượng dữ liệu có thể được tạo trong cycle. Đây không phải công thức cố định để đặt `-Xmx`: allocation rate thay đổi theo thời gian, GC cycle có độ dài khác nhau, object có thể chết hoặc sống sót, và ZGC xử lý young/old generation theo cơ chế thích ứng. Hãy đối chiếu ước lượng với heap occupancy, GC log và các đợt peak thực tế.

Một cách hình dung:

```text
Java heap tối đa (-Xmx)
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  Live set phải giữ                                          │
│  ┌───────────────────────────────┐                          │
│  │ object còn reachable          │                          │
│  └───────────────────────────────┘                          │
│                                                             │
│  Headroom cho allocation trong khi GC chạy                  │
│  ┌──────────────────────────────────────────────┐           │
│  │ allocation bình thường + burst                │           │
│  └──────────────────────────────────────────────┘           │
│                                                             │
│  Phần dự phòng cho biến động và giới hạn thực tế             │
└─────────────────────────────────────────────────────────────┘
```

Hình vẽ chỉ mô tả quan hệ khái niệm, không thể hiện tỷ lệ dung lượng. Headroom không phải một vùng heap cố định được cấu hình riêng; đó là khoảng trống cần còn đủ trong giới hạn heap khi ứng dụng tiếp tục cấp phát.

Nếu headroom quá ít, GC có thể không theo kịp allocation. Biểu hiện có thể là allocation stall, latency tăng, GC hoạt động liên tục, heap chạm `-Xmx` hoặc `OutOfMemoryError`. Nếu tăng heap quá nhiều, ứng dụng có thể chiếm memory budget không cần thiết. Mục tiêu là chọn giới hạn đủ đáp ứng peak workload với chi phí tài nguyên hợp lý.

## 7. `-XX:SoftMaxHeapSize`: ngưỡng mềm, không phải hard cap

`-XX:SoftMaxHeapSize` cho ZGC một soft limit để điều chỉnh kích thước heap. ZGC cố gắng không tăng heap vượt quá ngưỡng này, nhưng vẫn được phép tăng vượt soft limit đến `-Xmx` nếu cần để tránh ứng dụng bị stall và phải chờ GC thu hồi bộ nhớ.

Ví dụ:

```bash
java -XX:+UseZGC \
  -Xms2g \
  -Xmx8g \
  -XX:SoftMaxHeapSize=6g \
  -jar application.jar
```

Trong ví dụ minh họa, ZGC dùng 6 GB làm soft limit cho heuristics. Nếu không thể duy trì heap dưới mức đó mà vẫn đáp ứng allocation, ZGC có thể tăng heap lên đến 8 GB. `SoftMaxHeapSize` không phải giới hạn cứng và không thay thế `-Xmx`.

Nên xem soft limit như một mục tiêu footprint:

- Đặt `SoftMaxHeapSize` thấp hơn `-Xmx` nếu muốn GC ưu tiên giữ heap nhỏ khi workload cho phép.
- Giữ đủ khoảng cách đến `-Xmx` để có room cho allocation burst và biến động live set.
- Nếu thường xuyên vượt soft limit, kiểm tra live set, allocation rate và cycle duration trước khi thay đổi ngưỡng.
- Nếu chạm `-Xmx`, soft limit không thể cứu ứng dụng khỏi thiếu heap; cần giải quyết giới hạn cứng hoặc giảm áp lực bộ nhớ.

Không nên đặt soft limit rất thấp rồi kỳ vọng ZGC luôn giữ heap ở đó. Điều này có thể khiến GC phải làm việc thường xuyên hơn, tăng CPU cost hoặc làm ứng dụng chờ allocation khi headroom không đủ.

## 8. Quan hệ giữa `-Xms`, uncommit và footprint

`-Xms` đặt initial/minimum heap size; `-Xmx` đặt maximum heap size. ZGC mặc định có thể uncommit vùng heap không dùng để trả memory cho hệ điều hành. Mặc định, vùng nhớ không được dùng trong 300 giây mới đủ điều kiện uncommit; thời gian này điều chỉnh bằng `-XX:ZUncommitDelay=<seconds>`.

| Cấu hình | Hệ quả |
| --- | --- |
| `-Xms` thấp hơn `-Xmx` | Heap có thể tăng khi cần và giảm xuống nhưng không thấp hơn mức `-Xms` |
| `-Xms` bằng `-Xmx` | Heap được giữ ở mức tối thiểu bằng maximum; ZGC không thể uncommit để giảm heap xuống dưới mức này |
| `-XX:+ZUncommit` | Bật hành vi uncommit; đây là mặc định trên JDK 27 |
| `-XX:-ZUncommit` | Tắt uncommit, giữ các vùng heap đã commit |
| `-XX:ZUncommitDelay=300` | Thời gian mặc định một vùng heap phải không được dùng trước khi có thể uncommit |

Uncommit giúp giảm memory footprint và trả memory cho tiến trình khác, nhưng commit/uncommit khi ứng dụng đang chạy là thao tác tương đối tốn kém và có thể ảnh hưởng latency. Nếu ưu tiên latency cực thấp và máy có đủ RAM, Oracle gợi ý cân nhắc đặt `-Xms` bằng `-Xmx` và bật `-XX:+AlwaysPreTouch` để page-in heap trước khi ứng dụng bắt đầu. Cấu hình này giữ footprint cao hơn và không phù hợp khi cần chia sẻ memory budget linh hoạt trong container.

Đừng nhầm heap reserved, heap committed, heap used và process RSS:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Reserved | Không gian địa chỉ JVM dành cho heap; không có nghĩa toàn bộ đã chiếm RAM vật lý |
| Committed | Phần heap JVM đã commit để có thể sử dụng |
| Used | Phần heap đang chứa object hoặc dữ liệu được tính là đã sử dụng tại thời điểm đo |
| RSS | Bộ nhớ resident của toàn process, gồm heap resident và các vùng nhớ ngoài heap |

Khi đo memory footprint, phải xem cả heap committed và RSS. Một JVM có `-Xmx` lớn không nhất thiết luôn dùng hết RAM đó; ngược lại RSS có thể lớn hơn heap committed do native memory, thread stack và các thành phần khác.

## 9. Đo live set và allocation rate bằng dữ liệu thực tế

Không chọn `-Xmx` theo một con số truyền miệng như “gấp đôi RAM cần dùng” hoặc “live set cộng thêm 30%”. Hãy thu thập dữ liệu trong thời gian đủ dài, gồm startup, steady state, giờ cao điểm, burst và giai đoạn ít tải.

### GC log

Trên JDK 27, dùng Unified JVM Logging:

```bash
java -XX:+UseZGC \
  -Xms2g -Xmx8g \
  -Xlog:gc*=info,safepoint=info:file=zgc.log:time,uptime,level,tags \
  -jar application.jar
```

GC log giúp xem thời điểm cycle bắt đầu/kết thúc, generation activity, heap capacity/occupancy, allocation stall và thời gian các phase. Đọc nhiều chu kỳ liên tiếp để thấy xu hướng, không suy luận từ một dòng log đơn lẻ.

### Java Flight Recorder và JDK Mission Control

JFR ghi lại thông tin allocation, GC, CPU và runtime. Có thể khởi chạy recording khi chạy ứng dụng:

```bash
java -XX:+UseZGC \
  -XX:StartFlightRecording=filename=zgc.jfr,settings=profile,dumponexit=true \
  -Xms2g -Xmx8g \
  -jar application.jar
```

Mở recording bằng JDK Mission Control để xem allocation theo thời gian, allocation sites, thread tạo nhiều object, GC events và heap usage. Allocation profiling dạng sampling giúp tìm call site nóng; không coi mẫu sampling là phép đo chính xác tuyệt đối của mọi byte được cấp phát.

### `jcmd` để kiểm tra trạng thái JVM

Với PID của ứng dụng, các lệnh sau hữu ích khi điều tra:

```bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> JFR.start name=ZgcSizing settings=profile duration=10m filename=zgc-sizing.jfr
```

`VM.flags` cho biết các flags thực tế, `GC.heap_info` cung cấp ảnh chụp thông tin heap, còn `JFR.start` bắt đầu recording. Một ảnh chụp heap không đủ để xác định live set hoặc allocation burst; hãy ghép dữ liệu này với GC log và recording theo thời gian.

## 10. Quy trình sizing từ số đo

### Bước 1: xác định memory budget

Ghi rõ giới hạn RAM của máy hoặc container, memory dành cho JVM process và các tiến trình chạy cùng. Chừa ngân sách cho metaspace, code cache, thread stacks, direct/native memory và GC metadata. Không đặt `-Xmx` bằng toàn bộ memory limit.

### Bước 2: đo live set trong trạng thái đại diện

Chạy workload production-like và quan sát heap occupancy sau các chu kỳ GC. Ghi nhận live set ở trạng thái bình thường, giờ cao điểm và sau các đợt burst. Kiểm tra xu hướng tăng dài hạn để loại trừ memory leak hoặc cache không giới hạn.

### Bước 3: đo allocation rate và biến động

Dùng JFR/JMC và GC log để xác định allocation rate trung bình, percentile cao, peak và các đợt burst. Tách allocation theo thread và call site để biết phần nào tạo nhiều object. Ghi lại object survival/promotion vì allocation cao không đồng nghĩa live set cao.

### Bước 4: quan sát concurrent cycle

Ghi lại thời gian ZGC cần để hoàn thành các cycle ở nhiều mức tải. Đối chiếu allocation phát sinh trong khoảng thời gian đó với phần headroom còn lại. Nếu CPU bị giới hạn và GC cycle kéo dài, headroom cần thiết có thể tăng ngay cả khi allocation rate không đổi.

### Bước 5: chọn `-Xmx` và thử tải

Chọn maximum heap sao cho live set và khoảng trống cho allocation trong cycle cùng nằm trong giới hạn, đồng thời process vẫn nằm trong memory budget. Không áp một công thức phần trăm cố định. Thử tải ở peak và burst, sau đó kiểm tra allocation stall, heap pressure, latency và RSS.

### Bước 6: điều chỉnh `-Xms` và `SoftMaxHeapSize`

Nếu cần footprint co giãn, giữ `-Xms` thấp hơn `-Xmx` và đánh giá uncommit. Nếu ưu tiên latency ổn định và có đủ RAM, thử fixed heap cùng `AlwaysPreTouch`. Đặt `SoftMaxHeapSize` như soft target sau khi đã xác định `-Xmx` đủ an toàn; quan sát tần suất vượt soft limit.

### Bước 7: lặp lại trên workload thật

Chạy nhiều lần với cùng phiên bản JDK, cùng cấu hình workload và cùng giới hạn tài nguyên. So sánh p95/p99 latency, throughput, CPU, heap committed, RSS, allocation stall và OOM. Chỉ chốt cấu hình sau khi kết quả ổn định trong cả giờ cao điểm lẫn giai đoạn ít tải.

## 11. Dấu hiệu headroom chưa đủ

| Dấu hiệu | Cần kiểm tra |
| --- | --- |
| Allocation stall xuất hiện | `-Xmx`, allocation burst, live set và thời gian concurrent cycle |
| Heap thường xuyên chạm `-Xmx` | Live set tăng, allocation rate, object promotion và khả năng GC theo kịp |
| GC cycle chạy liên tục | Allocation pressure, concurrent GC CPU và thời gian thu hồi |
| Latency tăng trong giờ cao điểm | Allocation burst, CPU contention, commit/uncommit và thời gian GC |
| `SoftMaxHeapSize` thường xuyên bị vượt | Soft limit có quá thấp so với workload hay không; vẫn cần giữ đủ khoảng trống đến `-Xmx` |
| RSS sát memory limit dù heap chưa chạm `-Xmx` | Native memory, direct buffers, thread stacks, metaspace, code cache và GC overhead |
| Heap used sau GC tăng đều | Live set tăng, cache giữ object, reference leak hoặc workload thay đổi |

Không phải mọi GC cycle dày đều chứng minh thiếu headroom. Có thể ứng dụng tạo nhiều object ngắn hạn nhưng GC vẫn xử lý kịp. Hãy xác nhận bằng allocation stall, heap pressure, latency và xu hướng occupancy trước khi tăng heap.

## 12. Những flags liên quan và cách dùng thận trọng

| Option | Ý nghĩa | Cách tiếp cận |
| --- | --- | --- |
| `-Xmx` | Maximum Java heap | Nút sizing chính; chọn từ live set, allocation và memory budget |
| `-Xms` | Initial/minimum heap | Điều chỉnh khả năng co giãn và uncommit |
| `-XX:SoftMaxHeapSize` | Soft limit cho heap growth | Dùng để kiểm soát footprint, không coi là hard cap |
| `-XX:+ZUncommit` | Trả vùng heap không dùng về OS | Mặc định bật; đánh giá latency nếu memory co giãn thường xuyên |
| `-XX:ZUncommitDelay` | Thời gian chờ trước khi uncommit | Mặc định 300 giây; giảm delay có thể uncommit sớm nhưng commit lại cũng tốn kém |
| `-XX:ZAllocationSpikeTolerance` | Mức dung sai dự đoán allocation spike | Mặc định 2.0; chỉ cân nhắc thay đổi khi đã đo được pattern burst |
| `-XX:+AlwaysPreTouch` | Page-in heap trước khi ứng dụng chạy | Có thể giúp latency ổn định với fixed heap, đổi lại memory phải sẵn sàng từ đầu |

Không nên chỉnh `ZAllocationSpikeTolerance` để che một `-Xmx` quá nhỏ. Cờ này mô tả mức spike mà heuristics dự đoán; nó không tạo thêm dung lượng vật lý và không thay thế việc đo allocation rate. Cũng không nên giảm `ZUncommitDelay` chỉ để RSS giảm nhanh nếu workload sắp tăng tải trở lại.

## 13. Ví dụ hai cấu hình theo mục tiêu khác nhau

Hai cấu hình dưới đây minh họa hai mục tiêu vận hành, không phải sizing khuyến nghị cho mọi hệ thống.

### Ưu tiên latency ổn định, heap cố định

```bash
java -XX:+UseZGC \
  -Xms8g -Xmx8g \
  -XX:+AlwaysPreTouch \
  -jar application.jar
```

Heap được giữ ở một mức cố định và page-in trước khi ứng dụng bắt đầu. Cách này tránh commit/uncommit trong thời gian chạy nhưng cần memory budget đủ cho toàn bộ heap và các vùng nhớ ngoài heap.

### Ưu tiên footprint linh hoạt

```bash
java -XX:+UseZGC \
  -Xms2g -Xmx8g \
  -XX:SoftMaxHeapSize=6g \
  -jar application.jar
```

JVM có thể co giãn heap, uncommit vùng không dùng sau thời gian chờ và cố gắng giữ heap quanh soft limit. Khi workload cần thêm không gian, ZGC vẫn có thể vượt 6 GB đến giới hạn 8 GB. Cấu hình này cần được kiểm tra trong cả giai đoạn peak và idle để cân bằng RSS với latency.

## 14. Những hiểu nhầm thường gặp

- **Coi `-Xmx` là lượng RAM JVM luôn sử dụng:** `-Xmx` là giới hạn heap, không phải RSS hoặc lượng heap đã commit.
- **Coi live set là heap used tại mọi thời điểm:** heap used trước GC còn có garbage chưa được thu hồi.
- **Chỉ nhìn allocation rate trung bình:** burst và thời gian concurrent cycle mới cho thấy headroom có thể bị tiêu thụ nhanh đến đâu.
- **Dùng công thức headroom cố định:** nhu cầu thay đổi theo live set, allocation, survival, CPU và thời gian GC.
- **Coi `SoftMaxHeapSize` là hard cap:** ZGC có thể vượt soft limit đến `-Xmx` để tránh application stall.
- **Đặt `-Xmx` bằng memory limit container:** process còn cần native memory, metaspace, stacks, direct buffers và GC metadata.
- **Giảm `ZUncommitDelay` để giải quyết thiếu heap:** uncommit chỉ trả vùng nhớ không dùng; nó không làm tăng headroom cần thiết trong concurrent cycle.
- **Tăng heap để che memory leak:** heap lớn hơn chỉ trì hoãn thời điểm cạn bộ nhớ nếu live set tăng không kiểm soát.
- **Dùng tùy chọn ZGC non-generational cũ:** JDK 24 đã loại bỏ chế độ đó; JDK 27 chỉ dùng Generational ZGC.
- **Điều chỉnh nhiều flags cùng lúc:** khó xác định thay đổi nào cải thiện hoặc làm xấu kết quả. Thay đổi từng nhóm và đo lại.

## 15. Quy trình thực hành

1. Chạy ứng dụng trên đúng JDK 27 và workload đại diện.
2. Ghi lại `-Xms`, `-Xmx`, `SoftMaxHeapSize`, memory limit và RSS.
3. Dùng GC log và JFR để đo live set sau GC, allocation rate, allocation burst và cycle duration.
4. Xác định lúc nào heap gần `-Xmx`, có allocation stall hay không và GC có đủ CPU để hoàn thành concurrent work không.
5. Chọn `-Xmx` theo số đo live set cùng headroom quan sát được, không theo tỷ lệ cố định.
6. Chọn `-Xms` theo mục tiêu co giãn hoặc latency ổn định; hiểu rõ ảnh hưởng đến uncommit.
7. Chỉ đặt `SoftMaxHeapSize` sau khi hard maximum đã đủ an toàn.
8. Chạy lại peak/burst workload và theo dõi latency, throughput, CPU, committed heap, RSS, stall và OOM.
9. Thay đổi một nhóm tham số mỗi lần, lưu cấu hình và recording để có thể so sánh.

Sizing Generational ZGC là bài toán cân bằng giữa live set, allocation rate, thời gian GC cần để thu hồi bộ nhớ và memory budget của process. `-Xmx` đặt giới hạn cứng; headroom giữ cho allocation tiếp tục trong concurrent cycle; `SoftMaxHeapSize` giúp kiểm soát footprint bằng một mục tiêu mềm. Cấu hình tốt phải được xác định từ GC log, JFR và tải thực tế, không thể suy ra từ một công thức heap cố định.

## Tài liệu tham khảo

- [The Z Garbage Collector — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — live set, headroom, `-Xmx`, `SoftMaxHeapSize`, uncommit và large pages.
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XX:+UseZGC`, `ZAllocationSpikeTolerance`, `ZUncommit`, `ZUncommitDelay` và các JVM options.
- [Diagnostic Tools — Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html) — JFR, JDK Mission Control, `jcmd`, allocation và heap diagnostics.
- [Troubleshoot Memory Leaks — Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshooting-memory-leaks.html) — dùng JFR để phân tích object retention và live data.
- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — giới thiệu Generational ZGC.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — đặt Generational ZGC làm mặc định trong JDK 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — loại bỏ non-generational mode trong JDK 24.
