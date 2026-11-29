# Tối ưu phép ghép, tổng hợp và sắp xếp theo phân bố thực tế

Một pipeline dữ liệu có thể sử dụng đúng cùng một phép `join`, `groupBy` và `sort` nhưng hiệu năng chênh lệch rất lớn giữa hai ngày: ngày thường có một triệu giao dịch phân bố đều theo khách hàng, ngày khuyến mãi có 70% giao dịch thuộc một nhóm nhỏ mã sản phẩm. Dù **số bản ghi bằng nhau**, chi phí phân vùng, bộ nhớ, mạng, phép ghép và tổng hợp có thể hoàn toàn khác.

Trong mô-đun **DATA_PROCESSING**, người học thiết kế pipeline chuẩn hóa, lọc, biến đổi, ghép (join), gom nhóm và tổng hợp bằng Java Collections/Stream API, rồi mở rộng sang batch, streaming và xử lý phân tán. Bài này thuộc chương **Hiệu năng**: tối ưu phải dựa trên **phân bố dữ liệu thật** (data distribution), **độ chọn lọc** của điều kiện xử lý, **bội số kết quả join** và **số lượng nhóm**, thay vì chỉ nhìn tổng số dòng hay chọn một cấu trúc dữ liệu theo thói quen.

Mục tiêu là trả lời được: khi nào tạo chỉ mục `HashMap`, khi nào sort-merge join hợp lý, khi nào nên tiền tổng hợp, khi nào chỉ cần top-K thay vì sắp xếp toàn bộ, và cách nhận ra hot key gây nghẽn trên một JVM hoặc một cluster.

## 1. Hiệu năng chịu tác động của hình dạng dữ liệu

Xét hai nguồn: `orders(orderId, customerId, amount)` gồm N giao dịch và `customers(customerId, tier)` gồm M khách hàng. Pipeline cần ghép hai nguồn, tính doanh thu theo `tier` và lấy 10 nhóm lớn nhất.

Các đặc điểm quyết định cách thực thi:

| Đặc điểm | Câu hỏi đo lường | Hệ quả đối với tối ưu |
| --- | --- | --- |
| **Cardinality** | Có bao nhiêu khóa `customerId` khác nhau? | Quyết định kích thước chỉ mục join, số nhóm và lượng state của aggregate. |
| **Frequency distribution** | Mỗi khóa xuất hiện bao nhiêu lần? Có vài khóa chiếm phần lớn bản ghi không? | Hot key gây lệch tải, partition lớn hoặc state tập trung. |
| **Join selectivity** | Bao nhiêu bản ghi ghép được? Ghép một-một hay một-nhiều? | Quyết định số dòng trung gian và chi phí shuffle/ghi kết quả. |
| **Null/missing key** | Bao nhiêu khóa rỗng hoặc không tồn tại ở phía kia? | Ảnh hưởng tính đúng của inner/outer join, số dòng đầu ra và xử lý lỗi. |
| **Row width** | Một bản ghi mang vài số nguyên hay payload JSON hàng KB? | Quyết định bộ nhớ, serialization và lưu lượng mạng. |
| **Existing order** | Đầu vào đã được phân cụm/sắp theo khóa chưa? | Có thể tận dụng merge hoặc streaming aggregation thay vì sort lại. |
| **Number of groups** | Sau `groupBy` còn 10 nhóm hay vài triệu nhóm? | Chọn map trong RAM, spill ra đĩa hoặc xử lý phân tán. |
| **Top-K ratio** | Chỉ cần 10 kết quả tốt nhất hay phải xuất toàn bộ thứ tự? | Heap kích thước K thường rẻ hơn full sort khi K nhỏ. |
| **Time dynamics** | Phân bố thay đổi theo giờ/cửa sổ hay ổn định? | Ngưỡng partition/state và kế hoạch thực thi cần quan sát lại. |

**Ví dụ minh họa**, cùng N = 1.000.000 sự kiện:

| Phân bố | Số khóa duy nhất | Tải lên key nóng nhất | Rủi ro |
| --- | ---: | ---: | --- |
| Tương đối đều | 100.000 | Khoảng 10–20 sự kiện/key | Nhiều nhóm, tốn bộ nhớ giữ nhiều khóa. |
| Nghiêng mạnh | 100.000 | 450.000 sự kiện vào một key | Một partition/task có thể thành nút thắt. |
| Ít nhóm | 20 | Khoảng 50.000 sự kiện/key nếu tương đối đều | Aggregation có thể gọn; join theo key vẫn cần kiểm tra bội số. |
| Gần như duy nhất | 950.000 | Chủ yếu 1 sự kiện/key | Map/group state lớn, lợi ích tiền tổng hợp thấp. |

Đây là số liệu giả định phục vụ diễn giải, không phải benchmark. Hai nguồn có cùng N nhưng khác số khóa và độ lệch thì kế hoạch tối ưu có thể khác hẳn.

### Nhìn rộng hơn Big-O

Độ phức tạp lý thuyết cho biết xu hướng tăng của thuật toán, nhưng chưa phản ánh đầy đủ chi phí thực tế:

- `HashMap` có thời gian tra cứu kỳ vọng gần O(1), nhưng còn chi phí cấp phát node/bucket, tính hash, collision, GC và cache locality.
- `sorted()` của Java có chi phí O(N log N) trong trường hợp chung; chi phí comparator và kích thước đối tượng cũng đáng kể.
- Trên cluster, một phép `groupBy` có thể bị chi phối bởi **shuffle**, serialization và key skew, ngay cả khi phép cộng từng giá trị rất rẻ.
- Phép join một-nhiều có thể sinh **nhiều kết quả hơn đầu vào**. Tổng chi phí không thể thấp hơn việc tạo/ghi toàn bộ kết quả cần thiết.

Do đó, trước khi tối ưu, cần đo số dòng vào/ra của **từng bước**, không chỉ thời gian chạy toàn pipeline.

## 2. Đo phân bố thực tế trước khi chọn thuật toán

Một bản khảo sát (profiling) ban đầu nên trả lời:

1. **N, M, row size:** số bản ghi mỗi nguồn, dung lượng bytes và độ rộng trung bình/p95.
2. **Distinct count:** số khóa khác nhau trên từng phía join, số nhóm đầu ra.
3. **Key frequencies:** top 10–100 khóa nóng nhất, tỷ lệ top 1% khóa chiếm bao nhiêu bản ghi.
4. **Null/invalid/missing:** khóa null, khóa sai kiểu, khóa không tìm thấy ở nguồn tra cứu.
5. **Fan-out:** mỗi khóa bên trái khớp bao nhiêu dòng bên phải, nhất là trường hợp one-to-many hoặc many-to-many.
6. **Selectivity:** tỷ lệ sau filter, số dòng sau join, số dòng sau aggregate.
7. **Order/partition:** đã sắp theo khóa chưa, partition kích thước lệch ra sao, có sẵn index/bucket không.
8. **Thời gian:** các thống kê thay đổi thế nào theo giờ, ngày, mùa và batch.

Ví dụ một bản ghi profiling:

```text
orders_rows               = 2,000,000
customers_rows            =   180,000
distinct_order_customers  =   165,000
orders_with_null_key      =       500
orders_without_customer   =    12,000
hot_key_share             =     23.5%   (minh họa)
distinct_tiers_after_join =         4
estimated_output_rows     = 1,987,500  (nếu customerId là unique)
p95_row_size_bytes        =       220
```

Không thể kết luận các số đếm đều chính xác hoặc nhất quán nếu chúng lấy ở các thời điểm khác nhau từ nguồn đang thay đổi. Với dữ liệu streaming, hãy thu mẫu trên **cùng cửa sổ thời gian**, tách sự kiện đến muộn, duplicate và dữ liệu đã bị lọc.

### Biểu đồ phân bố cho thấy điều mà trung bình che giấu

Giả sử mỗi key nhận trung bình 100 sự kiện, nhưng một key nhận 100.000 sự kiện và đa số còn lại nhận 1–5. Trung bình không cho biết một worker có thể bị nghẽn bởi key nóng. Nên quan sát:

- Phần trăm dữ liệu do top 1, top 10 hoặc top 1% key chiếm.
- Histogram số sự kiện mỗi key và phân vị p50/p95/p99 theo tần suất.
- Tỷ lệ `max_partition_rows / median_partition_rows`.
- Kích thước tối đa của một nhóm sau join/aggregate.
- Mức tăng state theo thời gian, không chỉ giá trị tại một thời điểm.

Đếm toàn bộ distinct keys trên nguồn khổng lồ có thể tốn bộ nhớ; có thể ước lượng cardinality bằng cơ chế approximate distinct count, lấy mẫu có trọng số hoặc dùng thống kê của engine. **Ước lượng** phải được ghi rõ và không thay thế phép đếm chính xác trong đối soát kết quả.

Lấy mẫu đều theo dòng có thể bỏ sót hiếm gặp hoặc đợt dữ liệu đột biến; nên kiểm tra cả mẫu theo thời gian, theo nguồn/partition và các key nóng đã biết.

## 3. Join: chọn chiến lược theo kích thước và quan hệ khóa

Với N dòng bên trái và M dòng bên phải, có một số cách tổ chức chính:

| Chiến lược | Chi phí khái niệm | Khi phù hợp | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **Nested-loop join** | O(N × M) nếu quét toàn bộ phía phải mỗi dòng trái. | Dataset rất nhỏ, điều kiện phức tạp, hoặc có index phía phải giúp rút ngắn tra cứu. | Dễ trở thành nút thắt với N, M lớn. |
| **Hash join** | Kỳ vọng O(N + M + R), trong đó R là số dòng ghép cần tạo. | Join bằng khóa bằng nhau, một phía/index vừa bộ nhớ. | Bộ nhớ build side, hash collision, duplicate keys, fan-out. |
| **Sort-merge join** | Nếu phải sort: khoảng O(N log N + M log M + R); nếu đã sắp: quét tuyến tính theo khóa cộng chi phí kết quả. | Hai nguồn lớn, đã sắp/có thể đọc theo khóa hoặc cần tránh giữ toàn bộ hash index. | Chi phí sort/shuffle, nhóm khóa trùng và xử lý many-to-many. |
| **Index lookup / broadcast join** | Tùy index/lookup và số bản ghi trái; không mặc định O(1) với DB/network. | Bảng chiều nhỏ, lookup có index hoặc được broadcast. | Network round-trip, cache stale, quota API, phiên bản bảng chiều. |

`R` là số cặp khớp thực sự phải xuất. Nếu một khóa xuất hiện A lần bên trái và B lần bên phải, **inner join theo khóa đó tạo A × B kết quả**. Không được xem đây là lỗi hiệu năng có thể sửa bằng tăng số luồng; trước hết phải xác nhận **ngữ nghĩa ghép đúng**.

### Ví dụ fan-out khiến dữ liệu nở ngoài dự kiến

```text
orders:       customerId = C1 xuất hiện 10.000 lần
customerTags: customerId = C1 xuất hiện    200 lần

Inner join theo customerId tại C1:
10.000 × 200 = 2.000.000 dòng kết quả
```

Nếu bảng `customerTags` vốn dự định chỉ có một dòng mỗi khách hàng, đây là **lỗi dữ liệu/contract** cần xử lý trước. Nếu đúng là quan hệ một-nhiều, cần xét có thực sự cần sinh mọi cặp hay chỉ cần tổng hợp danh sách tag, số tag, hoặc điều kiện `EXISTS`.

### Quy tắc thiết kế

1. **Filter sớm** các dòng chắc chắn không cần cho phần tiếp theo, nhưng giữ nguyên ý nghĩa null, outer join và điều kiện lọc.
2. **Chỉ lấy cột cần thiết** để giảm row width, memory và shuffle.
3. **Xác nhận tính duy nhất** của build side trước khi lập map một-giá-trị-mỗi-key.
4. Nếu bảng dimension nhỏ và ổn định, xem xét **broadcast/hash lookup**; nếu quá lớn, xem xét sort-merge/partitioned join.
5. Khi có bội số, đo **output cardinality**. Không tự động `distinct()` kết quả vì thao tác đó có thể che trùng dữ liệu có ý nghĩa hoặc tốn shuffle.
6. Nếu khóa có phân bố nghiêng, đánh giá partition skew và cách chia lại công việc trước khi tăng parallelism.

Một kiểu join được chọn “nhanh” không có giá trị nếu vô tình đổi inner join thành lookup bỏ sót khóa hoặc làm mất bản ghi trùng hợp lệ.

## 4. Java 17: dùng chỉ mục hash để ghép và tổng hợp

Ví dụ tự chứa sau minh họa dữ liệu dimension có **khóa khách hàng duy nhất**. Mỗi đơn hàng được ghép với nhóm khách hàng, rồi cộng doanh thu theo nhóm. Với khoản tiền nguyên tính theo đơn vị nhỏ nhất, `long` kết hợp `Math.addExact` giúp phát hiện overflow; trong hệ thống tiền tệ thực tế cũng có thể dùng `BigDecimal` và quy ước scale/rounding rõ ràng.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class JoinAggregateExample {
    record Customer(String id, String tier) {}
    record Order(String id, String customerId, long amountCents) {}
    record TierTotal(String tier, long amountCents) {}
    record Result(List<TierTotal> totals, int unmatchedOrders) {}

    static Result aggregate(
            List<Order> orders, List<Customer> customers) {

        // Build index theo phía dimension (unique customerId).
        Map<String, Customer> byId = new HashMap<>();
        for (Customer c : customers) {
            if (c.id() == null || c.id().isBlank()) {
                throw new IllegalArgumentException("Empty customer ID");
            }
            if (byId.putIfAbsent(c.id(), c) != null) {
                throw new IllegalArgumentException(
                        "Duplicate customer ID: " + c.id());
            }
        }

        Map<String, Long> sumByTier = new HashMap<>();
        int missing = 0;

        for (Order o : orders) {
            if (o.amountCents() < 0) {
                throw new IllegalArgumentException(
                        "Negative amount for order " + o.id());
            }
            Customer customer = byId.get(o.customerId());
            if (customer == null) {
                missing++;
                continue; // Inner join: ghi nhận số không khớp để đối soát.
            }
            sumByTier.merge(
                    customer.tier(), o.amountCents(), Math::addExact);
        }

        List<TierTotal> totals = new ArrayList<>();
        sumByTier.forEach((tier, value) ->
                totals.add(new TierTotal(tier, value)));

        totals.sort(
                Comparator.comparingLong(TierTotal::amountCents)
                        .reversed()
                        .thenComparing(TierTotal::tier));
        return new Result(List.copyOf(totals), missing);
    }

    public static void main(String[] args) {
        List<Customer> customers = List.of(
                new Customer("C1", "VIP"),
                new Customer("C2", "REGULAR"),
                new Customer("C3", "VIP"));

        List<Order> orders = List.of(
                new Order("O1", "C1", 1500),
                new Order("O2", "C2",  400),
                new Order("O3", "C1",  500),
                new Order("O4", "C3",  700),
                new Order("O5", "UNKNOWN", 300));

        Result result = aggregate(orders, customers);
        System.out.println(result.totals());
        System.out.println("Unmatched orders: "
                + result.unmatchedOrders());
    }
}
```

Kết quả:

```text
[TierTotal[tier=VIP, amountCents=2700], TierTotal[tier=REGULAR, amountCents=400]]
Unmatched orders: 1
```

Chi phí kỳ vọng (trường hợp hash phân bố hợp lý) là khoảng **O(M)** để dựng chỉ mục, **O(N)** để tra cứu và cộng dồn, rồi **O(G log G)** để sắp G nhóm đầu ra, với `G` là số tier. Bộ nhớ bổ sung khoảng O(M + G), không phải O(N × M). So sánh với cách gọi `customers.stream().filter(...)` cho **từng** đơn hàng, vốn có nguy cơ quét M khách hàng N lần.

**Điều kiện của ví dụ:**

- `customerId` ở dimension phải duy nhất. Nếu không, code cố ý báo lỗi thay vì âm thầm chọn “bản ghi đầu tiên”.
- Khi `orders.customerId` không khớp, inner join bỏ đơn hàng đó **nhưng vẫn đếm** để đối soát; nếu nghiệp vụ muốn giữ hàng chưa ghép, phải dùng semantics left join tương ứng.
- `tier` được giả định khác null; nếu null là dữ liệu hợp lệ, cần định nghĩa nhóm thay thế trước khi dùng `merge`.
- `Math.addExact` phát sinh `ArithmeticException` nếu tổng vượt `long`; không được lặng lẽ làm tràn số.
- Code dùng một luồng, không chia sẻ `HashMap` đang ghi giữa nhiều thread. Với Stream API song song, phải chọn collector/combiner phù hợp và kiểm chứng độ đúng.

### Khi dimension quá lớn

Nếu map chứa hàng chục triệu đối tượng làm heap tăng mạnh, có thể:

- Đọc dimension theo partition hoặc dùng external index/database lookup đã tối ưu.
- Xem xét sort-merge nếu hai nguồn có thể đọc theo khóa mà không cần nạp toàn bộ.
- Giảm số cột và kích thước khóa trong index.
- Chuyển sang engine phân tán nếu dữ liệu và SLA đòi hỏi; nhưng vẫn phải đo shuffle và skew.

Chi phí tạo index phải được tính vào benchmark nếu index chỉ dùng cho một job. Nếu index được tái sử dụng cho nhiều batch thì có thể tách riêng **chi phí chuẩn bị** và **chi phí tra cứu**, nhưng cần ghi rõ cache lifetime và cơ chế cập nhật dimension.

## 5. Tiền tổng hợp trước join: khi nào thực sự giảm dữ liệu?

Giả sử một triệu giao dịch thuộc 50.000 khách hàng, trong khi mỗi khách hàng có **đúng một** nhóm `tier` và bài toán chỉ cần tổng số tiền theo tier. Một chiến lược có thể là:

```mermaid
flowchart LR
    O[1.000.000 orders] --> A[Aggregate theo customerId]
    A --> C[Khoảng 50.000 tổng theo khách]
    C --> J[Join với dimension unique]
    D[Customers] --> J
    J --> T[Aggregate theo tier]
    T --> R[Doanh thu theo tier]
```

So với việc tạo một triệu cặp order–customer, tiền tổng hợp tạo một bản ghi tiền theo khách hàng, sau đó join khoảng 50.000 dòng. Với workload này, lượng dữ liệu qua ranh giới join có thể giảm đáng kể.

**Nhưng phép biến đổi chỉ giữ nguyên kết quả khi thỏa điều kiện:**

- Phép tổng hợp có thể kết hợp theo nhóm phù hợp (ví dụ cộng số tiền) và không phụ thuộc thứ tự theo cách làm thay đổi nghiệp vụ.
- Dimension thực sự một-một theo key hoặc có quy tắc join rõ ràng.
- Không có filter cần đánh giá **ở mức từng đơn hàng sau join** mà tiền tổng hợp làm mất thông tin.
- Không cần giữ chi tiết `orderId` ở đầu ra, hoặc chi tiết đã được lưu/đối soát ở nơi khác.
- Không phải temporal join mà nhóm của khách có thể thay đổi theo thời điểm từng đơn hàng.

Ví dụ khách hàng C1 từng ở REGULAR rồi chuyển sang VIP. Nếu đơn hàng cũ phải gắn với nhóm tại **thời điểm giao dịch**, tổng hợp hết mọi đơn của C1 rồi join vào trạng thái hiện tại có thể sai. Cần join theo phiên bản/thời gian trước, hoặc tiền tổng hợp theo khóa gồm cả phiên bản thời gian thích hợp.

### Khả năng tiền tổng hợp theo loại phép toán

| Phép toán | Có thể tiền tổng hợp phân vùng? | Điều kiện |
| --- | --- | --- |
| `sum`, `count` | Có. | Giữ đúng dữ liệu đầu vào, khóa, độ chính xác số và phép cộng phù hợp. |
| `min`, `max` | Có. | Tập dữ liệu và quy tắc so sánh nhất quán. |
| `average` | Có nếu giữ **sum + count**. | Không lấy trung bình của các trung bình không có trọng số. |
| Exact `distinct count` | Không thể chỉ cộng các count cục bộ nếu phần tử trùng giữa partition. | Cần tập hợp distinct, cơ chế merge tập hoặc một thuật toán phù hợp. |
| Approximate distinct | Có với sketch hỗ trợ merge. | Kết quả xấp xỉ, phải ghi rõ sai số và phiên bản thuật toán. |
| Percentile/median chính xác | Không thể chỉ merge median của các partition. | Cần dữ liệu/biểu diễn hỗ trợ merge phù hợp hoặc thuật toán xấp xỉ có kiểm soát. |
| Top-K toàn cục | Có thể tạo ứng viên cục bộ rồi merge theo comparator tổng và khóa tie-break. | Cần đúng toán tử/đơn vị xếp hạng; không dùng top-K từng partition khi thiếu khả năng kết hợp phù hợp. |

**Cảnh báo về số thực:** Cộng `double` song song có thể tạo khác biệt do thứ tự cộng và sai số dấu phẩy động. Nếu yêu cầu số tiền chính xác, dùng số nguyên đơn vị nhỏ nhất hoặc `BigDecimal`, kiểm tra overflow/scale và chính sách làm tròn.

## 6. Tối ưu `groupBy` theo số nhóm và skew

Gom nhóm thường dùng một bảng `Map<Key, Accumulator>` trong bộ nhớ hoặc một distributed aggregation theo partition. Chi phí khác nhau theo số khóa duy nhất và phân bố tần suất.

### Trường hợp ít nhóm

Nếu 10 triệu giao dịch chỉ thuộc bốn vùng, mỗi vùng chỉ cần một bộ cộng, map có thể rất nhỏ. Với phép tổng đơn giản, có thể dùng một vòng `for` hoặc `Collectors.groupingBy(..., summingLong(...))`; đừng tạo `List` chứa toàn bộ giao dịch của từng vùng nếu kết quả chỉ cần tổng.

```java
Map<String, Long> amountByRegion = orders.stream()
        .collect(java.util.stream.Collectors.groupingBy(
                Order::region,
                java.util.stream.Collectors.summingLong(
                        Order::amountCents)));
```

Đoạn mã này **minh họa** trong ứng dụng có kiểu `Order` với `region()` và `amountCents()`; khác với record `Order` ở mục 4. Nếu cần phát hiện overflow thay vì mặc định hành vi cộng `long` trong `summingLong`, dùng phép cộng kiểm soát như `Math.addExact` với collector/accumulator phù hợp.

### Trường hợp rất nhiều nhóm

Nếu hầu như mỗi dòng có một khóa riêng, giữ một entry trong map cho mỗi bản ghi có thể dùng nhiều bộ nhớ hơn dự kiến. Khi đó:

- Ước lượng cardinality và kích thước accumulator trước khi gom hết dữ liệu.
- Cân nhắc xử lý theo partition, sắp xếp theo khóa rồi aggregate tuần tự, hoặc external merge/spill ra đĩa.
- Tránh materialize `groupingBy(key)` thành `Map<Key,List<Row>>` nếu chỉ cần count/sum; mỗi list giữ lại các row và tăng áp lực GC.
- Theo dõi throughput, heap, allocation rate, GC pause và dữ liệu spill.

### Trường hợp hot key

Nếu 60% dữ liệu thuộc một khóa, bản thân bộ cộng cho khóa đó không nhất thiết tốn nhiều RAM; nút thắt thường là **tất cả bản ghi phải đi qua cùng một partition/task hoặc cùng một đường cập nhật trạng thái**. Đặc biệt trên cluster, hash partition theo khóa sẽ đưa tất cả bản ghi cùng khóa vào một partition logic.

Một kỹ thuật có điều kiện là **salt hot key và aggregate hai tầng**:

```mermaid
flowchart LR
    I[Sự kiện key=HOT] --> S[Chia có kiểm soát vào nhiều salt]
    S --> P1[Tổng HOT#0]
    S --> P2[Tổng HOT#1]
    S --> P3[Tổng HOT#2]
    P1 --> M[Merge các tổng về HOT]
    P2 --> M
    P3 --> M
    M --> O[Tổng chính xác cho HOT]
```

Kỹ thuật này hợp lý cho các phép merge được như `sum/count/min/max`. Phải đảm bảo mọi sự kiện được đưa **đúng một lần** vào một nhánh salt, bước cuối gộp tất cả salt, và semantics event-time/window/checkpoint không đổi.

**Không tùy tiện salt khóa join:** với join thường, chia một phía mà không xử lý phía còn lại có thể làm mất cặp khớp. Với join nóng một-nhiều, có thể cần nhân bản phía dimension nhỏ, phân phối khóa riêng và tính toán lại chiến lược join; điều này phải được chứng minh về tính đúng và chi phí.

## 7. Sort và top-K: có thực sự cần sắp xếp toàn bộ?

Giả sử sau group-by có G = 3.000.000 nhóm, nhưng giao diện chỉ hiển thị **10 nhóm doanh thu lớn nhất**. Nếu sort toàn bộ G nhóm, chi phí điển hình là O(G log G); trong khi một heap giữ **K phần tử tốt nhất** có chi phí O(G log K) và thêm O(K) bộ nhớ cấu trúc xếp hạng (chưa tính dữ liệu đầu vào hoặc map tổng hợp).

| Nhu cầu | Cách làm phù hợp | Chi phí khái niệm |
| --- | --- | --- |
| Xuất toàn bộ nhóm theo doanh thu giảm dần | Full sort với comparator nhất quán. | O(G log G). |
| Chỉ lấy top 10 trên G rất lớn | Min-heap/priority queue có thứ tự “tệ nhất đứng đầu”. | O(G log K), bộ nhớ O(K). |
| Dữ liệu đầu vào đã sắp theo khóa cần group | Streaming aggregation theo nhóm kế tiếp. | O(N) quét với state nhóm hiện tại, nếu thứ tự đảm bảo. |
| Chỉ cần median/percentile | Thuật toán selection/sketch phù hợp SLA/sai số. | Không nhất thiết sort toàn bộ. |
| Cần sắp xếp dữ liệu vượt RAM | External sort / distributed sort. | I/O và shuffle trở thành chi phí chính. |

### Comparator phải xác định kết quả khi bằng điểm

Nếu hai nhóm có cùng tổng, cần quy tắc tie-break: ví dụ tổng giảm dần rồi tên nhóm tăng dần. Nếu không, danh sách top-K tại biên có thể thay đổi theo thứ tự HashMap, số thread hoặc partition, khiến test khó ổn định.

```java
record GroupTotal(String group, long totalCents) {}

Comparator<GroupTotal> bestFirst =
        Comparator.comparingLong(GroupTotal::totalCents)
                .reversed()
                .thenComparing(GroupTotal::group);
```

### Mã Java: top-K bằng `PriorityQueue`

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class TopKExample {
    record GroupTotal(String group, long totalCents) {}

    static List<GroupTotal> topK(List<GroupTotal> items, int k) {
        if (k < 0) {
            throw new IllegalArgumentException("k must be >= 0");
        }
        if (k == 0) {
            return List.of();
        }

        Comparator<GroupTotal> bestFirst =
                Comparator.comparingLong(GroupTotal::totalCents)
                        .reversed()
                        .thenComparing(GroupTotal::group);

        // Comparator ngược giúp phần tử tệ nhất luôn ở đầu heap.
        PriorityQueue<GroupTotal> heap =
                new PriorityQueue<>(bestFirst.reversed());

        for (GroupTotal candidate : items) {
            if (heap.size() < k) {
                heap.add(candidate);
            } else if (bestFirst.compare(candidate, heap.peek()) < 0) {
                // Ứng viên tốt hơn phần tử tệ nhất đang giữ.
                heap.poll();
                heap.add(candidate);
            }
        }

        ArrayList<GroupTotal> result = new ArrayList<>(heap);
        result.sort(bestFirst);
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        var groups = List.of(
                new GroupTotal("A", 200),
                new GroupTotal("B", 500),
                new GroupTotal("C", 500),
                new GroupTotal("D", 100));

        System.out.println(topK(groups, 2));
        // [GroupTotal[group=B, totalCents=500],
        //  GroupTotal[group=C, totalCents=500]]
    }
}
```

Hàm này giả định danh sách đầu vào có một dòng cho **mỗi nhóm đã tổng hợp**. Nếu cùng nhóm xuất hiện nhiều lần thì phải merge tổng trước khi xếp hạng; việc đưa trực tiếp các phần tổng chưa gộp vào top-K sẽ cho kết quả sai.

Nếu đầu vào đã được sắp theo khóa group, một phép **streaming reduce** có thể tính tổng theo nhóm mà chỉ giữ accumulator cho nhóm hiện tại. Nhưng nếu yêu cầu sắp theo **giá trị tổng**, thứ tự theo khóa đầu vào không tự động thay thế bước xếp hạng cuối.

### Lưu ý về sort trong Java Stream API

- `sorted(comparator)` thường là **stateful operation**: phải quan sát toàn bộ dữ liệu liên quan trước khi có thứ tự kết quả.
- `stream.sorted().limit(k)` biểu diễn đúng ý định nhưng không nên mặc định engine sẽ biến nó thành thuật toán heap O(N log K). Cần đo execution thực tế.
- `parallelStream()` không mặc nhiên tăng tốc sort; overhead chia/ghép và chi phí bộ nhớ có thể lớn hơn lợi ích.
- `HashMap` không bảo đảm thứ tự; nếu yêu cầu đầu ra xác định, luôn chỉ định comparator/tie-break hoặc một cấu trúc có quy tắc thứ tự rõ ràng.

## 8. Join và sort trong streaming: state, cửa sổ và late events

Với batch hữu hạn, có thể đọc hết hai nguồn rồi quyết định kết quả cuối. Với streaming vô hạn, giữ tất cả dữ liệu để ghép hoặc sort toàn cục là không khả thi nếu không có ranh giới xử lý.

Một pipeline streaming thường có các bước:

```mermaid
flowchart LR
    A[(Sự kiện liên tục)] --> F[Validate / Filter]
    F --> K[Partition by key]
    K --> W[Window theo event time]
    W --> G[Aggregate state]
    G --> T[Top-K theo cửa sổ]
    T --> O[(Output / materialized view)]
    WM[Watermark] -. giới hạn thời gian .-> W
    CP[Checkpoint] -. khôi phục .-> G
```

Các quyết định quan trọng:

- **Window:** tumbling 5 phút, sliding 30 phút hoặc session window. Khóa state cần bao gồm key và thông tin cửa sổ tương ứng.
- **Watermark và allowed lateness:** xác định khi nào cửa sổ phát kết quả tạm thời/cuối cùng và khi nào dọn state. Late events có thể cập nhật top-K nếu chính sách cho phép.
- **State TTL:** cần phù hợp với khả năng xuất hiện sự kiện muộn và yêu cầu giữ trạng thái; đặt TTL quá ngắn có thể làm mất dữ liệu cần join, quá dài làm state phình.
- **Join stream–stream:** cần điều kiện thời gian/khóa và chính sách dọn state. Join hai luồng vô hạn không có giới hạn có thể giữ state không giới hạn.
- **Top-K liên tục:** thay vì “sort cả stream”, duy trì thứ hạng trong một cửa sổ hoặc bảng trạng thái hữu hạn, hỗ trợ retract/update nếu kết quả cũ thay đổi.
- **Backpressure:** sink chậm khiến backlog và độ trễ tăng; tối ưu CPU join không đủ nếu output bị giới hạn.

Một bản ghi đến muộn có thể làm thay đổi tổng của một nhóm và **đảo thứ tự top-K**. Nếu hệ thống đã gửi bảng xếp hạng cho client, cần xác định rõ cách gửi correction/upsert/retraction, không chỉ phát dòng kết quả mới mà bỏ mặc bản cũ.

Không nên cố dùng `PriorityQueue` đơn giản như mục 7 để thay cho rank state của mọi engine streaming: heap thường phù hợp với dữ liệu hữu hạn, còn truy vấn cập nhật/xóa theo thời gian cần một cấu trúc và cơ chế cập nhật phù hợp.

## 9. Khi mở rộng sang Spark/Flink: phân bố quyết định chi phí shuffle

Cả Apache Spark và Apache Flink có thể chạy các phép join, group-by và aggregate trên cluster. Khi dữ liệu được phân vùng theo khóa, các dòng có cùng khóa thường phải được gom về cùng một phân vùng logic; nếu dữ liệu lệch mạnh, một số task xử lý lâu hơn các task khác.

### Dấu hiệu phân vùng lệch

Ví dụ có 100 partition sau shuffle:

```text
Median partition:  2.5 million rows
P95 partition:     3.3 million rows
Max partition:    48.0 million rows
Hot key share:      19%
```

Nếu đa số task đã xong mà một vài task còn chạy lâu, kiểm tra kích thước partition và hot key trước khi tiếp tục tăng số executor. Tăng parallelism không tự chia nhỏ một key được gán cùng partition; đôi khi cần thay chiến lược join hoặc tiền tổng hợp.

### Hướng tối ưu theo engine

| Vấn đề | Spark (khái niệm) | Flink (khái niệm) |
| --- | --- | --- |
| Bảng dimension rất nhỏ | Cân nhắc broadcast join, kiểm tra chi phí build/replicate và chiến lược của Spark SQL. | Xem xét broadcast state hoặc lookup/temporal join tùy semantics và API. |
| Join hai bảng lớn | Đo physical plan, partition/shuffle, sort-merge/hash join, statistics và khả năng adaptive optimization. | Đo phân vùng nguồn, network exchange, operator parallelism và lựa chọn join được hỗ trợ trong Table/SQL. |
| Skew ở khóa nóng | Xem khả năng xử lý skew của phiên bản Spark, đổi join strategy hoặc salting/pre-agg khi có chứng minh tính đúng. | Theo dõi backpressure/operator busy và state/partition; dùng chia tải/tiền tổng hợp theo trường hợp. |
| Tổng hợp theo nhiều khóa | Ưu tiên partial aggregation trước shuffle khi hợp lệ; cân nhắc số nhóm và memory/spill. | Dùng local/global aggregation nếu được planner hỗ trợ; đánh giá state và parallelism. |
| Order toàn cục | Sort toàn cục có thể tốn shuffle; nếu chỉ cần `LIMIT K` hãy xem physical plan top-K. | Xem execution plan và giới hạn của sort/top-N trong chế độ bounded/unbounded. |
| Streaming stateful | Đo state store, micro-batch duration, input lag và watermark. | Đo keyed state, checkpoint, watermark, backpressure và thời gian khôi phục. |

Bảng là định hướng kiến trúc, không cam kết mọi version hoặc connector đều hỗ trợ mọi kiểu tối ưu. Với engine phân tán, cần xem **execution plan thực tế** và metrics của job đang chạy; đừng suy ra từ câu SQL/API rằng planner chắc chắn dùng join hoặc top-K tối ưu.

### Phân vùng theo khóa có thể khác phân vùng để xuất file

Dữ liệu được hash-partition theo `customerId` để join chưa chắc phù hợp để ghi Parquet theo `businessDate`. Cần tính chi phí repartition ở mỗi giai đoạn. Ép mọi phép dùng một partition scheme có thể làm tăng shuffle hoặc tạo nhiều tệp nhỏ.

## 10. Kiểm chứng tính đúng sau khi thay đổi kế hoạch

Tối ưu pipeline dữ liệu không chỉ đo latency. Mỗi thay đổi chiến lược phải giữ hợp đồng kết quả.

| Thay đổi tối ưu | Rủi ro làm sai | Ca kiểm thử bắt buộc |
| --- | --- | --- |
| Dùng `Map` thay quét dimension | Khóa trùng bị ghi đè, khóa null/không khớp bị bỏ âm thầm. | Duplicate keys, missing keys, inner/left semantics. |
| Filter trước join | Với outer join có thể thay đổi số dòng hoặc nghĩa của null. | Khóa không khớp và filter trên phía nullable. |
| Tiền tổng hợp trước join | Làm mất chi tiết đơn hàng, bỏ qua dimension theo thời gian hoặc fan-out. | Temporal join, one-to-many, điều kiện từng dòng. |
| Chia hot key bằng salt | Trùng/mất bản ghi khi phân phối và merge salt sai. | Tổng sau merge = tổng trước, đúng số sự kiện theo key. |
| Thay full sort bằng heap top-K | Xử lý tie-break khác, chọn sai phần tử ở biên. | K=0, K>N, bằng tổng, số âm và input đảo thứ tự. |
| Parallel aggregate | Thứ tự cộng số thực đổi, race condition hoặc accumulator không kết hợp được. | Kết quả đối chiếu theo độ chính xác đã công bố. |
| Thay state/window strategy | Late event/TTL làm mất cập nhật; checkpoint không tương thích. | Sai thứ tự, đến muộn, restart và đối soát output. |

### Một bộ dữ liệu tham chiếu nhỏ nhưng có chủ đích

Nên có fixture bao gồm:

- Một khách hàng có nhiều đơn hàng và hai khách hàng cùng tier.
- Một khóa dimension bị trùng để bảo đảm hệ thống phát hiện vi phạm.
- Một order có khóa không khớp, một order có `amount = 0` và một giá trị âm theo chính sách.
- Hai nhóm có tổng bằng nhau để kiểm tra tie-break.
- Một hot key chiếm phần lớn dữ liệu mô phỏng.
- Một bản ghi ở đúng ranh giới cửa sổ và một bản ghi đến muộn.
- Một đơn hàng bị replay để kiểm tra idempotency nếu pipeline có checkpoint/retry.

Với dữ liệu lớn, đối soát **count, sum, distinct và hash/checksum có định nghĩa rõ** trước và sau tối ưu; chú ý rằng checksum tùy ý không chứng minh mọi thuộc tính, và phép tổng không phát hiện mọi lỗi hoán đổi/trùng-bỏ bù trừ.

## 11. Benchmark thực tế: đo đúng khối lượng và đúng phạm vi chi phí

Một kết quả “HashMap nhanh hơn Stream 8 lần” không đủ nếu benchmark không giống workload chạy thật. Cần đo theo ít nhất hai lớp:

1. **Microbenchmark:** đo riêng chi phí join lookup, collector, comparator, heap. Với JVM, ưu tiên JMH có warm-up, fork và tiêu thụ kết quả qua `Blackhole`; tránh tự lấy một phép đo `System.nanoTime()` rồi gọi là kết luận.
2. **End-to-end benchmark:** đo đọc nguồn → filter → join → aggregate → sort/top-K → ghi đích, cùng bộ dữ liệu, SLA và tài nguyên.

### Ma trận tải cần có

| Trục thử nghiệm | Giá trị minh họa | Mục đích |
| --- | --- | --- |
| Kích thước | 10.000 / 1.000.000 / 50.000.000 dòng | Nhìn chi phí khi tăng quy mô. |
| Cardinality nhóm | 10 / 100.000 / gần N | So sánh cost map, state và sort. |
| Skew | Uniform / 10% / 50% / 90% vào key nóng | Nhận diện bottleneck partition. |
| Kích thước dimension | 100 / 100.000 / 10.000.000 dòng | Đánh giá build side và memory. |
| Join fan-out | 1:1 / 1:N / N:M | Phát hiện nở kết quả và sai semantics. |
| Dữ liệu sắp sẵn | Theo key / ngẫu nhiên | Kiểm chứng lợi ích sort-merge và streaming aggregate. |
| Kết quả cần xuất | Toàn bộ / top 10 / top 1.000 | Đo full sort và heap. |
| Row width | Hẹp / JSON hoặc payload lớn | Đo cấp phát và network/shuffle. |

Các số liệu nên ghi:

- Wall-clock duration, throughput và p95/p99 nếu tác vụ được gọi lặp hoặc có SLA theo sự kiện.
- CPU usage, heap peak, allocation rate, GC pause và số lần spill ra đĩa.
- Kích thước shuffle, bytes đọc/ghi, số partition, độ lệch thời gian task.
- Input/output counts, số dòng bị lọc/không match, số nhóm và kết quả đối soát.
- Chi phí build index và chuẩn bị dữ liệu nếu là một phần của job thật.
- Mức độ biến thiên giữa nhiều lượt chạy; tránh dựa vào kết quả một lần.

**So sánh công bằng:** cùng phần cứng, số luồng, dữ liệu, mức cache và semantics kết quả. Nếu thử nghiệm `HashMap` mà loại bỏ chi phí dựng index trong khi cách khác phải dựng từ đầu mỗi lần, kết luận sẽ lệch. Nếu mỗi phương án xuất số dòng khác nhau, trước hết phải sửa tính đúng rồi mới so tốc độ.

## 12. Quy trình tối ưu có thể áp dụng cho pipeline

```mermaid
flowchart TD
    A[Xác định SLA và kết quả đúng] --> B[Profiling phân bố: N, distinct, skew, fan-out]
    B --> C[Đo baseline từng bước]
    C --> D{Nút thắt chính?}
    D -->|Join| J[Kiểm tra key uniqueness, build side, filter, strategy]
    D -->|Aggregate| G[Giảm row width, partial agg, cardinality, hot key]
    D -->|Sort| S[Top-K, existing order, spill]
    J --> T[Đổi một yếu tố có kiểm soát]
    G --> T
    S --> T
    T --> Q[Kiểm chứng dữ liệu và test edge cases]
    Q --> M[Benchmark cùng workload]
    M --> X{Đạt SLA và correctness?}
    X -->|Chưa| B
    X -->|Có| Y[Triển khai, quan sát drift và điều chỉnh]
```

Một quy trình thực tế:

1. Xác định **kết quả nghiệp vụ**: join loại nào, số hàng kỳ vọng, đơn vị tiền, quy tắc null và thứ tự output.
2. Đo baseline trên dataset tiêu biểu gồm cả đợt cao điểm, ghi số dòng qua từng giai đoạn.
3. Profiling phân bố key và fan-out, phân biệt vấn đề CPU, memory, network, I/O hay skew.
4. Chọn một thay đổi phù hợp: hash lookup, đổi build side, filter sớm, pre-aggregation, top-K, repartition hoặc salting.
5. Chạy test tính đúng trên trường hợp khóa trùng, missing, one-to-many, tie và late event.
6. Đo lại end-to-end cùng tài nguyên, bao gồm chi phí chuẩn bị và ghi dữ liệu.
7. Theo dõi production drift; nếu phân bố thay đổi theo ngày hoặc theo chiến dịch, tối ưu cũ có thể không còn phù hợp.

Đừng bắt đầu bằng tăng số thread hoặc tăng heap khi chưa xác định một hot key, một join fan-out hoặc thao tác sort toàn bộ đang tạo chi phí chính.

## 13. Tình huống vận dụng

**Tình huống A.** Một batch có 5 triệu order và 5.000 customer, mỗi customer ID duy nhất. Code hiện tại lọc toàn bộ danh sách customer cho mỗi order. Bạn sẽ thay bằng gì?

**Hướng giải:** Tạo hash index ở phía customer rồi lookup O(1) kỳ vọng cho mỗi order; đo chi phí dựng index, xử lý khóa không khớp, kiểm chứng số order và tổng tiền sau join.

**Tình huống B.** Một bảng 1 triệu order join bảng tag có 200 dòng cho một khách hàng duy nhất; đầu ra nở gấp hàng chục lần. Có nên chỉ tăng parallelism không?

**Hướng giải:** Trước tiên kiểm tra fan-out đúng nghiệp vụ hay lỗi khóa không unique. Nếu chỉ cần “khách có tag X”, có thể thay bằng phép tồn tại/semijoin. Nếu cần mọi cặp, phải tính chi phí và dung lượng output, rồi mới tối ưu phân vùng.

**Tình huống C.** Sau group-by, có 4 triệu nhóm nhưng UI chỉ cần 20 nhóm lớn nhất. Nên làm gì?

**Hướng giải:** Giữ top 20 bằng heap có comparator và tie-break rõ ràng, O(G log 20) cho bước chọn; nhưng vẫn cần tính đúng tổng của từng nhóm trước đó.

**Tình huống D.** Có 40% sự kiện trên Kafka thuộc một `productId`. Tăng số partition từ 16 lên 128 nhưng một task vẫn chậm. Vì sao?

**Hướng giải:** Các sự kiện cùng key có thể vẫn hội tụ về một partition logic. Kiểm tra skew, khả năng partial aggregation, key salting hai tầng nếu phép toán hỗ trợ, và chi phí checkpoint/state.

**Tình huống E.** Một đội pre-aggregate tổng đơn hàng theo `customerId` rồi join bảng lịch sử thay đổi `tier` theo thời gian. Tổng theo tier bị sai dù chạy nhanh hơn.

**Hướng giải:** Phép join có phiên bản thời gian: các đơn của cùng khách có thể thuộc nhiều tier khác nhau theo `eventTime`. Phải giữ thông tin thời gian khi ghép hoặc thay đổi đơn vị tiền tổng hợp theo phiên bản hiệu lực.

**Tình huống F.** Hai chương trình tính tổng doanh thu bằng `double` trên `parallelStream` cho ra khác nhau vài phần triệu. Có phải lỗi race condition?

**Hướng giải:** Chưa thể kết luận. Thứ tự cộng số thực không kết hợp tuyệt đối và thay đổi khi song song; kiểm tra collector có thread-safe không và chọn biểu diễn tiền tệ chính xác nếu yêu cầu.

## 14. Checklist quyết định tối ưu

- Đã đo N, M, distinct key, hot-key share, fan-out và row width trên dữ liệu đúng mùa cao điểm chưa?
- Join cần inner, left, semijoin hay temporal join? Có xác nhận uniqueness và null semantics?
- Có thể filter hoặc bỏ bớt cột **trước** shuffle/join mà vẫn giữ kết quả không?
- Có thể tiền tổng hợp trước join không? Phép tổng hợp có hỗ trợ merge và giữ đủ khóa/thời gian không?
- Có cần giữ tất cả dòng của mỗi group hay chỉ cần count/sum?
- Có bắt buộc full sort hay chỉ cần top-K? Tie-break đã được định nghĩa chưa?
- Có hot key khiến một partition xử lý quá lâu? Có kế hoạch chia tải đúng tính toán không?
- Với streaming, window, watermark, TTL, late data và cập nhật top-K đã rõ chưa?
- Đã đo memory/GC/shuffle/spill, chi phí dựng index và thời gian end-to-end chưa?
- Đã đối soát số bản ghi và kết quả nghiệp vụ trước/sau tối ưu, rồi theo dõi sự thay đổi phân bố khi chạy thật chưa?

**Ghi nhớ:** Tối ưu `join`, `aggregate` và `sort` bắt đầu từ **hình dạng dữ liệu thực tế**. Hash join hữu ích khi build side vừa bộ nhớ và khóa phù hợp; sort-merge có giá trị khi hai nguồn lớn hoặc đã có thứ tự; tiền tổng hợp chỉ đúng khi giữ được ngữ nghĩa; top-K tránh chi phí full sort khi chỉ cần một phần nhỏ kết quả. Trong DATA_PROCESSING, hãy kết hợp phân tích cardinality, skew, fan-out, trạng thái streaming và phép đo thực tế với kiểm thử tính đúng để cải thiện hiệu năng mà không làm sai dữ liệu.

