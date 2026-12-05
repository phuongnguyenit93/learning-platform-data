# Quan hệ giữa allocation rate, live set và tần suất GC

Một ứng dụng Java có thể dùng heap rất lớn dù số đối tượng còn sống không nhiều. Nguyên nhân thường là ứng dụng liên tục tạo các đối tượng ngắn hạn rồi để Garbage Collector (GC) thu hồi. Ngược lại, một ứng dụng có allocation rate thấp vẫn có thể gặp áp lực bộ nhớ nếu giữ một tập đối tượng sống lớn trong thời gian dài. Muốn hiểu vì sao GC chạy thường xuyên, vì sao pause tăng hoặc vì sao heap gần đầy, cần xem đồng thời ba đại lượng: **allocation rate**, **live set** và **tần suất GC**.

Allocation rate mô tả tốc độ tạo đối tượng mới. Live set mô tả lượng bộ nhớ đang được các đối tượng còn có thể truy cập giữ lại. Tần suất GC phản ánh nhịp thu gom do vùng cấp phát, mức sử dụng heap, chính sách của collector và các điều kiện runtime quyết định. Ba đại lượng liên hệ chặt chẽ nhưng không thể thay thế cho nhau.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, hiểu mối quan hệ này giúp phân biệt allocation churn với memory leak, chọn heap budget phù hợp, giảm công việc cấp phát không cần thiết và điều chỉnh tải mà không làm tăng rủi ro GC hoặc OOM.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa allocation rate, live set, heap occupancy và GC frequency.
- Giải thích luồng cấp phát, object survival và promotion trong collector có thế hệ.
- Phân tích vì sao allocation rate cao có thể làm young GC chạy dày hơn.
- Giải thích vì sao live set lớn gây áp lực lên old generation và các chu kỳ thu gom lớn.
- Ước lượng khoảng thời gian giữa các lần young GC từ tốc độ cấp phát và dung lượng vùng cấp phát.
- Phân biệt allocation churn, object retention và memory leak.
- Đọc GC logs, JFR và các metric heap để tìm nguyên nhân.
- Đánh giá tác động của throughput, concurrency và payload lên bộ nhớ.
- Đặt ngân sách heap có headroom và kiểm tra kết quả bằng workload đại diện.

## 1. Ba đại lượng nền tảng

### 1.1. Allocation rate

**Allocation rate** là lượng bộ nhớ được cấp phát cho các đối tượng mới trên Java heap trong một đơn vị thời gian, thường biểu diễn bằng MB/s hoặc GB/s. Metric cụ thể có thể chỉ tính heap allocation; direct buffer và native allocation cần được theo dõi riêng. Allocation rate đo tốc độ tạo đối tượng, không phải lượng heap đang được giữ lại.

Ví dụ, một request cấp phát 80 KB đối tượng tạm thời. Nếu dịch vụ hoàn tất 1.000 request/giây, allocation rate gần đúng là:

80 KB/request × 1.000 request/giây = **80.000 KB/giây**, xấp xỉ 80 MB/giây nếu dùng đơn vị thập phân.

Con số này là tổng byte được cấp phát, kể cả những đối tượng chỉ tồn tại vài microsecond rồi được thu hồi. Một ứng dụng có heap sau GC chỉ 500 MB vẫn có thể cấp phát nhiều GB trong một phút.

Allocation rate có thể tăng do:

- Tạo nhiều đối tượng trung gian khi parse, serialize hoặc map dữ liệu.
- Tạo collection mới trong từng vòng lặp hoặc request.
- Copy chuỗi, byte array, buffer hoặc payload.
- Boxing/unboxing và chuyển đổi kiểu dữ liệu.
- Tạo lambda, wrapper hoặc object biểu diễn kết quả tạm thời.
- Retry hoặc xử lý lại cùng một công việc.
- Tăng throughput hoặc kích thước payload.

Allocation không phải lúc nào cũng là vấn đề. Đối tượng ngắn hạn có thể được cấp phát rất rẻ trong TLAB và thu gom hiệu quả ở young generation. Chỉ số cần được xem cùng CPU, GC và latency để xác định mức cấp phát có gây áp lực thực tế hay không.

### 1.2. Live set

**Live set** là lượng bộ nhớ của các đối tượng còn reachable từ GC roots và vì vậy chưa thể được thu hồi tại thời điểm quan sát. GC roots bao gồm các tham chiếu từ thread stack, static fields, JNI và một số cấu trúc runtime khác.

Live set thường được ước lượng từ heap occupancy sau khi GC đã loại bỏ các đối tượng không còn reachable. Tùy collector và thời điểm lấy mẫu, heap used sau một collection vẫn có thể bao gồm floating garbage hoặc vùng chưa được thu gom. Fragmentation và cách collector quản lý region cũng khiến heap occupancy không phản ánh trực tiếp headroom có thể cấp phát.

Live set bao gồm:

- Đối tượng nghiệp vụ còn được sử dụng.
- Cache entry còn hiệu lực.
- Session, request context hoặc task đang chạy.
- Queue và message đang chờ xử lý.
- Cấu trúc dữ liệu dùng chung và các object metadata do ứng dụng lưu trên Java heap.
- Đối tượng bị giữ ngoài dự kiến do tham chiếu không được giải phóng.

Live set không phải tổng số byte đã cấp phát. Một đối tượng được tạo ra rồi không còn tham chiếu sẽ không thuộc live set sau khi collector xác định nó có thể thu hồi.

### 1.3. Tần suất GC

**GC frequency** là số lần một loại collection xảy ra trong một khoảng thời gian, hoặc khoảng thời gian trung bình giữa các lần collection. Cần phân biệt loại GC:

- Young/minor collection trong collector có thế hệ.
- Mixed collection của G1, thu gom young regions và một phần old regions.
- Old/full collection tùy collector và phiên bản runtime.
- Concurrent marking hoặc concurrent cycle ở collector có các pha chạy song song với ứng dụng.

Không có một bộ đếm GC duy nhất đủ để mô tả áp lực bộ nhớ. Cần ghi số lần, loại collection, thời gian pause, tổng thời gian CPU của GC nếu đo được, dung lượng thu hồi và occupancy trước/sau.

Tần suất cao không tự động có nghĩa GC bất thường. Young GC có thể chạy thường xuyên trong ứng dụng cấp phát nhanh nhưng vẫn có pause ngắn và throughput tốt. Ngược lại, một Full GC hiếm nhưng kéo dài hoặc liên tục không giải phóng được nhiều bộ nhớ có thể là dấu hiệu nghiêm trọng.

## 2. Luồng từ cấp phát đến thu hồi

Trong collector generational, heap thường được tổ chức thành các vùng dành cho đối tượng mới và đối tượng sống lâu hơn. Cách chia cụ thể phụ thuộc collector và cấu hình JVM.

Một luồng phổ biến:

1. Thread tạo đối tượng mới, thường cấp phát nhanh trong Thread Local Allocation Buffer (TLAB) nếu còn chỗ.
2. Đối tượng mới nằm trong vùng young, thường bắt đầu ở Eden.
3. Khi vùng cấp phát đầy hoặc collector cần thu gom, young collection xác định đối tượng còn reachable.
4. Đối tượng không còn reachable được thu hồi; đối tượng còn sống được sao chép hoặc giữ lại trong vùng survivor.
5. Đối tượng sống qua nhiều lần collection có thể được promotion sang old generation theo chính sách tuổi hoặc áp lực vùng nhớ.
6. Old generation được thu gom theo chu kỳ và chính sách của collector.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    A["Cấp phát đối tượng mới"] --> B["Eden / vùng cấp phát"]
    B --> C{"Young GC"}
    C -->|Không còn reachable| D["Thu hồi bộ nhớ"]
    C -->|Còn reachable| E["Survivor"]
    E --> F{"Tiếp tục sống?"}
    F -->|Có, đạt điều kiện tuổi| G["Promotion sang old"]
    F -->|Không| D
    G --> H["Old generation / vùng sống lâu"]
    H --> I["Mixed, old hoặc concurrent cycle"]
    I --> J["Thu hồi đối tượng không còn reachable"]
~~~

Đây là mô hình giải thích cho collector generational. Collector non-generational hoặc collector concurrent có thể tổ chức heap và chu kỳ thu gom khác. Không nên suy luận mọi JVM đều có Eden, Survivor và Old Generation giống nhau.

## 3. Allocation rate ảnh hưởng tần suất young GC thế nào?

Trong collector generational, young GC thường được kích hoạt khi vùng cấp phát cho đối tượng mới gần đầy hoặc không còn đủ chỗ để tiếp tục cấp phát. Nếu dung lượng vùng cấp phát hiệu dụng không đổi, allocation rate càng cao thì vùng này càng nhanh đầy.

Một phép ước lượng đơn giản:

**Khoảng thời gian giữa hai young GC ≈ dung lượng cấp phát khả dụng / allocation rate**

Ví dụ:

- Dung lượng Eden khả dụng cho một chu kỳ: 1,2 GB.
- Allocation rate: 400 MB/giây.

Khoảng thời gian ước lượng:

1.200 MB / 400 MB/giây = **3 giây**.

Nếu allocation rate tăng lên 800 MB/giây mà dung lượng vùng cấp phát tương tự:

1.200 MB / 800 MB/giây = **1,5 giây**.

Young GC có thể xảy ra gần gấp đôi số lần trong cùng khoảng thời gian. Đây là mô hình gần đúng để hiểu xu hướng, không phải công thức dự đoán lịch GC chính xác.

### 3.1. Vì sao công thức chỉ là ước lượng?

Trong thực tế:

- Eden hoặc young generation có thể được collector tự điều chỉnh.
- Một phần heap dành cho survivor, promotion hoặc evacuation reserve.
- TLAB được cấp phát và thu hồi theo thread, gây khác biệt giữa dung lượng danh nghĩa và dung lượng dùng được.
- Đối tượng lớn có thể đi theo đường cấp phát đặc biệt.
- GC có thể được kích hoạt bởi áp lực old generation, concurrent cycle hoặc điều kiện khác.
- Collector có thể thay đổi kích thước vùng nhớ dựa trên pause target và lịch sử tải.

Vì vậy, dùng công thức để hình thành giả thuyết, sau đó kiểm tra GC logs và metric thực tế.

### 3.2. Allocation rate trên mỗi đơn vị công việc

Để biết một request có tạo quá nhiều đối tượng hay không, hãy chuẩn hóa:

**Allocation/work = tổng byte cấp phát / số đơn vị công việc hoàn tất**

Nếu service cấp phát 600 MB trong 10.000 request:

600 MB / 10.000 = **60 KB/request**.

Nếu throughput tăng từ 1.000 lên 2.000 request/giây trong khi allocation/work không đổi, allocation rate tổng sẽ tăng gấp đôi. Đây là tăng tải, chưa đủ để kết luận code regression.

Ngược lại, nếu throughput giữ nguyên nhưng allocation/work tăng từ 60 KB lên 100 KB, cần kiểm tra thay đổi code, payload, cache miss, retry hoặc workload mix.

## 4. Live set ảnh hưởng GC thế nào?

Allocation rate chủ yếu quyết định tốc độ vùng cấp phát mới bị lấp đầy. Live set quyết định bao nhiêu bộ nhớ tiếp tục bị giữ lại sau khi GC đã thu hồi đối tượng chết. Hai đại lượng có thể thay đổi độc lập.

### 4.1. Live set lớn làm giảm headroom

Giả sử heap có dung lượng tối đa 4 GB và live set ổn định là 3,2 GB. Chênh lệch danh nghĩa còn khoảng 0,8 GB; headroom thực tế có thể thấp hơn do collector reserve, region/fragmentation và nhu cầu sao chép hoặc evacuation. Phần chênh lệch này phải hấp thụ:

- Đối tượng mới cấp phát và working set tạm thời chưa nằm trong live set ổn định.
- Biến động concurrency, payload, queue và batch đang xử lý.
- Không gian dự phòng để collector sao chép hoặc evacuation.
- Fragmentation và các vùng không thể dùng ngay cho mọi loại cấp phát.

Khi headroom nhỏ, heap có thể đạt ngưỡng thu gom nhanh hơn. Collector phải chạy các chu kỳ lớn hoặc thường xuyên hơn để duy trì không gian cấp phát. Nếu không thể thu hồi đủ đối tượng, Full GC hoặc allocation failure có thể xuất hiện tùy collector.

### 4.2. Promotion rate và old generation

Trong collector generational, đối tượng sống qua young collections có thể được promotion sang old generation. Nếu tỷ lệ sống sót cao, nhiều byte sẽ rời young generation và làm old occupancy tăng.

Một ước lượng đơn giản cho lượng dữ liệu sống sót sau một lần young collection:

**Survivor bytes ≈ allocated bytes trong chu kỳ × survival ratio**

Ví dụ, trong một chu kỳ có 500 MB được cấp phát và 8% byte còn reachable tại thời điểm thu gom:

500 MB × 8% = **40 MB survivor bytes**.

Không phải toàn bộ 40 MB sẽ được promotion ngay; một phần có thể ở survivor để tiếp tục được theo dõi qua các chu kỳ sau. Promotion thực tế còn phụ thuộc tuổi đối tượng, survivor capacity và chính sách collector.

Nếu đối tượng được giữ lâu hơn, promotion có thể tăng. Old generation vì vậy tăng không chỉ do cache hoặc session lớn mà còn do các đối tượng tạm thời có vòng đời dài hơn dự kiến.

### 4.3. Live set tăng dần

Nếu heap sau GC tăng qua các cửa sổ có cùng workload và trạng thái tương đương, có thể có một trong các nguyên nhân:

- Cache không có giới hạn hoặc eviction không hoạt động.
- Queue tích lũy công việc chưa xử lý.
- Session hoặc request context giữ tham chiếu lâu hơn dự kiến.
- Listener, ThreadLocal hoặc registry giữ đối tượng không còn cần.
- Object graph được giữ bởi static field hoặc collection dùng chung.
- Tải thực tế tăng và tạo thêm trạng thái nghiệp vụ còn hợp lệ.

Live set tăng không tự động là leak. Cần kiểm tra số lượng đối tượng theo loại, dominator tree, GC roots và mức tải. Một cache tăng theo số khách hàng mới có thể là tăng trưởng hợp lệ nhưng vẫn cần budget.

## 5. Allocation rate và live set kết hợp tạo ra các kiểu áp lực khác nhau

Bảng sau giúp phân biệt bốn trường hợp thường gặp:

| Allocation rate | Live set | Dấu hiệu có thể thấy | Hướng điều tra |
|---|---|---|---|
| Cao | Thấp và ổn định | Young GC dày, nhiều byte được thu hồi, old occupancy ổn định | Allocation churn, object tạm thời, số lần xử lý |
| Thấp | Cao | Heap sau GC cao, headroom nhỏ, old occupancy lớn | Retention, cache, session, queue và object graph |
| Cao | Cao | Young GC dày, promotion/old occupancy tăng, GC CPU và pause có thể tăng | Cả allocation churn lẫn retention, concurrency và payload |
| Thấp | Thấp | GC ít nhưng vẫn có thể có collection do điều kiện đặc biệt | Explicit GC, collector policy, áp lực Metaspace/class unloading hoặc cấu hình heap |

### 5.1. Allocation churn

Allocation churn xảy ra khi ứng dụng tạo nhiều đối tượng nhưng phần lớn chết sớm. Dấu hiệu thường gặp:

- Allocation rate cao.
- Tỷ lệ thu hồi ở young GC cao.
- Heap sau GC tương đối ổn định.
- Old generation không tăng đều theo thời gian.
- Young GC có thể chạy thường xuyên nhưng pause vẫn ngắn.

Ứng dụng có thể hoạt động bình thường trong trường hợp này. Tuy nhiên, allocation rate quá cao vẫn tiêu thụ CPU cho cấp phát và GC, làm tăng memory bandwidth và có thể ảnh hưởng throughput.

Hướng tối ưu thường là giảm object trung gian, tránh copy dữ liệu không cần, tái sử dụng cấu trúc có vòng đời rõ và xử lý theo batch phù hợp. Không tái sử dụng object mutable một cách tùy tiện vì có thể tạo lỗi concurrency hoặc giữ tham chiếu lớn ngoài dự kiến.

### 5.2. Object retention và memory leak

Retention xảy ra khi đối tượng vẫn reachable lâu hơn mức nghiệp vụ cần thiết. Memory leak là trường hợp tham chiếu giữ lại đối tượng không còn cần, khiến bộ nhớ không được giải phóng như dự kiến.

Dấu hiệu:

- Heap occupancy sau GC tăng qua các chu kỳ tương đương.
- Old generation tăng dần.
- GC thu hồi ngày càng ít so với dung lượng đã dùng.
- Full/mixed collection không đưa occupancy về mức nền cũ.
- Heap dump cho thấy object graph lớn được giữ từ một số GC roots.

Muốn xác nhận leak, hãy so sánh heap dump ở các thời điểm tương đương và xem retained size, dominator tree cùng đường tham chiếu. Một heap dump duy nhất chỉ cho biết trạng thái tại thời điểm chụp.

### 5.3. Cả allocation churn và retention cùng cao

Đây là tình huống khó hơn: ứng dụng vừa tạo nhiều object tạm thời, vừa giữ lại một tập đối tượng lớn. GC phải xử lý lượng cấp phát mới trong khi headroom ngày càng nhỏ. Có thể xuất hiện:

- Young GC dày.
- Promotion rate cao.
- Old occupancy tăng.
- Concurrent marking hoặc mixed collection dày hơn.
- Pause và GC CPU tăng.
- Allocation stall hoặc Full GC nếu không còn đủ vùng cấp phát.

Không nên chỉ tăng heap ngay lập tức mà bỏ qua retention. Heap lớn hơn có thể trì hoãn triệu chứng nhưng làm chi phí thu gom lớn hơn hoặc tăng mức tiêu thụ bộ nhớ container.

## 6. Tần suất GC không chỉ phụ thuộc allocation rate

Hai service có cùng allocation rate vẫn có thể có tần suất và thời gian GC khác nhau do live set, heap sizing và collector.

Các yếu tố quan trọng:

1. **Heap size:** nếu collector tăng vùng young/khả năng cấp phát khi heap lớn hơn, thời gian giữa các young collections có thể kéo dài; điều này không được bảo đảm vì collector còn điều chỉnh theo pause target và chính sách riêng.
2. **Live set:** live set lớn làm giảm headroom và tăng công việc cần giữ/di chuyển/đánh dấu.
3. **Survival ratio:** tỷ lệ đối tượng sống qua collection ảnh hưởng survivor và promotion.
4. **Object lifetime:** vòng đời dài làm nhiều đối tượng đi qua nhiều chu kỳ và có thể vào old generation.
5. **Collector:** G1, Parallel, Serial, ZGC và Shenandoah có thuật toán, trigger và cách báo pause khác nhau.
6. **Pause target và throughput goal:** collector có thể điều chỉnh kích thước vùng nhớ và mức công việc để đáp ứng mục tiêu.
7. **Allocation pattern:** đối tượng lớn, humongous allocation hoặc burst cấp phát có thể tạo áp lực khác với cấp phát đều.
8. **Concurrent activity:** concurrent marking hoặc relocation có thể tiêu thụ CPU song song với ứng dụng và chịu ảnh hưởng của tốc độ cấp phát.
9. **Explicit GC và điều kiện runtime:** lời gọi yêu cầu GC hoặc các điều kiện đặc biệt có thể tạo collection ngoài nhịp cấp phát thông thường.

### 6.1. Collector generational

Với collector generational như G1 hoặc Parallel GC, giả thuyết về Eden, survivor, promotion và old generation thường hữu ích. Allocation rate cao thường làm young generation đầy nhanh hơn. Survival và promotion cao có thể làm old generation tăng, kích hoạt chu kỳ thu gom old hoặc mixed tùy collector.

Với G1, heap được chia thành region. Young collection và mixed collection chọn các region theo chính sách của collector. Không nên diễn giải mixed GC như một lần Full GC; cũng không thể dùng riêng số lần young GC để đánh giá toàn bộ áp lực.

### 6.2. Collector concurrent và các chế độ heap khác nhau

Một số collector tổ chức chu kỳ thu gom và vùng heap khác với mô hình young/old cổ điển. Chúng có thể chạy marking hoặc relocation đồng thời với ứng dụng để giảm pause, nhưng vẫn cần CPU và headroom.

Với ZGC hoặc Shenandoah, hãy kiểm tra chế độ và phiên bản JDK đang chạy. ZGC có chế độ generational ở các JDK hỗ trợ; cách tổ chức vùng nhớ và event không nhất thiết trùng với mô hình Eden/Survivor của G1 hoặc Parallel GC. Theo dõi chu kỳ concurrent, allocation stall, relocation/evacuation và metric do collector cung cấp. Chỉ dùng công thức Eden capacity / allocation rate khi collector thực sự có vùng cấp phát tương ứng và metric dung lượng có ý nghĩa.

### 6.3. Tần suất và thời gian pause là hai câu hỏi khác nhau

GC chạy nhiều lần với pause ngắn có thể tốt hơn một Full GC hiếm nhưng pause dài. Hãy theo dõi:

- Số collection theo loại trong mỗi phút.
- Pause time p50/p95/p99 hoặc phân bố sự kiện.
- Tổng thời gian pause trong cửa sổ.
- GC CPU time hoặc CPU usage nếu có thể đo.
- Heap occupancy trước/sau collection.
- Bytes được thu hồi và promotion.
- Allocation stall hoặc evacuation failure.

Tăng số lần GC không luôn làm ứng dụng chậm hơn nếu mỗi lần thu gom rất nhanh. Ngược lại, ít GC không bảo đảm tốt nếu heap đang giữ quá nhiều đối tượng và thiếu headroom.

## 7. Ví dụ định lượng: từ throughput đến GC pressure

Giả sử một API xử lý 2.000 request/giây. Mỗi request cấp phát trung bình 48 KiB đối tượng trên heap.

Allocation rate ước tính:

2.000 × 48 KiB = 96.000 KiB/giây ≈ **93,75 MiB/giây** nếu dùng 1 MiB = 1.024 KiB.

Trong 60 giây, tổng lượng cấp phát gần:

93,75 × 60 = **5.625 MiB**, tương đương khoảng 5,5 GiB.

Điều đó không có nghĩa ứng dụng cần heap 5,5 GB. Nếu phần lớn đối tượng chết ngay sau khi request hoàn tất, GC có thể thu hồi chúng qua young collections và heap steady-state nhỏ hơn nhiều.

Giả sử live set sau GC ổn định ở 1,4 GiB, heap max là 3 GiB và collector có đủ headroom cho vùng cấp phát, evacuation và hoạt động nền. Ứng dụng có thể xử lý tổng allocation nhiều lần dung lượng heap trong một phút mà không cần giữ toàn bộ lượng đó cùng lúc.

Nếu thay đổi code khiến mỗi request giữ thêm 20 KB trong cache không giới hạn, live set có thể tăng theo số request duy nhất. Khi đó, allocation rate có thể gần như không đổi nhưng heap sau GC tăng dần và old generation chịu áp lực lớn hơn.

### 7.1. Ước lượng young GC

Giả sử vùng Eden khả dụng trung bình là 750 MiB và allocation rate là 150 MiB/giây:

750 / 150 = **5 giây giữa các lần young GC**, theo mô hình đơn giản.

Nếu throughput tăng gấp đôi và allocation/work không đổi, allocation rate thành 300 MiB/giây:

750 / 300 = **2,5 giây**.

Trong thực tế, collector có thể điều chỉnh young size và các điều kiện khác nên khoảng thời gian thực tế sẽ khác. Hãy dùng log để kiểm chứng.

### 7.2. Ước lượng survivor và promotion

Giả sử trong một chu kỳ có 600 MB được cấp phát và 10% còn sống sau young collection:

600 MB × 10% = **60 MB survivor bytes**.

Nếu một phần đáng kể trong số này tiếp tục sống qua nhiều chu kỳ và được promotion, old occupancy sẽ tăng. Khi live set ổn định, lượng promotion cuối cùng phải được cân bằng bởi việc thu hồi ở old generation hoặc eviction của các cấu trúc giữ đối tượng. Nếu không, heap sẽ tiếp tục tăng.

Đây là mô hình khái niệm; không phải mọi byte survivor đều được promotion ngay và tỷ lệ sống sót cần được đo theo từng chu kỳ.

## 8. Concurrency làm thay đổi live set và allocation rate

Khi số request đang chạy tăng, mỗi request có thể giữ buffer, DTO, parser state, transaction context và các đối tượng trung gian. Vì vậy, tăng concurrency có thể làm tăng cả allocation rate tổng lẫn live set tạm thời.

### 8.1. Bộ nhớ theo request đồng thời

Nếu mỗi request đang hoạt động giữ trung bình 2 MiB đối tượng và có 300 request đồng thời, phần bộ nhớ gắn với request có thể lên tới:

2 MiB × 300 = **600 MiB**.

Đây là ước lượng đơn giản; các đối tượng có thể chia sẻ hoặc có kích thước khác nhau. Tuy vậy, nó cho thấy concurrency là một phần của memory budget.

### 8.2. Queue và backlog

Queue giữ message hoặc task chưa xử lý. Nếu mỗi phần tử chiếm trung bình 64 KiB và queue có 10.000 phần tử:

64 KiB × 10.000 ≈ **625 MiB** theo đơn vị 1 MiB = 1.024 KiB.

Khi arrival rate vượt throughput, queue tăng và live set tăng dù code xử lý mỗi phần tử không thay đổi. Đây là áp lực bộ nhớ do tải và giới hạn admission, không nhất thiết là leak.

Đặt giới hạn queue theo số phần tử và byte, áp dụng backpressure hoặc từ chối có kiểm soát khi đạt ngưỡng. Giảm concurrency và backlog có thể giảm live set mà không cần thay đổi thuật toán GC.

### 8.3. Cache và session

Cache và session có thể là phần lớn live set. Hãy đo số entry, estimated bytes, tuổi entry, eviction rate và phân bố kích thước. Một cache hit ratio cao không chứng minh cache có kích thước hợp lý.

Session hoặc context phải có TTL, giới hạn kích thước, invalidation và chính sách logout/expiry. Nếu tham chiếu tới object graph lớn, một entry nhỏ về số lượng vẫn có thể giữ nhiều MB.

## 9. Đo allocation rate, live set và GC

Không nên dựa vào một chỉ số heap used duy nhất. Cần kết hợp số liệu từ JVM, GC logs, JFR và container.

### 9.1. Metric cần thu thập

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Allocation | Bytes allocated/sec | Tốc độ tạo object |
| Allocation | Bytes allocated/work | Chi phí cấp phát trên mỗi request/job |
| Heap | Heap used trước và sau GC | Áp lực heap theo thời gian |
| Heap | Old generation occupancy hoặc old regions | Mức bộ nhớ sống lâu |
| Heap | Live set sau collection tương đương | Bộ nhớ còn được giữ lại |
| GC | Collection count theo loại | Nhịp thu gom |
| GC | Pause duration và tổng pause | Ảnh hưởng trực tiếp tới thời gian dừng |
| GC | GC CPU time hoặc tỷ lệ CPU dành cho GC | Chi phí tính toán của collector |
| GC | Promotion/survivor bytes | Lượng object sống qua young GC |
| Runtime | Allocation stall, evacuation failure, Full GC | Dấu hiệu thiếu headroom hoặc áp lực nghiêm trọng |
| Container | RSS/working set và memory limit | Tổng áp lực bộ nhớ ngoài heap |

### 9.2. Đọc GC logs

Với JDK hỗ trợ unified logging, có thể bật GC log khi khởi động JVM:

~~~shell
-Xlog:gc*,gc+heap=info,safepoint:file=gc.log:time,uptime,level,tags
~~~

Tùy JDK và collector, tag, mức log và nội dung sự kiện có thể khác. Không nên bật mức quá chi tiết lâu dài nếu chưa đánh giá dung lượng log và overhead.

Khi đọc log, hãy đối chiếu:

- Loại collection và nguyên nhân được ghi nhận.
- Heap occupancy trước/sau.
- Eden, survivor và old regions nếu collector cung cấp.
- Pause duration.
- Concurrent cycle bắt đầu/kết thúc.
- Promotion, evacuation hoặc allocation failure.
- Thời điểm so với throughput, p99 và CPU utilization.

Nếu young GC chạy dày nhưng heap sau GC thấp và ổn định, có thể đang có allocation churn. Nếu old occupancy tăng qua các chu kỳ và collection không thu hồi nhiều, điều tra retention hoặc live set lớn.

### 9.3. Dùng JFR

JFR có thể cung cấp sự kiện về GC, allocation, thread và CPU. Có thể bắt một recording có thời hạn:

~~~shell
jcmd PID JFR.start name=memory-check settings=profile duration=120s filename=memory-check.jfr
jfr summary memory-check.jfr
~~~

PID là process ID của JVM. Dùng JDK tool tương thích với tiến trình và công cụ phân tích JFR để xem sự kiện allocation, garbage collection, GC phase và thread. Tên event, mức chi tiết và sự kiện được bật phụ thuộc JDK, recording settings và cấu hình runtime.

JFR allocation sampling giúp tìm loại đối tượng hoặc stack cấp phát đáng chú ý. Sampling không nhất thiết ghi lại từng allocation, vì vậy không lấy số mẫu làm tổng byte chính xác nếu công cụ không cung cấp phép quy đổi tương ứng.

### 9.4. Heap dump và retained size

Khi live set tăng bất thường, heap dump có thể giúp tìm object graph đang giữ bộ nhớ. Xem:

- Dominator tree để tìm đối tượng chi phối phần lớn retained heap.
- Retained size thay vì chỉ shallow size.
- GC roots và đường tham chiếu tới object.
- Collection, cache, listener, ThreadLocal, session hoặc queue giữ đối tượng.
- Sự khác nhau giữa hai heap dump được chụp ở trạng thái tải tương đương.

Heap dump có thể tạm dừng hoặc gây áp lực bộ nhớ và chứa dữ liệu nhạy cảm. Hãy chọn thời điểm, môi trường và cách lưu trữ phù hợp; không chụp tùy tiện trên hệ thống đang gần cạn memory.

## 10. Phân tích các kịch bản thường gặp

### 10.1. Allocation rate tăng, live set không đổi

Ví dụ, sau một thay đổi serializer, allocation/work tăng từ 40 KB lên 90 KB nhưng heap sau GC vẫn ổn định. Young GC tăng tần suất và GC CPU tăng.

Khả năng cao là allocation churn tăng. Hãy dùng allocation profile tìm object trung gian, copy buffer hoặc collection mới. Nếu p99 vẫn đạt SLO nhưng CPU/work tăng, đây là cơ hội tối ưu hiệu quả và capacity.

### 10.2. Allocation rate ổn định, live set tăng

Ví dụ, throughput và allocation/work không đổi nhưng old occupancy tăng qua nhiều cửa sổ. Young GC vẫn diễn ra bình thường nhưng mixed/full collection thu hồi ngày càng ít.

Hãy điều tra cache, session, queue, listener và object graph. So sánh heap dump để xác định loại đối tượng và GC root giữ chúng.

### 10.3. Allocation rate và live set cùng tăng

Ví dụ, số request đồng thời tăng, mỗi request giữ payload lớn và đồng thời tạo nhiều object trung gian. Allocation rate tổng tăng, live set tạm thời cũng tăng; promotion và GC CPU có thể tăng.

Kiểm tra concurrency, queue, payload limit, thời gian giữ request context và allocation/work. Giảm admission hoặc xử lý theo streaming/batch nhỏ có thể giảm peak memory.

### 10.4. GC frequency cao nhưng allocation rate thấp

Đừng kết luận metric allocation sai ngay. Kiểm tra:

- Explicit GC hoặc thành phần gọi yêu cầu GC.
- Heap max quá nhỏ hoặc vùng cấp phát hữu dụng thấp.
- Promotion/old occupancy và concurrent cycle.
- Humongous allocation hoặc allocation burst không phản ánh trong trung bình dài.
- Collector policy và các trigger đặc thù.
- Metric allocation có bỏ qua native/off-heap hoặc chỉ đo một phạm vi thread không.

## 11. Thiết lập ngân sách heap từ live set và tải

Không nên chọn Xmx chỉ bằng cách nhân heap used hiện tại với một hệ số cố định. Cần đo live set ổn định trong tải đại diện, cộng phần working set tạm thời tăng thêm chưa nằm trong live set đó, rồi dành headroom cho allocation burst, evacuation và chính sách của collector.

Một mô hình khái niệm:

**Heap budget cần thiết ≈ live set ổn định + working set tạm thời tăng thêm + headroom cho GC + biên an toàn**

Trong đó:

- **Live set ổn định:** đối tượng nghiệp vụ và cấu trúc dùng chung còn cần.
- **Working set tạm thời tăng thêm:** phần object graph của request đồng thời, queue và batch đang xử lý chưa được tính trong live set ổn định.
- **Headroom cho GC:** không gian dự phòng cho survivor capacity, copy/evacuation và biến động allocation theo collector.
- **Biên an toàn:** dự phòng cho burst, tăng trưởng dữ liệu và sai số đo.

Đây là mô hình lập ngân sách, không phải công thức thay thế cho tuning collector. Cần kiểm chứng bằng load test và GC logs.

### 11.1. Heap và container memory

Xmx không phải tổng memory của tiến trình. Container còn cần bộ nhớ cho:

- Metaspace và code cache.
- Thread stacks.
- Direct buffers và native allocations.
- JNI hoặc thư viện native.
- Memory-mapped files.
- Agent, profiler và các thành phần phụ.

Vì vậy, container memory limit phải lớn hơn heap max đủ để bao phủ non-heap/native memory và headroom của hệ điều hành. Heap tăng có thể làm container vượt limit dù GC hoạt động bình thường.

### 11.2. Ngân sách theo replica

Nếu một service chạy N replica, tổng memory của cụm có thể tăng theo N, nhưng live set từng replica phụ thuộc cách phân phối request, cache local và session affinity. Không chia đơn giản tổng heap cho số replica nếu mỗi replica có cache hoặc workload khác nhau.

Đo per-instance và cả tổng service. Một replica nhận traffic lệch hoặc giữ cache lớn có thể chạm giới hạn trước các replica còn lại.

### 11.3. Không tối ưu chỉ để giảm số lần GC

Tăng heap có thể kéo dài khoảng cách giữa các young GC nếu collector tăng vùng cấp phát tương ứng, nhưng không bảo đảm giảm tần suất trong mọi collector. Heap lớn hơn cũng làm tăng lượng memory chiếm dụng và có thể tăng chi phí một số chu kỳ thu gom. Giảm young generation có thể thay đổi promotion và old pressure. Điều chỉnh collector hoặc pause target có thể ảnh hưởng throughput.

Mục tiêu cần là đáp ứng đồng thời:

- Latency và pause trong SLO.
- Throughput đạt tải cam kết.
- GC CPU overhead nằm trong ngân sách.
- Heap và container có headroom.
- Live set ổn định và không tăng ngoài dự kiến.

## 12. Quy trình chẩn đoán và tối ưu

**1. Chốt workload.** Ghi arrival rate, throughput, workload mix, payload, concurrency và số replica.

**2. Đo allocation rate.** Lấy tổng byte cấp phát theo thời gian và byte trên mỗi đơn vị công việc.

**3. Đo live set.** Quan sát heap occupancy sau các collection tương đương, old occupancy và xu hướng qua thời gian.

**4. Đo GC.** Ghi collection count theo loại, pause, GC CPU, promotion, bytes thu hồi và các dấu hiệu failure.

**5. Phân loại triệu chứng.** Xác định allocation churn, retention, workload growth, heap budget thiếu hoặc collector trigger đặc thù.

**6. Tìm nguồn cấp phát hoặc giữ tham chiếu.** Dùng JFR allocation events, allocation profile, heap dump và dominator tree.

**7. Đặt giả thuyết cụ thể.** Ví dụ: giảm copy byte array, giới hạn cache, rút ngắn thời gian giữ request context hoặc giảm concurrency của batch.

**8. Thay đổi có kiểm soát.** Giữ workload và môi trường tương đương, thay đổi một nhóm yếu tố chính rồi chạy lại.

**9. So sánh trước/sau.** Đối chiếu allocation/work, live set, GC frequency, pause, GC CPU, throughput, p95/p99 và container memory.

**10. Lưu bằng chứng.** Ghi phiên bản, cấu hình JVM, collector, heap size, workload, GC logs, JFR và kết luận có phạm vi rõ.

## 13. Những sai lầm thường gặp

- **Đồng nhất allocation rate với heap used:** tổng byte đã cấp phát có thể lớn hơn heap nhiều lần.
- **Đồng nhất heap used tức thời với live set:** số liệu trước GC chứa cả đối tượng sắp được thu hồi.
- **Cho rằng allocation rate cao luôn là leak:** churn có thể cao trong khi live set ổn định.
- **Cho rằng live set cao luôn là leak:** cache hoặc dữ liệu nghiệp vụ có thể hợp lệ nhưng cần budget.
- **Chỉ đếm số lần GC:** bỏ qua pause, CPU, bytes thu hồi và loại collection.
- **Dùng một công thức Eden cố định cho mọi collector:** vùng cấp phát và trigger thay đổi theo thuật toán.
- **Chỉ xem heap mà bỏ qua container memory:** native, direct buffer và thread stack vẫn tiêu thụ RAM.
- **Tăng Xmx để che retention:** heap lớn hơn chỉ trì hoãn vấn đề nếu object graph vẫn tăng.
- **So sánh hai lần đo khác workload:** throughput, payload và concurrency làm allocation/live set thay đổi.
- **Lấy allocation sample làm tổng byte chính xác:** sampling có thể không ghi nhận mọi allocation.
- **Không kiểm tra queue và request đang chạy:** backlog có thể là phần lớn live set tạm thời.
- **Chỉ chụp một heap dump:** không thể suy ra xu hướng tăng trưởng nếu thiếu mốc so sánh.

## 14. Checklist đánh giá allocation và GC

- [ ] Đã đo allocation rate theo thời gian và allocation/work.
- [ ] Đã ghi throughput, workload mix, payload và concurrency cùng cửa sổ.
- [ ] Đã quan sát heap sau GC và old occupancy qua nhiều chu kỳ.
- [ ] Đã phân biệt allocation churn với live set tăng.
- [ ] Đã đo GC count theo loại, pause distribution và GC CPU overhead.
- [ ] Đã kiểm tra survivor, promotion và bytes thu hồi khi collector cung cấp.
- [ ] Đã kiểm tra collector, JDK version, heap max và runtime flags.
- [ ] Đã kiểm tra CPU throttling và container memory limit.
- [ ] Đã dùng allocation profile/JFR để tìm nguồn tạo object khi cần.
- [ ] Đã dùng heap dump/dominator tree để tìm retained object khi live set tăng.
- [ ] Đã kiểm tra cache, session, queue, ThreadLocal và request context.
- [ ] Đã đặt heap budget có working set và headroom phù hợp.
- [ ] Đã kiểm tra tải kéo dài, burst và khả năng phục hồi sau khi tải giảm.
- [ ] Đã xác nhận latency, throughput, GC và memory guardrails sau thay đổi.

Allocation rate cho biết tốc độ ứng dụng tạo ra bộ nhớ mới; live set cho biết lượng bộ nhớ tiếp tục được giữ; GC frequency phản ánh cách collector xử lý dòng cấp phát và áp lực heap trong điều kiện cụ thể. Đo cả ba trong cùng bối cảnh tải giúp phân biệt churn với retention, hiểu nguyên nhân GC chạy dày và đặt ngân sách bộ nhớ có căn cứ.
