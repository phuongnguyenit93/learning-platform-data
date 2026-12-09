# Tập hợp, đa tập (bag) và dãy có thứ tự

Khi mô tả dữ liệu trong một chương trình khai báo, cần xác định không chỉ **những phần tử nào xuất hiện** mà còn **mỗi phần tử xuất hiện bao nhiêu lần** và **các phần tử có thứ tự hay không**. Ba câu hỏi này dẫn đến ba mô hình dữ liệu cơ bản: tập hợp (set), đa tập (bag hoặc multiset) và dãy có thứ tự (sequence).

Sự khác biệt ảnh hưởng trực tiếp đến ý nghĩa của truy vấn SQL, phép biến đổi trong Java Stream, kết quả của phép nối, cách so sánh dữ liệu trong kiểm thử và khả năng tối ưu của engine. Một truy vấn có thể trả đúng các giá trị nhưng sai số lần xuất hiện; một danh sách có thể chứa đúng phần tử nhưng sai thứ tự; hoặc một chương trình có thể vô tình dựa vào thứ tự mà đặc tả chưa cam kết.

Trong lập trình khai báo, mô hình dữ liệu là một phần của hợp đồng. Trước khi chọn phép lọc, nối, nhóm hay sắp xếp, hãy xác định dữ liệu đang được hiểu như tập hợp, đa tập hay dãy.

## 1. Ba mô hình biểu diễn dữ liệu

### Tập hợp (set)

Tập hợp chứa các phần tử phân biệt. Một giá trị hoặc có mặt hoặc không có mặt; việc đưa cùng một giá trị vào nhiều lần không làm thay đổi tập hợp. Tập hợp không mang thứ tự vị trí.

Ví dụ, từ danh sách khách hàng `A, A, B, A`, tập hợp các mã khách hàng là:

\[
\{A, B\}
\]

Các cách viết `{A, B}` và `{B, A}` biểu diễn cùng một tập hợp. Số lần `A` xuất hiện trong dữ liệu nguồn không còn được lưu trong mô hình này.

Có thể mô tả một tập hợp \(S\) bằng quan hệ thuộc:

\[
x \in S \quad \text{hoặc} \quad x \notin S
\]

Vì không có phần tử trùng, mỗi giá trị chỉ có một trạng thái thành viên. Các phép toán thường gặp gồm hợp, giao, hiệu và kiểm tra tập con.

Tập hợp phù hợp khi câu hỏi chỉ quan tâm một giá trị có xuất hiện hay không, ví dụ danh sách quyền được cấp, tập nhãn của một tài nguyên hoặc các mã sản phẩm duy nhất.

### Đa tập (bag/multiset)

Đa tập cho phép một giá trị xuất hiện nhiều lần, nhưng không gắn ý nghĩa với vị trí của từng lần xuất hiện. Thay vì chỉ ghi nhận có hay không, đa tập ghi nhận **số lần xuất hiện** (multiplicity) của mỗi giá trị.

Với dữ liệu `A, A, B, A`, đa tập có thể viết:

\[
\{A \times 3, B \times 1\}
\]

Hoán đổi vị trí các phần tử không làm thay đổi đa tập. `A, B, A, A` và `A, A, B, A` là cùng một đa tập vì số lần xuất hiện của mỗi giá trị giống nhau.

Ta có thể mô hình hóa đa tập bằng hàm số lượng:

\[
m_M(x) = \text{số lần giá trị } x \text{ xuất hiện trong } M
\]

Hai đa tập bằng nhau khi số lượng của mọi giá trị bằng nhau:

\[
M_1 = M_2 \iff \forall x,\ m_{M_1}(x)=m_{M_2}(x)
\]

Đa tập phù hợp với dữ liệu giao dịch, dòng kết quả truy vấn, số lần một sự kiện xảy ra hoặc bất kỳ trường hợp nào mà bản ghi trùng vẫn có ý nghĩa. Ví dụ, hai đơn hàng có cùng các giá trị cột vẫn có thể là hai giao dịch riêng biệt.

### Dãy có thứ tự (sequence)

Dãy là một chuỗi phần tử có vị trí. Dãy có thể chứa phần tử trùng, và vị trí của từng phần tử là một phần của dữ liệu.

Ví dụ:

\[
[A, A, B, A]
\]

khác với:

\[
[A, B, A, A]
\]

Hai dãy có cùng số lượng từng giá trị nhưng thứ tự khác nhau. Có thể mô hình hóa một dãy hữu hạn độ dài \(n\) bằng ánh xạ từ vị trí đến phần tử:

\[
q: \{1,2,\ldots,n\} \rightarrow U
\]

Trong đó \(U\) là miền giá trị. Dãy phù hợp với lịch sử sự kiện, kết quả cần hiển thị theo thứ tự, chuỗi thao tác, dữ liệu thời gian và mọi tình huống mà vị trí có ý nghĩa.

### Bảng so sánh

| Thuộc tính | Set | Bag / Multiset | Sequence |
|---|---|---|---|
| Phần tử trùng | Không | Có | Có |
| Số lần xuất hiện | Chỉ 0 hoặc 1 | Được lưu | Thể hiện qua số vị trí |
| Thứ tự | Không | Không | Có |
| `A, A, B` tương đương `A, B, A` | Có, sau khi bỏ trùng | Có | Không |
| Câu hỏi điển hình | Giá trị nào có mặt? | Mỗi giá trị có bao nhiêu bản ghi? | Phần tử nào ở vị trí nào? |
| Ví dụ | Tập quyền, mã duy nhất | Dòng truy vấn, giao dịch | Lịch sử, danh sách hiển thị |

Một cấu trúc dữ liệu có thể lưu các phần tử theo một thứ tự vật lý để phục vụ triển khai, nhưng điều đó không tự động biến mô hình logic thành sequence. Thứ tự chỉ thuộc hợp đồng khi người dùng được phép dựa vào nó.

## 2. Một ví dụ xuyên suốt

Giả sử bảng `orders` có dữ liệu:

| order_id | customer_id | status |
|---:|---|---|
| 101 | A | PAID |
| 102 | A | PAID |
| 103 | B | PAID |
| 104 | A | PENDING |

Nếu lấy mã khách hàng của các đơn đã thanh toán, ta nhận được ba dòng có giá trị `A, A, B`.

- Theo mô hình set, kết quả là `{A, B}`.
- Theo mô hình bag, kết quả là `{A × 2, B × 1}`.
- Theo mô hình sequence, kết quả có thể được biểu diễn như `[A, A, B]` nếu truy vấn quy định thứ tự tương ứng.

Nếu truy vấn không có `ORDER BY`, SQL không cam kết thứ tự dòng. Vì vậy, kết quả logic của truy vấn ở đây là một bag, không phải dãy `[A, A, B]` có thứ tự được bảo đảm.

## 3. SQL: ngữ nghĩa bag là mặc định phổ biến

> Một điểm quan trọng khi làm việc với SQL là bảng quan hệ thường được giải thích bằng mô hình quan hệ, vốn dùng tập hợp, nhưng kết quả truy vấn SQL thông thường có ngữ nghĩa bag. SQL giữ các dòng trùng trừ khi truy vấn yêu cầu loại bỏ chúng.

Ví dụ:

```sql
SELECT customer_id
FROM orders
WHERE status = 'PAID';
```

Với dữ liệu trên, kết quả chứa `A` hai lần và `B` một lần. Nếu chỉ cần mã khách hàng duy nhất, hãy yêu cầu rõ:

```sql
SELECT DISTINCT customer_id
FROM orders
WHERE status = 'PAID';
```

`DISTINCT` loại bỏ các dòng trùng theo toàn bộ danh sách biểu thức được chọn. Nếu chọn nhiều cột, hai dòng chỉ bị xem là trùng khi các giá trị ở tất cả các cột được chọn bằng nhau theo ngữ nghĩa so sánh của SQL.

### UNION và UNION ALL

Hai phép kết hợp thường gặp cho thấy rõ khác biệt giữa set và bag:

```sql
SELECT customer_id FROM current_orders
UNION
SELECT customer_id FROM archived_orders;
```

`UNION` loại bỏ dòng trùng trong kết quả kết hợp. Ngược lại:

```sql
SELECT customer_id FROM current_orders
UNION ALL
SELECT customer_id FROM archived_orders;
```

`UNION ALL` giữ số lần xuất hiện từ cả hai đầu vào. Nếu `A` xuất hiện hai lần ở bảng hiện tại và ba lần ở bảng lưu trữ, kết quả `UNION ALL` có năm dòng `A`; `UNION` chỉ có một dòng `A`.

Với các phép `INTERSECT` và `EXCEPT`, cần chú ý biến thể `ALL` khi hệ quản trị hỗ trợ. Theo ngữ nghĩa bag, số lần xuất hiện của một giá trị trong giao thường là số nhỏ hơn giữa hai đầu vào; số lần xuất hiện trong hiệu bag là phần chênh lệch dương giữa hai số lượng. Các biến thể loại trùng có ngữ nghĩa set. Hãy kiểm tra cú pháp và hỗ trợ của hệ quản trị đang dùng.

### Phép nối có thể nhân số dòng

Bag semantics đặc biệt quan trọng khi thực hiện join. Nếu một dòng ở bảng trái khớp với nhiều dòng ở bảng phải, kết quả có nhiều dòng. Nếu hai phía đều có các bản ghi trùng theo khóa nối, số dòng kết quả có thể tăng theo tích số lượng bản ghi khớp.

Ví dụ, bảng `order_items` có ba dòng cho một đơn hàng và bảng `orders` có một dòng tương ứng. Join tạo ba dòng kết quả, mỗi dòng mang thông tin đơn hàng cùng một mặt hàng. Đây là hành vi đúng nếu mục tiêu là liệt kê từng mặt hàng.

Nếu sau đó chỉ cần tổng tiền theo đơn hàng, có thể nhóm và tổng hợp:

```sql
SELECT order_id, SUM(quantity * unit_price) AS total
FROM order_items
GROUP BY order_id;
```

Không nên thêm `DISTINCT` một cách máy móc để xử lý kết quả có nhiều dòng. Làm vậy có thể loại bỏ các dòng hợp lệ hoặc che giấu lỗi join sai. Trước tiên cần xác định multiplicity của dữ liệu đầu vào và ý nghĩa của từng dòng kết quả.

## 4. ORDER BY: khi nào kết quả trở thành dãy?

Trong SQL, `ORDER BY` là cách yêu cầu thứ tự của kết quả trả về:

```sql
SELECT order_id, customer_id, status
FROM orders
WHERE status = 'PAID'
ORDER BY order_id ASC;
```

Khi có `ORDER BY`, ứng dụng có thể dựa vào thứ tự theo các khóa đã nêu. Nếu không có `ORDER BY` ở truy vấn ngoài cùng, không được giả định thứ tự dòng. Thứ tự vật lý của bảng, thứ tự chỉ mục hoặc thứ tự tình cờ của kế hoạch thực thi không phải hợp đồng.

### Thứ tự bộ phận và khóa phân xử

Một `ORDER BY` có thể chưa xác định thứ tự duy nhất. Ví dụ:

```sql
SELECT order_id, amount
FROM orders
ORDER BY amount DESC;
```

Nếu nhiều đơn hàng có cùng `amount`, thứ tự giữa các đơn hàng đó chưa được xác định. Muốn một thứ tự ổn định, thêm khóa phân xử đủ duy nhất:

```sql
SELECT order_id, amount
FROM orders
ORDER BY amount DESC, order_id ASC;
```

`ORDER BY` lúc này quy định thứ tự theo số tiền giảm dần, sau đó theo mã đơn hàng tăng dần. Nếu khóa cuối cùng vẫn không duy nhất, một số phần tử vẫn có thể đổi chỗ cho nhau.

### ORDER BY và phân trang

Phân trang bằng `LIMIT` và `OFFSET` thường cần thứ tự xác định:

```sql
SELECT order_id, amount
FROM orders
ORDER BY order_id
LIMIT 20 OFFSET 40;
```

Nếu không có thứ tự ổn định, các trang có thể trùng hoặc thiếu dòng. Khi dữ liệu thay đổi giữa các lần đọc, ngay cả một thứ tự đầy đủ cũng chưa bảo đảm các trang thuộc cùng một snapshot dữ liệu. Với yêu cầu nhất quán, cần xem xét transaction isolation, snapshot hoặc pagination theo khóa (keyset pagination).

`ORDER BY` trong truy vấn con cũng không mặc nhiên bảo đảm truy vấn ngoài trả kết quả theo thứ tự đó. Nếu người gọi cần một dãy có thứ tự, hãy đặt yêu cầu sắp xếp ở cấp truy vấn trả kết quả cho người gọi.

## 5. Java Collections và Java Stream

Java cung cấp nhiều cấu trúc dữ liệu với ngữ nghĩa khác nhau:

- `Set` biểu diễn các phần tử duy nhất theo quy tắc bằng nhau của phần tử. `HashSet` không cam kết thứ tự lặp; `LinkedHashSet` giữ thứ tự chèn; `TreeSet` duy trì thứ tự theo comparator hoặc natural ordering.
- `List` biểu diễn dãy có vị trí, cho phép phần tử trùng và truy cập theo chỉ số.
- Các cấu trúc hàng đợi cũng biểu diễn thứ tự xử lý, nhưng thứ tự cụ thể phụ thuộc loại queue và quy tắc thêm/lấy phần tử.

Ví dụ:

```java
List<String> sequence = List.of("A", "A", "B");
Set<String> unique = new HashSet<>(sequence);
Set<String> insertionOrdered = new LinkedHashSet<>(sequence);
```

`sequence` giữ ba vị trí và hai lần xuất hiện của `A`. `unique` chỉ giữ hai giá trị phân biệt nhưng không cam kết thứ tự lặp. `insertionOrdered` cũng chỉ giữ hai giá trị phân biệt, đồng thời giữ thứ tự chèn đầu tiên: `A`, rồi `B`.

### distinct và sorted trong Stream

`distinct()` loại các phần tử trùng theo `equals()`:

```java
List<String> uniqueNames = names.stream()
    .distinct()
    .toList();
```

Với stream có encounter order, `distinct()` giữ lần xuất hiện đầu tiên theo thứ tự gặp. Với stream không có encounter order, không có cam kết về phần tử trùng nào được giữ lại nếu các đối tượng được xem là bằng nhau nhưng có biểu diễn khác biệt quan sát được.

`sorted()` tạo thứ tự theo natural ordering hoặc comparator:

```java
List<Order> ordered = orders.stream()
    .sorted(Comparator.comparing(Order::createdAt)
        .thenComparing(Order::id))
    .toList();
```

Comparator phụ `thenComparing(Order::id)` giúp phân xử khi nhiều đơn hàng có cùng thời điểm tạo. Với stream có thứ tự, phép sort là ổn định; tuy nhiên, nếu cần kết quả có thứ tự độc lập với thứ tự đầu vào, comparator nên xác định đầy đủ thứ tự cho các phần tử có thể phân biệt.

### Thu thập kết quả: List hay Set?

Terminal operation quyết định cấu trúc kết quả. `toList()` tạo danh sách giữ encounter order của stream nếu stream có thứ tự. `Collectors.toSet()` tạo set và không cam kết thứ tự lặp cụ thể. Nếu cần set giữ thứ tự chèn, có thể chỉ định collection đích:

```java
Set<String> namesInEncounterOrder = names.stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));
```

Việc chuyển từ List sang Set làm mất multiplicity. Chuyển từ Set sang List có thể tạo một dãy theo thứ tự lặp của set đó, nhưng thứ tự này chỉ có ý nghĩa nếu kiểu Set bảo đảm nó. Không nên chuyển đổi cấu trúc dữ liệu mà không xem xét thông tin nào sẽ bị mất.

### unordered() và quyền tối ưu của runtime

Java Stream có thể bỏ ràng buộc encounter order bằng `unordered()` khi thứ tự không có ý nghĩa:

```java
long count = orders.parallelStream()
    .unordered()
    .filter(order -> order.status() == Status.PAID)
    .count();
```

Điều này có thể giúp một số thao tác song song như `distinct` hoặc `limit` có nhiều tự do hơn trong cách phối hợp. Chỉ nên bỏ thứ tự khi hợp đồng thực sự không cần nó. Nếu kết quả cuối được hiển thị, phân trang hoặc xử lý theo trình tự nghiệp vụ, việc loại bỏ encounter order có thể làm thay đổi hành vi quan sát được.

## 6. Các phép biến đổi tác động đến set, bag và sequence

Một phép biến đổi có thể giữ, thay đổi hoặc loại bỏ thông tin về số lần xuất hiện và thứ tự.

| Phép biến đổi | Tác động đến multiplicity | Tác động đến thứ tự |
|---|---|---|
| Filter | Giữ số lần xuất hiện của phần tử được giữ | Thường giữ thứ tự tương đối của phần tử còn lại nếu đầu vào có thứ tự |
| Map | Mỗi đầu vào thường tạo một đầu ra; nhiều đầu vào có thể map thành cùng giá trị | Thường giữ thứ tự tương đối trong pipeline tuần tự có thứ tự |
| Distinct | Gộp các giá trị bằng nhau thành một lần xuất hiện | Có thể giữ lần gặp đầu tiên với encounter order |
| FlatMap | Một đầu vào có thể tạo 0, 1 hoặc nhiều đầu ra | Phụ thuộc thứ tự đầu vào và thứ tự từng luồng con |
| Sort | Thường giữ số lần xuất hiện | Áp đặt thứ tự theo khóa hoặc comparator |
| Group/Aggregate | Gộp nhiều dòng thành nhóm hoặc giá trị tổng hợp | Thứ tự nhóm phụ thuộc hợp đồng và cấu trúc kết quả |

Hãy xét dãy `[A, B, A]`:

- `filter(x -> x != B)` tạo `[A, A]`.
- `map(toUpperCase)` vẫn tạo hai phần tử `A` nếu hai đầu vào đều map thành `A`.
- `distinct()` tạo `[A, B]` nếu nguồn có encounter order.
- `flatMap(A -> [A, A])` có thể nhân đôi mỗi phần tử đầu vào.
- `sorted()` có thể sắp xếp lại phần tử, nhưng không tự loại bản ghi trùng.

Không nên suy ra phép biến đổi có loại trùng chỉ vì đầu ra “trông như danh sách giá trị duy nhất”. Cần biết rõ toán tử nào thay đổi multiplicity.

## 7. Vì sao engine cần biết mô hình dữ liệu?

Ngữ nghĩa set, bag và sequence ảnh hưởng đến phép tối ưu. Nếu kết quả chỉ cần là set, engine có thể loại trùng bằng hash hoặc sort-based distinct. Nếu cần bag, engine phải giữ multiplicity. Nếu cần sequence, engine phải bảo toàn hoặc tạo thứ tự theo hợp đồng.

Một số hệ quả:

- **Loại trùng tốn chi phí:** `DISTINCT` có thể cần hash, sort hoặc cấu trúc lưu các giá trị đã thấy. Engine phải cân nhắc bộ nhớ và dữ liệu phân bố.
- **Join giữ multiplicity:** loại trùng sớm có thể làm thay đổi kết quả nếu bản ghi trùng có ý nghĩa.
- **Sắp xếp cần tài nguyên:** `ORDER BY` có thể yêu cầu sort toàn bộ đầu vào, spill ra đĩa hoặc dùng chỉ mục phù hợp.
- **Thứ tự hạn chế song song:** một pipeline phải giữ encounter order có thể cần đồng bộ hoặc bước kết hợp có trật tự.
- **Không cần thứ tự có thể mở cơ hội tối ưu:** nếu hợp đồng chỉ cần count hoặc set, engine có thể xử lý phân vùng và kết hợp kết quả linh hoạt hơn.

Đặc tả tốt chỉ yêu cầu những thuộc tính cần thiết. Nếu không cần thứ tự, đừng áp đặt một thứ tự tùy ý; nếu cần số lần xuất hiện, đừng loại trùng; nếu cần duy nhất, hãy nói rõ quy tắc duy nhất.

## 8. Kiểm thử phải khớp với ngữ nghĩa

Một lỗi thường gặp là dùng kiểu so sánh không đúng với mô hình kết quả. Ví dụ, so sánh hai List trực tiếp sẽ kiểm tra cả thứ tự và multiplicity. Chuyển cả hai List thành Set trước khi so sánh sẽ bỏ qua multiplicity. Cả hai cách đều có thể sai nếu hợp đồng yêu cầu bag.

| Hợp đồng kết quả | Cách so sánh phù hợp | Lỗi có thể bị bỏ sót nếu chọn sai |
|---|---|---|
| Set | So sánh tập giá trị phân biệt | Thứ tự lặp không liên quan |
| Bag | So sánh số lần xuất hiện của từng giá trị | Mất hoặc nhân đôi dòng |
| Sequence | So sánh từng vị trí theo thứ tự | Hoán đổi phần tử hoặc thay đổi vị trí |

### Kiểm thử bag bằng bảng đếm

Có thể chuẩn hóa một danh sách thành map từ giá trị đến số lần xuất hiện:

```java
Map<String, Long> frequencies = values.stream()
    .collect(Collectors.groupingBy(
        Function.identity(),
        Collectors.counting()
    ));
```

Hai kết quả có cùng map tần suất là tương đương theo bag semantics, bất kể thứ tự. Nếu cần so sánh sequence, hãy so sánh trực tiếp danh sách theo vị trí. Nếu cần so sánh set, loại trùng theo đúng quy tắc bằng nhau của miền dữ liệu.

### Các trường hợp biên cần có

- Đầu vào rỗng.
- Một giá trị xuất hiện nhiều lần.
- Hai bản ghi có cùng các cột được chiếu nhưng khác khóa định danh.
- Join có nhiều bản ghi khớp ở cả hai phía.
- Các phần tử có cùng khóa sắp xếp.
- Kết quả phân trang khi có dữ liệu mới được thêm hoặc xóa.
- Stream song song hoặc nguồn không có encounter order.

Kiểm thử cần xác nhận không chỉ một ví dụ đầu ra, mà cả các quy tắc về duplicate, ordering và phép so sánh mà ứng dụng dựa vào.

## 9. Cách quyết định mô hình nào phù hợp

Hãy bắt đầu từ câu hỏi nghiệp vụ:

1. **Có quan tâm số lần xuất hiện không?** Nếu không, set có thể phù hợp. Nếu mỗi lần xuất hiện đại diện một giao dịch, sự kiện hoặc dòng dữ liệu riêng, cần giữ bag semantics.
2. **Có quan tâm thứ tự không?** Nếu có, mô hình sequence và quy tắc sắp xếp phải được nêu rõ. Nếu không, tránh dựa vào thứ tự vật lý hoặc thứ tự tình cờ.
3. **Thứ tự có cần ổn định giữa các lần chạy không?** Nếu có, xác định khóa sắp xếp đủ để phân xử các trường hợp bằng nhau.
4. **Phép nối hoặc phép biến đổi có thể nhân bản hay gộp phần tử không?** Xem rõ multiplicity trước và sau mỗi bước.
5. **Cấu trúc đầu ra có giữ đủ thông tin không?** Chuyển bag thành set làm mất số lượng; chuyển sequence thành set làm mất cả thứ tự lẫn multiplicity.

Ví dụ lựa chọn:

- Danh sách vai trò được cấp cho một người dùng: thường là set.
- Các dòng đơn hàng cần tính doanh thu: thường phải giữ bag hoặc định danh giao dịch để không làm mất bản ghi.
- Lịch sử thao tác cần phát lại theo thời gian: sequence có thứ tự thời gian và khóa phân xử.
- Danh sách kết quả tìm kiếm hiển thị theo độ liên quan: sequence với tiêu chí sắp xếp và tie-break rõ ràng.
- Tập mã khách hàng duy nhất để kiểm tra quyền truy cập: set.

## Kết luận

Set biểu diễn thành viên duy nhất, bag biểu diễn số lần xuất hiện, còn sequence biểu diễn cả phần tử lẫn vị trí. SQL thường trả kết quả theo bag semantics và chỉ cam kết thứ tự khi có `ORDER BY`; Java Collections và Stream cũng có lựa chọn rõ rệt giữa duy nhất, encounter order và danh sách có vị trí. Chọn đúng mô hình giúp bảo toàn ý nghĩa dữ liệu, tránh loại trùng hoặc sắp xếp ngoài ý muốn, đồng thời cho engine đủ tự do tối ưu những gì hợp đồng không yêu cầu.
