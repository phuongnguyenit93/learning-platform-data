# Kiểm chứng tính đúng đắn trước khi tăng mức song song

> **Chương:** Đồng thời và song song  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Xây dựng tiêu chuẩn tính đúng và kết quả đối chứng trước khi tăng số luồng hoặc worker; chứng minh các phép biến đổi, bộ tổng hợp, trạng thái và tác động đầu ra không bị mất dữ liệu, đếm trùng, đảo thứ tự hay race condition.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **concurrency** với **parallelism**, **tính đúng nghiệp vụ** với **thread safety**, và **tính lặp lại kết quả** với **deterministic execution schedule**.
2. Xác lập **hợp đồng dữ liệu, bất biến, oracle tuần tự và phép đối soát** cho pipeline chuẩn hóa → lọc → biến đổi → gom nhóm → tổng hợp.
3. Xác định phép toán nào được **chia partition/gộp partial** và phép toán nào buộc phải giữ **thứ tự theo khóa**, transaction hoặc cơ chế đồng bộ khác.
4. Phát hiện các lỗi **lost update, data race, visibility, unsafe publication, non-atomic compound action, shared mutable collector và double counting sau retry**.
5. Viết ví dụ **Java 17** đối chiếu bộ xử lý tuần tự với bộ xử lý nhiều worker bằng `ExecutorService`, `Future`, Collections và Stream API.
6. Xây dựng kiểm thử **differential, property-based, metamorphic, randomized interleavings, stress/fault injection**; phân biệt khả năng phát hiện lỗi với bằng chứng toán học về tính đúng.
7. Thiết kế bước tăng song song có kiểm soát cho **batch, streaming và xử lý phân tán**, kể cả keyed state, window, backpressure, checkpoint, sink và đối soát cuối.

## 1. Bắt đầu từ tính đúng, không bắt đầu từ số thread

Một pipeline xử lý 10.000 bản ghi/giây và cho kết quả chính xác thường có giá trị hơn pipeline đạt 100.000 bản ghi/giây nhưng bỏ sót 1% giao dịch hoặc cộng trùng sau khi worker khởi động lại.

Khi chuyển:

~~~text
đọc → chuẩn hóa → validate → dedup → filter → aggregate → sink
~~~

từ một luồng sang nhiều luồng, cần đặt câu hỏi:

- Mỗi bản ghi đầu vào được phân loại **chính xác một nhánh** chưa?
- `eventId` hoặc version được bảo đảm duy nhất trong **phạm vi nào**?
- Các phép tính có phụ thuộc **thứ tự** không?
- Các task có cùng đọc/ghi một `Map`, `List`, accumulator hoặc sink không?
- Phép gộp partial có tính **kết hợp/giao hoán** hoặc có combiner đúng không?
- Khi có timeout, retry, replay và failover, một đóng góp nghiệp vụ có bị tính hai lần không?
- Kết quả đã công bố có thể bị thấy **một phần** trong lúc các luồng đang cập nhật không?
- Nếu có window/event time, các worker có dùng cùng định nghĩa kỳ, watermark và lateness không?

**Không thể kết luận một thuật toán song song là đúng chỉ vì nó chạy nhanh hơn, không ném exception và cho cùng tổng trong một lần thử.**

### 1.1. Vì sao chủ đề này quan trọng trong DATA_PROCESSING?

Module DATA_PROCESSING hướng tới thiết kế pipeline sử dụng Java Collections và Stream API, đồng thời hiểu batch, streaming và phân tán. Cùng một lỗi song song có thể biểu hiện khác nhau:

| Bối cảnh | Một lỗi điển hình | Hậu quả |
| --- | --- | --- |
| Batch trong một JVM | Nhiều thread cập nhật `HashMap` chung | Lost update, state hỏng hoặc tổng không ổn định |
| Parallel Stream | `forEach` thêm vào `ArrayList` chung | Mất phần tử, không thread-safe |
| Streaming theo khóa | `UPDATE v3` commit trước `UPDATE v2` | Materialized state sai |
| Window aggregation | Worker tính hai bản snapshot rồi downstream **cộng** cả hai | Doanh thu cửa sổ bị nhân đôi |
| Distributed fan-in | Hai task attempt của cùng partition cùng báo thành công | Partial bị gộp hai lần |
| Source + sink | Sink ghi xong nhưng offset chưa commit, sau restart replay | Tác động bị ghi lại |

Do đó, song song hóa phải được xem là một **phép biến đổi triển khai**: những hành vi mà người dùng và hệ thống downstream quan sát được phải giữ đúng hợp đồng đã chốt.

## 2. Concurrency, parallelism và những mục tiêu khác nhau

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Concurrency** | Nhiều hoạt động có vòng đời chồng lấn; không nhất thiết chạy cùng thời điểm trên CPU | Một worker xử lý nhiều request xen kẽ |
| **Parallelism** | Nhiều phép tính thực sự chạy đồng thời trên các tài nguyên xử lý | Ba core xử lý ba partition |
| **Thread safety** | Truy cập đồng thời không phá điều kiện an toàn được thiết kế | Một cấu trúc dữ liệu hỗ trợ truy cập đồng thời đúng API |
| **Determinism** | Đầu ra quan sát được xác định bởi input/hợp đồng, không phụ thuộc lịch chạy ngoài phạm vi cho phép | Cùng input và phiên bản quy tắc cho cùng báo cáo |
| **Idempotency** | Lặp lại một hành động không tạo thêm tác động nghiệp vụ ngoài ý muốn | Upsert cùng `(key,version)` giữ một kết quả |
| **Atomicity** | Một nhóm thay đổi được quan sát như một đơn vị hoặc không được áp dụng | Commit cùng state + output trong một transaction |
| **Ordering** | Bảo toàn trình tự bắt buộc của các thao tác | `SET` trước `ADD` cho cùng tài khoản |

**Thread-safe API không đồng nghĩa ứng dụng nghiệp vụ đã đúng.** `ConcurrentHashMap` bảo vệ những thao tác được tài liệu cam kết, nhưng nếu nghiệp vụ thực hiện `get → tính toán → put` thành ba bước tách rời, toàn bộ chuỗi không tự trở thành giao dịch nguyên tử.

### 2.1. Song song không phải luôn có lợi

Nếu mỗi phần tử chỉ cần một phép cộng rất nhỏ, chi phí chia task, tạo buffer, đồng bộ, kết hợp kết quả và scheduling có thể lớn hơn phần việc. Khi đó:

~~~text
T_parallel ≈ T_work/P + T_partition + T_schedule
             + T_coordination + T_merge + T_contention
~~~

Công thức là **mô hình suy nghĩ**, không phải phép dự báo chính xác cho JVM. Với I/O, network, skew, GC và memory bandwidth, độ trễ thực có thể khác nhiều. Chỉ sau khi chứng minh tính đúng mới nên benchmark độ song song phù hợp.

## 3. Viết hợp đồng xử lý trước khi viết `parallelStream()`

Giả sử nguồn phát lệnh theo `accountId`:

~~~text
Event = (deliveryId, accountId, sequence, operation, argument)
operation ∈ {SET, ADD}
~~~

Hợp đồng:

1. `accountId` thuộc tập khóa được hỗ trợ và được chuẩn hóa một cách xác định.
2. Với **mỗi khóa**, `sequence` bắt đầu từ 1, tăng **liên tiếp từng đơn vị**; đây là **giả định riêng của ví dụ**, không phải thuộc tính mặc định của broker offset hay CDC log position.
3. Version 1 phải là `SET` với giá trị không âm.
4. `SET(x)` thay giá trị hiện tại bằng `x`; `ADD(x)` cộng `x` vào hiện tại bằng số học kiểm tra overflow; state sau mỗi bước không được âm.
5. Cùng `(accountId,sequence)` và cùng `(operation,argument)` là replay; **không áp dụng lại**.
6. Cùng `(accountId,sequence)` nhưng payload khác là **CONFLICT**, phải dừng công bố thay vì tùy tiện chọn lần đến sau.
7. Nếu thiếu version trung gian, trạng thái **INCOMPLETE/VERSION_GAP**; không tự bỏ qua.
8. Các khóa độc lập có thể tính đồng thời, nhưng sự kiện của **mỗi khóa** phải được fold theo `sequence`.
9. Nếu công việc hoàn thành, kết quả phải bằng **oracle tuần tự**, cả theo khóa và ở tổng cuối.

### 3.1. Vì sao không chỉ định nghĩa kết quả cuối là một tổng?

Nếu A cần có 90 và B cần có 75, kiểm tra:

~~~text
A + B = 165
~~~

**không đủ**: `A=100,B=65` cũng cho tổng 165. Phải đối soát:

- Giá trị **từng khóa**.
- `lastAppliedSequence` của từng khóa.
- Số sự kiện logic đã áp dụng, duplicate, invalid, conflict, gap.
- Đầu ra sink theo version/snapshot tương ứng.

Một tổng cuối đúng có thể che giấu hai lỗi bù trừ nhau.

### 3.2. Tách điều kiện an toàn và khả năng hoàn tất

**Safety:** không áp dụng một version hai lần, không đảo thứ tự `SET/ADD`, không ghi state âm, không công bố partial như final.

**Liveness:** nếu nguồn cung cấp đủ dữ liệu hợp lệ và worker có tài nguyên, hệ thống có thể tiếp tục đến mốc hoàn tất hoặc báo lỗi có kiểm soát thay vì chờ vô hạn.

Ví dụ, giữ tất cả bản ghi trong `PENDING` để “không bao giờ áp dụng sai” có thể giữ được một phần safety nhưng không đáp ứng liveness hoặc giới hạn bộ nhớ.

## 4. Chọn oracle tuần tự làm tiêu chuẩn đối chiếu

Một **oracle** là đường tính toán tham chiếu có đầu vào và quy tắc đủ rõ để so với triển khai tối ưu.

Thiết kế hợp lý:

~~~mermaid
flowchart TD
    A["Cùng input snapshot + rulesVersion"] --> B["Đường tuần tự - oracle"]
    A --> C["Đường song song - candidate"]
    B --> D["State, counts, output theo key"]
    C --> E["State, counts, output theo key"]
    D --> F{"So sánh bất biến và kết quả"}
    E --> F
    F -->|Khớp| G["Đủ điều kiện tiếp tục benchmark"]
    F -->|Khác| H["BLOCK: điều tra trước tăng song song"]
~~~

Để oracle đáng tin:

1. Đầu vào phải **đóng băng** tại cùng snapshot/range/offset và cùng schema.
2. Chuẩn hóa, validation, dedup và business filtering dùng cùng hợp đồng.
3. Thứ tự thao tác phụ thuộc state phải được định nghĩa rõ.
4. Kết quả tham chiếu đủ chi tiết để bắt lỗi theo khóa và nhánh phân loại.
5. Oracle nên độc lập hợp lý với logic song song, tránh sao chép nguyên bug ở cả hai.
6. Được kiểm bằng các test ví dụ nhỏ có đáp án tính tay.

**Oracle đúng theo hợp đồng không tự chứng minh toàn hệ thống đã đọc đủ nguồn.** Hai triển khai cùng thiếu một partition vẫn có thể khớp. Cần thêm kiểm chứng manifest/range/offset/source snapshot nếu muốn chứng minh completeness.

### 4.1. Oracle không nhất thiết phải chậm khủng khiếp

Có thể dùng một `for` tuần tự, `TreeMap` theo khóa và sort theo sequence để tạo bản tham chiếu cho tập dữ liệu nhỏ/trung bình; không bắt buộc chạy oracle cùng quy mô với production trên mọi yêu cầu.

Với quy mô lớn:

- Kiểm thử property/differential trên nhiều tập nhỏ ngẫu nhiên.
- Đối soát sample theo key/partition có thể tái lập.
- Dùng tổng kiểm và snapshot độc lập theo mốc.
- Khi có sai lệch, tái chạy đúng phạm vi lỗi qua đường tuần tự.

Không dùng một phép kiểm `checksum` tùy ý như chứng minh đầy đủ tuyệt đối; hash có thể collision và không nói được quy tắc nghiệp vụ đã đúng hay chưa.

## 5. Khi nào được chia việc và gộp partial?

Một phép song song hóa thường tách:

\[
Input=P_0\cup P_1\cup\dots\cup P_{n-1}
\]

và tính kết quả từng phần \(R_i\), rồi kết hợp:

\[
Result=R_0\oplus R_1\oplus\dots\oplus R_{n-1}
\]

Để tương đương, cần biết **phép \(\oplus\) là gì**, các partition có chồng lấn hay không và state có phụ thuộc thứ tự xuyên partition không.

### 5.1. Phép gộp kết hợp và đơn vị

**Associativity**:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c)
\]

**Commutativity**:

\[
a\oplus b=b\oplus a
\]

**Identity** \(e\):

\[
a\oplus e=e\oplus a=a
\]

Một cấu trúc có phép gộp kết hợp và phần tử đơn vị là **monoid**. Đây là khái niệm hữu ích khi viết `reduce()` và collector trong xử lý song song.

| Bài toán | Dạng state/merge thích hợp | Cảnh báo |
| --- | --- | --- |
| Count bản ghi | `long count`, cộng | Phải loại replay; kiểm tra overflow |
| Sum tiền VND nguyên | `long` hoặc `BigInteger`, cộng | Đồng đơn vị; không cộng hai bản snapshot trùng |
| Average | `(sum,count)` rồi chia | Không lấy trung bình các trung bình không trọng số |
| Min/max | `min`/`max`, nhận diện tập rỗng | DELETE/retraction cần state khác |
| Distinct count | Tập khóa hoặc sketch tương thích | Không cộng distinct count khi khóa có thể trùng |
| Top-k | Cấu trúc và phép merge được chứng minh phù hợp | Tie-break và giới hạn ứng viên |
| `SET`/`ADD` một khóa | Fold theo sequence | Không phải một phép cộng giao hoán |
| CDC `UPDATE/DELETE` | State old/new, retraction/version | Không cộng tất cả `after` |

### 5.2. Số nguyên có overflow và số thực không kết hợp chính xác

Trong toán học, cộng số nguyên có tính kết hợp. Nhưng `long` Java có giới hạn, nên phải xác nhận miền kết quả:

~~~java
long revenue = amounts.stream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);
~~~

`Math.addExact` phát hiện overflow; nếu dữ liệu có cả số âm/dương lớn, **thứ tự gộp có thể ảnh hưởng việc một phép cộng trung gian overflow hay không**, ngay cả khi tổng toán học cuối vẫn nằm trong miền. Khi cần kết quả độc lập hoàn toàn với cây gộp cho miền rộng, dùng biểu diễn đủ lớn như `BigInteger` hoặc giới hạn contribution rõ ràng.

Với `double`, phép cộng **không kết hợp chính xác** do làm tròn:

~~~text
(1e16 + -1e16) + 1 = 1
1e16 + (-1e16 + 1) = 0  (trong số học double thông thường)
~~~

Vì vậy, thay đổi thứ tự reduction có thể làm khác những chữ số thấp. Tiền tệ nên dùng minor units/decimal theo hợp đồng, không tự chuyển sang `double` để “song song dễ hơn”.

### 5.3. Stateful operation không giao hoán

Với state ban đầu 0:

~~~text
SET(100) → ADD(20) = 120
ADD(20) → SET(100) = 100
~~~

Chỉ chia hai lệnh này cho hai worker rồi kết hợp kết quả bằng `sum` sẽ làm mất định nghĩa trạng thái. **Phải giữ thứ tự theo khóa hoặc thay mô hình toán học bằng một phép composition được chứng minh đúng.**

## 6. Lỗi race thường xuất hiện như thế nào?

### 6.1. Lost update ở biến đếm

~~~java
// Minh họa cách KHÔNG AN TOÀN khi dùng chung nhiều thread.
long[] count = {0L};
input.parallelStream().forEach(event -> count[0]++);
~~~

`count[0]++` là thao tác **đọc → cộng → ghi**, không nguyên tử. Hai thread có thể cùng đọc 10 rồi cùng ghi 11, dù đã có hai sự kiện được xử lý. Kết quả cuối có thể thấp hơn số thực.

**Không nên dùng đoạn trên như một benchmark hoặc bài test đáng tin.** Lỗi có thể không hiện ra ở một lần chạy, có thể phụ thuộc JVM và lịch điều phối.

### 6.2. `HashMap` và `ArrayList` không tự thread-safe

~~~java
Map<String, Long> totals = new HashMap<>();
events.parallelStream().forEach(event -> {
    totals.merge(event.key(), event.argument(), Long::sum);
});
~~~

Đây là **anti-pattern**: `HashMap` không hỗ trợ cập nhật đồng thời như vậy. Kết quả có thể sai, mất entry hoặc gặp hành vi không an toàn.

Tương tự:

~~~java
List<Event> accepted = new ArrayList<>();
events.parallelStream().forEach(accepted::add);
~~~

Không được tin rằng `List` tự tăng kích thước và giữ đủ phần tử khi nhiều luồng thêm cùng lúc.

### 6.3. `volatile` không biến nhiều bước thành một giao dịch

~~~java
volatile long counter;

void increment() {
    counter++; // Van la read-modify-write, khong atomic.
}
~~~

`volatile` cung cấp các bảo đảm **visibility và ordering** theo Java Memory Model đối với biến đó, **không làm `counter++` thành phép cộng nguyên tử**.

Nếu đúng bài toán chỉ cần một counter chia sẻ, `AtomicLong.incrementAndGet()` hoặc `LongAdder.increment()` có thể phù hợp. Nhưng cả hai **không tự đảm bảo** cập nhật cùng lúc **counter + keyed state + source offset + external sink** thành một transaction.

### 6.4. `ConcurrentHashMap` không thay thế hợp đồng nghiệp vụ

~~~java
ConcurrentHashMap<String, Long> totals =
    new ConcurrentHashMap<>();
totals.merge("PEN", 10L, Math::addExact);
~~~

Thao tác `merge` theo key của `ConcurrentHashMap` cung cấp bảo đảm đồng thời ở phạm vi API đó. Tuy nhiên:

- Nếu một event bị replay, `merge` vẫn cộng lại bình thường.
- Nếu cần rút contribution cũ khi `UPDATE`, một `merge` không giải quyết cả hai nhóm cũ/mới theo transaction.
- Nếu hai version của một order đến sai thứ tự, một map an toàn không biết version nào phải thắng.
- Nếu cần snapshot tổng của nhiều key tại cùng epoch, lặp qua map trong lúc update chưa chắc cho **một ảnh chụp nguyên tử**.

**Data structure thread-safe ≠ processing algorithm correct ≠ end-to-end exactly-once.**

### 6.5. Không nhìn thấy lỗi không có nghĩa không có lỗi

Data race phụ thuộc lịch thread và điều kiện bộ nhớ. Chạy 100 lần thành công không thể chứng minh tuyệt đối không có race.

Các test có barrier, nhiều seed, tải đa dạng và công cụ như `jcstress` có thể tăng khả năng phát hiện những kết quả không mong đợi. Nhưng muốn xây hệ thống tin cậy vẫn cần **lập luận ownership, visibility, atomicity và happens-before** chứ không chỉ dựa vào test may rủi.

## 7. Java Memory Model và quyền sở hữu dữ liệu

### 7.1. Happens-before là gì?

Java Memory Model xác định quan hệ **happens-before** để biết khi nào những thao tác ghi của một thread được bảo đảm quan sát đúng bởi thread khác. Ví dụ có những bảo đảm khi dùng:

- Khóa `synchronized` đúng cặp monitor lock/unlock.
- `volatile` write/read trên cùng biến theo quy tắc.
- Các đồng bộ primitive như `CountDownLatch`, `BlockingQueue` theo hợp đồng API.
- `Future.get()` sau khi tác vụ hoàn tất: những hành động của tác vụ xảy ra trước việc lấy kết quả thành công theo hợp đồng `Future`.

**Happens-before không phải “chạy trước theo đồng hồ tường”.** Một thao tác có thể thực thi sớm nhưng không được publish an toàn cho thread khác nếu thiếu đồng bộ.

### 7.2. Immutable data giảm vùng phải đồng bộ

Các kiểu `record` chứa trường primitive/String và không lộ đối tượng mutable có thể làm message an toàn hơn:

~~~java
record Event(
    String eventId, String key,
    long sequence, Operation operation, long argument
) {}
~~~

`record` cung cấp tính bất biến ở cấp field reference và các field primitive; **không tự deep-copy** nếu trường là mảng, `List` mutable hoặc đối tượng do bên ngoài vẫn sửa được.

Sử dụng `List.copyOf(...)` cho input task giúp ngăn thay đổi cấu trúc danh sách sau khi giao cho worker, nhưng **phải bảo đảm các phần tử cũng có ngữ nghĩa bất biến phù hợp**.

### 7.3. Ownership theo khóa

Một mô hình dễ chứng minh:

~~~text
Key A → một owner xử lý lần lượt A v1,v2,v3,v4
Key B → một owner xử lý lần lượt B v1,v2,v3
Key C → một owner xử lý lần lượt C v1,v2,v3,v4
~~~

Ba owner có thể chạy song song. Mỗi owner:

1. Có state cục bộ, không chia sẻ mutable accumulator với owner khác.
2. Được giao toàn bộ thao tác của cùng key trong phạm vi cần xử lý.
3. Áp dụng trình tự version đã được chốt.
4. Trả một **kết quả hoàn chỉnh** về coordinator.
5. Coordinator fan-in chỉ sau khi các task đã hoàn tất hoặc được bảo toàn theo giao thức.

Đây là **parallelism theo khóa**, không phải phân tán tùy ý các thao tác của một entity cho nhiều worker.

## 8. Biến đổi pipeline đúng cách trước khi song song hóa

### 8.1. Chuẩn hóa và validation thường dễ chia hơn keyed state

Những bước **thuần hàm** như chuẩn hóa chuỗi, parse số và validate có thể song song khi:

- Không sửa biến toàn cục.
- Không đọc cấu hình mutable không có version.
- Không phụ thuộc vào thứ tự tác dụng phụ.
- Không thực hiện `emit` bất đồng bộ với dữ liệu buffer sắp bị ghi đè.
- Mọi lỗi được đưa về nhánh có reason/lineage rõ ràng.

Ví dụ:

~~~java
List<Normalized> records = raw.parallelStream()
    .map(this::normalizeAndValidate)
    .toList();
~~~

Đây là đoạn minh họa, không phải mã hoàn chỉnh. **Thứ tự kết quả** và hành vi của `toList()` phải được đọc theo hợp đồng Stream; không suy rằng mọi side effect trong `map` chạy theo source order. Muốn loại bỏ các bản trung gian mà vẫn phân loại lỗi, cần thiết kế một collector/accumulator phù hợp.

### 8.2. Dedup cần cùng phạm vi với tính duy nhất

Nếu `eventId=E-01` nằm ở cả partition P0 và P1, mỗi worker dùng `HashSet` riêng để khử trùng lặp **không ngăn hai partition cùng chấp nhận** E-01.

Hợp đồng phải chọn một trong các cách:

- Route theo dedup key về một owner; mọi replay cùng key đi tới cùng state.
- Dedup toàn cục trước fan-out.
- Dùng idempotency store/unique constraint có phạm vi phù hợp.
- Đối soát và loại trùng ở fan-in trước khi cộng, nếu còn đủ thông tin gốc.

**Chỉ cần state riêng cho từng worker chưa đủ nếu dữ liệu của các worker chồng lấn.**

### 8.3. Grouping và aggregation

Nếu các event độc lập, đã dedup, cùng đơn vị và phép gộp đúng:

~~~java
Map<String, Long> amountBySku = events.parallelStream()
    .collect(Collectors.groupingBy(
        Event::key,
        Collectors.reducing(
            0L, Event::argument, Math::addExact
        )
    ));
~~~

Đoạn trên **minh họa phép cộng giao hoán** với kiểu `Event` có `key()` và `amount()`. Nó **không áp dụng** trực tiếp cho event `SET/ADD` của ví dụ đầy đủ ở dưới: `SET` là phép thay thế state và không thể cộng như amount độc lập.

`Collectors.groupingBy(...)` tổ chức kết quả của pipeline; muốn tối ưu với parallel stream phải xem chi phí combiner và bảo đảm của collector. `groupingByConcurrent` có ý nghĩa khác về concurrency/order và không phải thay thế mặc định cho mọi trường hợp.

### 8.4. Có thể gộp partial trước shuffle?

Có, với những phép toán phù hợp và dữ liệu không chồng lấn:

~~~text
P0: PEN 100 + PEN 20 = PEN 120
P1: PEN  50             = PEN  50
Fan-in: PEN 170
~~~

Nhưng nếu P1 chứa **cùng event** đã nằm ở P0, phép cộng vẫn tính trùng. Và nếu P0 có `SET(100)` còn P1 có `ADD(20)` của **cùng entity**, việc gộp số học có thể cho kết quả vô nghĩa vì thiếu thứ tự thao tác.

## 9. Bài toán thực hành và dữ liệu đối chứng

Ta chọn một batch hữu hạn gồm **14 lần nhận**, ba khóa độc lập `A`, `B`, `C`. Nguồn bảo đảm `sequence` là phiên bản **liên tiếp của mỗi khóa**; dữ liệu được phép đến xen kẽ và không theo thứ tự version.

### 9.1. Các lệnh logic

| Khóa | Version | Lệnh | State sau lệnh |
| --- | ---: | --- | ---: |
| A | 1 | `SET(100)` | 100 |
| A | 2 | `ADD(20)` | 120 |
| A | 3 | `SET(80)` | 80 |
| A | 4 | `ADD(10)` | **90** |
| B | 1 | `SET(50)` | 50 |
| B | 2 | `ADD(30)` | 80 |
| B | 3 | `ADD(-5)` | **75** |
| C | 1 | `SET(200)` | 200 |
| C | 2 | `ADD(50)` | 250 |
| C | 3 | `SET(190)` | 190 |
| C | 4 | `ADD(10)` | **200** |

Tổng **trạng thái hiện hành** tại mốc cuối của ba khóa:

\[
A=90,\quad B=75,\quad C=200,\quad
TOTAL=365
\]

**Đây không phải tổng tất cả `argument` của mọi lệnh.** Các lệnh `SET` đặt lại giá trị, nên phải fold state theo version trước khi tổng hợp trạng thái cuối.

### 9.2. Thứ tự nhận và các bản không đóng góp

| Delivery | Khóa/version | Lệnh | Phân loại cuối |
| --- | --- | --- | --- |
| D-01 | A v2 | ADD(20) | APPLIED sau khi sort per-key |
| D-02 | B v1 | SET(50) | APPLIED |
| D-03 | C v1 | SET(200) | APPLIED |
| D-04 | A v1 | SET(100) | APPLIED |
| D-05 | B v2 | ADD(30) | APPLIED |
| D-06 | C v3 | SET(190) | APPLIED |
| D-07 | A v3 | SET(80) | APPLIED |
| D-08 | C v2 | ADD(50) | APPLIED |
| D-09 | A v4 | ADD(10) | APPLIED |
| D-10 | B v3 | ADD(-5) | APPLIED |
| D-11 | C v4 | ADD(10) | APPLIED |
| D-12 | A v2 | ADD(20) | DUPLICATE |
| D-13 | C v1 | SET(200) | DUPLICATE |
| D-14 | Z v1 | SET(99) | INVALID: unknown key |

Trong một lần chạy thành công:

\[
14_{\mathrm{input}}=
11_{\mathrm{applied}}+
2_{\mathrm{duplicate}}+
1_{\mathrm{invalid}}
\]

### 9.3. Những tình huống phải bị từ chối

Hai bộ dữ liệu khác được dùng để kiểm chứng fail-closed:

~~~text
CONFLICT:
  A v1 SET(100)
  A v1 SET(101)     → SEQUENCE_CONFLICT

GAP:
  A v1 SET(100)
  A v3 ADD(5)      → VERSION_GAP
~~~

Không dùng kết quả một nhánh có conflict hoặc thiếu version để công bố `SUCCEEDED` chỉ vì một worker vẫn trả một giá trị `long`.

## 10. Java 17: oracle tuần tự và worker song song cùng một hợp đồng

Ví dụ minh họa lựa chọn **song song theo khóa**:

- `prepare` chuẩn hóa key và phân loại bản ghi sai hợp đồng.
- Mỗi danh sách theo key được làm bất biến ở cấp cấu trúc trước khi giao cho task.
- `foldKey` sort ổn định theo version, bỏ replay cùng payload, từ chối conflict/gap, tính `SET`/`ADD` theo đúng trình tự.
- `computeSequential` gọi `foldKey` lần lượt cho các khóa.
- `computeParallel` gửi **mỗi khóa cho một `Callable`** trong `ExecutorService`; các task **không cùng sửa** một map tổng.
- `Future.get()` chờ task xong rồi coordinator xây `Summary` bất biến.
- Các phép đối soát đòi hai cách tạo **cùng state, cùng counts và cùng tổng**.
- Test xáo dữ liệu rồi kiểm chứng cùng oracle; test conflict/gap phải bị từ chối.

**Giới hạn:** Demo không tạo sink bền vững hoặc checkpoint; không chứng minh exactly-once end-to-end. Nó xác minh tính tương đương cho một batch hữu hạn đã nằm trong RAM, với version/khóa đúng hợp đồng.

### 10.1. Mã nguồn hoàn chỉnh

Lưu thành **VerifyBeforeParallelDemo.java** và chạy bằng Java 17 trở lên:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class VerifyBeforeParallelDemo {
    enum Operation { SET, ADD }

    record Event(
        String deliveryId, String key, long sequence,
        Operation operation, long argument
    ) {}

    // Delivery ID KHONG nam trong chu ky nghiep vu.
    record Command(Operation operation, long argument) {}

    record Prepared(
        Map<String, List<Event>> byKey, long invalid
    ) {}

    record KeyResult(
        String key, long lastSequence, long value,
        long applied, long duplicates
    ) {}

    record Summary(
        long input, long applied, long duplicates,
        long invalid, Map<String, KeyResult> keys,
        long totalValue
    ) {
        Summary {
            keys = Collections.unmodifiableMap(
                new TreeMap<>(keys));
        }
    }

    static Event e(
        String id, String key, long sequence,
        Operation op, long argument
    ) {
        return new Event(id, key, sequence, op, argument);
    }

    static Event normalized(Event raw) {
        if (raw == null) return null;
        String id = raw.deliveryId() == null
            ? null : raw.deliveryId().trim();
        String key = raw.key() == null
            ? null : raw.key().trim().toUpperCase(Locale.ROOT);
        return new Event(
            id, key, raw.sequence(),
            raw.operation(), raw.argument());
    }

    static boolean valid(Event item) {
        if (item == null
            || item.deliveryId() == null
            || item.deliveryId().isBlank()
            || item.key() == null
            || !Set.of("A", "B", "C").contains(item.key())
            || item.sequence() <= 0L
            || item.operation() == null) {
            return false;
        }
        return item.operation() != Operation.SET
            || item.argument() >= 0L;
    }

    static Prepared prepare(List<Event> input) {
        Map<String, List<Event>> groups = new TreeMap<>();
        long invalid = 0L;
        for (Event raw : input) {
            Event item = normalized(raw);
            if (!valid(item)) {
                invalid = Math.addExact(invalid, 1L);
                continue;
            }
            groups.computeIfAbsent(
                item.key(), ignored -> new ArrayList<>())
                .add(item);
        }

        // Freeze moi list truoc khi gui cho worker.
        groups.replaceAll((key, items) -> List.copyOf(items));
        return new Prepared(
            Collections.unmodifiableMap(groups), invalid);
    }

    static KeyResult foldKey(
        String key, List<Event> events
    ) {
        List<Event> ordered = new ArrayList<>(events);
        // List.sort la stable: cac event cung sequence
        // giu encounter order, dung de so replay/conflict.
        ordered.sort(
            Comparator.comparingLong(Event::sequence));

        Map<Long, Command> seen = new HashMap<>();
        long lastSequence = 0L;
        long current = 0L;
        long applied = 0L;
        long duplicates = 0L;

        for (Event event : ordered) {
            Command command = new Command(
                event.operation(), event.argument());
            Command previous = seen.get(event.sequence());

            if (previous != null) {
                if (!previous.equals(command)) {
                    throw new IllegalStateException(
                        "SEQUENCE_CONFLICT");
                }
                duplicates = Math.addExact(duplicates, 1L);
                continue;
            }

            if (lastSequence == Long.MAX_VALUE
                || event.sequence() != lastSequence + 1L) {
                throw new IllegalStateException("VERSION_GAP");
            }
            if (lastSequence == 0L
                && command.operation() != Operation.SET) {
                throw new IllegalStateException(
                    "FIRST_COMMAND_MUST_SET");
            }

            long next = command.operation() == Operation.SET
                ? command.argument()
                : Math.addExact(current, command.argument());
            if (next < 0L) {
                throw new IllegalStateException(
                    "NEGATIVE_STATE");
            }
            current = next;
            lastSequence = event.sequence();
            seen.put(event.sequence(), command);
            applied = Math.addExact(applied, 1L);
        }
        return new KeyResult(
            key, lastSequence, current,
            applied, duplicates);
    }

    static Summary summarize(
        long input, long invalid,
        Map<String, KeyResult> results
    ) {
        long applied = 0L;
        long duplicates = 0L;
        long total = 0L;

        for (KeyResult result : results.values()) {
            applied = Math.addExact(
                applied, result.applied());
            duplicates = Math.addExact(
                duplicates, result.duplicates());
            total = Math.addExact(total, result.value());
        }
        long classified = Math.addExact(
            Math.addExact(applied, duplicates), invalid);
        if (classified != input) {
            throw new IllegalStateException(
                "INPUT_RECONCILIATION_FAILED");
        }
        long streamTotal = results.values().stream()
            .mapToLong(KeyResult::value)
            .reduce(0L, Math::addExact);
        if (streamTotal != total) {
            throw new IllegalStateException(
                "STREAM_TOTAL_MISMATCH");
        }
        return new Summary(
            input, applied, duplicates, invalid,
            results, total);
    }

    static Summary computeSequential(List<Event> input) {
        Prepared prepared = prepare(input);
        Map<String, KeyResult> results = new TreeMap<>();
        for (Map.Entry<String, List<Event>> group
                : prepared.byKey().entrySet()) {
            results.put(
                group.getKey(),
                foldKey(group.getKey(), group.getValue()));
        }
        return summarize(input.size(), prepared.invalid(), results);
    }

    static Summary computeParallel(
        List<Event> input, int workers
    ) throws InterruptedException, ExecutionException {
        if (workers <= 0) {
            throw new IllegalArgumentException("INVALID_WORKERS");
        }
        Prepared prepared = prepare(input);
        ExecutorService pool =
            Executors.newFixedThreadPool(workers);
        try {
            List<Future<KeyResult>> futures = new ArrayList<>();
            for (Map.Entry<String, List<Event>> group
                    : prepared.byKey().entrySet()) {
                String key = group.getKey();
                List<Event> immutableEvents = group.getValue();
                futures.add(pool.submit(
                    () -> foldKey(key, immutableEvents)));
            }

            Map<String, KeyResult> results = new TreeMap<>();
            for (Future<KeyResult> future : futures) {
                // Future.get() cho task ket thuc va publish
                // ket qua qua contract dong bo cua Future.
                KeyResult result = future.get();
                if (results.put(result.key(), result) != null) {
                    throw new IllegalStateException(
                        "DUPLICATE_KEY_RESULT");
                }
            }
            return summarize(
                input.size(), prepared.invalid(), results);
        } finally {
            pool.shutdownNow();
        }
    }

    static void expectRejected(
        List<Event> input, String expectedCode
    ) {
        boolean rejectedAsExpected = false;
        try {
            computeSequential(input);
        } catch (IllegalStateException ex) {
            rejectedAsExpected =
                expectedCode.equals(ex.getMessage());
        }
        if (!rejectedAsExpected) {
            throw new IllegalStateException(
                "REJECTION_TEST_FAILED");
        }
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        List<Event> input = List.of(
            e("D-01", "A", 2, Operation.ADD, 20),
            e("D-02", "B", 1, Operation.SET, 50),
            e("D-03", "C", 1, Operation.SET, 200),
            e("D-04", "A", 1, Operation.SET, 100),
            e("D-05", "B", 2, Operation.ADD, 30),
            e("D-06", "C", 3, Operation.SET, 190),
            e("D-07", "A", 3, Operation.SET, 80),
            e("D-08", "C", 2, Operation.ADD, 50),
            e("D-09", "A", 4, Operation.ADD, 10),
            e("D-10", "B", 3, Operation.ADD, -5),
            e("D-11", "C", 4, Operation.ADD, 10),
            e("D-12", "A", 2, Operation.ADD, 20),
            e("D-13", "C", 1, Operation.SET, 200),
            e("D-14", "Z", 1, Operation.SET, 99)
        );

        Summary oracle = computeSequential(input);
        if (oracle.input() != 14L
            || oracle.applied() != 11L
            || oracle.duplicates() != 2L
            || oracle.invalid() != 1L
            || oracle.keys().size() != 3
            || !new KeyResult("A", 4, 90, 4, 1)
                .equals(oracle.keys().get("A"))
            || !new KeyResult("B", 3, 75, 3, 0)
                .equals(oracle.keys().get("B"))
            || !new KeyResult("C", 4, 200, 4, 1)
                .equals(oracle.keys().get("C"))
            || oracle.totalValue() != 365L) {
            throw new IllegalStateException(
                "ORACLE_REFERENCE_FAILED");
        }

        System.out.printf(Locale.ROOT,
            "input=%d applied=%d duplicate=%d invalid=%d%n",
            oracle.input(), oracle.applied(),
            oracle.duplicates(), oracle.invalid());
        oracle.keys().forEach((key, state) ->
            System.out.printf(Locale.ROOT,
                "%s lastSequence=%d value=%d"
                    + " applied=%d duplicate=%d%n",
                key, state.lastSequence(), state.value(),
                state.applied(), state.duplicates()));
        System.out.println("total=" + oracle.totalValue());

        for (int workers : new int[] {1, 2, 3}) {
            Summary candidate = computeParallel(input, workers);
            if (!oracle.equals(candidate)) {
                throw new IllegalStateException(
                    "PARALLEL_DIFFERENTIAL_FAILED");
            }
            System.out.printf(Locale.ROOT,
                "workers=%d equalOracle=true%n", workers);
        }

        List<Event> shuffled = new ArrayList<>(input);
        Collections.shuffle(shuffled, new Random(42));
        if (!oracle.equals(computeSequential(shuffled))) {
            throw new IllegalStateException(
                "SHUFFLED_INPUT_DIFFERENTIAL_FAILED");
        }
        System.out.println("shuffledEqualOracle=true");

        expectRejected(
            List.of(
                e("X1", "A", 1, Operation.SET, 100),
                e("X2", "A", 1, Operation.SET, 101)),
            "SEQUENCE_CONFLICT");
        System.out.println("conflictRejected=true");

        expectRejected(
            List.of(
                e("Y1", "A", 1, Operation.SET, 100),
                e("Y2", "A", 3, Operation.ADD, 5)),
            "VERSION_GAP");
        System.out.println("gapRejected=true");

        System.out.println("reconciliation=PASS");
    }
}
~~~

Chạy khi có JDK 17 hoặc cao hơn:

~~~bash
javac VerifyBeforeParallelDemo.java
java VerifyBeforeParallelDemo
~~~

Đầu ra mong đợi:

~~~text
input=14 applied=11 duplicate=2 invalid=1
A lastSequence=4 value=90 applied=4 duplicate=1
B lastSequence=3 value=75 applied=3 duplicate=0
C lastSequence=4 value=200 applied=4 duplicate=1
total=365
workers=1 equalOracle=true
workers=2 equalOracle=true
workers=3 equalOracle=true
shuffledEqualOracle=true
conflictRejected=true
gapRejected=true
reconciliation=PASS
~~~

### 10.2. Cần hiểu gì về kết quả?

| Kiểm tra | Chứng minh trong phạm vi demo | Chưa chứng minh |
| --- | --- | --- |
| `ORACLE_REFERENCE_FAILED` không xảy ra | Đáp án tính tay cho ba khóa đúng | Đủ input từ nguồn thực |
| `input=14` và phân loại | Mọi lần nhận thuộc một nhánh | Quarantine được lưu bền vững |
| `workers=1,2,3 equalOracle` | Các cấu hình worker cho cùng kết quả trên dữ liệu mẫu | Mọi lịch thread hay mọi dữ liệu đều đúng |
| `shuffledEqualOracle` | Kết quả không đổi khi xáo arrival của các sự kiện có version hợp lệ | Có thể sort vô hạn message trong streaming |
| `conflictRejected` | Payload khác cùng sequence không được tự ghi đè | Đã giải quyết tranh chấp với nguồn |
| `gapRejected` | Không nhảy qua version đang thiếu | Có cơ chế lấy lại phần nguồn bị mất |
| `reconciliation=PASS` | Tổng final = A+B+C và counters đúng | Sink/offset/state atomicity sau crash |

**Nhãn `equalOracle=true` là kết quả từ assert trong code, không phải con số benchmark.** Chúng ta không in thời gian chạy, không tuyên bố `workers=3` nhanh hơn `workers=1`.

### 10.3. Vì sao chia theo key mà không chia ngẫu nhiên từng event?

Các lệnh `SET` và `ADD` của một entity có phụ thuộc thứ tự. Khi cho mỗi key một task, `foldKey` nhận đủ các version để sắp và tính tuần tự trong vùng state cục bộ.

Nếu chia mỗi event cho một thread riêng rồi cập nhật `ConcurrentHashMap<key,value>` ngay khi thread hoàn tất, **dù thao tác map nguyên tử, lệnh `SET` có thể thực hiện sau/before lệnh `ADD` trái với sequence**. Khi đó thread safety của map không giải quyết được correctness.

### 10.4. Vì sao code phải đợi `Future.get()`?

Coordinator không được tạo bản kết quả cuối từ ba `KeyResult` khi mới có hai task xong. `Future.get()` giúp:

- Chờ tác vụ hoàn thành trước khi đọc `KeyResult`.
- Nhận ngoại lệ của task qua `ExecutionException` thay vì im lặng mất lỗi.
- Có bảo đảm visibility/happens-before của kết quả theo hợp đồng Future.
- Chỉ fan-in khi đã đủ kết quả bắt buộc.

Trong sản xuất, chỉ `get()` mà thiếu **timeout, retry budget, cancellation, task manifest và source coverage** vẫn chưa đủ. Nếu task không kết thúc, job phải có chính sách chờ/timeout/cảnh báo thay vì block vô hạn.

### 10.5. Giới hạn của ví dụ

1. `prepare` loại một event có khóa `Z` và chỉ **đếm invalid**. Production cần reason, lineage, quarantine/policy phù hợp, không âm thầm mất dữ liệu.
2. Demo sort toàn bộ sự kiện theo key/sequence vì **batch hữu hạn**; với streaming cần keyed state, buffer gap có giới hạn và checkpoint.
3. Version của entity tăng **liên tiếp** là giả định; không được áp dụng `last+1` trực tiếp cho broker offset hay log LSN.
4. Key A/B/C độc lập; nếu có giao dịch chuyển tiền A→B cần transaction/barrier, không chỉ owner riêng cho A và B.
5. `Summary` sao chép kết quả vào `TreeMap` mới rồi bọc `Collections.unmodifiableMap`; mỗi `KeyResult` là record chỉ chứa dữ liệu bất biến. Demo không mô phỏng shared mutable payload.
6. Kết quả lỗi trong `foldKey` chỉ làm tác vụ fail; các task khác có thể hoàn tất, nhưng **không có publish** khi bất kỳ kết quả bắt buộc nào bị lỗi.
7. `shutdownNow()` ở `finally` là cleanup executor mô phỏng, không đại diện giao thức cancel/compensation production.
8. Hai đường triển khai cố ý **tái dùng `foldKey`**. Test này chứng minh nhất quán giữa các cách lập lịch trên dữ liệu mẫu, nhưng lỗi chung của `foldKey` vẫn có thể lọt qua phép so; các giá trị tính tay ở `main`, bộ test độc lập và đối soát nguồn bổ sung một phần kiểm chứng đó.
9. Chưa có **source offset, checkpoint, transaction, sink idempotency hoặc backpressure**; các yếu tố này cần riêng ở hệ phân tán.

## 11. Thiết kế kiểm thử theo nhiều tầng

Đừng bắt đầu bằng stress test trên một dataset lớn rồi chỉ nhìn một dòng tổng. Hãy xây các tầng:

| Tầng | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Unit** | Đúng một hàm/operation | `SET`, `ADD`, overflow, negative state |
| **Contract** | Đúng validation/dedup/ordering | Cùng `(key,seq)` duplicate hay conflict |
| **Differential** | Song song = oracle tuần tự | 1/2/3/8 worker trên cùng input |
| **Property-based** | Bất biến trên nhiều dữ liệu sinh ra | Tổng final = sum state theo key |
| **Metamorphic** | Thay đổi đầu vào không ảnh hưởng kết quả theo quy luật | Xáo interleaving giữa các key độc lập |
| **Concurrency stress** | Gợi ra race/scheduling bug | Thread start barrier, repeat nhiều seed |
| **Fault injection** | Đúng sau retry/crash | Crash trước/sau sink commit/checkpoint |
| **Integration** | Đúng với broker/state store/sink thật | Rebalance, network lag, schema/version |
| **End-to-end reconciliation** | Kết quả cuối khớp nguồn tại mốc | Manifest coverage + query đối chứng |

### 11.1. Unit test cho phép toán không giao hoán

Với state ban đầu 0:

~~~text
SET(100), ADD(20)  → 120
ADD(20), SET(100)  → 100
~~~

Một phép kiểm thử chỉ dùng toàn `ADD(1)` có thể **không phát hiện lỗi đảo thứ tự** của thuật toán nếu phép cộng cuối vẫn đúng. Hãy cố ý đưa thao tác **không giao hoán** vào bộ kiểm chứng.

### 11.2. Test biên version và validation

- `sequence=0`, âm hoặc thiếu → invalid.
- Khóa rỗng, khác namespace → invalid.
- Version 1 là `ADD` → reject theo hợp đồng.
- `SET(-1)` → invalid.
- `ADD` khiến state âm → reject.
- `ADD` gây overflow → reject, không wraparound.
- `A v1,A v3` → gap.
- `A v2` giống hệt được gửi lại → duplicate.
- `A v2` cùng version payload khác → conflict.
- `A v1` xuất hiện **sau** `A v3` trong batch → sort theo version vẫn cho đúng final, nếu đủ history.

### 11.3. Bất biến phân loại

Nếu mọi delivery được phân loại đúng một nhánh:

\[
N_{\mathrm{input}}=
N_{\mathrm{applied}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{invalid}}+
N_{\mathrm{conflict}}+
N_{\mathrm{pending}}
\]

Tại trạng thái **đã hoàn thành** của bộ ví dụ: conflict và pending bằng 0:

\[
14=11+2+1+0+0
\]

Nếu một event vẫn `PENDING` vì gap, không được gắn job completed chỉ vì các worker đã dừng. Nếu có conflict, ví dụ chọn **fail-closed** thay vì tự công bố một giá trị “gần đúng”.

### 11.4. Bất biến state

Với mỗi khóa \(k\):

\[
state_k=
\operatorname{fold}_{sequence}(
SET/ADD\ events\ hợp\ lệ\ của\ k)
\]

Và:

\[
Total=\sum_{k\in keys}state_k
\]

Hai đẳng thức phải được kiểm tra **cùng mốc input snapshot/manifest**, không chỉ so một số `Total` của worker với một tổng cuối không có provenance.

## 12. Property-based và metamorphic testing

### 12.1. Các phép biến đổi đầu vào vẫn giữ kết quả

Khi các khóa độc lập và mỗi khóa có version order rõ:

1. **Hoán vị sự kiện giữa các khóa:** final state theo key không đổi.
2. **Thêm replay giống hệt một event:** số `duplicate` tăng, nhưng final state không đổi.
3. **Tăng worker count từ 1 lên P:** final state và phân loại không đổi.
4. **Đổi cách chia batch nhưng giữ partition theo khóa:** final state vẫn không đổi.
5. **Chuyển thứ tự nhận các version của cùng khóa trong một batch đầy đủ:** oracle sort theo sequence vẫn cho final state đúng, nếu không có điều kiện phát output sớm.
6. **Thêm key độc lập mới:** state các key cũ không đổi; tổng thay theo đóng góp của key mới.

Các phép biến đổi này giúp phát hiện bug mà một tập dữ liệu cố định có thể không kích hoạt.

### 12.2. Các phép biến đổi không được xem là vô hại

- Thay `SET(80)` thành `ADD(80)`: đổi nghĩa state.
- Thay `eventId` hoặc `version` có bảo đảm duy nhất bằng một ID sinh tùy ý: thay dedup scope.
- Đổi version của một lệnh: có thể đổi kết quả hoặc tạo gap.
- Đổi `amount` từ VND nguyên sang `double`: có thể mất chính xác.
- Đổi cách chia key khi có join/cross-key dependency: có thể thay thứ tự/atomicity.
- Đưa `UPDATE` của CDC vào luồng `ADD` như event bán mới: có thể tính trùng.
- Bỏ late event sau một cửa sổ đã final: thay quality contract, không phải phép biến đổi tương đương.

### 12.3. Sinh nhiều seed có tái lập

Ví dụ logic kiểm thử:

~~~text
for seed in 1..N:
    generate keyed event histories with SET/ADD
    create interleavings and duplicate deliveries
    oracle = sequential(history)
    for workerCount in {1,2,3,4,8}:
        candidate = parallel(history, workerCount)
        assert candidate == oracle
    persist seed and minimal failing case on mismatch
~~~

Đây là **pseudocode về chiến lược test**, không phải lệnh cần chạy trong STEP 4. Với dữ liệu thật, bộ sinh phải tôn trọng những ràng buộc như `SET` khởi tạo, state không âm và sequence liên tiếp; đồng thời chủ động sinh **ca lỗi** để xác nhận fail-closed.

Khi test fail, phải ghi:

- Random seed.
- Dataset nhỏ nhất tái hiện được.
- Worker count, thứ tự submission và điều kiện đồng bộ.
- Schema/rules version.
- Input snapshot/partition manifest.
- Các key/sequence bị sai và kết quả oracle/candidate.

Không cần log toàn bộ payload nhạy cảm vào hệ thống quan sát công khai.

## 13. Stress test và kiểm chứng Java concurrency

### 13.1. Dùng barrier để tăng khả năng xuất hiện race

Một data race thường khó lặp. Có thể cho nhiều thread cùng đứng chờ ở một `CyclicBarrier`, sau đó đồng thời cập nhật state có chủ đích để test **lost update** và visibility. Nhưng:

- Test có thể thành công nhiều lần dù mã sai.
- Lịch thread thay đổi theo JDK/OS/máy.
- Thêm `println` có thể vô tình thay đổi timing làm lỗi biến mất.
- Sleep ngẫu nhiên không bảo đảm một interleaving cụ thể.

Hãy dùng các công cụ đồng bộ cho **test orchestration**, không dùng sleep như chứng minh ordering.

### 13.2. Khi nào dùng `jcstress`?

`jcstress` là công cụ kiểm thử concurrency của hệ sinh thái OpenJDK dùng để khảo sát hành vi race/Java Memory Model. Nó có ích khi cần kiểm các **trạng thái kết quả được phép và không được phép** trong một litmus test nhỏ.

Nó **không thay thế**:

- Tư duy về linearizability/atomicity của nghiệp vụ.
- Test integration với broker và sink.
- Đối soát dữ liệu end-to-end.
- Công cụ race detection và code review cho toàn pipeline.

Theo STEP 4 NEW, bài này **chưa triển khai test suite hoặc chạy công cụ ngoài phạm vi file được giao**; nhắc đến công cụ để người học biết cách lập chiến lược kiểm chứng.

### 13.3. `synchronized`, lock, atomic và actor/key owner

| Cơ chế | Khi dùng hợp lý | Giới hạn |
| --- | --- | --- |
| `synchronized` | Bảo vệ một critical section có nhiều bước | Contention và deadlock nếu đặt lock sai |
| `ReentrantLock` | Cần kiểm soát lock rõ, timeout/condition | Dễ quên unlock; phải dùng finally |
| `AtomicLong` | Một biến số cần read-modify-write nguyên tử | Không tự phối hợp nhiều biến/sink |
| `LongAdder` | Đếm tần suất cao, chấp nhận snapshot đọc không nhất thiết nguyên tử tuyệt đối dưới contention | Không dùng như transaction counter + state |
| `ConcurrentHashMap.compute/merge` | Update per-key theo hợp đồng map | Không thay thế ordering, idempotency và multi-key transaction |
| **Key owner/actor** | Cập nhật state mỗi key tuần tự, nhiều key song song | Hot key, migration, recovery và cross-key transaction |
| **Partition-local collector** | Aggregate kết hợp/giao hoán, mỗi worker một state | Combiner phải đúng, dữ liệu không chồng lấn |

**Không có primitive đồng bộ nào tự chứng minh toàn bộ business invariant.** Trước khi chọn, hãy xác định vùng state được bảo vệ, thứ tự thao tác và phạm vi mà kết quả phải được quan sát nguyên tử.

## 14. Collector, reduce và `parallelStream()` có ràng buộc

### 14.1. Điều kiện của reduction

Một `reduce(identity, accumulator, combiner)` đúng cho parallel stream cần tuân thủ các điều kiện trong hợp đồng API, gồm phần tử đơn vị, tính kết hợp và sự tương thích giữa accumulator/combiner.

Ví dụ đúng cho cộng số nguyên khi miền kết quả phù hợp:

~~~java
long total = values.parallelStream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);
~~~

Không nên dùng combiner không tương thích:

~~~java
// Sai neu dung chung mutable ArrayList giua cac worker
// roi mutate ma khong theo collector contract.
List<Long> shared = new ArrayList<>();
values.parallelStream().forEach(shared::add);
~~~

Nếu muốn thu tất cả phần tử, dùng collector phù hợp hoặc các cấu trúc có quyền sở hữu rõ. Nếu chỉ cần count/sum, thường không phải giữ toàn bộ `List`.

### 14.2. Stateful operations và encounter order

| Thao tác | Khía cạnh cần xét khi parallel |
| --- | --- |
| `map`, `filter` thuần hàm | Có thể chạy trên nhiều thread; tránh side effects |
| `forEach` | **Không đảm bảo encounter order** trong parallel stream |
| `forEachOrdered` | Tôn trọng encounter order của stream có thứ tự, có thể giảm song song | 
| `distinct` | Stateful dedup; chi phí đồng bộ/giữ state, dựa trên `equals/hashCode` |
| `sorted` | Cần tổ chức lại nhiều phần tử, memory/CPU lớn |
| `limit` trên ordered stream | Có thể cần phối hợp giữ tiền tố đúng |
| `groupingBy` | Gộp map/collector, có chi phí combiner |
| `groupingByConcurrent` | Cần hiểu concurrency/ordering characteristics và downstream collector |

Đừng đổi từ `forEach` sang `forEachOrdered` rồi kết luận mọi trạng thái ngoài stream đã an toàn; một task có thể gọi async sink, và side effects xảy ra **sau** callback vẫn cần ordering/ack riêng.

### 14.3. Không truyền stream `parallel()` vào mọi đoạn code

`parallelStream()` thường dùng ForkJoin common pool theo cách triển khai/thực thi phù hợp, ảnh hưởng đến scheduling và các workload cùng tiến trình. Với blocking I/O, tài nguyên hạn chế hoặc nhiệm vụ có kiểm soát timeout/retry, việc quản lý executor riêng có thể phù hợp hơn.

Đặc biệt:

- Không để các task nested tự spawn vô hạn.
- Không chia rất nhỏ khiến overhead áp đảo tính toán.
- Không dùng `Thread.sleep` để cưỡng ép order.
- Không quên đo GC/allocation và network sau khi tăng concurrency.
- Không bỏ `Future.get`/task join mà vẫn xuất final aggregate.

## 15. Batch, streaming và phân tán: cùng bất biến, khác cách thực thi

| Yêu cầu | Batch trong JVM | Streaming liên tục | Distributed processing |
| --- | --- | --- | --- |
| Phạm vi nguồn | Input snapshot/file/range | Offset/LSN và event-time windows | Nhiều partition/nguồn |
| Chia việc | Chunk hoặc hash key | Keyed operator, partition | Shard/worker ownership |
| Ordering | Có thể sort trước fold | Sequence, buffer gap, watermark | Route/epoch/fencing |
| Dedup | Set/Map trong batch | Durable state với horizon replay | Scope xuyên partition/sink |
| Aggregate | Local partial + combiner | Incremental keyed/window state | Shuffle/fan-in + checkpoint |
| Hoàn thành | Manifest + tất cả task + publish | Theo window/checkpoint; luồng vô hạn | Barrier và commit protocol |
| Retry | Chạy lại task/job | Replay từ checkpoint | Attempt failover, speculative |
| Backpressure | Chunk size và staging quota | Bounded queues/state budget | Broker lag, hot key, network |
| Oracle | Single-thread trên mẫu/snapshot | Replay sample từ nguồn canonical | So nguồn tại mốc nhất quán |

### 15.1. Batch: chia theo dòng hay theo khóa?

Nếu tác vụ là chuẩn hóa/parse độc lập, chia theo chunk có thể hợp lý. Nếu tác vụ là state machine theo `orderId`, cần:

- Route toàn bộ thao tác cùng order tới một owner, hoặc
- Có một giai đoạn tập hợp/sort theo sequence trước khi apply, hoặc
- Dùng cơ chế state backend có ordering/transaction phù hợp.

**Không đồng nhất** “có 8 CPU core” với “chia một chuỗi UPDATE/DELETE của cùng order thành 8 phần có thể gộp bằng cộng số”.

### 15.2. Streaming: dữ liệu đến muộn và window revision

Ở cửa sổ event time, nhiều worker có thể phát các partial tại những thời điểm khác nhau. Watermark không phải source offset và không tự cung cấp global order.

Nếu một event cũ hợp lệ tới sau kết quả on-time nhưng trước `FINAL`:

- Window state có thể cần update và phát bản **revision**.
- Sink hiểu output là **snapshot/upsert** hay **delta** phải rõ.
- Replays cùng event không được cộng trùng.
- Checkpoint phải bảo toàn state/window/version/offset.

Tính đúng của per-key state là cần, nhưng **không đủ** cho một window result toàn cục nếu mốc watermark/epoch chưa được phối hợp.

### 15.3. Phân tán: mất thứ tự sau rebalance

Giả sử khóa `A` chuyển từ worker W1 sang W2:

~~~text
W1 xử lý A v5
W2 bắt đầu A v6
W1 còn một retry A v4 đến sau
~~~

Nếu W1 vẫn có quyền ghi sink, nó có thể ghi đè state mới bằng một kết quả cũ. Thiết kế phải có:

- State transfer gồm current value, version, dedup và pending.
- Epoch/lease/fencing để owner cũ không tiếp tục commit.
- Checkpoint/offset tương ứng.
- Sink từ chối version cũ và upsert idempotent.
- Kiểm tra lại trên snapshot nguồn/manifest sau rebalance.

**Keyed routing chỉ có giá trị khi được bảo toàn qua toàn bộ vòng đời worker, không chỉ lúc vừa khởi tạo cluster.**

## 16. Retry, checkpoint, transaction và exactly-once

### 16.1. Một tình huống crash phổ biến

~~~mermaid
sequenceDiagram
    participant SRC as Source
    participant W as Worker
    participant S as Sink
    SRC->>W: Event A v2
    W->>W: Áp dụng A=120
    W->>S: Upsert A=120 v2
    S-->>W: Commit thành công
    Note over W: Crash trước checkpoint/ack
    SRC->>W: Replay Event A v2
    Note over W: Nếu không có idempotency, sink có thể bị tác động lần hai
~~~

Nếu chỉ lưu `AtomicLong` trong RAM, sau crash vẫn mất state. Muốn tính đúng sau retry phải thiết kế **quan hệ giữa state, tiến độ nguồn và tác động ở sink**.

### 16.2. Checklist cho tính đúng end-to-end

1. Source cho phép đọc lại vị trí nào sau crash?
2. State được checkpoint tại mốc nào, cùng version/offset nào?
3. Có pending event/gap chưa áp dụng nhưng đã ack không?
4. Sink ghi **snapshot/upsert** hay delta/append?
5. Nếu sink đã commit nhưng ACK mất, có thể kiểm tra theo `(key,version)` không?
6. Một attempt cũ có thể ghi đè kết quả của owner mới không?
7. Một transaction nguồn cập nhật nhiều khóa có cần xuất hiện nguyên tử ở downstream không?
8. Có chính sách backfill khi retention của log nguồn hết hạn không?

**Exactly-once là một bảo đảm theo phạm vi cụ thể**, không tự suy ra từ việc dùng Java Stream API, thread-safe map hay checkpoint của một component.

### 16.3. Snapshot vs delta

Với trạng thái A=120:

~~~text
SNAPSHOT(key=A,version=2,value=120)
~~~

ghi lặp vào sink dạng upsert đúng version có thể **không đổi kết quả**, nếu sink từ chối content conflict và version cũ.

Ngược lại:

~~~text
DELTA(key=A,event=v2,add=20)
~~~

nếu append/cộng hai lần sau replay có thể đưa state từ 120 thành 140. Delta sink cần idempotency token/dedup/transaction.

**Không thể đánh giá song song hóa chỉ bằng tính đúng của `Map` trong worker mà bỏ sink và failure semantics.**

## 17. Tăng song song theo từng bước và đo lường có kiểm soát

Một kế hoạch triển khai an toàn:

1. **Chốt baseline:** phiên bản rules/schema, input snapshot, output và bộ test tình huống biên.
2. **Đưa các bước stateless sang song song trước:** decode, parse, normalize thuần hàm.
3. **Thêm partition theo key:** chuyển state mutation cho owner, giữ per-key order.
4. **Thiết kế fan-in đúng:** chỉ gộp kết quả task logic một lần, có barrier/manifest.
5. **Thêm retry/fault injection:** lỗi ở worker, coordinator, sink và checkpoint.
6. **Đối soát trên nhiều seed, worker count và phân bố khóa.**
7. **Đo hiệu năng sau correctness gate:** throughput, p95/p99 latency, lag, CPU, GC, allocation và chi phí điều phối.
8. **Tăng dần tỷ lệ tải:** theo dõi canary/shadow run và có đường rollback.

### 17.1. Khi nào tăng worker không tăng throughput?

| Nguyên nhân | Dấu hiệu | Cần xem |
| --- | --- | --- |
| Hot key | Một worker bận, worker khác rảnh | Key skew, ownership, stateful ordering |
| Lock contention | Thread chờ nhiều, CPU không tăng hiệu quả | Vùng critical section |
| Memory bandwidth | CPU bận nhưng events/s không tăng | Object layout, allocation, cache misses |
| GC pressure | p99 latency xấu đi | Allocation rate, live set, heap |
| I/O bottleneck | Worker chờ DB/sink | Throughput nguồn, pool, rate limit |
| Shuffle/network | Fan-in lag tăng | Bytes truyền, projection, partial aggregate |
| Tiny tasks | Thời gian scheduling chiếm nhiều | Chunk size, granularity |
| Checkpoint lớn | Throughput dao động | State size, timer và checkpoint overhead |

Không tối ưu bằng cách xóa validation, idempotency hoặc rút ngắn state retention **trái hợp đồng** để làm benchmark đẹp.

### 17.2. Correctness gate trước hiệu năng

Một pipeline chỉ được coi là ứng viên tăng worker khi:

~~~text
sameInputSnapshot = true
sameRulesVersion  = true
allMandatoryTasksFinished = true
inputClassificationReconciled = true
perKeyStateMatchesOracle = true
aggregatesMatchOracle = true
sinkCommitVerified = true
replayAndRetrySafe = true
~~~

Đây là **checklist minh họa**, không phải một API Java. Một kiểm tra fail phải giữ trạng thái `BLOCKED/FAILED/INCOMPLETE`, không tự hạ thấp điều kiện khi đã tăng worker.

## 18. Các lỗi và ngộ nhận phổ biến

| Ngộ nhận | Điều đúng |
| --- | --- |
| “`parallelStream()` tự làm nghiệp vụ đúng.” | Nó thay cách thực thi; tính đúng phụ thuộc hàm, collector, state và side effects. |
| “Không ném exception là thread-safe.” | Data race có thể âm thầm làm mất update. |
| “Kết quả khớp một lần là đã chứng minh.” | Cần test nhiều interleavings, property, review và lập luận invariant. |
| “Dùng `ConcurrentHashMap` là đủ.” | Không bảo đảm version order, multi-key atomicity hoặc sink idempotency. |
| “`volatile` khiến `counter++` atomic.” | Không; cần atomic primitive/lock tùy invariant. |
| “`synchronizedList` làm mọi chuỗi thao tác atomic.” | Từng thao tác đồng bộ không tự làm transaction nhiều bước. |
| “Mọi `reduce` đều an toàn khi chạy parallel.” | Combiner phải đúng, phép gộp cần kết hợp và side effects không được phá contract. |
| “Có thể cộng trung bình của hai partition.” | Phải gộp `(sum,count)` theo trọng số. |
| “Mọi phép cộng `double` cho cùng kết quả.” | Floating-point không kết hợp chính xác khi đổi cây tính. |
| “Version lớn hơn giữa hai key nghĩa là xảy ra sau.” | Per-key version chỉ so trong chính khóa. |
| “Chia cùng key cho nhiều worker giúp nhanh mà không đổi nghĩa.” | `SET`/`ADD` có ordering; cần owner/sequence. |
| “Dedup local từng partition là dedup toàn cục.” | Sai nếu cùng ID có thể xuất hiện ở nhiều partition. |
| “Tăng worker nhưng không chờ mọi `Future` vẫn có final.” | Có thể công bố partial. |
| “Output sink append lại sau retry không sao.” | Có thể double counting. |
| “Watermark là global offset.” | Là tiến độ event time theo ngữ nghĩa engine, không phải total log order. |
| “Tăng worker xử lý được mọi bottleneck.” | Có thể bị giới hạn bởi hot key, lock, GC, I/O hoặc network. |
| “Oracle và candidate khớp nghĩa là nguồn đủ dữ liệu.” | Cả hai có thể cùng thiếu một partition; cần source coverage. |
| “Một tổng bằng nhau nghĩa là mọi khóa đúng.” | Các sai lệch theo khóa có thể bù trừ. |

## 19. Tự kiểm tra

### Câu hỏi

1. Phân biệt concurrency với parallelism. Có thể có concurrency khi máy chỉ dùng một core không?
2. Vì sao cần hợp đồng dữ liệu trước khi chuyển từ vòng lặp tuần tự sang `parallelStream()`?
3. `HashMap` và `ArrayList` có an toàn khi nhiều thread ghi cùng lúc không?
4. Vì sao `counter++` trên một biến `volatile long` vẫn có thể lost update?
5. `ConcurrentHashMap.merge` giải quyết vấn đề nào và **không** giải quyết vấn đề nào của một pipeline có replay và `SET`/`ADD`?
6. Nếu input có 14 lần nhận, 11 applied, 2 duplicate và 1 invalid, bất biến phân loại là gì?
7. Tính giá trị cuối của A sau `SET(100), ADD(20), SET(80), ADD(10)`.
8. Vì sao A có thể được fold trên một worker còn B trên worker khác, nhưng không nên đưa hai lệnh `SET/ADD` của A cho hai worker tự commit tùy ý?
9. Nếu cùng `(key,seq)` có hai payload khác nhau, có được chọn bản đến sau theo arrival time không?
10. Nếu A có version 1 và 3 nhưng thiếu 2, phải làm gì theo hợp đồng version liên tiếp?
11. Vì sao `average` không được gộp bằng trung bình không trọng số giữa hai average?
12. Floating-point có luôn cho cùng bit kết quả khi đổi cây gộp trong parallel reduction không?
13. Vì sao so một tổng cuối bằng nhau chưa chứng minh state từng khóa đúng?
14. Nếu một worker đã ghi sink thành công rồi crash trước checkpoint, lỗi nào có thể xuất hiện?
15. Dùng `Future.get()` có tác dụng gì đối với completion và memory visibility?
16. Một kết quả song song khớp oracle trên một dataset đã chứng minh đúng mọi interleavings chưa?
17. Đưa một cách thay đổi input mà kết quả cuối **phải giữ nguyên**, và một thay đổi **không được giả định giữ nguyên**.
18. Khi một hot key cần tuần tự, có thể tăng worker để làm nó song song vô hạn không? Những phương án khác là gì?
19. Nêu các chỉ số hiệu năng nên đo **sau khi** correctness gate qua.
20. Tại sao source snapshot, dedup scope, checkpoint và sink phải được đưa vào phép kiểm chứng end-to-end?

### Gợi ý trả lời

1. Concurrency là các hoạt động có vòng đời xen kẽ; parallelism là thực thi thật cùng lúc. **Có**, một core vẫn có thể xen kẽ các task concurrent.
2. Vì nhiều phép xử lý có side effects, thứ tự, state và dedup; thay lịch thực thi có thể làm kết quả sai dù phép toán cục bộ hợp lệ.
3. **Không**, khi cùng ghi mà không có đồng bộ/ownership phù hợp.
4. Vì `++` gồm nhiều bước đọc/cộng/ghi; `volatile` không tạo một read-modify-write atomic.
5. `merge` giải quyết cập nhật concurrent theo API map; không tự biết replay, thứ tự version, thay thế state hay transaction với sink.
6. **14 = 11 + 2 + 1**; mọi delivery thuộc một nhánh.
7. **90**.
8. A và B độc lập theo hợp đồng; trong A, `SET/ADD` không giao hoán, phải giữ sequence.
9. **Không**, đây là conflict theo version; cần từ chối và đối soát nguồn.
10. Phát hiện `VERSION_GAP`, chờ/replay/resync thay vì nhảy qua.
11. Vì từng trung bình có thể có số mẫu khác nhau; merge `(sum,count)` rồi chia.
12. **Không**, phép cộng floating-point có làm tròn và không kết hợp chính xác.
13. Vì sai lệch hai khóa có thể bù nhau; phải đối chiếu từng `(key,version)` và counts.
14. Replay có thể tạo thêm tác động ở sink, đặc biệt với delta/append; cần idempotency/transaction.
15. Chờ task hoàn tất, nhận exception và có bảo đảm visibility/happens-before khi lấy kết quả.
16. **Chưa.** Cần property/differential nhiều ca, stress, fault injection và lý giải invariant.
17. Xáo interleaving giữa những khóa độc lập theo version có thể giữ final state; đổi `SET` thành `ADD` thì không.
18. Không chia cùng key tùy ý nếu cần state order; có thể tối ưu phần stateless, phân khối các phép gộp hợp lệ hoặc đổi kiến trúc theo contract.
19. Throughput, p95/p99 latency, CPU, GC, allocation, lag, lock contention, queue depth, checkpoint và network/shuffle.
20. Vì thuật toán trong RAM có thể đúng nhưng vẫn thiếu input, đếm trùng sau retry hoặc công bố output chưa commit.

## Ghi nhớ

- **Kiểm chứng trước, tăng song song sau.** Chốt hợp đồng, oracle tuần tự, bất biến và nguồn dữ liệu đối chứng rồi mới thay đổi worker count.
- **Thread safety không đồng nghĩa tính đúng nghiệp vụ.** Atomic map/counter không tự giải quyết replay, ordering, snapshot hay transaction.
- **Phân chia theo khóa** có thể giúp song song hóa những thực thể độc lập, trong khi vẫn giữ **thứ tự các thao tác không giao hoán** của cùng entity.
- **Reduce/combiner phải đúng ngữ nghĩa**: phép gộp kết hợp, phần tử đơn vị, overflow, rounding và dedup scope đều quan trọng.
- **Differential/property/stress/fault tests** tìm các dạng lỗi khác nhau; không một lần chạy thành công nào chứng minh mọi lịch thread đều đúng.
- **Batch, streaming và phân tán** cần kiểm tra thêm manifest, watermark, checkpoint, sink idempotency, retry và phục hồi.
- **Chỉ benchmark sau correctness gate**, và đo cả throughput, latency, bộ nhớ, backpressure lẫn kết quả đối soát; không hy sinh chất lượng dữ liệu để đổi số worker.

Trong **DATA_PROCESSING**, tính đúng của pipeline chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp là điều kiện bắt buộc trước mọi tối ưu concurrency. Một thiết kế tốt không chỉ **tính nhanh hơn**, mà còn chứng minh được **cùng dữ liệu, cùng quy tắc, cùng phạm vi hoàn thành thì kết quả không bị thay đổi bởi mức song song, retry hoặc lịch thực thi**.
