# Phân biệt quy tắc có thể kết hợp độc lập với quy tắc phụ thuộc thứ tự

Một hệ thống khai báo thường có nhiều quy tắc cùng áp dụng lên một đối tượng: đơn hàng phải có khách hàng hợp lệ, mọi dòng hàng phải có số lượng dương, tổng tiền phải nằm trong giới hạn và người mua phải có quyền sử dụng phương thức thanh toán. Các điều kiện này có thể được viết thành những đặc tả nhỏ rồi kết hợp bằng AND, OR hoặc NOT. Khi các điều kiện là những phép kiểm tra độc lập, thứ tự khai báo thường không làm thay đổi kết quả logic.

Nhưng không phải mọi quy tắc đều độc lập. Có quy tắc biến đổi dữ liệu, quy tắc tạo ra thông tin mà quy tắc sau cần dùng, hoặc quy tắc có tác dụng phụ như ghi database, gửi thông báo và cập nhật trạng thái. Chuẩn hóa mã trước khi tra cứu, tính giảm giá trước khi tính thuế, hay xác thực chữ ký trước khi xử lý payload là những ví dụ mà thứ tự có ý nghĩa. Đổi chỗ các bước này có thể tạo kết quả sai hoặc khiến hệ thống thực hiện hành động quá sớm.

Muốn hợp thành đặc tả an toàn, trước hết phải xác định quy tắc đang mô tả một điều kiện cần thỏa mãn hay một hành động làm thay đổi trạng thái. Sau đó xác định tính thuần, dữ liệu đầu vào, đầu ra và quan hệ phụ thuộc của từng quy tắc. Bài viết dùng các ví dụ từ Java, SQL, Stream, rule engine và pipeline để chỉ ra khi nào có thể kết hợp độc lập, khi nào phải giữ thứ tự, và cách biểu diễn phụ thuộc một cách rõ ràng.

## 1. Hai câu hỏi khác nhau: điều gì phải đúng và điều gì phải xảy ra trước?

Giả sử hệ thống nhận một đơn hàng. Ta có các điều kiện:

- mã khách hàng có mặt và hợp lệ trong bản nháp;
- đơn hàng có ít nhất một dòng hàng;
- số lượng của mỗi dòng hàng lớn hơn 0;
- địa chỉ giao hàng khớp vùng phục vụ đã có trong ngữ cảnh đánh giá;
- tổng tiền không vượt hạn mức.

Đây là những mệnh đề về cùng một đơn hàng. Nếu chúng chỉ đọc dữ liệu và trả về đúng/sai, ta có thể xem chúng là những predicate độc lập rồi yêu cầu tất cả cùng đúng.

Trong cùng quy trình, có thể còn các bước:

1. chuẩn hóa mã sản phẩm;
2. tra cứu sản phẩm;
3. lấy giá hiện hành;
4. áp dụng giảm giá;
5. tính thuế;
6. tạo hóa đơn.

Các bước này biến đổi hoặc bổ sung dữ liệu. Bước sau có thể cần kết quả của bước trước. Ví dụ, tính thuế cần biết giá sau giảm giá. Đổi thứ tự áp dụng giảm giá và thuế có thể làm thay đổi số tiền.

| Loại quy tắc | Câu hỏi nó trả lời | Hình thức điển hình |
|---|---|---|
| Điều kiện/predicate | Dữ liệu hiện tại có thỏa điều kiện không? | P(x) -> boolean |
| Ràng buộc/constraint | Những trạng thái nào được phép? | C(x) phải đúng |
| Phép biến đổi | Từ dữ liệu này tạo ra dữ liệu nào? | f(x) -> y |
| Hành động/effect | Cần tác động gì lên hệ thống bên ngoài? | ghi, gửi, cập nhật |

Ranh giới giữa các loại có thể không tuyệt đối. Một quy tắc nghiệp vụ có thể vừa kiểm tra điều kiện vừa tạo quyết định. Điều quan trọng là tách phần kiểm tra thuần khỏi phần thay đổi trạng thái để biết có thể sắp xếp lại đến đâu.

## 2. Quy tắc độc lập là gì?

Hai predicate P và Q được xem là độc lập về thứ tự khi đánh giá chúng trên cùng một đầu vào không làm thay đổi dữ liệu mà predicate còn lại đọc, không tạo tác dụng phụ quan sát được, và kết quả của chúng không phụ thuộc vào việc predicate kia đã chạy hay chưa.

Ví dụ:

~~~java
Predicate<Order> hasCustomer =
        order -> order.customerId() != null;

Predicate<Order> hasItems =
        order -> !order.items().isEmpty();

Predicate<Order> hasPositiveQuantities =
        order -> order.items().stream()
                .allMatch(item -> item.quantity() > 0);
~~~

Nếu Order và danh sách items là bất biến trong lúc kiểm tra, ba predicate trên chỉ đọc cùng một trạng thái. Ta có thể đánh giá chúng theo bất kỳ thứ tự nào mà kết quả logic cuối cùng vẫn là như nhau.

### 2.1. Các điều kiện để xem hai quy tắc là độc lập

Hãy kiểm tra các thuộc tính sau:

1. **Cùng một snapshot đầu vào:** cả hai quy tắc nhìn thấy cùng một phiên bản dữ liệu.
2. **Không ghi dữ liệu:** đánh giá predicate không sửa object hoặc trạng thái dùng chung.
3. **Không có tác dụng phụ:** không gửi request, ghi log nghiệp vụ, cập nhật bộ đếm hay ghi database mà thứ tự có thể làm lộ khác biệt.
4. **Kết quả ổn định:** cùng đầu vào và cùng ngữ cảnh cho cùng kết quả.
5. **Không phụ thuộc thứ tự:** quy tắc không đọc một giá trị do quy tắc kia tạo ra.
6. **Không có lỗi điều khiển luồng ẩn:** một quy tắc không cần chạy trước để khởi tạo dữ liệu cho quy tắc còn lại.

Các điều kiện này mạnh hơn việc hai đoạn code có vẻ không liên quan. Ví dụ, hai predicate đều đọc một object mutable vẫn có thể không độc lập nếu một thread khác sửa object giữa hai lần đánh giá.

### 2.2. Độc lập về dữ liệu và độc lập về tác dụng phụ

Hai quy tắc có thể đọc các field khác nhau nhưng vẫn không độc lập nếu cả hai cùng ghi vào log, bộ đếm hoặc dịch vụ bên ngoài. Ngược lại, hai predicate cùng đọc một field vẫn có thể độc lập nếu chỉ đọc một snapshot bất biến.

Vì vậy, hãy xét cả dữ liệu và hiệu ứng quan sát được, không chỉ nhìn tên field.

## 3. Hợp thành logic của các predicate độc lập

Khi mỗi quy tắc trả về một giá trị Boolean, ta có thể kết hợp chúng bằng các phép logic.

Với hai predicate P và Q:

- P AND Q: cả hai phải đúng;
- P OR Q: ít nhất một điều kiện đúng;
- NOT P: điều kiện P không đúng.

Ví dụ:

~~~java
Predicate<Order> validOrder =
        hasCustomer
                .and(hasItems)
                .and(hasPositiveQuantities);
~~~

Biểu thức trên mô tả hợp đồng của đơn hàng. Nó không nói phải truy vấn khách hàng trước hay duyệt dòng hàng trước; các predicate đều kiểm tra trạng thái hiện có.

### 3.1. Tính giao hoán

Trong logic Boolean:

\[
P \land Q \equiv Q \land P
\]

và:

\[
P \lor Q \equiv Q \lor P
\]

Đổi vị trí hai predicate không làm đổi giá trị logic cuối cùng nếu chúng là các hàm thuần và toàn phần trên miền đầu vào đang xét.

### 3.2. Tính kết hợp

Ta có:

\[
(P \land Q) \land R \equiv P \land (Q \land R)
\]

và tương tự với OR. Vì vậy, có thể nhóm các điều kiện thành từng đặc tả con theo miền nghiệp vụ:

~~~java
Predicate<Order> structurallyValid =
        hasCustomer.and(hasItems).and(hasPositiveQuantities);

Predicate<Order> commerciallyAllowed =
        withinCreditLimit.or(isPrepaid);

Predicate<Order> accepted =
        structurallyValid.and(commerciallyAllowed);
~~~

Các nhóm có thể được tái sử dụng ở nhiều use case nếu chúng thật sự có cùng semantics.

### 3.3. Luật De Morgan

Các phép NOT có thể được đẩy vào trong biểu thức:

\[
\neg(P \land Q) \equiv (\neg P) \lor (\neg Q)
\]

\[
\neg(P \lor Q) \equiv (\neg P) \land (\neg Q)
\]

Ví dụ, “đơn hàng không hợp lệ vì thiếu khách hàng hoặc không có dòng hàng” tương đương với “không có khách hàng hoặc không có dòng hàng”. Viết theo cách nào nên tùy vào điều giúp người đọc hiểu quy tắc nghiệp vụ hơn.

### 3.4. Constraint solver: thứ tự khai báo và thứ tự tìm kiếm

Trong bài toán ràng buộc, ta mô tả tập điều kiện mà nghiệm phải thỏa:

~~~text
x + y = 10
x >= 0
y >= 0
~~~

Tập nghiệm hợp lệ không đổi nếu ta viết điều kiện không âm trước hay sau phương trình tổng. Solver có thể chọn thứ tự lan truyền ràng buộc hoặc heuristic tìm kiếm khác để giảm không gian tìm kiếm; đó là quyết định thực thi của engine.

Nếu có nhiều nghiệm và không có objective hoặc tie-breaker, solver có thể trả về một nghiệm khác khi heuristic thay đổi. Điều đó không có nghĩa tập ràng buộc đã đổi. Nếu nghiệp vụ cần nghiệm tối ưu, hãy khai báo hàm mục tiêu và quy tắc phá hòa thay vì dựa vào thứ tự dòng constraint.

## 4. Tính thuần là điều kiện quan trọng

Một hàm thuần (pure function) chỉ phụ thuộc vào các tham số và không tạo tác dụng phụ quan sát được. Với cùng đầu vào, nó trả cùng kết quả; việc gọi nó không thay đổi trạng thái bên ngoài.

Ví dụ thuần:

~~~java
boolean hasPositiveQuantity(Order order) {
    return order.items().stream()
            .allMatch(item -> item.quantity() > 0);
}
~~~

Ví dụ không thuần:

~~~java
boolean hasPositiveQuantity(Order order) {
    auditService.recordCheck(order.id());
    return order.items().stream()
            .allMatch(item -> item.quantity() > 0);
}
~~~

Hàm thứ hai có thể trả cùng Boolean nhưng còn ghi audit. Nếu gọi nó hai lần, audit có thể được ghi hai lần. Nếu một bộ tối ưu hoặc một pipeline đổi thứ tự đánh giá, thời điểm và số lần ghi có thể thay đổi.

### 4.1. Tính thuần giúp tự do tối ưu

Khi predicate thuần, engine hoặc chương trình gọi có thể:

- đánh giá theo thứ tự khác;
- gộp điều kiện;
- cache kết quả theo input;
- chạy song song;
- loại bỏ phép kiểm tra trùng lặp;
- dừng sớm khi kết quả tổng đã xác định.

Những tối ưu này chỉ an toàn nếu chúng không làm thay đổi kết quả quan sát được. Nếu predicate có side effect hoặc đọc trạng thái thay đổi theo thời gian, tự do tối ưu bị hạn chế.

### 4.2. Đọc đồng hồ và dữ liệu ngẫu nhiên

Predicate như “đơn hàng còn trong thời hạn” có thể gọi Instant.now() bên trong. Hai lần đánh giá ở hai thời điểm có thể cho kết quả khác nhau. Để có hành vi xác định, hãy truyền thời điểm đánh giá vào như một input:

~~~java
Predicate<Order> notExpiredAt(Instant evaluatedAt) {
    return order -> order.expiresAt().isAfter(evaluatedAt);
}
~~~

Tương tự, hãy truyền random seed, exchange rate hoặc feature snapshot vào thay vì đọc một nguồn thay đổi tùy ý trong predicate.

## 5. Logic tương đương không có nghĩa thứ tự thực thi giống nhau

Một điểm dễ nhầm là tính giao hoán của AND/OR chỉ nói về giá trị logic. Nó không khẳng định hai biểu thức được thực thi theo cùng thứ tự hoặc cùng số lần.

Trong Java, Predicate.and và Predicate.or có short-circuit:

~~~java
Predicate<Order> accepted =
        hasCustomer.and(hasItems);
~~~

Nếu hasCustomer trả false, hasItems không được gọi. Đổi vị trí có thể khiến predicate khác được gọi trước. Nếu cả hai thuần và luôn trả Boolean, kết quả cuối giống nhau. Nếu một predicate ghi log, ném lỗi hoặc đọc dữ liệu mutable, hành vi quan sát được có thể khác.

### 5.1. Short-circuit là tối ưu có điều kiện

Với AND, khi một vế false thì kết quả chắc chắn false. Với OR, khi một vế true thì kết quả chắc chắn true. Do đó, engine có thể dừng sớm.

Không nên đặt side effect cần phải xảy ra ở một vế có thể bị bỏ qua do short-circuit.

### 5.2. Lỗi và ngoại lệ cũng là kết quả quan sát được

Một predicate có thể ném exception thay vì trả false. Khi đổi thứ tự, exception nào xuất hiện trước có thể thay đổi. Nếu yêu cầu là thu thập tất cả lỗi validation, không dùng chuỗi AND short-circuit như cơ chế duy nhất; hãy đánh giá từng quy tắc và gom lỗi thành danh sách.

## 6. SQL: optimizer có thể đổi thứ tự điều kiện

Trong SQL, một truy vấn như:

~~~sql
SELECT order_id
FROM orders
WHERE customer_id IS NOT NULL
  AND total_amount > 0
  AND status = 'READY';
~~~

mô tả tập hàng cần lấy. Câu truy vấn không phải chỉ thị rằng database phải kiểm tra customer_id trước, rồi mới kiểm tra total_amount, rồi mới kiểm tra status.

Query optimizer có thể chọn thứ tự lọc và kế hoạch thực thi dựa trên index, thống kê, cardinality, chi phí I/O và các yếu tố khác. Một predicate có tính chọn lọc cao có thể được áp dụng sớm hơn nếu kế hoạch đó hiệu quả.

### 6.1. Không dựa vào thứ tự viết trong WHERE

Không nên viết truy vấn với giả định rằng điều kiện đứng trước sẽ bảo vệ điều kiện đứng sau khỏi lỗi. Ví dụ, ép chuỗi thành số trong một predicate có thể lỗi với dữ liệu không hợp lệ; không thể dựa vào một predicate khác viết trước để chắc chắn loại bỏ các hàng lỗi trước khi phép ép kiểu chạy.

Hãy dùng kiểu dữ liệu phù hợp, constraint dữ liệu, hàm chuyển đổi an toàn hoặc CASE khi cần biểu đạt nhánh có điều kiện theo semantics được database hỗ trợ. Cũng cần kiểm tra hành vi của database cụ thể; không coi CASE là cách che mọi biểu thức lỗi trong mọi hệ quản trị.

### 6.2. SQL có logic ba giá trị

SQL dùng TRUE, FALSE và UNKNOWN vì biểu thức có thể liên quan tới NULL. Do đó, luật logic không thể áp dụng máy móc như Boolean hai giá trị trong mọi trường hợp.

Ví dụ:

~~~sql
NULL = 5
~~~

cho kết quả UNKNOWN. Trong mệnh đề WHERE, chỉ hàng có điều kiện TRUE được giữ lại; FALSE và UNKNOWN đều bị loại.

Các phép biến đổi logic vẫn có những luật tương ứng trong logic ba giá trị, nhưng người thiết kế phải hiểu semantics NULL. NOT UNKNOWN vẫn là UNKNOWN.

### 6.3. Predicate có tính volatile hoặc không xác định

Biểu thức phụ thuộc random, thời gian hiện tại, sequence hoặc hàm có side effect không nên được xem như predicate thuần. Database có thể đánh giá chúng theo cách riêng và optimizer có giới hạn đối với các hàm volatile. Không dựa vào thứ tự mệnh đề để điều phối tác dụng phụ.

## 7. Java Stream: có thể đổi thứ tự một số bước, nhưng không phải mọi bước

Stream API cho phép mô tả chuỗi thao tác trên dữ liệu. Một số phép lọc thuần có thể đổi thứ tự về mặt kết quả; các phép toán khác có thể làm thay đổi semantics.

Ví dụ:

~~~java
orders.stream()
        .filter(order -> order.total().isPositive())
        .filter(order -> order.status() == Status.READY)
        .toList();
~~~

Nếu hai predicate thuần, cùng nhìn một object bất biến, và không có yêu cầu về số lần đánh giá, có thể đổi hai filter mà không đổi tập phần tử đầu ra.

### 7.1. Không phải mọi intermediate operation đều giao hoán

| Phép toán | Có thể đổi tùy tiện không? | Lý do |
|---|---|---|
| Hai filter thuần | Thường có thể | Cùng giữ hoặc loại phần tử theo điều kiện |
| map rồi filter | Không mặc nhiên | Filter sau map đọc giá trị đã biến đổi |
| sorted rồi limit | Không | Chọn N phần tử nhỏ nhất khác với N phần tử đầu |
| limit rồi sorted | Không | Sắp xếp chỉ phần đã lấy |
| distinct và limit | Không mặc nhiên | Thứ tự và trùng lặp ảnh hưởng phần tử được giữ |
| peek có side effect | Không nên dùng để điều phối | Số lần gọi có thể không như kỳ vọng |
| reduce không kết hợp đúng luật | Không | Parallel reduction có thể nhóm phép kết hợp khác nhau |

### 7.2. Parallel stream làm lộ giả định về thứ tự

Khi dùng parallel stream, các phần tử có thể được xử lý trên nhiều thread. Không nên sửa một ArrayList hoặc biến đếm dùng chung từ predicate. Với phép reduce, accumulator và combiner cần thỏa các yêu cầu về tính kết hợp và giá trị identity phù hợp để kết quả không phụ thuộc cách chia nhóm.

Nếu thứ tự đầu ra quan trọng, dùng các operation và collector bảo toàn encounter order phù hợp, hoặc sắp xếp kết quả tường minh. Đừng suy ra thứ tự hoàn tất tác vụ từ thứ tự phần tử đầu vào.

## 8. Quy tắc phụ thuộc thứ tự là gì?

Quy tắc phụ thuộc thứ tự khi đầu ra, điều kiện áp dụng hoặc hiệu ứng của một bước phụ thuộc vào trạng thái do bước khác tạo ra, hoặc khi nghiệp vụ yêu cầu các hành động diễn ra theo một trình tự cụ thể.

Ví dụ:

~~~text
Raw product code
  -> trim and normalize
  -> resolve product
  -> load price
  -> apply discount
  -> calculate tax
  -> create invoice
~~~

Tra cứu sản phẩm trước khi chuẩn hóa mã có thể không tìm thấy bản ghi. Tính thuế trước khi áp dụng giảm giá có thể cho tổng tiền khác với chính sách. Tạo hóa đơn trước khi xác nhận thanh toán có thể tạo ra trạng thái không hợp lệ.

### 8.1. Mô hình bằng hàm biến đổi

Giả sử f chuẩn hóa dữ liệu và g tra cứu dữ liệu:

\[
f : A \rightarrow B,\quad g : B \rightarrow C
\]

Pipeline hợp lệ là:

\[
g \circ f : A \rightarrow C
\]

Nói cách khác, áp dụng f trước rồi mới áp dụng g. Đổi thành f(g(x)) có thể không có nghĩa vì g nhận kiểu B trong khi dữ liệu ban đầu là A.

### 8.2. Phép biến đổi thường không giao hoán

Hai transformation f và g thường không thỏa:

\[
g(f(x)) = f(g(x))
\]

Ví dụ:

- giảm giá rồi tính thuế;
- tính thuế rồi giảm giá.

Nếu thuế được tính trên giá sau giảm, hai thứ tự cho kết quả khác nhau. Thứ tự phải xuất phát từ chính sách nghiệp vụ và được ghi rõ.

### 8.3. Thứ tự có thể phụ thuộc điều kiện

Một bước chỉ cần chạy nếu bước trước tạo ra một trạng thái nhất định. Ví dụ chỉ gửi email khi đơn hàng được chấp nhận. Đây là quan hệ điều kiện, không chỉ là sắp xếp tuyến tính.

## 9. Biểu diễn dependency thay vì dựa vào thứ tự tình cờ

Khi các bước có phụ thuộc, hãy mô tả dependency rõ ràng. Có thể dùng đồ thị có hướng không chu trình (DAG) nếu các quan hệ không tạo vòng lặp.

~~~mermaid
flowchart TD
    A["Parse request"] --> B["Normalize product codes"]
    B --> C["Resolve products"]
    C --> D["Load prices"]
    D --> E["Apply discount"]
    E --> F["Calculate tax"]
    F --> G["Build invoice"]
    C --> H["Check product availability"]
    H --> G
~~~

Trong sơ đồ, Build invoice cần cả kết quả tính thuế và kết quả kiểm tra availability. Hai nhánh sau khi resolve product có thể chạy song song nếu chúng không thay đổi dữ liệu chung và không có dependency ẩn.

### 9.1. Quan hệ trước-sau

Nếu A phải hoàn tất trước B, biểu diễn cạnh A -> B. Nếu B và C không phụ thuộc nhau, không cần tự đặt thứ tự giữa chúng.

Điều này tạo ra một partial order: một số bước có quan hệ bắt buộc, các bước còn lại có thể được sắp xếp hoặc chạy song song.

### 9.2. Topological ordering

Với DAG, thuật toán topological sort tạo ra một thứ tự tuyến tính thỏa mọi cạnh dependency. Có thể tồn tại nhiều thứ tự hợp lệ. Nếu hai task không có đường phụ thuộc giữa chúng, engine có thể chọn thứ tự khác hoặc chạy đồng thời.

### 9.3. Phát hiện chu trình

Nếu A phụ thuộc B, B phụ thuộc C và C lại phụ thuộc A, không tồn tại thứ tự thực thi tuyến tính thỏa tất cả quan hệ. Đây thường là dấu hiệu mô hình dependency sai hoặc cần một thuật toán lặp/fixed-point được thiết kế riêng.

## 10. Chuỗi transformation và pipeline

Với các bước biến đổi tuần tự, có thể mô tả pipeline bằng cách nối đầu ra bước trước vào đầu vào bước sau.

~~~java
Function<RawOrder, NormalizedOrder> normalize = this::normalize;
Function<NormalizedOrder, ResolvedOrder> resolve = this::resolve;
Function<ResolvedOrder, PricedOrder> price = this::price;
Function<PricedOrder, TaxedOrder> calculateTax = this::calculateTax;

Function<RawOrder, TaxedOrder> prepareInvoice =
        normalize
                .andThen(resolve)
                .andThen(price)
                .andThen(calculateTax);
~~~

andThen thể hiện rõ thứ tự: hàm bên trái chạy trước, kết quả được truyền cho hàm bên phải. Nếu đảo thứ tự, kiểu đầu vào/đầu ra có thể không còn khớp; ngay cả khi cùng kiểu, semantics vẫn có thể thay đổi.

Đoạn code minh họa thứ tự của các hàm đồng bộ. Nếu resolve hoặc load price truy cập database/network, hãy biểu diễn kết quả bằng kiểu effect phù hợp như Result, CompletionStage hoặc IO của thư viện đang dùng, rồi để application service điều phối việc thực thi. Không nên xem một lời gọi I/O là hàm thuần chỉ vì nó được đặt trong Function.

### 10.1. Giữ các transformation thuần

Nếu có thể, hãy để các bước tính toán thuần và trả object mới. Việc này giúp:

- kiểm thử từng bước;
- so sánh kết quả;
- retry an toàn hơn;
- cache theo input;
- chạy nhánh độc lập song song;
- tránh trạng thái nửa chừng do object bị sửa dở.

### 10.2. Tách effect ở ranh giới

Tra cứu database, gửi message hoặc gọi payment provider là effect. Hãy làm rõ bước nào cần dữ liệu ngoài và bước nào thực hiện hành động không thể tự hoàn tác. Không giấu effect bên trong một predicate mang tên isValid.

## 11. Validation độc lập và validation theo thứ tự

Validation là ví dụ điển hình để phân biệt hai loại quy tắc.

### 11.1. Kiểm tra độc lập

Các điều kiện như email có định dạng hợp lệ, tên không rỗng và ngày sinh không nằm trong tương lai có thể được đánh giá trên cùng một input snapshot.

Nếu muốn trả toàn bộ lỗi, hãy đánh giá từng rule và gom kết quả:

~~~java
List<ValidationError> errors = new ArrayList<>();

if (!hasValidEmail(request.email())) {
    errors.add(error("email", "invalid"));
}
if (request.name() == null || request.name().isBlank()) {
    errors.add(error("name", "required"));
}
if (request.birthDate() != null
        && request.birthDate().isAfter(evaluatedToday)) {
    errors.add(error("birthDate", "must_not_be_future"));
}
~~~

Các kiểm tra này có thể chạy theo thứ tự khác nhau nếu không có side effect và cùng dùng evaluatedToday.

### 11.2. Validation phụ thuộc dữ liệu đã parse

Trước khi kiểm tra ngày hợp lệ, chuỗi ngày phải được parse thành LocalDate. Nếu parse thất bại, bước kiểm tra khoảng ngày không có input hợp lệ để chạy.

~~~text
Raw date string
  -> parse date
  -> validate date range
~~~

Đây là dependency giữa hai bước, không phải hai predicate độc lập trên cùng dữ liệu.

### 11.3. Validation phụ thuộc trạng thái bên ngoài

Kiểm tra customer đang hoạt động cần truy vấn trạng thái khách hàng. Kiểm tra đơn hàng chưa bị hủy cần đọc trạng thái đơn hàng. Các bước này có thể phụ thuộc snapshot và transaction; nếu trạng thái thay đổi giữa lúc kiểm tra và lúc ghi, kết quả validation có thể đã lỗi thời.

Với điều kiện cần đúng tại thời điểm cập nhật, cần ràng buộc ở tầng lưu trữ hoặc transaction (ví dụ optimistic locking, conditional update, unique constraint), không chỉ kiểm tra trước rồi tin rằng trạng thái sẽ không đổi.

## 12. Rule engine và thứ tự ưu tiên

Rule engine thường nhận một tập rule rồi chọn rule nào được kích hoạt trên fact hiện tại. Nhiều rule có thể cùng khớp, nên engine cần chiến lược giải quyết xung đột (conflict resolution).

Các chiến lược có thể gặp, tùy rule engine:

- **Priority/salience:** rule có độ ưu tiên cao hơn được kích hoạt trước.
- **Specificity:** rule cụ thể hơn được ưu tiên hơn rule tổng quát.
- **Agenda group:** chia rule thành nhóm và kích hoạt theo giai đoạn.
- **Activation group:** chọn một rule trong nhóm loại trừ lẫn nhau.
- **Explicit workflow:** quy định rõ bước nghiệp vụ theo trạng thái.

### 12.1. Priority không tự làm rule độc lập

Nếu hai rule chỉ xác nhận hai predicate độc lập, việc ưu tiên một rule trước thường không cần thiết cho kết quả logic. Nếu rule cập nhật fact, rule sau có thể nhìn thấy trạng thái khác. Khi đó priority ảnh hưởng kết quả.

Ví dụ:

~~~text
Rule A: nếu tổng tiền > 10 triệu thì đặt tier = GOLD
Rule B: nếu tier = GOLD thì cấp hạn mức mới
~~~

Rule B phụ thuộc vào kết quả Rule A. Cần biểu diễn dependency hoặc phase rõ ràng. Nếu chỉ dựa vào thứ tự kích hoạt ngẫu nhiên của agenda, hệ thống có thể không xác định.

### 12.2. Tránh vòng lặp kích hoạt không kiểm soát

Một rule sửa fact có thể khiến chính nó hoặc rule khác được kích hoạt lại. Rule engine thường có cơ chế kiểm soát activation, nhưng người thiết kế vẫn cần bảo đảm rule tiến tới trạng thái ổn định hoặc có giới hạn lặp.

### 12.3. Rule ưu tiên và quy tắc loại trừ

Nếu hai rule cùng sửa một field theo hai giá trị khác nhau, phải có chính sách: ưu tiên, hợp nhất, từ chối xung đột hoặc ghi nhận quyết định. Không để thứ tự tình cờ quyết định kết quả nghiệp vụ.

## 13. Khi các rule cùng ghi một trạng thái

Một số rule không chỉ trả kết quả mà còn đề xuất thay đổi:

~~~text
Rule A: nếu khách hàng VIP thì shippingFee = 0
Rule B: nếu đơn hàng trên ngưỡng thì shippingFee = 0
Rule C: nếu vùng giao hàng đặc biệt thì shippingFee = 50000
~~~

Nếu nhiều rule cùng khớp, ta cần biết chúng là:

- các điều kiện độc lập cùng đưa ra một kết luận giống nhau;
- các đề xuất có thể hợp nhất;
- các quy tắc ưu tiên loại trừ;
- các hành động cần chạy theo trình tự.

Một thiết kế tốt có thể để mỗi rule trả về Decision bất biến, sau đó một bước riêng tổng hợp các quyết định theo chính sách rõ ràng. Cách này tránh việc rule tự sửa object chung khiến kết quả phụ thuộc thứ tự.

Ví dụ:

~~~java
record ShippingDecision(
        String ruleId,
        int priority,
        Money fee) {
}
~~~

Sau khi thu thập các quyết định, resolver có thể chọn priority cao nhất hoặc báo lỗi nếu hai rule cùng priority nhưng đề xuất khác nhau.

## 14. OR có thể biểu đạt lựa chọn, không phải thứ tự

Một điều kiện:

~~~text
eligible = isPremiumCustomer OR hasValidCoupon
~~~

nghĩa là chỉ cần một nhánh đúng. Nó không nói hệ thống phải thử premium trước rồi mới thử coupon.

Nếu mục tiêu là chọn nhánh đầu tiên phù hợp, đó là semantics khác:

~~~text
if premium:
    apply premium benefit
else if coupon valid:
    apply coupon
else:
    no benefit
~~~

Ở đây thứ tự có ý nghĩa vì nếu cả hai nhánh cùng đúng thì nhánh premium thắng. Không thể thay chuỗi if/else bằng OR rồi cho rằng vẫn giữ nguyên chính sách chọn ưu tiên.

### 14.1. Điều kiện chấp nhận và chiến lược lựa chọn

Hãy tách hai câu hỏi:

- Có phương án nào hợp lệ không? Thường là OR.
- Chọn phương án nào nếu nhiều phương án cùng hợp lệ? Cần một strategy rõ ràng.

Chiến lược lựa chọn có thể dựa vào priority, cost, specificity hoặc tie-breaker ổn định.

## 15. Quy tắc có thể thực thi song song

Các predicate độc lập và các nhánh transformation không phụ thuộc nhau có thể được chạy song song nếu đáp ứng điều kiện:

- không ghi chung mutable state;
- không có giới hạn tài nguyên bị vi phạm;
- lỗi được tổng hợp theo chính sách xác định;
- không yêu cầu thứ tự quan sát được;
- dữ liệu đầu vào là snapshot ổn định.

Ví dụ, sau khi resolve customer, hệ thống có thể kiểm tra credit và kiểm tra availability song song. Cả hai cùng đọc snapshot và trả kết quả riêng.

~~~mermaid
flowchart TD
    A["Resolve customer"] --> B["Check credit"]
    A --> C["Check availability"]
    B --> D["Combine decisions"]
    C --> D
    D --> E["Continue or reject"]
~~~

### 15.1. Song song không đồng nghĩa không có dependency

Hai bước có thể phụ thuộc vào cùng một bước trước đó nhưng độc lập với nhau. Đây là lý do DAG hữu ích: nó cho phép chạy song song những nhánh không có đường dependency giữa chúng.

### 15.2. Giới hạn và tài nguyên

Hai lời gọi HTTP có thể độc lập về logic nhưng cùng tiêu thụ quota hoặc connection pool. Khi đó, có thể chạy song song có giới hạn hoặc theo batch. Tính độc lập về kết quả không có nghĩa tài nguyên thực thi là vô hạn.

### 15.3. Tổng hợp lỗi song song

Nếu nhiều validation chạy đồng thời, thứ tự hoàn tất có thể khác nhau. Muốn output lỗi ổn định, hãy sắp xếp lỗi theo field path hoặc rule id sau khi thu thập, thay vì giữ thứ tự thread hoàn tất.

## 16. Cấu hình khai báo và thứ tự ghi đè

Các hệ thống cấu hình cũng có hai kiểu composition:

- hợp nhất các thuộc tính độc lập;
- áp dụng các lớp override theo thứ tự.

Ví dụ cấu hình có thể gồm timeout, retryCount và region. Nếu các nguồn chỉ bổ sung những key khác nhau, thứ tự hợp nhất không ảnh hưởng kết quả.

Nhưng nếu nhiều file cùng định nghĩa timeout, chính sách “file sau ghi đè file trước” khiến thứ tự nguồn trở thành một phần semantics.

| Cách kết hợp | Thứ tự có ảnh hưởng? | Ví dụ |
|---|---|---|
| Hợp nhất key không trùng | Thường không | file A đặt region, file B đặt retry |
| Ghi đè key trùng | Có | môi trường production override timeout |
| Merge list bằng nối | Có thể có | thứ tự plugin hoặc middleware |
| Merge set | Thường không với tập hợp thuần | feature flags không cần thứ tự |
| Chọn giá trị theo priority | Có theo chính sách priority | command line > environment > file |

Hãy ghi rõ precedence giữa command line, environment, file cấu hình và default. Đừng để thứ tự nạp file vô tình trở thành quy tắc không được tài liệu hóa.

## 17. Middleware và interceptor là chuỗi có thứ tự

Middleware thường bọc lời gọi tiếp theo. Thứ tự có thể ảnh hưởng cả request và response:

~~~text
Request
  -> Authentication
  -> Authorization
  -> Rate limiting
  -> Handler
  -> Response
~~~

Authentication thường phải chạy trước authorization vì authorization cần principal đã xác thực. Rate limiting có thể cần chạy trước hoặc sau authentication tùy chính sách dùng IP, API key hay user identity.

Đây là pipeline có dependency và semantics rõ. Không nên sắp xếp middleware theo thứ tự alphabet nếu các thành phần có quan hệ nghiệp vụ.

## 18. Kiểm thử tính độc lập và thứ tự

Kiểm thử không chỉ xác nhận một ví dụ đúng. Ta cần kiểm tra các tính chất làm cơ sở cho việc composition.

### 18.1. Kiểm tra bất biến khi đổi thứ tự predicate

Với predicate thuần, có thể kiểm tra:

~~~java
assertEquals(
        p.test(input) && q.test(input),
        q.test(input) && p.test(input)
);
~~~

Đây là property test hữu ích khi có nhiều input. Trong code thực tế, hãy dùng cùng một snapshot và không gọi lại các predicate có nguồn dữ liệu thay đổi giữa hai vế.

### 18.2. Kiểm tra phép biến đổi có thứ tự

Với hai transformation, tạo fixture mà đổi thứ tự sẽ cho kết quả khác. Test nên xác nhận pipeline gọi theo dependency đã định nghĩa.

Ví dụ giảm giá rồi tính thuế cần có expected total theo chính sách thuế áp dụng sau giảm giá.

### 18.3. Kiểm tra DAG

Các kiểm tra hữu ích:

- mọi dependency đều trỏ tới node tồn tại;
- không có chu trình nếu workflow yêu cầu DAG;
- mỗi bước có input được cung cấp;
- bước tiêu thụ chỉ chạy sau khi dependency hoàn tất;
- các nhánh độc lập có thể chạy song song;
- kết quả tổng hợp không phụ thuộc thứ tự hoàn tất.

### 18.4. Kiểm tra side effect

Dùng fake repository hoặc spy service để xác nhận predicate validation không ghi dữ liệu. Với action có side effect, kiểm tra số lần gọi, thứ tự và điều kiện kích hoạt.

### 18.5. Kiểm tra tính xác định

Chạy cùng input nhiều lần với cùng context và so sánh kết quả. Nếu output thay đổi, kiểm tra clock, random, shared state, thứ tự collection và nguồn dữ liệu bên ngoài.

## 19. Chẩn đoán khi kết quả phụ thuộc thứ tự ngoài dự kiến

Khi đổi vị trí hai rule làm thay đổi kết quả, hãy tìm nguyên nhân theo thứ tự:

1. Một rule có sửa input hoặc shared object không?
2. Một rule có đọc clock, random hoặc external state không?
3. Có short-circuit khiến một rule không chạy không?
4. Một rule có ném exception trước rule còn lại không?
5. Rule sau có đọc giá trị do rule trước tạo ra không?
6. Có rule nào cùng ghi một field hoặc gửi cùng một action không?
7. Có collection hoặc engine nào không bảo đảm encounter order không?
8. Có race condition hoặc transaction snapshot khác nhau không?

Ghi lại rule id, input snapshot, output, dependency và effect giúp tái hiện lỗi. Tránh chỉ log “rule A chạy trước rule B” mà không ghi trạng thái dữ liệu mà chúng nhìn thấy.

## 20. Ví dụ tổng hợp: quyết định chấp nhận đơn hàng

Ta chia quy trình thành hai nhóm.

### Nhóm A: điều kiện độc lập

- hasCustomer: có customer id;
- hasItems: có ít nhất một item;
- quantitiesArePositive: mọi quantity lớn hơn 0;
- addressIsServed: địa chỉ thuộc vùng phục vụ;
- withinOrderLimit: tổng số lượng nằm trong giới hạn.

Các predicate này đọc cùng một OrderDraft bất biến và trả Boolean hoặc lỗi có cấu trúc. Có thể kết hợp thành một specification:

~~~java
Predicate<OrderDraft> structurallyValid =
        hasCustomer
                .and(hasItems)
                .and(quantitiesArePositive);

Predicate<OrderDraft> serviceable =
        addressIsServed.and(withinOrderLimit);

Predicate<OrderDraft> canProceed =
        structurallyValid.and(serviceable);
~~~

Nếu cần báo mọi lỗi, hãy chạy từng rule và gom ValidationError, sau đó quyết định chấp nhận hay từ chối.

### Nhóm B: các bước phụ thuộc

~~~text
Normalize product codes
  -> Resolve product records
  -> Load current prices
  -> Apply promotion policy
  -> Calculate tax
  -> Persist order
  -> Publish OrderCreated
~~~

Các bước này có dependency rõ:

- resolve cần mã đã chuẩn hóa;
- load price cần product đã resolve;
- promotion cần giá và ngữ cảnh khách hàng;
- tax cần taxable amount sau promotion;
- persist cần order đã được tính đầy đủ;
- publish chỉ diễn ra sau khi persist thành công theo cơ chế giao dịch đã chọn.

### 20.1. Tách quyết định khỏi hành động

Có thể tạo một quyết định bất biến:

~~~java
record OrderDecision(
        boolean accepted,
        List<ValidationError> errors) {
}
~~~

Sau khi quyết định accepted, một application service mới thực hiện persist và publish. Nhờ vậy, việc kiểm tra điều kiện có thể được chạy lại hoặc kiểm thử mà không gửi event hay ghi dữ liệu.

### 20.2. Chú ý transaction và publish

Persist rồi publish trực tiếp có thể gặp trường hợp database commit thành công nhưng publish thất bại. Nếu cần bảo đảm nhất quán, dùng outbox hoặc cơ chế giao dịch phù hợp. Đây là dependency ở mức hệ thống; không thể giải quyết chỉ bằng cách đặt hai predicate vào AND.

## 21. Các lỗi thiết kế thường gặp

- **Coi mọi rule đều là predicate:** một số rule thực sự biến đổi state hoặc gọi dịch vụ.
- **Đưa side effect vào validation:** gọi isValid có thể gửi request hoặc ghi dữ liệu.
- **Dựa vào thứ tự viết của AND/OR:** short-circuit và engine có thể thay đổi thứ tự đánh giá.
- **Dựa vào thứ tự WHERE:** SQL optimizer chọn execution plan riêng.
- **Dùng OR thay cho ưu tiên:** OR chỉ nói một nhánh đủ điều kiện, không quyết định nhánh thắng.
- **Đổi thứ tự transformation:** thay đổi semantics như giảm giá và tính thuế.
- **Dùng mutable object chung:** rule sau nhìn thấy kết quả sửa của rule trước.
- **Để rule cùng ghi một field:** kết quả phụ thuộc agenda hoặc thứ tự đăng ký.
- **Không khai báo dependency:** workflow chạy theo thứ tự tình cờ.
- **Dùng must-run-after thay cho dependency dữ liệu:** thứ tự không bảo đảm output đã được truyền đúng.
- **Giả định parallel stream giữ thứ tự hoàn tất:** thread có thể hoàn tất theo bất kỳ thứ tự nào.
- **Không ổn định thứ tự lỗi:** output validation thay đổi giữa các lần chạy.
- **Bỏ qua NULL trong SQL:** UNKNOWN không giống FALSE.
- **Đọc clock hoặc random trong predicate:** cùng dữ liệu có thể cho kết quả khác nhau.

## 22. Quy trình thiết kế composition

Khi thêm một quy tắc mới, hãy làm theo trình tự:

1. Xác định nó là predicate, constraint, transformation hay effect.
2. Ghi rõ input và output type.
3. Xác định rule có thuần và xác định không.
4. Liệt kê dữ liệu rule đọc và trạng thái rule ghi.
5. Nếu là predicate độc lập, kết hợp bằng AND/OR/NOT và xác định chính sách short-circuit hay thu thập toàn bộ lỗi.
6. Nếu là transformation, khai báo bước nào cần output của bước nào.
7. Nếu có nhiều bước độc lập, biểu diễn chúng thành nhánh trong DAG.
8. Nếu nhiều rule cùng đưa ra quyết định, xác định resolver và conflict policy.
9. Đặt side effect ở bước thực thi riêng với điều kiện rõ.
10. Kiểm thử tính giao hoán cho predicate và thứ tự cho transformation.

~~~mermaid
flowchart TD
    A["New rule"] --> B{"Rule type?"}
    B -->|"Predicate / constraint"| C{"Pure and same input snapshot?"}
    C -->|"Yes"| D["Compose with AND / OR / NOT"]
    C -->|"No"| E["Make context and effects explicit"]
    B -->|"Transformation / effect"| F["Declare input-output dependency"]
    F --> G["Build dependency DAG"]
    D --> H["Test logical properties"]
    E --> H
    G --> I["Test ordering and effects"]
~~~

## 23. Bài tập tự kiểm tra

### Bài 1: Predicate độc lập

Một yêu cầu cần kiểm tra email hợp lệ, tên không rỗng và tuổi lớn hơn hoặc bằng 18. Hãy viết ba predicate thuần và kết hợp chúng bằng AND. Điều kiện nào cho phép đổi thứ tự?

### Bài 2: Short-circuit

Hai predicate hasPermission và loadProfileAndCheck được kết hợp bằng and. Nếu predicate thứ hai có gọi database, điều gì xảy ra khi predicate thứ nhất trả false? Thiết kế lại để tách query khỏi điều kiện thuần.

### Bài 3: SQL optimizer

Một truy vấn có nhiều điều kiện WHERE. Giải thích vì sao không thể dùng thứ tự viết điều kiện để bảo đảm một phép ép kiểu chỉ chạy sau khi dữ liệu đã được lọc.

### Bài 4: Stream ordering

So sánh kết quả của sorted().limit(10) và limit(10).sorted(). Nêu điều kiện để đổi thứ tự hai filter mà không đổi kết quả.

### Bài 5: Transformation không giao hoán

Một hệ thống áp dụng giảm giá 10% và thuế 8%. Hãy tính hai thứ tự trên cùng giá gốc và giải thích thứ tự nào đúng theo từng chính sách thuế.

### Bài 6: DAG

Một quy trình cần parse, normalize, resolve customer, resolve product và tính giá. Vẽ dependency graph, chỉ ra những bước có thể chạy song song và điều kiện để làm vậy.

### Bài 7: Rule conflict

Hai rule cùng đề xuất shipping fee khác nhau. Hãy định nghĩa priority hoặc conflict resolver để kết quả không phụ thuộc thứ tự kích hoạt.

### Bài 8: Kiểm thử

Thiết kế một property test kiểm tra tính giao hoán của hai predicate thuần và một test xác nhận thứ tự của pipeline transformation.

## 24. Ghi nhớ

Quy tắc có thể kết hợp độc lập thường là predicate thuần: chúng đọc cùng một snapshot, không sửa dữ liệu, không tạo side effect và không phụ thuộc kết quả của nhau. Ta có thể kết hợp chúng bằng AND, OR và NOT; về mặt logic, phép kết hợp có tính giao hoán và kết hợp. Tuy nhiên, short-circuit, exception, SQL NULL và hàm không thuần có thể làm thứ tự đánh giá trở nên quan sát được.

Quy tắc phụ thuộc thứ tự thường là transformation hoặc effect: bước sau cần dữ liệu hay trạng thái do bước trước tạo ra. Hãy biểu diễn quan hệ trước-sau thành pipeline hoặc DAG, xác định rõ nhánh độc lập, chính sách ưu tiên và cách xử lý xung đột. Tách predicate khỏi hành động, làm rõ input/output và kiểm thử cả tính chất logic lẫn dependency giúp composition dễ tối ưu mà vẫn giữ đúng semantics nghiệp vụ.
