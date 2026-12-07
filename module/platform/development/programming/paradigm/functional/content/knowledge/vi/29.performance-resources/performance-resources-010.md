# Đánh giá tải song song dựa trên kích thước dữ liệu và chi phí từng phần tử

## Mục tiêu học tập

Trong Java, chuyển `stream()` thành `parallelStream()` hoặc gọi `parallel()` chỉ cần một thay đổi nhỏ về cú pháp. Nhưng **số lượng thread tăng không đồng nghĩa chương trình chạy nhanh hơn**. Nếu mỗi phần tử chỉ cần một phép cộng, chi phí chia công việc, phân lịch, phối hợp và gộp kết quả có thể lớn hơn chính phép tính. Nếu mỗi phần tử cần tính toán nặng và độc lập, xử lý song song có thể mang lại lợi ích đáng kể — miễn là dữ liệu phân chia được, không có trạng thái chia sẻ gây tranh chấp và hệ thống còn đủ tài nguyên CPU.

Một cách đánh giá có hệ thống cần quan sát đồng thời hai biến:

- **Kích thước dữ liệu \(N\):** có bao nhiêu phần tử, độ lớn các phân đoạn, cách nguồn có thể được chia.
- **Chi phí mỗi phần tử \(C\):** thời gian và tài nguyên cho một phép xử lý; chi phí có ổn định giữa các phần tử hay phân bố rất lệch?

Ngoài ra, thời gian thực tế còn phụ thuộc **số lõi có thể dùng, mức cạnh tranh tài nguyên, cách gộp, truy cập bộ nhớ, GC, encounter order và tải đồng thời của toàn ứng dụng**. Với bài toán Functional Programming, đặc biệt cần phân biệt **lõi biến đổi thuần trên dữ liệu bất biến** với **chi phí thực thi của Stream, thread pool và hệ thống ngoài**.

Sau bài học, người học có thể:

- Giải thích khi nào chi phí chia và gộp vượt lợi ích song song hóa.
- Dùng mô hình \(T_\text{seq}\), \(T_\text{par}\), tổng công việc (*work*), độ dài đường găng (*span*) và phần tuần tự để suy luận.
- Đánh giá ngưỡng hòa vốn dựa trên \(N\), \(C\), mức song song hữu hiệu và overhead, nhưng không coi một công thức xấp xỉ là benchmark.
- Phân biệt bài toán **CPU-bound**, **memory-bound** và **I/O-bound**, chọn mô hình thực thi thích hợp.
- Hiểu vai trò của `Spliterator`, chi phí chia nguồn, `Collector` và phép gộp có tính kết hợp.
- Nhận ra tác động của **phần tử có chi phí không đều**, ordered operations, boxing, cấp phát và GC.
- Thiết kế **ma trận đo đạc** thay đổi đồng thời kích thước dữ liệu và chi phí mỗi phần tử.
- Dùng JMH để benchmark Java/JVM đúng phương pháp, tránh diễn giải sai từ `System.nanoTime()` hoặc một lần chạy.
- Kiểm tra tính đúng đắn của kết quả tuần tự/song song trước khi bàn về tốc độ.
- Đưa ra quyết định giữ tuần tự, dùng song song hoặc dùng mô hình tác vụ khác theo nhu cầu thực tế.

> **Phiên bản:** Các ví dụ chính dành cho **Java 17+**. Chương trình Java độc lập ở cuối bài là công cụ **khám phá**, không phải benchmark đạt chuẩn thống kê. Đo vi mô chính thức nên dùng **JMH (Java Microbenchmark Harness)** và triển khai trong môi trường có kiểm soát. Các con số hiệu năng trong phần minh họa là **giả định để tính toán**, không phải kết quả đo trên một JVM cụ thể.

## 1. Song song hóa tối ưu điều gì?

Có ít nhất ba mục tiêu hiệu năng khác nhau:

1. **Latency:** giảm thời gian hoàn tất **một lần xử lý**.
2. **Throughput:** tăng số yêu cầu hoặc phần tử xử lý trong **một đơn vị thời gian**.
3. **Resource efficiency:** sử dụng CPU, bộ nhớ và I/O hợp lý trong giới hạn tài nguyên.

Một `parallelStream` có thể giảm thời gian một tác vụ CPU lớn, nhưng khi hàng trăm request trên server cùng gọi `parallelStream`, tổng throughput hoặc latency đuôi (**p95/p99**) có thể xấu đi vì tranh chấp CPU, thread pool và băng thông bộ nhớ.

### 1.1. Concurrency không giống parallelism

- **Concurrency (đồng thời):** các công việc có thể tiến triển trong khoảng thời gian chồng lấn.
- **Parallelism (song song):** nhiều phần công việc thực sự được chạy cùng lúc trên các bộ xử lý.
- **Asynchrony (bất đồng bộ):** người gọi không nhất thiết chặn để đợi công việc hoàn tất ngay tại lời gọi.

`CompletableFuture` tạo mô hình bất đồng bộ; `parallelStream` đề xuất thực thi song song các phần pipeline. Không cái nào tự biến tác vụ I/O thành tính toán thuần hoặc tự bảo đảm nhanh hơn.

### 1.2. Ví dụ cùng dữ liệu, hai cách thực thi

```java
long sequential = IntStream.range(0, n)
    .mapToLong(i -> compute(i))
    .sum();

long parallel = IntStream.range(0, n)
    .parallel()
    .mapToLong(i -> compute(i))
    .sum();
```

Ở đây `compute` chỉ là tên minh họa cho hàm xử lý từng phần tử. Nếu nó **thuần**, không sửa trạng thái ngoài và phép tổng hợp tuân thủ hợp đồng, hai đường có thể so sánh về giá trị. Tuy vậy, **tính đúng không chứng minh hiệu năng**: cần đo trên nhiều kích thước `n` và nhiều mức chi phí `compute`.

### 1.3. Câu hỏi đánh giá đầu tiên

Không hỏi ngay “có bao nhiêu lõi CPU?”. Hãy hỏi:

- Tổng số phần tử có đủ nhiều để chia không?
- Một phần tử mất bao nhiêu công việc hữu ích?
- Công việc có độc lập giữa các phần tử không?
- Việc chia nguồn và gộp kết quả có rẻ không?
- Kết quả có cần encounter order không?
- Có đủ CPU rảnh khi nhiều tác vụ khác cũng đang chạy không?

Những câu hỏi này sẽ trở thành các trục trong một **thí nghiệm đo có kiểm soát**.

## 2. Hai biến chính: kích thước \(N\) và chi phí từng phần tử \(C\)

Với \(N\) phần tử cùng chi phí xấp xỉ \(C\) đơn vị thời gian, tổng công việc hữu ích có thể mô hình hóa:

\[
W \approx N \times C
\]

Đây là **tổng công việc** (*work*), không phải toàn bộ thời gian chạy trên máy thực. Nó chưa tính overhead Stream, cache miss, GC, số lõi và sự cạnh tranh tài nguyên.

### 2.1. Một ma trận trực giác

| Số phần tử \(N\) | Chi phí \(C\) nhỏ | Chi phí \(C\) lớn |
| --- | --- | --- |
| Ít phần tử | Song song thường bất lợi vì overhead | Có thể đáng thử, nhưng số tác vụ nhỏ giới hạn khả năng chia |
| Nhiều phần tử | Có thể bị giới hạn bởi memory bandwidth hoặc chi phí chia/gộp | Thường là ứng viên đáng benchmark nhất |

Đây là **định hướng**, không phải kết luận cho mọi chương trình. Một phần tử có chi phí cực lớn nhưng **không thể chia** vẫn chỉ chạy trên một worker. Một tập lớn chỉ đọc bộ nhớ liên tục có thể nhanh hơn khi duyệt tuần tự nhờ locality.

### 2.2. Phân biệt chi phí hữu ích và overhead mỗi phần tử

Một thao tác đơn giản:

```java
.map(n -> n + 1)
```

có thể chỉ gồm phép cộng, nhưng với `Stream<Integer>` có thêm boxing/unboxing và overhead API.

Một thao tác đắt hơn:

```java
.mapToLong(n -> expensivePureCalculation(n))
```

có thể tiêu tốn hàng trăm hoặc hàng nghìn phép toán CPU. Tỷ lệ **công việc hữu ích / overhead điều phối** lớn hơn nên song song có nhiều cơ hội.

### 2.3. \(C\) có thể không giống nhau giữa các phần tử

Trong xử lý JSON, một bản ghi ngắn có thể parse nhanh, một bản ghi lớn có thể parse rất lâu. Trong xử lý ảnh, kích thước ảnh khác nhau làm chi phí khác nhau. Vì vậy, chỉ dùng `N` và **một giá trị \(C\) trung bình** đôi khi đánh giá thiếu.

Khi chi phí lệch, cần đo **phân phối chi phí**, không chỉ trung bình; mục 7 phân tích vấn đề *load imbalance*.

## 3. Mô hình chi phí tuần tự và song song

Một mô hình thô cho tuần tự:

\[
T_\text{seq} \approx T_\text{init,seq} + N C
\]

Với song song, ta có thể viết:

\[
T_\text{par} \approx
T_\text{setup}
+
\frac{N C}{P_\text{eff}}
+
T_\text{merge}
+
T_\text{contention}
+
T_\text{memory}
\]

Trong đó:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `T_setup` | Chi phí chuẩn bị, chia công việc, phân lịch và quản lý tác vụ |
| `P_eff` | Mức song song **hữu hiệu**, không nhất thiết bằng số core được quảng cáo |
| `T_merge` | Chi phí gộp trạng thái trung gian thành kết quả |
| `T_contention` | Tranh chấp tài nguyên như khóa, CPU, cache hoặc thread pool |
| `T_memory` | Phần chi phí truy cập bộ nhớ, cấp phát và GC chưa được mô hình hóa trong `C` |

**Lưu ý về mô hình:** Các thành phần này có thể chồng lấn, nên không thể luôn cộng tách bạch từ profiler. Công thức chỉ giúp đặt giả thuyết, không phải một bộ phân tích thời gian chính xác của JVM.

### 3.1. Vì sao \(P_\text{eff}\) nhỏ hơn \(P\)?

Số lõi logic hoặc độ song song của pool không bảo đảm mức tăng tốc tương ứng. Trong thực tế:

- Các tác vụ có thể có chi phí khác nhau.
- Có phần công việc phải chạy tuần tự.
- Thread có thể tranh chấp cache/băng thông bộ nhớ.
- Hệ điều hành, container quota và các tác vụ khác chia sẻ CPU.
- Phân đoạn quá nhỏ tạo thêm overhead.

Một cách trực giác:

\[
P_\text{eff} = P \times E
\]

với \(E\) là **hệ số hiệu quả giả định**, thường không lớn hơn 1 trong một mô hình lý tưởng đơn giản. Đây không phải đại lượng Java cung cấp sẵn qua API; ta thường **ước lượng từ kết quả đo**.

### 3.2. Mỗi phần tử rẻ: overhead dễ chiếm ưu thế

Giả sử tổng tính toán tuần tự cần `1 ms`, còn riêng thiết lập/chia/gộp song song mất `2 ms`. Ngay cả khi phần tính toán chạy nhanh vô hạn, tổng thời gian song song cũng không thể nhỏ hơn `2 ms` theo giả định đó.

Hàm thuần và dữ liệu bất biến giúp **an toàn trong phép tính**, nhưng không làm chi phí phân lịch biến mất.

### 3.3. Mỗi phần tử đắt: overhead được phân bổ

Nếu tổng công việc hữu ích mất `1.000 ms` và chia hợp lý cho nhiều CPU, thêm `2 ms` overhead có thể là một tỷ lệ nhỏ. Tuy nhiên, vẫn cần kiểm tra thời gian gộp, phần tử nặng nhất và khả năng CPU thực sự sẵn có.

## 4. Tính ngưỡng hòa vốn bằng một ví dụ giả định

Giả định để **luyện suy luận**, không phải kết quả benchmark:

- Chi phí xử lý mỗi phần tử: \(C = 20\) microsecond, tức `0,02 ms`.
- Bốn worker có hiệu quả tổng giả định `75%`, nên \(P_\text{eff}=4\times0,75=3\).
- Overhead cố định gồm chia/gộp: `1,8 ms`.
- Bỏ qua các hiệu ứng bộ nhớ khác để có mô hình đơn giản.

Khi đó:

\[
T_\text{seq}(N) \approx 0{,}02N\ \text{ms}
\]

\[
T_\text{par}(N) \approx 1{,}8+\frac{0{,}02N}{3}\ \text{ms}
\]

| \(N\) | Tuần tự, giả định | Song song, giả định | Nhận xét |
| ---: | ---: | ---: | --- |
| 50 | 1,00 ms | 2,13 ms | Song song chậm hơn |
| 100 | 2,00 ms | 2,47 ms | Overhead còn lớn |
| 1.000 | 20,00 ms | 8,47 ms | Song song có lợi theo mô hình |
| 10.000 | 200,00 ms | 68,47 ms | Overhead được phân bổ |

Giải điều kiện hòa vốn:

\[
NC > T_\text{fixed} + \frac{NC}{P_\text{eff}}
\]

\[
N > \frac{T_\text{fixed}}{C\left(1-\frac{1}{P_\text{eff}}\right)}
\]

Thay số:

\[
N > \frac{1{,}8}{0{,}02(1-\frac13)}=135
\]

Theo mô hình giả định này, kích thước phải **lớn hơn khoảng 135 phần tử** thì thời gian song song mới thấp hơn tuần tự.

### 4.1. Vì sao không hard-code ngưỡng 135 vào sản phẩm?

Vì `135` phụ thuộc **toàn bộ giả định** về CPU, công việc, cách chia, độ song song, phiên bản JDK, môi trường triển khai và mức tải. Khi chuyển từ laptop sang container giới hạn CPU hoặc khi phần tử đổi logic, điểm hòa vốn có thể thay đổi lớn.

Hãy đo **một dải kích thước gần ngưỡng** và chọn chính sách bảo thủ nếu có chênh lệch nhỏ hoặc biến động cao.

### 4.2. Khi một phần tử tốn gấp 10 lần

Nếu chỉ đổi \(C\) từ `0,02 ms` lên `0,2 ms`, giữ nguyên các giả định khác, ngưỡng hòa vốn theo công thức giảm khoảng **10 lần**. Nhưng đó không có nghĩa hệ thống thật tuyến tính hoàn toàn: phép tính đắt hơn có thể dùng nhiều bộ nhớ hơn, tạo nhiều object hơn hoặc phải chờ một tài nguyên chung.

## 5. Work, span và giới hạn tốc độ tăng

**Work \(W\)** là tổng lượng tính toán cần làm. **Span \(S\)** (*critical path*) là chuỗi công việc phụ thuộc nhau dài nhất, không thể thực thi đồng thời.

Một ràng buộc lý tưởng là:

\[
T_P \ge \max\left(\frac{W}{P}, S\right)
\]

Nếu một tác vụ có 100 phần nhỏ độc lập, span có thể thấp. Nếu 99 phần bắt buộc chờ kết quả phần trước, span lớn và số core tăng thêm ít giúp ích.

### 5.1. Ví dụ có phụ thuộc

```text
A → B → C → D
```

B không thể chạy trước A, C không thể chạy trước B. Dù có 16 core, cả chuỗi trên vẫn có đường găng tuần tự nếu từng bước thật sự cần đầu ra bước trước.

Trái lại:

```text
         A
         B
Nguồn →  C  → Gộp
         D
```

bốn tác vụ A/B/C/D thuần, độc lập, có thể chạy song song; phần gộp vẫn có chi phí riêng.

### 5.2. Giới hạn Amdahl

Nếu phần tuần tự chiếm tỷ lệ `s` của chương trình và phần còn lại có thể song song lý tưởng trên `P` worker, tốc độ tăng tối đa trong mô hình Amdahl là:

\[
\text{Speedup}(P) \le
\frac{1}{s+\frac{1-s}{P}}
\]

Ví dụ `s = 0,2` và `P = 8`:

\[
\text{Speedup}\le
\frac{1}{0{,}2+0{,}8/8}
=\frac{1}{0{,}3}\approx3{,}33
\]

Dù có 8 worker, ta không nên mặc định nhanh gấp 8. Đây còn là **giới hạn lý tưởng chưa cộng overhead**.

### 5.3. Tối ưu phần thực sự chiếm thời gian

Nếu toàn bộ thời gian chủ yếu nằm ở `Collector` gộp một Map rất lớn, song song hóa mapper có thể không cải thiện nhiều. Nếu 90% thời gian dùng để parse từng record CPU-bound, tối ưu phép tính hoặc chia các record sẽ có ảnh hưởng lớn hơn.

**Đo profile trước khi tối ưu** để biết đang giảm đúng phần chi phí hay chỉ thay cú pháp.

## 6. Cách Stream phân chia dữ liệu và vai trò của Spliterator

Java Stream thường dựa vào **`Spliterator`** để duyệt và có thể chia nguồn thành những phần độc lập. Khả năng chia phụ thuộc loại nguồn và các thuộc tính mà nguồn công bố.

### 6.1. Dữ liệu dễ chia

```java
IntStream.range(0, 1_000_000)
    .parallel()
    .mapToLong(i -> work(i))
    .sum();
```

Dải số nguyên có kích thước biết trước, có thể phân đoạn theo khoảng chỉ số. Với mảng hoặc `ArrayList`, việc chia theo chỉ số thường thuận tiện hơn so với một nguồn cần đọc tuần tự mới biết phần tiếp theo.

### 6.2. Dữ liệu khó chia hoặc sinh tuần tự

Nguồn đọc từ `BufferedReader.lines()`, iterator phụ thuộc trạng thái, hoặc `Stream.iterate(...)` có thể có **chi phí chia khác** so với mảng hoặc dải số. Dù gọi `parallel()`, tốc độ tăng thực tế có thể kém nếu nguồn không cấp phát công việc đủ nhanh cho các worker.

Đừng chỉ nhìn `N` và `C`; cần xét cả **chi phí tách ra các phân đoạn**.

### 6.3. Các đặc tính Spliterator

Một số đặc tính hữu ích để suy luận:

| Đặc tính | Nội dung gợi ý |
| --- | --- |
| `SIZED` | Biết số phần tử còn lại theo hợp đồng |
| `SUBSIZED` | Các Spliterator sau khi chia cũng có đặc tính kích thước phù hợp |
| `ORDERED` | Có encounter order |
| `DISTINCT` | Các phần tử khác nhau theo quy tắc |
| `SORTED` | Nguồn có thứ tự sắp xếp |
| `CONCURRENT` | Nguồn hỗ trợ một số dạng thay đổi đồng thời theo hợp đồng |

Các đặc tính này **không phải lời hứa về tốc độ**. Có `SIZED` không bảo đảm callback nhẹ, có `CONCURRENT` không có nghĩa mọi dữ liệu bên trong đều bất biến hoặc thread-safe cho mọi thao tác.

### 6.4. Lazy evaluation làm việc đo đạc dễ sai

```java
IntStream pipeline = IntStream.range(0, n)
    .parallel()
    .map(i -> expensive(i));
```

Chỉ tạo pipeline thì **chưa thực thi** các phép biến đổi trung gian. Muốn đo xử lý phải có **terminal operation** như `sum()`, `toArray()`, `collect()`.

Cũng không được mặc định mọi terminal operation sẽ chạy đúng từng mapper. Ví dụ `count()` trên nguồn biết kích thước có thể suy ra số phần tử mà **không cần thực thi các bước trung gian không ảnh hưởng đến số lượng**. Vì vậy, benchmark `map(expensive).count()` có thể không đo chi phí `expensive` như người viết tưởng.

## 7. Chi phí từng phần tử không đều: load imbalance

Mô hình \(N\times C\) coi mỗi phần tử gần như có chi phí giống nhau. Trong thực tế, ta có thể có:

```text
Bản ghi 1:  1 đơn vị công việc
Bản ghi 2:  1 đơn vị
Bản ghi 3:  1 đơn vị
Bản ghi 4: 80 đơn vị
```

Chia đều **số phần tử** thành hai nhóm chưa chắc chia đều **khối lượng công việc**.

### 7.1. Trường hợp nhóm lệch

```text
Worker A: [1, 1, 1] → 3 đơn vị
Worker B: [80]      → 80 đơn vị
```

Worker A kết thúc sớm và có thể rảnh, trong khi worker B phải làm phần việc nặng. Tổng thời gian bị giới hạn bởi **nhánh nặng nhất**.

Ngay cả khi chạy song song hoàn hảo, tổng thời gian không thể thấp hơn chi phí của một phần tử **không thể chia nhỏ**.

### 7.2. Work stealing có thể hỗ trợ, không phải phép màu

Fork/Join thường dùng cơ chế *work stealing* để worker rảnh nhận bớt việc chưa chạy từ worker khác. Nó hữu ích khi công việc được chia thành nhiều task nhỏ hợp lý. Nhưng nó không thể tự chia một **phần tử đơn lẻ đang chiếm toàn bộ CPU** nếu implementation của callback không có các phần con độc lập.

### 7.3. Cần đo thêm độ phân tán của \(C_i\)

Với từng phần tử \(i\) có chi phí \(C_i\):

\[
W = \sum_{i=1}^{N} C_i
\]

Mức song song lý tưởng bị ràng buộc bởi:

\[
T_P \ge \max\left(\frac{\sum_i C_i}{P}, \max_i C_i\right)
\]

Bất đẳng thức này giả định mỗi phần tử được xử lý nguyên khối và bỏ qua overhead. Nó cho thấy **một phần tử quá nặng** có thể chi phối thời gian dù tổng số phần tử lớn.

### 7.4. Thiết kế thử nghiệm với phân phối chi phí

Ngoài tải đồng đều, hãy dùng ít nhất hai phân phối:

- **Uniform:** các phần tử có số vòng tính toán gần giống nhau.
- **Skewed:** phần lớn phần tử nhẹ, một tỷ lệ nhỏ cực nặng.

Khi benchmark, đảm bảo hai phương án tuần tự/song song **xử lý cùng dữ liệu và cùng phép tính**. Nếu xáo trộn nguồn để cân bằng tải, chỉ làm khi encounter order không phải yêu cầu nghiệp vụ hoặc khi có bước bảo toàn thứ tự đầu ra đúng hợp đồng.

## 8. Không thể đánh giá chỉ bằng số core

Máy có 16 logical processors không đảm bảo một pipeline được sử dụng 16 CPU riêng biệt trong suốt thời gian chạy.

Những yếu tố cần xác minh:

- CPU quota trong container hoặc môi trường chạy.
- Hyper-threading và loại workload.
- Các request khác đang sử dụng pool và CPU.
- JVM warmup và hoạt động GC.
- Khả năng phân chia nguồn.
- Khối lượng công việc bị giới hạn bởi memory bandwidth.
- Mức song song mà framework thực tế sử dụng.

### 8.1. Common ForkJoinPool

Parallel Stream thường sử dụng **ForkJoinPool common pool** theo implementation Java thông dụng. Lời gọi có thể bao gồm cả thread thực hiện terminal operation. Không nên suy ra “mỗi parallel stream tạo một bộ thread riêng” hoặc “số lần gọi stream không ảnh hưởng nhau”.

```java
int processors =
    Runtime.getRuntime().availableProcessors();

int parallelism =
    ForkJoinPool.commonPool().getParallelism();
```

Hai con số giúp biết môi trường, nhưng **không đủ để dự đoán speedup**. Pool có thể được chia sẻ, độ song song hữu hiệu có thể thấp hơn và phần việc gộp vẫn có giới hạn.

### 8.2. Nhiều request cùng chạy parallel stream

Giả sử mỗi HTTP request có một phép tính vừa phải, và server nhận hàng trăm request đồng thời. Nếu mọi request đều kích hoạt parallel pipeline, tài nguyên CPU và pool có thể bão hòa.

Một tác vụ đơn lẻ đo trong môi trường rảnh có thể nhanh hơn; nhưng ở tải cao, **throughput tổng và p95 latency** có thể giảm. Vì vậy phải đo ở **mức request concurrency thực tế**, không chỉ microbenchmark một pipeline riêng lẻ.

### 8.3. Không hard-code số thread từ availableProcessors

`availableProcessors()` phản ánh thông tin mà JVM nhận được trong môi trường, có thể thay đổi theo cấu hình và phiên bản. Việc tối ưu nên dựa trên phép đo cùng giới hạn CPU và mức tải ứng dụng, không phải chọn `P = availableProcessors()` rồi coi đó là hiệu năng chắc chắn.

## 9. Tải CPU-bound, memory-bound và I/O-bound

### 9.1. CPU-bound

Công việc chủ yếu dùng các phép toán trên CPU: kiểm tra quy tắc phức tạp, giải mã/biến đổi dữ liệu trong bộ nhớ, tính toán thống kê hoặc hashing.

Đặc điểm:

- Mỗi phần tử độc lập, không có khóa chung.
- Dữ liệu có thể phân chia.
- Tính toán đủ nặng để bù overhead.
- CPU còn năng lực xử lý.

Đây thường là nhóm ứng viên tốt cho **parallel computation**.

### 9.2. Memory-bound

Ví dụ một pipeline chủ yếu đọc hàng triệu giá trị và cộng rất ít phép toán:

```java
long total = Arrays.stream(numbers).sum();
```

Ở đây, CPU có thể chờ dữ liệu từ bộ nhớ. Thêm nhiều worker sẽ tăng áp lực lên cache/memory bandwidth, có khi không cải thiện hoặc làm giảm tốc độ.

Cần đo **cache miss, băng thông bộ nhớ, allocations và GC**, không chỉ đếm số phép cộng.

### 9.3. I/O-bound

Ví dụ callback gọi HTTP/database:

```java
orders.parallelStream()
    .map(order -> remoteGateway.fetch(order.id()))
    .toList();
```

Đây **không phải pure mapping** và còn có nguy cơ:

- Chặn các worker khi đợi network.
- Vượt giới hạn kết nối hoặc rate limit.
- Thay đổi thứ tự, thời điểm và số lượng I/O.
- Làm hỏng transaction boundary hoặc policy retry.
- Tạo contention lên một tài nguyên ngoài.

Không nên dùng `parallelStream` như lựa chọn mặc định để chạy hàng nghìn request I/O. Cần **một cơ chế concurrency có giới hạn**, timeout, backpressure và quản lý executor thích hợp với dịch vụ ngoài.

### 9.4. Virtual threads không làm CPU work tự nhanh hơn

Virtual threads có từ **Java 21** (không có trong JDK 17 của chương trình mẫu). Chúng hữu ích cho nhiều công việc blocking I/O theo mô hình phù hợp, nhưng không tạo thêm CPU core và không thay cho phép chia việc tính toán CPU-bound. Đừng lẫn **khả năng phục vụ nhiều kết nối** với **tăng tốc thuật toán trên một tập dữ liệu**.

## 10. Phép gộp, Collector và chi phí kết thúc pipeline

Sau khi xử lý các phần tử riêng lẻ, ứng dụng thường phải **gộp** dữ liệu.

Một collector có:

```text
supplier    : ()      → A
accumulator : (A, T)  → void
combiner    : (A, A)  → A
finisher    : A        → R
```

Trong parallel collect, Stream có thể tạo các accumulator riêng, xử lý từng phân đoạn rồi dùng combiner để kết hợp.

### 10.1. Gộp rẻ và gộp đắt

Một thống kê `(count, sum)` chỉ cần cộng hai cặp số:

```java
record Stats(long count, long sum) {
    Stats plus(Stats other) {
        return new Stats(
            count + other.count(),
            sum + other.sum()
        );
    }
}
```

Lưu ý: phép `+` trên `long` có chính sách tràn số Java. Nếu nghiệp vụ không cho phép tràn, hãy giới hạn miền hoặc đổi kiểu/thuật toán, không xem ví dụ này là xử lý tiền chính xác không giới hạn.

Ngược lại, gộp hai `Map` lớn với hàng trăm nghìn khóa, giải quyết duplicate keys hoặc tạo danh sách có thứ tự có thể tốn nhiều bộ nhớ và CPU hơn. Khi ấy, tăng tốc mapping chưa chắc giảm tổng thời gian.

### 10.2. Gộp phải đúng luật trước khi đo nhanh/chậm

Phép gộp cho parallel reduction phải có **identity** và **associativity** trong miền có nghĩa. Nếu kết quả ordered, combiner còn phải bảo toàn thứ tự nguồn.

```text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
```

Nếu dùng phép trừ hoặc một combiner bỏ mất phần bên phải, kết quả có thể thay đổi theo cách chia. Một pipeline sai mà chạy nhanh không phải tối ưu hợp lệ.

### 10.3. Collector.CONCURRENT không đồng nghĩa parallel hiệu quả hơn

`Collector.Characteristics.CONCURRENT` cho biết accumulator được thiết kế cho khả năng cập nhật cùng vùng chứa trong điều kiện được phép. Nó không tự bảo đảm không có contention hoặc tăng tốc.

Dùng chung một `ConcurrentHashMap` có thể tiết kiệm giai đoạn gộp ở một số workload, nhưng lại tạo cạnh tranh cập nhật khi nhiều phần tử cùng một khóa. Chọn giữa `groupingBy` và `groupingByConcurrent` phải dựa trên **hợp đồng thứ tự, phân bố khóa và benchmark**.

## 11. Encounter order và các thao tác stateful có thể hạn chế tăng tốc

Stream có **encounter order** khi nguồn hoặc pipeline quy định thứ tự các phần tử. Một số thao tác cần thêm phối hợp để giữ thứ tự trong parallel pipeline:

- `sorted()`: thường cần tổ chức/sắp xếp dữ liệu toàn cục hoặc theo phần.
- `distinct()`: cần nhận diện phần tử trùng và có thể quản lý trạng thái.
- `limit()` và `skip()` trên ordered stream: phải xác định đúng phần tử đầu tiên hoặc đoạn bỏ qua.
- `takeWhile()` trên ordered stream: cần xác định tiền tố theo thứ tự.
- `forEachOrdered()`: bảo đảm thứ tự side effect nhưng có thể hạn chế khả năng chạy tự do.
- `findFirst()`: cần giữ ngữ nghĩa “phần tử đầu tiên” thay vì chọn bất kỳ phần tử hợp lệ.

### 11.1. `forEach` khác `forEachOrdered`

```java
List<Integer> values = List.of(1, 2, 3, 4);

values.parallelStream().forEach(System.out::println);
```

Lệnh in là **I/O**, thứ tự có thể không giống `1,2,3,4`.

```java
values.parallelStream().forEachOrdered(System.out::println);
```

Lệnh sau giữ encounter order của hành động, nhưng không phải pure function và không phải cách benchmark tính toán CPU. Đừng so sánh hai pipeline có semantics khác nhau rồi kết luận một bên “song song tốt hơn” chỉ vì thứ tự in khác.

### 11.2. `unordered()` chỉ hợp lệ khi nghiệp vụ cho phép

```java
long count = values.parallelStream()
    .unordered()
    .filter(this::matches)
    .count();
```

Đoạn trên minh họa ý tưởng: nếu đếm số phần tử thỏa predicate thuần, thứ tự thường không ảnh hưởng kết quả. Nhưng việc bỏ ordered constraint có thể hoặc không cải thiện hiệu năng; cần đo.

Không gọi `unordered()` trên lịch sử giao dịch rồi so output như một danh sách cần đúng trình tự. Tính đúng quan trọng hơn tối ưu.

### 11.3. Short-circuit làm hai lần đo không cùng lượng công việc

`anyMatch`, `findAny`, `findFirst` và `limit` có thể dừng sớm. Khi so sánh tuần tự/song song, số phần tử thực sự được đánh giá có thể khác nhau. Nếu mục tiêu là đo **chi phí mỗi phần tử** trong một phép biến đổi, hãy chọn terminal operation buộc tiêu thụ cùng lượng công việc (ví dụ `sum` trên kết quả được dùng).

## 12. Boxing, cấp phát và GC có thể lấn át chi phí tính toán

So sánh:

```java
long sum1 = IntStream.range(0, n)
    .mapToLong(i -> i * 2L)
    .sum();

long sum2 = IntStream.range(0, n)
    .boxed()
    .map(i -> i * 2L)
    .mapToLong(Long::longValue)
    .sum();
```

Pipeline thứ hai tạo/bọc các giá trị qua `Integer` và `Long`; chi phí boxing/unboxing, generic function và allocation có thể làm thay đổi kết quả đo, đặc biệt khi phép tính mỗi phần tử rất rẻ.

### 12.1. Dữ liệu bất biến không tự làm chương trình miễn GC

Functional style có thể tạo nhiều giá trị mới qua `map`, `record` hoặc `List.copyOf`. JVM có tối ưu cấp phát, escape analysis và GC, nhưng không nên mặc định mọi object bị xóa bỏ hoặc không có chi phí.

Một phép tính song song tạo nhiều object tạm thời có thể tăng **allocation rate**, GC pressure và peak memory, ảnh hưởng latency ngay cả khi thời gian CPU của mapper giảm.

### 12.2. Locality và cache

Duyệt liên tục một `int[]` thường có locality tốt. Một `List<Object>` chứa nhiều tham chiếu đến các object phân tán có thể phải truy cập nhiều vùng nhớ khác nhau. Trên đa lõi, cache miss và giới hạn memory bandwidth có thể làm speedup thấp hơn dự kiến.

### 12.3. False sharing và trạng thái dùng chung

Ngay cả khi hai thread ghi **hai biến khác nhau**, nếu các biến nằm gần nhau trên cùng cache line, phần cứng có thể phải đồng bộ cache line thường xuyên. Hiện tượng *false sharing* là một lý do khiến các phép tích lũy mutable theo thread đôi khi kém hiệu quả.

Không nên bắt đầu bằng việc tự chèn padding hoặc biến mọi thứ thành atomic. Đầu tiên hãy đo profile, giảm chia sẻ mutable state và chọn collector/thiết kế sở hữu đúng.

## 13. Hàm thuần và dữ liệu bất biến giúp ích ở đâu trong benchmark?

Một hàm thuần:

```java
static long compute(long input) {
    return Long.rotateLeft(input * 31L, 13) ^ input;
}
```

chỉ phụ thuộc `input`. Nếu chạy `compute` trên hai phần tử khác nhau, không cần đồng bộ state của chính hàm này. Điều đó cho phép đánh giá chi phí biến đổi riêng hơn.

Nhưng **pure không đồng nghĩa “không sử dụng bộ nhớ”** hoặc “mọi thread không tranh chấp tài nguyên”. CPU cache, heap allocator và bộ lập lịch JVM vẫn được chia sẻ.

### 13.1. Functional core – imperative shell

Một mô hình:

```mermaid
flowchart TD
    A["Input snapshot bất biến"] --> B["Đo / chọn chiến lược thực thi"]
    B --> C["Map thuần theo từng phần tử"]
    C --> D["Reduce/collect đúng luật"]
    D --> E["Output có kiểu"]
    E --> F["I/O, lưu trữ, hiển thị ở lớp ngoài"]
```

Lõi thuần làm **đầu ra dễ kiểm chứng**. Lớp ngoài quản lý scheduling, tải request, database, retries và giao tiếp hệ thống.

### 13.2. Quyết định sử dụng parallel là một chính sách, không phải thuộc tính đạo đức

```java
boolean useParallel = input.size() >= threshold;
```

Đây chỉ là một chính sách thực thi. Với workload có chi phí từng phần tử rất khác, `input.size()` có thể không đủ. Có thể cần đặc trưng bổ sung như số vòng tính, kích thước từng record, số byte hoặc đặc tính nguồn.

Không nên đặt chính sách phụ thuộc vào một lần benchmark ngắn ở mỗi request: việc **đo ngay trong đường nóng** có thể tốn kém hơn lợi ích lựa chọn.

## 14. Thiết kế thí nghiệm: ma trận \(N\) và \(C\)

Nếu chỉ benchmark ở `N=1_000_000`, `C=nặng`, bạn chưa biết khi nào song song trở nên bất lợi. Cần một ma trận có tổ chức.

### 14.1. Trục kích thước

Ví dụ:

```text
N ∈ {100, 1_000, 10_000, 100_000, 1_000_000}
```

Nên chọn theo cấp số nhân để quan sát xu hướng, rồi **đo dày hơn quanh vùng giao nhau** của hai đường thời gian. Không cần cố định những giá trị này nếu workload thật có miền khác.

### 14.2. Trục chi phí mỗi phần tử

Ví dụ một kernel thuần với số vòng tính:

```text
rounds ∈ {1, 10, 100, 1_000}
```

`rounds` là **biến điều khiển mức công việc**, không phải số microsecond cụ thể. Thời gian thực còn phụ thuộc compiler, CPU, cache và cách JVM tối ưu; phải đo chi phí thật bằng benchmark.

### 14.3. Trục phân bố

Thêm:

```text
distribution ∈ {uniform, skewed}
```

- Uniform: phần tử có số vòng tính gần nhau.
- Skewed: một tỷ lệ nhỏ phần tử cực nặng.

Đối với dữ liệu khác nhau, thời gian tổng hữu ích phải được so sánh **trên cùng tập input** giữa hai chiến lược; không đo tuần tự trên tập nhẹ rồi đo song song trên tập nặng.

### 14.4. Trục môi trường và kết quả

Ghi lại ít nhất:

| Nhóm | Thông tin |
| --- | --- |
| Runtime | JDK/vendor/version, JVM options, GC |
| Tài nguyên | Logical processors, container CPU quota, memory |
| Đầu vào | `N`, mức chi phí, phân bố, nguồn `ArrayList`/array/range |
| Thực thi | Tuần tự/song song, mức concurrent requests |
| Đúng đắn | Checksum/`equals`, exception, bất biến |
| Hiệu năng | Thời gian, throughput, p50/p95 nếu phù hợp |
| Bộ nhớ | Allocation rate, peak memory/GC nếu có công cụ |
| Tái lập | Seed, số fork, warmup, số lần đo |

Một kết quả “parallel nhanh gấp 2,7 lần” mà thiếu điều kiện thí nghiệm có rất ít giá trị khi đưa ra quyết định kiến trúc.

## 15. Đo Java đúng phương pháp: warmup, JIT, GC và JMH

JVM có **JIT compiler**, profiling lúc chạy, tiered compilation, inlining, garbage collection và các tối ưu khác. Vì vậy, thời gian của vòng chạy đầu tiên có thể khác xa thời gian đã ổn định.

### 15.1. Vì sao một lần `System.nanoTime()` chưa đủ?

```java
long start = System.nanoTime();

long total = pipeline();

long elapsed = System.nanoTime() - start;
```

Đoạn trên cho một **khoảng thời gian quan sát**, nhưng dễ bị ảnh hưởng bởi:

- Class loading và khởi tạo lần đầu.
- Biên dịch JIT/warmup.
- Scheduling và hoạt động nền.
- GC hoặc hệ điều hành.
- Kích thước input không đại diện.
- Việc JVM tối ưu bỏ phép tính không được sử dụng.
- Chênh lệch giữa các lần chạy, nếu chỉ đo một mẫu.

Có thể dùng nó để **khám phá và chẩn đoán sơ bộ**, nhưng không nên dùng một lần đo để kết luận tối ưu production.

### 15.2. JMH phù hợp cho microbenchmark

**Java Microbenchmark Harness (JMH)** là công cụ chuyên cho benchmark code JVM, hỗ trợ warmup, measurement iterations, forks và cơ chế hạn chế các lỗi đo thường gặp. Một cấu hình tốt vẫn cần chọn workload đúng; JMH không sửa được một benchmark đo sai điều bạn muốn biết.

### 15.3. Tránh dead-code elimination

Nếu kết quả không được sử dụng, JVM có thể tối ưu bỏ phần việc. Ví dụ:

```java
// Không phải benchmark đáng tin nếu toàn bộ kết quả bị bỏ:
IntStream.range(0, n)
    .mapToLong(this::work)
    .sum();
```

Trong JMH, trả giá trị từ phương thức `@Benchmark` hoặc dùng `Blackhole` theo hướng dẫn công cụ để giữ kết quả có thể quan sát. Nhưng cũng không nên thêm `System.out.println` trong vòng benchmark: I/O sẽ trở thành phần chi phí đo và làm méo kết quả.

### 15.4. Kiểm tra lượng công việc thực sự được thực thi

Không benchmark mapper đắt bằng terminal `count()` trên một nguồn `SIZED` rồi kết luận mapper nhanh, vì phép đếm có thể không cần chạy mapper. Hãy dùng terminal bắt buộc sử dụng giá trị được biến đổi và **kiểm tra checksum** của đường tuần tự/song song trước khi đo.

### 15.5. Tách đo tính đúng và đo tốc độ

- **Correctness test:** so kết quả, identity/associativity của reduce và Collector, input rỗng/biên.
- **Benchmark:** đo chi phí của hai implementation **đã được xác minh đúng** trên workload giống nhau.
- **Load test:** đo hệ thống khi nhiều request tranh chấp CPU, memory, network hoặc database.

Đừng biến microbenchmark thành nơi xác minh transaction, cũng đừng dùng một load test có network noise để kết luận riêng về chi phí `map`.

## 16. JMH minh họa: thay đổi kích thước và số vòng tính

Ví dụ dưới đây có thể dùng như một **class benchmark riêng** sau khi cấu hình JMH trong dự án. Nó không chạy độc lập bằng `javac` thuần nếu thiếu dependency và cơ chế chạy JMH.

```java
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MILLISECONDS)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
@Fork(2)
public class ParallelStreamCostBenchmark {

    @Param({"100", "10000", "100000"})
    public int size;

    @Param({"1", "200"})
    public int rounds;

    static long pureWork(int value, int rounds) {
        long x = value ^ 0x9E3779B97F4A7C15L;

        for (int i = 0; i < rounds; i++) {
            x ^= x << 13;
            x ^= x >>> 7;
            x ^= x << 17;
        }

        return x & 0xFFFFL;
    }

    @Benchmark
    public long sequential() {
        return IntStream.range(0, size)
            .mapToLong(i -> pureWork(i, rounds))
            .sum();
    }

    @Benchmark
    public long parallel() {
        return IntStream.range(0, size)
            .parallel()
            .mapToLong(i -> pureWork(i, rounds))
            .sum();
    }
}
```

### 16.1. Các tham số đo điều gì?

- `size` là **số phần tử \(N\)**.
- `rounds` là **biến điều khiển số vòng tính mỗi phần tử**.
- Hai phương thức dùng **cùng phép tính thuần**.
- `sum()` tiêu thụ kết quả, tránh benchmark một pipeline chưa chạy.
- JMH tiêu thụ giá trị trả về của `@Benchmark` theo cơ chế harness.
- Mỗi giá trị của hai tham số tạo một tổ hợp đo; ví dụ trên có `3 × 2 = 6` tổ hợp cho mỗi phương thức.

**Không coi `rounds=200` là “mất đúng 200 microsecond”**. JIT và CPU có thể thay đổi chi phí mỗi vòng.

### 16.2. Đọc kết quả thế nào?

Hãy xem mỗi tổ hợp `(size, rounds)`:

```text
T_seq(size, rounds)
T_par(size, rounds)

speedup = T_seq / T_par
```

- `speedup > 1`: song song nhanh hơn trên metric đó.
- `speedup ≈ 1`: hai cách gần nhau; xem độ biến thiên và confidence interval.
- `speedup < 1`: song song chậm hơn.

Đây là định nghĩa tỷ số, **không phải kết quả của ví dụ**. Không tự suy ra một speedup cụ thể nếu chưa chạy đo.

### 16.3. Một benchmark chỉ mô tả một kernel

`pureWork` dùng phép toán trên `long`, ít cấp phát và không truy cập I/O. Kết quả từ nó **không tự suy rộng** sang:

- Parser JSON cấp phát nhiều object.
- Truy vấn database.
- Thu thập vào Map lớn.
- Tải có nhiều request đồng thời.
- Dữ liệu có chi phí từng phần tử lệch.
- Pipeline `sorted`/`distinct`/`findFirst` có semantics khác.

Benchmark luôn phải được đối chiếu với **workload thật**.

### 16.4. JMH không tự thay load test

JMH giúp đo một đoạn tính toán JVM trong điều kiện cụ thể. Nếu ứng dụng phục vụ HTTP có p95 latency quan trọng, vẫn cần đo **đầu-cuối dưới tải** và quan sát CPU saturation, GC và thread pool khi nhiều request cùng xử lý.

## 17. Chương trình Java 17 độc lập để khám phá điểm hòa vốn

Để người học **tự quan sát xu hướng** trước khi cấu hình JMH, chương trình sau chạy với JDK 17+, không cần thư viện ngoài. Nó có hai đường tính toán giống nhau, so kết quả để kiểm tra đúng đắn, warmup sơ bộ và in **trung vị** của một số lần đo bằng `System.nanoTime()`.

> **Giới hạn:** Đây là thí nghiệm học tập, **không phải bằng chứng benchmark production**. Các con số in ra phụ thuộc máy đang chạy, số core, JIT, scheduler và GC. Không có đầu ra thời gian cố định. Khi cần số liệu cho quyết định tối ưu, dùng JMH và load test có điều kiện môi trường ghi nhận đầy đủ.

Lưu toàn bộ mã vào `ParallelCostExploration.java`:

```java
import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.ForkJoinPool;
import java.util.stream.IntStream;

public class ParallelCostExploration {

    // Là một lối quan sát kết quả, không phải state nghiệp vụ.
    static volatile long sink;

    static long work(int value, int rounds) {
        long x = value ^ 0x9E3779B97F4A7C15L;

        for (int i = 0; i < rounds; i++) {
            x ^= x << 13;
            x ^= x >>> 7;
            x ^= x << 17;
        }

        // Mỗi phần tử trả [0, 65535], nên tổng
        // trong bộ thử phía dưới không tràn long.
        return x & 0xFFFFL;
    }

    static long aggregate(
        int size,
        int rounds,
        boolean parallel
    ) {
        IntStream source = IntStream.range(0, size);

        if (parallel) {
            source = source.parallel();
        }

        return source
            .mapToLong(i -> work(i, rounds))
            .sum();
    }

    static void assertEqual(int size, int rounds) {
        long sequential = aggregate(size, rounds, false);
        long parallel = aggregate(size, rounds, true);

        if (sequential != parallel) {
            throw new AssertionError(
                "Sai kết quả: size=" + size
                + ", rounds=" + rounds
            );
        }

        sink = sequential;
    }

    // Demo dùng median thô, không thay thế JMH.
    static double medianMillis(
        int size,
        int rounds,
        boolean parallel
    ) {
        long[] samples = new long[7];

        for (int i = 0; i < samples.length; i++) {
            long start = System.nanoTime();

            long result = aggregate(
                size, rounds, parallel
            );

            samples[i] = System.nanoTime() - start;
            sink = result;
        }

        Arrays.sort(samples);
        return samples[samples.length / 2] / 1_000_000.0;
    }

    public static void main(String[] args) {
        System.out.println(
            "Logical processors: "
            + Runtime.getRuntime().availableProcessors()
        );

        System.out.println(
            "Common pool parallelism: "
            + ForkJoinPool.commonPool().getParallelism()
        );

        int[] sizes = {100, 10_000, 100_000};
        int[] costs = {1, 200};

        for (int rounds : costs) {
            for (int size : sizes) {
                assertEqual(size, rounds);

                // Warmup sơ bộ trước khi đo.
                for (int i = 0; i < 4; i++) {
                    sink = aggregate(size, rounds, false);
                    sink = aggregate(size, rounds, true);
                }

                double seq = medianMillis(
                    size, rounds, false
                );

                double par = medianMillis(
                    size, rounds, true
                );

                double speedup = par == 0.0
                    ? Double.NaN
                    : seq / par;

                System.out.printf(
                    Locale.ROOT,
                    "N=%d, rounds=%d, seq=%.3f ms, "
                    + "par=%.3f ms, speedup=%.2f%n",
                    size, rounds, seq, par, speedup
                );
            }
        }
    }
}
```

### 17.1. Những gì có thể quan sát

Chương trình có sáu tổ hợp `(size, rounds)`. Người học có thể **tự điền bảng** sau khi chạy:

| `N` | `rounds` | `T_seq` | `T_par` | `T_seq/T_par` |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1 | Tự đo | Tự đo | Tự tính |
| 10.000 | 1 | Tự đo | Tự đo | Tự tính |
| 100.000 | 1 | Tự đo | Tự đo | Tự tính |
| 100 | 200 | Tự đo | Tự đo | Tự tính |
| 10.000 | 200 | Tự đo | Tự đo | Tự tính |
| 100.000 | 200 | Tự đo | Tự đo | Tự tính |

Kết quả **không phải lúc nào** cũng theo mẫu “N lớn là song song nhanh hơn”: mức độ tối ưu của JVM và giới hạn bộ nhớ có thể làm đường đo không đều. Nếu một lần có kết quả bất thường, cần đo lại với JMH và ghi nhận điều kiện môi trường.

### 17.2. Vì sao dùng primitive stream?

`IntStream.range` và `mapToLong` tránh phần lớn boxing của `Stream<Integer>`, giúp tập trung vào câu hỏi **chi phí mapper và overhead song song**. Một benchmark khác phải đánh giá thêm phí boxing khi workload thực sự dùng object stream.

### 17.3. Vì sao hàm `work` thuần?

`work(value, rounds)` chỉ dùng hai tham số và các biến local; nó không đọc clock, random hoặc state chung. Giá trị trả về của mỗi lần gọi xác định trong số học bit của Java.

`sink` trong chương trình là **biến hỗ trợ quan sát ở lớp đo**, không được tham gia tính giá trị của `work`. Điều đó phân biệt lõi tính toán thuần với phép đo có hiệu ứng.

### 17.4. Hạn chế của phép đo thủ công

Sử dụng median của 7 lượt và vài lần warmup **chưa đủ** để xử lý mọi sai lệch của JIT, inlining, GC, fork độc lập, interference và độ chính xác đo. Chương trình còn chạy các tổ hợp theo thứ tự cố định, có thể bị ảnh hưởng bởi warmup giữa các tổ hợp.

Không nên sử dụng một mốc ngưỡng suy ra từ chương trình này để thay đổi logic production mà không có xác minh bổ sung.

## 18. Kết quả benchmark phải đi cùng kiểm chứng tính đúng

Giả sử parallel implementation trả kết quả sai nhưng nhanh gấp 4: đó không phải thành công.

### 18.1. So sánh giá trị với cùng input

```java
List<Integer> input = List.of(2, 4, 6, 8);

long seq = input.stream()
    .mapToLong(Integer::longValue)
    .sum();

long par = input.parallelStream()
    .mapToLong(Integer::longValue)
    .sum();

if (seq != par || seq != 20L) {
    throw new AssertionError("Tổng không đúng");
}
```

Nếu nguồn là ordered List và kết quả là List có thứ tự, phải kiểm tra **`equals` theo vị trí** chứ không chỉ kiểm tra số lượng.

### 18.2. Phép giảm phải có luật đúng

```java
// Sai cho parallel reduction nếu làm gộp không kết hợp:
long wrong = Stream.of(10L, 3L, 2L)
    .parallel()
    .reduce(0L, (a, b) -> a - b);
```

Không có lý do để kỳ vọng phép trừ với identity 0 giữ kết quả theo các cách nhóm. Hãy dùng phép gộp có luật phù hợp (chẳng hạn cộng khi muốn tính tổng) và xác định cách xử lý tràn số.

### 18.3. Không sửa shared mutable state trong mapper

```java
List<Long> shared = new ArrayList<>();

// Không nên:
// IntStream.range(0, n).parallel()
//     .forEach(i -> shared.add(work(i, rounds)));
```

`ArrayList` không thread-safe cho các cập nhật đồng thời. Dùng pipeline trả giá trị và một terminal operation phù hợp thay vì bắt callback ghi vào một vùng chứa dùng chung.

### 18.4. Kiểm thử nhiều cách chia

Một Collector có combiner sai có thể chạy đúng tuần tự nhưng sai khi song song. Test nên **tự tạo các accumulator riêng và gộp theo nhiều cây**, kiểm tra identity/associativity. Chỉ gọi `stream.parallel()` một lần không bảo đảm phát hiện mọi lỗi của combiner.

### 18.5. Không benchmark hai semantics khác nhau

Nếu một bản dùng `findAny` và bản kia `findFirst`, kết quả được phép khác nhau. Nếu một bản dùng `unordered()` còn bản kia bảo toàn encounter order, không nên kết luận trực tiếp một bên “tốt hơn” nếu nghiệp vụ yêu cầu thứ tự.

Bước đầu tiên của so sánh công bằng: **xác nhận cả hai triển khai cùng hợp đồng và cùng lượng công việc cần thiết**.

## 19. Đánh giá toàn hệ thống: throughput, latency và độ bão hòa

Microbenchmark cho `map` không tự cho biết ứng dụng web có hoạt động tốt hơn khi 100 request cùng chạy hay không.

### 19.1. Throughput và latency có thể đi ngược nhau

Ví dụ giả định:

- Một request chạy tuần tự mất 50 ms CPU trên một core.
- Chạy song song có thể giảm latency của request đơn lẻ xuống 25 ms, nhưng sử dụng nhiều core trong khoảng đó.
- Nếu nhiều request đồng thời, mức sử dụng CPU tổng có thể tương tự hoặc cao hơn do overhead, làm throughput không tăng tương ứng.

Đây là mô hình định tính; con số thực phụ thuộc scheduling và workload. Không được kết luận “latency giảm một nửa thì throughput tăng gấp đôi”.

### 19.2. Latency đuôi quan trọng

Ngoài trung bình, cần đo:

- **p50:** trung vị thời gian response.
- **p95:** khoảng 95% response có thời gian không vượt giá trị đó trong mẫu đo.
- **p99:** phát hiện phần đuôi chậm quan trọng với SLA.
- **Error rate:** timeout, quá tải, hết bộ nhớ hoặc thất bại của adapter.
- **Throughput:** số request/giây tại mức tải đã định.

Một tối ưu giảm `T_avg` nhưng làm tăng p99 do GC hoặc tranh chấp pool có thể **không đáp ứng mục tiêu sản phẩm**.

### 19.3. CPU saturation và backpressure

Nếu CPU luôn bão hòa, tăng thêm parallel work chỉ tạo thêm cạnh tranh. Cần giới hạn mức concurrency, điều tiết đầu vào hoặc tối ưu thuật toán/dữ liệu trước.

Nếu callback gọi I/O, cũng cần quan sát thread pool, connection pool và hàng đợi, chứ không chỉ CPU%.

### 19.4. Đo dưới mức tải đại diện

Một thí nghiệm nên có ít nhất:

```text
Single request / môi trường gần rảnh
Tải vừa / số request đồng thời đại diện
Tải cao / gần giới hạn hệ thống
```

Mỗi mức tải đo cả latency và throughput; cùng một chiến lược song song có thể có điểm tối ưu khác nhau theo concurrency.

## 20. Quy trình thực tế để quyết định có song song hóa hay không

Một quy trình phù hợp cho đội phát triển:

1. **Xác định mục tiêu:** giảm latency một job, tăng throughput, tiết kiệm CPU hay đáp ứng SLA?
2. **Viết hợp đồng kết quả:** tính tổng, trả danh sách ordered, nhóm theo khóa, xử lý lỗi; xác định kết quả chính xác trước khi tối ưu.
3. **Phân loại workload:** CPU-bound, memory-bound hoặc I/O-bound.
4. **Đo baseline tuần tự** với dữ liệu representative và JVM đã warmup.
5. **Đo \(N\), \(C\) và phân phối chi phí:** số phần tử, chi phí trung vị/đuôi, record cực trị.
6. **Xem cách chia nguồn:** dải/mảng/list hay iterator/stream khó chia.
7. **Kiểm tra state và combiner:** pure mapper, dữ liệu không bị can thiệp, identity/associativity và ordered semantics.
8. **Tạo ma trận benchmark** theo kích thước và mức tính toán; dùng JMH cho microbenchmark.
9. **Quan sát CPU/memory/GC** và thử trên môi trường có CPU quota như production.
10. **Chạy load test** ở mức request concurrency đại diện.
11. **Xem điểm hòa vốn thực nghiệm:** có chênh lệch đáng kể và ổn định hay không?
12. **Quyết định và lưu kết quả đo:** chọn tuần tự/song song/thiết kế tác vụ khác, ghi rõ điều kiện và cách đo lại khi workload đổi.

### 20.1. Bảng chọn nhanh

| Tình huống | Hướng đánh giá |
| --- | --- |
| `N` nhỏ, callback cực rẻ | Ưu tiên tuần tự trước |
| `N` lớn, callback CPU-bound đắt, độc lập | Benchmark song song |
| `N` lớn nhưng chỉ cộng vài số primitive | Đo giới hạn memory bandwidth trước khi kỳ vọng tăng tốc |
| Một phần tử cực nặng, ít phần tử còn lại rẻ | Xem lại cách chia công việc nhỏ hơn |
| Nguồn khó chia | Đo chi phí Spliterator hoặc chuyển dữ liệu theo lô nếu hợp lý |
| Gộp Map lớn, nhiều khóa trùng | Profile chi phí combiner, contention và phân bố khóa |
| Bắt buộc giữ encounter order qua nhiều stateful ops | Đo overhead phối hợp, không tự bỏ ordered semantics |
| Callback gọi DB/HTTP | Dùng cơ chế I/O concurrency có giới hạn, không mặc định parallel stream |
| Nhiều request cùng cạnh tranh CPU | Đo throughput/p95 ở tải thật; tránh tối ưu chỉ cho một request |
| Kết quả không ổn định hoặc sai giữa hai đường | Sửa tính đúng và ranh giới state trước khi đo |

### 20.2. Khi nào chưa nên tối ưu?

Nếu số liệu chênh lệch nhỏ hơn biến động phép đo, logic mới phức tạp hơn hoặc workload thật chưa có vấn đề hiệu năng, **giữ giải pháp đơn giản, dễ bảo trì** thường hợp lý hơn.

Đừng tạo một ngưỡng chuyển song song quá phức tạp khi chưa có dữ liệu đủ tốt để chứng minh lợi ích của nó.

## 21. Những hiểu nhầm phổ biến

1. **“`parallel()` chắc chắn tăng tốc vì nhiều thread.”** Sai: overhead, tranh chấp và giới hạn phần tuần tự có thể khiến chậm hơn.
2. **“Chỉ kích thước `N` quyết định có nên parallel.”** Sai: còn `C`, cách chia, gộp, nguồn và mức tải.
3. **“Mỗi phần tử càng nhiều phép tính thì luôn song song tốt.”** Không: có thể phát sinh nhiều memory access, allocation hoặc trạng thái chia sẻ.
4. **“Tất cả phần tử đều tốn đúng cùng lượng công việc.”** Không: dữ liệu thực thường có phân phối chi phí lệch.
5. **“Chia đều số phần tử là chia đều tải.”** Sai khi \(C_i\) khác nhau.
6. **“Có 8 core thì ít nhất nhanh gấp 8.”** Sai: Amdahl, span, overhead và tài nguyên chung giới hạn tốc độ.
7. **“Không có lỗi race thì chắc chắn nhanh.”** Sai: pure/immutable bảo vệ suy luận nhưng không loại bỏ overhead.
8. **“`availableProcessors()` chính là mức tăng tốc.”** Sai: đó là thông tin môi trường, không phải benchmark.
9. **“Parallel Stream tạo một thread pool mới cho mỗi lời gọi.”** Không phải hợp đồng chung; implementation thông dụng sử dụng common ForkJoinPool.
10. **“Dữ liệu đầu vào có nhiều phần tử thì Spliterator luôn chia hiệu quả.”** Sai: đặc tính nguồn ảnh hưởng chi phí chia.
11. **“Dùng `map(expensive).count()` luôn đo được expensive.”** Sai: terminal `count` có thể tối ưu không thực thi mapper trong những trường hợp phù hợp.
12. **“Benchmark pipeline mà không gọi terminal operation là hợp lệ.”** Sai: Stream trung gian lazy.
13. **“Chạy `System.nanoTime()` một lần đủ để chọn thuật toán.”** Sai: JVM warmup, JIT, GC và noise làm kết luận yếu.
14. **“JMH tự làm một workload giả trở thành đại diện cho production.”** Sai: harness tốt không thay thế dữ liệu đúng.
15. **“Speedup > 1 ở một kích thước nghĩa là mọi kích thước đều nhanh hơn.”** Sai: ngưỡng hòa vốn phụ thuộc `N` và `C`.
16. **“Một checksum giống nhau chứng minh mọi tính chất Collector đúng.”** Chưa đủ: cần test identity/associativity và các trường hợp biên.
17. **“Cộng `double` song song luôn bằng từng bit với tuần tự.”** Sai: cách nhóm có thể thay đổi rounding.
18. **“`CONCURRENT` trên Collector chắc chắn nhanh hơn.”** Sai: còn contention và yêu cầu thread-safety của accumulator.
19. **“`List.copyOf` hoặc record loại bỏ mọi chi phí bộ nhớ.”** Sai: dữ liệu bất biến vẫn có chi phí cấp phát và GC.
20. **“Không cần giữ encounter order vì kết quả tổng có thể unordered.”** Phải xem hợp đồng của **pipeline cụ thể**, không tự thay đổi semantics.
21. **“`forEachOrdered` biến pipeline thành một pure function.”** Sai: nó chỉ quy định thứ tự action theo encounter order.
22. **“`CompletableFuture` hoặc virtual threads tăng CPU core.”** Sai: chúng là công cụ điều phối/concurrency, không tạo thêm phần cứng.
23. **“Microbenchmark giảm latency thì throughput web cũng tăng.”** Chưa chắc: nhiều request chia sẻ cùng tài nguyên.
24. **“CPU luôn bão hòa chứng minh song song hoạt động hiệu quả.”** Không: bão hòa có thể đến từ overhead, contention hoặc GC.
25. **“Có thể bỏ kết quả của phép tính khi đo để benchmark nhẹ hơn.”** Sai: dễ tạo dead-code elimination và không đo đúng công việc.
26. **“Nên hard-code threshold từ một laptop cho tất cả server.”** Sai: môi trường và workload quyết định điểm hòa vốn.
27. **“Một tối ưu không có số liệu vẫn tốt nếu code nhìn functional.”** Sai: tính thuần và hiệu năng là hai thuộc tính khác nhau, cần đánh giá riêng.
28. **“Tối ưu performance thì không cần integration/load test.”** Sai: transaction, I/O và tải nhiều request có giới hạn riêng.

## 22. Bài tập thực hành

**Bài 1 — Hai biến.** Giải thích vì sao `N=100` và chi phí mỗi phần tử rất cao có thể đáng thử parallel, trong khi `N=1_000_000` với phép cộng primitive rẻ vẫn có thể memory-bound.

**Bài 2 — Mô hình chi phí.** Với `N=1_000`, `C=0,02 ms`, `P_eff=3`, `T_fixed=1,8 ms`, tính `T_seq`, `T_par` và speedup theo mô hình minh họa.

**Bài 3 — Ngưỡng hòa vốn.** Giải bất đẳng thức `NC > T_fixed + NC/P_eff` với các giá trị của bài 2. Điểm hòa vốn thay đổi thế nào nếu `C` tăng gấp 10 nhưng các giả định khác giữ nguyên?

**Bài 4 — Amdahl.** Nếu 20% công việc bắt buộc tuần tự, 8 worker lý tưởng cho tốc độ tăng tối đa bao nhiêu? Vì sao kết quả không phải 8?

**Bài 5 — Work và span.** Một job gồm 10 tác vụ độc lập, mỗi tác vụ 10 ms, và một bước gộp 20 ms phải chạy sau tất cả. Ước tính `W` và `S` của đồ thị đơn giản đó. Nêu lý do tính toán lý tưởng không phản ánh đầy đủ runtime.

**Bài 6 — Phần tử lệch.** Dữ liệu có chi phí `[1,1,1,80]`. Chia đều số lượng hai–hai có thể lệch tải ra sao? Work stealing có thể giải quyết hoàn toàn một phần tử 80 không?

**Bài 7 — Terminal operation.** Vì sao `IntStream.range(0,n).map(expensive).count()` có thể không đo cost của `expensive`? Viết một terminal dùng thật giá trị của mapper.

**Bài 8 — Source.** So sánh khả năng chia của `IntStream.range` và một iterator lấy dữ liệu tuần tự. Vì sao cùng `N` và `C` vẫn có thể khác speedup?

**Bài 9 — CPU hay I/O.** Phân loại callback chỉ làm số học, callback đọc file/network và callback chủ yếu copy mảng lớn. Với mỗi loại, mô tả một rủi ro khi chọn `parallelStream`.

**Bài 10 — Boxing.** Viết hai pipeline tính tổng với `IntStream` và `Stream<Integer>`. Nêu các chi phí bổ sung có thể xuất hiện trong phiên bản boxed.

**Bài 11 — Kiểm thử đúng.** Trước khi so tốc độ, viết test `sequential(input).equals(parallel(input))`. Những luật nào vẫn cần kiểm tra cho custom Collector?

**Bài 12 — Associativity.** Phép gộp `(a,b)->a-b` có phù hợp với parallel reduction không? Dùng ba số minh họa.

**Bài 13 — Double.** Với `(1e16,-1e16,1)`, vì sao hai cây cộng có thể khác? Cần thiết lập chính sách kiểm thử nào nếu dùng double?

**Bài 14 — Ordered.** Một pipeline `sorted().limit(100)` trên ordered source khác với `unordered().limit(100)` ở đâu? Có nên benchmark chúng như hai implementation cùng semantics không?

**Bài 15 — Collector.** Khi `groupingBy` tạo Map có hàng trăm nghìn khóa và `groupingByConcurrent` xử lý nhiều giá trị trùng khóa, những chi phí nào cần đo?

**Bài 16 — JMH.** Nêu vai trò `@Param`, `@Warmup`, `@Measurement`, `@Fork` và giá trị trả về của `@Benchmark` trong ví dụ JMH.

**Bài 17 — Đọc kết quả.** Với cùng workload, đo được `T_seq=12 ms`, `T_par=8 ms`, tốc độ tăng là bao nhiêu? Vì sao vẫn cần lặp lại trong nhiều fork và tải đại diện?

**Bài 18 — Load test.** Giải thích vì sao một job song song nhanh hơn khi chạy đơn lẻ vẫn có thể làm p95 response xấu đi khi server nhận nhiều request.

**Bài 19 — Thiết kế ma trận.** Đề xuất ít nhất ba giá trị `N`, ba mức cost per item và hai phân bố uniform/skewed. Nêu dữ liệu cần ghi trong kết quả.

**Bài 20 — Quyết định thực tế.** Một dịch vụ tính báo giá 20 dòng hàng cho mỗi request, nhận 500 request/giây và có CPU quota thấp. Bạn sẽ ưu tiên benchmark `parallelStream` trên từng request hay tối ưu thuật toán và đo throughput dưới tải? Giải thích dựa trên mô hình chi phí.

### Gợi ý đáp án

- **Bài 1:** Kích thước quyết định số việc có thể chia, còn chi phí mỗi phần tử quyết định lượng computation hữu ích để bù overhead; memory-bound có thể bão hòa băng thông dù `N` rất lớn.
- **Bài 2:** `T_seq=1_000×0,02=20 ms`; `T_par≈1,8+20/3=8,47 ms`; speedup `≈20/8,47≈2,36` theo giả định.
- **Bài 3:** `N>135` theo mô hình; tăng `C` gấp 10 làm ngưỡng lý thuyết giảm khoảng 10 lần, nếu mọi yếu tố khác thực sự không đổi.
- **Bài 4:** `1/(0,2+0,8/8)=3,33` lần lý tưởng; phần tuần tự và overhead giới hạn lợi ích.
- **Bài 5:** Tổng work `10×10+20=120 ms`; span `10+20=30 ms` vì mười tác vụ có thể cùng chạy rồi mới gộp; chưa tính scheduling và tranh chấp.
- **Bài 6:** Một nhóm có thể nhận phần tử 80 và nhóm kia chỉ có các phần tử nhẹ; work stealing giúp khi có task chia được, nhưng không thể tự cắt một callback 80 thành những phần độc lập.
- **Bài 7:** `count()` có thể dùng kích thước nguồn mà không chạy mapper; dùng `mapToLong(...).sum()` và tiêu thụ kết quả.
- **Bài 8:** Range/mảng dễ chia theo vị trí; iterator tuần tự có thể tạo nút thắt khi cấp dữ liệu và `trySplit` kém.
- **Bài 9:** Số học: kiểm tra overhead/CPU saturation; I/O: blocking/rate limits, dùng bounded concurrency; copy mảng: memory bandwidth/cache.
- **Bài 10:** Primitive dùng `IntStream.range(...).mapToLong(...).sum()`; boxed thêm `boxed()`, `map(...)` và unbox, có thể tăng allocation.
- **Bài 11:** Kiểm tra identity, associativity, cách gộp phân đoạn rỗng, non-interference, thứ tự nếu ordered và supplier tạo container độc lập.
- **Bài 12:** Không phù hợp: `(10-3)-2=5` còn `10-(3-2)=9`.
- **Bài 13:** Làm tròn dấu phẩy động khiến kết quả nhóm khác nhau; xác định tolerance và thuật toán phù hợp, không mặc định exact equality.
- **Bài 14:** Bỏ order có thể cho phép chọn tập phần tử khác ở `limit`, nên không coi hai pipeline tương đương về semantics nếu cần top 100 theo thứ tự.
- **Bài 15:** Chi phí merge Map, số khóa, phân bố khóa hot, contention trong concurrent map, memory/GC và yêu cầu encounter order.
- **Bài 16:** `@Param` tạo ma trận input; warmup cho JVM ổn định hơn; measurement thu mẫu; fork dùng JVM độc lập; giá trị trả về giúp giữ công việc có thể quan sát bởi harness.
- **Bài 17:** Speedup `12/8=1,5`; cần độ biến thiên, cùng cấu hình và load test để biết kết quả ổn định/đại diện.
- **Bài 18:** Nhiều request tranh chấp chung CPU/common pool/GC, tăng queueing và contention dù một request riêng có latency tốt hơn.
- **Bài 19:** Ví dụ `N={100,10_000,100_000}`, `rounds={1,50,500}`, hai phân bố uniform/skewed; ghi version JDK, CPU quota, kết quả đúng, thời gian, độ biến thiên, memory, seed và pool.
- **Bài 20:** Với chỉ 20 dòng mỗi request và quota thấp, overhead song song trên từng request có thể lớn. Ưu tiên đo CPU profile, tối ưu logic/boxing, load test p95/throughput; chỉ thử parallel khi số liệu cho thấy chi phí mỗi dòng đủ nặng và còn CPU.

## Kết luận

**Đánh giá tải song song phải bắt đầu từ cả kích thước dữ liệu và chi phí từng phần tử**, không chỉ từ số lõi CPU hoặc việc đổi `stream()` thành `parallelStream()`. Trong mô hình sơ bộ, công việc hữu ích tăng theo \(N\times C\), còn song song hóa có thêm chi phí phân chia, phân lịch, gộp và sử dụng tài nguyên chung. Vì vậy luôn tồn tại những miền mà tuần tự là lựa chọn tốt hơn, và những miền có cơ hội tăng tốc khi công việc đủ lớn, độc lập và phân chia hiệu quả.

Các **pure functions** và **immutable values** giúp tách logic tính toán khỏi trạng thái chia sẻ, nhờ đó song song hóa dễ kiểm chứng hơn. Nhưng chúng không loại bỏ chi phí truy cập bộ nhớ, GC, load imbalance, giới hạn Amdahl hay các ràng buộc thứ tự. Đặc biệt, **một kernel CPU-bound**, **một callback I/O-bound** và **một phép gộp Map lớn** phải được đo và thiết kế khác nhau.

Thực hành hiệu quả là **xác nhận tính đúng trước**, xây một ma trận `N × cost/item × distribution`, đo JVM bằng công cụ phù hợp như **JMH**, quan sát CPU/bộ nhớ/GC, rồi kiểm tra **latency và throughput dưới tải thực tế**. Quyết định chọn tuần tự hay song song cần dựa trên **hợp đồng kết quả và số liệu lặp lại được**, không phải vào kỳ vọng rằng nhiều thread luôn nhanh hơn.
