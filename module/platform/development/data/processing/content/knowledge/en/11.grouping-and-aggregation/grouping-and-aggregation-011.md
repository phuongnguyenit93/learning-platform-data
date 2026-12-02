# Kiểm soát độ lớn của nhóm và số lượng khóa

## 1. Vì sao phép nhóm có thể trở thành nút thắt của pipeline?

Trong module **DATA_PROCESSING**, dữ liệu từ collection, tệp, truy vấn hoặc nguồn sự kiện thường được chuẩn hóa, lọc, biến đổi, **gom nhóm (grouping)** và **tổng hợp (aggregation)** bằng Java Collections, Stream API hoặc các hệ thống xử lý batch/streaming phân tán. Nhóm theo khách hàng, sản phẩm, khu vực, trạng thái hoặc cửa sổ thời gian giúp biến nhiều bản ghi thành kết quả có ý nghĩa. Nhưng nếu không kiểm soát kích thước từng nhóm và tổng số nhóm, phép nhóm có thể tiêu tốn quá nhiều RAM, làm chậm một partition, kéo dài checkpoint hoặc gây mất cân đối tài nguyên.

Hai câu hỏi phải được tách biệt:

1. **Một nhóm lớn tới đâu?** Ví dụ một khách hàng tạo ra hàng triệu giao dịch; một khóa “UNKNOWN” nhận phần lớn sự kiện.
2. **Có bao nhiêu khóa nhóm khác nhau?** Ví dụ nhóm theo `eventId` gần như tạo một nhóm mới cho mỗi sự kiện.

Cả hai đều có thể gây vấn đề, nhưng **nguyên nhân và cách giải quyết khác nhau**. Một nhóm rất lớn gây *hot key* hoặc *data skew*, còn quá nhiều nhóm gây *high cardinality*, khiến bảng trạng thái, map, chỉ mục và số lượng kết quả tăng mạnh.

### 1.1. Ví dụ xuyên suốt

Giả sử pipeline đọc chín thanh toán hợp lệ, mỗi sự kiện có `eventId` duy nhất và đơn vị là USD:

| Bản ghi | customerId | amount (USD) | Ghi chú |
| --- | --- | ---: | --- |
| e-1 | A | 10.00 | Khách A |
| e-2 | A | 20.00 | Khách A |
| e-3 | A | 5.00 | Khách A |
| e-4 | A | 15.00 | Khách A |
| e-5 | A | 3.00 | Khách A |
| e-6 | A | 2.00 | Khách A |
| e-7 | B | 7.00 | Khách B |
| e-8 | B | 8.00 | Khách B |
| e-9 | C | 30.00 | Khách C |

Khi nhóm theo `(customerId, currency)`, kết quả là:

| Khóa | Kích thước nhóm | Tổng tiền |
| --- | ---: | ---: |
| (A, USD) | 6 | 55.00 |
| (B, USD) | 2 | 15.00 |
| (C, USD) | 1 | 30.00 |
| **Toàn bộ** | **9** | **100.00** |

Ta có **N = 9 bản ghi**, **K = 3 khóa**; kích thước nhóm lớn nhất là **6** và nhóm A chiếm **6/9 ≈ 66,7%**. Nếu chỉ nhìn số lượng khóa, K=3 có vẻ nhỏ. Nhưng nếu một worker xử lý toàn bộ nhóm A, có thể xảy ra mất cân bằng tải. Ngược lại, nếu mỗi sự kiện có một `customerId` khác nhau thì K≈N; không có nhóm lớn, nhưng cần giữ gần N trạng thái.

Bài học này giải thích cách **đo, giới hạn, phân phối lại và kiểm chứng** nhóm trong cả batch, streaming và xử lý phân tán.

### 1.2. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt số bản ghi `N`, số khóa `K`, kích thước nhóm `n(k)`, skew, hot key và high cardinality.
- Chọn `groupingBy`, `toMap`, `reducing`, `counting` hoặc bộ tích lũy tùy nhu cầu dữ liệu.
- Hiểu vì sao `Map<Key, List<Row>>` có nguy cơ tăng theo N, còn tổng hợp cộng dồn có thể chỉ lưu trạng thái theo K.
- Áp dụng giới hạn khóa, giới hạn kích thước nhóm, phân trang, spill/shuffle, pre-aggregation, top-K hoặc thuật toán xấp xỉ theo hợp đồng.
- Nhận biết ảnh hưởng của partition skew, cửa sổ thời gian, TTL, late events, checkpoint, backpressure và retry.
- Xây dựng phép đo và test kiểm chứng rằng việc kiểm soát tài nguyên không âm thầm thay đổi tổng hợp nghiệp vụ.

## 2. Định nghĩa và các thước đo cốt lõi

Cho tập bản ghi hợp lệ sau bước parse, normalize và dedup theo hợp đồng. Gọi `key(record)` là khóa nhóm của một bản ghi.

- **N**: tổng số bản ghi được đưa vào bước nhóm trong một phạm vi đã xác định.
- **K**: số giá trị khóa nhóm khác nhau trong phạm vi đó.
- **n(k)**: số bản ghi thuộc khóa `k`.
- **maxGroupSize**: `max(n(k))`, kích thước lớn nhất của một nhóm.
- **meanGroupSize**: `N/K` khi K>0, trung bình số bản ghi mỗi nhóm.
- **hot-key fraction**: `maxGroupSize/N` khi N>0, tỷ lệ lưu lượng của nhóm lớn nhất.
- **cardinality ratio**: `K/N` khi N>0, tỷ lệ khóa khác nhau so với số bản ghi.

Nếu mỗi bản ghi được gán **đúng một nhóm**, bất biến cơ bản là:

\[
\sum_{k \in Keys} n(k)=N.
\]

Với ví dụ: `6+2+1=9`, `N/K=3`, `K/N=1/3`. Khi không có bản ghi hoặc không có khóa, **không được chia cho 0**; nên định nghĩa metric là `0`, `null` hay “không áp dụng” theo hợp đồng báo cáo.

| Hiện tượng | Dấu hiệu | Rủi ro chính |
| --- | --- | --- |
| **Nhóm rất lớn** | `maxGroupSize` cao, top key chiếm phần lớn N | Một partition/worker xử lý nhiều dữ liệu hơn phần còn lại |
| **Rất nhiều khóa** | K gần N, nhiều nhóm chỉ có một bản ghi | Map/state và metadata lớn, số lượng đầu ra cao |
| **Nhóm dữ liệu lớn** | Một khóa chứa danh sách, chuỗi hoặc payload đặc biệt lớn | RAM và chi phí tuần tự hóa tăng, dù `n(k)` không quá cao |
| **Skew giữa partition** | Một vài worker có lag, CPU hoặc state lớn | Thời gian xử lý hoàn tất bị kéo dài bởi worker chậm |
| **Cardinality tăng theo thời gian** | `activeKeys` tăng không giảm | State store, checkpoint và thời gian phục hồi tăng |
| **Nhóm quá rộng do dữ liệu bẩn** | Nhiều bản ghi về khóa `UNKNOWN` | Mất ý nghĩa báo cáo và tạo hot key giả |

**Độ lớn nhóm có nhiều nghĩa.** `n(k)` là số lượng bản ghi; **bytes của nhóm** còn phụ thuộc kích thước mỗi record, và **chi phí tính toán** có thể phụ thuộc loại phép tổng hợp. Một nhóm gồm một triệu số có thể tổng hợp bằng một `BigDecimal` cộng dồn, nhưng việc giữ nguyên một triệu bản ghi để sort/median sẽ cần cách xử lý khác.

### 2.1. Phải xác định phạm vi thống kê

Cùng một trường `customerId`, số khóa K khác nhau tùy phạm vi:

- Toàn bộ dữ liệu lịch sử.
- Một batch hoặc tệp.
- Một ngày nghiệp vụ.
- Một cửa sổ event time 5 phút.
- Toàn bộ state còn sống tại một thời điểm.
- Một partition riêng lẻ.

Không so `K` của một cửa sổ 5 phút với `K` của cả tháng rồi kết luận pipeline tăng cardinality bất thường. Dashboard phải gắn metric với **thời gian, nguồn, schemaVersion, normalizationPolicyVersion và phạm vi cửa sổ/partition**.

## 3. Vì sao lựa chọn khóa quyết định chi phí nhóm?

Phép nhóm trong Java `Collectors.groupingBy` dùng `equals/hashCode` của khóa khi lưu vào map theo mặc định. Trong hệ thống phân tán, khóa cũng thường được dùng để hash/partition và định tuyến state.

### 3.1. Khóa có cardinality thấp, cao và không ổn định

| Khóa nhóm | Cardinality thường gặp | Điểm cần chú ý |
| --- | --- | --- |
| `currency` | Tương đối thấp | Phù hợp báo cáo theo tiền tệ nhưng có thể tạo vài hot key |
| `countryCode` | Tương đối thấp | Khóa sai hoặc null có thể dồn vào một nhóm |
| `customerId` | Có thể rất cao | State tăng cùng số khách hàng duy nhất |
| `(customerId, currency)` | Có thể cao hơn `customerId` | Cần tránh cộng khác loại tiền, nhưng tạo thêm nhóm |
| `(customerId, windowStart)` | Tăng theo số cửa sổ đang sống | Phụ thuộc TTL, lateness và số window |
| `eventId` duy nhất | Gần bằng N | Nhóm gần như không giảm số dòng |
| `payload` hoặc văn bản không giới hạn | Rất cao và khóa lớn | Tốn RAM/hash/serialize, có thể gây lạm dụng tài nguyên |

Cardinality **không tự nói lên đúng/sai**. Nhóm theo `eventId` có thể đúng nếu mục tiêu là kiểm tra duplicate, nhưng rất không phù hợp nếu mục tiêu là tổng doanh thu theo khu vực. Cần chọn khóa theo ý nghĩa nghiệp vụ, rồi đánh giá chi phí và công nghệ thích hợp.

### 3.2. Chuẩn hóa khóa trước khi group

Nếu `customerId` được biểu diễn bằng Unicode NFC ở nguồn A và NFD ở nguồn B, Java có thể coi hai chuỗi nhìn giống nhau là hai khóa khác nhau. Tương tự, `"usd"` và `"USD"` có thể tách nhóm.

Cần có quy tắc theo từng trường:

1. Parse đúng schema, encoding và kiểu.
2. Chuẩn hóa ID, timestamp và currency **đúng theo hợp đồng**.
3. Kiểm tra ràng buộc null, độ dài và miền giá trị.
4. Phát hiện collision nếu hai khóa gốc khác nhau được chuẩn hóa thành một khóa.
5. Chỉ sau đó tạo `GroupKey` và đưa vào group/dedup/partition.

Không tự động bỏ dấu hoặc lower-case mọi ID: thay đổi quy tắc canonicalization có thể gộp hai thực thể hợp lệ trước đây riêng biệt.

### 3.3. Không lạm dụng nhóm UNKNOWN

Một số pipeline thay mọi `customerId == null` bằng `"UNKNOWN"`. Nếu nguồn bị lỗi làm 40% dữ liệu thiếu ID, tất cả rơi vào một nhóm vừa **làm sai ý nghĩa báo cáo** vừa tạo hot key. Nên có nhánh lỗi dữ liệu/quarantine hoặc phân nhóm riêng với định nghĩa rõ ràng; nếu cần thống kê tỷ lệ thiếu ID, hãy tính như một metric riêng thay vì giả định “UNKNOWN” là một khách hàng thật.

## 4. `groupingBy` có thể giữ toàn bộ bản ghi

Cách viết phổ biến:

~~~java
Map<GroupKey, List<Payment>> byGroup = payments.stream()
    .collect(Collectors.groupingBy(
        p -> new GroupKey(p.customerId(), p.currency())
    ));
~~~

Đoạn trích giả định `payments`, `GroupKey` và `Payment` đã được định nghĩa. `groupingBy(classifier)` dùng downstream collector mặc định là `toList()`: mỗi nhóm giữ **danh sách các bản ghi**.

Điều này hữu ích khi thực sự cần duyệt lại toàn bộ thành viên nhóm, nhưng nếu chỉ cần `COUNT`, `SUM`, `MIN`, `MAX`, việc giữ danh sách sẽ lãng phí bộ nhớ.

| Cách xử lý | Trạng thái tối thiểu | Bộ nhớ bổ sung điển hình |
| --- | --- | --- |
| `groupingBy(key)` mặc định | `Map<Key, List<Row>>` | O(K + N) phần tử tham chiếu, chưa tính dữ liệu nguồn |
| `groupingBy(key, counting())` | Số đếm mỗi key | O(K) |
| `groupingBy(key, reducing(...))` | Một giá trị tích lũy mỗi key | O(K) |
| `toMap(key, summary, merge)` | Một `Summary` mỗi key | O(K) |
| `sorted()` toàn bộ trước khi group | Phần tử phải sắp xếp | Thường cần xử lý/giữ nhiều dữ liệu hơn |
| Group lên hệ cơ sở dữ liệu | Trạng thái nằm ở DB | Dời chi phí sang DB; vẫn cần chỉ mục, sort/hash và giới hạn |
| Windowed aggregation | State mỗi key-window còn sống | O(K_active_windows), phụ thuộc cửa sổ và TTL |

Ký hiệu O(K) nói về số phần tử trạng thái, **không khẳng định bộ nhớ thực là nhỏ**. Nếu K là 10 triệu, map 10 triệu khóa có thể vượt giới hạn bộ nhớ dù mỗi nhóm chỉ giữ một bộ đếm. Trong Java, map còn có overhead hash table, object, key String và collector; đừng tính dung lượng đơn thuần bằng số chữ số của `long`.

### 4.1. Dùng downstream collector khi chỉ cần thống kê

~~~java
import java.util.Map;
import java.util.stream.Collectors;

// Đếm số phần tử theo một khóa đã được chuẩn hóa.
Map<String, Long> counts = payments.stream()
    .collect(Collectors.groupingBy(
        Payment::customerId,
        Collectors.counting()
    ));
~~~

`Collectors.counting()` chỉ giữ số lượng, không giữ danh sách bản ghi của từng nhóm; tuy vậy bản thân `payments` nếu là `List` lớn thì đã tiêu thụ RAM trước đó. Muốn đọc dữ liệu lớn mà không tải toàn bộ vào RAM, phải kết hợp với **đầu vào dạng cursor/iterator/stream từ nguồn** và tiến trình ghi kết quả có giới hạn.

Nếu chỉ cần chọn 1 giá trị cho mỗi nhóm, hãy cân nhắc downstream `reducing`, `maxBy` hoặc `toMap` với hàm hợp nhất thay vì `List` rồi chọn.

## 5. Ví dụ Java 17: tổng hợp SUM và COUNT chỉ giữ O(K) trạng thái

Bài toán: tính **số thanh toán** và **tổng số tiền theo khách hàng/currency** trong tập chín bản ghi ở mục 1. Dữ liệu đã được xác thực và khử trùng lặp theo `eventId`.

Chọn `BigDecimal` thay vì `double` để xử lý tiền; không cộng trực tiếp các currency khác nhau.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class CompactGroupingExample {

    record Payment(
        String eventId,
        String customerId,
        BigDecimal amount,
        String currency,
        Instant eventTime
    ) {}

    record GroupKey(String customerId, String currency) {}

    record Summary(long count, BigDecimal total) {
        Summary combine(Summary other) {
            return new Summary(
                Math.addExact(count, other.count()),
                total.add(other.total())
            );
        }
    }

    static GroupKey groupKey(Payment payment) {
        Objects.requireNonNull(payment, "payment");
        String customer = Objects.requireNonNull(
            payment.customerId(), "customerId");
        String currency = Objects.requireNonNull(
            payment.currency(), "currency");
        if (customer.isBlank() || currency.isBlank()) {
            throw new IllegalArgumentException("Blank grouping key");
        }
        return new GroupKey(customer, currency);
    }

    static Map<GroupKey, Summary> aggregate(List<Payment> rows) {
        return rows.stream()
            .collect(Collectors.toMap(
                CompactGroupingExample::groupKey,
                p -> new Summary(1L, p.amount()),
                Summary::combine
            ));
    }

    public static void main(String[] args) {
        Instant time = Instant.parse("2026-11-29T00:00:00Z");
        List<Payment> rows = List.of(
            new Payment("e-1", "A", new BigDecimal("10.00"), "USD", time),
            new Payment("e-2", "A", new BigDecimal("20.00"), "USD", time),
            new Payment("e-3", "A", new BigDecimal("5.00"),  "USD", time),
            new Payment("e-4", "A", new BigDecimal("15.00"), "USD", time),
            new Payment("e-5", "A", new BigDecimal("3.00"),  "USD", time),
            new Payment("e-6", "A", new BigDecimal("2.00"),  "USD", time),
            new Payment("e-7", "B", new BigDecimal("7.00"),  "USD", time),
            new Payment("e-8", "B", new BigDecimal("8.00"),  "USD", time),
            new Payment("e-9", "C", new BigDecimal("30.00"), "USD", time)
        );

        Map<GroupKey, Summary> totals = aggregate(rows);
        System.out.println(totals.size()); // 3
        System.out.println(totals.get(new GroupKey("A", "USD")));
        // Summary[count=6, total=55.00]
        System.out.println(totals.get(new GroupKey("B", "USD")));
        // Summary[count=2, total=15.00]
        System.out.println(totals.get(new GroupKey("C", "USD")));
        // Summary[count=1, total=30.00]

        long inputCount = rows.size();
        long groupedCount = totals.values().stream()
            .mapToLong(Summary::count).sum();
        BigDecimal grandTotal = totals.values().stream()
            .map(Summary::total)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.println(inputCount == groupedCount); // true
        System.out.println(grandTotal); // 100.00
    }
}
~~~

### 5.1. Ý nghĩa của mã

- `GroupKey` là `record` chứa cả khách hàng và currency; `equals/hashCode` dùng các thành phần khóa, tránh cộng USD và EUR vào cùng nhóm.
- `Collectors.toMap` tạo **một `Summary` cho mỗi khóa**. Khi khóa lặp lại, `Summary::combine` cộng `count` và `total`.
- `Math.addExact` phát hiện tràn `long` ở bộ đếm; `BigDecimal` giữ phép cộng thập phân chính xác theo giá trị.
- Việc giữ một summary per key giúp tránh lưu `List<Payment>` trong mỗi nhóm.
- `totals` là map không cam kết thứ tự hiển thị; nếu cần sort theo doanh thu hoặc tên khách hàng, phải có một bước sắp xếp riêng.
- Hàm `aggregate` giả định amount không null và dữ liệu đã validate; sản xuất nên kiểm tra miền giá trị và schema trong lớp ingestion.

**Giới hạn quan trọng:** phép tổng hợp này vẫn có bộ nhớ phụ thuộc vào K. Với một triệu khóa khách hàng, `totals` có thể chứa một triệu `Summary`. Nếu yêu cầu không vượt ngân sách RAM, cần thêm giới hạn/cơ chế chuyển dữ liệu sang disk hoặc state store, không chỉ đổi `groupingBy` thành `toMap`.

### 5.2. Vì sao không tính trung bình bằng “trung bình của các trung bình”?

Giả sử một partition có nhóm A gồm 2 thanh toán trung bình 10, partition khác có 8 thanh toán trung bình 20. Trung bình chung không phải `(10+20)/2 = 15`, mà là:

\[
\overline{x}=\frac{2 \times 10 + 8 \times 20}{2+8}=18.
\]

Vì vậy, khi tổng hợp phân tán, hãy giữ **`count` và `sum`** rồi mới chia ở bước cuối. Khi chia `BigDecimal`, cần cung cấp scale và `RoundingMode` theo hợp đồng; một phép chia không chia hết có thể ném `ArithmeticException` nếu không chỉ rõ cách làm tròn.

## 6. Phân biệt giới hạn cứng, cảnh báo và thay đổi ý nghĩa kết quả

Có hai nhóm giải pháp rất khác nhau:

1. **Bảo vệ tài nguyên**: cảnh báo, dừng batch, pause input, spill ra đĩa hoặc scale/split công việc để **giữ nguyên độ chính xác**.
2. **Thay đổi dữ liệu được tính**: lấy mẫu, chỉ giữ top-K, cap số record được chấp nhận, gộp nhóm vào “OTHER” hoặc xấp xỉ. Các cách này **thay đổi câu hỏi nghiệp vụ**, cần được phép và dán nhãn kết quả.

Ví dụ: “tối đa 1.000 khách hàng” là giới hạn hệ thống, nhưng **bỏ khách hàng thứ 1.001** không giúp báo cáo doanh thu đúng; đó là mất tiền trong báo cáo. Muốn bảo vệ RAM mà vẫn đúng, phải chuyển sang aggregation bên database, disk-backed state hoặc chia partition.

| Tình huống | Cách phản ứng phù hợp | Có giữ kết quả chính xác? |
| --- | --- | --- |
| K gần ngưỡng RAM, nhưng cần đủ mọi khách | Dừng/giảm tải, chia batch, external aggregation hoặc state store | Có thể, nếu thiết kế đầy đủ |
| Một nhóm lớn quá tải một worker | Hai giai đoạn local partial + global merge hoặc salting có kiểm soát | Có với phép gộp kết hợp được |
| Dashboard chỉ cần 20 nhóm doanh thu lớn nhất | Tính đủ rồi lấy top-20, hoặc thuật toán exact với hạ tầng phù hợp | Có nếu tính đầy đủ trước khi chọn |
| Dashboard chấp nhận ước lượng khách duy nhất | HyperLogLog hoặc sketch được công bố độ sai số | Không, kết quả là ước lượng |
| Có nguy cơ dữ liệu bị gửi sai làm bùng nổ số khóa | Quarantine/circuit breaker theo chính sách, cảnh báo producer | Không nên xuất báo cáo hoàn chỉnh từ tập bị chặn |
| Chỉ lấy 100 bản ghi đầu mỗi nhóm | Báo cáo phải nói rõ đây là sample/limit, không phải tổng của nhóm | Không giữ đầy đủ |

**Nguyên tắc:** không tự đánh dấu batch `COMPLETED` hoặc phát báo cáo “tổng đầy đủ” sau khi cắt nhóm vì giới hạn tài nguyên.

## 7. Ví dụ Java: giới hạn an toàn và dừng trước khi xuất kết quả sai

Một cách đơn giản để minh họa **bảo vệ ngân sách** là từ chối hoàn tất phép tổng hợp khi số khóa hoặc số bản ghi trên một khóa vượt ngưỡng. Phương thức dưới đây đọc một `Iterable` tuần tự; nếu vượt ngưỡng, nó ném ngoại lệ và **không trả về map kết quả một phần**.

Ngưỡng ở đây là **quy tắc vận hành giả định** để minh họa, không phải chuẩn mặc định của Java.

~~~java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.Map;

public class BoundedGroupingExample {

    record Payment(String customerId, String currency,
                   BigDecimal amount) {}

    record GroupKey(String customerId, String currency) {}

    record Summary(long count, BigDecimal total) {
        Summary plus(BigDecimal amount) {
            return new Summary(
                Math.addExact(count, 1L),
                total.add(amount)
            );
        }
    }

    static Map<GroupKey, Summary> aggregateWithLimits(
            Iterable<Payment> source,
            int maxKeys,
            long maxRowsPerGroup) {
        if (maxKeys < 1 || maxRowsPerGroup < 1) {
            throw new IllegalArgumentException("Limits must be positive");
        }

        Map<GroupKey, Summary> state = new HashMap<>();
        for (Payment payment : source) {
            GroupKey key = new GroupKey(
                payment.customerId(), payment.currency());
            Summary before = state.get(key);

            if (before == null && state.size() >= maxKeys) {
                throw new IllegalStateException(
                    "KEY_LIMIT_EXCEEDED: " + maxKeys
                );
            }
            if (before != null && before.count() >= maxRowsPerGroup) {
                throw new IllegalStateException(
                    "GROUP_LIMIT_EXCEEDED: " + key
                );
            }

            Summary next = before == null
                ? new Summary(1L, payment.amount())
                : before.plus(payment.amount());
            state.put(key, next);
        }
        return Map.copyOf(state);
    }
}
~~~

Ví dụ:

- Với dữ liệu 9 thanh toán ở mục 1, `maxKeys = 3` và `maxRowsPerGroup = 6` cho phép hoàn tất.
- Nếu `maxKeys = 2`, bản ghi đầu của khách C làm vượt ngưỡng khóa.
- Nếu `maxRowsPerGroup = 5`, bản ghi thứ sáu của khách A làm vượt ngưỡng độ lớn nhóm.

Trong production, cần đưa lỗi vượt ngân sách vào quy trình xử lý rõ ràng: ngừng công bố kết quả batch, ghi metric, giữ vị trí nguồn để có thể chạy lại, giảm tốc đầu vào, tăng ngân sách hoặc chuyển sang giải pháp lưu trữ/aggregate có khả năng mở rộng. **Không coi bản ghi vượt ngưỡng là sai nghiệp vụ chỉ vì máy hiện thiếu RAM.**

Mã ví dụ giả định các `Payment` đã được kiểm tra null, currency và amount từ tầng trước. Một `Iterable` có thể đọc từng phần từ nguồn, nhưng map state vẫn tăng theo số khóa tới giới hạn. `Map.copyOf` bảo vệ cấu trúc map kết quả khỏi sửa đổi ngoài ý muốn, không biến dữ liệu thành sink bền vững.

### 7.1. Bảo vệ chính xác hơn bằng ngân sách byte

`maxKeys` và `maxRowsPerGroup` là giới hạn logic, **không tương đương giới hạn chính xác số byte**. Hai khóa có độ dài chuỗi khác nhau và hai summary khác kiểu có thể dùng lượng RAM khác nhau.

Nếu hệ thống thực sự cần tránh OOM, hãy cân nhắc thêm:

- Giới hạn độ dài khóa và kích thước payload từ ingress.
- Giới hạn số phần tử trong buffer, số window đồng thời và số request đang xử lý.
- Theo dõi **heap**, GC, memory pool, RSS và kích thước state store thay vì suy đoán từ số key.
- Dùng stream/chunk/spill hoặc state store lưu ra disk.
- Chừa khoảng an toàn cho Java runtime, deserialization, batch output và các luồng khác; không đặt ngưỡng sát dung lượng máy.

## 8. Cách giảm bộ nhớ mà không làm mất độ chính xác

### 8.1. Tổng hợp tăng dần thay vì tạo danh sách nhóm

Nếu chỉ cần `count`, `sum`, `min`, `max`, hãy cập nhật summary trong khi đọc:

~~~text
for mỗi bản ghi:
    validate và tạo group key
    state[key].count += 1
    state[key].sum += amount
khi tập đầu vào kết thúc:
    phát summary của từng key
~~~

Đây là chiến lược chung của ví dụ Java. Nó giảm nhu cầu giữ `List<Row>` cho từng nhóm, nhưng vẫn cần xử lý ngân sách khi số key lớn. Với `AVG`, giữ `sum + count`. Với `MIN/MAX`, giữ ứng viên và tie-breaker khi dữ liệu bằng nhau.

### 8.2. Đọc theo lô và tổng hợp nhiều giai đoạn

Một job batch có thể đọc 100.000 dòng mỗi lần, tạo **partial aggregates** cho từng khóa, ghi các partial ra disk/sink trung gian rồi tiếp tục. Sau đó gộp những partial cùng khóa. Cách này tránh giữ mọi bản ghi nguồn cùng lúc, nhưng **partial map của mỗi lô vẫn có thể rất lớn** nếu mỗi bản ghi là một khóa mới.

Nếu cần giữ tính chính xác với cardinality rất cao:

- Hash partition dữ liệu theo khóa thành nhiều phân vùng có giới hạn.
- Tổng hợp từng partition, lưu kết quả tạm vào disk hoặc database có chỉ mục.
- Gộp kết quả của cùng key theo phép toán phù hợp.
- Có manifest/checkpoint cho các partition đã hoàn tất; retry không tạo partial trùng.
- Đối soát tổng count và sum ở mọi cấp.

**Điều kiện quan trọng:** phép tổng hợp phải có cách kết hợp partial đúng. `sum`, `count`, `min`, `max` là những ví dụ phù hợp. Phép tính median chính xác hoặc danh sách đã sắp xếp toàn nhóm thường cần cấu trúc thuật toán hoặc chi phí lưu trữ khác; không thể đơn giản lấy “median của các median”.

### 8.3. SQL GROUP BY hoặc hệ thống lưu trữ ngoài bộ nhớ

Một hệ cơ sở dữ liệu có thể thực hiện:

~~~sql
SELECT customer_id, currency,
       COUNT(*) AS payment_count,
       SUM(amount) AS total_amount
FROM payments
WHERE event_time >= :from_time
  AND event_time < :to_time
GROUP BY customer_id, currency;
~~~

Đẩy aggregation xuống database có thể tránh kéo toàn bộ hàng về Java. Nhưng database vẫn phải dùng bộ nhớ/temp disk, có thể bị skew và cần hạn mức tài nguyên; nó **chuyển nơi xử lý** chứ không loại bỏ chi phí.

Với dữ liệu rất lớn, có thể dùng external sort, hash aggregation có spill, distributed shuffle, disk-backed map/state hoặc lưu partial vào bảng được phân vùng. Chọn phương án theo workload, tính đúng đắn và hạ tầng chứ không phải chỉ dựa vào tên API.

### 8.4. Điều chỉnh cấp độ nhóm

Nếu người dùng chỉ cần báo cáo theo quốc gia, nhóm theo `countryCode` thay vì `customerId` sẽ giảm K. Nhưng đây là **thay đổi độ chi tiết kết quả**, không đơn thuần là tối ưu hiệu năng.

Một báo cáo “doanh thu theo quốc gia” có thể tổng hợp từ báo cáo “doanh thu theo khách hàng” nếu giữ đủ currency và metadata. Không được tùy tiện gộp khách hàng khác nhau thành một khách hàng “OTHER” rồi vẫn gọi là doanh thu theo từng khách hàng.

## 9. Hot key và data skew trong xử lý phân tán

Nếu dữ liệu được phân theo `hash(groupKey)`, mọi bản ghi của một key thường tới cùng partition/operator. Một key nhận 60% dữ liệu có thể làm một worker quá tải, dù các worker khác còn rảnh.

### 9.1. Cách phát hiện skew

Ngoài tổng số khóa K, cần quan sát:

- `maxGroupSize`, kích thước nhóm `p50/p95/p99` nếu có thể đo.
- Top key theo số bản ghi hoặc bytes, với kiểm soát quyền hiển thị định danh.
- Số bản ghi và bytes mỗi partition; chênh lệch lớn nhất/nhỏ nhất hoặc lớn nhất/trung bình.
- CPU, GC, bộ nhớ, thời gian xử lý, `consumer lag`, queue depth theo worker.
- Thời gian của partition chậm nhất và tổng thời gian job hoàn tất.
- Tăng đột biến số bản ghi có khóa null, empty hoặc `UNKNOWN`.

Tỷ lệ 66,7% cho nhóm A ở ví dụ nhỏ chỉ mô tả phân phối mẫu, không phải ngưỡng cảnh báo mặc định. Ngưỡng thực tế phải dựa vào tải, ngân sách và baseline production.

### 9.2. Hai giai đoạn tổng hợp

Với phép `SUM/COUNT` có thể gộp partial, một cách phân tải là:

~~~mermaid
flowchart LR
    A["Input record"] --> B["Chọn groupKey"]
    B --> C["Salt ổn định / chia subkey"]
    C --> D["Tổng hợp cục bộ theo (key, salt)"]
    D --> E["Partial: sum + count"]
    E --> F["Gộp partial theo key gốc"]
    F --> G["Summary chính xác"]
~~~

Thay vì đổ mọi record nhóm A vào một operator, có thể phân nhóm A thành `(A,0)`, `(A,1)`, ... `(A,p-1)` dựa trên một salt được định nghĩa ổn định; mỗi nhóm phụ tính partial, sau đó gộp về A.

Ví dụ chọn salt:

~~~java
int salt = Math.floorMod(eventId.hashCode(), 8);
~~~

Việc dùng `eventId` ổn định giúp một sự kiện bị phát lại có cùng subkey. Nhưng **salting không tự khử trùng lặp**, và việc chia theo salt cũng có chi phí shuffle, nhiều key trung gian và phụ thuộc phân bố hash.

Cần kiểm tra:

- **Tính kết hợp (associativity):** kết quả gộp partial có tương đương gộp toàn bộ không?
- **Khả năng giao hoán:** nếu hệ thống không bảo toàn thứ tự, kết quả có chịu được việc đổi thứ tự hợp nhất?
- **Tính đúng đắn số học:** `BigDecimal` không tự quyết định rounding; làm tròn mỗi partial và làm tròn cuối có thể khác nhau.
- **Dedup trước khi tổng hợp:** duplicate cùng `eventId` ở các partial có thể làm sum bị nhân đôi nếu không được kiểm soát.
- **Window/key:** salt phải được áp dụng nhất quán với cửa sổ, phiên bản chính sách và state.
- **Đầu ra:** chỉ gộp partial đã commit một lần; retry không được phát hai partial vào tổng.

Với median, exact distinct count hoặc top-K phức tạp, cần trạng thái/thuật toán merge chuyên biệt. Không áp dụng công thức `sum/count` cho mọi aggregate.

### 9.3. Phân phối dữ liệu theo khóa nhưng tránh tạo thêm cardinality quá mức

Salting chia một hot key thành P subkey, làm tăng số key **trung gian**. Nếu áp dụng salt cho tất cả hàng triệu key, số key trung gian và chi phí shuffle có thể tăng đáng kể mà không cải thiện skew.

Thường chỉ cân nhắc salting cho nhóm nóng được xác định bằng sampling/metric, còn nhóm bình thường giữ một partition. Dù vậy, danh sách hot key và cách repartition phải có chính sách ổn định, đo hiệu quả và kiểm thử sau thay đổi.

## 10. Streaming: số khóa hoạt động, cửa sổ và state tăng theo thời gian

Trong **streaming**, không có điểm kết thúc tự nhiên cho toàn bộ dữ liệu. Nếu giữ `Map<customerId, Sum>` mãi mãi, số customerId tăng dần và bộ nhớ/state store có thể mở rộng không giới hạn.

Đơn vị chi phí của streaming thường là:

\[
K_{\mathrm{active}} =
\left|\{(key,\ window)\ \text{đang giữ state}\}\right|.
\]

Đây không nhất thiết bằng số khách hàng khác nhau trong ngày: một khách hàng có thể có state ở nhiều cửa sổ đồng thời.

### 10.1. Nhóm theo cửa sổ event time

Ví dụ yêu cầu tổng tiền USD theo từng khách hàng mỗi 5 phút theo **event time**:

~~~text
groupKey = (customerId, currency, windowStart)
window = [10:00, 10:05)
~~~

Bản ghi có `eventTime=10:04:59` thuộc cửa sổ trước, dù nó đến worker lúc `10:07`. Framework streaming cần **watermark**, chính sách sự kiện đến muộn và cơ chế kết thúc cửa sổ; Java `Stream.groupingBy` không tự triển khai các tính năng này.

Cần làm rõ:

1. Cửa sổ tumbling, hopping, sliding hay session; mỗi record có thể thuộc một hoặc nhiều cửa sổ.
2. Thời điểm và điều kiện window được coi là hoàn tất.
3. Chính sách `allowedLateness`, bản ghi đến sau khi đóng và đường correction/retraction.
4. State TTL được tính từ event time hay processing time và có tương thích với watermark không.
5. Có cần ghi kết quả tạm rồi cập nhật khi có dữ liệu đến muộn hay chỉ ghi một lần cuối.

Trong **sliding/hopping window**, cùng một bản ghi có thể thuộc nhiều cửa sổ. Khi đó `sum(groupCounts)=N` **không còn đúng** nếu N đếm bản ghi gốc chỉ một lần; cần đếm **số lần gán bản ghi vào cửa sổ**.

### 10.2. TTL giúp bảo vệ state nhưng có thể làm mất tính đúng đắn

Đặt TTL 1 giờ cho state nhóm không tự bảo đảm tổng hợp chính xác. Nếu một sự kiện đến muộn sau 2 giờ nhưng thuộc cửa sổ đã bị xóa, hệ thống có thể:

- Cách ly sự kiện đến quá muộn.
- Cập nhật lại báo cáo bằng correction nếu sink hỗ trợ.
- Truy xuất lại state đã lưu bền vững và tái tính.
- Bỏ có ghi metric nếu hợp đồng cho phép.

**Không được âm thầm tính sự kiện đó thành một nhóm mới** và công bố như tổng đầy đủ của cửa sổ cũ.

Một key bị xóa khỏi state sau TTL nhưng xuất hiện lại có thể là cùng khách hàng với chu kỳ mới, hoặc bản ghi replay. Nếu pipeline còn trách nhiệm khử trùng lặp lâu hơn TTL nhóm, cần một cơ chế dedup/định danh riêng phù hợp.

### 10.3. Quản lý checkpoint và phục hồi

State store và checkpoint có thể rất lớn khi số key-window cao. Việc scale-out hoặc di chuyển partition làm tốn thời gian truyền/khôi phục state. Cần đo:

- Số active key và active window, bytes state, số lần eviction.
- Dung lượng/tần suất/thời gian checkpoint, restore duration.
- Input lag, watermark lag, processing latency và backpressure.
- Tỷ lệ state mới tạo/giây, số group bị bỏ trống, số group được kết thúc.
- Số late event và correction đã phát.

Khi thay đổi hàm chuẩn hóa key hoặc số partition, phải đánh giá khả năng tìm lại state cũ, migration/repartition và tính đúng đắn của phép cộng sau phục hồi.

### 10.4. High cardinality do session windows

Với session window, mỗi key có thể hình thành nhiều phiên hoạt động tách biệt. Nếu dữ liệu đến muộn làm hai session hợp nhất, framework có thể phải **merge state và sửa kết quả trước đó**. Khi đó cardinality của `(key, session)` và thời điểm công bố kết quả thay đổi động; không nên giả định mỗi customer chỉ có một state.

## 11. Top-K, xấp xỉ và các kỹ thuật giảm lượng kết quả

Khi mục tiêu nghiệp vụ không yêu cầu mọi nhóm, có thể lựa chọn các chiến lược giảm chi phí, nhưng **cần công bố độ chính xác**.

### 11.1. Top-K chính xác sau tổng hợp

Nếu yêu cầu “20 khách hàng có doanh thu cao nhất”, một cách thực thi dễ kiểm chứng là:

1. Tính tổng chính xác cho mọi `customerId` và currency theo phạm vi báo cáo.
2. Chọn 20 summary có tổng lớn nhất; tie-break bằng khóa ổn định.
3. Chỉ phát 20 nhóm và metadata về tổng nhóm trước khi cắt.

**Lấy top-K sau khi đã có map đầy đủ giảm số hàng đầu ra, không làm giảm bộ nhớ cần để tạo map đó.** Muốn tính top-K chính xác dưới ngân sách bộ nhớ thấp trên một luồng gồm tùy ý nhiều key, thường cần lưu state ngoài bộ nhớ, nhiều pass, external aggregation hoặc giả định mạnh hơn về dữ liệu. Một heap top-K chỉ giữ K phần tử **không đủ** để tính đúng doanh thu từng khách hàng nếu các khoản của khách đến rải rác và chưa được tổng hợp.

### 11.2. Cardinality xấp xỉ

Nếu mục đích chỉ là **ước lượng** số khách hàng duy nhất để theo dõi tải, có thể cân nhắc:

- **HyperLogLog**: ước lượng số giá trị khác nhau với bộ nhớ nhỏ tương đối; có sai số thống kê. Nó không cho phép truy xuất toàn bộ tập key.
- **Count-Min Sketch**: ước lượng tần suất của các khóa trong một mô hình cập nhật phù hợp, thường có xu hướng ước lượng không thấp hơn giá trị thực cho bộ đếm không âm; cần cấu hình sai số và xử lý collision.
- **Heavy-hitter/Space-Saving**: tìm ứng viên khóa rất thường gặp với bộ nhớ giới hạn, nhưng cần hiểu sai số và bước kiểm chứng nếu kết quả có ảnh hưởng nghiệp vụ.

Các cấu trúc này **không phải API sẵn có của Java Collections**; cần thư viện hoặc cài đặt được kiểm thử, cùng quản lý phiên bản hash và chính sách merge. Không dùng ước lượng để quyết định tiền phải trả, báo cáo kế toán hoặc từ chối giao dịch nếu yêu cầu kết quả chính xác.

### 11.3. Sampling và nhóm OTHER

- **Sampling** có thể hữu ích để ước lượng phân phối hoặc phát hiện hot key trước khi chạy job chính, nhưng mẫu phải có phương pháp và tỷ lệ rõ ràng; đặc biệt tránh bỏ qua nhóm hiếm.
- **OTHER bucket** hữu ích cho dashboard đã công bố chỉ hiển thị top-10 và tổng phần còn lại, nhưng nhóm OTHER là kết quả tổng hợp **sau một quy tắc phân loại**, không phải một khóa khách hàng thay thế.
- **Cap số record/group** chỉ phù hợp với mục tiêu lấy mẫu hoặc chính sách dữ liệu có hạn mức được công bố. Nếu cap dùng cho tổng doanh thu, phải báo cáo là dữ liệu **chưa đầy đủ**, hoặc không xuất số liệu.

## 12. Lỗi thường gặp và hậu quả

### 12.1. Dùng `groupingBy` mặc định để chỉ tính tổng

Giữ toàn bộ `List<Payment>` cho từng khách hàng rồi mới `reduce` có thể tốn RAM O(N). Hãy dùng downstream `reducing` hoặc `toMap` giữ `Summary` nếu bài toán chỉ cần count/sum.

### 12.2. Coi số nhóm nhỏ là luôn an toàn

K=3 nhưng một nhóm có hàng triệu phần tử hoặc rất nhiều bytes; hot key có thể khiến một worker quá tải. Cần theo dõi cả **K và phân phối n(k)**.

### 12.3. Coi nhóm nhỏ là không tốn bộ nhớ

Nếu mỗi `eventId` là một key, gần như mỗi nhóm có một phần tử; nhưng K≈N có thể khiến map và state store khổng lồ.

### 12.4. Đặt ngưỡng rồi im lặng bỏ bản ghi vượt ngưỡng

Kết quả thiếu nhưng vẫn được báo là hoàn chỉnh. Phải dừng, giảm tải, ghi lỗi hoặc công bố rõ báo cáo có giới hạn/sampling.

### 12.5. Gộp mọi dữ liệu thiếu khóa vào UNKNOWN

Có thể làm nhóm UNKNOWN rất lớn và che giấu lỗi parse/schema. Cần tách metric dữ liệu sai và nhánh kiểm tra riêng.

### 12.6. Gộp nhiều currency hoặc nhiều phạm vi thời gian

Đếm nhóm vẫn đúng nhưng tổng tiền không có ý nghĩa; cần khóa theo currency, timezone/ngày nghiệp vụ hoặc window phù hợp.

### 12.7. Salt nhưng không gộp lại theo khóa gốc

Output bị chia thành nhiều nhóm giả, kết quả theo khách hàng sai. Với phép toán không thể merge đơn giản, salting còn có thể làm sai median hoặc distinct count.

### 12.8. Xóa state quá sớm hoặc không giới hạn state

Xóa sớm gây thiếu late event; giữ mãi gây tăng state vô hạn. Cần TTL, watermark và correction theo hợp đồng.

### 12.9. Dùng `parallelStream` như giải pháp chung

`parallelStream` có thể tăng overhead, contention và bộ nhớ; không tự giải quyết cardinality cao hoặc hot key. Hàm accumulator/merge phải không có side effect và đúng khi kết hợp song song.

## 13. Ma trận kiểm thử cho giới hạn nhóm và cardinality

| Ca kiểm thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| T01 | Đầu vào rỗng | K=0; không chia cho 0, không tạo summary giả |
| T02 | Một bản ghi | N=1, K=1, maxGroupSize=1 |
| T03 | Chín bản ghi ví dụ | N=9, K=3, n(A)=6, n(B)=2, n(C)=1 |
| T04 | Tổng tiền mẫu | A=55.00, B=15.00, C=30.00, toàn bộ=100.00 USD |
| T05 | `maxKeys=2` với mẫu | Phát hiện nhóm C vượt budget, không công bố tổng hoàn chỉnh |
| T06 | `maxRowsPerGroup=5` | Phát hiện bản ghi thứ sáu của A vượt budget |
| T07 | `maxKeys=3`, `maxRowsPerGroup=6` | Hoàn tất mẫu, count/sum đúng |
| T08 | N lớn, K nhỏ, một hot key | Báo skew và có kế hoạch phân tải |
| T09 | N lớn, K≈N | Phát hiện high cardinality và kiểm soát state/bộ nhớ |
| T10 | ID khách khác dạng Unicode NFC/NFD | Nhóm theo chính sách canonical đã xác nhận; không gộp sai |
| T11 | `customerId` null/trống | Không tạo khóa “UNKNOWN” tùy tiện; ghi dữ liệu lỗi |
| T12 | Có USD và EUR | Không cộng hai currency vào một tổng tiền |
| T13 | Cùng eventId được broker replay | Dedup/idempotency ngăn count và sum bị nhân đôi |
| T14 | `long` count có nguy cơ tràn | Có cách phát hiện/giới hạn thay vì wrap thành âm |
| T15 | Hai partial sum/count được merge khác thứ tự | Kết quả như tổng trên tập gốc khi tuân thủ hợp đồng |
| T16 | Salting hot key | Gộp hai giai đoạn trả cùng kết quả không salting |
| T17 | Top-20 sau aggregate | Chỉ giảm output, không bị hiểu nhầm đã giảm chi phí tạo summary |
| T18 | Event đến muộn của window đã đóng | Correction/side output theo chính sách, không âm thầm bỏ |
| T19 | Session windows merge | State và kết quả cập nhật phù hợp khung thời gian |
| T20 | Restart sau ghi sink nhưng trước checkpoint | Không nhân đôi count/sum sau replay |
| T21 | Một key chứa chuỗi cực dài | Giới hạn size input và đo bytes, không chỉ đếm key |
| T22 | Thay `normalizationPolicyVersion` giữa hai lần chạy | Có kế hoạch migration/repartition và đối soát cardinality |
| T23 | Một partition có 60% dữ liệu | Giám sát lag/CPU và cảnh báo phân phối lệch |
| T24 | Giới hạn state gây thiếu kết quả | Đánh dấu job thất bại/chưa đầy đủ, không xuất báo cáo đầy đủ |

### 13.1. Bất biến đối soát

Nếu sau validate/dedup mỗi bản ghi thuộc **đúng một group**:

\[
N_{\mathrm{validAfterDedup}}=\sum_{k} count(k).
\]

Nếu chỉ tính theo một currency và mọi bản ghi có số tiền hợp lệ:

\[
\sum_{r \in R} amount(r)
=\sum_{k}\operatorname{sumAmount}(k).
\]

Nếu batch đầu vào còn bản ghi invalid hoặc duplicate bị loại trước khi nhóm, cần tách chúng ra:

\[
N_{\mathrm{read}}
= N_{\mathrm{invalid}} + N_{\mathrm{duplicate}} + N_{\mathrm{validAfterDedup}}
\]

**chỉ khi** các loại này được định nghĩa là nhánh loại trừ nhau và đếm theo cùng phạm vi. Nếu streaming có retry, phải phân biệt **lần xử lý** với **bản ghi logic**; không dùng `processingAttempts` để thay `N_{\mathrm{read}}` của tập nguồn bất biến.

Với hopping window, một bản ghi có thể được gán vào nhiều cửa sổ. Khi đó tổng các `count(key, window)` có thể lớn hơn số record gốc; cần đối soát theo **assignment** thay vì record duy nhất.

### 13.2. Bộ chỉ số quan sát vận hành

Nên có tối thiểu:

- `input_records`, `validated_records`, `deduplicated_records`, `aggregated_records`.
- `distinct_group_keys`, `active_group_keys`, `new_keys_per_minute`.
- `max_group_size`, `group_size_p50/p95/p99`, `hot_key_fraction`.
- `max_group_bytes`, `state_store_bytes`, `heap_used_bytes`, `gc_pause`.
- `keys_over_limit`, `groups_over_limit`, `oversize_records`.
- `per_partition_records`, `per_partition_lag`, `slowest_partition_duration`.
- `checkpoint_duration`, `restore_duration`, `state_evictions`, `late_events`.
- `total_amount_by_currency`, `sum_partial_vs_global_difference`.
- `schemaVersion`, `normalizationPolicyVersion`, `aggregationPolicyVersion`.

Không in toàn bộ danh sách hàng triệu group key vào log. Chỉ xuất top key cần điều tra theo phân quyền hoặc mã hóa/ẩn định danh phù hợp.

## 14. Bài tập vận dụng: pipeline báo cáo doanh thu nhiều nguồn

Một doanh nghiệp muốn tính tổng doanh thu theo **`(customerId, currency, businessDate)`** từ tệp lịch sử và topic thanh toán mới. Tệp chứa 8 triệu giao dịch, topic có nhiều event phát lại. Một khách hàng lớn chiếm 35% giao dịch; số khách hàng duy nhất tăng từ 50.000 lên 2 triệu; dashboard cần cả báo cáo đầy đủ và top-20 khách hàng.

**Yêu cầu thiết kế:**

1. Phân biệt **N, K, maxGroupSize và số active key-window**. Chỉ ra nguồn rủi ro của hot key và high cardinality.
2. Thiết kế bước chuẩn hóa khóa, tiền tệ, businessDate, xử lý eventId trùng và thời gian sự kiện.
3. So sánh `groupingBy` mặc định với `Collectors.toMap(..., Summary::combine)`; ước lượng chiều hướng tăng bộ nhớ.
4. Đề xuất chiến lược batch dùng partial aggregation, hash partition hoặc đẩy `GROUP BY` sang database mà không bỏ khách hàng hiếm.
5. Đề xuất hai giai đoạn salted aggregation riêng cho hot key; nêu điều kiện để partial sum/count hợp nhất đúng.
6. Thiết kế state/window/TTL và late-event correction cho luồng sự kiện; giải thích vì sao 1 giờ TTL có thể không phù hợp nếu cho phép replay nhiều ngày.
7. Tách pipeline tạo **báo cáo đầy đủ** khỏi pipeline **dashboard top-20**; nêu nơi cần giữ chính xác và nơi được phép dùng ước lượng.
8. Lập ma trận test cho lỗi null key, Unicode key, duplicate event, skew, giới hạn bộ nhớ, checkpoint lỗi và thay đổi policy.

**Gợi ý lời giải:**

- Dùng `GroupKey(customerId, currency, businessDate)` đã chuẩn hóa; nếu cùng người có nhiều currency hoặc nhiều ngày, phải giữ riêng nhóm.
- Dedup theo sự kiện trước khi cộng doanh thu, hoặc bảo đảm sink cập nhật theo khóa sự kiện và tránh double count.
- Tính `Summary(count, sum)` thay vì `List<Payment>`; khi K tăng tới hàng triệu, dùng aggregation phân vùng và state store ngoài heap.
- Hot key có thể salt theo hash của `eventId`, tính partial rồi gộp theo customer; đo chi phí shuffle.
- Báo cáo top-20 lấy từ kết quả tổng hợp đầy đủ hoặc thuật toán exact phù hợp, **không chỉ chọn 20 khách hàng đầu tiên được nhìn thấy**.
- Cấu hình thời hạn state theo retention/replay và chính sách late event; giữ metric đối soát và phiên bản quy tắc.

### 14.1. Bài tập nhỏ với dữ liệu mẫu

Sử dụng chín giao dịch mục 1 và viết code:

1. `groupingBy(Payment::customerId, counting())` để nhận `A=6, B=2, C=1`.
2. `toMap` với `Summary` để nhận tổng `A=55.00, B=15.00, C=30.00`.
3. Tính `maxGroupSize=6`, `K=3` và `hotKeyFraction = 6/9`.
4. Gọi bộ tích lũy có giới hạn `maxKeys=2`, quan sát lỗi chặn hoàn tất; giải thích vì sao không được công bố `100.00` nếu chưa xử lý khách C.
5. Đổi thứ tự đầu vào và chứng minh các phép cộng/đếm vẫn cho cùng kết quả khi không có duplicate và mọi phép tính dùng cùng quy tắc.

## 15. Checklist trước khi vận hành grouping/aggregation

- [ ] Đã xác định rõ phạm vi tập đầu vào, khóa group, thời gian và currency.
- [ ] Đã đo cả **số khóa K** lẫn **phân phối kích thước nhóm n(k)**, không chỉ tổng bản ghi.
- [ ] Đã đánh giá kích thước khóa, bytes state, heap và nguy cơ hot partition.
- [ ] Không dùng `groupingBy` giữ `List<Row>` nếu chỉ cần count/sum/min/max.
- [ ] Với high cardinality, đã có kế hoạch state store/spill/partition/external aggregation.
- [ ] Với hot key, đã cân nhắc partial aggregation/salting và điều kiện gộp chính xác.
- [ ] Giới hạn quá tải không âm thầm bỏ dữ liệu hoặc phát báo cáo “đầy đủ” sai sự thật.
- [ ] Các chính sách lấy mẫu, OTHER, top-K và xấp xỉ có nhãn, sai số và phạm vi sử dụng rõ.
- [ ] Đã tách dedup/replay khỏi phép group, tránh cộng cùng sự kiện nhiều lần.
- [ ] Streaming có chính sách window, watermark, allowed lateness, TTL, correction và checkpoint.
- [ ] Đã kiểm thử null/Unicode key, nhiều currency, late events, state recovery và skew.
- [ ] Có bất biến đối soát count/sum cùng metric per-partition và cảnh báo ngân sách.

**Kết luận:** Kiểm soát grouping không chỉ là “giới hạn số dòng trong một nhóm”. Pipeline DATA_PROCESSING cần phân biệt **nhóm quá lớn** với **quá nhiều khóa**, chọn collector và mô hình trạng thái thích hợp, phát hiện skew và công bố rõ mọi giới hạn có thể thay đổi độ chính xác. Với Java Collections và Stream API, có thể tổng hợp tăng dần để tránh giữ danh sách bản ghi; với batch, streaming và xử lý phân tán, cần thêm phân vùng, partial aggregation, state/window/TTL, backpressure, checkpoint và đối soát để kết quả vừa đủ khả năng mở rộng vừa đúng về nghiệp vụ.
