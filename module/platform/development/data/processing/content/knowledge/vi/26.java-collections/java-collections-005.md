# Dùng Map để nhóm, đếm và tra cứu dữ liệu đối ứng

> **Chương:** Collections trong Java  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Giả sử hệ thống bán hàng nhận hàng triệu dòng giao dịch. Mỗi dòng có `orderId`, `customerId`, khu vực, đơn vị tiền tệ, số tiền và trạng thái. Một yêu cầu phân tích cần trả lời ba câu hỏi:

1. Có bao nhiêu đơn hàng đã thanh toán theo từng khách hàng hoặc nhóm khách hàng?
2. Doanh thu và số giao dịch theo `(region, currency, customerSegment)` là bao nhiêu?
3. Khi một đơn hàng chỉ có `customerId`, làm sao tra nhanh thông tin khách hàng trong một bảng tham chiếu khác, mà không duyệt lại cả bảng mỗi lần?

Ba câu hỏi trên đều liên quan tới **khóa**. Trong Java, `Map<K,V>` là một công cụ cơ bản để chuyển bài toán “duyệt mọi cặp bản ghi” thành “xây chỉ mục theo khóa rồi tra cứu/cập nhật”. Khi chọn đúng khóa, value, phạm vi dữ liệu và chính sách trùng lặp, `Map` có thể làm nền tảng cho **grouping**, **counting**, **aggregation**, **deduplication** và **join/enrichment**.

Tuy nhiên, `Map` không tự bảo đảm kết quả nghiệp vụ đúng. Nếu hai nguồn ghi mã vùng khác chuẩn, khóa có thể bị tách. Nếu `customerId` không duy nhất, một `Map` đơn trị có thể giấu bản ghi trùng. Nếu chỉ dùng `put`, phiên bản mới có thể bị ghi đè hoặc dữ liệu tham chiếu cũ bị thay vô tình. Nếu chia sẻ `HashMap` mutable giữa nhiều thread, kết quả có thể sai hoặc bị race. Nếu source replay một giao dịch, `merge` doanh thu có thể cộng tiền hai lần dù code không ném exception.

**Nguyên tắc trung tâm:** `Map` giúp tổ chức dữ liệu theo một **hàm định danh khóa** và một **hợp đồng giá trị**. Muốn dùng đúng trong DATA_PROCESSING, phải xác định: *mỗi khóa đại diện điều gì, có bao nhiêu bản ghi được phép trùng khóa, value lưu raw records hay state tổng hợp, lookup thiếu thì xử lý thế nào, và các lần retry/correction được phản ánh ra sao*.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích `Map<K,V>`, key uniqueness, `equals`/`hashCode`, tính bất biến của khóa và quan hệ giữa `Map` với grouping/join.
2. Chọn `HashMap`, `LinkedHashMap`, `TreeMap`, `ConcurrentHashMap` hoặc map bất biến theo nhu cầu thứ tự, hiệu năng, đồng thời và ownership.
3. Dùng `get`, `getOrDefault`, `containsKey`, `putIfAbsent`, `merge`, `computeIfAbsent`, `compute` đúng semantics, tránh đánh đồng “không tồn tại” với “giá trị null”.
4. Đếm số bản ghi theo khóa bằng vòng lặp `Map.merge` hoặc `Collectors.groupingBy(..., counting())` mà không cần giữ mọi bản ghi.
5. Tạo accumulator cho count, sum, min/max và average; biết khi nào `groupingBy` mặc định giữ `List` có thể tốn bộ nhớ.
6. Tạo chỉ mục `Map<Id, Reference>` cho lookup one-to-one/many-to-one, phát hiện duplicate/conflict và phân biệt `NOT_FOUND` với lỗi hạ tầng.
7. Triển khai ví dụ Java 17 độc lập: lập chỉ mục khách hàng, khử trùng lặp đơn hàng, join, nhóm theo ba chiều, đếm và cộng tiền bằng `BigDecimal`, đối chiếu với Stream API.
8. Phân tích độ phức tạp theo số input `N`, số reference `M`, số khóa `K` và số dòng join `E`; tránh các giả định Big-O không được bảo đảm.
9. Áp dụng vào batch, streaming, keyed/window state và phân tán mà không mất dữ liệu khi retry hoặc làm sai checkpoint.
10. Viết bộ kiểm thử cho khóa trùng, null, dữ liệu không tìm thấy, cardinality, currency, ordering, concurrency và replay.

## 2. `Map<K,V>` lưu điều gì và không lưu điều gì?

Trong Java, một `Map<K,V>` ánh xạ **mỗi khóa K** tới tối đa **một value V** tại một thời điểm. Đó là tính chất của cấu trúc dữ liệu, **không phải** khẳng định mỗi khóa chỉ được xuất hiện một lần trong dữ liệu nguồn.

Ví dụ:

```java
Map<String, Long> counts = new HashMap<>();
counts.put("HCM", 3L);
counts.put("HN", 2L);
```

Bản thân map chỉ lưu hai entry:

```text
"HCM" → 3
"HN"  → 2
```

Nhưng mỗi entry có thể tóm tắt nhiều event. Nếu cần giữ lịch sử tất cả event của HCM, value phải là một cấu trúc khác, ví dụ `List<Event>`. Nếu chỉ cần số lượng, `Long` là đủ; nếu cần doanh thu và số lượng, dùng một `Summary` gồm `count` và `sum`.

### Ba kiểu value thường gặp

| Bài toán | Key | Value | Ý nghĩa |
| --- | --- | --- | --- |
| Đếm | `region` | `Long` | Số đóng góp cho từng region |
| Tổng hợp | `(region,currency,window)` | `Summary(count,sum,min,max)` | State đủ để tạo báo cáo |
| Tra cứu đối ứng | `customerId` | `Customer` | Một bản ghi tham chiếu đã xác định theo ID |
| Chỉ mục đa trị | `customerId` | `List<Order>` | Nhiều bản ghi thuộc cùng ID |
| Dedup | `(tenantId,eventId,revision)` | `Fingerprint/Decision` | Phát hiện replay và xung đột |
| Phiên bản | `customerId` | `NavigableMap<effectiveTime,CustomerVersion>` | Lookup reference theo thời điểm |
| Latest-state | `deviceId` | `Snapshot(revision,value)` | Bản có phiên bản mới nhất theo contract |

**Một key đang xuất hiện trong map** chỉ chứng minh một entry tồn tại trong phạm vi của map đó. Nó không chứng minh đã xử lý đủ dữ liệu nguồn, đã commit vào sink hoặc đã khử được duplicate trên mọi worker.

## 3. Chọn loại Map theo hợp đồng, không theo thói quen

| Loại Map | Thứ tự | Cập nhật/tra cứu điển hình | Khi phù hợp | Lưu ý |
| --- | --- | --- | --- | --- |
| `HashMap` | Không bảo đảm thứ tự duyệt | Trung bình kỳ vọng gần `O(1)` với hash tốt | Index, counts, accumulator tuần tự | Không thread-safe; collision/rehash/GC ảnh hưởng |
| `LinkedHashMap` | Có thứ tự chèn mặc định; có thể cấu hình access-order | Trung bình kỳ vọng gần `O(1)` | Cần iteration theo thứ tự key đã được chèn | Tốn overhead linked entries; không thay input ordering protocol |
| `TreeMap` | Sắp theo natural order/comparator | `O(log K)` | Range query, `floorEntry`, as-of lookup | Comparator phải nhất quán với ý nghĩa key/equals |
| `ConcurrentHashMap` | Không bảo đảm thứ tự tổng thể | Concurrency-friendly, đặc tính phụ thuộc contention | Nhiều thread cập nhật/lookup | Không nhận null key/value; aggregate snapshot không tự atomic |
| `Map.of(...)` | Không có cam kết thứ tự | Map bất biến về cấu trúc, kích thước nhỏ | Config hoặc lookup cố định | Không nhận null, key trùng ném lỗi |
| `Map.copyOf(map)` | Không có cam kết thứ tự | Tạo view dữ liệu không sửa được từ tham chiếu này | Trả snapshot key/value ổn định | Bất biến **nông** nếu value là object mutable |
| `Collections.unmodifiableMap(map)` | Theo map được bọc | Ngăn sửa qua wrapper | Expose API đọc | **Không** tạo snapshot: map gốc sửa thì wrapper thấy thay đổi |

### Có cần giữ thứ tự khi nhóm?

Với phép đếm theo khu vực, thông thường chỉ cần tập `key → count`, không quan trọng iteration order. Nhưng khi xuất CSV/test report, cần **thứ tự có thể tái lập**; lúc ấy có thể:

- Dùng `TreeMap` với comparator xác định.
- Hoặc giữ `HashMap` để cập nhật nhanh, rồi sort các entry **khi xuất kết quả**.
- Dùng `LinkedHashMap` khi muốn thứ tự **chèn key** trong quá trình xử lý tuần tự.

Đừng xem thứ tự duyệt `HashMap` hay `Map.copyOf` là thứ tự đến của source. Với parallel/distributed processing, thứ tự “key được chèn lần đầu” cũng có thể đổi khi merge các partial.

### Một Map có nhiều value bị trùng có hợp lệ không?

Có. Nhiều khóa có thể trỏ tới cùng một value. Điều **không thể** trong một `Map` đơn trị là có **hai entry độc lập mang cùng khóa theo `equals`**. Nếu source có nhiều bản ghi cùng key, bạn phải quyết định *gộp*, *thay thế*, *gom danh sách*, *giải quyết version* hay *báo xung đột*.

## 4. Chìa khóa của Map: `equals`, `hashCode` và tính bất biến

Hai key được xem là cùng khóa trong `HashMap` khi phương thức `equals` của chúng xác định bằng nhau (được tổ chức tìm kiếm qua `hashCode` tương thích).

Hợp đồng cốt lõi:

\[
a.equals(b) \Rightarrow a.hashCode() = b.hashCode().
\]

Chiều ngược lại **không đúng**: hai key khác nhau có thể trùng hash. Vì vậy không được dùng riêng `hashCode()` làm định danh nghiệp vụ, cũng không dùng hash collision làm bằng chứng hai event giống nhau.

### Dùng `record` cho khóa nhiều chiều

```java
record SalesKey(
    String tenantId,
    String region,
    String currency,
    java.time.Instant windowStart
) {}
```

Java tự sinh `equals`/`hashCode`/`toString` dựa trên các component record. Nhưng **record chỉ bất biến nông**: nếu component trỏ tới `List` mutable hoặc mảng có thể bị sửa, khóa vẫn có nguy cơ thay đổi về mặt logic. Vì vậy nên dùng component bất biến như `String`, `Instant`, `UUID`, enum, hoặc tự bảo vệ defensive copy.

Nếu trong một hệ thống đa tenant, `customerId="c1"` chỉ duy nhất **bên trong tenant**, phải dùng `(tenantId,customerId)`. Nếu group doanh thu theo currency, không được bỏ currency khỏi key rồi cộng USD với VND.

### Khóa mutable có thể khiến dữ liệu không tìm lại được

```java
// PHẢN VÍ DỤ: một List mutable là khóa không an toàn.
List<String> key = new ArrayList<>(List.of("HCM", "VND"));
Map<List<String>, Integer> map = new HashMap<>();
map.put(key, 3);

key.set(0, "HN");           // Thay đổi equals/hashCode!
Integer count = map.get(key); // Có thể không tìm thấy entry.
```

Không giải quyết bằng cách “gọi `rehash` thủ công” — `HashMap` không có thao tác như vậy. Thay bằng `record SalesKey(String region,String currency)` bất biến, hoặc defensive copy trước khi đưa vào map.

### Chuẩn hóa trước khi tạo key

`"hcm"`, `" HCM "` và `"HCM"` có thể cần cùng một khóa theo policy:

```java
String regionKey = rawRegion.strip()
    .toUpperCase(Locale.ROOT);
```

Snippet cần `rawRegion` và `java.util.Locale` trong scope. Đừng chỉ chuẩn hóa ở một worker; **mọi partition và mọi lần replay** phải dùng cùng phiên bản rule. Đừng dùng default locale tùy máy khi upper/lowercase là một phần khóa cần tái lập.

Với dữ liệu Unicode/khóa ngôn ngữ tự nhiên, chỉ `trim/strip/toUpperCase` có thể chưa đủ hoặc có thể làm mất phân biệt hợp lệ. Cần chốt Unicode normalization, locale, case-folding và hợp đồng so sánh cụ thể.

## 5. Những thao tác Map phải phân biệt

```java
Map<String, Long> counts = new HashMap<>();

counts.put("HCM", 1L);       // Tạo/thay value, trả value cũ.
Long raw = counts.get("HN"); // null nếu absent hoặc mapped-to-null.
boolean exists = counts.containsKey("HCM"); // true.

long current = counts.getOrDefault("HN", 0L);
counts.put("HN", current + 1L);
counts.merge("HCM", 1L, (a, b) -> Math.addExact(a, b));
```

Đọc kỹ ngữ nghĩa:

- `put(k,v)` **thay** value cũ nếu key đã tồn tại; không tự cộng/append.
- `putIfAbsent(k,v)` giúp ghi nếu chưa có mapping hợp lệ, nhưng với một số implementation, mapping `null` cũng có thể được coi là absent.
- `get(k)` trả `null` nếu key không có **hoặc** đang ánh xạ tới `null` ở một map cho phép null.
- `containsKey(k)` phân biệt **có entry** với **không có entry**, nhưng không kết luận value hợp lệ.
- `getOrDefault(k,default)` trả default **chỉ khi absent**; nếu key tồn tại với value null, nó có thể trả null.
- `merge(k,v,remappingFunction)` kết hợp value mới với value cũ; với một số tình huống mapping null, behavior giống đặt value mới; nếu hàm trả null, mapping bị xóa.
- `computeIfAbsent(k,f)` có thể giúp tạo accumulator/index đa trị khi thiếu entry, nhưng không nên lạm dụng cho I/O chậm/side effect.
- `compute(k,f)` có thể cập nhật hoặc xóa mapping nếu remapping function trả null; cần hiểu điều này trước khi dùng.
- `replace` không tạo entry nếu absent, hữu ích khi chỉ cho phép sửa bản đã tồn tại.

### Không dùng `getOrDefault` để diễn giải mọi null

```java
Map<String, String> ref = new HashMap<>();
ref.put("c1", null);

System.out.println(ref.containsKey("c1"));      // true
System.out.println(ref.get("c1"));              // null
System.out.println(ref.getOrDefault("c1", "?")); // null
System.out.println(ref.getOrDefault("c2", "?")); // "?"
```

Trong một **reference index** của pipeline, đơn giản hơn là **cấm value null** và định nghĩa rõ missing key thành một trạng thái unmatched. Nếu cần biểu diễn “đã lookup nhưng không tìm thấy”, dùng kiểu kết quả riêng có provenance/version thay vì để một `null` mơ hồ lan qua nhiều stage.

### `computeIfAbsent` cho nhóm có danh sách

```java
Map<String, List<String>> ordersByCustomer = new HashMap<>();

ordersByCustomer
    .computeIfAbsent("c1", ignored -> new ArrayList<>())
    .add("order-001");

ordersByCustomer
    .computeIfAbsent("c1", ignored -> new ArrayList<>())
    .add("order-002");
```

Kết quả có một key `"c1"` với hai đơn hàng. **Đây là index 1→n**, không phải index duy nhất 1→1. Nó giữ danh sách raw/order IDs, vì vậy bộ nhớ tăng theo số phần tử `N`. Với concurrent map, một `ArrayList` tạo bởi `computeIfAbsent` vẫn không tự thread-safe; cần cấu trúc/ownership phù hợp.

## 6. Đếm theo khóa bằng `Map.merge`

Một nhiệm vụ phổ biến là đếm số sự kiện theo khu vực sau khi filter:

```java
Map<String, Long> byRegion = new HashMap<>();

for (Order order : orders) {
    if (!order.status().equals("PAID")) {
        continue;
    }

    byRegion.merge(
        order.region(),
        1L,
        (oldValue, increment) ->
            Math.addExact(oldValue, increment)
    );
}
```

Đây là **snippet theo ngữ cảnh**; `Order`, `orders` được định nghĩa trong ứng dụng. `Math.addExact` làm lộ lỗi tràn `long` thay vì âm thầm wrap. Nếu quy mô không thể vượt xa `Long.MAX_VALUE` thì giới hạn tràn thường ít gặp, nhưng vẫn cần chính sách rõ với dữ liệu tài chính/audit.

### Hai cách viết tương đương về ý định

```java
// Cách 1: đọc giá trị mặc định rồi cập nhật.
long old = byRegion.getOrDefault("HCM", 0L);
byRegion.put("HCM", Math.addExact(old, 1L));

// Cách 2: merge trực tiếp.
byRegion.merge("HCM", 1L, Math::addExact);
```

Khi nhiều thread cập nhật cùng một `HashMap`, **cả hai cách đều không an toàn** nếu không có synchronization/ownership. `merge` trên `HashMap` không tự biến nó thành concurrent data structure.

### Với Stream API

```java
Map<String, Long> countByRegion = orders.stream()
    .filter(order -> order.status().equals("PAID"))
    .collect(Collectors.groupingBy(
        Order::region,
        Collectors.counting()
    ));
```

Khi chỉ cần đếm, `Collectors.counting()` là downstream collector phù hợp, không cần giữ từng `Order` trong `List`.

### Cạm bẫy: `groupingBy` mặc định giữ danh sách

```java
Map<String, List<Order>> fullGroups = orders.stream()
    .collect(Collectors.groupingBy(Order::region));
```

Lệnh trên **giữ các reference tới mọi Order** trong các list. Nếu N rất lớn, overhead là khoảng `O(N+K)` cho bộ nhớ phụ (chưa tính object đầu vào vốn đã tồn tại). Nếu mục tiêu chỉ là count/sum, nên dùng downstream collector hoặc accumulator trực tiếp để giữ khoảng `O(K)` state, trong điều kiện mỗi accumulator có kích thước bị chặn.

## 7. Gộp count và sum bằng một Map

Khi cần cả số lượng và tổng tiền, có thể tạo một record summary bất biến:

```java
record Summary(long count, BigDecimal amountTotal) {
    static Summary one(BigDecimal amount) {
        return new Summary(1L, amount);
    }

    Summary merge(Summary other) {
        return new Summary(
            Math.addExact(count, other.count),
            amountTotal.add(other.amountTotal)
        );
    }
}
```

Snippet cần import `java.math.BigDecimal` và đặt trong class/đơn vị mã thích hợp.

Với khóa nhiều chiều:

```java
record GroupKey(String region, String currency, String segment) {}

Map<GroupKey, Summary> summaries = new HashMap<>();

GroupKey key = new GroupKey("HCM", "VND", "VIP");
summaries.merge(
    key,
    Summary.one(new BigDecimal("100.00")),
    Summary::merge
);
```

**Value không nhất thiết là số nguyên.** Có thể là summary `(count,sum,min,max)` hoặc state phức tạp hơn, nhưng cần định nghĩa phép `merge` rõ và quyết định xử lý duplicate/correction trước khi cộng.

### Tính trung bình đúng

Nếu worker A có 100 record trung bình 10 và worker B có một record trung bình 100, trung bình hai trung bình `(10+100)/2=55` là sai. Đúng là:

\[
\operatorname{avg}
=\frac{\sum_i\operatorname{sum}_i}{\sum_i\operatorname{count}_i}
=\frac{1000+100}{100+1}
\approx 10.89.
\]

Do đó accumulator phải giữ `(sum,count)` rồi mới chia khi finalize. Với `BigDecimal.divide`, chọn `scale` và `RoundingMode` theo chính sách.

### Min/max và top-K không giống phép cộng

`min`/`max` của các partial có thể merge theo comparator thống nhất. Nhưng chọn top-1 ở từng worker rồi lấy top-1 toàn cục **không an toàn** nếu một key có đóng góp ở nhiều worker. Một key xếp thứ hai ở mỗi worker có thể đứng đầu khi cộng toàn cục.

Vì vậy `Map.merge` chỉ là API thực hiện hàm; **đúng sai phụ thuộc ý nghĩa hàm merge và tập đóng góp**.

## 8. Tra cứu dữ liệu đối ứng bằng Map: index trước, join sau

Giả sử dữ liệu có:

```text
Orders:
o01, customerId=c1, amount=100
o02, customerId=c2, amount=200
o03, customerId=c1, amount=50

Customers:
c1, segment=RETAIL
c2, segment=VIP
```

Cách đơn giản nhưng tốn kém là với **mỗi Order lại duyệt toàn bộ Customers**:

```java
// PHẢN VÍ DỤ: N orders × M customers
for (Order order : orders) {
    for (Customer customer : customers) {
        if (order.customerId().equals(customer.customerId())) {
            // enrichment...
        }
    }
}
```

Với N orders và M customers, chi phí so sánh có thể lên tới `O(NM)`.

Thay vì vậy:

```java
Map<String, Customer> customersById = new HashMap<>();
for (Customer customer : customers) {
    Customer previous = customersById.putIfAbsent(
        customer.customerId(), customer
    );
    if (previous != null && !previous.equals(customer)) {
        throw new IllegalStateException(
            "Conflicting reference for " + customer.customerId()
        );
    }
}

for (Order order : orders) {
    Customer customer = customersById.get(order.customerId());

    if (customer == null) {
        // Không có bản ghi đối ứng trong snapshot được chọn.
        // Quarantine / unmatched / left join policy.
        continue;
    }

    // Tạo enriched record hoặc cập nhật aggregate.
}
```

Với hash tốt và reference đã được nạp đầy đủ, xây index khoảng `O(M)` và duyệt/lookup N orders khoảng `O(N)` **kỳ vọng**, so với `O(NM)` của nested loop. Bộ nhớ phụ index khoảng `O(K_ref)`, với `K_ref` là số reference key duy nhất.

### Lookup thiếu khác lookup lỗi

- `Map.get(id)==null` trên **index snapshot đã nạp thành công**, với value non-null, có thể là `NOT_FOUND` hợp lệ.
- Kết nối DB/reference service timeout **không có nghĩa** key không tồn tại.
- Một snapshot lỗi hoặc chưa đủ partition reference không được coi như một index đầy đủ.
- Reference thay đổi phiên bản trong khi join phải dùng quy tắc snapshot/as-of/event time rõ.

**Chỉ dùng kết quả thiếu để loại/quarantine khi bạn biết index đã được xây xong từ một nguồn tham chiếu đúng version và có tính đầy đủ theo contract.**

### Vì sao không dùng `put` một cách vô thức?

```java
customersById.put("c1", new Customer("c1", "RETAIL"));
customersById.put("c1", new Customer("c1", "VIP"));
```

Lệnh thứ hai ghi đè value thứ nhất mà không báo lỗi. Nếu source bảo đảm `customerId` duy nhất, ghi đè mù làm mất bằng chứng dữ liệu sai. Nếu source cho phép version/correction, lại cần lựa chọn winner theo revision/effective time có căn cứ, không theo thứ tự đọc ngẫu nhiên.

## 9. Ví dụ Java 17 hoàn chỉnh: index, dedup, join, group và đối soát

Ví dụ này tự chạy trên **Java 17**, không cần Spring, database hay thư viện ngoài. Nó gồm:

- **5 dòng reference khách hàng**, trong đó c1 xuất hiện hai lần **với cùng nội dung**; tạo index còn **4 khách hàng duy nhất** và ghi nhận một dòng duplicate tương đương.
- **11 dòng order nguồn**, gồm 10 order IDs duy nhất và một bản replay giống hệt o02.
- **Một bản `CANCELLED`** được xử lý theo policy `REJECTED`, không đóng góp doanh thu.
- **Một order `PAID` tham chiếu c9 không có trong snapshot customer**, được đánh dấu `MISSING_REFERENCE` thay vì tự gán segment.
- **8 order PAID đã enrich thành công**, tổng hợp thành **4 group** theo `(region,currency,segment)`.
- Kiểm tra `Map.merge` cho count/sum với kết quả đếm bằng `Collectors.groupingBy(..., counting())`.
- Phát hiện reference conflict khi cùng c1 xuất hiện với hai segment khác nhau.
- Không dựa vào iteration order của `HashMap`: sắp xếp entry trước khi in.

Lưu đúng tên `MapGroupingCountingLookupDemo.java`, biên dịch/chạy với Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public class MapGroupingCountingLookupDemo {
    record Customer(String customerId, String segment) {
        Customer {
            customerId = Objects.requireNonNull(
                customerId, "customerId").strip();
            segment = Objects.requireNonNull(
                segment, "segment").strip()
                    .toUpperCase(Locale.ROOT);

            if (!customerId.matches("[a-z0-9-]{1,32}")
                    || !Set.of("RETAIL", "VIP")
                        .contains(segment)) {
                throw new IllegalArgumentException(
                    "Invalid customer");
            }
        }
    }

    record Order(
        String orderId,
        String customerId,
        String region,
        String currency,
        BigDecimal amount,
        String status
    ) {
        Order {
            orderId = Objects.requireNonNull(
                orderId, "orderId").strip();
            customerId = Objects.requireNonNull(
                customerId, "customerId").strip();
            region = Objects.requireNonNull(
                region, "region").strip()
                    .toUpperCase(Locale.ROOT);
            currency = Objects.requireNonNull(
                currency, "currency").strip()
                    .toUpperCase(Locale.ROOT);
            amount = Objects.requireNonNull(
                amount, "amount").setScale(
                    2, RoundingMode.UNNECESSARY);
            status = Objects.requireNonNull(
                status, "status").strip()
                    .toUpperCase(Locale.ROOT);

            if (!orderId.matches("[a-z0-9-]{1,32}")
                    || !customerId.matches("[a-z0-9-]{1,32}")
                    || !region.matches("[A-Z]{2,10}")
                    || !currency.matches("[A-Z]{3}")
                    || amount.signum() < 0
                    || !Set.of("PAID", "CANCELLED")
                        .contains(status)) {
                throw new IllegalArgumentException(
                    "Invalid order");
            }
        }
    }

    record GroupKey(
        String region, String currency, String segment
    ) {}

    record Summary(long count, BigDecimal total) {
        Summary {
            if (count <= 0) {
                throw new IllegalArgumentException(
                    "Summary must be nonempty");
            }
            Objects.requireNonNull(total, "total");
        }

        static Summary one(BigDecimal amount) {
            return new Summary(1L, amount);
        }

        Summary merge(Summary other) {
            return new Summary(
                Math.addExact(count, other.count),
                total.add(other.total)
            );
        }
    }

    record IndexBuild(
        Map<String, Customer> byId,
        int identicalDuplicates
    ) {}

    record Enriched(
        Order order, Customer customer, GroupKey key
    ) {}

    record Result(
        Map<GroupKey, Summary> groups,
        Map<String, Long> countByCustomer,
        List<Enriched> accepted,
        int inputRows,
        int uniqueOrders,
        int duplicates,
        int rejected,
        int missingReference
    ) {}

    static IndexBuild indexCustomers(
        List<Customer> references
    ) {
        Map<String, Customer> index = new HashMap<>();
        int identicalDuplicates = 0;

        for (Customer customer : references) {
            Customer existing = index.putIfAbsent(
                customer.customerId(), customer
            );

            if (existing != null) {
                if (!existing.equals(customer)) {
                    throw new IllegalStateException(
                        "Conflicting customer ID: "
                        + customer.customerId()
                    );
                }
                identicalDuplicates++;
            }
        }

        return new IndexBuild(
            Map.copyOf(index), identicalDuplicates
        );
    }

    static Result process(
        List<Order> orders, Map<String, Customer> index
    ) {
        Map<String, Order> seenByOrderId = new HashMap<>();
        Map<GroupKey, Summary> groups = new HashMap<>();
        Map<String, Long> countByCustomer = new HashMap<>();
        List<Enriched> accepted = new ArrayList<>();

        int duplicates = 0;
        int rejected = 0;
        int missingReference = 0;

        for (Order order : orders) {
            Order previous = seenByOrderId.putIfAbsent(
                order.orderId(), order
            );

            if (previous != null) {
                if (!previous.equals(order)) {
                    throw new IllegalStateException(
                        "Conflicting order ID: "
                        + order.orderId()
                    );
                }
                duplicates++;
                continue;
            }

            if (!order.status().equals("PAID")) {
                rejected++;
                continue;
            }

            Customer customer = index.get(order.customerId());
            if (customer == null) {
                missingReference++;
                continue;
            }

            GroupKey key = new GroupKey(
                order.region(),
                order.currency(),
                customer.segment()
            );

            groups.merge(
                key,
                Summary.one(order.amount()),
                Summary::merge
            );

            countByCustomer.merge(
                order.customerId(),
                1L,
                (left, right) -> Math.addExact(left, right)
            );

            // Chỉ để làm test oracle bằng Stream bên dưới.
            // Production có thể không giữ List<Enriched>
            // nếu chỉ cần state tổng hợp.
            accepted.add(new Enriched(order, customer, key));
        }

        return new Result(
            Map.copyOf(groups),
            Map.copyOf(countByCustomer),
            List.copyOf(accepted),
            orders.size(),
            seenByOrderId.size(),
            duplicates,
            rejected,
            missingReference
        );
    }

    static BigDecimal groupTotal(
        Map<GroupKey, Summary> groups,
        String region, String currency, String segment
    ) {
        Summary summary = groups.get(
            new GroupKey(region, currency, segment)
        );
        if (summary == null) {
            throw new IllegalStateException(
                "Expected group is missing");
        }
        return summary.total();
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static Order order(
        String id, String customer, String region,
        String currency, String amount, String status
    ) {
        return new Order(
            id, customer, region, currency,
            new BigDecimal(amount), status
        );
    }

    public static void main(String[] args) {
        List<Customer> references = List.of(
            new Customer("c1", "RETAIL"),
            new Customer("c2", "VIP"),
            new Customer("c3", "RETAIL"),
            new Customer("c4", "VIP"),
            new Customer("c1", "RETAIL")  // Duplicate giống hệt.
        );

        IndexBuild built = indexCustomers(references);
        check(references.size() == 5
                && built.byId().size() == 4
                && built.identicalDuplicates() == 1,
            "Reference index accounting failed");

        List<Order> orders = List.of(
            order("o01", "c1", "hcm", "VND",
                "100.00", "PAID"),
            order("o02", "c2", "HCM", "VND",
                "200.00", "PAID"),
            order("o03", "c1", " HCM ", "VND",
                "50.00", "PAID"),
            order("o04", "c3", "HN", "VND",
                "70.00", "PAID"),
            order("o05", "c4", "HCM", "USD",
                "10.00", "PAID"),
            order("o06", "c2", "HCM", "VND",
                "20.00", "CANCELLED"),
            order("o07", "c9", "HCM", "VND",
                "30.00", "PAID"), // Không có customer c9.
            order("o08", "c2", "HCM", "VND",
                "80.00", "PAID"),
            order("o09", "c3", "HN", "VND",
                "20.00", "PAID"),
            order("o10", "c4", "HCM", "USD",
                "5.00", "PAID"),
            order("o02", "c2", "HCM", "VND",
                "200.00", "PAID") // Replay đúng o02.
        );

        Result result = process(orders, built.byId());

        check(result.inputRows() == 11
                && result.uniqueOrders() == 10
                && result.duplicates() == 1
                && result.rejected() == 1
                && result.missingReference() == 1
                && result.accepted().size() == 8,
            "Input decision accounting failed");

        check(result.groups().size() == 4,
            "Wrong number of aggregate groups");

        check(groupTotal(result.groups(),
                "HCM", "VND", "RETAIL").compareTo(
                    new BigDecimal("150.00")) == 0,
            "Wrong HCM/VND/RETAIL sum");

        check(groupTotal(result.groups(),
                "HCM", "VND", "VIP").compareTo(
                    new BigDecimal("280.00")) == 0,
            "Wrong HCM/VND/VIP sum");

        check(groupTotal(result.groups(),
                "HN", "VND", "RETAIL").compareTo(
                    new BigDecimal("90.00")) == 0,
            "Wrong HN/VND/RETAIL sum");

        check(groupTotal(result.groups(),
                "HCM", "USD", "VIP").compareTo(
                    new BigDecimal("15.00")) == 0,
            "Wrong HCM/USD/VIP sum");

        // Oracle thứ hai: Stream counting() trên các
        // enriched record đã chấp nhận trong demo.
        Map<GroupKey, Long> countsFromStream =
            result.accepted().stream()
                .collect(Collectors.groupingBy(
                    Enriched::key,
                    Collectors.counting()
                ));

        check(countsFromStream.size()
                == result.groups().size(),
            "Stream/group counts have different keys");

        for (var entry : result.groups().entrySet()) {
            check(Objects.equals(
                    countsFromStream.get(entry.getKey()),
                    entry.getValue().count()),
                "Map.merge and Stream counting disagree");
        }

        long sumGroupCounts = result.groups().values().stream()
            .mapToLong(Summary::count)
            .sum();
        check(sumGroupCounts == result.accepted().size(),
            "Group cardinality is not conserved");

        Map<String, BigDecimal> totalByCurrency =
            new HashMap<>();
        result.groups().forEach((key, value) ->
            totalByCurrency.merge(
                key.currency(), value.total(),
                BigDecimal::add
            )
        );

        check(totalByCurrency.get("VND").compareTo(
                new BigDecimal("520.00")) == 0
                && totalByCurrency.get("USD").compareTo(
                    new BigDecimal("15.00")) == 0,
            "Wrong currency totals");

        // Nếu cùng một customer ID có hai segment khác,
        // không được ghi đè im lặng.
        boolean referenceConflictDetected = false;
        try {
            indexCustomers(List.of(
                new Customer("c1", "RETAIL"),
                new Customer("c1", "VIP")
            ));
        } catch (IllegalStateException expected) {
            referenceConflictDetected = true;
        }
        check(referenceConflictDetected,
            "Reference conflict not detected");

        System.out.println(
            "Reference rows=5, unique=4, equivalentDuplicates=1");
        System.out.println(
            "Input rows=11, unique orders=10, duplicates=1");
        System.out.println(
            "Accepted=8, rejected=1, missingReference=1");
        System.out.println("Groups=4");

        List<Map.Entry<GroupKey, Summary>> sorted =
            new ArrayList<>(result.groups().entrySet());

        sorted.sort(
            Comparator
                .comparing(
                    (Map.Entry<GroupKey, Summary> e) ->
                        e.getKey().region())
                .thenComparing(e -> e.getKey().currency())
                .thenComparing(e -> e.getKey().segment())
        );

        for (var entry : sorted) {
            GroupKey key = entry.getKey();
            Summary summary = entry.getValue();
            System.out.println(
                key.region() + "/" + key.currency() + "/"
                + key.segment()
                + ": count=" + summary.count()
                + " total=" + summary.total()
            );
        }

        System.out.println(
            "Currency VND=520.00 USD=15.00");
        System.out.println(
            "Reference conflict detected: PASS");
        System.out.println(
            "Map vs Stream counting: PASS");
        System.out.println(
            "Reconciliation: PASS");
    }
}
```

Kết quả dự kiến:

```text
Reference rows=5, unique=4, equivalentDuplicates=1
Input rows=11, unique orders=10, duplicates=1
Accepted=8, rejected=1, missingReference=1
Groups=4
HCM/USD/VIP: count=2 total=15.00
HCM/VND/RETAIL: count=2 total=150.00
HCM/VND/VIP: count=2 total=280.00
HN/VND/RETAIL: count=2 total=90.00
Currency VND=520.00 USD=15.00
Reference conflict detected: PASS
Map vs Stream counting: PASS
Reconciliation: PASS
```

### 9.1. Tại sao kết quả có bốn group?

`GroupKey(region,currency,segment)` gồm ba chiều. Với tám order hợp lệ đã enrich:

| Key | Order IDs | Count | Sum |
| --- | --- | ---: | ---: |
| HCM/USD/VIP | o05, o10 | 2 | 15.00 USD |
| HCM/VND/RETAIL | o01, o03 | 2 | 150.00 VND |
| HCM/VND/VIP | o02, o08 | 2 | 280.00 VND |
| HN/VND/RETAIL | o04, o09 | 2 | 90.00 VND |
| **Tổng** | **8 logical orders** | **8** | **Không cộng xuyên currency** |

Bản replay `o02` không thêm một đóng góp mới. Bản `o06` bị filter vì `CANCELLED`, không phải lỗi dữ liệu. `o07` có customer không tìm thấy trong snapshot tham chiếu; code ghi nhận `missingReference` và **không gán segment tùy ý**.

### 9.2. Vì sao `process` lưu danh sách accepted?

Trong demo, `accepted` giúp tạo một **oracle độc lập bằng Stream API** để so kết quả đếm. Nó có bộ nhớ khoảng `O(N_accepted)`, bên cạnh các map. Một pipeline production chỉ cần count/sum có thể bỏ danh sách đó, giữ các map với bộ nhớ phụ xấp xỉ `O(K + K_customer + D)`, trong đó D là số identity dedup còn giữ.

**Không dùng bộ nhớ của demo làm bằng chứng rằng grouping không giữ raw records.** Bản thân `groups` giữ số summary theo K, nhưng demo cố ý giữ thêm accepted list phục vụ kiểm chứng.

### 9.3. Vì sao reference duplicate giống hệt được xử lý khác conflict?

Hai row c1/RETAIL giống nhau có thể đại diện một lần tải lặp do nguồn phát lại; chính sách minh họa chọn giữ một bản và tăng `identicalDuplicates`. Hai row c1/RETAIL và c1/VIP lại **mâu thuẫn** vì index đơn trị không biết bản nào hợp lệ.

Production cần quyết định theo source authority, revision, valid-from time hoặc priority nếu những bản ghi khác nhau là các version hợp lệ. Không tự coi thứ tự file là “bản mới nhất” khi file có thể được merge hoặc replay theo thứ tự khác.

### 9.4. ID và namespace trong ví dụ

Chương trình giả định `orderId` duy nhất toàn bộ input đã cho. Với đa tenant hoặc đa nguồn, khóa dedup cần đủ namespace, ví dụ `(tenantId,orderId,revision)`. Một bản sửa revision mới không được âm thầm bỏ vì trùng `orderId`; cần logic correction/retraction tương ứng.

Index `customersById` giả định c1 là duy nhất trong toàn bộ bảng tham chiếu. Nếu customer ID chỉ duy nhất trong từng tenant, index phải đổi thành `Map<CustomerKey, Customer>` với `CustomerKey(tenantId,customerId)`.

## 10. Đối soát để biết Map đang nhóm đúng

Với 11 dòng input trong demo:

\[
11 = 8_{\mathrm{accepted}}
+1_{\mathrm{rejected}}
+1_{\mathrm{missingRef}}
+1_{\mathrm{duplicateReplay}}.
\]

Trong phạm vi các order hợp lệ đã được enrich, mỗi order đóng góp cho **đúng một** group:

\[
\sum_{g\in\mathrm{groups}} \mathrm{count}(g)=8.
\]

Với từng đơn vị tiền tệ:

\[
\mathrm{VND}=150+280+90=520,\qquad
\mathrm{USD}=15.
\]

Không tạo một số “total revenue = 535” không kèm currency. Kết quả trung bình theo group có thể lấy `sum/count` với policy scale/rounding; không phải lấy trung bình bốn group để suy trung bình mọi order.

### Khi nào phương trình count phải đổi?

- **Join one-to-many:** một order có thể sinh nhiều output; số dòng sau join có thể vượt số input.
- **`flatMap`:** một input có thể sinh 0..n output.
- **Sliding windows:** một event có thể đóng góp vào nhiều cửa sổ.
- **Correction:** bản revision mới có thể thay đóng góp cũ, không phải thêm event độc lập.
- **Top-K:** đầu ra chỉ gồm nhóm được chọn, phải đối soát số ứng viên đã xét, không phải số output.
- **Dedup xuyên partition:** số raw messages không bằng logical event unique.
- **Retry:** số processing attempts có thể lớn hơn số input logic.

Do đó cần ghi rõ đơn vị `inputRows`, `logicalOrders`, `acceptedContributions`, `groupEntries` và `outputRows`; không chỉ đặt tên chung `processedCount`.

## 11. Map đơn trị và Map đa trị: quan hệ 1:1, 1:n, n:n

### 11.1. Index đơn trị cho join many-to-one

`Map<CustomerKey, Customer>` phù hợp nếu mỗi customer key chỉ có một record hợp lệ trong snapshot. Một order có thể tra về tối đa một customer.

**Cardinality contract:** khi lookup thành công, một order tạo một enriched record. Nếu không match, xử lý unmatched/quarantine/left join theo policy.

### 11.2. Index đa trị khi một key có nhiều record

```java
record Contact(String customerId, String channel, String address) {}

Map<String, List<Contact>> contactsByCustomer = new HashMap<>();

for (Contact contact : contacts) {
    contactsByCustomer
        .computeIfAbsent(
            contact.customerId(),
            ignored -> new ArrayList<>()
        )
        .add(contact);
}

List<Contact> matches = contactsByCustomer
    .getOrDefault("c1", List.of());
```

Đây là snippet theo ngữ cảnh: `contacts` cần được khai báo. Nếu khách hàng có ba contact, join một order với contact có thể tạo **ba dòng đầu ra**. Nếu sau đó cộng toàn bộ `order.amount` trên ba dòng, doanh thu bị nhân ba.

### 11.3. Join n:n có thể làm bùng nổ số dòng

Giả sử một customer có 5 order và 4 contact; join trực tiếp theo customer tạo đến 20 cặp. Đó là đúng với **join n:n**, nhưng không nhất thiết đúng với yêu cầu “tổng doanh thu của 5 order”.

Khi đầu ra cần một row/order, có thể chọn một contact chính thức theo priority/revision trước join. Khi cần từng cặp order-contact, phải đo `fanout` và chấp nhận kết quả là 20 rows, không lấy count đầu ra làm số order unique.

### 11.4. `toMap` và duplicate key

```java
Map<String, Customer> index = customers.stream()
    .collect(Collectors.toMap(
        Customer::customerId,
        java.util.function.Function.identity()
    ));
```

Nếu có duplicate key, overload hai tham số của `toMap` sẽ **ném lỗi**. Điều đó thường tốt hơn việc ghi đè im lặng khi yêu cầu uniqueness. Nếu cho phép duplicate tương đương, dùng overload có merge function và kiểm tra conflict; nếu cần nhiều giá trị, dùng `groupingBy`.

### 11.5. `Map.putIfAbsent` không phải trình giải quyết version

Khi cùng ID có revision 1, 2, 3, một index current-state phải chọn winner theo **revision/timestamp đáng tin và tie-break**. Chỉ lấy bản đến đầu tiên hoặc cuối cùng phụ thuộc ordering của source/worker, có thể không tái lập sau replay.

## 12. Khóa tổng hợp nhiều chiều: thời gian, currency và tham chiếu

Trong dữ liệu thực, key có thể là:

```text
(tenantId, region, currency, customerSegment, windowStart, ruleVersion)
```

Không phải lúc nào cũng cần đủ các chiều trên, nhưng mỗi chiều bị lược bỏ phải được chứng minh không ảnh hưởng câu hỏi nghiệp vụ.

### Cửa sổ theo event time

```java
import java.time.Instant;

record WindowKey(
    String tenantId,
    String currency,
    Instant windowStart
) {}

static Instant tumblingWindowStart(Instant eventTime) {
    long seconds = eventTime.getEpochSecond();
    long start = Math.floorDiv(seconds, 300L) * 300L;
    return Instant.ofEpochSecond(start);
}
```

Đây là snippet cần đặt method trong class. `Math.floorDiv` xử lý timestamp trước epoch đúng hơn chia nguyên thủ công khi timestamp âm. Cửa sổ cố định 300 giây này dựa trên UTC epoch, không tự tương đương business day hay lịch địa phương có DST.

Một event 10:04:59.999 thuộc `[10:00,10:05)`, còn 10:05:00 thuộc cửa sổ sau. **Không dùng processing time** để “chữa” event đến muộn sau replay; giữ event time của nguồn theo policy.

### Reference theo thời điểm

Một `customerId` có thể thay segment từ RETAIL sang VIP vào ngày 15. Nếu báo cáo lịch sử cần segment **tại thời điểm phát sinh đơn hàng**, một `Map<String,Customer>` current-state không đủ.

Có thể dùng:

```java
Map<String, NavigableMap<Instant, CustomerVersion>>
    historyByCustomer = new HashMap<>();

CustomerVersion asOf(
    String customerId, Instant eventTime
) {
    var versions = historyByCustomer.get(customerId);
    if (versions == null) return null;
    var row = versions.floorEntry(eventTime);
    return row == null ? null : row.getValue();
}
```

Đây là **minh họa API**, `CustomerVersion` và method phải được định nghĩa trong class. Với interval validity, còn cần kiểm tra `validTo`, deletion và nguồn version. `floorEntry` chỉ tìm phiên bản bắt đầu không muộn hơn event time, không tự chứng minh hiệu lực của phiên bản đó.

### Không trộn version của bảng tham chiếu

Nếu worker A enrich theo snapshot customer v7 và worker B theo v8, `Map.merge` hai partial có thể tạo group tổng sai hoặc khó tái lập. Gắn `referenceVersion` hoặc dùng một quy tắc as-of thống nhất trước khi merge. Với correction, có thể phải thu hồi đóng góp cũ rồi chuyển sang group mới.

## 13. Stream API và `Collectors`: chọn downstream đúng

Một số mẫu phổ biến:

| Nhu cầu | Stream API | State cuối |
| --- | --- | --- |
| Danh sách theo key | `groupingBy(keyFn)` | `Map<K,List<T>>`, có thể giữ O(N) |
| Count theo key | `groupingBy(keyFn, counting())` | `Map<K,Long>` |
| Sum số nguyên | `groupingBy(keyFn, summingLong(valueFn))` | `Map<K,Long>`; để ý tràn |
| Sum decimal | `groupingBy(keyFn, reducing(BigDecimal.ZERO, amountFn, BigDecimal::add))` | `Map<K,BigDecimal>` |
| Phân hoạch nhị phân | `partitioningBy(predicate)` | `Map<Boolean,List<T>>` hoặc downstream |
| Build index 1:1 | `toMap(idFn, identity())` | `Map<K,T>`; duplicate ném lỗi nếu không có merge |
| Flatten và group | `flatMap(...).collect(groupingBy(...))` | Số contributions sau fan-out |
| Sort nhóm | `entrySet().stream().sorted(...)` | View output có thứ tự xác định |

### `groupingBy` với tổng `BigDecimal`

```java
Map<String, BigDecimal> byCurrency = orders.stream()
    .filter(o -> o.status().equals("PAID"))
    .collect(Collectors.groupingBy(
        Order::currency,
        Collectors.reducing(
            BigDecimal.ZERO,
            Order::amount,
            BigDecimal::add
        )
    ));
```

Đoạn này không join/dedup; nó chỉ minh họa collector theo currency trên một tập dữ liệu đã phù hợp. Với source có replay, phải dedup trước **ở phạm vi đúng**; với nhiều currency, không cộng sang một value không gắn đơn vị.

### Chọn collector cho summary nhiều trường

Có thể viết `Collector.of` tạo accumulator mutable có:

- Supplier tạo state **mới cho mỗi collector instance**.
- Accumulator nhận một event.
- Combiner hợp nhất hai state không chồng lấp.
- Finisher tạo result bất biến.

Không được trả về một `static MutableSummary` dùng chung toàn chương trình. Với parallel stream, combiner cần tuân theo các đặc tính collector; không tự đặt `CONCURRENT` nếu accumulator không thread-safe. **Đúng logic merge** quan trọng hơn độ ngắn của lambda.

### `groupingByConcurrent`

`Collectors.groupingByConcurrent` có thể dùng concurrent map phù hợp với pipeline song song, nhưng không tự bảo đảm snapshot tổng hợp atomic, source exactly-once hoặc thứ tự output. Khi downstream collector chứa mutable list/state, phải hiểu cơ chế synchronization của collector và không chia sẻ accumulator ra ngoài trước khi `collect` hoàn tất.

## 14. Thứ tự xuất kết quả và top-K sau grouping

Một `HashMap` không có thứ tự duyệt được cam kết. Nếu báo cáo cần xếp hạng theo doanh thu:

```java
List<Map.Entry<GroupKey, Summary>> ranked =
    new ArrayList<>(groups.entrySet());

ranked.sort(
    Comparator
        .<Map.Entry<GroupKey, Summary>, BigDecimal>
            comparing(e -> e.getValue().total())
        .reversed()
        .thenComparing(e -> e.getKey().region())
        .thenComparing(e -> e.getKey().currency())
        .thenComparing(e -> e.getKey().segment())
);
```

Đây là snippet, `groups` phải có trong scope. Comparator đặt **tie-break** để output tái lập khi tổng bằng nhau.

Nếu có K group, sort toàn bộ khoảng `O(K log K)`. Nếu chỉ cần top-T với T nhỏ, có thể dùng bounded heap khoảng `O(K log T)` với comparator phù hợp, rồi sort T kết quả cuối. Không cần sort N raw records nếu mục tiêu chỉ là xếp hạng các group đã tổng hợp.

### Thứ tự trong map và thứ tự nguồn không giống nhau

Khi in theo group, mỗi dòng output không còn đại diện một raw event. `LinkedHashMap` giữ thứ tự chèn **key**, không giữ lịch sử thứ tự tất cả sự kiện. Muốn audit thứ tự event theo partition, cần giữ source position/sequence và một cơ chế output riêng; không suy từ grouping map.

## 15. Độ phức tạp và bộ nhớ: N, M, K, E

Đặt:

- `N`: số order/events trong phạm vi xử lý.
- `M`: số dòng tham chiếu customers.
- `K`: số group key duy nhất.
- `K_r`: số khóa reference duy nhất.
- `D`: số order IDs cần giữ trong dedup.
- `E`: số enriched output sau join, tính cả fan-out nếu có.
- `L`: chi phí hash/equals/serialize của một key dài hoặc phức tạp.

Trong điều kiện hash tốt, key/value có kích thước bị giới hạn và mỗi update summary là thao tác gần hằng số:

| Phép xử lý | Thời gian kỳ vọng | Bộ nhớ phụ chủ yếu |
| --- | --- | --- |
| Đếm theo region bằng `HashMap.merge` | `O(N)` | `O(K)` |
| `groupingBy(key)` mặc định giữ list | `O(N)` | `O(N+K)` reference |
| `groupingBy(key,counting())` | `O(N)` | `O(K)` |
| Index reference `HashMap<Id,Ref>` | `O(M)` | `O(K_r)` |
| Nested-loop lookup từng order | `O(NM)` | Có thể nhỏ nếu không giữ kết quả |
| Hash-index join 1:1 hoặc many-to-one | `O(N+M)` | `O(K_r)` + output nếu materialize |
| Hash-index join có fan-out | `O(N+M+E)` | `O(K_r+E)` nếu materialize |
| Dedup bằng `HashMap<Id,Fingerprint>` | `O(N)` kỳ vọng | `O(D)` |
| Nhóm và cộng tiền | `O(N)` kỳ vọng | `O(K)` cho map summary |
| Sort K groups | `O(K log K)` | Tùy thuật toán và bản sao |
| Top-T bằng heap | `O(K log T)` | `O(T)` |
| `TreeMap` lookup/update | `O(log K)` mỗi thao tác | `O(K)` |

Các con số này **không tính** toàn bộ chi phí deserialize, HTTP, disk, GC, network, hash phức tạp và duplicate state ở những tầng khác. Big-O kỳ vọng của `HashMap` phụ thuộc hash distribution/collision; không lấy “O(1)” làm SLA worst-case.

### Khi Map không còn rẻ

- `K≈N`: gần như mỗi event tạo một group, local grouping ít giảm số dòng.
- Value là `List<Event>` hoặc `Set<eventId>` lớn: bộ nhớ phụ có thể vẫn là O(N).
- Key là object chứa chuỗi rất dài: hash/equals không thực sự O(1) theo byte.
- Reference table quá lớn: index có thể không vừa heap, phải dùng state store/DB/index on-disk.
- Hot key: một key nhận đa số event, tăng contention/state xử lý tuần tự.
- GC/rehash: nhiều entry/map copies làm tăng allocation và độ trễ.
- Retry: nếu không có dedup, phép cộng đúng về code nhưng sai về số đóng góp logic.

## 16. Batch: index, chunking và publish dữ liệu đúng

Batch thường có input snapshot hữu hạn; có thể lập index tham chiếu một lần rồi xử lý nhiều chunk:

```text
Read reference snapshot vN
 → Validate uniqueness & build Map<ID, Reference>
 → For each order chunk:
      parse/normalize
      dedup/resolve revision
      index lookup & join
      groupBy key → Summary
      stage partial result
 → Merge partial summaries
 → Reconcile count/amount
 → Publish manifest/report
```

### Không giữ mọi chunk trong Map chung vô hạn

Nếu có hàng chục triệu group key, giữ một `HashMap` đến cuối job có thể OOM. Có thể:

- Flush partial theo số key/byte.
- Partition theo hash key.
- Spill sorted runs hoặc grouped partial ra disk.
- Merge nhiều tầng với summary có phép merge hợp lệ.
- Đặt quota và backpressure thay vì nhận vô hạn.

Nếu partial chứa `count,sum`, merge thường khả thi; nếu chứa `avg` đã làm tròn mà không có `count`, kết quả có thể sai. Nếu summary có correction/revision, cần giữ đủ thông tin để thu hồi đóng góp cũ.

### Mỗi batch phải có một reference snapshot nhất quán

Nếu index customers thay đổi giữa chunk 1 và chunk 2, cùng customer có thể được gán segment khác, khiến báo cáo khó tái lập. Chốt `referenceVersion` hoặc thực hiện as-of join theo event time với metadata rõ. Khi reference không có key, báo unmatched theo contract; **không gán VIP/RETAIL mặc định chỉ để làm đủ dòng**.

### Ghi staging trước khi publish

Kết quả `Map` trong RAM và file part vừa ghi xong không đồng nghĩa report đã publish. Cần validate manifest, uniqueness/amount rồi commit output version theo storage. Một retry chunk không được cộng lại toàn bộ summary của cùng source range hai lần.

## 17. Streaming: Map trở thành keyed state, cần checkpoint và TTL

Streaming không có “điểm kết thúc” chung. Một `Map<GroupKey,Summary>` trong process nếu được giữ mãi có thể tăng cùng số key-window đang hoạt động.

Các trường state thường cần:

```text
(key, windowStart) → (count, sum, min, max, stateVersion)
(eventId/revision) → dedup/resolution state
(sourcePartition)  → source progress / checkpoint
```

Một hệ thống thật có thể dùng keyed state backend thay vì Java `HashMap` đơn thuần. Cần xét:

- **Event time:** group theo window từ timestamp nguồn, không dùng lúc callback chạy.
- **Watermark:** điều kiện kích hoạt output khi có tiến độ event time.
- **Allowed lateness:** late event có được cập nhật cửa sổ đã phát không?
- **TTL:** khi nào được dọn state mà không làm mất khả năng replay/correction?
- **Checkpoint:** offset, keyed state và sink publication phải tương ứng.
- **Idempotency:** replay một event không tăng count/sum lần nữa.
- **Backpressure:** sink chậm có thể làm queue/state tăng; cần giới hạn.
- **Hot key:** một key nhận đa số event gây nghẽn dù tổng số key nhỏ.

### Không dùng `ConcurrentHashMap` thay cho checkpoint

Một concurrent map chỉ giúp nhiều thread truy cập/cập nhật phù hợp; nó không lưu bền qua process crash, không đồng bộ offset với state, không tự tạo transaction với sink. Nếu source đã ack trước khi map snapshot được ghi, crash có thể làm mất đóng góp.

### Snapshot và delta khi phát nhóm

Một window phát `sum=100` rồi late event tăng lên `sum=120`. Nếu sink nhận **snapshot**, phải **upsert version 2=120** hoặc tính delta `+20` đúng protocol. Cộng trực tiếp cả 100 và 120 thành 220 là sai.

Tương tự, một khách hàng chuyển segment RETAIL → VIP có thể làm group cũ phải trừ và group mới phải cộng; `Map.merge` cộng mới thôi không đủ cho correction.

## 18. Xử lý phân tán: local Map, shuffle và global Map

Mỗi worker có thể gom cục bộ trước khi truyền:

```mermaid
flowchart LR
    I["N events, P source partitions"] --> L["Local Map<K,Summary>"]
    L -->|Partial theo key| H["Shuffle / keyBy"]
    H --> G["Global Map<K,Summary> / keyed state"]
    G --> V["Validate & publish"]
```

Nếu worker i có `Nᵢ` event và `Kᵢ` key cục bộ, một flush per worker sẽ tạo khoảng `ΣKᵢ` partial, thay vì gửi N raw events. Khi `Kᵢ≪Nᵢ`, lượng shuffle có thể giảm nhiều; khi `Kᵢ≈Nᵢ`, local map có thể chỉ thêm CPU/RAM mà không giảm network.

### Merge theo key cần tính chất toán học

Một summary `(sum,count)` với phép cộng có thể merge theo nhóm:

\[
\operatorname{merge}(
  \operatorname{local}(D_1),
  \operatorname{local}(D_2)
)
=\operatorname{aggregate}(D_1\uplus D_2),
\]

khi hai tập **đóng góp logic** không bị đếm trùng, cùng key/rule/reference version, và các phép tính đáp ứng điều kiện cần.

Cộng `BigDecimal` trên các giá trị đã được chuẩn hóa cùng currency có tính kết hợp toán học phù hợp; nhưng các bước làm tròn theo từng partition có thể làm tổng khác so với làm tròn ở toàn cục. Số thực `double` còn có khác biệt rounding theo merge tree.

### Retry có thể làm cộng trùng partial

Worker A phát partial `(HCM,count=10,sum=1000)`, crash trước khi nhận ack. Worker A' chạy lại cùng source range và phát partial giống hệt. Nếu global `merge` cả hai, kết quả thành count 20/sum 2000. **Tính kết hợp/giao hoán không đồng nghĩa idempotent.**

Cần một logical contribution ID có `job/partition/range/epoch`, checkpoint, dedup/upsert hoặc transactional merge tương ứng. `attemptId` mới không tạo quyền tính cùng dữ liệu thêm một lần.

### Key skew và partitioning

Khi một tenant/region nhận 80% event, group key ấy có thể thành hot key. Có thể preaggregate cục bộ, dùng salt/shard rồi merge lại nếu state mergeable, hoặc phân quyền theo tenant. Nhưng phải tránh trộn key của hai tenant và kiểm chứng **mỗi event chỉ đóng góp một lần**.

## 19. Concurrency: Map thread-safe và thuật toán đúng là hai việc

`HashMap` không an toàn cho các cập nhật đồng thời không đồng bộ. Ví dụ:

```java
// PHẢN VÍ DỤ: nhiều thread cùng thay đổi HashMap.
Map<String, Long> counts = new HashMap<>();
events.parallelStream().forEach(e ->
    counts.merge(e.region(), 1L, Long::sum)
);
```

Có thể mất cập nhật, hỏng kết quả hoặc gặp hành vi ngoài hợp đồng. Một hướng là dùng collector/parallel reduction phù hợp để mỗi task có accumulator riêng, rồi merge. Hoặc dùng `ConcurrentHashMap` đúng mục đích:

```java
ConcurrentHashMap<String, LongAdder> concurrent =
    new ConcurrentHashMap<>();

events.parallelStream().forEach(e ->
    concurrent
        .computeIfAbsent(
            e.region(),
            key -> new LongAdder()
        )
        .increment()
);
```

Snippet cần import `java.util.concurrent.ConcurrentHashMap` và `java.util.concurrent.atomic.LongAdder`. `LongAdder` thích hợp đếm dưới contention, nhưng **snapshot toàn bộ map trong khi threads còn cập nhật không phải ảnh chụp atomic**; `sum()` không đồng nghĩa barrier cho mọi key. Nếu cần final result nhất quán, đợi worker hoàn tất/barrier hoặc dùng giao thức snapshot.

### `ConcurrentHashMap.merge` và hàm remapping

`ConcurrentHashMap.merge` cung cấp thao tác cập nhật atomic thích hợp cho mapping/key theo contract của implementation. Nhưng hàm remapping phải ngắn, nhất quán, không có blocking I/O hoặc side effect ngoại vi, và không cố cập nhật đệ quy chính map theo cách bị cấm. **Đừng gọi remote API bên trong `compute/merge`** để khỏi giữ lock/bin và tạo nghẽn khó dự đoán.

### Value mutable không tự thread-safe

`ConcurrentHashMap<K,ArrayList<V>>` vẫn có value là `ArrayList` không an toàn khi nhiều thread cùng `add`. Nếu cần nhiều value, cân nhắc collector kết hợp cục bộ, queue/list đồng thời đúng contract, hoặc ownership theo key/partition. Đừng chỉ đổi tên lớp map rồi tin cả đồ thị object đã thread-safe.

### Quyền sở hữu state

Dùng một map tạm **trong một lần chạy** và không chia sẻ cho request/run khác. Nếu accumulator của job A bị job B tái sử dụng qua cache/static field, kết quả có thể lẫn dữ liệu. Khi publish snapshot, dùng immutable DTO/defensive copy; không đưa live map mutable ra ngoài rồi để consumer quan sát dữ liệu đang đổi.

## 20. Null, missing reference và xung đột cần có quyết định rõ

Giả sử một order tham chiếu `customerId=c9` không có trong bảng khách hàng hiện tại.

Có nhiều quyết định nghiệp vụ:

| Chính sách | Ý nghĩa | Khi phù hợp |
| --- | --- | --- |
| **Inner join** | Không tạo enriched row chính | Khi report chỉ tính record có reference hợp lệ; phải đối soát unmatched |
| **Left join** | Giữ order và đánh dấu `customer=null/UNKNOWN` | Khi output schema cho phép thiếu enrichment; không tự suy segment |
| **Quarantine** | Lưu order chờ sửa/tham chiếu đúng | Khi yêu cầu quality nghiêm ngặt |
| **Retry reference** | Chờ reference snapshot đến muộn | Chỉ khi có evidence reference chưa đầy đủ, còn deadline |
| **Fail batch/stage** | Không công bố output thiếu | Khi mọi order bắt buộc có customer |
| **Fallback reference** | Dùng phiên bản khác theo hợp đồng | Chỉ khi version/validity và audit được quy định |

Không nên dùng:

```java
Customer customer = index.getOrDefault(
    order.customerId(), new Customer("unknown", "RETAIL")
);
```

nếu hợp đồng không cho phép tự gán RETAIL. Kết quả sẽ trông đầy đủ nhưng sai phân nhóm.

### Missing không đồng nghĩa lỗi hạ tầng

Nếu `index` xây từ snapshot được xác nhận đầy đủ và `get` trả null, đó là một **unmatched lookup** theo snapshot. Nếu nạp snapshot lỗi giữa chừng vì DB timeout, kết quả null từ map thiếu dữ liệu **không chứng minh** customer không tồn tại.

Do đó bước build index cần metadata `referenceVersion`, source completeness, count/checksum/schema validity; chỉ publish index để join sau khi đạt validation gate.

### Duplicate giống hệt cũng cần đo

Dữ liệu tham chiếu có hai dòng giống nhau có thể được dedup theo policy. Nhưng đừng bỏ qua mọi duplicate bất kể payload: cùng customer ID mà segment khác nhau có thể do version hoặc sự cố dữ liệu nghiêm trọng. Giữ `duplicateEquivalent` và `conflictCount` có reason, không chỉ đếm index size.

## 21. Lỗi và khôi phục khi dùng Map

Một map RAM có thể đang chứa summary đúng ở thời điểm hiện tại, nhưng mất khi process chết. Hãy phân biệt các mốc:

```text
FETCHED input
 → VALIDATED / NORMALIZED
 → LOOKUP / GROUPED IN MEMORY
 → RESULT STAGED
 → SINK COMMITTED
 → SOURCE ACKNOWLEDGED
```

**Grouped in memory không đồng nghĩa sink committed.** Nếu source ack ngay sau `Map.merge` mà chưa có checkpoint/transaction, crash làm mất trạng thái và source có thể không phát lại đóng góp.

### Khi gặp lỗi ở từng bước

| Bước | Lỗi | Chính sách an toàn thường gặp |
| --- | --- | --- |
| Parse | Amount không hợp lệ | `FAILED_DATA` / quarantine theo contract |
| Normalize key | Region không chuẩn hóa được | Reason ổn định, không tự default |
| Build index | Duplicate reference conflict | Dừng hoặc resolver version rõ |
| Reference fetch | DB timeout | Retry/backpressure theo budget, không coi missing |
| Lookup | Key absent trong snapshot hoàn chỉnh | Unmatched/left join/quarantine |
| Aggregate | `Math.addExact` overflow hoặc invariant sai | Dừng scope, điều tra; không xuất tổng sai |
| Sink write | Timeout sau request | `COMMIT_UNKNOWN`; query operation hoặc idempotent retry |
| Checkpoint | State chưa được ghi bền | Không ack vượt đóng góp pending |
| Replay | Cùng eventId ở offset khác | Dedup theo logical identity/namespace |
| Correction | Revision mới thay amount/segment | Trừ đóng góp cũ/cộng mới hoặc upsert version |

### Không bắt tất cả lỗi rồi tự ack

Một mẫu nguy hiểm:

```java
try {
    groups.merge(key, summary, Summary::merge);
    sink.write(groups);
} catch (Exception e) {
    log.warn("Bad record", e);
}
source.acknowledge(offset);
```

Đây chỉ là phản ví dụ. Lỗi database hoặc bug aggregate không phải lỗi dữ liệu riêng lẻ; ack vô điều kiện có thể làm mất event. Phải có trạng thái per-record/per-range, xác nhận commit và checkpoint liên tục.

## 22. Kiểm thử Map: đúng logic hơn là chỉ không exception

Bộ test cần dùng dữ liệu có chủ đích để chứng minh grouping, counting và join đúng:

| Test | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Input rỗng | Không có order | Map nhóm rỗng; không sinh group giả |
| Reference rỗng | Có PAID order | Theo policy unmatched/quarantine, không tự tạo customer |
| Một key | N orders cùng key | Count=N, sum đúng, K=1 |
| N key duy nhất | Mỗi order key khác | K=N; state/cost được đo |
| Duplicate reference giống nhau | c1/RETAIL lặp | Một index entry, duplicate metric tăng |
| Duplicate reference mâu thuẫn | c1/RETAIL và c1/VIP | Conflict được phát hiện hoặc resolver version |
| Duplicate order giống nhau | o02 replay | Một logical contribution, không nhân tiền |
| Duplicate order xung đột | o02 cùng ID khác amount | Phát hiện conflict, không im lặng bỏ/ghi đè |
| Status CANCELLED | Order hợp lệ nhưng không paid | REJECTED, không tính doanh thu |
| Currency khác nhau | USD và VND cùng region | Tách group và tổng theo currency |
| Case/space khác | `" hcm "` và `"HCM"` | Cùng canonical key |
| Tenant khác nhưng ID giống | tenant-A/c1 và tenant-B/c1 | Không trộn reference/key |
| Null field | Customer ID null | Data error rõ ở validation |
| Map có value null | `get` và `containsKey` | Đúng semantics absent/null |
| Hash collision | Hai key khác có hash trùng | Map vẫn phân biệt bằng equals |
| Mutable key | Sửa list key sau `put` | Test chỉ ra anti-pattern; thay record |
| One-to-many reference | Một order ghép nhiều contacts | Đúng fan-out hoặc policy chọn 1 |
| Inner vs left join | Reference absent | Decision/row count đúng chính sách |
| GroupingBy mặc định | N lớn, K nhỏ | Nhận biết List giữ N reference |
| Counting downstream | N lớn, K nhỏ | State theo K, count đúng |
| `Map.merge` overflow | Count gần Long.MAX_VALUE | Có hành vi explicit, không wrap im lặng |
| `BigDecimal` scale | Amount có ba chữ số thập phân | Reject/round đúng policy |
| Average từ partial | Count nhóm không đều | `sum/count` đúng, không avg-of-avg |
| Sort tie | Hai group cùng total | Thứ tự output xác định theo key |
| Concurrent updates | N threads cập nhật | Có barrier/collector/concurrent safe path |
| Snapshot concurrent | Reader đang xem state | Không coi snapshot live là atomic |
| Batch retry | Chunk đã commit rồi replay | Partial không cộng hai lần |
| Late event | Window đã phát | Upsert/retraction và state TTL đúng |
| Reference version lệch | Worker dùng v7 và v8 | Không merge mù thành cùng group |
| Hot key | 80% input cùng key | Quan sát skew và backpressure |
| Source ack thất bại | Sink commit, ack mất | Replay idempotent, không double count |
| Disk/state quota đầy | K tăng vượt budget | Backpressure/spill/fail rõ, không silent drop |

### Invariant 1 — Phân loại mỗi input đúng một lần theo hợp đồng

Với snapshot hữu hạn và các nhóm trạng thái loại trừ:

\[
N_{\mathrm{raw}}
=N_{\mathrm{accepted}}
+N_{\mathrm{rejected}}
+N_{\mathrm{failedData}}
+N_{\mathrm{duplicate}}
+N_{\mathrm{pending}},
\]

khi các nhóm đã được định nghĩa đầy đủ và không chồng lấp. Nếu dữ liệu đang được xử lý hoặc nguồn chưa xác định số record dự kiến, cần thêm trạng thái hoặc giới hạn phạm vi trước khi dùng phương trình.

### Invariant 2 — Số đóng góp được bảo toàn sau grouping

Khi mỗi accepted event thuộc đúng một group:

\[
\sum_{k\in K}\mathrm{count}(k)
=N_{\mathrm{accepted}}.
\]

Với fan-out, join one-to-many hoặc sliding windows, vế phải là **số đóng góp sau fan-out** chứ không phải input raw count.

### Invariant 3 — Tổng amount theo currency

\[
\forall c,\quad
\sum_{\substack{k\in K\\currency(k)=c}}
\mathrm{sum}(k)
=
\sum_{\substack{e\in accepted\\currency(e)=c}}
\mathrm{amount}(e).
\]

Nếu có correction, đồng bộ với tập đóng góp logic cuối; không cộng cả revision cũ lẫn mới.

### Invariant 4 — Lookup giữ đúng quan hệ và version

Một inner join many-to-one chỉ tạo một output cho mỗi matched input nếu index theo key là duy nhất và reference đúng snapshot. Bản không matched có reason; duplicate/conflict reference được phát hiện. Với reference theo lịch sử, lookup phải theo event time/validity.

### Invariant 5 — Replay không làm thay đổi kết quả cuối

Cùng một logical input snapshot/rule/reference version chạy lại không làm tăng số đóng góp trong sink đã commit. Local `HashSet`/`HashMap` chỉ đủ trong một scope RAM; production cần dedup/transaction/checkpoint có durability và retention tương ứng.

## 23. Quan sát hiệu năng và tính đúng của Map

Một số metric hữu ích:

| Metric | Vì sao cần |
| --- | --- |
| `input_records_total` | Số raw record theo phạm vi snapshot/epoch |
| `unique_business_events_total` | Số logical event sau dedup |
| `duplicate_replay_total` | Lượt event bị nhận diện replay |
| `duplicate_conflict_total` | Cùng ID khác payload/version |
| `reference_rows_total` | Số dòng nguồn reference |
| `reference_unique_keys` | Cardinality index |
| `reference_duplicate_equivalent_total` | Dòng reference trùng nội dung |
| `reference_conflict_total` | Khóa reference nhiều giá trị mâu thuẫn |
| `reference_lookup_hit_total` | Số lần lookup thành công |
| `reference_lookup_miss_total` | Unmatched trong snapshot đầy đủ |
| `reference_lookup_error_total` | Phụ thuộc/index không thể tra chính xác |
| `group_key_count` | Cardinality summary state |
| `group_count_conservation_gap` | Chênh giữa accepted contributions và sum groupCount |
| `amount_reconciliation_gap_by_currency` | Sai lệch doanh thu sau aggregate |
| `map_state_bytes` | Bộ nhớ thực của state/map |
| `hash_collision_observed` (nếu đo được) | Đánh giá phân phối key/hash bất thường |
| `gc_pause_seconds` và `allocation_rate` | Tác động object/map allocation |
| `join_fanout_ratio` | Phát hiện join nhiều dòng hơn dự kiến |
| `hot_key_fraction` | Tỷ lệ event thuộc key nóng |
| `checkpoint_lag` | Khoảng tiến độ chưa xác nhận |
| `retry_attempts_total` | Lượt xử lý lại, không phải event mới |
| `state_ttl_evictions` | Theo dõi state bị dọn |
| `spill_bytes` và `queue_depth` | Áp lực tài nguyên khi K lớn |

Không dùng từng `customerId` hoặc `orderId` làm label time-series metric cho mọi value; điều đó tạo cardinality vô hạn ở hệ thống quan sát. Giữ ID chi tiết trong audit/log có retention và quyền truy cập phù hợp.

### Đo đúng phân phối khóa

Benchmark với ba workload:

1. **K nhỏ, N lớn:** 1 triệu order nhưng chỉ vài trăm group key. Map summary thường giảm dữ liệu rõ.
2. **K≈N:** gần như mỗi order một group. Map có thể trở thành overhead, cần quota/spill.
3. **Một hot key:** 80% order cùng region/tenant/window. CPU và phân phối worker có thể bị skew dù K nhỏ.

Đo throughput **đã commit**, p95/p99 latency, peak heap/GC, số lookup/hit/miss, byte shuffle, checkpoint time và correctness. Không chỉ đo số lần `put`/`merge` chạy mỗi giây trong một vòng lặp nhân tạo rồi coi đó là hiệu năng toàn pipeline.

## 24. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `put` để đếm | Chỉ giữ value cuối, không tăng count | `merge` hoặc `compute` với phép cộng đúng |
| Dùng `put` khi xây reference index | Ghi đè duplicate/conflict | `putIfAbsent` + chính sách conflict/version |
| Lấy `hashCode` làm ID | Collision gây nhầm dữ liệu | Dùng identity/equals đầy đủ |
| Key mutable | Tra cứu thất bại sau khi key thay đổi | Record/component bất biến |
| Lược currency khỏi group key | Trộn đơn vị tiền | Key có currency/convert theo policy |
| Lược tenant khỏi lookup key | Nhầm khách hàng xuyên tenant | Composite key theo namespace |
| Dùng `getOrDefault` để che null | Không phân biệt absent với mapped-to-null | Cấm null value hoặc kiểu lookup result |
| `groupingBy` mặc định dù chỉ cần count | Giữ mọi raw reference, tăng RAM | `counting()` hoặc accumulator |
| Cộng trung bình partial | Average sai khi count khác nhau | Merge `(sum,count)` rồi finalize |
| Lấy local top-1 rồi global top-1 | Bỏ key có tổng lớn nhất | Giữ đủ partial/upper bound |
| Inner join mà bỏ unmatched không đo | Mất doanh thu âm thầm | Counter/quarantine/policy rõ |
| One-to-many join rồi cộng amount từng dòng | Nhân doanh thu | Phân bổ/fan-out hoặc aggregate trước với chứng minh |
| Lookup timeout coi là NOT_FOUND | Bỏ record hợp lệ khi infra lỗi | Tách error và missing |
| `HashMap` chia sẻ qua parallel Stream | Race/mất cập nhật | Per-task collector hoặc concurrent-safe state |
| `ConcurrentHashMap<K,ArrayList<V>>` | List value vẫn không thread-safe | Ownership/collector/safe value |
| Dựa vào thứ tự `HashMap` | CSV/test không tái lập | Sort entry với tie-break |
| Dùng map RAM để dedup vĩnh viễn | Crash quên identity, replay nhân tiền | Durable state/idempotency/checkpoint |
| Gộp snapshot version mới bằng phép cộng | Nhân dữ liệu khi correction | Upsert/retraction/delta theo version |
| Không giới hạn số key/window | OOM/state quá lớn | Quota/TTL/spill/backpressure |
| Đổi event time theo lúc xử lý | Sai cửa sổ khi dữ liệu muộn | Giữ timestamp nguồn và late-data policy |
| Coi `processed` là `published` | Report hiển thị thiếu/dở dang | Transaction/manifest + đối soát |
| Catch mọi exception rồi ack | Mất bản ghi khi bug/infra lỗi | Phân loại và checkpoint theo tác động bền |

## 25. Bài tập vận dụng

Một nền tảng DATA_PROCESSING nhận **hai nguồn**:

- **Đơn hàng**: `tenantId, orderId, revision, customerId, status, region, currency, amount, eventTime`.
- **Khách hàng tham chiếu**: `tenantId, customerId, segment, validFrom, validTo, referenceVersion`.

Nguồn order có replay và correction; cùng `orderId` có thể xuất hiện ở nhiều partition; bảng khách hàng có lịch sử chuyển segment. Bạn cần xây báo cáo số order/amount theo `(tenantId,region,currency,segment,5-minute-window)`, cho phép late event, và xuất bản một snapshot kết quả sau validation.

Hãy thực hiện:

1. **Định nghĩa key** cho dedup, customer lookup, reference history và aggregate. Giải thích vì sao chỉ dùng `customerId` không đủ.
2. Chọn `HashMap`, `TreeMap`, `LinkedHashMap` hoặc index đa trị cho từng mục đích; nêu semantics về thứ tự/cập nhật.
3. Viết Java 17 dùng `Map.merge` đếm PAID events theo region và `Map<GroupKey,Summary>` cộng `BigDecimal` theo currency, không giữ raw list nếu chỉ cần aggregate.
4. Tạo `record GroupKey` bất biến, chuẩn hóa region/currency và kiểm thử `equals/hashCode` với khóa trùng nội dung.
5. Tạo index customer theo `(tenantId,customerId)`, phát hiện duplicate tương đương và conflicting revisions.
6. Dùng `NavigableMap.floorEntry(eventTime)` để tìm bản reference đang hiệu lực; thêm kiểm tra `validTo` và source version.
7. Phân loại lookup `FOUND`, `NOT_FOUND`, `REFERENCE_UNAVAILABLE` và `VERSION_CONFLICT`; không biến timeout thành missing.
8. Tạo ví dụ customer c1 có hai contacts và mô tả tại sao join one-to-many có thể nhân số dòng/doanh thu.
9. Dùng `Collectors.groupingBy(..., counting())` làm oracle so với vòng lặp `Map.merge`; chỉ rõ overhead khi dùng `groupingBy` mặc định.
10. Đặt ba bộ dữ liệu: N lớn/K nhỏ, K≈N và hot key; ước lượng bộ nhớ và throughput, rồi đo thực tế.
11. Xử lý cùng `(tenantId,orderId,revision)` xuất hiện hai lần giống hệt và xuất hiện với amount khác nhau; policy nào ngăn double count?
12. Xử lý correction đổi amount và segment sau khi báo cáo cửa sổ đã phát; thiết kế upsert/retraction và output version.
13. Chia dữ liệu cho bốn worker, local aggregate rồi global merge; chứng minh điều kiện để hai tầng bằng tổng hợp trực tiếp.
14. Thiết kế bounded state/map và checkpoint để nguồn bị replay sau worker crash không nhân doanh thu.
15. Tạo thử nghiệm `parallelStream`; so per-task collector và `ConcurrentHashMap` với việc dùng `HashMap` chia sẻ sai; chứng minh kết quả sau barrier.
16. Kiểm tra input rỗng, key null, duplicate key, hash collision, lookup miss, join fan-out, overflow, currency, late event, reference version đổi và checkpoint lag.
17. Thiết kế dashboard với `reference_lookup_miss`, `group_key_count`, `hot_key_fraction`, `state_bytes`, `amount_gap`, `replay_total` và `checkpoint_age`.
18. Lập một *decision record* ngắn: trong tình huống nào dùng Java Map in-memory; khi nào chuyển sang state store/DB/on-disk index và cần bảo đảm nhất quán gì.

**Tiêu chí hoàn thành:** reviewer phải xác nhận được **key đúng phạm vi, reference snapshot hợp lệ, duplicate/conflict được phân giải, số đóng góp không bị nhân, kết quả grouping/amount đối chiếu được theo currency, và state/tiến độ có thể khôi phục qua retry**.

## Ghi nhớ

**`Map` biến bài toán nhóm, đếm và tra cứu thành thao tác theo khóa**: `merge` để tăng count/sum, `computeIfAbsent` để gom danh sách đa trị, `putIfAbsent` để phát hiện reference conflict, `get` để lookup, và `Collectors.groupingBy`/`counting` để diễn đạt các phép gom nhóm bằng Stream API. Chọn `HashMap` cho cập nhật/lookup kỳ vọng nhanh, `TreeMap` khi cần range/as-of, `LinkedHashMap` khi cần thứ tự chèn có chủ đích, và concurrent map/collector phù hợp khi nhiều thread cùng xử lý.

Trong DATA_PROCESSING, **đúng thuật toán Map là điều kiện cần, không phải toàn bộ bảo đảm kết quả**. Khóa phải đúng namespace, bất biến và chuẩn hóa; source và bảng tham chiếu phải có version; duplicate/correction cần policy; one-to-many join phải đối soát fan-out; kết quả tổng hợp phải kiểm tra count và amount theo currency. Với batch cần staging/manifest, với streaming cần window state/TTL/checkpoint, với distributed cần partial identity/fencing và retry idempotent. **Chỉ công bố số liệu khi bạn giải thích được mỗi bản ghi đã đóng góp vào khóa nào, bao nhiêu lần, dựa trên dữ liệu đối ứng nào, và bằng chứng nào chứng minh kết quả vẫn đúng sau khôi phục.**

