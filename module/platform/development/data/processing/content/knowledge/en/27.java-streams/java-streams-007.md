# Dừng sớm với match, findFirst hoặc findAny

> **Chương:** Java Stream  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp; kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **short-circuiting terminal operations** trong Java Stream: phép toán nào có thể trả kết quả **trước khi duyệt hết** một nguồn dữ liệu.
2. Chọn đúng giữa `anyMatch`, `allMatch`, `noneMatch`, `findFirst` và `findAny` theo câu hỏi nghiệp vụ.
3. Hiểu **tính lười (lazy)** của các intermediate operations, cơ chế traversal chỉ bắt đầu khi có terminal operation, và vì sao một Stream **chỉ được tiêu thụ một lần**.
4. Phân tích kết quả ba phép `match` trên **stream rỗng**, kể cả quy tắc đúng một cách hiển nhiên (vacuous truth) của `allMatch`.
5. Phân biệt **encounter order của stream** với **thứ tự thời gian nghiệp vụ**; biết lúc nào `findFirst` ổn định, lúc nào phải `min`/`sorted` với comparator rõ.
6. Sử dụng `Optional` an toàn khi `findFirst`/`findAny` không thấy phần tử; tránh `get()` mù quáng, `null` và giả định sai về phần tử được chọn.
7. Hiểu rằng `findAny` có thể chọn **bất kỳ phần tử phù hợp**, đặc biệt khi parallel/unordered, và vì sao không nên dựa vào một eventId nhất định để viết logic nghiệp vụ.
8. Đánh giá chi phí của `filter`, `map`, `sorted`, `distinct`, `limit`, `flatMap` và **parallelStream**, đặc biệt khi có nguồn lớn hoặc nguồn vô hạn.
9. Viết, đọc và kiểm tra ví dụ **Java 17 hoàn chỉnh** về tìm payment CAPTURED, phát hiện khoản tiền lớn, kiểm tra tính hợp lệ và đối soát kết quả.
10. Tách short-circuit query trong một JVM khỏi **ACK/checkpoint, event-time window, dedup, sink commit và bảo đảm kết quả** của một pipeline batch/streaming/phân tán.

## 2. Tình huống thực tế trong DATA_PROCESSING

Một pipeline đọc danh sách thanh toán, lọc trạng thái, kiểm tra hợp đồng dữ liệu và gom theo tenant/account/phút UTC. Nhưng trước các bước tổng hợp tốn kém, đôi khi chỉ cần hỏi:

- **Có ít nhất một giao dịch CAPTURED từ 300.000 VND trở lên không?**
- **Tất cả bản ghi nguồn có eventId hợp lệ không?**
- **Có hoàn toàn không xuất hiện khoản tiền âm không?**
- **Giao dịch CAPTURED đầu tiên của tài khoản T1/A01 trong thứ tự danh sách là giao dịch nào?**
- **Có một giao dịch CAPTURED nào của tài khoản đó để kiểm tra sự tồn tại không?**
- **Giao dịch có thời điểm `occurredAt` sớm nhất** của tài khoản đó có thực sự là phần tử đầu trong danh sách không?

Những câu hỏi này **không đòi biết toàn bộ kết quả aggregate**. Dùng `anyMatch` hoặc `findFirst` có thể giúp **dừng việc traversal sớm**. Ngược lại, để biết tổng tiền theo tài khoản hoặc số event CAPTURED chính xác, ta vẫn phải xử lý đủ các contributions hợp lệ trong phạm vi tính toán.

### 2.1. Tập dữ liệu xuyên suốt

Ví dụ có 8 sự kiện nguồn, cùng ngày **29/11/2026 UTC**, có eventId duy nhất và số tiền là VND:

| Thứ tự trong `List` | eventId | tenant/account | Trạng thái | `occurredAt` UTC | amountVnd |
| ---: | --- | --- | --- | --- | ---: |
| 1 | E01 | T1/A01 | CAPTURED | 10:00:20 | 100000 |
| 2 | E02 | T1/B01 | FAILED | 10:00:01 | 40000 |
| 3 | E03 | T1/A01 | CAPTURED | 10:00:05 | 70000 |
| 4 | E04 | T2/C01 | CAPTURED | 10:00:50 | 500000 |
| 5 | E05 | T1/A01 | CAPTURED | 10:00:40 | 20000 |
| 6 | E06 | T1/B01 | CAPTURED | 10:01:05 | 30000 |
| 7 | E07 | T1/A01 | FAILED | 10:01:10 | 10000 |
| 8 | E08 | T2/D01 | CAPTURED | 10:01:11 | 15000 |

Có 8 source events, **6 CAPTURED** và **2 FAILED**. Tổng của các CAPTURED là:

\[
100000+70000+500000+20000+30000+15000=735000\;\text{VND}.
\]

Theo tenant:

- `T1`: 4 CAPTURED, tổng **220000 VND**.
- `T2`: 2 CAPTURED, tổng **515000 VND**.

Ba CAPTURED của `T1/A01` là **E01, E03, E05** theo encounter order của `List`. Nhưng theo `occurredAt`:

\[
E03\ (10{:}00{:}05)
\lt E01\ (10{:}00{:}20)
\lt E05\ (10{:}00{:}40).
\]

Vì vậy:

- `findFirst()` sau filter trên danh sách gốc trả về **E01**.
- `min(Comparator.comparing(Payment::occurredAt))` trả về **E03**.
- `findAny()` chỉ cam kết một trong **E01, E03, E05**, nếu có kết quả; không cam kết ID nào.

Đây là ba câu hỏi khác nhau. **Không nên dùng `findFirst` để diễn đạt “thời gian sự kiện sớm nhất” khi nguồn chưa được sắp theo event time.**

## 3. Short-circuiting terminal operation là gì?

### 3.1. Intermediate và terminal operations

Một pipeline điển hình:

~~~java
boolean found = payments.stream()
    .filter(p -> p.status() == Status.CAPTURED)
    .map(Payment::amountVnd)
    .anyMatch(amount -> amount >= 300_000L);
~~~

Các bước:

1. `payments.stream()` tạo một stream từ collection.
2. `filter` khai báo một thao tác trung gian; chưa cần đọc tất cả phần tử ngay.
3. `map` khai báo một bước trung gian tiếp theo.
4. `anyMatch` là **terminal operation**: bắt đầu yêu cầu phần tử từ pipeline và có thể ngừng khi kết quả đã xác định.

Stream pipeline thường vận hành **lười và theo nhu cầu**: với các thao tác stateless cơ bản, phần tử được đi qua các stage khi terminal operation yêu cầu, không nhất thiết tạo danh sách trung gian giữa `filter` và `map`.

**Stream không phải một collection lưu dữ liệu**. Nó là mô tả quá trình duyệt và biến đổi một nguồn. Sau khi terminal operation đã tiêu thụ, không được tái sử dụng cùng Stream object cho một terminal operation khác.

### 3.2. Vì sao có thể dừng sớm?

Để tính một `boolean` về sự tồn tại, ta không cần biết mọi bản ghi nếu đã thấy bằng chứng đủ:

- `anyMatch(P)`: gặp **một phần tử P=true** thì kết quả đã chắc chắn **true**.
- `allMatch(P)`: gặp **một phần tử P=false** thì kết quả đã chắc chắn **false**.
- `noneMatch(P)`: gặp **một phần tử P=true** thì kết quả đã chắc chắn **false**.
- `findFirst()`: khi phần tử đầu tiên **theo encounter order** đã được tìm thấy, không cần duyệt phần còn lại của pipeline theo cùng chiến lược.
- `findAny()`: khi có một phần tử phù hợp bất kỳ, có thể trả về mà không phải duy trì lựa chọn “đầu tiên”.

Đây là **khả năng dừng sớm**, không phải hợp đồng “hàm predicate chắc chắn được gọi đúng N lần” trong mọi trường hợp.

Đặc biệt ở **parallel Stream**, các workers có thể đã xử lý thêm phần tử trước khi tín hiệu hủy lan tới họ. Một số intermediate stages có thể cần đọc/buffer nhiều phần tử trước khi phép terminal được trả về.

### 3.3. Những phép toán không thể biết kết quả chỉ từ một match

Để trả `count()` chính xác, thường phải biết số phần tử đủ điều kiện; để trả `sum()` chính xác, phải xét mọi đóng góp trong tập cần tổng hợp. Các phép `collect(groupingBy(...))`, `reduce(...)` hay `max(...)` cũng thường cần hết dữ liệu thuộc phạm vi của chúng.

Lưu ý Java Stream có thể **tối ưu một số trường hợp** (ví dụ nguồn `SIZED` và pipeline không làm thay đổi cardinality) nên không thể dựa vào `peek`/side effect để khẳng định chính xác số lần stage trung gian được chạy. Nói “`count` nhất thiết gọi mọi predicate/map” là quá rộng.

**Quy tắc:** lựa chọn terminal operation theo **ý nghĩa kết quả**, sau đó mới cân nhắc tối ưu traversal. Đừng thay `count() > 0` bằng `anyMatch` nếu nghiệp vụ thật sự cần **đếm bao nhiêu**, hoặc dùng `findAny` để lấy “bản ghi mới nhất”.

### 3.4. Stream API không đồng nghĩa stream sự kiện liên tục

`Collection.stream()` và `parallelStream()` tạo pipeline xử lý **trong JVM hiện tại**. Nó không tự cung cấp Kafka offsets, ACK, checkpoint, watermark, state backend hoặc phân tán trên nhiều máy.

Khi source là một `List` hữu hạn, short-circuit nói về **traversal của List/Stream pipeline này**. Trong streaming engine phân tán, việc một worker tìm thấy một event có thể chỉ dừng **một truy vấn/lời gọi cục bộ**, không chứng minh mọi source partitions đã được đọc hoặc một cửa sổ nghiệp vụ đã hoàn tất.

## 4. `anyMatch`: có ít nhất một phần tử đáp ứng điều kiện?

### 4.1. Định nghĩa và điểm dừng

Với vị từ \(P(x)\):

\[
\operatorname{anyMatch}(P)
\equiv \exists x \in S:P(x).
\]

Nếu tồn tại một phần tử phù hợp, `anyMatch` có thể trả về **true ngay khi phát hiện**. Nếu không có phần tử phù hợp, thông thường cần duyệt hết một stream hữu hạn để kết luận **false**.

~~~java
boolean hasLargeCapture = payments.stream()
    .anyMatch(p ->
        p.status() == Status.CAPTURED
        && p.amountVnd() >= 300_000L
    );
// true do E04 = 500000 VND.
~~~

Có thể viết theo hướng filter:

~~~java
boolean hasLargeCapture = payments.stream()
    .filter(p -> p.status() == Status.CAPTURED)
    .anyMatch(p -> p.amountVnd() >= 300_000L);
~~~

Hai biểu thức cùng kết quả logic với dữ liệu bất biến và các phép kiểm thuần. Tuy nhiên **không nên suy** rằng chúng luôn có cùng số lời gọi stage, cùng hiệu năng hoặc hành vi khi predicate có side effect.

### 4.2. Dùng anyMatch thay cho collect toàn danh sách

Phản ví dụ tốn bộ nhớ khi chỉ hỏi về sự tồn tại:

~~~java
List<Payment> large = payments.stream()
    .filter(p -> p.amountVnd() >= 300_000L)
    .toList();

boolean found = !large.isEmpty();
~~~

Nếu chỉ muốn biết “có hay không”, một `anyMatch` giúp không cần materialize toàn bộ danh sách các khoản lớn:

~~~java
boolean found = payments.stream()
    .anyMatch(p -> p.amountVnd() >= 300_000L);
~~~

Nhưng nếu consumer **cần danh sách** tất cả khoản lớn để điều tra thì `filter(...).toList()` mới diễn đạt đúng nhu cầu; tối ưu không được làm mất dữ liệu nghiệp vụ cần thiết.

### 4.3. Đừng coi anyMatch là kiểm tra đầy đủ pipeline

`anyMatch(validPayment) == true` chỉ chứng minh **ít nhất một** payment hợp lệ. Nó **không** chứng minh mọi records hợp lệ, nguồn đã đầy đủ, không trùng event, tổng tiền đúng hay đã commit vào sink.

Nếu yêu cầu “tất cả records hợp lệ”, phải dùng `allMatch` hoặc validate toàn nguồn theo contract; nếu yêu cầu tập các lỗi chi tiết, còn phải **thu thập** errors thay vì short-circuit khi gặp lỗi đầu tiên.

## 5. `allMatch` và `noneMatch`: khi nào trả false sớm?

### 5.1. allMatch: mọi phần tử đều thỏa P

\[
\operatorname{allMatch}(P)
\equiv \forall x \in S:P(x).
\]

~~~java
boolean everyIdPresent = payments.stream()
    .allMatch(p ->
        p.eventId() != null
        && !p.eventId().isBlank()
    );
~~~

Khi có **một** phần tử không thỏa predicate, `allMatch` có thể trả về **false**. Nếu mọi phần tử đều thỏa trên một nguồn hữu hạn, thường cần đủ nguồn để kết luận true (trừ trường hợp có tối ưu hợp lệ theo nguồn/pipeline).

**Chú ý:** `allMatch(p -> p.status() == CAPTURED)` trên tập mẫu trả **false** vì E02 và E07 là FAILED. Điều này không nói phần còn lại của dữ liệu bị mất; nó chỉ trả lời đúng câu hỏi “mọi event đều CAPTURED?”.

### 5.2. noneMatch: không có phần tử nào thỏa P

\[
\operatorname{noneMatch}(P)
\equiv \forall x \in S:\neg P(x).
\]

~~~java
boolean noNegativeAmount = payments.stream()
    .noneMatch(p -> p.amountVnd() < 0L);
~~~

Nếu phát hiện một record có amount âm, `noneMatch` có thể **trả false sớm**. Để chứng minh không có record âm trong một tập hữu hạn, phải có nguồn đầy đủ đúng scope; nếu chỉ kiểm 20 records đầu, không thể suy toàn kỳ không có bản ghi âm.

### 5.3. Quan hệ logic giữa các phép match

Với cùng một predicate **thuần và xác định**:

\[
\operatorname{noneMatch}(P)=\neg\operatorname{anyMatch}(P).
\]

\[
\operatorname{allMatch}(P)=\neg\operatorname{anyMatch}(\neg P).
\]

\[
\operatorname{noneMatch}(P)=\operatorname{allMatch}(\neg P).
\]

Ví dụ:

~~~java
boolean noFailed = payments.stream()
    .noneMatch(p -> p.status() == Status.FAILED);

boolean noFailedEquivalent = !payments.stream()
    .anyMatch(p -> p.status() == Status.FAILED);
~~~

Cả hai trả **false** trên tập mẫu (có E02 và E07 FAILED). Mỗi biểu thức tạo **stream mới**, bởi một Stream đã terminal-consume không được dùng lại.

Nếu predicate phụ thuộc biến toàn cục thay đổi, thời gian hiện tại hoặc state bị mutate trong lúc chạy, các đẳng thức logic không còn là cơ sở tin cậy cho code có side effect; hãy giữ predicate **stateless/non-interfering**.

### 5.4. Trường hợp stream rỗng

Bảng dưới là phần bắt buộc khi dùng match:

| Stream rỗng | Kết quả | Giải thích |
| --- | --- | --- |
| `anyMatch(P)` | `false` | Không tồn tại phần tử thỏa P |
| `allMatch(P)` | `true` | Không có phản ví dụ; vacuous truth |
| `noneMatch(P)` | `true` | Không tồn tại phần tử thỏa P |
| `findFirst()` | `Optional.empty()` | Không có phần tử |
| `findAny()` | `Optional.empty()` | Không có phần tử |

~~~java
List<Payment> none = List.of();

boolean any = none.stream().anyMatch(p -> true);  // false
boolean all = none.stream().allMatch(p -> false); // true
boolean zero = none.stream().noneMatch(p -> true);// true
~~~

**Bẫy nghiệp vụ:** nếu “mọi thanh toán đều hợp lệ” chỉ được chấp nhận khi có ít nhất một thanh toán, thì `allMatch(valid)` **chưa đủ**, vì stream rỗng trả true. Cần kiểm **tập không rỗng** theo contract:

~~~java
boolean hasRecordsAndAllValid =
    !payments.isEmpty()
    && payments.stream().allMatch(Payment::isValid);
~~~

Nếu nguồn không phải `Collection`, phải có một cách kiểm presence hoặc tổng số records đã đọc **không tiêu thụ cùng stream hai lần**.

### 5.5. Trả boolean hay thu thập mọi lỗi?

`allMatch` trả boolean; nó không cho danh sách bản ghi lỗi. Nếu quy trình dữ liệu cần **quarantine tất cả records sai**, dùng một tuyến validate/routing đọc đủ dữ liệu, thu errors có cận và ghi output hợp đồng. Không dùng `allMatch` rồi dựa vào side effect trong predicate để mong có danh sách lỗi đầy đủ — short-circuit có thể bỏ qua phần sau.

## 6. `findFirst`: phần tử đầu tiên theo encounter order

### 6.1. Trả về Optional thay vì null

~~~java
Optional<Payment> first = payments.stream()
    .filter(p ->
        p.tenantId().equals("T1")
        && p.accountId().equals("A01")
        && p.status() == Status.CAPTURED
    )
    .findFirst();
~~~

Với nguồn `List` có encounter order theo thứ tự elements, `first` chứa **E01**. Kết quả có kiểu `Optional<Payment>`:

- Nếu có match: `Optional.of(E01)`.
- Nếu không có match: `Optional.empty()`.
- Không được giả Optional luôn present rồi gọi `first.get()` khi không có dữ liệu.

`Optional` đại diện **một phần tử hoặc không có**, không phải “một record chứa null”. Nếu phần tử thực sự được chọn là `null`, `findFirst`/`findAny` có thể ném `NullPointerException`; nên validate và không để nguồn chứa null elements.

### 6.2. Encounter order đến từ nguồn và pipeline

| Nguồn/pipeline | Encounter order | Ý nghĩa `findFirst` |
| --- | --- | --- |
| `List.stream()` | Có, theo thứ tự list | Phần tử đầu tiên phù hợp của list |
| `Arrays.stream(...)` | Có, theo thứ tự mảng | Phần tử đầu tiên phù hợp của mảng |
| `LinkedHashSet.stream()` | Có theo insertion order | Phần tử phù hợp đầu theo thứ tự thêm |
| `HashSet.stream()` | Không có thứ tự encounter được bảo đảm | Không thể diễn giải là “đầu tiên theo nhập” |
| `stream.sorted(comparator)` | Đặt thứ tự theo comparator | Match đầu tiên theo sort key |
| `stream.unordered()` | Loại bỏ ràng buộc encounter order | Không hứa “đầu tiên” như nguồn gốc |
| `parallelStream()` trên `List`, vẫn ordered | Giữ ràng buộc encounter order | `findFirst` phải bảo toàn phần tử đầu tiên phù hợp |

Đừng phụ thuộc thứ tự lặp của `HashMap`/`HashSet` làm ordering nghiệp vụ. Nếu cần record theo mốc thời gian hay priority, hãy tạo **thứ tự rõ ràng**.

### 6.3. “Đầu tiên được nhận” khác “thời điểm sự kiện sớm nhất”

Trong tập mẫu, E01 xuất hiện ở đầu `List` cho T1/A01, nhưng:

- E01 `occurredAt=10:00:20`.
- E03 `occurredAt=10:00:05`.

Nếu yêu cầu **sớm nhất theo event time**, dùng:

~~~java
Optional<Payment> earliest = payments.stream()
    .filter(p ->
        p.tenantId().equals("T1")
        && p.accountId().equals("A01")
        && p.status() == Status.CAPTURED
    )
    .min(Comparator.comparing(Payment::occurredAt));
~~~

Kết quả là **E03**. Một cách khác:

~~~java
Optional<Payment> earliest = payments.stream()
    .filter(predicate)
    .sorted(Comparator.comparing(Payment::occurredAt))
    .findFirst();
~~~

Nhưng `sorted` là stateful, có thể cần thu thập/sắp xếp **toàn bộ phần tử ở upstream hữu hạn** trước khi cung cấp phần tử đầu. `min` thường hiệu quả hơn trong trường hợp chỉ tìm cực tiểu vì có thể duyệt tuyến tính với bộ nhớ nhỏ, dù nhìn chung **không short-circuit** khi muốn biết cực tiểu trên tập chưa có cận dưới đủ mạnh.

Với ties theo event time, nếu nghiệp vụ cần kết quả cố định, thêm tie-breaker:

~~~java
Comparator<Payment> order =
    Comparator.comparing(Payment::occurredAt)
        .thenComparing(Payment::eventId);

Optional<Payment> earliest = payments.stream()
    .filter(predicate)
    .min(order);
~~~

**Comparator phải đúng hợp đồng** (timezone, event time, tie-break, nulls, versions). Không tự coi source encounter order là thời gian thực.

### 6.4. findFirst trên parallel stream

~~~java
Optional<Payment> first = payments.parallelStream()
    .filter(predicate)
    .findFirst();
~~~

Với ordered `List` và một predicate stateless, kết quả phải vẫn là **E01** trong bài toán. Để bảo toàn “first”, implementation có thể phải phối hợp nhiều partition/chờ những phần tử đứng trước, khiến chi phí cao hơn `findAny`. Parallel không đồng nghĩa nhanh hơn.

## 7. `findAny`: khi sự tồn tại quan trọng hơn lựa chọn cụ thể

### 7.1. Hợp đồng là “một phần tử nào đó”

~~~java
Optional<Payment> some = payments.parallelStream()
    .filter(p ->
        p.tenantId().equals("T1")
        && p.accountId().equals("A01")
        && p.status() == Status.CAPTURED
    )
    .findAny();
~~~

Trong tập mẫu, kết quả **nếu present** phải là một trong **E01, E03, E05**. Không được assert `some.get().eventId().equals("E01")` hay dựa trên số lần chạy thấy E03 để tuyên bố nó là ID luôn được chọn.

`findAny` được định nghĩa không xác định cụ thể phần tử nào để JVM có thể tối ưu **parallel operations**. Ngay cả trên sequential stream, spec không yêu cầu chọn phần tử đầu tiên, dù một số implementation thường làm vậy.

### 7.2. findAny không phải random sampling

`findAny` không cam kết phân bố ngẫu nhiên, đồng đều, công bằng hay độc lập giữa nhiều lần gọi. Không dùng nó để:

- Chọn khách hàng “ngẫu nhiên đại diện” cho báo cáo.
- Phân chia công việc công bằng giữa các tenants.
- Chọn một payment để thanh toán/hoàn tiền khi không có business selection rule.
- Đảm bảo mỗi event cuối cùng được chọn một lần nếu gọi lặp.

Nếu bài toán thật sự là **sampling**, cần thuật toán lấy mẫu với định nghĩa xác suất, seed/reproducibility và kiểm tra thống kê phù hợp.

### 7.3. Khi nào findAny phù hợp?

- Chỉ cần **một ví dụ đủ điều kiện** để hiển thị debug an toàn.
- Cần xác nhận có một đối tượng cụ thể thỏa filter để xử lý **không phụ thuộc identity lựa chọn**.
- Lấy một thành phần để thăm dò mà **mọi phần tử phù hợp đều thay thế cho nhau theo contract**.
- Dữ liệu quá lớn và phép xử lý có thể giảm ràng buộc encounter order khi chạy parallel.

Nếu chỉ cần boolean tồn tại, thường **`anyMatch` rõ nghĩa hơn `filter(...).findAny().isPresent()`**, tránh mang payload không cần thiết.

### 7.4. Khi nào phải dùng findFirst hoặc comparator?

- Chọn **phần tử đầu trong List đã có ý nghĩa thứ tự**: `findFirst`.
- Chọn **sự kiện sớm nhất theo event time**: `min(comparator)` hoặc sort có kiểm soát.
- Chọn **ưu tiên cao nhất/record revision mới nhất**: `max/comparator` đúng business policy.
- Chọn **một payment để tạo external effect**: cần ID/ordering/quy tắc selection và idempotency; `findAny` tùy ý thường không đủ.

Không gắn nhãn “first” cho một `findAny` chỉ vì test chạy vài lần trả cùng ID.

## 8. Bảng quyết định chọn terminal operation

| Câu hỏi | Operation | Điều có thể chặn dừng sớm |
| --- | --- | --- |
| Có **ít nhất một** event phù hợp? | `anyMatch(P)` | Không tìm thấy P; nguồn rất lớn/vô hạn |
| **Mọi** event đều thỏa điều kiện? | `allMatch(P)` | Tất cả đúng; phải kiểm hết phạm vi hữu hạn |
| **Không có** event nào vi phạm? | `noneMatch(P)` | Không có phản ví dụ; phải kiểm hết phạm vi |
| Cho phần tử đầu theo encounter order | `filter(P).findFirst()` | Ordered parallel, stateful upstream |
| Cho **bất kỳ** phần tử phù hợp | `filter(P).findAny()` | Ít match, nguồn chậm, stateful upstream |
| Cho event có occurredAt nhỏ nhất | `filter(P).min(comparator)` | Thường phải xét hết input |
| Cho **tất cả** event phù hợp | `filter(P).toList()` | Không thể short-circuit mà vẫn lấy đủ |
| Cho **số lượng** chính xác | `filter(P).count()` | Cần xác định mọi đóng góp trong scope |
| Cho **tổng tiền** chính xác | `filter(P).mapToLong(...).sum()` | Cần xét toàn bộ contributions hợp lệ |

**Nguyên tắc kiểm tra:** nếu API trả về một boolean hoặc một Optional, rất có thể nó không cung cấp bằng chứng **đầy đủ toàn nguồn** mà một báo cáo cuối kỳ yêu cầu. Short-circuit là tối ưu hợp pháp khi câu hỏi nghiệp vụ **đã được trả lời đủ**, không phải lý do để bỏ phần nguồn còn lại.


## 9. Java 17: ví dụ hoàn chỉnh cho match, findFirst và findAny

### 9.1. Phạm vi ví dụ

Chương trình `ShortCircuitStreamExample.java` dưới đây:

1. Tạo một `List<Payment>` hữu hạn có **8 bản ghi**, **6 CAPTURED**, **2 FAILED**.
2. Dùng `anyMatch` phát hiện E04 là một CAPTURED có `amountVnd >= 300000`.
3. Dùng `allMatch` xác nhận mọi eventId có giá trị; `noneMatch` xác nhận không có amount âm.
4. Chứng minh `allMatch(status==CAPTURED)` trả `false` vì có FAILED.
5. Lọc T1/A01/CAPTURED rồi so `findFirst` tuần tự, `findFirst` parallel, `findAny` parallel và `min` theo `occurredAt`.
6. Kiểm tra `Optional.empty` khi account không xuất hiện.
7. Kiểm tra logic của ba phép match trên stream rỗng.
8. Tính đủ số CAPTURED, tổng VND và phân nhóm tenant để phân biệt **truy vấn dừng sớm** với **kết quả đối soát toàn nguồn**.
9. Kiểm tra kết quả có phép assert ở dạng `require(...)`, không dựa vào thứ tự của `findAny`.

Ví dụ **không thực hiện HTTP, DB, file I/O hoặc broker ACK**. Do vậy phần kết quả có tính xác định không giả vờ chứng minh độ bền/checkpoint của hệ DATA_PROCESSING thực.

### 9.2. Chương trình đầy đủ

~~~java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class ShortCircuitStreamExample {

    enum Status {
        CAPTURED, FAILED
    }

    record Payment(
        String eventId,
        String tenantId,
        String accountId,
        Status status,
        Instant occurredAt,
        long amountVnd
    ) {
        Payment {
            if (eventId == null || eventId.isBlank()
                    || tenantId == null || tenantId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || status == null || occurredAt == null
                    || amountVnd < 0L) {
                throw new IllegalArgumentException(
                    "Invalid payment"
                );
            }
        }

        boolean hasValidId() {
            return !eventId.isBlank();
        }
    }

    static List<Payment> sample() {
        return List.of(
            new Payment(
                "E01", "T1", "A01", Status.CAPTURED,
                Instant.parse("2026-11-29T10:00:20Z"),
                100_000L
            ),
            new Payment(
                "E02", "T1", "B01", Status.FAILED,
                Instant.parse("2026-11-29T10:00:01Z"),
                40_000L
            ),
            new Payment(
                "E03", "T1", "A01", Status.CAPTURED,
                Instant.parse("2026-11-29T10:00:05Z"),
                70_000L
            ),
            new Payment(
                "E04", "T2", "C01", Status.CAPTURED,
                Instant.parse("2026-11-29T10:00:50Z"),
                500_000L
            ),
            new Payment(
                "E05", "T1", "A01", Status.CAPTURED,
                Instant.parse("2026-11-29T10:00:40Z"),
                20_000L
            ),
            new Payment(
                "E06", "T1", "B01", Status.CAPTURED,
                Instant.parse("2026-11-29T10:01:05Z"),
                30_000L
            ),
            new Payment(
                "E07", "T1", "A01", Status.FAILED,
                Instant.parse("2026-11-29T10:01:10Z"),
                10_000L
            ),
            new Payment(
                "E08", "T2", "D01", Status.CAPTURED,
                Instant.parse("2026-11-29T10:01:11Z"),
                15_000L
            )
        );
    }

    static void require(
        boolean condition,
        String description
    ) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    public static void main(String[] args) {
        List<Payment> payments = sample();

        Predicate<Payment> eligibleT1A01 =
            payment -> payment.tenantId().equals("T1")
                && payment.accountId().equals("A01")
                && payment.status() == Status.CAPTURED;

        boolean anyLargeCaptured = payments.stream()
            .anyMatch(payment ->
                payment.status() == Status.CAPTURED
                    && payment.amountVnd() >= 300_000L
            );

        boolean allIdsValid = payments.stream()
            .allMatch(Payment::hasValidId);

        boolean noneNegative = payments.stream()
            .noneMatch(payment -> payment.amountVnd() < 0L);

        boolean allCaptured = payments.stream()
            .allMatch(payment ->
                payment.status() == Status.CAPTURED
            );

        Optional<Payment> firstEligible =
            payments.stream()
                .filter(eligibleT1A01)
                .findFirst();

        // List có encounter order. Dù parallel,
        // findFirst vẫn phải chọn phần tử đầu tiên.
        Optional<Payment> firstEligibleParallel =
            payments.parallelStream()
                .filter(eligibleT1A01)
                .findFirst();

        // findAny có thể chọn E01, E03 hoặc E05.
        Optional<Payment> anyEligibleParallel =
            payments.parallelStream()
                .filter(eligibleT1A01)
                .findAny();

        // Event time sớm nhất KHÔNG phải phần tử đầu
        // trong danh sách; E03 xảy ra trước E01.
        Comparator<Payment> eventTimeOrder =
            Comparator.comparing(Payment::occurredAt)
                .thenComparing(Payment::eventId);

        Optional<Payment> earliestByEventTime =
            payments.stream()
                .filter(eligibleT1A01)
                .min(eventTimeOrder);

        Optional<Payment> missing =
            payments.stream()
                .filter(payment ->
                    payment.tenantId().equals("T9")
                )
                .findFirst();

        Set<String> eligibleIds =
            Set.of("E01", "E03", "E05");

        boolean anyCandidateValid =
            anyEligibleParallel
                .map(payment ->
                    eligibleIds.contains(payment.eventId())
                )
                .orElse(false);

        // Ba phép match trên stream rỗng.
        List<Payment> empty = List.of();

        boolean emptyAny = empty.stream()
            .anyMatch(payment -> true);

        boolean emptyAll = empty.stream()
            .allMatch(payment -> false);

        boolean emptyNone = empty.stream()
            .noneMatch(payment -> true);

        boolean emptyFirstPresent = empty.stream()
            .findFirst()
            .isPresent();

        boolean emptyAnyPresent = empty.stream()
            .findAny()
            .isPresent();

        long capturedCount = payments.stream()
            .filter(payment ->
                payment.status() == Status.CAPTURED
            )
            .count();

        long failedCount = payments.stream()
            .filter(payment ->
                payment.status() == Status.FAILED
            )
            .count();

        long capturedTotal = payments.stream()
            .filter(payment ->
                payment.status() == Status.CAPTURED
            )
            .mapToLong(Payment::amountVnd)
            .reduce(0L, Math::addExact);

        Map<String, Long> byTenant = payments.stream()
            .filter(payment ->
                payment.status() == Status.CAPTURED
            )
            .collect(Collectors.groupingBy(
                Payment::tenantId,
                TreeMap::new,
                Collectors.reducing(
                    0L,
                    Payment::amountVnd,
                    Math::addExact
                )
            ));

        // Đối soát các nhánh bằng expected values.
        require(payments.size() == 8, "Source size");
        require(capturedCount == 6L && failedCount == 2L,
            "Status routing");
        require(capturedTotal == 735_000L,
            "CAPTURED total");
        require(byTenant.equals(
            Map.of("T1", 220_000L, "T2", 515_000L)
        ), "Tenant totals");

        require(anyLargeCaptured, "Large capture exists");
        require(allIdsValid, "Every ID valid");
        require(noneNegative, "No negative amount");
        require(!allCaptured, "FAILED events exist");

        require(firstEligible.map(Payment::eventId)
            .orElse("").equals("E01"),
            "Sequential findFirst");

        require(firstEligibleParallel.map(Payment::eventId)
            .orElse("").equals("E01"),
            "Ordered parallel findFirst");

        require(anyCandidateValid,
            "findAny result must belong to matches");

        require(earliestByEventTime.map(Payment::eventId)
            .orElse("").equals("E03"),
            "Earliest event time");

        require(missing.isEmpty(), "Missing account");
        require(!emptyAny && emptyAll && emptyNone,
            "Empty match semantics");
        require(!emptyFirstPresent && !emptyAnyPresent,
            "Empty find semantics");

        System.out.printf(
            "source=%d captured=%d failed=%d totalVnd=%d%n",
            payments.size(), capturedCount,
            failedCount, capturedTotal
        );
        System.out.printf(
            "anyLargeCaptured=%s allIdsValid=%s "
                + "noneNegative=%s allCaptured=%s%n",
            anyLargeCaptured, allIdsValid,
            noneNegative, allCaptured
        );
        System.out.printf(
            "firstEligible=%s parallelFirst=%s "
                + "earliestEventTime=%s%n",
            firstEligible.orElseThrow().eventId(),
            firstEligibleParallel.orElseThrow().eventId(),
            earliestByEventTime.orElseThrow().eventId()
        );
        System.out.printf(
            "findAnyWithinCandidates=%s missingPresent=%s%n",
            anyCandidateValid, missing.isPresent()
        );
        System.out.printf(
            "empty any=%s all=%s none=%s "
                + "firstPresent=%s anyPresent=%s%n",
            emptyAny, emptyAll, emptyNone,
            emptyFirstPresent, emptyAnyPresent
        );
        System.out.println("tenantTotals=" + byTenant);
        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

### 9.3. Cách sử dụng

Lưu vào `ShortCircuitStreamExample.java` và chạy bằng một môi trường Java 17:

~~~text
javac ShortCircuitStreamExample.java
java ShortCircuitStreamExample
~~~

Kết quả **dự kiến**:

~~~text
source=8 captured=6 failed=2 totalVnd=735000
anyLargeCaptured=true allIdsValid=true noneNegative=true allCaptured=false
firstEligible=E01 parallelFirst=E01 earliestEventTime=E03
findAnyWithinCandidates=true missingPresent=false
empty any=false all=true none=true firstPresent=false anyPresent=false
tenantTotals={T1=220000, T2=515000}
RECONCILIATION=PASS
~~~

Chương trình **không in ID do `findAny` chọn**, bởi ID cụ thể không nằm trong hợp đồng của operation. Test kiểm tra **membership trong tập eligible** thay vì cố định E01/E03/E05.

### 9.4. Vì sao tìm kiếm dừng sớm nhưng đối soát vẫn cần full traversal?

`anyLargeCaptured=true` vì E04 là CAPTURED 500000 VND. Sau khi thấy E04, yêu cầu “có khoản lớn không?” đã có lời giải.

Nhưng nếu dừng source tại E04 rồi tính tổng chỉ trên các events đã đi qua predicate, sẽ bỏ E05, E06, E08. `capturedTotal=735000` trong code là **một pipeline riêng** đọc đủ các CAPTURED. Không lấy tập phần tử đã duyệt bởi short-circuit query làm dữ liệu đầu vào của báo cáo cuối kỳ.

### 9.5. Vì sao findFirst trả E01 nhưng min trả E03?

`List.of(...)` giữ encounter order đúng thứ tự tạo. E01 là CAPTURED đầu tiên của T1/A01 trong `List`. E03 có `occurredAt` sớm nhất trong nhóm ấy.

`findFirst` giải quyết **first in encounter order**, không giải quyết **earliest timestamp**. `min(eventTimeOrder)` giải quyết yêu cầu thời gian, phải xét đủ candidates để không bỏ sự kiện còn sớm hơn.

### 9.6. Vì sao vẫn có parallel findFirst đúng?

Trên một `List` ordered, `parallelStream().filter(...).findFirst()` phải bảo toàn encounter order. Dù workers xử lý các phần khác nhau cùng lúc, phép terminal không được tùy tiện trả E05 trước E01 nếu E01 cũng thỏa predicate và xuất hiện trước.

Để làm điều đó, parallel implementation có thể cần phối hợp/cancel các tasks, khiến overhead cao; vì vậy **không mặc định findFirst trên parallel sẽ nhanh hơn**.

### 9.7. Giới hạn của ví dụ

- `List` ở đây đã có đủ bản ghi và không có duplicate delivery; production còn cần source cut, dedup và event-time contract.
- `Payment` dùng `record` với các thành phần immutable. Việc không có null trong `List` là một tiền đề.
- `reduce(0L, Math::addExact)` dùng để phát hiện overflow trong phép tổng VND khi cần; `Math.addExact` có thể ném exception nếu dữ liệu vượt miền `long`.
- `byTenant` là tổng theo tenant để đối soát, không thay cho báo cáo theo toàn bộ GroupKey có thể gồm account và minute.
- Code chỉ kiểm tra output logic, **không benchmark** tốc độ hay số predicate calls. Không suy từ `parallelStream` rằng đã có xử lý phân tán nhiều máy.
- Production muốn đối soát theo trạng thái CAPTURED phải xử lý đúng business revisions, refunds, units và source consistency; bài này cố ý dùng snapshot nguồn nhỏ.

## 10. Tính lười, vị trí của filter và tác động tới dừng sớm

### 10.1. Một phần tử đi qua pipeline như thế nào?

Với pipeline:

~~~java
boolean found = payments.stream()
    .filter(p -> p.status() == Status.CAPTURED)
    .map(Payment::amountVnd)
    .anyMatch(amount -> amount >= 300_000L);
~~~

Có thể hiểu gần đúng với một nguồn `List` tuần tự, không có stateful stage:

~~~text
E01 -> filter CAPTURED -> map 100000 -> anyMatch false
E02 -> filter FAILED   -> không map
E03 -> filter CAPTURED -> map 70000  -> anyMatch false
E04 -> filter CAPTURED -> map 500000 -> anyMatch true
=> đã đủ kết quả; phần tử còn lại không cần duyệt trong mô hình này
~~~

Đây là **diễn giải logic**, không phải bảo đảm thời gian thực hay số callback của mọi implementation. Với `parallel()`, có thể còn thêm evaluations sau khi một worker tìm thấy kết quả.

### 10.2. Đặt filter trước thao tác đắt tiền

Nếu chỉ tìm CAPTURED có amount lớn, nên lọc trạng thái trước một lookup/transform tốn tài nguyên khi phép biến đổi không cần cho FAILED:

~~~java
boolean found = payments.stream()
    .filter(p -> p.status() == Status.CAPTURED)
    .map(p -> expensivePureEnrichment(p))
    .anyMatch(enriched -> enriched.riskScore() >= 80);
~~~

Điều kiện:

- `expensivePureEnrichment` phải được xác định tốt, không gây external side effect bắt buộc cho mọi payment.
- Nếu dữ liệu tham chiếu thay đổi theo thời gian, cần pin reference snapshot/rule version nếu muốn kết quả retry tái lập.
- Nếu phép enrichment ném exception trên record trước khi gặp match, pipeline vẫn có thể fail; short-circuit không phải cơ chế bỏ qua error tùy tiện.
- Nếu enrichment cần chạy trên **mọi record** để ghi audit, không được đặt nó trong pipeline short-circuit rồi mặc định nó được thực hiện đủ.

### 10.3. `limit` là short-circuiting intermediate operation

`limit(n)` chỉ giới hạn số phần tử **được phát tiếp qua stage này**, theo encounter order nếu stream ordered.

~~~java
boolean largeInFirstThree = payments.stream()
    .limit(3)
    .anyMatch(p ->
        p.status() == Status.CAPTURED
        && p.amountVnd() >= 300_000L
    );
// false: E04 ở vị trí thứ tư.
~~~

Trong khi toàn nguồn `anyMatch` trả **true**, một `limit(3)` làm thay đổi **phạm vi câu hỏi** thành “trong ba phần tử đầu”. Đây là **thay đổi semantics**, không chỉ tăng tốc.

Nếu ghi:

~~~java
payments.stream()
    .filter(p -> p.status() == Status.CAPTURED)
    .limit(3)
    .findFirst();
~~~

`limit(3)` đếm **ba phần tử qua được filter**, không phải ba source records. Thứ tự intermediate operations quan trọng.

### 10.4. `skip` và `limit` trong parallel ordered stream

Trên ordered parallel streams, `skip(n)`/`limit(n)` phải duy trì ràng buộc thứ tự; đôi khi tốn chi phí phối hợp/buffering. Nếu thật sự không cần encounter order, một `unordered()` có thể cho phép tối ưu, nhưng chỉ khi business semantics cho phép chọn **bất kỳ** phần tử hoặc tập con.

Không gọi `unordered()` để làm nhanh hơn rồi vẫn quảng bá rằng đang lấy “ba bản ghi đầu tiên theo nguồn”.

### 10.5. `sorted` có thể làm mất lợi ích dừng sớm của downstream

~~~java
Optional<Payment> firstByTime = payments.stream()
    .sorted(Comparator.comparing(Payment::occurredAt))
    .findFirst();
~~~

Để biết phần tử nhỏ nhất theo sort order, `sorted` trên nguồn hữu hạn có thể cần xử lý/buffer toàn bộ input trước khi phát phần tử đầu. Do đó downstream `findFirst` **không nhất thiết làm upstream dừng sớm**.

Nếu chỉ cần nhỏ nhất, thường chọn `min(comparator)` thay vì `sorted(...).findFirst()`, vì `min` thường tuyến tính và không cần lưu toàn bộ các phần tử. Nhưng `min` cũng phải có bằng chứng rằng **không còn phần tử sớm hơn** — thường phải đọc toàn bộ phạm vi.

### 10.6. `distinct` là stateful và phụ thuộc equality

`distinct()` phải xác định phần tử đã gặp hay chưa theo `equals`/`hashCode`. Nó có thể giữ state đã thấy, phát sinh chi phí bộ nhớ tỷ lệ cardinality của stream. Ở parallel ordered stream, giữ encounter order cho distinct có thể tốn hơn.

Nếu pipeline dùng:

~~~java
payments.stream()
    .distinct()
    .findAny();
~~~

không có nghĩa đã dedup theo `eventId`, vì `Payment` record bằng nhau theo **mọi components**. Hai deliveries có cùng eventId nhưng payload khác vẫn có thể là hai record `Payment` khác nhau.

Đối với thanh toán, cần một **eventId/business revision ledger** hoặc canonicalization đúng contract; không dùng `distinct()` mặc định như lời hứa “không giao dịch trùng” nếu equality không phản ánh identity nghiệp vụ.

### 10.7. `flatMap` và dữ liệu nổ nhiều đầu ra

Một payment có thể được mở thành nhiều dòng chi tiết:

~~~java
boolean hasHighRiskItem = payments.stream()
    .flatMap(payment -> expandItems(payment).stream())
    .anyMatch(item -> item.isHighRisk());
~~~

Khi một item thỏa, pipeline có thể dừng trước khi mở rộng/xử lý mọi payment còn lại. Nhưng nếu `expandItems` ghi HTTP API hoặc mutation bền vững, short-circuit có thể khiến một phần external effects chưa được thực hiện. Các operations của stream nên **non-interfering**, và side effects cần tách thành giai đoạn nghiệp vụ có commit/recovery riêng.

## 11. Nguồn vô hạn, nguồn lớn và điều kiện kết thúc

### 11.1. Short-circuit hữu ích với nguồn không giới hạn

Một Stream vô hạn trong Java có thể được tạo bằng `Stream.iterate`:

~~~java
boolean found = Stream.iterate(0, n -> n + 1)
    .anyMatch(n -> n == 42);
// Có thể kết thúc khi tìm thấy 42.
~~~

Ví dụ này chỉ diễn đạt Stream lười trong JVM; không có broker hay độ bền. Để dùng snippet riêng, cần import `java.util.stream.Stream`.

Ngược lại:

~~~java
Stream.iterate(0, n -> n + 1)
    .allMatch(n -> n >= 0);
~~~

Nếu mọi số được tạo đều thỏa, `allMatch` **không có phản ví dụ để dừng** trên nguồn vô hạn (bỏ qua nguy cơ `int` tràn về âm). Ví dụ toán học đúng hơn khi dùng `long` không bị tràn trong mô hình khái niệm hoặc một nguồn phát số nguyên không âm vô hạn; trong Java với `int`, sau khi tràn có thể gặp số âm, nên đừng kết luận chính đoạn code trên sẽ chạy mãi.

Một ví dụ Java có thể không gặp phản ví dụ do predicate luôn true:

~~~java
Stream.generate(() -> "ok")
    .allMatch(s -> true);
// Không có điểm dừng theo nội dung predicate.
~~~

### 11.2. Không phải mọi short-circuit operation đều bảo đảm kết thúc

- `anyMatch(P)` trên stream vô hạn **không có match** có thể không kết thúc.
- `noneMatch(P)` trên stream vô hạn **không có phần tử thỏa P** có thể không kết thúc.
- `allMatch(P)` trên stream vô hạn **không có phần tử vi phạm P** có thể không kết thúc.
- `filter(P).findFirst()` có thể không kết thúc nếu không phần tử nào qua filter.
- `sorted(...).findFirst()` trên nguồn thực sự vô hạn thường không thể tạo thứ tự toàn cục để trả phần tử đầu.

Các phép này **có khả năng dừng sớm**, không phải “có timeout tự động”.

### 11.3. Bảo vệ nguồn lớn bằng phạm vi và ngân sách

Với pipeline DATA_PROCESSING, đặt giới hạn dựa trên **nghiệp vụ**:

- Source snapshot hoặc offset range cố định cho batch.
- Window/key và watermark/allowed lateness cho streaming engine.
- Deadline/cancellation, queue bounds và backpressure để tránh treo.
- Nếu chỉ hỏi “có xuất hiện event bất thường trong 5 phút?” phải định nghĩa **5 phút event time hay processing time**, và tập nguồn nào được quan sát.
- Nếu query có thể kéo dài vô hạn, cần cách dừng, checkpoint hoặc kết quả `UNKNOWN/PENDING` theo SLA — không biến “chưa thấy match” thành “không bao giờ có match”.

Một `false` từ `anyMatch` trên **một List hữu hạn đã duyệt đủ** không đồng nghĩa “sẽ không bao giờ có event đó” trong một event stream liên tục.

## 12. Parallel Stream: dừng sớm có thể tiết kiệm hoặc làm tăng chi phí

### 12.1. Khác biệt cơ chế

Trên một stream tuần tự có các stateless stages, terminal operation có thể dừng gần thời điểm gặp match. Trên parallel stream:

- Nhiều tasks có thể xử lý nhiều phần của nguồn **đồng thời**.
- Khi một task tìm được match, tasks khác có thể đã được khởi chạy hoặc đang chạy.
- Cancellation thường **cộng tác**, không làm dừng tức thì mọi callback đang chạy.
- `findFirst` trên ordered source phải bảo toàn thứ tự; `findAny` không chịu ràng buộc ấy.
- Overhead chia task, kết hợp kết quả và contention có thể vượt lợi ích trên nguồn nhỏ.

Do vậy không được khẳng định `parallel().anyMatch` sẽ gọi ít predicates hơn hay nhanh hơn trong mọi trường hợp.

### 12.2. `findAny` có thể được lợi khi bỏ ràng buộc thứ tự

Một ứng dụng chỉ cần **một khoản CAPTURED đủ điều kiện** trên một tập lớn có thể dùng:

~~~java
Optional<Payment> some = payments.parallelStream()
    .filter(eligibleT1A01)
    .findAny();
~~~

Nếu dùng `findFirst`, phải bảo đảm không có phần tử đủ điều kiện **xuất hiện trước** kết quả đã tìm được trong encounter order. Điều này có thể làm tăng thời gian chờ.

Tuy nhiên kết quả phụ thuộc dữ liệu: nếu phần tử đầu của List đã thỏa và predicate rẻ, một stream tuần tự có thể nhanh hơn do tránh chi phí lập task.

### 12.3. Khi nào `unordered()` an toàn?

Nếu câu hỏi chỉ là `anyMatch(P)`, encounter order không ảnh hưởng đáp án logic khi `P` thuần và tập nguồn cố định. Có thể xem xét `unordered()` trên một số pipeline để giảm ràng buộc.

Nhưng nếu sau đó dùng `limit`, `skip`, `findFirst` hoặc công bố output theo thứ tự nguồn, `unordered()` có thể làm thay đổi kết quả hoặc lựa chọn cụ thể. Phải chứng minh operation không phụ thuộc thứ tự từ **hợp đồng nghiệp vụ**, không từ một lần benchmark.

### 12.4. Không dùng side effect trong predicate để đo “đã xử lý đủ”

Phản ví dụ:

~~~java
List<String> audited = new ArrayList<>();

boolean found = payments.parallelStream()
    .anyMatch(payment -> {
        audited.add(payment.eventId()); // sai: không thread-safe
        return payment.amountVnd() >= 300_000L;
    });
~~~

Đoạn này vừa có **shared mutable state không an toàn** vừa hiểu sai short-circuit: predicate không được bảo đảm chạy trên mọi payment. Đổi sang `ConcurrentLinkedQueue` có thể tránh race trên collection nhưng vẫn **không bảo đảm audit đủ nguồn**.

Để audit toàn bộ input, cần một pipeline chuyên trách, trạng thái bền vững và source progress; không nhét logic side effect bắt buộc vào một terminal operation có thể dừng sớm.

### 12.5. Không kiểm tra số callback cố định

Trong minh họa tuần tự `List.stream().anyMatch`, ta có thể quan sát số lần predicate được gọi trước match. Nhưng để viết unit test đúng bản chất, nên assert **kết quả và identity contract**, không assert “predicate chắc chắn chỉ chạy đúng 4 lần” khi đổi sang parallel, thêm `sorted` hoặc một số tối ưu stream.

Nếu muốn benchmark, hãy đo **throughput/latency/CPU/allocated bytes** bằng phương pháp lặp có warmup và dữ liệu đại diện; không trộn tác dụng phụ thống kê với output nghiệp vụ.


## 13. Optional, null và xử lý lỗi đúng cách

### 13.1. Optional là một phần của API contract

`findFirst()` và `findAny()` trả `Optional<T>`. Không viết:

~~~java
Payment payment = payments.stream()
    .filter(predicate)
    .findFirst()
    .get(); // Có thể NoSuchElementException.
~~~

Thay vào đó, chọn một trong các chiến lược rõ:

~~~java
Optional<Payment> candidate = payments.stream()
    .filter(predicate)
    .findFirst();

if (candidate.isPresent()) {
    Payment payment = candidate.orElseThrow();
    // Xử lý candidate theo contract.
} else {
    // Không có phần tử trong phạm vi đã duyệt.
}
~~~

Hoặc khi “không thấy” là một lỗi nghiệp vụ:

~~~java
Payment required = payments.stream()
    .filter(predicate)
    .findFirst()
    .orElseThrow(() ->
        new IllegalStateException(
            "No eligible payment in source snapshot"
        )
    );
~~~

Hoặc nếu có giá trị mặc định hợp lệ:

~~~java
Payment chosen = candidate.orElseGet(
    () -> createApprovedFallback()
);
~~~

`orElseGet` gọi supplier chỉ khi Optional rỗng; `orElse(value)` đánh giá biểu thức `value` trước khi gọi method. Nếu tạo fallback rất tốn kém hoặc có side effect, nên hiểu khác biệt này.

### 13.2. Optional.empty không luôn có nghĩa nguồn dữ liệu kinh doanh không có sự kiện

`Optional.empty()` chỉ nói **không có phần tử được trả về từ pipeline đã định nghĩa**. Nguyên nhân có thể gồm:

- Nguồn/collection ban đầu trống.
- `filter` loại tất cả elements.
- `limit`/`skip` hoặc source cut khiến phần tử cần tìm nằm ngoài phạm vi.
- Bản ghi tồn tại ở partition khác chưa được load vào JVM.
- Dữ liệu tới muộn sau mốc đã chốt (streaming), hoặc state chưa restore.

Đừng chuyển `Optional.empty()` thành “không có khoản thanh toán nào trên hệ thống” nếu mình chỉ duyệt một trang kết quả, một source partition hoặc một micro-batch.

### 13.3. Không đưa null elements vào pipeline tìm kiếm

~~~java
List<String> names = new ArrayList<>();
names.add(null);

// Không nên coi null là một phần tử hợp lệ để findFirst.
Optional<String> first = names.stream().findFirst();
~~~

`findFirst`/`findAny` có thể ném `NullPointerException` nếu phần tử được chọn là `null`. Nếu nguồn cho phép missing values, hãy xác định chính sách:

- Validate/reject null record.
- Lọc `Objects::nonNull` khi hợp đồng cho phép bỏ nó.
- Chuyển thành một value object có trạng thái `MISSING`/`INVALID`.
- Quarantine với source offset và reason.

Dùng `Optional.empty()` để thể hiện “không có match” **không có nghĩa** nó là cách an toàn để biểu diễn một record null trong tập dữ liệu.

### 13.4. Predicate ném exception không được hiểu là “không match”

~~~java
boolean exists = payments.stream()
    .anyMatch(p -> callRemoteValidation(p));
~~~

Nếu `callRemoteValidation` ném exception ở một phần tử đã được xử lý, terminal operation có thể **thất bại**, không trả `false`. Những phần tử chưa được kiểm vì short-circuit hoặc lỗi vẫn chưa có kết quả xác thực.

Không catch mọi exception rồi trả false để báo “không có payment hợp lệ”, vì sẽ lẫn **không tìm thấy** với **dependency không sẵn sàng**. Hãy phân biệt kết quả:

- `FOUND`: có một match hợp lệ.
- `NOT_FOUND_IN_COMPLETED_SCOPE`: đã duyệt đủ phạm vi và không có match.
- `ERROR/UNKNOWN`: truy vấn không hoàn tất do lỗi, timeout hoặc nguồn không đủ.

Với yêu cầu có side effect hoặc kiểm chứng toàn tập, có thể cần cơ chế xử lý lỗi riêng, DLQ/quarantine và reconciliation.

### 13.5. Kiểm chứng allMatch không thay thế toàn bộ validation report

Một pipeline validate nguồn có thể có nhiều loại lỗi: thiếu tenant, sai currency, timestamp parse lỗi, trùng ID và out-of-range amount. `allMatch(Payment::isValid)` chỉ là boolean. Để tạo error report đầy đủ, phải duyệt nguồn theo cơ chế tổng hợp lỗi hoặc routing rõ ràng, với resource bounds và source progress; không dựa vào việc `allMatch` chắc chắn đã chạy mọi callback sau khi nó phát hiện một record sai.

Trong chương trình chính, constructor đã từ chối một số dữ liệu không hợp lệ, nên `allIdsValid` được dự kiến là true. Đây là **một minh họa semantics của allMatch**, không phải một quy trình validation hoàn chỉnh cho CSV/JSON/broker payload trong production.

## 14. Tích hợp với batch, streaming và xử lý phân tán

### 14.1. Batch: dùng match như bước kiểm tra điều kiện, không nhầm với kết quả job

Ví dụ batch đã pin `sourceSnapshot=S42`. Có thể kiểm tra:

~~~java
boolean hasUnsupportedCurrency = payments.stream()
    .anyMatch(p -> !p.currency().equals("VND"));
~~~

Nếu `true`, một job có thể dừng trước giai đoạn aggregate vì contract không cho phép đa currency. Nhưng nếu cần xuất **từng record vi phạm**, một `anyMatch` không thu thập được danh sách ấy. Pipeline phải có bước validate/quarantine toàn bộ records hoặc cách báo lỗi đúng SLA.

Với đầu vào cực lớn, dùng stream đọc file/chunks tuần tự thay vì materialize `List`. Dù short-circuit có thể giúp bớt xử lý một số bước downstream, **phải đóng file/stream tài nguyên đúng cách**.

### 14.2. Short-circuit không thay ACK/commit source

Giả sử consumer nhận offsets 0..99 và tìm thấy một payment đáng ngờ ở offset 10 bằng `anyMatch`. Điều này **không chứng minh offsets 11..99 đã được xử lý hoặc ghi bền vững**.

Không commit source position tới 99 chỉ vì một Boolean search trả true. Nếu source progress yêu cầu toàn bộ khoảng phải được xử lý/định tuyến:

- Xử lý đủ các records thuộc commit unit.
- Bảo vệ dedup/event identity.
- Ghi durable sink hoặc error route theo hợp đồng.
- Sau đó checkpoint/ACK đúng mốc liên tục của partition.

Nếu yêu cầu nghiệp vụ chỉ là “dừng job ngay khi phát hiện lỗi nghiêm trọng”, kết quả có thể là **FAILED/QUARANTINED JOB**, không phải “đã xử lý xong 100 bản ghi”.

### 14.3. Streaming: query hữu hạn và stream sự kiện liên tục

Trong hệ sự kiện, một worker có thể buffer 1000 events rồi chạy:

~~~java
boolean dangerInCurrentBatch = batch.stream()
    .anyMatch(p -> p.amountVnd() >= threshold);
~~~

`false` ở đây chỉ đúng cho **current batch**. Nó không nói:

- Các micro-batches sau sẽ không có event lớn.
- Các source partitions khác đã được kiểm tra.
- Không có event cũ đang nằm trong delayed retry queue.
- Window theo event time đã hoàn chỉnh.

Nếu yêu cầu **theo cửa sổ 10 phút**, cần định nghĩa time semantics, watermark/allowed lateness và tiến trình của mọi input partitions. `Stream API anyMatch` không tự duy trì window state hay thực hiện distributed termination.

### 14.4. allMatch trong streaming liên tục có thể không bao giờ kết thúc

Một câu hỏi “mọi event tương lai đều hợp lệ?” trên nguồn không giới hạn **không có mốc kết thúc tự nhiên**. Nếu gặp một event sai, có thể kết luận **false** ngay; nhưng nếu chưa thấy sai thì không thể cam kết **true vĩnh viễn**.

Hãy thay bằng một hợp đồng hữu hạn:

- “Mọi events trong snapshot S42 đều hợp lệ.”
- “Không có FAILED trong các offsets [100,1000) của partition 2.”
- “Mọi records thuộc cửa sổ event-time W đã được tiếp nhận theo policy và đã validate.”
- “Cho tới checkpoint C42, không phát hiện lỗi trong phạm vi đã nhận.”

Trong dashboard liên tục, một trạng thái **PENDING/PROVISIONAL** có thể trung thực hơn kết luận “không có lỗi” khi watermark/source cut chưa chốt.

### 14.5. Phân tán: kết quả cục bộ và kết quả toàn hệ

Với 3 source partitions:

~~~text
P0: không có CAPTURED >= 300000
P1: có E04 = 500000
P2: không có CAPTURED >= 300000
~~~

Để trả lời câu hỏi toàn hệ:

\[
\operatorname{anyGlobal}=\operatorname{OR}
(\operatorname{any}(P0),\operatorname{any}(P1),\operatorname{any}(P2)).
\]

Nếu một partition trả true, có thể kết luận **global true** khi tập partitions và semantics đúng. Nhưng để trả **global false**, phải có bằng chứng **mọi partition thuộc source cut** đã được xét đầy đủ và đều false.

Tương tự:

\[
\operatorname{allGlobal}=\operatorname{AND}
(\operatorname{all}(P0),\operatorname{all}(P1),\operatorname{all}(P2)).
\]

Một partition false đủ để biết global allMatch=false; global true cần kết quả đủ tất cả partitions. Để biết phần tử **đầu tiên trên toàn hệ**, cần **thứ tự toàn cục** hoặc priority comparator; `findFirst` cục bộ của một worker không tự là global first.

### 14.6. Chọn findAny trong phân tán cần hiểu “bất kỳ” thực sự

Mỗi worker có thể tìm một candidate, coordinator chọn một. Nếu contract chỉ cần **một ví dụ bất kỳ** và candidates thay thế nhau về nghĩa, điều này có thể hợp lệ. Nhưng nếu nghiệp vụ cần:

- Event sớm nhất theo event time.
- Event có revision mới nhất.
- Payment ưu tiên theo amount/risk.
- Phần tử được chọn công bằng giữa tenants.

thì cần **comparator/selection protocol** và điều kiện completeness hoặc thứ tự. Một `findAny` trên từng worker rồi “lấy cái về sớm nhất” chỉ chọn **kết quả phản hồi sớm nhất**, không phải kết quả nghiệp vụ đầu tiên.

### 14.7. Tính đúng của side effects và retry không đến từ short-circuit

Nếu predicate gọi database để **ghi nhận thanh toán**, việc dừng sớm có thể làm các payment còn lại không được ghi. Nếu worker crash rồi replay, những calls đã gửi có thể tạo effect trùng trừ khi sink idempotent.

Cần phân biệt:

- **Pure query:** match/find trả Boolean/Optional; không tạo business effect bắt buộc.
- **Business processor:** xử lý/ghi mọi records thuộc commit scope, có checkpoint, idempotency và error routing.
- **Report publisher:** đối soát count/sum, source cut và output revision trước công bố.

Dùng một pipeline short-circuit làm cả ba vai trò dễ tạo **lỗi mất hoặc nhân bản kết quả**. Hãy tách giai đoạn theo hợp đồng.

## 15. Hiệu năng, tài nguyên và observability

### 15.1. Không có công thức “findAny luôn nhanh hơn”

Thời gian thực thi còn phụ thuộc:

- **Vị trí và mật độ match** trong dữ liệu.
- Chi phí một lần `filter/map/predicate`.
- Encounter order và cách nguồn được phân hoạch.
- `sequential` hay `parallel`, độ lớn input và số CPUs.
- Stateful stages như `sorted`/`distinct`, chi phí materialization và bộ nhớ.
- Nguồn đọc file/network, độ trễ I/O và khả năng cancellation.
- Mức độ skew/hot partitions và GC.

Nếu List chỉ có 8 records như ví dụ, parallel overhead có thể lớn hơn thời gian duyệt tuần tự. Nếu match nằm ở cuối một tập lớn, `anyMatch` có thể phải kiểm gần hết; nếu không có match, một nguồn hữu hạn phải đủ phạm vi mới kết luận false.

### 15.2. Các chỉ số nên đo

| Chỉ số | Câu hỏi trả lời |
| --- | --- |
| `queryType` (any/all/none/first/any) | Đang chạy truy vấn gì? |
| `sourceCut/partitionRange` | Query đánh giá trên phạm vi nào? |
| `result/stopReason` | FOUND, COMPLETED_NO_MATCH, ERROR, TIMEOUT? |
| `endToEndLatencyMs` | Thời gian trả kết quả bao lâu? |
| `predicateCpuTime`/allocations | Chi phí hàm kiểm tra bao nhiêu? |
| `recordsReadFromSource` | Có phải nguồn I/O là bottleneck? |
| `bytesReadFromSource` | Có giảm I/O thật hay chỉ giảm downstream CPU? |
| `parallelTasks/workerUtilization` | Parallelism có ích không? |
| `heapPeak/GC` | sorted/distinct/materialization có tốn state không? |
| `queryCancellationCount` | Có kết thúc sớm và đóng tài nguyên không? |
| `lateEvents/sourceLag` | Kết quả streaming đã đủ phạm vi chưa? |
| `reconciliationMismatch` | Query bị dùng sai để xuất KPI? |

**Không** dựa trên một AtomicInteger increment trong predicate làm “số input đã xử lý đủ” của pipeline. Callback counts có thể bị ảnh hưởng bởi short-circuit, parallelism và tối ưu. Nếu cần metrics nguồn đáng tin, lấy từ **source reader/checkpoint/manifest** đã xác định semantics, không từ side effect của stage có thể bị lược bỏ.

### 15.3. File I/O: dừng sớm không tự đóng resource

Ví dụ đọc file lines để tìm một marker:

~~~java
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {

    boolean found = lines.anyMatch(
        line -> line.contains("ERROR")
    );

    // Đường đọc còn lại có thể chưa được duyệt,
    // nhưng try-with-resources vẫn đóng stream.
}
~~~

Snippet cần imports `java.nio.file.Files`, `java.nio.file.Path`, `java.nio.charset.StandardCharsets` và `java.util.stream.Stream` cùng xử lý `IOException`, tùy ngữ cảnh.

Streams từ I/O có thể cần đóng. `anyMatch` dừng traversal không tự bảo đảm file/socket đã đóng ngay nếu không có quản lý resource. Tương tự, cancellation trên parallel I/O cần chính sách riêng; một blocking call đang chạy có thể chưa dừng ngay khi một worker khác đã tìm được match.

### 15.4. Benchmark có ý nghĩa

Một bài benchmark nên:

1. Tạo dataset có **tỷ lệ match** và phân bố vị trí match được kiểm soát.
2. Đo một `List` nhỏ, một List lớn và một nguồn I/O thực tế riêng biệt.
3. So `anyMatch`, `filter(...).findAny()`, `findFirst`, `min` khi **cùng câu hỏi nghiệp vụ**; không so các thuật toán trả kết quả khác nghĩa như thể thay thế nhau.
4. Lặp, warmup JVM, kiểm tra GC/allocations và nguồn dữ liệu không thay đổi giữa runs.
5. Chạy cả sequential và parallel với cấu hình CPU/thread pool thích hợp.
6. Xác nhận kết quả trước khi công bố số liệu hiệu năng; tránh optimizer loại computation trong benchmark thiếu sử dụng kết quả.
7. Dùng profiler/JMH hoặc harness tin cậy khi cần so sánh độ trễ nhỏ; không dùng vài lần `System.nanoTime()` trong một JVM lạnh rồi tuyên bố phương án nhanh nhất.

**Mục tiêu là giảm thời gian cho một câu hỏi được xác định chính xác**, không phải số milliseconds tốt nhất cho một câu hỏi khác.

## 16. Bất biến và ma trận kiểm thử

### 16.1. Các bất biến nền tảng

**Bất biến 1 — Semantics của match trên empty source.**

\[
anyMatch(\varnothing,P)=false,\quad
allMatch(\varnothing,P)=true,\quad
noneMatch(\varnothing,P)=true.
\]

**Bất biến 2 — Dừng đúng khi có bằng chứng.** `anyMatch` có một true witness, `allMatch` có một false counterexample, `noneMatch` có một true counterexample thì kết quả logic đã xác định.

**Bất biến 3 — Không suy số predicate calls.** Kết quả đúng không phụ thuộc callback được chạy đúng N lần khi dùng parallel hoặc có stateful stages.

**Bất biến 4 — Encounter order.** Trên ordered `List` trong ví dụ, `findFirst` trả E01 cả khi stream là sequential hoặc parallel.

**Bất biến 5 — Business time.** `min(occurredAt,eventId)` chọn E03, không nhầm thành E01 chỉ vì E01 xuất hiện trước trong List.

**Bất biến 6 — findAny membership.** Trên bộ lọc T1/A01/CAPTURED, kết quả nếu có phải thuộc `{E01,E03,E05}`; không ép ID cố định.

**Bất biến 7 — Optional an toàn.** Khi không có match, `findFirst` và `findAny` trả empty; không gọi `get()` mà thiếu kiểm tra.

**Bất biến 8 — Stream single-use.** Sau một terminal operation, tạo stream mới cho truy vấn tiếp theo, không reuse cùng Stream object.

**Bất biến 9 — Dữ liệu nguồn ví dụ.** 8 events = 6 CAPTURED + 2 FAILED; tổng CAPTURED 735000 VND.

**Bất biến 10 — Tách search và aggregate.** Một Boolean/Optional từ short-circuit không thay thế count/sum hay chứng cứ source completeness.

**Bất biến 11 — No business side effects.** Predicate/filter/map phục vụ short-circuit không phải nơi thực hiện writes bắt buộc hoặc ACK source.

**Bất biến 12 — Version/time correctness.** Query trên source cut/partition, event time và rule version rõ ràng khi kết quả dùng trong batch/streaming.

**Bất biến 13 — Parallel correctness.** Với predicate thuần và nguồn bất biến, parallel/sequential cho cùng Boolean kết quả; `findAny` có thể khác identity nhưng phải thuộc tập phù hợp.

**Bất biến 14 — Resource cleanup.** Stream nguồn file/IO được đóng kể cả khi traversal dừng sớm.

### 16.2. Ma trận kiểm thử

| Tình huống | Kết quả kỳ vọng | Lỗi cần phát hiện |
| --- | --- | --- |
| Empty + `anyMatch(true)` | false | Nhầm có phần tử |
| Empty + `allMatch(false)` | true | Không hiểu vacuous truth |
| Empty + `noneMatch(true)` | true | Nhầm false |
| Empty + `findFirst`/`findAny` | `Optional.empty` | Gọi `get` mù |
| Tập có E04=500000 CAPTURED | anyLarge=true | Filter/status sai |
| Tập có E02/E07 FAILED | allCaptured=false | Bỏ điều kiện status |
| Tập mọi ID hợp lệ | allIdsValid=true | Kiểm sai ID |
| Tập không có amount âm | noneNegative=true | Lỗi predicate |
| T1/A01/CAPTURED ordered List | findFirst=E01 | Nhầm với earliest event time |
| Cùng filter trên parallel ordered List | findFirst=E01 | Bỏ yêu cầu thứ tự |
| Cùng filter + `findAny` | ID thuộc E01/E03/E05 | Assert ID cố định |
| T1/A01 theo `min(occurredAt)` | E03 | Nhầm encounter order |
| T9 không tồn tại | Optional.empty | Lỗi handling không match |
| `limit(3).anyMatch(amount>=300000)` | false | Quên limit đổi scope |
| Full source `anyMatch(amount>=300000)` | true | Lấy prefix làm toàn bộ |
| `HashSet.stream().findFirst()` | Không hứa đầu tiên theo insertion | Dựa thứ tự không có |
| `sorted(...).findFirst()` | Phần tử nhỏ nhất theo comparator | Giả upstream đọc ít |
| `parallel().findAny()` chạy nhiều lần | Mỗi ID thuộc tập match | Test nondeterminism sai |
| `allMatch` dùng side-effect audit | Có thể audit thiếu khi false sớm | Thiếu hồ sơ |
| `Stream.of(null).findFirst()` | Có thể NPE | Nhầm null với empty |
| Predicate ném exception | Query lỗi, không tự false | Nuốt lỗi dữ liệu |
| Source vô hạn không có match | Query có thể không kết thúc | Thiếu deadline |
| Nguồn nhiều partitions | Global false cần đủ partitions | Kết luận từ worker cục bộ |
| Source file với `anyMatch` | try-with-resources đóng stream | Rò rỉ resource |
| Retry giao lại event | Query không tự dedup | Double output effect |
| Report ngày cần SUM toàn nguồn | 735000 VND trong tập mẫu | Dừng aggregate sau match |

### 16.3. Kiểm thử với data mutations và thay encounter order

Để phân biệt `findFirst` và `findAny` một cách thực tế:

1. Tạo `List.of(E01,E03,E05)` theo thứ tự đó; `findFirst` phải chọn E01.
2. Đổi thứ tự thành `List.of(E03,E01,E05)`; `findFirst` phải chọn E03.
3. Giữ `occurredAt` bất biến; `min(occurredAt)` vẫn chọn E03 ở cả hai nguồn.
4. Gọi `parallelStream().findAny()` nhiều lần, kiểm tra **membership** chứ không yêu cầu kết quả thay đổi hay giống nhau.
5. Thử tập rỗng, một phần tử, tất cả đúng, tất cả sai và case match nằm cuối.
6. Thêm `limit`/`skip` và test lại **câu hỏi đã đổi phạm vi**.
7. Đưa một bước `sorted` vào trước findFirst; đo/quan sát chi phí sau khi correctness đã được xác nhận.
8. Tạo nguồn lỗi để bảo đảm exception được phân loại `ERROR` thay vì bị coi là `NOT_FOUND`.

Không dùng kết quả ngẫu nhiên của một lần chạy `findAny` để làm oracle. Một implementation có thể luôn trả E01 trong một môi trường mà vẫn hoàn toàn đúng đặc tả.

### 16.4. Kiểm thử đầy đủ nghiệp vụ khi short-circuit xuất hiện trong pipeline

Giả sử check `anyMatch(highRisk)` trả true rồi hệ từ chối công bố report. Cần xác minh:

- Job được đánh dấu **FAILED/QUARANTINED** hoặc trạng thái phù hợp, không phải **COMPLETED**.
- Source positions/partitions chưa được xử lý không bị ACK như đã ghi.
- Khi sửa lỗi và retry, dữ liệu không bị mất do một Boolean đã trả true.
- Nếu event được replay, sink không tạo effect trùng (idempotency/revision).
- Báo cáo count/sum sau xử lý đầy đủ được đối soát theo tenant/account/window, không chỉ query tồn tại.
- Nếu chỉ cần thông báo bất thường, message/alert cũng có identity và chính sách tránh gửi trùng khi retry.

Một truy vấn ngắn có thể giúp dừng job **đúng theo hợp đồng**, nhưng phải giữ trạng thái nguồn/output chính xác để tiếp tục hoặc điều tra.

## 17. Bài tập vận dụng có đáp án

**Bài 1 — Chọn operation.** Chỉ cần hỏi “có giao dịch CAPTURED trên 300.000 VND không?”. Nên dùng `count` hay `anyMatch`?

**Đáp án:** `anyMatch(p -> p.status()==CAPTURED && p.amountVnd()>300000)` diễn đạt đúng câu hỏi tồn tại. `count` cần khi muốn biết **bao nhiêu**.

**Bài 2 — allMatch trên empty.** `Stream.<Payment>empty().allMatch(p -> false)` trả gì?

**Đáp án:** `true`; không có phần tử nào vi phạm điều kiện phổ quát. Nếu yêu cầu “ít nhất một record và tất cả đều hợp lệ”, phải kiểm nguồn không rỗng.

**Bài 3 — noneMatch trên empty.** `noneMatch(p -> true)` trả gì?

**Đáp án:** `true`; không tồn tại phần tử thỏa predicate.

**Bài 4 — anyMatch trên empty.** `anyMatch(p -> true)` trả gì?

**Đáp án:** `false` vì không có phần tử.

**Bài 5 — allCaptured.** Với 8 sự kiện mẫu có E02 và E07 FAILED, `allMatch(status==CAPTURED)` trả gì?

**Đáp án:** `false`.

**Bài 6 — noneNegative.** Với mọi amountVnd trong mẫu đều không âm, `noneMatch(amountVnd<0)` trả gì?

**Đáp án:** `true`.

**Bài 7 — findFirst.** Vì sao `filter(T1/A01/CAPTURED).findFirst()` chọn E01?

**Đáp án:** E01 là phần tử phù hợp đầu tiên **theo encounter order của List**.

**Bài 8 — Earliest.** E03 xảy ra lúc 10:00:05, E01 lúc 10:00:20. Muốn thời điểm sớm nhất nên làm gì?

**Đáp án:** `filter(...).min(Comparator.comparing(Payment::occurredAt))`; kết quả E03. Có thể thêm eventId làm tie-breaker.

**Bài 9 — Parallel findFirst.** Cùng ordered List nhưng dùng `parallelStream().findFirst()` có được tùy ý trả E05 không?

**Đáp án:** Không khi E01 đứng trước và cũng thỏa; `findFirst` phải bảo toàn encounter order nếu nguồn ordered.

**Bài 10 — findAny.** `parallelStream().filter(T1/A01/CAPTURED).findAny()` có thể trả ID nào?

**Đáp án:** Một trong **E01/E03/E05**. Không hứa ID cụ thể, không phải sampling ngẫu nhiên có phân bố đều.

**Bài 11 — Optional empty.** Nếu filter tenant T9 không có kết quả, gọi `.get()` trực tiếp có an toàn không?

**Đáp án:** Không. Dùng `isPresent/map/orElseGet/orElseThrow` theo business contract.

**Bài 12 — limit.** E04 có amount 500000 ở vị trí thứ tư. `payments.stream().limit(3).anyMatch(amount>=300000)` trả gì?

**Đáp án:** `false` trong mẫu, vì E04 ngoài ba bản ghi đầu; trên toàn nguồn trả true.

**Bài 13 — sorted.** Vì sao `sorted(byTime).findFirst()` có thể vẫn đọc toàn bộ nguồn?

**Đáp án:** `sorted` là stateful, thường phải thu thập/sắp xếp toàn bộ upstream hữu hạn mới biết phần tử đầu; `findFirst` không loại bỏ công việc đó.

**Bài 14 — allMatch và audit.** Predicate của `allMatch` vừa kiểm tra vừa ghi audit. Khi gặp bản sai thứ ba, các bản còn lại có chắc được audit không?

**Đáp án:** Không. `allMatch` có thể trả false sớm. Tách audit đầy đủ sang pipeline riêng.

**Bài 15 — Parallel calls.** Có được assert `parallel().anyMatch` chỉ gọi predicate đúng bốn lần khi match nằm vị trí thứ tư không?

**Đáp án:** Không. Parallel tasks có thể đã chạy thêm, và API không hứa con số callback cố định.

**Bài 16 — HashSet.** `hashSet.stream().findFirst()` có xác định phần tử được thêm đầu tiên không?

**Đáp án:** Không; HashSet không bảo đảm insertion encounter order. Dùng LinkedHashSet/List hoặc sắp xếp theo comparator nếu cần.

**Bài 17 — Input vô hạn.** `Stream.generate(() -> "ok").allMatch(s -> true)` có điểm dừng tự nhiên không?

**Đáp án:** Không, vì không có phần tử vi phạm. Cần giới hạn scope/deadline hoặc kết quả partial/unknown nếu truy vấn vô hạn.

**Bài 18 — Global match.** P0 và P2 không có khoản lớn; P1 có E04. Global `anyMatch` là gì?

**Đáp án:** `true` vì chỉ cần một partition có match. Global `false` lại cần có bằng chứng đủ mọi partition.

**Bài 19 — Tính tổng.** Tập mẫu có 6 CAPTURED với tổng bao nhiêu?

**Đáp án:** **735000 VND**, gồm T1=220000 và T2=515000. Không tính hai FAILED.

**Bài 20 — Đóng nguồn.** `Files.lines(path).anyMatch(...)` đã trả true sớm. Có phải file luôn đã được đóng khi code không dùng try-with-resources không?

**Đáp án:** Không. Stream từ I/O có resource cần đóng; dùng try-with-resources hoặc cơ chế đóng được bảo đảm.

**Bài 21 — Source progress.** Worker đọc batch 100 records, `anyMatch` thấy lỗi ở record 11. Có thể ACK cả 100 như đã xử lý xong không?

**Đáp án:** Không nếu contract yêu cầu các records còn lại được xử lý/route an toàn. Query dừng sớm không phải checkpoint nghiệp vụ.

**Bài 22 — Tìm bất kỳ để thanh toán.** Muốn chọn một payment để gọi API thanh toán nhưng không có quy tắc ưu tiên/idempotency, dùng `findAny` có ổn không?

**Đáp án:** Không. Cần tiêu chí lựa chọn business xác định, operation ID ổn định, hợp đồng retry/transaction và reconciliation.

## 18. Tổng kết và checklist áp dụng

### 18.1. Checklist lựa chọn đúng

1. **Mục tiêu chỉ là Boolean tồn tại?** Dùng `anyMatch`.
2. **Cần chứng minh mọi phần tử thỏa điều kiện?** Dùng `allMatch` và nhớ trường hợp nguồn rỗng.
3. **Cần chứng minh không có phần tử vi phạm?** Dùng `noneMatch`.
4. **Cần phần tử đầu theo thứ tự nguồn?** Dùng `findFirst` với source ordered.
5. **Chỉ cần một phần tử phù hợp bất kỳ?** Dùng `findAny`, không assert ID cụ thể.
6. **Cần sớm nhất/mới nhất theo thời gian nghiệp vụ?** Dùng `min/max` với comparator và tie-breaker.
7. **Nguồn có đầy đủ phạm vi không?** Pin source cut/offsets/window policy trước khi hiểu `false` hoặc `empty` như kết luận nghiệp vụ toàn hệ.
8. **Predicate có side effect không?** Nếu có, tách khỏi short-circuit query.
9. **Pipeline chứa stateful stages?** Xem `sorted/distinct/skip/limit` có làm đổi chi phí hoặc semantics không.
10. **Parallel Stream có đáng dùng?** Benchmark, kiểm ordering, không dựa vào callback count.
11. **Optional đã được xử lý đúng?** Không `get` mù; phân biệt no match với error/unknown.
12. **Resource đã đóng?** `Files.lines` và I/O-backed streams cần ownership/cleanup rõ.
13. **Batch/stream/distributed?** Dừng tìm kiếm không thay durable state/ACK/checkpoint/reconciliation.
14. **Kết quả aggregate cuối cùng?** Đối soát count/sum theo GroupKey/source revision thay vì dựa trên số events được predicate xem qua.

### 18.2. Bản ghi nhớ nhanh

| Bạn cần... | Chọn... | Không suy ra... |
| --- | --- | --- |
| Có ít nhất một record hợp lệ | `anyMatch` | Mọi record hợp lệ |
| Mọi record đều hợp lệ | `allMatch` | Nguồn không rỗng |
| Không có record vi phạm | `noneMatch` | Không có lỗi ở partitions chưa đọc |
| Phần tử đầu theo List order | `findFirst` | Thời điểm business sớm nhất |
| Một phần tử bất kỳ | `findAny` | Ngẫu nhiên công bằng hay kết quả cố định |
| Cực tiểu theo time | `min(comparator)` | Có thể dừng sớm trên nguồn chưa đầy đủ |
| Tổng tiền | `sum/reduce` | Có thể dừng khi thấy một khoản lớn |
| Output an toàn | Commit/idempotency/checkpoint | Chỉ cần một terminal operation |

**Kết luận:** `anyMatch`, `allMatch`, `noneMatch`, `findFirst` và `findAny` giúp Java Stream **trả lời câu hỏi sớm khi đã đủ bằng chứng**, nhưng mỗi phép mang một cam kết khác nhau về logic, empty source, encounter order và identity được chọn. Trong DATA_PROCESSING, hãy **đặt câu hỏi nghiệp vụ chính xác → chọn terminal operation → giữ predicate thuần → kiểm Optional/ordering → xác định source cut → đối soát output**. Short-circuit tiết kiệm thao tác duyệt, **không thay thế** tính đầy đủ nguồn, checkpoint, retry an toàn hay bảo đảm kết quả của pipeline.
