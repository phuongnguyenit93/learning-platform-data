# Nhận diện áp lực cấp phát, thăng hạng và thiếu không gian di chuyển

Khi JVM chạy lâu, vấn đề bộ nhớ không chỉ là heap có đầy hay không. Một ứng dụng có thể cấp phát object nhanh hơn khả năng thu hồi, giữ lại nhiều object sau mỗi young collection, đẩy object sống lâu vào old generation, hoặc khiến garbage collector thiếu vùng trống để di chuyển object còn sống trong một chu kỳ evacuation. Các hiện tượng này có liên quan nhưng không giống nhau; mỗi loại để lại dấu vết khác nhau trong GC log, JFR và heap metrics.

Bài học tập trung vào G1 GC vì collector này thể hiện rõ ba giai đoạn cần phân biệt: allocation vào Eden, survival/promotion qua Survivor và Old, rồi evacuation object sống sang các region đích. Ta sẽ đọc xu hướng allocation rate, survivor age, promotion rate, free-region headroom và dấu hiệu `to-space exhausted`/evacuation failure; sau đó xác định nên thay đổi workload, heap budget hay GC configuration.

Các khái niệm allocation, promotion và relocation cũng xuất hiện ở collector khác, nhưng thuật ngữ, cơ chế và log không hoàn toàn giống G1. Không áp dụng máy móc cách diễn giải region hoặc cờ G1 cho Parallel GC, ZGC hay Shenandoah.

## 1. Ba loại áp lực cần phân biệt

### 1.1 Áp lực cấp phát (allocation pressure)

Allocation pressure xảy ra khi ứng dụng tạo object với tốc độ cao. Với G1, object nhỏ thường được cấp phát trong Eden region; mỗi thread có thể dùng Thread-Local Allocation Buffer (TLAB) để cấp phát nhanh mà không cần đồng bộ toàn heap cho từng object. Khi TLAB hoặc Eden đầy, thread cần lấy vùng cấp phát mới hoặc chờ GC tạo thêm chỗ.

Dấu hiệu thường gặp:

- Young GC xảy ra dày hơn vì Eden được lấp đầy nhanh.
- JFR cho thấy allocation sample tập trung ở một số method hoặc call path.
- Allocation rate (bytes/second) tăng theo throughput hoặc số request.
- Heap used tăng nhanh trước young GC nhưng giảm đáng kể sau collection.
- Live set sau các collection tương đương vẫn ổn định nếu phần lớn object có lifetime ngắn.

Allocation rate cao không tự chứng minh memory leak. Một parser tạo nhiều object tạm thời có thể tạo GC pressure lớn nhưng không giữ object lâu. Nếu object được giữ trong cache hoặc queue ngoài dự kiến, live set mới tăng kéo dài.

### 1.2 Áp lực thăng hạng (promotion pressure)

Object sống sót qua young collection được copy sang Survivor region hoặc, tùy tuổi và quyết định của collector, được promote vào Old generation. G1 theo dõi tuổi object qua các lần sống sót. Tenuring threshold được runtime điều chỉnh trong giới hạn cấu hình để giữ survivor occupancy trong mục tiêu.

Promotion pressure tăng khi:

- Nhiều object sống qua nhiều young GC.
- Survivor space không đủ chứa object theo age distribution hiện tại.
- Tenuring threshold bị hạ để giữ Survivor trong target occupancy.
- Object được promote sớm hoặc trực tiếp vào Old do quyết định/điều kiện của collector.
- Old regions tăng nhanh hơn khả năng thu hồi ở mixed collections.

Promotion là hành vi bình thường với object sống lâu. Vấn đề xuất hiện khi promotion rate cao liên tục làm Old occupancy tăng nhanh, chu kỳ marking/mixed GC không thu hồi đủ vùng, hoặc Old gần hết chỗ.

### 1.3 Áp lực thiếu không gian di chuyển (evacuation/to-space pressure)

Trong G1 evacuation pause, collector chọn một collection set (CSet) gồm các region cần thu gom. Object còn sống trong CSet được copy sang region đích, thường là Survivor hoặc Old. Những region nguồn chỉ được giải phóng khi evacuation hoàn tất.

Collector cần đủ free regions làm *to-space* cho các object sống được copy. Nếu heap còn rất ít vùng trống, tỷ lệ object sống cao hoặc nhiều object cần promote cùng lúc, G1 có thể không có đủ chỗ đích. Log có thể ghi `To-space exhausted` hoặc dấu hiệu evacuation failure.

Đây là áp lực khác với allocation rate đơn thuần: vấn đề là collector cần chỗ trống để hoàn thành relocation/evacuation của live objects. Evacuation failure có thể làm pause kéo dài và dẫn tới Full GC hoặc recovery path nặng hơn, tùy trạng thái heap và phiên bản runtime.

## 2. G1 heap và luồng di chuyển object

### 2.1 Region thay cho các vùng contiguous cố định

G1 chia Java heap thành nhiều region có kích thước đồng nhất trong một JVM. Region được dùng theo vai trò Eden, Survivor, Old hoặc Humongous; vai trò có thể thay đổi theo chu kỳ. G1 thu gom theo tập region, thay vì phải thu gom toàn bộ một vùng contiguous cố định như mô hình generational cổ điển.

Các vai trò chính:

| Region | Vai trò |
|---|---|
| Eden | Nơi phần lớn object mới được cấp phát. |
| Survivor | Nơi object sống sót qua young collection được giữ lại để tiếp tục aging. |
| Old | Nơi object được promote hoặc được cấp phát theo quy tắc dành cho Old. |
| Humongous | Dành cho object có kích thước ít nhất khoảng một nửa region; chiếm một hoặc nhiều region liền kề. |
| Free | Region chưa được sử dụng, có thể làm đích cấp phát/evacuation. |

Kích thước region do JVM chọn theo heap size và có thể được điều chỉnh bằng `-XX:G1HeapRegionSize` khi có lý do đo đạc cụ thể. Không nên đổi region size chỉ vì thấy nhiều region trong log.

### 2.2 Một young evacuation pause

Ở mức khái niệm, một young collection diễn ra như sau:

1. Ứng dụng đã lấp đầy một phần Eden.
2. G1 dừng các mutator thread tại safepoint để thực hiện evacuation pause.
3. Collector xác định collection set của Eden và các region liên quan.
4. G1 xác định object còn sống và copy chúng sang Survivor hoặc Old region đích.
5. Các object chết không cần copy; region nguồn có thể được thu hồi sau khi evacuation hoàn tất.
6. Ứng dụng tiếp tục chạy và cấp phát vào các Eden region mới.

```mermaid
flowchart LR
    subgraph Before[Trước young GC]
      E[Eden: object mới, sống và chết]
      S[Survivor: object sống từ chu kỳ trước]
      O[Old: object sống lâu]
      F[Free regions]
    end
    subgraph During[Evacuation pause]
      C[Collection set]
      D{Đủ to-space?}
    end
    subgraph After[Sau young GC]
      S2[Survivor mới]
      O2[Old tăng do promotion]
      F2[Region nguồn được giải phóng]
    end
    E --> C
    S --> C
    C --> D
    F --> D
    D -->|Có| S2
    D -->|Có| O2
    D -->|Hoàn tất| F2
```

Sơ đồ chỉ mô tả đường đi chính. Chi tiết CSet, remembered sets, concurrent refinement và các pha khác phức tạp hơn; không phải mọi young collection đều có cùng thành phần region.

### 2.3 Survivor aging và tenuring threshold

G1 duy trì thông tin tuổi object sống sót qua các young collection. GC age table có thể cho biết lượng dữ liệu theo từng tuổi. Runtime chọn tenuring threshold mới để hướng survivor occupancy về mục tiêu; threshold thực tế có thể thấp hơn giá trị tối đa được cấu hình.

`-XX:MaxTenuringThreshold` là giới hạn trên của tuổi trước khi promote trong mô hình generational; nó không buộc mọi object phải ở Survivor đến đúng tuổi đó. Nếu Survivor space không đủ hoặc age distribution thay đổi, G1 có thể promote sớm hơn.

Vì vậy, chỉ tăng `MaxTenuringThreshold` không đảm bảo giảm promotion. Nếu object sống lâu thật sự, chúng vẫn sẽ vào Old; nếu Survivor thiếu capacity, tăng threshold có thể không đạt hiệu quả mong muốn và còn làm Survivor pressure lớn hơn.

## 3. Nhận diện allocation pressure

### 3.1 Đo allocation rate

Allocation rate là lượng byte được cấp phát trên một đơn vị thời gian. Có thể ước lượng từ JFR allocation events/samples, profiler hoặc chênh lệch allocation counters trong khoảng đo. Cần đo trong workload đại diện và ghi rõ số request/second hoặc throughput tương ứng.

Một cách diễn giải hữu ích:

```text
allocation rate = bytes allocated / elapsed time
```

Ví dụ minh họa: service cấp phát 1.2 GiB trong 60 giây, allocation rate trung bình khoảng 20 MiB/s. Nếu throughput tăng gấp đôi và allocation rate cũng tăng gần gấp đôi, đó có thể là hệ quả của lượng request tăng, không phải một leak mới.

### 3.2 TLAB và allocation ngoài TLAB

TLAB giúp mỗi thread cấp phát object nhỏ nhanh trong vùng riêng. Khi TLAB hết chỗ, thread cần refill hoặc cấp phát ngoài TLAB. Object lớn có thể không phù hợp với TLAB và đi theo đường cấp phát khác.

JFR có thể cung cấp allocation samples và, tùy recording/event settings, event chi tiết về allocation trong/ngoài TLAB. Tên event và mức ghi nhận thay đổi theo JDK; kiểm tra `jfr metadata` trước khi dựa vào một event cụ thể.

Nếu một method tạo nhiều object nhỏ, tối ưu có thể là giảm temporary object, tái sử dụng buffer có giới hạn hoặc thay đổi representation. Nhưng object pooling không phải mặc định tốt: pool có thể giữ object sống lâu hơn, tăng retention và gây contention.

### 3.3 Dấu hiệu allocation churn

Allocation churn thường có mẫu:

- Young GC xảy ra đều và tương đối thường xuyên.
- Eden được thu hồi phần lớn sau young collection.
- Old occupancy và post-GC live set ổn định.
- JFR cho thấy allocation hot spots rõ ràng.
- Pause time có thể vẫn chấp nhận được dù GC count cao.

Nếu throughput/latency tốt và live set ổn định, không nhất thiết phải giảm GC count bằng mọi giá. Mục tiêu là giảm tổng chi phí GC hoặc đáp ứng latency/throughput SLO, không phải làm số lần GC bằng không.

### 3.4 Allocation pressure gây chậm ở đâu?

Khi Eden đầy nhanh, young GC có thể xuất hiện thường xuyên. Khi allocation burst lớn, thread có thể phải chờ GC hoặc chờ có vùng cấp phát mới. GC threads cũng tiêu thụ CPU, cạnh tranh với application threads. Một workload có allocation rate cao có thể làm p99 latency tăng ngay cả khi mỗi pause riêng lẻ ngắn.

Đo đồng thời:

- Allocation bytes/second và bytes/request.
- Young GC count và pause distribution.
- Application throughput, p50/p95/p99 latency.
- CPU utilization của application và GC threads.
- Live heap sau collection.

## 4. Nhận diện promotion pressure

### 4.1 Đọc age table

Bật log tuổi object:

```bash
-Xlog:gc+age=trace
```

G1 có thể ghi desired survivor size, tenuring threshold và lượng byte sống theo age. Age table giúp trả lời:

- Có bao nhiêu object sống sót qua một young GC?
- Lượng dữ liệu ở các age tăng hay giảm?
- Tenuring threshold có bị hạ so với giới hạn tối đa không?
- Survivor occupancy có gần target hoặc thường xuyên thiếu chỗ không?

Không nên đọc một age table riêng lẻ để kết luận leak. Hãy so sánh nhiều chu kỳ dưới cùng workload.

### 4.2 Theo dõi Old regions và promotion rate

Trong GC heap log, so sánh số Old regions trước và sau mỗi young collection. Old tăng sau collection có thể phản ánh promotion. Cần phân biệt tăng do promotion với humongous allocation hoặc các hoạt động cấp phát khác vào Old.

Promotion rate có thể ước lượng từ số byte/region được thêm vào Old theo thời gian, nhưng log region count chỉ cho số lượng region và có thể không đủ để tính chính xác mọi byte. Dùng GC phase details, JFR và heap/region metrics để xác nhận.

### 4.3 Promotion cao có thể đẩy marking đến muộn

G1 cần chu kỳ concurrent marking để biết Old regions nào có nhiều garbage và có thể được thu hồi trong mixed collections. Nếu Old occupancy tăng nhanh, chu kỳ marking có thể bắt đầu quá muộn so với tốc độ promotion; khi mixed collections bắt đầu, lượng garbage cần thu hồi có thể lớn hoặc free-region headroom đã thấp.

Hãy kiểm tra:

- Old occupancy tăng qua các chu kỳ hay chỉ dao động.
- Concurrent marking bắt đầu ở mức occupancy nào.
- Mixed GC có thu hồi đủ Old regions không.
- Sau mixed collections, free regions có phục hồi không.
- Allocation/promotion rate có vượt khả năng reclaim của collector không.

### 4.4 Survivor pressure và promote sớm

Nếu lượng object sống sót lớn, Survivor có thể không đủ chứa tất cả dữ liệu theo tuổi. G1 có thể giảm tenuring threshold và promote một phần object sớm hơn. Điều này giảm áp lực Survivor nhưng làm Old tăng nhanh.

Đừng mặc định đây là lỗi collector. Có thể ứng dụng có working set thực sự lớn hoặc cache giữ dữ liệu quá lâu. Dùng heap dump và object lifetime/profile để phân biệt object cần thiết với object bị giữ nhầm.

## 5. Nhận diện thiếu không gian evacuation

### 5.1 To-space là gì?

To-space là các region trống mà collector dùng làm đích để copy object còn sống ra khỏi region đang thu gom. G1 phải có đủ headroom cho lượng live data trong CSet, promotion và biến động allocation cần thiết.

Nếu phần lớn heap đang chứa object sống, collector không thể thu hồi đủ vùng từ CSet để tạo chỗ cho chính việc evacuation. Đây là tình huống cần free-region reserve và thời điểm marking/mixed collection phù hợp.

### 5.2 `To-space exhausted` và evacuation failure

Trong G1 log, `To-space exhausted` là dấu hiệu collector không còn đủ vùng đích cho một phần evacuation. Một số object có thể không được copy theo đường bình thường trong pause đó; collector cần xử lý recovery, và workload có thể tiếp tục với heap trong trạng thái rất căng.

Hậu quả có thể gồm:

- Young/mixed pause kéo dài.
- Evacuation failure hoặc promotion failure được ghi nhận.
- Region nguồn chưa thể được thu hồi như dự kiến.
- Full GC hoặc chu kỳ GC nặng xuất hiện sau đó.
- Application thread chịu allocation stall và latency spike.

Một dòng `To-space exhausted` là tín hiệu mạnh nhưng vẫn cần xem các dòng trước/sau, heap occupancy, region counts và collector phase để xác định nguyên nhân cụ thể.

### 5.3 Vì sao free space thấp?

Các nguyên nhân thường gặp:

1. Live set quá lớn so với `-Xmx`.
2. Promotion rate cao làm Old tăng nhanh.
3. Allocation rate cao trong khi GC chưa kịp reclaim.
4. Concurrent marking bắt đầu muộn, mixed collection không thu hồi kịp.
5. Heap có nhiều humongous regions hoặc humongous allocation gây áp lực region.
6. Workload có burst lớn hoặc nhiều thread cùng cấp phát.
7. Heap sizing không phù hợp với memory limit/container budget.

### 5.4 G1 reserve

`-XX:G1ReservePercent` cấu hình tỷ lệ heap được giữ làm vùng dự trữ để giảm nguy cơ evacuation failure. Reserve là headroom cho collector, không phải một cam kết rằng evacuation luôn thành công. Nếu live set đã chiếm quá nhiều heap hoặc object survival cao bất thường, chỉ tăng reserve percentage có thể làm vùng sử dụng được nhỏ đi mà không giải quyết root cause.

Đừng đặt reserve quá thấp để tăng capacity ứng dụng nếu log đã cho thấy to-space exhaustion. Cũng đừng tăng reserve một cách tùy tiện khi heap budget đã sát container limit.

## 6. Humongous objects: một nguồn áp lực riêng

Trong G1, object có kích thước từ khoảng một nửa region trở lên được xem là humongous và chiếm một hoặc nhiều contiguous regions. Các region này được quản lý khác object nhỏ thông thường và có thể gây áp lực đáng kể nếu ứng dụng liên tục tạo object lớn hoặc nhiều object sống lâu.

Dấu hiệu:

- Humongous regions tăng trong GC heap log.
- Có nhiều array lớn, buffer lớn hoặc payload serialization lớn.
- Heap còn tổng free space nhưng khó tìm được chuỗi region liền kề đủ cho một humongous allocation.
- Humongous allocation kích hoạt GC hoặc làm tăng fragmentation pressure.

Kiểm tra histogram/heap dump để tìm class và kích thước object lớn; JFR allocation profile để tìm call site. Có thể giảm kích thước batch, stream dữ liệu, chia payload, giảm copy hoặc dùng buffer lifecycle có giới hạn.

Humongous allocation không đồng nghĩa với evacuation failure. Đây là một dạng pressure riêng; hãy xác định rõ log đang báo humongous allocation, to-space exhaustion hay cả hai.

## 7. Đọc GC log theo chuỗi sự kiện

### 7.1 Bật Unified Logging

Ví dụ chạy G1 với log chi tiết:

```bash
java \
  -Xms2g -Xmx2g \
  -XX:+UseG1GC \
  -Xlog:gc*,gc+heap=debug,gc+age=trace,gc+ergo=trace,safepoint:file=logs/g1-pressure.log:time,uptime,level,tags \
  -jar app.jar
```

Các tag và mức log có thể khác theo JDK/vendor. Bắt đầu với `-Xlog:gc*`; chỉ tăng chi tiết khi cần điều tra age, heap regions hoặc ergonomics. Log quá chi tiết có thể tạo I/O và dung lượng đáng kể.

### 7.2 Các trường cần theo dõi

| Dấu vết | Câu hỏi chẩn đoán |
|---|---|
| Pause Young count/frequency | Eden đang đầy nhanh đến mức nào? |
| Heap before → after GC | Bao nhiêu dữ liệu được thu hồi? |
| Eden regions | Allocation pressure có tăng không? |
| Survivor regions/age table | Bao nhiêu object sống sót và aging ra sao? |
| Old regions | Promotion/Old occupancy có tăng liên tục không? |
| Humongous regions | Object lớn có chiếm nhiều region không? |
| Free regions/headroom | Có đủ to-space cho evacuation không? |
| To-space exhausted/evacuation failure | Collector có thiếu vùng đích không? |
| Concurrent start/marking/mixed GC | G1 có bắt đầu và hoàn tất reclaim Old kịp không? |
| Full GC | Recovery path có xuất hiện sau áp lực hay không? |

### 7.3 Ví dụ log minh họa

Các dòng dưới đây là dạng minh họa đã rút gọn; con số, tag và wording thực tế thay đổi theo JDK:

```text
[gc,start] GC(42) Pause Young (Normal) (G1 Evacuation Pause)
[gc,heap]  GC(42) Eden regions: 96->0(96)
[gc,heap]  GC(42) Survivor regions: 8->14
[gc,heap]  GC(42) Old regions: 120->137
[gc]       GC(42) Pause Young ... 3072M->2110M(4096M) 31.2ms
```

Diễn giải: Eden được thu hồi, có object sống chuyển sang Survivor và Old tăng. Một lần Old tăng không tự chứng minh promotion problem; cần xem nhiều chu kỳ và age data.

Ví dụ áp lực evacuation:

```text
[gc] GC(57) To-space exhausted
[gc] GC(57) Pause Young (Concurrent Start) (G1 Evacuation Pause) ...
[gc] GC(58) Pause Full (G1 Compaction Pause) ...
```

Diễn giải: G1 không có đủ to-space trong evacuation; sau đó xuất hiện Full GC. Phải đọc log đầy đủ để xác định Full GC là recovery trực tiếp hay còn có sự kiện khác xen giữa.

### 7.4 Đọc xu hướng thay vì một dòng

Một chuỗi chẩn đoán tốt cần có ít nhất:

1. Nhiều young GC trong một khoảng thời gian.
2. Heap/region occupancy trước và sau từng GC.
3. Survivor age/tenuring threshold.
4. Old region growth và mixed collection behavior.
5. Free-region headroom trước pause có vấn đề.
6. Thời điểm to-space exhausted/evacuation failure và GC tiếp theo.

Chỉ nhìn pause duration hoặc heap used sau một lần GC không đủ để phân biệt ba loại áp lực.

## 8. Dùng JFR và jcmd để tìm nguồn

### 8.1 JFR allocation và GC events

Bắt đầu recording trong một khoảng workload đại diện:

```bash
jcmd <pid> JFR.start name=gc-pressure settings=profile duration=120s filename=gc-pressure.jfr
jfr summary gc-pressure.jfr
```

Xem event metadata trước khi chọn tên event:

```bash
jfr metadata gc-pressure.jfr
```

Một số event thường hữu ích nếu recording/JDK hỗ trợ:

```bash
jfr print --events jdk.ObjectAllocationSample,jdk.GarbageCollection,jdk.GCHeapSummary gc-pressure.jfr
```

Allocation sample giúp tìm method tạo nhiều object; GC events/heap summaries đặt mốc collection và occupancy. Sampling không phải phép đếm tuyệt đối mọi allocation, và profile settings có thể không bật mọi event chi tiết.

### 8.2 jcmd snapshot

```bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
jcmd <pid> VM.native_memory summary
```

`VM.native_memory` chỉ có thông tin hữu ích khi Native Memory Tracking được bật từ startup; nó không thay thế heap analysis. Dùng heap dump khi cần biết object graph/retained paths:

```bash
jcmd <pid> GC.heap_dump dumps/pressure.hprof
```

Heap dump có thể tạo pause và cần nhiều dung lượng. Không chụp dump lặp lại dày đặc trên production mà không cân nhắc tác động.

### 8.3 Ghép ba nguồn bằng chứng

| Nguồn | Trả lời câu hỏi |
|---|---|
| GC log | Khi nào GC xảy ra, pause bao lâu, heap/region thay đổi ra sao, có evacuation failure không? |
| JFR | Method nào cấp phát, allocation/GC events xuất hiện ở thời điểm nào, CPU/latency chịu ảnh hưởng ra sao? |
| Heap dump | Object nào còn sống, class nào chiếm retained heap và GC root nào giữ object? |

Không dùng JFR allocation sample để kết luận object đang được giữ; không dùng heap dump đơn lẻ để tính allocation rate; không dùng GC count riêng lẻ để kết luận leak.

## 9. Phân biệt ba loại áp lực qua dữ liệu

| Metric | Allocation pressure | Promotion pressure | Evacuation/to-space pressure |
|---|---|---|---|
| Young GC frequency | Thường tăng. | Có thể tăng hoặc không. | Có thể tăng trong giai đoạn heap căng. |
| Eden occupancy | Tăng nhanh giữa các young GC. | Không nhất thiết bất thường. | Có thể cao do headroom thấp. |
| Survivor/age | Nhiều object chết sớm nếu churn; survival ratio có thể thấp. | Age distribution cao hoặc threshold giảm. | Tỷ lệ object sống trong CSet có thể cao. |
| Old regions | Có thể ổn định. | Tăng nhanh sau young GC. | Free regions thấp; Old có thể gần đầy. |
| Post-GC live set | Thường ổn định nếu object tạm thời. | Có thể tăng nếu object sống lâu được promote. | Cao so với heap capacity, khó reclaim/evacuate. |
| Log đặc trưng | Young GC dày, Eden lấp nhanh. | Old growth, age/tenuring, marking/mixed timing. | `To-space exhausted`, evacuation failure, Full GC. |
| Hướng điều tra | Allocation hot spots, bytes/request, temporary objects. | Object lifetime, survivor age, cache/queue retention. | Live set, free-region reserve, promotion burst, heap sizing. |

Một ứng dụng có thể đồng thời gặp cả ba: allocation rate cao làm young GC dày; nhiều object sống sót làm promotion tăng; Old/free-region headroom thấp dẫn tới evacuation failure. Điều tra theo timeline để tìm chuỗi nguyên nhân, không ép mọi triệu chứng vào một nhãn duy nhất.

## 10. Quy trình điều tra một sự cố thực tế

### Bước 1: xác định workload và giới hạn

Ghi JDK/vendor/build, collector, `-Xms`, `-Xmx`, container memory limit, CPU quota, throughput, request mix và thời điểm bắt đầu sự cố. Kiểm tra heap có được sizing theo memory limit thực tế hay không.

### Bước 2: xác định allocation pressure

Thu JFR trong giai đoạn có vấn đề. Xếp hạng allocation hot spots, tính bytes/request và allocation rate. Xác định allocation burst có liên quan traffic, serialization, logging, cache miss hay batch size.

### Bước 3: xác định survival/promotion

Đọc age table, Survivor regions và Old regions qua nhiều young GC. Kiểm tra threshold có thay đổi, object nào sống lâu và Old occupancy có tăng nhanh không. Dùng heap dump để phân biệt working set hợp lệ với object bị giữ quá thời gian.

### Bước 4: xác định headroom evacuation

Theo dõi free regions, humongous regions, Old occupancy, marking cycle và mixed GC. Nếu có `To-space exhausted`, tìm trạng thái heap ngay trước pause đó và xác định lượng live data cần copy/promotion.

### Bước 5: tìm nguyên nhân ở application

Kiểm tra cache không giới hạn, queue backlog, request context, ThreadLocal, object graph lớn, batch size, payload humongous và lifecycle của session. GC không thể thu hồi object còn reachable.

### Bước 6: thay đổi một biến và đo lại

Ưu tiên thay đổi workload/retention trước khi chỉnh collector flag. Nếu heap capacity thực sự thiếu và container có headroom, thử tăng `-Xmx` trong giới hạn an toàn. Nếu marking bắt đầu quá muộn, thử điều chỉnh IHOP theo dữ liệu. Nếu to-space reserve không đủ, cân nhắc G1 reserve sau khi kiểm tra live set và heap budget.

### Bước 7: xác minh bằng cùng workload

So sánh allocation rate, GC count/pause, age table, Old/free regions, Full GC, throughput và p99 latency. Ghi lại cả cải thiện và chi phí mới, ví dụ heap/RSS tăng hoặc CPU dành cho GC tăng.

## 11. Các cấu hình G1 liên quan và giới hạn của tuning

### 11.1 Heap size: `-Xms` và `-Xmx`

`-Xmx` giới hạn Java heap tối đa; `-Xms` đặt heap ban đầu. Tăng heap có thể tạo thêm headroom cho live set, promotion và to-space. Tuy nhiên, nó không sửa leak, không giảm allocation rate và không tự loại bỏ object sống lâu.

Trong container, phải tính cả metaspace, code cache, thread stacks, direct buffers, JNI/native memory và memory khác. Không đặt `-Xmx` bằng toàn bộ container memory limit.

### 11.2 `-XX:G1ReservePercent`

Điều chỉnh tỷ lệ heap dành làm reserve cho G1. Tăng reserve có thể giảm rủi ro thiếu to-space, nhưng làm giảm phần heap có thể dùng cho ứng dụng. Chỉ thử khi log và region metrics cho thấy headroom evacuation là vấn đề; đánh giá lại `-Xmx`, live set và container budget cùng lúc.

### 11.3 `-XX:InitiatingHeapOccupancyPercent`

IHOP ảnh hưởng ngưỡng khởi động concurrent marking theo cơ chế/ergonomics của JDK. Nếu Old tăng quá nhanh và marking bắt đầu muộn, có thể cần đánh giá thời điểm bắt đầu cycle. G1 có adaptive IHOP trên các phiên bản hiện đại; giá trị cấu hình không phải lúc nào cũng là ngưỡng duy nhất runtime sử dụng.

Không hạ IHOP chỉ vì thấy Old cao ở một snapshot. Đo promotion rate, thời gian marking, mixed collection effectiveness và mức reclaim trước khi thay đổi.

### 11.4 `-XX:MaxTenuringThreshold`

Đặt giới hạn trên cho tuổi trước khi promote. G1 vẫn có thể chọn threshold thấp hơn dựa trên survivor target. Tăng flag không bảo đảm object ở Survivor lâu hơn; giảm flag có thể làm promotion sớm hơn và tăng Old pressure.

### 11.5 `-XX:MaxGCPauseMillis`

Đây là mục tiêu mềm cho ergonomics của G1, không phải SLA hoặc giới hạn pause cứng. G1 có thể điều chỉnh kích thước young generation và công việc GC để hướng tới mục tiêu, nhưng không bảo đảm mọi pause đều thấp hơn con số đó. Đặt mục tiêu quá tham vọng có thể tăng GC frequency hoặc ảnh hưởng throughput.

### 11.6 Quy tắc tuning

- Đọc GC log/JFR trước khi đổi flags.
- Xác định symptom là allocation, promotion, to-space hay humongous pressure.
- Chỉ đổi một nhóm biến mỗi lần và lưu baseline.
- Chạy workload đại diện đủ lâu để quan sát nhiều GC/mixed cycles.
- Kiểm tra container memory, CPU throttling và RSS sau khi tăng heap.
- Tránh dùng `System.gc()` làm cách vận hành thường xuyên để giữ heap thấp.
- Không copy flags giữa các JDK/collector mà không xác minh semantics.

## 12. Các collector khác: thuật ngữ không hoàn toàn giống nhau

| Collector | Cách hiểu tổng quát |
|---|---|
| G1 | Region-based; evacuation pause cần to-space; log có thể ghi `To-space exhausted`/evacuation failure. |
| Parallel GC | Young/Old generational; promotion failure có thể xảy ra khi Old không đủ chỗ cho object sống sót cần promote. |
| CMS (đã deprecated/removed trong các JDK hiện đại) | Có thuật ngữ `promotion failed` và `concurrent mode failure`; chỉ gặp trong runtime cũ. |
| ZGC | Concurrent relocation với cơ chế barrier/forwarding riêng; không diễn giải bằng G1 Survivor/Old region counts. |
| Shenandoah | Concurrent evacuation/compaction với cơ chế riêng; xem log và metrics của đúng phiên bản. |

Nếu dùng Parallel GC, promotion failure thường phản ánh Old không nhận đủ object promote. Với G1, to-space exhausted nói về vùng đích cho evacuation. Hai hiện tượng có thể cùng dẫn đến Full GC nhưng không phải một thuật ngữ đồng nghĩa.

## 13. Ví dụ diễn giải tình huống

### Tình huống A: Young GC dày nhưng live set ổn định

Service xử lý nhiều request nhỏ, tạo nhiều object tạm. Eden đầy mỗi vài giây, young pause ngắn, Old regions gần như không đổi, heap sau GC ổn định. JFR cho thấy allocation tập trung ở JSON parsing và response mapping.

Kết luận hợp lý: allocation churn cao. Xem bytes/request và CPU spent in GC; tối ưu object creation nếu chi phí có ý nghĩa. Không gọi đây là leak chỉ vì GC xảy ra thường xuyên.

### Tình huống B: Old tăng sau từng young GC

Một batch job giữ các object kết quả trong collection để dùng về sau. Age table có nhiều object sống qua nhiều vòng; tenuring threshold giảm; Old regions tăng. Mixed GC không thu hồi nhiều vì dữ liệu còn reachable.

Kết luận hợp lý: promotion pressure phản ánh lifetime/retention của workload. Kiểm tra batch retention và cache policy; nếu dữ liệu cần thiết, capacity phải phù hợp live set.

### Tình huống C: To-space exhausted sau burst

Một đợt traffic tăng làm allocation và survival cùng tăng. Old occupancy cao, free regions thấp, evacuation pause báo `To-space exhausted`, tiếp theo là Full GC và p99 latency tăng mạnh.

Kết luận hợp lý: thiếu evacuation headroom trong bối cảnh live set/promotion cao. Điều tra allocation burst, promotion, marking timing và heap capacity; không chỉ tăng pause target.

### Tình huống D: Humongous regions tăng

Ứng dụng serialize payload lớn thành `byte[]` nhiều MiB. Humongous region count tăng, đôi lúc cấp phát lớn kích hoạt GC dù tổng free heap có vẻ còn. Heap histogram chỉ ra nhiều array lớn từ một serializer.

Kết luận hợp lý: humongous allocation pressure. Xem streaming/chunking, giảm copy và giới hạn batch. Không gắn nhãn to-space failure nếu log không cho thấy evacuation failure.

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Young GC nhiều nghĩa là memory leak. | Có thể chỉ là allocation churn; xem post-GC live set và retained paths. |
| Mọi object sống sót đều bị promote ngay. | Object có thể sang Survivor và tiếp tục aging; promotion phụ thuộc age/space/collector policy. |
| `MaxTenuringThreshold` buộc object ở Survivor đến tuổi đó. | Đây là giới hạn trên; runtime có thể chọn threshold thấp hơn. |
| Old regions tăng luôn là leak. | Có thể là promotion hợp lệ; cần xem object graph và lifecycle. |
| To-space exhausted chỉ có nghĩa heap đã đạt đúng `-Xmx`. | Nó chỉ ra thiếu vùng đích cho evacuation; nguyên nhân có thể là live set, promotion, reserve hoặc timing. |
| Tăng `G1ReservePercent` luôn giải quyết được lỗi. | Reserve giảm vùng dùng cho ứng dụng và không sửa live set quá lớn hay leak. |
| Humongous allocation và evacuation failure là một. | Đây là hai dạng pressure khác nhau, dù có thể cùng làm heap căng. |
| Tăng heap luôn an toàn. | Cần headroom ở container/host cho native memory và process khác. |
| G1 pause target là hard maximum. | `MaxGCPauseMillis` là mục tiêu mềm cho ergonomics. |
| JFR allocation sample cho biết object còn sống. | Nó cho biết allocation được sample; heap dump mới cho biết retained object/root. |
| Đổi collector sẽ sửa reference leak. | Collector thu hồi object unreachable; nó không phá strong reference hợp lệ. |

## 15. Checklist chẩn đoán

### Allocation

- [ ] Young GC frequency có tăng theo traffic không?
- [ ] Allocation bytes/second và bytes/request là bao nhiêu?
- [ ] JFR chỉ ra method nào tạo nhiều object?
- [ ] Post-GC live set có ổn định không?

### Promotion

- [ ] Survivor regions và age distribution thay đổi thế nào?
- [ ] Tenuring threshold có giảm không?
- [ ] Old regions tăng sau những collection nào?
- [ ] Mixed collections có thu hồi Old regions đủ không?
- [ ] Object được promote có cần sống lâu theo nghiệp vụ không?

### Evacuation headroom

- [ ] Free regions còn bao nhiêu trước pause?
- [ ] Có `To-space exhausted` hoặc evacuation failure không?
- [ ] Old occupancy và live set so với `-Xmx` ra sao?
- [ ] Humongous regions/allocation có tăng không?
- [ ] Full GC xuất hiện sau failure hay do nguyên nhân khác?

### Xác minh thay đổi

- [ ] Cùng JDK, collector, flags và workload khi so sánh.
- [ ] Đo throughput, p95/p99 latency, GC pause và GC CPU.
- [ ] Theo dõi live heap, Old/free regions và class histogram.
- [ ] Kiểm tra RSS/container memory sau khi đổi heap/reserve.
- [ ] Lưu GC log, JFR và cấu hình trước/sau.

## 16. Những điểm cần ghi nhớ

- Allocation pressure là tốc độ tạo object; young GC dày có thể chỉ phản ánh allocation churn.
- Promotion pressure xảy ra khi nhiều object sống sót và được chuyển vào Old; age table, tenuring threshold và Old regions giúp nhận diện.
- G1 evacuation cần to-space để copy object sống từ collection set sang region đích.
- `To-space exhausted`/evacuation failure là dấu hiệu thiếu headroom di chuyển, có thể kéo theo pause dài hoặc Full GC.
- G1 reserve giúp giữ headroom nhưng không thay thế capacity planning và không sửa memory leak.
- G1 có thể hạ tenuring threshold dưới `MaxTenuringThreshold` để giữ Survivor trong mục tiêu.
- Humongous objects chiếm các region liền kề và tạo một dạng allocation pressure riêng.
- GC log cho biết region/phase/pause; JFR tìm allocation source; heap dump tìm retained objects và GC roots.
- Tăng heap, đổi IHOP, reserve hoặc tenuring flags chỉ nên thực hiện sau khi xác định đúng symptom và kiểm tra container budget.
- Promotion failure của Parallel GC, to-space exhaustion của G1 và relocation behavior của ZGC/Shenandoah không phải các thuật ngữ thay thế cho nhau.

Khi điều tra GC pressure, hãy nối timeline allocation → survival → promotion → free-region headroom → evacuation result. Nếu chỉ Eden lấp nhanh nhưng live set ổn định, tập trung vào allocation churn. Nếu Old tăng qua nhiều chu kỳ, tìm object sống lâu và thời điểm marking/mixed collection. Nếu G1 báo thiếu to-space, kiểm tra live set, promotion burst, reserve, humongous regions và heap capacity trước khi chỉnh flag. Cách đọc theo chuỗi này giúp chọn đúng điểm can thiệp và chứng minh thay đổi bằng cùng một workload.
