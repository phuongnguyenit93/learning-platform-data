# Dùng cấu trúc ưu tiên để chọn top K

Một hệ thống xử lý dữ liệu thanh toán cần hiển thị **3 giao dịch PAID có số tiền lớn nhất** trong một kỳ, đồng thời tìm **3 giao dịch lớn nhất của từng tenant theo ngày nghiệp vụ**. Nguồn có thể gồm hàng triệu bản ghi, chứa sự kiện gửi lại, bản sai hợp đồng, giao dịch CANCELLED và dữ liệu đến không theo thứ tự tiền. Nếu chỉ gọi `stream().sorted(...).limit(3)`, chương trình có thể phải giữ và sắp xếp **toàn bộ dữ liệu**, trong khi mục tiêu chỉ cần vài phần tử đứng đầu.

Java cung cấp `PriorityQueue<E>` để duy trì một **heap có thứ tự ưu tiên**. Với top K lớn nhất, ta giữ **một min-heap kích thước tối đa K theo thứ hạng mong muốn**: phần tử **kém nhất trong K ứng viên đang giữ** nằm ở đầu heap. Một ứng viên mới chỉ được giữ khi nó **tốt hơn phần tử kém nhất**. Nhờ đó, với N bản ghi hợp lệ, chi phí cập nhật là khoảng **O(N log K)**, thay vì sắp xếp toàn bộ N ứng viên trong **O(N log N)**.

Chủ đề nằm trong chương **Collections trong Java** của module **DATA_PROCESSING**. Bài liên hệ với pipeline **chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp** bằng Java 17, Java Collections và Stream API; đồng thời xem xét **batch, streaming và xử lý phân tán**, cùng trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

**Điểm cần nhớ trước tiên:** `PriorityQueue` không phải danh sách kết quả đã sắp thứ hạng. Nó là cấu trúc giúp **lấy ra phần tử có độ ưu tiên cao nhất theo comparator của heap**. Với top K lớn nhất, ta cố tình đặt ứng viên **tệ nhất trong top K ở `peek()`** để có thể loại nó nhanh chóng.

## 1. Bài toán top K là gì?

Cho N ứng viên, một quy tắc xếp hạng đầy đủ và số nguyên `K ≥ 1`, mục tiêu là lấy tối đa K ứng viên **tốt nhất**, không trùng logical identity, theo thứ tự tốt nhất trước.

```text
Input (số tiền VND): 100, 250, 320, 180, 600, 500, 75
K = 3
Top 3 mong muốn: 600, 500, 320
```

Các khái niệm cần phân biệt:

- **Top K bản ghi:** chọn K sự kiện/giao dịch có điểm cao nhất, ví dụ amount.
- **Top K nhóm:** trước tiên `groupBy(customer)` và tính tổng doanh thu của **mỗi nhóm**, rồi chọn K nhóm có tổng cao nhất.
- **Top K trong từng nhóm:** mỗi tenant/ngày lấy K sự kiện cao nhất, cần một heap riêng cho từng `GroupKey`.
- **Top K có ties:** yêu cầu phải nói rõ có lấy **đúng K bản ghi** hay lấy **tất cả những bản ghi đồng điểm ở ranh giới K**. Hai bài toán khác nhau.
- **Top K hiện thời:** với streaming có revision/retraction, top K có thể thay đổi khi sự kiện bị hủy hoặc sửa.

### 1.1. Ví dụ top K giao dịch khác top K tổng nhóm

```text
Tenant A: 100, 100, 100 -> tổng 300
Tenant B: 280           -> tổng 280
Tenant C: 150, 140      -> tổng 290
```

Top 2 **giao dịch**: `B/280` và `C/150`. Top 2 **tenant theo tổng**: `A/300` và `C/290`. Một heap chứa giao dịch không tự trả top tenant theo tổng; phải **aggregate đúng đơn vị** trước khi xếp hạng.

### 1.2. Cần chốt hợp đồng chọn top K

Một hợp đồng đơn giản:

```text
eligible = status == PAID
logicalId = (tenantId, eventId)
score = amountVnd (nguyên không âm)
groupKey = (businessDay, tenantId)
K = 3

Thứ hạng:
  1. amountVnd giảm dần
  2. tenantId tăng dần khi bằng amount
  3. eventId tăng dần khi cùng amount và tenant

Kết quả:
  lấy tối đa đúng K ứng viên theo thứ hạng trên
```

**Không để tie-break phụ thuộc thứ tự chạy thread, thứ tự duyệt `HashMap` hoặc vị trí record trong batch**, nếu output phải đối soát được giữa hai lần chạy. Một thay đổi `K` hoặc comparator là thay đổi **quy tắc kết quả**, cần được version khi công bố.

## 2. PriorityQueue trong Java 17 hoạt động thế nào?

`PriorityQueue<E>` thuộc `java.util`, sử dụng một **binary heap** dựa trên natural ordering hoặc một `Comparator`. Theo comparator, `peek()` trả về **phần tử nhỏ nhất**; `poll()` xóa và trả về phần tử nhỏ nhất.

| Phép toán | Tác dụng | Độ phức tạp điển hình trong `PriorityQueue` |
| --- | --- | --- |
| `offer(e)` | Thêm phần tử vào heap | O(log M) với M là kích thước heap |
| `peek()` | Xem phần tử đầu, không xóa | O(1) |
| `poll()` | Lấy và xóa phần tử đầu | O(log M) |
| `size()` | Kích thước heap | O(1) |
| `contains(o)` | Tìm phần tử bất kỳ | O(M) |
| `remove(o)` | Xóa phần tử bất kỳ theo equality | O(M) để tìm, không phải O(log M) tổng quát |
| `iterator()` / `stream()` | Duyệt tất cả phần tử | **Không bảo đảm theo thứ hạng** |
| `toArray()` | Sao chép phần tử | O(M), thứ tự không phải ranking |

`PriorityQueue`:

- **Không có capacity tự động bằng K**: `new PriorityQueue<>(3)` đặt **initial capacity**, không phải giới hạn tối đa. Logic ứng dụng phải chủ động giữ `size() ≤ K`.
- **Không cho phép null**: thêm `null` không hợp lệ.
- **Không thread-safe**: nhiều thread ghi chung cần cơ chế đồng bộ hoặc chia state theo owner.
- **Không ổn định khi comparator trả bằng 0**: thứ tự giữa hai ứng viên có cùng độ ưu tiên không được cam kết.
- Thích hợp khi cần **duy trì phần tử kém nhất trong top K**; không thích hợp để cập nhật/xóa tùy ý một event cũ liên tục mà không có thiết kế thêm.

### 2.1. Min-heap nhưng kết quả là top K lớn nhất

Ta dùng comparator `WORST_FIRST` cho heap:

```text
Heap đang giữ 3 số tốt nhất của một đoạn nguồn:
  {250, 320, 600}

peek() = 250  (ứng viên tệ nhất trong 3)

Đến 500:
  500 > 250 -> poll(250), offer(500)
  heap giữ {320, 500, 600}
  peek() = 320

Đến 75:
  75 <= 320 -> bỏ qua ứng viên mới
```

Heap không cần sắp xếp hoàn toàn `{320,500,600}` thành một danh sách sau mỗi bước. Đến lúc xuất kết quả, sắp xếp **chỉ K phần tử** bằng comparator `BEST_FIRST`.

### 2.2. Vì sao không tạo max-heap?

Nếu tạo max-heap với số tiền lớn nhất ở đầu, `peek()` sẽ trả **ứng viên tốt nhất**, trong khi muốn loại **ứng viên tệ nhất** khi gặp bản mới tốt hơn. Để quyết định một bản mới có nên vào top K, bạn cần biết **ngưỡng xếp hạng thấp nhất của nhóm K ứng viên đang giữ**, nên cấu trúc hữu ích là **min-heap theo chất lượng**, tức worst-first.

Max-heap vẫn hữu ích cho bài toán khác: lấy lần lượt phần tử lớn nhất của một tập đã chứa mọi ứng viên. Nhưng nếu mục tiêu chỉ top K từ nguồn dài và hạn chế RAM, giữ N phần tử trong max-heap không tiết kiệm bộ nhớ so với bounded min-heap.

### 2.3. Quy tắc quyết định phải rõ cả tie

Chọn `BEST_FIRST` là comparator sắp **ứng viên tốt hơn trước**:

```java
Comparator<Candidate> BEST_FIRST =
    Comparator.comparing(Candidate::amountVnd, Comparator.reverseOrder())
        .thenComparing(c -> c.key().tenantId())
        .thenComparing(c -> c.key().eventId());

Comparator<Candidate> WORST_FIRST = BEST_FIRST.reversed();
```

Với comparator này:

- Amount lớn hơn **tốt hơn**.
- Cùng amount, tenant ID đứng sớm hơn trong từ điển **tốt hơn**.
- Cùng tenant và amount, event ID đứng sớm hơn **tốt hơn**.
- Nếu logical key duy nhất, hai ứng viên khác nhau không bị comparator coi là đồng hạng không phân biệt được.

Khi heap dùng `WORST_FIRST`, ứng viên kém nhất ở `peek()`. Nếu `BEST_FIRST.compare(incoming, heap.peek()) < 0` thì incoming **tốt hơn ngưỡng hiện tại** và cần thay.

## 3. Thuật toán heap giới hạn K

### 3.1. Pseudocode

```text
topK(stream, K):
    require K >= 1
    heap = PriorityQueue(WORST_FIRST)

    for candidate in stream:
        if heap.size < K:
            heap.offer(candidate)
        else if BEST_FIRST.compare(candidate, heap.peek) < 0:
            heap.poll()
            heap.offer(candidate)
        else:
            bỏ qua candidate

    return sort(heap.elements, BEST_FIRST)
```

**Điểm phải xử lý ở trước vòng lặp:** event có đủ điều kiện hay không, có trùng business key không, join/reference có đúng không, amount có hợp đồng chính xác không. Nếu đưa bản trùng hoặc bản REJECTED vào heap rồi mới lọc, kết quả top K và số lượng ứng viên có thể bị sai.

### 3.2. Bất biến chứng minh đúng

Sau khi xử lý i ứng viên hợp lệ và duy nhất:

1. `heap.size() ≤ K`.
2. Mọi phần tử trong heap thuộc i ứng viên đã thấy.
3. Heap chứa đúng `min(i,K)` ứng viên **tốt nhất** theo thứ hạng đầy đủ.
4. Nếu heap đầy, `heap.peek()` là **ứng viên tệ nhất** trong top K của prefix nguồn.

Chứng minh quy nạp:

- Khi heap chưa đầy, thêm ứng viên mới nên vẫn chứa mọi ứng viên đã thấy.
- Khi heap đầy, incoming **không tốt hơn ngưỡng** thì nó không thể thuộc top K của prefix mới.
- Nếu incoming **tốt hơn ngưỡng**, thay ứng viên đang kém nhất bằng incoming sẽ giữ lại đúng K ứng viên tốt nhất.

Comparator phải có **quy tắc ổn định, nhất quán trong suốt quá trình**, và event không bị mutate theo cách thay đổi thứ hạng trong khi đã nằm trong heap. Nếu amount của object trong heap bị sửa sau `offer`, heap không tự cập nhật cấu trúc.

### 3.3. Độ phức tạp

Với `N` ứng viên sau khi đã lọc, `K` nhỏ hơn hoặc bằng N:

| Cách làm | Thời gian | Bộ nhớ thêm cho tuyển chọn | Khi nên dùng |
| --- | --- | --- | --- |
| `sorted(BEST_FIRST).limit(K)` trên tập hữu hạn | O(N log N) tổng quát | Có thể cần O(N) cho sort | N nhỏ, dữ liệu đã in RAM |
| Tạo full `PriorityQueue` N phần tử rồi poll K lần | O(N log N) theo chèn tuần tự | O(N) | Cần tiếp tục lấy phần lớn thứ hạng |
| Bounded heap giữ K phần tử | **O(N log K + K log K)** | **O(K)** | N lớn, K nhỏ |
| Top K mỗi group với G group keys | O(N log K + tổng sort các heap) | **O(GK)** cho các heap | Group cardinality được kiểm soát |
| Quickselect/selection trên array mutable | Trung bình O(N), tùy thuật toán | Tùy triển khai, cần giữ dữ liệu | Batch random-access, không phải stream vô hạn |
| Distributed local top K + merge | Mỗi worker O(nᵢ log K), merge local ≤WK | O(K)/worker + merge | Score và comparator mang nghĩa toàn cục |

**O(K) là bộ nhớ của riêng cấu trúc chọn top K**, không phải của toàn pipeline: dedup map, audit, pending join, group state, Kafka buffers hoặc nguồn dữ liệu có thể vẫn tăng lớn. Cũng không có bảo đảm O(log K) khi bạn gọi `PriorityQueue.remove(object)` để sửa một bản cũ.

### 3.4. Bẫy khi K=0, K>N và K rất lớn

- Nếu giao thức yêu cầu `K=0` nghĩa là lấy rỗng, phải **định nghĩa rõ**. Trong mã mẫu, `K≤0` được coi là **sai cấu hình**, tránh tạo heap capacity không hợp lệ hoặc logic không nhất quán.
- Nếu `K>N`, trả về đúng N ứng viên hợp lệ, không tự thêm placeholder.
- Nếu `K=1`, heap chỉ có một phần tử, việc so comparator vẫn phải xử lý tie.
- Nếu K gần N, heap có thể không tiết kiệm đáng kể so với full sort; cân nhắc benchmark hoặc thuật toán khác.
- K cực lớn có thể gây OOM. Có thể áp một `maxK` theo cấu hình nghiệp vụ và hạn mức bytes, không chỉ tin giá trị query client gửi.

## 4. Top K và Stream API: đúng chỗ mạnh, đúng chỗ giới hạn

### 4.1. Cách dễ hiểu trên dữ liệu hữu hạn

```java
List<Candidate> top = finiteCandidates.stream()
    .sorted(BEST_FIRST)
    .limit(3)
    .toList();
```

Điểm cộng: rất rõ ràng, phù hợp làm **baseline test** khi nguồn hữu hạn và số lượng nhỏ. Điểm trừ: với stream không có thứ tự sẵn, `sorted` là **stateful operation** có thể phải giữ rất nhiều dữ liệu. Việc viết `limit(3)` sau `sorted` không tự chứng minh chỉ có 3 phần tử trong RAM.

### 4.2. Giữ top K bằng PriorityQueue

```java
PriorityQueue<Candidate> heap =
    new PriorityQueue<>(3, WORST_FIRST);

for (Candidate candidate : finiteCandidates) {
    if (heap.size() < 3) {
        heap.offer(candidate);
    } else if (BEST_FIRST.compare(
            candidate, heap.peek()) < 0) {
        heap.poll();
        heap.offer(candidate);
    }
}

List<Candidate> top = heap.stream()
    .sorted(BEST_FIRST).toList();
```

Chỉ sort cuối trên **tối đa 3 phần tử**. `heap.stream()` không tự có thứ tự ưu tiên; không được thay bằng `heap.stream().limit(3)` rồi cho rằng kết quả đã được xếp hạng.

### 4.3. Khi nào không dùng `parallelStream()` ghi vào một heap chung?

Sai về concurrency:

```java
// KHÔNG an toàn: PriorityQueue không thread-safe.
finiteCandidates.parallelStream().forEach(candidate ->
    heap.offer(candidate)
);
```

Kể cả dùng `PriorityBlockingQueue`, nếu chỉ đổi loại queue mà không kiểm soát `size ≤ K` **nguyên tử**, nhiều worker có thể kiểm size cùng lúc rồi cùng offer, vượt K. Nhiều lần `peek/poll/offer` phải được phối hợp để bảo vệ bất biến; đơn giản và dễ kiểm thử hơn là **local top K theo task**, sau đó merge các tập ứng viên.

### 4.4. PriorityQueue không phải cây có thứ tự

`TreeSet` có thể giữ các phần tử theo comparator và hỗ trợ tìm đầu/cuối, nhưng khác `PriorityQueue`:

- `TreeSet` không giữ hai phần tử nếu comparator coi chúng là bằng nhau; có nguy cơ **mất record** nếu chỉ so theo amount mà không có tie-break.
- `PriorityQueue` cho phép nhiều phần tử có thứ hạng bằng nhau; điều đó **không** thay thế dedup nghiệp vụ.
- `TreeMap` hữu ích để xuất nhóm theo thứ tự key, không phải mặc nhiên cần dùng để tìm top K.
- `ArrayList` với full sort vẫn đơn giản nếu N nhỏ hoặc cần **toàn bộ thứ hạng**.

Chọn collection theo **mục tiêu truy cập**: top K bounded heap, output sorted list, keyed dedup map, group aggregates map; đừng cố bắt một collection giải quyết tất cả.

## 5. Thiết kế tie-breaker và so sánh số tiền

### 5.1. Không dùng phép trừ để so điểm lớn

Sai:

```java
Comparator<MyRecord> byMoney =
    (a, b) -> (int) (b.amountLong() - a.amountLong());
```

Phép trừ có thể **overflow** kiểu nguyên; cast từ `long` xuống `int` cũng có thể làm mất thứ tự. Đúng hơn dùng `Long.compare(b.amountLong(), a.amountLong())`, hoặc `BigDecimal.compareTo` khi dữ liệu là tiền.

### 5.2. `BigDecimal` và tính bằng nhau của score

`BigDecimal.compareTo` so **giá trị số học**: `2.0` và `2.00` có cùng thứ hạng. `BigDecimal.equals` lại xét cả scale. Cần thống nhất:

- Tài liệu này dùng VND **chuỗi số nguyên không âm**, do đó amount không có scale khác nhau.
- Nếu dữ liệu có phần thập phân, chuẩn hóa precision/scale/rounding ở giai đoạn đầu, và dùng `compareTo` cho ranking.
- Nếu cần dedup theo payload sau chuẩn hóa, không dùng raw text khác định dạng làm bằng chứng hai logical event khác nhau.
- Không dùng `double` để tính tổng tiền và so equality; dùng `BigDecimal` hoặc số nguyên ở đơn vị tiền nhỏ nhất phù hợp hợp đồng.

### 5.3. Khi muốn “giữ tất cả ties ở vị trí K”

Ví dụ K=2, score: 900, 700, 700, 700. Quy tắc **đúng 2 bản** cần tie-break để chọn 900 và một bản 700. Quy tắc **kèm tất cả ties** phải trả **4 bản**, vượt K.

Bounded heap kích thước K chỉ trực tiếp giải bài toán **đúng tối đa K với tie-breaker**. Nếu muốn `WITH TIES`, phải có thiết kế lưu thêm các ứng viên bằng ngưỡng, hoặc chạy hai lượt (tìm score ngưỡng rồi lọc), có thể tốn O(N) bộ nhớ trong trường hợp **mọi bản đều cùng điểm**. Đây là thay đổi hợp đồng và ngân sách bộ nhớ, không phải lỗi của `PriorityQueue`.

## 6. Bộ dữ liệu mẫu: top 3 toàn cục và top 3 theo ngày/tenant

Ta cố định **18 lượt nhận** của hai tenant, bao gồm `PAID`, `CANCELLED`, duplicate, conflict và invalid input. Mỗi lượt có `sourceRef` riêng; business key là `(tenantId,eventId)`. Cùng business key và payload chuẩn hóa giống nhau là **DUPLICATE**; cùng key nhưng payload khác là **REJECTED/CONFLICT**. Chỉ sự kiện `PAID` hợp lệ và duy nhất đi vào heap.

Định nghĩa:

```text
K = 3
businessZone = Asia/Ho_Chi_Minh
groupKey = (businessDay, tenantId)
rank = amount giảm dần, tenant tăng dần, eventId tăng dần
eventTime được parse thành Instant trước khi xét duplicate
```

| SourceRef | Business key | Status | Amount VND | Ngày nghiệp vụ | Ý nghĩa |
| --- | --- | --- | ---: | --- | --- |
| source#1 | T1/E1 | PAID | 100 | 29/11 | Hợp lệ |
| source#2 | T1/E2 | PAID | 250 | 29/11 | Hợp lệ |
| source#3 | T1/E3 | PAID | 250 | 29/11 | Đồng điểm với E2 |
| source#4 | T1/E4 | PAID | 320 | 29/11 | Hợp lệ |
| source#5 | T1/E5 | PAID | 180 | 29/11 | Hợp lệ |
| source#6 | T2/E6 | PAID | 600 | 29/11 | Hợp lệ |
| source#7 | T2/E7 | PAID | 250 | 29/11 | Hợp lệ |
| source#8 | T2/E8 | PAID | 500 | 29/11 | Hợp lệ |
| source#9 | T2/E9 | PAID | 500 | 29/11 | Đồng điểm với E8 |
| source#10 | T1/E10 | PAID | 900 | **28/11** | Lớn nhất toàn cục |
| source#11 | T1/E11 | PAID | 700 | **28/11** | Hợp lệ |
| source#12 | T2/E12 | PAID | 800 | **28/11** | Hợp lệ |
| source#13 | T1/E13 | CANCELLED | 990 | 29/11 | Hợp lệ nhưng EXCLUDED |
| source#14 | T1/E2 | ` paid ` | 250 | 29/11 | DUPLICATE nguồn khác, cùng Instant |
| source#15 | T2/E7 | PAID | 251 | 29/11 | CONFLICT: cùng key, amount khác |
| source#16 | T1/E14 | PAID | -5 | 29/11 | REJECTED/INVALID_AMOUNT |
| source#17 | T2/E15 | PAID | 50 | Timestamp lỗi | REJECTED/INVALID_EVENT_TIME |
| source#18 | T1/E16 | PAID | 200 | 29/11 | Hợp lệ |

Như vậy:

```text
sourceDeliveries = 18
acceptedUnique = 14
includedPaid = 13
excludedCancelled = 1
duplicate = 1
rejected = 3

18 = 14 + 1 + 3
14 = 13 + 1
```

**Top 3 toàn cục:** `T1/E10:900`, `T2/E12:800`, `T1/E11:700`. Một bản `CANCELLED 990` có amount cao hơn **không được vào top** vì không thuộc metric PAID. Duplicate E2 không được chiếm hai vị trí của danh sách.

### 6.1. Kết quả tổng nhóm và top 3 trong mỗi nhóm

| GroupKey | Số PAID duy nhất | Tổng PAID (VND) | Top 3 giao dịch trong nhóm |
| --- | ---: | ---: | --- |
| 2026-11-28 / T1 | 2 | 1.600 | E10:900, E11:700 |
| 2026-11-28 / T2 | 1 | 800 | E12:800 |
| 2026-11-29 / T1 | 6 | 1.300 | E4:320, E2:250, E3:250 |
| 2026-11-29 / T2 | 4 | 1.850 | E6:600, E8:500, E9:500 |
| **Tổng tất cả nhóm** | **13** | **5.550** | 9 phần tử được giữ trên bốn heap nhóm |

Số phần tử trong các danh sách top 3 là **2+1+3+3=9**, không bằng 13: một số nhóm có ít hơn K sự kiện, và một số nhóm có nhiều hơn K nên loại bớt phần tử ở dưới ngưỡng. Tổng **5.550 VND** tính từ **tất cả PAID hợp lệ**, **không phải** tổng riêng các phần tử top K.

### 6.2. Vì sao cần ngày nghiệp vụ chính xác?

Raw của E10 có timestamp `2026-11-28T23:59:00+07:00`, nên thuộc ngày **28/11** ở Việt Nam. Nếu đổi timestamp sang UTC, nó sẽ là `2026-11-28T16:59:00Z` nhưng vẫn là **cùng Instant**; group key phải lấy từ `instant.atZone(Asia/Ho_Chi_Minh).toLocalDate()`, không dựa trên ngày trong chuỗi thô.

Nếu dùng `LocalDate.now()` khi consumer xử lý backlog, một giao dịch ngày 28 đến muộn ngày 29 sẽ bị đẩy sang nhóm sai. Heap hoàn toàn có thể chọn “top K” đúng trong **một nhóm đã bị gán sai**; vì thế chuẩn hóa thời gian là tiền đề của top K theo nhóm.

## 7. Java 17: PriorityQueue có giới hạn, đối soát bằng Stream API

Chương trình `BoundedTopKDemo` thực hiện:

1. Chuẩn hóa `status`, `amountVnd` và `eventTime`, phân loại input sai trước heap.
2. Chống trùng theo `EventKey`, phân biệt duplicate đồng nội dung với conflict.
3. Duy trì **một heap toàn cục kích thước ≤K** và **một heap cho mỗi GroupKey**.
4. Duy trì **count/sum tất cả PAID hợp lệ** riêng với top K để báo cáo đầy đủ.
5. Xuất top K theo `BEST_FIRST`, không dựa vào iteration order của heap.
6. Tính **baseline bằng full sort trên List hữu hạn** chỉ để kiểm thử tính đúng của heap, cộng thêm các golden assertions cho count/sum và thứ tự đồng điểm.

### 7.1. Mã nguồn độc lập

Lưu thành `BoundedTopKDemo.java` khi thực hành Java 17:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class BoundedTopKDemo {
    static final int K = 3;
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record EventKey(String tenantId, String eventId) {}
    record Raw(
        int sequence, String tenantId, String eventId,
        String status, String amountVnd, String eventTime
    ) {
        String sourceRef() {
            return "source#" + sequence;
        }
    }
    record Event(
        EventKey key, String status, BigDecimal amountVnd,
        Instant eventTime
    ) {}

    record GroupKey(LocalDate day, String tenantId)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            return byDay != 0
                ? byDay : tenantId.compareTo(other.tenantId);
        }
    }
    record Candidate(
        EventKey key, GroupKey group, BigDecimal amountVnd
    ) {}
    record Decision(
        String sourceRef, String category, String reason
    ) {}
    record Stats(long count, BigDecimal sum) {
        static Stats zero() {
            return new Stats(0, BigDecimal.ZERO);
        }
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }
    }

    // Rank 1: amount lớn hơn là tốt hơn.
    // Rank 2,3: tenant, eventId tăng dần để phá tie.
    static final Comparator<Candidate> BEST_FIRST =
        Comparator.<Candidate, BigDecimal>comparing(
                Candidate::amountVnd, Comparator.reverseOrder())
            .thenComparing(c -> c.key().tenantId())
            .thenComparing(c -> c.key().eventId());

    // Heap root luôn là ứng viên tệ nhất trong top K.
    static final Comparator<Candidate> WORST_FIRST =
        BEST_FIRST.reversed();

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }
    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Event normalize(Raw raw) {
        String tenant = required(raw.tenantId(), "MISSING_TENANT");
        String eventId = required(
            raw.eventId(), "MISSING_EVENT_ID");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!Set.of("PAID", "CANCELLED").contains(status)) {
            throw new DataProblem("INVALID_STATUS");
        }

        String text = required(
            raw.amountVnd(), "MISSING_AMOUNT");
        if (!text.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(text);

        Instant eventTime;
        try {
            eventTime = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }
        return new Event(
            new EventKey(tenant, eventId),
            status, amount, eventTime);
    }

    static GroupKey groupOf(Event event) {
        LocalDate day = event.eventTime()
            .atZone(BUSINESS_ZONE).toLocalDate();
        return new GroupKey(day, event.key().tenantId());
    }

    // Ưu tiên tốt hơn nằm trước trong BEST_FIRST,
    // còn phần tử kém nhất nằm ở peek() của WORST_FIRST.
    static void admitTopK(
            PriorityQueue<Candidate> heap,
            Candidate incoming, int k) {
        if (k <= 0) {
            throw new IllegalArgumentException(
                "K_MUST_BE_POSITIVE");
        }
        if (heap.size() < k) {
            heap.offer(incoming);
        } else if (BEST_FIRST.compare(
                incoming, heap.peek()) < 0) {
            heap.poll();
            heap.offer(incoming);
        }
    }

    static List<Candidate> ranked(
            PriorityQueue<Candidate> heap) {
        // Stream/iterator của heap không tự theo thứ hạng.
        return heap.stream().sorted(BEST_FIRST).toList();
    }

    static String labels(List<Candidate> sorted) {
        return sorted.stream()
            .map(c -> c.key().tenantId() + "/"
                + c.key().eventId() + ":"
                + c.amountVnd().toPlainString())
            .collect(Collectors.joining(","));
    }

    static final class Processor {
        final int k;
        final Map<EventKey, Event> seen = new HashMap<>();
        final Map<GroupKey, Stats> allGroupStats =
            new TreeMap<>();
        final Map<GroupKey, PriorityQueue<Candidate>>
            topPerGroup = new TreeMap<>();
        final PriorityQueue<Candidate> topGlobal;
        final List<Decision> audit = new ArrayList<>();

        // Chỉ phục vụ đối soát bằng full sort trên mẫu hữu hạn.
        // Không giữ danh sách này trong pipeline top K production.
        final List<Candidate> baselineCandidates =
            new ArrayList<>();

        long acceptedUnique;
        long includedPaid;
        long excludedCancelled;
        long duplicate;
        long rejected;

        Processor(int k) {
            if (k <= 0) {
                throw new IllegalArgumentException(
                    "K_MUST_BE_POSITIVE");
            }
            this.k = k;
            this.topGlobal =
                new PriorityQueue<>(k, WORST_FIRST);
        }

        void consume(Raw raw) {
            Event event;
            try {
                event = normalize(raw);
            } catch (DataProblem problem) {
                rejected++;
                audit.add(new Decision(
                    raw.sourceRef(), "REJECTED",
                    problem.getMessage()));
                return;
            }

            Event previous =
                seen.putIfAbsent(event.key(), event);
            if (previous != null) {
                if (previous.equals(event)) {
                    duplicate++;
                    audit.add(new Decision(
                        raw.sourceRef(), "DUPLICATE",
                        "SAME_CANONICAL_EVENT"));
                } else {
                    rejected++;
                    audit.add(new Decision(
                        raw.sourceRef(), "REJECTED",
                        "CONFLICTING_EVENT_ID"));
                }
                return;
            }

            acceptedUnique++;
            if (event.status().equals("CANCELLED")) {
                excludedCancelled++;
                audit.add(new Decision(
                    raw.sourceRef(), "EXCLUDED",
                    "CANCELLED_NOT_IN_PAID_METRIC"));
                return;
            }

            includedPaid++;
            GroupKey group = groupOf(event);
            Candidate candidate =
                new Candidate(event.key(), group, event.amountVnd());

            // Hai mục tiêu khác nhau:
            // group stats giữ tổng TẤT CẢ PAID hợp lệ;
            // heaps chỉ giữ tối đa K ứng viên mạnh nhất.
            allGroupStats.merge(
                group, new Stats(1, event.amountVnd()),
                Stats::plus);
            admitTopK(topGlobal, candidate, k);
            PriorityQueue<Candidate> groupHeap =
                topPerGroup.computeIfAbsent(
                    group, ignored ->
                        new PriorityQueue<>(k, WORST_FIRST));
            admitTopK(groupHeap, candidate, k);

            // Chỉ dùng trong bài kiểm tra tính đúng trên 18 input.
            baselineCandidates.add(candidate);
            audit.add(new Decision(
                raw.sourceRef(), "INCLUDED",
                "VALID_UNIQUE_PAID"));
        }

        long groupCount() {
            return allGroupStats.values().stream()
                .mapToLong(Stats::count).sum();
        }
        BigDecimal groupSum() {
            return allGroupStats.values().stream()
                .map(Stats::sum)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
        long decisions(String category) {
            return audit.stream()
                .filter(a -> a.category().equals(category))
                .count();
        }
    }

    // Golden baseline dùng toàn bộ danh sách hữu hạn để test.
    // Production chỉ cần các heap bounded; reference này O(N).
    static void verifyAgainstFullSort(Processor processor) {
        List<Candidate> expectedGlobal =
            processor.baselineCandidates.stream()
                .sorted(BEST_FIRST)
                .limit(processor.k)
                .toList();
        List<Candidate> actualGlobal =
            ranked(processor.topGlobal);
        if (!actualGlobal.equals(expectedGlobal)) {
            throw new IllegalStateException(
                "GLOBAL_TOP_K_MISMATCH");
        }

        Map<GroupKey, List<Candidate>> fullByGroup =
            processor.baselineCandidates.stream()
                .collect(Collectors.groupingBy(
                    Candidate::group));

        if (!fullByGroup.keySet().equals(
                processor.topPerGroup.keySet())) {
            throw new IllegalStateException(
                "GROUP_KEY_MISMATCH");
        }
        for (Map.Entry<GroupKey, List<Candidate>> entry
                : fullByGroup.entrySet()) {
            List<Candidate> expected =
                entry.getValue().stream()
                    .sorted(BEST_FIRST)
                    .limit(processor.k)
                    .toList();
            List<Candidate> actual = ranked(
                processor.topPerGroup.get(entry.getKey()));
            if (!actual.equals(expected)) {
                throw new IllegalStateException(
                    "GROUP_TOP_K_MISMATCH:"
                        + entry.getKey());
            }
        }
    }

    static void checkGroup(
            Processor processor, String day, String tenant,
            long count, String sum, String expectedTopLabels) {
        GroupKey key = new GroupKey(
            LocalDate.parse(day), tenant);
        Stats actual = processor.allGroupStats.get(key);
        PriorityQueue<Candidate> heap =
            processor.topPerGroup.get(key);
        if (actual == null || heap == null
                || actual.count() != count
                || actual.sum().compareTo(
                    new BigDecimal(sum)) != 0
                || !labels(ranked(heap))
                    .equals(expectedTopLabels)
                || heap.size() > processor.k) {
            throw new IllegalStateException(
                "GROUP_GOLDEN_MISMATCH:" + key);
        }
    }

    static Raw raw(
            int seq, String tenant, String eventId,
            String status, String amount, String time) {
        return new Raw(
            seq, tenant, eventId, status, amount, time);
    }

    static List<Raw> source() {
        return List.of(
            raw(1, "T1", "E1", "PAID", "100",
                "2026-11-29T00:01:00+07:00"),
            raw(2, "T1", "E2", "PAID", "250",
                "2026-11-29T00:02:00+07:00"),
            raw(3, "T1", "E3", "PAID", "250",
                "2026-11-29T00:03:00+07:00"),
            raw(4, "T1", "E4", "PAID", "320",
                "2026-11-29T00:04:00+07:00"),
            raw(5, "T1", "E5", "PAID", "180",
                "2026-11-29T00:05:00+07:00"),
            raw(6, "T2", "E6", "PAID", "600",
                "2026-11-29T00:06:00+07:00"),
            raw(7, "T2", "E7", "PAID", "250",
                "2026-11-29T00:07:00+07:00"),
            raw(8, "T2", "E8", "PAID", "500",
                "2026-11-29T00:08:00+07:00"),
            raw(9, "T2", "E9", "PAID", "500",
                "2026-11-29T00:09:00+07:00"),
            raw(10, "T1", "E10", "PAID", "900",
                "2026-11-28T23:59:00+07:00"),
            raw(11, "T1", "E11", "PAID", "700",
                "2026-11-28T23:58:00+07:00"),
            raw(12, "T2", "E12", "PAID", "800",
                "2026-11-28T23:57:00+07:00"),
            raw(13, "T1", "E13", "CANCELLED", "990",
                "2026-11-29T00:13:00+07:00"),
            // Duplicate E2: cùng Instant và payload sau normalize.
            raw(14, "T1", "E2", " paid ", "250",
                "2026-11-28T17:02:00Z"),
            // Cùng EventKey E7, amount khác 250 -> CONFLICT.
            raw(15, "T2", "E7", "PAID", "251",
                "2026-11-29T00:07:00+07:00"),
            raw(16, "T1", "E14", "PAID", "-5",
                "2026-11-29T00:16:00+07:00"),
            raw(17, "T2", "E15", "PAID", "50",
                "2026-13-99"),
            raw(18, "T1", "E16", "PAID", "200",
                "2026-11-29T00:18:00+07:00")
        );
    }

    static void checkGolden(Processor processor, int sourceSize) {
        if (sourceSize != 18
                || processor.audit.size() != sourceSize
                || processor.acceptedUnique != 14
                || processor.includedPaid != 13
                || processor.excludedCancelled != 1
                || processor.duplicate != 1
                || processor.rejected != 3
                || processor.acceptedUnique
                    + processor.duplicate
                    + processor.rejected != sourceSize
                || processor.includedPaid
                    + processor.excludedCancelled
                    != processor.acceptedUnique
                || processor.decisions("INCLUDED") != 13
                || processor.decisions("EXCLUDED") != 1
                || processor.decisions("DUPLICATE") != 1
                || processor.decisions("REJECTED") != 3
                || processor.allGroupStats.size() != 4
                || processor.groupCount() != 13
                || processor.groupSum().compareTo(
                    new BigDecimal("5550")) != 0
                || processor.topGlobal.size() != 3
                || !labels(ranked(processor.topGlobal))
                    .equals("T1/E10:900,T2/E12:800,T1/E11:700")) {
            throw new IllegalStateException(
                "DEMO_GOLDEN_INVARIANT_FAILED");
        }
        checkGroup(processor, "2026-11-28", "T1",
            2, "1600", "T1/E10:900,T1/E11:700");
        checkGroup(processor, "2026-11-28", "T2",
            1, "800", "T2/E12:800");
        checkGroup(processor, "2026-11-29", "T1",
            6, "1300", "T1/E4:320,T1/E2:250,T1/E3:250");
        checkGroup(processor, "2026-11-29", "T2",
            4, "1850", "T2/E6:600,T2/E8:500,T2/E9:500");
        verifyAgainstFullSort(processor);
    }

    static void checkEdgeCases(List<Raw> source) {
        Processor one = new Processor(1);
        source.forEach(one::consume);
        if (!labels(ranked(one.topGlobal))
                .equals("T1/E10:900")) {
            throw new IllegalStateException(
                "TOP_ONE_MISMATCH");
        }
        verifyAgainstFullSort(one);

        Processor large = new Processor(50);
        source.forEach(large::consume);
        if (large.topGlobal.size() != 13) {
            throw new IllegalStateException(
                "K_GREATER_THAN_N_MISMATCH");
        }
        verifyAgainstFullSort(large);

        try {
            new Processor(0);
            throw new IllegalStateException(
                "K_ZERO_MUST_BE_REJECTED");
        } catch (IllegalArgumentException expected) {
            if (!expected.getMessage().equals(
                    "K_MUST_BE_POSITIVE")) {
                throw expected;
            }
        }
    }

    public static void main(String[] args) {
        List<Raw> input = source();
        Processor processor = new Processor(K);
        input.forEach(processor::consume);

        checkGolden(processor, input.size());
        checkEdgeCases(input);

        System.out.printf(
            "source=%d acceptedUnique=%d includedPaid=%d"
            + " excludedCancelled=%d duplicate=%d rejected=%d"
            + " groups=%d totalVnd=%s%n",
            input.size(),
            processor.acceptedUnique,
            processor.includedPaid,
            processor.excludedCancelled,
            processor.duplicate,
            processor.rejected,
            processor.allGroupStats.size(),
            processor.groupSum().toPlainString());
        System.out.printf(
            "globalTop%d=[%s]%n",
            K, labels(ranked(processor.topGlobal)));
        processor.allGroupStats.forEach((group, stats) ->
            System.out.printf(
                "%s | %s | count=%d sum=%s top=[%s]%n",
                group.day(), group.tenantId(),
                stats.count(), stats.sum().toPlainString(),
                labels(ranked(processor.topPerGroup.get(group)))));
        System.out.println("K_EDGE_CASES=PASS");
        System.out.println("FULL_SORT_RECONCILIATION=PASS");
    }
}
```

### 7.2. Biên dịch và kết quả dự kiến

Trên máy có Java 17:

```text
javac BoundedTopKDemo.java
java BoundedTopKDemo
```

```text
source=18 acceptedUnique=14 includedPaid=13 excludedCancelled=1 duplicate=1 rejected=3 groups=4 totalVnd=5550
globalTop3=[T1/E10:900,T2/E12:800,T1/E11:700]
2026-11-28 | T1 | count=2 sum=1600 top=[T1/E10:900,T1/E11:700]
2026-11-28 | T2 | count=1 sum=800 top=[T2/E12:800]
2026-11-29 | T1 | count=6 sum=1300 top=[T1/E4:320,T1/E2:250,T1/E3:250]
2026-11-29 | T2 | count=4 sum=1850 top=[T2/E6:600,T2/E8:500,T2/E9:500]
K_EDGE_CASES=PASS
FULL_SORT_RECONCILIATION=PASS
```

### 7.3. Giải thích chi tiết một vài sự kiện

- `source#2` và `source#3` cùng amount **250** nhưng khác eventId. `E2` đứng trước `E3` nhờ tie-breaker tăng dần, **không phải** vì nó tới trước trong nguồn.
- `source#8` và `source#9` cùng amount **500**; `E8` đứng trước `E9` trong top nhóm T2 ngày 29.
- `source#13` là `CANCELLED 990`, cao hơn cả event PAID 900 nhưng bị **EXCLUDED** trước heap; không thể xuất hiện trong danh sách doanh thu PAID.
- `source#14` là duplicate **T1/E2** với cách viết timestamp UTC khác nhưng **cùng Instant** và amount; bị loại trước khi đưa vào bất kỳ heap nào.
- `source#15` cũng trùng EventKey `T2/E7` nhưng amount **251** thay vì 250; đây là **conflict**, không phải update hợp lệ nếu hợp đồng không có revision.
- `source#16` có tiền âm và `source#17` có thời gian sai; đều **REJECTED** mà không được coi là ứng viên top K.
- `source#10` thuộc ngày 28/11 mặc dù đến sau nhiều bản ngày 29/11. **Event time** xác định nhóm, không phải vị trí xử lý.
- `source#18` amount 200 vẫn tính vào **tổng doanh thu T1 ngày 29 (1.300)**, nhưng không thuộc **top 3** của nhóm vì còn E4, E2, E3 tốt hơn.

### 7.4. Bộ kiểm tra đảm bảo những điều gì?

Chương trình kiểm:

```text
source = acceptedUnique + duplicate + rejected
18     = 14 + 1 + 3

acceptedUnique = includedPaid + excludedCancelled
14             = 13 + 1

sum(group.count) = includedPaid = 13
sum(group.sum)   = 5.550 VND

globalTopHeap == fullSortedCandidates.take(3)
for every GroupKey:
    ranked(groupHeap) == fullSortedGroup.take(3)
```

Phép full sort dùng **chính bộ input chuẩn hóa** và cùng comparator, nên có thể phát hiện lỗi **logic heap/merge**; nhưng hai nhánh vẫn có thể cùng sai nếu **quy tắc chuẩn hóa hoặc định nghĩa nhóm** sai. Vì thế bài bổ sung **golden count/sum và danh sách top kỳ vọng** theo từng nhóm, đồng thời kiểm các biên `K=1`, `K>N` và `K=0`.

### 7.5. Giới hạn chủ ý của mã

1. **Chỉ chạy đơn luồng**. `PriorityQueue`, `HashMap` và `ArrayList` không được chia sẻ cho nhiều worker ghi đồng thời.
2. `source()` và `baselineCandidates` giữ toàn bộ dữ liệu mẫu trong RAM. Thuật toán tuyển chọn heap có **O(K)** bộ nhớ toàn cục và **O(GK)** cho các heap nhóm, nhưng demo đầy đủ **không phải streaming memory-bounded toàn hệ**.
3. `seen` là map dedup có thể tăng theo số event IDs; production cần state backend/TTL/checkpoint theo thời hạn phát lại, không xóa bừa khi duplicate còn có thể đến.
4. `audit` là `ArrayList` trong RAM; thực tế cần durable audit/quarantine và nguồn có thể replay trước khi chốt offset.
5. Không có join dimension, revision/correction, window trigger, broker, sink transaction hoặc checkpoint. Chúng được bàn ở phần sau và cần hợp đồng riêng nếu dùng với top K.
6. Không kiểm giới hạn kích thước payload/bytes; capacity K chỉ giới hạn **số candidate trong heap**, không giới hạn độ dài chuỗi hoặc kích thước các object đi kèm.
7. Bản ghi đầu vào giả định có `tenantId` và `eventId` hợp lệ sau normalize. Nếu một bước dùng ID raw để route trước validate, cần xử lý malformed routing key độc lập.
8. `seen.putIfAbsent` được gọi trước khi ghi output vào một sink bền vì ví dụ chỉ tính trong RAM và không mô phỏng lỗi giữa hai thao tác. Trong production, **đánh dấu event đã xử lý và commit hiệu ứng** phải có transaction/checkpoint hoặc giao thức replay/idempotency phù hợp; nếu crash sau ghi dedup nhưng trước khi ghi kết quả, lần phát lại có thể bị coi là DUPLICATE và mất hiệu ứng.

## 8. Top K trong từng nhóm: một heap cho mỗi GroupKey

Với `groupKey=(businessDay,tenantId)`, thay vì một heap duy nhất, ta lưu:

```text
Map<GroupKey, PriorityQueue<Candidate>> topPerGroup
```

Mỗi bản ghi hợp lệ được route tới heap của nhóm mình:

```java
PriorityQueue<Candidate> groupHeap =
    topPerGroup.computeIfAbsent(
        candidate.group(),
        ignored -> new PriorityQueue<>(K, WORST_FIRST));

admitTopK(groupHeap, candidate, K);
```

Một sự kiện của `T1` không thể chiếm vị trí trong top K của `T2`. Nếu cùng ngày có nhiều tenant, số group heaps tăng theo số tenant hiện diện.

### 8.1. Ước lượng bộ nhớ cho top K nhóm

Giả sử:

```text
G = 20.000 GroupKey đang hoạt động
K = 5
retainedCandidates <= G × K = 100.000

ước lượng 160 byte/candidate:
payload tương đương ~16 MB (đơn vị thập phân)
```

**16 MB chỉ là ước lượng cho candidate payload**, chưa gồm object headers, các `PriorityQueue` riêng, `GroupKey`, `HashMap/TreeMap` nodes, reference, String, `BigDecimal`, GC overhead và checkpoint. Nếu G tăng thành hàng triệu vì high cardinality hoặc cửa sổ chồng lấn, ngay cả K=5 cũng có thể quá lớn.

Để kiểm soát:

- Đo `activeGroupKeys`, `topKHeapEntries` và **bytes**, không chỉ số heap.
- Đặt retention rõ cho `GroupKey` khi window đã chốt hoặc snapshot đã công bố.
- Dùng state store có checkpoint/spill thay vì giữ mọi group state trong một JVM.
- Không xóa state trước khi chính sách late-event/replay/correction cho phép.
- Nếu top K cần dữ liệu từ nhiều nguồn, giữ khóa phân vùng và version đủ để tái tính khi dữ liệu đến muộn.

### 8.2. Không thể dùng tổng top K để thay tổng cả nhóm

Trong nhóm T1 ngày 29:

```text
Tất cả PAID:
  100, 250, 250, 320, 180, 200

sum(ALL) = 1300
top3 = 320, 250, 250
sum(top3) = 820
```

**1.300** là doanh thu cả nhóm; **820** là tổng chỉ của ba ứng viên lớn nhất. Nếu API công bố `totalRevenue` mà thực hiện phép `reduce` chỉ trên heap top K, đó là lỗi logic. Giữ **`Stats(count,sum)` của toàn bộ eligible input** riêng với `PriorityQueue` tuyển chọn.

### 8.3. Top K nhóm theo tổng: phải aggregate trước

Một bài toán khác: “Top 3 tenant theo **tổng doanh thu**”. Nếu tính top K giao dịch trước, bạn có thể **loại mất các giao dịch nhỏ** của tenant có doanh thu tổng lớn và khiến ranking tenant sai.

Pipeline đúng:

```mermaid
flowchart LR
    A["Source deliveries"] --> B["Normalize / validate / dedup"]
    B --> C["Filter PAID"]
    C --> D["Group and aggregate all eligible contributions"]
    D --> E["Create Candidate(groupKey, totalSum)"]
    E --> F["Bounded heap top K groups"]
    F --> G["Sort final K / publish"]
```

Phải phân biệt khóa và độ đo:

| Mục tiêu | Candidate | `score` | Bước trước heap |
| --- | --- | --- | --- |
| Top K **giao dịch** | Logical PAID event | Amount của event | Normalize, dedup, filter |
| Top K **giao dịch mỗi tenant/ngày** | Event trong `GroupKey` | Amount của event | Normalize, dedup, filter, group routing |
| Top K **tenant theo doanh thu** | Tenant aggregate | Tổng PAID của tenant | Aggregate toàn bộ event theo tenant |
| Top K **khách theo số lượt** | Customer aggregate | Count của customer | Dedup + group/count |
| Top K **sản phẩm tăng trưởng** | Product aggregate | Tăng trưởng hai giai đoạn | Join hai kỳ, định nghĩa baseline và chia zero |

### 8.4. Biên K nếu nhóm nhỏ hoặc trống

Nếu nhóm có 2 event và K=3, kết quả là **2 event**, không thêm một “ứng viên giả” có amount=0. Nếu một group không có PAID eligible, nó thường **không xuất hiện trong map top K**, trừ khi reporting contract yêu cầu hiển thị nhóm 0 bằng cách kết hợp với danh sách nhóm tham chiếu.

Nhóm chỉ có CANCELLED hoặc REJECTED có thể có audit nhưng không có heap PAID. Cần tách “không có giao dịch đủ điều kiện” khỏi “pipeline bỏ sót input” bằng **coverage và decision counters**.

## 9. Batch hữu hạn: chọn giữa full sort và heap

Trong batch, input có điểm cuối rõ và có thể là một file hoặc một snapshot:

```text
Source snapshot S
  -> parse records theo chunk
  -> validate/normalize/dedup
  -> filter eligible
  -> bounded heap top K
  -> sorted final top K
  -> verify against source counts/sums
  -> stage/publish outputVersion
```

### 9.1. Khi full sort hợp lý

`stream().sorted(BEST_FIRST).limit(K)` hợp lý khi:

- Source đã ở trong RAM và N tương đối nhỏ;
- Cần **nhiều truy vấn thứ hạng khác nhau**, không chỉ K;
- N gần K hoặc cần báo cáo thứ tự toàn bộ;
- Ưu tiên readability hơn hiệu năng nhưng có benchmark đáp ứng SLO.

Không nên tối ưu phức tạp nếu N chỉ vài trăm record. Bài học không phải “PriorityQueue luôn nhanh hơn”, mà là **chọn cấu trúc theo N, K, yêu cầu streaming và bộ nhớ**.

### 9.2. Khi bounded heap phù hợp

Nếu đọc một tỷ record từ file lớn nhưng K chỉ 100, full sort toàn bộ có thể đòi disk spill và network shuffle lớn. Bounded heap giữ tối đa 100 ứng viên **cho tuyển chọn cuối** và có thể cập nhật khi đọc file theo từng dòng/chunk.

Tuy nhiên:

- Nếu cần dedup **toàn bộ nguồn**, state dedup vẫn có thể lớn; xử lý theo source event log đã đảm bảo identity hoặc state store riêng.
- Nếu cần join dữ liệu tham chiếu, phải bảo đảm đúng version/uniqueness và xử lý bản pending trước khi kết luận final top K.
- Nếu cần top K **theo từng group**, số group có thể nhiều; O(GK) không nhỏ như O(K).
- Nếu nguồn phát correction hoặc revision, một heap chỉ thấy sự kiện mới **không đủ để rút đóng góp cũ**.
- Khi cần quyết định K động sau khi đã bỏ ứng viên, đổi từ K=3 lên K=100 **không thể phục hồi** những ứng viên thứ 4..100 chỉ từ heap cũ.

### 9.3. External sort nếu cần toàn bộ thứ tự

Nếu yêu cầu không chỉ top K mà là:

```text
Xuất danh sách tất cả giao dịch,
sắp theo amount giảm dần rồi theo eventId.
```

Thì bounded heap K nhỏ không thể xuất phần còn lại. Khi N vượt RAM, cần **external merge sort**: tạo sorted runs trên disk, merge với queue ưu tiên theo phần tử đầu mỗi run và output theo comparator. Đó là cách dùng heap **khác** với giữ top K. Không đánh đồng:

- **Top K heap:** kích thước K, giữ K ứng viên tốt nhất.
- **K-way merge heap:** kích thước số sorted runs, chọn bản kế tiếp để merge toàn bộ dữ liệu.

## 10. Streaming: top K biến đổi khi bản ghi đến, sửa hoặc bị rút

Một bounded heap hoạt động rất tốt với **dòng append-only có score/identity bất biến**: mỗi ứng viên mới có thể được xét, những ứng viên bị loại sẽ không trở nên tốt hơn nếu ranking và điều kiện đủ tư cách không đổi.

Với streaming thực, thường có thêm:

- Một sự kiện được gửi lặp sau retry;
- Một order được sửa tiền hoặc thay trạng thái;
- Một window trượt và event hết hạn;
- Một record đến muộn nhưng thuộc window đã phát;
- Một reference dimension thay đổi segment của customer;
- Một record bị invalidated sau khi đã xuất dashboard.

Khi đó chỉ giữ **K ứng viên hiện hành** có thể **không đủ thông tin để duy trì top K chính xác sau khi xóa/sửa**.

### 10.1. Phản ví dụ: xóa ứng viên đang ở top 3

Một nhóm có PAID theo thứ tự giá trị:

```text
E4:320
E2:250
E3:250
E16:200
E5:180
E1:100

Heap K=3 giữ: E4, E2, E3
E16:200 bị bỏ vì không vào top 3.
```

Sau đó có correction:

```text
E4 đổi sang CANCELLED.

Top 3 mới đúng:
  E2:250, E3:250, E16:200
```

Nếu state chỉ chứa `E4,E2,E3` và đã quên `E16`, xóa E4 khỏi heap **không thể biết ai nên lên vị trí thứ 3**. `PriorityQueue.remove(E4)` còn có chi phí O(K) tổng quát và không tự phục hồi phần tử bị loại.

**Bất biến top K từ nguồn append-only không đủ cho retraction.** Cần một trong các thiết kế:

1. Giữ **tập eligible đầy đủ** trong state store hỗ trợ ranking, sau đó rebuild heap khi correction.
2. Dùng **ordered index** theo score+business key và tra ứng viên kế tiếp sau khi xóa, đồng thời giữ mapping từ logical event ID tới score cũ.
3. Duy trì hai tầng winner/runner-up có bound rõ ràng **và chấp nhận rằng muốn hỗ trợ số lần xóa bất kỳ thì runner-up hữu hạn không luôn đủ**.
4. Chạy **full recompute/backfill** từ nguồn bền vững tại snapshot/cutoff đã chốt.
5. Nếu nghiệp vụ chỉ cần top K *approximate* hoặc snapshot cuối mỗi giờ, công bố sai số/độ mới thay vì gọi là kết quả exact real-time.

### 10.2. Event-time window top K

Với window dài 10 phút trượt mỗi 5 phút, event lúc 10:07 có thể thuộc:

```text
[10:00,10:10)
[10:05,10:15)
```

Nếu top K **mỗi window**, event này có **hai memberships** và có thể tham gia **hai heaps**. Không phải duplicate nghiệp vụ: một logical event hợp lệ được đóng góp đúng một lần **trong mỗi window mà nó thuộc**.

Nếu event đến lúc processing time 10:20 vì backlog, nó vẫn thuộc những cửa sổ theo **event time**. Quy tắc watermark/allowed lateness quyết định có nhận cập nhật window hay phải đưa sang late-event/backfill. Nếu window đã cleanup, không thể chỉ gọi `heap.offer(event)` trên một heap không còn tồn tại và giả định kết quả đã được công bố tự sửa.

### 10.3. Duy trì trạng thái top K khi cần correction

Một mô hình logical state:

```text
entityStateByBusinessKey:
    eventKey -> latest eligible contribution

orderedCandidatesByGroup:
    groupKey -> sorted index(score, tieKey)

publishedTopByWindow:
    windowKey -> outputVersion, topK keys

sourceProgress:
    source partition offsets / checkpoint
```

Khi correction thay `(group=A,amount=100)` thành `(group=B,amount=150)`:

1. Xác định đóng góp cũ từ entity state.
2. Xóa hoặc retract đúng ứng viên cũ khỏi index của A.
3. Chèn ứng viên mới vào index của B.
4. Tính top K mới của **cả A và B**, không chỉ chèn vào B.
5. Phát **versioned upsert/retraction** theo output key và rule version.
6. Chốt source/state/sink progress nhất quán để replay không gây trùng.

Chi phí cho exact top K có correction có thể cao hơn O(K) về bộ nhớ. Đây là **giới hạn thông tin của bài toán**, không chỉ là hạn chế cài đặt trong Java.

### 10.4. TTL không phải cách xóa tùy tiện

Với event time windows, chỉ dọn state sau khi policy watermark/allowed lateness cho phép, và có đường xử lý late corrections nếu hợp đồng yêu cầu. Với dedup TTL, phải giữ identity đủ lâu so với khả năng source redelivery; nếu xóa sớm, một event gửi lại có thể trở thành candidate mới.

Đặc biệt, **top K theo “24 giờ gần nhất”** không phải heap append-only đơn giản: khi thời gian trôi, cả ứng viên trong heap lẫn ngoài heap đều có thể hết hạn. Muốn chính xác cần cấu trúc hỗ trợ **expiry và phục hồi ứng viên kế tiếp**, hoặc micro-batch/recompute từ nguồn nằm trong cửa sổ hợp lệ.

## 11. Xử lý phân tán: local top K và global top K

Một cluster có bốn worker, mỗi worker xử lý một subset bản ghi. Với **top K của các bản ghi có score cố định và được so sánh theo một quy tắc toàn cục**, ta có thể:

1. Normalize, filter, dedup theo identity đúng trước khi tạo các candidate logic.
2. Mỗi worker giữ **local top K** trên tập bản ghi mà nó sở hữu.
3. Gửi tối đa K candidate/worker về bước merge.
4. Dùng cùng `BEST_FIRST` và `WORST_FIRST` để chọn **global top K** từ hợp các local top K.

```mermaid
flowchart LR
    S["Source snapshot"] --> D["Normalize / dedup / validate"]
    D --> P0["Partition 0"]
    D --> P1["Partition 1"]
    D --> P2["Partition 2"]
    D --> P3["Partition 3"]
    P0 --> L0["Local top K"]
    P1 --> L1["Local top K"]
    P2 --> L2["Local top K"]
    P3 --> L3["Local top K"]
    L0 --> M["Merge local top K"]
    L1 --> M
    L2 --> M
    L3 --> M
    M --> O["Global top K / sorted / publish"]
```

### 11.1. Vì sao merge local top K đúng cho top K bản ghi?

Xét một candidate X **không nằm trong local top K** của worker W. Khi có **thứ hạng đầy đủ và không còn duplicate logical identity**, local W có ít nhất K candidate **tốt hơn X**. Những K candidate đó cũng thuộc tập dữ liệu toàn cục. Vì vậy X **không thể nằm trong global top K**.

Suy ra:

```text
topK(allCandidates)
    = topK(
        union(
            topK(worker0),
            topK(worker1),
            ...,
            topK(workerW)
        )
      )
```

Điều kiện quan trọng:

- Mỗi candidate có **đúng một logical identity/owner**, hoặc dedup toàn cục đã xử lý đủ.
- **Comparator giống nhau** trên mọi worker, bao gồm thứ tự tie-break và cách chuẩn hóa score.
- Score **không phụ thuộc vào các bản ghi ở worker khác** (ví dụ amount của từng event, không phải tổng doanh thu của một group chia rải rác).
- Candidate không bị thay đổi/thu hồi sau khi local top K đã công bố, trừ khi có giao thức rebuild/correction.
- Mọi local partial thuộc **cùng snapshot/cutoff, ruleVersion và source scope**, không trộn hai lần chạy.

Nếu một source delivery của cùng business event có thể rơi vào hai partition khác nhau, mỗi worker có thể tính nó như hai candidate. **Merge heap không thay thế global dedup.** Cần route cùng business key, phân phối state dedup đúng hoặc có bước reconcile candidate identities trước khi chọn kết quả cuối.

### 11.2. Java: merge local lists bằng cùng thuật toán

Nếu các worker đã gửi các danh sách `List<Candidate>` top K được tính đúng, coordinator có thể dùng:

```java
static List<Candidate> mergeLocalTopK(
        List<List<Candidate>> localResults, int k) {
    if (k <= 0) {
        throw new IllegalArgumentException("K_MUST_BE_POSITIVE");
    }
    PriorityQueue<Candidate> heap =
        new PriorityQueue<>(k, WORST_FIRST);
    for (List<Candidate> partial : localResults) {
        for (Candidate candidate : partial) {
            admitTopK(heap, candidate, k);
        }
    }
    return ranked(heap);
}
```

Đoạn này dùng lại `Candidate`, `BEST_FIRST`, `WORST_FIRST` và `admitTopK` của mã Java 17 ở trên; không phải chương trình độc lập thứ hai. **Danh sách localResults là đầu vào đã xác minh**, không phải nơi tự giải quyết duplicate. Nếu chỉ muốn gộp nhiều kết quả cho cùng `GroupKey`, cần thực hiện phép này **riêng theo GroupKey** sau khi đã định nghĩa ownership.

### 11.3. Phản ví dụ: local top nhóm theo tổng có thể sai

Nếu mục tiêu là **top 1 group theo tổng doanh thu toàn cluster**, không thể tính **top 1 group theo tổng của từng worker** rồi lấy top 1 từ hợp các group đó:

```text
Partition p0:
  group X sum=100
  group A sum=120
  local top1 group = A:120

Partition p1:
  group X sum=100
  group B sum=120
  local top1 group = B:120

Global:
  group X = 100+100 = 200
  group A = 120
  group B = 120

Top1 group đúng = X:200
Nhưng X đã bị cả hai local top1 loại mất.
```

**Cách đúng:** giữ **partial aggregate của tất cả `GroupKey` cần thiết**, merge theo key để biết **tổng toàn cục của mỗi group**, rồi mới chọn top K group bằng bounded heap.

```mermaid
flowchart LR
    A["Worker partial sums by GroupKey"] --> B["Shuffle / merge all group sums"]
    B --> C["Global GroupKey -> total"]
    C --> D["Top K among completed group aggregates"]
    D --> E["Publish"]
```

Tóm lại, phép top K **có thể push xuống worker** với **candidate score độc lập**; không thể tùy tiện push xuống khi score là **tổng/hàm phụ thuộc dữ liệu toàn cục**.

### 11.4. Top K theo nhóm trên nhiều worker

Với top K **giao dịch trong từng GroupKey**, một worker giữ local top K **mỗi group**. Sau đó coordinator gom local results theo `GroupKey` và chọn lại top K. Đây là một tối ưu chính xác vì trong mỗi group, candidate ngoài local top K không thể tốt hơn K candidate khác từ **cùng group và worker**.

Nhưng chi phí truyền có thể lên đến:

```text
candidateTransfers <= workerCount × activeGroupsPerWorker × K
```

Nếu có một triệu nhóm, phần metadata và shuffle của các heaps nhỏ vẫn có thể rất lớn. Có thể route theo `GroupKey` trước khi duy trì state để tránh merge quá nhiều nhóm phân tán, hoặc partial combine trước shuffle. Đổi routing key phải xét cả **dedup/revision ownership** ở bước trước.

### 11.5. Distributed retries và double counting

Giả sử worker p2 tạo local top K và đồng thời ghi partial count/sum, sau đó crash trước khi commit source offset. Worker mới đọc lại cùng snapshot và tạo partial lần nữa. Nếu coordinator merge cả **attempt cũ và attempt mới**, ranking có thể chứa duplicate và tổng nhóm có thể **nhân đôi**.

Mỗi local result cần ít nhất:

```text
sourceSnapshot / sourcePartition / offsetRange
groupKey hoặc globalScope
K / rankingRuleVersion / filterRuleVersion
attemptId / logicalPartialId
checkpointId / commitStatus
candidate business IDs, score, tieKey
```

Chỉ merge **winning committed attempt** của cùng logical partial; side effects/sink upserts cần khóa idempotency và version. Nếu có rebalance, dùng **fencing/owner epoch** để worker cũ không ghi sau khi quyền sở hữu đã chuyển.

### 11.6. Nhiều threads trong cùng JVM

Tăng số threads không đồng nghĩa có nhiều data partitions. Nếu dùng `ExecutorService` để xử lý nhiều chunk độc lập:

- Mỗi task tạo **một heap riêng**, không có shared mutable heap.
- Coordinator đợi các `Future` thành công và kiểm đủ chunk/offset.
- Chỉ sau đó merge top K và đóng góp số liệu.
- Executor queue phải có giới hạn; `newFixedThreadPool` giới hạn worker threads nhưng **không giới hạn số tasks chờ**.
- Nếu có state theo business key, phải giữ thứ tự/ownership hoặc transaction phù hợp.

`parallelStream()` có thể phân chia dữ liệu hữu hạn thành task, nhưng **không tạo broker partition, durable checkpoint hoặc global dedup**. Để làm top K song song đúng, cần collector kết hợp local containers có combiner được thiết kế cẩn thận; không cho các task cùng gọi `heap.offer()` trên một `PriorityQueue` thường.

## 12. Kết hợp top K với chuẩn hóa, join, group và aggregate

### 12.1. Đặt lọc và dedup trước heap

Một pipeline tiền tệ điển hình:

```mermaid
flowchart TD
    A["Raw event / sourceRef"] --> B["Parse + validate + normalize"]
    B -->|"Invalid"| Q["Durable rejected/quarantine"]
    B -->|"Valid"| C["Business identity / dedup / revision"]
    C -->|"Duplicate/conflict"| R["Audit decision"]
    C -->|"Eligible unique"| D["Filter PAID / metric rules"]
    D -->|"Excluded"| E["Audit excluded"]
    D -->|"Included"| F["Join dimension at pinned snapshot"]
    F -->|"Pending ref"| P["Durable pending / retry"]
    F -->|"Joined"| G["Map to GroupKey + Candidate score"]
    G --> H["Count/sum ALL included"]
    G --> I["Bounded heap top K"]
    H --> J["Reconcile + manifest"]
    I --> J
    J --> K["Stage / publish when complete"]
```

Trong ví dụ Java, không có join dimension, nên bước `F` được lược bỏ. Trong ứng dụng thực, nếu “top K giao dịch theo phân khúc”, `segment` đến từ join:

- Nếu reference chưa có vì source chậm hoặc service 503, record có thể **PENDING**, không tự đẩy vào nhóm `UNKNOWN` rồi publish.
- Nếu dimension có **3 row cho một customer** ngoài hợp đồng, một event có thể biến thành 3 candidate; cần kiểm uniqueness/as-of join.
- Nếu dimension đổi segment theo thời gian, dùng **reference snapshot/as-of eventTime** và xác định chính sách correction.
- Nếu join tạo **nhiều output hợp lệ**, rank theo đơn vị nào phải được định nghĩa (mỗi cặp join hay mỗi logical event).

### 12.2. Không bỏ qua bản lỗi có amount rất lớn

Một record có `amountVnd=-5` sai hợp đồng không thuộc top, nhưng vẫn phải có **reasonCode và sourceRef**. Một record với amount chuỗi sai như `"9O0"` (chữ O thay số 0) cũng phải bị từ chối, không tự đổi thành 900 bằng parse không có quy tắc.

Nếu bản lỗi có thực chất amount 9.000 nhưng chưa thể sửa vì parser mới chưa hỗ trợ schema, loại nó có thể khiến top K hiện hành **đúng đối với subset đã nhận** nhưng **không đúng đối với toàn bộ nguồn nghiệp vụ**. Cần công bố completeness (preliminary vs final) và giữ dữ liệu để replay/đối soát.

### 12.3. Tie-break phải ổn định qua lần phát lại

Sai:

```java
Comparator<Candidate> unstable =
    Comparator.comparing(Candidate::amountVnd)
        .reversed()
        .thenComparing(c -> System.nanoTime());
```

Thời gian chạy task không phải identity ổn định và comparator có thể **bất nhất theo lần gọi**, phá heap/sort. Tương tự, thứ tự nhận do thread scheduling không phải tie-break phù hợp khi cần kết quả xác định.

Tốt hơn là dùng event ID canonical, tenant ID, rule-defined revision và một khóa duy nhất. Nếu hai records khác nhau có **cùng mọi trường comparator**, xác định thêm thứ tự nguồn có tính ổn định (ví dụ partition/offset) **chỉ nếu nghiệp vụ cho phép**; không dùng nguồn offset làm business key thay cho event ID.

### 12.4. Comparator và identity là hai quan hệ khác nhau

`EventKey` quyết định hai delivery có cùng logical event hay không. `Comparator` quyết định một ứng viên có tốt hơn ứng viên khác cho metric này hay không. Hai ý nghĩa khác nhau:

```text
E2/T1 = (amount 250)
E3/T1 = (amount 250)

Same score? YES
Same business event? NO
Tied in primary score? YES
Tie resolved by event ID: E2 before E3
```

Không được dùng `amount` làm khóa dedup hoặc biến comparator thành tiêu chí định danh sự kiện. Nếu dùng `TreeSet` và comparator chỉ so amount, E2/E3 có thể bị coi là một phần tử; đây là lý do bài dùng `PriorityQueue` + `Map<EventKey,Event>` tách biệt.

## 13. Bộ nhớ, backpressure và giới hạn độ trễ

Top K bounded heap giải quyết **một chiều** của vấn đề tài nguyên: giới hạn số **candidate được giữ cho ranking**. Trong pipeline thật, các nguồn tiêu thụ tài nguyên khác có thể vẫn không giới hạn.

### 13.1. Bản đồ tài nguyên

| Cấu trúc hoặc công việc | Giữ gì? | Rủi ro khi tăng tải |
| --- | --- | --- |
| `PriorityQueue<Candidate>` toàn cục | Tối đa K ứng viên | K lớn, candidate chứa payload lớn |
| `Map<GroupKey,PriorityQueue>` | Tối đa K ứng viên **mỗi group** | G quá lớn, mỗi heap có overhead |
| `Map<EventKey,Event>` dedup | Identity/payload đã thấy | Unbounded unique keys |
| `Map<GroupKey,Stats>` | Count/sum toàn nhóm | High cardinality, hot key |
| Input/output queues | Events và decisions chờ worker/sink | Producer nhanh hơn consumer |
| Pending join/window state | Event đang đợi reference/cửa sổ | Reference chậm, watermark chậm |
| Audit/rejected/DLQ | Lý do và bản gốc | Bộ nhớ/đĩa/retention tăng |
| Staging/output history | Partial, manifest và versions | Nhiều attempts hoặc publish bị chặn |
| Full-sort baseline list | Toàn bộ eligible candidates | O(N), chỉ dùng trong demo/QA nhỏ |

Nếu người học chỉ nhìn `heap.size()==3` rồi kết luận **toàn pipeline dùng O(3) bộ nhớ** là sai. Bài ví dụ giữ `seen`, `audit` và `baselineCandidates` để minh họa/đối soát nên **bộ nhớ tổng tăng theo N**. Trong sản xuất cần thiết kế **mọi boundary**.

### 13.2. Queue hữu hạn không phải PriorityQueue top K

`PriorityQueue` tuyển chọn ứng viên **không** phải queue công việc có backpressure:

```text
Source -> bounded work queue -> normalize/dedup -> top K state
                                             |
                                             +-> sink / checkpoint
```

Một `ArrayBlockingQueue<Raw>` có capacity rõ và API `offer`/`put` cho producer–consumer là lựa chọn khác **vai trò** với `PriorityQueue<Candidate>`. Đặt K=3 cho top ranking **không** tự làm nguồn giảm tốc hay giới hạn số task đang chờ trong executor.

Khi queue công việc đầy:

- Với nguồn pull, giảm poll/prefetch hoặc tạm dừng partition, để nguồn bền giữ backlog.
- Với nguồn push, dùng admission control và phản hồi retry theo hợp đồng; không ACK thành công nếu event chưa được nhận bền vững khi nghiệp vụ yêu cầu.
- Nếu có pending lookup, đặt deadline/retry budget, không vô hạn `CompletableFuture` đang chờ.
- Nếu sink chậm, giảm concurrency hoặc batch/write có kiểm soát; đừng mở thêm thread chỉ vì top K heap còn nhỏ.
- Nếu dữ liệu best-effort được phép drop, phải ghi **loss policy, dropped count và ảnh hưởng tới ranking**.

### 13.3. Nếu mất một bản có score lớn, top K bị sai

Giả sử pipeline được giao 18 source deliveries của ví dụ nhưng sự kiện `T1/E10:900` bị mất **trước khi vào handler**. Heap vẫn chạy đúng thuật toán và trả:

```text
T2/E12:800, T1/E11:700, T2/E6:600
```

Đây là top 3 **của subset đã xử lý**, không phải top 3 của toàn snapshot. Vì vậy khi xuất báo cáo top K chính thức, ngoài kiểm heap phải kiểm **source coverage, dedup quyết định, pending và checkpoint/source cutoff**.

Một checksum của danh sách top K subset vẫn có thể hợp lệ, nhưng không chứng minh **top K nguồn đầy đủ**.

### 13.4. Kích thước payload và TTL

Một candidate nên chỉ giữ các trường **cần cho thứ hạng và truy xuất lại chi tiết**: stable event key, score, group key, output version; không nhất thiết lưu toàn bộ JSON 100 KB trong heap.

Với top K per-window, giới hạn `activeWindows×activeGroupKeys×K`; nhưng không xóa state đang cần cho allowed lateness hoặc replay. TTL quá ngắn làm dữ liệu mới đến nhưng thuộc window cũ bị mất; TTL quá dài làm state store tăng vô hạn. Cần đo:

```text
activeGroupKeys
topKRetainedEntries
retainedCandidateBytes
oldestEventTimeInState
watermarkLag
pendingReferenceBytes
checkpointDuration
sourceRetentionRemaining
```

## 14. Bảo đảm kết quả và công bố top K

Một danh sách top K có thể được cập nhật liên tục trong RAM, nhưng người dùng hoặc hệ downstream chỉ nên nhìn thấy phiên bản có **phạm vi và độ hoàn chỉnh được định nghĩa**.

### 14.1. Batch snapshot

Một quy trình:

```text
1. Pin sourceSnapshot + offset/file manifest.
2. Pin schema, filterRule, scoreRule, K, tieBreakRule, timezone.
3. Pin dimension/reference snapshot nếu có join.
4. Normalize, dedup, filter; tính top K và group stats.
5. Verify coverage, count/sum và top K baseline/golden tests.
6. Stage immutable result, manifest/checksums.
7. Publish outputVersion bằng transaction/CAS nếu đủ.
```

Manifest nên ghi:

```text
outputVersion
sourceSnapshot / offsetVector
schemaVersion / ruleVersion / K / tieBreakerVersion
businessZone / eventTimeWindowConfig
referenceSnapshot
included / excluded / duplicate / rejected / pending
groupCount / allEligibleCount / allEligibleSum
topKCandidateIDs + scores + groupKeys
outputChecksum / commitStatus
```

Nếu còn `PENDING` do một lookup chưa phục hồi, không gọi top K **FINAL** khi một ứng viên chưa được xét có thể có score đủ cao để đảo thứ hạng. Có thể phát bản **PRELIMINARY** với mốc/dữ liệu thiếu rõ ràng, hoặc chờ tới khi đủ điều kiện công bố.

### 14.2. Streaming materialized top K

Khi top K thay đổi trong stream:

```text
Version 11:
  group G top3 = [E4:320,E2:250,E3:250]

Version 12 (E4 CANCELLED):
  group G top3 = [E2:250,E3:250,E16:200]
```

Downstream cần biết đây là **thay thế snapshot ranking**, không phải “thêm ba giao dịch mới”. Có thể dùng:

- Versioned upsert cho `(windowKey,groupKey)`, payload là danh sách top K cuối tại version;
- Changelog có old/new membership hoặc retraction, cùng effect ID ổn định;
- Immutable snapshots với con trỏ current/version và reader pin snapshot;
- Final-only output khi watermark/allowed lateness cho phép.

**Không dùng `System.currentTimeMillis()` làm tie-break hoặc nguồn sự thật của event time.** Khi có replay, cùng dữ liệu cần ra cùng thứ hạng, trừ khi **rule/input version thực sự đổi**.

### 14.3. Exactly-once effect không phải có đúng một delivery

Một producer có thể gửi lại E2 sau timeout, source ghi thêm một offset mới, consumer xử lý hai delivery nhưng dedup business key chỉ cho **một contribution**. Nếu sink retry ghi danh sách top K sau khi đã commit mà không có version/idempotency, nó có thể ghi đè không đúng thứ tự hoặc tạo hai bản history không hợp lệ.

Nên dùng output identity:

```text
reportKey = (reportType, businessDay, groupKey)
outputVersion = (sourceCutoff, scoreRuleVersion, correctionVersion)
publishAttemptId != logicalOutputVersion
```

Với streaming phân tán, checkpoint state, source progress và công bố output phải phù hợp guarantee thực tế. **PriorityQueue tự nó không biết retry, durability hoặc ACK**.

### 14.4. Các nhóm bị thiếu không đồng nghĩa top K hợp lệ

Nếu job chỉ có 3 nhóm trong output vì một partition nguồn chưa xong, `groups.size()==3` và top K toàn cục có thể trông hợp lý. Không thể chứng minh toàn bộ nguồn được xét bằng kết quả ranking: cần nguồn đối chiếu độc lập, vector offset/chunk manifest và quyết định cho mỗi record trong scope.

## 15. Kiểm thử top K: tính đúng trước khi benchmark tốc độ

### 15.1. Ma trận trường hợp biên

| Kịch bản | Kỳ vọng |
| --- | --- |
| `K=1` | Trả phần tử tốt nhất theo comparator đầy đủ |
| `K=N` hoặc `K>N` | Trả mọi eligible candidate (không placeholder) |
| `K≤0` theo hợp đồng demo | Từ chối cấu hình bằng `IllegalArgumentException` |
| Nguồn rỗng | Top rỗng, count/sum = 0, không phát sinh candidate |
| Tất cả nguồn CANCELLED/REJECTED | Top rỗng, audit vẫn đầy đủ |
| Nhiều amount bằng nhau | Tie-break quyết định thứ tự ổn định |
| Event gửi lại cùng identity/payload | Một candidate, duplicate counter tăng |
| Cùng identity nhưng amount khác | Conflict, không tự chọn bản cao hơn |
| Amount âm | REJECTED trước heap |
| Timestamp sai hoặc không có offset | REJECTED/INVALID_EVENT_TIME |
| Event ở biên 23:59 và 00:00 | Group theo business timezone |
| Nguồn đảo thứ tự các **event độc lập** | Top K vẫn như nhau |
| Group có ít hơn K sự kiện | Trả đúng số có, không thêm placeholder |
| Một group nóng chiếm 90% event | Đúng top nhưng theo dõi skew/partition lag |
| K tăng sau khi đã xử lý stream append-only | Cần replay/recompute, heap cũ không đủ |
| Correction hủy một winner | Phục hồi candidate thứ K+1 từ state/index/rebuild |
| Event thuộc hai sliding windows | Hai window memberships, không trùng business event |
| Duplicate xuyên worker partitions | Dedup global/ownership trước merge |
| Retry partial sau crash | Chỉ một committed attempt được merge |
| Merge local top K bản ghi | Bằng full sort toàn cục với comparator thống nhất |
| Merge local top K nhóm **theo tổng** không giữ mọi group | Phải phát hiện/không coi là chính xác |
| `PriorityQueue.iterator()` | Không được giả định sắp xếp theo rank |
| Concurrency trên heap chung | Không có race; dùng local heap/merge hoặc synchronization đủ |
| Source còn PENDING khi publish FINAL | Gate chặn hoặc contract PRELIMINARY rõ |

### 15.2. Đối soát với full sort

Trên tập hữu hạn, cách đáng tin để thử thuật toán heap:

```java
List<Candidate> expected = eligibleUniqueCandidates.stream()
    .sorted(BEST_FIRST)
    .limit(K)
    .toList();

List<Candidate> actual =
    heap.stream().sorted(BEST_FIRST).toList();

if (!actual.equals(expected)) {
    throw new AssertionError("TOP_K_MISMATCH");
}
```

Đây là kiểm thử trên dữ liệu nhỏ/được nạp đầy đủ, **không phải bản cài đặt production** cho N khổng lồ. Với top K theo nhóm, so tập `GroupKey` và danh sách rank của từng nhóm. Với score BigDecimal, nên so `compareTo` theo hợp đồng; mã mẫu dùng VND integer nên `equals` của record sau normalize an toàn.

### 15.3. Property-based testing

Sinh nhiều input nhỏ ngẫu nhiên có thể thử:

1. `topK(heap, input) == sorted(input).take(K)` sau khi đã chuẩn hóa danh sách candidate.
2. Hoán đổi thứ tự input của **các candidate độc lập** không đổi kết quả, khi comparator có total order.
3. `heap.size() ≤ K` sau **mỗi offer**.
4. Mọi candidate trong heap là phần tử đã thấy và đủ điều kiện.
5. `ranked(heap)` được sắp thứ tự đúng theo `BEST_FIRST`.
6. `topK(union(partitions)) == topK(union(localTopK(partitions)))` với dữ liệu bất biến, identity duy nhất và cùng comparator.
7. Với mọi group, `sum(group.count)==eligibleUniqueCount` trong mô hình không có window overlap.
8. Khi event score bằng nhau, thay đổi thứ tự nhận không làm đảo kết quả.

Đặc biệt kiểm **giá trị rất lớn gần giới hạn `long`**, âm, null, String Unicode trong key và các tổ hợp cùng amount. Comparator dựa trên phép trừ hoặc key chưa canonical có thể hoạt động đúng trên dữ liệu nhỏ nhưng lỗi ở biên.

### 15.4. Benchmark sau khi kết quả đúng

Thử các tổ hợp:

```text
N = 10^3, 10^5, 10^7
K = 1, 10, 100, 10000
G = 1, 100, 100000
Phân bố: uniform, hot key, nhiều ties
Workload: append-only, duplicate-heavy, high-cardinality
```

Đo:

- Throughput **eligible events/s**, không chỉ số record đọc thô;
- p50/p95/p99 thời gian xét candidate, số heap operations;
- Heap/GC pressure, retained bytes, số `GroupKey` và state bytes;
- Source lag, retry/pending, DB/reference lookup latency;
- Mức giảm shuffle bytes khi local top K;
- Độ trễ publish và completeness tại cùng cutoff.

Không thể tuyên bố “heap nhanh hơn X lần” nếu chưa đo trên **cùng input, cùng comparator, cùng xử lý dedup/join và cùng chất lượng kết quả**. Chỉ so thời gian `offer` mà bỏ qua normalize/dedup/IO không phản ánh tốc độ end-to-end.

## 16. Sai lầm thường gặp và cách sửa

| Sai lầm | Vì sao nguy hiểm? | Cách làm đúng |
| --- | --- | --- |
| Dùng `PriorityQueue` natural order để lấy top K lớn nhất nhưng không đảo comparator | `peek` là phần tử nhỏ nhất theo comparator, kết quả dễ ngược | Định nghĩa rõ `BEST_FIRST`/`WORST_FIRST`, test với dãy nhỏ |
| Dùng `new PriorityQueue<>(K)` và nghĩ heap không thể vượt K | Tham số là **initial capacity**, không phải bound | Tự kiểm `size<K` và thay ngưỡng |
| Dùng max-heap rồi `peek` làm ngưỡng thay thế | `peek` lại là tốt nhất, không phải tệ nhất trong K | Min-heap theo chất lượng |
| Gọi `heap.iterator()` để lấy kết quả đã sort | Iterator không bảo đảm ranking | `heap.stream().sorted(BEST_FIRST)` cuối |
| Chỉ so score, không có tie-break | Kết quả đồng điểm thiếu xác định | Score + business key ổn định |
| Tie-break theo thời điểm thread hoàn tất | Retry/concurrency đổi thứ tự | Canonical ID và version |
| Comparator dùng phép trừ số nguyên | Overflow dẫn đến comparator sai | `Long.compare`, `BigDecimal.compareTo` |
| Dùng `TreeSet` so duy nhất amount | Hai event đồng amount bị mất một | Comparator đầy đủ và business dedup riêng |
| Chọn top K từ raw trước validate/dedup | CANCELLED, bad rows, duplicate chiếm vị trí | Validate + filter + dedup trước |
| Đồng nhất score với logical identity | Event cùng amount bị nhầm trùng | `EventKey` riêng, comparator riêng |
| Xếp PAID và CANCELLED chung rồi mới lọc sau | Top K có thể thiếu ứng viên tốt thực sự | Lọc eligible trước heap |
| Dùng `stream().sorted().limit(K)` và cho rằng RAM O(K) | Stateful sort có thể giữ N | Bounded heap khi N rất lớn/K nhỏ |
| Dùng `parallelStream().forEach(heap::offer)` | Race và heap corruption | Local heaps + merge, hoặc đồng bộ đúng |
| Cho nhiều thread kiểm size+offer không atomic | Heap có thể vượt K | Cơ chế cập nhật bound nguyên tử/owner |
| Dùng `PriorityBlockingQueue` như bounded queue mặc định | Blocking queue này không tự có bound K | Admission/backpressure riêng |
| Cộng số tiền chỉ của top K thành doanh thu toàn nhóm | Bỏ các event dưới ngưỡng | `Stats` riêng cho tất cả eligible |
| Chọn local top K **nhóm theo tổng** trước khi merge tổng | Nhóm thắng toàn cục có thể bị loại trên mọi shard | Merge mọi group partial rồi rank |
| Merge hai attempt cùng partition | Double counting và duplicate candidates | Winning logical partial theo snapshot |
| Đổi K từ 3 thành 100 trên heap chỉ giữ 3 | Đã mất các ứng viên thứ 4..100 | Replay/recompute hoặc giữ nguồn/index |
| Xóa winner rồi không bổ sung ứng viên kế tiếp | Top K sau correction thiếu | State/index đầy đủ hoặc rebuild |
| Cho sự kiện đến muộn vào window processing time | Sai event-time membership | Event time, watermark/lateness |
| Cho rằng `O(GK)` nhỏ với mọi workload | G có thể rất lớn | Cardinality budget và state backend |
| Heap chỉ 3 phần tử nên coi cả hệ dùng O(3) RAM | Dedup, audit, queue, state vẫn có thể lớn | Budget end-to-end |
| Công bố top K khi còn pending lookup | Ứng viên chưa xét có thể thay rank | Publication gate hoặc PRELIMINARY |
| Sum tổng toàn cục khớp là đủ | Các group có thể lệch bù nhau | So mọi GroupKey, count/sum/top list |
| Chỉ đo runtime, không đối soát | Thuật toán nhanh có thể chọn sai khi tie/retry | Golden baseline + failure injection |

## 17. Bài tập thực hành và suy luận

**Bài 1 — Cơ chế heap.** Với stream `100,250,320,180,600,500,75` và K=3, mô tả nội dung logic của bounded heap sau từng lần cập nhật. `peek()` sau khi xử lý tất cả là bao nhiêu, và kết quả sau khi sort cuối là gì?

**Bài 2 — Max-heap hay min-heap?** Vì sao để tìm **top K lớn nhất** lại cần heap có phần tử **kém nhất trong tập đang giữ** ở gốc? Nêu thao tác với incoming=500 và heap hiện giữ 250,320,600.

**Bài 3 — Tie breaker.** Ba event cùng tenant T1 có E2:250, E3:250, E4:320. K=2, amount giảm dần rồi eventId tăng dần. Danh sách kết quả là gì? Nếu chọn `WITH TIES` theo amount ở vị trí thứ 2, có khác không?

**Bài 4 — Input đầy lỗi.** Trong dữ liệu 18 lượt nhận của bài, hãy tính `acceptedUnique`, `includedPaid`, `excludedCancelled`, `duplicate` và `rejected`. Vì sao CANCELLED 990 không thể đứng đầu top 3 PAID?

**Bài 5 — Top 3 toàn cục.** Từ 18 bản dữ liệu, hãy liệt kê top 3 giao dịch PAID hợp lệ duy nhất theo `(amount DESC,tenant ASC,eventId ASC)`. Event nào đứng thứ tư?

**Bài 6 — Top theo ngày/tenant.** Ngày 29/11 nhóm T1 có sáu giao dịch PAID với amounts 100,250,250,320,180,200. Hãy tính count, sum, top 3 và sum riêng top 3. Vì sao hai tổng không bằng nhau?

**Bài 7 — K biên.** Cho dữ liệu PAID duy nhất có 13 ứng viên. Với K=1, K=13, K=50 và K=0 (theo hợp đồng demo), số candidate phải trả là bao nhiêu? Có nên tạo placeholder bằng null không?

**Bài 8 — Comparator overflow.** Một comparator trừ hai `long` rồi cast sang `int` để xếp tiền. Vì sao nguy hiểm khi score lớn? Viết lại comparator cho long và BigDecimal.

**Bài 9 — PriorityQueue iteration.** Vì sao có thể quan sát `heap.peek()==320` nhưng iterator in ra `320,600,500` hoặc một thứ tự khác không xếp hạng? Làm thế nào để xuất `600,500,320`?

**Bài 10 — Trùng điểm không phải trùng bản ghi.** E2 và E3 cùng amount 250 nhưng có event IDs khác nhau; E2 lại được gửi thêm một delivery cùng Instant. Có bao nhiêu logical candidates và vì sao không dùng amount làm khóa dedup?

**Bài 11 — Phân tán bản ghi.** Partition A có amounts `900,250,50`; partition B có `800,700,600`. K=2. Tính local top 2 và global top 2 khi merge local lists. Giải thích vì sao không cần các số bị local loại, với điều kiện comparator và identity đúng.

**Bài 12 — Phản ví dụ aggregate group.** Partition p0 có X:100, A:120; p1 có X:100, B:120. Vì sao chọn local top 1 **group theo tổng** rồi merge không tìm được top 1 toàn cục? Hãy nêu pipeline đúng.

**Bài 13 — Correction.** Heap top 3 của T1 ngày 29 là E4:320,E2:250,E3:250; ngoài heap còn E16:200. Nếu E4 CANCELLED, top 3 mới phải thế nào? Vì sao một heap chỉ giữ 3 winner không giải được nếu đã bỏ E16?

**Bài 14 — Sliding windows.** Event lúc 10:07 thuộc những cửa sổ nào nếu độ dài 10 phút, bước trượt 5 phút? Nếu record được xử lý lúc 10:20 do retry, có thay đổi membership không? Khi một window đã cleanup, phải làm gì để correction chính xác?

**Bài 15 — Bộ nhớ.** Hệ có 20.000 GroupKeys, K=5 và ước lượng 160 byte cho mỗi candidate. Heap candidates giữ tối đa bao nhiêu entries và payload tương đương bao nhiêu MB thập phân? Vì sao đây chưa phải toàn bộ bộ nhớ pipeline?

**Bài 16 — Backpressure.** Nguồn phát 12.000 event/s trong khi sink chỉ hoàn tất 8.000 event/s. Sau một phút backlog tăng xấp xỉ bao nhiêu event nếu nguồn không giảm? Vì sao heap K=3 không ngăn backlog hoặc OOM ở queue khác?

**Bài 17 — Bảng tổng hợp hay danh sách top?** Hai tenant A có giao dịch 100,100,100 và B có 280. Top 1 **giao dịch** và top 1 **tenant theo tổng** lần lượt là gì? Muốn top tenant theo tổng, bước nào phải đứng trước heap?

**Bài 18 — Chống trùng xuyên partition.** Hai worker cùng nhìn thấy logical E2 với hai source offsets khác nhau. Mỗi worker giữ local top K rồi coordinator merge. Điều gì có thể sai nếu không có global dedup? Đề xuất cách định tuyến theo `EventKey` hoặc xử lý identity trước merge.

**Bài 19 — Publish khi còn PENDING.** Có 10 triệu event đã xử lý, nhưng một event PAID đang chờ lookup và có amount rất lớn, chưa biết group. Vì sao top 3 hiện có không thể gọi FINAL theo đầy đủ nguồn? Cần metadata và cơ chế nào để xuất bản có trách nhiệm?

**Bài 20 — Kiểm thử tính đúng.** Hãy đề xuất các invariants và test tự động để so bounded heap với full sort trên dữ liệu nhỏ. Nêu cách thử tie, duplicate, reorder, K>N, high cardinality và correction.

**Bài 21 — Tối ưu mạng.** Có 12 workers, mỗi worker xử lý một triệu event độc lập và trả local top 100. Trước merge, tối đa có bao nhiêu candidates được truyền nếu mỗi worker thực sự có ≥100 eligible records? Tại sao số này chưa chắc tương đương 1.200 business events duy nhất nếu dedup xuyên workers sai?

**Bài 22 — Kiểm soát nguyên tử.** Một worker đọc một event mới, đồng thời hai thread đều thấy `heap.size()==K-1` và cùng gọi `offer`. Điều gì có thể xảy ra? Vì sao đổi thành `PriorityBlockingQueue` mà không bảo vệ toàn bộ kiểm size+admit vẫn chưa giải quyết bất biến top K?

### 17.1. Gợi ý tự đối chiếu

1. Sau bảy giá trị, ba ứng viên giữ lại là `320,500,600`, `peek=320` và kết quả sort `600,500,320`. Có thể mô tả từng prefix bằng **tập phần tử** thay vì giả định thứ tự mảng heap.
2. Vì cần kiểm ngưỡng **thấp nhất trong top K**; incoming 500 tốt hơn 250 nên thay nó, không thay 600.
3. K=2: `E4:320, E2:250`. Nếu `WITH TIES` theo amount ở ranh giới, cả E3:250 cũng phải được trả về (3 bản).
4. `18=14+1+3`, `14=13+1`; CANCELLED bị loại trước ranking dù score lớn.
5. `T1/E10:900, T2/E12:800, T1/E11:700`; thứ tư `T2/E6:600`.
6. Count=6, sum=**1.300**, top3 `320,250,250`, sum top3=**820**; heap top K không thay thế aggregate toàn nhóm.
7. K=1 → 1; K=13 → 13; K=50 → 13; K=0 → exception theo demo; không thêm null.
8. Trừ/cast có thể overflow, dùng `Long.compare(b.amount,a.amount)` hoặc `a.amount.compareTo(b.amount)` tùy chiều.
9. Iterator không đảm bảo thứ tự ranking; dùng `heap.stream().sorted(BEST_FIRST).toList()`.
10. **2 logical candidates** E2 và E3; delivery E2 lặp phải dedup theo `(tenantId,eventId)` và payload canonical.
11. A top2 `900,250`, B top2 `800,700`, global top2 `900,800`. Ứng viên ngoài local top K đã có ít nhất K bản tốt hơn trong cùng partition.
12. X tổng 200 > A/B mỗi 120, nhưng bị loại ở cả local top1. Phải merge partial của **mọi group** trước khi chọn top K theo tổng.
13. Top3 mới `E2:250,E3:250,E16:200`; E16 đã bị bỏ nên cần index đầy đủ hoặc recompute.
14. `[10:00,10:10)` và `[10:05,10:15)`; dùng event time, late policy và versioned update/backfill.
15. **100.000 candidates**, payload khoảng **16 MB** thập phân; chưa tính heap/map overhead, dedup, audit, state, queue, checkpoint.
16. Backlog ≈ `(12.000-8.000)×60=240.000` event; heap bound chỉ giới hạn ranking entries.
17. Top giao dịch `B:280`; top tenant tổng `A:300`. Cần aggregate theo tenant trước heap.
18. Có thể có E2 hai lần trong danh sách/top K hoặc ghi hai hiệu ứng; route/dedup theo stable logical identity, merge winning attempts.
19. Một pending event có thể đổi ranking/group. Phải ghi scope/offset, pending, rule/ref/window version và chỉ FINAL khi publication gate đạt, hoặc gắn PRELIMINARY rõ.
20. So heap với `sorted.limit(K)`, kiểm `size≤K`, golden IDs, count/sum theo group, random reorder, tie và correction sau remove.
21. Tối đa `12×100=1.200 candidates`, nhưng duplicate xuyên workers có thể làm số identity duy nhất ít hơn; cần dedup và scope.
22. Hai thread có thể vượt K, phá heap hoặc ghi mất cập nhật; phải có owner/local heap + merge hoặc atomic compound update, không chỉ thread-safe từng thao tác đơn.

## 18. Checklist ứng dụng thực tế

| Câu hỏi | Điều phải chốt |
| --- | --- |
| **Rank cái gì?** | Event, entity, group total hay window membership? |
| **K bao nhiêu?** | K≥1 hay K=0 hợp lệ? K có bị giới hạn theo resource budget không? |
| **Score** | Amount/metric sau normalize, chính xác kiểu số, hướng tăng/giảm |
| **Tie-break** | Deterministic total order, ổn định qua replay và phân tán |
| **Eligibility** | Filter status, validation, rejected/excluded rõ |
| **Logical identity** | Dedup key, conflict/revision policy, không đồng nhất amount với identity |
| **GroupKey** | Timezone, tenant, segment/window và khóa join hợp lệ |
| **Collection** | PriorityQueue worst-first, bounded K, output sorted |
| **Aggregates** | Count/sum tất cả eligible tách khỏi top K |
| **Concurrency** | Không dùng chung PriorityQueue không đồng bộ; local heaps + merge |
| **Distributed merge** | Local top K bản ghi có score độc lập; group sums merge trước ranking |
| **Streaming corrections** | Winner bị hủy thì lấy replacement từ index/rebuild |
| **Window state** | Watermark, allowed lateness, expiry/retention và output correction |
| **Source completeness** | Coverage theo partition/offset; pending không bị bỏ im lặng |
| **Checkpoint/retry** | Logical IDs, attempt/partial IDs, sink idempotency |
| **Memory** | O(K) global, O(GK) theo nhóm, giới hạn bytes và các state khác |
| **Backpressure** | Bounded input/output work queues, nguồn có khả năng replay |
| **Publication** | Versioned snapshot, stage/check, checksum, PRELIMINARY/FINAL/CORRECTED |
| **Testing** | Full-sort oracle, golden ties/group sums, random permutations, failures |
| **Observability** | active groups, topK heap entries, source lag, reconciliation diff |

### Ghi nhớ

- **Dùng min-heap theo chất lượng để tìm top K lớn nhất**: `peek()` là ứng viên **kém nhất** trong K phần tử đang giữ; thay nó nếu incoming tốt hơn. Bộ nhớ tuyển chọn **O(K)**, thời gian cập nhật **O(N log K)** cho N ứng viên.
- **Định nghĩa comparator đầy đủ và ổn định**: score chính xác, thứ tự tie-break bằng business ID, không dùng phép trừ có thể overflow, không dựa vào iteration order của `PriorityQueue`. Khi xuất báo cáo, **sort chỉ các phần tử heap còn lại**.
- **Chọn đúng đối tượng xếp hạng**: top K giao dịch khác top K nhóm theo tổng. Chọn top K event sau normalize/dedup/filter; nếu rank group theo sum/count thì **aggregate toàn bộ group trước khi chọn top K**.
- **Kết quả top K không thay thế số liệu tổng**: giữ count/sum tất cả eligible riêng. Với nhiều group cần tối đa K ứng viên **mỗi nhóm**, do đó state ranking có thể lên tới O(GK), chưa tính dedup/queue/window.
- **Streaming có xóa, revision hoặc event hết hạn khó hơn append-only**: chỉ giữ K winner sẽ không biết phần tử thứ K+1 sau khi một winner bị rút. Cần ordered state/index hoặc full recompute/backfill để bảo đảm top K chính xác.
- Trong **batch, streaming và phân tán**, merge local top K của **bản ghi có score độc lập** có thể chính xác nếu dedup và comparator thống nhất; còn **top K nhóm theo tổng** phải merge aggregate trước. Checkpoint, retry, source coverage và publication gate là phần không thể bỏ qua để top K phản ánh **đủ và đúng dữ liệu nguồn**.
