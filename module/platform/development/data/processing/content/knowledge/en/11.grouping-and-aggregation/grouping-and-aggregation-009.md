# Vai trò của tính kết hợp và phần tử đơn vị

> **Chương:** Nhóm và tổng hợp  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Hiểu tính kết hợp (*associativity*) và phần tử đơn vị (*identity element*), vận dụng chúng để thiết kế phép gộp đúng khi thay đổi thứ tự chia lô, gom nhóm, chạy Java Stream API song song hoặc xử lý phân tán; nhận diện những tổng hợp không thể gộp trực tiếp, cùng cách kiểm chứng, phục hồi và sửa kết quả trong batch/streaming.

Một bảng thanh toán có thể được tổng hợp trên một máy, chia làm 10 lô, hoặc giao cho hàng trăm worker. Ta mong đợi **tổng tiền theo sản phẩm** giữ nguyên khi chia công việc thành nhiều phần. Điều này không tự xuất phát từ cú pháp GROUP BY hay reduce: nó dựa vào **tính chất toán học của phép gộp** và hợp đồng về dữ liệu đầu vào.

Ví dụ, tổng các số 10, 20 và 100 là 130 theo mọi cách đặt ngoặc:

\[
(10+20)+100 = 10+(20+100) = 130.
\]

Nhưng nếu tính trung bình của hai nhóm rồi lấy trung bình của các trung bình, kết quả có thể sai:

- Nhóm A có 10 và 20, trung bình 15.
- Nhóm B có 100, trung bình 100.
- Trung bình của hai kết quả nhóm là (15 + 100) / 2 = **57,5**.
- Trung bình đúng của ba quan sát là (10 + 20 + 100) / 3 = **43,333…**.

Đây là lý do người thiết kế DATA_PROCESSING phải chọn **trạng thái trung gian có thể gộp**, thay vì chỉ nghĩ về công thức đầu ra. Java Collections và Stream API hỗ trợ map, filter, groupingBy, reducing và collect; một phép gộp đúng giúp những công cụ ấy hoạt động nhất quán khi thay đổi cấu hình chia nhóm, xử lý song song hoặc khôi phục trạng thái.

## 1. Định nghĩa: phép gộp, tính kết hợp và phần tử đơn vị

Giả sử các giá trị thuộc một tập \(S\), và phép gộp nhị phân là:

\[
\oplus: S\times S \rightarrow S.
\]

**Tính đóng (closure):** Hai giá trị hợp lệ của \(S\) được gộp thành một giá trị cũng thuộc \(S\). Ví dụ hai trạng thái thống kê (count, sum) gộp với nhau tạo trạng thái (count, sum) khác.

**Tính kết hợp (associativity):**

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c),\quad\forall a,b,c\in S.
\]

Ta có thể đổi cách đặt ngoặc mà không làm thay đổi kết quả. Đây là nền tảng của phép gộp nhiều tầng và phép gộp kết quả từng partition.

**Phần tử đơn vị (identity element)** là giá trị \(e \in S\) sao cho:

\[
e\oplus a=a \quad\text{và}\quad a\oplus e=a,\quad\forall a\in S.
\]

Phần tử đơn vị là kết quả tự nhiên của **một tập đầu vào rỗng** trong nhiều phép tổng hợp, và là giá trị khởi tạo đúng của phép reduce.

Nếu một phép gộp vừa đóng, vừa kết hợp và có phần tử đơn vị hai phía, cấu trúc \((S,\oplus,e)\) gọi là **monoid**. Tên gọi không quan trọng bằng việc biết cách kiểm tra các tính chất này trên mô hình dữ liệu thực tế.

### Đừng nhầm tính kết hợp với tính giao hoán

**Tính giao hoán (commutativity)** là:

\[
a\oplus b=b\oplus a.
\]

Nó khác với tính kết hợp:

- Phép cộng số nguyên trong miền không tràn: vừa kết hợp, vừa giao hoán; đơn vị là 0.
- Phép nối chuỗi: kết hợp và có đơn vị là chuỗi rỗng, **không giao hoán**. Nối “A” rồi “B” khác nối “B” rồi “A”.
- Phép trừ: không kết hợp; (10 − 3) − 2 = 5 nhưng 10 − (3 − 2) = 9.
- Phép chia: không kết hợp trên miền giá trị phù hợp; cũng có vấn đề chia cho 0.

**Tính kết hợp cho phép thay đổi cách nhóm các toán hạng mà vẫn giữ thứ tự. Tính giao hoán mới cho phép đổi vị trí các toán hạng.** Trong một pipeline phân tán, hai điều này cần được xét riêng vì việc chia partition hoặc shuffle có thể thay đổi thứ tự mà người dùng quan sát được.

## 2. Bảng tra các phép gộp phổ biến

| Phép gộp | Phần tử đơn vị | Kết hợp? | Giao hoán? | Lưu ý trong pipeline |
| --- | --- | --- | --- | --- |
| Cộng số nguyên toán học | 0 | Có | Có | Java long/int có thể tràn số; cần kiểm soát miền |
| Nhân số | 1 | Có trên số học chính xác | Có | Tràn số, độ chính xác, zero |
| Cộng BigDecimal không MathContext | BigDecimal.ZERO về mặt giá trị | Có về mặt giá trị thập phân | Có | Scale/biểu diễn có thể cần chuẩn hóa khi kiểm thử |
| Cộng double | 0 về mặt lý tưởng | **Không chính xác tuyệt đối** | Không nên dựa vào tính giao hoán bit-level trong mọi ngữ cảnh | Làm tròn phụ thuộc thứ tự; NaN và ±0 cần xét |
| Lấy min hoặc max | Cần phần tử đơn vị phù hợp miền, hoặc Optional.empty | Có với miền và định nghĩa hợp lệ | Có | Không tự chọn 0 làm đơn vị của min/max |
| Nối chuỗi hoặc danh sách | Chuỗi/list rỗng | Có về nội dung và thứ tự nối | Không | Phải giữ encounter order khi có ý nghĩa |
| Hợp của hai tập hợp | Tập rỗng | Có | Có | Tập exact distinct có thể tốn nhiều bộ nhớ |
| Giao của hai tập hợp | Tập toàn cục xét đến | Có | Có | Đơn vị phụ thuộc universe; dễ chọn sai |
| OR logic | false | Có | Có | Hợp nhất cờ “có lỗi” |
| AND logic | true | Có | Có | Hợp nhất cờ “tất cả đều hợp lệ” |
| Gộp (sum, count) | (0, 0) | Có nếu số học hợp lệ | Có | Tính average ở cuối, không gộp average trực tiếp |
| Gộp Map cùng khóa bằng phép gộp kết hợp | Map rỗng | Có nếu phép gộp giá trị kết hợp | Tùy phép gộp giá trị | Cần thống nhất cách xử lý thiếu khóa |
| Chọn “bản ghi đầu tiên” | Cần biểu diễn rỗng tùy mô hình | Có nếu là phép chọn bên trái có phần tử rỗng | Không | Thứ tự phân tán có thể không xác định |
| Lấy trung bình của hai trung bình | Không có đơn vị phù hợp cho average có trọng số bất kỳ | Không cho thống kê tổng quát | Không đủ | Mang theo sum và count |
| p95 của hai giá trị p95 | Không thể gộp như vậy | Không cho metric p95 gốc | Không | Dùng phân phối, histogram hoặc sketch có phép merge |

**Một điểm tinh tế:** Phần tử đơn vị phải thuộc **cùng kiểu trạng thái** với giá trị mà bộ gộp xử lý. Nếu trạng thái là một cặp (sum, count), giá trị 0 đơn lẻ không phải phần tử đơn vị đúng kiểu; phải dùng (0, 0).

## 3. Ví dụ nghiệp vụ: nhóm thanh toán theo sản phẩm

Giả sử pipeline nhận tám dòng đã có eventId, productId, amount và status. Hai yêu cầu đầu ra là:

1. Tổng tiền PAID theo từng sản phẩm.
2. Số khoản PAID và trung bình số tiền của khoản PAID theo từng sản phẩm.

| Dòng | eventId | productId | amount (USD) | status | Kết quả |
| ---: | --- | --- | ---: | --- | --- |
| 1 | E01 | SP-A | 120.00 | PAID | Nhận |
| 2 | E02 | SP-B | 40.00 | PAID | Nhận |
| 3 | E03 | SP-A | 30.00 | PAID | Nhận |
| 4 | E04 | SP-A | 999.00 | PENDING | Lọc đúng nghiệp vụ |
| 5 | E05 | SP-B | 60.00 | PAID | Nhận |
| 6 | E06 | SP-A | 50.00 | PAID | Nhận |
| 7 | E07 | SP-C | 20.00 | PAID | Nhận |
| 8 | E02 | SP-B | 40.00 | PAID | Replay của dòng 2 |

Theo hợp đồng ví dụ, eventId xác định một sự kiện logic trên toàn bộ đầu vào. Bản lặp y hệt được loại trước khi tính toán. Cùng eventId nhưng payload khác nhau là xung đột, không được âm thầm giữ một bản.

Từ 8 dòng đầu vào ta nhận:

- **7 event logic duy nhất**.
- **1 replay**.
- **1 event PENDING** không thuộc metric.
- **6 khoản PAID hợp lệ duy nhất**.

Kết quả mong đợi:

| Sản phẩm | Count PAID | Sum (USD) | Average (USD) khi làm tròn 2 chữ số |
| --- | ---: | ---: | ---: |
| SP-A | 3 | 200.00 | 66.67 |
| SP-B | 2 | 100.00 | 50.00 |
| SP-C | 1 | 20.00 | 20.00 |
| **Tổng** | **6** | **320.00** | 53.33 (trên toàn bộ 6 khoản) |

**Không lấy trung bình** của 66.67, 50.00 và 20.00 để suy ra trung bình chung. Số phần tử của mỗi nhóm khác nhau. Cần lấy tổng chung 320.00 chia cho count chung 6, sau đó mới làm tròn.

## 4. Vì sao tính kết hợp giúp chia lô và chia máy?

Gọi một phép gộp các dòng đã được chuẩn hóa là \(\oplus\). Nếu phép gộp có tính kết hợp, ta có thể:

1. Gộp tất cả bản ghi trên một worker.
2. Chia thành các batch nhỏ, gộp từng batch rồi gộp các kết quả batch.
3. Chia dữ liệu theo partition, tổng hợp cục bộ trước rồi shuffle những kết quả nhỏ.
4. Gộp kết quả theo một cây nhiều cấp để giảm lưu lượng mạng.

~~~mermaid
flowchart TB
    A["6 khoản PAID hợp lệ duy nhất"] --> B["Partition 1"]
    A --> C["Partition 2"]
    B --> D["Partial stats: sum + count theo product"]
    C --> E["Partial stats: sum + count theo product"]
    D --> F["Merge theo product"]
    E --> F
    F --> G["Final: sum, count, average"]
~~~

Ví dụ chia các khoản theo thứ tự đã xử lý:

| Partition | Các khoản | State theo sản phẩm |
| --- | --- | --- |
| 1 | SP-A 120; SP-B 40; SP-A 30 | SP-A = (sum 150, count 2); SP-B = (40, 1) |
| 2 | SP-B 60; SP-A 50; SP-C 20 | SP-A = (50, 1); SP-B = (60, 1); SP-C = (20, 1) |

Sau merge:

\[
(150,2)\oplus(50,1)=(200,3)\quad\text{cho SP-A}.
\]

\[
(40,1)\oplus(60,1)=(100,2)\quad\text{cho SP-B}.
\]

SP-C chỉ có ở một partition: (0,0) là phần tử đơn vị để gộp với (20,1). Do đó một partition **không có dữ liệu cho khóa** vẫn có thể tham gia phép gộp nếu thiếu khóa được hiểu là trạng thái đơn vị, không phải số đo zero tùy ý.

Việc chia lại 2, 4 hay 20 partition không được đổi kết quả **khi phép gộp đúng, dữ liệu đầu vào logic giống nhau và các ràng buộc số học được bảo đảm**.

### Map-reduce theo khóa

Với dữ liệu đã lọc và dedup, có thể hình dung:

~~~text
map:
  PaymentEvent -> (productId, Stats(amount, 1))

combine locally:
  (productId, Stats) + (productId, Stats)
      -> (productId, Stats(sum1+sum2, count1+count2))

reduce globally:
  combine partial Stats for the same productId

finalize:
  average = sum / count, if count > 0
~~~

Phần map chuyển **một dòng nguồn** thành trạng thái thống kê cục bộ, sau đó phép combine chạy lặp nhiều lần. **Finalize** chỉ chạy khi cần xuất metric cho người dùng. Tách ba bước giúp tránh tính toán một tỷ lệ hoặc làm tròn quá sớm.

## 5. Tạo một trạng thái thống kê có thể gộp

Để tính average, thay vì giữ một số average, hãy giữ cặp:

\[
S=(\mathrm{sum},\mathrm{count}).
\]

Phép gộp:

\[
(s_1,n_1)\oplus(s_2,n_2)
=(s_1+s_2,n_1+n_2).
\]

Phần tử đơn vị:

\[
e=(0,0).
\]

Hàm finalize:

\[
\mathrm{average}(S)=
\begin{cases}
s/n & \text{khi }n>0,\\
\text{không xác định} & \text{khi }n=0.
\end{cases}
\]

Định nghĩa này cho phép mọi partition giữ riêng state (sum, count), gộp theo bất kỳ cây kết hợp hợp lệ nào rồi mới chia. **Average của một nhóm rỗng không phải 0** trừ khi nghiệp vụ thật sự định nghĩa một phép biến đổi riêng; thường nên trả Optional.empty hoặc null có ngữ nghĩa rõ.

Bảng ví dụ:

| Partial state | sum | count | Average nếu xuất sớm |
| --- | ---: | ---: | ---: |
| A | 10 | 1 | 10 |
| B | 20 | 1 | 20 |
| C | 100 | 1 | 100 |
| Merge A+B | 30 | 2 | 15 |
| Merge (A+B)+C | 130 | 3 | 43,333… |

Nếu lấy trung bình (15 + 100) / 2 = 57,5 ở bước cuối thì sai, vì **15 đại diện cho hai quan sát** còn 100 đại diện cho một quan sát. Cặp (sum, count) lưu được thông tin trọng số cần thiết để gộp.

### Khi cần nhiều thống kê một lúc

Có thể mở rộng state thành:

~~~text
Stats:
    sum
    count
    min
    max
    failedCount
~~~

Mỗi thành phần có phép gộp và đơn vị riêng. Nhưng **không** gán min = 0 và max = 0 khi tập đầu vào có thể âm/dương; tốt hơn dùng Optional để biểu diễn chưa có quan sát. Cần phân biệt **zero value** (một quan sát thật bằng 0) và **empty state** (không có quan sát nào).

## 6. Java 17: gộp đúng bằng trạng thái bất biến

Ví dụ sau chạy với Java 17 trở lên. Nó:

- Xác minh đầu vào hợp lệ (eventId, sản phẩm, trạng thái, số tiền).
- Loại bản replay theo eventId, kiểm tra xung đột cùng ID.
- Lọc PAID trước khi tổng hợp.
- Dùng Collectors.groupingBy và Collectors.reducing để dựng Stats bất biến.
- So kết quả tuần tự và parallelStream.
- Tính average bằng phép chia ở bước xuất kết quả, với quy tắc làm tròn rõ ràng.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class AssociativeAggregationDemo {
    enum Status { PAID, PENDING }

    record Payment(
        String eventId,
        String productId,
        BigDecimal amount,
        Status status
    ) {
        Payment {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(productId);
            Objects.requireNonNull(amount);
            Objects.requireNonNull(status);
            if (eventId.isBlank() || productId.isBlank()
                    || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid payment");
            }
        }
    }

    record Stats(long count, BigDecimal sum) {
        Stats {
            Objects.requireNonNull(sum);
            if (count < 0) {
                throw new IllegalArgumentException("Negative count");
            }
        }

        static Stats zero() {
            return new Stats(0L, BigDecimal.ZERO);
        }

        static Stats one(BigDecimal amount) {
            Objects.requireNonNull(amount);
            return new Stats(1L, amount);
        }

        Stats merge(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }

        Optional<BigDecimal> average() {
            if (count == 0) {
                return Optional.empty();
            }
            return Optional.of(
                sum.divide(
                    BigDecimal.valueOf(count),
                    2,
                    RoundingMode.HALF_UP
                )
            );
        }
    }

    static Payment payment(
            String eventId, String productId,
            String amount, Status status) {
        return new Payment(
            eventId, productId, new BigDecimal(amount), status
        );
    }

    static Map<String, Stats> aggregate(
            List<Payment> accepted, boolean parallel) {
        var stream = parallel
            ? accepted.parallelStream()
            : accepted.stream();

        return stream.collect(Collectors.groupingBy(
            Payment::productId,
            TreeMap::new,
            Collectors.reducing(
                Stats.zero(),
                p -> Stats.one(p.amount()),
                Stats::merge
            )
        ));
    }

    public static void main(String[] args) {
        List<Payment> raw = List.of(
            payment("E01", "SP-A", "120.00", Status.PAID),
            payment("E02", "SP-B", "40.00", Status.PAID),
            payment("E03", "SP-A", "30.00", Status.PAID),
            payment("E04", "SP-A", "999.00", Status.PENDING),
            payment("E05", "SP-B", "60.00", Status.PAID),
            payment("E06", "SP-A", "50.00", Status.PAID),
            payment("E07", "SP-C", "20.00", Status.PAID),
            payment("E02", "SP-B", "40.00", Status.PAID)
        );

        // Dedup: cùng eventId và payload y hệt => replay;
        // cùng eventId và payload khác => conflict.
        Map<String, Payment> distinctEvents = raw.stream()
            .collect(Collectors.toMap(
                Payment::eventId,
                Function.identity(),
                (first, replay) -> {
                    if (!first.equals(replay)) {
                        throw new IllegalStateException(
                            "Conflicting eventId: " + first.eventId()
                        );
                    }
                    return first;
                },
                LinkedHashMap::new
            ));

        List<Payment> paid = distinctEvents.values().stream()
            .filter(p -> p.status() == Status.PAID)
            .toList();

        Map<String, Stats> sequential = aggregate(paid, false);
        Map<String, Stats> parallel = aggregate(paid, true);

        // Các phép gộp dùng số học chính xác trong miền dữ liệu.
        if (!sequential.equals(parallel)) {
            throw new IllegalStateException(
                "Parallel aggregation mismatch"
            );
        }

        System.out.println("raw=" + raw.size());
        System.out.println("uniqueEvents=" + distinctEvents.size());
        System.out.println("paid=" + paid.size());

        sequential.forEach((product, stats) ->
            System.out.println(
                product + ": count=" + stats.count()
                    + ", sum=" + stats.sum()
                    + ", average=" + stats.average().orElseThrow()
            )
        );

        Stats grand = sequential.values().stream()
            .reduce(Stats.zero(), Stats::merge);

        System.out.println(
            "grand: count=" + grand.count()
                + ", sum=" + grand.sum()
                + ", average=" + grand.average().orElseThrow()
        );

        // Một input rỗng vẫn có kết quả tổng hợp tổng quát xác định.
        Stats empty = List.<Stats>of().stream()
            .reduce(Stats.zero(), Stats::merge);
        System.out.println("empty=" + empty
            + ", averagePresent=" + empty.average().isPresent());
    }
}
~~~

Đầu ra chính được kỳ vọng:

~~~text
raw=8
uniqueEvents=7
paid=6
SP-A: count=3, sum=200.00, average=66.67
SP-B: count=2, sum=100.00, average=50.00
SP-C: count=1, sum=20.00, average=20.00
grand: count=6, sum=320.00, average=53.33
empty=Stats[count=0, sum=0], averagePresent=false
~~~

### Những điểm cần học từ chương trình

1. **Stats.zero() là phần tử đơn vị:** merge(Stats.zero(), s) và merge(s, Stats.zero()) tạo cùng giá trị state với s.
2. **Stats.merge kết hợp:** Với sum dạng BigDecimal không dùng MathContext làm tròn ở mỗi bước và count không tràn long, mọi cách gộp ba Stats cho giá trị tương đương.
3. **Không chia trong merge:** Phép chia để ra average chỉ xảy ra sau khi toàn bộ state đã được hợp nhất.
4. **Dùng record bất biến:** Không đột biến đối tượng chung giữa các nhánh parallelStream, tránh lỗi chia sẻ state.
5. **Math.addExact:** Nếu số đếm vượt miền long thì ném lỗi thay vì âm thầm tràn; muốn xử lý lượng cực lớn cần thay kiểu hoặc xác định ranh giới đếm.
6. **Phân biệt dedup với group:** E02 gửi lại không tạo hai khoản PAID; group theo productId không thay thế việc loại bản phát lại theo eventId.
7. **TreeMap:** Đầu ra có thứ tự sản phẩm ổn định, nhưng điều này không thay thế tính chất phép gộp hay nghĩa thứ tự trong luồng nghiệp vụ.
8. **Không suy ra parallel nhanh hơn:** Việc chia task, tạo partial maps và merge có overhead; đo trên kích thước dữ liệu và cấu hình thực tế.

**Lưu ý về biểu diễn BigDecimal:** Phép cộng chính xác về giá trị thập phân có thể có biểu diễn scale khác nhau khi hai nguồn dùng scale khác nhau. Ví dụ này dùng các amount có hai chữ số thập phân để đầu ra ổn định. Với hợp đồng nhạy với biểu diễn decimal, cần chuẩn hóa scale ở đầu vào và so sánh giá trị/biểu diễn theo quy tắc đã công bố.

## 7. Vai trò của identity trong ba dạng reduce

### 7.1. Reduce một tham số: không có identity truyền vào

Một Stream có thể giảm bằng hàm nhị phân và trả Optional:

~~~java
Optional<BigDecimal> maybeSum =
    amounts.stream().reduce(BigDecimal::add);
~~~

Nếu nguồn rỗng, kết quả là **Optional.empty**. Đây là lựa chọn hữu ích khi không muốn âm thầm coi “không có số đo” là “tổng có giá trị đo 0”.

### 7.2. Reduce có identity: luôn có kết quả

~~~java
BigDecimal sum = amounts.stream().reduce(
    BigDecimal.ZERO,
    BigDecimal::add
);
~~~

Với nguồn rỗng, kết quả là 0. Quy tắc này hợp lý cho **tổng của tập rỗng** theo toán học. Nhưng nếu metric là “nhiệt độ thấp nhất” mà ứng dụng dùng 0 làm identity, kết quả rỗng có thể sai hoặc gây hiểu nhầm.

**Phần tử đơn vị không đơn giản là một giá trị mặc định thuận tiện.** Nó phải thỏa cả hai phương trình identity đối với mọi phần tử hợp lệ.

### 7.3. Reduce ba tham số: accumulator và combiner phải tương thích

Java Stream còn có dạng rút gọn với identity kiểu U, accumulator đưa phần tử T vào trạng thái U và combiner gộp hai trạng thái U.

Ví dụ tổng tiền PAID bằng state (sum, count):

~~~java
Stats all = paid.parallelStream().reduce(
    Stats.zero(),
    (stats, payment) -> stats.merge(Stats.one(payment.amount())),
    Stats::merge
);
~~~

Ở đây:

- **identity** là Stats.zero.
- **accumulator** ánh xạ một payment thành Stats.one rồi merge.
- **combiner** gộp hai Stats, phải kết hợp và tương thích với cách accumulator xây state.

Nếu dùng identity không đúng hoặc accumulator/combiner không đồng nhất ngữ nghĩa, kết quả có thể khác khi chuyển từ stream tuần tự sang song song. Một yêu cầu quan trọng là combiner phải kết hợp hợp lệ những trạng thái do accumulator tạo ra; không thể tạo partial state theo một kiểu và gộp theo một kiểu khác.

### Sai lầm: lấy một seed khác đơn vị rồi lặp trên nhiều partition

Giả sử muốn tổng mà vô tình dùng 10 làm identity:

~~~java
int wrong = values.parallelStream().reduce(
    10,
    Integer::sum
);
~~~

Identity 10 **không trung tính** với phép cộng. Khi parallelStream tạo nhiều partial reductions, seed 10 có thể được cộng **nhiều lần**, tạo kết quả khác và sai. Ngay cả tuần tự, kết quả cũng sai vì cộng thêm 10. Đúng phải dùng 0:

~~~java
int correct = values.parallelStream().reduce(
    0,
    Integer::sum
);
~~~

Phần tử đơn vị cần thỏa mãn tính chất toán học, không phải giá trị bù để “khởi tạo doanh số kỳ trước”. Nếu cần gộp doanh số cũ, hãy đưa doanh số ấy thành **một state độc lập** được merge chính xác một lần theo hợp đồng.

## 8. Khi nào dùng reduce, khi nào dùng collect?

**reduce** phù hợp với phép gộp tạo trạng thái **bất biến** hoặc toán hạng được phép kết hợp an toàn. **collect** phù hợp với kết quả cần **tích lũy mutable state** như ArrayList, Map hoặc một bộ đếm nhiều trường có thể thay đổi được.

Không nên dùng reduce với một ArrayList chung rồi liên tục gọi add lên chính đối tượng identity, đặc biệt trong parallelStream:

~~~java
// KHÔNG NÊN: mutate một List được dùng làm identity,
// vi phạm mong đợi của phép giảm song song.
List<String> unsafe = values.parallelStream().reduce(
    new ArrayList<>(),
    (list, x) -> {
        list.add(x);
        return list;
    },
    (left, right) -> {
        left.addAll(right);
        return left;
    }
);
~~~

Đoạn trên mang tính **phản ví dụ**, không được đưa vào production. Mutable identity có thể bị chia sẻ giữa các nhiệm vụ, và combiner có thể ghép chính cùng một đối tượng; hành vi song song không an toàn.

Với danh sách, dùng Collector phù hợp:

~~~java
List<String> safe = values.parallelStream()
    .collect(Collectors.toList());
~~~

Hoặc nếu cần List không thể sửa qua API List:

~~~java
List<String> snapshot = values.stream().toList();
~~~

Với state thống kê mutable hiệu suất cao, dùng **Collector.of** để tạo một accumulator riêng cho mỗi nhánh, có phương thức gộp đúng và bước kết thúc tạo giá trị bất biến:

~~~java
static final class MutableStats {
    long count;
    BigDecimal sum = BigDecimal.ZERO;

    void add(Payment p) {
        count = Math.addExact(count, 1L);
        sum = sum.add(p.amount());
    }

    MutableStats merge(MutableStats other) {
        count = Math.addExact(count, other.count);
        sum = sum.add(other.sum);
        return this;
    }

    Stats finish() {
        return new Stats(count, sum);
    }
}

// Đặt trong cùng class với Payment và Stats ở ví dụ trước.
Stats result = paid.parallelStream().collect(
    Collector.of(
        MutableStats::new,
        MutableStats::add,
        MutableStats::merge,
        MutableStats::finish
    )
);
~~~

Để đoạn này biên dịch khi tích hợp vào ví dụ, thêm import java.util.stream.Collector;. Collector cấp một container riêng từ supplier cho mỗi phần tích lũy; không dùng một instance MutableStats toàn cục được chia sẻ. Combiner trên container mutable cần có hành vi rõ ràng khi merge, không làm mất bản ghi.

**Nếu sửa code thành collector song song**, không được tự thêm đặc tính CONCURRENT hoặc UNORDERED khi accumulator/semantics không thực sự đáp ứng. Một collector có kết quả đúng không có nghĩa cấu trúc bên trong an toàn cho nhiều thread cùng mutate một container.

## 9. Tính kết hợp không đảm bảo mọi phép toán đều phù hợp phân tán

### 9.1. Phép nối chuỗi: kết hợp nhưng không giao hoán

Nối “A”, “B”, “C” theo thứ tự:

~~~text
("A" + "B") + "C" = "ABC"
"A" + ("B" + "C") = "ABC"
"B" + "A" + "C" = "BAC"
~~~

Đổi cách đặt ngoặc được, nhưng đổi thứ tự không được. Nếu nghiệp vụ cần danh sách bước xử lý theo thứ tự thời gian, phải giữ khóa sắp xếp ổn định (sequence/eventTime kèm tie-breaker) thay vì tùy ý merge các list theo thứ tự worker trả về.

### 9.2. Phép trừ và phép chia: không kết hợp

~~~text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
~~~

Một reduction dùng toán tử trừ có thể cho kết quả thay đổi khi engine gộp các partition khác nhau. Nếu nghiệp vụ thực sự cần “số đầu − tổng các số sau”, hãy mô tả rõ trạng thái và thao tác thay vì coi subtraction là phép reduce có thể kết hợp tự do.

Ví dụ tính **lợi nhuận = doanh thu − chi phí** có thể được triển khai bằng trạng thái (revenueSum, costSum), gộp mỗi thành phần bằng phép cộng, rồi trừ ở bước finalize. Không cần gộp liên tiếp từng khoản bằng toán tử trừ không kết hợp.

### 9.3. Trung bình, tỷ lệ và phần trăm

Trung bình, tỷ lệ thành công và giá đơn vị trung bình là **metric dẫn xuất** từ tổng/đếm phù hợp. Ví dụ tỷ lệ thành công:

\[
\mathrm{successRate}=
\frac{\mathrm{successCount}}{\mathrm{totalCount}}.
\]

Gộp các tỷ lệ 80% từ 10 yêu cầu và 95% từ 1.000 yêu cầu bằng trung bình số học đơn giản sẽ sai. Gộp bộ đếm success và total, sau đó chia mới đúng.

### 9.4. Số phần tử distinct

Nếu hai partition chứa cùng customerId, **cộng số distinct của từng partition** sẽ đếm trùng khách. Có thể giữ tập các ID và gộp bằng phép hợp tập:

\[
A\cup B\cup C.
\]

Hợp tập có tính kết hợp và phần tử đơn vị là tập rỗng. Tuy nhiên, giữ HashSet exact cho dữ liệu cardinality rất lớn có thể tốn RAM/state. Sketch mergeable như HyperLogLog có thể cung cấp **ước lượng distinct**; các sketch phải tương thích cấu hình/thuật toán băm và kết quả mang sai số thống kê, không dùng như bộ lọc authoritative loại từng giao dịch.

### 9.5. p95, median, top-k

- **Median hoặc p95:** Median của hai median không phải median của toàn bộ đầu vào. Có thể giữ dữ liệu exact hoặc dùng histogram/sketch có cơ chế merge phù hợp; cần công bố sai số.
- **Top-k:** Một thuật toán gộp cần định nghĩa trọng số, cách xử lý hòa điểm và tập ứng viên. Chỉ lấy top-k của từng partition rồi ghép theo thứ tự đến có thể không phù hợp với mọi mục tiêu/cấu hình; xác minh thuật toán trước khi coi phép merge là kết hợp.
- **First/last:** Thường yêu cầu thứ tự event time/sequence hoặc một total order đáng tin. “Đến trước trong worker” không đủ để định nghĩa kết quả ổn định ở môi trường phân tán.

**Nguyên tắc:** Nếu chỉ có metric kết quả mà không có **state đủ thông tin để merge**, không được cho rằng metric ấy gộp trực tiếp sẽ đúng.

## 10. Số học máy tính có thể phá kỳ vọng kết hợp

### 10.1. double không kết hợp bit-for-bit

Trong số học thực, phép cộng có tính kết hợp. Với IEEE 754 floating point, làm tròn sau từng phép cộng có thể khiến kết quả khác theo thứ tự.

Ví dụ minh họa bằng double:

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;   // 1.0
double right = a + (b + c);  // 0.0
~~~

Trong nhánh bên phải, b + c có thể bị làm tròn về -1e16 vì số 1 quá nhỏ so với độ lớn của b ở độ phân giải double. Do đó các engine dùng reduce song song có thể tạo khác biệt ở chữ số cuối khi thay đổi thứ tự hoặc cây gộp.

Một số lựa chọn:

- Với tiền, dùng BigDecimal hoặc **số nguyên biểu diễn đơn vị nhỏ nhất** theo hợp đồng (và kiểm soát overflow).
- Với phép đo thực sử dụng double, đặt dung sai và phương pháp cộng bù như Kahan/Neumaier khi phù hợp; **không mặc định** mọi phép cộng bù có phép merge song song giống cộng thường.
- Kiểm thử các giá trị biên, sự chênh lệch về độ lớn, NaN, infinity, +0 và -0 nếu miền đầu vào cho phép.
- Không so mọi kết quả floating point bằng equals bit-for-bit khi đặc tả nghiệp vụ chỉ yêu cầu sai số trong ngưỡng; nhưng cũng không dùng tolerance để che sai thuật toán.

### 10.2. Tràn số nguyên

Trong Java, cộng long có thể tràn nếu không kiểm tra. Phép cộng modulo do overflow có thể có một số tính chất đại số ở mức biểu diễn, nhưng **không còn là tổng nguyên đúng về nghiệp vụ**.

Sử dụng Math.addExact khi sai số do tràn không thể chấp nhận, hoặc dùng BigInteger cho count nếu khối lượng thật sự vượt miền long. Tính kết hợp chỉ hữu ích khi tập giá trị hợp lệ và chính sách số học thống nhất.

### 10.3. BigDecimal và làm tròn

BigDecimal.add không dùng MathContext thực hiện phép cộng thập phân chính xác về mặt giá trị trong khả năng tài nguyên. Nhưng các phép chia, nhân có MathContext và setScale sau **mỗi bước** có thể làm thay đổi kết quả theo cách phân nhóm.

Ví dụ:

- Một partition làm tròn sum của nó đến đồng nguyên trước khi merge.
- Partition khác giữ cent rồi mới làm tròn tổng.
- Kết quả sau khi gộp có thể khác.

Hãy giữ precision/scale nội bộ đã công bố và làm tròn tại ranh giới được hợp đồng hóa. Nếu nguồn tiền có nhiều currency, không cộng trực tiếp dù BigDecimal chính xác: **đơn vị nghiệp vụ vẫn sai**.

## 11. Phần tử đơn vị và dữ liệu rỗng trong GROUP BY

Một nhóm không có bản ghi khác với một nhóm có bản ghi giá trị 0.

| Metric | Tập rỗng | Gợi ý biểu diễn |
| --- | --- | --- |
| Tổng số lượng | 0 theo định nghĩa tổng rỗng | 0, có thể kèm count=0 |
| Count | 0 | 0 |
| Average | Không xác định | Optional.empty/null có hợp đồng |
| Min | Không xác định nếu không có giá trị | Optional.empty |
| Max | Không xác định nếu không có giá trị | Optional.empty |
| Distinct set | Tập rỗng | Set.empty |
| Có lỗi nào không? (OR) | false | false |
| Tất cả hợp lệ? (AND) | true về phép gộp logic rỗng | true, nhưng cân nhắc ý nghĩa báo cáo |

Một chi tiết SQL quan trọng:

~~~sql
SELECT
    product_id,
    COUNT(*) AS row_count,
    COUNT(amount) AS amount_count,
    SUM(amount) AS amount_sum,
    AVG(amount) AS amount_avg
FROM payments_clean
WHERE status = 'PAID'
GROUP BY product_id;
~~~

Trong SQL phổ biến, **COUNT(*)** đếm mọi dòng của nhóm, **COUNT(amount)** đếm các dòng có amount khác NULL, còn **SUM(amount)** và **AVG(amount)** bỏ qua NULL theo semantics aggregate tương ứng. Khi không có bản ghi, **GROUP BY không tạo ra một dòng sản phẩm “rỗng”** nếu không có bảng danh mục được join để sinh khóa. Ngoài ra SUM trên tập không có giá trị hợp lệ thường trả NULL theo SQL, không tự trả 0 như Java reduce(identity, ...). Muốn công bố 0, cần nêu quy tắc COALESCE và phân biệt zero thật với thiếu dữ liệu.

Đối với bảng dashboard cần đủ mọi sản phẩm kể cả không phát sinh giao dịch, hãy lấy danh sách sản phẩm làm tập khóa đầu ra và left join metric vào đó, với chính sách điền số 0/không xác định rõ ràng. Không tùy tiện biến mọi NULL thành 0.

## 12. Streaming: cửa sổ thời gian và state cũng cần phép gộp đúng

Với luồng liên tục, kết quả thường được tổng hợp theo **khóa + cửa sổ**. Ví dụ tổng PAID của SP-A trong cửa sổ event time [09:00, 09:05):

~~~text
Key: (productId=SP-A, window=[09:00,09:05))
State: Stats(sum, count)
Update: state := state.merge(Stats.one(amount))
~~~

**Event time** xác định sự kiện thuộc cửa sổ nào. **Processing time** là thời điểm worker xử lý, không nhất thiết trùng event time. **Watermark** là tín hiệu tiến độ thời gian sự kiện dùng để kích hoạt hoặc chốt cửa sổ theo chính sách; nó không chứng minh nguồn đã gửi đủ mọi sự kiện.

### Sự kiện đến muộn

Giả sử đã xuất kết quả provisional SP-A = 200.00 cho một cửa sổ. Sau đó có sự kiện PAID 10.00 thuộc chính cửa sổ ấy đến muộn:

- Nếu được chấp nhận theo allowed lateness, state mới là Stats(sum=210.00, count=4) nếu trước đó count=3.
- Sink có thể nhận **upsert toàn trạng thái cửa sổ** với revision mới, hoặc một delta bổ sung 10.00 được áp đúng một lần.
- Nếu cửa sổ đã chốt và không hỗ trợ sửa, sự kiện phải đi side output/correction theo policy. Không âm thầm bỏ mà không có số đếm/lý do.

Phép merge vẫn kết hợp, nhưng kết quả cuối còn phụ thuộc **độ đầy đủ dữ liệu**, chính sách chốt, dedup và việc ghi sink có idempotency.

### Sửa đổi và rút tác động cũ

Tính kết hợp của phép cộng không tự giải quyết **cập nhật/thu hồi dữ liệu**. Nếu một khoản 120.00 được sửa thành 110.00:

\[
\Delta \mathrm{sum}=110-120=-10.
\]

Nếu trước đó count là 1 và đây là sửa cùng khoản, count **không** tăng. Cần giữ thông tin khoản cũ để rút tác động hoặc rebuild nhóm từ log chuẩn.

Với **sum/count**, có thể dùng các phép điều chỉnh có nghĩa nghiệp vụ. Với **min/max** hoặc distinct set, không phải cứ trừ một số là đảo được tác động; có thể phải giữ multiset/state chi tiết hoặc tính lại.

### State TTL và replay

Một cửa sổ 5 phút không nhất thiết có TTL dedup 5 phút. Nếu nguồn có thể gửi lại sau nhiều giờ, eventId dedup state phải giữ đủ hoặc sink phải có bảo đảm idempotent khác. Nếu state cửa sổ đã hết hạn trong khi nguồn còn late data cần sửa, phải có luồng backfill/rebuild thay vì âm thầm cộng vào một state mới thiếu lịch sử.

## 13. Phân tán, backpressure và tối ưu tổng hợp

### 13.1. Local combine giảm shuffle

Nếu một worker đọc 1 triệu dòng thuộc 100 sản phẩm, nó có thể gộp cục bộ trước rồi chỉ gửi tối đa 100 trạng thái Stats qua mạng (với giả định không có thêm chiều cửa sổ/khóa khác). Đây là lợi ích lớn của phép gộp kết hợp với identity.

~~~mermaid
flowchart LR
    A["Dữ liệu nguồn: nhiều partition"] --> B["Validate + dedup"]
    B --> C["Partial aggregate theo product/window"]
    C --> D["Shuffle trạng thái nhỏ"]
    D --> E["Global merge"]
    E --> F["Finalize + publish"]
~~~

Nhưng nếu logic gộp không kết hợp, local combine có thể làm biến đổi kết quả. Nếu logic không giao hoán, shuffle có thể thay đổi thứ tự và cần cơ chế bảo toàn sequence.

### 13.2. Hot key và phân phối lệch

Nếu 90% giao dịch thuộc cùng một productId, một partition theo product có thể trở thành **hot key**. Thiết kế hai tầng local aggregate rồi global merge có thể giảm tải. Tuy nhiên cần đo số lượng khóa, state size, số byte shuffle và khả năng khôi phục; không tự động coi một kỹ thuật tối ưu sẽ hiệu quả với mọi phân phối.

### 13.3. Backpressure

Khi nguồn gửi nhanh hơn downstream, bộ đệm và state có thể tăng. Backpressure giúp điều tiết tốc độ nhưng tăng độ trễ. Đo:

- Số event nhận/giây và số event được gộp/giây.
- Độ trễ source → window → publish.
- Kích thước state theo product/window.
- Số cửa sổ đang mở, số late events và mức lag của watermark.
- Lượng shuffle, thời gian merge và tình trạng sink.
- Thời gian checkpoint/restore, số retry và tần suất compaction.

Các số liệu này giúp phân biệt **nút nghẽn vận hành** với **lỗi toán học**. Một phép merge đúng vẫn có thể không đạt latency mục tiêu nếu state hoặc shuffle quá lớn.

## 14. Gộp đúng nhưng nguồn sai vẫn cho kết quả sai

Tính kết hợp chỉ bảo đảm tính nhất quán của **phép gộp trên tập giá trị đã được đưa vào**. Nó không bảo đảm tập đầu vào đã đúng.

Các trường hợp dễ gây sai:

| Sự cố | Tác động | Biện pháp |
| --- | --- | --- |
| Replay cùng eventId | Sum và count tăng thêm | Dedup hoặc idempotent effect |
| Sự kiện thiếu | Sum/count thấp hơn thực tế | Theo dõi completeness, đối soát nguồn |
| Event đến muộn | Window đã xuất thiếu số | Allowed lateness/correction |
| Nguồn gửi USD và VND cùng cột amount | Sum không có nghĩa | Nhóm theo currency hoặc quy đổi có hợp đồng |
| ProductId chưa chuẩn hóa | Tách SP-A và “ SP-A ” thành hai nhóm | Normalize khóa trước grouping |
| JOIN nhiều bảng một–nhiều | Dòng bị nhân, tổng tăng | Kiểm tra cardinality và pre-aggregate |
| Sai kiểu số hoặc overflow | Kết quả sai/lỗi | BigDecimal, Math.addExact, kiểm tra miền |
| Chọn phép gộp không kết hợp | Kết quả khác giữa partition | Thiết kế state mergeable khác |
| Seed không phải identity | Partial aggregate cộng seed nhiều lần | Thử identity và empty input |
| Sink ghi append sau retry | Một cửa sổ có nhiều bản sai | Upsert theo window key/revision hoặc transactional output |

**Đặc biệt:** Nếu dữ liệu chưa được khử trùng lặp, một phép sum có tính kết hợp vẫn sẽ cộng bản replay như một quan sát mới. Phép gộp đúng về toán học nhưng sai về hợp đồng nghiệp vụ.

## 15. Kiểm chứng bằng thuộc tính, không chỉ bằng vài ví dụ

Một bộ test nên kiểm tra các **luật đại số** và các **bất biến nghiệp vụ**.

### 15.1. Kiểm tra identity

Với nhiều trạng thái thử nghiệm \(s\):

\[
merge(e,s)=s;\qquad merge(s,e)=s.
\]

Thử thêm state rỗng, state chỉ có một phần tử, sum bằng 0, sum âm nếu hợp đồng cho phép, count lớn và dữ liệu có scale khác nhau.

### 15.2. Kiểm tra associativity

Với nhiều bộ ba trạng thái hợp lệ:

\[
merge(merge(a,b),c)=merge(a,merge(b,c)).
\]

Nếu dùng BigDecimal, nên so **giá trị số học** theo hợp đồng scale/precision. Với double, thay phép bằng kiểm chứng trong tolerance được quy định nếu chấp nhận xấp xỉ; không khẳng định kết quả giống bit-for-bit.

### 15.3. Kiểm tra phân hoạch

Chia tập PAID đã dedup thành các phần khác nhau:

~~~text
partitioning 1: [all 6 events]

partitioning 2:
  [E01,E02,E03] + [E05,E06,E07]

partitioning 3:
  [E01] + [E02,E05] + [E03,E06,E07]

partitioning 4:
  [E01,E02,E03,E05,E06,E07] + []
~~~

Gộp từng phần rồi merge: tất cả phải cho cùng **sum=320.00, count=6** và cùng tổng theo sản phẩm như fixture. Tập rỗng kiểm tra vai trò của identity khi một partition không có dữ liệu.

### 15.4. Kiểm tra average đúng sau merge

Bộ dữ liệu [10, 20, 100] phải cho state (130,3) và average bằng 130/3 sau rounding. Cố tình triển khai phép gộp trung bình nhóm 15 và 100 để test chỉ ra kết quả sai 57,5.

### 15.5. Kiểm tra hợp đồng nghiệp vụ

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Input rỗng | Stats.zero, average không xác định |
| Một event PAID | Count 1, sum đúng amount |
| Hai event khác product | Hai nhóm độc lập |
| Bản replay E02 | Không tăng count/sum |
| Event PENDING | Không vào thống kê PAID |
| EventId trùng payload khác | Báo conflict, không chọn tùy tiện |
| SP-A với ba payment | Sum 200.00, count 3, avg 66.67 |
| Tổng toàn bộ | Sum 320.00, count 6, avg 53.33 |
| Partition khác nhau | Cùng state kết quả sau merge |
| Thứ tự input đảo | Kết quả sum/count không đổi trong miền số học đã chọn |
| Mã sản phẩm thừa khoảng trắng | Cùng nhóm sau normalize theo hợp đồng |
| Tiền tệ khác nhau | Không cộng thẳng |
| Long count gần giới hạn | Không tràn âm thầm |
| double có giá trị cực đại/rất nhỏ | Chênh lệch theo thứ tự được giải thích |
| Window nhận late event | Sửa/provisional/final đúng |
| Worker crash sau ghi sink | Không nhân đôi tác động logic |
| Repartition nhiều worker | State gộp như bản một worker |

### 15.6. Đối soát số đếm và tổng

Với fixture:

\[
N_{\mathrm{raw}} = N_{\mathrm{unique}} + N_{\mathrm{replay}} = 7 + 1 = 8.
\]

\[
N_{\mathrm{unique}} = N_{\mathrm{PAID}} + N_{\mathrm{PENDING}} = 6 + 1 = 7.
\]

\[
\mathrm{sum}_{all}=\sum_{product}\mathrm{sum}_{product}
=200+100+20=320.
\]

\[
\mathrm{count}_{all}=\sum_{product}\mathrm{count}_{product}=3+2+1=6.
\]

Không cộng các **average** đã làm tròn để suy ra average toàn hệ thống. Khi có nhiều currency, đối soát phải tách theo currency hoặc có quy tắc quy đổi rõ ràng.

## 16. Phục hồi: identity và phép merge là hai cam kết khác nhau

Một worker có thể gộp đúng từng partition rồi dừng ngay sau khi ghi state ra sink nhưng trước khi xác nhận offset. Khi khôi phục, cùng partition có thể được chạy lại.

Nếu sink chỉ thực hiện “currentSum = currentSum + partialSum” mà không có idempotency key, total có thể bị cộng hai lần. Cần bảo đảm:

1. Mỗi phần trạng thái đã công bố được gắn **key/version** thích hợp, ví dụ (productId, windowId, partialPartition, epoch).
2. Trạng thái checkpoint và tiến độ đọc được khôi phục nhất quán.
3. Sink dùng transactional write, upsert/idempotent update hoặc cơ chế thay thế snapshot để replay không nhân đôi hiệu lực.
4. Nếu một partial aggregate đã bị sửa, hệ thống phát revision/retraction hoặc recompute thay vì cộng thêm như một nhóm mới.
5. Có thể tái tạo kết quả từ cùng tập event logic, ruleVersion và cutoff để kiểm toán.

**Tính kết hợp** giúp gộp các trạng thái đã được xác nhận theo bất kỳ cây phù hợp nào. **Tính idempotent của đường ghi** và **độ đầy đủ của dữ liệu** giúp những trạng thái ấy phản ánh đúng nghiệp vụ. Không thể thay thế cam kết này bằng cam kết kia.

## 17. Bài thực hành tăng dần

### Bài 1 — Nhận diện monoid

Với mỗi phép sum, multiplication, string concatenation, Set union, min, max, subtraction và average, xác định:

- Kiểu/tập giá trị hợp lệ.
- Phần tử đơn vị có tồn tại không.
- Tính kết hợp và tính giao hoán có được bảo đảm không.
- Điều kiện biên: empty input, overflow, NaN, ordering.

**Đạt khi:** Không chọn 0 làm đơn vị cho mọi phép và không coi kết hợp đồng nghĩa giao hoán.

### Bài 2 — Giải thích sai lầm average-of-averages

Chia [10,20,100] thành hai nhóm [10,20] và [100]. Tính average trực tiếp từ partial averages và giải thích vì sao sai. Tạo Stats(sum, count), gộp rồi mới chia.

**Đạt khi:** Kết quả cuối 130/3, không phải 57,5.

### Bài 3 — Thực hành Java Stream API

Cài hoặc chỉnh ví dụ Java ở phần 6. Thêm sản phẩm SP-D không có giao dịch và một khoản amount = 0 theo hợp đồng cho phép. Thiết kế cách API hiển thị state rỗng khác state có zero observation.

**Đạt khi:** Sum, count và average đúng; không dùng 0 thay thế average rỗng nếu chưa có hợp đồng.

### Bài 4 — Tạo Collector mới

Thử thay collector bất biến bằng collector mutable với supplier riêng, accumulator và combiner đúng như phần 8. So kết quả stream tuần tự và parallel trên nhiều hoán vị đầu vào.

**Đạt khi:** Không chia sẻ accumulator giữa các worker, các kết quả gộp khớp nhau trong miền số học hợp lệ.

### Bài 5 — Thiết kế metric không gộp trực tiếp

Chọn distinct customers, p95 latency hoặc top-k products. Giải thích vì sao không thể cộng các số distinct hoặc lấy trung bình các p95 partition. Đề xuất exact set, histogram hoặc sketch mergeable thích hợp.

**Đạt khi:** Nêu được trạng thái trung gian, phép merge, đơn vị, sai số nếu xấp xỉ và cách kiểm thử trên dữ liệu chuẩn.

### Bài 6 — Streaming, late events và correction

Dựng một cửa sổ 5 phút theo event time, phát provisional aggregate, rồi nhận một payment đến muộn và một event sửa giao dịch. Thiết kế Stats theo productId + windowId, cách retract, revision và upsert sink.

**Đạt khi:** Kết quả final khớp batch được dựng lại từ cùng log và policy cutoff; không double count sau replay.

### Bài 7 — Phân tán và phục hồi

Chia dữ liệu thành nhiều partition, thực hiện local combine và global merge; gây lỗi worker trước và sau ghi sink; đo backpressure và độ trễ.

**Đạt khi:** Tổng số logic, tổng tiền theo product và trạng thái chốt khớp bản một worker; metrics tách processing attempts khỏi committed results.

## 18. Checklist trước khi đưa phép tổng hợp vào vận hành

- [ ] Định nghĩa rõ nhóm theo khóa nào và metric nào được xuất bản.
- [ ] Chuẩn hóa khóa, trạng thái, đơn vị và tiền tệ trước khi grouping/aggregation.
- [ ] Dedup bản phát lại trước khi cộng nếu hợp đồng nghiệp vụ yêu cầu.
- [ ] Xác định kiểu **state trung gian**, không chỉ kiểu kết quả cuối.
- [ ] Phép merge trên state có tính đóng, tính kết hợp và phần tử đơn vị đúng.
- [ ] Phân biệt tính kết hợp với tính giao hoán và thứ tự quan sát.
- [ ] Accumulator, combiner và identity của Stream API tương thích.
- [ ] Với mutable state, dùng Collector phù hợp và không chia sẻ container sai cách.
- [ ] Average/ratio được finalize từ sum/count, không gộp trực tiếp các tỷ lệ.
- [ ] Min/max, distinct và percentile có semantics empty/merge rõ ràng.
- [ ] Kiểm soát precision, rounding, overflow và các trường hợp số học máy tính.
- [ ] Kiểm tra empty input và partition rỗng.
- [ ] Test associativity, identity và partition invariance với dữ liệu đại diện.
- [ ] Batch có snapshot, ruleVersion và khả năng chạy lại idempotent.
- [ ] Streaming có window, event time, watermark, allowed lateness, TTL và correction policy.
- [ ] Phân tán có partitioning đúng khóa, kiểm soát hot key và backpressure.
- [ ] State, checkpoint/offset và sink có cơ chế tránh cộng lặp khi retry.
- [ ] Kết quả được đối soát từ nguồn logic tới bảng đã công bố.

**Điểm cốt lõi:** Tính kết hợp cho phép **gộp nhiều phần mà không đổi giá trị toán học**, phần tử đơn vị cho phép **khởi tạo và gộp cả tập rỗng**, còn tính giao hoán quyết định **có được đổi thứ tự hay không**. Trong DATA_PROCESSING, bộ ba khái niệm này định hướng cách viết reduce, collect, groupingBy, local combine và phân tán. Chọn state mergeable đúng — chẳng hạn (sum, count) thay cho average — rồi kết hợp với hợp đồng dữ liệu, dedup, window, checkpoint và idempotent sink để kết quả chính xác, kiểm chứng được và phục hồi an toàn.
