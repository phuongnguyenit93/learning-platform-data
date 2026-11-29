# Đếm, tính tổng, trung bình và thống kê

Một pipeline **DATA_PROCESSING** đọc sự kiện bán hàng, chuẩn hóa mã sản phẩm, lọc record không thuộc báo cáo, loại bản gửi lại, join dữ liệu tham chiếu rồi nhóm doanh thu theo danh mục. Người dùng cần biết **bao nhiêu giao dịch hợp lệ**, **tổng tiền**, **giá trị trung bình**, **nhỏ nhất/lớn nhất** và đôi khi thêm các thống kê như phương sai. Trong Java 17, các `Collector` có sẵn như `counting()`, `summingLong()`, `averagingLong()` và `summarizingLong()` giúp biểu diễn những phép này rất gọn.

Tuy vậy, một công thức đúng về cú pháp chưa chắc đúng về nghiệp vụ. `counting()` đếm **các phần tử được chuyển đến collector**, không tự nhận biết bản ghi trùng. `summingLong()` cộng giá trị kiểu `long` nhưng không tự bảo đảm không tràn số. `averagingLong()` trả `double`, vốn không phải biểu diễn thập phân chính xác của mọi khoản tiền. Nếu một nhóm có 2 giao dịch và nhóm khác có 20 giao dịch, **trung bình của hai trung bình nhóm** không phải trung bình của cả 22 giao dịch. Trong streaming hoặc xử lý phân tán, retry, cửa sổ thời gian và phép merge partial result lại thêm những điều kiện về độ đúng.

Bài thuộc chương **Collector** trong module **DATA_PROCESSING**. Ta sẽ học các cách đếm, tính tổng, trung bình và thống kê bằng Java Collections và Stream API; phân biệt phép đếm record với hiệu lực nghiệp vụ đã commit; lựa chọn kiểu số, kiểm chứng kết quả, và áp dụng cho batch, streaming, phân tán, state, backpressure cùng các ranh giới công bố đầu ra.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Stream.count()`, `Collectors.counting()`, `Collectors.counting()` làm downstream và `COUNT(DISTINCT)` theo khóa nghiệp vụ.
2. Sử dụng `summingInt`, `summingLong`, `summingDouble` và các Stream primitive để tính tổng theo đúng đơn vị.
3. Sử dụng `averagingInt`, `averagingLong`, `averagingDouble`; giải thích trường hợp rỗng, làm tròn, độ chính xác và trung bình có trọng số.
4. Đọc `IntSummaryStatistics`, `LongSummaryStatistics` và `DoubleSummaryStatistics` từ `summarizingInt/Long/Double`.
5. Kết hợp `groupingBy`, `partitioningBy`, `mapping`, `filtering`, `collectingAndThen` và `teeing` ở những trường hợp thích hợp.
6. Thiết kế collector tự định nghĩa với `supplier`, `accumulator`, `combiner`, `finisher` để kiểm tra overflow và xuất thống kê bất biến.
7. Phân biệt thống kê chính xác và gần đúng; biết rằng variance, percentile và distinct-count không tự xuất hiện từ `summarizingLong`.
8. Gộp các kết quả một phần theo `(sum,count,min,max)` thay vì cộng các average, bảo vệ đúng key/currency/window.
9. Viết chương trình Java 17 hoàn chỉnh, có khử trùng lặp theo event ID, thống kê theo danh mục và đối soát bằng baseline.
10. Kiểm thử collector khi input rỗng, có số âm, record trùng, vượt giới hạn số, parallel/retry và dữ liệu đến muộn.

## 2. Trước khi đếm: xác định tập dữ liệu đang thống kê

Xét tám **lượt nhận** trong một batch, gồm một heartbeat và một bản gửi lại:

| Lượt nhận | Event ID | Loại | Currency | Category | Amount (cent) | Vai trò |
|---:|---|---|---|---|---:|---|
| 1 | E-01 | SALE | USD | PHONE | 1.200 | Hợp lệ |
| 2 | E-02 | SALE | USD | BOOK | 500 | Hợp lệ |
| 3 | H-01 | HEARTBEAT | — | — | 0 | Control event |
| 4 | E-03 | SALE | USD | PHONE | 300 | Hợp lệ |
| 5 | E-04 | SALE | USD | LAPTOP | 2.500 | Hợp lệ |
| 6 | E-05 | CORRECTION | USD | PHONE | -100 | Delta sửa hợp lệ theo giả định |
| 7 | E-03 | SALE | USD | PHONE | 300 | Bản gửi lại, cùng ID/payload |
| 8 | E-06 | SALE | USD | BOOK | 200 | Hợp lệ |

Những đại lượng khác nhau:

```text
Số lượt nguồn được đọc (read attempts) = 8
Số lượt SALE/CORRECTION sau lọc        = 7
Số event nghiệp vụ duy nhất             = 6
Số heartbeat bị lọc                     = 1
Số bản gửi lại bị dedup                 = 1
Tổng các event hợp lệ duy nhất          = 4.600 cent
Trung bình theo event duy nhất          = 4.600 / 6 cent
```

Đặt `counting()` **trước** khử trùng lặp sẽ cho 7, không phải 6. Đặt nó trên nguồn thô sẽ cho 8. Không phép collector nào tự biết “giao dịch hợp lệ” nghĩa là gì: pipeline phải xác định rõ **đơn vị đếm**, nguồn, bộ lọc, khóa khử trùng lặp, correction và phạm vi window trước.

### 2.1. Đơn vị đếm và mẫu số phải rõ ràng

| Muốn đếm | Tập đưa vào phép đếm | Lưu ý |
|---|---|---|
| Lượt nhận từ broker | Mọi lần callback nhận record | Retry có thể tăng số lượt |
| Record đã parse thành công | Chỉ bản ghi qua parse/validation | Có thể gồm duplicate |
| Event duy nhất | Tập khử trùng lặp theo identity ổn định | Cùng orderId có thể có revision khác |
| Giao dịch SALE hợp lệ | Event đã lọc đúng `kind` và policy | Không đồng nhất với CORRECTION |
| Đóng góp cho nhóm | Event có effect theo group/window | Một event có thể góp nhiều sliding windows |
| Dòng kết quả đã công bố | Output facts hoặc aggregate rows | Số nhóm khác số event |
| Sự kiện đã commit | Ledger/marker bền vững theo transaction | Không dùng log/metric attempt thay thế |

### 2.2. Không đếm bản ghi lỗi thành giao dịch 0 đồng

Nếu `amountCents` không parse được, việc biến thành 0 rồi cho qua `counting()` khiến số lượng giao dịch trông đầy đủ nhưng tổng có thể thiếu. Phải quyết định **STOP / SKIP / QUARANTINE** theo hợp đồng và chỉ thống kê trên tập được chấp nhận. Nếu một nhóm vẫn còn quarantine, báo cáo có thể cần nhãn `PROVISIONAL` hoặc chặn `FINAL`.

## 3. Bảng chọn nhanh các API Collector

| Nhu cầu | Collector / API | Kiểu kết quả | Lưu ý |
|---|---|---|---|
| Đếm cả Stream | `stream.count()` | `long` | Terminal; có thể tối ưu từ kích thước nguồn |
| Đếm làm downstream | `Collectors.counting()` | `Long` | Hữu ích trong `groupingBy` |
| Tổng `int` | `Collectors.summingInt(mapper)` | `Integer` | Có thể overflow kiểu `int` |
| Tổng `long` | `Collectors.summingLong(mapper)` | `Long` | Có thể overflow kiểu `long` |
| Tổng `double` | `Collectors.summingDouble(mapper)` | `Double` | Sai số floating point, NaN/Infinity |
| Trung bình số nguyên | `averagingInt/Long(mapper)` | `Double` | Trả 0.0 khi không có phần tử |
| Trung bình số thực | `averagingDouble(mapper)` | `Double` | Phụ thuộc thứ tự và precision |
| Đếm/tổng/min/max/avg | `summarizingInt/Long/Double(mapper)` | `*SummaryStatistics` | Đọc nhiều chỉ tiêu sau một collect |
| Đếm nhóm | `groupingBy(classifier, counting())` | `Map<K,Long>` | Mỗi nhóm đếm phần tử tới collector |
| Tổng nhóm | `groupingBy(classifier, summingLong(...))` | `Map<K,Long>` | Phải giữ đúng currency/đơn vị |
| Thống kê nhóm | `groupingBy(classifier, summarizingLong(...))` | `Map<K,LongSummaryStatistics>` | Result statistics là object mutable |
| Đếm hai nhánh điều kiện | `partitioningBy(predicate, counting())` | `Map<Boolean,Long>` | Luôn có hai partition boolean trong kết quả |
| Kết hợp hai phép collect | `teeing(c1,c2,merger)` | Tùy merger | Java 12+, không tự tránh việc dùng nhiều state |

Các kết quả `Long`/`Double` là wrapper vì generic `Collector` phải trả reference type. Với một phép đếm/tổng đơn lẻ, `LongStream.count()` hoặc `mapToLong(...).reduce(...)` có thể hợp lý hơn việc tạo Map.

## 4. Đếm với `Stream.count()`

```java
long allRecords = source.stream().count();

long saleAttempts = source.stream()
        .filter(e -> "SALE".equals(e.kind()))
        .count();
```

`count()` trả số phần tử của Stream sau các phép toán trước nó; nó không nhìn vào giá trị số của các phần tử. Với một `List` có kích thước biết trước và chuỗi thao tác giữ nguyên số phần tử, Java 17 có thể suy số lượng mà không phải chạy callback trung gian.

### 4.1. Đừng đo số effect bằng `peek`

```java
// SAI: không có bảo đảm rằng peek sẽ thực thi trên mọi phần tử.
long count = source.stream()
        .peek(row -> writeRevenue(row))
        .count();
```

Khi nguồn có `SIZED` và phép toán không làm đổi số lượng, `count()` có thể bỏ qua traversal nên `writeRevenue` không được gọi. Ngay cả khi callback chạy, nó vẫn không có transaction, idempotency và recovery thích hợp. Đếm đã commit cần dựa vào **kết quả/ledger bền vững**, không phải số lần `peek` hay `logger.info`.

### 4.2. Đếm sau lọc

```java
long positiveSales = accepted.stream()
        .filter(e -> e.amountCents() > 0L)
        .count();
```

Lưu ý: nếu `CORRECTION -100` được chấp nhận nhưng bạn chỉ đếm số tiền dương, kết quả không còn là “tất cả event nghiệp vụ”. Hãy đặt tên `positiveSales` thay vì `transactionCount` mơ hồ.

### 4.3. Đếm distinct khác đếm toàn bộ

```java
long distinctIds = accepted.stream()
        .map(Event::eventId)
        .distinct()
        .count();
```

Phép này đếm distinct theo `equals/hashCode` của ID, có thể giữ state theo số distinct. Nó **không** kiểm tra trường hợp cùng ID nhưng payload mâu thuẫn. Nếu business correction mang ID mới, phải giữ lại; nếu dedup theo `orderId`, bạn có thể làm mất correction hợp lệ.

## 5. `Collectors.counting()`: phép đếm làm downstream

`counting()` đặc biệt hữu ích khi mỗi nhóm cần giá trị đếm riêng:

```java
Map<String, Long> countByCategory = accepted.stream()
        .collect(Collectors.groupingBy(
                Event::category,
                Collectors.counting()));
```

Giả sử đã có sáu event duy nhất ở mục 2:

| Category | Count |
|---|---:|
| BOOK | 2 |
| LAPTOP | 1 |
| PHONE | 3 |

Các biến `accepted` và `Event` trong đoạn ngắn được định nghĩa đầy đủ ở ví dụ chạy được tại mục 16.

### 5.1. Đếm sau `groupingBy` có cùng ý nghĩa với `count()` không?

```java
long global = accepted.stream().count();
long grouped = countByCategory.values().stream()
        .mapToLong(Long::longValue)
        .sum();
```

Khi **mỗi event thuộc đúng một category** và không có overflow, `global == grouped`. Nhưng điều này không còn đúng nếu:

- Một event được `flatMap` thành nhiều cặp join;
- Một event đóng góp vào nhiều sliding windows;
- Một event bị lọc ở một nhánh mà không ở nhánh khác;
- Một category null gây lỗi hoặc bị route theo chính sách khác;
- Grouped partial results bị gộp trùng do task retry.

Không lấy đẳng thức này làm bất biến chung cho mọi pipeline.

### 5.2. `groupingBy` và key null

Theo hợp đồng của `Collectors.groupingBy` trong JDK, classifier không được trả `null` cho một phần tử. Nếu category thiếu, hãy **validate/QUARANTINE** hoặc dùng nhóm `UNKNOWN` khi hợp đồng cho phép, không tùy tiện trả null rồi trông chờ Map xử lý.

### 5.3. Khi chỉ cần tổng số lượng

```java
long count = accepted.size(); // Nếu accepted đã là List ổn định.
```

Đừng tạo Map chỉ để rồi cộng các count khi bạn chưa cần chia nhóm. Chọn API đơn giản nhất phản ánh đúng đầu vào và hợp đồng.

## 6. Tính tổng: `summingInt`, `summingLong`, `summingDouble`

```java
long totalCents = accepted.stream()
        .collect(Collectors.summingLong(Event::amountCents));

Map<String, Long> sumByCategory = accepted.stream()
        .collect(Collectors.groupingBy(
                Event::category,
                Collectors.summingLong(Event::amountCents)));
```

Đối với ví dụ:

```text
PHONE  = 1200 + 300 - 100 = 1400 cent
BOOK   = 500 + 200         = 700 cent
LAPTOP = 2500              = 2500 cent
TOTAL  = 1400 + 700 + 2500 = 4600 cent
```

### 6.1. Chọn kiểu cộng phù hợp với miền dữ liệu

| Miền số | Mapper thường dùng | Vấn đề cần xử lý |
|---|---|---|
| Số lượng nhỏ trong `int` | `summingInt` | Overflow `int` |
| Tiền theo cent hoặc số lượng lớn | `summingLong` | Overflow `long` |
| Đại lượng đo xấp xỉ | `summingDouble` | Floating error, NaN, Infinity |
| Tiền thập phân/độ chính xác lớn | `BigDecimal` với `reducing` hoặc collector riêng | Scale, rounding, loại currency |
| Số nguyên vượt `long` | `BigInteger` | Bộ nhớ/CPU cao hơn, cần kiểm chứng |

Lựa chọn kiểu số còn phụ thuộc **đơn vị**. Không cộng giá trị USD cent với VND đồng hoặc milliseconds với seconds trước khi có quy tắc chuyển đổi rõ ràng.

### 6.2. Tránh tràn số trước khi vào collector

```java
// Nguy hiểm nếu quantity * unitPriceCents thực hiện ở int:
// .collect(summingLong(x -> x.quantity() * x.unitPriceCents()));

// Nếu cả hai trường là int, chuyển sang long trước khi nhân:
.collect(Collectors.summingLong(
        x -> (long) x.quantity() * x.unitPriceCents()));
```

Nhưng cast lên `long` vẫn có thể không đủ nếu tích thực vượt phạm vi `long`. Khi cần bắt overflow:

```java
long lineCents = Math.multiplyExact(
        (long) quantity,
        (long) unitPriceCents);
```

Đoạn trên chỉ có ý nghĩa khi `quantity` và `unitPriceCents` được định nghĩa; ví dụ minh họa ưu tiên kiểm tra số học. **`summingLong` không tự dùng `Math.addExact`** để phát hiện overflow.

### 6.3. Cộng số nguyên với kiểm tra overflow

```java
long checkedTotal = accepted.stream()
        .mapToLong(Event::amountCents)
        .reduce(0L, Math::addExact);
```

Với tổng các giá trị nằm trong miền `long`, code bắt overflow trung gian thay vì im lặng wrap. Trong phép reduce song song, các nhóm cộng có thể khác thứ tự; **một tổng toán học cuối cùng vừa `long` chưa bảo đảm mọi partial sum trung gian đều vừa `long`**. Nếu nghiệp vụ yêu cầu độc lập tuyệt đối với thứ tự cộng và vượt miền tạm thời, dùng `BigInteger` hoặc kiểu số có phạm vi đủ rộng, rồi kiểm tra range ở ranh giới output.

### 6.4. `summingDouble` không phải công cụ mặc định tính tiền

`double` biểu diễn số thực nhị phân, nên nhiều giá trị thập phân như 0,1 không có biểu diễn chính xác. Thứ tự cộng cũng có thể làm kết quả khác ở chữ số cuối. `Collectors.summingDouble` có kỹ thuật cộng bù trong JDK nhưng vẫn không biến floating point thành số tiền thập phân chính xác; khi có NaN/Infinity hoặc giá trị lớn nhỏ chênh nhau, cần chính sách riêng.

Với tiền, thường dùng **số nguyên đơn vị nhỏ nhất** hoặc `BigDecimal` có scale và rounding đã định. Với telemetry xấp xỉ, `double` có thể phù hợp khi sai số được chấp nhận.

## 7. Tính trung bình: ý nghĩa thống kê phải đi trước API

Trung bình cộng của `n` giá trị:

\[
\bar{x} = \frac{\sum_{i=1}^{n} x_i}{n}
\]

Java cung cấp:

```java
double meanCents = accepted.stream()
        .collect(Collectors.averagingLong(Event::amountCents));

Map<String, Double> averageByCategory = accepted.stream()
        .collect(Collectors.groupingBy(
                Event::category,
                Collectors.averagingLong(Event::amountCents)));
```

Với sáu event hợp lệ:

| Nhóm | Count | Sum (cent) | Average (cent/event) |
|---|---:|---:|---:|
| PHONE | 3 | 1.400 | 466,666… |
| BOOK | 2 | 700 | 350 |
| LAPTOP | 1 | 2.500 | 2.500 |
| **Toàn bộ** | **6** | **4.600** | **766,666…** |

**Số thập phân vô hạn** như 466,666… cần quy tắc làm tròn khi hiển thị. `averagingLong` trả `Double`; không suy rằng nó lưu kết quả decimal chính xác hoặc mang một quy tắc rounding tiền tệ đã được nghiệp vụ phê duyệt.

### 7.1. Trung bình của các trung bình thường sai

Nếu lấy trung bình đều ba giá trị trung bình category:

```text
(466,666… + 350 + 2500) / 3 ≈ 1105,56
```

Đây là **trung bình của ba category** với trọng số bằng nhau, không phải **trung bình mỗi event**. Mỗi nhóm có số record khác nhau.

Muốn trung bình toàn bộ:

```text
globalAverage = SUM(groupSum) / SUM(groupCount)
              = 4600 / 6
              ≈ 766,67 cent/event
```

Trường hợp lấy trung bình các trung bình **có thể** đúng nếu mọi nhóm có cùng số phần tử, hoặc nghiệp vụ thực sự muốn “trung bình theo nhóm với trọng số đều”; phải đặt tên báo cáo rõ ràng.

### 7.2. Trung bình gia quyền

Với từng nhóm `g` có trung bình `avg_g` và trọng số `n_g`:

\[
\bar{x}=\frac{\sum_g n_g\bar{x}_g}{\sum_g n_g}
=\frac{\sum_g \mathrm{sum}_g}{\sum_g \mathrm{count}_g}
\]

Trong xử lý phân tán, việc giữ **`(sum,count)`** để merge chính là cách làm trung bình có trọng số theo số record; không cần tính average trung gian rồi mang average đi merge.

### 7.3. Trung bình tiền với `BigDecimal`

Ví dụ tính trung bình từ một `sumCents` và `count` đã đối soát:

```java
Optional<BigDecimal> averageCents =
        count == 0L
        ? Optional.empty()
        : Optional.of(
            BigDecimal.valueOf(sumCents).divide(
                BigDecimal.valueOf(count),
                2,
                RoundingMode.HALF_UP));
```

`HALF_UP` ở đây chỉ là **quy tắc làm tròn minh họa**, không phải mặc định bắt buộc cho mọi nghiệp vụ; nhiều hệ tài chính dùng `HALF_EVEN` hoặc quy định riêng. `2` chữ số thập phân ở đơn vị **cent** cũng chỉ là lựa chọn hiển thị/đo lường; hãy quyết định có cần giữ trung bình phân số chính xác hay không.

Không dùng `new BigDecimal(double)` khi muốn giữ một giá trị decimal dự kiến: nó phản ánh chính xác binary double đầu vào, không nhất thiết là giá trị thập phân người viết mong đợi. Với nguồn decimal chuẩn, parse `BigDecimal` trực tiếp từ chuỗi hoặc `BigDecimal.valueOf(...)` theo hợp đồng.

## 8. Trường hợp rỗng: `0` có thể khác “không có dữ liệu”

Với nguồn rỗng:

```java
long count = Stream.<Long>empty()
        .collect(Collectors.counting());           // 0

long sum = Stream.<Long>empty()
        .collect(Collectors.summingLong(Long::longValue)); // 0

double avg = Stream.<Long>empty()
        .collect(Collectors.averagingLong(Long::longValue)); // 0.0
```

Đây là **giá trị identity của các collector**, không phải bằng chứng rằng “không có doanh thu”. Trong một dashboard, nếu nguồn còn offline hoặc chưa có snapshot hoàn chỉnh, nên biểu diễn `NO_DATA`/`INCOMPLETE` thay vì tự công bố doanh thu bằng 0.

### 8.1. Có key nhưng không có record sau lọc

`groupingBy` kết hợp `Collectors.filtering` có thể giữ một nhóm được tạo từ nguồn ban đầu nhưng downstream nhận **0 record**:

```java
Map<String, Long> positiveCountByCategory =
        accepted.stream().collect(Collectors.groupingBy(
            Event::category,
            Collectors.filtering(
                e -> e.amountCents() > 0L,
                Collectors.counting())));
```

Nếu một category chỉ có correction âm, group vẫn có thể xuất hiện với `count=0`. Nhưng nếu gọi `filter` **trước** `groupingBy`, category không còn record sẽ **vắng mặt** trên Map.

| Pipeline | Với group chỉ có event không qua predicate |
|---|---|
| `stream.filter(p).collect(groupingBy(k,counting()))` | Thường **không có key** |
| `stream.collect(groupingBy(k,filtering(p,counting())))` | **Có key**, value `0` nếu group đã được tạo |

Sự khác biệt này quan trọng cho báo cáo yêu cầu mọi category xuất hiện. Nếu một category **không tồn tại ở input**, `groupingBy` không tự sinh category trống; cần join với danh mục reference đầy đủ để tạo zero buckets theo hợp đồng.

## 9. `summarizingInt`, `summarizingLong` và `summarizingDouble`

Khi cần `count, sum, min, max, average` cho cùng một đại lượng, dùng `summarizingLong` thay vì collect năm lần:

```java
LongSummaryStatistics stats = accepted.stream()
        .collect(Collectors.summarizingLong(Event::amountCents));

long n = stats.getCount();
long sum = stats.getSum();
long min = stats.getMin();
long max = stats.getMax();
double average = stats.getAverage();
```

Các lớp thống kê tương ứng:

| Collector | Kiểu kết quả | Đơn vị dùng cho các trường |
|---|---|---|
| `summarizingInt` | `IntSummaryStatistics` | count long, sum long, min/max int, avg double |
| `summarizingLong` | `LongSummaryStatistics` | count/sum/min/max long, avg double |
| `summarizingDouble` | `DoubleSummaryStatistics` | count long, sum/min/max/avg double |

`IntSummaryStatistics` dùng `long` để tích lũy sum của input `int`. `LongSummaryStatistics` sum là `long` nên có nguy cơ overflow; `DoubleSummaryStatistics` dùng số thực nhị phân, cần tính đến NaN/Infinity và sai số.

### 9.1. Thống kê theo từng danh mục

```java
Map<String, LongSummaryStatistics> byCategory =
        accepted.stream().collect(Collectors.groupingBy(
                Event::category,
                TreeMap::new,
                Collectors.summarizingLong(Event::amountCents)));
```

Với dữ liệu mục 2:

| Nhóm | Count | Sum | Min | Max | Avg |
|---|---:|---:|---:|---:|---:|
| BOOK | 2 | 700 | 200 | 500 | 350 |
| LAPTOP | 1 | 2.500 | 2.500 | 2.500 | 2.500 |
| PHONE | 3 | 1.400 | -100 | 1.200 | 466,666… |

Min âm ở PHONE **có thể đúng** nếu một event CORRECTION là delta âm hợp lệ. Nếu mục tiêu là “giá trị đơn hàng gốc nhỏ nhất”, không được trộn SALE và CORRECTION rồi đặt tên min là min đơn hàng; phải lọc lại tập theo nghiệp vụ.

### 9.2. Vì sao tên `SummaryStatistics` chưa có nghĩa “mọi thống kê”?

Các lớp này chủ yếu cung cấp năm đại lượng: `count`, `sum`, `min`, `max` và `average`. **Không tự cung cấp**:

- Median hoặc percentiles p50/p95/p99;
- Mode;
- Variance/standard deviation;
- `COUNT(DISTINCT)`;
- Top-k;
- Khoảng tin cậy, sai số hoặc trọng số không đều.

Những phép này cần collector/thuật toán và state riêng, nhất là khi phải merge trên nhiều partition.

### 9.3. Dữ liệu rỗng có min/max đặc biệt

```java
LongSummaryStatistics empty = Stream.<Long>empty()
        .collect(Collectors.summarizingLong(Long::longValue));

System.out.println(empty.getCount());   // 0
System.out.println(empty.getSum());     // 0
System.out.println(empty.getAverage()); // 0.0
System.out.println(empty.getMin());     // Long.MAX_VALUE
System.out.println(empty.getMax());     // Long.MIN_VALUE
```

Không công bố `Long.MAX_VALUE` là “giá trị nhỏ nhất” của một tập rỗng. Hãy **kiểm tra `count == 0` trước** và chuyển min/max thành `OptionalLong.empty()` hoặc một trạng thái `NO_DATA` ở API của bạn.

### 9.4. `SummaryStatistics` là đối tượng mutable

Các lớp statistics có phương thức `accept` và `combine`, được thiết kế để tích lũy. Nếu result Map được đưa ra cho consumer có quyền gọi `accept`, họ có thể sửa số liệu thống kê sau collect. Khi công bố, nên chuyển sang **immutable record** chứa count/sum/min/max/average và version/visibility tương ứng, thay vì để consumer chỉnh đối tượng thống kê nội bộ.

## 10. Số thực, NaN, Infinity và cách diễn giải

```java
DoubleSummaryStatistics latencyStats = latencies.stream()
        .collect(Collectors.summarizingDouble(
                Double::doubleValue));
```

`latencies` ở đây tượng trưng cho một collection `Double` chứa độ trễ đã validate. Cần phân biệt:

- **NaN** không phải một giá trị độ trễ thông thường; có thể làm tổng/trung bình hoặc min/max mang NaN theo API.
- **Positive/negative infinity** có thể làm tổng không hữu hạn; không phải mặc nhiên là một độ trễ đo được hợp lệ.
- Thứ tự cộng các `double` có thể đổi kết quả do làm tròn.
- `-0.0` và `+0.0` có sắc thái so sánh khác ở một số thao tác.
- `DoubleSummaryStatistics` vẫn là collector của số đã đi qua pipeline, không tự phát hiện dữ liệu bị trùng do retry.

Một policy điển hình cho metrics độ trễ là reject/quarantine các giá trị không hữu hạn **trước** khi collect:

```java
double seconds = observedSeconds;
if (!Double.isFinite(seconds) || seconds < 0.0) {
    throw new IllegalArgumentException(
            "Non-finite or negative duration");
}
```

Với một dashboard chấp nhận telemetry best-effort, lỗi có thể được đếm vào data-quality metrics riêng; với tính phí theo thời gian, không thể tự bỏ các giá trị invalid mà không có hợp đồng.

## 11. `groupingBy`: giữ đúng khóa thống kê

Một `Map<String,Long>` theo category không đủ nếu đầu vào có USD và VND; phải giữ đơn vị trong khóa:

```java
record GroupKey(String currency, String category) {}

Map<GroupKey, LongSummaryStatistics> byGroup =
        accepted.stream().collect(Collectors.groupingBy(
                e -> new GroupKey(e.currency(), e.category()),
                Collectors.summarizingLong(Event::amountCents)));
```

Các khóa có thể bổ sung `businessDay`, `windowStart/end`, `logicVersion` hay `referenceVersion` theo hợp đồng. Cùng category không được tự gộp hai currency nếu chưa có quy tắc FX và version tỷ giá.

### 11.1. Hai tầng grouping

```java
Map<String, Map<String, LongSummaryStatistics>> nested =
        accepted.stream().collect(Collectors.groupingBy(
                Event::currency,
                Collectors.groupingBy(
                        Event::category,
                        Collectors.summarizingLong(
                                Event::amountCents))));
```

Kết quả có thể thuận tiện cho truy vấn theo currency → category, nhưng số object Map và cardinality của nhóm tăng. Chọn composite record key hay nested map theo cách consumer cần đọc, không mặc định một kiểu luôn tối ưu.

### 11.2. Thứ tự Map không phải thứ tự nghiệp vụ

`groupingBy(classifier,downstream)` mặc định không cam kết thứ tự duyệt Map. Nếu cần hiển thị ổn định:

```java
Map<String, Long> ordered = accepted.stream()
        .collect(Collectors.groupingBy(
                Event::category,
                TreeMap::new,
                Collectors.counting()));
```

`TreeMap` có chi phí sắp xếp/cấu trúc riêng. Một lựa chọn khác là aggregate trên `HashMap` rồi sort theo comparator ở ranh giới tạo output. Không dựa vào thứ tự hash iteration để quyết định “top category”.

## 12. `partitioningBy` và lọc phía downstream

Nếu muốn đếm hai nhánh SALE và không-SALE:

```java
Map<Boolean, Long> salePartition = accepted.stream()
        .collect(Collectors.partitioningBy(
                e -> "SALE".equals(e.kind()),
                Collectors.counting()));
```

Đây là phân chia **boolean**. Collector tạo hai khóa `true/false` theo hợp đồng. Nếu cần nhiều hơn hai loại, dùng `groupingBy(Event::kind,counting())`.

### 12.1. Downstream `mapping`

```java
Map<String, List<Long>> amountsByCategory =
        accepted.stream().collect(Collectors.groupingBy(
                Event::category,
                Collectors.mapping(
                        Event::amountCents,
                        Collectors.toList())));
```

`mapping` biến event thành amount **bên trong từng nhóm**. Đoạn này materialize một `List<Long>` cho mỗi category, có boxing và bộ nhớ theo số event. Nếu chỉ cần thống kê, `summingLong` hoặc `summarizingLong` thường tiết kiệm state hơn.

### 12.2. Downstream `filtering` khác filter trước grouping

```java
Map<String, Long> positives = accepted.stream()
        .collect(Collectors.groupingBy(
                Event::category,
                Collectors.filtering(
                        e -> e.amountCents() > 0L,
                        Collectors.counting())));
```

Ở đây category có event chỉ gồm correction âm vẫn có thể hiện `0` nếu classifier tạo group trước. Với `accepted.stream().filter(...).collect(groupingBy(...))`, category ấy sẽ không xuất hiện nếu không có record nào qua filter.

Sự khác biệt **zero group** và **absent group** cần được phản ánh trong báo cáo.

## 13. `teeing`: ghép hai Collector thành một kết quả

Java 12+ hỗ trợ `Collectors.teeing` để chuyển mỗi phần tử tới hai downstream collector, rồi ghép hai kết quả:

```java
record CountAndTotal(long count, long totalCents) {}

CountAndTotal both = accepted.stream().collect(
        Collectors.teeing(
                Collectors.counting(),
                Collectors.summingLong(Event::amountCents),
                CountAndTotal::new));
```

`both.count()` bằng 6 và `both.totalCents()` bằng 4600 trên tập dữ liệu mục 2.

### 13.1. Khi nào nên dùng?

`teeing` hữu ích khi hai collector thực hiện hai loại tính toán độc lập và cần kết quả kết hợp. Nhưng nếu cần `count,sum,min,max,avg` của **cùng một số**, `summarizingLong` thường đơn giản hơn:

```java
LongSummaryStatistics stats = accepted.stream()
        .collect(Collectors.summarizingLong(
                Event::amountCents));
```

`teeing` không bảo đảm chỉ giữ một accumulator hoặc không tạo object trung gian. Mỗi downstream collector vẫn có trạng thái của riêng nó; cần đo nếu làm ở hot path có lượng dữ liệu lớn.

### 13.2. `collectingAndThen` để tạo DTO bất biến

```java
record PublicStats(long count, long totalCents, double averageCents) {}

PublicStats published = accepted.stream().collect(
        Collectors.collectingAndThen(
                Collectors.summarizingLong(Event::amountCents),
                s -> new PublicStats(
                        s.getCount(),
                        s.getSum(),
                        s.getAverage())));
```

Khác với trả trực tiếp `LongSummaryStatistics` mutable, `PublicStats` là immutable record. Tuy nhiên, việc tạo record **chưa phải commit/publish**; đây mới là result object trong RAM.

## 14. `COUNT(DISTINCT)` không tự đồng nhất với `counting()`

```java
long distinctCategories = accepted.stream()
        .map(Event::category)
        .distinct()
        .count();

Map<String, Long> eventsPerCategory = accepted.stream()
        .collect(Collectors.groupingBy(
                Event::category,
                Collectors.counting()));
```

`distinctCategories` bằng 3, còn tổng `eventsPerCategory` bằng 6. Hai số mô tả hai đại lượng khác nhau.

### 14.1. Distinct theo khóa nghiệp vụ cần retention

Đếm khách hàng duy nhất có thể dùng:

```java
long customers = events.stream()
        .map(EventWithCustomer::customerId)
        .distinct()
        .count();
```

Đây là **đoạn minh họa** với kiểu `EventWithCustomer` chưa được định nghĩa trong demo đầy đủ; ý tưởng là distinct trên khóa được nghiệp vụ chọn. Exact distinct cần state có thể tăng theo số giá trị duy nhất. Với streaming không giới hạn, cần định nghĩa cửa sổ/retention và state backend, không giữ mãi một `HashSet` toàn cục.

### 14.2. Khi dữ liệu phân tán

Nếu partition A thấy khách hàng {C1,C2} và B thấy {C2,C3}, tổng `distinctCount(A)+distinctCount(B) = 4`, nhưng distinct toàn bộ là **3**. Muốn exact, merge **tập ID** hoặc dùng một cơ chế phân vùng nhất quán theo key. Các sketch gần đúng như HyperLogLog có thể giảm RAM nhưng đưa sai số; không thay phép đếm exact khi hợp đồng không cho phép.

### 14.3. Đếm đã commit không phải đếm attempt

`Collectors.counting()` trên những record hiện có trong RAM **không** tự chống redelivery sau crash. Khi các sự kiện được ghi ra sink, cần idempotency key, checkpoint/transaction/source progress theo phạm vi nếu muốn bảo đảm mỗi event hợp lệ chỉ có một hiệu lực.

## 15. Collector tùy biến: thống kê có kiểm tra overflow và kết quả bất biến

Khi collector chuẩn không đáp ứng hợp đồng—ví dụ cần:

- `Math.addExact` để báo lỗi thay vì silent overflow;
- Giữ `sum,count,min,max`;
- Biểu diễn trung bình bằng `BigDecimal` với rounding đã công bố;
- Trả kết quả bất biến thay cho `LongSummaryStatistics` mutable;
- Phân biệt **không có quan sát** với giá trị trung bình 0;

ta có thể xây collector riêng bằng `Collector.of(supplier, accumulator, combiner, finisher)`.

### 15.1. Bốn thành phần của Collector

| Thành phần | Chữ ký ý tưởng | Trách nhiệm |
|---|---|---|
| **supplier** | `() -> A` | Tạo state tích lũy mới, ban đầu rỗng |
| **accumulator** | `(A,T) -> void` | Thêm một input `T` vào state `A` |
| **combiner** | `(A,A) -> A` | Merge hai partial state; cần đặc biệt cho parallel |
| **finisher** | `A -> R` | Tạo kết quả cuối `R`, có thể là immutable record |

`A` là trạng thái tích lũy (thường mutable, thuộc phạm vi collector). `T` là input. `R` là output. Việc có mutable accumulator **không** vi phạm nguyên tắc non-interference: collector tạo và quản lý accumulator của nó, không sửa collection nguồn hay global state bên ngoài.

### 15.2. Những bất biến bắt buộc khi merge

Giả sử hai partition có:

```text
A = (nA, sumA, minA, maxA)
B = (nB, sumB, minB, maxB)
```

Kết quả toàn bộ:

```text
n   = nA + nB
sum = sumA + sumB
min = min(minA, minB)  // Với partition không rỗng.
max = max(maxA, maxB)
avg = sum / n          // Chỉ tính khi n > 0.
```

Một partial rỗng là **identity**: merge nó với partial khác không được thay đổi giá trị quan sát được. Những quy tắc này là nền tảng của parallel collector và map-side combine.

**Không** merge `(averageA + averageB)/2` khi `nA != nB`. Cũng không merge `min` bằng 0 cố định: nếu mọi giá trị là số dương, min của một partition rỗng không phải 0; nếu mọi giá trị âm, max rỗng cũng không phải 0.

### 15.3. Độ chính xác và thứ tự

Về toán học, cộng nguyên và lấy min/max có tính kết hợp. Nhưng `long` hữu hạn:

- Dùng toán tử `+` có thể wrap nếu tràn số.
- Dùng `Math.addExact` có thể báo overflow ở một partial sum dù tổng toán học của tất cả giá trị cuối cùng vẫn vừa phạm vi `long`, tùy thứ tự cộng.
- Nếu yêu cầu kết quả chính xác **bất kể thứ tự phân hoạch/merge**, dùng `BigInteger` cho sum/count khi thích hợp, rồi kiểm tra range ở ranh giới đầu ra.

Trong phạm vi input/partial sum không overflow, collector dùng `Math.addExact` sẽ cho kết quả đúng và hữu ích để phát hiện sai sớm.

### 15.4. Tránh gắn `CONCURRENT` tùy tiện

Một accumulator có các trường `long count,sum,min,max` không có đồng bộ **không** phải accumulator concurrent. Khi sử dụng `Collector.of(...)` mà không công bố `CONCURRENT`, framework có thể tạo partial accumulators và merge bằng combiner theo hợp đồng, kể cả trên parallel Stream. Không thêm `Collector.Characteristics.CONCURRENT` chỉ vì muốn “nhanh hơn”; điều đó cho phép framework đưa nhiều thread cập nhật cùng container và dễ gây race nếu accumulator không thread-safe.

Tương tự, `IDENTITY_FINISH` chỉ hợp lệ khi accumulator tự nó đã là kiểu output và finisher có thể bỏ qua; nếu ta chuyển mutable accumulator thành immutable record, **không được** khai báo `IDENTITY_FINISH`.

## 16. Java 17 hoàn chỉnh: đếm, tổng, trung bình, thống kê và kiểm chứng

Chương trình dưới đây có thể đặt trong file `CollectorStatisticsDemo.java` và chạy với Java 17. Không cần thư viện ngoài JDK.

Luồng:

1. Nhận tám bản ghi, trong đó một heartbeat và một sự kiện được giao lại.
2. Lọc control event theo hợp đồng, normalize currency/category và tạo `Event` immutable.
3. Dedup theo `eventId`; cùng ID với payload khác sẽ báo lỗi.
4. Dùng `counting`, `summingLong`, `averagingLong`, `summarizingLong` theo category.
5. Dùng collector custom có kiểm tra tràn số, tính `BigDecimal` average và phân biệt empty.
6. So kết quả tuần tự và song song; kiểm tra nguồn không bị sửa.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.OptionalLong;
import java.util.TreeMap;
import java.util.LongSummaryStatistics;
import java.util.function.Function;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class CollectorStatisticsDemo {
    record RawEvent(
            String eventId, String kind, String currency,
            String category, long amountCents
    ) {}

    record Event(
            String eventId, String kind, String currency,
            String category, long amountCents
    ) {}

    // Output bất biến: empty không được hiểu nhầm min=MAX_VALUE.
    record ExactStats(
            long count,
            long sumCents,
            OptionalLong minCents,
            OptionalLong maxCents,
            Optional<BigDecimal> averageCents
    ) {}

    static String upperRequired(String text, String field) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return text.strip().toUpperCase(Locale.ROOT);
    }

    static boolean isBusinessEvent(RawEvent raw) {
        Objects.requireNonNull(raw, "raw event");
        String kind = upperRequired(raw.kind(), "kind");
        if ("HEARTBEAT".equals(kind)) {
            if (raw.amountCents() != 0L) {
                throw new IllegalArgumentException(
                        "HEARTBEAT must have zero amount");
            }
            return false;
        }
        return true;
    }

    static Event validateAndNormalize(RawEvent raw) {
        String id = upperRequired(raw.eventId(), "eventId");
        String kind = upperRequired(raw.kind(), "kind");
        if (!"SALE".equals(kind) && !"CORRECTION".equals(kind)) {
            throw new IllegalArgumentException(
                    "Unsupported event kind: " + kind);
        }

        String currency = upperRequired(
                raw.currency(), "currency");
        String category = upperRequired(
                raw.category(), "category");

        // Demo chỉ tổng hợp một currency. Production có thể
        // nhóm theo (currency, category) hoặc quy đổi đã version.
        if (!"USD".equals(currency)) {
            throw new IllegalArgumentException(
                    "Currency outside this demo: " + currency);
        }
        if ("SALE".equals(kind) && raw.amountCents() < 0L) {
            throw new IllegalArgumentException(
                    "SALE amount must not be negative");
        }
        return new Event(
                id, kind, currency, category, raw.amountCents());
    }

    // Accumulator chỉ thuộc một luồng collector ở thời điểm update.
    static final class CheckedAccumulator {
        private long count;
        private long sum;
        private long min;
        private long max;

        void accept(long cents) {
            // Tính vào biến tạm; không sửa state nếu bị overflow.
            long nextCount = Math.addExact(count, 1L);
            long nextSum = Math.addExact(sum, cents);
            if (count == 0L) {
                min = cents;
                max = cents;
            } else {
                min = Math.min(min, cents);
                max = Math.max(max, cents);
            }
            count = nextCount;
            sum = nextSum;
        }

        CheckedAccumulator combine(CheckedAccumulator other) {
            if (other.count == 0L) {
                return this;
            }
            if (count == 0L) {
                count = other.count;
                sum = other.sum;
                min = other.min;
                max = other.max;
                return this;
            }
            long mergedCount = Math.addExact(count, other.count);
            long mergedSum = Math.addExact(sum, other.sum);
            long mergedMin = Math.min(min, other.min);
            long mergedMax = Math.max(max, other.max);

            count = mergedCount;
            sum = mergedSum;
            min = mergedMin;
            max = mergedMax;
            return this;
        }

        ExactStats finish() {
            if (count == 0L) {
                return new ExactStats(
                        0L, 0L,
                        OptionalLong.empty(),
                        OptionalLong.empty(),
                        Optional.empty());
            }
            BigDecimal average = BigDecimal.valueOf(sum).divide(
                    BigDecimal.valueOf(count),
                    2, RoundingMode.HALF_UP);
            return new ExactStats(
                    count,
                    sum,
                    OptionalLong.of(min),
                    OptionalLong.of(max),
                    Optional.of(average));
        }
    }

    static Collector<Event, CheckedAccumulator, ExactStats>
            exactStatistics() {
        return Collector.of(
                CheckedAccumulator::new,
                (acc, event) -> acc.accept(event.amountCents()),
                CheckedAccumulator::combine,
                CheckedAccumulator::finish);
    }

    static Map<String, ExactStats> byCategory(
            java.util.stream.Stream<Event> events
    ) {
        return events.collect(Collectors.groupingBy(
                Event::category,
                TreeMap::new,
                exactStatistics()));
    }

    static void assertExpected(
            List<Event> unique,
            Map<String, ExactStats> stats
    ) {
        if (unique.size() != 6
                || stats.size() != 3) {
            throw new AssertionError("Unexpected unique/group count");
        }
        ExactStats phone = stats.get("PHONE");
        ExactStats book = stats.get("BOOK");
        ExactStats laptop = stats.get("LAPTOP");
        if (phone == null || phone.count() != 3
                || phone.sumCents() != 1400L
                || phone.minCents().orElseThrow() != -100L
                || phone.maxCents().orElseThrow() != 1200L
                || book == null || book.count() != 2
                || book.sumCents() != 700L
                || laptop == null || laptop.count() != 1
                || laptop.sumCents() != 2500L) {
            throw new AssertionError("Wrong grouped statistics");
        }
    }

    public static void main(String[] args) {
        List<RawEvent> source = List.of(
                new RawEvent("E-01", "SALE",
                        "usd", " Phone ", 1200L),
                new RawEvent("E-02", "SALE",
                        "USD", "BOOK", 500L),
                new RawEvent("H-01", "HEARTBEAT",
                        "-", "-", 0L),
                new RawEvent("E-03", "SALE",
                        "USD", "PHONE", 300L),
                new RawEvent("E-04", "SALE",
                        "USD", "LAPTOP", 2500L),
                new RawEvent("E-05", "CORRECTION",
                        "USD", "PHONE", -100L),
                new RawEvent("E-03", "SALE",
                        "USD", "phone", 300L),
                new RawEvent("E-06", "SALE",
                        "USD", "book", 200L)
        );

        // RawEvent và String bất biến; List.copyOf đủ để
        // kiểm tra demo không sửa cấu trúc/nội dung nguồn.
        List<RawEvent> before = List.copyOf(source);

        List<Event> normalized = source.stream()
                .filter(CollectorStatisticsDemo::isBusinessEvent)
                .map(CollectorStatisticsDemo::validateAndNormalize)
                .toList();

        Map<String, Event> uniqueById = normalized.stream()
                .collect(Collectors.toMap(
                        Event::eventId,
                        Function.identity(),
                        (older, newer) -> {
                            if (!older.equals(newer)) {
                                throw new IllegalStateException(
                                        "Conflicting eventId: "
                                        + older.eventId());
                            }
                            return older;
                        },
                        LinkedHashMap::new));
        List<Event> unique = new ArrayList<>(uniqueById.values());

        Map<String, Long> counts = unique.stream()
                .collect(Collectors.groupingBy(
                        Event::category,
                        TreeMap::new,
                        Collectors.counting()));

        Map<String, Long> sums = unique.stream()
                .collect(Collectors.groupingBy(
                        Event::category,
                        TreeMap::new,
                        Collectors.summingLong(
                                Event::amountCents)));

        Map<String, Double> averages = unique.stream()
                .collect(Collectors.groupingBy(
                        Event::category,
                        TreeMap::new,
                        Collectors.averagingLong(
                                Event::amountCents)));

        Map<String, LongSummaryStatistics> builtin =
                unique.stream().collect(Collectors.groupingBy(
                        Event::category,
                        TreeMap::new,
                        Collectors.summarizingLong(
                                Event::amountCents)));

        Map<String, ExactStats> checked =
                byCategory(unique.stream());
        Map<String, ExactStats> parallel =
                byCategory(unique.parallelStream());

        ExactStats total = unique.stream()
                .collect(exactStatistics());
        ExactStats empty = java.util.stream.Stream.<Event>empty()
                .collect(exactStatistics());

        assertExpected(unique, checked);
        if (!source.equals(before)
                || source.size() != 8
                || normalized.size() != 7
                || unique.size() != 6
                || !counts.equals(Map.of(
                        "PHONE", 3L,
                        "BOOK", 2L,
                        "LAPTOP", 1L))
                || !sums.equals(Map.of(
                        "PHONE", 1400L,
                        "BOOK", 700L,
                        "LAPTOP", 2500L))
                || Math.abs(
                        averages.get("PHONE") - 1400.0 / 3.0)
                        > 1e-9
                || builtin.get("BOOK").getSum() != 700L
                || !checked.equals(parallel)
                || total.count() != 6L
                || total.sumCents() != 4600L
                || empty.count() != 0L
                || empty.averageCents().isPresent()) {
            throw new AssertionError(
                    "Collectors produced inconsistent results");
        }

        System.out.println("sourceUnchanged="
                + source.equals(before));
        System.out.println("readAttempts=" + source.size());
        System.out.println("businessAttempts="
                + normalized.size());
        System.out.println("uniqueEvents=" + unique.size());
        System.out.println("duplicateAttempts="
                + (normalized.size() - unique.size()));
        System.out.println("totalCount=" + total.count());
        System.out.println("totalSumCents=" + total.sumCents());
        System.out.println("totalAverageCents="
                + total.averageCents().orElseThrow()
                        .toPlainString());

        checked.forEach((category, s) ->
                System.out.println(category
                        + " count=" + s.count()
                        + " sum=" + s.sumCents()
                        + " min=" + s.minCents().orElseThrow()
                        + " max=" + s.maxCents().orElseThrow()
                        + " averageCents="
                        + s.averageCents().orElseThrow()
                                .toPlainString()));
        System.out.println("parallelMatches="
                + checked.equals(parallel));
        System.out.println("emptyAveragePresent="
                + empty.averageCents().isPresent());
    }
}
```

Kết quả kỳ vọng, theo thứ tự category của `TreeMap`:

```text
sourceUnchanged=true
readAttempts=8
businessAttempts=7
uniqueEvents=6
duplicateAttempts=1
totalCount=6
totalSumCents=4600
totalAverageCents=766.67
BOOK count=2 sum=700 min=200 max=500 averageCents=350.00
LAPTOP count=1 sum=2500 min=2500 max=2500 averageCents=2500.00
PHONE count=3 sum=1400 min=-100 max=1200 averageCents=466.67
parallelMatches=true
emptyAveragePresent=false
```

### 16.1. Các bất biến được kiểm chứng

- Source gồm **8 lượt đọc**; sau lọc heartbeat còn 7 lượt event nghiệp vụ; sau dedup có 6 ID duy nhất.
- Bản E-03 gửi lại cùng ID và nội dung chuẩn hóa không tăng tổng.
- BOOK có 2 event và tổng 700; LAPTOP 1 và tổng 2500; PHONE 3 và tổng 1400.
- Tổng toàn bộ **cùng currency USD** bằng 4600; trung bình 4600/6 được hiển thị thành 766,67 cent/event theo rounding của ví dụ.
- Collector custom trả kết quả bất biến, đồng nhất giữa `stream` và `parallelStream` đối với dữ liệu nhỏ không overflow.
- Collector trên Stream rỗng có count=0 và average **không có giá trị**, không giả trung bình thực là 0.
- `List<RawEvent>` đầu vào không bị sửa.

### 16.2. Điểm cần hiểu về `BigDecimal` trong ví dụ

`Math.addExact` bảo vệ `long sum` trong mỗi accumulator. Khi tạo trung bình, `BigDecimal.valueOf(sum).divide(count,2,HALF_UP)` thực hiện phép chia thập phân với quy tắc làm tròn **sau khi đã kết thúc phép cộng**. Nếu muốn giữ **trung bình chính xác dạng phân số**, nên lưu cặp `(BigInteger sum, BigInteger count)` thay vì mất thông tin do rounding sớm.

### 16.3. Giới hạn quan trọng

1. Mã minh họa một batch hữu hạn trong một JVM; không có broker, database transaction, checkpoint, sink, DLQ hoặc publication thực.
2. `uniqueById` chỉ sống trong RAM; production cần durable dedup theo phạm vi replay.
3. Dữ liệu chỉ có USD để tổng toàn bộ có ý nghĩa. Với nhiều currency, bắt buộc tính riêng hoặc quy đổi có nguồn tỷ giá/version.
4. `CORRECTION -100` được giả định là delta hợp lệ đã được xác minh upstream; production cần ID/revision và đối chiếu giao dịch gốc.
5. Có kiểm tra overflow của sum/count, nhưng kết quả có thể báo overflow tùy cách chia partial dù tổng toán học cuối cùng vừa `long`. Muốn khắc phục, dùng số nguyên độ rộng không giới hạn.
6. `averageCents` là giá trị decimal **đã làm tròn tới 2 chữ số ở đơn vị cent**, chỉ là cách hiển thị minh họa.
7. `LongSummaryStatistics` và `Collectors.averagingLong` trong demo dùng để so API chuẩn; chúng không có cùng kiểm soát overflow/empty semantics với collector custom.
8. Không dùng dữ liệu này để đo throughput, GC hay hiệu năng parallel; tám bản ghi quá nhỏ cho benchmark.
9. Thực thi song song của collector không cấp phép dùng chung `CheckedAccumulator` giữa các thread tùy ý; không công bố đặc tính `CONCURRENT`.
10. Program không xử lý NaN vì amount kiểu `long`, không tính variance/percentile, không xử lý time windows hoặc external side effect.

## 17. Khi nào cần phương sai, độ lệch chuẩn, percentile?

Đếm, tổng, min/max và trung bình chỉ mô tả **một phần** phân bố. Hai hệ có cùng average latency 100 ms nhưng một hệ ổn định 90–110 ms, hệ còn lại có phần lớn request rất nhanh và vài request mất 10 giây. Nếu mục tiêu là đánh giá đuôi độ trễ, cần percentile, histogram hoặc phân bố phù hợp.

### 17.1. Phương sai và độ lệch chuẩn

Với quan sát `x_i` và trung bình `mean`:

\[
\mathrm{Variance}_{population}=
\frac{\sum_i (x_i-\bar{x})^2}{n}
\]

Mẫu thống kê thường dùng:

\[
\mathrm{Variance}_{sample}=
\frac{\sum_i (x_i-\bar{x})^2}{n-1},\qquad n>1
\]

Chúng **khác nhau về mẫu số**. Với n=0, không định nghĩa mean/variance theo nghĩa thống kê; với n=1, sample variance không định nghĩa. Không mặc định trả 0 thay cho “không có dữ liệu” nếu consumer cần phân biệt.

### 17.2. Welford và merge state

Để tính variance theo streaming mà không giữ toàn bộ `List<Double>`, có thể dùng thuật toán Welford, giữ:

```text
n     : số quan sát
mean  : trung bình đang chạy
M2    : tổng bình phương độ lệch dùng cho variance
```

Cập nhật một giá trị:

```text
n'     = n + 1
delta  = x - mean
mean'  = mean + delta / n'
delta2 = x - mean'
M2'    = M2 + delta * delta2
```

Với hai partial A/B không rỗng:

```text
n = nA + nB
delta = meanB - meanA
mean = meanA + delta * nB / n
M2 = M2A + M2B + delta^2 * nA * nB / n
```

Đây là công thức toán học (cần triển khai cẩn thận về kiểu số, overflow và floating precision). Nó minh họa rằng **variance cũng có state merge được**, nhưng state khác `LongSummaryStatistics`. Không dùng `sum(x*x) - sum(x)^2/n` một cách bất cẩn khi có số rất lớn gần nhau: có thể gây mất chính xác do triệt tiêu số học.

### 17.3. Percentile, median và top-k

- **Exact median/quantile** thường cần đủ thông tin thứ tự/phân bố, có thể tốn bộ nhớ hoặc I/O khi dữ liệu lớn.
- **Histogram** lưu số mẫu theo bucket, phù hợp nhiều metric nhưng độ chính xác percentile bị giới hạn bởi bucket.
- **Sketch** như t-digest/KLL có thể đưa ước lượng và error bounds theo thuật toán/config, cần thiết kế phép merge.
- **Top-k** có thể dùng bounded priority queue thay vì sort toàn bộ, nhưng cần comparator và tie-break đúng.

Không gắn nhãn “exact” khi dùng phương pháp gần đúng. Và percentile của toàn cụm **không phải trung bình các p95** từng worker.

## 18. Xử lý batch: thống kê theo work unit và gộp đúng

Một batch gồm nhiều file hoặc source partitions:

```mermaid
flowchart LR
    A[Source unit 0] --> P0[Validate + dedup + partial stats]
    B[Source unit 1] --> P1[Validate + dedup + partial stats]
    C[Source unit 2] --> P2[Validate + dedup + partial stats]
    P0 --> M[Merge committed partial stats]
    P1 --> M
    P2 --> M
    M --> V[Reconcile count/sum/min/max]
    V --> O[Publish snapshot]
```

Một partial nên có metadata:

```text
unitId
sourceSnapshot/sourceFingerprint
logicVersion/referenceVersion
groupKey/currency
count, sum, min, max
attemptId/commitMarker
checksum/validationState
```

Khi mapper retry, hệ phải **chỉ gộp một committed attempt của mỗi unit**. Nếu reducer cộng partial hai lần vì cùng file được tính lại, `Collector` hoàn toàn có thể cộng “đúng” cả hai lần và business result cuối vẫn sai.

### 18.1. Ví dụ merge COUNT/SUM

```text
Unit A: (count=2, sum=500)
Unit B: (count=3, sum=900)
Unit C: (count=1, sum=-100)

Merge = (count=6, sum=1300)
Average = 1300/6
```

Giá trị chỉ minh họa phép merge, không phải kết quả của dataset mục 2. Nếu một partial dùng USD và partial khác dùng VND, phép merge trên là **không hợp lệ** trừ khi đã được quy đổi theo hợp đồng.

### 18.2. Khi dữ liệu bị chia theo event ID

Nếu cùng event ID có thể xuất hiện ở nhiều partition/file, dedup cục bộ **không đủ** để bảo đảm count global. Có thể partition theo ID trước khi dedup, dùng ledger chung hoặc dùng state merger có kiểm soát chính xác. Không tự sửa `count` cuối bằng cách trừ một “ước lượng duplicate” nếu hợp đồng cần exact.

### 18.3. Tài nguyên và kích thước state

Với `N` record và `K` group keys, partial `SUM/COUNT` có thể giữ state gần `O(K)` thay vì giữ `List` của `N` record. Nhưng dedup exact theo event ID có thể tốn gần `O(distinctIds)`. Khi cardinality cao hoặc phân tán, phải có memory budget, spill/partitioning và quy tắc retention. Không bỏ state cần thiết để giảm RAM rồi báo kết quả sai.

## 19. Streaming: thống kê theo cửa sổ, watermark và revision

Trong streaming, `java.util.stream.Stream` không tự cung cấp watermark, checkpoint, broker offsets hoặc keyed state. Một runtime streaming thường giữ accumulator theo:

```text
(businessKey, currency, windowStart, windowEnd, logicVersion)
```

Với một cửa sổ:

```text
W = [10:00,10:05)
EARLY    revision=1, count=2, sum=300, avg=150
ON_TIME  revision=2, count=3, sum=450, avg=150
LATE     revision=3, count=4, sum=500, avg=125
FINAL    revision=4, count=4, sum=500, avg=125
```

Đây là **bốn phiên bản** của cùng tập thống kê, không phải 4 nhóm dữ liệu để cộng:

```text
Sai: 300 + 450 + 500 + 500 = 1750
Đúng theo full-value UPSERT cuối: sum=500, count=4, avg=125
```

### 19.1. Watermark không phải khử trùng lặp

Một event được replay trong cửa sổ còn mở có thể tăng `count` và `sum` lần hai nếu không có dedup state/idempotency. Ngược lại, event hợp lệ đến quá muộn sau FINAL có thể vào side output/quarantine/backfill theo policy, không tự động được collector của cửa sổ cũ chấp nhận.

### 19.2. Allowed lateness và tính cuối cùng

Nếu hợp đồng FINAL tại `watermark >= windowEnd + allowedLateness`, pipeline chỉ được phát FINAL khi watermark của **tập partition liên quan** tiến đúng điều kiện theo runtime. Một partition chậm hoặc idle được đánh dấu sai có thể làm kết quả final sớm. Khi sửa lịch sử, dùng revision/correction/backfill rõ ràng.

### 19.3. Dọn state và giao dịch

Không dọn `count,sum,dedup IDs` ngay khi window mới ON_TIME nếu policy vẫn cho phép late update. Và không dùng log `window emitted` làm bằng chứng đã publish: cần sink commit, transaction/changelog version và state/source progress nhất quán.

### 19.4. Tính trung bình trên cửa sổ trượt

Một event có thể thuộc nhiều sliding windows. `count` của từng cửa sổ là số event trong **cửa sổ ấy**, không phải event toàn cục. Nếu cộng count của các cửa sổ chồng lấn, sẽ đếm cùng event nhiều lần; đây là **đúng với window membership**, nhưng không phải tổng distinct event của toàn khoảng nếu người dùng kỳ vọng không trùng.

## 20. Song song và xử lý phân tán: có phép merge chưa đủ để có kết quả đúng

`parallelStream()` có thể chia dữ liệu và tạo nhiều state accumulator:

```text
Task A -> (countA,sumA,minA,maxA)
Task B -> (countB,sumB,minB,maxB)
Task C -> (countC,sumC,minC,maxC)
Combiner -> result
```

Tính đúng yêu cầu:

1. **Supplier** tạo state độc lập cho những partial accumulators.
2. **Accumulator** không sửa source hay global `HashMap`.
3. **Combiner** trả result của hai partial đúng identity/associativity.
4. **Finisher** đóng gói giá trị bất biến nếu cần công bố.
5. **Input** đã được dedup đúng phạm vi; collector không tự chống replay.
6. **Mỗi partial chỉ được commit một lần** theo protocol của batch/distributed engine.
7. **Currency, window, logic version** là thành phần của grouping key.

### 20.1. `groupingByConcurrent` không tự làm mọi downstream thread-safe

Collector concurrent có semantics riêng; không dùng một `HashMap<K,LongSummaryStatistics>` dùng chung rồi cho mọi worker gọi `get(...).accept(...)` nếu không có ownership/đồng bộ thích hợp. Khi framework cung cấp collector có hợp đồng thread safety cụ thể, phải theo hợp đồng ấy thay vì tự dựng side-effecting pipeline.

### 20.2. Độ chính xác của số thực và thứ tự merge

`summingDouble`/`averagingDouble` phụ thuộc độ chính xác floating point, đặc biệt khi các partial khác độ lớn. Với dữ liệu thống kê xấp xỉ, cần test error budget. Với tiền, dùng integer cents/decimal và không trộn currency; với long có nguy cơ overflow, cân nhắc `BigInteger`.

### 20.3. Shuffle và skew

Khi groupBy trên nhiều máy, tất cả record cùng group key thường phải gặp nhau hoặc được combine phù hợp. Một nhóm cực nóng có thể làm một reducer giữ nhiều state, khiến p99 latency cao dù trung bình CPU toàn cụm thấp. Các chỉ số `records/s`, `shuffle bytes`, `state bytes` và `watermark lag` giúp tìm bottleneck; chúng **không thay thế** phép đối soát COUNT/SUM sau commit.

## 21. Quan sát, backpressure và lỗi: không đánh đồng metric với kết quả

| Metric vận hành | Điều đo | Không thể suy ra |
|---|---|---|
| `source_read_attempts_total` | Số lần nhận record từ nguồn | Số business effect duy nhất |
| `records_validated_total` | Lượt record qua validation | Tất cả đã commit |
| `dedup_duplicates_total` | Số duplicate attempts nhận biết | Sai số cuối bằng 0 |
| `groups_in_memory` | Cardinality state hiện có | Tổng nghiệp vụ đúng |
| `collector_latency_seconds` | Độ trễ tính toán | Sink đã publish |
| `sink_commit_failures_total` | Số lỗi commit | Record nào đã mất hoặc trùng |
| `queue_depth_records` | Số phần tử đợi | Byte RAM chính xác |
| `outstanding_payload_bytes` | Byte đang in-flight | Total retained heap |
| `checkpoint_age_seconds` | State checkpoint cũ bao lâu | Output ngoài transaction đã commit |
| `reconciliation_diff` | Chênh lệch nguồn–kết quả | Nguyên nhân sự cố cụ thể |

Một dashboard metric báo `count=10000` chưa chắc là số event nghiệp vụ nếu được tăng trước commit hoặc trên mỗi retry. Nếu cần số liệu chính xác, tính từ **committed ledger/result** và dùng metrics để theo dõi xu hướng, SLA, retry và backpressure.

### 21.1. Quản lý cấp phát

`groupingBy(..., summarizingLong(...))` giữ một `LongSummaryStatistics` cho mỗi group; nếu K group keys lớn, state có thể tăng đáng kể. `Collectors.mapping(...,toList())` còn giữ các phần tử/giá trị theo N record. Chọn thuật toán theo output cần thiết, đo heap/GC và giới hạn số key/state retention; không dùng số bản ghi input để pre-size Map theo group nếu cardinality thực nhỏ hơn nhiều.

### 21.2. Backpressure không phải `ArrayList(initialCapacity)`

Trong streaming có tốc độ đến lớn hơn tốc độ commit của sink, pre-size List không tạo giới hạn in-flight. Cần bounded queue, byte budget, pause/poll, số request đang xử lý, retry deadline và durable source replay. **Không ACK nguồn chỉ vì đã cập nhật `LongSummaryStatistics` trong RAM**.

### 21.3. Khi phép collect thất bại giữa chừng

Nếu một mapper gặp schema sai, `Math.addExact` overflow, hoặc reference join không nhất quán, pipeline cần **STOP/QUARANTINE** theo hợp đồng. Không dùng `catch(Exception) { return 0; }` để biến lỗi tiền thành giao dịch 0 đồng. Nếu partial result chưa commit, không công bố như FINAL; nếu đã có committed prefix, phải giữ đúng progress và retry idempotent.

## 22. Kiểm chứng COUNT/SUM/AVG/Stats

Trước khi tối ưu hoặc bật parallel, xác định ground truth từ tập event hợp lệ duy nhất. Ví dụ mục 2 có:

| Nhóm | Count | Sum | Min | Max | Average dự kiến |
|---|---:|---:|---:|---:|---:|
| BOOK | 2 | 700 | 200 | 500 | 350 |
| LAPTOP | 1 | 2.500 | 2.500 | 2.500 | 2.500 |
| PHONE | 3 | 1.400 | -100 | 1.200 | 466,666… |
| **USD toàn bộ** | **6** | **4.600** | **-100** | **2.500** | **766,666…** |

### 22.1. Những bất biến nên kiểm tra

- `count >= 0` và `count == 0` phải phân biệt được empty.
- Với một group không rỗng, `min <= max` và `min <= observation <= max` cho mọi observation thuộc group.
- Nếu input đủ, currency đồng nhất và mỗi event chỉ thuộc một group: `SUM(groupCount) == globalCount`, `SUM(groupSum) == globalSum` (có bảo vệ overflow).
- Trung bình toàn bộ bằng `globalSum/globalCount`, không phải trung bình đều của các group averages.
- Input replay không tạo business effect trùng.
- Cùng ID nhưng payload mâu thuẫn không bị dedup âm thầm.
- Sequential và parallel collector tương đương trong phạm vi số học/semantics đã thỏa.
- Source immutable không bị sửa khi collect.
- Một kết quả PROVISIONAL không bị gắn nhãn FINAL nếu có required unit chưa commit hoặc quarantine vượt policy.

### 22.2. Ma trận test biên

| Ca thử | Điều cần khẳng định |
|---|---|
| Stream rỗng | count=0; summary min/max sentinel; custom average Optional empty |
| Một phần tử | count=1; sum=min=max=value; avg=value |
| Tất cả số âm | max vẫn âm; không để identity zero thành max giả |
| Một giá trị 0 | Có observation thật, khác tập rỗng |
| Mixed positive/negative correction | Count và sum theo hợp đồng correction |
| `Long.MAX_VALUE + 1` | Collector chuẩn có thể overflow; custom `addExact` báo lỗi |
| Tích số nguyên vượt `int` | Cast/multiplyExact trước khi sum |
| NaN/Infinity | Validate hoặc policy rõ, không báo average giả |
| Duplicate cùng ID/payload | Chỉ một đóng góp sau dedup |
| Duplicate ID/payload khác | Conflict/STOP |
| Join một-nhiều | Output rows có thể nhiều hơn input event |
| Hai currency | Nhóm tách hoặc convert có version |
| Hai partition có cùng distinct key | Không cộng distinct counts mù |
| Partial sum/count ở nhiều worker | Merge theo `(sum,count,min,max)` |
| Một mapper retry sau shuffle | Chỉ một committed attempt |
| Window early/on-time/late/final | Revision mới thay full-value cũ |
| Event đến rất muộn | Route theo allowed-lateness policy |
| Sink commit rồi mất ACK | Retry không cộng thêm effect |
| Collector xử lý song song | Không race shared mutable state |
| Nguồn không hoàn chỉnh | Không công bố FINAL chỉ vì count=0 |

### 22.3. Một ví dụ kiểm thử tràn số

```java
try {
    long sum = java.util.stream.LongStream.of(
            Long.MAX_VALUE, 1L)
            .reduce(0L, Math::addExact);
    throw new AssertionError("Expected overflow: " + sum);
} catch (ArithmeticException expected) {
    System.out.println("overflow detected");
}
```

Test này phát hiện rằng miền dữ liệu không phù hợp với `long`; không chứng minh collector chuẩn sẽ tự báo lỗi. Nếu toán học yêu cầu sum lớn, chuyển sang `BigInteger` với contract output phù hợp.

## 23. Những lỗi thiết kế thường gặp

1. **Đếm trước dedup rồi gọi là số event duy nhất.** Retry làm tăng số.
2. **Đếm sau join và gọi là số giao dịch nguồn.** Join fanout làm tăng cardinality.
3. **Coi `counting()` biết điều kiện nghiệp vụ.** Collector chỉ đếm các phần tử đến nó.
4. **Nhầm `Stream.count()` với số lần `peek` chạy.** Engine có thể không duyệt nguồn.
5. **Dùng `summingInt` khi miền sum vượt `int`.** Overflow có thể âm thầm xảy ra.
6. **Nghĩ `summingLong` tự dùng `Math.addExact`.** Nó không phải collector checked-sum.
7. **Nhân hai số `int` rồi mới chuyển kết quả sang `long`.** Overflow đã xảy ra trước cast.
8. **Cộng USD với VND.** Sai đơn vị dù phép cộng số học hợp lệ.
9. **Dùng `double` tính tiền mà không có precision policy.** Sai số nhị phân và rounding.
10. **Lấy trung bình của các trung bình nhóm.** Sai khi số lượng/weight khác nhau.
11. **Chia cho 0 ở nhóm rỗng.** `averagingLong` trả 0.0 nhưng business mean có thể không tồn tại.
12. **Công bố `Long.MAX_VALUE` làm min khi empty.** Quên sentinel của `LongSummaryStatistics`.
13. **Coi `summarizingLong` có sẵn median/variance/p95.** Nó không cung cấp các phép ấy.
14. **Trả thẳng mutable `LongSummaryStatistics` làm dữ liệu FINAL.** Caller có thể mutate.
15. **Để key classifier null.** `groupingBy` không chấp nhận null classifier key.
16. **Dùng `groupingBy` theo category nhưng bỏ currency/window/version.** Gộp sai phạm vi.
17. **Quên sự khác biệt giữa `filter` trước grouping và downstream `filtering`.** Mất zero group.
18. **Materialize `List<Long>` cho mỗi nhóm khi chỉ cần sum/count.** Tăng state/GC.
19. **Khai báo custom mutable collector là `CONCURRENT` không an toàn.** Data race.
20. **Khai báo `IDENTITY_FINISH` khi finisher chuyển sang immutable record.** Sai contract collector.
21. **Chỉ tính avg trong partial rồi merge averages.** Không giữ trọng số count.
22. **Cộng distinct count từng partition có key giao nhau.** Đếm trùng.
23. **Giữ HashSet dedup RAM vô hạn cho streaming.** Không có TTL/checkpoint/memory budget.
24. **Dùng zero bucket khi nguồn thực tế đang mất kết nối.** Biến missing thành 0 giả.
25. **Dùng global `HashMap` mutable trong parallel Stream.** Có race và kết quả khó đoán.
26. **Tin rằng associative sum đủ để chống mapper retry.** Cần commit marker/idempotency.
27. **Cộng mọi UPSERT revision thành tổng doanh thu.** Nhân số liệu window.
28. **Tăng throughput bằng bỏ validation/overflow check.** Làm số liệu sai nhanh hơn.
29. **Dùng metrics `processed_total` thay ledger đã commit.** Attempt và effect khác nhau.
30. **Chỉ test 3 record thuận lợi.** Không thấy empty, overflow, conflict, skew, latency hoặc replay.

## 24. Bài tập vận dụng

**Bài 1 — Đơn vị đếm.** Từ dữ liệu 8 lượt ở mục 2, giải thích vì sao `source.count=8`, business attempts=7 và unique business events=6.

**Bài 2 — `counting()`.** Viết `groupingBy(category,counting())` sau dedup và cho biết count PHONE, BOOK, LAPTOP.

**Bài 3 — `count()` và `peek`.** Cho một `List` có kích thước biết trước, gọi `peek(log).count()`. Vì sao không thể xem số log là số phần tử đã được xử lý nghiệp vụ?

**Bài 4 — Distinct.** Phân biệt `distinct()` trên event ID và `distinct()` trên order ID khi có correction/revision. Chọn khóa phù hợp để tránh mất event hợp lệ.

**Bài 5 — Tính tổng.** Viết `summingLong(Event::amountCents)` và đối chiếu 4.600 cent, sau đó viết `mapToLong().reduce(0L,Math::addExact)`.

**Bài 6 — Overflow `int`.** Một record có `quantity` và `unitPriceCents` kiểu `int`, tích toán học vượt `int`. Trình bày vì sao ép kiểu sau phép nhân là quá muộn.

**Bài 7 — Nhiều currency.** Thêm một record EUR/PHONE +1.000 cent. Vì sao không được lấy tổng 5.600 cent và gọi là USD? Thiết kế `GroupKey(currency,category)`.

**Bài 8 — Trung bình.** Tính trung bình BOOK, PHONE, LAPTOP và trung bình của sáu event. Vì sao trung bình đều ba group average không phải global average?

**Bài 9 — Empty.** Chạy `averagingLong` và `summarizingLong` trên Stream rỗng. Đọc count, sum, average, min, max và đề xuất cách biểu diễn NO_DATA.

**Bài 10 — Precision.** Vì sao `averagingLong` trả `Double` có thể không đủ cho trung bình tiền chính xác? Viết `BigDecimal.divide` với một rounding mode đã được phê duyệt.

**Bài 11 — Negative correction.** Giá trị PHONE gồm +1200, +300, -100. Min có phải lỗi vì âm không? Đặt lại tên thống kê nếu muốn “số tiền SALE gốc nhỏ nhất”.

**Bài 12 — `summarizingLong`.** Viết `groupingBy(category,summarizingLong(...))` và trích count, sum, min, max, avg của BOOK.

**Bài 13 — Immutable result.** Vì sao không nên công bố `LongSummaryStatistics` mutable? Dùng `collectingAndThen` chuyển nó thành một record bất biến.

**Bài 14 — Downstream filtering.** Tạo một nhóm chỉ có correction âm. So `filter` trước `groupingBy` với `Collectors.filtering` bên trong `groupingBy` và giải thích zero vs absent.

**Bài 15 — Tee.** Dùng `Collectors.teeing(counting(),summingLong(...),merger)` để tạo record `CountAndTotal`. Khi nào `summarizingLong` đơn giản hơn?

**Bài 16 — Collector custom.** Giải thích vai trò supplier, accumulator, combiner và finisher của `exactStatistics()`. Vì sao không được thêm `CONCURRENT`?

**Bài 17 — Code chạy được.** Chạy `CollectorStatisticsDemo` và xác minh BOOK, LAPTOP, PHONE, totalAverageCents=766.67, sourceUnchanged=true.

**Bài 18 — Replay.** Thêm ba bản sao của E-03 với cùng ID/payload. Collector stats sau dedup có được thay đổi không? Read attempts thì sao?

**Bài 19 — Conflict.** Thay amount của bản E-03 gửi lại thành 301. Giải thích exception tại dedup và vì sao không được âm thầm chọn first/last.

**Bài 20 — Parallel.** So `byCategory(unique.stream())` với `byCategory(unique.parallelStream())`. Viết test cho cùng kết quả khi không overflow và nêu ngoại lệ của partial overflow.

**Bài 21 — BigInteger.** Tạo các giá trị mà partial `long` có thể overflow dù tổng cuối nằm trong phạm vi. Thiết kế accumulator `BigInteger` để cho kết quả độc lập thứ tự gộp.

**Bài 22 — Median/variance.** Vì sao `LongSummaryStatistics` không trả variance hoặc median? Giải thích bộ state Welford và sự khác nhau giữa population/sample variance.

**Bài 23 — Percentile.** Hai worker có p95 riêng khác nhau. Vì sao trung bình hai p95 không là p95 toàn cụm? Đề xuất histogram/sketch hoặc giữ dữ liệu exact theo yêu cầu.

**Bài 24 — Batch.** Một task ghi partial count/sum rồi crash trước ACK, retry sinh partial trùng. Hệ cần attempt ID, manifest hoặc commit marker gì để tổng cuối đúng?

**Bài 25 — Distributed distinct.** Partition A thấy {C1,C2}, partition B thấy {C2,C3}. Tính distinct global và nêu vì sao không cộng hai distinct count.

**Bài 26 — Window.** Một cửa sổ phát EARLY sum=300, ON_TIME sum=450, FINAL sum=500. Khi downstream nhận full-value upsert, giá trị hiện hành là bao nhiêu?

**Bài 27 — Late event.** Event hợp lệ đến sau watermark FINAL. Có thể tự cộng lại vào result cũ không? Thiết kế side-output/backfill revision theo policy.

**Bài 28 — Memory.** Một job grouping theo 2 triệu customer ID tạo 2 triệu statistics objects. Đề xuất phân vùng, retention, spill hoặc state backend; phân biệt RAM theo group và RAM theo dedup ID.

**Bài 29 — Quality gate.** 2% record chưa parse được và đang trong quarantine. Có được publish FINAL chỉ vì aggregate trong RAM đã tính xong không? Nêu metadata cần công bố nếu cho PROVISIONAL.

**Bài 30 — Comprehensive test.** Viết bộ test empty, duplicate, conflict, negative correction, overflow, nhiều currency, parallel, restart và input out-of-order; nêu bất biến count/sum/min/max/avg theo từng group.

### Gợi ý bài 8

```text
PHONE  : count=3, sum=1400, average=466.666...
BOOK   : count=2, sum=700,  average=350
LAPTOP : count=1, sum=2500, average=2500

Global count=6, global sum=4600
Global average=4600/6=766.666... cent/event

Trung bình của ba group average:
(466.666...+350+2500)/3=1105.555...
=> Không bằng global average.
```

### Gợi ý bài 25

```text
Distinct(A) = 2
Distinct(B) = 2
SUM(partialDistinctCounts) = 4    // Sai

UNION({C1,C2}, {C2,C3}) = {C1,C2,C3}
Distinct(global) = 3              // Đúng
```

## 25. Ghi nhớ

**Collector tính thống kê trên tập dữ liệu đã được đưa đến nó, không tự xác định tính đúng của nghiệp vụ.** `counting` đếm phần tử, `summingInt/Long/Double` cộng các giá trị theo kiểu số, `averaging*` tính trung bình trả `Double`, còn `summarizing*` gộp count/sum/min/max/average vào một accumulator. Đặc biệt, phải chọn đúng **đơn vị đếm, khóa nhóm, currency, tập event sau dedup và chính sách correction** trước khi tin các kết quả.

Trung bình nhiều nhóm phải được tính từ **tổng các sum và tổng các count**; không cộng hay lấy trung bình đều các average khi group size khác nhau. Với dữ liệu rỗng, không biến các sentinel min/max hay average=0.0 thành khẳng định “đã có số liệu 0”. Với tiền, quản lý overflow, decimal precision và rounding; với variance/quantile/distinct, sử dụng state và thuật toán riêng.

Trong **DATA_PROCESSING**, các phép thống kê còn gắn với **batch work unit, streaming window, keyed state, watermark, retry, checkpoint, xử lý phân tán và publication**. Collector có combiner đúng chỉ bảo đảm cách merge state trong một lượt xử lý; nó **không tự bảo đảm exactly-once effect** sau crash hoặc giữa hai sink. Hãy giữ identity/version, kiểm soát memory/backpressure, kiểm chứng count/sum/min/max/avg theo nhóm và chỉ công bố snapshot khi đủ nguồn, qua quality gate và commit bền vững. **Thống kê đáng tin cậy là kết quả của tập dữ liệu đúng, phép gộp đúng và ranh giới commit đúng — không chỉ của một lời gọi `collect` ngắn gọn.**
