# Phân biệt tốc độ cấp phát với lượng dữ liệu còn sống

Khi quan sát heap của một ứng dụng Java, hai câu hỏi thường bị nhầm lẫn là: **ứng dụng tạo object mới nhanh đến mức nào** và **có bao nhiêu dữ liệu vẫn còn được giữ trong bộ nhớ**. Câu hỏi thứ nhất được trả lời bằng *allocation rate* (tốc độ cấp phát). Câu hỏi thứ hai được mô tả bằng *live set* hoặc lượng dữ liệu còn sống sau thu hồi, tùy cách đo và collector.

Hai đại lượng có liên quan nhưng không thay thế cho nhau. Một API có thể tạo hàng trăm MiB object mỗi giây nhưng phần lớn object chỉ tồn tại vài mili giây; live set vẫn ổn định. Ngược lại, một service có allocation rate thấp nhưng cache hoặc queue giữ object lâu ngày, khiến live set tăng dần. Nếu chỉ nhìn heap usage tại một thời điểm, rất khó phân biệt hai tình huống này.

Trong quản lý tài nguyên runtime, phân biệt đúng allocation rate và live set giúp giải thích GC, dự báo nhu cầu heap, phát hiện retention bất thường và chọn biện pháp xử lý phù hợp. Đây cũng là cơ sở để kiểm soát request đồng thời, batch, cache và vòng đời object.

## 1. Hai đại lượng trả lời hai câu hỏi khác nhau

### 1.1. Allocation rate: tốc độ tạo dữ liệu mới

Allocation rate là lượng bộ nhớ heap mới được cấp phát trong một đơn vị thời gian. Có thể biểu diễn bằng bytes/s, KiB/s hoặc MiB/s. Một số công cụ còn đo số object được tạo mỗi giây hoặc phân bố allocation theo class.

Ví dụ, nếu ứng dụng cấp phát tổng cộng 600 MiB trong 10 giây thì allocation rate trung bình trong khoảng đo là:

\[
R_{alloc} = \frac{600\ \text{MiB}}{10\ \text{s}} = 60\ \text{MiB/s}
\]

Đây là lượng bộ nhớ mới được tạo ra trong khoảng thời gian đó. Nó không cho biết 600 MiB ấy vẫn còn nằm trên heap hay đã được GC thu hồi.

Allocation bao gồm kích thước thực tế của object trên heap: object header, field, tham chiếu, padding/alignment và các array/object được tạo kèm. Vì vậy, kích thước payload nghiệp vụ không nhất thiết bằng số byte JVM cấp phát. Ví dụ, một DTO chứa vài field có thể kéo theo nhiều object chuỗi, collection và array.

### 1.2. Live set: lượng object còn được giữ

Live set là lượng dữ liệu thuộc các object còn reachable từ GC roots tại thời điểm GC xác định object sống. GC roots thường gồm tham chiếu từ stack của thread đang hoạt động, static field, JNI handle và một số cấu trúc nội bộ JVM. Object được giữ thông qua chuỗi tham chiếu từ các root có thể tiếp tục tồn tại sau GC.

Trong thực hành, người vận hành thường dùng heap occupancy sau một chu kỳ thu hồi phù hợp làm chỉ báo gần đúng cho lượng dữ liệu còn sống. Tuy nhiên, con số này phụ thuộc collector và loại chu kỳ: sau young GC, old generation vẫn chứa object sống từ trước; sau concurrent cycle, thời điểm và cách cập nhật số liệu có thể khác. Vì vậy, khi nói “live set”, cần ghi rõ nó được đo ở thời điểm nào và theo metric nào.

Một object còn reachable chưa chắc còn cần thiết về mặt nghiệp vụ. Ví dụ, cache không có giới hạn có thể giữ dữ liệu không còn được truy cập; listener đã quên đăng ký hủy vẫn giữ một graph object. GC không thể tự thu hồi object còn reachable, kể cả khi ứng dụng không còn ý định sử dụng chúng.

### 1.3. Heap used tại một thời điểm không phải live set

Heap used là lượng heap JVM đang tính là đã sử dụng tại thời điểm lấy mẫu. Trong đó có thể bao gồm:

- Object còn sống và đang được ứng dụng sử dụng.
- Object đã không còn reachable nhưng chưa được GC thu hồi.
- Vùng nhớ đã được cấp phát cho object tạm thời trong các request đang chạy.

Vì vậy, heap used thường dao động theo chu kỳ cấp phát và GC. Sau một đợt thu hồi, mức sử dụng có thể giảm; giữa hai lần GC, nó có thể tăng nhanh dù lượng dữ liệu còn sống gần như không đổi.

| Đại lượng | Đơn vị thường gặp | Trả lời câu hỏi |
|---|---|---|
| Allocation rate | MiB/s, bytes/request, objects/s | Dữ liệu mới được tạo nhanh đến đâu? |
| Live set | MiB hoặc GiB | Sau thu hồi, object còn được giữ chiếm bao nhiêu? |
| Heap used | MiB hoặc GiB | Tại thời điểm đo, JVM đang tính bao nhiêu heap đã sử dụng? |
| Heap committed | MiB hoặc GiB | JVM đã cam kết bao nhiêu vùng heap với hệ điều hành? |
| Heap max | MiB hoặc GiB | Giới hạn heap tối đa được cấu hình/nhận diện là bao nhiêu? |

## 2. Allocation rate được hình thành như thế nào?

Một workload thường tạo object ở nhiều giai đoạn: parse request, validate, chuyển đổi DTO, truy vấn, gom kết quả, serialize response và ghi log. Allocation rate phụ thuộc số lượng request, kích thước dữ liệu và số object được tạo cho mỗi đơn vị công việc.

Có thể ước lượng từ throughput:

\[
R_{alloc} \approx \lambda \times A_{request}
\]

Trong đó:

- \(R_{alloc}\): allocation rate, tính bằng byte/giây.
- \(\lambda\): throughput, tính bằng request/giây.
- \(A_{request}\): số byte heap được cấp phát trung bình cho một request.

**Ví dụ:** một API xử lý 200 request/giây, mỗi request cấp phát trung bình 250 KiB:

\[
200 \times 250\ \text{KiB/s} = 50{,}000\ \text{KiB/s}
\]

Tương đương khoảng 48,8 MiB/s. Nếu throughput tăng gấp đôi và bytes/request không đổi, allocation rate cũng tăng gần gấp đôi.

Đây là ước lượng trung bình. Trong thực tế, request có thể có kích thước khác nhau, một số request tạo nhiều object hơn, batch có thể cấp phát theo đợt và các tác vụ nền cũng tạo object. Nên đo theo endpoint hoặc loại công việc nếu cần hiểu chính xác hơn.

### 2.1. Allocation count và allocation bytes

Hai phép đo này bổ sung cho nhau:

- **Object count:** số object được tạo trong một khoảng thời gian. Nhiều object nhỏ có thể làm tăng số lần cấp phát và chi phí quản lý.
- **Allocated bytes:** tổng kích thước bộ nhớ heap được cấp phát. Một vài array lớn có thể chiếm nhiều bytes dù object count thấp.

Ví dụ:

| Workload | Object được tạo | Tổng allocation | Nhận xét |
|---|---:|---:|---|
| A | 2.000.000 object nhỏ | 120 MiB | Nhiều object, chi phí trên từng allocation và tracing cần được xem xét |
| B | 4.000 array lớn | 300 MiB | Ít object hơn nhưng lượng byte cấp phát lớn |

Không nên chỉ xếp hạng class theo số object hoặc chỉ theo bytes. Cả hai góc nhìn có thể dẫn tới cách tối ưu khác nhau.

### 2.2. Allocation theo thread

Trong HotSpot, nhiều object nhỏ có thể được cấp phát qua Thread-Local Allocation Buffer (TLAB). Mỗi thread có vùng cấp phát riêng, giúp giảm nhu cầu đồng bộ trên đường cấp phát phổ biến. Khi TLAB hết chỗ hoặc allocation không phù hợp, JVM có thể cấp TLAB mới hoặc dùng slow path.

Do đó, số liệu allocation theo thread có thể giúp phát hiện worker nào tạo nhiều object. Một nhóm thread xử lý request lớn có thể chiếm phần lớn allocation dù số thread tổng thể không cao. Ngược lại, tăng số thread có thể làm tổng allocation tăng vì có nhiều request được xử lý đồng thời.

## 3. Live set phụ thuộc vào thời gian sống và tham chiếu

### 3.1. Object chết nhanh và object sống lâu

Nhiều object được tạo ra chỉ để phục vụ một thao tác ngắn:

- Buffer hoặc object tạm thời khi parse JSON.
- DTO trung gian khi ánh xạ dữ liệu.
- Iterator, lambda capture hoặc collection tạm trong một phép biến đổi.
- String/byte array được tạo khi serialize hoặc chuẩn hóa dữ liệu.

Nếu không còn tham chiếu mạnh tới các object này sau khi request hoàn tất, GC có thể thu hồi chúng. Chúng làm allocation rate tăng nhưng không nhất thiết làm live set tăng tương ứng.

Object sống lâu thường được giữ bởi cache, session, cấu hình, singleton, queue, listener, thread-local hoặc dữ liệu dùng chung. Nếu các tham chiếu này còn tồn tại, GC phải coi object là reachable.

### 3.2. Tỷ lệ sống sót và promotion

Với collector phân thế hệ, object mới thường được đặt ở vùng trẻ. Object chết sớm có thể được thu hồi trong young collection. Object sống qua nhiều chu kỳ có thể được chuyển sang vùng quản lý object lâu sống (promotion), tùy collector.

Các chỉ số cần quan tâm:

- **Survival rate:** tỷ lệ object hoặc bytes còn sống qua một hoặc nhiều chu kỳ thu hồi trẻ.
- **Promotion rate:** tốc độ object được chuyển sang vùng lâu sống.
- **Old-generation occupancy:** mức sử dụng vùng chứa object lâu sống theo cách collector báo cáo.
- **Post-GC occupancy:** mức heap còn sử dụng sau một loại GC được xác định.

Survival rate cao không nhất thiết là lỗi: cache hoặc dữ liệu phiên đang hoạt động có thể cần tồn tại lâu. Nhưng nếu promotion tăng đột ngột sau một thay đổi, hãy kiểm tra batch, queue, cache và số request đồng thời có giữ object lâu hơn trước hay không.

### 3.3. Reachable không đồng nghĩa còn cần thiết

GC chỉ dựa trên khả năng reachability, không hiểu ý nghĩa nghiệp vụ. Ví dụ:

```java
final class UserRegistry {
    private static final Map<String, UserSession> sessions = new HashMap<>();

    void add(String id, UserSession session) {
        sessions.put(id, session);
    }
}
```

Nếu session đã hết hạn nhưng không được xóa khỏi `sessions`, static map vẫn giữ tham chiếu tới session. Session và toàn bộ object graph mà nó tham chiếu tiếp tục reachable. GC không thể tự kết luận rằng session đã hết hạn theo nghiệp vụ.

Đây là dạng retention có thể dẫn tới memory leak ở cấp ứng dụng. Cần có TTL, eviction, cleanup theo sự kiện hoặc giới hạn số phần tử phù hợp với yêu cầu nghiệp vụ.

## 4. Bốn tình huống kết hợp allocation rate và live set

Phân loại hai đại lượng cùng nhau giúp định hướng điều tra:

| Allocation rate | Live set | Diễn giải thường gặp | Hướng kiểm tra |
|---|---|---|---|
| Cao | Thấp và ổn định | Nhiều object tạm thời, object chết nhanh | Allocation profile, GC frequency/CPU, object churn |
| Thấp | Cao hoặc tăng dần | Cache/queue/session giữ object lâu, retention hoặc leak | Heap dump, dominator tree, đường tham chiếu, TTL/eviction |
| Cao | Cao hoặc tăng dần | Tải lớn, dữ liệu lớn được giữ, queue/batch hoặc cache phình | Bytes/request, concurrency, live set, promotion, queue depth |
| Thấp | Thấp và ổn định | Workload ít tạo object, working set nhỏ | Thường là trạng thái bình thường; vẫn theo dõi xu hướng |

Các tình huống này là gợi ý, không phải kết luận tự động. Ví dụ, live set cao có thể hoàn toàn hợp lệ nếu ứng dụng cần giữ một tập dữ liệu lớn; allocation rate thấp không loại trừ native memory leak hoặc direct buffer tăng ngoài heap.

### 4.1. Allocation cao, live set thấp

Giả sử mỗi request tạo 1 MiB object tạm thời rồi kết thúc, trong khi throughput là 100 request/giây. Allocation rate xấp xỉ 100 MiB/s. Nếu các object không còn được tham chiếu sau khi request hoàn tất, live set có thể vẫn quanh một mức nền nhỏ.

Dấu hiệu thường thấy:

- Allocation bytes/request hoặc objects/s cao.
- Heap used tăng nhanh giữa các lần GC rồi giảm sau GC.
- Heap after GC tương đối ổn định.
- GC chạy thường xuyên; CPU dành cho GC có thể tăng.

Hướng xử lý là tìm object churn: giảm copy không cần thiết, tránh parse/serialize lặp, giới hạn kích thước batch, dùng streaming hoặc chọn cấu trúc dữ liệu phù hợp. Không cần cố giảm allocation bằng pooling nếu object nhỏ và fast path cấp phát đã rẻ; pooling có thể làm live set tăng.

### 4.2. Allocation thấp, live set cao

Giả sử một service chỉ cấp phát thêm 5 MiB/s nhưng cache giữ 3 GiB dữ liệu. GC có thể phải giữ một working set lớn qua nhiều chu kỳ. Nếu cache tiếp tục tăng mà không có eviction, live set sẽ tăng dù allocation rate hiện tại không cao.

Hướng điều tra:

- Xem heap dump và dominator tree để tìm object giữ nhiều bộ nhớ.
- Lần từ GC root tới map, queue, static field, ThreadLocal hoặc listener đang giữ object.
- Kiểm tra cache size, TTL, eviction policy và số session đang hoạt động.
- Xác định object nào còn cần theo nghiệp vụ và object nào đã hết hạn nhưng vẫn reachable.

### 4.3. Cả allocation và live set đều cao

Tình huống này thường xuất hiện khi ứng dụng xử lý nhiều dữ liệu đồng thời và giữ một phần lớn dữ liệu đó trong heap. Ví dụ, API tải toàn bộ kết quả query vào list, tạo DTO cho từng bản ghi, rồi giữ các list trong queue để xử lý tiếp. Allocation tăng do tạo object mới; live set tăng do các list và task chưa được giải phóng.

Biện pháp thường là giới hạn số request in-flight, giới hạn queue, phân trang, xử lý theo batch nhỏ hoặc streaming. Cần xem cả throughput và thời gian giữ object: giảm allocation mỗi request nhưng tăng thời gian giữ object có thể làm live set không giảm.

## 5. Mối quan hệ với concurrency và thời gian giữ object

Một request đang chạy thường giữ một phần object graph: request body, DTO, kết quả truy vấn, buffer, context và dữ liệu phục vụ response. Khi số request đồng thời tăng, số object graph đang sống có thể tăng theo.

Có thể dùng mô hình gần đúng:

\[
M_{live} \approx M_{shared} + N_{inflight} \times M_{request} + M_{queued}
\]

Trong đó:

- \(M_{shared}\): dữ liệu dùng chung như cache và cấu hình.
- \(N_{inflight}\): số request đang được xử lý.
- \(M_{request}\): lượng dữ liệu còn sống trung bình gắn với một request đang chạy.
- \(M_{queued}\): dữ liệu được giữ bởi task/message đang chờ.

Đây là mô hình ước lượng, không phải công thức chính xác cho mọi object graph. Một số object dùng chung giữa request; một số request giữ ít dữ liệu hơn hoặc nhiều hơn mức trung bình.

**Ví dụ:** service có 80 request đang chạy, mỗi request giữ trung bình 3 MiB object, cache dùng chung 500 MiB và queue giữ 120 MiB:

\[
M_{live} \approx 500 + 80 \times 3 + 120 = 860\ \text{MiB}
\]

Nếu tăng concurrency từ 80 lên 160 mà các yếu tố khác giữ nguyên, phần memory gắn với request có thể tăng gần gấp đôi. Vì vậy, tăng worker hoặc queue limit có thể làm live set tăng ngay cả khi allocation bytes/request không đổi.

### 5.1. Little's Law và số request đang giữ dữ liệu

Định luật Little:

\[
L = \lambda \times W
\]

Trong đó \(L\) là số request trung bình trong hệ thống, \(\lambda\) là throughput và \(W\) là thời gian trung bình một request ở trong hệ thống.

Nếu service xử lý 100 request/giây và thời gian một request trung bình là 0,3 giây, số request in-flight trung bình xấp xỉ 30. Nếu dependency chậm làm thời gian request tăng lên 1,2 giây trong khi throughput vẫn là 100 request/giây, số request in-flight có thể tăng lên khoảng 120. Các request chờ lâu hơn có thể tiếp tục giữ body, context, buffer và kết quả truy vấn, làm live set tăng.

Do đó, timeout, backpressure và giới hạn concurrency không chỉ bảo vệ thread hoặc connection pool; chúng còn giới hạn lượng object sống đồng thời.

## 6. Đo allocation rate

Không thể suy ra allocation rate chỉ từ heap used. Cần dùng công cụ quan sát allocation hoặc ước lượng từ thay đổi workload.

### 6.1. Java Flight Recorder

JFR có thể ghi các sự kiện allocation để tìm class và call path tạo object. Tùy JDK và cấu hình recording, các event có thể bao gồm allocation sample hoặc thông tin về object được cấp phát trong TLAB/ngoài TLAB.

Ví dụ khởi động recording bằng JFR trên HotSpot:

```bash
jcmd <pid> JFR.start name=allocation-check settings=profile duration=60s filename=allocation-check.jfr
```

Mở file bằng Java Mission Control hoặc công cụ hỗ trợ JFR, xem allocation theo class và stack trace. Cấu hình `profile` có thể lấy mẫu thay vì ghi mọi allocation; do đó số liệu có thể là ước lượng. Cần đọc loại event, sampling weight và phiên bản JDK trước khi coi kết quả là tổng allocation chính xác.

### 6.2. Allocation profiler

Profiler có thể xếp hạng class theo số object hoặc bytes được cấp phát và hiển thị call path. Khi đọc kết quả, kiểm tra:

- Số byte được cấp phát theo class.
- Số object được tạo theo class.
- Call path tạo ra allocation.
- Thread hoặc nhóm workload tạo allocation.
- Công cụ đang đo chính xác hay sampling/ước lượng.

Class có allocation bytes cao không nhất thiết là class cần sửa. Nó có thể là object đầu ra bắt buộc. Hãy xem caller và hỏi liệu số lượng object, kích thước hoặc số lần tạo có thể giảm mà không đổi kết quả nghiệp vụ không.

### 6.3. Ước lượng từ throughput

Nếu chưa có allocation profiler, có thể chạy workload cố định và ước lượng bytes/request bằng công cụ benchmark hoặc số liệu allocation JVM phù hợp. Sau đó nhân với throughput để ước lượng allocation rate. Cần ghi rõ thời gian warm-up, concurrency, kích thước request và tác vụ nền.

## 7. Đo live set và tìm object đang được giữ

### 7.1. Heap metrics sau GC

Theo dõi heap used/committed, mức sử dụng từng memory pool và occupancy sau các chu kỳ GC. Đường nền sau GC giúp đánh giá lượng object còn giữ lại. Cần phân biệt young collection, mixed collection, old/full collection và các metric do collector cung cấp; không so sánh các mốc khác loại như thể chúng cùng ý nghĩa.

Một xu hướng hữu ích là so sánh post-GC occupancy qua nhiều chu kỳ dưới workload tương đương:

- Đường nền ổn định: live set có thể ổn định.
- Đường nền tăng dần: object retention, cache/queue tăng hoặc workload đang giữ nhiều dữ liệu hơn.
- Đường nền giảm sau khi tải kết thúc: object gắn với request có thể được giải phóng khi workload dừng.
- Đường nền không giảm dù tải đã kết thúc: cần tìm tham chiếu còn giữ object hoặc dữ liệu dùng chung hợp lệ.

### 7.2. Heap dump và dominator tree

Heap dump là ảnh chụp các object trong heap tại một thời điểm. Công cụ như Eclipse MAT có thể phân tích:

- **Shallow size:** kích thước bản thân object, không tính các object mà nó tham chiếu.
- **Retained size:** lượng bộ nhớ có thể được giải phóng nếu object hoặc nhóm object bị loại khỏi graph tham chiếu theo phân tích dominator.
- **Dominator tree:** xác định object nào giữ một vùng lớn của object graph.
- **Path to GC roots:** lần ngược các tham chiếu khiến object tiếp tục reachable.

Heap dump hữu ích để tìm object đang được giữ và nguyên nhân retention. Nó không đo allocation rate theo thời gian; muốn đo tốc độ cấp phát cần profiler hoặc dữ liệu theo khoảng thời gian.

### 7.3. Class histogram

Class histogram cho biết số instance và tổng shallow size theo class tại thời điểm lấy mẫu. Nó giúp tìm class có số lượng hoặc tổng dung lượng lớn, nhưng không cho biết ai giữ chúng và vì sao chúng còn sống. Khi cần biết đường giữ object, chuyển sang heap dump và dominator/path-to-GC-roots.

### 7.4. Không dùng một lần `System.gc()` làm bằng chứng duy nhất

Gọi `System.gc()` không bảo đảm mọi collector thực hiện full collection theo cùng cách; lời gọi có thể bị bỏ qua hoặc thay đổi theo cờ JVM. Nó cũng có thể tạo pause và làm thay đổi trạng thái đang điều tra. Đánh giá live set nên dựa trên GC event/metrics phù hợp, nhiều lần quan sát và heap dump khi cần.

## 8. Diễn giải xu hướng theo thời gian

Một snapshot đơn lẻ hiếm khi đủ để kết luận. Hãy xem allocation rate, heap used và post-GC occupancy cùng một trục thời gian.

```text
Heap usage
  ^
  |       /\        /\        /\
  |      /  \      /  \      /  \
  |_____/    \____/    \____/    \___
  |     ^         ^         ^
  |   GC event  GC event  GC event
  +------------------------------------> Time
```

Đường heap used có dạng tăng rồi giảm sau GC. Nếu đáy sau GC gần như không đổi, lượng object còn sống có thể ổn định dù allocation rate cao. Nếu đáy tăng dần qua các chu kỳ tương đương, lượng dữ liệu được giữ lại đang tăng hoặc collector chưa thu hồi cùng một phạm vi ở các mốc đo.

Khi điều tra, hãy ghi:

- Throughput và concurrency trong mỗi khoảng đo.
- Allocation bytes/s và bytes/request.
- Heap used trước/sau từng loại GC.
- Old-generation occupancy hoặc metric tương ứng của collector.
- Queue depth, cache size và số session/request đang hoạt động.
- Thời điểm deploy, thay đổi cấu hình hoặc thay đổi kích thước dữ liệu.

Nếu throughput tăng gấp đôi, allocation rate và live set có thể cùng tăng do tải lớn hơn mà không phải leak. Cần so sánh ở cùng throughput hoặc chuẩn hóa theo request trước khi kết luận.

## 9. Chọn cách xử lý theo kiểu dữ liệu

### 9.1. Allocation cao nhưng live set ổn định

Ưu tiên giảm object churn nếu profiling cho thấy chi phí này đáng kể:

- Tránh tạo nhiều bản sao chuỗi/byte array không cần thiết.
- Không parse hoặc serialize cùng dữ liệu nhiều lần.
- Dùng primitive khi phù hợp để tránh boxing.
- Chọn collection phù hợp và khởi tạo capacity hợp lý để giảm resize.
- Xử lý theo streaming hoặc batch giới hạn thay vì materialize toàn bộ dữ liệu.
- Giảm object trung gian trong pipeline mapping.

Đo lại CPU/request, allocation bytes/request, GC CPU, pause và throughput. Không đánh đổi khả năng đọc/bảo trì chỉ để giảm một lượng allocation nhỏ không ảnh hưởng hiệu năng.

### 9.2. Allocation thấp nhưng live set tăng

Ưu tiên tìm nguồn giữ tham chiếu:

- Cache không có maximum size hoặc eviction.
- Map/session registry không xóa entry hết hạn.
- Queue giữ message/task lâu hơn dự kiến.
- Listener, callback hoặc observer không được unregister.
- ThreadLocal giữ object sau khi worker xử lý xong request.
- Static collection hoặc singleton giữ graph object ngoài vòng đời nghiệp vụ.
- Buffer hoặc kết quả query được giữ trong context dài hạn.

Dùng heap dump, dominator tree và path to GC roots để xác định owner. Sau đó thiết kế TTL, eviction, giới hạn queue, cleanup hoặc chuyển dữ liệu sang nơi lưu trữ phù hợp.

### 9.3. Allocation và live set cùng cao

Kiểm soát cả tốc độ tạo lẫn số lượng dữ liệu đang giữ:

- Giảm kích thước dữ liệu được materialize.
- Giới hạn concurrency và queue depth.
- Chia batch nhỏ và giải phóng tham chiếu sau mỗi batch.
- Dùng pagination/streaming khi không cần giữ toàn bộ kết quả.
- Đặt giới hạn cache và thời gian sống.
- Áp dụng backpressure khi producer nhanh hơn consumer.

### 9.4. Khi live set cao nhưng hợp lệ

Một số ứng dụng cần giữ dataset lớn để phục vụ truy vấn nhanh. Nếu live set ổn định và có mục đích rõ ràng, đây có thể là working set hợp lệ chứ không phải leak. Khi đó cần:

- Đưa dung lượng cache/dataset vào memory budget.
- Kiểm tra headroom cho native memory và biến động tải.
- Đảm bảo memory limit container đủ cho toàn process.
- Đặt ngưỡng eviction hoặc giới hạn dữ liệu khi hệ thống cần bảo vệ trước burst.
- Theo dõi thời gian truy cập và tỷ lệ hit để xác nhận chi phí bộ nhớ mang lại lợi ích.

## 10. Ví dụ điều tra một service Java

Giả sử service xử lý 150 request/giây. Mỗi request đọc một tập bản ghi, tạo DTO và đưa kết quả vào queue để worker khác xử lý. Sau khi quan sát ở tải ổn định, nhóm vận hành thu được số liệu giả định:

| Chỉ số | Giá trị ban đầu |
|---|---:|
| Throughput | 150 request/s |
| Allocation bytes/request | 320 KiB |
| Allocation rate | Khoảng 46,9 MiB/s |
| Heap used giữa các lần GC | Dao động 1,0–2,2 GiB |
| Heap occupancy sau GC | Tăng từ 650 MiB lên 1,1 GiB trong 30 phút |
| Queue depth | Tăng liên tục trong giờ cao điểm |

Allocation rate được tính gần đúng:

\[
150 \times 320\ \text{KiB/s} = 48{,}000\ \text{KiB/s}
\]

Tương đương khoảng 46,9 MiB/s. Heap used dao động theo GC, nhưng đáy sau GC cũng tăng. Queue depth tăng cùng thời điểm, gợi ý object đang được giữ trong các task chờ.

Nhóm vận hành lấy heap dump và thấy một queue giữ nhiều message object; mỗi message tham chiếu tới danh sách DTO và byte array payload. Dominator tree cho thấy queue và các node liên quan giữ phần lớn retained heap. Đây là bằng chứng về retention ở queue, không chỉ là object churn.

Nhóm xử lý bằng cách giới hạn queue capacity, áp dụng backpressure lên producer và giảm kích thước batch. Sau thay đổi, cần đo lại cùng throughput: allocation bytes/request có thể chỉ giảm nhẹ, nhưng queue depth và post-GC occupancy có thể ổn định hơn. Nếu queue đầy, ứng dụng cần có chính sách rõ ràng như chờ có giới hạn, reject hoặc lưu bền vững; không được bỏ dữ liệu nghiệp vụ một cách âm thầm.

Ví dụ này cho thấy allocation rate và live set cần được đọc cùng queue depth. Nếu chỉ nhìn allocation rate, có thể tập trung tối ưu DTO dù nguyên nhân khiến heap tăng là dữ liệu bị giữ trong hàng đợi.

## 11. Những nhầm lẫn thường gặp

- **“Heap used tăng nghĩa là live set tăng.”** Object rác chưa được GC thu hồi cũng nằm trong heap used.
- **“Allocation rate cao nghĩa là memory leak.”** Object churn có thể cao trong khi live set ổn định.
- **“Allocation rate thấp nghĩa là không thể OOM.”** Cache, queue hoặc object graph sống lâu vẫn có thể chiếm gần hết heap.
- **“Heap sau một young GC chính là toàn bộ live set.”** Old generation và các vùng khác có thể chưa được thu hồi trong chu kỳ đó.
- **“Object còn reachable chắc chắn còn cần thiết.”** GC chỉ xét tham chiếu, không hiểu trạng thái nghiệp vụ.
- **“Heap dump cho biết allocation rate.”** Heap dump là snapshot; cần profile theo thời gian để đo tốc độ tạo object.
- **“Class histogram chỉ ra object bị giữ bởi ai.”** Histogram cho biết count/shallow size; cần dominator tree và path to GC roots để tìm owner.
- **“Tăng heap sẽ xử lý được live set tăng.”** Tăng heap có thể trì hoãn OOM nhưng không loại bỏ retention hoặc leak.
- **“Pooling luôn giảm memory.”** Pool giữ object sống lâu hơn và có thể làm live set tăng.
- **“Chỉ heap mới gây áp lực bộ nhớ.”** Direct buffer và native memory nằm ngoài heap, cần theo dõi riêng.

## 12. Checklist quan sát allocation và live set

- [ ] Đã đo allocation bytes/s và bytes/request dưới workload đại diện.
- [ ] Đã xem cả object count và allocated bytes theo class.
- [ ] Đã theo dõi heap used, committed, max và occupancy sau GC.
- [ ] Đã ghi rõ loại GC khi so sánh post-GC occupancy.
- [ ] Đã đối chiếu throughput, concurrency và queue depth với xu hướng heap.
- [ ] Đã phân biệt object tạm thời với object sống lâu.
- [ ] Đã dùng allocation profile/JFR để tìm call path tạo object nhiều.
- [ ] Đã dùng heap dump/dominator tree/path to GC roots khi cần tìm retention.
- [ ] Đã kiểm tra cache, session, ThreadLocal, listener và queue có giới hạn/vòng đời rõ ràng.
- [ ] Đã tách heap với direct/off-heap và native memory.
- [ ] Đã kiểm chứng thay đổi bằng cùng workload và so sánh allocation rate, live set, GC, CPU và latency.

Allocation rate cho biết ứng dụng tạo dữ liệu mới nhanh đến đâu; live set cho biết lượng object còn được giữ sau khi collector xác định object sống. Heap used là số liệu tức thời và có thể bao gồm object rác chưa được thu hồi. Khi đọc ba đại lượng này cùng throughput, concurrency, queue và GC events, nhóm vận hành có thể phân biệt object churn với retention, lựa chọn tối ưu cấp phát hoặc giới hạn vòng đời dữ liệu, và lập ngân sách heap dựa trên hành vi thực tế.
