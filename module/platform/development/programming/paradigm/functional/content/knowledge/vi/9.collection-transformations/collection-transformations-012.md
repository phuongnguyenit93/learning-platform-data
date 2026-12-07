# Kết hợp nhiều phép biến đổi thành một luồng xử lý có thể đọc được

## 1. Từ một chuỗi thao tác nhỏ đến một pipeline dễ hiểu

Một ứng dụng bán hàng phải tổng hợp số lượng và doanh thu theo mã sản phẩm. Dữ liệu đầu vào gồm nhiều đơn hàng, mỗi đơn có nhiều dòng sản phẩm; chỉ các đơn **đã thanh toán** mới được tính. Người đọc code cần trả lời được các câu hỏi:

- Những đơn hàng nào được chọn?
- Mỗi đơn được mở thành các dòng nào?
- Doanh thu từng dòng được tính lúc nào?
- Các dòng cùng mã sản phẩm được cộng ra sao?
- Kết quả có được sắp xếp và trình bày rõ không?
- Các lỗi như overflow, null, sai trạng thái đơn được xử lý ở đâu?

Nếu đặt toàn bộ công việc trong một vòng lặp dài với nhiều biến mutable, những câu hỏi có thể bị lẫn nhau. Java 17 hỗ trợ biểu diễn việc biến đổi dữ liệu thành **pipeline các bước có trách nhiệm rõ**:

```text
List<Order>
     │
     ▼
filter(paid orders)
     │
     ▼
flatMap(lines in each paid order)
     │
     ▼
map(line to normalized sales fact)
     │
     ▼
collect(group and sum by SKU)
     │
     ▼
sort(by sales descending, SKU ascending)
     │
     ▼
List<SalesSummary>
```

Mỗi bước thể hiện một **quyết định riêng**: chọn, mở rộng, biến đổi, nhóm, sắp xếp và trả kết quả. Đó là tinh thần của bài học **“Kết hợp nhiều phép biến đổi thành một luồng xử lý có thể đọc được”**, thuộc chương **Biến đổi tập hợp** của module **FUNCTIONAL_PROGRAMMING**.

Module tập trung vào tư duy lập trình hàm ở mức mô hình ngôn ngữ: pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation; suy luận về tác dụng phụ, Functor/Monad và những đánh đổi khi áp dụng phong cách hàm vào thiết kế phần mềm. Bài này áp dụng các khái niệm ấy vào cách tổ chức luồng xử lý collection trong **Java 17**, đồng thời không xem Stream API là lựa chọn bắt buộc cho mọi bài toán.

### Mục tiêu sau bài

Bạn có thể:

1. Biến yêu cầu nghiệp vụ thành sơ đồ biến đổi có kiểu đầu vào/đầu ra ở từng bước.
2. Phân biệt thao tác trung gian `map`, `filter`, `flatMap`, `distinct`, `sorted` và thao tác cuối `collect`, `reduce`, `toList`.
3. Viết một pipeline có tên bước rõ, đọc từ trái qua phải mà không mất hợp đồng nghiệp vụ.
4. Giải thích sự khác biệt giữa **biến đổi từng phần tử**, **chọn phần tử**, **làm phẳng**, **gộp nhóm**, **tổng hợp** và **sắp xếp**.
5. Hiểu vì sao Java Stream lazy và terminal operation có thể dừng sớm hoặc không chạy mọi mapper.
6. Đặt validation ở ranh giới thích hợp thay vì dùng filter để che lỗi dữ liệu.
7. Giữ dữ liệu bất biến và side effects được tách khỏi functional core.
8. Chọn null/Optional/Result với ngữ nghĩa rõ ràng khi một stage có thể thiếu giá trị hoặc thất bại.
9. Kiểm soát thứ tự, duplicate, precision/overflow, resource lifecycle và nguy cơ concurrency.
10. Tách những pipeline dài thành các hàm có tên có thể test độc lập.
11. Viết chương trình Java 17 chạy được cùng kiểm thử JUnit 5/property/metamorphic.
12. Đánh giá lúc nào nên dùng Stream, vòng lặp hoặc abstraction pipeline cấp cao hơn.

## 2. Pipeline là gì? Không nhất thiết phải dùng Stream

Theo mô hình đơn giản, pipeline là một chuỗi phép biến đổi:

```text
A ──f──► B ──g──► C ──h──► D
```

Kết quả tương đương với phép hợp thành:

```text
h(g(f(a)))
```

Nếu mỗi bước có kiểu:

```text
f : A → B
g : B → C
h : C → D
```

thì toàn pipeline có kiểu:

```text
h ∘ g ∘ f : A → D
```

Với collection, một bước có thể chuyển cả ngữ cảnh:

```text
List<A> → List<B> → List<C>
```

hoặc chuyển hình dạng:

```text
List<Order> → List<Line> → Map<Sku,Totals>
```

### 2.1. Pipeline là cách phân chia trách nhiệm

Một pipeline có chất lượng không chỉ là nhiều lời gọi `.map(...).filter(...)`. Nó giúp người đọc thấy **dữ liệu đang ở dạng nào** và **vì sao bước sau cần bước trước**.

Ví dụ:

```java
List<String> names = List.of(
    " Lan ", " ", "Minh"
);

List<String> normalized = names.stream()
    .map(String::strip)
    .filter(name -> !name.isEmpty())
    .map(name -> name.toUpperCase(Locale.ROOT))
    .toList();

// ["LAN", "MINH"]
```

Ba bước có ba ý nghĩa:

1. Chuẩn hóa khoảng trắng.
2. Bỏ những tên đã thành chuỗi rỗng theo chính sách.
3. Chuyển chữ hoa để hiển thị.

### 2.2. Không dùng Stream cũng có thể thiết kế pipeline

```java
List<String> normalized =
    normalizeNames(names);
```

`normalizeNames` có thể dùng vòng lặp cục bộ hoặc các hàm chuyên biệt. Điều quan trọng là **hợp đồng dữ liệu và luồng biến đổi tường minh**, không phải ép buộc mọi thứ thành một cú pháp duy nhất.

## 3. Viết sơ đồ kiểu trước khi viết code

Một kỹ năng rất hữu ích là ghi lại các kiểu sau mỗi stage:

```text
List<Order>
   │ paid only
   ▼
List<Order>
   │ extract line items
   ▼
List<OrderLine>
   │ attach order ID and calculate amount
   ▼
List<SalesFact>
   │ aggregate by SKU
   ▼
Map<String, SkuTotal>
   │ sort and project
   ▼
List<SalesSummary>
```

Khi nhìn sơ đồ, ta biết:

- `filter` giữ kiểu phần tử, nhưng có thể giảm số phần tử.
- `flatMap` đổi từ collection các đơn thành các dòng sản phẩm.
- `map` đổi từ `OrderLine` thành `SalesFact`.
- `collect` thay container từ sequence thành `Map`/bản tổng hợp.
- `sorted` thay thứ tự để phục vụ báo cáo.

### 3.1. Tránh đổi kiểu ngầm bằng raw casts

Nếu một stage trả String và stage kế tiếp cần OrderLine, compiler không thể giúp khi bạn ép mọi thứ về `Object`/raw `Function` rồi cast. Giữ generic rõ giúp phát hiện pipeline sai trước khi chạy.

### 3.2. Truyền metadata tại đúng thời điểm

Nếu `OrderLine` chưa có order ID nhưng báo cáo cần biết nguồn dòng, hãy gắn order ID **khi còn ở trong Order**:

```java
orders.stream()
    .flatMap(order ->
        order.lines().stream()
            .map(line ->
                new SalesFact(
                    order.id(),
                    line.sku(),
                    line.quantity()
                )
            )
    );
```

Nếu làm phẳng rồi đánh rơi order ID, không có cách tổng quát để khôi phục nó từ `Line` một cách chính xác.

## 4. Đọc pipeline theo từng “động từ”

Một quy tắc đọc giúp tránh nhầm:

| Động từ | Stream operation | Câu hỏi |
| --- | --- | --- |
| Chọn | `filter` | Giữ lại phần tử nào? |
| Biến đổi | `map` | Mỗi phần tử trở thành gì? |
| Mở rộng/làm phẳng | `flatMap` | Một phần tử mở ra bao nhiêu kết quả? |
| Loại trùng | `distinct` | Giá trị nào được coi là trùng? |
| Sắp xếp | `sorted` | Thứ tự nào là ý nghĩa mong muốn? |
| Giới hạn | `limit` / `skip` | Lấy phần nào của sequence? |
| Tìm | `findFirst` / `findAny` | Có cần toàn bộ dữ liệu không? |
| Kiểm điều kiện | `anyMatch` / `allMatch` | Predicate nào quyết định kết quả? |
| Gộp | `reduce` | Hai phần tử kết hợp ra sao? |
| Thu thập | `collect` | Kết quả cuối có cấu trúc gì? |
| Materialize List | `toList` | Có cần một danh sách output không? |

### 4.1. Động từ nghiệp vụ thường quan trọng hơn tên API

```java
.filter(Order::isPaid)
```

dễ hiểu nếu định nghĩa `isPaid` rõ. Nhưng:

```java
.filter(o -> o.status() == 3 && o.flag() != 0)
```

khiến người đọc phải đoán `3` và `flag`. Tách thành một predicate có tên là cách tăng khả năng đọc đáng kể.

## 5. Thứ tự các bước là một phần của ý nghĩa

Cho dữ liệu:

```java
List<String> raw = List.of(
    "  a  ", "  ", "b"
);
```

Pipeline hợp lý:

```java
List<String> result = raw.stream()
    .map(String::strip)
    .filter(s -> !s.isEmpty())
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toList();

// ["A", "B"]
```

Nếu lọc trước:

```java
List<String> result = raw.stream()
    .filter(s -> !s.isEmpty())
    .map(String::strip)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toList();

// ["A", "", "B"]
```

Chuỗi `"  "` không rỗng trước `strip`, nên nó qua `filter`. Đổi thứ tự đã **thay kết quả**.

### 5.1. Không xem mọi bước là giao hoán

Phép hợp thành hàm có luật **kết hợp**: đổi nhóm `(f∘g)∘h` với `f∘(g∘h)` (khi khớp kiểu). Nhưng nó **không giao hoán** nói chung: không được đảo f/g chỉ vì thích.

### 5.2. Ví dụ lọc và nhân số

```java
List<Integer> values =
    List.of(1, Integer.MAX_VALUE);

List<Integer> filteredFirst = values.stream()
    .filter(n -> n > 0)
    .map(n -> n * 2)
    .toList();
```

Nếu đổi thành map trước filter:

```java
List<Integer> mappedFirst = values.stream()
    .map(n -> n * 2)
    .filter(n -> n > 0)
    .toList();
```

Java `int` overflow có thể làm phần tử vốn dương thành giá trị âm, khiến filter sau map loại bỏ nó. **Đầu vào hợp lệ và số học biểu diễn được** là điều kiện quan trọng khi chứng minh một phép đổi thứ tự.

## 6. Phân biệt intermediate operation và terminal operation

Trong Java Stream:

```java
Stream<String> pipeline =
    names.stream()
        .map(String::strip)
        .filter(s -> !s.isEmpty());
```

`map` và `filter` là **intermediate operations**, tạo mô tả pipeline. Chúng không tự materialize toàn bộ kết quả.

```java
List<String> result = pipeline.toList();
```

`toList()` là **terminal operation**, tiêu thụ Stream để tạo kết quả.

### 6.1. Stream là single-use

```java
Stream<String> pipeline = source.stream()
    .map(String::strip);

List<String> first = pipeline.toList();

// Không gọi pipeline.count() tiếp trên
// Stream đã tiêu thụ.
```

Nếu cần chạy lại, tạo một Stream mới từ collection/supplier thích hợp, hoặc materialize kết quả trước rồi tái dùng collection.

### 6.2. Không nhầm laziness với caching

`names.stream().map(f)` không tính trước kết quả của f. Khi tạo Stream mới rồi dùng terminal, f có thể được gọi lại. Không có memoization tự động chỉ vì dùng functional style.

## 7. Lười đánh giá: mỗi phần tử thường đi qua nhiều bước trước phần tử tiếp

Trong pipeline đơn giản:

```java
List<String> result = List.of(
    " a ", " b "
).stream()
    .map(String::strip)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toList();
```

Một triển khai Stream có thể thực hiện các stage theo **chiều dọc từng phần tử** (pipelining) thay vì tạo List đầy đủ sau mỗi `map`. Điều đó giúp tránh nhiều collection tạm.

### 7.1. Mô hình đánh giá

```text
"a" → strip → uppercase → output[0]
"b" → strip → uppercase → output[1]
```

Hình minh họa mô tả sự truyền qua các stage; API không bắt buộc một lịch callback duy nhất có thể quan sát bằng logging, đặc biệt khi tối ưu hoặc parallel.

### 7.2. Đừng đưa side effect bắt buộc vào mapper

```java
long count = source.stream()
    .map(value -> {
        audit(value);
        return value;
    })
    .count();
```

Với source có kích thước biết trước và các thao tác giữ cardinality, `count` có thể được tính mà **không duyệt từng phần tử, không gọi map callback**, theo khả năng tối ưu Stream. Vì vậy pipeline với mapper effectful không phải cơ chế audit đáng tin.

### 7.3. Các terminal short-circuit

`findFirst`, `findAny`, `anyMatch`, `allMatch` và `noneMatch` có thể không cần xử lý hết nguồn. `limit(n)` có thể giới hạn số output. Một pipeline đọc được phải rõ **có cần toàn bộ đầu vào hay chỉ cần một kết quả**.

## 8. Một nguyên tắc để pipeline dễ đọc: mỗi bước có một lý do tồn tại

So sánh:

```java
var output = orders.stream()
    .filter(o -> o.status() == PAID)
    .flatMap(o -> o.lines().stream())
    .map(l -> ...)
    .filter(x -> ...)
    .collect(...);
```

với:

```java
var output = orders.stream()
    .filter(Order::isPaid)
    .flatMap(OrderProcessing::factsFrom)
    .filter(SalesFact::isReportable)
    .collect(salesTotalsBySku());
```

Bản thứ hai làm lộ **ý định**, nếu tên và helper được định nghĩa tốt. Một biến tên `output` vẫn có thể không rõ; đặt tên như `totalsBySku` sẽ bổ sung ý nghĩa.

### 8.1. Tách logic miền khỏi cơ chế duyệt

`isPaid` không nên chứa DB query. `factsFrom` nên có hợp đồng rõ về việc một Order tạo ra các SalesFact nào. `salesTotalsBySku` nên xác định duplicate/overflow/ordering policy.

### 8.2. Tránh helper quá vụn

Đặt tên cho một phép toán có ý nghĩa đáng kể hữu ích. Nhưng tách `n -> n+1` thành chuỗi 10 helper trivial có thể khiến người đọc phải nhảy file liên tục. Cân bằng khả năng đọc giữa pipeline và hàm nhỏ.

## 9. `map`: một phần tử vào, một phần tử ra

```java
List<String> labels = prices.stream()
    .map(cents -> cents + " cents")
    .toList();
```

Với List có thứ tự được xử lý hoàn tất, map giữ **số vị trí**, thứ tự gặp phần tử và duplicate. Kiểu phần tử có thể thay:

```text
List<Long> ─map(Long→String)─► List<String>
```

### 9.1. Map có thể dùng method reference

```java
List<Integer> lengths = names.stream()
    .map(String::length)
    .toList();
```

### 9.2. Map không tự loại null

`Stream.map` có thể sinh null nếu mapper trả null. Nếu business contract cấm null, xác thực đầu ra hoặc dùng typed Result. Đừng nghĩ null có nghĩa “bỏ phần tử”; chỉ `filter`/`flatMap` với semantics tương ứng mới làm được việc đó.

### 9.3. Map không đồng nghĩa projection an toàn khi mapper có effect

```java
.map(order -> {
    order.setProcessed(true);
    return order;
})
```

không phải phép biến đổi thuần. Nó sửa dữ liệu nguồn. Nên ưu tiên tạo value mới bất biến và tách I/O/mutation ở boundary.

## 10. `filter`: giữ những phần tử thỏa predicate

```java
List<Integer> positive = numbers.stream()
    .filter(n -> n > 0)
    .toList();
```

`filter` có thể giảm cardinality từ n xuống 0..n.

### 10.1. Predicate là hàm `T → boolean`

Một predicate miền có tên:

```java
Predicate<Order> paid =
    order -> order.status() == Status.PAID;
```

Có thể tái sử dụng:

```java
orders.stream().filter(paid)
```

### 10.2. Filter là chính sách chọn, không phải cơ chế “giấu lỗi”

```java
lines.stream()
    .filter(line -> line.quantity() > 0)
```

Nếu dữ liệu phải luôn có quantity >0, đoạn này có thể lặng lẽ loại một record sai, khiến báo cáo thiếu doanh thu. Nếu input ngoài đáng tin cần validate, hãy **báo lỗi có kiểu hoặc từ chối tạo Line sai**. Chỉ filter nếu nghiệp vụ thật sự nói “không tính các dòng quantity không dương”.

### 10.3. Kiểm tra filter trước/ sau map

Nếu predicate cần dữ liệu đã chuẩn hóa, map phải đứng trước. Nếu predicate có thể hoạt động trên input thô mà không đổi nghĩa, filter sớm có thể giảm chi phí map; chỉ làm khi đã chứng minh tương đương.

## 11. `flatMap`: từ tập hợp lồng nhau thành một luồng liên tục

Một danh sách đơn, mỗi đơn có List<Line>:

```text
[
  Order1([LineA, LineB]),
  Order2([LineC]),
  Order3([])
]
```

Muốn xử lý mọi dòng:

```java
Stream<Line> lines = orders.stream()
    .flatMap(order -> order.lines().stream());
```

Kết quả logic:

```text
[LineA, LineB, LineC]
```

### 11.1. So với map

```java
Stream<List<Line>> nested = orders.stream()
    .map(Order::lines);
```

Với `map`, mỗi Order trở thành **một List**. Với `flatMap`, List con được mở thành các Line liên tục.

### 11.2. Giữ metadata khi làm phẳng

Nếu cần order ID ở downstream, không làm:

```java
orders.stream()
    .flatMap(order -> order.lines().stream())
    // Mất liên kết order.id() nếu Line
    // không tự chứa ID.
```

Hãy tạo một fact:

```java
orders.stream()
    .flatMap(order ->
        order.lines().stream()
            .map(line -> new Sale(
                order.id(),
                line.sku(),
                line.quantity()
            ))
    );
```

### 11.3. Không flatMap nếu phải giữ nhóm

Nếu output cần các dòng được tổ chức theo từng đơn, map sang `OrderView` hoặc List<List<LineView>>. Việc làm phẳng có thể làm mất ranh giới nghiệp vụ.

## 12. `distinct`: quy tắc trùng lặp cần rõ

```java
List<String> codes = List.of(
    "A", "A", "B"
);

List<String> unique = codes.stream()
    .distinct()
    .toList();

// ["A", "B"]
```

`distinct` dùng equality/hashCode của phần tử để xác định duplicate. Với `record` bất biến, `equals` theo component hỗ trợ so sánh theo giá trị.

### 12.1. Tại sao không thêm distinct cho “dữ liệu sạch” tùy tiện?

Hai dòng mua cùng SKU có thể là hai giao dịch hợp lệ. `distinct` trước khi tính doanh thu có thể làm mất một dòng, giảm tổng sai. Khi nghiệp vụ muốn gộp theo SKU, dùng **grouping/aggregation**, không âm thầm loại dòng trùng.

### 12.2. Duplicates có thể nằm ở tầng nào?

- Hai Order trùng ID: có thể là lỗi dữ liệu.
- Hai Line trùng SKU trong cùng Order: có thể hợp lệ.
- Hai SaleFact giống hệt nhau nhưng từ hai Order khác nhau: vẫn có thể cần tính cả hai.

Một pipeline đọc được phải nêu **trường nào xác định trùng** và **hành động với trùng**.

## 13. `sorted`: sắp xếp khi biết tiêu chí và tie-break

```java
List<String> codes = Stream.of(
    "C", "A", "B"
).sorted().toList();

// ["A", "B", "C"]
```

Với object:

```java
Comparator<SalesSummary> byRevenue =
    Comparator.comparingLong(
        SalesSummary::revenueCents
    ).reversed();
```

### 13.1. Có tie-break khi cần output ổn định

Hai sản phẩm có cùng doanh thu. Nếu báo cáo/export cần thứ tự xác định:

```java
Comparator<SalesSummary> reportOrder =
    Comparator
        .comparingLong(
            SalesSummary::revenueCents
        )
        .reversed()
        .thenComparing(
            SalesSummary::sku
        );
```

Khi doanh thu bằng nhau, xếp theo SKU. Thứ tự xác định giúp snapshot test và so sánh báo cáo không bị dao động do map iteration order.

### 13.2. Kiểu so sánh và null

`Comparator.comparingLong` dùng primitive long, không cần boxing. Nếu khóa sort có thể null, chọn chính sách `nullsFirst/nullsLast` rõ hoặc loại bỏ null bằng invariant ở constructor. Không để comparator tùy tiện ném NPE ở production khi input ngoài tin cậy.

## 14. `limit` và `skip`: chỉ lấy một đoạn, nhưng khi nào?

```java
List<Integer> firstThree = numbers.stream()
    .limit(3)
    .toList();
```

`skip(5)` bỏ qua năm phần tử đầu của encounter order; `limit(10)` lấy tối đa mười phần tử tiếp theo.

### 14.1. `limit` trước và sau `sorted` khác nghĩa

```java
numbers.stream()
    .limit(3)
    .sorted()
    .toList();
```

lấy **ba phần tử đầu**, rồi sort ba phần tử đó.

```java
numbers.stream()
    .sorted()
    .limit(3)
    .toList();
```

sort **toàn bộ nguồn** theo tiêu chí, rồi lấy ba phần tử nhỏ nhất. Không đổi hai cách chỉ vì chúng đều có `limit` và `sorted`.

### 14.2. Paginatation cần ordering contract

Khi dùng `skip`/`limit` để phân trang, source cần thứ tự xác định và ổn định giữa các lần đọc; không chỉ dựa vào iteration order tình cờ của HashMap/HashSet.

## 15. `reduce`: gom một sequence theo phép toán

```java
int sum = List.of(1, 2, 3)
    .stream()
    .reduce(0, Integer::sum);

// 6
```

Phép reduce cần hiểu:

- **Identity:** 0 đối với cộng.
- **Associativity:** với số nguyên toán học, cộng có tính kết hợp; với Java int wraparound, modular addition vẫn kết hợp.
- **Combiner/accumulator:** cách kết hợp phần tử và kết quả tích lũy.

### 15.1. Đừng giả định toán học số thực áp dụng chính xác cho floating-point

Cộng `double` theo IEEE 754 có thể khác khi đổi nhóm do rounding:

```text
(large + small) + (-large)
    có thể khác
large + (small + (-large))
```

Vì vậy khi dùng parallel reduction hoặc thay grouping cho tính toán tài chính, cần kiểm chính sách precision/rounding; có thể dùng `BigDecimal` hoặc số nguyên cent phù hợp.

### 15.2. Không lấy reduce làm chỗ mutate shared accumulator

Một operation như:

```java
.reduce(new ArrayList<>(),
    (list, item) -> {
        list.add(item);
        return list;
    }
)
```

dễ phá quy tắc identity/associativity và không phù hợp parallel reduction. Muốn tạo collection, dùng `collect` với supplier/accumulator/combiner được thiết kế theo hợp đồng.

## 16. `collect` và nhóm dữ liệu theo khóa

Ví dụ nhóm tên theo chữ cái đầu:

```java
Map<Character, List<String>> byInitial =
    names.stream()
        .collect(Collectors.groupingBy(
            s -> s.charAt(0)
        ));
```

`groupingBy` biến Stream các phần tử thành Map từ khóa nhóm sang danh sách.

### 16.1. Một số downstream collectors

```java
Map<String, Long> countBySku =
    lines.stream()
        .collect(Collectors.groupingBy(
            Line::sku,
            Collectors.counting()
        ));
```

Đếm mỗi SKU, không giữ riêng từng Line trong output.

```java
Map<String, Long> totalBySku =
    lines.stream()
        .collect(Collectors.groupingBy(
            Line::sku,
            Collectors.summingLong(
                line -> line.unitPriceCents()
            )
        ));
```

**Cẩn thận:** tổng ví dụ này cộng **đơn giá mỗi dòng**, không phải doanh thu khi quantity khác 1. Đồng thời `summingLong` không tự áp chính sách phát hiện overflow của domain. Ví dụ muốn doanh thu cần **nhân trước**, và cần xử lý phép cộng theo đặc tả.

### 16.2. Chọn structure của kết quả

`groupingBy` mặc định không hứa implementation/iteration order cụ thể của Map kết quả. Nếu báo cáo cần thứ tự xác định, hãy **sort rõ ràng** sau aggregation hoặc dùng map supplier phù hợp.

## 17. `toMap` và chính sách khóa trùng

Với:

```java
record Item(String sku, long cents) {}
```

Một pipeline:

```java
Map<String, Long> prices = items.stream()
    .collect(Collectors.toMap(
        Item::sku,
        Item::cents
    ));
```

sẽ ném `IllegalStateException` nếu có **duplicate key** với overload hai tham số.

### 17.1. Chọn merge policy

Nếu dữ liệu hợp lệ có nhiều dòng cho một SKU, chọn cách cộng:

```java
Map<String, Long> totals = items.stream()
    .collect(Collectors.toMap(
        Item::sku,
        Item::cents,
        Math::addExact
    ));
```

`Math.addExact` phát hiện overflow và ném exception. Nếu kiểu lỗi nghiệp vụ cần phân biệt overflow, một phương thức result-returning hoặc wrapper exception ở boundary có thể thích hợp hơn.

### 17.2. Chọn Map supplier

```java
Map<String, Long> totals = items.stream()
    .collect(Collectors.toMap(
        Item::sku,
        Item::cents,
        Math::addExact,
        LinkedHashMap::new
    ));
```

`LinkedHashMap` có insertion order; với ordered sequential stream, nó giúp ghi nhận thứ tự khóa gặp lần đầu. Nhưng nếu báo cáo cần thứ tự doanh thu giảm dần, vẫn phải sort sau khi tổng hợp; insertion order không phải ranking.

## 18. Collector là một tầng biến đổi, không phải một mapper nữa

`map` biến từng `Line` thành `SaleFact`; `collect` quyết định **cách gộp nhiều SaleFact**.

```text
Line0 ──map──► Fact0 ─┐
Line1 ──map──► Fact1 ─┼──► collect ──► Map<Sku,Total>
Line2 ──map──► Fact2 ─┘
```

### 18.1. Vì sao không gộp cả hai vào một lambda lớn?

Nếu tính line amount rồi vừa cập nhật Map mutable toàn cục ngay trong `map`, bạn đã trộn per-element transformation với aggregation side effect. Sẽ khó kiểm thử, khó parallelize và khó xử lý overflow/rollback.

### 18.2. Một ranh giới đặt tên hợp lý

```java
Stream<SaleFact> facts =
    paidOrdersToFacts(orders);

Map<String, SkuTotal> totals =
    aggregateBySku(facts);
```

Lợi ích: có thể test dữ liệu facts và thuật toán aggregation riêng; tên hàm thể hiện cấu trúc sau mỗi ranh giới.

## 19. Pipeline dài: chia ở ranh giới ngữ nghĩa, không chia tùy dòng

Code:

```java
return orders.stream()
    .filter(...)
    .flatMap(...)
    .map(...)
    .filter(...)
    .collect(...)
    .entrySet().stream()
    .map(...)
    .sorted(...)
    .toList();
```

có thể đúng nhưng khó theo dõi nếu lambda và generic dài. Tách thành:

```java
List<SalesFact> facts =
    extractPaidSales(orders);

Map<String, SkuTotal> totals =
    aggregateBySku(facts);

List<SalesSummary> report =
    toSortedReport(totals);
```

Đây là một **pipeline cấp phương thức** với ba bước có tên. Có thể materialize List trung gian để dễ debug nếu quy mô phù hợp, hoặc giữ Stream khi cần tránh allocation, nhưng phải cân nhắc single-use và lifecycle.

### 19.1. Quy tắc tách hữu dụng

Tách khi:

- Dạng dữ liệu thay đổi: `Order → Fact → Map → Summary`.
- Bước có invariant/error policy riêng.
- Cần unit test riêng.
- Có quyết định nghiệp vụ quan trọng.
- Một lambda dài khiến người đọc mất ý định.

Không tách chỉ vì đếm số dòng.

## 20. Pure mapper và predicate giúp pipeline dễ suy luận

Một hàm thuần trả cùng kết quả cho cùng input và không tạo side effect có thể quan sát được ngoài giá trị theo mô hình.

```java
static boolean isPaid(Order order) {
    return order.status() == Status.PAID;
}
```

```java
static long lineAmount(Line line) {
    return Math.multiplyExact(
        line.unitPriceCents(),
        (long) line.quantity()
    );
}
```

Các hàm này có thể kiểm thử bằng input cụ thể. `lineAmount` vẫn có thể ném `ArithmeticException` khi overflow; nếu muốn toàn phần trên miền có thể tràn, dùng Result.

### 20.1. Tránh mapper phụ thuộc trạng thái sống

```java
AtomicInteger sequence = new AtomicInteger();

List<String> labels = lines.stream()
    .map(line -> sequence.incrementAndGet()
        + ":" + line.sku()
    )
    .toList();
```

Đây là stateful mapper. Nếu chuyển sang parallel, số thứ tự có thể không khớp encounter order. Nếu cần chỉ số, hãy **đưa index thành dữ liệu** bằng `IntStream.range` hoặc một kiểu `Indexed<T>`.

### 20.2. Không nhầm “final reference” với bất biến

Lambda capture một List mutable dưới tham chiếu effectively-final vẫn có thể thấy các thay đổi trong List. Muốn stable input, snapshot bằng `List.copyOf` khi element cũng ổn định.

## 21. Dữ liệu bất biến: pipeline từ snapshot sang snapshot

Trong Java 17:

```java
record Line(String sku, long cents) {}

record Order(
    String id,
    List<Line> lines
) {
    Order {
        Objects.requireNonNull(id, "id");
        lines = List.copyOf(lines);
    }
}
```

`List.copyOf` chặn sửa **cấu trúc danh sách** thông qua reference ngoài và List accessor. `Line` trong ví dụ chỉ có String/long nên không lộ component mutable nếu đầu vào hợp lệ.

### 21.1. Constructor validation còn cần

Nếu nghiệp vụ cấm SKU blank, cents âm, ID null, hãy kiểm trực tiếp ở constructor tương ứng. Record không tự loại những trạng thái đó.

### 21.2. Không giả định deep immutability

Một record chứa `List<MutableItem>` vẫn có thể đổi nội dung phần tử. Snapshot cấu trúc không phải deep copy; dữ liệu đầu vào thay đổi sẽ phá reasoning “cùng input ⇒ cùng output”.

### 21.3. `Stream.toList()` trả List unmodifiable

Java 17 `Stream.toList()` trả List không cho sửa cấu trúc. `Collectors.toList()` không cam kết mutable ArrayList. Nếu consumer cần List mutable, dùng `Collectors.toCollection(ArrayList::new)` và ghi rõ contract.

## 22. Validation trước transformation hay vừa làm vừa validate?

Ví dụ một đơn hàng có dòng quantity âm. Có ba lựa chọn chính:

1. **Constructor invariant:** không tạo `Line(quantity <= 0)` qua đường xây thông thường.
2. **Parse/validate boundary:** trả `Result<Line,InputIssue>` từ raw DTO.
3. **Validation stage:** kiểm trong pipeline và trả error outcome trước aggregation.

Không nên:

```java
lines.stream()
    .filter(line -> line.quantity() > 0)
    .map(this::calculate)
```

nếu thực tế **quantity âm là lỗi import phải báo**, vì filter chỉ làm mất dữ liệu sai.

### 22.1. Nếu số lượng 0 là nghiệp vụ thật

Trong một số hệ thống, dòng quantity 0 là lệnh hủy hoặc một placeholder. Điều đó phải được mô hình riêng hoặc xác định rõ “không tính” là hành vi hợp lệ. Không có một invariant phổ quát cho mọi domain.

### 22.2. Phân biệt lỗi dữ liệu và lỗi tính toán

`MissingSku` và `InvalidQuantity` xuất hiện từ input; `AmountOverflow` xuất hiện từ phép nhân/cộng dù input riêng lẻ hợp lệ. Hai lớp lỗi nên được phân biệt trong Result để caller phục hồi đúng.

## 23. Một dòng sai có làm hỏng toàn báo cáo không?

Cho ba dòng:

```text
valid
invalid
valid
```

Một pipeline `map(parse)` có thể tạo:

```text
[
  Ok(fact1),
  Err(InvalidLine),
  Ok(fact3)
]
```

Giữ **một outcome cho mỗi input**.

Một bước xử lý riêng quyết định:

- **Fail-fast:** trả lỗi đầu tiên, không tạo báo cáo.
- **Accumulate:** trả danh sách tất cả lỗi có row/index.
- **Skip with explicit policy:** bỏ dòng sai, đồng thời báo số dòng bị bỏ và lý do.
- **Partial success:** trả cả dữ liệu hợp lệ và lỗi, có nhãn outcome rõ.

### 23.1. Optional không thay thế Result khi cần mã lỗi

`List<Optional<SaleFact>>` giữ có/không theo vị trí, nhưng không phân biệt số lượng âm, SKU trống hoặc overflow. Nếu nghiệp vụ cần nguyên nhân, dùng `List<Result<SaleFact,LineIssue>>`.

### 23.2. Phải giữ vị trí dòng import nếu báo lỗi theo dòng

Khi flatMap/lọc, có thể mất index của dữ liệu thô. Nếu UI phải chỉ ra “dòng 17 sai”, gắn `rowNumber` trước khi lọc hoặc làm phẳng. Đừng dựa vào counter mutable trong parallel stream.

## 24. `Optional.map` và `flatMap` trong pipeline

Một dòng đơn có thể có mã giảm giá tùy chọn:

```java
Optional<String> rawPromo =
    Optional.of("  SALE10 ");

Optional<String> promo =
    rawPromo.map(String::strip)
        .map(s -> s.toUpperCase(Locale.ROOT));
```

Khi Optional empty, mapper không chạy.

### 24.1. Đừng làm mất ý nghĩa lỗi

`Optional.map` biến mapper result null thành empty theo semantics Java. Nếu cần phân biệt “input không có” và “mapper hỏng”, không dùng null để đi qua map rồi coi là missing hợp lệ.

### 24.2. Khi mapper trả Optional, dùng flatMap

```java
Function<String, Optional<String>> validatePromo =
    code -> code.startsWith("SALE")
        ? Optional.of(code)
        : Optional.empty();

Optional<String> validPromo =
    promo.flatMap(validatePromo);
```

Dạng kết quả vẫn là `Optional<String>`, không phải Optional lồng Optional. Nếu mã khuyến mãi sai cần thông báo lỗi cụ thể, hãy dùng Result có error type.

## 25. Result/Validation là thiết kế pipeline có lỗi, không phải cú pháp thần kỳ

Một phép chuyển đổi có lỗi:

```text
parseQuantity :
    String → Result<Quantity,ParseError>
```

Một phép tính có lỗi:

```text
calculate :
    Quantity → Result<Money,ArithmeticError>
```

Không thể nối hai hàm bằng plain `Function.andThen` mà bỏ qua Result. Cần một phép hợp thành có ngữ cảnh dùng `flatMap` và một **error type thống nhất hoặc mapping rõ**:

```java
return parseQuantity(raw)
    .flatMap(q -> calculate(q));
```

Trên `Err`, callback sau không chạy theo chính sách fail-fast.

### 25.1. Applicative tích lũy lỗi

Nếu tên và email là hai phép validation độc lập, có thể cần thu thập **cả hai lỗi**. `flatMap` fail-fast không tự cung cấp tích lũy; một kiểu Validation có gộp lỗi phù hợp hơn.

### 25.2. Không tự biến mọi exception thành null/empty

`Integer.parseInt` ném `NumberFormatException` cho input sai; chuyển thành typed error ở boundary nếu input là dữ liệu người dùng. Đừng catch `Exception` rộng rồi trả `Optional.empty()`: có thể che cả bug ngoài ý muốn.

## 26. Khi nào nên materialize kết quả trung gian?

```java
List<SalesFact> facts =
    orders.stream()
        .filter(Order::isPaid)
        .flatMap(this::toFacts)
        .toList();
```

Materialize List giúp:

- Debug/inspect chính xác các Fact.
- Dùng lại kết quả mà không chạy lại source.
- Test stage extraction và stage aggregation độc lập.
- Tách rõ lỗi per-fact nếu cần.

Nhưng đổi lại:

- Cấp phát và giữ bộ nhớ trung gian.
- Tính toàn bộ facts ngay cả khi bước sau có thể dừng sớm.
- Có thể giữ reference tới dữ liệu lớn lâu hơn cần thiết.

### 26.1. Không materialize chỉ để “có tên biến”

Có thể viết:

```java
Stream<SalesFact> facts =
    orders.stream()
        .filter(Order::isPaid)
        .flatMap(this::toFacts);
```

rồi truyền trực tiếp vào collector một lần. Nhưng Stream single-use, và hàm nhận Stream có thể khó quản lý vòng đời, đặc biệt với tài nguyên I/O. Chọn cách rõ ràng phù hợp quy mô và trách nhiệm.

## 27. Đọc pipeline theo dữ liệu, không theo số dấu chấm

Một pipeline:

```java
orders.stream()
    .filter(Order::isPaid)
    .flatMap(OrderProcessing::toFacts)
    .collect(salesCollector());
```

có ba lời gọi quan trọng. Nhưng nếu `toFacts` giấu một mạng lưới phụ thuộc DB và mutation, code vẫn khó hiểu dù chỉ có ba dòng.

### 27.1. Tên hàm không thay thế hợp đồng

Document/helper nên cho biết:

- Input có được phép null không?
- Có thể tạo 0, 1, hay nhiều phần tử?
- Có giữ order ID không?
- Có ném lỗi không?
- Có đọc trạng thái ngoài không?
- Có giữ thứ tự không?

### 27.2. Chọn abstraction có mức chi tiết nhất quán

Tránh trộn một helper quá cấp cao `processEverything` với lambda kỹ thuật phức tạp không tên. Mỗi stage nên đại diện một phép biến đổi có thể tóm tắt bằng một câu.

## 28. Ranh giới tài nguyên và đóng Stream

Stream từ collection trong memory thường không giữ tài nguyên ngoài cần close. Nhưng Stream từ `Files.lines(path)` liên quan tới file handle:

```java
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {

    List<String> normalized = lines
        .map(String::strip)
        .filter(s -> !s.isEmpty())
        .toList();
}
```

### 28.1. Tại sao try-with-resources?

`Files.lines` trả Stream có liên kết tài nguyên I/O. `toList` tiêu thụ Stream nhưng **không tự thay thế nghĩa vụ close trong mọi trường hợp**; dùng try-with-resources để đóng đúng khi xong.

### 28.2. Khi mapper ném exception

Try-with-resources vẫn đóng Stream/file resource trong quá trình unwinding. Nhưng nếu pipeline đã ghi output ngoài trước khi thất bại, việc đóng file không rollback những side effects đó. Tách I/O side effects khỏi mapper nếu có thể.

## 29. Các nguồn khác nhau có thứ tự khác nhau

`List` có thứ tự phần tử theo index. `HashSet` không cam kết encounter order giống List; `HashMap.entrySet` cũng không cam kết thứ tự ổn định cho báo cáo.

### 29.1. Output cần ổn định thì sort rõ

```java
List<String> sorted = set.stream()
    .map(String::toUpperCase)
    .sorted()
    .toList();
```

Với comparator có tie-break, output không phụ thuộc iteration order ngẫu nhiên/implementation của nguồn trong những trường hợp cần order xác định.

### 29.2. Không nhầm ordered output với callback order

`parallelStream().map(...).toList()` trên nguồn List có encounter order vẫn trả List theo thứ tự đó theo hợp đồng. Nhưng callback có thể chạy trên thread khác và thứ tự gọi không giống thứ tự kết quả. Vì vậy không đặt việc đánh số thứ tự/audit trong mutable shared state của mapper.

## 30. Song song hóa pipeline: lợi ích chỉ khi các phép thực sự độc lập

Một số pipeline có thể dùng:

```java
List<Integer> squared =
    source.parallelStream()
        .map(n -> n * n)
        .toList();
```

Nhưng:

- Mapper phải stateless và non-interfering.
- Dữ liệu đầu vào phải ổn định khi chạy.
- Không cập nhật shared `ArrayList` trong `map`.
- Phải xem thread safety của dependency được capture.
- Workload phải đủ lớn và mapper tương đối tốn CPU.
- Các operation stateful như `sorted`/`distinct` có thể tăng chi phí barrier/buffer.
- Nếu cần thứ tự, song song hóa có overhead giữ order.

### 30.1. Không song song hóa các stage phụ thuộc nhau trong cùng một phần tử

`parse → validate → calculate` có data dependency. Có thể song song hóa **nhiều input độc lập**, nhưng không chạy cả ba stage trên cùng input như thể chúng không có quan hệ kiểu dữ liệu.

### 30.2. Kết hợp Collector cần associative merge

Một collector dùng parallel phải có cách combine các kết quả từng phần đúng semantics. Nếu merge có side effect không an toàn hoặc phụ thuộc thứ tự mà collector không giữ, output có thể sai. Dùng collector chuẩn khi phù hợp và kiểm contract ở các phép toán nghiệp vụ.

## 31. Vòng lặp hay Stream? Một quyết định kỹ thuật, không phải tín điều

Cùng một yêu cầu có thể được viết bằng vòng lặp có tên biến rõ:

```java
List<LineView> views = new ArrayList<>();

for (Line line : lines) {
    if (line.isReportable()) {
        views.add(toView(line));
    }
}
```

hoặc Stream:

```java
List<LineView> views = lines.stream()
    .filter(Line::isReportable)
    .map(this::toView)
    .toList();
```

Cả hai đều có thể đúng.

### 31.1. Chọn Stream khi

- Các bước là phép biến đổi dữ liệu thuần tương đối độc lập.
- Ý định `filter/map/group/sort` rõ ràng.
- Không cần mutable state chia sẻ.
- Đầu vào có cấu trúc collection, tập kết quả rõ.
- Stream được tiêu thụ một lần với lifecycle dễ quản lý.

### 31.2. Chọn vòng lặp khi

- Luồng điều khiển có nhiều nhánh ngữ nghĩa/phục hồi lỗi phức tạp.
- Có update có thứ tự mà Stream làm khó đọc.
- Cần debug từng bước trong thuật toán stateful.
- Performance đã đo cho thấy cải thiện đáng kể.
- Một vòng lặp ngắn thể hiện nghiệp vụ rõ hơn chuỗi collector lồng nhau.

Đích đến là **khả năng đọc, tính đúng, khả năng kiểm thử**, không phải số lambda.

## 32. Kế hoạch cho ví dụ hoàn chỉnh: báo cáo theo SKU

Trong phần code chính, ta sẽ dùng:

```text
Order(id, status, lines)
Line(sku, quantity, unitPriceCents)
SaleFact(orderId, sku, quantity, amountCents)
SkuTotal(quantity, revenueCents)
SalesSummary(sku, quantity, revenueCents)
```

Quy tắc:

1. Input là một `List<Order>` bất biến về cấu trúc sau khi tạo snapshot.
2. Chỉ `Status.PAID` được đưa vào báo cáo.
3. Mỗi Line có SKU hợp lệ, quantity dương, giá không âm.
4. Mỗi Line trong Order đã thanh toán tạo đúng một SaleFact.
5. Doanh thu một dòng là `unitPriceCents × quantity`, dùng `Math.multiplyExact`.
6. Các Fact cùng SKU được gộp bằng `Math.addExact` ở quantity và revenue để phát hiện overflow.
7. Báo cáo được sort theo revenue giảm dần, rồi SKU tăng dần làm tie-break.
8. Không đọc DB, không mutate Order/Line, không ghi log trong mapper.
9. Nếu lỗi input hoặc số học, ví dụ này **fail-fast bằng exception**; phần sau thảo luận kiểu Result để đưa lỗi thành dữ liệu.
10. Không dùng `distinct` trên Line, vì nhiều dòng trùng SKU vẫn có thể là doanh thu hợp lệ.

### 32.1. Dữ liệu mẫu tính tay

```text
Order O-1: PAID
    A-1, q=2, unit=1_000  → 2_000
    B-2, q=1, unit=3_000  → 3_000

Order O-2: DRAFT
    A-1, q=100, unit=1_000 → bị bỏ

Order O-3: PAID
    A-1, q=1, unit=1_000  → 1_000
    C-3, q=3, unit=500    → 1_500
```

Tổng:

```text
A-1: quantity=3, revenue=3_000
B-2: quantity=1, revenue=3_000
C-3: quantity=3, revenue=1_500
```

Với tie-break SKU tăng dần, thứ tự output là **A-1, B-2, C-3**.

## 33. Thiết kế các kiểu dữ liệu trước khi đặt các bước vào Stream

Ví dụ hoàn chỉnh sẽ dùng các record bất biến:

```text
Order
   id: String
   status: Status
   lines: List<Line>

Line
   sku: String
   quantity: int
   unitPriceCents: long

SaleFact
   orderId: String
   sku: String
   quantity: long
   revenueCents: long

SkuTotal
   quantity: long
   revenueCents: long

SalesSummary
   sku: String
   quantity: long
   revenueCents: long
```

### 33.1. Vì sao `SaleFact` khác `Line`?

`Line` thuộc cấu trúc đơn hàng và giữ **đơn giá**. `SaleFact` thuộc luồng phân tích doanh thu, giữ **doanh thu đã nhân với số lượng** và order ID nguồn.

Hai loại dữ liệu có trách nhiệm khác:

- OrderLine phản ánh giao dịch.
- SaleFact phản ánh một sự kiện góp vào số liệu.
- SkuTotal phản ánh kết quả gộp nhiều facts.
- SalesSummary phản ánh dữ liệu đã sẵn sàng để báo cáo.

Nhờ các kiểu khác nhau, những thay đổi lớn về hình dạng dữ liệu có ranh giới rõ.

### 33.2. Vì sao `SkuTotal` cần phép `plus`?

Khi collector gặp cùng SKU nhiều lần, nó phải gộp hai aggregate. Hàm:

```text
plus :
    SkuTotal × SkuTotal → SkuTotal
```

cần trả aggregate mới, không sửa object cũ. Ta dùng `Math.addExact` để không che overflow.

### 33.3. Đừng nhầm cents với đơn vị tiền tệ

Các giá trị ở đây là cent của **một currency được giả định thống nhất**. Một hệ thống đa tiền tệ cần type Money có currency code và chính sách conversion/rounding. Nếu cộng giá USD với VND chỉ vì đều là long, type system đơn giản này chưa ngăn được lỗi.

## 34. Chương trình Java 17 hoàn chỉnh — pipeline đọc theo nghiệp vụ

Lưu toàn bộ code bên dưới vào `ReadableSalesPipelineDemo.java` trong **một dự án Java 17 thực hành riêng**. Ví dụ tự chứa, không dùng framework hay preview features. Trong bài học này, worker chỉ cập nhật Markdown được giao, **không tạo file code ngoài phạm vi**.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class ReadableSalesPipelineDemo {
    private ReadableSalesPipelineDemo() {}

    public enum Status {
        DRAFT, PAID, CANCELLED
    }

    public record Line(
        String sku,
        int quantity,
        long unitPriceCents
    ) {
        public Line {
            Objects.requireNonNull(sku, "sku");

            if (!sku.matches("[A-Z0-9-]{1,20}")) {
                throw new IllegalArgumentException(
                    "invalid SKU"
                );
            }

            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }

            if (unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                    "negative price"
                );
            }
        }
    }

    public record Order(
        String id,
        Status status,
        List<Line> lines
    ) {
        public Order {
            Objects.requireNonNull(id, "order id");
            Objects.requireNonNull(status, "status");

            if (id.isBlank()) {
                throw new IllegalArgumentException(
                    "blank order id"
                );
            }

            // Tách cấu trúc khỏi List nguồn
            // và từ chối phần tử null.
            lines = List.copyOf(lines);
        }

        public boolean isPaid() {
            return status == Status.PAID;
        }
    }

    public record SaleFact(
        String orderId,
        String sku,
        long quantity,
        long revenueCents
    ) {
        public SaleFact {
            Objects.requireNonNull(
                orderId, "order id"
            );

            Objects.requireNonNull(
                sku, "sku"
            );

            if (orderId.isBlank() || sku.isBlank()) {
                throw new IllegalArgumentException(
                    "blank identifier"
                );
            }

            if (quantity <= 0L || revenueCents < 0L) {
                throw new IllegalArgumentException(
                    "invalid fact"
                );
            }
        }
    }

    public record SkuTotal(
        long quantity,
        long revenueCents
    ) {
        public SkuTotal {
            if (quantity < 0L || revenueCents < 0L) {
                throw new IllegalArgumentException(
                    "negative aggregate"
                );
            }
        }

        public SkuTotal plus(SkuTotal other) {
            Objects.requireNonNull(other, "other");

            return new SkuTotal(
                Math.addExact(
                    quantity,
                    other.quantity
                ),
                Math.addExact(
                    revenueCents,
                    other.revenueCents
                )
            );
        }
    }

    public record SalesSummary(
        String sku,
        long quantity,
        long revenueCents
    ) {
        public SalesSummary {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank()
                || quantity < 0L
                || revenueCents < 0L) {
                throw new IllegalArgumentException(
                    "invalid summary"
                );
            }
        }
    }

    // 1. Một Order PAID -> nhiều SaleFact.
    public static Stream<SaleFact> factsFrom(
        Order order
    ) {
        Objects.requireNonNull(order, "order");

        return order.lines().stream()
            .map(line -> new SaleFact(
                order.id(),
                line.sku(),
                (long) line.quantity(),
                Math.multiplyExact(
                    line.unitPriceCents(),
                    (long) line.quantity()
                )
            ));
    }

    // 2. Chỉ Order PAID mới đóng góp vào báo cáo.
    public static Stream<SaleFact> paidSalesFacts(
        List<Order> orders
    ) {
        Objects.requireNonNull(orders, "orders");

        return orders.stream()
            .filter(Order::isPaid)
            .flatMap(
                ReadableSalesPipelineDemo::factsFrom
            );
    }

    // 3. Gộp SaleFact theo SKU.
    public static Map<String, SkuTotal> totalsBySku(
        Stream<SaleFact> facts
    ) {
        Objects.requireNonNull(facts, "facts");

        return facts.collect(
            Collectors.toMap(
                SaleFact::sku,
                fact -> new SkuTotal(
                    fact.quantity(),
                    fact.revenueCents()
                ),
                SkuTotal::plus,
                LinkedHashMap::new
            )
        );
    }

    // 4. Map aggregate sang summary và sort.
    public static List<SalesSummary> sortedReport(
        Map<String, SkuTotal> totals
    ) {
        Objects.requireNonNull(totals, "totals");

        Comparator<SalesSummary> order =
            Comparator
                .comparingLong(
                    SalesSummary::revenueCents
                )
                .reversed()
                .thenComparing(
                    SalesSummary::sku
                );

        return totals.entrySet().stream()
            .map(entry -> new SalesSummary(
                entry.getKey(),
                entry.getValue().quantity(),
                entry.getValue().revenueCents()
            ))
            .sorted(order)
            .toList();
    }

    // 5. Hàm cấp cao nhất kể chuyện nghiệp vụ.
    public static List<SalesSummary> report(
        List<Order> orders
    ) {
        Objects.requireNonNull(orders, "orders");

        List<Order> snapshot =
            List.copyOf(orders);

        Map<String, SkuTotal> totals =
            totalsBySku(
                paidSalesFacts(snapshot)
            );

        return sortedReport(totals);
    }

    public static List<Order> sampleOrders() {
        return List.of(
            new Order(
                "O-1", Status.PAID,
                List.of(
                    new Line("A-1", 2, 1_000L),
                    new Line("B-2", 1, 3_000L)
                )
            ),
            new Order(
                "O-2", Status.DRAFT,
                List.of(
                    new Line("A-1", 100, 1_000L)
                )
            ),
            new Order(
                "O-3", Status.PAID,
                List.of(
                    new Line("A-1", 1, 1_000L),
                    new Line("C-3", 3, 500L)
                )
            )
        );
    }

    public static void main(String[] args) {
        List<SalesSummary> actual =
            report(sampleOrders());

        List<SalesSummary> expected =
            List.of(
                new SalesSummary(
                    "A-1", 3L, 3_000L
                ),
                new SalesSummary(
                    "B-2", 1L, 3_000L
                ),
                new SalesSummary(
                    "C-3", 3L, 1_500L
                )
            );

        if (!expected.equals(actual)) {
            throw new AssertionError(
                "unexpected report: " + actual
            );
        }

        for (SalesSummary summary : actual) {
            System.out.println(
                summary.sku()
                + ": qty=" + summary.quantity()
                + ", revenueCents="
                + summary.revenueCents()
            );
        }
    }
}
```

Output:

```text
A-1: qty=3, revenueCents=3000
B-2: qty=1, revenueCents=3000
C-3: qty=3, revenueCents=1500
```

### 34.1. Những bảo đảm đến từ model

- `Line` chỉ nhận SKU theo pattern minh họa, quantity dương và unit price không âm.
- `Order` chứa trạng thái không null và List snapshot không có phần tử null.
- `SaleFact` có order ID, SKU, quantity dương và revenue không âm.
- `SkuTotal.plus` tạo record mới, dùng phép cộng phát hiện overflow.
- `SalesSummary` là một giá trị output độc lập với Map trung gian.
- `report` trả `List` unmodifiable theo contract `Stream.toList()`.

### 34.2. Những bảo đảm KHÔNG đến từ model

- Không kiểm tra order ID trùng giữa các đơn khác nhau.
- Không có currency code hay tax/discount/rounding policy.
- Không đọc tồn kho live hoặc kiểm payment gateway.
- Không đảm bảo tính atomicity của giao dịch ngoài.
- Không biến error arithmetic thành Result; ví dụ này dùng exception fail-fast.
- Không cho rằng bất kỳ snapshot nào luôn phản ánh DB mới nhất.
- Không bảo đảm worker/máy tính có thể xử lý vô hạn phần tử mà không hết bộ nhớ.

Những điểm đó là **phạm vi được công bố**, không phải lỗi âm thầm cần “sửa” bằng vài lambda.

## 35. Diễn giải từng bước của chương trình hoàn chỉnh

### 35.1. Lọc đơn đã thanh toán

```java
orders.stream()
    .filter(Order::isPaid)
```

Từ ba đơn mẫu còn `O-1` và `O-3`. `O-2` không được tính, mặc dù nó có một dòng `A-1` với quantity 100.

Nếu đổi `isPaid` thành kiểm khác, doanh thu sẽ đổi. Vì vậy predicate là một **quyết định nghiệp vụ** được đặt tên.

### 35.2. Làm phẳng các dòng đơn hàng

```java
.flatMap(
    ReadableSalesPipelineDemo::factsFrom
)
```

`factsFrom` nhận một `Order` rồi sinh Stream<SaleFact>. `flatMap` nối các dòng của những đơn đã thanh toán. Order ID được ghi vào mỗi Fact trước khi mất ranh giới container của Order.

### 35.3. Tính doanh thu trong mapper

```java
Math.multiplyExact(
    line.unitPriceCents(),
    (long) line.quantity()
)
```

Mỗi dòng dùng đơn giá và số lượng thuộc **cùng Line**. `Math.multiplyExact` báo tràn thay vì wraparound.

### 35.4. Gom theo SKU

```java
Collectors.toMap(
    SaleFact::sku,
    fact -> new SkuTotal(
        fact.quantity(),
        fact.revenueCents()
    ),
    SkuTotal::plus,
    LinkedHashMap::new
)
```

Mỗi Fact trở thành một aggregate nhỏ. Khi SKU đã xuất hiện, collector gọi `plus` để cộng quantity và revenue.

### 35.5. Sắp xếp báo cáo

```java
.sorted(
    Comparator
        .comparingLong(
            SalesSummary::revenueCents
        )
        .reversed()
        .thenComparing(
            SalesSummary::sku
        )
)
```

Với hai SKU cùng doanh thu 3000, `A-1` đứng trước `B-2` do tie-break SKU, chứ không do tình cờ HashMap/LinkedHashMap có thứ tự nào.

## 36. Luồng xử lý có hai loại kiểu: dữ liệu và container

Hãy theo dõi:

| Ranh giới | Kiểu dữ liệu |
| --- | --- |
| Dữ liệu vào | `List<Order>` |
| Sau `orders.stream()` | `Stream<Order>` |
| Sau `filter` | `Stream<Order>` |
| Sau `flatMap` | `Stream<SaleFact>` |
| Sau `collect(toMap)` | `Map<String,SkuTotal>` |
| Sau `entrySet().stream()` | `Stream<Map.Entry<String,SkuTotal>>` |
| Sau `map` | `Stream<SalesSummary>` |
| Sau `sorted(...).toList()` | `List<SalesSummary>` |

### 36.1. Các điểm thay dạng dữ liệu

- Filter giữ kiểu `Order`.
- FlatMap đổi từ `Order` sang nhiều `SaleFact`.
- Collect chuyển Stream thành Map, tức **một pha aggregation**.
- Map từ Entry sang SalesSummary là **projection cho báo cáo**.
- Sorted giữ kiểu nhưng đặt thứ tự hiển thị.

### 36.2. Vì sao bảng kiểu hỗ trợ code review?

Nếu một refactor đưa `sorted` lên trước `collect` nhưng vẫn dùng comparator `SalesSummary`, code không khớp kiểu. Nếu có thể biên dịch bằng cách tạo comparator mới, nó vẫn **thay ý nghĩa và chi phí** vì sort raw facts khác sort aggregate.

## 37. Tách hợp đồng cho từng helper thay vì test mọi thứ qua một method

Các helper có mục đích độc lập:

| Helper | Input | Output | Quy tắc |
| --- | --- | --- | --- |
| `factsFrom` | Order | Stream<SaleFact> | Một fact cho mỗi Line |
| `paidSalesFacts` | List<Order> | Stream<SaleFact> | Chỉ PAID, giữ metadata |
| `totalsBySku` | Stream<SaleFact> | Map<String,SkuTotal> | Cộng theo SKU, exact arithmetic |
| `sortedReport` | Map<String,SkuTotal> | List<SalesSummary> | Revenue giảm, SKU tăng |
| `report` | List<Order> | List<SalesSummary> | Orchestrate các bước, snapshot |

### 37.1. Test logic fact riêng

Nếu lỗi xuất hiện ở amount tính sai, test `factsFrom` trực tiếp giúp thu hẹp phạm vi. Không cần dựng toàn bộ báo cáo để kiểm một phép nhân.

### 37.2. Test aggregation riêng

Nếu số lượng một SKU bị đếm thiếu, truyền một Stream<SaleFact> dựng tay vào `totalsBySku`. Điều này bỏ qua filter/flatMap để chỉ kiểm phép gộp.

### 37.3. Test sort riêng

Cho Map<Sku,SkuTotal> dựng tay, kiểm tie-break; không cần dựng Order.

### 37.4. Sau cùng test tích hợp

`report(sampleOrders())` là contract test cho toàn luồng. Nó bổ sung test từng stage, không thay chúng.

## 38. Phát hiện overflow ở hai vị trí khác nhau

Trong ví dụ:

**Vị trí 1:** nhân đơn giá với quantity:

```java
Math.multiplyExact(
    line.unitPriceCents(),
    (long) line.quantity()
);
```

**Vị trí 2:** cộng revenue của nhiều dòng cùng SKU:

```java
Math.addExact(
    revenueCents,
    other.revenueCents
);
```

Một phép nhân không overflow **không bảo đảm phép cộng aggregate không overflow**.

### 38.1. Ví dụ lỗi ở phép nhân

```text
Line("BIG", 2, Long.MAX_VALUE)

amount = Long.MAX_VALUE × 2
       → overflow
```

`Math.multiplyExact` ném `ArithmeticException` khi terminal pipeline cố materialize/aggregate fact tương ứng.

### 38.2. Ví dụ lỗi ở phép cộng

Hai dòng `"BIG"` khác nhau:

```text
Line("BIG", 1, Long.MAX_VALUE)
Line("BIG", 1, 1)
```

Mỗi phép nhân đơn lẻ hợp lệ, nhưng tổng doanh thu của cùng SKU vượt Long.MAX_VALUE. `SkuTotal.plus` dùng `addExact` để phát hiện.

### 38.3. Java primitive overflow và tài chính

Không dùng `double` cho tiền chỉ vì không muốn exception. Dữ liệu tiền thực còn có currency và rounding; có thể dùng `BigDecimal` hoặc integer minor units theo contract. Ví dụ cố ý dùng long cents để tập trung vào pipeline.

## 39. Lỗi arithmetic trong pipeline: fail-fast khác typed failure

Trong code chính, overflow ném `ArithmeticException`. Đây là một lựa chọn đơn giản cho ví dụ **đã xác thực đầu vào** và phép tính mong muốn nằm trong long; nhưng nếu overflow là lỗi nghiệp vụ **dự kiến**, một hợp đồng rõ hơn là:

```text
lineToFact:
    Line → Result<SaleFact,AmountError>

aggregate:
    List<SaleFact>
    → Result<Map<Sku,SkuTotal>,AmountError>
```

### 39.1. Không tự “catch rồi bỏ qua”

```java
lines.stream()
    .map(line -> {
        try {
            return calculate(line);
        } catch (ArithmeticException ex) {
            return null;
        }
    })
    .filter(Objects::nonNull)
```

đã biến một dòng có lỗi thành **dữ liệu biến mất**. Báo cáo có thể thấp hơn thực tế mà không cho caller biết. Đây chỉ hợp lý nếu nghiệp vụ thực sự cho phép bỏ dòng lỗi và có cơ chế ghi nhận riêng.

### 39.2. Khi cần kết quả từng dòng

```text
List<Line>
    │ map(lineToFactResult)
    ▼
List<Result<SaleFact,AmountError>>
```

Lúc này mỗi phần tử input có outcome riêng, thích hợp cho import validation hoặc UI highlight lỗi theo dòng.

### 39.3. Khi cần cả batch thành công mới trả báo cáo

```text
List<Result<SaleFact,E>>
    │ sequence/validation
    ▼
Result<List<SaleFact>,E>
    │ aggregate only if Ok
    ▼
Result<SalesReport,E>
```

Cần định nghĩa chính sách dừng ở lỗi đầu hoặc tích lũy lỗi và thống nhất error type; **map đơn lẻ không giải quyết việc gộp lỗi**.

## 40. Một chương trình có kiểu Result không mặc nhiên thuần

```java
Result<SaleFact,AmountError> transformed =
    mapper.apply(line);
```

Chữ ký có typed error vẫn không ngăn mapper:

- Ghi log bên ngoài.
- Đọc clock.
- Gọi DB.
- Sửa object mutable.
- Đọc cấu hình global có thể đổi giữa hai lần chạy.

Pure functions phụ thuộc **behavior**, không chỉ Result/record/Stream API. Đối với bài tập, dùng dữ liệu bất biến và tách những hiệu ứng đó ra adapter/shell.

## 41. Giữ duplicate là điều quan trọng khi tổng hợp

Giả sử một đơn có hai dòng giống hệt:

```text
Line("A-1", 1, 1000)
Line("A-1", 1, 1000)
```

Nếu cả hai là những dòng giao dịch hợp lệ, báo cáo phải cộng thành:

```text
A-1:
    quantity = 2
    revenue  = 2000
```

Thêm `distinct()` trước aggregation sẽ chỉ còn một dòng:

```text
A-1:
    quantity = 1
    revenue  = 1000
```

**Sai nghiệp vụ.** Từ khóa “tổng hợp theo SKU” không có nghĩa “loại mọi dòng SKU trùng”. Có thể nhiều đơn, nhiều lần mua cùng SKU; collector cộng là bước đúng.

### 41.1. ID của Order cũng phải được xem xét riêng

Nếu dữ liệu nguồn chứa trùng `Order.id` do duplicate events, báo cáo hiện tại vẫn tính mọi đơn PAID. Trong production, cần quy tắc idempotency/dedup theo order ID với nguồn đáng tin. Đó là một **yêu cầu khác** và không được lén suy ra từ SKU duplicate.

## 42. Khi nào nên dùng `groupingBy` thay `toMap` merge?

`groupingBy` dễ đọc khi muốn một Map từ khóa sang List các phần tử:

```java
Map<String, List<SaleFact>> groups =
    facts.collect(Collectors.groupingBy(
        SaleFact::sku
    ));
```

Sau đó có thể tính totals từ mỗi group:

```java
Map<String, SkuTotal> totals =
    groups.entrySet().stream()
        .collect(Collectors.toMap(
            Map.Entry::getKey,
            entry -> entry.getValue().stream()
                .map(f -> new SkuTotal(
                    f.quantity(),
                    f.revenueCents()
                ))
                .reduce(
                    new SkuTotal(0L, 0L),
                    SkuTotal::plus
                )
        ));
```

### 42.1. Đánh đổi

- `groupingBy` rồi reduce dễ inspect từng group nhưng giữ thêm List của tất cả Fact trong Map, tốn memory.
- `toMap` với merge gộp ngay có thể ít materialization hơn.
- `groupingBy` với downstream collector có thể tổng hợp trực tiếp nhưng generic lồng nhau đôi khi khó đọc.
- Cần nhất quán overflow, order và duplicate policy trong mọi biến thể.

### 42.2. Không chọn chỉ theo độ ngắn

Đoạn `groupingBy` hai tầng có thể dễ debug hơn trên dữ liệu nhỏ, nhưng lồng stream bên trong collector cũng có thể khó theo dõi. Đặt tên cho hàm `sumFacts` và helper `aggregateBySku` nếu nghiệp vụ lớn.

## 43. Mỗi output phải đi kèm một oracle tính tay độc lập

Khi test:

```java
assertEquals(
    report(sampleOrders()),
    anotherReportImplementation(sampleOrders())
);
```

hai phiên bản có thể cùng sai một lỗi: đều cộng đơn giá thay vì doanh thu thực.

Một expected tính tay:

```text
A-1:
    O-1: 2 × 1000 = 2000
    O-3: 1 × 1000 = 1000
    total = 3000, qty = 3

B-2:
    O-1: 1 × 3000 = 3000
    total = 3000, qty = 1

C-3:
    O-3: 3 × 500 = 1500
    total = 1500, qty = 3
```

Rồi dùng:

```java
List<SalesSummary> expected = List.of(
    new SalesSummary("A-1", 3, 3000),
    new SalesSummary("B-2", 1, 3000),
    new SalesSummary("C-3", 3, 1500)
);
```

### 43.1. Bảo toàn thứ tự sắp xếp

Do hai SKU có doanh thu 3000, comparator cần tie-break mã SKU. Nếu không, output có thể thay thứ tự khi Map supplier/parallelism thay đổi, dẫn đến snapshot test không ổn định.

## 44. Test trường hợp dữ liệu đầu vào rỗng

Một List<Order> rỗng:

```java
List<SalesSummary> report =
    ReadableSalesPipelineDemo.report(
        List.of()
    );
```

Kết quả đúng theo hợp đồng báo cáo là **List rỗng**, không phải `null` và không cần ném lỗi.

### 44.1. Không có đơn PAID cũng cho báo cáo rỗng

Một List gồm toàn đơn DRAFT hoặc CANCELLED cũng tạo báo cáo rỗng. Điều này có nghĩa **đã tạo báo cáo thành công nhưng không có doanh thu được chọn**. Nếu ứng dụng cần phân biệt “không có đơn nào” với “có đơn nhưng chưa thanh toán”, hãy thêm metadata vào report, không suy ra từ List summary rỗng.

### 44.2. Empty collector không có gì để merge

`Collectors.toMap` khi không có Fact tạo một Map rỗng. `sortedReport` chuyển Map rỗng thành List rỗng. Đây là một pipeline xử lý trường hợp 0 phần tử tự nhiên mà không cần `if (orders.isEmpty())`.

## 45. Test đơn hàng có 0 dòng

```java
var order =
    new ReadableSalesPipelineDemo.Order(
        "O-EMPTY",
        ReadableSalesPipelineDemo.Status.PAID,
        List.of()
    );
```

`factsFrom(order)` tạo Stream rỗng; `flatMap` đóng góp 0 Fact. Báo cáo không thêm summary rỗng giả. Đây là behavior phù hợp với tập dữ liệu dạng *một Order có thể có 0 Line* trong demo.

### 45.1. Nhưng nghiệp vụ có thể cấm Order rỗng

Nếu hệ thống thật yêu cầu một đơn PAID phải có ít nhất một dòng, hãy đặt invariant trong constructor hoặc một bước chuyển trạng thái hợp lệ. Code ví dụ cho phép List rỗng để minh họa tính đúng của flatMap. Không coi đây là quy tắc thương mại phổ quát.

## 46. Metadata và trace của pipeline: debug mà không phá purity

Khi cần biết số lượng Order/Fact qua từng stage, tốt nhất dùng các phép kiểm riêng trên snapshot hoặc log có cấu trúc ở boundary, thay vì biến `map` thành nơi ghi audit.

Ví dụ trong test:

```java
List<Order> paid = orders.stream()
    .filter(Order::isPaid)
    .toList();

List<SaleFact> facts = paid.stream()
    .flatMap(
        ReadableSalesPipelineDemo::factsFrom
    )
    .toList();

assertEquals(2, paid.size());
assertEquals(4, facts.size());
```

### 46.1. Diagnostic code có thể khác production pipeline

Materialize giữa các stage làm tốn bộ nhớ nhưng giúp inspection. Production có thể dùng pipeline trực tiếp nếu không cần snapshot trung gian. Hai cách phải có test tương đương trên miền đã chọn.

### 46.2. Vì sao không tin `peek` sẽ luôn chạy?

`peek` là intermediate operation, Stream có thể tối ưu tránh duyệt khi terminal không cần giá trị phần tử; `peek` không dành cho một hành vi audit bắt buộc. Dùng nó để debug tạm thời với hiểu biết về laziness, không dựa vào nó làm logic sản phẩm.

## 47. Debug bước nào sai bằng cách mở ranh giới kiểm tra

Nếu report cuối sai:

1. Kiểm số lượng Order đã filter (dự kiến 2).
2. Kiểm Fact đã flatMap (dự kiến 4).
3. Kiểm doanh thu từng Fact (2000,3000,1000,1500).
4. Kiểm Map totals (A-1=3000, B-2=3000, C-3=1500).
5. Kiểm thứ tự sort cuối (A-1, B-2, C-3).

Một pipeline có ranh giới dữ liệu rõ cho phép **khoanh vùng lỗi** mà không cần đoán tình trạng biến mutable trong một vòng lặp dài.

### 47.1. Đừng log giá trị bí mật

Nếu pipeline xử lý thông tin người dùng, token hoặc giá nhạy cảm, diagnostic output phải tuân thủ chính sách logging/redaction. Type names và stage boundaries giúp debug mà không cần ghi raw payload.

## 48. Đọc một pipeline nhiều tầng: ví dụ nested report

Một đơn chứa Lines; một Line lại có danh sách tag. Nếu mục tiêu là tổng hợp tag của tất cả Line PAID:

```java
List<String> tags = orders.stream()
    .filter(Order::isPaid)
    .flatMap(order -> order.lines().stream())
    .flatMap(line -> line.tags().stream())
    .map(String::strip)
    .filter(s -> !s.isEmpty())
    .distinct()
    .sorted()
    .toList();
```

Đây là **ví dụ khái niệm** giả định kiểu `Line` khác với Line của chương trình `ReadableSalesPipelineDemo`, có component `tags()`. Đừng sao chép snippet vào demo mà không định nghĩa kiểu tương ứng.

### 48.1. Cách đọc đúng

```text
List<Order>
→ Stream<Order>
→ paid Order
→ Stream<Line>
→ Stream<Tag>
→ normalized Tag
→ nonblank Tag
→ unique Tag
→ sorted Tag
→ List<Tag>
```

### 48.2. Mỗi flatMap làm mất một cấp nhóm

Sau `flatMap(order -> order.lines().stream())`, không còn biết tag thuộc Order nào nếu Line không mang Order ID. Nếu báo cáo cần “tag theo Order”, hãy giữ cấu trúc group hoặc gắn order ID vào mỗi fact.

### 48.3. Không dùng distinct trên dữ liệu cần đếm tần suất

Nếu mục tiêu là **đếm số lần tag xuất hiện**, `distinct` sẽ loại thông tin cần đếm. Hãy group/count thay vì distinct.

## 49. JUnit 5: kiểm tra luồng nghiệp vụ hoàn chỉnh

Đặt các test dưới đây vào `ReadableSalesPipelineDemoTest.java` trong **dự án Java 17 thực hành riêng**, cùng package với `ReadableSalesPipelineDemo`. Thêm JUnit Jupiter 5 vào dự án thực hành.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;

class ReadableSalesPipelineDemoTest {

    @Test
    void reportMatchesHandCalculatedOracle() {
        List<ReadableSalesPipelineDemo.SalesSummary>
            result = ReadableSalesPipelineDemo.report(
                ReadableSalesPipelineDemo.sampleOrders()
            );

        assertEquals(
            List.of(
                new ReadableSalesPipelineDemo.SalesSummary(
                    "A-1", 3L, 3_000L
                ),
                new ReadableSalesPipelineDemo.SalesSummary(
                    "B-2", 1L, 3_000L
                ),
                new ReadableSalesPipelineDemo.SalesSummary(
                    "C-3", 3L, 1_500L
                )
            ),
            result
        );
    }

    @Test
    void onlyPaidOrdersContributeFacts() {
        List<ReadableSalesPipelineDemo.SaleFact>
            facts =
                ReadableSalesPipelineDemo
                    .paidSalesFacts(
                        ReadableSalesPipelineDemo
                            .sampleOrders()
                    )
                    .toList();

        assertEquals(4, facts.size());

        assertTrue(
            facts.stream().allMatch(
                fact -> !"O-2".equals(
                    fact.orderId()
                )
            )
        );

        assertEquals(
            List.of(
                "O-1",
                "O-1",
                "O-3",
                "O-3"
            ),
            facts.stream()
                .map(
                    ReadableSalesPipelineDemo
                        .SaleFact::orderId
                )
                .toList()
        );
    }

    @Test
    void amountIsComputedPerLine() {
        var order =
            new ReadableSalesPipelineDemo.Order(
                "TEST",
                ReadableSalesPipelineDemo.Status.PAID,
                List.of(
                    new ReadableSalesPipelineDemo.Line(
                        "SKU-A", 3, 250L
                    )
                )
            );

        var facts =
            ReadableSalesPipelineDemo
                .factsFrom(order)
                .toList();

        assertEquals(1, facts.size());
        assertEquals("TEST", facts.get(0).orderId());
        assertEquals("SKU-A", facts.get(0).sku());
        assertEquals(3L, facts.get(0).quantity());
        assertEquals(
            750L,
            facts.get(0).revenueCents()
        );
    }

    @Test
    void repeatedSkuAddsRevenueInsteadOfDeduping() {
        List<ReadableSalesPipelineDemo.SaleFact>
            facts = List.of(
                new ReadableSalesPipelineDemo.SaleFact(
                    "O1", "SKU-A", 1, 1_000L
                ),
                new ReadableSalesPipelineDemo.SaleFact(
                    "O2", "SKU-A", 2, 2_000L
                )
            );

        var totals =
            ReadableSalesPipelineDemo.totalsBySku(
                facts.stream()
            );

        assertEquals(1, totals.size());

        assertEquals(
            new ReadableSalesPipelineDemo.SkuTotal(
                3L, 3_000L
            ),
            totals.get("SKU-A")
        );
    }

    @Test
    void reportSortsByRevenueThenSku() {
        Map<String, ReadableSalesPipelineDemo.SkuTotal>
            totals = Map.of(
                "B-2",
                new ReadableSalesPipelineDemo.SkuTotal(
                    1L, 3_000L
                ),
                "C-3",
                new ReadableSalesPipelineDemo.SkuTotal(
                    3L, 1_500L
                ),
                "A-1",
                new ReadableSalesPipelineDemo.SkuTotal(
                    3L, 3_000L
                )
            );

        var sorted =
            ReadableSalesPipelineDemo.sortedReport(
                totals
            );

        assertEquals(
            List.of("A-1", "B-2", "C-3"),
            sorted.stream()
                .map(
                    ReadableSalesPipelineDemo
                        .SalesSummary::sku
                )
                .toList()
        );
    }

    @Test
    void emptyInputGivesEmptyReport() {
        assertTrue(
            ReadableSalesPipelineDemo.report(
                List.of()
            ).isEmpty()
        );
    }

    @Test
    void noPaidOrdersGivesEmptyReport() {
        var draft =
            new ReadableSalesPipelineDemo.Order(
                "D",
                ReadableSalesPipelineDemo.Status.DRAFT,
                List.of(
                    new ReadableSalesPipelineDemo.Line(
                        "A-1", 1, 100L
                    )
                )
            );

        var cancelled =
            new ReadableSalesPipelineDemo.Order(
                "C",
                ReadableSalesPipelineDemo.Status.CANCELLED,
                List.of(
                    new ReadableSalesPipelineDemo.Line(
                        "B-2", 1, 100L
                    )
                )
            );

        assertTrue(
            ReadableSalesPipelineDemo.report(
                List.of(draft, cancelled)
            ).isEmpty()
        );
    }

    @Test
    void paidOrderWithoutLinesAddsNothing() {
        var empty =
            new ReadableSalesPipelineDemo.Order(
                "O-EMPTY",
                ReadableSalesPipelineDemo.Status.PAID,
                List.of()
            );

        assertTrue(
            ReadableSalesPipelineDemo.report(
                List.of(empty)
            ).isEmpty()
        );
    }

    @Test
    void outputListIsUnmodifiable() {
        var output =
            ReadableSalesPipelineDemo.report(
                ReadableSalesPipelineDemo.sampleOrders()
            );

        assertThrows(
            UnsupportedOperationException.class,
            () -> output.add(
                new ReadableSalesPipelineDemo.SalesSummary(
                    "D-4", 0L, 0L
                )
            )
        );
    }
}
```

### 49.1. Vì sao dùng expected tính tay?

Nếu một implementation tính doanh thu sai bằng cách cộng đơn giá thay vì nhân số lượng, một bản refactor dùng cùng logic sai vẫn có thể so bằng nhau. Oracle độc lập `A-1=3000`, `B-2=3000`, `C-3=1500` bắt được lỗi đó.

### 49.2. Vì sao test cả đơn DRAFT và PAID rỗng?

Chúng kiểm hai lý do khác nhau để **không có SaleFact**:

- Đơn DRAFT không được chọn bởi filter.
- Đơn PAID có List<Line> rỗng không đóng góp phần tử cho flatMap.

Kết quả giống nhau ở báo cáo rỗng, nhưng nguyên nhân thuộc hai stage khác nhau.

## 50. JUnit 5: invariant, snapshot và overflow

Tiếp tục các test trong cùng `ReadableSalesPipelineDemoTest`.

```java
@Test
void invalidLineCannotBeConstructed() {
    assertThrows(
        IllegalArgumentException.class,
        () -> new ReadableSalesPipelineDemo.Line(
            "a_lower", 1, 100L
        )
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> new ReadableSalesPipelineDemo.Line(
            "A-1", 0, 100L
        )
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> new ReadableSalesPipelineDemo.Line(
            "A-1", 1, -1L
        )
    );
}

@Test
void orderSnapshotsOriginalLinesList() {
    var source = new ArrayList<
        ReadableSalesPipelineDemo.Line
    >();

    source.add(
        new ReadableSalesPipelineDemo.Line(
            "A-1", 1, 100L
        )
    );

    var order =
        new ReadableSalesPipelineDemo.Order(
            "O-1",
            ReadableSalesPipelineDemo.Status.PAID,
            source
        );

    source.clear();

    assertEquals(1, order.lines().size());

    assertThrows(
        UnsupportedOperationException.class,
        () -> order.lines().clear()
    );
}

@Test
void multiplicationOverflowIsDetected() {
    var order =
        new ReadableSalesPipelineDemo.Order(
            "O-LARGE",
            ReadableSalesPipelineDemo.Status.PAID,
            List.of(
                new ReadableSalesPipelineDemo.Line(
                    "BIG", 2, Long.MAX_VALUE
                )
            )
        );

    assertThrows(
        ArithmeticException.class,
        () -> ReadableSalesPipelineDemo.report(
            List.of(order)
        )
    );
}

@Test
void aggregationOverflowIsDetectedSeparately() {
    var order =
        new ReadableSalesPipelineDemo.Order(
            "O-LARGE",
            ReadableSalesPipelineDemo.Status.PAID,
            List.of(
                new ReadableSalesPipelineDemo.Line(
                    "BIG", 1, Long.MAX_VALUE
                ),
                new ReadableSalesPipelineDemo.Line(
                    "BIG", 1, 1L
                )
            )
        );

    assertThrows(
        ArithmeticException.class,
        () -> ReadableSalesPipelineDemo.report(
            List.of(order)
        )
    );
}

@Test
void zeroPriceIsValidAndAddsZeroRevenue() {
    var free =
        new ReadableSalesPipelineDemo.Order(
            "O-FREE",
            ReadableSalesPipelineDemo.Status.PAID,
            List.of(
                new ReadableSalesPipelineDemo.Line(
                    "FREE", 2, 0L
                )
            )
        );

    assertEquals(
        List.of(
            new ReadableSalesPipelineDemo.SalesSummary(
                "FREE", 2L, 0L
            )
        ),
        ReadableSalesPipelineDemo.report(
            List.of(free)
        )
    );
}
```

### 50.1. Phép nhân và cộng có lỗi riêng

Hai test dùng input khác nhau:

- Nhân `Long.MAX_VALUE × 2` bị overflow ngay khi tạo SaleFact.
- Hai dòng riêng biệt tính được, nhưng tổng `Long.MAX_VALUE + 1` overflow khi gộp cùng SKU.

Test cả hai vì bảo vệ một vị trí không tự bảo vệ vị trí còn lại.

### 50.2. Giá bằng 0 vẫn là dữ liệu hợp lệ

Nếu hàng được tặng miễn phí, unit price zero có thể hợp lệ. Nó khác trạng thái “không tìm thấy giá” hoặc “chưa biết giá”. Model cần giữ ý nghĩa đó.

## 51. Kiểm thử theo luật: kết hợp các danh sách đầu vào

Một thuộc tính có ích cho báo cáo khi dữ liệu không overflow:

```text
totals(paidFacts(xs ++ ys))
    =
mergeTotals(
    totals(paidFacts(xs)),
    totals(paidFacts(ys))
)
```

Phép `++` nối hai danh sách Order. `mergeTotals` gộp SkuTotal theo SKU bằng `plus`.

### 51.1. Vì sao luật có ích?

Nếu pipeline vô tình loại trùng một SaleFact, mất order ID hoặc gộp sai theo SKU, việc chia input thành hai phần rồi gộp kết quả có thể phát hiện sai lệch.

### 51.2. Test ở nhiều vị trí cắt

```java
@Test
void splittingOrdersAndMergingTotalsPreservesResult() {
    List<ReadableSalesPipelineDemo.Order>
        orders =
            ReadableSalesPipelineDemo.sampleOrders();

    Map<String, ReadableSalesPipelineDemo.SkuTotal>
        entire = ReadableSalesPipelineDemo.totalsBySku(
            ReadableSalesPipelineDemo.paidSalesFacts(
                orders
            )
        );

    for (int split = 0;
         split <= orders.size();
         split++) {

        var left = orders.subList(0, split);
        var right =
            orders.subList(split, orders.size());

        Map<String, ReadableSalesPipelineDemo.SkuTotal>
            combined = new HashMap<>(
                ReadableSalesPipelineDemo.totalsBySku(
                    ReadableSalesPipelineDemo
                        .paidSalesFacts(left)
                )
            );

        var rightTotals =
            ReadableSalesPipelineDemo.totalsBySku(
                ReadableSalesPipelineDemo
                    .paidSalesFacts(right)
            );

        rightTotals.forEach((sku, value) ->
            combined.merge(
                sku,
                value,
                ReadableSalesPipelineDemo.SkuTotal::plus
            )
        );

        assertEquals(entire, combined);
    }
}
```

### 51.3. Vì sao không so thẳng List báo cáo khi chưa sort?

Nếu ta lấy List báo cáo hai nửa rồi nối, có thể có **hai dòng cùng SKU** thay vì một aggregate chung. Phải gộp số liệu theo SKU trước, rồi sort. Luật đúng nằm ở cấu trúc Map của aggregate; không thể thay thành **nối List summary** mà giữ ý nghĩa.

### 51.4. Điều kiện cho property

Các số lượng và giá của dữ liệu test phải trong miền không overflow. `Math.addExact` không cho phép “bằng nhau” theo cách tính wraparound khi tổng vượt long. Dữ liệu có transaction side effects cũng không thể tùy ý chia/rerun như một hàm thuần.

## 52. Luật identity và composition cho những phép `map` trong pipeline

Hai luật Functor quen thuộc:

```text
map(identity, xs) = xs

map(g, map(f, xs))
    =
map(g ∘ f, xs)
```

Áp dụng cho List<Order> hoặc List<SaleFact> với mapper thuần, thích hợp.

### 52.1. Test identity

```java
@Test
void mappingIdentityKeepsFacts() {
    List<ReadableSalesPipelineDemo.SaleFact>
        facts =
            ReadableSalesPipelineDemo
                .paidSalesFacts(
                    ReadableSalesPipelineDemo
                        .sampleOrders()
                )
                .toList();

    assertEquals(
        facts,
        facts.stream()
            .map(Function.identity())
            .toList()
    );
}
```

### 52.2. Test composition

```java
@Test
void mappingCompositionKeepsOutput() {
    var facts =
        ReadableSalesPipelineDemo
            .paidSalesFacts(
                ReadableSalesPipelineDemo
                    .sampleOrders()
            )
            .toList();

    Function<
        ReadableSalesPipelineDemo.SaleFact,
        String
    > sku =
        ReadableSalesPipelineDemo.SaleFact::sku;

    Function<String, Integer> length =
        String::length;

    var twoMaps = facts.stream()
        .map(sku)
        .map(length)
        .toList();

    var combined = facts.stream()
        .map(sku.andThen(length))
        .toList();

    assertEquals(twoMaps, combined);
}
```

### 52.3. Không lạm dụng luật để đảo `filter` và `map`

Luật Functor composition chỉ nói về **hai map liên tiếp** dưới tiền điều kiện. Nó không tuyên bố `filter(p).map(f)` và `map(f).filter(p)` tương đương; thậm chí hai vế có thể không hợp kiểu nếu f đổi A thành B.

## 53. Property-based testing: sinh dữ liệu theo miền

Một generator cho `Order` hợp lệ nên đảm bảo:

- ID không blank.
- Status là enum hợp lệ, không null.
- Lines không null, không có phần tử null.
- Mỗi SKU thuộc `[A-Z0-9-]{1,20}`.
- Quantity dương.
- Unit price không âm.
- Nếu test **kết quả thành công**, các phép nhân/cộng không overflow.

Cần test riêng input invalid tại constructor và các cặp số overflow.

### 53.1. Thuộc tính cần kiểm

```text
For every valid paid Order:
    fact count = its line count

For non-paid Order:
    fact count in paidSalesFacts = 0

For any accepted batch without overflow:
    sum(summary.quantity)
        =
    sum(quantity across lines of paid orders)

For each sku:
    summary.revenue
        =
    sum(line.unitPriceCents × line.quantity
        across paid lines with that sku)

For every report:
    results ordered by revenue descending,
    then SKU ascending

For empty input:
    report = []
```

### 53.2. Metamorphic tests bổ sung

- Xáo thứ tự Order trong đầu vào: kết quả **sắp xếp cuối theo doanh thu/SKU** nên bằng nhau về giá trị khi các phép cộng exact không overflow.
- Thêm một Order DRAFT: báo cáo không đổi.
- Thêm một Order PAID với một Line giá 0: quantity tăng, revenue không đổi cho SKU tương ứng.
- Tách một Line có quantity 2 thành hai Line quantity 1 cùng đơn giá: aggregate phải giữ quantity và revenue nếu không overflow.
- Nhân đôi một Order PAID: kết quả có thể gấp đôi doanh thu theo dữ liệu, **không được tự loại duplicate**.

### 53.3. Cẩn thận xáo thứ tự khi có lỗi

Nếu dữ liệu chứa phép tính overflow, thay thứ tự có thể đổi **thời điểm exception xuất hiện**, và nếu chương trình có effects, trace có thể khác. Property thành công chỉ phát biểu trên miền mà mọi phép tính hợp lệ, mapper thuần và dữ liệu stable.

## 54. Parallel vs sequential: luật kết hợp ở phép gộp

`SkuTotal.plus` cộng hai số long không âm bằng `Math.addExact`, tạo object mới. Nếu tổng nằm trong phạm vi long và các giá trị không âm, phép cộng exact của các aggregate thỏa tính kết hợp theo giá trị trên những nhóm có tổng hợp lệ:

```text
(a + b) + c = a + (b + c)
```

Điều đó giúp collector merge từng phần.

### 54.1. Một test kiểm kết quả không phụ thuộc phân hoạch

```java
@Test
void aggregationAgreesForParallelAndSequentialFacts() {
    var orders =
        ReadableSalesPipelineDemo.sampleOrders();

    var sequential =
        ReadableSalesPipelineDemo.sortedReport(
            ReadableSalesPipelineDemo.totalsBySku(
                ReadableSalesPipelineDemo
                    .paidSalesFacts(orders)
            )
        );

    var parallel =
        ReadableSalesPipelineDemo.sortedReport(
            ReadableSalesPipelineDemo.totalsBySku(
                ReadableSalesPipelineDemo
                    .paidSalesFacts(orders)
                    .parallel()
            )
        );

    assertEquals(sequential, parallel);
}
```

### 54.2. Không đồng nhất kết quả và performance

Một collector Map có thể có overhead combine nhiều Map khi parallel; trên dữ liệu chỉ vài đơn, parallel thường không có lợi. Ngoài ra, `LinkedHashMap` không nên được hiểu là một container concurrent được nhiều thread sửa trực tiếp: collector dùng các accumulator riêng và merge theo contract, khác với tự chia một Map mutable chung cho nhiều thread.

### 54.3. Không áp dụng tương tự cho floating-point bừa bãi

Cộng double có sai số phụ thuộc grouping. Nếu chuyển SkuTotal sang double không có rounding policy, một reduction parallel có thể tạo kết quả số khác đôi chút so với sequential. Với tiền, chọn biểu diễn và chính sách chính xác.

## 55. Phản ví dụ: một pipeline nhìn ngắn nhưng khó đọc

```java
var r = source.stream()
    .filter(x -> x.a() != null && x.b() != 2)
    .flatMap(x -> x.list().stream())
    .map(x -> x.c() * x.d())
    .filter(x -> x >= 0)
    .collect(Collectors.groupingBy(
        x -> x % 5,
        Collectors.summingLong(x -> x)
    ));
```

Vấn đề:

- `a`, `b`, `c`, `d` không truyền đạt ý nghĩa.
- Sau flatMap đã mất context của `source`.
- Phép nhân có thể overflow.
- Filter bỏ kết quả âm có thể che overflow.
- Grouping key `x % 5` thiếu tên miền.
- Tổng long có thể overflow.
- `var r` không nói kiểu/ý nghĩa output.
- Không rõ dữ liệu null phải bị bỏ hay là lỗi.

### 55.1. Tái thiết kế từng lớp

Thay vì đổi ngay cú pháp, hãy viết các hợp đồng:

```text
InputRecord
   │ select eligible records
   ▼
EligibleRecord
   │ flatten details with parent ID
   ▼
DetailFact
   │ calculate exact amount
   ▼
Result<AmountFact,ArithmeticError>
   │ aggregate by named key
   ▼
Report
```

Sau đó đặt tên helper theo miền, chọn error policy, viết test trên expected tính tay. **Khả năng đọc xuất phát từ mô hình đúng** chứ không chỉ xuống dòng đẹp.

## 56. Nguyên tắc đặt tên bước và biến

### 56.1. Dùng tên theo ý định

Tên có ý nghĩa:

```text
paidOrders
salesFacts
totalsBySku
sortedSummary
report
```

Tên yếu:

```text
temp
list2
result2
map1
f
r
```

Trong một lambda rất ngắn, `x` có thể chấp nhận được; trong logic nghiệp vụ nhiều thao tác, tên `order`, `line`, `fact` giúp hiểu hơn.

### 56.2. Dùng method reference khi giảm độ rối

```java
.filter(Order::isPaid)
```

đơn giản hơn nhiều so với một lambda lặp lại method. Nhưng:

```java
.flatMap(
    ReadableSalesPipelineDemo::factsFrom
)
```

cũng chỉ tốt khi tên `factsFrom` rõ và hàm không giấu side effect. Method reference không phải mục tiêu tự thân.

### 56.3. Đặt tên cho comparator

```java
Comparator<SalesSummary> byRevenueThenSku =
    Comparator
        .comparingLong(
            SalesSummary::revenueCents
        )
        .reversed()
        .thenComparing(
            SalesSummary::sku
        );
```

Sau đó `.sorted(byRevenueThenSku)` rõ hơn khi comparator phức tạp.

## 57. Khi nào nên tách pipeline thành nhiều phương thức?

Một dấu hiệu hữu ích là **mỗi bước có thể tự kiểm bằng một bảng input/output**.

```text
factsFrom:
    Order → Stream<SaleFact>

paidSalesFacts:
    List<Order> → Stream<SaleFact>

totalsBySku:
    Stream<SaleFact> → Map<Sku,SkuTotal>

sortedReport:
    Map<Sku,SkuTotal> → List<SalesSummary>
```

### 57.1. Đừng biến Stream thành field lưu lâu dài

`Stream` là single-use và có thể liên kết tài nguyên. Lưu nó trong field/service lâu dài khiến lifecycle và lỗi “stream has already been operated upon or closed” khó theo dõi. Lưu collection value hoặc Supplier<Stream<T>> nếu thực sự cần tạo nguồn mới mỗi lần, với hợp đồng lifecycle rõ.

### 57.2. Khi helper trả Stream có thể giữ tài nguyên

Một helper mở `Files.lines` rồi trả Stream cho caller phải có hợp đồng close rõ. Đừng mở resource trong try-with-resources rồi trả Stream đã đóng. Với dữ liệu in-memory, rủi ro đơn giản hơn.

### 57.3. Materialize giữa các bước có chi phí nhưng đôi khi hữu ích

Tạo List<SaleFact> làm ranh giới debug có thể tốn O(n) memory. Nếu n lớn và không cần dùng lại, để Stream đi thẳng vào collector có thể hợp lý. Chọn dựa trên size, latency, độ dễ đọc và test.

## 58. Những lỗi thường gặp khi kết hợp nhiều phép biến đổi

### 58.1. Chọn sai thứ tự filter và map

Một predicate dùng dữ liệu đã normalize nhưng lại chạy trên dữ liệu raw, khiến chuỗi whitespace lọt qua.

### 58.2. Dùng `map` để thay `flatMap`

Output thành Stream<List<Line>> thay vì Stream<Line>, dẫn đến xử lý sai tầng.

### 58.3. FlatMap rồi mất ID parent

Sau khi mở Order thành Line, không còn orderId nếu Line không chứa nó. Phải gắn metadata trước khi flatten.

### 58.4. Dùng `distinct` trên những dòng cần tính đủ

Các dòng cùng SKU có thể là doanh thu độc lập. Loại trùng làm mất dữ liệu.

### 58.5. Gộp bằng đơn giá thay vì thành tiền

`summingLong(Line::unitPriceCents)` sai khi quantity khác 1 nếu mục tiêu doanh thu.

### 58.6. Quên tie-break trong sorted

Khi revenue bằng nhau, output có thể không có thứ tự xác định giữa các SKU.

### 58.7. Dùng `Collectors.toMap` mà không xác định duplicate key

Overload hai tham số ném exception khi key trùng. Nếu trùng hợp lệ, cần merge policy.

### 58.8. Gộp bằng phép cộng không kiểm overflow

Số tiền long wraparound có thể ra âm, làm báo cáo và sort sai.

### 58.9. Đánh đồng pipeline với purity

Mapper dùng DB/clock/global state vẫn effectful, dù được gọi qua `map`.

### 58.10. Audit qua `peek` hoặc `map`

Intermediate operation có thể không chạy theo cách tưởng tượng khi terminal short-circuit hoặc tối ưu; audit cần boundary có hợp đồng effect.

### 58.11. Cố dùng parallel với shared ArrayList

Race condition làm mất phần tử hoặc phá dữ liệu. Dùng collector chuẩn và mapper stateless.

### 58.12. Cho rằng parallel giữ thứ tự callback

Ordered output không nghĩa callback được gọi theo cùng thứ tự/thread.

### 58.13. Đưa null vào mapper rồi hy vọng bị bỏ

Map không tự filter null; nếu null là lỗi, phải báo lỗi; nếu hợp đồng thật sự bỏ null, dùng filter có chủ đích.

### 58.14. Catch exception rồi trả sentinel

Một lỗi overflow bị biến thành `-1` hoặc `0` có thể làm sai số liệu. Chọn typed failure theo policy.

### 58.15. Materialize quá nhiều List tạm

Có thể làm tăng memory, GC và thời gian mà không cải thiện khả năng đọc. Tách helper có tên nhưng không nhất thiết materialize mỗi helper.

### 58.16. Dùng Stream đã tiêu thụ

Stream single-use. Tạo nguồn mới hoặc lưu List.

### 58.17. Không close Stream có file/network resource

`Files.lines` cần try-with-resources. Terminal không thay thế lời gọi close trong mọi tình huống.

### 58.18. Dùng `var` khi che mất kiểu quan trọng

`var totals` có thể ổn khi expression rõ; nhưng ở đoạn phức tạp, khai rõ `Map<String,SkuTotal>` giúp reader biết cấu trúc sau aggregation.

### 58.19. “Refactor” thay đổi mutability của kết quả không đánh giá

Vòng lặp cũ trả ArrayList sửa được, `toList` của Stream trả List unmodifiable. Nếu caller cũ sửa output, đây là behavioral change.

### 58.20. Lạm dụng luật kết hợp để đảo thứ tự

Associativity không cho phép đổi f rồi g thành g rồi f. Luật Functor composition không cho phép đảo filter và map tùy tiện.

## 59. Một quy trình review pipeline theo bảy câu hỏi

1. **Input là gì?** Kiểu, miền hợp lệ, null policy, snapshot.
2. **Mỗi bước làm gì?** Chọn, biến đổi, làm phẳng, gộp, sort hay effect?
3. **Kiểu sau mỗi bước là gì?** Có mất metadata hoặc flatten nhầm?
4. **Thứ tự có quan trọng không?** Encounter order, sorted comparator, tie-break.
5. **Lỗi đi đâu?** Throw, Result, Validation, skip có ghi nhận hay fail-fast.
6. **Tác dụng phụ ở đâu?** Core/imperative shell, transaction, idempotency.
7. **Bằng chứng nào cho tính đúng?** Expected tính tay, JUnit stage tests, law/property tests, performance measurement nếu cần.

### 59.1. Bảng review nhanh cho case study

| Stage | Hợp đồng | Test quan trọng |
| --- | --- | --- |
| `filter` | Chỉ Order PAID | DRAFT/CANCELLED không tính |
| `flatMap` | Một SaleFact/Line của đơn PAID | Fact count và order ID |
| `map fact` | Revenue = price × quantity | 2500×3=7500, overflow |
| `collect` | Cộng toàn bộ dòng theo SKU | Duplicate, quantity, overflow |
| `sorted` | Revenue giảm, SKU tăng | Tie-break khi revenue bằng |
| `toList` | List unmodifiable | Mutation throws |
| `report` | Output đúng từ toàn input | Expected độc lập + empty |

### 59.2. Mỗi stage có một failure mode riêng

Hãy đưa tên của lỗi vào tài liệu hoặc test thay vì chỉ ghi “pipeline sai”. Một test `onlyPaidOrdersContributeFacts` báo rõ ranh giới filter, một test `aggregationOverflowIsDetected` báo rõ collector.

## 60. Bài tập thực hành — từ dễ đến khó

### Bài 1 — Pipeline ba bước

Cho `List.of(" Lan ", " ", "Minh")`, viết `map(strip) → filter(nonblank) → map(uppercase) → toList`. Ghi output và kiểu sau mỗi bước.

### Bài 2 — Đổi thứ tự để tìm phản ví dụ

Đặt filter(nonempty) trước map(strip) rồi so với thứ tự đúng trên chuỗi `"   "`. Giải thích sự khác biệt.

### Bài 3 — Map vs filter

Cho `[1,2,3,4]`, tạo List các số chẵn nhân mười. Chỉ ra bước nào làm giảm cardinality.

### Bài 4 — Map vs flatMap

Cho List<Order> với các dòng lồng nhau, dùng map để nhận List<List<Line>>, rồi dùng flatMap để nhận List<Line>.

### Bài 5 — Giữ parent ID

Tạo `record Fact(orderId,sku)` khi flatMap từ Order. Viết test mỗi Fact giữ ID đơn nguồn.

### Bài 6 — Order PAID only

Xây một predicate `Order::isPaid`, lọc các đơn và kiểm DRAFT/CANCELLED không đóng góp Fact.

### Bài 7 — Không có dòng

Cho một Order PAID với List rỗng. Đếm Fact và giải thích vì sao flatMap tạo 0 phần tử.

### Bài 8 — Duplicate SKU

Cho hai dòng cùng SKU từ hai Order khác nhau, tính đúng tổng không dùng distinct.

### Bài 9 — Comparator tie-break

Tạo ba SalesSummary có hai revenue bằng nhau; sort revenue giảm rồi SKU tăng. Kiểm thứ tự chính xác.

### Bài 10 — `limit` và `sorted`

Cho `[5,1,4,2,3]`, so output `limit(3).sorted()` với `sorted().limit(3)`.

### Bài 11 — `Collectors.toMap` khi key trùng

Chạy toMap hai đối số trên hai Line cùng SKU để quan sát lỗi duplicate key; sau đó thêm merge function hợp lệ.

### Bài 12 — `groupingBy`

Nhóm List<SaleFact> thành Map<Sku,List<SaleFact>>. Viết hàm tính SkuTotal của mỗi group.

### Bài 13 — `Math.multiplyExact`

Cho quantity 2, unit price Long.MAX_VALUE. Viết test mong đợi ArithmeticException và giải thích vị trí xảy ra lỗi.

### Bài 14 — `Math.addExact`

Cho hai SaleFact cùng SKU có revenue Long.MAX_VALUE và 1. Viết test overflow tại aggregation.

### Bài 15 — Zero revenue

Cho một Line giá 0, quantity 2. Xác nhận báo cáo có SKU tương ứng với quantity=2, revenue=0.

### Bài 16 — Empty input

Cho `List<Order>` rỗng. Xác nhận báo cáo rỗng, không null, và không cần special-case trong từng stage.

### Bài 17 — Luật Functor identity

Trên List<SaleFact> bất biến, kiểm `map(Function.identity())` bằng danh sách đầu vào theo giá trị.

### Bài 18 — Luật Functor composition

Cho `f:SaleFact→String` lấy SKU, `g:String→Integer` lấy length. So hai map với một map `f.andThen(g)`.

### Bài 19 — Partition law

Cắt List<Order> ở mọi vị trí. Gộp totals từ hai nửa bằng `SkuTotal.plus` và so với totals của toàn danh sách.

### Bài 20 — Thêm DRAFT

Thêm một Order DRAFT với số lượng rất lớn nhưng hợp lệ. Báo cáo có đổi không? Viết metamorphic test.

### Bài 21 — Đổi thứ tự Order

Xáo trộn thứ tự Order đầu vào. Báo cáo đã sort cuối có đổi theo giá trị không, trong miền không overflow?

### Bài 22 — Mất metadata

Viết một flatMap bị mất orderId, sau đó sửa bằng phép map tạo SaleFact ngay trong từng Order. So khả năng truy vết lỗi.

### Bài 23 — Result per row

Đổi `factsFrom` để trả `List<Result<SaleFact,AmountError>>` khi quantity×price có thể overflow. Giữ vị trí mỗi dòng.

### Bài 24 — Fail-fast whole report

Thiết kế helper `sequence` đổi List<Result<SaleFact,E>> sang Result<List<SaleFact>,E>. Ghi rõ nếu bất kỳ dòng lỗi, báo cáo không được trả thành công.

### Bài 25 — Accumulated validation

Cho form có SKU, quantity và unit price không hợp lệ độc lập. Thiết kế Validation giữ tất cả lỗi có tên field; so với fail-fast Result.

### Bài 26 — Resource scope

Đọc file CSV bằng `Files.lines` trong try-with-resources, strip dòng, bỏ dòng blank, parse ra DTO. Chỉ ra tầng nào có I/O.

### Bài 27 — Single-use Stream

Tạo Stream rồi tiêu thụ bằng `toList()`; giải thích vì sao không tái dùng cùng Stream với `count()`.

### Bài 28 — Parallel map

Map nhiều giá trị bằng hàm thuần, so output sequential/parallel. Giải thích vì sao không tăng shared counter trong mapper để gán index.

### Bài 29 — Debug có tên

Tách một pipeline mười bước lồng lambda thành ba helper `extractFacts`, `aggregate`, `renderReport`. Kiểm type của từng helper.

### Bài 30 — Refactor vòng lặp legacy

Lấy một vòng lặp vừa lọc, vừa nhân tiền, vừa nhóm và sort. Tạo characterization tests cho input rỗng, duplicate, overflow, order, output mutability trước khi refactor.

### Bài 31 — Benchmark

Dùng dữ liệu đủ lớn và workload thực, so `for-loop` và `Stream`. Đảm bảo output bằng nhau, có warmup và tiêu thụ kết quả; đo cả CPU, allocation và GC.

### Bài 32 — Đánh giá kiến trúc

Thiết kế pipeline nhận raw events từ adapter, validate thành domain objects, tính report thuần, rồi publish ở shell. Vẽ dòng dữ liệu, typed errors, boundary effect và transaction.

## 61. Câu hỏi tự đánh giá

1. Một pipeline là gì ở mức hàm và dữ liệu?
2. Vì sao một pipeline đọc được không chỉ là nhiều method calls nối nhau?
3. Các bước `filter`, `flatMap`, `map`, `collect` có ý nghĩa khác nhau ra sao?
4. Tại sao phải ghi kiểu dữ liệu sau mỗi stage?
5. `map` thay đổi cardinality thế nào trên List đã xử lý thành công?
6. `filter` thay đổi cardinality thế nào?
7. `flatMap` có thể tạo bao nhiêu output từ một input?
8. Khi flatMap từ Order thành Line, metadata nào có thể bị mất?
9. Làm sao giữ order ID khi tạo SaleFact?
10. `distinct` có phù hợp để gộp doanh thu cùng SKU không?
11. `sorted` cần comparator và tie-break khi nào?
12. `sorted().limit(3)` khác `limit(3).sorted()` thế nào?
13. Thứ tự các phép biến đổi có thể đổi kết quả không?
14. Luật kết hợp có cho phép đảo thứ tự f và g không?
15. `Stream.map` là intermediate hay terminal operation?
16. `Stream.toList()` là intermediate hay terminal?
17. Vì sao Java Stream lazy?
18. Có thể dùng lại một Stream sau terminal không?
19. Có thể tạo Stream mới để chạy lại pipeline không?
20. `count` có thể bỏ qua callback của `map` trong trường hợp nào?
21. Vì sao không dùng `peek` để audit bắt buộc?
22. Các terminal short-circuit có thể dừng ở đâu?
23. `reduce` cần identity và phép toán có tính chất gì?
24. Cộng double có luôn kết hợp chính xác như số thực không?
25. `collect` khác `map` về vai trò thế nào?
26. `groupingBy` tạo cấu trúc kết quả nào?
27. `Collectors.toMap` hai đối số làm gì khi key trùng?
28. Cần merge function trong `toMap` khi nào?
29. `LinkedHashMap` giúp điều gì và không thay thế điều gì?
30. Trong case study, vì sao `SkuTotal.plus` là hàm thuần?
31. Vì sao Quantity và Revenue là hai trường riêng?
32. Doanh thu Line được tính như thế nào?
33. Vì sao phải dùng `Math.multiplyExact`?
34. Vì sao `Math.addExact` ở aggregation vẫn cần?
35. Trong ví dụ, `DRAFT` có được tính doanh thu không?
36. Một Order PAID có List rỗng đóng góp bao nhiêu Fact?
37. SKU xuất hiện hai lần có bị loại trùng không?
38. Khi revenue bằng nhau, comparator sắp xếp bằng tiêu chí nào?
39. Vì sao không tin thứ tự iteration của HashMap cho báo cáo?
40. Tên `SaleFact` có giúp gì so với một tuple vô danh?
41. Tại sao `List.copyOf` có ích trong Order constructor?
42. `List.copyOf` có làm mutable element immutable sâu không?
43. `Stream.toList()` có bảo đảm mutable ArrayList không?
44. Khi nào materialize List trung gian có ích?
45. Khi nào materialize làm tăng memory không cần thiết?
46. Function mapper có side effect có còn thuần không?
47. Capture một mutable List có khiến callback ổn định không?
48. Vì sao parallelStream không cho phép ghi vào shared ArrayList tùy tiện?
49. Output ordered có nghĩa callback chạy theo thứ tự đó không?
50. Stream từ Files.lines cần xử lý lifecycle thế nào?
51. Nếu callback parse sai input, map tự thu thập lỗi không?
52. `List<Result<Fact,E>>` khác `Result<List<Fact>,E>` như thế nào?
53. Fail-fast khác tích lũy lỗi thế nào?
54. Vì sao filter không nên được dùng để che invalid data?
55. Một phép xáo trộn input có thể là metamorphic test gì?
56. Luật Functor identity phát biểu ra sao?
57. Luật Functor composition phát biểu ra sao?
58. Điều kiện nào cần để dùng luật trên Java Optional có mapper nullable?
59. Có thể so instance lambda bằng `equals` để chứng minh luật không?
60. Vì sao test so hai implementation chưa đủ nếu chúng cùng sai?
61. Một output oracle tính tay cần làm rõ những gì?
62. Vì sao test tie-break quan trọng với report sorted?
63. Một refactor thay ArrayList mutable bằng List unmodifiable có thể phá hợp đồng không?
64. Tại sao không chọn parallel chỉ vì pipeline dùng Stream?
65. Khi nào vòng lặp dễ đọc hơn Stream?
66. Khi nào nên tạo helper method thay vì lambda dài?
67. Khi nào một helper trả Stream có nguy cơ vòng đời tài nguyên?
68. Những thông tin nào của side effect cần được bảo toàn khi refactor?
69. Một typed error có thay cơ chế transaction không?
70. Trước khi kết luận pipeline đúng, cần những bằng chứng nào?

## 62. Checklist thiết kế luồng xử lý có thể đọc được

| Câu hỏi | Bằng chứng/hành động |
| --- | --- |
| Input có kiểu rõ? | `List<Order>`, invariant/adapter |
| Pipeline phục vụ mục tiêu gì? | Báo cáo doanh thu theo SKU |
| Mỗi bước có một trách nhiệm? | Filter / flatMap / map / collect / sort |
| Kiểu sau mỗi bước rõ? | Order → Fact → Map → Summary |
| Có mất metadata khi flatten? | Gắn order ID vào Fact |
| Có giữ duplicate hợp lệ? | Không distinct trên Line |
| Có xử lý trạng thái đơn đúng? | Chỉ PAID đóng góp |
| Có kiểm quantity/price? | Constructor invariant |
| Có xử lý overflow? | MultiplyExact + addExact |
| Có null policy? | Check tại boundary/constructor |
| Có nhóm đúng khóa? | SKU, không phải ID đơn |
| Merge có hợp đồng đúng? | SkuTotal.plus immutable |
| Kết quả có thứ tự rõ? | Revenue desc, SKU asc |
| Có phân biệt raw vs domain? | DTO parse trước core |
| Có side effect trong mapper? | Tách về shell |
| Có nguồn mutable/capture? | Snapshot/ownership |
| Stream chỉ dùng một lần? | Terminal và lifecycle rõ |
| Có tài nguyên I/O? | try-with-resources |
| Có phải tối ưu song song không? | Đo workload, stateless mapper |
| Có thể cần báo lỗi từng dòng? | List<Result<...>> |
| Có thể cần báo lỗi toàn batch? | Result<List<...>> / Validation |
| Có test stage riêng? | filter/fact/aggregate/sort |
| Có expected tính tay? | A-1=3000, B-2=3000, C-3=1500 |
| Có test dữ liệu rỗng/biên? | DRAFT only, paid empty, overflow |
| Có test luật? | Identity/composition/partition |
| Có test mutability output? | Stream.toList unmodifiable |
| Có thay public contract không? | Compatibility/characterization tests |
| Có benchmark khi cần? | JMH/profiler và oracle đúng |
| Một người mới đọc hiểu được? | Tên biến/helper theo nghiệp vụ |

## 63. Tổng kết: pipeline là một câu chuyện dữ liệu có kiểm chứng

Hợp thành nhiều phép biến đổi **không phải** xếp càng nhiều `.map`, `.filter`, `.flatMap` vào một biểu thức càng tốt. Mục tiêu là diễn đạt một câu chuyện dữ liệu:

```text
INPUT
  │
  ├── select valid / relevant items
  │
  ▼
  extract useful facts
  │
  ▼
  transform each fact without side effects
  │
  ▼
  combine with explicit aggregation laws
  │
  ▼
  sort/present with a stable contract
  │
  ▼
OUTPUT
```

Trong Java 17:

- `filter` **chọn** phần tử theo predicate.
- `map` **biến đổi** từng phần tử, giữ vị trí logic nếu materialize hoàn chỉnh.
- `flatMap` **mở** các nhóm và làm phẳng một tầng, có thể mất metadata.
- `collect`/`reduce` **gộp** dữ liệu theo phép toán đã chọn; cần lưu ý tính kết hợp, duplicate, overflow.
- `sorted` **đặt thứ tự**, nên có tie-break khi output cần xác định.
- `toList` **materialize** danh sách unmodifiable; Stream **lazy và single-use**.
- `Optional`, `Result` và Validation giúp làm rõ những trạng thái không có giá trị hoặc có lỗi, thay vì giấu chúng bằng null/sentinel.
- Dữ liệu bất biến, pure functions và tên helper rõ làm pipeline **dễ test theo từng stage**, còn I/O và transaction ở imperative shell.
- Tối ưu hóa bộ nhớ, parallelism và performance phải dựa trên workload/thử nghiệm, **không suy ra từ việc code trông functional**.

Luật Functor identity/composition, luật phân hoạch dữ liệu và các bài test output độc lập giúp kiểm tra refactor có giữ giá trị đúng hay không. Nhưng chúng không thay thế phân tích error policy, ordering, mutability hoặc tác dụng phụ.

**Câu hỏi kết thúc bài:** “Nếu một người khác mở code, họ có chỉ ra được dữ liệu đang ở kiểu nào sau mỗi bước, vì sao bước đó tồn tại, và hành vi nào sẽ xảy ra khi dữ liệu rỗng, lặp, sai hoặc vượt giới hạn không?” Nếu câu trả lời có và được hỗ trợ bằng những phép kiểm thử đúng, luồng xử lý của bạn đã đạt được điều quan trọng nhất: **đọc được, giải thích được và kiểm chứng được**.
