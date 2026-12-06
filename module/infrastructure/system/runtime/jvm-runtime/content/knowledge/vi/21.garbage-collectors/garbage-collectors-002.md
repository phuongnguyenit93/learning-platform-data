# Serial GC và đặc điểm của tác vụ thu gom đơn luồng

Serial GC là bộ thu gom rác của HotSpot thực hiện công việc thu gom bằng một GC worker tại một thời điểm. Khi một chu kỳ collection cần xử lý heap, các application thread liên quan phải dừng để collector làm việc. Ở thế hệ trẻ, Serial GC thường dùng thuật toán sao chép object còn sống sang Survivor space hoặc promotion lên Old Generation. Khi thu gom thế hệ già/toàn heap, collector đánh dấu object còn sống rồi nén chúng để giảm phân mảnh.

Đặc điểm đơn luồng giúp Serial GC có mô hình thực thi gọn, ít chi phí điều phối worker và footprint runtime tương đối nhỏ. Đổi lại, công việc GC không được chia song song qua nhiều core. Khi heap lớn, allocation rate cao hoặc số object sống nhiều, một GC worker có thể cần thời gian đáng kể để hoàn tất collection, làm tăng pause và giảm throughput của ứng dụng.

Serial GC phù hợp với một số ứng dụng nhỏ, workload nhẹ, môi trường giới hạn CPU hoặc nơi footprint đơn giản quan trọng hơn khả năng mở rộng của GC. Để quyết định có nên dùng nó hay không, cần đo thời gian pause, tần suất collection, allocation rate, live set, CPU và độ trễ ứng dụng thay vì chỉ dựa vào tên collector hoặc kích thước heap.

Bài học này giải thích cách Serial GC tổ chức các thế hệ, cách một tác vụ thu gom đơn luồng xử lý object, vì sao collection thường là stop-the-world, cách đọc GC log và cách xác định Serial GC có phù hợp với workload hay không.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích Serial GC và ý nghĩa của việc thu gom bằng một GC worker.
2. Phân biệt số lượng application thread với số luồng GC.
3. Mô tả cấu trúc generational heap và vai trò của Eden, Survivor, Old Generation.
4. Giải thích cách young collection sao chép object còn sống và promotion.
5. Mô tả quy trình mark-compact trong old/full collection ở mức khái niệm.
6. Giải thích stop-the-world và tác động của nó tới latency.
7. Nhận diện các yếu tố làm Serial GC pause dài hoặc collection diễn ra thường xuyên.
8. Bật và đọc GC log để đánh giá young GC, full GC, heap occupancy và thời gian pause.
9. Dùng JFR, jcmd, jstat và heap metrics để bổ sung dữ liệu điều tra.
10. Chọn workload phù hợp hoặc nhận biết khi nào cần đánh giá collector khác.

## 1. Serial GC là gì?

### 1.1. Một collector worker thực hiện công việc thu gom

Serial GC là collector đơn luồng trong HotSpot. Công việc GC được thực hiện bởi một GC worker thay vì chia thành nhiều worker chạy song song như các parallel collector.

Ứng dụng vẫn có thể tạo nhiều application thread. Từ "Serial" mô tả cách collector thực hiện công việc thu gom, không có nghĩa chương trình Java chỉ được chạy một thread.

Trong các pha stop-the-world của Serial GC, các application thread liên quan dừng lại và GC worker xử lý collection. Khi collection hoàn tất, JVM cho application thread tiếp tục.

~~~text
Application threads:  RUNNING ---- STOPPED ---------------- RUNNING
                                      |
                                      v
GC worker:                         COLLECT
                                 (một worker)
~~~

### 1.2. Vì sao có collector đơn luồng?

Một collector song song cần tạo và điều phối nhiều worker, chia vùng công việc, đồng bộ kết quả và kết hợp trạng thái. Những chi phí đó có thể không đáng với heap nhỏ hoặc workload ít allocation.

Serial GC giảm độ phức tạp của việc phối hợp worker. Trên máy có ít CPU hoặc ứng dụng không cần throughput cao, mô hình đơn giản này có thể đem lại hành vi dễ dự đoán và footprint nhỏ.

Tuy nhiên, nếu lượng dữ liệu cần xử lý tăng, một worker phải tự làm toàn bộ công việc. Thời gian collection vì vậy có thể tăng theo khối lượng công việc và tốc độ xử lý của một core.

### 1.3. Serial GC vẫn là garbage collector có thế hệ

Trong cấu hình generational của HotSpot, Serial GC quản lý heap thành các vùng phục vụ object mới và object sống lâu:

- **Young Generation:** nơi phần lớn object mới được cấp phát.
- **Old Generation:** nơi object sống lâu hoặc được promotion tới.
- **Eden:** vùng cấp phát object mới trong young generation.
- **Survivor spaces:** các vùng giữ object sống sót qua young collection.

Việc chia thế hệ dựa trên quan sát rằng nhiều object có vòng đời ngắn. Thu gom thường xuyên vùng trẻ có thể xử lý phần lớn object chết mà không phải quét toàn bộ heap mỗi lần.

Chi tiết kích thước vùng và chính sách promotion phụ thuộc JVM, heap sizing, object allocation pattern và phiên bản runtime.

### 1.4. Serial GC và Serial Old

Trong HotSpot, lựa chọn `-XX:+UseSerialGC` thường chọn tổ hợp Serial collector cho young generation và serial collector cho old generation. Tên "Serial Old" thường được dùng để chỉ collector đơn luồng cho thế hệ già, với thuật toán mark-compact.

Tên collector trong log và cách trình bày có thể khác nhau theo JDK. Hãy đọc đúng thông tin của phiên bản JVM đang chạy.

## 2. Vị trí của Serial GC trong kiến trúc JVM

### 2.1. Allocation và collection

Khi ứng dụng tạo object, JVM cấp phát bộ nhớ cho object trên heap. Trong HotSpot, nhiều allocation nhỏ có thể dùng thread-local allocation buffer (TLAB) để giảm tranh chấp giữa application thread.

Khi vùng cấp phát không còn đủ chỗ, JVM có thể cần thu gom để lấy lại vùng nhớ từ object không còn reachable. Với Serial GC, tác vụ collection tương ứng được thực hiện bởi một GC worker đơn luồng trong pha dừng ứng dụng.

~~~text
Application thread
       |
       v
Tạo object -> cấp phát trong Eden/TLAB
       |
       v
Vùng cấp phát không còn đủ chỗ
       |
       v
Yêu cầu young collection
       |
       v
Serial GC worker thu gom
       |
       v
Application threads tiếp tục
~~~

Không phải mọi lần cấp phát đều dẫn đến GC. TLAB có thể được refill, heap có thể còn vùng trống, hoặc collector có thể chờ đến điều kiện collection phù hợp.

### 2.2. GC roots và reachability

Collector không quyết định object sống hay chết chỉ dựa vào tuổi hoặc việc object có được dùng gần đây hay không. Nó bắt đầu từ các GC root và lần theo reference để xác định object reachable.

Các root có thể bao gồm:

- Reference đang được giữ trong stack frame của thread.
- Static field và trạng thái class.
- JNI global/local handles cùng các root runtime liên quan.
- Các reference được JVM xác định là root trong trạng thái thực thi hiện tại.

Object không còn reachable từ root có thể được thu hồi. Object còn reachable phải được giữ lại, sao chép hoặc di chuyển tùy thuật toán và collection.

### 2.3. Vì sao ứng dụng phải dừng?

Serial GC sử dụng các pha stop-the-world. Khi collector cần di chuyển object, cập nhật reference hoặc thay đổi cấu trúc heap, JVM cần bảo đảm application thread không đồng thời thay đổi các reference/heap state liên quan.

Vì vậy, các application thread được dừng trong collection. GC worker có thể duyệt object graph, sao chép object sống hoặc đánh dấu và nén heap mà không phải đồng bộ với các application thread đang sửa heap.

Đây là lý do pause time là chỉ số quan trọng khi đánh giá Serial GC.

## 3. Young Generation và young collection

### 3.1. Eden và Survivor

Trong mô hình generational phổ biến của HotSpot, object mới thường được cấp phát trong Eden. Khi Eden không còn đủ chỗ, JVM có thể thực hiện young collection.

Các object còn sống trong Eden và Survivor space đang được dùng được sao chép sang Survivor space còn lại hoặc được promotion lên Old Generation khi phù hợp.

~~~text
Trước young collection

Young Generation
+----------------------+----------------+----------------+
| Eden                 | Survivor From  | Survivor To    |
| object mới           | object sống    | đích nhận       |
+----------------------+----------------+----------------+

Sau young collection

+----------------------+----------------+----------------+
| Eden: được tái dùng  | Survivor From  | Survivor To    |
|                      | nguồn cũ       | object sống mới|
+----------------------+----------------+----------------+
~~~

Sơ đồ mô tả khái niệm; bố trí vùng, cách chọn survivor và chi tiết copy phụ thuộc implementation.

### 3.2. Các bước khái niệm của young collection

Một young collection của Serial GC có thể được hiểu qua các bước:

1. JVM yêu cầu dừng các application thread cần thiết.
2. Collector xác định các root và reference dẫn tới object trong young generation.
3. Object còn sống được sao chép khỏi Eden và Survivor source.
4. Object có tuổi phù hợp hoặc không còn chỗ survivor có thể được promotion lên Old Generation.
5. Các vùng Eden và Survivor source cũ được tái sử dụng theo trạng thái sau collection.
6. JVM kết thúc pause và cho application thread chạy lại.

Đây là mô tả thuật toán ở mức khái niệm. Thứ tự xử lý chi tiết và các quyết định promotion phụ thuộc HotSpot.

### 3.3. Vì sao sao chép phù hợp với object ngắn hạn?

Nếu phần lớn object trong Eden đã chết khi collection diễn ra, collector chỉ cần sao chép phần nhỏ còn sống. Vùng nguồn có thể được tái sử dụng sau khi các object sống đã được chuyển đi.

Chi phí phụ thuộc nhiều vào số lượng và kích thước object còn sống, lượng reference cần quét và khả năng promotion. Nếu tỷ lệ sống cao, collector phải sao chép nhiều dữ liệu hơn và có thể phải promotion nhiều object.

### 3.4. Tuổi object và promotion

Object sống sót qua nhiều young collection có thể được tăng tuổi và promotion lên Old Generation khi đạt ngưỡng tuổi hoặc khi survivor space không đủ chỗ.

Promotion không có một ngưỡng tuổi cố định áp dụng cho mọi ứng dụng. HotSpot có thể điều chỉnh ngưỡng theo tình trạng survivor space và chính sách collector.

Nếu promotion diễn ra nhiều, Old Generation có thể tăng nhanh và dẫn tới collection thế hệ già thường xuyên hơn.

### 3.5. Allocation rate và young GC frequency

Allocation rate là tốc độ ứng dụng tạo object, thường được đo theo byte trên giây. Khi allocation rate cao, Eden được lấp đầy nhanh và young collection có thể xảy ra thường xuyên.

Tần suất young GC không nhất thiết là vấn đề nếu mỗi collection rất ngắn và ứng dụng vẫn đáp ứng SLA. Cần xem tổng thời gian dừng, phân bố pause, allocation rate, object survival và throughput.

## 4. Old Generation và mark-compact

### 4.1. Vì sao cần thu gom thế hệ già?

Old Generation chứa object sống lâu hoặc được promotion từ young generation. Khi vùng này dần đầy, JVM có thể cần một collection có phạm vi rộng hơn.

Trong Serial GC, old/full collection sử dụng thuật toán mark-compact ở mức khái niệm:

1. Mark: xác định object còn reachable.
2. Compute/prepare: xác định vị trí mới hoặc thông tin cần thiết để nén.
3. Compact: di chuyển object sống để thu gọn vùng heap và giảm phân mảnh.
4. Update references: bảo đảm các reference trỏ tới vị trí mới phù hợp.

Chi tiết pha và cách triển khai thay đổi theo phiên bản HotSpot.

### 4.2. Mark

Collector bắt đầu từ GC roots và đánh dấu các object reachable. Object không được đánh dấu là ứng viên thu hồi.

Việc đánh dấu cần duyệt object graph. Nếu có rất nhiều object sống và reference, công việc mark có thể đáng kể.

### 4.3. Compact

Sau khi xác định object sống, collector sắp xếp chúng để tạo vùng nhớ liên tục hơn. Nén giúp giảm phân mảnh và tạo không gian cho allocation tiếp theo.

Di chuyển object đòi hỏi cập nhật các reference liên quan. Vì Serial GC thực hiện công việc trong pha stop-the-world, nó có thể thay đổi địa chỉ object mà không phải phối hợp với application thread đang truy cập đồng thời.

### 4.4. Vì sao full GC thường tốn thời gian hơn young GC?

Full/old collection có thể phải xử lý một phạm vi heap lớn hơn, quét nhiều object và reference hơn, đánh dấu rồi nén các vùng có object sống. Khi live set lớn, lượng dữ liệu cần duyệt và di chuyển tăng.

Tuy nhiên, không nên kết luận mọi full GC đều có thời gian cố định cao hơn mọi young GC. Kết quả phụ thuộc heap, live set, allocation pattern, nguyên nhân collection và tình trạng máy.

### 4.5. Full GC và promotion failure

Nếu young collection không thể promotion object sống vào Old Generation do thiếu chỗ, JVM có thể cần một collection rộng hơn để tạo không gian. Nếu collection không thể tạo đủ dung lượng cho allocation/promotion tiếp theo, ứng dụng có thể gặp lỗi cấp phát như OutOfMemoryError.

Cần phân biệt full GC do áp lực cấp phát với explicit GC hoặc các nguyên nhân runtime khác. Đọc log để xác định lý do cụ thể.

## 5. Đặc điểm của tác vụ thu gom đơn luồng

### 5.1. Một worker xử lý collection

Trong Serial GC, công việc GC chính của collection được thực hiện tuần tự bởi một GC worker. Không có nhiều GC worker chia nhau quét/copy/compact heap song song như ở parallel collector.

Điều này làm cho mô hình thực thi đơn giản hơn, nhưng thời gian hoàn tất phụ thuộc khả năng xử lý của một worker và lượng công việc phải làm.

### 5.2. Chi phí điều phối thấp

Vì không cần chia công việc cho nhiều worker, Serial GC tránh được một phần chi phí:

- Tạo hoặc đánh thức nhiều GC worker.
- Phân chia region/task giữa các worker.
- Đồng bộ kết quả giữa các worker.
- Xử lý contention và phối hợp worker.

Với heap nhỏ, số object thấp và CPU hạn chế, phần overhead tiết kiệm được có thể quan trọng.

### 5.3. Không mở rộng theo số core

Khi heap lớn hoặc live set nhiều, một worker phải xử lý toàn bộ collection. Thêm core cho máy không tự làm một tác vụ Serial GC chạy nhanh hơn theo tỷ lệ tương ứng.

Ứng dụng vẫn có thể chạy trên nhiều core giữa các collection, nhưng trong pha Serial GC stop-the-world, công việc collector không được chia song song qua các core.

### 5.4. Pause phụ thuộc lượng công việc và tốc độ một worker

Các yếu tố ảnh hưởng pause gồm:

- Kích thước heap và phạm vi collection.
- Tỷ lệ object còn sống.
- Số lượng object và reference phải duyệt.
- Lượng dữ liệu cần copy hoặc compact.
- Promotion và tình trạng Old Generation.
- Tốc độ CPU, memory bandwidth và cache behavior.
- Scheduling delay hoặc CPU throttling.

Do đó, một heap có kích thước tương tự vẫn có thể có pause khác nhau nếu live set hoặc allocation pattern khác nhau.

### 5.5. Stop-the-world là đặc điểm quan trọng

Serial GC không phải concurrent collector. Khi young hoặc old collection cần dừng ứng dụng, các application thread liên quan bị dừng trong collection.

Nếu ứng dụng nhạy latency, một pause duy nhất có thể làm request vượt timeout hoặc làm tăng p99. Đánh giá collector phải dựa trên pause distribution và yêu cầu dịch vụ, không chỉ average pause.

## 6. Ưu điểm và giới hạn

| Khía cạnh | Ưu điểm của Serial GC | Giới hạn |
|---|---|---|
| Worker | Một worker, dễ hiểu và ít phối hợp | Không tận dụng nhiều core cho GC |
| Runtime overhead | Mô hình gọn, footprint tương đối nhỏ | Một worker có thể trở thành nút thắt |
| Heap nhỏ | Có thể phù hợp với workload nhỏ | Không mở rộng tốt khi heap/live set lớn |
| CPU hạn chế | Không cần nhiều GC worker | Collection vẫn cạnh tranh CPU với phần còn lại trước/sau pause |
| Pause | Có thể ngắn khi heap nhỏ và ít object sống | Pause có thể dài khi cần xử lý nhiều object |
| Throughput | Có thể đủ tốt cho ứng dụng nhẹ | Dễ thua collector parallel khi GC work lớn |
| Predictability | Cơ chế đơn giản, dễ quan sát | Pause vẫn phụ thuộc workload và tình trạng heap |

### 6.1. Trường hợp thường cân nhắc Serial GC

- Ứng dụng nhỏ hoặc công cụ dòng lệnh.
- Heap nhỏ và allocation rate thấp.
- Môi trường chỉ có một hoặc ít CPU được cấp.
- Ứng dụng ưu tiên footprint và sự đơn giản.
- Workload có pause ngắn, ổn định theo đo đạc thực tế.
- Môi trường nhúng hoặc container giới hạn tài nguyên, sau khi đã benchmark.

### 6.2. Trường hợp nên đánh giá collector khác

- Heap lớn hoặc live set lớn.
- Allocation rate cao và young GC diễn ra dày.
- Full GC gây pause vượt SLA.
- Ứng dụng cần throughput cao trên nhiều core.
- Ứng dụng nhạy latency và cần kiểm soát pause.
- Có nhiều object sống lâu hoặc promotion pressure.

Không có một ngưỡng heap chung để kết luận Serial GC phù hợp hay không. Cần benchmark trên JDK, phần cứng, container limit và workload giống môi trường triển khai.

## 7. Chọn Serial GC trong HotSpot

### 7.1. JVM option

Có thể yêu cầu HotSpot sử dụng Serial GC bằng:

~~~bash
java -XX:+UseSerialGC -jar app.jar
~~~

Có thể kết hợp heap sizing:

~~~bash
java -XX:+UseSerialGC -Xms128m -Xmx512m -jar app.jar
~~~

Các giá trị heap trong ví dụ chỉ minh họa cú pháp, không phải khuyến nghị sizing cho một ứng dụng cụ thể.

### 7.2. Xác nhận collector đang được sử dụng

Không chỉ dựa vào cấu hình đã khai báo. Hãy kiểm tra command line, JVM flags và GC log:

~~~bash
jcmd PID VM.flags
~~~

Có thể bật GC logging ngay khi khởi động để nhận diện collector và các pha collection. Flag hoặc cách hiển thị cụ thể phụ thuộc JDK.

### 7.3. Ergonomics và lựa chọn mặc định

JVM có thể tự chọn collector dựa trên ergonomics, phiên bản, platform, tài nguyên được nhận diện và các flag khác. Không nên giả định Serial GC luôn là mặc định trên mọi JDK hoặc mọi máy.

Nếu muốn kiểm soát lựa chọn, dùng flag rõ ràng và xác minh bằng log. Khi so sánh collector, giữ nguyên các điều kiện thử nghiệm khác để kết quả có ý nghĩa.

## 8. Đọc GC log của Serial GC

### 8.1. Bật unified GC logging

Trên JDK 9 trở lên, có thể dùng unified logging:

~~~bash
-Xlog:gc*:file=gc.log:time,uptime,level,tags
~~~

Nếu cần thông tin heap chi tiết hơn, cân nhắc:

~~~bash
-Xlog:gc*,gc+heap=debug:file=gc.log:time,uptime,level,tags
~~~

Mức debug có thể tạo log lớn và overhead cao hơn. Nên bật theo thời gian điều tra và cấu hình rotation phù hợp.

### 8.2. Những thông tin cần đọc

Khi đọc log, hãy tìm:

- Thời điểm và loại collection.
- Young GC hay full/old GC.
- Lý do collection nếu log cung cấp.
- Thời gian pause.
- Heap occupancy trước và sau collection.
- Young/old generation occupancy.
- Promotion hoặc allocation failure.
- Khoảng cách giữa các collection.
- Tổng thời gian ứng dụng dừng vì GC trong một cửa sổ thời gian.

### 8.3. Ví dụ log minh họa

~~~text
[12.345s][info][gc] GC(4) Pause Young (Allocation Failure) 64M->12M(256M) 8.4ms
[28.910s][info][gc] GC(5) Pause Full (Allocation Failure) 220M->96M(256M) 72.6ms
~~~

Đây là ví dụ rút gọn để minh họa cách đọc, không phải output cố định của mọi JDK.

Diễn giải dòng thứ nhất:

- Collection là young pause.
- Lý do là allocation failure trong vùng cấp phát trẻ.
- Heap occupancy thay đổi từ 64 MiB xuống 12 MiB trong heap 256 MiB theo cách hiển thị của log.
- Pause được ghi nhận là 8.4 ms.

Dòng thứ hai cho thấy full collection có pause dài hơn trong ví dụ. Sau collection vẫn còn 96 MiB được sử dụng, vì các object còn reachable không thể bị thu hồi.

### 8.4. Tính tỷ lệ thời gian dừng

Trong một cửa sổ đo, có thể ước lượng GC pause ratio:

\[
\text{Pause ratio} =
\frac{\text{Tổng thời gian pause GC}}{\text{Thời gian quan sát}} \times 100\%
\]

Ví dụ, nếu có 120 ms pause trong 60 giây quan sát:

\[
\frac{120}{60\,000} \times 100\% = 0.2\%
\]

Pause ratio thấp không tự chứng minh latency tốt. Một pause đơn lẻ 100 ms vẫn có thể làm request vượt timeout dù tổng tỷ lệ dừng rất nhỏ.

### 8.5. Young GC thường xuyên có luôn xấu không?

Không. Young GC có thể xảy ra thường xuyên nếu ứng dụng tạo nhiều object ngắn hạn, nhưng mỗi pause nhỏ và tổng pause ratio thấp. Cần xem allocation rate, pause distribution và throughput.

Nếu young GC dày kèm promotion tăng, old occupancy tăng hoặc full GC thường xuyên, cần tìm object sống lâu bất thường hoặc allocation pressure vượt khả năng heap.

## 9. Công cụ chẩn đoán bổ sung

### 9.1. jstat

Có thể quan sát thống kê GC theo chu kỳ:

~~~bash
jstat -gcutil PID 1000 10
~~~

Lệnh trên lấy mẫu mỗi giây, 10 lần. Các cột hiển thị phụ thuộc phiên bản JDK, thường có occupancy theo vùng và bộ đếm collection.

jstat hữu ích để quan sát xu hướng, nhưng không thay thế GC log chi tiết. Hãy đối chiếu thời điểm lấy mẫu với log.

### 9.2. jcmd heap information

Có thể xem thông tin heap:

~~~bash
jcmd PID GC.heap_info
~~~

Lệnh này giúp xác nhận heap capacity/usage tại thời điểm lấy mẫu. Nó không giải thích đầy đủ object nào đang giữ bộ nhớ.

### 9.3. JFR

Có thể ghi JFR trong một khoảng ngắn:

~~~bash
jcmd PID JFR.start name=serial-gc settings=profile duration=60s filename=serial-gc.jfr
jfr summary serial-gc.jfr
~~~

Tùy JDK và recording configuration, JFR có thể chứa event về garbage collection, GC phase, heap summary, allocation và CPU load.

Dùng JFR để đối chiếu GC pause với allocation, CPU và application execution. JFR không tự kết luận Serial GC có phù hợp; cần diễn giải theo SLA và workload.

### 9.4. Heap dump

Nếu old generation tăng liên tục hoặc sau full GC vẫn còn live set lớn, heap dump có thể giúp xác định object graph đang giữ heap.

Dùng dominator tree và path to GC roots để tìm collection, cache, static field, listener hoặc task registry giữ object. Heap dump có thể lớn và gây pause/ảnh hưởng vận hành, nên chọn thời điểm phù hợp.

## 10. Phân tích các tình huống vận hành

### 10.1. Young GC rất thường xuyên nhưng pause ngắn

Triệu chứng:

- Eden đầy nhanh.
- Young GC diễn ra thường xuyên.
- Pause mỗi lần thấp.
- Old Generation ổn định.
- p95/p99 và throughput vẫn đạt yêu cầu.

Hướng điều tra:

1. Đo allocation rate.
2. Tìm object churn qua JFR allocation profiling.
3. Kiểm tra tổng pause ratio.
4. Xác định allocation có tạo áp lực CPU hoặc memory bandwidth không.
5. Chỉ tuning heap hoặc code khi số liệu cho thấy có lợi ích.

Không cần loại bỏ mọi young GC. Thu gom thường xuyên có thể là hành vi bình thường của generational collector.

### 10.2. Full GC xuất hiện thường xuyên

Triệu chứng:

- Old Generation tăng nhanh.
- Promotion từ young generation cao.
- Full GC diễn ra lặp lại.
- Pause dài hoặc heap sau GC vẫn cao.

Hướng điều tra:

1. Xác định nguyên nhân full GC từ log.
2. Kiểm tra live set sau collection.
3. Dùng heap dump nếu cần để tìm object giữ lâu.
4. Kiểm tra cache không giới hạn, listener, static collection và task result bị giữ.
5. Đo promotion rate và allocation rate.
6. Xác minh heap có đủ cho live set và workload hay không.

Tăng `-Xmx` chỉ có thể trì hoãn full GC nếu nguyên nhân là retention/leak. Cần tìm nguyên nhân giữ object trước khi tăng heap.

### 10.3. Pause dài dù heap không quá lớn

Pause có thể dài vì live set lớn, nhiều object nhỏ, reference graph phức tạp, CPU bị throttling hoặc GC worker không được cấp CPU kịp thời.

Hãy đối chiếu GC log với CPU/container metrics và live set. Kích thước heap tổng không phải biến duy nhất quyết định thời gian collection.

### 10.4. CPU thấp nhưng GC pause vẫn dài

Một GC worker đơn luồng có thể bị scheduling delay hoặc bị giới hạn CPU trong container. CPU utilization trung bình thấp không loại trừ việc thread GC bị throttling trong đúng khoảng pause.

Đo CPU theo thời gian đủ chi tiết, kiểm tra quota/throttling và đối chiếu timestamp với GC log. Tránh kết luận từ một biểu đồ CPU trung bình dài hạn.

## 11. Benchmark Serial GC một cách công bằng

### 11.1. Giữ workload giống nhau

Khi so sánh Serial GC với collector khác, giữ cố định:

- Phiên bản JDK và JVM vendor.
- CPU/memory limit và môi trường chạy.
- Heap min/max hoặc chính sách heap tương đương.
- Dataset và request mix.
- Concurrency và thời gian warm-up.
- Thời gian chạy và cách thu metric.

Thay nhiều tham số cùng lúc sẽ làm khó xác định nguyên nhân khác biệt.

### 11.2. Thu thập metric phù hợp

| Metric | Ý nghĩa |
|---|---|
| Throughput | Số request hoặc công việc hoàn tất mỗi giây |
| p50/p95/p99 latency | Độ trễ điển hình và tail latency |
| GC pause count | Số lần collection |
| GC pause total/max | Tổng và pause lớn nhất |
| Pause ratio | Tỷ lệ thời gian dừng trong cửa sổ |
| Allocation rate | Tốc độ tạo object |
| Promotion rate | Tốc độ object đi vào old generation |
| Live set | Bộ nhớ object còn sống sau collection |
| CPU usage | Tài nguyên CPU ứng dụng và GC sử dụng |

### 11.3. Chạy nhiều lần và xem phân bố

Một lần benchmark có thể chịu ảnh hưởng JIT warm-up, cache, host noise hoặc background task. Chạy nhiều lần trong điều kiện tương đương và so sánh phân bố, không chỉ một giá trị trung bình.

Nếu Serial GC cho throughput tốt nhưng p99 pause vượt SLA, nó vẫn không phù hợp với dịch vụ đó. Nếu pause ngắn và footprint nhỏ trên workload nhẹ, sự đơn giản có thể là lợi thế thực tế.

## 12. Khi nào nên chuyển sang collector khác?

Serial GC là một lựa chọn hợp lệ, nhưng không phải đáp án tối ưu cho mọi ứng dụng.

- Nếu cần throughput cao trên nhiều core, có thể benchmark Parallel GC.
- Nếu cần cân bằng throughput và pause trên workload server, có thể đánh giá G1.
- Nếu yêu cầu latency rất thấp và workload phù hợp, có thể benchmark ZGC hoặc Shenandoah tùy JDK/platform hỗ trợ.

Mỗi collector có trade-off về CPU, memory overhead, pause, concurrent work và operational complexity. Hãy kiểm tra khả năng hỗ trợ của JDK đang dùng và đo trên workload thực tế.

Không chuyển collector chỉ vì một pause đơn lẻ. Cần xác định pause có lặp lại, có ảnh hưởng SLA, và nguyên nhân có thể xử lý bằng cách giảm allocation/retention hay không.

## 13. Checklist lựa chọn và vận hành Serial GC

- [ ] Xác nhận JVM thực sự đang dùng Serial GC.
- [ ] Ghi lại phiên bản JDK, vendor và CPU/memory limit.
- [ ] Bật GC logging với timestamp và rotation.
- [ ] Đo young GC frequency và pause distribution.
- [ ] Theo dõi old generation occupancy và promotion.
- [ ] Đo allocation rate và live set sau GC.
- [ ] Kiểm tra full GC reason và tần suất.
- [ ] Correlate pause với p95/p99 latency và CPU throttling.
- [ ] Dùng JFR hoặc heap dump khi log chỉ ra allocation/retention cần điều tra.
- [ ] Benchmark collector khác nếu pause hoặc throughput không đạt yêu cầu.
- [ ] Đo lại sau từng thay đổi và lưu lại cấu hình thử nghiệm.

## 14. Những nhầm lẫn cần tránh

1. **Cho rằng Serial GC làm toàn bộ ứng dụng chỉ chạy một thread.** Chỉ công việc GC được thực hiện đơn luồng; ứng dụng vẫn có thể đa luồng.
2. **Cho rằng Serial GC là concurrent collector.** Các pha collection chính của nó là stop-the-world.
3. **Cho rằng một GC worker luôn nhanh hơn nhiều worker.** Ít overhead phối hợp không bù được khối lượng công việc lớn trên một core trong mọi trường hợp.
4. **Cho rằng thêm CPU core làm Serial GC scale tuyến tính.** Collector không chia công việc collection qua nhiều worker.
5. **Cho rằng young GC phải quét toàn bộ heap.** Young collection chủ yếu xử lý young generation và các root/reference liên quan.
6. **Cho rằng object sống lâu luôn ở old generation ngay từ lần cấp phát đầu.** Object có thể bắt đầu ở young generation rồi được promotion.
7. **Cho rằng mọi object qua một số tuổi cố định đều được promotion.** Ngưỡng và quyết định promotion phụ thuộc trạng thái heap và policy.
8. **Cho rằng full GC luôn do heap quá nhỏ.** Explicit GC, allocation/promotion pressure và các nguyên nhân runtime khác cũng có thể dẫn tới full collection.
9. **Cho rằng full GC sẽ giải phóng mọi object.** Object còn reachable phải được giữ lại.
10. **Cho rằng heap sau GC thấp nghĩa là GC luôn tốt.** Cần xem pause, frequency, throughput và SLA.
11. **Cho rằng young GC thường xuyên luôn là lỗi.** Nếu pause ngắn và tổng chi phí thấp, đây có thể là hành vi bình thường.
12. **Cho rằng `System.gc()` chắc chắn chạy đúng một full GC theo một cách cố định.** JVM có thể xử lý hoặc bỏ qua yêu cầu tùy cấu hình và collector.
13. **Cho rằng tăng `-Xmx` luôn sửa full GC.** Nếu object bị giữ do leak hoặc cache không giới hạn, heap lớn hơn chỉ trì hoãn vấn đề.
14. **Cho rằng GC log chỉ cần xem dòng pause dài nhất.** Cần xem tần suất, nguyên nhân, occupancy, allocation và promotion.
15. **Cho rằng CPU utilization trung bình thấp chứng minh GC không bị thiếu CPU.** Cần kiểm tra theo thời điểm và quota/throttling.
16. **Cho rằng một lần benchmark đủ để chọn collector.** Cần nhiều lần chạy và workload đại diện.
17. **Cho rằng Serial GC chỉ dành cho ứng dụng không có thread.** Ứng dụng đa luồng vẫn có thể sử dụng Serial GC; chỉ collection là đơn luồng.
18. **Cho rằng mọi JDK có cùng mặc định collector.** Ergonomics và lựa chọn mặc định phụ thuộc phiên bản, platform và cấu hình.

## Kết luận

Serial GC thực hiện công việc thu gom bằng một GC worker và sử dụng các pha stop-the-world. Young collection chủ yếu sao chép object còn sống khỏi Eden/Survivor; object có thể được promotion lên Old Generation. Old/full collection sử dụng mark-compact để xác định object còn sống và nén vùng nhớ.

Mô hình đơn luồng giảm chi phí điều phối worker và có thể phù hợp với heap nhỏ, workload nhẹ hoặc môi trường CPU hạn chế. Khi heap, live set hoặc allocation pressure tăng, một worker có thể trở thành giới hạn về throughput và pause time. Số application thread không bị giới hạn ở một; "Serial" mô tả cách collector làm việc.

Để đánh giá đúng, hãy bật GC log, phân biệt young/full collection, đọc pause và occupancy, đo allocation/promotion rate, rồi đối chiếu p95/p99 latency và CPU. Dùng JFR và heap dump khi cần tìm allocation churn hoặc object retention. Chỉ chọn Serial GC khi dữ liệu benchmark cho thấy nó đáp ứng yêu cầu footprint, throughput và latency của workload thực tế.
