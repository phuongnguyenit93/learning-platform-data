# Tổng hợp nhiều cấp và nhóm lồng nhau

Một pipeline bán hàng có thể cần báo cáo doanh thu theo **vùng → thành phố → danh mục**, đồng thời phải có tổng theo thành phố, tổng theo vùng và tổng toàn hệ thống. Nếu chỉ dùng một lệnh `groupBy`, ta mới tạo được các nhóm; nếu cộng những dòng chi tiết và những dòng subtotal lẫn nhau, tổng báo cáo lại bị đếm nhiều lần. Trong streaming và xử lý phân tán, bài toán còn liên quan đến thứ tự gộp kết quả, số lượng trạng thái theo khóa, cửa sổ thời gian, bản ghi đến muộn và khả năng phục hồi sau lỗi.

Bài học thuộc chương **Nhóm và tổng hợp** của module **DATA_PROCESSING**. Chúng ta sẽ thiết kế phép tổng hợp nhiều cấp có hợp đồng rõ ràng, dùng Java Collections và Stream API để triển khai, rồi liên hệ đến các bước chuẩn hóa, lọc, biến đổi, khử trùng lặp, join, xử lý batch/streaming/phân tán và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **khóa nhóm**, **nhóm lá**, **nhóm cha**, **subtotal** và **grand total**.
2. Thiết kế cấu trúc nhóm lồng nhau và phép tổng hợp theo nhiều cấp bằng Java Collections/Stream API.
3. Phân biệt **nhóm theo nhiều trường** với **tạo nhiều cấp báo cáo** và các phép `ROLLUP`, `GROUPING SETS`, `CUBE`.
4. Xác định phép đo nào có thể cộng gộp trực tiếp, phép đo nào phải lưu trạng thái trung gian hoặc xử lý riêng.
5. Lựa chọn cách tổng hợp từng phần trong batch và hệ phân tán để hạn chế shuffle, hot key và dùng bộ nhớ hợp lý.
6. Tổ chức state theo khóa/cửa sổ trong streaming, xử lý late event, retry và checkpoint.
7. Kiểm chứng subtotal, tổng toàn cục, tính duy nhất của khóa nhóm và khả năng tái lập kết quả.

## 2. Ví dụ xuyên suốt: vùng → thành phố → danh mục

Giả sử hệ thống đã có **sáu sự kiện bán hàng hợp lệ**, mỗi sự kiện chỉ được tính một lần, với số tiền lưu bằng đơn vị nhỏ nhất (`amountCents`):

| `orderId` | Vùng | Thành phố | Danh mục | `amountCents` |
|---|---|---|---|---:|
| O-01 | BAC | HA_NOI | PHONE | 1.000 |
| O-02 | BAC | HA_NOI | LAPTOP | 3.000 |
| O-03 | BAC | HAI_PHONG | PHONE | 500 |
| O-04 | NAM | TP_HCM | PHONE | 2.000 |
| O-05 | NAM | TP_HCM | LAPTOP | 4.000 |
| O-06 | NAM | CAN_THO | PHONE | 1.500 |
| **Tổng** | | | | **12.000** |

Nếu báo cáo chỉ cần một dòng cho từng bộ `(region, city, category)`, có **sáu nhóm lá**. Khi cần trình bày theo phân cấp, ta tính thêm các cấp:

```text
Tổng toàn hệ thống: 12.000 (6 đơn)
├── BAC: 4.500 (3 đơn)
│   ├── HA_NOI: 4.000 (2 đơn)
│   │   ├── PHONE: 1.000 (1 đơn)
│   │   └── LAPTOP: 3.000 (1 đơn)
│   └── HAI_PHONG: 500 (1 đơn)
│       └── PHONE: 500 (1 đơn)
└── NAM: 7.500 (3 đơn)
    ├── TP_HCM: 6.000 (2 đơn)
    │   ├── PHONE: 2.000 (1 đơn)
    │   └── LAPTOP: 4.000 (1 đơn)
    └── CAN_THO: 1.500 (1 đơn)
        └── PHONE: 1.500 (1 đơn)
```

Ở đây:

- **Nhóm lá (leaf group)**: bộ khóa đầy đủ `(region, city, category)`.
- **Subtotal cấp thành phố**: gộp mọi danh mục trong `(region, city)`.
- **Subtotal cấp vùng**: gộp mọi thành phố trong `region`.
- **Grand total**: gộp tất cả vùng trong phạm vi báo cáo.

Điều kiện quan trọng là **mỗi dòng nguồn thuộc đúng một nhóm lá** theo hợp đồng dữ liệu. Một đơn hàng có thể được tách thành nhiều dòng chi tiết hợp lệ nếu mô hình dữ liệu là order line; khi đó phải xác định rõ phép đếm là **số dòng** hay **số đơn hàng phân biệt**. Hai kết quả này có thể khác nhau.

## 3. Nhóm theo nhiều trường khác với tổng hợp nhiều cấp

Xét ba biểu thức sau:

```text
GROUP BY (region, city, category)  -> các nhóm lá đầy đủ ba chiều
GROUP BY (region, city)            -> subtotal thành phố trong từng vùng
GROUP BY region                    -> subtotal theo vùng
```

Mỗi biểu thức tạo một tập nhóm **khác nhau**. Nếu chỉ gọi `groupingBy(region, groupingBy(city, groupingBy(category)))`, Java tạo cấu trúc lồng nhau thể hiện nhóm lá; subtotal **chưa tự xuất hiện** dưới dạng giá trị được tính sẵn. Ta có thể đi qua cây nhóm để tính subtotal hoặc tạo nhiều phép tổng hợp theo các bộ khóa khác nhau.

### Cây phân cấp và các chiều báo cáo

Trong ví dụ, thứ tự `region → city → category` được chọn để dễ trình bày báo cáo. Nhưng **category không nhất thiết là cấp con về ngữ nghĩa của city**: cùng một danh mục tồn tại ở nhiều thành phố. Đây là một **thứ tự phân nhóm để báo cáo**, không phải quan hệ cha–con giữa các khái niệm nghiệp vụ.

Đổi thứ tự cấp thành `category → region → city` sẽ tạo một cách trình bày khác. Nếu nghiệp vụ cần **tổng theo category trên toàn quốc**, phép tổng hợp `region → city → category` và các subtotal theo tiền tố của nó **không tự tạo** dòng tổng quốc gia riêng cho từng category; phải thêm bộ khóa nhóm `(category)`.

### Cấu trúc lồng nhau và khóa phẳng

Có hai cách biểu diễn:

| Kiểu biểu diễn | Ví dụ khóa | Phù hợp |
|---|---|---|
| Cây `Map<region, Map<city, Map<category, Summary>>>` | `BAC → HA_NOI → PHONE` | Điều hướng phân cấp, hiển thị cây, tính subtotal theo nhánh |
| `Map<GroupKey, Summary>` với `record GroupKey(region, city, category)` | `(BAC, HA_NOI, PHONE)` | Phân vùng, join, lưu state, ghi bảng kết quả phẳng |

Hai kiểu có thể chuyển đổi qua lại nếu giữ đủ trường khóa. Không nên tạo khóa ghép bằng cách nối chuỗi `region + "|" + city` nếu không có quy tắc escape rõ ràng; dùng `record` hoặc kiểu dữ liệu tổng hợp giúp tránh va chạm khóa.

## 4. Định nghĩa chính xác phép tổng hợp

Với tập bản ghi của một nhóm `G`, hai phép đo cơ bản:

```text
count(G) = số bản ghi đủ điều kiện thuộc G
sum(G)   = tổng amountCents của các bản ghi thuộc G
```

Trong ví dụ:

```text
sum(BAC, HA_NOI, *) = 1.000 + 3.000 = 4.000
sum(BAC, *, *)      = 4.000 + 500 = 4.500
sum(*, *, *)        = 4.500 + 7.500 = 12.000
```

Dấu `*` trong biểu thức trên là **ký hiệu minh họa “mọi giá trị ở cấp đó”**, không phải một mã danh mục được đưa vào dữ liệu. Nếu dữ liệu thật có một giá trị chuỗi `"*"`, phải phân biệt nó với hàng subtotal bằng **trường level/grouping flag**, không dùng một ký tự thay thế mơ hồ.

### Phép đo có thể gộp như thế nào?

| Phép đo | Có thể gộp trực tiếp từ nhóm con? | Trạng thái cần lưu để gộp đúng |
|---|---|---|
| `COUNT(*)` | Có | `count`; cộng các nhóm con |
| `SUM(amount)` | Có | `sum`; cộng các nhóm con |
| `MIN` / `MAX` | Có | `min` / `max`; chọn min/max của nhóm con |
| `AVG(amount)` | **Không** bằng trung bình không trọng số của các AVG con | `sum` và `count` |
| Tỷ lệ thành công | **Không** bằng trung bình không trọng số các tỷ lệ con | `successCount` và `totalCount` |
| `COUNT(DISTINCT customerId)` | Không bằng tổng distinct của các nhóm con nếu khách hàng xuất hiện ở nhiều nhóm | Tập ID, thuật toán distinct phân tán hoặc sketch có thể hợp nhất |
| Median, percentile chính xác | Không thể suy ra từ các median của nhóm con | Dữ liệu đủ để tính lại hoặc cấu trúc thống kê phù hợp |
| Top-k sản phẩm | Không thể cộng các danh sách top-k như một con số | Thứ hạng/candidate và bộ đếm đủ để hợp nhất theo hợp đồng |

Ví dụ ở vùng BAC, thành phố HA_NOI có trung bình `4.000/2 = 2.000` cent/đơn; HAI_PHONG có trung bình `500/1 = 500` cent/đơn. Trung bình hai số đó là `1.250`, **sai** nếu hỏi trung bình mỗi đơn hàng của cả vùng. Kết quả đúng là:

```text
AVG(BAC) = (sum(HA_NOI) + sum(HAI_PHONG))
           / (count(HA_NOI) + count(HAI_PHONG))
         = (4.000 + 500) / (2 + 1)
         = 1.500 cent / đơn
```

Tương tự, nếu khách hàng X mua ở HA_NOI và HAI_PHONG, cộng hai `COUNT(DISTINCT customerId)` sẽ đếm X hai lần. Những phép đo không cộng trực tiếp được phải có hợp đồng trạng thái trung gian riêng.

## 5. Java 17: triển khai nhóm lồng nhau và subtotal

Đoạn mã dưới đây:

1. Tạo `record Order` bất biến cho sự kiện đã chuẩn hóa.
2. Gom theo **vùng → thành phố → danh mục** bằng các `groupingBy` lồng nhau.
3. Dùng `Summary(count, amountCents)` để gộp số lượng và số tiền; `Math.addExact` phát hiện tràn số.
4. Đi qua cây nhóm lá để tính subtotal thành phố, vùng và grand total **mỗi cấp đúng một lần**.
5. Dùng `TreeMap` để kết quả ví dụ có thứ tự khóa ổn định khi in.

```java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class NestedGroupingDemo {
    record Order(
            String orderId,
            String region,
            String city,
            String category,
            long amountCents
    ) {}

    record Summary(long count, long amountCents) {
        static final Summary ZERO = new Summary(0L, 0L);

        Summary plus(Summary other) {
            return new Summary(
                    Math.addExact(count, other.count()),
                    Math.addExact(amountCents, other.amountCents())
            );
        }
    }

    static Summary contribution(Order order) {
        return new Summary(1L, order.amountCents());
    }

    static Map<String, Map<String, Map<String, Summary>>> groupLeaves(
            List<Order> orders
    ) {
        return orders.stream().collect(
                Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collectors.groupingBy(
                                Order::city,
                                TreeMap::new,
                                Collectors.groupingBy(
                                        Order::category,
                                        TreeMap::new,
                                        Collectors.reducing(
                                                Summary.ZERO,
                                                NestedGroupingDemo::contribution,
                                                Summary::plus
                                        )
                                )
                        )
                )
        );
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("O-01", "BAC", "HA_NOI", "PHONE", 1000),
                new Order("O-02", "BAC", "HA_NOI", "LAPTOP", 3000),
                new Order("O-03", "BAC", "HAI_PHONG", "PHONE", 500),
                new Order("O-04", "NAM", "TP_HCM", "PHONE", 2000),
                new Order("O-05", "NAM", "TP_HCM", "LAPTOP", 4000),
                new Order("O-06", "NAM", "CAN_THO", "PHONE", 1500)
        );

        Map<String, Map<String, Map<String, Summary>>> leaves =
                groupLeaves(orders);

        Map<String, Map<String, Summary>> byRegionAndCity =
                new TreeMap<>();
        Map<String, Summary> byRegion = new TreeMap<>();
        Summary grandTotal = Summary.ZERO;

        for (var regionEntry : leaves.entrySet()) {
            Map<String, Summary> cityTotals = new TreeMap<>();
            Summary regionTotal = Summary.ZERO;

            for (var cityEntry : regionEntry.getValue().entrySet()) {
                Summary cityTotal = Summary.ZERO;
                for (Summary leaf : cityEntry.getValue().values()) {
                    cityTotal = cityTotal.plus(leaf);
                }

                cityTotals.put(cityEntry.getKey(), cityTotal);
                regionTotal = regionTotal.plus(cityTotal);
            }

            byRegionAndCity.put(regionEntry.getKey(), cityTotals);
            byRegion.put(regionEntry.getKey(), regionTotal);
            grandTotal = grandTotal.plus(regionTotal);
        }

        System.out.println("Chi tiết theo thành phố:");
        System.out.println(byRegionAndCity);
        System.out.println("Tổng theo vùng:");
        System.out.println(byRegion);
        System.out.println("Tổng toàn cục:");
        System.out.println(grandTotal);
    }
}
```

Kết quả chính:

```text
Chi tiết theo thành phố:
{BAC={HAI_PHONG=Summary[count=1, amountCents=500],
      HA_NOI=Summary[count=2, amountCents=4000]},
 NAM={CAN_THO=Summary[count=1, amountCents=1500],
      TP_HCM=Summary[count=2, amountCents=6000]}}

Tổng theo vùng:
{BAC=Summary[count=3, amountCents=4500],
 NAM=Summary[count=3, amountCents=7500]}

Tổng toàn cục:
Summary[count=6, amountCents=12000]
```

Kết quả được trình bày lại trên nhiều dòng cho dễ đọc; `Map.toString()` thực tế có thể in trên một dòng. Bất biến rõ ràng là `4.500 + 7.500 = 12.000` và `3 + 3 = 6`.

### Tại sao lưu cả `count` và `sum`?

`Summary` là **trạng thái tổng hợp có thể hợp nhất** (*mergeable accumulator*). Từ `(count, sum)` ta tính được trung bình khi `count > 0`. Khi gộp từ thành phố lên vùng, cộng hai thành phần là đủ. Nếu chỉ lưu `average` ở nhóm lá thì không thể gộp chính xác các nhóm có số lượng khác nhau.

Trong chương trình demo, `TreeMap` có chi phí thao tác theo `O(log G)` với số nhóm `G` trong nhánh liên quan. Nếu chỉ cần tốc độ lookup và không quan tâm thứ tự khóa, `HashMap` thường thích hợp hơn. Tránh gom mọi bản ghi vào `List` theo nhóm nếu chỉ cần `count`/`sum`: thao tác `groupingBy(key, toList())` giữ cả phần tử đầu vào, làm bộ nhớ tăng theo `N` thay vì chủ yếu theo số nhóm.

### Một khóa phẳng thay cho cấu trúc lồng nhau

Khi cần chuyển dữ liệu qua network hoặc lưu state theo khóa, có thể định nghĩa:

```java
record GroupKey(String region, String city, String category) {}

Map<GroupKey, Long> amounts = orders.stream().collect(
        Collectors.groupingBy(
                order -> new GroupKey(
                        order.region(), order.city(), order.category()),
                Collectors.summingLong(Order::amountCents)
        )
);
```

Đây là ví dụ dùng trong cùng lớp có kiểu `Order` ở trên. Cấu trúc phẳng tương đương cấp nhóm lá, **không tạo subtotal**. Trong chương trình thực tế, cần kiểm tra không có `null` ở các trường dùng làm khóa hoặc xác định chính sách cho giá trị thiếu trước khi gọi `groupingBy`; collector này không chấp nhận khóa phân nhóm `null`.

## 6. Một phép tổng hợp nhiều cấp khác: `ROLLUP` và `GROUPING SETS` trong SQL

Nhiều hệ quản trị hỗ trợ tạo các dòng subtotal trực tiếp:

```sql
-- Ví dụ theo cú pháp PostgreSQL.
SELECT
    region,
    city,
    category,
    COUNT(*) AS order_count,
    SUM(amount_cents) AS total_cents,
    GROUPING(region) AS region_aggregated,
    GROUPING(city) AS city_aggregated,
    GROUPING(category) AS category_aggregated
FROM orders
WHERE status = 'PAID'
GROUP BY ROLLUP (region, city, category)
ORDER BY
    GROUPING(region), region,
    GROUPING(city), city,
    GROUPING(category), category;
```

`ROLLUP(region, city, category)` tạo bốn cấp nhóm theo **tiền tố khóa**:

```text
(region, city, category)  -- nhóm lá
(region, city)            -- subtotal thành phố
(region)                  -- subtotal vùng
()                        -- grand total
```

Ở những dòng subtotal, SQL thường hiển thị `NULL` cho cột được gộp. Tuy nhiên, `NULL` cũng có thể là **giá trị thật trong dữ liệu nguồn**. Vì vậy, dùng `GROUPING(column)` (hoặc cơ chế tương đương của hệ quản trị) để phân biệt “được tổng hợp lên cấp cao” với “dữ liệu thiếu”. Không dựa riêng vào giá trị `NULL` để nhận diện tổng phụ.

**Cảnh báo khi tính tổng báo cáo:** đầu ra `ROLLUP` chứa **cả chi tiết lẫn subtotal**. Không thể tiếp tục `SUM(total_cents)` trên toàn bộ các dòng này để tính tổng toàn hệ thống, vì mỗi sự kiện được thể hiện ở nhiều cấp. Hãy chọn đúng cấp, ví dụ dòng grand total, hoặc chỉ gộp nhóm lá.

### Tổng theo danh mục toàn quốc cần bộ khóa khác

`ROLLUP(region, city, category)` **không** sinh dòng `(category)` tổng toàn quốc. Nếu cần tổng theo từng danh mục bất kể vùng và thành phố, hãy khai báo tập nhóm tường minh:

```sql
SELECT
    region,
    city,
    category,
    COUNT(*) AS order_count,
    SUM(amount_cents) AS total_cents,
    GROUPING(region) AS region_aggregated,
    GROUPING(city) AS city_aggregated,
    GROUPING(category) AS category_aggregated
FROM orders
WHERE status = 'PAID'
GROUP BY GROUPING SETS (
    (region, city, category),
    (region, city),
    (region),
    (category),
    ()
);
```

Với dữ liệu minh họa, dòng `(category = PHONE)` toàn quốc có `5.000` cent từ bốn đơn; dòng `(category = LAPTOP)` có `7.000` cent từ hai đơn. Đây là **một cách nhìn khác trên cùng dữ liệu**, không phải hai khoản tiền mới cộng thêm.

`CUBE` có thể sinh mọi tập con của các chiều nhóm, phù hợp một số báo cáo đa chiều nhưng làm số grouping set tăng nhanh khi số chiều lớn. Không dùng `CUBE` mặc định khi báo cáo chỉ cần vài cấp xác định; chi phí tính toán và lượng dòng kết quả có thể tăng đáng kể.

## 7. Tránh đếm hai lần và xác định đơn vị dữ liệu

Một lỗi khó phát hiện là **cộng lẫn nhóm lá với nhóm cha**. Ví dụ:

```text
BAC / HA_NOI / PHONE = 1.000
BAC / HA_NOI / LAPTOP = 3.000
BAC / HA_NOI / ALL_CATEGORIES = 4.000
```

Nếu cộng ba giá trị, kết quả là `8.000` thay vì `4.000`. Dòng `ALL_CATEGORIES` là subtotal, không phải một giao dịch độc lập.

Nên ghi rõ trong schema kết quả:

- `groupingLevel` hoặc các cờ `GROUPING` để định danh cấp tổng hợp.
- Các trường khóa tương ứng với từng cấp, giữ `null` cho dữ liệu thiếu theo hợp đồng.
- `metricCount`, `sumAmountCents` và các trạng thái trung gian được phép gộp.
- `windowStart`/`windowEnd` nếu dữ liệu được tổng hợp theo cửa sổ.
- `aggregationVersion` hoặc phiên bản quy tắc khi cần đối soát.

Một cách đặt tên subtotal như `"ALL"` trong khóa dễ gây nhầm nếu dữ liệu nguồn cũng có danh mục thực sự tên "ALL". Cờ cấp nhóm tránh xung đột và thuận tiện cho downstream.

### Cẩn thận với join trước khi tổng hợp

Giả sử đơn hàng `O-01` khớp hai dòng danh mục tham chiếu do mapping bị trùng. Join một-nhiều có thể biến một đơn hàng thành hai dòng, khiến `COUNT` và `SUM` tăng gấp đôi ở nhóm lá; tất cả subtotal phía trên cũng sai. Kiểm tra **cardinality của join** và ràng buộc duy nhất của bảng tra cứu trước khi kết luận thuật toán gom nhóm có lỗi.

Tương tự, khi nguồn gửi lại cùng `eventId`, pipeline phải áp dụng chính sách khử trùng lặp **trước bước tính số liệu** nếu nghiệp vụ yêu cầu mỗi sự kiện chỉ đóng góp một lần. Đếm `order line` theo danh mục cũng khác đếm `orderId` phân biệt; phải xác định đơn vị đo.

## 8. Tổng hợp từng phần: cách gộp kết quả phân tán

Với `COUNT` và `SUM`, phép gộp trạng thái có dạng:

```text
Summary(count1, sum1) ⊕ Summary(count2, sum2)
  = Summary(count1 + count2, sum1 + sum2)
```

Phép cộng này có tính kết hợp trên miền giá trị được biểu diễn an toàn; `Summary(0, 0)` là phần tử trung hòa. Nhờ đó, nhiều worker có thể tổng hợp **cục bộ** rồi gửi chỉ các trạng thái trung gian để hợp nhất:

```mermaid
flowchart LR
    A[File / events] --> B[Chuẩn hóa, lọc và dedup]
    B --> C[Worker A: partial nhóm lá]
    B --> D[Worker B: partial nhóm lá]
    B --> E[Worker C: partial nhóm lá]
    C --> F[Merge theo khóa nhóm lá]
    D --> F
    E --> F
    F --> G[Tổng thành phố]
    G --> H[Tổng vùng]
    H --> I[Grand total]
    F --> J[Bảng chi tiết]
    G --> J
    H --> J
    I --> J
```

**Ví dụ:** hai worker giữ một phần doanh thu `BAC/HA_NOI/PHONE`. Worker A có `Summary(2, 1.500)`, Worker B có `Summary(3, 3.000)`; bộ hợp nhất trả `Summary(5, 4.500)`. Không cần gửi cả năm đơn hàng qua mạng nếu mục tiêu chỉ cần count/sum.

Điểm đáng chú ý: **merge nhóm lá trước rồi mới roll up** giúp kết quả dễ kiểm chứng. Nếu một worker gửi cả subtotal và nhóm lá, bộ tổng hợp phía sau phải nhận biết cấp nhóm để tránh cộng đôi. Khi cần tối ưu hơn, có thể tính các cấp trực tiếp trong một lần duyệt, nhưng cần định danh cấp nhóm và kiểm tra mỗi input đóng góp đúng một lần ở **mỗi cấp** được yêu cầu.

### Chi phí và độ lệch khóa

Gọi `N` là số bản ghi, `G` là số nhóm lá phân biệt.

- Với hash aggregation, thời gian kỳ vọng cho việc cập nhật trạng thái thường gần `O(N)` và bộ nhớ gần `O(G)`, chưa kể overhead và state bổ sung.
- Với cây nhóm `TreeMap`, phép truy cập/cập nhật theo khóa có chi phí logarithmic và kết quả theo thứ tự khóa, nhưng không tự tạo thứ tự theo tổng doanh thu.
- Với `groupingBy(key, toList())`, mọi record được giữ lại trong danh sách nhóm, có thể đòi bộ nhớ theo `O(N)`.
- Trong xử lý phân tán, shuffle mọi record theo khóa có thể đắt hơn truyền **partial aggregates**. Tuy nhiên, một khóa rất nóng hoặc một nhóm cha lớn vẫn có thể tạo điểm nghẽn ở bước merge hoặc xuất báo cáo.

Nếu chỉ một vùng chứa phần lớn đơn hàng, worker phụ trách nhóm vùng đó có thể quá tải. Chia nhóm trung gian theo `(region, shard)`, tính partial sum/count rồi gộp theo `region` là hợp lệ cho phép cộng. Với `COUNT(DISTINCT)` hoặc phép tổng hợp cần thứ tự, cách chia và gộp phải được thiết kế riêng; không áp dụng công thức sum/count một cách máy móc.

## 9. Streaming: nhóm nhiều cấp trên cửa sổ thời gian

Batch có điểm kết thúc xác định; một luồng vô hạn **không có grand total cuối cùng** trừ khi định nghĩa thêm phạm vi. Thông thường, ta tổng hợp **theo cửa sổ** như 5 phút hoặc theo phiên, ví dụ khóa state:

```text
(windowStart, region, city, category) -> Summary(count, sum)
```

Khi muốn tạo subtotal, cần thêm khóa cấp:

```text
(windowStart, region, city) -> subtotal thành phố
(windowStart, region)       -> subtotal vùng
(windowStart)               -> tổng của cửa sổ
```

Nếu dùng một bảng state chứa nhiều cấp, nên định danh `groupingLevel` rõ ràng. Một sự kiện cập nhật nhóm lá và có thể cập nhật các subtotal trực tiếp, nhưng phải bảo đảm không để việc ghi lỗi giữa chừng làm cập nhật một số cấp mà bỏ sót các cấp khác.

### Event time, watermark và allowed lateness

Giả sử cửa sổ tumbling `[10:00, 10:05)` sử dụng **event time**. Sự kiện xảy ra lúc 10:04 nhưng được xử lý lúc 10:08 vẫn thuộc cửa sổ 10:00–10:05 theo hợp đồng event time, dù đến sau.

Hệ streaming dùng watermark và chính sách allowed lateness để quyết định khi nào có thể chốt hoặc dọn state của cửa sổ. Một sự kiện đến muộn nhưng còn được chấp nhận có thể:

1. Cập nhật nhóm lá liên quan.
2. Cập nhật subtotal thành phố, vùng và toàn cửa sổ tương ứng.
3. Phát **cập nhật/upsert/retraction** cho những kết quả tạm thời đã công bố, theo khả năng của sink.

Không chỉ cập nhật nhóm lá mà quên subtotal đã phát. Nếu cửa sổ đã hết hạn, cần chính sách riêng cho bản ghi quá muộn: loại có ghi nhận, lưu để đối soát hoặc chạy sửa/bổ sung kết quả. Watermark là tín hiệu tiến độ; không phải cam kết tuyệt đối rằng không còn late event.

### Giới hạn state và backpressure

Số entry state phụ thuộc vào **số bộ khóa ở mọi cấp đang còn hoạt động** nhân với số cửa sổ còn mở. Một vùng có nhiều thành phố/danh mục, hoặc một khóa thiếu dữ liệu được gộp thành `UNKNOWN`, có thể làm state và tải rất lệch. Cần đo:

- Số nhóm lá và subtotal ở mỗi cửa sổ; state size, số cửa sổ còn mở.
- Throughput, consumer lag, thời gian chờ downstream, độ trễ checkpoint.
- Tần suất cập nhật nhóm nóng, kích thước state của từng worker.
- Số late event và số lần cập nhật/công bố lại kết quả.

Khi downstream chậm, áp dụng backpressure hoặc giới hạn bản ghi đang chờ. Không lưu vô hạn mọi record thô chỉ để tính các subtotal có thể gộp từ state nhỏ hơn. Với nghiệp vụ cần xuất lại lịch sử chính xác, phải cân nhắc state bền vững, thời gian lưu và chính sách đóng cửa sổ.

## 10. Kết hợp Java Stream API với pipeline nhiều công đoạn

Trước khi gom nhóm, pipeline thường đi qua:

```text
Nguồn dữ liệu
  -> đọc / giải mã
  -> chuẩn hóa region, city, category, amount
  -> xác thực schema
  -> lọc theo điều kiện nghiệp vụ
  -> khử trùng lặp theo khóa sự kiện (nếu cần)
  -> join dữ liệu tham chiếu đã kiểm chứng
  -> nhóm lá và tổng hợp
  -> tạo subtotal / các bộ khóa tổng hợp khác
  -> xếp thứ tự kết quả và ghi báo cáo
```

Thứ tự các công đoạn có thể thay đổi kết quả. Ví dụ:

- **Chuẩn hóa trước `groupBy`:** `"Hà Nội"` và `" HA_NOI "` không tạo hai nhóm nếu đã có quy tắc canonical chung.
- **Lọc trước tổng hợp:** nếu chỉ tính đơn đã thanh toán, không đưa đơn bị hủy vào state.
- **Dedup trước tính count/sum:** ngăn bản gửi lại làm tăng doanh thu nhiều lần.
- **Join đúng cardinality:** tránh nhân đôi record khi bảng mapping không duy nhất.
- **Sắp xếp sau tổng hợp:** xếp vùng theo doanh thu giảm dần; `TreeMap` theo tên vùng không tương đương bảng xếp hạng doanh thu.

### Lưu ý khi chạy song song bằng Stream API

`Collectors.reducing` trong ví dụ dùng `Summary` bất biến nên việc hợp nhất không sửa chung một accumulator. Tuy nhiên, `parallelStream()` không đồng nghĩa với hệ thống stream processing phân tán có state, watermark, checkpoint và backpressure. Cần đánh giá lợi ích song song bằng số đo thực tế; nhiều nhóm nhỏ, thứ tự đầu vào, bộ nhớ collector và chi phí kết hợp map có thể làm lợi ích thấp.

Không chia sẻ một `HashMap` mutable rồi gọi `forEach` song song để cập nhật `merge` mà không có đồng bộ đúng. Nếu muốn dùng concurrent collector, phải xem cả yêu cầu thứ tự, tính chất bộ gom và kiểu accumulator, không chỉ thay tên map bằng `ConcurrentHashMap`.

## 11. Thiết kế kết quả cho API hoặc báo cáo

Một bảng dữ liệu phẳng thường dễ truyền qua API hoặc lưu ở kho phân tích hơn cây `Map` lồng nhau. Có thể biểu diễn:

| `level` | `region` | `city` | `category` | `count` | `amountCents` |
|---|---|---|---|---:|---:|
| LEAF | BAC | HA_NOI | PHONE | 1 | 1.000 |
| LEAF | BAC | HA_NOI | LAPTOP | 1 | 3.000 |
| CITY | BAC | HA_NOI | *(all)* | 2 | 4.000 |
| REGION | BAC | *(all)* | *(all)* | 3 | 4.500 |
| REGION | NAM | *(all)* | *(all)* | 3 | 7.500 |
| GRAND | *(all)* | *(all)* | *(all)* | 6 | 12.000 |

Trong bảng này, ký hiệu *(all)* chỉ dùng để minh họa cột đã được gộp; khi triển khai nên có `level` hoặc grouping flag, và phân biệt với giá trị `null`/`UNKNOWN` thật. Danh sách là **một phần trích ra của báo cáo**, không phải toàn bộ nhóm lá và subtotal.

Một API có thể trả cả cây phân cấp và các trường subtotal ngay tại nút cha, nhưng cần tài liệu giải thích rằng subtotal cha **bao gồm** các nút con. Nếu màn hình cộng tất cả giá trị ở mọi cấp thì vẫn sẽ đếm nhiều lần; schema/contract phải giúp consumer tránh thao tác đó.

### Sắp thứ tự báo cáo

Nếu cần vùng có doanh thu cao nhất hiển thị trước, hãy sắp **các dòng cấp REGION theo amount giảm dần**, sau đó theo mã vùng để hòa điểm. Nếu cần sắp danh mục con theo doanh thu tại mỗi thành phố, hãy thực hiện ở **từng nhánh thành phố**. Thứ tự các khóa trong `TreeMap` chỉ là thứ tự theo tên khóa, không phải thứ hạng số tiền.

## 12. Kiểm chứng tính đúng đắn

### Bất biến trên dữ liệu ví dụ

Với sáu đơn hợp lệ và không trùng:

```text
sumAmount(source) = 12.000

sum(leaf.amount) = 12.000
sum(CITY subtotal.amount) = 12.000
sum(REGION subtotal.amount) = 12.000
GRAND.amount = 12.000

sum(leaf.count) = 6
sum(CITY subtotal.count) = 6
sum(REGION subtotal.count) = 6
GRAND.count = 6
```

Những tổng này bằng nhau **khi xét riêng từng cấp** có phân hoạch hoàn chỉnh và không chồng lấn trên cùng tập đầu vào. Không cộng các tổng của **mọi cấp** với nhau. Nếu dữ liệu đã lọc/khử trùng hoặc bị nhân lên do join nhiều-nhiều, mẫu số và bất biến phải được điều chỉnh theo chính xác tập bản ghi được phép đóng góp.

### Một số kiểm tra triển khai

| Ca kiểm thử | Điều mong đợi |
|---|---|
| Không có bản ghi hợp lệ | Grand total là zero nếu hợp đồng yêu cầu; danh sách nhóm lá rỗng |
| Một bản ghi | Một leaf, các subtotal và grand total bằng đóng góp của bản ghi |
| Nhiều bản ghi cùng ba khóa | Leaf gộp đúng count/sum; không tạo thêm leaf |
| Một thành phố có nhiều danh mục | Subtotal thành phố bằng tổng các danh mục trong thành phố |
| Một vùng có nhiều thành phố | Subtotal vùng bằng tổng subtotal các thành phố |
| Cùng tên thành phố ở hai vùng | Phải phân biệt bằng bộ khóa `(region, city)` |
| Mã vùng/thành phố/danh mục thiếu | Áp đúng chính sách invalid/UNKNOWN; không gộp nhầm |
| Số tiền lớn gần `Long.MAX_VALUE` | `Math.addExact` phát hiện overflow, không tạo kết quả sai |
| Một khách mua ở hai thành phố | `COUNT(DISTINCT customerId)` cấp vùng không bằng tổng distinct từng thành phố |
| Join mapping bị trùng | Phát hiện số dòng tăng bất thường trước khi tổng hợp |
| Partial aggregation của nhiều worker | Gộp về cùng bộ khóa cho kết quả tương đương xử lý một worker |
| Late event được chấp nhận | Cập nhật leaf và **mọi subtotal liên quan**; kết quả sink nhất quán |
| Restart sau lỗi/checkpoint | Không cộng đóng góp hai lần hoặc bỏ mất bản ghi |

### Đối chiếu hai cách tính

Một phương pháp kiểm chứng thực tế là tính grand total **trực tiếp từ nguồn đã qua lọc/khử trùng** và so sánh với grand total **gộp từ các nhóm lá**. Nếu lệch, kiểm tra:

1. Có bản ghi nào bị loại hoặc nhân đôi khi join?
2. Các alias/khóa đã được chuẩn hóa nhất quán chưa?
3. Có một cấp nhóm bị tính hai lần hoặc bỏ sót khi roll up không?
4. Có dữ liệu thiếu, null, số âm hoàn tiền hay overflow không?
5. Có worker/cửa sổ nào áp dụng phiên bản mapping khác, nhận late event hoặc phát lại chưa?

Với phép trung bình, so sánh `totalSum / totalCount` với trung bình cấp cao đã tính từ accumulator, **không** so sánh với trung bình không trọng số các trung bình con.

## 13. Những sai lầm thường gặp

1. **Cho rằng `groupingBy` lồng nhau tự tính subtotal.** Nó chỉ tạo cấu trúc nhóm; cần thêm bước tổng hợp cấp trên.
2. **Cộng lẫn leaf với subtotal và grand total.** Một đơn bị tính nhiều lần.
3. **Gộp trung bình bằng trung bình các trung bình.** Sai khi kích thước nhóm con khác nhau.
4. **Cộng `COUNT(DISTINCT)` của nhóm con.** Trùng khách hàng giữa các nhóm làm số lượng bị đếm nhiều lần.
5. **Dùng mã `"ALL"` hoặc `null` để nhận diện subtotal mà không có cờ cấp.** Có thể lẫn với giá trị thật.
6. **Nhầm phân cấp trình bày với mọi chiều phân tích.** `ROLLUP(region, city, category)` không tạo tổng `category` toàn quốc.
7. **Dùng `groupingBy(toList())` cho bài toán chỉ cần sum/count.** Lưu toàn bộ record không cần thiết.
8. **Bỏ qua độ lệch khóa.** Một vùng hoặc danh mục nóng có thể làm nghẽn worker hoặc tăng state.
9. **Cập nhật nhóm lá nhưng quên subtotal khi late event tới.** Báo cáo giữa các cấp mâu thuẫn.
10. **Cập nhật state khi retry không gắn checkpoint/offset.** Đầu ra có thể bị cộng hai lần.
11. **Cho rằng `TreeMap` sắp theo tổng doanh thu.** Nó sắp theo khóa, không sắp theo phép đo.
12. **Không kiểm tra cardinality của join hoặc hợp đồng dedup.** Lỗi trước nhóm vẫn lan lên mọi cấp tổng hợp.

## 14. Câu hỏi và bài tập vận dụng

**Bài 1 — Tính subtotal.** Từ sáu đơn ở mục 2, hãy lập bảng `(region, city, category)`, subtotal theo `(region, city)`, theo `region` và grand total. Giải thích vì sao cộng mọi dòng của bảng vừa lập cho kết quả sai.

**Bài 2 — Trung bình có trọng số.** Vùng BAC có thành phố HA_NOI (2 đơn, 4.000 cent) và HAI_PHONG (1 đơn, 500 cent). Hãy tính trung bình mỗi đơn của vùng theo hai cách và giải thích cách nào đúng.

**Bài 3 — Distinct không cộng trực tiếp.** Khách X mua ở HA_NOI và HAI_PHONG, khách Y chỉ mua ở HA_NOI. Hãy tính distinct customer theo từng thành phố và theo vùng, rồi chỉ ra vì sao không thể cộng số distinct thành phố để ra số distinct vùng.

**Bài 4 — Chọn `GROUPING SETS`.** Báo cáo cần chi tiết theo `(region, city, category)`, tổng theo vùng và tổng theo category toàn quốc, nhưng không cần subtotal thành phố. Hãy viết tập khóa nhóm cần thiết. Tại sao chỉ dùng `ROLLUP(region, city, category)` chưa đủ?

**Bài 5 — Java.** Sửa ví dụ `NestedGroupingDemo` để tính thêm `MIN(amountCents)` và `MAX(amountCents)` cho mỗi nhóm, nhưng không giữ danh sách toàn bộ các đơn hàng. Mô tả accumulator và phép gộp cần thay đổi.

**Bài 6 — Phân tán.** Hai worker mỗi bên xử lý một nửa dữ liệu rồi gửi partial `Summary` cho cùng khóa `(BAC, HA_NOI, PHONE)`. Hãy giải thích cách merge, bất biến cần kiểm tra và hành vi khi một partial được phát lại do retry.

**Bài 7 — Streaming.** Một sự kiện thuộc cửa sổ 10:00–10:05 đến sau khi báo cáo tạm thời đã được phát. Hãy nêu các khóa state và các cấp kết quả cần cập nhật, cùng yêu cầu đối với sink để tránh hiển thị subtotal cũ.

**Bài 8 — Chất lượng dữ liệu.** Một bảng mapping biến một danh mục nguồn thành hai dòng vì khóa tra cứu bị trùng. Hãy cho biết số dòng, tổng tiền ở leaf và subtotal có thể bị ảnh hưởng thế nào, rồi đề xuất kiểm tra trước khi chạy nhóm.

## 15. Ghi nhớ

**Tổng hợp nhiều cấp** là việc tính cùng một phép đo trên **nhiều bộ khóa và nhiều phạm vi**. **Nhóm lồng nhau** là một cách tổ chức nhóm theo phân cấp để thao tác và trình bày dữ liệu. Hai khái niệm có liên quan nhưng không đồng nhất: tạo cây nhóm lá chưa phải tạo đầy đủ subtotal. Trong DATA_PROCESSING, hãy định nghĩa rõ đơn vị dữ liệu, khóa nhóm, cấp tổng hợp, phép gộp hợp lệ và hợp đồng thời gian; sau đó dùng `Map`/`groupingBy`, `ROLLUP` hoặc `GROUPING SETS` theo nhu cầu.

Đối với `SUM` và `COUNT`, các trạng thái trung gian gộp được giúp tính subtotal, tổng toàn cục và partial aggregate phân tán hiệu quả. Đối với `AVG`, distinct, median hay top-k, phải lưu đủ trạng thái để gộp đúng. Cuối cùng, kiểm chứng mỗi cấp **riêng biệt** với cùng tập đầu vào, theo dõi trạng thái/cửa sổ khi streaming và không để retry, join nhiều-nhiều hoặc nhóm nóng làm sai kết quả nghiệp vụ.
