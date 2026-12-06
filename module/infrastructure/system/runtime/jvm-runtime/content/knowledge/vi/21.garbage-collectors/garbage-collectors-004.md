# G1 với region, tập vùng thu gom và mục tiêu khoảng dừng

Garbage-First Garbage Collector (G1) chia Java heap thành nhiều vùng nhỏ có kích thước bằng nhau gọi là **region**. Thay vì coi young generation và old generation là hai vùng địa chỉ liên tục, G1 gán vai trò Eden, Survivor, Old, Humongous hoặc Free cho các region và có thể thay đổi vai trò của chúng qua các chu kỳ thu gom.

Trong một lần thu gom, G1 chọn một tập region gọi là **collection set (CSet)**. Collector dừng các Java thread trong một pause, xác định object còn sống trong các region được chọn, di chuyển object đó sang region đích và thu hồi region nguồn. G1 ưu tiên những region có nhiều rác để thu được nhiều bộ nhớ với chi phí di chuyển thấp.

G1 cũng có các chu kỳ đánh dấu concurrent để xác định object sống trong old generation và chọn region phù hợp cho các mixed collection tiếp theo. Mục tiêu khoảng dừng cấu hình bằng **-XX:MaxGCPauseMillis** là một mục tiêu mềm cho thuật toán chọn kích thước và nội dung CSet; đây không phải cam kết mọi pause đều nằm dưới giới hạn đó.

Bài học thuộc chương **Các bộ thu gom** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào cấu trúc region, cách chọn CSet, remembered sets, concurrent marking, evacuation và cách đọc GC log để hiểu pause time của G1.

## 1. G1 hoạt động theo region

### 1.1 Heap được chia thành các vùng bằng nhau

G1 chia heap thành một tập region có kích thước bằng nhau. Trong HotSpot, region size thường là lũy thừa của 2 và được chọn theo dung lượng heap, trong phạm vi phổ biến từ 1 MiB đến 32 MiB. Có thể xem cấu hình thực tế qua GC log hoặc thông tin heap của JVM.

Ví dụ minh họa heap 4 GiB với region size 2 MiB sẽ có khoảng 2.048 region:

~~~text
G1 heap
+------------------------------------------------------+
| R0 | R1 | R2 | R3 | R4 | R5 | ... | R2047            |
+------------------------------------------------------+
  mỗi region có cùng kích thước
~~~

Region là đơn vị quản lý và thu gom quan trọng của G1. Khi một region được thu gom, G1 có thể copy các object sống sang region khác rồi giải phóng toàn bộ region nguồn. Cách tổ chức này giúp collector chọn vùng thu gom theo hiệu quả dự kiến thay vì phải thu gom toàn bộ old generation mỗi lần.

### 1.2 Vai trò của region có thể thay đổi

Region không được chia cứng thành một dải young và một dải old cố định. Một region có thể lần lượt được sử dụng làm Eden, Survivor, Old hoặc trở thành Free sau khi được thu gom.

| Loại region | Vai trò |
|---|---|
| Free | Chưa chứa object đang sử dụng; có thể cấp phát hoặc làm vùng đích evacuation. |
| Eden | Nơi cấp phát phần lớn object mới trong young generation. |
| Survivor | Giữ object sống sót qua young collection và chưa được promote. |
| Old | Giữ object được promote hoặc object được cấp phát/đưa vào old theo quy tắc collector. |
| Humongous | Dành cho object rất lớn, chiếm ít nhất khoảng một nửa region. |

Các loại trên mô tả vai trò trong heap; cách hiển thị chi tiết phụ thuộc phiên bản JDK và GC log.

### 1.3 Region size ảnh hưởng tới cách quản lý object lớn

Object nhỏ thường được cấp phát trong Eden. Object sống lâu có thể chuyển qua Survivor rồi được promote sang Old. Object có kích thước từ khoảng một nửa region trở lên được G1 xem là humongous object và cấp phát theo cơ chế riêng trong một hoặc nhiều humongous regions liên tiếp.

Ví dụ với region size 4 MiB, object có kích thước xấp xỉ 2 MiB trở lên có thể đi theo đường humongous allocation. Ngưỡng thực tế dựa trên kích thước object và quy tắc của JVM, không phải chỉ kích thước payload do ứng dụng khai báo.

Humongous allocation có thể cần nhiều region liên tiếp và làm tăng áp lực lên free regions. Một heap còn đủ tổng số byte trống nhưng không có đủ vùng liên tiếp vẫn có thể gặp khó khăn khi cấp phát object rất lớn.

## 2. Young generation và old generation trong G1

### 2.1 Young generation là tập region

Young generation gồm các region Eden và Survivor. G1 điều chỉnh số region young theo allocation rate, khả năng thu gom và mục tiêu pause.

Luồng phổ biến:

1. Object mới được cấp phát trong Eden.
2. Khi young collection xảy ra, G1 xác định object còn sống.
3. Object sống được copy sang Survivor hoặc promote sang Old tùy tuổi và chính sách.
4. Các Eden/Survivor region nguồn được thu hồi sau evacuation thành công.
5. Region được giải phóng trở lại Free list.

Young collection là stop-the-world pause: các Java application thread tạm dừng trong lúc G1 thực hiện công việc evacuation.

### 2.2 Object sống sót và promotion

Object có lifetime ngắn thường bị thu hồi trong young collection đầu tiên mà chúng không còn reachable. Object sống qua nhiều collection có thể được giữ ở Survivor hoặc promote sang Old.

Promotion rate cao có thể làm old occupancy tăng nhanh. Nếu old generation không được thu gom đủ sớm, G1 có thể thiếu vùng đích hoặc phải thực hiện Full GC.

Khi điều tra, cần xem:

- Số byte cấp phát mỗi giây.
- Tỷ lệ object sống qua young collection.
- Survivor/old region occupancy.
- Promotion rate.
- Live set sau GC.

Không nên chỉ tăng young generation để giảm tần suất young GC. Young region lớn hơn có thể làm pause dài hơn và thay đổi lượng object sống sót được promote.

### 2.3 Old generation không phải một dải địa chỉ cố định

Old generation của G1 là tập các region được phân loại Old. G1 có thể chọn một phần các region này vào CSet trong mixed collection. Region Old còn lại tiếp tục giữ object sống và có thể được xem xét trong các chu kỳ sau.

Điều này cho phép G1 thu hồi old space từng phần thay vì phải thu gom toàn bộ old generation trong mỗi chu kỳ.

## 3. Collection Set (CSet)

### 3.1 CSet là gì?

Collection Set là tập region G1 chọn để thu gom trong một pause. Trong pause, G1 tìm object sống trong các region này, copy chúng sang region đích và sau đó thu hồi các region nguồn.

Chi phí của một pause phụ thuộc nhiều yếu tố:

- Số region trong CSet.
- Số byte object còn sống phải copy.
- Số reference từ bên ngoài trỏ vào các region được chọn.
- Chi phí quét remembered sets.
- Số root/reference cần xử lý.
- Tốc độ copy và khả năng cấp phát region đích.

Vì vậy, số region trong CSet không phải yếu tố duy nhất quyết định pause duration.

### 3.2 Young-only collection

Trong young-only collection, CSet chứa các Eden và Survivor region thuộc young generation. G1 thu gom object tạm thời và duy trì survivor/promotion behavior.

Một dòng GC log có thể có dạng:

~~~text
[gc] GC(12) Pause Young (Normal) (G1 Evacuation Pause) 1024M->420M(4096M) 18.5ms
~~~

Đây là ví dụ minh họa, không phải format cố định cho mọi JDK. Nó cho biết một young pause đã xảy ra; phần occupancy và thời gian cần được đọc theo format log của phiên bản runtime.

### 3.3 Mixed collection

Sau khi concurrent marking xác định old region nào có thể thu hồi, G1 có thể thực hiện mixed collection. CSet của mixed collection gồm young regions và một số old regions được chọn.

G1 thường ưu tiên region có lượng rác lớn so với chi phí xử lý. Một old region có nhiều object sống cần copy có thể kém hấp dẫn hơn region có nhiều rác và ít object sống.

~~~text
Mixed collection set
+-----------------------------------------------+
| Eden regions | Survivor regions | Selected Old |
+-----------------------------------------------+
        evacuate live objects to destination
        reclaim source regions after success
~~~

Mixed collection không nhất thiết thu gom mọi old region trong một lần. G1 có thể chia công việc qua nhiều mixed pause để cân bằng lượng bộ nhớ thu hồi và thời gian dừng.

### 3.4 CSet selection là quyết định theo chi phí và mục tiêu

G1 ước lượng chi phí xử lý region dựa trên thông tin lịch sử và trạng thái heap. Collector chọn CSet trong giới hạn thời gian dự kiến, đồng thời cố gắng thu hồi đủ không gian để ứng dụng tiếp tục cấp phát.

Nếu đặt pause target quá thấp, G1 có thể chọn ít region hơn mỗi pause. Điều này có thể làm tăng số lần collection, kéo dài chuỗi mixed collection hoặc khiến old space được thu hồi chậm hơn. Mục tiêu pause cần cân bằng với throughput và nhu cầu reclaim.

## 4. Remembered sets và card table

### 4.1 Vì sao G1 cần remembered set?

Khi G1 chỉ thu gom một số region, collector cần biết những object bên ngoài CSet nào có reference trỏ vào object trong CSet. Nếu phải quét toàn bộ heap để tìm mọi incoming reference ở mỗi pause, chi phí sẽ rất lớn.

G1 duy trì remembered set (RSet) cho region để ghi nhận các reference từ vùng khác trỏ vào region đó. Nhờ vậy, khi thu gom một region, G1 có thể tìm các incoming reference cần xét mà không quét toàn bộ heap.

~~~text
Region A (outside CSet)       Region B (in CSet)
+--------------------+       +------------------+
| object A1 ---------|------>| object B1        |
| object A2          |       | object B2        |
+--------------------+       +------------------+
       remembered set of B records incoming reference
~~~

### 4.2 Card table và write barrier

G1 dùng card table cùng write barrier để theo dõi vùng heap có thể chứa reference thay đổi. Khi ứng dụng ghi reference, barrier ghi nhận card cần xử lý. Các refinement thread có thể xử lý thông tin dirty card và cập nhật remembered sets.

Chi tiết nội bộ thay đổi theo JDK, nhưng ý nghĩa vận hành là: ghi reference giữa các region tạo công việc phụ cho collector. RSet scanning và refinement có thể ảnh hưởng pause time, CPU overhead và concurrent work.

### 4.3 RSet có chi phí

Remembered sets giúp thu gom một phần heap hiệu quả nhưng không miễn phí:

- Ghi reference có thể cần write barrier.
- Dirty cards cần được xử lý.
- RSet chiếm memory.
- Pause phải quét các entry liên quan tới CSet.
- RSet lớn hoặc nhiều cross-region references có thể tăng chi phí.

Một workload có object graph tham chiếu chéo dày đặc giữa nhiều region có thể làm GC tốn nhiều thời gian xử lý reference. Vì vậy, tối ưu object graph và allocation pattern đôi khi cải thiện GC tốt hơn việc chỉ tăng heap.

## 5. Concurrent marking và chu kỳ mixed collection

### 5.1 Mục đích của concurrent marking

Young collection có thể thu gom object ngắn hạn, nhưng G1 cần biết old region nào có nhiều rác để chọn cho mixed collection. Concurrent marking đánh dấu object sống trong heap trong khi ứng dụng vẫn tiếp tục chạy phần lớn thời gian.

Chu kỳ marking cho G1 thông tin về live data trong old generation và hỗ trợ quyết định reclaim region.

### 5.2 Các pha khái quát

Một chu kỳ marking G1 thường gồm các pha:

1. **Initial Mark:** đánh dấu các root ban đầu; thường được thực hiện cùng một young pause có vai trò concurrent start.
2. **Root Region Scan:** quét các root region liên quan tới survivor trong khi ứng dụng có thể tiếp tục chạy.
3. **Concurrent Mark:** duyệt object graph và đánh dấu object sống concurrent với ứng dụng.
4. **Remark:** hoàn tất marking với một pause stop-the-world.
5. **Cleanup:** hoàn tất một số công việc thống kê/thu hồi region rỗng và chuẩn bị cho mixed collections.

Tên pha và cách thể hiện log có thể khác giữa các phiên bản. Concurrent marking không có nghĩa toàn bộ GC diễn ra concurrent; các pha quan trọng vẫn có stop-the-world pause.

### 5.3 SATB: Snapshot-at-the-Beginning

G1 sử dụng biến thể marking theo Snapshot-at-the-Beginning (SATB). Ý tưởng là giữ một snapshot logic về object graph tại thời điểm bắt đầu marking. Write barrier ghi nhận reference bị ghi đè để marker không bỏ sót object cần được xem là sống trong snapshot.

SATB giúp marking concurrent trong khi ứng dụng thay đổi reference. Nó cũng tạo một lượng công việc barrier/buffer cần được xử lý trong các pha marking và remark.

### 5.4 Từ marking tới mixed collection

Sau khi marking hoàn tất, G1 có thể xác định old region nào có thể thu hồi và ước lượng lợi ích/chi phí. Collector sau đó thực hiện một chuỗi mixed collections, mỗi pause thu gom young regions cùng một tập con old regions.

Không phải cứ marking xong là mọi old region lập tức được thu gom. G1 còn phải xét pause budget, reclaimable space, region state và nhu cầu cấp phát của ứng dụng.

## 6. Evacuation: di chuyển object sống

### 6.1 Vì sao phải copy object?

G1 thu hồi region bằng cách copy object còn sống sang region đích. Sau khi tất cả object sống đã được chuyển và reference được cập nhật, region nguồn có thể được giải phóng nguyên khối.

~~~text
Source region                 Destination region
+--------------------+        +--------------------+
| live object A      | -----> | live object A      |
| garbage            |        | live object B      |
| live object B      | -----> |                    |
+--------------------+        +--------------------+
       source region becomes free after successful evacuation
~~~

### 6.2 Evacuation cần free regions

Collector cần đủ region đích để chứa object sống được copy. G1 phải giữ một phần heap làm reserve/headroom. Nếu free regions không đủ, evacuation có thể thất bại hoặc collector phải thực hiện recovery/Full GC.

Các dấu hiệu trong log có thể gồm:

- Evacuation Failure.
- To-space exhausted.
- Full GC sau một hoặc nhiều pause.
- Old occupancy cao sau GC.

Khi thấy các dấu hiệu này, cần xem live set, promotion rate, humongous allocation, heap headroom và reserve. Chỉ tăng số GC worker không giải quyết được tình trạng không đủ vùng đích.

### 6.3 G1ReservePercent

HotSpot có flag **-XX:G1ReservePercent** để dành một phần heap làm reserve nhằm giảm rủi ro evacuation failure. Giá trị mặc định có thể thay đổi theo phiên bản/vendor; hãy kiểm tra bằng PrintFlagsFinal.

Tăng reserve có thể giúp collector có thêm vùng trống cho evacuation nhưng làm giảm phần heap mà ứng dụng có thể dùng cho object. Nếu live set đã quá sát Xmx, tăng reserve không tự tạo thêm RAM và có thể làm allocation pressure xuất hiện sớm hơn.

## 7. Humongous objects và áp lực lên region

### 7.1 Cơ chế humongous allocation

G1 phân loại object có kích thước ít nhất khoảng một nửa region là humongous. Object được đặt trong một chuỗi humongous regions liền nhau. Phần cuối của chuỗi có thể còn khoảng trống không sử dụng hết.

Ví dụ:

~~~text
Humongous object needs 3 regions
+-----------+-----------+-----------+
| object    | object    | object    |
| continued | continued | tail      |
+-----------+-----------+-----------+
~~~

### 7.2 Vì sao object lớn có thể gây vấn đề?

- Cần đủ số region liên tiếp.
- Có thể để lại phần trống không dùng được trong region cuối.
- Tăng áp lực lên free regions.
- Có thể thúc đẩy chu kỳ marking/GC sớm hơn.
- Nhiều object lớn tồn tại lâu có thể chiếm old/humongous regions đáng kể.

### 7.3 Hướng xử lý

- Đo kích thước và lifetime của byte array/buffer lớn.
- Tránh tạo nhiều bản copy payload lớn.
- Dùng streaming hoặc chunking nếu protocol cho phép.
- Giới hạn số payload lớn đang xử lý đồng thời.
- Theo dõi humongous region count và GC log.
- Chỉ thay đổi region size sau khi benchmark; region lớn hơn thay đổi ngưỡng humongous và kích thước quản lý của heap.

## 8. Mục tiêu khoảng dừng MaxGCPauseMillis

### 8.1 Đây là mục tiêu mềm

Cấu hình:

~~~bash
-XX:MaxGCPauseMillis=200
~~~

đặt mục tiêu pause time cho G1. JVM dùng mục tiêu này để điều chỉnh young generation size, chọn CSet và cân bằng công việc GC. Đây là mục tiêu ergonomics, không phải hard real-time deadline hoặc SLA guarantee.

Một pause vẫn có thể vượt target khi:

- Live data cần copy nhiều.
- RSet scanning tốn thời gian.
- Allocation burst lớn.
- Heap gần đầy hoặc thiếu evacuation reserve.
- CPU quota/throttling làm GC worker chậm.
- Concurrent marking hoặc refinement không theo kịp.
- Humongous allocation hoặc promotion tạo áp lực bất thường.

### 8.2 Target thấp hơn không luôn tốt hơn

Giảm target có thể khiến G1 chọn CSet nhỏ hơn hoặc giảm lượng young allocation space. Kết quả có thể là:

- Pause mỗi lần ngắn hơn.
- GC xảy ra thường xuyên hơn.
- CPU overhead tổng tăng.
- Throughput ứng dụng giảm.
- Mixed collections cần nhiều pause hơn để reclaim old space.
- Old occupancy có thể tăng nếu tốc độ reclaim không theo kịp allocation.

Tăng target có thể giúp G1 thu gom nhiều hơn mỗi pause và giảm tần suất, nhưng mỗi pause có thể dài hơn. Cần cân bằng latency với throughput.

### 8.3 Pause time có nhiều thành phần

Một pause G1 có thể bao gồm:

- Root scanning.
- Remembered set scanning.
- Object copying/evacuation.
- Reference processing.
- Code root scanning.
- Other/termination/worker synchronization.

Thời gian tổng không chỉ phụ thuộc số byte được thu gom. Hãy đọc GC phase logs để tìm pha chiếm nhiều thời gian thay vì chỉ nhìn một con số pause tổng.

## 9. Các flags G1 thường gặp

| Flag | Vai trò |
|---|---|
| -XX:+UseG1GC | Chọn G1 collector trên HotSpot hỗ trợ. |
| -XX:MaxGCPauseMillis | Mục tiêu pause mềm dùng cho ergonomics. |
| -XX:G1HeapRegionSize | Điều chỉnh region size; thường để JVM chọn tự động trừ khi có lý do đo được. |
| -XX:G1ReservePercent | Tỷ lệ reserve để hỗ trợ evacuation. |
| -XX:InitiatingHeapOccupancyPercent | Ngưỡng occupancy liên quan khởi động marking trong các cấu hình/phiên bản tương ứng. |
| -XX:G1MixedGCCountTarget | Mục tiêu số mixed collections để xử lý các candidate old regions. |
| -XX:G1HeapWastePercent | Mức heap waste cho phép trước khi G1 dừng mixed collection theo chính sách. |

Flag có thể thay đổi tên, default, khả năng hỗ trợ hoặc vai trò qua các phiên bản JDK. Một số cơ chế như adaptive IHOP tự điều chỉnh thời điểm bắt đầu marking; vì vậy không nên hiểu InitiatingHeapOccupancyPercent là ngưỡng cố định có cùng ý nghĩa trong mọi runtime.

Kiểm tra flags thực tế:

~~~bash
java -XX:+PrintFlagsFinal -version
jcmd <pid> VM.flags
~~~

Không thay nhiều flag cùng lúc. Thay đổi một biến, chạy lại workload đại diện và so sánh pause distribution, throughput, allocation rate, heap occupancy và CPU overhead.

## 10. Bật và đọc G1 GC logs

### 10.1 Unified logging trên JDK 9+

Ví dụ:

~~~bash
java -Xlog:gc*,gc+heap=info,gc+ergo=debug,gc+phases=debug:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

Tag và mức log có thể khác theo JDK. Dùng java -Xlog:help để xem các tag có sẵn. Mức debug/trace có thể tạo log lớn và thêm overhead; chỉ bật đủ chi tiết cho thời gian điều tra.

### 10.2 Những thông tin cần tìm

- Young, mixed và Full GC frequency.
- Pause duration và percentile của pause.
- Heap occupancy trước/sau GC.
- Eden/Survivor/Old/Humongous region counts.
- Concurrent marking start/end và thời lượng.
- RSet scanning, refinement và evacuation phases.
- Promotion rate và old occupancy.
- Evacuation failure/to-space exhausted.
- Humongous allocation và reclaim.
- CPU time/worker time nếu log cung cấp.

### 10.3 Ví dụ young và mixed pause

~~~text
[gc] GC(21) Pause Young (Normal) (G1 Evacuation Pause) 1800M->900M(4096M) 22.0ms
[gc] GC(34) Pause Young (Mixed) (G1 Evacuation Pause) 2500M->1500M(4096M) 48.0ms
~~~

Các dòng trên chỉ là ví dụ rút gọn. Dòng thứ nhất là young-only pause; dòng thứ hai là mixed pause có thêm old regions trong CSet. Cần đọc thêm phase details và region statistics để hiểu vì sao pause khác nhau.

### 10.4 Full GC là tín hiệu cần điều tra

Full GC thường là stop-the-world và có thể compact heap. Nếu xuất hiện lặp lại, kiểm tra:

- Old/live occupancy sau Full GC.
- Evacuation failure hoặc to-space exhaustion trước đó.
- Allocation/promotion rate.
- Humongous regions.
- Heap max và container memory budget.
- Concurrent marking có khởi động đủ sớm không.

Tăng Xmx có thể giúp nếu live set hợp lệ nhưng thiếu headroom; nếu live set tăng liên tục do retention/leak, tăng heap chỉ kéo dài thời gian trước khi vấn đề quay lại.

## 11. Ví dụ phân tích một tình huống G1

Một service có cấu hình:

~~~bash
-XX:+UseG1GC
-Xms4g
-Xmx4g
-XX:MaxGCPauseMillis=150
~~~

Sau một đợt traffic, log cho thấy:

- Young pause xuất hiện dày hơn.
- Old occupancy tăng qua nhiều chu kỳ.
- Concurrent marking bắt đầu nhưng mixed collection thu hồi old space chậm.
- Một số pause có RSet scanning cao.
- Cuối cùng xuất hiện evacuation failure.

Không nên kết luận ngay rằng pause target 150 ms quá thấp. Cần điều tra theo thứ tự:

1. Xem live set sau GC có tăng không.
2. Đo allocation rate và promotion rate trong traffic spike.
3. Xem old region nào có reclaimable bytes và mixed collection có chọn được không.
4. Kiểm tra RSet scan/refinement time để xác định chi phí cross-region references.
5. Kiểm tra humongous allocation và free region count.
6. Xem CPU throttling có làm marking/refinement/evacuation chậm không.
7. Xác nhận reserve/headroom so với lượng object sống cần copy.
8. Sau đó mới thử điều chỉnh pause target, heap size, reserve hoặc allocation pattern.

Nếu live set ổn định nhưng allocation burst quá cao, giảm object churn hoặc giới hạn concurrency có thể hiệu quả hơn tăng heap. Nếu old occupancy tăng sau mỗi Full GC, điều tra retention/leak.

## 12. Quy trình tuning G1

1. **Xác nhận collector và JDK:** ghi vendor/version, flags và container limits.
2. **Thiết lập baseline:** bật GC logs với đủ thông tin heap, phases và ergonomics.
3. **Đo workload:** thu thập throughput, p95/p99 latency, allocation rate, live set và CPU usage.
4. **Phân loại pause:** young-only, mixed, remark, cleanup hay Full GC.
5. **Đọc phase breakdown:** xác định root scan, RSet scan, object copy hay worker imbalance chiếm thời gian.
6. **Kiểm tra region pressure:** Eden/Survivor/Old/Humongous và free regions.
7. **Kiểm tra marking:** chu kỳ có bắt đầu đủ sớm và hoàn thành trước khi old space thiếu chỗ không.
8. **Kiểm tra evacuation reserve:** tìm evacuation failure/to-space exhausted.
9. **Điều chỉnh một biến:** pause target, heap headroom, reserve hoặc allocation pattern theo giả thuyết.
10. **Chạy lại cùng workload:** so sánh pause distribution, throughput, CPU và heap after GC.
11. **Kiểm tra peak và steady state:** không chỉ benchmark warm-up ngắn.
12. **Lưu baseline:** giữ log, JDK, flags, container settings và workload để so sánh.

## 13. Khi nào cần tối ưu ứng dụng thay vì flags?

G1 chịu ảnh hưởng mạnh bởi allocation và object graph. Trước khi thêm flags, hãy kiểm tra:

- Tạo object trung gian quá nhiều trong hot path.
- Payload lớn bị copy nhiều lần.
- Cache giữ object quá lâu.
- Queue/backlog không có giới hạn.
- Collection resize liên tục.
- Object graph có nhiều reference cross-region.
- Concurrency cao làm tăng promotion và live set đồng thời.
- ThreadLocal hoặc static reference giữ object ngoài dự kiến.

Giảm allocation rate, rút ngắn lifetime, giới hạn queue/cache và xử lý payload theo streaming có thể cải thiện cả pause lẫn throughput.

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| G1 có một young area và old area liên tục như collector truyền thống. | G1 dùng các region có vai trò Eden, Survivor, Old và có thể thay đổi vai trò. |
| Một pause luôn thu gom toàn bộ young và old generation. | Young-only pause thu gom young regions; mixed pause thêm một tập con old regions. |
| CSet chỉ gồm region có rác. | CSet gồm các region được chọn; object sống trong đó phải được evacuation. |
| Region có nhiều rác luôn được chọn trước. | G1 cân nhắc reclaimable bytes, chi phí xử lý và pause budget. |
| Remembered set là miễn phí. | RSet/write barrier/refinement tiêu thụ CPU và memory, đồng thời ảnh hưởng pause. |
| Concurrent marking không dừng application thread. | Một số pha marking concurrent, nhưng initial mark/remark và các collection pause vẫn STW. |
| MaxGCPauseMillis là hard limit. | Đây là mục tiêu mềm cho ergonomics, không phải deadline được bảo đảm. |
| Giảm pause target luôn cải thiện latency tổng thể. | Có thể tăng tần suất GC, giảm throughput và làm reclaim chậm. |
| Evacuation failure chỉ cần thêm GC worker. | Nguyên nhân có thể là thiếu free destination regions/headroom hoặc live set quá lớn. |
| Heap còn đủ tổng free bytes thì humongous allocation luôn thành công. | Humongous allocation cần chuỗi region liên tiếp đủ lớn. |
| Full GC luôn chứng minh memory leak. | Có thể do thiếu headroom, promotion pressure hoặc collector không theo kịp; cần xem live set sau GC. |
| Tăng Xmx luôn là cách tốt nhất để giảm pause. | Heap lớn hơn có thể giảm tần suất nhưng tăng footprint và không sửa retention/allocation problem. |

## 15. Checklist vận hành G1

- Xác nhận JVM đang dùng G1 và ghi lại JDK vendor/version.
- Ghi region size và heap max thực tế.
- Theo dõi young, mixed và Full GC frequency.
- Theo dõi pause p50/p95/p99, không chỉ pause trung bình.
- Đọc heap occupancy trước/sau GC và xu hướng live set.
- Theo dõi Eden, Survivor, Old, Humongous và Free regions.
- Đọc concurrent marking cycle và thời điểm bắt đầu.
- Đọc RSet scan/refinement và evacuation phase time.
- Kiểm tra promotion rate và old region reclaim.
- Điều tra evacuation failure/to-space exhausted.
- Theo dõi humongous allocations và object payload lớn.
- Đối chiếu CPU quota/throttling với GC worker time.
- Không coi MaxGCPauseMillis là hard guarantee.
- Thay một flag mỗi lần và benchmark cùng workload.
- Điều tra retention/allocation trước khi chỉ tăng heap.

## 16. Những điểm cần ghi nhớ

- G1 chia heap thành region có kích thước bằng nhau; region có thể mang vai trò Eden, Survivor, Old, Humongous hoặc Free.
- Collection Set là tập region được chọn cho một pause; G1 evacuation object sống rồi thu hồi region nguồn.
- Young-only collection thu gom young regions; mixed collection kết hợp young regions với một tập con old regions.
- Remembered sets ghi nhận incoming references để G1 thu gom region mà không phải quét toàn bộ heap; card table/write barrier/refinement có chi phí.
- Concurrent marking xác định old region có thể reclaim; G1 dùng SATB và vẫn có các pha STW như initial mark, remark và evacuation pauses.
- Humongous object chiếm ít nhất khoảng nửa region và cần các region liên tiếp; payload lớn có thể tạo áp lực dù heap còn free bytes tổng thể.
- Evacuation cần destination regions và headroom; thiếu vùng đích có thể dẫn tới evacuation failure hoặc Full GC.
- MaxGCPauseMillis là mục tiêu mềm dùng cho ergonomics, không phải giới hạn pause được bảo đảm.
- Pause time phụ thuộc số region, live bytes, RSet scanning, roots, worker throughput và CPU quota.
- Tuning G1 cần kết hợp GC logs, phase breakdown, allocation/live-set metrics, container CPU data và workload đại diện.
