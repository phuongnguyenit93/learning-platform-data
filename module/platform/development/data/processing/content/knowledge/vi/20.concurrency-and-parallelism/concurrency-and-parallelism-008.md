# Tính kết hợp và khả năng phân chia của phép tính

> **Đồng thời và song song · DATA_PROCESSING** — Một pipeline dữ liệu có thể chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp trên một luồng Java, nhiều thread trong cùng JVM hoặc hàng trăm partition trong một hệ thống phân tán. Để chia một phép tính cho nhiều worker rồi gộp kết quả mà vẫn đúng, không thể chỉ thêm `parallelStream()` hoặc chia danh sách thành các đoạn bất kỳ. Phải biết **phép gộp có tính kết hợp không**, **đơn vị kết quả trung gian có đủ thông tin không**, **dữ liệu nào có thể phân chia độc lập** và **thứ tự/khóa/việc chống trùng có làm đổi ngữ nghĩa không**. Bài này tập trung vào những điều kiện ấy, dùng Java Collections và Stream API để thực hành, đồng thời chỉ ra các ràng buộc khi áp dụng cho batch, streaming, cửa sổ thời gian và hệ thống phân tán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phát biểu **tính kết hợp** (*associativity*), **phần tử đơn vị** (*identity*) và phân biệt chúng với **tính giao hoán** (*commutativity*).
2. Giải thích vì sao `SUM`, `COUNT`, `MIN`, `MAX` có thể gộp từng phần trong điều kiện phù hợp, nhưng **trung bình của các trung bình** thường sai.
3. Thiết kế **trạng thái trung gian đủ thông tin** (*sufficient partial state*) cho average, weighted average, variance, count distinct, top-K và các chỉ số theo nhóm.
4. Xác định ranh giới **phân vùng dữ liệu, gộp partial result, sắp xếp và khử trùng xuyên partition**.
5. Dùng Java 17 với `Stream`, `Collectors.toMap`, `BigDecimal`, `record` và `parallelStream()` để so sánh kết quả tuần tự, gộp các shard theo nhiều thứ tự và tính song song.
6. Nhận biết các phép tính **không kết hợp** (trừ, chia, làm tròn sớm), sai số số thực dấu phẩy động và nguy cơ sửa shared mutable state khi chạy song song.
7. Hiểu vì sao các bảo đảm về tính đúng trong batch/streaming/phân tán còn phụ thuộc **dedup, join cardinality, event-time window, state, checkpoint, idempotency và backpressure**, không chỉ một công thức cộng.
8. Đặt ra những phép **đối soát** để kiểm chứng kết quả cuối, kết quả theo khóa và kết quả qua nhiều cách chia dữ liệu.

## 2. Vì sao bài toán phân chia xuất hiện trong xử lý dữ liệu?

Giả sử có 90 triệu đơn hàng. Một máy có thể lọc và cộng doanh thu tuần tự, nhưng khi dữ liệu lớn cần chia công việc cho nhiều CPU hoặc nhiều worker:

```mermaid
flowchart LR
    A["Dữ liệu đã xác định phạm vi"] --> B["Parse + validate + dedup"]
    B --> C["Phân vùng / shuffle theo khóa"]
    C --> P1["Worker A<br/>partial aggregate"]
    C --> P2["Worker B<br/>partial aggregate"]
    C --> P3["Worker C<br/>partial aggregate"]
    P1 --> M["Merge cùng khóa"]
    P2 --> M
    P3 --> M
    M --> V["Finalize + đối soát"]
    V --> O["Kết quả công bố"]
```

Ý tưởng: thay vì gom toàn bộ dữ liệu vào một worker, mỗi worker tạo **một phần kết quả**, sau đó hợp nhất.

Với tổng doanh thu:

```text
Partition A: 100 + 200 = 300
Partition B:  50 + 150 = 200
Partition C:  80 + 120 = 200

Tổng: 300 + 200 + 200 = 700
```

Nhưng nếu mỗi partition trả về **trung bình**:

```text
Partition A: [10, 20]      → AVG = 15
Partition B: [100]         → AVG = 100

AVG(15, 100) = 57.5           ← SAI
AVG(10, 20, 100) = 130/3
                 ≈ 43.3333   ← ĐÚNG
```

Lý do: một partial average **không thể hiện có bao nhiêu phần tử**. Muốn phân chia phép trung bình, phải lưu **`(sum,count)`**, rồi chia **một lần ở cuối**.

**Bài toán cốt lõi không phải “chia được input hay không”, mà là “có tạo được state trung gian và phép merge bảo toàn ý nghĩa kết quả không”.**

## 3. Tính kết hợp (associativity)

Cho phép toán nhị phân `⊕` trên các trạng thái `a`, `b`, `c` cùng miền giá trị. Phép toán có **tính kết hợp** nếu:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c)
\]

Với phép cộng số nguyên trong miền không gây tràn:

\[
(10+20)+30=10+(20+30)=60.
\]

Nhờ vậy có thể tính:

```text
((A merge B) merge C)
hoặc
(A merge (B merge C))
```

mà không đổi kết quả ngữ nghĩa.

### 3.1. Phần tử đơn vị (*identity*)

Giá trị `e` là phần tử đơn vị nếu:

\[
e\oplus a=a\oplus e=a.
\]

Với tổng là `0`; với đếm là `0`; với nối danh sách là danh sách rỗng. Nếu một phép merge có tính kết hợp và phần tử đơn vị thì cấu trúc đó là **monoid**.

Monoid hữu ích trong hệ thống dữ liệu vì worker có thể nhận partition **rỗng** và vẫn trả một state hợp lệ để gộp với phần còn lại.

Ví dụ:

```java
record Totals(long count, BigDecimal sum) {
    static Totals zero() {
        return new Totals(0L, BigDecimal.ZERO);
    }

    static Totals combine(Totals a, Totals b) {
        return new Totals(
            Math.addExact(a.count(), b.count()),
            a.sum().add(b.sum()));
    }
}
```

State `(count,sum)` có đơn vị `(0,0)`; phép `combine` gộp từng thành phần.

### 3.2. Tính giao hoán (*commutativity*) là thuộc tính khác

Phép toán **giao hoán** nếu:

\[
a\oplus b=b\oplus a.
\]

- Cộng số nguyên là **kết hợp và giao hoán** (trong miền kết quả hợp lệ).
- Nối chuỗi là **kết hợp nhưng không giao hoán**: `"A"+"B" = "AB"` khác `"BA"`.
- Trừ không kết hợp: `(10-4)-2=4`, còn `10-(4-2)=8`.
- Phép chia không kết hợp: `(16/4)/2=2`, còn `16/(4/2)=8`.

**Cần phân biệt rõ:**

- *Chỉ thay cách đặt ngoặc/gộp partial* → tính **kết hợp** là điều kiện chính.
- *Đổi cả thứ tự các partial hoặc các phần tử* → **giao hoán** hoặc cơ chế giữ thứ tự cần được xét thêm.
- *Chia thành nhóm khác nhau* → còn phải bảo đảm mọi phần tử được tính đúng số lần, cùng một khóa và cùng quy tắc tiền xử lý.

Một phép nối chuỗi có thể được chia để tính song song nhưng phải có quy tắc **giữ đúng thứ tự đầu vào**, không tùy tiện merge theo thứ tự worker hoàn thành.

### 3.3. Tính kết hợp không đồng nghĩa phép toán có phép nghịch đảo

Cộng có phép trừ để rút đóng góp cũ. `MIN` có tính kết hợp nhưng không thể khôi phục giá trị nhỏ thứ hai từ **chỉ một số nhỏ nhất** khi số nhỏ nhất bị xóa.

Ví dụ:

```text
MIN([2,5,8]) = 2
Xóa phần tử 2 → MIN mới = 5

Chỉ biết state MIN=2 không đủ để tìm MIN mới.
```

Tương tự, `SUM` dễ gộp nhưng nếu phải xóa/sửa một giao dịch mà không còn giá trị đóng góp cũ, state chỉ có SUM cũng không đủ để xác định khoản cần trừ.

## 4. Khả năng phân chia (*decomposability*) của một phép tính

Giả sử tập bản ghi `D` được tách thành các tập `D1, D2, ..., Dk`. Một phép tổng hợp phân chia tốt thường có ba hàm:

- `lift(event)`: biến một bản ghi thành **partial state**.
- `combine(a,b)`: gộp hai partial state **cùng ý nghĩa và cùng khóa**.
- `finish(state)`: tạo chỉ số cuối từ state đã gộp.

\[
\operatorname{result}(D)
=\operatorname{finish}
\left(
\bigoplus_{x\in D}\operatorname{lift}(x)
\right).
\]

Với các partition đã chia đúng và không trùng không thiếu:

\[
\bigoplus_{x\in D}\operatorname{lift}(x)
=
\bigoplus_{i=1}^{k}
\left(
\bigoplus_{x\in D_i}\operatorname{lift}(x)
\right).
\]

**Điều kiện:** các partition phải thực sự đại diện cho tập `D` theo ngữ nghĩa cần tính. Nếu một event xuất hiện hai lần ở hai partition nhưng hợp đồng chỉ cho đếm một lần, việc hợp nhất các tổng **đã đếm trùng** không làm chúng tự trở nên đúng.

### 4.1. Ví dụ `SUM` và `COUNT`

```text
lift(amount) = (count=1, sum=amount)

combine((c1,s1),(c2,s2))
  = (c1+c2, s1+s2)

finish((c,s))
  = count=c, sum=s
```

Có thể kết hợp mọi partial theo cây:

```text
           (count=7, sum=440000)
                    /      \
          (count=4,...)   (count=3,...)
             /    \         /     \
           A       B       C       D
```

Chiều sâu cây gộp có thể nhỏ hơn so với cộng tuần tự, nhưng chi phí shuffle/network/state cần được cân nhắc.

### 4.2. Ví dụ `AVG`

```text
lift(amount) = (sum=amount, count=1)

combine((s1,c1),(s2,c2))
  = (s1+s2,c1+c2)

finish((sum,count))
  = sum / count, chỉ chia và làm tròn cuối cùng
```

Với `[10,20]` và `[100]`:

```text
partial A = (30,2)
partial B = (100,1)

merged = (130,3)
AVG = 130/3 ≈ 43.3333
```

**Không lấy AVG của các AVG** nếu trọng số/tổng số bản ghi của từng partial khác nhau.

### 4.3. Weighted average

Trung bình có trọng số:

\[
\bar{x}_w =
\frac{\sum_i w_i x_i}{\sum_i w_i}.
\]

State cần gộp là `(weightedSum, weightSum)`. Chỉ lưu partial weighted average rồi lấy trung bình các partial là sai khi tổng trọng số khác nhau. Nếu `weightSum=0` hoặc trọng số âm bị cấm theo nghiệp vụ, phải có chính sách kiểm tra riêng.

### 4.4. Khi không có partial state kích thước cố định

Một số phép tính chính xác cần lưu nhiều thông tin:

- **COUNT DISTINCT chính xác:** có thể giữ một `Set<key>` rồi hợp nhất bằng **hợp tập**; phép hợp có kết hợp, giao hoán và tính lặp không làm đổi kết quả. Nhưng bộ nhớ có thể tăng theo số key duy nhất.
- **Median/percentile chính xác của dữ liệu tùy ý:** thường cần đủ thông tin về phân phối (ví dụ danh sách/sắp thứ tự hoặc cấu trúc tương đương); không thể suy ra từ một vài số `sum,count,min,max`.
- **Top-K chính xác:** có thể giữ K ứng viên tốt nhất trong từng partition rồi gộp/top-K lại nếu có một **thứ tự tổng quát nhất quán**, ràng buộc hòa/tie-break và cùng tập ứng viên; nếu cần đối phó deletion hoặc join sau đó, phải xét lưu thêm.
- **Approximate distinct/quantiles:** thuật toán sketch có state hữu hạn hơn, nhưng là **xấp xỉ** với sai số/độ tin cậy riêng; để merge được phải tương thích cấu hình hash, seed, precision và phiên bản.

**Phân chia được** không có nghĩa “luôn giữ được state nhỏ”. Có thể merge đúng nhưng chi phí trung gian vẫn quá lớn.

## 5. Bảng lựa chọn partial state

| Chỉ số | Partial state phù hợp | Phép gộp | Có thể chia trực tiếp? | Điều kiện cần chú ý |
|---|---|---|---|---|
| `SUM(amount)` | Tổng `BigDecimal` hoặc integer đơn vị nhỏ nhất | Cộng | Có | Không làm tròn sớm, không đếm trùng |
| `COUNT` | Số lượng nguyên | Cộng | Có | Nguy cơ overflow nếu miền quá lớn |
| `MIN`, `MAX` | Giá trị cực trị hoặc `Optional` | Min/max | Có | Không dễ retract khi phần tử cực trị bị xóa |
| `AVG` | `(sum,count)` | Cộng từng thành phần | Có, **nếu giữ state đủ** | Chia cuối, xử lý count=0 |
| Weighted average | `(Σw·x,Σw)` | Cộng từng thành phần | Có, nếu giữ state đủ | Đơn vị, trọng số và miền |
| `COUNT DISTINCT` chính xác | `Set<ID>` | Hợp tập | Có, nhưng state có thể lớn | Quy tắc chuẩn hóa ID xuyên partition |
| Median chính xác | Phân phối đủ chi tiết / dữ liệu đã sắp | Merge phân phối | Có điều kiện, state lớn | Không suy ra từ sum/count |
| Top-K | Tập K ứng viên có thứ tự tổng quát | Merge rồi chọn K | Có điều kiện | Tie-break ổn định, cùng tiêu chí |
| Variance | `(count,mean,M2)` hoặc thống kê đủ | Công thức merge Welford phù hợp | Có điều kiện | Sai số floating-point, miền giá trị |
| First/last theo timestamp | Ứng viên có khóa thời gian và tie-break | Chọn min/max theo thứ tự tổng quát | Có điều kiện | Không dùng thứ tự worker hoàn thành |
| `STRING_AGG` có thứ tự | Chuỗi + metadata vị trí / danh sách | Nối **đúng thứ tự** | Có điều kiện | Không giao hoán; không merge tùy ý |
| `COUNT DISTINCT` bằng tổng các count từng shard | Một số nguyên mỗi shard | Cộng | **Thường không** | Cùng ID có thể nằm nhiều shard |
| Median từ `(sum,count)` | Chỉ hai số | Không có phép merge đủ | **Không** | Đã mất phân phối cần thiết |
| `A - B - C` | Một số sau trừ từng bước | Trừ tùy thứ tự | **Không** | Phép trừ không kết hợp |

## 6. Những yêu cầu vượt ngoài tính kết hợp

### 6.1. Phân vùng phải đúng đơn vị nghiệp vụ

Nếu báo cáo tính doanh thu theo `(windowStart, region)`, mỗi event đủ điều kiện phải được định danh, lọc và gán **đúng nhóm** trước khi gộp partial.

```text
Kết quả cuối theo group key g
  = merge tất cả đóng góp của g
```

Gộp tổng **Bắc** với tổng **Nam** rồi cố phân lại vùng sau khi đã mất `region` là không thể. Một scalar `sum=440000` không chứa đủ thông tin để tái phân nhóm thành bốn khóa.

### 6.2. Phép `map/filter` phải cùng hợp đồng ở mọi worker

Hai worker phải thống nhất:

- Chuẩn hóa ID, kiểu dữ liệu và null policy.
- Đơn vị số tiền, độ chính xác/scale và quy tắc làm tròn.
- Trạng thái nghiệp vụ nào được tính (ví dụ `PAID`).
- `ZoneId`, event time và ranh giới cửa sổ `[start,end)`.
- Snapshot/phiên bản tham chiếu khi join.
- Chính sách xử lý bản lỗi, duplicate, update và refund.

Nếu worker A nhóm theo UTC còn worker B nhóm theo `Asia/Ho_Chi_Minh`, thì **cả hai có thể cộng tiền chính xác nhưng gộp ra báo cáo sai** vì key ngày khác nghĩa.

### 6.3. Global dedup không thể thay bằng dedup riêng từng partition

Giả sử:

```text
Partition A: E01=100000, E02=80000
Partition B: E02=80000, E03=50000
```

Nếu `E02` chỉ là **một sự kiện được gửi lại**, thì:

```text
SUM riêng A = 180000
SUM riêng B = 130000
SUM partial = 310000        ← Sai, E02 tính hai lần

SUM theo các eventId duy nhất
= 100000 + 80000 + 50000
= 230000                  ← Đúng
```

Tính kết hợp của phép cộng **không tự loại bản trùng**. Có thể xử lý bằng:

1. Repartition/shuffle tất cả bản ghi theo `eventId`, dedup với một chủ sở hữu key, rồi repartition theo `groupKey` để tổng hợp.
2. Dùng unique constraint/idempotency store có transaction theo `eventId`.
3. Giữ một cấu trúc đủ thông tin về event (ví dụ `Map<eventId,amount>`) và hợp nhất theo ID với chính sách **xung đột**, rồi mới tính tổng.

Cách thứ ba có thể làm state rất lớn; cần tính toán trade-off về retention và replay. **Không gộp hai số sum đã loại riêng từng shard rồi kỳ vọng chúng tự sửa duplicate xuyên shard.**

### 6.4. Join phải giữ đúng cardinality

Một phép join nhiều–một có thể an toàn cho doanh thu đơn hàng **nếu khóa tham chiếu duy nhất**. Nếu join một đơn với nhiều item rồi lại nhiều promotion, phép nhân dòng có thể khiến một đơn xuất hiện sáu lần.

```text
Order O1: amount=100
Items: 2 dòng
Promotions: 3 dòng

Join cả hai bảng theo orderId
→ 2 × 3 = 6 dòng

SUM(order.amount) trên 6 dòng = 600 ← Sai
```

Dù SUM có kết hợp và phân tán tốt đến đâu, **grain đã sai** nên kết quả vẫn sai. Cần chọn phép join phù hợp, tổng hợp trước, dùng semi join/anti join hoặc xác định lại đơn vị đo. Một phép tổng hợp chia được **không sửa được lỗi nhân dòng ở bước join**.

### 6.5. Trạng thái hiện hành và sự kiện ledger là hai mô hình khác nhau

Nếu nguồn gửi snapshot:

```text
O101/v1 PAID 100000
O101/v2 PAID 120000
```

thì chỉ cộng hai bản sẽ ra `220000`, sai nếu KPI là **doanh thu trạng thái hiện hành**. Cần chọn version thắng và **rút đóng góp cũ**:

\[
\mathrm{newTotal}=\mathrm{oldTotal}-100000+120000.
\]

Nếu nguồn gửi **bút toán** `PaymentCaptured` và `RefundIssued`, cả hai đều có ý nghĩa riêng; phải áp dụng ledger/delta theo loại sự kiện, không giữ một bản mới nhất theo `orderId`.

**Tính kết hợp được áp dụng sau khi đã quyết định đúng “mỗi record đóng góp gì”.**

## 7. Phép tính không kết hợp, sai số và làm tròn

### 7.1. Trừ, chia và chọn theo thứ tự đến

```text
(100 - 30) - 20 = 50
100 - (30 - 20) = 90
```

Không được thay phép tính trừ tuần tự bằng `reduce`/`parallelStream` với một combiner trừ bất kỳ.

Nếu nghiệp vụ yêu cầu `100 - SUM(refunds)`, hãy mô hình hóa:

```text
SUM(paymentCredits) - SUM(refunds)
```

hoặc mỗi bút toán là một đóng góp có dấu được định nghĩa, rồi **cộng** các đóng góp. Việc dùng dấu âm cần kèm kiểm tra domain, ID và quy tắc replay để tránh refund bị trừ hai lần.

### 7.2. Floating-point thường không kết hợp theo toán máy

`double` có làm tròn nhị phân. Ví dụ:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;
double right = a + (b + c);

// left thường là 1.0, right thường là 0.0
```

Trong toán thực phép cộng kết hợp, nhưng **cộng `double` trên máy không có kết quả bit-for-bit bất biến khi thay thứ tự gộp**. Một parallel reduction có thể dùng cây merge khác và cho sai khác nhỏ.

Biện pháp:

- Dùng **integer đơn vị nhỏ nhất** với kiểm tra overflow nếu phù hợp.
- Dùng **`BigDecimal`** cho tiền, giữ scale/rounding rõ; không chia/làm tròn giữa các partial.
- Nếu bắt buộc dùng floating-point cho thống kê, đặt tiêu chí sai số/tolerance và chọn thuật toán giảm sai số thích hợp.
- Không hứa mọi kết quả `double` song song giống bit-by-bit kết quả tuần tự.

### 7.3. Làm tròn sớm làm mất thông tin

Ví dụ hai shard có trung bình:

```text
Shard A: [1, 2] → AVG = 1.5
Shard B: [100]  → AVG = 100
```

Nếu làm tròn từng shard thành số nguyên rồi cộng/trung bình, không còn dữ liệu để tính trung bình toàn cục chính xác. Ngay cả khi trả partial ở dạng decimal, nếu chỉ trả `avg` mà không trả `count`, vẫn không đủ.

**Giữ `sum,count` và làm tròn ở bước `finish`**, với chính sách `RoundingMode` được ghi rõ.

### 7.4. Tràn số và miền giá trị

Phép cộng `long` chỉ đúng theo ý nghĩa số học mong muốn **nếu không tràn**. Trong Java:

```java
long count = Math.addExact(partA, partB);
```

`Math.addExact` ném ngoại lệ nếu vượt giới hạn `long`. Một số phép cộng theo kiểu số nguyên tràn vòng có thể vẫn có tính kết hợp trên miền bit, nhưng **không còn biểu thị số lượng thực đúng nghĩa**. Khi dữ liệu rất lớn, cần xử lý overflow rõ, không âm thầm trả số âm.

### 7.5. `BigDecimal` và scale

`new BigDecimal("10.0")` và `new BigDecimal("10.00")` có `compareTo(...) == 0` nhưng `equals(...)` có thể khác vì scale. Khi so trạng thái/đối soát:

- Chốt chuẩn scale/đơn vị trước khi lưu.
- Hoặc so tiền theo `compareTo` nếu chỉ quan tâm giá trị số học.
- Không lấy `stripTrailingZeros` hay `setScale` tùy ý nếu nghiệp vụ cần giữ precision nguyên gốc.

Ví dụ code bên dưới dùng **VND nguyên**, chuẩn hóa `BigDecimal` về scale 0 trước khi tạo state, nên so sánh các `record`/`Map` có thể dùng `equals` nhất quán.

## 8. Java 17: cùng kết quả khi tổng hợp tuần tự, theo partition và song song

Bài thực hành dùng **ba file/partition mô phỏng** với bản gửi lại xuyên partition. Trước khi chia tính toán theo `(windowStart,region)`, ví dụ sẽ:

1. Parse/validate từng dòng; dòng lỗi được đếm riêng.
2. Dedup theo `eventId` trên **toàn bộ phạm vi ba partition mô phỏng**; cùng ID mà payload sau chuẩn hóa khác nhau là xung đột.
3. Lọc `PAID`; đơn `CANCELLED` hợp lệ nhưng không tính.
4. Join snapshot `customerId → region` (N:1); bản không match đếm riêng.
5. Căn cửa sổ tumbling năm phút theo **event time UTC** bằng `Instant`.
6. Phân **những đóng góp hợp lệ** thành ba shard rồi tạo partial `(count,sum)` cho từng `WindowKey`.
7. Gộp partial theo thứ tự xuôi, thứ tự ngược và so với `parallelStream()`.
8. Chỉ **ở cuối** tính giá trị trung bình `sum/count` cho từng nhóm.

Ví dụ được thiết kế để minh họa **tính kết hợp và phân chia tính toán**, không phải một streaming engine có broker, watermark hay checkpoint.

### 8.1. Dữ liệu mẫu

| Partition nguồn | Event | Customer | Status | Amount | occurredAt | Quyết định |
|---|---|---|---|---:|---|---|
| A | E01 | C01 | PAID | 100000 | 09:00:10Z | Bắc / 09:00 |
| A | E02 | C02 | PAID | 80000 | 09:01:00Z | Nam / 09:00 |
| A | E03 | C01 | PAID | 50000 | 09:02:00Z | Bắc / 09:00 |
| A | E05 | C01 | CANCELLED | 60000 | 09:03:00Z | Loại theo nghiệp vụ |
| B | E02 (lặp) | C02 | PAID | 80000 | 16:01:00+07:00 | Trùng cùng `Instant` |
| B | E04 | C02 | PAID | 70000 | 09:06:00Z | Nam / 09:05 |
| B | E06 | C01 | PAID | 30000 | 09:04:59Z | Bắc / 09:00 |
| B | E08 | C99 | PAID | 40000 | 09:02:30Z | Unmatched |
| C | E07 | C02 | PAID | 90000 | 09:07:30Z | Nam / 09:05 |
| C | E09 | C01 | PAID | 20000 | 09:05:15Z | Bắc / 09:05 |
| C | E10 | C01 | PAID | `"bad"` | 09:01:25Z | Invalid |

Mọi thời điểm chỉ có giờ trong bảng `...Z` đều thuộc ngày **2026-11-01**. E02 lặp ở B dùng `2026-11-01T16:01:00+07:00`, cùng `Instant` với `2026-11-01T09:01:00Z`; dữ liệu chỉ được chống trùng sau khi chuẩn hóa.

**Kỳ vọng:** 11 dòng nguồn → 1 invalid, 1 duplicate, 9 event duy nhất → 1 CANCELLED, 8 PAID → 1 unmatched, 7 included → **4 nhóm**, tổng **440000 VND**.

### 8.2. Chương trình Java 17 độc lập

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class AssociativeAggregationDemo {
    record RawEvent(
        String eventId, String customerId, String statusText,
        String amountText, String occurredAtText
    ) {}

    enum Status { PAID, CANCELLED }

    record Event(
        String eventId, String customerId, Status status,
        BigDecimal amountVnd, Instant occurredAt
    ) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(Event event) implements ParseResult {}
    record Rejected(String eventId, String reason)
        implements ParseResult {}

    record Enriched(Event event, String region) {}
    record GroupKey(Instant windowStart, String region) {}

    record Totals(long count, BigDecimal sumVnd) {
        static Totals zero() {
            return new Totals(0L, BigDecimal.ZERO);
        }

        static Totals combine(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.sumVnd().add(b.sumVnd()));
        }

        BigDecimal averageVnd() {
            if (count == 0) {
                throw new IllegalStateException("EMPTY_GROUP");
            }
            return sumVnd.divide(
                BigDecimal.valueOf(count),
                2, RoundingMode.HALF_UP);
        }
    }

    static String normalize(String value) {
        return value == null
            ? null : value.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawEvent raw) {
        if (raw == null) return new Rejected("?", "NULL_ROW");

        String id = normalize(raw.eventId());
        String customer = normalize(raw.customerId());
        String status = normalize(raw.statusText());

        if (id == null || id.isBlank())
            return new Rejected("?", "MISSING_EVENT_ID");
        if (customer == null || customer.isBlank())
            return new Rejected(id, "MISSING_CUSTOMER");
        if (!"PAID".equals(status) && !"CANCELLED".equals(status))
            return new Rejected(id, "INVALID_STATUS");
        if (raw.amountText() == null ||
                !raw.amountText().strip().matches("[0-9]+"))
            return new Rejected(id, "INVALID_AMOUNT");

        BigDecimal amount = new BigDecimal(
            raw.amountText().strip());
        if (amount.signum() <= 0) {
            return new Rejected(id, "INVALID_AMOUNT");
        }
        // Các Amount hợp lệ đều là số VND nguyên, scale = 0.
        amount = amount.setScale(0, RoundingMode.UNNECESSARY);

        if (raw.occurredAtText() == null ||
                raw.occurredAtText().isBlank()) {
            return new Rejected(id, "MISSING_TIMESTAMP");
        }
        try {
            Instant instant = OffsetDateTime.parse(
                raw.occurredAtText().strip()).toInstant();
            return new Accepted(new Event(
                id, customer, Status.valueOf(status),
                amount, instant));
        } catch (DateTimeParseException ex) {
            return new Rejected(
                id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static RawEvent row(
        String id, String customer, String status,
        String amount, String occurredAt
    ) {
        return new RawEvent(
            id, customer, status, amount, occurredAt);
    }

    static Instant windowStart(Instant instant) {
        long startSeconds =
            Math.floorDiv(instant.getEpochSecond(), 300L) * 300L;
        return Instant.ofEpochSecond(startSeconds);
    }

    static GroupKey groupOf(Enriched value) {
        return new GroupKey(
            windowStart(value.event().occurredAt()),
            value.region());
    }

    // Collector không chia sẻ một HashMap mutable giữa các worker.
    static Map<GroupKey, Totals> aggregate(
        Stream<Enriched> input
    ) {
        return input.collect(Collectors.toMap(
            AssociativeAggregationDemo::groupOf,
            e -> new Totals(1L, e.event().amountVnd()),
            Totals::combine
        ));
    }

    // Gộp các partial map theo cùng GroupKey.
    static Map<GroupKey, Totals> mergePartials(
        List<Map<GroupKey, Totals>> partials
    ) {
        Map<GroupKey, Totals> result = new HashMap<>();
        for (Map<GroupKey, Totals> part : partials) {
            for (Map.Entry<GroupKey, Totals> entry
                    : part.entrySet()) {
                result.merge(
                    entry.getKey(), entry.getValue(),
                    Totals::combine);
            }
        }
        return result;
    }

    public static void main(String[] args) {
        // Ba partition nguồn, E02 lặp xuyên partition.
        List<List<RawEvent>> inputParts = List.of(
            List.of(
                row("E01", "C01", "PAID", "100000",
                    "2026-11-01T09:00:10Z"),
                row("E02", "C02", "PAID", "80000",
                    "2026-11-01T09:01:00Z"),
                row("E03", "C01", "PAID", "50000",
                    "2026-11-01T09:02:00Z"),
                row("E05", "C01", "CANCELLED", "60000",
                    "2026-11-01T09:03:00Z")
            ),
            List.of(
                row(" e02 ", "C02", " paid ", "80000",
                    "2026-11-01T16:01:00+07:00"),
                row("E04", "C02", "PAID", "70000",
                    "2026-11-01T09:06:00Z"),
                row("E06", "C01", "PAID", "30000",
                    "2026-11-01T09:04:59Z"),
                row("E08", "C99", "PAID", "40000",
                    "2026-11-01T09:02:30Z")
            ),
            List.of(
                row("E07", "C02", "PAID", "90000",
                    "2026-11-01T09:07:30Z"),
                row("E09", "C01", "PAID", "20000",
                    "2026-11-01T09:05:15Z"),
                row("E10", "C01", "PAID", "bad",
                    "2026-11-01T09:01:25Z")
            )
        );

        List<ParseResult> parsed = inputParts.stream()
            .flatMap(List::stream)
            .map(AssociativeAggregationDemo::parse)
            .toList();

        List<Rejected> invalid = parsed.stream()
            .filter(p -> p instanceof Rejected)
            .map(p -> (Rejected) p)
            .toList();

        List<Event> valid = parsed.stream()
            .filter(p -> p instanceof Accepted)
            .map(p -> ((Accepted) p).event())
            .toList();

        // Mô phỏng dedup TOÀN CỤC trước khi tạo partial SUM.
        Map<String, Event> unique = new LinkedHashMap<>();
        int duplicates = 0;
        for (Event event : valid) {
            Event old = unique.putIfAbsent(
                event.eventId(), event);
            if (old != null) {
                if (!old.equals(event)) {
                    throw new IllegalStateException(
                        "CONFLICTING_EVENT_ID " + event.eventId());
                }
                duplicates++;
            }
        }

        List<Event> paid = unique.values().stream()
            .filter(e -> e.status() == Status.PAID)
            .toList();

        Map<String, String> regionByCustomer =
            Map.of("C01", "Bắc", "C02", "Nam");

        List<Event> unmatched = paid.stream()
            .filter(e -> !regionByCustomer.containsKey(
                e.customerId()))
            .toList();

        List<Enriched> included = paid.stream()
            .flatMap(e -> Optional.ofNullable(
                    regionByCustomer.get(e.customerId()))
                .map(r -> new Enriched(e, r))
                .stream())
            .toList();

        // Chia 7 đóng góp đã dedup thành 3 shard mô phỏng.
        List<List<Enriched>> shards = new ArrayList<>();
        for (int i = 0; i < 3; i++) {
            shards.add(new ArrayList<>());
        }
        for (int i = 0; i < included.size(); i++) {
            shards.get(i % shards.size()).add(included.get(i));
        }

        List<Map<GroupKey, Totals>> partials = shards.stream()
            .map(shard -> aggregate(shard.stream()))
            .toList();

        Map<GroupKey, Totals> sequential =
            aggregate(included.stream());
        Map<GroupKey, Totals> forward =
            mergePartials(partials);

        List<Map<GroupKey, Totals>> reverseOrder =
            new ArrayList<>(partials);
        Collections.reverse(reverseOrder);
        Map<GroupKey, Totals> backward =
            mergePartials(reverseOrder);

        Map<GroupKey, Totals> parallel =
            aggregate(included.parallelStream());

        boolean forwardEqual = sequential.equals(forward);
        boolean reverseEqual = sequential.equals(backward);
        boolean parallelEqual = sequential.equals(parallel);
        if (!forwardEqual || !reverseEqual || !parallelEqual) {
            throw new AssertionError(
                "PARTITION_MERGE_RECONCILIATION_FAILED");
        }

        System.out.printf(
            "raw=%d valid=%d invalid=%d duplicates=%d " +
            "unique=%d cancelled=%d paid=%d unmatched=%d " +
            "included=%d shards=%d groups=%d%n",
            parsed.size(), valid.size(), invalid.size(),
            duplicates, unique.size(), unique.size() - paid.size(),
            paid.size(), unmatched.size(), included.size(),
            shards.size(), sequential.size());

        System.out.println(
            "SEQUENTIAL_EQUALS_PARTITION_MERGE=" + forwardEqual);
        System.out.println(
            "REVERSE_MERGE_EQUALS=" + reverseEqual);
        System.out.println(
            "PARALLEL_STREAM_EQUALS=" + parallelEqual);

        sequential.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) ->
                    e.getKey().windowStart())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> {
                Totals total = entry.getValue();
                System.out.printf(
                    "%s | %s | count=%d | revenue=%s " +
                    "| average=%s%n",
                    entry.getKey().windowStart(),
                    entry.getKey().region(), total.count(),
                    total.sumVnd().toPlainString(),
                    total.averageVnd().toPlainString());
            });

        long count = sequential.values().stream()
            .mapToLong(Totals::count).sum();
        BigDecimal revenue = sequential.values().stream()
            .map(Totals::sumVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.printf(
            "reportCount=%d reportRevenue=%s%n",
            count, revenue.toPlainString());

        invalid.forEach(r -> System.out.println(
            "REJECT " + r.eventId() + " " + r.reason()));
        unmatched.forEach(e -> System.out.println(
            "UNMATCHED " + e.eventId()));
    }
}
```

### 8.3. Kết quả dự kiến

```text
raw=11 valid=10 invalid=1 duplicates=1 unique=9 cancelled=1 paid=8 unmatched=1 included=7 shards=3 groups=4
SEQUENTIAL_EQUALS_PARTITION_MERGE=true
REVERSE_MERGE_EQUALS=true
PARALLEL_STREAM_EQUALS=true
2026-11-01T09:00:00Z | Bắc | count=3 | revenue=180000 | average=60000.00
2026-11-01T09:00:00Z | Nam | count=1 | revenue=80000 | average=80000.00
2026-11-01T09:05:00Z | Bắc | count=1 | revenue=20000 | average=20000.00
2026-11-01T09:05:00Z | Nam | count=2 | revenue=160000 | average=80000.00
reportCount=7 reportRevenue=440000
REJECT E10 INVALID_AMOUNT
UNMATCHED E08
```

### 8.4. Vì sao ba cách tính cho kết quả giống nhau?

- `aggregate(included.stream())` xử lý tuần tự toàn bộ **bảy đóng góp hợp lệ**.
- `aggregate(shard.stream())` tạo các partial `Map<GroupKey,Totals>`. `mergePartials` gộp hai giá trị **cùng khóa** bằng `Totals.combine`.
- `mergePartials` với danh sách shard đảo ngược tạo **cây/thứ tự merge khác**, nhưng `(count,sum)` vẫn cho cùng số học nguyên và thập phân chính xác.
- `aggregate(included.parallelStream())` cho phép Stream API chia công việc và gộp partial do collector quản lý. Không có lambda nào trực tiếp cộng vào một `HashMap` dùng chung ngoài collector.
- `BigDecimal` của dữ liệu mẫu được chuẩn hóa VND nguyên (scale 0), phép cộng không làm tròn. `Math.addExact` phát hiện overflow của bộ đếm thay vì im lặng quay vòng.

**Không nên suy rộng rằng mọi `parallelStream()` đều nhanh hơn hoặc mọi phép `reduce` đều giữ kết quả giống nhau.** Chỉ dữ liệu và phép gộp đã được mô hình hóa phù hợp mới cho phép phân chia như trên.

### 8.5. Đối soát đầu vào và kết quả

```text
raw = invalid + valid
    = 1 + 10 = 11

valid = duplicates + unique
      = 1 + 9 = 10

unique = cancelled + paid
       = 1 + 8 = 9

paid = unmatched + included
     = 1 + 7 = 8

Bắc / 09:00:
  E01 100000 + E03 50000 + E06 30000
  = 180000; count=3

Nam / 09:00:
  E02 80000
  = 80000; count=1

Bắc / 09:05:
  E09 20000
  = 20000; count=1

Nam / 09:05:
  E04 70000 + E07 90000
  = 160000; count=2

reportCount = 3+1+1+2 = 7
reportRevenue = 180000+80000+20000+160000
              = 440000 VND
```

Nếu dedup **chỉ trong mỗi partition nguồn**, E02 có thể bị tính hai lần:

```text
Số lượng included sai = 8
Doanh thu sai = 440000 + 80000 = 520000 VND
```

Phép cộng vẫn có tính kết hợp: **lỗi xuất phát từ tập đóng góp sai trước phép gộp**. Do đó đối soát phải bao phủ toàn bộ các bước **parse → dedup → filter → join → group → merge**, không chỉ so `SUM`.

### 8.6. Ranh giới và giới hạn của mã mẫu

- `inputParts` là các `List` hữu hạn mô phỏng partition; `parallelStream()` dùng CPU **trong một JVM**, không phải phân tán đa máy.
- Global dedup được mô phỏng bằng một `LinkedHashMap` tập trung để dễ kiểm chứng; production có thể cần **shuffle theo eventId**, state store hoặc unique constraint ở sink.
- Ví dụ gộp theo tumbling windows 5 phút UTC từ `event time`. Nó **chưa triển khai watermark**, allowed lateness, late correction hoặc checkpoint.
- Không dùng `Collectors.groupingByConcurrent` vì bài này muốn chứng minh khả năng dùng **partial state riêng rồi merge**; một collector concurrent không tự bảo đảm mọi downstream accumulator có thể cập nhật đồng thời.
- Dữ liệu mẫu chỉ có event `PAID` độc lập, không có phiên bản chỉnh sửa cùng `orderId`. Với state snapshot, phải chọn version và rút đóng góp cũ.
- Với tiền nhiều loại tiền tệ hoặc đơn vị khác, phải **nhóm hoặc quy đổi theo hợp đồng** trước khi cộng; `100 VND + 10 USD` không phải một tổng tiền hợp lệ.
- Vẫn cần kiểm tra nguồn đã đọc đủ partition, bảng tham chiếu đúng snapshot, output sink idempotent và chính sách retry nếu triển khai thực.
- Ba so sánh map bằng nhau ở đây là **một phép kiểm tra trên dữ liệu mẫu**, không thay thế QA chuyên môn, compile/test và kiểm thử phân tán khi đưa vào sản xuất.

## 9. `Stream.reduce`, `collect` và combiner: chọn đúng hợp đồng

Java Stream cung cấp các cơ chế giảm kết quả (*reduction*):

### 9.1. `reduce` bất biến (*immutable reduction*)

```java
Totals result = values
    .map(e -> new Totals(1L, e.amountVnd()))
    .reduce(Totals.zero(), Totals::combine);
```

Đây là mô hình thuận lợi khi:

- `Totals.zero()` là **identity**.
- `Totals.combine` **kết hợp** và không có side effect.
- Không có overflow trong miền hợp lệ.
- `values` đã có đúng những đóng góp cần tính.

Đoạn minh họa giả định `values` là `Stream<Event>` phù hợp với các kiểu đã định nghĩa trong chương trình. Khi dùng `parallel()`, Stream API có quyền thay cách nhóm các phép gộp; do đó tính kết hợp là yêu cầu thực tế.

### 9.2. `collect` với accumulator mutable

`Collectors.toMap` hoặc `groupingBy` quản lý việc tạo và merge container phù hợp với collector. Với custom collector, ba thành phần cần tương thích:

- **Supplier:** tạo container **mới**, không chia sẻ một instance giữa các phần chưa kết hợp.
- **Accumulator:** áp dụng một phần tử vào container theo hợp đồng.
- **Combiner:** hợp nhất hai container mà không làm mất/nhân dữ liệu.

**Không đánh dấu `CONCURRENT`** cho collector nếu accumulator/container không thực sự an toàn khi nhiều thread gọi đồng thời. Đừng tự động suy rằng dùng `ConcurrentHashMap` ở ngoài là đủ nếu các giá trị mutable bên trong vẫn bị cập nhật không đồng bộ.

### 9.3. Phản ví dụ: dùng side effect trên shared state

```java
// KHÔNG AN TOÀN cho tính tổng song song:
long[] count = {0L};
orders.parallelStream().forEach(order -> {
    count[0]++;    // race condition / lost update
});
```

Nhiều thread cùng đọc/sửa `count[0]` nên có thể mất lần tăng. Thay bằng reduction:

```java
long count = orders.parallelStream().count();
```

hoặc collector phù hợp với logic cần tính. `AtomicLong.incrementAndGet` có thể làm một bộ đếm thread-safe nhưng vẫn có **contention, phụ thuộc thứ tự và tác dụng phụ**, không tự giải quyết dedup, retry hoặc partition-level correctness.

### 9.4. Encounter order và nguồn không có thứ tự

Nếu thuật toán yêu cầu “lấy 5 bản đầu tiên” hoặc nối chuỗi đúng thứ tự, cần một **thứ tự xác định** từ nghiệp vụ (ví dụ `(eventTime,eventId)`), chứ không lấy “worker nào xong trước”.

Parallel pipeline có thể có nguồn có thứ tự, nhưng không nên dựa vào thứ tự hoàn thành của `forEach` để xác định logic. Nếu cần kết quả bất biến qua nhiều partition, hãy xây comparator/tie-break ổn định hoặc giữ sequence metadata để merge đúng.

## 10. Vì sao không phải mọi phép biến đổi đều chia được tùy ý?

### 10.1. Các phép xử lý thuần túy theo từng dòng

Những phép như:

```text
map(event)        → normalizeId
filter(event)     → status == PAID
validate(event)   → parse amount/time
```

thường dễ phân chia nếu mỗi phép phụ thuộc **chỉ bản ghi hiện tại** và phiên bản cấu hình được cố định.

Nhưng nếu `map` đọc `Instant.now()` để chọn “giao dịch trong 5 phút gần nhất” thì cùng event ở các worker/chạy lại có thể cho kết quả khác. Nếu hàm tra một bảng tham chiếu đang thay đổi, hai shard có thể nhìn thấy snapshot khác nhau.

Vì vậy tính **thuần túy/xác định** của việc tạo đóng góp là điều kiện nền tảng để merge có ý nghĩa.

### 10.2. `distinct`, `sorted` và `limit`

- `distinct` chính xác cần biết phần tử đã xuất hiện **trên phạm vi toàn bộ tập** theo khóa bằng nhau; distinct riêng shard không đủ khi ID có mặt ở nhiều shard.
- `sorted` toàn cục cần hợp nhất thứ tự giữa các shard (merge sort hoặc shuffle/sort), không đơn giản nối các kết quả đã sắp cục bộ theo thứ tự worker hoàn thành.
- `limit(K)` lấy K bản đầu theo một thứ tự cụ thể; nếu shard tự lấy K bản đầu theo thứ tự đến rồi merge, kết quả có thể không tương đương `limit(K)` toàn cục.
- **Top-K theo comparator nhất quán** lại có thể gộp theo partial top-K với điều kiện tie-break và cùng phạm vi; khác với `limit(K)` theo encounter order tùy ý.

### 10.3. Join và group không có cùng khóa phân vùng

Nếu dataset A được partition theo `orderId` nhưng dataset B theo `customerId`, phép join `A.customerId=B.customerId` có thể phải **shuffle/repartition** để các giá trị cùng khóa gặp nhau.

Không thể chỉ join cục bộ trong từng shard rồi cộng các kết quả, trừ khi có bảo đảm **co-partition** hoặc bảng nhỏ được broadcast đúng snapshot.

Khi dùng phép xử lý phân tán, một shuffle có thể tốn network và RAM đáng kể; thiết kế partition key ảnh hưởng cả **tính đúng** lẫn hiệu suất.

## 11. Kết hợp và phân chia khi có cửa sổ thời gian

### 11.1. Khóa phải bao gồm cửa sổ đúng nghĩa

Trong streaming, aggregate thường keyed theo:

```text
(windowStart, windowEnd, region, metricVersion)
```

Với tumbling window `[09:00,09:05)`, một event đúng `09:05:00` thuộc cửa sổ kế tiếp. Khi partition theo event time, mọi worker phải dùng **cùng cách căn epoch, time zone và ranh giới**.

Nếu một worker cộng theo UTC còn worker khác theo ngày `Asia/Ho_Chi_Minh`, không thể gộp báo cáo từng ngày chính xác chỉ vì SUM kết hợp.

### 11.2. Watermark không phải phép gộp số học

`SUM`/`COUNT` có thể có partial state kết hợp; nhưng watermark/trigger/allowed lateness quyết định **khi nào công bố hoặc đóng state**. Nhiều partition có thể tiến triển event time khác nhau; việc sử dụng watermark của một partition nhanh để chốt toàn cục có thể loại sự kiện hợp lệ của partition chậm.

Một hệ thống cần:

- Quy tắc watermark theo nguồn và hợp nhất partition.
- Chính sách late events, update/retraction và state TTL.
- Cơ chế idempotent khi một window được phát nhiều phiên bản.
- Đối soát theo `(window,region,resultVersion)`, không cộng tất cả bản output như các giao dịch mới.

**Associativity của accumulator không tự giải quyết sự kiện đến muộn và khôi phục state.**

### 11.3. Session windows và sự kiện sửa/xóa

Session windows có thể **gộp hai session đã mở** khi một event đến muộn nối chúng lại. Lúc đó không chỉ gộp `SUM` mà còn phải thay key, timer và xử lý những kết quả cũ đã công bố.

Nếu sự kiện bị hủy hoặc đổi cửa sổ, cần rút đóng góp. `SUM` có thể rút nếu biết số tiền cũ; `MIN`/`MAX` không dễ rút từ state chỉ giữ cực trị; `COUNT DISTINCT` cần có reference count hoặc ledger khi xóa một ID có nhiều lần xuất hiện.

## 12. Batch, micro-batch và xử lý phân tán

### 12.1. Batch: manifest và phép gộp partial

Một batch chuẩn có thể chốt:

```text
runId=R1
inputManifest=M1
partitions={P1,P2,P3}
referenceSnapshot=REF1
algorithmVersion=V1
```

Mỗi partition ghi partial keyed theo `(runId,partitionId,groupKey)`, sau đó coordinator chỉ chọn **một partial hợp lệ trên mỗi partition** trước khi merge. Nếu một partition retry hai lần mà ghi hai partial, không được cộng cả hai chỉ vì `SUM` là phép kết hợp.

Khi chạy lại cùng manifest và contract, kết quả theo nhóm phải tương đương; đổi thứ tự shard không được làm thay đổi kết quả chính xác với dữ liệu BigDecimal/đếm nguyên trong miền hợp lệ.

### 12.2. Micro-batch: state nối tiếp qua các đợt

Mỗi micro-batch là một đoạn hữu hạn, nhưng aggregate có thể được tích lũy xuyên nhiều đợt:

```text
Batch 1 → state S1
Batch 2 → merge(S1, partialBatch2)
Batch 3 → merge(..., partialBatch3)
```

Nếu một event ở batch 1 được replay trong batch 3, cần dedup/idempotency. Nếu batch 3 là bản chỉnh sửa của event cũ, cần update/retraction, không được xem là một đóng góp độc lập.

### 12.3. Hệ thống phân tán: tính kết hợp giảm shuffle nhưng không xóa hết shuffle

Một combiner có thể giảm dữ liệu chuyển qua mạng:

```text
Trước shuffle:
  (Bắc,1), (Bắc,1), (Bắc,1), (Nam,1)

Sau local combine:
  (Bắc,3), (Nam,1)
```

Nhưng khi cùng khóa ở nhiều worker, vẫn cần đưa partial của cùng khóa đến một chỗ hoặc một giao thức merge nhất quán. Một khóa rất nóng (*skew*) có thể gây nghẽn worker đích dù đã dùng combiner.

Dữ liệu join 1:N, top-K theo nhóm, median và distinct có thể cần nhiều state/network hơn SUM/COUNT. Hãy cân đối chi phí shuffle, bộ nhớ state, spill-to-disk, checkpoint và backpressure trước khi tăng số partition.

### 12.4. Mức song song và tốc độ

Không có công thức “tăng gấp đôi worker thì nhanh gấp đôi”. Có overhead:

- Chia task, lập lịch thread, xây partial map.
- Shuffle/network, merge và chờ shard chậm nhất.
- Serialization/state backend, GC và contention.
- Join fan-out, partition skew, disk spill.
- Backpressure từ sink, checkpoint quá lâu hoặc nguồn đọc chậm.

Với tập dữ liệu nhỏ, `parallelStream()` có thể **chậm hơn** tuần tự vì chi phí điều phối. Chọn song song dựa trên benchmark và đặc điểm dữ liệu, không chỉ dựa trên việc phép toán là kết hợp.

## 13. Giao thức an toàn cho partial result và replay

Giả sử worker A đã tính partial doanh thu `180000` và ghi vào storage, sau đó crash trước khi ghi tiến độ xử lý. Khi khởi động lại, nó có thể tính và gửi **cùng partial** lần nữa.

Nếu coordinator:

```text
SUM(all partial rows received)
```

thì cùng một partition có thể bị cộng hai lần. Một thiết kế an toàn có thể là:

```text
Partial identity:
  (runId, inputPartitionId, contractVersion, groupKey)

Partial payload:
  count, sumAmount, sourceRange, sourceChecksum, attemptEpoch

Coordinator:
  kiểm tra inputPartitionId đủ và duy nhất,
  chỉ chọn một attempt được commit,
  merge theo groupKey,
  đối soát toàn bộ phạm vi nguồn,
  publish generation atomically.
```

Với streaming, cần kiểm soát **state checkpoint + source offset + sink commit**. Nếu state đã cộng nhưng offset rollback, replay có thể làm đếm hai lần nếu không có cơ chế đảm bảo. Nếu offset commit nhưng state chưa có đóng góp, có thể bỏ sót bản ghi.

**Exactly-once** chỉ có ý nghĩa trong phạm vi nguồn, state và sink mà hệ thống thực sự bảo đảm; một external API không idempotent vẫn có thể bị gọi lặp.

## 14. Đối soát tính đúng và tính độc lập với cách chia

Một pipeline có thể vượt qua kiểm tra `SUM(total)` nhưng vẫn sai theo vùng hoặc cửa sổ. Cần ít nhất ba lớp kiểm chứng.

### 14.1. Đối soát về số dòng

```text
raw
 = invalid + valid

valid
 = duplicates + unique

unique
 = businessFiltered + businessEligible

businessEligible
 = unmatched + included

SUM(report.count)
 = included            (nếu 1 event → 1 group)
```

Các phương trình phải phù hợp **thứ tự phân loại**, join cardinality và định nghĩa nghiệp vụ. Nếu event được phép đóng góp hai sliding windows, `SUM(report.count)` có thể vượt `included` hợp lệ.

### 14.2. Đối soát về phép gộp

Với cùng đầu vào/contract, so:

1. Kết quả tuần tự trên toàn bộ dữ liệu đã chuẩn hóa.
2. Các partial sau khi chia nhiều cách, merge xuôi.
3. Cùng partial nhưng merge ngược.
4. Kết quả của collector trên `parallelStream()`.
5. Nếu có hệ thống phân tán, kết quả sau re-partition/rescale trong một bài test có snapshot chốt.

Các phép so nên thực hiện **theo từng groupKey**, không chỉ tổng toàn cục.

### 14.3. Các thuộc tính nên kiểm thử

- **Identity:** `merge(zero,a)=merge(a,zero)=a`.
- **Associativity:** `merge(merge(a,b),c)=merge(a,merge(b,c))` với các giá trị hợp lệ.
- **Commutativity** nếu thuật toán yêu cầu không phụ thuộc thứ tự: `merge(a,b)=merge(b,a)`.
- **Partition invariance:** cùng input, các cách chia hợp lệ cho cùng output.
- **Duplicate invariance:** gửi lại sự kiện giống hệt không làm đổi report sau dedup.
- **Conflict handling:** cùng ID nhưng payload khác không được chọn theo worker hoàn thành trước.
- **Join cardinality:** không nhân dòng ngoài ngữ nghĩa được định nghĩa.
- **Window boundary:** event ở cuối `[start,end)` thuộc window kế tiếp.
- **Update/retraction:** sửa amount/status làm rút đúng đóng góp cũ.
- **Replay/failure:** retry một shard hoặc một sink mutation không làm cộng lại.

Với kiểu `double`, hãy đặt **ngưỡng sai số** phù hợp thay vì luôn so `==` cho hai thứ tự gộp. Với tiền nguyên `BigDecimal` như demo, có thể so bằng giá trị thập phân chính xác và canonical scale.

## 15. Một số phản ví dụ cần thuộc

### 15.1. Trung bình của trung bình

```text
Shard A = [10,20,30], avgA=20
Shard B = [100],      avgB=100

(avgA+avgB)/2 = 60         ← Sai
SUM([10,20,30,100])/4 = 40 ← Đúng
```

Gộp `(sum,count)` mới chính xác: `(60,3)+(100,1)=(160,4)`.

### 15.2. Group theo partition trước rồi đổi khóa

```text
Shard A: tổng Bắc = 100
Shard B: tổng Bắc = 200
Shard C: tổng Nam = 300
```

Nếu chỉ giữ `sumAll=600` thì không còn đủ dữ liệu để báo cáo Bắc/Nam riêng. Lựa chọn **key state** quyết định khả năng phân chia và chuyển đổi kết quả sau này.

### 15.3. `MIN` không tự hỗ trợ xóa

```text
MIN([1,5,7]) = 1
Xóa 1 → MIN mới = 5

State chỉ chứa 1 không đủ dữ liệu để suy ra 5.
```

### 15.4. Kết quả theo thứ tự hoàn thành worker

```text
Worker A xử lý sự kiện 09:00 nhưng hoàn thành 09:12
Worker B xử lý sự kiện 09:05 nhưng hoàn thành 09:07
```

Nếu “first event” được định nghĩa là nhỏ nhất theo event time, kết quả phải lấy **09:00**, không phải worker hoàn thành lúc `09:07`. Cần comparator với tie-break ổn định.

### 15.5. Chia cùng nguồn nhưng đổi tham chiếu giữa chừng

```text
A join C01 → Bắc theo REF1
B join C01 → Nam theo REF2
```

Cộng partial đúng phép toán vẫn tạo báo cáo khó giải thích vì **cùng khách được gán hai vùng trong một run**. Phải version hóa snapshot tham chiếu hoặc dùng temporal/as-of join với hợp đồng cụ thể.

## 16. Checklist thiết kế một phép tính có thể chia và gộp

- **Định nghĩa metric:** đếm gì, loại record nào, đơn vị số tiền/cửa sổ/vùng nào?
- **Grain đầu vào:** một event, một đơn hiện hành hay một bút toán ledger?
- **Dedup:** khóa eventId/business version, phạm vi xuyên partition, conflict policy?
- **Lift:** mỗi record tạo state gì? Có dữ liệu nào cần lưu để sửa/xóa?
- **Combine:** phép gộp có kết hợp? Có identity? Có yêu cầu giao hoán?
- **Finish:** có bước chia/làm tròn/chuẩn hóa chỉ nên làm ở cuối?
- **Key:** groupKey giữ đủ thông tin cho báo cáo? Các worker có cùng zone/contract?
- **Join:** có thể gây nhân dòng? Snapshot tham chiếu thống nhất không?
- **Order:** phép tính có phụ thuộc thứ tự? Có sequence và tie-break nhất quán không?
- **Overflow/precision:** dùng `long`/`BigDecimal`/`double` với tiêu chí đúng nào?
- **Partial state:** kích thước/retention/serialization có chấp nhận được không?
- **Parallelism:** có shared mutable state, race condition hoặc collector không an toàn không?
- **Distributed:** dữ liệu cùng khóa đã được co-partition/shuffle đúng chưa?
- **Window:** dùng event time hay processing time, ranh giới và watermark ra sao?
- **Late update:** có thể retraction hoặc backfill khi cửa sổ đã đóng?
- **Failure:** shard retry, checkpoint/offset và sink idempotency có nhất quán không?
- **Validation:** đã so tuần tự, nhiều cách chia, đảo thứ tự merge và phân tán chưa?
- **Performance:** bottleneck là CPU, network, memory, state backend hay sink?

## 17. Bài tập và tình huống tự luyện

1. Chứng minh phép cộng hai tuple `(count,sum)` là kết hợp và có phần tử đơn vị `(0,0)`.
2. Cho `A=[10,20]`, `B=[100]`. Tính AVG sai nếu lấy trung bình các partial AVG, rồi tính đúng bằng `(sum,count)`.
3. Với weighted average, hãy xác định state trung gian và công thức merge; điều gì xảy ra nếu tổng trọng số bằng 0?
4. Giải thích vì sao phép nối chuỗi kết hợp nhưng không giao hoán. Khi nào có thể xử lý song song mà vẫn giữ đúng thứ tự?
5. Tại sao `(100-30)-20` khác `100-(30-20)`? Viết lại bài toán “doanh thu trừ hoàn tiền” thành tổng các đóng góp có dấu.
6. Thử đổi `BigDecimal` trong demo thành `double`; tạo ví dụ số lớn/bé và so kết quả theo nhiều thứ tự merge.
7. Xây một test có partition rỗng; xác minh `Totals.zero()` không làm thay đổi phép gộp.
8. Trong demo, vì sao `E02` ở A và B không được tính hai lần dù timestamp ở B dùng `+07:00`?
9. Tính doanh thu sai nếu distinct chỉ trong từng partition rồi merge `SUM`. Tìm nguyên nhân và đề xuất shuffle theo eventId.
10. Một đơn có hai item và ba promotion. Vì sao `SUM(order.amount)` sau join ra sáu lần số gốc? Đề xuất cách giữ đúng grain.
11. Với `COUNT DISTINCT` trên 3 shard, dữ liệu ID `[A,B]`, `[B,C]`, `[D]`. So kết quả SUM các count với hợp các set.
12. Với các phần `[1,5,7]` và `[2,9]`, hãy xác định `MIN` sau merge. Nếu xóa giá trị nhỏ nhất, state cần thêm gì?
13. Thiết kế Top-3 theo amount có tie-break theo eventId. Điều kiện nào giúp merge local top-3 thành global top-3 đúng?
14. `parallelStream().forEach(e -> sharedSum[0] += e.amount())` có rủi ro gì? Viết lại bằng collector/reduce.
15. Cửa sổ event time `[09:00,09:05)` và `[09:05,09:10)`: event đúng `09:05:00` thuộc khóa nào?
16. Một late event cập nhật cửa sổ đã ON_TIME. Tính kết hợp của SUM có tự bảo đảm sink xử lý correction đúng một lần không? Cần metadata nào?
17. Một snapshot đơn hàng `O101/v2` thay `O101/v1`. Nếu chỉ cộng cả hai trong partial, KPI current revenue sai thế nào và phải sửa ra sao?
18. Giả lập worker retry khiến partial của partition A ghi hai lần. Cần khóa/idempotency hoặc chọn attempt như thế nào để tránh nhân tổng?
19. Nếu stream có 5 partition nhưng một partition idle, việc phát watermark/chốt cửa sổ có thể bị ảnh hưởng ra sao?
20. Một batch đổi `ZoneId` từ UTC sang `Asia/Ho_Chi_Minh` và chỉ lưu state tổng ngày UTC. Vì sao không thể đổi tên khóa mà phân lại số tiền?
21. Dùng chương trình demo, thêm một `PAID` trị giá 10000 vào Nam/09:00; dự đoán `count, sum, average` của nhóm và tổng cuối.
22. Thiết kế bảng đối soát `raw,invalid,duplicate,unique,cancelled,paid,unmatched,included,groups,revenue` cho pipeline phân tán.
23. Viết property-based test để sinh `Totals` ngẫu nhiên (trong miền không overflow), kiểm tra associativity, identity và commutativity của `combine`.
24. Một phép trung bình có trọng số dùng `double` ở các partition, rồi làm tròn kết quả mỗi shard. Đề xuất cách giảm sai số và kiểm chứng theo tolerance.
25. Nếu hệ thống cần median chính xác trên một luồng vô hạn, vì sao partial `(sum,count)` không đủ và cần cân nhắc state/retention/sketch như thế nào?

**Ghi nhớ:** **Tính kết hợp** cho phép gộp các partial theo những cách đặt ngoặc khác nhau; **tính giao hoán** giúp không phụ thuộc thứ tự merge; **phần tử đơn vị** cho phép shard rỗng. Tuy nhiên, **khả năng phân chia của phép tính** còn cần **state trung gian đủ thông tin, phân vùng đúng khóa, dữ liệu không bị đếm trùng/thiếu và hợp đồng xử lý giống nhau**. Trong **DATA_PROCESSING**, từ Java Collections/Stream API đến batch, streaming và phân tán, hãy phân biệt `lift/combine/finish`, giữ `(sum,count)` thay vì average làm tròn, tránh side effects và race condition, đồng thời kiểm chứng qua nhiều cách chia dữ liệu, replay, cửa sổ, checkpoint và đầu ra để phép tính song song vừa hiệu quả vừa đúng nghĩa nghiệp vụ.
