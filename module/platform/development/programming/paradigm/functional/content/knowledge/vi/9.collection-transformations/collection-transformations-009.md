# Nhóm, phân hoạch và lập chỉ mục theo khóa

Trong các phép biến đổi tập hợp, `map` tạo các giá trị mới, `filter` chọn phần tử, còn **grouping**, **partitioning** và **indexing** tổ chức lại cả tập theo một tiêu chí. Ví dụ một hệ thống bán hàng cần nhóm các đơn theo khách hàng, tách đơn ưu tiên khỏi đơn thường và tra cứu đơn bằng mã.

```text
Danh sách đầu vào:
O-100: khách C-A, ưu tiên
O-101: khách C-B, thường
O-102: khách C-A, thường

Nhóm theo khách:
C-A -> [O-100, O-102]
C-B -> [O-101]

Phân hoạch:
true  -> [O-100]
false -> [O-101, O-102]

Chỉ mục:
O-100 -> Order(...)
O-101 -> Order(...)
O-102 -> Order(...)
```

Ba cấu trúc không hoán đổi được cho nhau. Nếu dùng chỉ mục một-một ở nơi một khách có nhiều đơn, sẽ phải bỏ hoặc làm mất phần tử; nếu dùng nhóm một-nhiều cho định danh yêu cầu duy nhất, có thể che mất lỗi trùng khóa.

Bài thuộc chương **Biến đổi tập hợp** của module **FUNCTIONAL_PROGRAMMING**. Tư duy chính là mô tả phép biến đổi từ các giá trị đầu vào thành cấu trúc mới, giữ ranh giới dữ liệu bất biến, sử dụng hàm bậc cao và suy luận về tác dụng phụ. Các ví dụ dùng **Java 17+**, sau đó là chương trình thực hành và bài tập có đáp án.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt grouping, partitioning và indexing theo **quan hệ khóa – giá trị**.
2. Viết `groupingBy` với classifier thuần theo giá trị.
3. Viết `partitioningBy` và biết tại sao có luôn hai nhóm Boolean.
4. Xây chỉ mục khóa duy nhất bằng `toMap`/`toUnmodifiableMap`.
5. Nhận biết và xử lý khóa trùng theo chính sách nghiệp vụ, không âm thầm chọn bản ghi.
6. Tạo multimap, nhóm nhiều tầng và khóa tổng hợp dạng record.
7. Dùng downstream collectors để đếm, tổng hợp, chuyển giá trị và lọc bên trong nhóm.
8. Phân biệt filter trước khi nhóm với filtering downstream.
9. Đóng băng Map bên ngoài và List/Set bên trong đúng cách.
10. Xét `equals`, `hashCode`, `null`, thứ tự và khóa mutable.
11. Phân tích phép merge có tính kết hợp và điều kiện xử lý song song.
12. Xác định giới hạn bộ nhớ, chi phí xây index và stream single-use.
13. Kiểm soát overflow của tổng số nguyên và đơn vị tiền tệ.
14. Viết Java 17 hoàn chỉnh, kiểm thử JUnit 5 và các quy luật giá trị.

## 2. Ba kiểu quan hệ dữ liệu

Với tập hữu hạn \(X=[x_1,\ldots,x_n]\), cho classifier \(k:T\rightarrow K\).

**Grouping** tạo nhiều giá trị cho mỗi khóa:

\[
groupBy(k,X):Map<K,List<T>>.
\]

**Partitioning** dùng predicate \(p:T\rightarrow Boolean\) để chia thành hai nhóm:

\[
partition(p,X):Map<Boolean,List<T>>.
\]

**Indexing** dùng một định danh duy nhất \(id:T\rightarrow K\):

\[
indexBy(id,X):Map<K,T>.
\]

| Yêu cầu | Kết quả | Collector Java |
| --- | --- | --- |
| Một khách có nhiều đơn | `Map<String,List<Order>>` | `groupingBy` |
| Đơn ưu tiên hay không | `Map<Boolean,List<Order>>` | `partitioningBy` |
| Một mã đơn ra một đơn | `Map<String,Order>` | `toMap` |
| Mỗi tag chứa nhiều mã đơn | `Map<String,List<String>>` | `flatMap` + `groupingBy` |

**Phần tử lặp lại theo vị trí** vẫn được tính nếu đầu vào có duplicate occurrence; các collector này không tự làm `distinct`.

## 3. Từ vòng lặp mệnh lệnh sang grouping khai báo

Với `orders` là `List<Order>` và `Order` có accessor `customerId()`, cách tích lũy thủ công:

```java
Map<String, List<Order>> buckets = new HashMap<>();

for (Order order : orders) {
    buckets.computeIfAbsent(
        order.customerId(),
        unused -> new ArrayList<>()
    ).add(order);
}
```

Một cách khai báo:

```java
Map<String, List<Order>> buckets =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId
        ));
```

Collector có thể mutate Map/List **bên trong** để tích lũy; phong cách hàm không đòi máy ảo tuyệt đối không mutate biến local. Ranh giới quan trọng là không sửa source hoặc state dùng chung, không làm classifier có tác dụng phụ bất ngờ, và nếu API công bố dữ liệu bất biến thì phải snapshot kết quả.

## 4. `groupingBy` tạo nhóm theo khóa

```java
Map<String, List<Order>> byCustomer =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId
        ));
```

Ví dụ:

```text
C-A -> [O-100, O-102, O-105]
C-B -> [O-101, O-104]
C-C -> [O-103]
```

**Những gì collector không cam kết qua overload cơ bản:** không bảo đảm kiểu Map cụ thể, không tự sắp thứ tự khóa, không đóng băng Map hay List và không tự loại phần tử lặp.

Classifier `Order::customerId` là một **hàm bậc cao được truyền vào collector**, nhưng không phải mọi lambda đều thuần. Nếu classifier truy vấn DB hoặc đọc biến toàn cục thay đổi, kết quả có thể phụ thuộc môi trường và gặp chi phí I/O lớn.

`groupingBy` của Java từ chối classifier trả khóa `null`; nếu null có ý nghĩa miền, hãy mô hình hóa trạng thái thiếu bằng một **khóa cụ thể** đã được kiểm tra hoặc lọc theo chính sách trước.

## 5. Downstream quyết định kiểu giá trị mỗi nhóm

Thay vì mọi nhóm đều chứa `List<Order>`, ta dùng:

```java
Collectors.groupingBy(classifier, downstream)
```

Ví dụ đếm:

```java
Map<Status, Long> counts =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::status,
            Collectors.counting()
        ));
```

Ví dụ chỉ giữ ID:

```java
Map<Status, List<String>> ids =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::status,
            Collectors.mapping(
                Order::id,
                Collectors.toList()
            )
        ));
```

Nhờ `mapping` ở downstream, classifier vẫn truy cập được **toàn bộ Order**, còn các bucket chỉ giữ String. Nếu `map(Order::id)` trước grouping, thông tin status sẽ không còn để phân loại.

Trong ví dụ, `Status` và `Order` là các kiểu miền được định nghĩa trong chương trình Java hoàn chỉnh ở phần sau.

 
## 6. `partitioningBy`: hai bucket theo điều kiện

`partitioningBy` nhận một `Predicate<Order>`:

```java
Map<Boolean, List<Order>> byPriority =
    orders.stream()
        .collect(Collectors.partitioningBy(
            Order::priority
        ));
```

`byPriority.get(true)` là nhóm ưu tiên; `byPriority.get(false)` là nhóm thường. Với predicate có kết quả xác định cho mọi phần tử:

\[
|priority| + |ordinary| = |orders|.
\]

**Một occurrence chỉ thuộc đúng một phía.** Hai bản ghi bằng nội dung nhưng xuất hiện hai lần trong nguồn vẫn được phân loại hai lần.

**Điểm cần nhớ:** `partitioningBy` luôn trả Map có cả `true` và `false`, kể cả nguồn rỗng hoặc một nhóm không có phần tử.

```text
Input: []

partitioningBy(priority):
true  -> []
false -> []
```

Khác biệt này có ý nghĩa với API báo cáo bắt buộc hiển thị cả “đạt” và “không đạt”, ngay cả khi số lượng một phía bằng 0.

## 7. So sánh `partitioningBy` và `groupingBy` Boolean

Ta cũng có thể viết:

```java
Map<Boolean, List<Order>> grouped =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::priority
        ));
```

Nhưng nếu chỉ có một Order ưu tiên, `groupingBy` chỉ có khóa `true`, còn `partitioningBy` vẫn có khóa `false` trỏ tới bucket rỗng.

- Dùng **partitioning** khi cả hai mặt boolean là một phần contract.
- Dùng **grouping** khi tập khóa là các giá trị miền không giới hạn hai phía.
- Nếu có bốn loại phân khúc, hãy dùng enum/classifier thay vì nhiều predicate thiếu quy tắc ưu tiên.

Không giấu counter, random hay truy vấn DB trong predicate; việc phân hoạch không biến callback có hiệu ứng thành pure function.

## 8. `toMap`: lập chỉ mục một-một

```java
Map<String, Order> byId =
    orders.stream()
        .collect(Collectors.toMap(
            Order::id,
            Function.identity()
        ));
```

Mỗi Order được đặt vào Map theo `id`. Tra cứu:

```java
Order chosen = byId.get("O-100");
```

Overload hai mapper của `Collectors.toMap` **ném `IllegalStateException` nếu gặp khóa trùng**. Nếu ID phải duy nhất, đây là một tín hiệu **bảo vệ invariant**, không phải lỗi cần che bằng merge tùy ý.

Nếu muốn chỉ mục không sửa được qua Map API:

```java
Map<String, Order> unmodifiableIndex =
    orders.stream()
        .collect(Collectors.toUnmodifiableMap(
            Order::id,
            Function.identity()
        ));
```

`toUnmodifiableMap` không biến các giá trị Order mutable thành bất biến sâu và không bảo đảm iteration order. Trong lab, ta dùng record có thành phần được kiểm soát để có snapshot theo giá trị.

### Chi phí xây index

Dựng index cần duyệt nguồn và giữ các entry trên heap; khi dùng hash Map bình thường, việc tra cứu khóa ổn định có thể gần \(O(1)\) trung bình, không phải bảo đảm \(O(1)\) cho mọi trường hợp. Nếu chỉ tra một ID một lần trong danh sách nhỏ, một vòng lặp có thể đơn giản hơn.

## 9. Trùng khóa: lỗi, multimap hoặc merge?

Trùng khóa không phải luôn có cùng ý nghĩa:

1. **Vi phạm:** hai đơn độc lập có cùng ID, dù miền đòi uniqueness.
2. **Quan hệ hợp lệ:** một khách có nhiều đơn, cần `Map<Customer,List<Order>>`.
3. **Nhiều revision:** hai sự kiện cùng ID có thể thuộc hai phiên bản; cần chọn theo revision/sequence hợp lệ.

Ví dụ có merge:

```java
Map<String, Order> latest =
    events.stream()
        .collect(Collectors.toMap(
            Order::id,
            Function.identity(),
            (left, right) ->
                left.revision() >= right.revision()
                    ? left
                    : right
        ));
```

Đây là ví dụ *chưa giải quyết tốt* hai payload **cùng revision nhưng khác nội dung**: nhánh tie chọn `left`. Quy tắc production nên hoặc báo xung đột, hoặc có một tie-breaker được định nghĩa như một phần dữ liệu.

**Không dùng `(first, second) -> first` chỉ để dập lỗi duplicate** nếu bản thân duplicate là lỗi cần phát hiện.

## 10. Phép merge, tính kết hợp và gộp song song

Một phép merge phù hợp cho reduction/collector song song nên có tính kết hợp trên miền giá trị hợp lệ:

\[
merge(merge(a,b),c)=merge(a,merge(b,c)).
\]

Phép chọn revision lớn nhất có tính kết hợp khi revision là một thứ tự được định nghĩa rõ, với quy tắc tie không mâu thuẫn. Nếu tie có payload khác nhau, ném lỗi giúp tránh chọn một kết quả không có căn cứ.

Ngược lại, phép trừ không kết hợp:

\[
(10-5)-2=3,\qquad10-(5-2)=7.
\]

Không thể mặc định dùng phép trừ làm một phép merge an toàn trước mọi cách regrouping.

### Side effect trong merge

Không thực hiện audit, gửi email hoặc gọi database trong `(left,right) -> merged`. Collector có thể gọi merge khi xử lý collision và khi gộp trạng thái của các worker, với thứ tự/số lần gọi khác nhau. Các hiệu ứng bắt buộc cần tầng I/O và contract riêng.

## 11. Grouping là multimap một-nhiều

Một khách có thể có nhiều đơn:

```java
Map<String, List<Order>> byCustomer =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId
        ));
```

Kết quả là một **multimap** bằng `Map<K,List<V>>`, dù Java SE không có interface Multimap riêng.

Các cấu trúc bucket có ý nghĩa khác nhau:

- `List<V>` giữ từng occurrence và thứ tự theo hợp đồng nguồn/collector.
- `Set<V>` loại duplicate dựa trên `equals`/`hashCode`.
- `SortedSet<V>` sắp theo comparator và xét trùng theo comparator.

Nếu đang xử lý event log, hai event bằng payload vẫn có thể là hai occurrence hợp lệ. Không tùy tiện đổi List thành Set chỉ vì muốn ít phần tử hơn.

### Một Order có nhiều tag

Giả sử:

```text
O-100: [java, digital]
O-102: [java, export]

java    -> [O-100, O-102]
digital -> [O-100]
export  -> [O-102]
```

`groupingBy(Order::tags)` sẽ tạo **một Set tag làm khóa**, không tạo một khóa cho *mỗi tag*. Để lập chỉ mục nhiều-nhiều, cần phân rã Order thành các cặp `(tag, id)` qua `flatMap`, rồi grouping.

## 12. Khóa tổng hợp với record

Nếu muốn nhóm theo cả khu vực và trạng thái:

```java
record RegionStatus(String region, Status status) {}

Map<RegionStatus, List<Order>> grouped =
    orders.stream()
        .collect(Collectors.groupingBy(
            order -> new RegionStatus(
                order.region(),
                order.status()
            )
        ));
```

Record cung cấp equality/hash theo các component, phù hợp khi component có ngữ nghĩa giá trị ổn định.

Đừng vội ghép chuỗi bằng `region + "|" + status`: dữ liệu có thể chứa dấu phân tách, escaping không rõ, hoặc mất ý nghĩa tên/kiểu của từng thành phần.

## 13. Nhóm nhiều tầng bằng downstream grouping

```java
Map<String, Map<Status, List<Order>>> nested =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::region,
            Collectors.groupingBy(
                Order::status
            )
        ));
```

Cấu trúc mong đợi:

```text
"VN":
    PAID      -> [O-100]
    PENDING   -> [O-101, O-105]
    CANCELLED -> [O-103]

"SG":
    PAID      -> [O-102, O-104]
```

Khác với composite key:

| Hình dạng | Thuận lợi | Giới hạn |
| --- | --- | --- |
| `Map<RegionStatus,List<Order>>` | Tra trực tiếp cặp khóa | Không có hierarchy thể hiện sẵn |
| `Map<Region,Map<Status,List<Order>>>` | Báo cáo theo cấp khu vực rồi trạng thái | Cần kiểm tra thiếu khóa ở hai tầng |
| `List<GroupSummary>` | Xuất bảng/JSON, dễ sort | Có thể cần xây index riêng để tra cứu |

Không có một hình dạng tốt nhất cho mọi truy vấn. Hãy hỏi người sử dụng thực sự muốn tra theo cặp khóa, đọc báo cáo theo tầng hay xuất một danh sách tổng hợp.

## 14. Downstream counting, mapping và reducing

Đếm số đơn theo status:

```java
Map<Status, Long> counts =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::status,
            Collectors.counting()
        ));
```

Lấy ID thay vì toàn bộ Order:

```java
Map<Status, List<String>> ids =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::status,
            Collectors.mapping(
                Order::id,
                Collectors.toList()
            )
        ));
```

Tính tổng tiền theo region:

```java
Map<String, Long> totals =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::region,
            Collectors.reducing(
                0L,
                Order::amountCents,
                Math::addExact
            )
        ));
```

`Math.addExact` báo `ArithmeticException` khi tổng vượt miền `long`. Trong khi đó, `Collectors.summingLong` dùng số học `long` thông thường, có thể tràn im lặng. Với tiền tệ phải có đơn vị thống nhất, luật tỷ giá/rounding nếu cần, và chính sách overflow.

Nếu cần tổng vượt `long`, dùng `BigInteger` hoặc kiểu tiền tệ thích hợp. Không cộng các giá trị VND/USD chỉ bằng cách cộng hai `long` trước khi quy đổi.

 
## 15. Lọc trước khi nhóm khác filtering trong từng nhóm

Giả sử có khách hàng C-C chỉ có đơn CANCELLED.

**Lọc trước grouping:**

```java
Map<String, List<Order>> paidA =
    orders.stream()
        .filter(o -> o.status() == Status.PAID)
        .collect(Collectors.groupingBy(
            Order::customerId
        ));
```

Khách hàng không có đơn PAID **không xuất hiện** trong Map.

**Filtering downstream** (Java 9+):

```java
Map<String, List<Order>> paidB =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId,
            Collectors.filtering(
                o -> o.status() == Status.PAID,
                Collectors.toList()
            )
        ));
```

Với cách này, nhóm C-C vẫn có entry:

```text
paidA: không có khóa "C-C"
paidB: "C-C" -> []
```

Đó là khác biệt về **tập khóa** chứ không chỉ là tối ưu. Nếu báo cáo cần mọi khách đã từng có đơn, giữ bucket rỗng là hữu ích; nếu chỉ cần các khách có đơn thanh toán, lọc trước có thể rõ hơn.

### Không nhầm với partition

Filtering trả một nhóm con theo một khóa đã biết. Partitioning chia mỗi phần tử thành **hai nhóm boolean**. Hai thao tác giải quyết những câu hỏi khác nhau.

## 16. `flatMapping`: một phần tử đóng góp nhiều cặp khóa–giá trị

Một Order có nhiều tag; muốn lập chỉ mục tra theo **từng tag**, ta có thể chuyển:

```text
Order O-100: [java, digital]
       |
       +--> ("java", "O-100")
       +--> ("digital", "O-100")
```

Rồi grouping:

```java
Map<String, List<String>> idsByTag =
    orders.stream()
        .flatMap(order ->
            order.tags().stream()
                .map(tag -> Map.entry(
                    tag, order.id()
                ))
        )
        .collect(Collectors.groupingBy(
            Map.Entry::getKey,
            Collectors.mapping(
                Map.Entry::getValue,
                Collectors.toList()
            )
        ));
```

`Map.entry` không cho phép key/value null, phù hợp khi model Order đã kiểm tra chúng.

### Cùng ý tưởng với downstream `flatMapping`

Có thể giữ classifier theo một khóa đơn hàng, còn mỗi Order đóng góp nhiều giá trị bên trong bucket:

```java
Map<String, Set<String>> tagsByCustomer =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId,
            Collectors.flatMapping(
                order -> order.tags().stream(),
                Collectors.toSet()
            )
        ));
```

Đây là quan hệ **khách → tập tag**, khác với **tag → tập đơn**. Đọc kỹ hướng mũi tên của dữ liệu trước khi chọn dạng flatMap.

## 17. Key equality: `equals` và `hashCode` xác định việc nhóm

Hai key được coi là cùng nhóm dựa trên equality theo cấu trúc Map.

Ví dụ:

```java
record RegionStatus(String region, Status status) {}
```

Hai record với cùng region và status sẽ bằng nhau theo `equals`, và có hash phù hợp, nên vào cùng bucket nếu dùng hash Map.

### Một key mutable có thể phá chỉ mục

```java
final class MutableKey {
    String code;

    MutableKey(String code) {
        this.code = code;
    }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof MutableKey other
            && java.util.Objects.equals(
                code, other.code
            );
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hashCode(code);
    }
}
```

Nếu đặt một `MutableKey("A")` vào `HashMap` rồi đổi `code` thành `"B"`, hashCode có thể đổi; việc lookup sau đó có thể không thấy key ở bucket cũ. Vì vậy **khóa Map phải ổn định trong suốt vòng đời làm khóa**.

### Chuẩn hóa khóa là chính sách miền

`" C-A "` và `"C-A"` có thể được xem là cùng khách nếu contract định nghĩa trim khoảng trắng; tên hiển thị của người dùng có thể cần quy tắc Unicode/locale khác.

Hãy chuẩn hóa ở biên vào hoặc constructor của value object, không thay đổi key sau khi đã chèn vào Map. Không dùng `toLowerCase()` mặc định locale cho mã kỹ thuật nếu cần tính ổn định xuyên môi trường; có thể dùng `Locale.ROOT` khi chính sách phù hợp.

## 18. Dữ liệu thiếu và `null` phải được mô hình hóa rõ

Những API dễ vấp lỗi null:

- `Collectors.groupingBy` từ chối classifier trả `null`.
- `Collectors.toUnmodifiableMap` từ chối key hoặc value null.
- `Map.entry(k,v)` không chấp nhận null.
- `List.copyOf` và `Set.copyOf` không chấp nhận phần tử null.
- `Map.get(key) == null` thường không đủ phân biệt **khóa vắng mặt** với **khóa hiện diện có value null** ở Map cho phép null.

### Ba lựa chọn khi thiếu customerId

1. **Từ chối Order:** customer ID bắt buộc theo miền.
2. **Chọn khóa sentinel có tên rõ:** ví dụ enum `CustomerGroup.UNKNOWN`, nếu đó thật sự là một nhóm nghiệp vụ.
3. **Lọc bỏ bản ghi lỗi:** chỉ khi việc bỏ không gây mất dữ liệu trái yêu cầu; phải báo số lượng/chi tiết dòng bị bỏ nếu cần audit.

Không tự coi mọi `null` là chuỗi `"UNKNOWN"`; nó có thể gom nhiều lỗi chất lượng dữ liệu thành một nhóm không phân biệt được nguyên nhân.

### Key missing khác bucket empty

- `map.containsKey(k)` trả false: không có khóa.
- `map.containsKey(k)` trả true với `map.get(k).isEmpty()`: có khóa nhưng bucket rỗng.

Điều này đặc biệt quan trọng với filtering downstream và partitioning.

## 19. Bất biến nông: outer Map và inner bucket là hai lớp

Một kết quả group mặc định thường có thể sửa:

```java
Map<String, List<Order>> grouped =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId
        ));
```

Nếu chỉ làm:

```java
Map<String, List<Order>> outer =
    Map.copyOf(grouped);
```

caller không thể `outer.put(...)`, nhưng có thể vẫn sửa `outer.get("C-A").add(...)` nếu List bên trong còn mutable.

### Đóng băng cả hai lớp

```java
Map<String, List<Order>> frozenBuckets =
    grouped.entrySet().stream()
        .collect(Collectors.toUnmodifiableMap(
            Map.Entry::getKey,
            e -> List.copyOf(e.getValue())
        ));
```

Cách trên đóng băng Map và từng List, nhưng không bảo đảm thứ tự iteration Map.

### Nếu muốn giữ iteration order của nhóm

Sử dụng Map riêng được xây cục bộ, rồi bọc:

```java
Map<String, List<Order>> copy =
    new LinkedHashMap<>();

grouped.forEach((key, bucket) ->
    copy.put(key, List.copyOf(bucket))
);

Map<String, List<Order>> snapshot =
    Collections.unmodifiableMap(copy);
```

Để giữ **thứ tự xuất hiện của khóa**, nguồn `grouped` cũng cần có một thứ tự xác định (ví dụ được tạo bằng supplier `LinkedHashMap::new`). `Collections.unmodifiableMap` là **view** không sửa được; cách này an toàn ở boundary khi `copy` chỉ là biến cục bộ **không bị tiết lộ hay sửa ở nơi khác**.

### Và các element?

Nếu Order là JavaBean mutable, `List.copyOf` không clone Order. Bảo đảm deep immutability cần value model cho phần tử, hoặc một chính sách snapshot dữ liệu con tương ứng.

## 20. Snapshot đầu vào và tính nhất quán

Một hàm grouping trông có vẻ thuần:

```java
Map<String, List<Order>> groupOrders(
        List<Order> orders) {
    return orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId
        ));
}
```

Nhưng nếu `orders` là List mutable mà thread khác đang sửa, Stream có thể thấy thay đổi giữa traversal, ném `ConcurrentModificationException` trong vài trường hợp hoặc tạo snapshot thiếu nhất quán. Đây **không phải cơ chế transaction**.

### Tách shell và pure core

```text
[R] đọc Orders tại ranh giới nhất quán
           |
           v
[V] List<OrderValue> snapshot
           |
           v
[P] grouping / partitioning / indexing
           |
           v
[V] immutable summary / index
           |
           v
[W] lưu hoặc phát báo cáo (nếu cần)
```

Một `List.copyOf(source)` chỉ copy **cấu trúc List** ở một thời điểm đọc; nếu nguồn đồng thời bị sửa mà không có cơ chế phối hợp, không thể tự tuyên bố snapshot nhất quán. Có thể cần transaction, lock được tuân thủ hoặc API snapshot chuyên biệt.

## 21. Encounter order và iteration order là hai chuyện

**Encounter order** là thứ tự phần tử của nguồn và pipeline khi stream có thứ tự, chẳng hạn `List.stream()` tuần tự.

**Iteration order của Map** là thứ tự duyệt các entry sau khi grouping.

Hai khái niệm này khác nhau:

- `ArrayList` tạo ordered stream theo thứ tự phần tử.
- `groupingBy` mặc định không cam kết thứ tự keys.
- Các bucket dùng `toList()` trên stream tuần tự ordered thường giữ thứ tự các occurrence được thêm vào.
- `HashMap` không nên được dùng để suy ra thứ tự báo cáo.
- `LinkedHashMap` có thể giữ thứ tự **khóa xuất hiện lần đầu** nếu được cấp làm map factory.
- `TreeMap` sắp khóa theo comparator, có chi phí khác với hash Map.

### Chọn LinkedHashMap

```java
Map<String, List<Order>> groups =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId,
            LinkedHashMap::new,
            Collectors.toList()
        ));
```

### Chọn TreeMap

```java
Map<String, List<Order>> groups =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId,
            TreeMap::new,
            Collectors.toList()
        ));
```

`TreeMap` cần key có thứ tự tự nhiên hoặc comparator. Với một loại composite key không triển khai Comparable, phải cung cấp comparator phù hợp.

## 22. Thứ tự phần tử trong bucket phải nêu rõ

Giả sử nhiều Order cùng customer. Hai yêu cầu khác nhau:

1. Giữ đúng **thứ tự encounter** trong input.
2. Sắp theo **timestamp** hoặc **id**.

Cách an toàn là nói rõ yêu cầu và sắp bucket nếu cần:

```java
List<Order> sorted =
    grouped.getOrDefault("C-A", List.of())
        .stream()
        .sorted(Comparator.comparing(Order::id))
        .toList();
```

`Stream.toList()` (Java 16+) trả List không thể sửa qua API List. Đừng mặc định mọi overload `Collectors.toList()` hoặc mọi collector song song có cùng hợp đồng bất biến/thứ tự.

Một vấn đề liên quan: **thứ tự keys** và **thứ tự phần tử của mỗi bucket** có thể phải được kiểm soát **độc lập**. Sắp outer Map không tự sắp các List bên trong.

## 23. `groupingByConcurrent` và đánh đổi thứ tự

Java hỗ trợ:

```java
ConcurrentMap<String, List<Order>> grouped =
    orders.parallelStream()
        .collect(Collectors.groupingByConcurrent(
            Order::customerId
        ));
```

Collector concurrent có thể cải thiện throughput với workload thích hợp, nhưng không cam kết **encounter order của các phần tử trong bucket** như một phép nhóm tuần tự có thứ tự.

### Đừng suy rằng mọi dữ liệu đều thread-safe vì Map concurrent

Khi collector đang thực thi, nó quản lý accumulator theo contract của mình. Nhưng sau khi thu được Map, **không nên cho nhiều thread sửa các List giá trị một cách tự do** chỉ vì outer type là `ConcurrentMap`.

Tương tự, việc collector sử dụng concurrent map **không làm classifier hoặc downstream callback stateful trở nên an toàn**.

### Khi nào đáng thử?

- Nhiều phần tử độc lập, classifier thuần và chi phí xử lý đủ lớn.
- Cardinality phân bố hợp lý, ít tranh chấp vào một số ít key nóng.
- Không cần encounter order trong bucket, hoặc có bước sort rõ sau đó.
- Profiling cho thấy lợi ích sau khi xét overhead chia/gộp, synchronization và GC.

## 24. `parallelStream` không tự làm grouping nhanh hơn

Phép grouping thông thường có thể cần **merge các Map trung gian**, đặc biệt khi có nhiều key. Điều đó có thể tốn chi phí đáng kể.

Số lượng core lớn không bảo đảm tốc độ tăng tương ứng vì:

- Đầu vào quá nhỏ, overhead chia/gộp lấn át tính toán.
- Mọi phần tử dồn vào cùng một key, contention lớn.
- Classifier chậm do I/O hoặc shared lock.
- Accumulator tạo nhiều List/Map tạm.
- Cache miss/GC và memory bandwidth trở thành bottleneck.
- Kết quả cần thứ tự tuyệt đối, khiến phải xử lý/sắp lại.

Trong tác vụ cần output nhất quán, **độ đúng trước, đo sau**. Dùng JMH hoặc profiling phù hợp nếu performance có ý nghĩa; không đổi semantics chỉ để bật `.parallel()`.

## 25. Tính kết hợp, identity và phép tổng

Với một phép reduce cần chia nhỏ dữ liệu, toán tử gộp nên có phần tử đơn vị và tính kết hợp trên miền tương ứng.

Ví dụ phép cộng số nguyên toán học:

\[
(a+b)+c=a+(b+c),\qquad a+0=a.
\]

Nhưng Java `long` có miền hữu hạn:

- `+` có thể overflow im lặng.
- `Math.addExact` ném exception khi phép cộng trung gian vượt miền.
- Đầu vào tiền **không âm** giúp việc vượt giới hạn tổng dễ phát hiện theo mọi cách chia nhóm.
- Với số âm/dương trộn lẫn, một thứ tự gộp có thể gây overflow trung gian còn thứ tự khác không; cần cân nhắc contract khi so sánh hành vi exception.
- `double` không kết hợp bit-for-bit do rounding.

### Khi cần đúng tuyệt đối

Có thể dùng `BigInteger` hoặc `BigDecimal` với chính sách rounding/scale được xác định. Trong tài liệu học tập dùng `long amountCents` không âm với `Math.addExact` để không làm sai số tiền âm thầm.

## 26. Cardinality, bộ nhớ và thời gian

Với n phần tử, k khóa phân biệt:

| Tác vụ | Thời gian điển hình | Bộ nhớ kết quả |
| --- | --- | --- |
| Grouping hash-based | Khoảng \(O(n)\) kỳ vọng | \(O(n+k)\) tham chiếu/entry |
| Partitioning | \(O(n)\) | \(O(n)\) cho các bucket |
| Indexing hash-based | Khoảng \(O(n)\) kỳ vọng | \(O(k)\), khi key duy nhất k=n |
| Lookup Map hash-based | Gần \(O(1)\) trung bình | Không thêm chỉ mục |
| Grouping TreeMap | \(O(n\log k)\) điển hình | \(O(n+k)\) |
| Sort mỗi bucket | Tùy \(\sum_i n_i\log n_i\) | Tùy cách sort |

Đây là ước lượng thuật toán, không phải benchmark của JVM.

### Cardinality quá lớn

Nhóm theo requestId duy nhất cho hàng triệu request có thể tạo gần một triệu bucket; đó không phải aggregation hữu ích nếu mục đích là tính một số tổng quan. Chọn đúng khóa và mức chi tiết (ngày, trạng thái, region...) để tránh giữ cấu trúc khổng lồ vô ích.

### Stream grouping là terminal operation

`collect(groupingBy(...))` phải đi hết nguồn hữu hạn để xây kết quả đầy đủ. Nó không phải một **lazy Map** tự tính bucket khi được hỏi. Dù các bước `map`/`filter` trung gian của Stream là lazy, `collect` là terminal và thường cấp phát toàn bộ cấu trúc kết quả.

Với nguồn vô hạn, grouping toàn phần không kết thúc. Với dữ liệu lớn hoặc luồng sự kiện dài hạn, cân nhắc **windowing, incremental aggregation, streaming database, bounded state** và chính sách lưu trữ.

## 27. Stream một lần và các điểm có thể sai khi tái sử dụng

Trong Java, một Stream **không thể được chạy terminal nhiều lần**:

```java
Stream<Order> stream = orders.stream();

Map<String, List<Order>> groups =
    stream.collect(Collectors.groupingBy(
        Order::customerId
    ));

// Không hợp lệ: stream đã tiêu thụ.
// long count = stream.count();
```

Muốn nhiều phép tính độc lập, tạo Stream mới từ **nguồn có thể đọc lại**:

```java
long count = orders.stream().count();

Map<String, List<Order>> groups =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId
        ));
```

Nếu nguồn thật sự chỉ đọc được một lần, cần chọn một collector tổng hợp nhiều chỉ số trong một lượt, hoặc thiết kế pipeline khác. `Collectors.teeing` (Java 12+) có thể tính hai downstream collector trong một lượt, nhưng không thay thế giải pháp bộ nhớ/IO khi dữ liệu không hữu hạn.

## 28. `collectingAndThen` đóng băng bucket ngay khi thu thập

```java
Map<String, List<Order>> grouped =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId,
            LinkedHashMap::new,
            Collectors.collectingAndThen(
                Collectors.toList(),
                List::copyOf
            )
        ));
```

Các bucket List đã unmodifiable, **nhưng outer LinkedHashMap vẫn mutable**.

Nếu Map là local không có alias bên ngoài:

```java
Map<String, List<Order>> result =
    Collections.unmodifiableMap(grouped);
```

thì caller không sửa được các bucket hay outer Map qua API, và thứ tự key được giữ theo LinkedHashMap. Điều kiện: `grouped` không được tiết lộ cho nơi khác trước khi bọc, và phần tử `Order` phải immutable theo contract.

### Một lựa chọn khác

```java
Map<String, List<Order>> result = Map.copyOf(grouped);
```

`Map.copyOf` không giữ cam kết iteration order. Cách nào đúng phụ thuộc yêu cầu **unmodifiable** hay còn yêu cầu **hiển thị theo thứ tự key**.

## 29. Phân hoạch và snapshot bất biến

```java
Map<Boolean, List<Order>> partitions =
    orders.stream()
        .collect(Collectors.partitioningBy(
            Order::priority,
            Collectors.collectingAndThen(
                Collectors.toList(),
                List::copyOf
            )
        ));

Map<Boolean, List<Order>> immutable =
    Map.copyOf(partitions);
```

Kết quả có cả hai khóa với các List đã đóng băng, sau đó đóng băng outer Map.

**Chú ý:** `Map.copyOf` không cam kết duy trì thứ tự duyệt entry, nhưng với chỉ hai khóa Boolean điều này thường không nên là contract; hãy truy cập bằng `get(true)` và `get(false)`.

### Cần giữ bản nguồn cũ?

Nếu `orders` là một `List<Order>` được tạo từ các Order value object bất biến, grouped/partitioned/indexed có thể giữ reference tới Order mà không cần clone. Structural sharing ở đây làm giảm sao chép dữ liệu; an toàn phụ thuộc **Order và các thành phần con** cũng bất biến theo nghĩa sử dụng.

 
## 30. Chuẩn bị bài lab: dữ liệu và invariant

Chương trình Java 17 ở các phần tiếp theo dùng một tập đơn hàng gồm sáu bản ghi.

| ID | Khách | Khu vực | Trạng thái | Số tiền (cent) | Ưu tiên | Tag |
| --- | --- | --- | --- | ---: | --- | --- |
| O-100 | C-A | VN | PAID | 12.000 | Có | java, digital |
| O-101 | C-B | VN | PENDING | 8.000 | Không | paper |
| O-102 | C-A | SG | PAID | 25.000 | Không | java, export |
| O-103 | C-C | VN | CANCELLED | 5.000 | Không | paper, gift |
| O-104 | C-B | SG | PAID | 16.000 | Có | digital, gift |
| O-105 | C-A | VN | PENDING | 9.000 | Có | java |

Tất cả bản ghi ban đầu có `revision=1`.

### Invariant miền

- `id`, `customerId` và `region` không null/trống, được trim ở constructor.
- `status` không null và là một giá trị enum hợp lệ.
- `amountCents` không âm; ví dụ không cộng tiền khác đơn vị.
- `revision >= 0` và tăng khi một bản ghi được cập nhật.
- `tags` là Set snapshot bất biến của String, không chứa null/tag trống.
- ID ban đầu là duy nhất. **Dòng cập nhật** có thể lặp ID vì đại diện revision khác.
- Không truy cập DB, clock hoặc state global trong các phép grouping/indexing.
- Mọi kết quả xuất ra qua public API của lab được đóng băng theo hợp đồng cần thiết.

### Đầu ra cần thử

- `byCustomer.get("C-A")` có ba đơn: O-100, O-102, O-105.
- `priority.get(true)` chứa O-100, O-104, O-105.
- Tổng theo khách C-A là 46.000 cent.
- Số đơn theo PAID/PENDING/CANCELLED là 3/2/1.
- Tổng **đã thanh toán** tại SG là 41.000 cent; VN là 12.000 cent.
- `idsByTag.get("java")` là [O-100, O-102, O-105].
- Khách C-C vẫn có key trong group downstream PAID, nhưng bucket rỗng.
- Chỉ mục latest chọn revision 2 của O-101 khi có một sự kiện cập nhật.

## 31. Phân loại đầu ra theo hợp đồng

Trong lab, ta chủ động chọn:

| Hàm | Loại quan hệ | Cấu trúc kết quả |
| --- | --- | --- |
| `byCustomer` | 1 khách → nhiều đơn | `Map<String,List<Order>>` |
| `partitionPriority` | True/false → nhiều đơn | `Map<Boolean,List<Order>>` |
| `indexUnique` | 1 ID → 1 Order | `Map<String,Order>` |
| `latestById` | 1 ID → bản ghi có revision lớn nhất | `Map<String,Order>` |
| `countByStatus` | 1 status → 1 count | `Map<Status,Long>` |
| `paidTotalByRegion` | 1 region → 1 tổng | `Map<String,Long>` |
| `countByRegionStatus` | 1 composite key → count | `Map<RegionStatus,Long>` |
| `paidIdsKeepCustomers` | 1 khách → 0..n paid IDs | `Map<String,List<String>>` |
| `idsByTag` | 1 tag → nhiều ID | `Map<String,List<String>>` |
| `totalByCustomer` | 1 khách → 1 tổng | `Map<String,Long>` |

Việc đặt tên method bằng domain language làm code dễ hiểu hơn so với để caller tự viết tùy tiện các collector thiếu chính sách null/duplicate/immutability.

## 32. Chương trình hoàn chỉnh: `GroupingPartitionIndexLab.java`

Tạo file `GroupingPartitionIndexLab.java` trong dự án Java 17+ và dùng nội dung sau.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

public class GroupingPartitionIndexLab {

    enum Status {
        PAID, PENDING, CANCELLED
    }

    record Order(
            String id,
            String customerId,
            String region,
            Status status,
            long amountCents,
            boolean priority,
            long revision,
            Set<String> tags) {

        Order {
            id = requiredText(id, "id");
            customerId = requiredText(
                customerId, "customerId"
            );
            region = requiredText(region, "region");

            Objects.requireNonNull(status, "status");

            if (amountCents < 0L || revision < 0L) {
                throw new IllegalArgumentException(
                    "Negative amount or revision"
                );
            }

            tags = Set.copyOf(
                Objects.requireNonNull(tags, "tags")
            );

            for (String tag : tags) {
                if (tag.isBlank()) {
                    throw new IllegalArgumentException(
                        "Blank tag"
                    );
                }
            }
        }

        Order withRevision(
                Status nextStatus,
                long nextAmountCents,
                long nextRevision) {

            return new Order(
                id,
                customerId,
                region,
                nextStatus,
                nextAmountCents,
                priority,
                nextRevision,
                tags
            );
        }
    }

    record RegionStatus(
            String region,
            Status status) {

        RegionStatus {
            region = requiredText(region, "region");
            Objects.requireNonNull(status, "status");
        }
    }

    static String requiredText(
            String value,
            String field) {

        String normalized =
            Objects.requireNonNull(value, field)
                .strip();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(
                "Blank " + field
            );
        }

        return normalized;
    }

    // ===== Dữ liệu mẫu không bị mutate =====

    static List<Order> sampleOrders() {
        return List.of(
            new Order(
                "O-100", "C-A", "VN",
                Status.PAID, 12_000L,
                true, 1L,
                Set.of("java", "digital")
            ),
            new Order(
                "O-101", "C-B", "VN",
                Status.PENDING, 8_000L,
                false, 1L,
                Set.of("paper")
            ),
            new Order(
                "O-102", "C-A", "SG",
                Status.PAID, 25_000L,
                false, 1L,
                Set.of("java", "export")
            ),
            new Order(
                "O-103", "C-C", "VN",
                Status.CANCELLED, 5_000L,
                false, 1L,
                Set.of("paper", "gift")
            ),
            new Order(
                "O-104", "C-B", "SG",
                Status.PAID, 16_000L,
                true, 1L,
                Set.of("digital", "gift")
            ),
            new Order(
                "O-105", "C-A", "VN",
                Status.PENDING, 9_000L,
                true, 1L,
                Set.of("java")
            )
        );
    }

    // ===== Grouping 1:N theo khách =====

    static Map<String, List<Order>> byCustomer(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<String, List<Order>> buckets =
            orders.stream()
                .collect(Collectors.groupingBy(
                    Order::customerId,
                    LinkedHashMap::new,
                    Collectors.collectingAndThen(
                        Collectors.toList(),
                        List::copyOf
                    )
                ));

        // buckets chỉ là biến local không bị leak.
        return Collections.unmodifiableMap(buckets);
    }

    // ===== Partitioning theo ưu tiên =====

    static Map<Boolean, List<Order>> partitionPriority(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<Boolean, List<Order>> buckets =
            orders.stream()
                .collect(Collectors.partitioningBy(
                    Order::priority,
                    Collectors.collectingAndThen(
                        Collectors.toList(),
                        List::copyOf
                    )
                ));

        return Map.copyOf(buckets);
    }

    // ===== Index 1:1. Duplicate ID là lỗi =====

    static Map<String, Order> indexUnique(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        return orders.stream()
            .collect(Collectors.toUnmodifiableMap(
                Order::id,
                Function.identity()
            ));
    }

    // ===== Merge revision với tie conflict =====

    static Order chooseLatest(Order left, Order right) {
        if (!left.id().equals(right.id())) {
            throw new IllegalArgumentException(
                "Cannot merge distinct IDs"
            );
        }

        if (left.revision() == right.revision()) {
            if (!left.equals(right)) {
                throw new IllegalStateException(
                    "Conflicting same revision: "
                    + left.id()
                );
            }
            return left;
        }

        return left.revision() > right.revision()
            ? left
            : right;
    }

    static Map<String, Order> latestById(
            List<Order> events) {

        Objects.requireNonNull(events, "events");

        return events.stream()
            .collect(Collectors.toUnmodifiableMap(
                Order::id,
                Function.identity(),
                GroupingPartitionIndexLab::chooseLatest
            ));
    }

    // ===== Đếm status, có đủ enum keys =====

    static Map<Status, Long> countByStatus(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<Status, Long> sparse =
            orders.stream()
                .collect(Collectors.groupingBy(
                    Order::status,
                    () -> new EnumMap<>(Status.class),
                    Collectors.counting()
                ));

        EnumMap<Status, Long> complete =
            new EnumMap<>(Status.class);

        for (Status status : Status.values()) {
            complete.put(
                status,
                sparse.getOrDefault(status, 0L)
            );
        }

        return Collections.unmodifiableMap(complete);
    }

    // ===== Tổng các đơn PAID theo khu vực =====

    static Map<String, Long> paidTotalByRegion(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<String, Long> totals =
            orders.stream()
                .filter(o -> o.status() == Status.PAID)
                .collect(Collectors.groupingBy(
                    Order::region,
                    TreeMap::new,
                    Collectors.reducing(
                        0L,
                        Order::amountCents,
                        Math::addExact
                    )
                ));

        return Collections.unmodifiableMap(totals);
    }

    // ===== Nhóm theo composite record key =====

    static Map<RegionStatus, Long> countByRegionStatus(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<RegionStatus, Long> counts =
            orders.stream()
                .collect(Collectors.groupingBy(
                    o -> new RegionStatus(
                        o.region(), o.status()
                    ),
                    Collectors.counting()
                ));

        return Map.copyOf(counts);
    }

    // ===== Filtering downstream giữ mọi customer key =====

    static Map<String, List<String>>
            paidIdsKeepCustomers(List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<String, List<String>> buckets =
            orders.stream()
                .collect(Collectors.groupingBy(
                    Order::customerId,
                    LinkedHashMap::new,
                    Collectors.filtering(
                        o -> o.status() == Status.PAID,
                        Collectors.mapping(
                            Order::id,
                            Collectors.collectingAndThen(
                                Collectors.toList(),
                                List::copyOf
                            )
                        )
                    )
                ));

        return Collections.unmodifiableMap(buckets);
    }

    // ===== Multimap theo từng tag =====

    static Map<String, List<String>> idsByTag(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<String, List<String>> buckets =
            orders.stream()
                .flatMap(order ->
                    order.tags().stream()
                        .map(tag -> Map.entry(
                            tag, order.id()
                        ))
                )
                .collect(Collectors.groupingBy(
                    Map.Entry::getKey,
                    TreeMap::new,
                    Collectors.mapping(
                        Map.Entry::getValue,
                        Collectors.collectingAndThen(
                            Collectors.toList(),
                            List::copyOf
                        )
                    )
                ));

        return Collections.unmodifiableMap(buckets);
    }

    // ===== Tổng tất cả trạng thái theo khách =====

    static Map<String, Long> totalByCustomer(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<String, Long> totals =
            orders.stream()
                .collect(Collectors.groupingBy(
                    Order::customerId,
                    TreeMap::new,
                    Collectors.reducing(
                        0L,
                        Order::amountCents,
                        Math::addExact
                    )
                ));

        return Collections.unmodifiableMap(totals);
    }

    static List<Order> sampleEventsWithUpdate() {
        List<Order> originals = sampleOrders();

        Order updated = originals.get(1)
            .withRevision(
                Status.PAID,
                9_500L,
                2L
            );

        ArrayList<Order> events =
            new ArrayList<>(originals);

        events.add(updated);

        return List.copyOf(events);
    }

    // ===== Thực hành =====

    public static void main(String[] args) {
        List<Order> orders = sampleOrders();

        Map<String, List<Order>> customers =
            byCustomer(orders);

        System.out.println(customers.keySet());
        // [C-A, C-B, C-C]

        System.out.println(
            customers.get("C-A").stream()
                .map(Order::id)
                .toList()
        );
        // [O-100, O-102, O-105]

        Map<Boolean, List<Order>> priorities =
            partitionPriority(orders);

        System.out.println(
            priorities.get(true).stream()
                .map(Order::id)
                .toList()
        );
        // [O-100, O-104, O-105]

        System.out.println(
            indexUnique(orders).get("O-102")
                .amountCents()
        );
        // 25000

        System.out.println(
            countByStatus(orders).get(Status.PAID)
        );
        // 3

        System.out.println(
            countByStatus(orders).get(Status.PENDING)
        );
        // 2

        System.out.println(
            paidTotalByRegion(orders).get("SG")
        );
        // 41000

        System.out.println(
            paidTotalByRegion(orders).get("VN")
        );
        // 12000

        System.out.println(
            countByRegionStatus(orders).get(
                new RegionStatus(
                    "VN", Status.PENDING
                )
            )
        );
        // 2

        System.out.println(
            paidIdsKeepCustomers(orders).get("C-C")
        );
        // []

        System.out.println(idsByTag(orders).get("java"));
        // [O-100, O-102, O-105]

        System.out.println(
            totalByCustomer(orders).get("C-A")
        );
        // 46000

        Order latest =
            latestById(sampleEventsWithUpdate())
                .get("O-101");

        System.out.println(latest.revision());
        // 2

        System.out.println(latest.amountCents());
        // 9500

        // Nguồn nguyên trạng, không mutate Order cũ.
        System.out.println(orders.get(1).amountCents());
        // 8000
    }
}
```

### Những điều chương trình minh họa

- `byCustomer` tạo bucket theo thứ tự xuất hiện đầu tiên của khóa trong stream tuần tự ordered bằng `LinkedHashMap`, đồng thời trả outer Map/bucket List không sửa được.
- `partitionPriority` có cả hai phía với List được đóng băng.
- `indexUnique` từ chối duplicate ID, không mặc định first-wins/last-wins.
- `latestById` dùng revision và phát hiện xung đột **khi merge trực tiếp hai bản ghi cùng revision** nhưng payload khác nhau.
- `countByStatus` thêm entry 0 cho các trạng thái vắng mặt, dùng `EnumMap`.
- `paidTotalByRegion` chỉ tổng hợp PAID, dùng `Math.addExact` để phát hiện overflow và `TreeMap` để giữ thứ tự region.
- `countByRegionStatus` dùng composite record key, không ghép chuỗi.
- `paidIdsKeepCustomers` tạo bucket rỗng cho khách chỉ có đơn CANCELLED.
- `idsByTag` minh họa index nhiều-nhiều với các cặp `(tag,id)` thay vì khóa Set tag.
- `totalByCustomer` tính tổng theo tất cả trạng thái vì đó là cách hàm được đặt tên; nếu muốn **doanh thu thực**, phải lọc PAID hoặc dùng định nghĩa kế toán chính xác hơn.

## 33. Giới hạn của chính sách latest trong một lượt collect

`chooseLatest` phát hiện xung đột khi **đúng hai bản ghi cùng ID và revision** được merge với nhau. Nhưng một lượt `toUnmodifiableMap` chỉ giữ ứng viên revision cao nhất trong quá trình gộp.

Ví dụ lịch sử gồm:

```text
O-1 rev=1 payload=A
O-1 rev=1 payload=B (xung đột)
O-1 rev=2 payload=C
```

Tùy thứ tự gộp, rev=2 có thể thắng sớm, khiến hai bản ghi rev=1 **không bao giờ được so trực tiếp**. Vì vậy **không được quảng bá `latestById` là bộ kiểm tra mọi xung đột ở lịch sử**.

Nếu cần xác minh từng revision trong event sourcing:

1. Group/validate theo **composite key (id,revision)** trước.
2. Báo xung đột khi cùng cặp key nhưng payload khác.
3. Chỉ sau khi có tập version hợp lệ mới lấy revision lớn nhất mỗi ID.
4. Xác nhận revision/sequence có ngữ nghĩa rõ giữa các nguồn và clock.

Đây là một khác biệt quan trọng giữa **chọn trạng thái hiện hành** và **kiểm toán tính nhất quán của toàn bộ lịch sử**.

## 34. Đối chiếu kết quả bằng tay

### Đếm status

| Trạng thái | Các đơn | Số lượng |
| --- | --- | ---: |
| PAID | O-100, O-102, O-104 | 3 |
| PENDING | O-101, O-105 | 2 |
| CANCELLED | O-103 | 1 |

Tổng số occurrence là \(3+2+1=6\).

### Tổng tiền khách hàng

| Khách | Phép cộng | Tổng cent |
| --- | --- | ---: |
| C-A | 12.000 + 25.000 + 9.000 | 46.000 |
| C-B | 8.000 + 16.000 | 24.000 |
| C-C | 5.000 | 5.000 |

Cộng tất cả trạng thái: \(46\,000+24\,000+5\,000=75\,000\). Đó không nhất thiết là “doanh thu” vì bao gồm PENDING và CANCELLED.

### Tổng PAID theo region

| Khu vực | Các đơn đã trả | Tổng cent |
| --- | --- | ---: |
| VN | O-100 | 12.000 |
| SG | O-102, O-104 | 41.000 |

Tổng PAID là \(53\,000\) cent.

### Số đơn VN + PENDING

Cặp key `RegionStatus("VN",PENDING)` ứng với O-101 và O-105, nên count bằng **2**.

### Chỉ mục tag

- `java`: O-100, O-102, O-105.
- `digital`: O-100, O-104.
- `paper`: O-101, O-103.
- `gift`: O-103, O-104.
- `export`: O-102.

Tổng số cặp `(tag,order)` là **10**, lớn hơn số đơn (6) vì một đơn có thể có nhiều tag. Đây là đặc điểm của quan hệ nhiều-nhiều, **không phải lỗi duplicate Order**.

 
## 35. Bộ kiểm thử JUnit 5

JUnit 5 là thư viện kiểm thử ngoài Java SE. File `GroupingPartitionIndexLabTest.java` dưới đây giả định **cùng package** với class lab để truy cập các nested types/methods package-private.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

class GroupingPartitionIndexLabTest {

    private final List<GroupingPartitionIndexLab.Order>
        orders = GroupingPartitionIndexLab.sampleOrders();

    @Test
    void groupingKeepsAllCustomerOccurrences() {
        var groups =
            GroupingPartitionIndexLab.byCustomer(orders);

        assertEquals(
            List.of("C-A", "C-B", "C-C"),
            List.copyOf(groups.keySet())
        );

        assertEquals(
            List.of("O-100", "O-102", "O-105"),
            groups.get("C-A").stream()
                .map(GroupingPartitionIndexLab.Order::id)
                .toList()
        );

        long totalOccurrences =
            groups.values().stream()
                .mapToLong(List::size)
                .sum();

        assertEquals(orders.size(), totalOccurrences);
    }

    @Test
    void bothOuterMapAndBucketAreUnmodifiable() {
        var groups =
            GroupingPartitionIndexLab.byCustomer(orders);

        assertThrows(
            UnsupportedOperationException.class,
            () -> groups.put("C-X", List.of())
        );

        assertThrows(
            UnsupportedOperationException.class,
            () -> groups.get("C-A").clear()
        );
    }

    @Test
    void partitionHasBothSidesAndNoMissingOrders() {
        var partitions =
            GroupingPartitionIndexLab
                .partitionPriority(orders);

        assertEquals(
            Set.of(true, false),
            partitions.keySet()
        );

        assertEquals(3, partitions.get(true).size());
        assertEquals(3, partitions.get(false).size());

        assertEquals(
            List.of("O-100", "O-104", "O-105"),
            partitions.get(true).stream()
                .map(GroupingPartitionIndexLab.Order::id)
                .toList()
        );

        assertEquals(
            orders.size(),
            partitions.get(true).size()
                + partitions.get(false).size()
        );
    }

    @Test
    void emptyPartitionStillContainsTwoKeys() {
        var empty =
            GroupingPartitionIndexLab.partitionPriority(
                List.of()
            );

        assertEquals(
            Set.of(true, false),
            empty.keySet()
        );

        assertEquals(List.of(), empty.get(true));
        assertEquals(List.of(), empty.get(false));
    }

    @Test
    void uniqueIndexHasOneEntryPerOrder() {
        var index =
            GroupingPartitionIndexLab.indexUnique(orders);

        assertEquals(orders.size(), index.size());
        assertEquals(
            25_000L,
            index.get("O-102").amountCents()
        );
    }

    @Test
    void duplicateIdIsRejectedByUniqueIndex() {
        var existing = orders.get(0);

        assertThrows(
            IllegalStateException.class,
            () -> GroupingPartitionIndexLab.indexUnique(
                List.of(existing, existing)
            )
        );
    }

    @Test
    void latestVersionWinsWithoutChangingOldOrder() {
        var events =
            GroupingPartitionIndexLab
                .sampleEventsWithUpdate();

        var latest =
            GroupingPartitionIndexLab.latestById(events);

        var updated = latest.get("O-101");

        assertEquals(2L, updated.revision());
        assertEquals(9_500L, updated.amountCents());
        assertEquals(
            GroupingPartitionIndexLab.Status.PAID,
            updated.status()
        );

        assertEquals(8_000L, orders.get(1).amountCents());
        assertEquals(
            GroupingPartitionIndexLab.Status.PENDING,
            orders.get(1).status()
        );
    }

    @Test
    void conflictingEqualRevisionIsRejectedWhenMerged() {
        var original = orders.get(1);

        var conflicting = original.withRevision(
            GroupingPartitionIndexLab.Status.PAID,
            9_500L,
            original.revision()
        );

        assertThrows(
            IllegalStateException.class,
            () -> GroupingPartitionIndexLab.latestById(
                List.of(original, conflicting)
            )
        );
    }

    @Test
    void statusCountsIncludeAbsentStatusesAsZero() {
        var counts =
            GroupingPartitionIndexLab.countByStatus(orders);

        assertEquals(
            3L,
            counts.get(GroupingPartitionIndexLab.Status.PAID)
                .longValue()
        );

        assertEquals(
            2L,
            counts.get(GroupingPartitionIndexLab.Status.PENDING)
                .longValue()
        );

        assertEquals(
            1L,
            counts.get(GroupingPartitionIndexLab.Status.CANCELLED)
                .longValue()
        );

        var empty =
            GroupingPartitionIndexLab.countByStatus(
                List.of()
            );

        for (var status :
                GroupingPartitionIndexLab.Status.values()) {
            assertEquals(0L, empty.get(status).longValue());
        }
    }

    @Test
    void totalsAreGroupedUnderCorrectKeys() {
        var customerTotals =
            GroupingPartitionIndexLab
                .totalByCustomer(orders);

        assertEquals(46_000L, customerTotals.get("C-A").longValue());
        assertEquals(24_000L, customerTotals.get("C-B").longValue());
        assertEquals(5_000L, customerTotals.get("C-C").longValue());

        var paidTotals =
            GroupingPartitionIndexLab
                .paidTotalByRegion(orders);

        assertEquals(12_000L, paidTotals.get("VN").longValue());
        assertEquals(41_000L, paidTotals.get("SG").longValue());
    }

    @Test
    void compositeKeyMatchesRegionAndStatus() {
        var counts =
            GroupingPartitionIndexLab
                .countByRegionStatus(orders);

        var vnPending =
            new GroupingPartitionIndexLab.RegionStatus(
                "VN",
                GroupingPartitionIndexLab.Status.PENDING
            );

        assertEquals(2L, counts.get(vnPending).longValue());
    }

    @Test
    void downstreamFilteringKeepsEmptyCustomerGroup() {
        var groups =
            GroupingPartitionIndexLab
                .paidIdsKeepCustomers(orders);

        assertTrue(groups.containsKey("C-C"));
        assertEquals(List.of(), groups.get("C-C"));

        assertEquals(
            List.of("O-100", "O-102"),
            groups.get("C-A")
        );
    }

    @Test
    void tagIndexIsOneToMany() {
        var index =
            GroupingPartitionIndexLab.idsByTag(orders);

        assertEquals(
            List.of("O-100", "O-102", "O-105"),
            index.get("java")
        );

        assertEquals(
            List.of("O-103", "O-104"),
            index.get("gift")
        );

        long tagPairs =
            index.values().stream()
                .mapToLong(List::size)
                .sum();

        assertEquals(10L, tagPairs);
    }

    @Test
    void mutableSourceTagsAreNotRetained() {
        Set<String> mutable = new HashSet<>();
        mutable.add("java");

        var order = new GroupingPartitionIndexLab.Order(
            "O-1", "C-A", "VN",
            GroupingPartitionIndexLab.Status.PAID,
            100L, false, 1L,
            mutable
        );

        mutable.add("later");

        assertEquals(Set.of("java"), order.tags());

        assertThrows(
            UnsupportedOperationException.class,
            () -> order.tags().add("new")
        );
    }

    @Test
    void invalidDomainValuesAreRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new GroupingPartitionIndexLab.Order(
                " ", "C-A", "VN",
                GroupingPartitionIndexLab.Status.PAID,
                100L, false, 1L,
                Set.of()
            )
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new GroupingPartitionIndexLab.Order(
                "O-1", "C-A", "VN",
                GroupingPartitionIndexLab.Status.PAID,
                -1L, false, 1L,
                Set.of()
            )
        );
    }

    @Test
    void exactTotalRejectsOverflow() {
        var a = new GroupingPartitionIndexLab.Order(
            "O-1", "C-A", "VN",
            GroupingPartitionIndexLab.Status.PAID,
            Long.MAX_VALUE, false, 1L,
            Set.of()
        );

        var b = new GroupingPartitionIndexLab.Order(
            "O-2", "C-B", "VN",
            GroupingPartitionIndexLab.Status.PAID,
            1L, false, 1L,
            Set.of()
        );

        assertThrows(
            ArithmeticException.class,
            () -> GroupingPartitionIndexLab
                .paidTotalByRegion(List.of(a, b))
        );
    }

    @Test
    void outputsDoNotMutateTheirInput() {
        List<GroupingPartitionIndexLab.Order> source =
            List.copyOf(orders);

        GroupingPartitionIndexLab.byCustomer(source);
        GroupingPartitionIndexLab.partitionPriority(source);
        GroupingPartitionIndexLab.indexUnique(source);
        GroupingPartitionIndexLab.idsByTag(source);

        assertEquals(orders, source);
    }
}
```

### Các điểm kiểm thử quan trọng

- Tổng kích thước các bucket grouping bằng số occurrence đầu vào.
- Partition có đúng hai key và đủ các phần tử.
- Unique index từ chối duplicate ID, latest index chỉ chọn revision khi đã có chính sách.
- Các bucket và outer Map không sửa được qua API.
- Snapshot tags không giữ alias tới mutable Set nguồn.
- `groupingBy` downstream `filtering` giữ bucket rỗng cho khách đã xuất hiện.
- Composite key đúng khi tạo lại record mới nhưng có cùng component.
- `Math.addExact` không để tràn tổng tiền im lặng.
- Input Order/List không bị sửa khi tạo nhiều báo cáo.

**Lưu ý:** các đoạn JUnit là ví dụ để đưa vào project có dependency JUnit 5. Trong bước soạn tài liệu này chưa chạy build hoặc test; vòng kiểm tra nội dung/chương trình chuyên sâu thuộc bước QA riêng của quy trình.

## 36. Các luật có thể kiểm tra bằng property-based testing

Một số thuộc tính mạnh hơn ví dụ đơn:

### Grouping giữ đủ occurrence

Với mọi nguồn hữu hạn và classifier hợp lệ:

\[
\sum_{bucket\in grouped.values}|bucket|=|input|.
\]

Nếu input gồm nhiều bản ghi bằng nhau, vẫn phải đếm từng occurrence.

### Partitioning là phân hoạch đầy đủ

\[
|T|+|F|=|input|,\qquad T\cap F=\varnothing
\]

trong đó giao rỗng được hiểu theo **vị trí occurrence**, không phải theo equality nội dung khi input có duplicate.

### Chỉ mục duy nhất

Nếu tất cả ID khác nhau:

\[
|indexUnique(input)|=|input|.
\]

Và với mỗi Order, `index.get(order.id()).equals(order)`.

### Tổng số phần tử theo status

\[
\sum_{s\in Status}countByStatus(s)=|input|.
\]

### Index theo tag

Với mỗi Order có một tập tag không trùng:

\[
\sum_{tag}|idsByTag[tag]|
=\sum_{order}|order.tags|.
\]

### Bất biến kết quả

Nếu kết quả được hứa là unmodifiable, các phép `put`, `remove`, `clear`, sửa bucket phải bị từ chối qua API. Với value model bất biến, một alias bên ngoài không thể đổi kết quả sau khi xây.

### Khóa composite

`new RegionStatus("VN",PAID)` phải tra được cùng bucket như một key bằng giá trị đã được tạo trong grouping, không phụ thuộc identity object.

### Không thể suy ra tất cả từ test

Property-based testing kiểm tra nhiều mẫu và giúp tìm phản ví dụ; nó **không tự chứng minh hình thức** cho mọi input, đặc biệt khi classifier có I/O, dữ liệu có race hoặc số học vượt miền.

## 37. Khi tính tổng hoặc đếm cần chính sách lỗi rõ

Nếu phần lớn thao tác chỉ đếm nhỏ, `Collectors.counting()` thường đủ. Nhưng giá trị `Long` cũng có miền hữu hạn. Với dữ liệu lượng cực lớn hoặc counter tích lũy trong thời gian dài, vẫn cần xem chính sách overflow.

Với tiền:

- Không trộn các currency khác nhau trong một phép cộng.
- Không dùng `double` nếu cần chính xác theo đơn vị nhỏ nhất.
- Nếu số tiền có thể âm vì hoàn tiền, hãy định nghĩa cách xử lý điều chỉnh/compensation, và lưu ý thứ tự regrouping có thể làm `addExact` ném lỗi ở phép cộng trung gian khác nhau.
- Nếu cần tổng vượt miền long, `BigInteger` hoặc decimal value model là lựa chọn có chủ ý.
- Không đặt `Math.addExact` trong một callback có side effect bắt buộc, vì exception có thể khiến một phần hiệu ứng đã xảy ra mà không được hoàn tác.

### Một phương án với BigInteger

```java
Map<String, java.math.BigInteger> precise =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::region,
            Collectors.reducing(
                java.math.BigInteger.ZERO,
                order -> java.math.BigInteger.valueOf(
                    order.amountCents()
                ),
                java.math.BigInteger::add
            )
        ));
```

Đây là cách chuyển đầu vào long sang BigInteger trước khi tính tổng. Cần cân nhắc chi phí allocation và yêu cầu miền; không phải mọi báo cáo đều cần BigInteger.

## 38. Kiểm soát xử lý lỗi thay vì bỏ dữ liệu

Một lỗi định danh/null không phải là lý do để âm thầm bỏ Order rồi báo cáo “đủ sáu đơn”.

Có thể mô hình hóa giai đoạn validation:

```text
RawOrders
   |
   v
validate / normalize
   |
   +-- InvalidRows (chi tiết lỗi)
   |
   v
List<ValidOrder>
   |
   +-- grouping
   +-- partitioning
   +-- indexing
   |
   v
Immutable reports
```

Nếu API cần trả cả các lỗi lẫn kết quả, dùng một result type hoặc một cấu trúc báo cáo có `accepted`, `rejected` và `reasons`. Điều này gần tư duy **lỗi là giá trị**; có thể diễn đạt bằng sealed interface ở Java 17.

Đặc biệt, **grouping theo khóa không tương đương validation dữ liệu nguồn**. Hai phần tử có cùng customerId là hợp lệ, nhưng hai phần tử có cùng orderId có thể là vi phạm. Quy tắc ràng buộc phải được định nghĩa độc lập với công cụ tổ chức tập hợp.

 
## 39. Khi nào nên lập index trước, khi nào duyệt trực tiếp?

Một chỉ mục có chi phí xây dựng và bộ nhớ; nó hữu ích khi câu hỏi được lặp lại nhiều lần trên cùng snapshot.

### Tra cứu một ID duy nhất một lần

```java
Order found = orders.stream()
    .filter(o -> o.id().equals("O-102"))
    .findFirst()
    .orElseThrow();
```

Trên một List nhỏ, cách này có thể đơn giản và đủ nhanh.

### Tra cứu nhiều ID nhiều lần

```java
Map<String, Order> index =
    GroupingPartitionIndexLab.indexUnique(orders);

Order a = index.get("O-100");
Order b = index.get("O-102");
```

Lập chỉ mục một lần rồi lookup lặp lại thường phù hợp hơn. Tuy nhiên, nếu nguồn tiếp tục thay đổi:

- Index từ snapshot cũ sẽ **không tự cập nhật**.
- Cần refresh/copy-on-write/versioned index hoặc một store hỗ trợ lookup động.
- Không vừa mutate Map vừa phát cho nhiều thread nếu hợp đồng nói immutable.
- Nếu lookup cần nhất quán với giao dịch DB, index in-memory chỉ là một phần của thiết kế consistency.

### Dữ liệu cực lớn

Đừng mặc định tải toàn bộ dữ liệu từ DB về heap chỉ để `groupingBy`. Với tập hàng triệu/billions record, có thể đẩy aggregation vào **SQL GROUP BY**, dùng streaming/windowing hoặc incremental aggregation. Nhưng kết quả SQL có semantics cụ thể về null, collation, isolation và overflow; không coi SQL và Java collector đương nhiên giống nhau trong mọi trường hợp.

### Khi nào dùng nhóm rồi mới lọc?

Nếu cần nhiều báo cáo từ cùng nhóm, có thể reuse group snapshot. Nếu chỉ cần một chỉ số tổng hợp, giữ toàn bộ `List<Order>` trong từng bucket có thể tốn bộ nhớ không cần thiết. Dùng downstream `counting` hoặc `reducing` để chỉ giữ state tối thiểu.

## 40. Ngộ nhận và lỗi thường gặp

| Ngộ nhận / anti-pattern | Vì sao sai | Thiết kế phù hợp hơn |
| --- | --- | --- |
| “`groupingBy` tạo chỉ mục một-một” | Mỗi khóa có một List | Dùng `toMap` khi key unique |
| “`toMap` tự ghi đè bản ghi cũ” | Overload hai mapper ném lỗi trùng | Chọn merge policy hoặc giữ lỗi |
| “Cùng khách là duplicate lỗi” | Một khách hợp lệ có nhiều đơn | `groupingBy(customerId)` |
| “Có thể bỏ bản ghi trùng bằng first-wins mọi lúc” | Mất dữ liệu/xung đột | Validate domain trước |
| “`partitioningBy` giống `groupingBy(boolean)` trong mọi trường hợp” | Khác việc có đủ hai khóa | Chọn theo contract |
| “`filter` trước và `filtering` downstream giống nhau” | Khác bucket rỗng/tập key | Chọn đúng semantics |
| “Grouping mặc định sắp khóa” | Không cam kết iteration order | `TreeMap` hoặc sort |
| “`LinkedHashMap` tự sort alphabet” | Nó giữ insertion order, không sort | `TreeMap`/explicit sort |
| “Sắp Map là sắp cả bucket” | Map keys và List values độc lập | Sort hai lớp nếu cần |
| “`Map.copyOf` đóng băng List con” | Chỉ đóng băng Map ngoài | `List.copyOf` từng bucket |
| “Record luôn deep immutable” | Component có thể mutable | Value object/defensive snapshot |
| “Khóa mutable vẫn lookup đúng” | Hash/equality có thể đổi | Dùng khóa bất biến |
| “`equals` không cần khớp `hashCode`” | Phá hợp đồng hash Map | Triển khai nhất quán |
| “`String` ID tự chuẩn hóa locale” | Case/whitespace có thể khác | Normalize có policy |
| “`null` tự thành bucket trong grouping” | Java groupingBy từ chối null key | Validate/sentinel miền |
| “`Map.get(k)==null` luôn là thiếu key” | Một số Map cho phép null value | Dùng `containsKey` nếu cần |
| “Group theo Set tag tạo index từng tag” | Set trở thành một key tổng hợp | FlatMap thành cặp tag/id |
| “`Set` thay List không đổi nghĩa” | Set bỏ duplicate occurrence | Dùng đúng cardinality |
| “`summingLong` luôn an toàn với tiền” | Có thể overflow im lặng | Exact arithmetic/BigInteger |
| “Chỉ cần có cùng `amountCents` là cộng được” | Có thể khác tiền tệ/kỳ định giá | Đồng nhất đơn vị/FX version |
| “Collector luôn tạo immutable output” | Nhiều collector trả mutable container | Freeze cả các lớp |
| “Classifier là lambda nên thuần” | Có thể I/O/state/race | Snapshot và pure classifier |
| “Parallel luôn nhanh hơn” | Overhead/contended keys/ordering | Benchmark thực tế |
| “ConcurrentMap làm mọi List thread-safe” | Bucket có contract riêng | Không chia sẻ mutation tùy tiện |
| “Một Stream được collect nhiều lần” | Stream là single-use | Tạo stream mới hoặc teeing |
| “`collect` là lazy Map” | Terminal collect thực thi traversal | Windowing cho nguồn vô hạn |
| “Latest index kiểm tra mọi lỗi lịch sử” | Revision cũ có thể bị loại trước đối chiếu | Validate toàn bộ `(id,revision)` |
| “Tổng tất cả trạng thái luôn là doanh thu” | CANCELLED/PENDING có thể không phải revenue | Filter và định nghĩa kế toán |
| “Cứ grouping nhiều keys là không mất dữ liệu” | Input lỗi/null/giới hạn heap vẫn ảnh hưởng | Validation và resource bounds |
| “Immutable report đảm bảo DB luôn mới nhất” | Snapshot có thể stale | Version/transaction lúc ghi |

## 41. Checklist review một phép grouping/partitioning/indexing

### Mô hình quan hệ

- [ ] Khóa có quan hệ một-một, một-nhiều hay nhiều-nhiều?
- [ ] Định danh duy nhất là invariant hay có nhiều revision hợp lệ?
- [ ] Duplicate là lỗi, occurrence hợp lệ hay cần merge?
- [ ] Khi merge, có quy tắc cho **tie** và payload mâu thuẫn?
- [ ] Composite key có kiểu rõ và `equals/hashCode` ổn định?
- [ ] Có cần các nhóm rỗng xuất hiện trong báo cáo?
- [ ] Bucket là List, Set hay một aggregate duy nhất?
- [ ] Định nghĩa “doanh thu”, “tổng tiền” có bao gồm status nào?

### Giá trị và tác dụng phụ

- [ ] Nguồn là snapshot ổn định, không bị mutate giữa traversal?
- [ ] Các field key đã validate/normalize theo chính sách?
- [ ] Classifier/predicate/mapper/merge có thuần theo dữ liệu đầu vào?
- [ ] Có DB/clock/random/logging bắt buộc bị giấu trong callback?
- [ ] Outer Map có được đóng băng nếu public API yêu cầu?
- [ ] Các List/Set bên trong cũng đã snapshot?
- [ ] Element bên trong có immutable theo hợp đồng?
- [ ] Có null/blank/duplicate tags cần xử lý?
- [ ] Đơn vị tiền và overflow policy đã rõ?
- [ ] Có lỗi bị “lọc biến mất” mà không báo cáo không?

### Hiệu năng và vận hành

- [ ] Cần tra cứu một lần hay rất nhiều lần?
- [ ] Có cần thứ tự khóa, thứ tự bucket hay cả hai?
- [ ] Cardinality có thể tăng tới bao nhiêu?
- [ ] Có cần giữ toàn bộ Order hay chỉ count/ID/total?
- [ ] Stream có thể đọc lại hay là nguồn one-shot?
- [ ] Collector có phù hợp khi song song, phép merge có tính kết hợp?
- [ ] Có key nóng làm concurrent collector tranh chấp mạnh?
- [ ] Có cần index refresh/version/invalidation?
- [ ] Bài toán có nên đẩy xuống database/windowing thay vì giữ heap?
- [ ] Có test biên rỗng, một phần tử, khóa trùng, overflow và nhiều tag?

## 42. Bài tập thực hành

### Bài 1 — Nhận diện kết quả

Với một danh sách `Order`, muốn có **khách hàng → mọi đơn của họ**, hãy chọn kiểu Map và collector phù hợp.

### Bài 2 — Index duy nhất

Với **ID đơn hàng → Order**, dùng collector nào để báo lỗi khi hai đơn có cùng ID?

### Bài 3 — Partition rỗng

`partitioningBy(priority)` với nguồn rỗng trả những khóa nào, và bucket có gì?

### Bài 4 — Group theo Boolean

Nếu tất cả Order đều `priority=true`, `groupingBy(Order::priority)` có buộc phải trả key `false` không?

### Bài 5 — Đếm

Trong dữ liệu lab, số đơn theo PAID, PENDING và CANCELLED là bao nhiêu?

### Bài 6 — Phân hoạch

Nhóm ưu tiên của lab gồm những ID nào? Vì sao tổng kích thước hai bucket bằng 6?

### Bài 7 — Khách C-A

Khách C-A có những đơn nào và tổng `amountCents` theo tất cả trạng thái bằng bao nhiêu?

### Bài 8 — Doanh thu theo khu vực

Vì sao tổng PAID ở SG là 41.000 cent, còn VN là 12.000 cent?

### Bài 9 — Composite key

Dùng một `record` nào để nhóm theo region và status? Giá trị count của `(VN,PENDING)` là bao nhiêu?

### Bài 10 — Nhóm lồng

Viết kiểu dữ liệu kết quả cho báo cáo “khu vực → trạng thái → danh sách đơn”.

### Bài 11 — Filter trước/sau

Khách C-C chỉ có đơn CANCELLED. Vì sao C-C có thể vắng khỏi grouping sau upstream filter nhưng có bucket rỗng khi dùng downstream filtering?

### Bài 12 — Mapping downstream

Nếu muốn bucket chứa ID chứ không giữ Order, dùng collector downstream nào?

### Bài 13 — Index theo tag

Vì sao `groupingBy(Order::tags)` không tạo được chỉ mục tra bằng từng tag String?

### Bài 14 — Tag java

Trong dữ liệu lab, tag `java` ứng với các ID nào? Tổng số cặp tag/order của toàn tập là bao nhiêu?

### Bài 15 — List hay Set

Nếu input có hai event khác nhau nhưng equality của payload giống nhau, khi nào List phù hợp hơn Set?

### Bài 16 — Unique duplicate

Điều gì xảy ra với `toUnmodifiableMap(Order::id, identity())` nếu đưa hai Order cùng ID?

### Bài 17 — Revision mới nhất

Dữ liệu event có O-101 rev1 PENDING 8.000 và rev2 PAID 9.500. `latestById` trả phiên bản nào?

### Bài 18 — Tie conflict

Hai bản ghi cùng ID, cùng revision nhưng khác payload được `chooseLatest` xử lý thế nào khi trực tiếp merge?

### Bài 19 — Kiểm toán lịch sử

Vì sao `latestById` có thể không phát hiện tất cả xung đột ở revision cũ khi rev mới hơn đã thắng trước?

### Bài 20 — Mutable key

Một object được dùng làm key của `HashMap`, rồi field ảnh hưởng `hashCode` của nó đổi. Rủi ro gì xảy ra?

### Bài 21 — `null`

Nếu classifier `groupingBy` trả null cho một đơn, có nên mặc định rằng nó vào nhóm null không? Hướng xử lý?

### Bài 22 — Hai tầng bất biến

Tại sao chỉ làm `Map.copyOf(grouped)` có thể chưa đủ để công bố một `Map<K,List<V>>` bất biến?

### Bài 23 — Thứ tự

Cần xuất báo cáo region theo alphabet. Chọn `LinkedHashMap` hay `TreeMap`, và vì sao?

### Bài 24 — Parallel collector

`groupingByConcurrent` có tự bảo đảm encounter order trong mỗi List bucket không?

### Bài 25 — Tràn số

Hai đơn PAID cùng region có amount `Long.MAX_VALUE` và 1 cent. Kết quả khi dùng `Math.addExact` trong reducing là gì?

### Bài 26 — Streaming

Vì sao `collect(groupingBy(...))` không phù hợp để trực tiếp xây báo cáo đầy đủ từ một nguồn vô hạn?

### Bài 27 — Pure core

Thiết kế ranh giới đọc dữ liệu từ DB, nhóm theo status và ghi kết quả để tránh classifier có I/O.

### Bài 28 — Chọn công cụ

Một bộ phận chỉ cần số lượng đơn theo status, không cần lưu toàn bộ Order trong bucket. Chọn downstream nào và lý do?

## 43. Hướng dẫn giải bài tập

**Bài 1.** Dùng `Map<String,List<Order>>` với `Collectors.groupingBy(Order::customerId)`. Đây là quan hệ một-nhiều.

**Bài 2.** Dùng `Collectors.toMap(Order::id,Function.identity())` hoặc `toUnmodifiableMap` phiên bản hai đối số. Khi ID trùng, collector báo `IllegalStateException`.

**Bài 3.** Map có cả `true` và `false`, mỗi bucket là danh sách rỗng. `partitioningBy` có hợp đồng chứa cả hai khóa.

**Bài 4.** Không. `groupingBy` bình thường chỉ tạo key thấy trong input. `false` có thể vắng mặt.

**Bài 5.** PAID 3, PENDING 2, CANCELLED 1. Tổng 6.

**Bài 6.** O-100, O-104, O-105. Mỗi occurrence thỏa hoặc không thỏa predicate, không đồng thời ở hai phía, nên hai bucket cộng 6.

**Bài 7.** O-100, O-102, O-105. Tổng \(12\,000+25\,000+9\,000=46\,000\) cent. Đây là tổng mọi status, không mặc định doanh thu.

**Bài 8.** SG có O-102 (25.000) và O-104 (16.000) đã PAID, tổng 41.000. VN chỉ có O-100 PAID 12.000.

**Bài 9.** `record RegionStatus(String region,Status status){}`; cặp `("VN",PENDING)` có O-101 và O-105, nên count 2.

**Bài 10.** `Map<String,Map<Status,List<Order>>>`, dùng `groupingBy(Order::region,groupingBy(Order::status))`.

**Bài 11.** Upstream filter bỏ C-C khỏi nguồn trước khi classifier thấy key; downstream filtering tạo nhóm C-C trước rồi giữ bucket rỗng khi đơn không đạt predicate.

**Bài 12.** `Collectors.mapping(Order::id,Collectors.toList())` bên trong `groupingBy`, có thể dùng `collectingAndThen(toList(),List::copyOf)` để tạo bucket unmodifiable.

**Bài 13.** `Order::tags` trả một Set thành **một khóa tổng hợp**. Muốn từng String tag thành key, dùng `flatMap` sang cặp `(tag,id)` rồi grouping.

**Bài 14.** O-100, O-102, O-105. Tổng cặp là \(2+1+2+2+2+1=10\); một Order có thể góp nhiều tag.

**Bài 15.** Khi mỗi event occurrence cần được giữ kể cả payload trùng, List phản ánh đúng số lần xuất hiện. Set chỉ phù hợp nếu loại duplicate là quy tắc miền.

**Bài 16.** Ném `IllegalStateException`; không tự chọn bản ghi đầu hay cuối.

**Bài 17.** Rev2, trạng thái PAID, amount 9.500. Order rev1 trong List ban đầu vẫn giữ PENDING/8.000.

**Bài 18.** Nếu cùng revision nhưng payload khác nhau, `chooseLatest` ném `IllegalStateException` khi hai bản ghi đó được so trực tiếp.

**Bài 19.** Collector có thể loại ứng viên revision cũ vì một bản ghi revision mới đã thắng. Hai payload mâu thuẫn của revision cũ có thể không gặp nhau. Cần validation `(id,revision)` trên mọi event trước khi chọn latest.

**Bài 20.** Hash bucket ban đầu có thể không còn tương ứng với hash mới. Lookup/remove có thể không tìm thấy entry dù object vẫn nằm trong Map; dùng key bất biến.

**Bài 21.** Không. `groupingBy` của Java từ chối classifier null. Xác định contract: báo lỗi dữ liệu, dùng sentinel miền, hoặc lọc có chủ ý và báo cáo.

**Bài 22.** `Map.copyOf` chỉ chặn thay đổi outer Map, không clone inner Lists. Phải đóng băng từng bucket và đảm bảo value elements bất biến theo hợp đồng.

**Bài 23.** Chọn `TreeMap` nếu key có thứ tự tự nhiên/comparator theo alphabet. `LinkedHashMap` giữ insertion order, không tự sort.

**Bài 24.** Không. Concurrent grouping có thể không giữ encounter order trong bucket; nếu thứ tự quan trọng, dùng chiến lược có contract rõ và sort khi cần.

**Bài 25.** Ném `ArithmeticException` do vượt miền `long`, không âm thầm wrap như phép cộng unchecked.

**Bài 26.** `collect` là terminal operation xây toàn bộ kết quả từ nguồn; nguồn vô hạn không có thời điểm kết thúc. Dùng windowing/incremental aggregate và state giới hạn nếu cần.

**Bài 27.** Shell đọc các Order thành snapshot nhất quán và validate; pure core nhận `List<Order>` bất biến để grouping/count; shell ghi báo cáo, xử lý transaction/version. Không gọi DB từng Order trong classifier.

**Bài 28.** Dùng `groupingBy(Order::status,Collectors.counting())` để chỉ giữ count theo khóa, không giữ mọi Order reference trong List bucket. Nếu báo cáo cần status vắng mặt có count 0, bổ sung EnumMap với tất cả giá trị enum.

## 44. Tổng kết

**Nhóm, phân hoạch và lập chỉ mục theo khóa** đều là các phép biến đổi từ một tập hợp đầu vào thành cấu trúc kết quả mới, nhưng chúng thể hiện các **quan hệ dữ liệu khác nhau**:

- **Grouping** diễn đạt một khóa có thể có **nhiều phần tử**, điển hình là `Map<K,List<T>>`.
- **Partitioning** chia đầu vào theo predicate thành **hai phía Boolean**, Java bảo đảm cả hai khóa được biểu diễn.
- **Indexing** ánh xạ một định danh tới **một bản ghi**, với trách nhiệm phát hiện duplicate hoặc định nghĩa chính sách merge rõ ràng.

Trong Java 17, `Collectors.groupingBy`, `partitioningBy`, `toMap`, `toUnmodifiableMap` và downstream collectors như `mapping`, `filtering`, `flatMapping`, `counting`, `reducing`, `collectingAndThen` cho phép diễn đạt mục tiêu đó gần với ngôn ngữ nghiệp vụ. Composite record key và grouping nhiều tầng giúp mô hình nhiều chiều mà không ghép chuỗi tùy tiện.

Để kết quả thật sự đáng tin cậy, cần kiểm soát **equality/hash của khóa, null và duplicate, thứ tự Map/bucket, tính kết hợp của merge, overflow, snapshot của cả outer Map và inner collection, và bất biến của các giá trị Order**. Các callback được truyền vào collector là hàm bậc cao, nhưng không tự thuần: truy cập DB, clock, random hoặc shared mutable state bên trong classifier có thể làm dữ liệu khó tái lập và chạy song song không an toàn.

**Hướng thiết kế thực dụng:** đọc/validate nguồn ở ranh giới I/O, biến đổi bằng những hàm thuần trên value objects, công bố snapshot bất biến khi phù hợp, và tách transaction/audit khỏi collector. Với dữ liệu rất lớn, hãy xem xét cardinality và incremental/database aggregation thay vì luôn giữ mọi bucket trong heap.

**Câu hỏi quyết định:** *“Một khóa có được phép trỏ tới nhiều giá trị không? Nếu trùng khóa thì đó là sự kiện hợp lệ, xung đột, hay nhiều phiên bản của cùng đối tượng? Kết quả cần giữ thứ tự và bất biến ở lớp nào?”* Khi câu trả lời rõ ràng, bạn sẽ chọn được grouping, partitioning hoặc indexing **đúng nghĩa, kiểm thử được và không làm mất dữ liệu âm thầm**.






