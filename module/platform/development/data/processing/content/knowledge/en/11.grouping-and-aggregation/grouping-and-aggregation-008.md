# Tổng hợp từng phần và hợp nhất kết quả

> **Chương:** Nhóm và tổng hợp  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tổng hợp toàn cục một lần** và **tổng hợp từng phần (partial aggregation) rồi hợp nhất (merge)**.
2. Xác định khóa nhóm, phạm vi dữ liệu, trạng thái tích lũy và phép hợp nhất phù hợp với kết quả nghiệp vụ.
3. Giải thích tại sao tổng (`SUM`), đếm (`COUNT`), nhỏ nhất/lớn nhất (`MIN`/`MAX`) có thể gộp theo các quy tắc riêng, trong khi trung bình (`AVG`) phải duy trì cả **tổng và số lượng**.
4. Viết chương trình Java 17 dùng `Map`, `Collectors.toMap`, `BigDecimal` và Stream API để tổng hợp trên nhiều phân vùng rồi hợp nhất đúng kết quả.
5. Nhận diện các đại lượng **không thể hợp nhất chỉ từ kết quả cuối cục bộ**, như trung vị chính xác hay đếm giá trị phân biệt bằng cách cộng các số đếm cục bộ.
6. Thiết kế partial aggregation cho batch, streaming theo cửa sổ thời gian và xử lý phân tán, có lưu trạng thái, chống ghi trùng, khôi phục và kiểm chứng.

## 2. Từ tổng hợp một lần đến tổng hợp từng phần

Giả sử một hệ thống có hàng triệu giao dịch thanh toán, cần tính **tổng số tiền và số giao dịch `PAID` theo từng khách hàng**. Cách đơn giản là đọc toàn bộ bản ghi, nhóm theo `customerId`, rồi cộng tiền và đếm từng nhóm. Khi dữ liệu nằm trên nhiều file, nhiều partition hoặc nhiều máy, ta có thể giảm lưu lượng bằng cách **tổng hợp gần nơi dữ liệu được đọc**.

```mermaid
flowchart LR
    A[(Nguồn / Partition A)] --> VA["Validate + lọc PAID"]
    B[(Nguồn / Partition B)] --> VB["Validate + lọc PAID"]
    VA --> PA["Partial aggregate theo customerId"]
    VB --> PB["Partial aggregate theo customerId"]
    PA --> M["Merge partial theo customerId"]
    PB --> M
    M --> D["Finalize: tổng, số lượng, trung bình"]
    D --> S[(Sink báo cáo)]
    VA -->|Không hợp lệ| E[(Sink lỗi)]
    VB -->|Không hợp lệ| E
```

Điểm khác biệt:

- **Aggregate trực tiếp:** mỗi bản ghi gốc được đưa vào cùng bộ tích lũy hoặc một bước nhóm toàn cục.
- **Partial aggregate:** mỗi partition/chunk/job con tính **trạng thái tạm** cho từng khóa (ví dụ `sum` và `count`).
- **Merge:** kết hợp nhiều trạng thái tạm của **cùng khóa và cùng phạm vi thời gian**.
- **Finalize:** từ trạng thái đã hợp nhất tạo giá trị hiển thị hoặc ghi vào sink, chẳng hạn `average = sum / count` và quy tắc làm tròn.

Không phải phép tổng hợp nào cũng có thể rút gọn theo cách này. Điều kiện quyết định là: **trạng thái tạm có chứa đủ thông tin để phép merge tạo cùng kết quả như xử lý trực tiếp tất cả bản ghi hay không?**

## 3. Ví dụ tính tay trên hai phân vùng

Giả sử nguồn đã được parse, kiểm tra và chuẩn hóa; mỗi `paymentId` là một giao dịch duy nhất, mọi số tiền cùng đơn vị **VND** và không có hoàn tiền. Dữ liệu được chia như sau:

**Partition A**

| paymentId | customerId | status | amountVnd |
|---|---|---|---:|
| `p-01` | `c-01` | PAID | 120000 |
| `p-02` | `c-02` | PAID | 50000 |
| `p-03` | `c-01` | PENDING | 30000 |

**Partition B**

| paymentId | customerId | status | amountVnd |
|---|---|---|---:|
| `p-04` | `c-01` | PAID | 80000 |
| `p-05` | `c-02` | PAID | 25000 |
| `p-06` | `c-01` | PAID | 20000 |

Sau khi lọc `PAID`, mỗi partition tính **hai trường trạng thái** cho mỗi khách hàng: `(sum, count)`.

| customerId | Partial A `(sum, count)` | Partial B `(sum, count)` | Sau merge |
|---|---|---|---|
| `c-01` | `(120000, 1)` | `(100000, 2)` | `(220000, 3)` |
| `c-02` | `(50000, 1)` | `(25000, 1)` | `(75000, 2)` |

Kết quả sau finalize:

| customerId | Tổng VND | Số giao dịch PAID | Trung bình VND/giao dịch, làm tròn 2 chữ số |
|---|---:|---:|---:|
| `c-01` | 220000 | 3 | 73333.33 |
| `c-02` | 75000 | 2 | 37500.00 |

Bản ghi `PENDING` ở A không góp vào kết quả. **Không được đếm `PENDING` rồi chia tổng PAID cho số lượng của tất cả trạng thái**. Thứ tự lọc và định nghĩa mẫu số là một phần của hợp đồng.

### Vì sao không lấy trung bình của hai trung bình?

Với `c-01`, partial A có trung bình `120000 / 1 = 120000`; partial B có trung bình `100000 / 2 = 50000`. Nếu lấy trung bình hai kết quả:

\[
\frac{120000 + 50000}{2} = 85000
\]

thì **sai**. Hai partition có **số giao dịch khác nhau** nên phải hợp nhất tổng và số lượng:

\[
\operatorname{AVG} = \frac{\sum_i \operatorname{sum}_i}
{\sum_i \operatorname{count}_i}
=\frac{120000+100000}{1+2}
=73333.333\ldots
\]

Giá trị chỉ được làm tròn theo quy tắc của sink **sau khi hợp nhất**, thay vì làm tròn từng trung bình cục bộ rồi cộng.

## 4. Mô hình toán học: trạng thái, phép tích lũy, phép merge

Gọi một nhóm bản ghi có khóa `k` là `R_k`. Ta thiết kế một trạng thái `S_k` và một phép hợp nhất `⊕` sao cho:

\[
\operatorname{state}(A \uplus B)
=\operatorname{state}(A)\oplus\operatorname{state}(B)
\]

Trong đó `A` và `B` là hai phần dữ liệu **không chồng lặp** trong cùng phạm vi tính toán; `\uplus` là phép hợp của các bản ghi có giữ số lần xuất hiện (*multiset union*). Với tổng và đếm:

\[
S=(\text{sum},\text{count}),\qquad
(s_1,c_1)\oplus(s_2,c_2)=(s_1+s_2,c_1+c_2)
\]

Phần tử đơn vị là:

\[
e=(0,0),\qquad S\oplus e=e\oplus S=S.
\]

Để merge độc lập với cách chia dữ liệu thành nhiều lô hoặc cách cây merge được đặt dấu ngoặc, phép `⊕` cần có **tính kết hợp**:

\[
(A\oplus B)\oplus C=A\oplus(B\oplus C).
\]

Trong môi trường phân tán, nếu muốn merge **không phụ thuộc thứ tự** đến của các partial, còn cần **tính giao hoán**:

\[
A\oplus B=B\oplus A.
\]

Tổng/đếm số học chính xác có tính chất này khi không tràn miền biểu diễn. Nhưng:

- `String.concat` hay phép nối danh sách **không giao hoán**: `"ab" != "ba"`.
- Phép “giữ bản ghi cuối theo arrival order” không thể gộp tùy thứ tự khi không có metadata thứ tự toàn cục.
- Tổng trên `double`/`float` có thể lệch các chữ số cuối do phép cộng dấu phẩy động **không kết hợp chính xác** trong máy tính; với số tiền, ưu tiên `BigDecimal` hoặc số nguyên theo đơn vị nhỏ nhất và kiểm soát tràn số.
- Nếu một partial chứa bản ghi trùng với partial khác, cộng hai partial sẽ **nhân đôi** đóng góp; tính kết hợp không giải quyết được vấn đề dữ liệu lặp.

**Một trạng thái mergeable không đồng nghĩa với một phép merge idempotent.** Với `SUM`, `S ⊕ S = 2S` chứ không phải `S`. Phải chống xử lý hai lần bằng khóa, checkpoint, transaction hoặc cơ chế dedup phù hợp.

## 5. Những phép tổng hợp nào có thể hợp nhất?

| Phép tính nghiệp vụ | Trạng thái partial tối thiểu điển hình | Merge đúng | Lưu ý |
|---|---|---|---|
| `SUM(amount)` | `sum` | Cộng các `sum` | Đơn vị, kiểu số, overflow và bản ghi trùng |
| `COUNT(*)` | `count` | Cộng các `count` | Chốt rõ số bản ghi nào được tính |
| `MIN(x)` | Giá trị nhỏ nhất hoặc “chưa có” | Lấy min của những partial có dữ liệu | Không được tự chọn 0 làm mặc định nếu có số âm |
| `MAX(x)` | Giá trị lớn nhất hoặc “chưa có” | Lấy max | Cần comparator và cách xử lý `null` rõ |
| `AVG(amount)` | `(sum, count)` | Cộng từng thành phần rồi chia **một lần** | Không lấy trung bình không trọng số của các avg cục bộ |
| Phương sai (variance) | `count`, `mean` và thông tin sai lệch như `M2`; hoặc sum/sumSq với giới hạn độ chính xác | Công thức merge có trọng số và hiệu chỉnh | `AVG`/variance cục bộ một mình không đủ; chú ý ổn định số |
| `COUNT(DISTINCT id)` chính xác | Tập ID (hoặc biểu diễn duy nhất không mất thông tin) | **Hợp tập**, rồi đếm | Cộng số lượng distinct từng shard có thể đếm trùng ID xuyên shard |
| Trung vị/phân vị chính xác | Dữ liệu đủ để xác định phân bố/thứ tự toàn cục | Cần thuật toán/chỉ mục/trạng thái phù hợp | Trung vị của các trung vị thường sai |
| Top K theo điểm đã hoàn chỉnh | Tập ứng viên top K cục bộ với cùng comparator | Chọn global top K từ các ứng viên | Chỉ đúng khi điểm độc lập và không cần gộp theo khóa trước |

Các phép như `SUM` và `COUNT` thường gọi là **distributive aggregates**; `AVG` là **algebraic aggregate** vì có thể biểu diễn qua một bộ trạng thái hữu hạn `(sum,count)`. Các bài toán như median chính xác của tập tùy ý thường không có một trạng thái kích thước cố định đơn giản mà vẫn bảo đảm kết quả chính xác cho mọi dữ liệu.

Đối với bài toán distinct cực lớn, có thể dùng cấu trúc ước lượng có khả năng merge như HyperLogLog khi nghiệp vụ **cho phép sai số**. Không thay kết quả exact bằng approximate mà không công bố sai số, hạt giống hash và hợp đồng tương thích.

## 6. Thiết kế khóa nhóm và phạm vi dữ liệu

Một partial chỉ merge với partial khác khi **cùng khóa nghiệp vụ** và **cùng phạm vi tính toán**. Nếu báo cáo là doanh thu theo khách hàng **và theo ngày**, khóa phải chứa cả hai thành phần:

```java
record RevenueKey(String customerId, LocalDate businessDate) {}
```

Không dùng mỗi `customerId` rồi lấy tổng nhiều ngày; cũng không nối `customerId + "|" + date` khi chưa có quy tắc escape và định dạng thời gian ổn định. `record` tạo khóa có kiểu, dùng `equals/hashCode` theo các thành phần.

Đối với nguồn sự kiện theo thời gian, cần nêu:

- Ngày nghiệp vụ tính theo **UTC** hay `Asia/Ho_Chi_Minh`? Cùng một `Instant` có thể rơi vào hai ngày khác nhau theo timezone.
- Lấy ngày từ **event time** hay ngày dữ liệu được nhận? Dữ liệu đến muộn có thể cần cập nhật nhóm ngày trước.
- Một khoản thanh toán có thể được phát lại hoặc cập nhật không? Phải xác định khóa dedup trước khi cộng.
- Join với dữ liệu khách hàng lấy thuộc tính tại thời điểm nào? Thay đổi vùng khách hàng có thể làm chuyển khóa nhóm.
- Mọi partial có cùng cách parse tiền, trạng thái `PAID` và đơn vị **VND** không? Không được cộng trực tiếp VND với USD.

Khi các điều kiện này không thống nhất, phép merge cộng số vẫn chạy nhưng sẽ tổng hợp **sai đối tượng**.

## 7. Java 17: tổng hợp riêng từng partition rồi merge

Chương trình đầy đủ sau mô phỏng hai phân vùng ở mục 3. Mỗi partition dùng Java Stream API để lọc `PAID` và xây `Map<String, Stats>`; một bước sau dùng `Stream.concat` ghép các entry và `Collectors.toMap` hợp nhất những khóa bằng nhau.

**Giả định có chủ đích:** input đã được kiểm tra đúng kiểu; `paymentId` duy nhất trên cả hai partition; tất cả số tiền không âm và cùng là VND. Bài tập này tập trung vào partial aggregation, không thay cho bước validation/dedup của hệ thống thực.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class PartialAggregationExample {
    enum Status { PAID, PENDING, FAILED }

    record Payment(
        String paymentId,
        String customerId,
        Status status,
        BigDecimal amountVnd
    ) {}

    // Trạng thái partial: không chia trung bình ở bước này.
    record Stats(BigDecimal sum, long count) {
        Stats {
            Objects.requireNonNull(sum, "sum");
            if (count < 0) {
                throw new IllegalArgumentException("COUNT_NEGATIVE");
            }
        }

        static Stats zero() {
            return new Stats(BigDecimal.ZERO, 0);
        }

        static Stats from(Payment p) {
            return new Stats(p.amountVnd(), 1);
        }

        Stats merge(Stats other) {
            return new Stats(
                sum.add(other.sum),
                Math.addExact(count, other.count)
            );
        }

        BigDecimal average(int scale) {
            if (count == 0) {
                throw new IllegalStateException("AVG_UNDEFINED_FOR_EMPTY");
            }
            return sum.divide(
                BigDecimal.valueOf(count), scale, RoundingMode.HALF_UP
            );
        }
    }

    static Map<String, Stats> partial(List<Payment> partition) {
        return partition.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toMap(
                Payment::customerId,
                Stats::from,
                Stats::merge
            ));
    }

    static Map<String, Stats> merge(
            Map<String, Stats> left, Map<String, Stats> right) {
        return Stream.concat(
                left.entrySet().stream(), right.entrySet().stream())
            .collect(Collectors.toMap(
                Map.Entry::getKey,
                Map.Entry::getValue,
                Stats::merge
            ));
    }

    public static void main(String[] args) {
        List<Payment> partitionA = List.of(
            new Payment("p-01", "c-01", Status.PAID,
                new BigDecimal("120000")),
            new Payment("p-02", "c-02", Status.PAID,
                new BigDecimal("50000")),
            new Payment("p-03", "c-01", Status.PENDING,
                new BigDecimal("30000"))
        );

        List<Payment> partitionB = List.of(
            new Payment("p-04", "c-01", Status.PAID,
                new BigDecimal("80000")),
            new Payment("p-05", "c-02", Status.PAID,
                new BigDecimal("25000")),
            new Payment("p-06", "c-01", Status.PAID,
                new BigDecimal("20000"))
        );

        Map<String, Stats> localA = partial(partitionA);
        Map<String, Stats> localB = partial(partitionB);
        Map<String, Stats> merged = merge(localA, localB);

        // Oracle: xử lý toàn bộ bản ghi theo cùng quy tắc.
        Map<String, Stats> reference = partial(
            Stream.concat(partitionA.stream(), partitionB.stream()).toList()
        );
        if (!merged.equals(reference)) {
            throw new AssertionError("PARTIAL_MERGE_CHANGED_RESULT");
        }

        // TreeMap chỉ dùng khi xuất để có thứ tự khóa ổn định.
        new TreeMap<>(merged).forEach((customerId, stats) ->
            System.out.printf(
                "%s sum=%s count=%d average=%s%n",
                customerId,
                stats.sum().toPlainString(),
                stats.count(),
                stats.average(2).toPlainString()
            )
        );
    }
}
```

Kết quả dự kiến:

```text
c-01 sum=220000 count=3 average=73333.33
c-02 sum=75000 count=2 average=37500.00
```

### Giải thích các lựa chọn trong code

- `Stats` là một **bản ghi bất biến** chứa trạng thái cần thiết để merge. `Stats.from` biến một giao dịch hợp lệ thành `(amount,1)`; `Stats.merge` cộng cả `sum` lẫn `count`.
- `Collectors.toMap(keyMapper, valueMapper, mergeFunction)` hợp nhất nhiều dòng có cùng `customerId`. Không có `mergeFunction` phù hợp, `toMap` có thể ném lỗi khi gặp khóa trùng.
- `Stream.concat` ở bước merge kết hợp **các partial**, không phải lấy lại bản ghi nguồn để tính lại. Vì hai partition có thể có cùng `customerId`, vẫn phải dùng `Stats::merge` trong collector cuối.
- `BigDecimal` dùng phép cộng thập phân chính xác; phép chia trung bình chỉ xảy ra **sau merge** với scale 2 và `RoundingMode.HALF_UP` theo quy ước minh họa. Trong hệ thống thực, quy tắc làm tròn phải do nghiệp vụ quyết định.
- `Math.addExact` phát hiện tràn `long` khi cộng số lượng. Với quy mô vượt miền biểu diễn, cần thiết kế kiểu/cách chia khác, không để âm thầm tràn.
- `Map` ở đây không cam kết thứ tự duyệt; `TreeMap` chỉ được dùng ở bước xuất báo cáo để có thứ tự khách hàng xác định, không phải là yêu cầu của phép tổng hợp.
- `reference` giúp đối chiếu **kết quả cuối** trên tập nhỏ. Nó không phải phương pháp chạy đồng thời hai pipeline cho dữ liệu sản xuất lớn.

Ví dụ không giữ `paymentId` trong `Stats`. Điều đó hợp lệ **chỉ khi** nguồn đã bảo đảm không đếm cùng khoản thanh toán hai lần. Khi cần chống bản ghi lặp giữa các phân vùng, phải xác định giao thức dedup ở source, state hoặc sink trước phép tổng hợp.

## 8. Hợp nhất nhiều lô và nhiều cấp

Một pipeline không nhất thiết chỉ có hai partition. Có thể tổng hợp theo cây:

```mermaid
flowchart TB
    A["Partial A"] --> AB["Merge A + B"]
    B["Partial B"] --> AB
    C["Partial C"] --> CD["Merge C + D"]
    D["Partial D"] --> CD
    AB --> ALL["Global merge"]
    CD --> ALL
    ALL --> END["Finalize"]
```

Nếu phép merge có tính kết hợp, thì:

\[
((A\oplus B)\oplus C)\oplus D
= (A\oplus B)\oplus(C\oplus D).
\]

Vì vậy hệ thống được phép chia công việc theo file, page, chunk, partition hoặc task mà không làm đổi kết quả **theo mô hình số học và hợp đồng đầu vào**.

Trong một luồng xử lý `N` bản ghi chia `P` partition, giả sử mỗi partition có `U_i` khóa duy nhất, bước shuffle có thể chuyển từ khoảng `N` bản ghi gốc xuống khoảng `\sum_i U_i` trạng thái partial. Nếu mỗi khách hàng xuất hiện hàng nghìn lần ở cùng partition, mức giảm lớn; nếu gần như mọi bản ghi là một khóa riêng, hiệu quả giảm dữ liệu có thể nhỏ và phải tính thêm overhead tạo map/state.

Đối với batch trên một máy, có thể flush một số partial theo chu kỳ rồi merge ở bước cuối; **nhưng** nếu ghi partial xuống sink và sau đó đọc lại, cần mã định danh partial, kỳ tính và trạng thái commit để không cộng cùng một partial hai lần khi retry.

### Điều kiện an toàn để thay đổi cây merge

1. Cùng kiểu và cùng ý nghĩa trạng thái `Stats`; không trộn một bản `sum` theo VND với bản theo đơn vị khác.
2. Cùng quy tắc phân nhóm và thời gian; không merge `day=2026-11-28` với ngày khác.
3. Không chồng lặp bản ghi nguồn trừ khi đã có cơ chế chống lặp.
4. Phép merge đủ tính kết hợp; nếu thứ tự quan trọng, giữ thứ tự merge đã định.
5. Không finalize mất thông tin quá sớm; chẳng hạn không chỉ lưu `avg` mà bỏ `count`.

## 9. Vì sao `AVG`, distinct và median dễ sai khi merge?

### `AVG` là trạng thái hai thành phần

Mỗi nhóm phải truyền `(sum, count)` để có **trung bình có trọng số**. Nếu một shard có 1 bản ghi trung bình 120 và shard khác có 100 bản ghi trung bình 80, trung bình toàn bộ không phải 100. Cần:

\[
\operatorname{avg}=\frac{1\times120+100\times80}{1+100}.
\]

Giữ `sum` và `count` còn hỗ trợ phát hiện nhóm rỗng và xử lý không chia cho 0. Khi `count = 0`, `AVG` thường là **không xác định** (biểu diễn phù hợp bằng `null`/`Optional` theo hợp đồng), không mặc nhiên bằng 0.

### `COUNT(DISTINCT)` không thể cộng các count cục bộ

Partition A có ID `{a,b}`, partition B có `{b,c}`. Nếu mỗi bên trả về `countDistinct=2` rồi cộng `2+2=4` sẽ sai; hợp tập `{a,b,c}` chỉ có 3 phần tử.

Để tính exact, có thể merge `Set<String>` bằng phép hợp tập hoặc chia theo khóa để mọi ID được đếm đúng một nơi. Cách giữ toàn bộ set tốn bộ nhớ theo số ID duy nhất. Với bài toán cho phép sai số, sketch như HyperLogLog có thể làm đại diện kích thước tương đối nhỏ và merge được, nhưng kết quả chỉ là **ước lượng**.

### Trung vị không phải trung vị của các trung vị

Partition A có `[1, 2, 100]`, trung vị 2; partition B có `[3, 4, 5]`, trung vị 4. Hai median cục bộ không chứa đủ thông tin để tự suy ra trung vị toàn cục cho mọi cách chia dữ liệu. Thực tế có thể cần dữ liệu phân bố, phép chọn thứ tự trên toàn dữ liệu hoặc các cấu trúc tóm tắt có kiểm soát sai số (đối với percentile xấp xỉ).

Nguyên tắc: **đừng chỉ giữ “kết quả đẹp để hiển thị” làm partial state**, trừ khi đã chứng minh chính kết quả đó đủ để merge.

## 10. SQL: gộp partial theo nhóm qua `UNION ALL`

Ví dụ một hệ thống lưu thanh toán đã chia trong hai bảng `payments_a` và `payments_b`. Có thể nhóm riêng từng bảng, ghép **tất cả** partial bằng `UNION ALL`, sau đó nhóm lại:

```sql
WITH partials AS (
    SELECT
        customer_id,
        SUM(amount_vnd) AS part_sum,
        COUNT(*) AS part_count
    FROM payments_a
    WHERE status = 'PAID'
    GROUP BY customer_id

    UNION ALL

    SELECT
        customer_id,
        SUM(amount_vnd) AS part_sum,
        COUNT(*) AS part_count
    FROM payments_b
    WHERE status = 'PAID'
    GROUP BY customer_id
)
SELECT
    customer_id,
    SUM(part_sum) AS total_vnd,
    SUM(part_count) AS payment_count,
    SUM(part_sum) / NULLIF(SUM(part_count), 0) AS average_vnd
FROM partials
GROUP BY customer_id
ORDER BY customer_id;
```

**Tại sao dùng `UNION ALL`?** Hai partial có cùng `customer_id` và thậm chí có thể cùng `part_sum`/`part_count` nhưng vẫn đại diện **hai phần dữ liệu khác nhau** và đều phải đóng góp. `UNION` có phép loại hàng trùng và có thể làm mất một partial hợp lệ có giá trị trùng hệt partial khác.

**Những điều cần kiểm tra:** `amount_vnd` được định nghĩa kiểu decimal không mất chính xác; `status` được chuẩn hóa thống nhất; hai bảng không chứa cùng giao dịch bị replay; cùng khóa/đơn vị và phạm vi thời gian. Trong SQL, `SUM` thường bỏ qua giá trị `NULL`, còn `COUNT(*)` vẫn đếm hàng có `amount_vnd = NULL`. Muốn trung bình theo số tiền hợp lệ, cần validation từ trước hoặc dùng `COUNT(amount_vnd)` theo đúng hợp đồng; không mặc nhiên cho rằng `COUNT(*)` luôn là mẫu số đúng.

Trên một cơ sở dữ liệu có planner hỗ trợ partial aggregation, `GROUP BY` có thể đã được optimizer triển khai thành nhiều bước `partial/final aggregate` hoặc `hash aggregate`. Hãy quan sát `EXPLAIN`/query plan thực tế thay vì tự chia dữ liệu thêm nếu chưa chứng minh được lợi ích.

## 11. Vị trí của partial aggregation trong pipeline

Trạng thái tổng hợp chỉ đúng khi đặt sau các công đoạn cần thiết để tạo **tập dữ liệu và khóa đúng**:

```text
Source → Parse/Validate → Normalize → Dedup (nếu cần)
       → Filter nghiệp vụ → Enrich/Join (nếu cần cho khóa/giá trị)
       → Local group + partial aggregate → Merge → Finalize → Sink
```

Tùy nghiệp vụ, một số bước có thể đổi vị trí **sau khi chứng minh tương đương**:

- **Chuẩn hóa trước group:** `" C-01 "` và `"c-01"` có thể là một khóa nếu hợp đồng định nghĩa như vậy. Nếu group trước chuẩn hóa, cùng khách hàng bị chia thành hai nhóm.
- **Dedup trước SUM:** bản ghi `paymentId` bị replay phải được loại khỏi số giao dịch và số tiền. Dedup cục bộ theo shard **không đủ** nếu cùng ID xuất hiện ở hai shard khác nhau.
- **Filter `PAID` trước aggregate:** chỉ đúng với định nghĩa tổng doanh thu của các thanh toán `PAID`, và phải giữ những nhánh validation/audit hoặc các sink trạng thái khác nếu chúng được yêu cầu.
- **Join trước group khi khóa phụ thuộc join:** nếu báo cáo theo `customer.region`, cần tra cứu vùng khách hàng theo snapshot/thời điểm hiệu lực trước khi nhóm theo vùng, hoặc chứng minh có thể phân rã join và merge tương đương.
- **Không đẩy `HAVING SUM(amount) >= X` xuống từng bản ghi:** lọc nhóm theo tổng khác lọc từng giao dịch có số tiền ≥ X.
- **Không làm tròn từng partial để “tiết kiệm” trạng thái:** làm tròn sớm có thể tạo tổng/trung bình khác sau merge.

Nếu cần tổng số tiền **theo khách hàng và currency**, đưa `currency` vào khóa. Chỉ tính một tổng chung sau khi đã áp dụng phép chuyển đổi tiền tệ được định nghĩa theo tỷ giá và thời điểm xác định, không cộng trực tiếp các currency khác nhau.

## 12. Phân tán: combiner, shuffle và dữ liệu lệch khóa

Trong xử lý phân tán, nhóm theo khóa thường yêu cầu chuyển các bản ghi có cùng khóa về cùng một nơi (*shuffle*). **Combiner / local pre-aggregation** có thể giảm lượng dữ liệu đi qua mạng trước khi shuffle:

```mermaid
flowchart TB
    subgraph P1["Worker 1"]
      A1["Các giao dịch c-01, c-02..."] --> C1["Local aggregate"]
    end
    subgraph P2["Worker 2"]
      A2["Các giao dịch c-01, c-03..."] --> C2["Local aggregate"]
    end
    C1 --> SH["Shuffle partial theo customerId"]
    C2 --> SH
    SH --> R1["Merge state c-01"]
    SH --> R2["Merge state c-02 / c-03"]
    R1 --> S[(Sink)]
    R2 --> S
```

Lợi ích thường thấy:

1. Giảm số bản ghi trung gian đi qua mạng, đặc biệt khi một khóa lặp lại nhiều lần trong cùng partition.
2. Có thể giảm áp lực lên reducer/final aggregator nếu nhiều event được gộp thành một partial.
3. Cho phép nhiều cấp merge theo số worker mà không phải gom mọi event gốc về một máy.

Tuy nhiên:

- **Skew:** một khách hàng hoặc khóa có rất nhiều bản ghi có thể tạo nóng CPU/state. Với phép cộng có thể cân nhắc tách nhỏ/salting partial rồi merge lần nữa; phải chốt khóa cuối cùng để không tách sai báo cáo.
- **Số khóa quá lớn:** nếu hầu hết bản ghi có khóa riêng, bản đồ partial gần kích thước nguồn, làm tốn RAM. Có thể giới hạn bộ đệm, spill ra đĩa, hoặc để engine quyết định chiến lược aggregate.
- **Tác vụ chạy lại:** worker bị lỗi có thể tính lại partial. Hệ thống phải phân biệt **partial thay thế** với partial bổ sung; cộng cả bản cũ lẫn bản mới sẽ nhân đôi kết quả.
- **Phép merge không giao hoán hoặc state phụ thuộc thứ tự:** không được đổi thứ tự merge tùy ý; cần một thứ tự tổng thể được xác định hoặc chọn thuật toán có trạng thái khác.

Trong Java thuần, `Collectors.groupingByConcurrent` hay `parallelStream()` có thể cải thiện thông lượng cho một số trường hợp, nhưng không tự cung cấp giao thức shuffle, checkpoint, exactly-once hay bộ nhớ vô hạn. Không chia sẻ một `HashMap` mutable giữa các worker không đồng bộ.

## 13. Streaming: partial state theo khóa và cửa sổ thời gian

Trong một stream vô hạn, không thể chờ “đọc hết” để finalize mọi kết quả. Thay vào đó, có thể duy trì state `(sum,count)` cho mỗi **khóa và cửa sổ**; khi có event mới, cập nhật đúng state liên quan.

Ví dụ yêu cầu doanh thu theo khách hàng trong cửa sổ 5 phút dựa trên `eventTime`:

```text
Key = (customerId, windowStart, windowEnd)
State = (sumVnd, count)
On PAID event: state[key] = merge(state[key], (amountVnd, 1))
Emit/Update: tổng và avg của key theo chính sách cửa sổ
```

Mọi partial của cùng khách hàng nhưng **khác cửa sổ** không được merge vào một nhóm. Cần xác định timezone, cách làm tròn ranh giới cửa sổ, watermark và mức độ chấp nhận sự kiện đến muộn.

| Vấn đề streaming | Điều phải thiết kế |
|---|---|
| Event đến trễ | Cập nhật lại state cửa sổ cũ, giữ trong mức trễ chấp nhận hay đưa vào luồng đối soát |
| Watermark | Tiêu chí kết thúc/chốt tương đối cửa sổ; không mặc nhiên mọi event đến trước watermark |
| TTL và giữ state | Thời hạn lưu sau khi cửa sổ đóng, nguy cơ mất dữ liệu trễ |
| Retract/update/delete | Bản ghi sửa số tiền phải trừ đóng góp cũ và thêm đóng góp mới, hoặc tính lại từ nguồn |
| Replay sau lỗi | Khôi phục checkpoint và tiến độ nguồn nhất quán với kết quả ở sink |
| Sink cập nhật liên tục | Upsert theo khóa cửa sổ, changelog hoặc ghi snapshot có version; tránh append cùng một tổng nhiều lần |

### Trường hợp bản ghi cũ được sửa

Giả sử thanh toán `p-01` trước đây có số tiền 120000, sau đó được hiệu chỉnh còn 100000. Nếu hệ thống chỉ nhận thông báo “giá trị mới” và cộng 100000 vào `sum` đã có, tổng sẽ sai. Với trạng thái đã biết đóng góp cũ, một phép điều chỉnh có thể là:

\[
S_{\text{new}}=S_{\text{old}}-(120000,1)+(100000,1).
\]

Số giao dịch không đổi trong phép sửa này. Nếu sự kiện là **hoàn trả/hủy** một giao dịch trước đó, công thức và trạng thái hợp lệ phụ thuộc nghiệp vụ: có thể cần giảm `sum`, giảm `count` hoặc phản ánh hoàn tiền ở một báo cáo riêng. Với `MIN/MAX`, việc rút lại phần tử từng là giá trị cực trị thường đòi hỏi lưu thêm ứng viên hoặc tính lại; không thể luôn đảo phép merge từ mỗi giá trị tổng hợp tối giản.

Streaming vì vậy cần phân biệt **append-only events** với **changelog/update events** trước khi chọn trạng thái partial và thuật toán.

## 14. Tránh đếm trùng khi retry, replay và ghi sink

Giả sử partition A tính partial `(120000,1)`, đã gửi thành công nhưng chưa ghi checkpoint. Sau lỗi, worker gửi lại **cùng** partial. Nếu bộ merge cộng cả hai lần:

```text
(120000,1) + (120000,1) = (240000,2)   ← sai
```

Tính kết hợp giúp gộp các phần dữ liệu **khác nhau**, không làm cho thao tác cộng an toàn khi lặp lại. Một thiết kế bền vững có thể:

- Gắn mỗi partial với `(jobId, partitionId, batchId, version)` để nhận diện cùng đóng góp; ghi trạng thái cuối bằng upsert có kiểm soát.
- Dùng transaction/checkpoint phối hợp với tiến độ nguồn và sink khi công cụ hỗ trợ.
- Giữ danh sách event/transaction ID đã xử lý hoặc khóa duy nhất bền vững khi thật sự cần chống ghi trùng đầu vào.
- Với bảng tổng hợp là **snapshot hiện tại**, ghi `total = giá trị đã tính lại` theo khóa ổn định thay vì `total = total + phần vừa đọc` trong các lần retry không được bảo vệ.

Cần phân biệt:

| Hình thức ghi | Nếu retry cùng nội dung | Điều kiện an toàn |
|---|---|---|
| Append một partial mới | Có thể xuất hiện hai partial giống nhau | Dedup partial ID/commit protocol |
| `UPDATE total = total + delta` | Cộng trùng delta nếu chạy lại | Transaction/idempotency key chính xác |
| `UPSERT total = absoluteTotal` | Lặp cùng giá trị thường không đổi trạng thái | Version, cùng khóa, tổng tính đúng, tránh ghi đè bản mới bằng snapshot cũ |
| Changelog có update/retract | Cần áp dụng đúng thứ tự/version | Theo dõi state và idempotency của từng bản cập nhật |

Không tuyên bố **exactly-once end-to-end** chỉ vì stage local xử lý tuần tự hoặc Java Stream được duyệt một lần. Bảo đảm cuối cùng phụ thuộc phối hợp source, state store, checkpoint, giao thức ghi và cách xử lý lỗi.

## 15. Kiểm chứng kết quả: bất biến, đối soát và thử chia partition

Một cách kiểm chứng mạnh là dùng **oracle xử lý toàn bộ dữ liệu trong một bước** trên tập test nhỏ, rồi so với kết quả partial + merge trên nhiều cách chia dữ liệu.

### Các bất biến cần kiểm tra

1. **Bảo toàn giá trị:** với mỗi khóa `k`, `merged[k].sum` bằng tổng của các bản ghi hợp lệ thuộc khóa đó.
2. **Bảo toàn số lượng:** `merged[k].count` bằng số giao dịch được định nghĩa là hợp lệ, không phải tổng số dòng raw.
3. **Độc lập cách chia:** chia cùng một tập bản ghi thành 1, 2, 3, ... partition khác nhau vẫn cho kết quả như oracle.
4. **Phần tử đơn vị:** merge với `(0,0)` không thay kết quả. Một partition rỗng không được tạo ra nhóm giả.
5. **Tính kết hợp/giao hoán:** thử đổi thứ tự và cách nhóm partial đối với tổng/đếm chính xác; kết quả phải giữ nguyên.
6. **Không trộn phạm vi:** cùng `customerId` nhưng khác ngày, currency hoặc window không được cộng chung.
7. **Finalize đúng:** `average` chỉ chia sau merge, với `count > 0` và quy tắc làm tròn được xác nhận.
8. **Bảo toàn đường lỗi:** bản ghi sai không bị tính vào tổng; số lượng đọc/nhận/bị từ chối/bị lọc có thể đối soát theo ranh giới stage.

Ví dụ một đối soát ở bước validate và filter:

\[
\text{recordsRead}=\text{recordsRejected}+\text{recordsValid}
\]

Sau đó, với các bản ghi `recordsValid` được phân loại vào đúng một trạng thái:

\[
\text{recordsValid}=\text{recordsPaid}+\text{recordsOther}.
\]

Với ví dụ mục 3: `recordsRead = 6`, `recordsRejected = 0`, `recordsPaid = 5` và `recordsOther = 1`. Tổng các `count` của nhóm sau merge là **5**, không phải 6. Nếu trước đó có bước dedup, cần đếm riêng số bản ghi lặp và điều chỉnh ranh giới đối soát.

### Bảng ca kiểm thử tối thiểu

| Ca | Điều cần xác minh |
|---|---|
| Nguồn hoặc một partition rỗng | Trạng thái đơn vị không làm đổi số liệu; không có phép chia 0 |
| Một khách hàng trải trên nhiều partition | Merge đúng về cùng khóa |
| Hai khách hàng có cùng tổng tiền | Không gộp hai nhóm khác khóa |
| Hai partial có cùng `sum/count` nhưng dữ liệu nguồn khác nhau | Vẫn cộng cả hai; không loại bằng `UNION` |
| Nguồn có sự kiện `PENDING` | Không được tính vào `SUM/COUNT PAID` |
| Dữ liệu lặp lại `paymentId` giữa hai partition | Phải được phát hiện theo khóa giao dịch, không cộng trùng |
| Bản ghi cập nhật hoặc xóa | Không âm thầm cộng giá trị mới bên cạnh giá trị cũ |
| Số tiền lớn và count cực đại | Không mất độ chính xác, phát hiện overflow |
| Avg cục bộ của các partition có count khác nhau | Weighted average đúng; không lấy trung bình các avg |
| Distinct ID xuyên partition | Hợp tập đúng; không cộng distinct count |
| Timezone khác nhau hoặc event trễ | Khóa cửa sổ/ngày và kết quả cập nhật đúng |
| Retry sau khi sink đã ghi | Không nhân đôi tổng hoặc ghi đè dữ liệu mới bằng phiên bản cũ |
| Thay đổi số worker và cách phân vùng | Kết quả cuối khớp oracle |

Nên so **cả khóa, sum, count, average và dữ liệu lỗi**; chỉ so tổng tiền chung có thể bỏ lọt lỗi chuyển giá trị giữa hai khách hàng. Với `BigDecimal`, kiểm tra đồng nhất về giá trị số (`compareTo`) hoặc thêm quy tắc scale chuẩn hóa trước khi dùng `equals`, vì `1.0` và `1.00` có giá trị số bằng nhau nhưng `BigDecimal.equals` khác nhau về scale.

### Các chỉ số quan sát khi chạy

Ghi nhận `records_in`, `records_valid`, `records_filtered`, `distinct_keys_per_partition`, `partials_emitted`, `merge_operations`, `state_size`, `shuffle_bytes`, `aggregation_latency`, `retry_count` và `output_count`. Với stream, bổ sung `watermark_lag`, `late_event_count`, `retractions` và thời gian giữ state.

## 16. Khi nào partial aggregation có ích, khi nào không?

| Tình huống | Lựa chọn ban đầu | Lý do |
|---|---|---|
| Hàng triệu payment, vài nghìn khách hàng xuất hiện lặp lại | Partial `(sum,count)` rồi merge | Giảm mạnh số hàng phải shuffle/ghi trung gian |
| Một file nhỏ vừa RAM, vài chục dòng | Tổng hợp trực tiếp bằng `groupingBy` | Đơn giản hơn, không cần nhiều bước |
| Gần như mỗi record là một khóa khác nhau | Đo hiệu quả trước khi bật combiner lớn | Ít khả năng giảm bản ghi, tốn bộ nhớ map |
| Doanh thu theo ngày và khách hàng trong Kafka | Keyed/windowed partial state | Cần watermark, đến muộn, replay và upsert |
| Count distinct chính xác qua nhiều shard | Merge set hoặc phân vùng theo ID | Cộng các distinct count cục bộ sẽ sai |
| Percentile xấp xỉ trên luồng lớn | Mergeable sketch có sai số được chấp thuận | Không giữ hết dữ liệu nhưng không trả exact |
| Top K khách hàng theo tổng doanh thu | Merge tổng theo khách trước, rồi top K | Local top K payment không đại diện cho top K khách hàng |
| Cơ sở dữ liệu đã có optimizer partial aggregate | Kiểm tra execution plan và đo | Có thể không cần tạo pipeline chia/merge thủ công |

Khi quyết định, hãy so tổng chi phí **parse, lưu trạng thái, shuffle, merge, spill, checkpoint, sink và vận hành**. Một phép partial aggregation có thể giảm network nhưng tăng CPU hoặc độ phức tạp khôi phục; chỉ tối ưu sau khi có bằng chứng đúng và số liệu vận hành.

## 17. Quy trình thiết kế tổng hợp từng phần

1. **Chốt đầu ra nghiệp vụ:** đối tượng nhóm, phạm vi, đơn vị đo, số liệu cần xuất và độ mới.
2. **Định nghĩa khóa và eligibility:** chuẩn hóa `customerId`, currency, ngày/window; validate và chọn đúng các bản ghi `PAID`.
3. **Chọn trạng thái partial đủ thông tin:** `SUM → sum`, `AVG → (sum,count)`, distinct exact → set; không chỉ giữ kết quả đã làm tròn.
4. **Định nghĩa phần tử đơn vị và phép merge:** kiểm tra tính kết hợp, giao hoán khi cần, kiểu số và điều kiện rỗng.
5. **Chia dữ liệu hợp lệ:** theo file, chunk, partition hay keyed window; nêu rõ bảo đảm không chồng lặp hoặc cơ chế dedup.
6. **Quyết định mức độ gộp cục bộ:** số khóa, lượng RAM, spill, network, skew và cách merge nhiều cấp.
7. **Thiết kế state và khôi phục:** checkpoint, version, watermark, TTL, retraction/update, idempotency partial và sink.
8. **Finalize và kiểm chứng:** tính trung bình/làm tròn đúng lúc, so với oracle một bước trên nhiều cách chia, thử lỗi/replay và đối soát theo nhóm.

Thiết kế tốt phải mô tả được **mỗi partial đại diện cho những bản ghi nào**, **merge xử lý trùng và thời gian thế nào**, **những gì được lưu trong state**, và **đầu ra được kiểm chứng ra sao**.

## 18. Bài tập vận dụng

**Bài 1 — Tính tay và kiểm tra AVG.** Partition A có các khoản `[20, 30]` của khách X; partition B có `[100]` của X. Hãy tính `(sum,count)` mỗi partition, kết quả merge và trung bình chính xác. So với trung bình của hai trung bình cục bộ. Giải thích vì sao hai kết quả khác nhau.

**Bài 2 — Code Java Collections/Stream API.** Mở rộng `PartialAggregationExample` thành tổng theo `(customerId, businessDate)`. Thêm event trễ gần nửa đêm UTC, chuyển sang ngày `Asia/Ho_Chi_Minh` theo hợp đồng và xác minh các partial cùng ngày mới được merge.

**Bài 3 — Distinct xuyên partition.** Partition A có `{p-01, p-02}`, partition B có `{p-02, p-03}`. Vì sao tổng hai `COUNT(DISTINCT)` cục bộ sai? Viết trạng thái `Set<String>` merge bằng hợp tập để cho kết quả exact; ước lượng bộ nhớ khi số lượng ID tăng lên 100 triệu.

**Bài 4 — Retry và idempotency.** Worker tính partial theo `(partitionId,batchId)` rồi ghi vào sink, nhưng timeout xảy ra sau khi sink đã nhận. Hãy mô tả cách gán ID, version, checkpoint và thao tác upsert để retry không cộng hai lần; minh họa trường hợp nguy hiểm nếu chỉ dùng `total = total + delta`.

**Bài 5 — So sánh batch, streaming, phân tán.** Thiết kế thống kê số giao dịch và doanh thu theo khách hàng cho một cửa sổ 1 giờ, có event trễ 20 phút và một bản ghi hoàn tiền sau khi tổng đã phát. Chỉ ra state cần giữ, watermark, cách retract/update, khóa sink và phép kiểm chứng trước/sau replay.

**Bài 6 — Chứng minh mergeable.** Với `MIN`, `MAX`, `SUM`, `AVG`, median và top K, hãy nêu trạng thái partial, phần tử đơn vị (nếu có), phép merge và các giả định để kết quả giống với tính toán một lần. Đặc biệt phân biệt **top K trên từng event** với **top K khách hàng theo tổng nhóm**.

### Ghi nhớ

**Tổng hợp từng phần chỉ đúng khi trạng thái tạm có đủ thông tin và phép hợp nhất bảo toàn ngữ nghĩa.** `SUM/COUNT` cộng được, `MIN/MAX` lấy cực trị, còn `AVG` phải gộp `(sum,count)` rồi mới chia. Hãy chuẩn hóa khóa, lọc và loại trùng đúng trước khi nhóm; giữ cùng phạm vi thời gian/đơn vị; và bảo vệ partial khỏi retry gây cộng lặp. Khi có các điều kiện đó, partial aggregation giúp giảm dữ liệu trung gian, hỗ trợ xử lý theo lô, streaming theo cửa sổ và hợp nhất nhiều worker mà vẫn kiểm chứng được kết quả.
